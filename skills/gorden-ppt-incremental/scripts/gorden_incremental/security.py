from __future__ import annotations

import hashlib
import os
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any
from xml.etree import ElementTree as ET

from .io_utils import CoreError


MAX_MEMBERS = 50_000
MAX_MEMBER_BYTES = 512 * 1024 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024 * 1024
MAX_COMPRESSION_RATIO = 500
MAX_XML_MEMBER_BYTES = 16 * 1024 * 1024
MAX_CONTENT_TYPES_BYTES = 16 * 1024 * 1024
REQUIRED_MEMBERS = {"[Content_Types].xml", "_rels/.rels", "ppt/presentation.xml"}


class PPTXSecurityError(CoreError):
    pass


def sha256_file(path: Path, *, max_bytes: int | None = None) -> str:
    candidate = Path(os.path.abspath(os.fspath(path.expanduser())))
    try:
        input_stat = os.lstat(candidate)
    except FileNotFoundError as exc:
        raise CoreError(
            "invalid_file",
            "expected an existing regular non-symlink file",
            details=str(candidate),
        ) from exc
    if stat.S_ISLNK(input_stat.st_mode) or not stat.S_ISREG(input_stat.st_mode):
        raise CoreError("invalid_file", "expected a regular non-symlink file", details=str(candidate))
    size = input_stat.st_size
    if max_bytes is not None and size > max_bytes:
        raise CoreError("file_too_large", "file exceeds hashing limit", details={"path": str(candidate), "bytes": size})
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(candidate, flags)
    except OSError as exc:
        raise CoreError("invalid_file", f"cannot securely open file: {exc}", details=str(candidate)) from exc
    expected_identity = (
        input_stat.st_dev,
        input_stat.st_ino,
        input_stat.st_size,
        input_stat.st_mtime_ns,
        input_stat.st_ctime_ns,
    )
    digest = hashlib.sha256()
    try:
        opened_stat = os.fstat(fd)
        opened_identity = (
            opened_stat.st_dev,
            opened_stat.st_ino,
            opened_stat.st_size,
            opened_stat.st_mtime_ns,
            opened_stat.st_ctime_ns,
        )
        if opened_identity != expected_identity:
            raise CoreError("file_changed_while_hashing", "file identity changed before hashing", details=str(candidate))
        while chunk := os.read(fd, 1024 * 1024):
            digest.update(chunk)
        final_stat = os.fstat(fd)
    finally:
        os.close(fd)
    try:
        path_stat = os.lstat(candidate)
    except FileNotFoundError as exc:
        raise CoreError("file_changed_while_hashing", "file disappeared while hashing", details=str(candidate)) from exc
    final_identity = (
        final_stat.st_dev,
        final_stat.st_ino,
        final_stat.st_size,
        final_stat.st_mtime_ns,
        final_stat.st_ctime_ns,
    )
    path_identity = (
        path_stat.st_dev,
        path_stat.st_ino,
        path_stat.st_size,
        path_stat.st_mtime_ns,
        path_stat.st_ctime_ns,
    )
    if (
        final_identity != expected_identity
        or path_identity != expected_identity
        or stat.S_ISLNK(path_stat.st_mode)
        or not stat.S_ISREG(path_stat.st_mode)
    ):
        raise CoreError("file_changed_while_hashing", "file bytes or identity changed while hashing", details=str(candidate))
    return digest.hexdigest()


def _unsafe_member_name(name: str) -> bool:
    if not name or "\\" in name or "\x00" in name:
        return True
    pure = PurePosixPath(name)
    return (
        pure.is_absolute()
        or bool(re.match(r"^[A-Za-z]:", name))
        or any(part in ("", ".", "..") for part in pure.parts)
    )


def _local_xml_name(value: str) -> str:
    return value.rsplit("}", 1)[-1]


def _xml_contains_forbidden_package_feature(name: str, data: bytes) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    lower = data.lower()
    if b"<!doctype" in lower or b"<!entity" in lower:
        findings.append({"code": "forbidden_xml_declaration", "member": name})
    if b"oleobject" in lower:
        findings.append({"code": "ole_object", "member": name})
    if b"activex" in lower:
        findings.append({"code": "activex", "member": name})

    if name.casefold().endswith(".vml"):
        if b"<script" in lower or b"javascript:" in lower:
            findings.append({"code": "active_vml_content", "member": name})
        try:
            vml_root = ET.fromstring(data)
        except ET.ParseError:
            findings.append({"code": "invalid_vml_xml", "member": name})
            return findings
        for element in vml_root.iter():
            for attribute_name, raw_value in element.attrib.items():
                attribute = _local_xml_name(attribute_name).casefold()
                value = "".join(str(raw_value).split()).casefold()
                if attribute.startswith("on"):
                    findings.append({"code": "active_vml_content", "member": name})
                    return findings
                if attribute in {"src", "href"} and value and not value.startswith("#"):
                    findings.append({"code": "external_vml_reference", "member": name})
                    return findings

    if name.casefold().endswith(".rels"):
        try:
            root = ET.fromstring(data)
        except ET.ParseError:
            findings.append({"code": "invalid_relationships_xml", "member": name})
            return findings
        for element in root.iter():
            if _local_xml_name(element.tag).casefold() != "relationship":
                continue
            for attribute_name, value in element.attrib.items():
                if _local_xml_name(attribute_name).casefold() != "targetmode":
                    continue
                if "".join(value.split()).casefold() == "external":
                    findings.append({"code": "external_relationship", "member": name})
                    return findings
    return findings


def _svg_contains_forbidden_feature(name: str, data: bytes) -> list[dict[str, str]]:
    """Reject active or externally-referencing SVG while allowing inert SVG."""
    findings: list[dict[str, str]] = []
    lower = data.lower()
    if b"<!doctype" in lower or b"<!entity" in lower:
        findings.append({"code": "forbidden_svg_declaration", "member": name})
    if b"javascript:" in lower or b"@import" in lower:
        findings.append({"code": "active_svg_content", "member": name})
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        findings.append({"code": "invalid_svg_xml", "member": name})
        return findings
    forbidden_tags = {"script", "foreignobject", "iframe", "object", "embed", "audio", "video"}
    for element in root.iter():
        tag = _local_xml_name(element.tag).casefold()
        if tag in forbidden_tags:
            findings.append({"code": "active_svg_content", "member": name})
            break
        for attribute_name, raw_value in element.attrib.items():
            attribute = _local_xml_name(attribute_name).casefold()
            value = "".join(str(raw_value).split()).casefold()
            if attribute.startswith("on"):
                findings.append({"code": "active_svg_content", "member": name})
                break
            if attribute in {"href", "src"}:
                allowed = value.startswith("#") or value.startswith(("data:image/png", "data:image/jpeg", "data:image/webp"))
                if value and not allowed:
                    findings.append({"code": "external_svg_reference", "member": name})
                    break
            if attribute == "style":
                urls = re.findall(r"url\(([^)]+)\)", value)
                if any(not target.strip("'\"").startswith("#") for target in urls):
                    findings.append({"code": "external_svg_reference", "member": name})
                    break
        if tag == "style" and element.text:
            css = "".join(element.text.split()).casefold()
            urls = re.findall(r"url\(([^)]+)\)", css)
            if any(not target.strip("'\"").startswith("#") for target in urls):
                findings.append({"code": "external_svg_reference", "member": name})
                break
    return findings


def _read_member_bounded(archive: zipfile.ZipFile, info: zipfile.ZipInfo, *, limit: int) -> bytes:
    """Read a ZIP member without trusting only its declared uncompressed size."""
    with archive.open(info, "r") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise PPTXSecurityError(
            "unsafe_pptx",
            "PPTX contains an XML member above the hard size limit",
            details=[{"code": "oversized_xml_member", "member": info.filename}],
        )
    return data


def _sha256_open_handle(handle: Any) -> str:
    handle.seek(0)
    digest = hashlib.sha256()
    while chunk := handle.read(1024 * 1024):
        digest.update(chunk)
    handle.seek(0)
    return digest.hexdigest()


def preflight_pptx(path: Path) -> dict[str, Any]:
    candidate = Path(os.path.abspath(os.fspath(path.expanduser())))
    if candidate.suffix.lower() != ".pptx":
        raise PPTXSecurityError("pptx_extension_required", "only .pptx files are accepted", details=str(candidate))
    try:
        input_stat = os.lstat(candidate)
    except FileNotFoundError as exc:
        raise PPTXSecurityError(
            "invalid_pptx_file",
            "PPTX must be an existing regular non-symlink file",
            details=str(candidate),
        ) from exc
    if stat.S_ISLNK(input_stat.st_mode) or not stat.S_ISREG(input_stat.st_mode):
        raise PPTXSecurityError("invalid_pptx_file", "PPTX must be a regular non-symlink file", details=str(candidate))
    resolved = candidate.resolve(strict=True)
    try:
        input_fd = os.open(candidate, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError as exc:
        raise PPTXSecurityError("invalid_pptx_file", f"cannot securely open PPTX: {exc}", details=str(candidate)) from exc
    pinned_handle = os.fdopen(input_fd, "rb", closefd=True)
    opened_stat = os.fstat(pinned_handle.fileno())
    initial_identity = (
        input_stat.st_dev,
        input_stat.st_ino,
        input_stat.st_size,
        input_stat.st_mtime_ns,
        input_stat.st_ctime_ns,
    )
    opened_identity = (
        opened_stat.st_dev,
        opened_stat.st_ino,
        opened_stat.st_size,
        opened_stat.st_mtime_ns,
        opened_stat.st_ctime_ns,
    )
    if opened_identity != initial_identity:
        pinned_handle.close()
        raise PPTXSecurityError("pptx_changed_during_preflight", "PPTX changed before secure inspection")
    initial_sha256 = _sha256_open_handle(pinned_handle)
    if not zipfile.is_zipfile(pinned_handle):
        pinned_handle.close()
        raise PPTXSecurityError("invalid_pptx_zip", "PPTX is not a valid ZIP package", details=str(resolved))
    pinned_handle.seek(0)

    findings: list[dict[str, str]] = []
    names: set[str] = set()
    content_types_data: bytes | None = None
    presentation_data: bytes | None = None
    total = 0
    slide_count = 0
    try:
        with zipfile.ZipFile(pinned_handle, "r") as archive:
            infos = archive.infolist()
            if len(infos) > MAX_MEMBERS:
                raise PPTXSecurityError("too_many_zip_members", "PPTX contains too many ZIP members")
            for info in infos:
                name = info.filename
                if _unsafe_member_name(name):
                    findings.append({"code": "unsafe_zip_path", "member": name})
                    continue
                if name in names:
                    findings.append({"code": "duplicate_zip_member", "member": name})
                names.add(name)
                unix_mode = (info.external_attr >> 16) & 0o170000
                if unix_mode == stat.S_IFLNK:
                    findings.append({"code": "zip_symlink", "member": name})
                if info.flag_bits & 0x1:
                    findings.append({"code": "encrypted_zip_member", "member": name})
                total += info.file_size
                if info.file_size > MAX_MEMBER_BYTES:
                    findings.append({"code": "oversized_zip_member", "member": name})
                if info.compress_size == 0 and info.file_size > 0:
                    findings.append({"code": "suspicious_compression_ratio", "member": name})
                elif info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO:
                    findings.append({"code": "suspicious_compression_ratio", "member": name})
                lower_name = "/" + name.lower().strip("/") + "/"
                if "vbaproject" in lower_name or lower_name.endswith(".bin/") and "vba" in lower_name:
                    findings.append({"code": "macro_payload", "member": name})
                if "/activex/" in lower_name or "/ctrlprops/" in lower_name:
                    findings.append({"code": "activex", "member": name})
                if "/embeddings/" in lower_name or "/externalLinks/".lower() in lower_name:
                    findings.append({"code": "ole_or_external_embedding", "member": name})
                casefold_name = name.casefold()
                is_xml = casefold_name.endswith((".xml", ".rels", ".vml"))
                is_svg = casefold_name.endswith(".svg")
                if is_svg:
                    if info.file_size > MAX_XML_MEMBER_BYTES:
                        findings.append({"code": "oversized_svg_member", "member": name})
                        continue
                    svg_data = _read_member_bounded(archive, info, limit=MAX_XML_MEMBER_BYTES)
                    findings.extend(_svg_contains_forbidden_feature(name, svg_data))
                if is_xml:
                    if info.file_size > MAX_XML_MEMBER_BYTES:
                        findings.append({"code": "oversized_xml_member", "member": name})
                        if name == "[Content_Types].xml":
                            findings.append({"code": "oversized_content_types_xml", "member": name})
                        continue
                    data = _read_member_bounded(archive, info, limit=MAX_XML_MEMBER_BYTES)
                    findings.extend(_xml_contains_forbidden_package_feature(name, data))
                    if name == "[Content_Types].xml":
                        if len(data) > MAX_CONTENT_TYPES_BYTES:
                            findings.append({"code": "oversized_content_types_xml", "member": name})
                        else:
                            content_types_data = data
                    elif name == "ppt/presentation.xml":
                        presentation_data = data
            if total > MAX_TOTAL_BYTES:
                findings.append({"code": "oversized_uncompressed_package", "member": "*"})
            for required in sorted(REQUIRED_MEMBERS - names):
                findings.append({"code": "missing_required_member", "member": required})
            if "[Content_Types].xml" in names:
                if content_types_data is None:
                    content_types_info = archive.getinfo("[Content_Types].xml")
                    if content_types_info.file_size > MAX_CONTENT_TYPES_BYTES:
                        findings.append({"code": "oversized_content_types_xml", "member": "[Content_Types].xml"})
                    else:
                        content_types_data = _read_member_bounded(
                            archive,
                            content_types_info,
                            limit=MAX_CONTENT_TYPES_BYTES,
                        )
                if content_types_data is not None:
                    lower_types = content_types_data.lower()
                    if b"macroenabled" in lower_types or b"vbaproject" in lower_types:
                        findings.append({"code": "macro_content_type", "member": "[Content_Types].xml"})
                    try:
                        ET.fromstring(content_types_data)
                    except ET.ParseError:
                        findings.append({"code": "invalid_content_types_xml", "member": "[Content_Types].xml"})
            slide_count = 0
            if presentation_data is not None:
                try:
                    presentation_root = ET.fromstring(presentation_data)
                    slide_count = sum(
                        1
                        for element in presentation_root.iter()
                        if _local_xml_name(element.tag).casefold() == "sldid"
                    )
                except ET.ParseError:
                    findings.append({"code": "invalid_presentation_xml", "member": "ppt/presentation.xml"})
            if slide_count < 1:
                findings.append({"code": "presentation_has_no_slides", "member": "ppt/presentation.xml"})
    except PPTXSecurityError:
        pinned_handle.close()
        raise
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        pinned_handle.close()
        raise PPTXSecurityError("pptx_read_failed", f"failed to inspect PPTX: {exc}") from exc

    final_sha256 = _sha256_open_handle(pinned_handle)
    final_fd_stat = os.fstat(pinned_handle.fileno())
    try:
        final_path_stat = os.lstat(candidate)
    except FileNotFoundError as exc:
        pinned_handle.close()
        raise PPTXSecurityError("pptx_changed_during_preflight", "PPTX path disappeared during inspection") from exc
    final_fd_identity = (
        final_fd_stat.st_dev,
        final_fd_stat.st_ino,
        final_fd_stat.st_size,
        final_fd_stat.st_mtime_ns,
        final_fd_stat.st_ctime_ns,
    )
    final_path_identity = (
        final_path_stat.st_dev,
        final_path_stat.st_ino,
        final_path_stat.st_size,
        final_path_stat.st_mtime_ns,
        final_path_stat.st_ctime_ns,
    )
    pinned_handle.close()
    if (
        initial_sha256 != final_sha256
        or final_fd_identity != opened_identity
        or final_path_identity != opened_identity
        or stat.S_ISLNK(final_path_stat.st_mode)
        or not stat.S_ISREG(final_path_stat.st_mode)
    ):
        raise PPTXSecurityError("pptx_changed_during_preflight", "PPTX bytes or identity changed during inspection")

    if findings:
        unique = []
        seen: set[tuple[str, str]] = set()
        for item in findings:
            key = (item["code"], item["member"])
            if key not in seen:
                unique.append(item)
                seen.add(key)
        raise PPTXSecurityError("unsafe_pptx", "PPTX contains forbidden or unsafe package features", details=unique)

    return {
        "schema_version": "gorden.pptx_preflight.v1",
        "status": "passed",
        "path": str(resolved),
        "sha256": final_sha256,
        "size_bytes": final_fd_stat.st_size,
        "member_count": len(names),
        "uncompressed_bytes": total,
        "slide_count": slide_count,
        "pages": list(range(1, slide_count + 1)),
        "forbidden_features": [],
    }


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def require_sha256(value: Any, *, field: str) -> str:
    text = str(value or "").lower()
    if not SHA256_RE.fullmatch(text):
        raise CoreError("invalid_sha256", f"{field} must be a lowercase SHA-256 hex digest")
    return text
