#!/usr/bin/env python3
"""Relationship-aware OOXML importer for editable PowerPoint content.

This is a deliberately narrow PoC.  It never edits either input file and it
fails closed when a selected slide/shape depends on an object type the PoC does
not yet understand.

Supported commands:

* ``inspect``       — inspect slide/object XML and relationship requirements.
* ``import-slide``  — import one slide into another deck using its source
  layout/master/theme and preserve the slide XML (including ``p:timing``)
  byte-for-byte.
* ``import-shape``  — import one top-level shape/group/native chart.  Shape ids
  and relationship ids are remapped; image parts and the guarded chart data
  closure (style, colors, embedded ``.xlsx``) are copied recursively.

The implementation uses only the Python standard library plus lxml.  It does
not use python-pptx to assemble packages because python-pptx has no general
cross-deck clone API and does not model arbitrary animation timing trees.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import posixpath
import re
import sys
import tempfile
import zipfile
from collections import Counter, deque
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Iterable, Sequence

from lxml import etree


VERSION = "0.2.0-poc"

P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
C_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
EP_NS = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"

NS = {
    "p": P_NS,
    "a": A_NS,
    "c": C_NS,
    "r": R_NS,
    "rel": REL_NS,
    "ct": CT_NS,
    "ep": EP_NS,
}

REL_BASE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
RT_SLIDE = REL_BASE + "slide"
RT_SLIDE_LAYOUT = REL_BASE + "slideLayout"
RT_SLIDE_MASTER = REL_BASE + "slideMaster"
RT_THEME = REL_BASE + "theme"
RT_THEME_OVERRIDE = REL_BASE + "themeOverride"
RT_IMAGE = REL_BASE + "image"
RT_CHART = REL_BASE + "chart"
RT_PACKAGE = REL_BASE + "package"
RT_CHART_STYLE = "http://schemas.microsoft.com/office/2011/relationships/chartStyle"
RT_CHART_COLOR_STYLE = (
    "http://schemas.microsoft.com/office/2011/relationships/chartColorStyle"
)

CT_SLIDE_LAYOUT = (
    "application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"
)
CT_SLIDE = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
CT_SLIDE_MASTER = (
    "application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"
)
CT_THEME = "application/vnd.openxmlformats-officedocument.theme+xml"
CT_THEME_OVERRIDE = (
    "application/vnd.openxmlformats-officedocument.themeOverride+xml"
)
CT_CHART = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
CT_CHART_STYLE = "application/vnd.ms-office.chartstyle+xml"
CT_CHART_COLOR_STYLE = "application/vnd.ms-office.chartcolorstyle+xml"
CT_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# The whole-slide PoC is intentionally limited to the dependency kinds already
# exercised by the local resource-page fixture.  Extending this list alone is
# not sufficient for charts/SmartArt/OLE because those formats have global or
# nested registries that must also be merged.
SAFE_SLIDE_REL_TYPES = {
    RT_SLIDE_LAYOUT,
    RT_SLIDE_MASTER,
    RT_THEME,
    RT_THEME_OVERRIDE,
    RT_IMAGE,
}

SAFE_CHART_REL_TYPES = {
    RT_PACKAGE,
    RT_CHART_STYLE,
    RT_CHART_COLOR_STYLE,
    RT_IMAGE,
}

SUPPORTED_TOP_LEVEL_SHAPES = {
    f"{{{P_NS}}}sp",
    f"{{{P_NS}}}pic",
    f"{{{P_NS}}}cxnSp",
    f"{{{P_NS}}}grpSp",
    f"{{{P_NS}}}graphicFrame",
}

UNSUPPORTED_PRESENTATION_CONTENT = {
    f"{{{P_NS}}}graphicFrame": "graphicFrame (chart/table/SmartArt)",
    f"{{{P_NS}}}contentPart": "contentPart",
    f"{{{P_NS}}}oleObj": "OLE object",
    f"{{{P_NS}}}control": "ActiveX/control",
}


class ImporterError(RuntimeError):
    """Expected, user-actionable importer failure."""


class UnsupportedFeatureError(ImporterError):
    """Selected content requires an unsupported relationship or object type."""


@dataclass(frozen=True)
class Relationship:
    rid: str
    rel_type: str
    target: str
    target_mode: str | None

    @property
    def external(self) -> bool:
        return self.target_mode == "External"

    @property
    def tail(self) -> str:
        return self.rel_type.rsplit("/", 1)[-1]


@dataclass
class PackageData:
    path: Path
    entries: dict[str, bytes]
    order: list[str]


def _xml(payload: bytes, *, label: str) -> etree._Element:
    try:
        return etree.fromstring(payload)
    except etree.XMLSyntaxError as exc:
        raise ImporterError(f"invalid XML in {label}: {exc}") from exc


def _xml_bytes(root: etree._Element) -> bytes:
    return etree.tostring(
        root,
        encoding="UTF-8",
        xml_declaration=True,
        standalone=True,
    )


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_extension(part: str) -> str:
    """Return an OPC extension, including the special dotfile ``.rels``."""
    if part.endswith(".rels"):
        return "rels"
    return PurePosixPath(part).suffix.lstrip(".").lower()


def load_package(path: Path) -> PackageData:
    path = path.expanduser().resolve()
    if not path.is_file():
        raise ImporterError(f"file does not exist: {path}")
    if path.suffix.lower() != ".pptx":
        raise UnsupportedFeatureError(
            f"PoC accepts .pptx only (macros/signatures are not supported): {path.name}"
        )

    entries: dict[str, bytes] = {}
    order: list[str] = []
    with zipfile.ZipFile(path) as archive:
        names = [info.filename for info in archive.infolist()]
        duplicates = sorted(name for name, count in Counter(names).items() if count > 1)
        if duplicates:
            raise ImporterError(
                "duplicate ZIP entries are not accepted: " + ", ".join(duplicates[:10])
            )
        bad_member = archive.testzip()
        if bad_member is not None:
            raise ImporterError(f"ZIP CRC failure: {bad_member}")
        for info in archive.infolist():
            order.append(info.filename)
            entries[info.filename] = archive.read(info)

    unsafe_parts = sorted(
        name
        for name in entries
        if name.lower().startswith("_xmlsignatures/")
        or name.lower().endswith("/vbaproject.bin")
        or name.lower().endswith("/vbaprojectsignature.bin")
        or name.lower().endswith("/vbadata.xml")
    )
    if unsafe_parts:
        raise UnsupportedFeatureError(
            "signed or VBA-bearing packages are not rewritten by this PoC: "
            + ", ".join(unsafe_parts[:10])
        )

    required = {
        "[Content_Types].xml",
        "_rels/.rels",
        "ppt/presentation.xml",
        "ppt/_rels/presentation.xml.rels",
    }
    missing = sorted(required - entries.keys())
    if missing:
        raise ImporterError(f"not a complete PPTX package; missing: {missing}")
    return PackageData(path=path, entries=entries, order=order)


def rels_path(part: str) -> str:
    if part == "":
        return "_rels/.rels"
    directory, filename = posixpath.split(part)
    return posixpath.join(directory, "_rels", filename + ".rels")


def source_part_for_rels(relationship_part: str) -> str:
    if relationship_part == "_rels/.rels":
        return ""
    directory, filename = posixpath.split(relationship_part)
    if posixpath.basename(directory) != "_rels" or not filename.endswith(".rels"):
        raise ImporterError(f"invalid relationship part path: {relationship_part}")
    source_dir = posixpath.dirname(directory)
    return posixpath.join(source_dir, filename[:-5])


def resolve_target(source_part: str, target: str) -> str:
    if target.startswith("/"):
        return posixpath.normpath(target.lstrip("/"))
    base_dir = posixpath.dirname(source_part)
    return posixpath.normpath(posixpath.join(base_dir, target))


def relative_target(source_part: str, target_part: str) -> str:
    base_dir = posixpath.dirname(source_part) or "."
    return posixpath.relpath(target_part, base_dir)


def relationships(entries: dict[str, bytes], source_part: str) -> list[Relationship]:
    relationship_part = rels_path(source_part)
    payload = entries.get(relationship_part)
    if payload is None:
        return []
    root = _xml(payload, label=relationship_part)
    rows: list[Relationship] = []
    for node in root.findall(f"{{{REL_NS}}}Relationship"):
        rows.append(
            Relationship(
                rid=node.get("Id", ""),
                rel_type=node.get("Type", ""),
                target=node.get("Target", ""),
                target_mode=node.get("TargetMode"),
            )
        )
    return rows


def relationship_map(entries: dict[str, bytes], source_part: str) -> dict[str, Relationship]:
    rows = relationships(entries, source_part)
    duplicate_ids = [rid for rid, count in Counter(row.rid for row in rows).items() if count > 1]
    if duplicate_ids:
        raise ImporterError(
            f"duplicate relationship ids in {rels_path(source_part)}: {duplicate_ids}"
        )
    return {row.rid: row for row in rows}


def presentation_root(entries: dict[str, bytes]) -> etree._Element:
    return _xml(entries["ppt/presentation.xml"], label="ppt/presentation.xml")


def presentation_slide_rows(entries: dict[str, bytes]) -> list[dict[str, str]]:
    root = presentation_root(entries)
    rel_by_id = relationship_map(entries, "ppt/presentation.xml")
    slide_list = root.find("p:sldIdLst", namespaces=NS)
    if slide_list is None:
        return []
    rows: list[dict[str, str]] = []
    for index, node in enumerate(slide_list.findall("p:sldId", namespaces=NS), start=1):
        rid = node.get(f"{{{R_NS}}}id", "")
        rel = rel_by_id.get(rid)
        if rel is None or rel.external or rel.rel_type != RT_SLIDE:
            raise ImporterError(f"presentation slide {index} has invalid relationship {rid}")
        part = resolve_target("ppt/presentation.xml", rel.target)
        if part not in entries:
            raise ImporterError(f"presentation slide {index} is missing part {part}")
        rows.append({"index": str(index), "id": node.get("id", ""), "rid": rid, "part": part})
    return rows


def slide_part_at(entries: dict[str, bytes], slide_number: int) -> str:
    rows = presentation_slide_rows(entries)
    if slide_number < 1 or slide_number > len(rows):
        raise ImporterError(f"slide {slide_number} out of range 1..{len(rows)}")
    return rows[slide_number - 1]["part"]


def slide_size(entries: dict[str, bytes]) -> tuple[int, int]:
    root = presentation_root(entries)
    size = root.find("p:sldSz", namespaces=NS)
    if size is None:
        return 12192000, 6858000
    return int(size.get("cx", "12192000")), int(size.get("cy", "6858000"))


def ensure_same_slide_size(source: PackageData, target: PackageData) -> None:
    source_size = slide_size(source.entries)
    target_size = slide_size(target.entries)
    # PowerPoint/python-pptx can round the canonical 13.333... inch width by one
    # EMU when serialising a 16:9 deck.  One EMU is 1/914400 inch, so accepting
    # only that exact rounding delta preserves the source coordinates without
    # pretending that real slide-size conversion exists.
    if any(
        abs(source_axis - target_axis) > 1
        for source_axis, target_axis in zip(source_size, target_size)
    ):
        raise UnsupportedFeatureError(
            "slide-size conversion is not implemented; "
            f"source={source_size}, target={target_size}"
        )


def canonical_element_hash(element: etree._Element | None) -> str | None:
    if element is None:
        return None
    return _sha256_bytes(etree.tostring(element, method="c14n"))


def slide_timing_hash(entries: dict[str, bytes], slide_part: str) -> str | None:
    root = _xml(entries[slide_part], label=slide_part)
    return canonical_element_hash(root.find("p:timing", namespaces=NS))


def slide_object_counts(entries: dict[str, bytes], slide_part: str) -> dict[str, int]:
    root = _xml(entries[slide_part], label=slide_part)
    result: dict[str, int] = {}
    for local in ("sp", "pic", "cxnSp", "grpSp", "graphicFrame", "contentPart"):
        result[local] = len(root.xpath(f".//p:{local}", namespaces=NS))
    result["cNvPr"] = len(root.xpath(".//p:cNvPr", namespaces=NS))
    result["timingSpTargets"] = len(root.xpath(".//p:timing//p:spTgt", namespaces=NS))
    result["timingNodes"] = len(root.xpath(".//p:timing//p:cTn", namespaces=NS))
    return result


def validate_package(entries: dict[str, bytes]) -> dict[str, int]:
    errors: list[str] = []
    relationship_count = 0
    external_count = 0

    for relationship_part in sorted(name for name in entries if name.endswith(".rels")):
        try:
            source_part = source_part_for_rels(relationship_part)
        except ImporterError as exc:
            errors.append(str(exc))
            continue
        if source_part and source_part not in entries:
            errors.append(f"orphan relationship part {relationship_part}; source missing {source_part}")
            continue
        try:
            root = _xml(entries[relationship_part], label=relationship_part)
        except ImporterError as exc:
            errors.append(str(exc))
            continue
        ids: list[str] = []
        for node in root.findall(f"{{{REL_NS}}}Relationship"):
            relationship_count += 1
            rid = node.get("Id", "")
            ids.append(rid)
            if node.get("TargetMode") == "External":
                external_count += 1
                continue
            target = resolve_target(source_part, node.get("Target", ""))
            if target not in entries:
                errors.append(f"unresolved relationship: {source_part} {rid} -> {target}")
        duplicates = [rid for rid, count in Counter(ids).items() if count > 1]
        if duplicates:
            errors.append(f"duplicate relationship ids in {relationship_part}: {duplicates}")

    content_types = _xml(entries["[Content_Types].xml"], label="[Content_Types].xml")
    defaults = {
        node.get("Extension", "").lower(): node.get("ContentType", "")
        for node in content_types.findall(f"{{{CT_NS}}}Default")
    }
    overrides = {
        node.get("PartName", "").lstrip("/"): node.get("ContentType", "")
        for node in content_types.findall(f"{{{CT_NS}}}Override")
    }
    for part in sorted(entries):
        if part == "[Content_Types].xml" or part.endswith("/"):
            continue
        extension = package_extension(part)
        if part not in overrides and extension not in defaults:
            errors.append(f"no content type for part: {part}")
    for part in overrides:
        if part not in entries:
            errors.append(f"content-type override points to missing part: {part}")

    # Presentation references are checked separately because they are the roots
    # Office uses to enumerate visible slides.
    try:
        slide_rows = presentation_slide_rows(entries)
    except ImporterError as exc:
        errors.append(str(exc))
        slide_rows = []

    # PowerPoint allocates slide-master and slide-layout identifiers from one
    # presentation-wide unsigned-id space.  Duplicates often surface as an
    # Office repair prompt even when generic XML parsers accept the package.
    try:
        presentation = presentation_root(entries)
        presentation_rels = relationship_map(entries, "ppt/presentation.xml")
        master_list = presentation.find("p:sldMasterIdLst", namespaces=NS)
        global_ids: set[int] = set()

        def register_global_id(raw: str, label: str) -> None:
            if not raw.isdigit():
                errors.append(f"non-numeric {label} id: {raw!r}")
                return
            value = int(raw)
            if value < 2147483648 or value > 4294967295:
                errors.append(f"out-of-range {label} id: {value}")
                return
            if value in global_ids:
                errors.append(f"duplicate master/layout id: {value} ({label})")
                return
            global_ids.add(value)

        if master_list is not None:
            for master_node in master_list.findall("p:sldMasterId", namespaces=NS):
                register_global_id(master_node.get("id", ""), "slide master")
                master_rid = master_node.get(f"{{{R_NS}}}id", "")
                master_rel = presentation_rels.get(master_rid)
                if (
                    master_rel is None
                    or master_rel.external
                    or master_rel.rel_type != RT_SLIDE_MASTER
                ):
                    errors.append(
                        f"presentation master has invalid relationship: {master_rid}"
                    )
                    continue
                master_part = resolve_target("ppt/presentation.xml", master_rel.target)
                if master_part not in entries:
                    continue
                master_root = _xml(entries[master_part], label=master_part)
                for layout_node in master_root.findall(
                    "p:sldLayoutIdLst/p:sldLayoutId", namespaces=NS
                ):
                    register_global_id(
                        layout_node.get("id", ""), "slide layout"
                    )
    except ImporterError as exc:
        errors.append(str(exc))

    if errors:
        raise ImporterError("package validation failed:\n" + "\n".join(errors[:50]))
    return {
        "entries": len(entries),
        "relationships": relationship_count,
        "external_relationships": external_count,
        "visible_slides": len(slide_rows),
    }


def ensure_output_is_new(source: Path, target: Path, output: Path) -> Path:
    output = output.expanduser().resolve()
    if output.exists():
        raise ImporterError(f"output already exists; refusing overwrite: {output}")
    if output == source.resolve() or output == target.resolve():
        raise ImporterError("output must differ from both source and target")
    output.parent.mkdir(parents=True, exist_ok=True)
    return output


def write_package(entries: dict[str, bytes], order: Sequence[str], output: Path) -> None:
    written: set[str] = set()
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{output.name}.", suffix=".tmp", dir=output.parent, delete=False
        ) as stream:
            temp_path = Path(stream.name)
        with zipfile.ZipFile(
            temp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
        ) as archive:
            for name in order:
                if name in entries and name not in written:
                    archive.writestr(name, entries[name])
                    written.add(name)
            for name in sorted(entries.keys() - written):
                archive.writestr(name, entries[name])
                written.add(name)
        with zipfile.ZipFile(temp_path) as archive:
            bad_member = archive.testzip()
            if bad_member is not None:
                raise ImporterError(f"output ZIP CRC failure: {bad_member}")
        os.replace(temp_path, output)
        temp_path = None
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def content_type_lookup(entries: dict[str, bytes]) -> tuple[dict[str, str], dict[str, str]]:
    root = _xml(entries["[Content_Types].xml"], label="[Content_Types].xml")
    defaults = {
        node.get("Extension", "").lower(): node.get("ContentType", "")
        for node in root.findall(f"{{{CT_NS}}}Default")
    }
    overrides = {
        node.get("PartName", "").lstrip("/"): node.get("ContentType", "")
        for node in root.findall(f"{{{CT_NS}}}Override")
    }
    return defaults, overrides


def part_content_type(entries: dict[str, bytes], part: str) -> str:
    defaults, overrides = content_type_lookup(entries)
    content_type = overrides.get(part) or defaults.get(package_extension(part))
    if not content_type:
        raise ImporterError(f"source has no content type for {part}")
    return content_type


def merge_content_types(
    source_entries: dict[str, bytes],
    target_entries: dict[str, bytes],
    part_mapping: dict[str, str],
) -> None:
    source_defaults, source_overrides = content_type_lookup(source_entries)
    target_root = _xml(target_entries["[Content_Types].xml"], label="[Content_Types].xml")
    target_defaults = {
        node.get("Extension", "").lower(): node
        for node in target_root.findall(f"{{{CT_NS}}}Default")
    }
    target_overrides = {
        node.get("PartName", "").lstrip("/"): node
        for node in target_root.findall(f"{{{CT_NS}}}Override")
    }

    for source_part, target_part in sorted(part_mapping.items()):
        if source_part in source_overrides:
            content_type = source_overrides[source_part]
            existing = target_overrides.get(target_part)
            if existing is not None:
                if existing.get("ContentType") != content_type:
                    raise ImporterError(
                        f"content type conflict for {target_part}: "
                        f"{existing.get('ContentType')} != {content_type}"
                    )
                continue
            node = etree.SubElement(target_root, f"{{{CT_NS}}}Override")
            node.set("PartName", "/" + target_part)
            node.set("ContentType", content_type)
            target_overrides[target_part] = node
            continue

        extension = package_extension(source_part)
        content_type = source_defaults.get(extension)
        if not content_type:
            raise ImporterError(f"source has no content type for {source_part}")
        existing_default = target_defaults.get(extension)
        if existing_default is not None:
            if existing_default.get("ContentType") != content_type:
                raise ImporterError(
                    f"default content type conflict for .{extension}: "
                    f"{existing_default.get('ContentType')} != {content_type}"
                )
            continue
        node = etree.SubElement(target_root, f"{{{CT_NS}}}Default")
        node.set("Extension", extension)
        node.set("ContentType", content_type)
        target_defaults[extension] = node

    target_entries["[Content_Types].xml"] = _xml_bytes(target_root)


def allocate_numeric_part(
    directory: str,
    prefix: str,
    extension: str,
    occupied: set[str],
) -> str:
    pattern = re.compile(
        rf"^{re.escape(directory)}/{re.escape(prefix)}(\d+){re.escape(extension)}$"
    )
    numbers = [int(match.group(1)) for name in occupied if (match := pattern.match(name))]
    candidate_number = max(numbers, default=0) + 1
    while True:
        candidate = f"{directory}/{prefix}{candidate_number}{extension}"
        if candidate not in occupied:
            occupied.add(candidate)
            return candidate
        candidate_number += 1


def allocate_part_like(source_part: str, occupied: set[str]) -> str:
    directory = posixpath.dirname(source_part)
    suffix = PurePosixPath(source_part).suffix.lower()
    if directory == "ppt/slides":
        return allocate_numeric_part(directory, "slide", ".xml", occupied)
    if directory == "ppt/slideLayouts":
        return allocate_numeric_part(directory, "slideLayout", ".xml", occupied)
    if directory == "ppt/slideMasters":
        return allocate_numeric_part(directory, "slideMaster", ".xml", occupied)
    if directory == "ppt/theme":
        basename = posixpath.basename(source_part)
        if basename.startswith("themeOverride"):
            return allocate_numeric_part(directory, "themeOverride", ".xml", occupied)
        if basename.startswith("theme"):
            return allocate_numeric_part(directory, "theme", ".xml", occupied)
        raise UnsupportedFeatureError(
            f"unsupported theme dependency filename: {source_part}"
        )
    if directory == "ppt/media":
        return allocate_numeric_part(directory, "importedMedia", suffix, occupied)
    if directory == "ppt/charts":
        basename = posixpath.basename(source_part)
        if basename.startswith("chart"):
            return allocate_numeric_part(directory, "chart", ".xml", occupied)
        if basename.startswith("style"):
            return allocate_numeric_part(directory, "style", ".xml", occupied)
        if basename.startswith("colors"):
            return allocate_numeric_part(directory, "colors", ".xml", occupied)
        raise UnsupportedFeatureError(
            f"unsupported chart dependency filename: {source_part}"
        )
    if directory == "ppt/embeddings":
        if suffix != ".xlsx":
            raise UnsupportedFeatureError(
                f"only embedded .xlsx workbooks are supported: {source_part}"
            )
        return allocate_numeric_part(directory, "importedWorkbook", suffix, occupied)
    raise UnsupportedFeatureError(
        f"part allocator does not support dependency path: {source_part}"
    )


def validate_slide_dependency_target(
    entries: dict[str, bytes], rel: Relationship, target: str
) -> None:
    content_type = part_content_type(entries, target)
    if rel.rel_type == RT_SLIDE_LAYOUT:
        expected_path = bool(
            re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", target)
        )
        expected_type = CT_SLIDE_LAYOUT
    elif rel.rel_type == RT_SLIDE_MASTER:
        expected_path = bool(
            re.fullmatch(r"ppt/slideMasters/slideMaster\d+\.xml", target)
        )
        expected_type = CT_SLIDE_MASTER
    elif rel.rel_type == RT_THEME:
        expected_path = bool(re.fullmatch(r"ppt/theme/theme\d+\.xml", target))
        expected_type = CT_THEME
    elif rel.rel_type == RT_THEME_OVERRIDE:
        expected_path = bool(
            re.fullmatch(r"ppt/theme/themeOverride\d+\.xml", target)
        )
        expected_type = CT_THEME_OVERRIDE
    elif rel.rel_type == RT_IMAGE:
        expected_path = target.startswith("ppt/media/")
        expected_type = None
    else:
        raise UnsupportedFeatureError(
            f"unsupported slide relationship type: {rel.rel_type}"
        )
    if not expected_path:
        raise UnsupportedFeatureError(
            f"{rel.tail} relationship has unexpected target path: {target}"
        )
    if expected_type is None:
        if not content_type.startswith("image/"):
            raise UnsupportedFeatureError(
                f"image relationship target has non-image content type: "
                f"{target} ({content_type})"
            )
    elif content_type != expected_type:
        raise UnsupportedFeatureError(
            f"{rel.tail} relationship target has unexpected content type: "
            f"{target} ({content_type})"
        )


def collect_safe_slide_closure(
    entries: dict[str, bytes], root_slide_part: str
) -> tuple[set[str], list[dict[str, str]]]:
    if part_content_type(entries, root_slide_part) != CT_SLIDE:
        raise UnsupportedFeatureError(
            f"selected slide has unexpected content type: {root_slide_part}"
        )
    closure = {root_slide_part}
    queue: deque[str] = deque([root_slide_part])
    edges: list[dict[str, str]] = []
    while queue:
        source_part = queue.popleft()
        for rel in relationships(entries, source_part):
            if rel.external:
                raise UnsupportedFeatureError(
                    f"external relationship is not supported: {source_part} {rel.rid} "
                    f"({rel.tail}) -> {rel.target}"
                )
            if rel.rel_type not in SAFE_SLIDE_REL_TYPES:
                raise UnsupportedFeatureError(
                    f"unsupported relationship: {source_part} {rel.rid} "
                    f"({rel.tail}) -> {rel.target}"
                )
            target = resolve_target(source_part, rel.target)
            if target not in entries:
                raise ImporterError(
                    f"source relationship is unresolved: {source_part} {rel.rid} -> {target}"
                )
            validate_slide_dependency_target(entries, rel, target)
            edges.append(
                {
                    "source": source_part,
                    "rid": rel.rid,
                    "type": rel.tail,
                    "target": target,
                }
            )
            if target not in closure:
                closure.add(target)
                queue.append(target)
    return closure, edges


def validate_chart_dependency_target(
    entries: dict[str, bytes], rel: Relationship, target: str
) -> None:
    """Fail closed unless a chart edge lands in the expected OPC subtree."""
    content_type = part_content_type(entries, target)
    if rel.rel_type == RT_PACKAGE:
        if not target.startswith("ppt/embeddings/") or not target.lower().endswith(
            ".xlsx"
        ):
            raise UnsupportedFeatureError(
                f"chart package relationship is not an embedded .xlsx workbook: {target}"
            )
        if content_type != CT_XLSX:
            raise UnsupportedFeatureError(
                f"embedded workbook has unexpected content type: "
                f"{target} ({content_type})"
            )
        return
    if rel.rel_type == RT_CHART_STYLE:
        if not re.fullmatch(r"ppt/charts/style\d+\.xml", target):
            raise UnsupportedFeatureError(
                f"chart style relationship has unexpected target: {target}"
            )
        if content_type != CT_CHART_STYLE:
            raise UnsupportedFeatureError(
                f"chart style has unexpected content type: {target} ({content_type})"
            )
        return
    if rel.rel_type == RT_CHART_COLOR_STYLE:
        if not re.fullmatch(r"ppt/charts/colors\d+\.xml", target):
            raise UnsupportedFeatureError(
                f"chart color-style relationship has unexpected target: {target}"
            )
        if content_type != CT_CHART_COLOR_STYLE:
            raise UnsupportedFeatureError(
                f"chart color-style has unexpected content type: "
                f"{target} ({content_type})"
            )
        return
    if rel.rel_type == RT_IMAGE:
        if not target.startswith("ppt/media/"):
            raise UnsupportedFeatureError(
                f"chart image relationship has unexpected target: {target}"
            )
        if not content_type.startswith("image/"):
            raise UnsupportedFeatureError(
                f"chart image has non-image content type: {target} ({content_type})"
            )
        return
    raise UnsupportedFeatureError(
        f"unsupported chart relationship type: {rel.rel_type}"
    )


def collect_safe_chart_closure(
    entries: dict[str, bytes], root_chart_part: str
) -> tuple[set[str], list[dict[str, str]]]:
    if not re.fullmatch(r"ppt/charts/chart\d+\.xml", root_chart_part):
        raise UnsupportedFeatureError(
            f"chart relationship has unexpected target: {root_chart_part}"
        )
    if part_content_type(entries, root_chart_part) != CT_CHART:
        raise UnsupportedFeatureError(
            f"chart has unexpected content type: {root_chart_part}"
        )
    closure = {root_chart_part}
    queue: deque[str] = deque([root_chart_part])
    edges: list[dict[str, str]] = []
    while queue:
        source_part = queue.popleft()
        source_rels = relationships(entries, source_part)
        # Only the chart XML itself may own package/style/color/image edges in
        # this PoC.  Nested outer-package relationships require a broader
        # importer and are rejected rather than copied speculatively.
        if source_part != root_chart_part and source_rels:
            raise UnsupportedFeatureError(
                f"nested chart dependency relationships are not supported: {source_part}"
            )
        for rel in source_rels:
            if rel.external:
                raise UnsupportedFeatureError(
                    f"external chart relationship is not supported: "
                    f"{source_part} {rel.rid} ({rel.tail}) -> {rel.target}"
                )
            if rel.rel_type not in SAFE_CHART_REL_TYPES:
                raise UnsupportedFeatureError(
                    f"unsupported chart relationship: {source_part} {rel.rid} "
                    f"({rel.tail}) -> {rel.target}"
                )
            target = resolve_target(source_part, rel.target)
            if target not in entries:
                raise ImporterError(
                    f"source chart relationship is unresolved: "
                    f"{source_part} {rel.rid} -> {target}"
                )
            validate_chart_dependency_target(entries, rel, target)
            edges.append(
                {
                    "source": source_part,
                    "rid": rel.rid,
                    "type": rel.tail,
                    "target": target,
                }
            )
            if target not in closure:
                closure.add(target)
                queue.append(target)
    return closure, edges


def ensure_no_unsupported_xml_objects(entries: dict[str, bytes], parts: Iterable[str]) -> None:
    for part in parts:
        if not part.endswith(".xml"):
            continue
        if not part.startswith(("ppt/slides/", "ppt/slideLayouts/", "ppt/slideMasters/")):
            continue
        root = _xml(entries[part], label=part)
        for tag, label in UNSUPPORTED_PRESENTATION_CONTENT.items():
            if root.find(f".//{tag}") is not None:
                raise UnsupportedFeatureError(f"{part} contains unsupported {label}")


def ensure_no_embedded_font_registry(entries: dict[str, bytes]) -> None:
    root = presentation_root(entries)
    font_list = root.find("p:embeddedFontLst", namespaces=NS)
    if font_list is not None and len(font_list):
        raise UnsupportedFeatureError(
            "source presentation embeds fonts; embedded-font registry import is not implemented"
        )


def clone_relationship_graph(
    source_entries: dict[str, bytes],
    target_entries: dict[str, bytes],
    target_order: list[str],
    closure: set[str],
    root_part: str,
) -> tuple[dict[str, str], list[str]]:
    occupied = set(target_entries)
    mapped_root = allocate_part_like(root_part, occupied)
    mapping = {root_part: mapped_root}
    for source_part in sorted(closure - {root_part}):
        mapping[source_part] = allocate_part_like(source_part, occupied)

    added: list[str] = []
    for source_part, target_part in mapping.items():
        target_entries[target_part] = source_entries[source_part]
        target_order.append(target_part)
        added.append(target_part)

    for source_part, target_part in mapping.items():
        source_rels_path = rels_path(source_part)
        if source_rels_path not in source_entries:
            continue
        rel_root = _xml(source_entries[source_rels_path], label=source_rels_path)
        for node in rel_root.findall(f"{{{REL_NS}}}Relationship"):
            if node.get("TargetMode") == "External":
                raise UnsupportedFeatureError(
                    f"external relationship reached during clone: {source_part} {node.get('Id')}"
                )
            source_target = resolve_target(source_part, node.get("Target", ""))
            target_target = mapping.get(source_target)
            if target_target is None:
                raise ImporterError(
                    f"dependency not in clone mapping: {source_part} -> {source_target}"
                )
            node.set("Target", relative_target(target_part, target_target))
        target_rels_path = rels_path(target_part)
        target_entries[target_rels_path] = _xml_bytes(rel_root)
        target_order.append(target_rels_path)
        added.append(target_rels_path)

    merge_content_types(source_entries, target_entries, mapping)
    return mapping, added


def next_rid(rel_root: etree._Element) -> str:
    used = {node.get("Id", "") for node in rel_root.findall(f"{{{REL_NS}}}Relationship")}
    number = 1
    while f"rId{number}" in used:
        number += 1
    return f"rId{number}"


def next_unsigned_id(nodes: Iterable[etree._Element], lower: int, upper: int) -> int:
    used: set[int] = set()
    for node in nodes:
        try:
            used.add(int(node.get("id", "")))
        except ValueError:
            continue
    candidate = max([value for value in used if lower <= value <= upper], default=lower - 1) + 1
    if candidate < lower:
        candidate = lower
    while candidate in used and candidate <= upper:
        candidate += 1
    if candidate > upper:
        candidate = lower
        while candidate in used and candidate <= upper:
            candidate += 1
    if candidate > upper:
        raise ImporterError(f"no free id in range {lower}..{upper}")
    return candidate


def next_unsigned_from_used(used: set[int], lower: int, upper: int) -> int:
    candidate = max([value for value in used if lower <= value <= upper], default=lower - 1) + 1
    if candidate > upper:
        candidate = lower
        while candidate in used and candidate <= upper:
            candidate += 1
    if candidate > upper:
        raise ImporterError(f"no free id in range {lower}..{upper}")
    used.add(candidate)
    return candidate


def ensure_presentation_list(
    root: etree._Element, local_name: str, before_names: set[str]
) -> etree._Element:
    existing = root.find(f"p:{local_name}", namespaces=NS)
    if existing is not None:
        return existing
    node = etree.Element(f"{{{P_NS}}}{local_name}")
    insert_at = len(root)
    for index, child in enumerate(root):
        if etree.QName(child).localname in before_names:
            insert_at = index
            break
    root.insert(insert_at, node)
    return node


def append_presentation_relationship(
    rel_root: etree._Element, rel_type: str, target_part: str
) -> str:
    rid = next_rid(rel_root)
    node = etree.SubElement(rel_root, f"{{{REL_NS}}}Relationship")
    node.set("Id", rid)
    node.set("Type", rel_type)
    node.set("Target", relative_target("ppt/presentation.xml", target_part))
    return rid


def attach_imported_masters_and_slide(
    entries: dict[str, bytes],
    mapping: dict[str, str],
    imported_source_slide: str,
    after_slide: int | None,
) -> dict[str, object]:
    presentation = presentation_root(entries)
    presentation_rels = _xml(
        entries["ppt/_rels/presentation.xml.rels"],
        label="ppt/_rels/presentation.xml.rels",
    )

    master_list = ensure_presentation_list(
        presentation,
        "sldMasterIdLst",
        {"notesMasterIdLst", "handoutMasterIdLst", "sldIdLst", "sldSz"},
    )
    source_master_parts = sorted(
        part
        for part in mapping
        if part.startswith("ppt/slideMasters/") and part.endswith(".xml")
    )
    imported_master_targets = {mapping[part] for part in source_master_parts}
    used_master_layout_ids: set[int] = set()

    def register_existing_global_id(raw: str, label: str) -> None:
        if not raw.isdigit():
            raise UnsupportedFeatureError(f"non-numeric {label} id: {raw!r}")
        value = int(raw)
        if value < 2147483648 or value > 4294967295:
            raise UnsupportedFeatureError(f"out-of-range {label} id: {value}")
        if value in used_master_layout_ids:
            raise UnsupportedFeatureError(
                f"duplicate existing master/layout id: {value} ({label})"
            )
        used_master_layout_ids.add(value)

    for node in master_list.findall("p:sldMasterId", namespaces=NS):
        register_existing_global_id(node.get("id", ""), "slide master")
    existing_master_parts = sorted(
        part
        for part in entries
        if re.fullmatch(r"ppt/slideMasters/slideMaster\d+\.xml", part)
        and part not in imported_master_targets
    )
    for master_part in existing_master_parts:
        master_root = _xml(entries[master_part], label=master_part)
        for node in master_root.findall(
            "p:sldLayoutIdLst/p:sldLayoutId", namespaces=NS
        ):
            register_existing_global_id(node.get("id", ""), "slide layout")

    imported_master_rows: list[dict[str, object]] = []
    for source_master in source_master_parts:
        target_master = mapping[source_master]
        rid = append_presentation_relationship(presentation_rels, RT_SLIDE_MASTER, target_master)
        master_id = next_unsigned_from_used(
            used_master_layout_ids,
            lower=2147483648,
            upper=4294967295,
        )
        imported_master_root = _xml(entries[target_master], label=target_master)
        layout_id_mapping: dict[str, int] = {}
        for layout_node in imported_master_root.findall(
            "p:sldLayoutIdLst/p:sldLayoutId", namespaces=NS
        ):
            old_id = layout_node.get("id", "")
            if not old_id.isdigit():
                raise UnsupportedFeatureError(
                    f"non-numeric imported slide layout id: {old_id!r}"
                )
            if old_id in layout_id_mapping:
                raise UnsupportedFeatureError(
                    f"duplicate imported slide layout id: {old_id}"
                )
            new_id = next_unsigned_from_used(
                used_master_layout_ids,
                lower=2147483648,
                upper=4294967295,
            )
            layout_node.set("id", str(new_id))
            layout_id_mapping[old_id] = new_id
        entries[target_master] = _xml_bytes(imported_master_root)
        node = etree.SubElement(master_list, f"{{{P_NS}}}sldMasterId")
        node.set("id", str(master_id))
        node.set(f"{{{R_NS}}}id", rid)
        imported_master_rows.append(
            {
                "source": source_master,
                "target": target_master,
                "id": master_id,
                "rid": rid,
                "layout_id_mapping": layout_id_mapping,
            }
        )

    slide_list = ensure_presentation_list(
        presentation,
        "sldIdLst",
        {"sldSz", "notesSz", "smartTags", "embeddedFontLst", "custShowLst", "extLst"},
    )
    existing_slide_count = len(slide_list.findall("p:sldId", namespaces=NS))
    if after_slide is None:
        insert_at = existing_slide_count
    else:
        if after_slide < 0 or after_slide > existing_slide_count:
            raise ImporterError(
                f"--after-slide must be 0..{existing_slide_count}, got {after_slide}"
            )
        insert_at = after_slide

    target_slide = mapping[imported_source_slide]
    slide_rid = append_presentation_relationship(presentation_rels, RT_SLIDE, target_slide)
    slide_id = next_unsigned_id(
        slide_list.findall("p:sldId", namespaces=NS), lower=256, upper=2147483647
    )
    slide_node = etree.Element(f"{{{P_NS}}}sldId")
    slide_node.set("id", str(slide_id))
    slide_node.set(f"{{{R_NS}}}id", slide_rid)
    slide_list.insert(insert_at, slide_node)

    entries["ppt/presentation.xml"] = _xml_bytes(presentation)
    entries["ppt/_rels/presentation.xml.rels"] = _xml_bytes(presentation_rels)
    update_app_slide_count(entries, existing_slide_count + 1)
    return {
        "slide": {"target": target_slide, "id": slide_id, "rid": slide_rid},
        "masters": imported_master_rows,
        "insert_position": insert_at + 1,
    }


def update_app_slide_count(entries: dict[str, bytes], slide_count: int) -> None:
    part = "docProps/app.xml"
    if part not in entries:
        return
    root = _xml(entries[part], label=part)
    slides = root.find(f"{{{EP_NS}}}Slides")
    if slides is not None:
        slides.text = str(slide_count)
        entries[part] = _xml_bytes(root)


def imported_shape_references(shape: etree._Element) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for node in shape.iter():
        for attr_name, value in node.attrib.items():
            qname = etree.QName(attr_name)
            if qname.namespace == R_NS and qname.localname in {"embed", "link", "id"}:
                if value and value not in seen:
                    result.append(value)
                    seen.add(value)
    return result


def top_level_shape_cnvpr(shape: etree._Element) -> etree._Element | None:
    paths = {
        f"{{{P_NS}}}sp": "p:nvSpPr/p:cNvPr",
        f"{{{P_NS}}}pic": "p:nvPicPr/p:cNvPr",
        f"{{{P_NS}}}cxnSp": "p:nvCxnSpPr/p:cNvPr",
        f"{{{P_NS}}}grpSp": "p:nvGrpSpPr/p:cNvPr",
        f"{{{P_NS}}}graphicFrame": "p:nvGraphicFramePr/p:cNvPr",
        f"{{{P_NS}}}contentPart": "p:nvContentPartPr/p:cNvPr",
    }
    path = paths.get(shape.tag)
    return shape.find(path, namespaces=NS) if path else None


def find_top_level_shape(
    entries: dict[str, bytes], slide_part: str, shape_id: int
) -> tuple[etree._Element, etree._Element, etree._Element]:
    slide_root = _xml(entries[slide_part], label=slide_part)
    shape_tree = slide_root.find("p:cSld/p:spTree", namespaces=NS)
    if shape_tree is None:
        raise ImporterError(f"slide has no shape tree: {slide_part}")
    nested_match = False
    for child in shape_tree:
        cnv = top_level_shape_cnvpr(child)
        if cnv is not None and cnv.get("id") == str(shape_id):
            return slide_root, shape_tree, child
        if child.xpath(f".//p:cNvPr[@id='{shape_id}']", namespaces=NS):
            nested_match = True
    if nested_match:
        raise UnsupportedFeatureError(
            f"shape {shape_id} is nested inside a group; import its top-level group instead"
        )
    raise ImporterError(f"top-level shape id {shape_id} not found on {slide_part}")


def unsupported_shape_reason(shape: etree._Element, rels: dict[str, Relationship]) -> str | None:
    if shape.tag not in SUPPORTED_TOP_LEVEL_SHAPES:
        return f"top-level {etree.QName(shape).localname} is not supported"
    if shape.tag == f"{{{P_NS}}}graphicFrame":
        graphic_data = shape.find("a:graphic/a:graphicData", namespaces=NS)
        if graphic_data is None or graphic_data.get("uri") != C_NS:
            return "graphicFrame is not a native DrawingML chart"
        chart_nodes = graphic_data.findall("c:chart", namespaces=NS)
        if len(chart_nodes) != 1:
            return "graphicFrame must contain exactly one native chart reference"
        chart_rid = chart_nodes[0].get(f"{{{R_NS}}}id", "")
        if not chart_rid:
            return "native chart reference has no relationship id"
        refs = imported_shape_references(shape)
        if refs != [chart_rid]:
            return "native chart frame contains additional relationship references"
        rel = rels.get(chart_rid)
        if rel is None:
            return f"references missing chart relationship {chart_rid}"
        if rel.external:
            return f"references external chart relationship {chart_rid}"
        if rel.rel_type != RT_CHART:
            return f"chart reference uses unsupported {rel.tail} relationship {chart_rid}"
        return None
    for tag, label in UNSUPPORTED_PRESENTATION_CONTENT.items():
        if shape.find(f".//{tag}") is not None:
            return f"contains unsupported {label}"
    for rid in imported_shape_references(shape):
        rel = rels.get(rid)
        if rel is None:
            return f"references missing relationship {rid}"
        if rel.external:
            return f"references external {rel.tail} relationship {rid}"
        if rel.rel_type != RT_IMAGE:
            return f"references unsupported {rel.tail} relationship {rid}"
        target = resolve_target("ppt/slides/placeholder.xml", rel.target)
        # The exact source path is not known here; the path-prefix check is done
        # during import when it can resolve against the actual slide part.
        _ = target
    return None


def next_shape_id(existing: set[int]) -> int:
    candidate = max(existing, default=1) + 1
    while candidate in existing:
        candidate += 1
    if candidate > 4294967295:
        raise ImporterError("no free shape id")
    existing.add(candidate)
    return candidate


def remap_shape_ids(clone: etree._Element, target_slide_root: etree._Element) -> dict[int, int]:
    target_ids = {
        int(value)
        for value in target_slide_root.xpath(".//p:cNvPr/@id", namespaces=NS)
        if str(value).isdigit()
    }
    source_nodes = clone.xpath(".//p:cNvPr", namespaces=NS)
    source_ids: list[int] = []
    for node in source_nodes:
        raw = node.get("id", "")
        if not raw.isdigit():
            raise UnsupportedFeatureError(f"non-numeric shape id in source subtree: {raw!r}")
        source_ids.append(int(raw))
    if len(source_ids) != len(set(source_ids)):
        raise UnsupportedFeatureError("source subtree contains duplicate shape ids")

    mapping: dict[int, int] = {}
    for old_id in source_ids:
        mapping[old_id] = next_shape_id(target_ids)
    for node in source_nodes:
        old_id = int(node.get("id", "0"))
        node.set("id", str(mapping[old_id]))

    for connector in clone.xpath(".//a:stCxn | .//a:endCxn", namespaces=NS):
        raw = connector.get("id", "")
        if not raw.isdigit():
            raise UnsupportedFeatureError(
                f"connector has non-numeric shape reference: {raw!r}"
            )
        old_id = int(raw)
        if old_id not in mapping:
            raise UnsupportedFeatureError(
                f"connector references shape {old_id} outside selected subtree"
            )
        connector.set("id", str(mapping[old_id]))

    for node in clone.iter():
        for attr_name, raw in list(node.attrib.items()):
            if etree.QName(attr_name).localname != "spid":
                continue
            if not raw.isdigit():
                raise UnsupportedFeatureError(
                    f"shape subtree has non-numeric spid reference: {raw!r}"
                )
            old_id = int(raw)
            if old_id not in mapping:
                raise UnsupportedFeatureError(
                    f"shape subtree references spid {old_id} outside selected subtree"
                )
            node.set(attr_name, str(mapping[old_id]))
    return mapping


def add_relationship(
    rel_root: etree._Element,
    rel_type: str,
    target: str,
) -> str:
    rid = next_rid(rel_root)
    node = etree.SubElement(rel_root, f"{{{REL_NS}}}Relationship")
    node.set("Id", rid)
    node.set("Type", rel_type)
    node.set("Target", target)
    return rid


def ensure_slide_relationship_root(entries: dict[str, bytes], slide_part: str) -> etree._Element:
    part = rels_path(slide_part)
    if part in entries:
        return _xml(entries[part], label=part)
    return etree.Element(f"{{{REL_NS}}}Relationships", nsmap={None: REL_NS})


def rewrite_relationship_attributes(shape: etree._Element, rid_mapping: dict[str, str]) -> None:
    for node in shape.iter():
        for attr_name, value in list(node.attrib.items()):
            qname = etree.QName(attr_name)
            if qname.namespace != R_NS or qname.localname not in {"embed", "link", "id"}:
                continue
            if value not in rid_mapping:
                raise UnsupportedFeatureError(
                    f"relationship attribute {qname.localname}={value} was not remapped"
                )
            node.set(attr_name, rid_mapping[value])


def append_shape_before_extlst(shape_tree: etree._Element, shape: etree._Element) -> None:
    for index, child in enumerate(shape_tree):
        if etree.QName(child).localname == "extLst":
            shape_tree.insert(index, shape)
            return
    shape_tree.append(shape)


def shape_descriptor(
    entries: dict[str, bytes], slide_part: str, shape: etree._Element
) -> dict[str, object]:
    cnv = top_level_shape_cnvpr(shape)
    shape_id = int(cnv.get("id", "0")) if cnv is not None else 0
    rels = relationship_map(entries, slide_part)
    refs = imported_shape_references(shape)
    ref_rows: list[dict[str, object]] = []
    for rid in refs:
        rel = rels.get(rid)
        ref_rows.append(
            {
                "rid": rid,
                "type": rel.tail if rel else None,
                "external": rel.external if rel else None,
                "target": rel.target if rel else None,
            }
        )
    reason = unsupported_shape_reason(shape, rels)
    return {
        "shape_id": shape_id,
        "name": cnv.get("name", "") if cnv is not None else "",
        "kind": etree.QName(shape).localname,
        "descendant_objects": len(shape.xpath(".//p:cNvPr", namespaces=NS)),
        "picture_objects": len(shape.xpath(".//p:pic", namespaces=NS)),
        "relationship_references": ref_rows,
        "import_shape_supported": reason is None,
        "unsupported_reason": reason,
    }


def cmd_inspect(args: argparse.Namespace) -> int:
    package = load_package(args.source)
    validation = validate_package(package.entries)
    rows = presentation_slide_rows(package.entries)
    result: dict[str, object] = {
        "tool_version": VERSION,
        "command": "inspect",
        "source": str(package.path),
        "size_bytes": package.path.stat().st_size,
        "sha256": sha256_file(package.path),
        "slide_size_emu": list(slide_size(package.entries)),
        "slide_count": len(rows),
        "package_validation": validation,
    }
    if args.slide is not None:
        slide_part = slide_part_at(package.entries, args.slide)
        slide_root = _xml(package.entries[slide_part], label=slide_part)
        rel_rows = relationships(package.entries, slide_part)
        shape_tree = slide_root.find("p:cSld/p:spTree", namespaces=NS)
        shapes = [] if shape_tree is None else [
            shape_descriptor(package.entries, slide_part, child)
            for child in shape_tree
            if top_level_shape_cnvpr(child) is not None
        ]
        slide_result: dict[str, object] = {
            "slide_number": args.slide,
            "part": slide_part,
            "hidden": slide_root.get("show") in {"0", "false", "False"},
            "object_counts": slide_object_counts(package.entries, slide_part),
            "timing_c14n_sha256": slide_timing_hash(package.entries, slide_part),
            "relationships": [
                {
                    "rid": row.rid,
                    "type": row.tail,
                    "target": row.target,
                    "external": row.external,
                    "safe_for_slide_poc": (
                        not row.external and row.rel_type in SAFE_SLIDE_REL_TYPES
                    ),
                }
                for row in rel_rows
            ],
            "top_level_shapes": shapes,
        }
        if args.shape_id is not None:
            _root, _tree, shape = find_top_level_shape(
                package.entries, slide_part, args.shape_id
            )
            slide_result["selected_shape"] = shape_descriptor(
                package.entries, slide_part, shape
            )
        result["slide"] = slide_result
    elif args.shape_id is not None:
        raise ImporterError("--shape-id requires --slide")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_import_slide(args: argparse.Namespace) -> int:
    if args.theme != "keep-source" or args.timing != "exact":
        raise UnsupportedFeatureError(
            "PoC import-slide supports only --theme keep-source --timing exact"
        )
    source = load_package(args.source)
    target = load_package(args.target)
    if source.path == target.path:
        raise ImporterError("source and target must be different decks")
    output = ensure_output_is_new(source.path, target.path, args.output)
    source_validation = validate_package(source.entries)
    target_validation = validate_package(target.entries)
    ensure_same_slide_size(source, target)
    ensure_no_embedded_font_registry(source.entries)

    source_slide = slide_part_at(source.entries, args.slide)
    closure, edges = collect_safe_slide_closure(source.entries, source_slide)
    ensure_no_unsupported_xml_objects(source.entries, closure)
    source_timing_hash = slide_timing_hash(source.entries, source_slide)
    source_counts = slide_object_counts(source.entries, source_slide)

    output_entries = dict(target.entries)
    output_order = list(target.order)
    mapping, added = clone_relationship_graph(
        source.entries,
        output_entries,
        output_order,
        closure,
        source_slide,
    )
    attachment = attach_imported_masters_and_slide(
        output_entries, mapping, source_slide, args.after_slide
    )
    imported_slide = mapping[source_slide]
    imported_timing_hash = slide_timing_hash(output_entries, imported_slide)
    imported_counts = slide_object_counts(output_entries, imported_slide)
    if source_timing_hash != imported_timing_hash:
        raise ImporterError("timing exactness check failed before package write")
    if source_counts != imported_counts:
        raise ImporterError("slide object-count check failed before package write")

    output_validation = validate_package(output_entries)
    write_package(output_entries, output_order, output)
    try:
        written = load_package(output)
        written_validation = validate_package(written.entries)
        if slide_timing_hash(written.entries, imported_slide) != source_timing_hash:
            raise ImporterError("timing exactness check failed after package write")
    except Exception:
        output.unlink(missing_ok=True)
        raise

    result = {
        "tool_version": VERSION,
        "command": "import-slide",
        "status": "PASS",
        "source": str(source.path),
        "source_sha256": sha256_file(source.path),
        "target": str(target.path),
        "target_sha256": sha256_file(target.path),
        "output": str(output),
        "output_sha256": sha256_file(output),
        "source_slide_number": args.slide,
        "source_slide_part": source_slide,
        "imported_slide_part": imported_slide,
        "theme_mode": "keep-source",
        "timing_mode": "exact",
        "timing_c14n_sha256": source_timing_hash,
        "object_counts": source_counts,
        "closure_parts": len(closure),
        "closure_edges": len(edges),
        "added_zip_entries": len(added),
        "part_mapping": mapping,
        "attachment": attachment,
        "validation_before": {
            "source": source_validation,
            "target": target_validation,
        },
        "validation_after": output_validation,
        "validation_written": written_validation,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_import_shape(args: argparse.Namespace) -> int:
    source = load_package(args.source)
    target = load_package(args.target)
    if source.path == target.path:
        raise ImporterError("source and target must be different decks")
    output = ensure_output_is_new(source.path, target.path, args.output)
    source_validation = validate_package(source.entries)
    target_validation = validate_package(target.entries)
    ensure_same_slide_size(source, target)

    source_slide = slide_part_at(source.entries, args.slide)
    target_slide = slide_part_at(target.entries, args.target_slide)
    _source_root, _source_tree, source_shape = find_top_level_shape(
        source.entries, source_slide, args.shape_id
    )
    source_rel_by_id = relationship_map(source.entries, source_slide)
    reason = unsupported_shape_reason(source_shape, source_rel_by_id)
    if reason:
        raise UnsupportedFeatureError(reason)

    output_entries = dict(target.entries)
    output_order = list(target.order)
    target_slide_root = _xml(output_entries[target_slide], label=target_slide)
    target_shape_tree = target_slide_root.find("p:cSld/p:spTree", namespaces=NS)
    if target_shape_tree is None:
        raise ImporterError(f"target slide has no shape tree: {target_slide}")
    target_rel_root = ensure_slide_relationship_root(output_entries, target_slide)

    clone = copy.deepcopy(source_shape)
    shape_id_mapping = remap_shape_ids(clone, target_slide_root)
    source_rids = imported_shape_references(clone)
    rid_mapping: dict[str, str] = {}
    media_part_mapping: dict[str, str] = {}
    chart_part_mapping: dict[str, str] = {}
    chart_closure_edges: list[dict[str, str]] = []
    occupied = set(output_entries)

    for source_rid in source_rids:
        rel = source_rel_by_id.get(source_rid)
        if rel is None:
            raise ImporterError(f"shape references missing relationship: {source_rid}")
        if rel.external:
            raise UnsupportedFeatureError(
                f"shape relationship is external: {source_rid} ({rel.tail})"
            )
        if rel.rel_type not in {RT_IMAGE, RT_CHART}:
            raise UnsupportedFeatureError(
                f"shape relationship type is not supported: {source_rid} ({rel.tail})"
            )
        if rel.rel_type == RT_IMAGE:
            source_media = resolve_target(source_slide, rel.target)
            if (
                not source_media.startswith("ppt/media/")
                or source_media not in source.entries
            ):
                raise UnsupportedFeatureError(
                    f"image relationship does not resolve to ppt/media: {source_media}"
                )
            validate_slide_dependency_target(source.entries, rel, source_media)
            media_rels = relationships(source.entries, source_media)
            if media_rels:
                raise UnsupportedFeatureError(
                    f"image part has nested relationships, not supported: {source_media}"
                )
            target_media = media_part_mapping.get(source_media)
            if target_media is None:
                target_media = allocate_part_like(source_media, occupied)
                media_part_mapping[source_media] = target_media
                output_entries[target_media] = source.entries[source_media]
                output_order.append(target_media)
            target_rid = add_relationship(
                target_rel_root,
                RT_IMAGE,
                relative_target(target_slide, target_media),
            )
        else:
            source_chart = resolve_target(source_slide, rel.target)
            target_chart = chart_part_mapping.get(source_chart)
            if target_chart is None:
                chart_closure, chart_edges = collect_safe_chart_closure(
                    source.entries, source_chart
                )
                mapping, _added = clone_relationship_graph(
                    source.entries,
                    output_entries,
                    output_order,
                    chart_closure,
                    source_chart,
                )
                chart_part_mapping.update(mapping)
                chart_closure_edges.extend(chart_edges)
                target_chart = mapping[source_chart]
            target_rid = add_relationship(
                target_rel_root,
                RT_CHART,
                relative_target(target_slide, target_chart),
            )
        rid_mapping[source_rid] = target_rid

    rewrite_relationship_attributes(clone, rid_mapping)
    append_shape_before_extlst(target_shape_tree, clone)
    output_entries[target_slide] = _xml_bytes(target_slide_root)
    target_rels_part = rels_path(target_slide)
    output_entries[target_rels_part] = _xml_bytes(target_rel_root)
    if target_rels_part not in output_order:
        output_order.append(target_rels_part)
    merge_content_types(source.entries, output_entries, media_part_mapping)

    output_validation = validate_package(output_entries)
    write_package(output_entries, output_order, output)
    try:
        written = load_package(output)
        written_validation = validate_package(written.entries)

        imported_new_ids = sorted(shape_id_mapping.values())
        written_target_root = _xml(written.entries[target_slide], label=target_slide)
        for new_id in imported_new_ids:
            if not written_target_root.xpath(
                f".//p:cNvPr[@id='{new_id}']", namespaces=NS
            ):
                raise ImporterError(f"imported shape id missing after write: {new_id}")
        for target_media in media_part_mapping.values():
            if target_media not in written.entries:
                raise ImporterError(f"imported media missing after write: {target_media}")
        for target_part in chart_part_mapping.values():
            if target_part not in written.entries:
                raise ImporterError(
                    f"imported chart dependency missing after write: {target_part}"
                )
    except Exception:
        output.unlink(missing_ok=True)
        raise

    result = {
        "tool_version": VERSION,
        "command": "import-shape",
        "status": "PASS",
        "source": str(source.path),
        "source_sha256": sha256_file(source.path),
        "target": str(target.path),
        "target_sha256": sha256_file(target.path),
        "output": str(output),
        "output_sha256": sha256_file(output),
        "source_slide_number": args.slide,
        "source_slide_part": source_slide,
        "source_shape_id": args.shape_id,
        "target_slide_number": args.target_slide,
        "target_slide_part": target_slide,
        "theme_mode": "use-destination",
        "timing_mode": "none",
        "shape_id_mapping": {str(key): value for key, value in shape_id_mapping.items()},
        "relationship_id_mapping": rid_mapping,
        "media_part_mapping": media_part_mapping,
        "chart_part_mapping": chart_part_mapping,
        "chart_closure_edges": chart_closure_edges,
        "validation_before": {
            "source": source_validation,
            "target": target_validation,
        },
        "validation_after": output_validation,
        "validation_written": written_validation,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Relationship-aware OOXML PPTX importer (fail-closed PoC)"
    )
    parser.add_argument("--version", action="version", version=VERSION)
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect", help="inspect source deck/slide/shape")
    inspect_parser.add_argument("source", type=Path)
    inspect_parser.add_argument("--slide", type=int)
    inspect_parser.add_argument("--shape-id", type=int)
    inspect_parser.set_defaults(func=cmd_inspect)

    slide_parser = subparsers.add_parser(
        "import-slide", help="import one slide with source master/theme/timing"
    )
    slide_parser.add_argument("--source", required=True, type=Path)
    slide_parser.add_argument("--slide", required=True, type=int)
    slide_parser.add_argument("--target", required=True, type=Path)
    slide_parser.add_argument("--output", "--out", required=True, type=Path)
    slide_parser.add_argument(
        "--after-slide",
        type=int,
        help="insert after target slide N; 0 inserts first; default appends",
    )
    slide_parser.add_argument("--theme", default="keep-source", choices=["keep-source"])
    slide_parser.add_argument("--timing", default="exact", choices=["exact"])
    slide_parser.set_defaults(func=cmd_import_slide)

    shape_parser = subparsers.add_parser(
        "import-shape", help="import one top-level shape/group and embedded images"
    )
    shape_parser.add_argument("--source", required=True, type=Path)
    shape_parser.add_argument("--slide", required=True, type=int)
    shape_parser.add_argument("--shape-id", required=True, type=int)
    shape_parser.add_argument("--target", required=True, type=Path)
    shape_parser.add_argument("--target-slide", required=True, type=int)
    shape_parser.add_argument("--output", "--out", required=True, type=Path)
    shape_parser.set_defaults(func=cmd_import_shape)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ImporterError, OSError, zipfile.BadZipFile) as exc:
        payload = {
            "tool_version": VERSION,
            "command": getattr(args, "command", None),
            "status": "FAIL_CLOSED",
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
