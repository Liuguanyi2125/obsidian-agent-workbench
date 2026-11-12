#!/usr/bin/env python3
"""Inspect feasibility DOCX typography and WPS-native evidence.

New work defaults to ``FS_USER_FORMAT_20260923_V3``. V1/V2 are available
only for explicit historical-artifact review. Feedback revision numbers do not
select a dated format profile.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import posixpath
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timezone
from typing import Any


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS = {"w": W, "wp": WP, "r": R, "a": A}
FANGSONG_NAMES = {"仿宋", "仿宋_GB2312", "FangSong", "FangSong_GB2312", "FangS-SC", "STFangsong", "华文仿宋"}
PLACEHOLDER_CUES = ("XXX", "[待补", "[待确认", "[待核实", "此处插图", "图片待补")
VALIDATOR_VERSION = "3.4.0"
_PROFILE_ROOT = Path(__file__).resolve().parent.parent / "references"
PROFILE_PATHS = {
    "FS_USER_FORMAT_20260826_V1": _PROFILE_ROOT / "feasibility-user-format-profile-20260826.json",
    "FS_USER_FORMAT_20260904_V2": _PROFILE_ROOT / "feasibility-user-format-profile-20260904.json",
    "FS_USER_FORMAT_20260923_V3": _PROFILE_ROOT / "feasibility-user-format-profile-20260923.json",
}
PROFILE_DATA: dict[str, dict[str, Any]] = {}
for _profile_id, _profile_path in PROFILE_PATHS.items():
    if not _profile_path.is_file():
        if _profile_id.endswith("V2"):
            continue
        raise RuntimeError(f"missing feasibility format profile: {_profile_path}")
    _profile = json.loads(_profile_path.read_text(encoding="utf-8"))
    if _profile.get("status") != "mandatory_default" or _profile.get("scope") != "all_feasibility_studies":
        raise RuntimeError(f"invalid feasibility format profile status or scope: {_profile_id}")
    if str(_profile.get("profile_id")) != _profile_id:
        raise RuntimeError(f"format profile id/path mismatch: {_profile_id}")
    PROFILE_DATA[_profile_id] = _profile
if "FS_USER_FORMAT_20260904_V2" not in PROFILE_DATA:
    raise RuntimeError("historical V2 format profile is required for artifact review")
SUPPORTED_PROFILE_IDS = frozenset(PROFILE_DATA)
FORMAT_PROFILE_ID = "FS_USER_FORMAT_20260923_V3"
FORMAT_PROFILE_PATH = PROFILE_PATHS[FORMAT_PROFILE_ID]
FORMAT_PROFILE = PROFILE_DATA[FORMAT_PROFILE_ID]
TYPOGRAPHY_PROFILE = FORMAT_PROFILE["typography"]
TABLE_PROFILE = FORMAT_PROFILE["tables"]
TOC_PROFILE = FORMAT_PROFILE["toc"]
CHAPTER_PROFILE = FORMAT_PROFILE["chapter_pagination"]
PAGE_PROFILE = FORMAT_PROFILE["page_geometry"]
CHAPTER_PREFIX_RE = re.compile(r"^第[一二三四五六七八九十百零〇两0-9]+章(?:\s|　)+\S")
DENSE_BODY_TABLE_CUES = (
    "参考时序",
    "预警阈值",
    "控制点",
    "责任主线",
    "责任接口",
    "时间阶段",
    # Four-column landscape decision tables (for example the site-planning
    # matrix) are intentionally classified as ``dense_body`` rather than
    # ``wide_body``; their header carries the semantic cue below.
    "指标或功能",
    # Additional four-column/summary decision tables in this project use
    # these domain-specific headers rather than the generic management cues.
    "土地等别",
    "费用类别",
    "总图建设指标",
)
FINANCIAL_TABLE_CUES = (
    "测算基础表",
    "财务",
    "投资估算",
    "资金筹措",
    "流动资金",
    "折旧",
    "借款",
    "成本费用",
    "运营收入",
    "利润",
    "现金流",
    "资产负债",
    "盈亏平衡",
    "敏感性",
)
A4_PORTRAIT_TWIPS = {"w": 11906, "h": 16838}
A4_LANDSCAPE_TWIPS = {"w": 16838, "h": 11906}

# The customer feedback for this revision explicitly requests black chapter
# and title text.  Keep the calibrated green as a backwards-compatible value
# for older candidates, while accepting the two black values used by the
# project's DOCX generator.  This is a color allowance only; size, weight,
# alignment and page-break checks remain strict.
ACCEPTED_HEADING_1_COLORS = {
    str(FORMAT_PROFILE["typography"]["heading_1_color"]).upper(),
    str(PROFILE_DATA["FS_USER_FORMAT_20260826_V1"]["typography"]["heading_1_color"]).upper(),
    "000000",
    "111111",
}
ACCEPTED_COVER_TITLE_COLORS = {
    str(FORMAT_PROFILE["cover"]["accent_color"]).upper(),
    str(PROFILE_DATA["FS_USER_FORMAT_20260826_V1"]["cover"]["accent_color"]).upper(),
    "000000",
    "111111",
}
STRICT_BLACK_TITLE_COLORS = {"000000", "111111"}


def mm_to_twips(value: float) -> int:
    return round(float(value) * 1440 / 25.4)


PORTRAIT_MARGINS_TWIPS = {
    key: mm_to_twips(PAGE_PROFILE["portrait_mm"][key])
    for key in ("top", "bottom", "left", "right", "header", "footer")
}
LANDSCAPE_MARGINS_TWIPS = {
    key: mm_to_twips(PAGE_PROFILE["landscape_financial_appendix_mm"][key])
    for key in ("top", "bottom", "left", "right", "header", "footer")
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_pypdf() -> Any:
    try:
        import pypdf  # type: ignore

        return pypdf
    except ImportError:
        candidates = sorted(
            (Path.home() / ".cache" / "codex-runtimes" / "codex-primary-runtime" / "dependencies" / "python" / "lib").glob("python*/site-packages")
        )
        for candidate in candidates:
            if (candidate / "pypdf" / "__init__.py").is_file():
                sys.path.insert(0, str(candidate))
                import pypdf  # type: ignore

                return pypdf
    raise RuntimeError("pypdf runtime is required for feasibility WPS release validation")


def normalize_visible_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value or "").replace("\u200b", "")
    return re.sub(r"\s+", "", normalized)


def docx_page_prefix_templates(docx: Path) -> dict[str, Any]:
    """Read exact static headers and PAGE footer literals from this DOCX."""
    headers: set[str] = set()
    footers: set[tuple[str, str]] = set()
    marker = "\u241fPAGE\u241f"
    starts = {1}
    with zipfile.ZipFile(docx) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        for node in document.findall(".//w:pgNumType", NS):
            value = node.get(f"{{{W}}}start", "")
            if value.isdigit():
                starts.add(int(value))
        for name in archive.namelist():
            if re.fullmatch(r"word/header\d+\.xml", name):
                root = ET.fromstring(archive.read(name))
                # Dynamic header fields are not exact static prefixes.
                if root.find(".//w:instrText", NS) is None and root.find(".//w:fldSimple", NS) is None:
                    text = normalize_visible_text("".join(node.text or "" for node in root.findall(".//w:t", NS)))
                    if text:
                        headers.add(text)
            elif re.fullmatch(r"word/footer\d+\.xml", name):
                root = ET.fromstring(archive.read(name))
                for paragraph in root.findall(".//w:p", NS):
                    parts: list[str] = []
                    field_instruction: str | None = None
                    supported = True
                    for node in paragraph.iter():
                        if node.tag == f"{{{W}}}fldSimple":
                            # Do not infer a PAGE placeholder from an unsupported
                            # field tree or its cached digits.
                            supported = False
                        elif node.tag == f"{{{W}}}fldChar":
                            field_type = node.get(f"{{{W}}}fldCharType")
                            if field_type == "begin":
                                if field_instruction is not None:
                                    supported = False
                                field_instruction = ""
                            elif field_type == "end":
                                if field_instruction is not None and field_instruction.strip() == "PAGE":
                                    parts.append(marker)
                                else:
                                    supported = False
                                field_instruction = None
                        elif node.tag == f"{{{W}}}instrText" and field_instruction is not None:
                            field_instruction += node.text or ""
                        elif node.tag == f"{{{W}}}t" and field_instruction is None:
                            parts.append(node.text or "")
                    value = normalize_visible_text("".join(parts))
                    if supported and field_instruction is None and value.count(marker) == 1:
                        before, after = value.split(marker)
                        # A bare number cannot establish a footer identity.
                        if before and after:
                            footers.add((before, after))
    # Physical release reports are serialized, then compared with a live
    # rerun.  Keep this projection JSON-stable (no tuple/list drift).
    return {"headers": sorted(headers), "page_footer_literals": [list(parts) for parts in sorted(footers)], "allowed_initial_page_numbers": sorted(starts)}


def exclude_docx_page_prefixes(text_pages: list[str], docx: Path, pdf_sha256: str) -> dict[str, Any]:
    """Exclude only exact leading header+PAGE prefixes after whole-run checks.

    Front matter and any mid-paragraph header wording are untouched.  If the
    candidate body page counters jump, restart, or have a missing prefix, no
    page is stripped.  This changes extraction, never the ordered matcher.
    """
    templates = docx_page_prefix_templates(docx)
    raw_pages = [normalize_visible_text(value) for value in text_pages]
    prefixes: list[dict[str, Any]] = []
    for physical_page, value in enumerate(raw_pages, 1):
        found = None
        for header in templates["headers"]:
            for before, after in templates["page_footer_literals"]:
                match = re.match(re.escape(header + before) + r"(?P<page>[0-9]+)" + re.escape(after), value)
                if match:
                    found = {"physical_page": physical_page, "printed_page": int(match.group("page")), "exact_docx_header": header,
                             "exact_docx_footer_literals": [before, after], "normalized_removed_prefix": value[:match.end()]}
                    break
            if found:
                break
        if found:
            prefixes.append(found)
    findings: list[str] = []
    if prefixes:
        physical = [item["physical_page"] for item in prefixes]
        printed = [item["printed_page"] for item in prefixes]
        if (physical != list(range(physical[0], len(raw_pages) + 1))
                or printed[0] not in templates["allowed_initial_page_numbers"]
                or printed != list(range(printed[0], printed[0] + len(printed)))):
            findings.append("WPS_PDF_PAGE_PREFIX_SEQUENCE_INVALID")
    clean_pages = list(raw_pages)
    applied = prefixes if not findings else []
    for item in applied:
        index = item["physical_page"] - 1
        clean_pages[index] = clean_pages[index][len(item["normalized_removed_prefix"]):]
    return {"status": "REJECTED" if findings else "APPLIED" if applied else "NOT_APPLIED", "findings": findings,
            "candidate_docx_path": str(docx.resolve()), "candidate_docx_sha256": sha256(docx), "wps_export_pdf_sha256": pdf_sha256,
            "templates": templates, "candidate_prefixes": prefixes, "removed_prefixes": applied,
            "raw_normalized_text_sha256": hashlib.sha256("".join(raw_pages).encode("utf-8")).hexdigest(),
            "normalized_text_sha256": hashlib.sha256("".join(clean_pages).encode("utf-8")).hexdigest(),
            "normalized_text": "".join(clean_pages)}


def read_pdf_release_evidence(path: Path, docx_path: Path | None = None) -> dict[str, Any]:
    pypdf = load_pypdf()
    reader = pypdf.PdfReader(str(path), strict=True)
    if getattr(reader, "is_encrypted", False):
        raise RuntimeError("encrypted WPS PDF is not accepted")
    metadata = reader.metadata or {}
    page_sizes = []
    text_pages = []
    for page in reader.pages:
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        if width <= 0 or height <= 0:
            raise RuntimeError("invalid PDF MediaBox")
        page_sizes.append((width, height))
        text_pages.append(page.extract_text() or "")
    raw_text = "\n".join(text_pages)
    exclusion = exclude_docx_page_prefixes(text_pages, docx_path, sha256(path)) if docx_path is not None else {}
    return {
        "page_count": len(reader.pages),
        "creator": str(metadata.get("/Creator", "")),
        "producer": str(metadata.get("/Producer", "")),
        "title": str(metadata.get("/Title", "")),
        "page_sizes_pt": page_sizes,
        "text_pages": text_pages,
        "raw_text": raw_text,
        "raw_normalized_text": normalize_visible_text(raw_text),
        "page_prefix_exclusion": exclusion,
        "normalized_text": exclusion.get("normalized_text", normalize_visible_text(raw_text)),
    }


def extract_docx_release_anchors(docx: Path) -> list[str]:
    anchors: list[str] = []
    with zipfile.ZipFile(docx) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        styles_root = ET.fromstring(archive.read("word/styles.xml"))
        styles = style_map(styles_root)
        body = document.find("w:body", NS)
        if body is None:
            return anchors
        for paragraph in body.findall("w:p", NS):
            text_value = paragraph_text(paragraph)
            if not text_value:
                continue
            style_id = paragraph_style_id(paragraph)
            style = styles.get(style_id, {"name": style_id, "p": {}, "r": {}})
            key = style_name_key(style)
            if key in {"coverproject", "coverreport"} or is_heading(style, 1):
                normalized = normalize_visible_text(text_value)
                if len(normalized) >= 2 and normalized not in anchors:
                    anchors.append(normalized)
    return anchors


def extract_docx_visible_blocks(docx: Path) -> list[str]:
    blocks: list[str] = []
    with zipfile.ZipFile(docx) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        styles_root = ET.fromstring(archive.read("word/styles.xml"))
        styles = style_map(styles_root)
        body = document.find("w:body", NS)
        if body is None:
            return blocks
        for child in body:
            if child.tag == f"{{{W}}}p":
                style_id = paragraph_style_id(child)
                style = styles.get(style_id, {"name": style_id, "p": {}, "r": {}})
                if is_toc_style(style):
                    continue
                value = normalize_visible_text(paragraph_text(child))
                if len(value) >= 2:
                    blocks.append(value)
            elif child.tag == f"{{{W}}}tbl":
                for paragraph in child.findall(".//w:p", NS):
                    value = normalize_visible_text(paragraph_text(paragraph))
                    if len(value) >= 2:
                        blocks.append(value)
    return blocks


def ordered_block_match(blocks: list[str], normalized_pdf_text: str) -> dict[str, Any]:
    cursor = 0
    missing: list[dict[str, Any]] = []
    matched = 0
    for index, block in enumerate(blocks, 1):
        location = normalized_pdf_text.find(block, cursor)
        if location < 0:
            missing.append({"index": index, "preview": block[:80], "length": len(block)})
            continue
        matched += 1
        cursor = location + len(block)
    return {
        "block_count": len(blocks),
        "matched_block_count": matched,
        "coverage": matched / len(blocks) if blocks else 0.0,
        "missing": missing,
        "fingerprint_sha256": hashlib.sha256("\u241e".join(blocks).encode("utf-8")).hexdigest(),
        "character_count": sum(len(block) for block in blocks),
    }


def pdftoppm_identity() -> tuple[Path, str]:
    executable = shutil.which("pdftoppm")
    if not executable:
        raise RuntimeError("pdftoppm is required for feasibility WPS page binding")
    path = Path(executable).resolve()
    return path, sha256(path)


def render_pdf_pages(pdf_path: Path, output_dir: Path, dpi: int) -> tuple[list[Path], Path, str]:
    executable, executable_sha = pdftoppm_identity()
    prefix = output_dir / "page"
    completed = subprocess.run(
        [str(executable), "-r", str(dpi), "-png", str(pdf_path), str(prefix)],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"pdftoppm failed: {(completed.stderr or completed.stdout)[-500:]}")
    pages = sorted(output_dir.glob("page-*.png"), key=lambda item: int(item.stem.rsplit("-", 1)[-1]))
    if not pages:
        raise RuntimeError("pdftoppm produced no pages")
    return pages, executable, executable_sha


def reportlab_python_runtime() -> tuple[Path, dict[str, str]]:
    candidates: list[tuple[Path, dict[str, str]]] = [(Path(sys.executable).resolve(), dict(__import__("os").environ))]
    runtime_root = Path.home() / ".cache" / "codex-runtimes" / "codex-primary-runtime" / "dependencies" / "python"
    for executable in (runtime_root / "bin" / "python3", runtime_root / "python.exe", runtime_root / "Scripts" / "python.exe"):
        if not executable.is_file():
            continue
        env = dict(__import__("os").environ)
        site_packages = next(iter(sorted((runtime_root / "lib").glob("python*/site-packages"))), None)
        if site_packages is not None:
            env["PYTHONPATH"] = str(site_packages)
        candidates.append((executable.resolve(), env))
    checked: set[Path] = set()
    for executable, env in candidates:
        if executable in checked or not executable.is_file():
            continue
        checked.add(executable)
        probe = subprocess.run(
            [str(executable), "-c", "import reportlab"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        if probe.returncode == 0:
            return executable, env
    raise RuntimeError("reportlab runtime unavailable; run with the Codex workspace Python")


def write_selftest_wps_pdf(
    path: Path,
    visible_text: str = "示例项目名称 可行性研究报告 第一章 概述",
    title: str = "示例项目名称可行性研究报告",
    draw_marker: bool = False,
) -> None:
    python_executable, env = reportlab_python_runtime()
    script = (
        "from reportlab.pdfgen import canvas;"
        "from reportlab.pdfbase import pdfmetrics;"
        "from reportlab.pdfbase.cidfonts import UnicodeCIDFont;"
        "import sys;"
        "pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'));"
        "c=canvas.Canvas(sys.argv[1],pagesize=(595,842));"
        "c.setCreator('WPS 文字');"
        "c.setTitle(sys.argv[2]);"
        "c.setFont('STSong-Light',18);"
        "c.drawString(72,770,sys.argv[3]);"
        "(c.setFillColorRGB(1,0,0),c.rect(40,40,300,300,fill=1,stroke=0)) if sys.argv[4]=='1' else None;"
        "c.save()"
    )
    completed = subprocess.run(
        [str(python_executable), "-c", script, str(path), title, visible_text, "1" if draw_marker else "0"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"self-test WPS PDF fixture failed: {(completed.stderr or completed.stdout)[-500:]}")


def write_selftest_export_receipt(receipt_path: Path, docx_path: Path, pdf_path: Path) -> None:
    assets = receipt_path.parent / f"{receipt_path.stem}_assets"
    assets.mkdir(parents=True, exist_ok=True)
    working_copy = assets / docx_path.name
    fresh_pdf = assets / pdf_path.name
    shutil.copy2(docx_path, working_copy)
    shutil.copy2(pdf_path, fresh_pdf)
    pdf_mtime = pdf_path.stat().st_mtime
    export_script = Path(__file__).resolve().with_name("export_feasibility_wps_pdf.py")
    payload = {
        "schema_version": "FS_WPS_EXPORT_RECEIPT_20260826_V1",
        "status": "PASS",
        "format_profile_id": FORMAT_PROFILE_ID,
        "export_method": (
            "wps_windows_com_controlled_fresh_working_copy"
            if platform.system() == "Windows"
            else "wps_gui_controlled_fresh_working_copy"
        ),
        "export_attempt_id": "selftest-controlled-export",
        "source_docx_path": str(docx_path.resolve()),
        "source_docx_sha256": sha256(docx_path),
        "working_copy_path": str(working_copy.resolve()),
        "working_copy_sha256": sha256(working_copy),
        "fresh_temp_pdf_path": str(fresh_pdf.resolve()),
        "wps_raw_output_path": str(fresh_pdf.resolve()),
        "wps_raw_output_sha256": sha256(fresh_pdf),
        "wps_output_directory": str(assets.resolve()),
        "output_pdf_path": str(pdf_path.resolve()),
        "output_pdf_sha256": sha256(pdf_path),
        "output_preexisted": False,
        "export_started_at": datetime.fromtimestamp(pdf_mtime - 1, timezone.utc).isoformat(),
        "export_finished_at": datetime.fromtimestamp(pdf_mtime + 1, timezone.utc).isoformat(),
        "script_path": str(export_script),
        "script_sha256": sha256(export_script),
        "wps_application": current_wps_application_identity(),
        "accessibility_preflight": {"accessibility": "PASS", "file_menu_contains_export_pdf": True},
    }
    receipt_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_evidence_path(raw: Any, base: Path | None = None) -> Path | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    path = Path(raw).expanduser()
    if not path.is_absolute() and base is not None:
        path = base / path
    return path.resolve()


def current_wps_application_identity() -> dict[str, Any]:
    exporter = Path(__file__).resolve().with_name("export_feasibility_wps_pdf.py")
    spec = importlib.util.spec_from_file_location("beiming_wps_export_identity", exporter)
    if spec is None or spec.loader is None:
        raise RuntimeError("controlled WPS exporter cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.wps_identity()


def validate_wps_export_receipt(
    receipt_path: Path,
    docx_path: Path,
    docx_sha: str,
    pdf_path: Path,
    pdf_sha: str,
    expected_profile_id: str | None = None,
) -> dict[str, Any]:
    findings: list[str] = []
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {"status": "FAIL", "findings": ["WPS_EXPORT_RECEIPT_INVALID_JSON"]}
    if receipt.get("schema_version") != "FS_WPS_EXPORT_RECEIPT_20260826_V1" or receipt.get("status") != "PASS":
        findings.append("WPS_EXPORT_RECEIPT_SCHEMA_OR_STATUS_FAIL")
    receipt_profile_id = str(receipt.get("format_profile_id") or "")
    if receipt_profile_id not in SUPPORTED_PROFILE_IDS:
        findings.append("WPS_EXPORT_RECEIPT_PROFILE_MISMATCH")
    elif expected_profile_id and receipt_profile_id != expected_profile_id:
        findings.append("WPS_EXPORT_RECEIPT_PROFILE_MISMATCH")
    accepted_export_method = (
        "wps_windows_com_controlled_fresh_working_copy"
        if platform.system() == "Windows"
        else "wps_gui_controlled_fresh_working_copy"
    )
    if receipt.get("export_method") != accepted_export_method:
        findings.append("WPS_EXPORT_RECEIPT_METHOD_MISMATCH")

    source_path = resolve_evidence_path(receipt.get("source_docx_path"), receipt_path.parent)
    working_copy = resolve_evidence_path(receipt.get("working_copy_path"), receipt_path.parent)
    receipt_pdf = resolve_evidence_path(receipt.get("output_pdf_path"), receipt_path.parent)
    fresh_pdf = resolve_evidence_path(receipt.get("fresh_temp_pdf_path"), receipt_path.parent)
    raw_wps_pdf = resolve_evidence_path(receipt.get("wps_raw_output_path"), receipt_path.parent)
    if source_path != docx_path.resolve() or receipt.get("source_docx_sha256") != docx_sha:
        findings.append("WPS_EXPORT_RECEIPT_SOURCE_BINDING_FAIL")
    if working_copy is None or not working_copy.is_file() or receipt.get("working_copy_sha256") != docx_sha or sha256(working_copy) != docx_sha:
        findings.append("WPS_EXPORT_RECEIPT_WORKING_COPY_BINDING_FAIL")
    if receipt_pdf != pdf_path.resolve() or receipt.get("output_pdf_sha256") != pdf_sha or sha256(pdf_path) != pdf_sha:
        findings.append("WPS_EXPORT_RECEIPT_OUTPUT_BINDING_FAIL")
    if fresh_pdf is None or not fresh_pdf.is_file() or sha256(fresh_pdf) != pdf_sha:
        findings.append("WPS_EXPORT_RECEIPT_FRESH_OUTPUT_BINDING_FAIL")
    if raw_wps_pdf is None or not raw_wps_pdf.is_file() or receipt.get("wps_raw_output_sha256") != pdf_sha or sha256(raw_wps_pdf) != pdf_sha:
        findings.append("WPS_EXPORT_RECEIPT_RAW_OUTPUT_BINDING_FAIL")
    if receipt.get("output_preexisted") is not False:
        findings.append("WPS_EXPORT_RECEIPT_NOT_FRESH")

    export_script = Path(__file__).resolve().with_name("export_feasibility_wps_pdf.py")
    if (
        not export_script.is_file()
        or resolve_evidence_path(receipt.get("script_path"), receipt_path.parent) != export_script
        or receipt.get("script_sha256") != sha256(export_script)
    ):
        findings.append("WPS_EXPORT_RECEIPT_SCRIPT_IDENTITY_FAIL")
    try:
        current_app = current_wps_application_identity()
    except Exception:
        current_app = {}
        findings.append("WPS_EXPORT_RECEIPT_APP_UNAVAILABLE")
    if receipt.get("wps_application") != current_app:
        findings.append("WPS_EXPORT_RECEIPT_APP_IDENTITY_FAIL")
    if receipt.get("accessibility_preflight", {}).get("accessibility") != "PASS":
        findings.append("WPS_EXPORT_RECEIPT_PREFLIGHT_FAIL")

    try:
        started = datetime.fromisoformat(str(receipt.get("export_started_at"))).timestamp()
        finished = datetime.fromisoformat(str(receipt.get("export_finished_at"))).timestamp()
        if finished < started or finished - started > 600:
            findings.append("WPS_EXPORT_RECEIPT_TIME_RANGE_FAIL")
        if pdf_path.stat().st_mtime < started - 2 or pdf_path.stat().st_mtime > finished + 5:
            findings.append("WPS_EXPORT_RECEIPT_PDF_TIME_BINDING_FAIL")
    except Exception:
        findings.append("WPS_EXPORT_RECEIPT_TIME_PARSE_FAIL")
    return {
        "status": "PASS" if not findings else "FAIL",
        "findings": findings,
        "receipt_path": str(receipt_path.resolve()),
        "receipt_sha256": sha256(receipt_path),
        "export_attempt_id": receipt.get("export_attempt_id"),
        "script_sha256": receipt.get("script_sha256"),
        "wps_application": receipt.get("wps_application"),
    }


def attr(node: ET.Element | None, name: str) -> str | None:
    return None if node is None else node.attrib.get(f"{{{W}}}{name}")


def properties(container: ET.Element | None) -> dict[str, Any]:
    if container is None:
        return {}
    fonts = container.find("w:rFonts", NS)
    size = container.find("w:sz", NS)
    align = container.find("w:jc", NS)
    indent = container.find("w:ind", NS)
    spacing = container.find("w:spacing", NS)
    color = container.find("w:color", NS)
    bold = container.find("w:b", NS)
    page_break_before = container.find("w:pageBreakBefore", NS)
    result: dict[str, Any] = {}
    if fonts is not None:
        result["fonts"] = {
            key: fonts.attrib.get(f"{{{W}}}{key}")
            for key in ("eastAsia", "ascii", "hAnsi", "cs")
            if fonts.attrib.get(f"{{{W}}}{key}")
        }
    if size is not None and attr(size, "val"):
        result["size_pt"] = int(attr(size, "val")) / 2
    if align is not None:
        result["alignment"] = attr(align, "val")
    if indent is not None:
        result["indent"] = {
            key: indent.attrib.get(f"{{{W}}}{key}")
            for key in ("firstLine", "firstLineChars", "hanging", "hangingChars", "left", "leftChars", "right", "rightChars")
            if indent.attrib.get(f"{{{W}}}{key}") is not None
        }
    if spacing is not None:
        result["spacing"] = {
            key: spacing.attrib.get(f"{{{W}}}{key}")
            for key in ("before", "after", "line", "lineRule")
            if spacing.attrib.get(f"{{{W}}}{key}") is not None
        }
    if color is not None and attr(color, "val"):
        result["color"] = str(attr(color, "val")).upper()
    if bold is not None:
        result["bold"] = str(attr(bold, "val") or "1").lower() not in {"0", "false", "off"}
    if page_break_before is not None:
        result["page_break_before"] = str(attr(page_break_before, "val") or "1").lower() not in {"0", "false", "off"}
    return result


def merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if key in {"fonts", "indent", "spacing"}:
            result[key] = {**result.get(key, {}), **value}
        else:
            result[key] = value
    return result


def style_map(styles_root: ET.Element) -> dict[str, dict[str, Any]]:
    raw: dict[str, dict[str, Any]] = {}
    for style in styles_root.findall("w:style", NS):
        style_id = attr(style, "styleId") or ""
        raw[style_id] = {
            "name": attr(style.find("w:name", NS), "val") or style_id,
            "based_on": attr(style.find("w:basedOn", NS), "val"),
            "p": properties(style.find("w:pPr", NS)),
            "r": properties(style.find("w:rPr", NS)),
        }

    resolved: dict[str, dict[str, Any]] = {}

    def resolve(style_id: str, seen: set[str] | None = None) -> dict[str, Any]:
        if style_id in resolved:
            return resolved[style_id]
        seen = set() if seen is None else seen
        if style_id in seen or style_id not in raw:
            return {"name": style_id, "p": {}, "r": {}}
        seen.add(style_id)
        current = raw[style_id]
        parent = resolve(current["based_on"], seen) if current.get("based_on") else {"p": {}, "r": {}}
        value = {
            "name": current["name"],
            "p": merge(parent.get("p", {}), current["p"]),
            "r": merge(parent.get("r", {}), current["r"]),
        }
        resolved[style_id] = value
        return value

    for style_id in raw:
        resolve(style_id)
    for style_id, value in list(resolved.items()):
        resolved.setdefault(str(value.get("name", style_id)), value)
    return resolved


def style_numbering_map(styles_root: ET.Element) -> dict[str, tuple[str, str]]:
    result: dict[str, tuple[str, str]] = {}
    for style in styles_root.findall("w:style", NS):
        style_id = attr(style, "styleId") or ""
        num_id = attr(style.find("w:pPr/w:numPr/w:numId", NS), "val")
        level = attr(style.find("w:pPr/w:numPr/w:ilvl", NS), "val") or "0"
        if num_id and num_id != "0":
            result[style_id] = (num_id, level)
    return result


def numbering_level_texts(numbering_root: ET.Element | None) -> dict[tuple[str, str], str]:
    if numbering_root is None:
        return {}
    abstract_by_num: dict[str, str] = {}
    for num in numbering_root.findall("w:num", NS):
        num_id = attr(num, "numId")
        abstract_id = attr(num.find("w:abstractNumId", NS), "val")
        if num_id and abstract_id:
            abstract_by_num[num_id] = abstract_id
    levels: dict[tuple[str, str], str] = {}
    for abstract in numbering_root.findall("w:abstractNum", NS):
        abstract_id = attr(abstract, "abstractNumId")
        if not abstract_id:
            continue
        for level in abstract.findall("w:lvl", NS):
            ilvl = attr(level, "ilvl") or "0"
            level_text = attr(level.find("w:lvlText", NS), "val") or ""
            for num_id, mapped_abstract in abstract_by_num.items():
                if mapped_abstract == abstract_id:
                    levels[(num_id, ilvl)] = level_text
    return levels


def paragraph_numbering(
    paragraph: ET.Element,
    style_id: str,
    style_numbering: dict[str, tuple[str, str]],
) -> tuple[str, str] | None:
    num_id = attr(paragraph.find("w:pPr/w:numPr/w:numId", NS), "val")
    level = attr(paragraph.find("w:pPr/w:numPr/w:ilvl", NS), "val") or "0"
    if num_id and num_id != "0":
        return num_id, level
    return style_numbering.get(style_id)


def paragraph_style_id(paragraph: ET.Element) -> str:
    return attr(paragraph.find("w:pPr/w:pStyle", NS), "val") or "Normal"


def paragraph_text(paragraph: ET.Element) -> str:
    return "".join(node.text or "" for node in paragraph.findall(".//w:t", NS)).strip()


def paragraph_instruction(paragraph: ET.Element) -> str:
    return " ".join((node.text or "").strip() for node in paragraph.findall(".//w:instrText", NS) if (node.text or "").strip())


def style_name_key(style: dict[str, Any]) -> str:
    return str(style.get("name", "")).replace(" ", "").replace("_", "").lower()


def is_cover_style(style: dict[str, Any]) -> bool:
    key = style_name_key(style)
    return key.startswith("cover") or key in {"title", "subtitle", "封面标题", "封面副标题"}


def is_toc_style(style: dict[str, Any]) -> bool:
    key = style_name_key(style)
    return key.startswith("toc") or key in {"目录", "tocheading"}


def is_caption_style(style: dict[str, Any]) -> bool:
    key = style_name_key(style)
    return "caption" in key or "题注" in key or key in {"图题", "表题", "sourcenote", "来源注"}


def is_figure_caption_style(style: dict[str, Any]) -> bool:
    key = style_name_key(style)
    return key in {"figurecaption", "图题"}


def is_table_caption_style(style: dict[str, Any]) -> bool:
    key = style_name_key(style)
    return key in {"tablecaption", "financialtablecaption", "表题"}


def is_body_style(style: dict[str, Any]) -> bool:
    key = style_name_key(style)
    return key in {"normal", "正文", "bodytext", "bodytext2", "bodytext3", "nospacing", "reportbullet", "reportnumber"} or key.startswith("list")


def paragraph_has_layout_content(paragraph: ET.Element) -> bool:
    return bool(
        paragraph_text(paragraph)
        or paragraph_instruction(paragraph)
        or paragraph.find(".//w:drawing", NS) is not None
        or paragraph.find(".//w:br", NS) is not None
        or paragraph.find("w:pPr/w:sectPr", NS) is not None
    )


def field_result_run_ids(paragraph: ET.Element) -> set[int]:
    result: set[int] = set()
    field_depth = 0
    result_depth = 0
    for run in paragraph.findall("w:r", NS):
        fld = run.find("w:fldChar", NS)
        fld_type = attr(fld, "fldCharType") if fld is not None else None
        if fld_type == "begin":
            field_depth += 1
        elif fld_type == "separate" and field_depth:
            result_depth = field_depth
        elif fld_type == "end" and field_depth:
            if result_depth == field_depth:
                result_depth = 0
            field_depth -= 1
        elif field_depth and result_depth and run.findall("w:t", NS):
            result.add(id(run))
    return result


def near(actual: int, expected: int, tolerance: int = 40) -> bool:
    return abs(actual - expected) <= tolerance


def image_dimensions(data: bytes) -> tuple[int, int] | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if data[:6] in {b"GIF87a", b"GIF89a"} and len(data) >= 10:
        return int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little")
    if data.startswith(b"BM") and len(data) >= 26:
        return abs(int.from_bytes(data[18:22], "little", signed=True)), abs(int.from_bytes(data[22:26], "little", signed=True))
    if data.startswith(b"\xff\xd8"):
        cursor = 2
        sof_markers = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
        while cursor + 9 < len(data):
            if data[cursor] != 0xFF:
                cursor += 1
                continue
            while cursor < len(data) and data[cursor] == 0xFF:
                cursor += 1
            if cursor >= len(data):
                break
            marker = data[cursor]
            cursor += 1
            if marker in {0xD8, 0xD9}:
                continue
            if cursor + 2 > len(data):
                break
            segment_length = int.from_bytes(data[cursor:cursor + 2], "big")
            if segment_length < 2 or cursor + segment_length > len(data):
                break
            if marker in sof_markers and segment_length >= 7:
                height = int.from_bytes(data[cursor + 3:cursor + 5], "big")
                width = int.from_bytes(data[cursor + 5:cursor + 7], "big")
                return width, height
            cursor += segment_length
    return None


def displayed_ratio_matches_source(
    pixel_width: int,
    pixel_height: int,
    extent_width: int,
    extent_height: int,
    crop: dict[str, int] | None = None,
    tolerance: float = 0.04,
) -> bool:
    if min(pixel_width, pixel_height, extent_width, extent_height) <= 0:
        return True
    crop = crop or {}
    width_factor = 1.0 - (crop.get("l", 0) + crop.get("r", 0)) / 100000.0
    height_factor = 1.0 - (crop.get("t", 0) + crop.get("b", 0)) / 100000.0
    if width_factor <= 0 or height_factor <= 0:
        return False
    expected_ratio = (pixel_width * width_factor) / (pixel_height * height_factor)
    actual_ratio = extent_width / extent_height
    return abs(actual_ratio - expected_ratio) / expected_ratio <= tolerance


def is_heading(style: dict[str, Any], level: int) -> bool:
    name = str(style.get("name", "")).replace(" ", "").lower()
    return name in {f"heading{level}", f"标题{level}"}


def has_nonzero_indent(values: dict[str, str]) -> bool:
    return any(str(value) not in {"0", "0.0", ""} for value in values.values())


def valid_fangsong(fonts: dict[str, str]) -> bool:
    if not fonts:
        return False
    return all(value in FANGSONG_NAMES for value in fonts.values())


HEX_COLOR_RE = re.compile(r"^[0-9A-Fa-f]{6}$")


def relative_luminance(hex_color: str) -> float:
    channels = [int(str(hex_color)[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(first: str, second: str) -> float:
    """WCAG contrast ratio between two RRGGBB colors."""
    high, low = sorted((relative_luminance(first), relative_luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


TABLE_HEADER_MIN_CONTRAST = 4.5
TABLE_ALTERNATE_ROW_MIN_CONTRAST = 7.0


NO_FILL_VALUES = {"", "NONE", "AUTO", "NIL", "CLEAR", "FFFFFF"}


def is_no_fill(value: Any) -> bool:
    return str(value or "").strip().upper() in NO_FILL_VALUES


def valid_hex_color(value: Any, allow_empty: bool = False) -> bool:
    text = str(value or "").strip()
    if allow_empty and text.upper() in {"", "NONE", "AUTO", "NIL", "CLEAR"}:
        return True
    return bool(HEX_COLOR_RE.fullmatch(text))


def inspect_docx(
    docx: Path,
    cover_paragraphs: int = 1,
    table_role_manifest: Path | None = None,
    historical_review: bool = False,
    figure_caption_alignment: str | None = None,
) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    manifest_feedback_revision: int | None = None
    manifest_profile_id: str | None = None
    manifest_caption_alignment: Any = None
    manifest_caption_alignment_source: Any = None
    if table_role_manifest is not None and table_role_manifest.is_file():
        try:
            manifest_probe = json.loads(table_role_manifest.read_text(encoding="utf-8"))
            raw_profile_id = manifest_probe.get("format_profile_id")
            if isinstance(raw_profile_id, str) and raw_profile_id in SUPPORTED_PROFILE_IDS:
                manifest_profile_id = raw_profile_id
            raw_revision = manifest_probe.get("feedback_revision")
            if isinstance(raw_revision, int):
                manifest_feedback_revision = raw_revision
            manifest_caption_alignment = manifest_probe.get("figure_caption_alignment")
            manifest_caption_alignment_source = manifest_probe.get("figure_caption_alignment_source")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            # The complete manifest parser below emits the authoritative
            # malformed/missing findings; this probe only selects the title
            # color policy and must never hide those findings.
            manifest_feedback_revision = None
            manifest_profile_id = None
    # 2026-11-03（05-06，用户决定“客户指定优先”）：图题默认左齐；客户或老师明确要求居中时，
    # 通过 --figure-caption-alignment center 或角色清单 figure_caption_alignment=center（须附
    # figure_caption_alignment_source 原话出处）登记，登记后全稿图题必须统一居中，左齐反而判错。
    if figure_caption_alignment is not None:
        expected_figure_caption_alignment = str(figure_caption_alignment).strip().lower()
        figure_caption_alignment_origin = "argument"
    elif manifest_caption_alignment is not None:
        expected_figure_caption_alignment = str(manifest_caption_alignment).strip().lower()
        figure_caption_alignment_origin = "table_role_manifest"
        if expected_figure_caption_alignment != "left" and not str(manifest_caption_alignment_source or "").strip():
            findings.append({"type": "figure_caption_alignment_source_missing", "registered": expected_figure_caption_alignment})
    else:
        expected_figure_caption_alignment = "left"
        figure_caption_alignment_origin = "profile_default"
    if expected_figure_caption_alignment not in {"left", "center"}:
        findings.append({"type": "figure_caption_alignment_invalid", "registered": expected_figure_caption_alignment, "allowed": ["left", "center"]})
        expected_figure_caption_alignment = "left"
    active_profile_id = manifest_profile_id or FORMAT_PROFILE_ID
    active_profile_path = PROFILE_PATHS.get(active_profile_id, FORMAT_PROFILE_PATH)
    active_profile = PROFILE_DATA[active_profile_id]
    typography_profile = active_profile["typography"]
    table_profile = dict(active_profile["tables"])
    toc_profile = active_profile["toc"]
    chapter_profile = active_profile["chapter_pagination"]
    page_profile = active_profile["page_geometry"]
    portrait_margins = {key: mm_to_twips(page_profile["portrait_mm"][key]) for key in ("top", "bottom", "left", "right", "header", "footer")}
    landscape_margins = {key: mm_to_twips(page_profile["landscape_financial_appendix_mm"][key]) for key in ("top", "bottom", "left", "right", "header", "footer")}
    is_v3 = active_profile_id == "FS_USER_FORMAT_20260923_V3"
    if not is_v3 and not historical_review:
        findings.append({"type": "historical_profile_requires_explicit_review", "profile": active_profile_id})
    title_heading_colors = {"000000"} if is_v3 else STRICT_BLACK_TITLE_COLORS if active_profile_id == "FS_USER_FORMAT_20260904_V2" else {str(typography_profile["heading_1_color"]).upper(), "000000", "111111"}
    cover_title_colors = {"000000"} if is_v3 else STRICT_BLACK_TITLE_COLORS if active_profile_id == "FS_USER_FORMAT_20260904_V2" else {str(active_profile["cover"]["accent_color"]).upper(), "000000", "111111"}
    with zipfile.ZipFile(docx) as archive:
        names = set(archive.namelist())
        document = ET.fromstring(archive.read("word/document.xml"))
        styles_root = ET.fromstring(archive.read("word/styles.xml"))
        styles = style_map(styles_root)
        style_numbering = style_numbering_map(styles_root)
        numbering_root = ET.fromstring(archive.read("word/numbering.xml")) if "word/numbering.xml" in names else None
        numbering_texts = numbering_level_texts(numbering_root)
        body = document.find("w:body", NS)
        if body is None:
            raise RuntimeError("DOCX body missing")

        toc_instructions = [
            (node.text or "").strip()
            for node in document.findall(".//w:instrText", NS)
            if "TOC" in (node.text or "").upper()
        ]
        expected_toc_range = str(toc_profile["field_outline_range"])
        toc_pattern = re.compile(rf'TOC\b.*\\o\s+"{re.escape(expected_toc_range)}"', re.IGNORECASE)
        if not toc_instructions:
            findings.append({"type": "toc_field_missing"})
        elif not any(toc_pattern.search(instruction) for instruction in toc_instructions):
            findings.append({"type": "toc_outline_range", "expected": expected_toc_range, "actual": toc_instructions})

        narrative_index = 0
        pure_blank_before = 0
        current_paragraph_h1 = ""
        current_h2_prefix: str | None = None
        current_h3_numbers: list[int] = []
        cover_role_texts: dict[str, list[str]] = {"coverproject": [], "coverreport": [], "covermeta": []}
        toc_title_found = False
        cover_accent_rule_found = False
        for paragraph in body.findall("w:p", NS):
            text = paragraph_text(paragraph)
            instruction = paragraph_instruction(paragraph)
            style_id = paragraph_style_id(paragraph)
            style = styles.get(style_id, {"name": style_id, "p": {}, "r": {}})
            p_effective = merge(style.get("p", {}), properties(paragraph.find("w:pPr", NS)))
            is_h1 = is_heading(style, 1)
            is_h2 = is_heading(style, 2)
            is_h3 = is_heading(style, 3)

            bottom_border = paragraph.find("w:pPr/w:pBdr/w:bottom", NS)
            if is_v3 and bottom_border is not None and str(attr(bottom_border, "color") or "").upper() != "000000":
                findings.append({"type": "colored_accent_rule", "paragraph": narrative_index, "actual": attr(bottom_border, "color")})
            if (
                bottom_border is not None
                and str(attr(bottom_border, "color") or "").upper() == str(active_profile["cover"]["accent_rule_color"]).upper()
                and attr(bottom_border, "val") == "single"
                and attr(bottom_border, "sz") == str(active_profile["cover"]["accent_rule_border_size_eighth_points"])
            ):
                cover_accent_rule_found = True

            if not paragraph_has_layout_content(paragraph):
                pure_blank_before += 1
                continue

            if text:
                narrative_index += 1
                if is_h1 or (
                    style_name_key(style) == "frontbodyheading"
                    and text.startswith("附表")
                ):
                    current_paragraph_h1 = text
                    # A new chapter/front-matter block resets the scoped H2
                    # namespace.  Appendix headings intentionally have no
                    # numeric H2 parent and are therefore checked separately
                    # only by the source-outline validator.
                    current_h2_prefix = None
                    current_h3_numbers = []
                elif is_h2:
                    h2_match = re.match(r"^(\d+\.\d+)\s+", text)
                    current_h2_prefix = h2_match.group(1) if h2_match else None
                    current_h3_numbers = []
            is_cover = is_cover_style(style) or (bool(text) and narrative_index <= cover_paragraphs)
            is_toc = is_toc_style(style) or "TOC" in instruction.upper()
            style_key = style_name_key(style)
            if style_key in cover_role_texts and text:
                cover_role_texts[style_key].append(text)
                cover_expected_size = {
                    "coverproject": float(active_profile["cover"]["project_title_size_pt"]),
                    "coverreport": float(active_profile["cover"]["report_title_size_pt"]),
                    "covermeta": float(active_profile["cover"]["metadata_size_pt"]),
                }[style_key]
                if p_effective.get("alignment") != active_profile["cover"]["title_alignment"]:
                    findings.append({"type": "cover_alignment", "role": style_key, "paragraph": narrative_index})
                cover_run = merge(style.get("r", {}), {})
                if cover_run.get("size_pt") != cover_expected_size:
                    findings.append({"type": "cover_font_size", "role": style_key, "expected": cover_expected_size, "actual": cover_run.get("size_pt")})
                if style_key in {"coverproject", "coverreport"} and cover_run.get("color") not in cover_title_colors:
                    findings.append({"type": "cover_accent_color", "role": style_key, "actual": cover_run.get("color")})
            if style_key == "frontmattertitle" and "目录" in re.sub(r"\s+", "", text):
                toc_title_found = True
                toc_title_run = merge(style.get("r", {}), {})
                if p_effective.get("alignment") != "center" or toc_title_run.get("size_pt") != float(active_profile["cover"]["toc_title_size_pt"]):
                    findings.append({"type": "toc_title_format", "paragraph": narrative_index})
            if is_h1 and not is_cover and pure_blank_before:
                findings.append({"type": "blank_paragraph_page_push", "paragraph": narrative_index, "count": pure_blank_before, "text": text[:48]})
            pure_blank_before = 0

            if not text:
                continue
            if any(cue in text for cue in PLACEHOLDER_CUES):
                findings.append({"type": "placeholder", "paragraph": narrative_index})

            expected_size: float | None = None
            if is_h1:
                expected_size = float(typography_profile["heading_1_size_pt"])
            elif is_h2:
                expected_size = float(typography_profile["heading_2_size_pt"])
            elif is_table_caption_style(style) and re.search(r"附表|附图|附件", current_paragraph_h1):
                expected_size = float(typography_profile["financial_appendix_table_caption_size_pt"])
            elif is_h3 or is_caption_style(style) or is_body_style(style):
                expected_size = float(typography_profile["body_size_pt"])

            if not is_cover:
                source_field_results = field_result_run_ids(paragraph)
                for run in paragraph.findall("w:r", NS):
                    run_text = "".join(node.text or "" for node in run.findall("w:t", NS)).strip()
                    if not run_text:
                        continue
                    r_effective = merge(style.get("r", {}), properties(run.find("w:rPr", NS)))
                    if not valid_fangsong(r_effective.get("fonts", {})):
                        findings.append({"type": "non_fangsong", "paragraph": narrative_index, "text": run_text[:24]})
                    allowed_sizes = {float(expected_size)} if expected_size is not None else set()
                    if is_body_style(style) and id(run) in source_field_results:
                        allowed_sizes.add(float(typography_profile["inline_source_citation_size_pt"]))
                    if allowed_sizes and not is_toc and r_effective.get("size_pt") not in allowed_sizes:
                        findings.append({"type": "font_size", "paragraph": narrative_index, "expected": sorted(allowed_sizes), "actual": r_effective.get("size_pt")})

            if is_h1 and not is_cover:
                if chapter_profile.get("heading_1_page_break_before") and not p_effective.get("page_break_before", False):
                    findings.append({"type": "heading_1_missing_page_break_before", "paragraph": narrative_index, "text": text[:48]})
                numbering = paragraph_numbering(paragraph, style_id, style_numbering)
                automatic_chapter_number = bool(numbering and "第%1章" in numbering_texts.get(numbering, ""))
                if not CHAPTER_PREFIX_RE.match(text) and not automatic_chapter_number:
                    findings.append({"type": "heading_1_chapter_display", "paragraph": narrative_index, "text": text[:48]})
                if p_effective.get("alignment", "left") != "left" or has_nonzero_indent(p_effective.get("indent", {})):
                    findings.append({"type": "heading_alignment_or_indent", "level": 1, "paragraph": narrative_index})
                heading_r = merge(style.get("r", {}), {})
                if heading_r.get("bold") is not bool(typography_profile["heading_1_bold"]) or heading_r.get("color", "000000") not in title_heading_colors:
                    findings.append({"type": "heading_1_emphasis", "paragraph": narrative_index, "bold": heading_r.get("bold"), "color": heading_r.get("color")})
            elif is_h2 or is_h3:
                if p_effective.get("alignment", "left") != "left" or (is_h2 and has_nonzero_indent(p_effective.get("indent", {}))):
                    findings.append({"type": "heading_alignment_or_indent", "level": 2 if is_h2 else 3, "paragraph": narrative_index})
                heading_r = merge(style.get("r", {}), {})
                if heading_r.get("bold") is not True or heading_r.get("color", "000000") not in {"000000", "111111", "AUTO"}:
                    findings.append({"type": "subheading_emphasis", "paragraph": narrative_index, "bold": heading_r.get("bold"), "color": heading_r.get("color")})
                if is_h3 and current_h2_prefix:
                    h3_match = re.match(r"^(\d+\.\d+\.\d+)\s+", text)
                    if not h3_match:
                        findings.append({"type": "heading_3_hierarchy_label", "paragraph": narrative_index, "expected_parent": current_h2_prefix, "text": text[:48]})
                    else:
                        label = h3_match.group(1)
                        parts = label.split(".")
                        if ".".join(parts[:2]) != current_h2_prefix:
                            findings.append({"type": "heading_3_parent_mismatch", "paragraph": narrative_index, "expected_parent": current_h2_prefix, "actual": label})
                        else:
                            ordinal = int(parts[2])
                            expected_ordinal = (current_h3_numbers[-1] + 1) if current_h3_numbers else 1
                            if ordinal != expected_ordinal:
                                findings.append({"type": "heading_3_sequence", "paragraph": narrative_index, "expected": expected_ordinal, "actual": ordinal, "parent": current_h2_prefix})
                            current_h3_numbers.append(ordinal)
            elif is_figure_caption_style(style):
                if p_effective.get("alignment") != expected_figure_caption_alignment:
                    findings.append({"type": "figure_caption_alignment", "paragraph": narrative_index, "expected": expected_figure_caption_alignment, "actual": p_effective.get("alignment")})
                caption_r = merge(style.get("r", {}), {})
                if caption_r.get("color") != str(typography_profile["figure_caption_color"]).upper():
                    findings.append({"type": "figure_caption_color", "paragraph": narrative_index, "actual": caption_r.get("color")})
            elif is_table_caption_style(style):
                caption_r = merge(style.get("r", {}), {})
                if caption_r.get("bold") is not True:
                    findings.append({"type": "table_caption_bold", "paragraph": narrative_index})
            elif is_body_style(style) and paragraph.find(".//w:drawing", NS) is None:
                key = style_name_key(style)
                if key in {"normal", "正文", "bodytext", "bodytext2", "bodytext3", "nospacing"}:
                    indent = p_effective.get("indent", {})
                    if indent.get("firstLineChars") != "200" or any(key_name in indent for key_name in ("firstLine", "hanging", "hangingChars")):
                        findings.append({"type": "body_first_line_indent", "paragraph": narrative_index, "indent": indent})
                    if p_effective.get("alignment") != "both":
                        findings.append({"type": "body_alignment", "paragraph": narrative_index, "actual": p_effective.get("alignment")})
                    spacing = p_effective.get("spacing", {})
                    expected_body_line = str(round(float(typography_profile["body_line_spacing_multiple"]) * 240))
                    if spacing.get("line") != expected_body_line or spacing.get("lineRule", "auto") != "auto" or spacing.get("before", "0") != "0" or spacing.get("after", "0") != "0":
                        findings.append({"type": "body_spacing", "paragraph": narrative_index, "actual": spacing})

            if paragraph.find(".//w:drawing", NS) is not None:
                if has_nonzero_indent(p_effective.get("indent", {})):
                    findings.append({"type": "figure_paragraph_indent", "paragraph": narrative_index})
                if p_effective.get("alignment") != "center":
                    findings.append({"type": "figure_paragraph_alignment", "paragraph": narrative_index, "actual": p_effective.get("alignment")})

        if not cover_role_texts["coverproject"]:
            findings.append({"type": "cover_project_title_missing"})
        if not any("可行性研究报告" in value for value in cover_role_texts["coverreport"]):
            findings.append({"type": "cover_report_title_missing"})
        cover_meta_text = "".join(cover_role_texts["covermeta"])
        if not ("日期" in cover_meta_text and (is_v3 or re.search(r"单位|编制", cover_meta_text))):
            findings.append({"type": "cover_metadata_incomplete"})
        if not toc_title_found:
            findings.append({"type": "toc_title_missing"})
        if active_profile["cover"].get("accent_rule_required", True) and not cover_accent_rule_found:
            findings.append({"type": "cover_accent_rule_missing"})

        table_role_manifest_payload: dict[str, Any] = {}
        table_roles: dict[int, dict[str, Any]] = {}
        if table_role_manifest is not None:
            if not table_role_manifest.is_file():
                findings.append({"type": "table_role_manifest_missing_file", "path": str(table_role_manifest)})
            else:
                table_role_manifest_payload = json.loads(table_role_manifest.read_text(encoding="utf-8"))
                if table_role_manifest_payload.get("candidate_docx_sha256") != sha256(docx):
                    findings.append({"type": "table_role_manifest_docx_sha_mismatch"})
                if table_role_manifest_payload.get("format_profile_id") not in SUPPORTED_PROFILE_IDS:
                    findings.append({"type": "table_role_manifest_profile_mismatch"})
                elif table_role_manifest_payload.get("format_profile_id") != active_profile_id:
                    findings.append({"type": "table_role_manifest_profile_mismatch", "expected": active_profile_id, "actual": table_role_manifest_payload.get("format_profile_id")})
                for entry in table_role_manifest_payload.get("tables", []):
                    try:
                        index = int(entry["index"])
                    except (KeyError, TypeError, ValueError):
                        findings.append({"type": "table_role_manifest_invalid_entry", "entry": entry})
                        continue
                    if index in table_roles:
                        findings.append({"type": "table_role_manifest_duplicate_index", "table": index})
                    table_roles[index] = entry

        # Table colors are selected per project.  Keep the neutral grayscale
        # values in the dated profile as a safe fallback, but allow a current
        # task to bind an explicit palette in its role manifest.  This keeps
        # color out of the permanent sample/template rules while still making
        # the chosen palette auditable and consistent across the DOCX.
        selected_palette = table_role_manifest_payload.get("table_palette")
        if selected_palette is not None:
            if not isinstance(selected_palette, dict):
                findings.append({"type": "table_palette_invalid_shape"})
            else:
                # Colorless edition (user decision 2026-10-17): no table fills,
                # black bold header text, black borders.
                if not is_no_fill(selected_palette.get("header_fill")) or not is_no_fill(selected_palette.get("alternate_row_fill")):
                    findings.append({"type": "table_palette_not_colorless", "field": "fill"})
                if str(selected_palette.get("header_font_color") or "").strip().upper() != "000000":
                    findings.append({"type": "table_palette_header_text_not_black"})
                if not str(selected_palette.get("source") or "").strip() or not str(selected_palette.get("rationale") or "").strip():
                    findings.append({"type": "table_palette_provenance_missing"})
                else:
                    table_profile["header_fill"] = "NONE"
                    table_profile["alternate_row_fill"] = "NONE"
                    table_profile["header_font_color"] = "000000"

        table_index = 0
        current_h1_text = ""
        recent_context: list[str] = []
        table_paragraphs = 0
        def section_landscape(section_pr: ET.Element | None, default: bool = False) -> bool:
            if section_pr is None:
                return default
            page_size = section_pr.find("w:pgSz", NS)
            if page_size is None:
                return default
            width = int(attr(page_size, "w") or 0)
            height = int(attr(page_size, "h") or 0)
            # 04-22：Word/WPS 按实际宽高排版；orient=landscape 而 w<h 的页面实际是纵向。
            # 标志和宽高不一致另报 section_orientation_geometry_mismatch。
            return width > height

        # In WordprocessingML a section's ``sectPr`` is stored on the final
        # paragraph of that section (or as the body's final child).  Therefore
        # the orientation found at a paragraph *after* a landscape break
        # belongs to the content before that break.  Precompute an orientation
        # for each body child so table checks are aligned with the physical
        # section rather than being shifted by one section.
        section_orientation_by_child: dict[int, bool] = {}
        section_start = 0
        default_orientation = False
        body_children = list(body)
        for child_index, child in enumerate(body_children):
            section_pr = (
                child
                if child.tag == f"{{{W}}}sectPr"
                else child.find("w:pPr/w:sectPr", NS)
                if child.tag == f"{{{W}}}p"
                else None
            )
            if section_pr is None:
                continue
            orientation = section_landscape(section_pr, default_orientation)
            for scoped_index in range(section_start, child_index + 1):
                section_orientation_by_child[scoped_index] = orientation
            section_start = child_index + 1
            default_orientation = orientation
        for scoped_index in range(section_start, len(body_children)):
            section_orientation_by_child[scoped_index] = default_orientation

        for child_index, child in enumerate(body_children):
            if child.tag == f"{{{W}}}p":
                style_id = paragraph_style_id(child)
                style = styles.get(style_id, {"name": style_id, "p": {}, "r": {}})
                if (
                    is_heading(style, 1)
                    or (
                        style_name_key(style) == "frontbodyheading"
                        and paragraph_text(child).startswith("附表")
                    )
                ) and paragraph_text(child):
                    current_h1_text = paragraph_text(child)
                if paragraph_text(child):
                    recent_context.append(paragraph_text(child))
                    recent_context = recent_context[-4:]
                continue
            if child.tag != f"{{{W}}}tbl":
                continue
            table_index += 1
            table = child
            rows = table.findall("w:tr", NS)
            max_columns = max((len(row.findall("w:tc", NS)) for row in rows), default=0)
            header_text = paragraph_text(rows[0]) if rows else ""
            table_context_text = " ".join(recent_context + [header_text])
            role_entry = table_roles.get(table_index)
            role = str(role_entry.get("role")) if role_entry else "missing"
            if role_entry is None:
                findings.append({"type": "table_role_manifest_missing_table", "table": table_index})
            elif str(role_entry.get("parent_heading", "")) != current_h1_text:
                findings.append({"type": "table_role_manifest_parent_heading_mismatch", "table": table_index, "expected": current_h1_text, "actual": role_entry.get("parent_heading")})
            elif not str(role_entry.get("context_anchor", "")).strip() or str(role_entry.get("context_anchor")) not in table_context_text:
                findings.append({"type": "table_role_manifest_context_anchor_mismatch", "table": table_index})
            elif role == "dense_body" and not str(role_entry.get("reason", "")).strip():
                findings.append({"type": "table_role_manifest_dense_reason_missing", "table": table_index})
            elif role == "dense_body" and max_columns < 8 and not any(cue in header_text for cue in DENSE_BODY_TABLE_CUES):
                findings.append({"type": "table_role_manifest_dense_semantics_mismatch", "table": table_index, "header": header_text[:120], "columns": max_columns})
            elif role == "financial_appendix_wide" and max_columns < 8:
                findings.append({"type": "table_role_manifest_role_geometry_mismatch", "table": table_index, "role": role, "columns": max_columns})
            elif role == "financial_appendix_narrow" and max_columns >= 8:
                findings.append({"type": "table_role_manifest_role_geometry_mismatch", "table": table_index, "role": role, "columns": max_columns})
            elif role in {"financial_appendix_wide", "financial_appendix_narrow"} and not re.search(r"附表|附件|附图", current_h1_text):
                findings.append({"type": "table_role_manifest_financial_parent_mismatch", "table": table_index, "parent": current_h1_text})
            elif role in {"financial_appendix_wide", "financial_appendix_narrow"} and not any(cue in table_context_text for cue in FINANCIAL_TABLE_CUES):
                findings.append({"type": "table_role_manifest_financial_semantics_mismatch", "table": table_index, "context": table_context_text[-240:]})
            elif role not in {"regular_body", "dense_body", "wide_body", "financial_appendix_wide", "financial_appendix_narrow"}:
                findings.append({"type": "table_role_manifest_invalid_role", "table": table_index, "role": role})
            elif role == "wide_body" and (max_columns < 6 or not bool(role_entry.get("landscape"))):
                findings.append({"type": "table_role_manifest_wide_body_geometry_mismatch", "table": table_index, "columns": max_columns, "landscape": role_entry.get("landscape")})

            # Bind the manifest's orientation claim to the physical section
            # that contains the table.  This is what catches a wide decision
            # table silently left in portrait mode; geometry checks below only
            # prove that landscape sections exist somewhere in the document.
            if role_entry is not None and "landscape" in role_entry:
                raw_landscape = role_entry.get("landscape")
                if isinstance(raw_landscape, bool):
                    expected_landscape = raw_landscape
                elif str(raw_landscape).strip().lower() in {"true", "1", "yes"}:
                    expected_landscape = True
                elif str(raw_landscape).strip().lower() in {"false", "0", "no"}:
                    expected_landscape = False
                else:
                    expected_landscape = None
                actual_landscape = section_orientation_by_child.get(child_index, default_orientation)
                if expected_landscape is not None and expected_landscape != actual_landscape:
                    findings.append({
                        "type": "table_section_orientation_mismatch",
                        "table": table_index,
                        "manifest_landscape": expected_landscape,
                        "actual_landscape": actual_landscape,
                    })
                appendix_number: int | None = None
                if role_entry is not None:
                    caption_match = re.search(
                        r"附表\s*3\s*[-—－]\s*([1-6])\b",
                        str(role_entry.get("context_anchor") or ""),
                    )
                    if caption_match:
                        appendix_number = int(caption_match.group(1))
                if appendix_number is None:
                    # ``recent_context`` may contain the preceding appendix
                    # heading; use the *last* heading occurrence so 3.5 does
                    # not inherit 3.4's landscape requirement.
                    h3_matches = list(
                        re.finditer(r"(?:^|\s)3\.([1-6])\s+", table_context_text)
                    )
                    if h3_matches:
                        appendix_number = int(h3_matches[-1].group(1))
                appendix_first_four = bool(
                    re.search(r"附表|附件|附图", current_h1_text)
                    and appendix_number is not None
                    and appendix_number <= 4
                )
                if (role == "wide_body" or appendix_first_four) and not actual_landscape:
                    findings.append({
                        "type": "required_wide_table_not_landscape",
                        "table": table_index,
                        "role": role,
                        "context": table_context_text[-160:],
                    })

            tbl_ind = table.find("w:tblPr/w:tblInd", NS)
            if tbl_ind is not None and attr(tbl_ind, "w") not in {None, "0"}:
                findings.append({"type": "table_indent", "table": table_index})
            borders = table.findall("w:tblPr/w:tblBorders/*", NS)
            border_state = {
                node.tag.rsplit("}", 1)[-1]: (attr(node, "val"), attr(node, "sz"))
                for node in borders
            }
            required_borders = {"top", "left", "bottom", "right", "insideH", "insideV"}
            table_border_colors = {str(attr(node, "color") or "").upper() for node in borders}
            table_border_colors |= {str(attr(node, "color") or "").upper() for node in table.findall(".//w:tcPr/w:tcBorders/*", NS)}
            if is_v3 and table_border_colors - {"000000", "AUTO", ""}:
                findings.append({"type": "table_border_color", "table": table_index, "actual": sorted(table_border_colors)})
            if set(border_state) != required_borders or any(value != (table_profile["border_style"], str(table_profile["border_size_eighth_points"])) for value in border_state.values()):
                findings.append({"type": "table_border_style", "table": table_index, "actual": border_state})
            if rows:
                if rows[0].find("w:trPr/w:tblHeader", NS) is None:
                    findings.append({"type": "table_header_not_repeated", "table": table_index})
                for row_index, row in enumerate(rows, 1):
                    if row.find("w:trPr/w:cantSplit", NS) is None:
                        findings.append({"type": "table_row_can_split", "table": table_index, "row": row_index})

            table_sizes: set[float] = set()
            header_fills = {
                str(attr(shading, "fill") or "").upper()
                for shading in (rows[0].findall("w:tc/w:tcPr/w:shd", NS) if rows else [])
            }
            if is_no_fill(table_profile["header_fill"]):
                if rows and header_fills - NO_FILL_VALUES:
                    findings.append({"type": "table_header_fill", "table": table_index, "expected": "none", "actual": sorted(header_fills)})
            elif rows and header_fills != {str(table_profile["header_fill"]).upper()}:
                findings.append({"type": "table_header_fill", "table": table_index, "actual": sorted(header_fills)})
            if rows:
                for paragraph in rows[0].findall(".//w:p", NS):
                    style_id = paragraph_style_id(paragraph)
                    style = styles.get(style_id, styles.get("Normal", {"p": {}, "r": {}}))
                    for run in paragraph.findall("w:r", NS):
                        if not "".join(node.text or "" for node in run.findall("w:t", NS)).strip():
                            continue
                        r_effective = merge(style.get("r", {}), properties(run.find("w:rPr", NS)))
                        if r_effective.get("bold") is not True or r_effective.get("color") != str(table_profile["header_font_color"]).upper():
                            findings.append({"type": "table_header_text_style", "table": table_index})
            for row_index, row in enumerate(rows[1:], 2):
                row_fills = {
                    str(attr(shading, "fill") or "").upper()
                    for shading in row.findall("w:tc/w:tcPr/w:shd", NS)
                }
                expected_fill = str(table_profile["alternate_row_fill"]).upper() if row_index % 2 == 1 and not is_no_fill(table_profile["alternate_row_fill"]) else None
                if expected_fill and row_fills != {expected_fill}:
                    findings.append({"type": "table_alternate_row_fill", "table": table_index, "row": row_index, "expected": expected_fill, "actual": sorted(row_fills)})
                if expected_fill is None and row_fills - NO_FILL_VALUES:
                    findings.append({"type": "table_alternate_row_fill", "table": table_index, "row": row_index, "expected": "none", "actual": sorted(row_fills)})

            grid_columns = len(table.findall("w:tblGrid/w:gridCol", NS))
            full_width_title_paragraphs = set()
            for title_row in table.findall("w:tr", NS)[:2]:
                title_cells = title_row.findall("w:tc", NS)
                span = title_cells[0].find("w:tcPr/w:gridSpan", NS) if len(title_cells) == 1 else None
                if span is not None and grid_columns and attr(span, "val") == str(grid_columns):
                    full_width_title_paragraphs.update(title_cells[0].findall("w:p", NS))
            for paragraph in table.findall(".//w:p", NS):
                if not paragraph_text(paragraph):
                    continue
                table_paragraphs += 1
                style_id = paragraph_style_id(paragraph)
                style = styles.get(style_id, styles.get("Normal", {"p": {}, "r": {}}))
                p_effective = merge(style.get("p", {}), properties(paragraph.find("w:pPr", NS)))
                # 南通标准模板（2026-10-24）：跨满整行的表内标题行（如"××项目总投资估算表"）居中。
                allowed_alignments = {"left", "center"} if paragraph in full_width_title_paragraphs else {"left"}
                if p_effective.get("alignment") not in allowed_alignments or has_nonzero_indent(p_effective.get("indent", {})):
                    findings.append({"type": "table_alignment_or_indent", "table": table_index, "table_paragraph": table_paragraphs})
                spacing = p_effective.get("spacing", {})
                if spacing.get("line") != str(round(float(table_profile["line_spacing_multiple"]) * 240)) or spacing.get("lineRule", "auto") != "auto" or spacing.get("before", "0") != "0" or spacing.get("after", "0") != "0":
                    findings.append({"type": "table_spacing", "table": table_index, "table_paragraph": table_paragraphs, "actual": spacing})
                for run in paragraph.findall("w:r", NS):
                    run_text = "".join(node.text or "" for node in run.findall("w:t", NS)).strip()
                    if not run_text:
                        continue
                    r_effective = merge(style.get("r", {}), properties(run.find("w:rPr", NS)))
                    if not valid_fangsong(r_effective.get("fonts", {})):
                        findings.append({"type": "table_non_fangsong", "table": table_index, "table_paragraph": table_paragraphs})
                    if r_effective.get("size_pt") is not None:
                        table_sizes.add(float(r_effective["size_pt"]))

            if role == "financial_appendix_wide":
                expected_sizes = {float(table_profile["financial_appendix_wide_size_pt"])}
            elif role == "financial_appendix_narrow":
                expected_sizes = {float(table_profile["financial_appendix_narrow_size_pt"])}
            elif role == "dense_body":
                expected_sizes = {float(value) for value in table_profile["dense_body_allowed_sizes_pt"]}
            elif role == "wide_body":
                # Project decision tables (表1-1, equipment and investment
                # details) are deliberately compacted to 9pt on a landscape
                # A4 page; this role is distinct from a dense portrait table.
                expected_sizes = {float(table_profile.get("wide_body_size_pt", 9))}
            elif role == "regular_body":
                expected_sizes = {float(table_profile["regular_body_size_pt"])}
            else:
                expected_sizes = set()
            if expected_sizes and (not table_sizes or not table_sizes.issubset(expected_sizes)):
                findings.append({"type": "table_font_size", "table": table_index, "role": role, "expected": sorted(expected_sizes), "actual": sorted(table_sizes)})

        unexpected_table_roles = sorted(set(table_roles) - set(range(1, table_index + 1)))
        if unexpected_table_roles:
            findings.append({"type": "table_role_manifest_unexpected_tables", "tables": unexpected_table_roles})

        section_properties = body.findall(".//w:sectPr", NS)
        page_number_restarts = 0
        for section_index, sect in enumerate(section_properties, 1):
            pg_sz = sect.find("w:pgSz", NS)
            pg_mar = sect.find("w:pgMar", NS)
            if pg_sz is None or pg_mar is None:
                findings.append({"type": "section_geometry_missing", "section": section_index})
                continue
            width = int(attr(pg_sz, "w") or 0)
            height = int(attr(pg_sz, "h") or 0)
            landscape = width > height
            orient_flag = str(attr(pg_sz, "orient") or "").lower()
            if orient_flag in {"landscape", "portrait"} and orient_flag != ("landscape" if landscape else "portrait"):
                findings.append({"type": "section_orientation_geometry_mismatch", "section": section_index, "orient": orient_flag, "actual": {"w": width, "h": height}})
            expected_size = A4_LANDSCAPE_TWIPS if landscape else A4_PORTRAIT_TWIPS
            expected_margins = landscape_margins if landscape else portrait_margins
            if not near(width, expected_size["w"]) or not near(height, expected_size["h"]):
                findings.append({"type": "section_paper_size", "section": section_index, "actual": {"w": width, "h": height}, "expected": expected_size})
            actual_margins = {key: int(attr(pg_mar, key) or 0) for key in expected_margins}
            if any(not near(actual_margins[key], expected) for key, expected in expected_margins.items()):
                findings.append({"type": "section_margins", "section": section_index, "orientation": "landscape" if landscape else "portrait", "actual": actual_margins, "expected": expected_margins})
            pg_num = sect.find("w:pgNumType", NS)
            if pg_num is not None and attr(pg_num, "start") == "1":
                page_number_restarts += 1
        if page_number_restarts != 1:
            findings.append({"type": "body_page_number_restart", "expected": 1, "actual": page_number_restarts})

        pending_section_children: list[ET.Element] = []
        for child in body:
            pending_section_children.append(child)
            section_end = child if child.tag == f"{{{W}}}sectPr" else child.find("w:pPr/w:sectPr", NS) if child.tag == f"{{{W}}}p" else None
            if section_end is None:
                continue
            pg_sz = section_end.find("w:pgSz", NS)
            pg_mar = section_end.find("w:pgMar", NS)
            if pg_sz is not None and pg_mar is not None:
                page_width = int(attr(pg_sz, "w") or 0)
                available_twips = page_width - sum(int(attr(pg_mar, key) or 0) for key in ("left", "right", "gutter"))
                available_emu = available_twips * 635
                for scoped_child in pending_section_children:
                    for extent in scoped_child.findall(".//wp:extent", NS):
                        if int(extent.attrib.get("cx", "0")) > available_emu:
                            findings.append({
                                "type": "figure_outside_text_area",
                                "width_emu": int(extent.attrib["cx"]),
                                "available_emu": available_emu,
                                "section_orientation": "landscape" if page_width > int(attr(pg_sz, "h") or 0) else "portrait",
                            })
            pending_section_children = []

        image_ratio_checked = 0
        image_ratio_skipped = 0
        relationship_targets: dict[str, str] = {}
        if "word/_rels/document.xml.rels" in names:
            relationships = ET.fromstring(archive.read("word/_rels/document.xml.rels"))
            for relationship in relationships:
                relationship_id = relationship.attrib.get("Id")
                target = relationship.attrib.get("Target")
                if relationship_id and target:
                    relationship_targets[relationship_id] = target
        for image_index, drawing in enumerate(body.findall(".//w:drawing", NS), 1):
            extent = drawing.find(".//wp:extent", NS)
            blip = drawing.find(".//a:blip", NS)
            relationship_id = blip.attrib.get(f"{{{R}}}embed") if blip is not None else None
            if extent is None or not relationship_id or relationship_id not in relationship_targets:
                image_ratio_skipped += 1
                continue
            target = relationship_targets[relationship_id].lstrip("/")
            media_path = posixpath.normpath(posixpath.join("word", target))
            if media_path not in names:
                image_ratio_skipped += 1
                continue
            dimensions = image_dimensions(archive.read(media_path))
            if dimensions is None:
                image_ratio_skipped += 1
                continue
            crop_node = drawing.find(".//a:srcRect", NS)
            crop = {
                key: int(crop_node.attrib.get(key, "0"))
                for key in ("l", "r", "t", "b")
            } if crop_node is not None else {}
            extent_width = int(extent.attrib.get("cx", "0"))
            extent_height = int(extent.attrib.get("cy", "0"))
            image_ratio_checked += 1
            if not displayed_ratio_matches_source(dimensions[0], dimensions[1], extent_width, extent_height, crop):
                findings.append({
                    "type": "image_aspect_ratio_mismatch",
                    "image": image_index,
                    "source_pixels": {"w": dimensions[0], "h": dimensions[1]},
                    "display_extent_emu": {"w": extent_width, "h": extent_height},
                    "crop": crop,
                })

        empty_header_parts = 0
        body_header_parts = 0
        for header_name in sorted(name for name in names if re.fullmatch(r"word/header\d+\.xml", name)):
            header_root = ET.fromstring(archive.read(header_name))
            header_text = "".join(node.text or "" for node in header_root.findall(".//w:t", NS)).strip()
            if not header_text:
                empty_header_parts += 1
                continue
            body_header_parts += 1
            for paragraph in header_root.findall(".//w:p", NS):
                if not paragraph_text(paragraph):
                    continue
                style_id = paragraph_style_id(paragraph)
                style = styles.get(style_id, styles.get("Normal", {"p": {}, "r": {}}))
                p_effective = merge(style.get("p", {}), properties(paragraph.find("w:pPr", NS)))
                if p_effective.get("alignment") != active_profile["header_footer"]["body_header_alignment"]:
                    findings.append({"type": "body_header_alignment", "part": header_name})
                required_border = active_profile["header_footer"].get("body_header_bottom_border")
                if required_border:
                    border = paragraph.find("w:pPr/w:pBdr/w:bottom", NS)
                    if border is None or attr(border, "val") != required_border:
                        findings.append({"type": "body_header_bottom_border", "part": header_name, "expected": required_border, "actual": attr(border, "val") if border is not None else None})
                for run in paragraph.findall("w:r", NS):
                    if not "".join(node.text or "" for node in run.findall("w:t", NS)).strip():
                        continue
                    r_effective = merge(style.get("r", {}), properties(run.find("w:rPr", NS)))
                    if not valid_fangsong(r_effective.get("fonts", {})):
                        findings.append({"type": "body_header_font", "part": header_name})
                    if r_effective.get("size_pt") != float(active_profile["header_footer"]["body_header_size_pt"]):
                        findings.append({"type": "body_header_size", "part": header_name, "actual": r_effective.get("size_pt")})
                    if r_effective.get("color") != str(active_profile["header_footer"]["body_header_color"]).upper():
                        findings.append({"type": "body_header_color", "part": header_name, "actual": r_effective.get("color")})
                    if active_profile["header_footer"].get("body_header_bold") and r_effective.get("bold") is not True:
                        findings.append({"type": "body_header_not_bold", "part": header_name})
        if empty_header_parts < 1 or body_header_parts < 1:
            findings.append({"type": "header_part_roles_missing", "empty": empty_header_parts, "body": body_header_parts})

        empty_footer_parts = 0
        body_footer_parts = 0
        footer_allowed_sizes = {float(value) for value in active_profile["header_footer"]["body_footer_allowed_sizes_pt"]}
        footer_allowed_colors = {str(value).upper() for value in active_profile["header_footer"]["body_footer_allowed_colors"]}
        for footer_name in sorted(name for name in names if re.fullmatch(r"word/footer\d+\.xml", name)):
            footer_root = ET.fromstring(archive.read(footer_name))
            footer_text = "".join(node.text or "" for node in footer_root.findall(".//w:t", NS)).strip()
            footer_instruction = " ".join((node.text or "").strip() for node in footer_root.findall(".//w:instrText", NS))
            if not footer_text and not footer_instruction:
                empty_footer_parts += 1
                continue
            body_footer_parts += 1
            if "PAGE" not in footer_instruction.upper() or footer_text.count("—") < 2:
                findings.append({"type": "body_footer_page_pattern", "part": footer_name})
            for paragraph in footer_root.findall(".//w:p", NS):
                if not paragraph_text(paragraph) and not paragraph_instruction(paragraph):
                    continue
                style_id = paragraph_style_id(paragraph)
                style = styles.get(style_id, styles.get("Normal", {"p": {}, "r": {}}))
                p_effective = merge(style.get("p", {}), properties(paragraph.find("w:pPr", NS)))
                if p_effective.get("alignment") != active_profile["header_footer"]["body_footer_alignment"]:
                    findings.append({"type": "body_footer_alignment", "part": footer_name})
                for run in paragraph.findall("w:r", NS):
                    if not "".join(node.text or "" for node in run.findall("w:t", NS)).strip():
                        continue
                    r_effective = merge(style.get("r", {}), properties(run.find("w:rPr", NS)))
                    if not valid_fangsong(r_effective.get("fonts", {})):
                        findings.append({"type": "body_footer_font", "part": footer_name})
                    if r_effective.get("size_pt") not in footer_allowed_sizes:
                        findings.append({"type": "body_footer_size", "part": footer_name, "actual": r_effective.get("size_pt")})
                    if r_effective.get("color") not in footer_allowed_colors:
                        findings.append({"type": "body_footer_color", "part": footer_name, "actual": r_effective.get("color")})
        if empty_footer_parts < 1 or body_footer_parts < 1:
            findings.append({"type": "footer_part_roles_missing", "empty": empty_footer_parts, "body": body_footer_parts})

        if any(name in names for name in ("word/comments.xml", "word/commentsExtended.xml")):
            findings.append({"type": "comments_present"})
        if document.findall(".//w:ins", NS) or document.findall(".//w:del", NS):
            findings.append({"type": "revisions_present"})
        if document.findall(".//w:highlight", NS):
            findings.append({"type": "highlight_present"})

    if is_v3:
        strict_path = Path(__file__).with_name("validate_formal_engineering_format.py")
        strict_spec = importlib.util.spec_from_file_location("beiming_formal_engineering_format_for_fs", strict_path)
        if strict_spec is None or strict_spec.loader is None:
            raise RuntimeError("formal engineering format validator unavailable")
        strict_module = importlib.util.module_from_spec(strict_spec)
        strict_spec.loader.exec_module(strict_module)
        strict_result = strict_module.validate_docx(docx)
        for issue in strict_result["issues"]:
            findings.append({"type": "formal_engineering_format", "detail": issue})

    return {
        "historical_artifact_review": historical_review,
        "review_mode": "historical_artifact_audit" if historical_review else "current_format_validation",
        "release_eligible": False,
        "format_profile_id": active_profile_id,
        "format_profile_path": str(active_profile_path),
        "format_profile_sha256": sha256(active_profile_path),
        "table_role_manifest_path": str(table_role_manifest.resolve()) if table_role_manifest else None,
        "table_role_manifest_sha256": sha256(table_role_manifest) if table_role_manifest and table_role_manifest.is_file() else None,
        "docx_path": str(docx.resolve()),
        "docx_sha256": sha256(docx),
        "metrics": {
            "body_table_count": table_index,
            "section_count": len(section_properties),
            "image_ratio_checked_count": image_ratio_checked,
            "image_ratio_skipped_count": image_ratio_skipped,
            "figure_caption_alignment": {"expected": expected_figure_caption_alignment, "origin": figure_caption_alignment_origin},
            "toc_outline_range": expected_toc_range if toc_instructions and any(toc_pattern.search(instruction) for instruction in toc_instructions) else "other_or_missing",
            "title_color_policy": "all_visible_explicit_black_v3" if is_v3 else "strict_black_v2" if active_profile_id == "FS_USER_FORMAT_20260904_V2" else "profile_or_black_historical",
        },
        "findings": findings,
        "finding_count": len(findings),
        "status": "PASS" if not findings else "FAIL",
    }


def validate_wps_evidence(
    evidence: dict[str, Any],
    docx_sha: str,
    docx_path: Path | None = None,
    evidence_path: Path | None = None,
    historical_review: bool = False,
) -> dict[str, Any]:
    findings = []
    evidence_profile_id = str(evidence.get("format_profile_id") or "")
    if evidence_profile_id not in SUPPORTED_PROFILE_IDS:
        findings.append("WPS_FORMAT_PROFILE_MISMATCH")
    elif evidence_profile_id != FORMAT_PROFILE_ID and not historical_review:
        findings.append("WPS_HISTORICAL_PROFILE_REVIEW_REQUIRED")
    active_profile = PROFILE_DATA.get(evidence_profile_id, FORMAT_PROFILE)
    if evidence.get("candidate_docx_sha256") != docx_sha:
        findings.append("WPS_DOCX_SHA_MISMATCH")
    candidate_path = resolve_evidence_path(evidence.get("candidate_docx_path"), evidence_path.parent if evidence_path else None)
    if candidate_path is None or not candidate_path.is_file():
        findings.append("WPS_CANDIDATE_DOCX_FILE_MISSING")
    else:
        if sha256(candidate_path) != docx_sha:
            findings.append("WPS_CANDIDATE_DOCX_FILE_SHA_MISMATCH")
        if docx_path is not None and candidate_path != docx_path.resolve():
            findings.append("WPS_CANDIDATE_DOCX_PATH_MISMATCH")

    for field in ("wps_export_pdf_sha256", "page_manifest_sha256", "wps_export_receipt_sha256", "reviewer"):
        if not str(evidence.get(field, "")).strip():
            findings.append(f"WPS_REQUIRED_FIELD_MISSING:{field}")

    pdf_path = resolve_evidence_path(evidence.get("wps_export_pdf_path"), evidence_path.parent if evidence_path else None)
    physical_pdf_pages = 0
    pdf_release: dict[str, Any] = {}
    docx_content_match: dict[str, Any] = {}
    export_receipt_report: dict[str, Any] = {}
    if pdf_path is None or not pdf_path.is_file():
        findings.append("WPS_EXPORT_PDF_FILE_MISSING")
    else:
        if sha256(pdf_path) != evidence.get("wps_export_pdf_sha256"):
            findings.append("WPS_EXPORT_PDF_SHA_MISMATCH")
        try:
            pdf_release = read_pdf_release_evidence(pdf_path, docx_path)
            physical_pdf_pages = int(pdf_release["page_count"])
            findings.extend(pdf_release.get("page_prefix_exclusion", {}).get("findings", []))
        except Exception as exc:
            findings.append(f"WPS_EXPORT_PDF_PARSE_FAIL:{type(exc).__name__}")
        if pdf_release:
            required_creator = str(active_profile["wps_release"]["required_pdf_creator_contains"])
            if required_creator.lower() not in str(pdf_release.get("creator", "")).lower():
                findings.append("WPS_EXPORT_PDF_CREATOR_MISMATCH")
            if docx_path is not None:
                try:
                    anchors = extract_docx_release_anchors(docx_path)
                except Exception as exc:
                    anchors = []
                    findings.append(f"WPS_DOCX_ANCHOR_EXTRACTION_FAIL:{type(exc).__name__}")
                pdf_text = str(pdf_release.get("normalized_text", ""))
                missing_anchors = [anchor for anchor in anchors if anchor not in pdf_text]
                if not anchors or missing_anchors:
                    findings.append(f"WPS_PDF_DOCX_TEXT_ANCHOR_MISMATCH:{len(missing_anchors)}")
                try:
                    visible_blocks = extract_docx_visible_blocks(docx_path)
                    docx_content_match = ordered_block_match(visible_blocks, pdf_text)
                except Exception as exc:
                    visible_blocks = []
                    findings.append(f"WPS_DOCX_VISIBLE_CONTENT_EXTRACTION_FAIL:{type(exc).__name__}")
                if not visible_blocks or docx_content_match.get("coverage") != 1.0:
                    missing_count = len(docx_content_match.get("missing", []))
                    findings.append(f"WPS_PDF_DOCX_FULL_CONTENT_MISMATCH:{missing_count}")

    receipt_path = resolve_evidence_path(evidence.get("wps_export_receipt_path"), evidence_path.parent if evidence_path else None)
    if receipt_path is None or not receipt_path.is_file():
        findings.append("WPS_EXPORT_RECEIPT_FILE_MISSING")
    elif sha256(receipt_path) != evidence.get("wps_export_receipt_sha256"):
        findings.append("WPS_EXPORT_RECEIPT_SHA_MISMATCH")
    elif docx_path is not None and pdf_path is not None and pdf_path.is_file():
        export_receipt_report = validate_wps_export_receipt(
            receipt_path,
            docx_path,
            docx_sha,
            pdf_path,
            str(evidence.get("wps_export_pdf_sha256", "")),
            expected_profile_id=evidence_profile_id if evidence_profile_id in SUPPORTED_PROFILE_IDS else None,
        )
        if export_receipt_report.get("status") != "PASS":
            findings.extend(export_receipt_report.get("findings", []))

    manifest_path = resolve_evidence_path(evidence.get("page_manifest_path"), evidence_path.parent if evidence_path else None)
    manifest_payload: dict[str, Any] = {}
    physical_page_numbers: list[int] = []
    manifest_page_paths: dict[int, Path] = {}
    manifest_page_shas: dict[int, str] = {}
    if manifest_path is None or not manifest_path.is_file():
        findings.append("WPS_PAGE_MANIFEST_FILE_MISSING")
    else:
        if sha256(manifest_path) != evidence.get("page_manifest_sha256"):
            findings.append("WPS_PAGE_MANIFEST_SHA_MISMATCH")
        try:
            manifest_payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            findings.append("WPS_PAGE_MANIFEST_INVALID_JSON")
        if manifest_payload:
            manifest_profile_id = str(manifest_payload.get("format_profile_id") or "")
            if manifest_profile_id and manifest_profile_id != evidence_profile_id:
                findings.append("WPS_PAGE_MANIFEST_PROFILE_MISMATCH")
            if manifest_payload.get("candidate_docx_sha256") != docx_sha:
                findings.append("WPS_PAGE_MANIFEST_DOCX_SHA_MISMATCH")
            if manifest_payload.get("wps_export_pdf_sha256") != evidence.get("wps_export_pdf_sha256"):
                findings.append("WPS_PAGE_MANIFEST_PDF_SHA_MISMATCH")
            entries = manifest_payload.get("pages", [])
            if not isinstance(entries, list):
                findings.append("WPS_PAGE_MANIFEST_PAGES_INVALID")
                entries = []
            for entry in entries:
                try:
                    page_number = int(entry["page"])
                except (KeyError, TypeError, ValueError):
                    findings.append("WPS_PAGE_MANIFEST_PAGE_ENTRY_INVALID")
                    continue
                page_path = resolve_evidence_path(entry.get("path"), manifest_path.parent)
                if page_path is None or not page_path.is_file():
                    findings.append(f"WPS_RENDERED_PAGE_FILE_MISSING:{page_number}")
                else:
                    if sha256(page_path) != entry.get("sha256"):
                        findings.append(f"WPS_RENDERED_PAGE_SHA_MISMATCH:{page_number}")
                    if image_dimensions(page_path.read_bytes()) is None:
                        findings.append(f"WPS_RENDERED_PAGE_NOT_IMAGE:{page_number}")
                    manifest_page_paths[page_number] = page_path
                    manifest_page_shas[page_number] = str(entry.get("sha256", ""))
                physical_page_numbers.append(page_number)

    page_count = int(evidence.get("wps_native_page_count", 0))
    page_numbers = evidence.get("rendered_page_numbers", [])
    expected_page_numbers = list(range(1, page_count + 1))
    if page_count <= 0 or page_numbers != expected_page_numbers or physical_page_numbers != expected_page_numbers:
        findings.append("WPS_PAGE_MANIFEST_NOT_CONTIGUOUS")
    if physical_pdf_pages and physical_pdf_pages != page_count:
        findings.append("WPS_PDF_PAGE_COUNT_MISMATCH")
    expected_dpi = int(active_profile["wps_release"]["standard_render_dpi"])
    if int(evidence.get("render_dpi", 0)) != expected_dpi:
        findings.append("WPS_RENDER_DPI_MISMATCH")
    try:
        renderer_path, renderer_sha = pdftoppm_identity()
    except Exception as exc:
        renderer_path, renderer_sha = Path(), ""
        findings.append(f"WPS_RENDERER_UNAVAILABLE:{type(exc).__name__}")
    if renderer_sha:
        if evidence.get("renderer_name") != active_profile["wps_release"]["standard_page_renderer"]:
            findings.append("WPS_RENDERER_NAME_MISMATCH")
        if resolve_evidence_path(evidence.get("renderer_path")) != renderer_path or evidence.get("renderer_sha256") != renderer_sha:
            findings.append("WPS_RENDERER_IDENTITY_MISMATCH")
    if pdf_path is not None and pdf_path.is_file() and physical_pdf_pages > 0 and manifest_page_paths:
        try:
            with tempfile.TemporaryDirectory(prefix="beiming-wps-rerender-") as render_tmp:
                rerendered, _, _ = render_pdf_pages(pdf_path, Path(render_tmp), expected_dpi)
                if len(rerendered) != physical_pdf_pages:
                    findings.append("WPS_RERENDER_PAGE_COUNT_MISMATCH")
                for page_number, rerendered_path in enumerate(rerendered, 1):
                    manifest_path_for_page = manifest_page_paths.get(page_number)
                    if manifest_path_for_page is None:
                        findings.append(f"WPS_RERENDER_PAGE_UNBOUND:{page_number}")
                        continue
                    if sha256(rerendered_path) != manifest_page_shas.get(page_number):
                        findings.append(f"WPS_RERENDER_PIXEL_BINDING_MISMATCH:{page_number}")
                    rendered_dimensions = image_dimensions(rerendered_path.read_bytes())
                    manifest_dimensions = image_dimensions(manifest_path_for_page.read_bytes())
                    if rendered_dimensions != manifest_dimensions:
                        findings.append(f"WPS_RERENDER_DIMENSION_MISMATCH:{page_number}")
        except Exception as exc:
            findings.append(f"WPS_RERENDER_FAIL:{type(exc).__name__}")
    if evidence.get("reviewed_page_range") != f"1-{page_count}" or not evidence.get("all_pages_reviewed", False):
        findings.append("WPS_ALL_PAGES_NOT_REVIEWED")
    if evidence.get("review_feedback_revision") != evidence.get("current_feedback_revision") or not evidence.get("reviewed_from_page_one", False):
        findings.append("WPS_FEEDBACK_INVALIDATION_FIT_FAIL")
    for field in ("toc_field_refresh_status", "page_field_refresh_status", "image_aspect_ratio_review_status"):
        if evidence.get(field) != "PASS":
            findings.append(f"WPS_REQUIRED_REVIEW_STATUS_FAIL:{field}")
    if evidence.get("wps_pdf_mode") == "image_due_restricted_font":
        if evidence.get("font_embedding_status") == "PASS" or evidence.get("text_search_copy_status") == "PASS":
            findings.append("WPS_IMAGE_PDF_EVIDENCE_SPLIT_FAIL")
    if active_profile["wps_release"].get("text_pdf_required_for_release") and evidence.get("wps_pdf_mode") != "text":
        findings.append("WPS_TEXT_PDF_REQUIRED_FOR_RELEASE")
    return {
        "status": "PASS" if not findings else "FAIL",
        "historical_artifact_review": historical_review,
        "review_mode": "historical_artifact_audit" if historical_review else "current_wps_evidence_validation",
        "release_eligible": False,
        "findings": findings,
        "evidence_path": str(evidence_path.resolve()) if evidence_path else None,
        "evidence_sha256": sha256(evidence_path) if evidence_path and evidence_path.is_file() else None,
        "physical_pdf_page_count": physical_pdf_pages,
        "physical_page_numbers": physical_page_numbers,
        "pdf_creator": pdf_release.get("creator") if pdf_release else None,
        "pdf_producer": pdf_release.get("producer") if pdf_release else None,
        "pdf_raw_text": pdf_release.get("raw_text") if pdf_release else None,
        "pdf_page_prefix_exclusion": pdf_release.get("page_prefix_exclusion") if pdf_release else None,
        "renderer_path": str(renderer_path) if renderer_sha else None,
        "renderer_sha256": renderer_sha or None,
        "render_dpi": expected_dpi,
        "docx_visible_content_match": docx_content_match,
        "wps_export_receipt": export_receipt_report,
        "candidate_docx_sha256": docx_sha,
        "wps_export_pdf_sha256": evidence.get("wps_export_pdf_sha256"),
        "page_manifest_sha256": evidence.get("page_manifest_sha256"),
        "current_feedback_revision": evidence.get("current_feedback_revision"),
        "review_feedback_revision": evidence.get("review_feedback_revision"),
    }


def minimal_docx(
    path: Path,
    *,
    font: str = "仿宋",
    table_align: str = "left",
    table_indent_chars: str = "0",
    table_size_half_points: int = 24,
    chapter_page_break_before: bool = True,
    chapter_blank_paragraphs: int = 0,
    chapter_title: str = "第一章 概述",
    toc_range: str = "1-2",
    automatic_chapter_number: bool = False,
    include_cover_roles: bool = True,
    include_headers_footers: bool = True,
    include_table_borders: bool = True,
    include_alternate_fill: bool = True,
    table_header_text: str = "指标",
    format_profile_id: str = FORMAT_PROFILE_ID,
) -> None:
    page_break_before = '<w:pageBreakBefore/>' if chapter_page_break_before else ""
    blank_paragraphs = "".join("<w:p/>" for _ in range(chapter_blank_paragraphs))
    heading_numbering = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>' if automatic_chapter_number else ""
    visible_chapter_title = "概述" if automatic_chapter_number else chapter_title
    cover_xml = '''
  <w:p><w:pPr><w:pStyle w:val="CoverProject"/></w:pPr><w:r><w:t>示例项目名称</w:t></w:r></w:p>
  <w:p><w:pPr><w:pStyle w:val="CoverReport"/></w:pPr><w:r><w:t>可行性研究报告</w:t></w:r></w:p>
  <w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:color="1F6B4F" w:sz="18" w:space="8"/></w:pBdr><w:jc w:val="center"/></w:pPr></w:p>
  <w:p><w:pPr><w:pStyle w:val="CoverMeta"/></w:pPr><w:r><w:t>建设单位：示例建设单位</w:t></w:r></w:p>
  <w:p><w:pPr><w:pStyle w:val="CoverMeta"/></w:pPr><w:r><w:t>编制日期：二〇二六年八月</w:t></w:r></w:p>
  <w:p><w:pPr><w:pStyle w:val="FrontMatterTitle"/></w:pPr><w:r><w:t>目  录</w:t></w:r></w:p>''' if include_cover_roles else '<w:p><w:r><w:t>封面标题</w:t></w:r></w:p>'
    border_xml = '''<w:tblBorders>
      <w:top w:val="single" w:sz="4" w:color="auto"/><w:left w:val="single" w:sz="4" w:color="auto"/>
      <w:bottom w:val="single" w:sz="4" w:color="auto"/><w:right w:val="single" w:sz="4" w:color="auto"/>
      <w:insideH w:val="single" w:sz="4" w:color="auto"/><w:insideV w:val="single" w:sz="4" w:color="auto"/>
    </w:tblBorders>''' if include_table_borders else ""
    alternate_fill = '<w:shd w:fill="F4F8F6"/>' if include_alternate_fill else ""
    empty_section_refs = '<w:headerReference w:type="default" r:id="rId2"/><w:footerReference w:type="default" r:id="rId3"/>' if include_headers_footers else ""
    body_section_refs = '<w:headerReference w:type="default" r:id="rId4"/><w:footerReference w:type="default" r:id="rId5"/>' if include_headers_footers else ""
    styles = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="{W}">
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:jc w:val="both"/><w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="auto"/><w:ind w:firstLineChars="200"/></w:pPr><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/><w:color w:val="111111"/><w:sz w:val="28"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr>{page_break_before}{heading_numbering}<w:jc w:val="left"/><w:ind w:left="0" w:firstLineChars="0"/></w:pPr><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/><w:b/><w:color w:val="111111"/><w:sz w:val="32"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="left"/><w:ind w:left="0" w:firstLineChars="0"/></w:pPr><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/><w:b/><w:color w:val="000000"/><w:sz w:val="30"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="CoverProject"><w:name w:val="Cover Project"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="center"/></w:pPr><w:rPr><w:rFonts w:ascii="Songti SC" w:hAnsi="Songti SC" w:eastAsia="Songti SC"/><w:b/><w:color w:val="111111"/><w:sz w:val="44"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="CoverReport"><w:name w:val="Cover Report"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="center"/></w:pPr><w:rPr><w:rFonts w:ascii="Songti SC" w:hAnsi="Songti SC" w:eastAsia="Songti SC"/><w:b/><w:color w:val="111111"/><w:sz w:val="60"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="CoverMeta"><w:name w:val="Cover Meta"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="center"/></w:pPr><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}"/><w:color w:val="111111"/><w:sz w:val="30"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="FrontMatterTitle"><w:name w:val="Front Matter Title"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="center"/></w:pPr><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}"/><w:b/><w:color w:val="111111"/><w:sz w:val="36"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Header"><w:name w:val="header"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="right"/><w:ind w:firstLineChars="0"/></w:pPr><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/><w:color w:val="8A8A8A"/><w:sz w:val="18"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Footer"><w:name w:val="footer"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="center"/><w:ind w:firstLineChars="0"/></w:pPr><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/><w:color w:val="666666"/><w:sz w:val="20"/></w:rPr></w:style>
</w:styles>'''
    document = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{W}" xmlns:r="{R}"><w:body>
  {cover_xml}
  <w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText>TOC \\o "{toc_range}" \\h \\z \\u</w:instrText></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>
  <w:p><w:pPr><w:sectPr>{empty_section_refs}<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1531" w:right="1417" w:bottom="1417" w:left="1701" w:header="737" w:footer="737" w:gutter="0"/></w:sectPr></w:pPr></w:p>
  {blank_paragraphs}
  <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>{visible_chapter_title}</w:t></w:r></w:p>
  <w:p><w:r><w:t>项目依据需求配置建设内容和实施方案。</w:t></w:r></w:p>
  <w:tbl><w:tblPr><w:tblInd w:w="0" w:type="dxa"/>{border_xml}</w:tblPr>
    <w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:shd w:fill="164A38"/></w:tcPr><w:p><w:pPr><w:jc w:val="{table_align}"/><w:spacing w:before="0" w:after="0" w:line="264" w:lineRule="auto"/><w:ind w:firstLineChars="{table_indent_chars}"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/><w:b/><w:color w:val="FFFFFF"/><w:sz w:val="{table_size_half_points}"/></w:rPr><w:t>{table_header_text}</w:t></w:r></w:p></w:tc></w:tr>
    <w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr/><w:p><w:pPr><w:jc w:val="{table_align}"/><w:spacing w:before="0" w:after="0" w:line="264" w:lineRule="auto"/><w:ind w:firstLineChars="{table_indent_chars}"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/><w:sz w:val="{table_size_half_points}"/></w:rPr><w:t>数据一</w:t></w:r></w:p></w:tc></w:tr>
    <w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr>{alternate_fill}</w:tcPr><w:p><w:pPr><w:jc w:val="{table_align}"/><w:spacing w:before="0" w:after="0" w:line="264" w:lineRule="auto"/><w:ind w:firstLineChars="{table_indent_chars}"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/><w:sz w:val="{table_size_half_points}"/></w:rPr><w:t>数据二</w:t></w:r></w:p></w:tc></w:tr>
  </w:tbl>
  <w:sectPr>{body_section_refs}<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1531" w:right="1417" w:bottom="1417" w:left="1701" w:header="737" w:footer="737" w:gutter="0"/><w:pgNumType w:start="1"/></w:sectPr>
</w:body></w:document>'''
    numbering = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="1"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="chineseCounting"/><w:lvlText w:val="第%1章"/></w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="1"/></w:num></w:numbering>''' if automatic_chapter_number else ""
    numbering_type = '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>' if automatic_chapter_number else ""
    header_footer_types = '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/><Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/><Override PartName="/word/header2.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/><Override PartName="/word/footer2.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>' if include_headers_footers else ""
    content_types = f'''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>{numbering_type}{header_footer_types}</Types>'''
    rels = f'''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>'''
    header_footer_rels = f'''<Relationship Id="rId2" Type="{R}/header" Target="header1.xml"/><Relationship Id="rId3" Type="{R}/footer" Target="footer1.xml"/><Relationship Id="rId4" Type="{R}/header" Target="header2.xml"/><Relationship Id="rId5" Type="{R}/footer" Target="footer2.xml"/>''' if include_headers_footers else ""
    numbering_rel = f'<Relationship Id="rId6" Type="{R}/numbering" Target="numbering.xml"/>' if automatic_chapter_number else ""
    doc_rels = f'''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{R}/styles" Target="styles.xml"/>{header_footer_rels}{numbering_rel}</Relationships>'''
    empty_header = f'''<?xml version="1.0" encoding="UTF-8"?><w:hdr xmlns:w="{W}"><w:p/></w:hdr>'''
    empty_footer = f'''<?xml version="1.0" encoding="UTF-8"?><w:ftr xmlns:w="{W}"><w:p/></w:ftr>'''
    body_header = f'''<?xml version="1.0" encoding="UTF-8"?><w:hdr xmlns:w="{W}"><w:p><w:pPr><w:pStyle w:val="Header"/></w:pPr><w:r><w:t>示例项目名称可行性研究报告</w:t></w:r></w:p></w:hdr>'''
    body_footer = f'''<?xml version="1.0" encoding="UTF-8"?><w:ftr xmlns:w="{W}"><w:p><w:pPr><w:pStyle w:val="Footer"/></w:pPr><w:r><w:t>— </w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> PAGE </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:rPr><w:color w:val="777777"/><w:sz w:val="21"/></w:rPr><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r><w:r><w:t> —</w:t></w:r></w:p></w:ftr>'''
    if format_profile_id == "FS_USER_FORMAT_20260923_V3":
        for previous in ("111111", "8A8A8A", "666666"):
            styles = styles.replace(previous, "000000")
        styles = styles.replace("Songti SC", font)
        document = document.replace("1F6B4F", "000000").replace('<w:shd w:fill="164A38"/>', "").replace('<w:shd w:fill="F4F8F6"/>', "")
        document = document.replace('<w:b/><w:color w:val="FFFFFF"/>', '<w:b/><w:color w:val="000000"/>')
        body_footer = body_footer.replace("777777", "000000")
        # 2026-10-24 南通标准模板页眉：四号加粗、居中、下边框双横线。
        styles = styles.replace(
            '<w:style w:type="paragraph" w:styleId="Header"><w:name w:val="header"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="right"/>',
            '<w:style w:type="paragraph" w:styleId="Header"><w:name w:val="header"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="center"/>',
        ).replace('<w:color w:val="000000"/><w:sz w:val="18"/></w:rPr></w:style>', '<w:b/><w:color w:val="000000"/><w:sz w:val="28"/></w:rPr></w:style>', 1)
        body_header = body_header.replace(
            '<w:pPr><w:pStyle w:val="Header"/></w:pPr>',
            '<w:pPr><w:pStyle w:val="Header"/><w:pBdr><w:bottom w:val="double" w:color="auto" w:sz="8" w:space="0"/></w:pBdr></w:pPr>',
        )
        # A physical cached TOC entry with PAGEREF keeps the fixture honest.
        toc_marker = '</w:instrText></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>'
        toc_result = '</w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>第一章 概述</w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> PAGEREF _FixtureChapter </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>'
        document = document.replace(toc_marker, toc_result, 1)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)
        archive.writestr("word/styles.xml", styles)
        archive.writestr("word/_rels/document.xml.rels", doc_rels)
        if automatic_chapter_number:
            archive.writestr("word/numbering.xml", numbering)
        if include_headers_footers:
            archive.writestr("word/header1.xml", empty_header)
            archive.writestr("word/footer1.xml", empty_footer)
            archive.writestr("word/header2.xml", body_header)
            archive.writestr("word/footer2.xml", body_footer)


def self_test() -> dict[str, Any]:
    rows = []
    with tempfile.TemporaryDirectory(prefix="beiming-word-layout-") as tmp:
        root = Path(tmp)

        def inspect_fixture(
            path: Path,
            role: str = "regular_body",
            reason: str = "",
            parent_heading: str = "第一章 概述",
            context_anchor: str = "指标",
        ) -> dict[str, Any]:
            manifest = path.with_suffix(".table-roles.json")
            manifest.write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "format_profile_id": FORMAT_PROFILE_ID,
                        "candidate_docx_sha256": sha256(path),
                        "tables": [{"index": 1, "role": role, "reason": reason, "parent_heading": parent_heading, "context_anchor": context_anchor}],
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            return inspect_docx(path, table_role_manifest=manifest)

        good = root / "good.docx"
        minimal_docx(good)
        good_result = inspect_fixture(good)
        pdf = root / "good-wps.pdf"
        write_selftest_wps_pdf(pdf, visible_text=" ".join(extract_docx_visible_blocks(good)))
        rendered_root = root / "rendered"
        rendered_root.mkdir()
        rendered_pages, renderer_path, renderer_sha = render_pdf_pages(
            pdf,
            rendered_root,
            int(FORMAT_PROFILE["wps_release"]["standard_render_dpi"]),
        )
        page_image = rendered_pages[0]
        page_manifest = root / "page-manifest.json"
        page_manifest.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "candidate_docx_sha256": good_result["docx_sha256"],
                    "wps_export_pdf_sha256": sha256(pdf),
                    "pages": [{"page": 1, "path": str(page_image), "sha256": sha256(page_image)}],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        export_receipt = root / "wps-export-receipt.json"
        write_selftest_export_receipt(export_receipt, good, pdf)
        evidence_path = root / "wps-evidence.json"
        good_evidence = {
            "format_profile_id": FORMAT_PROFILE_ID,
            "candidate_docx_path": str(good), "candidate_docx_sha256": good_result["docx_sha256"],
            "wps_export_pdf_path": str(pdf), "wps_export_pdf_sha256": sha256(pdf),
            "wps_export_receipt_path": str(export_receipt), "wps_export_receipt_sha256": sha256(export_receipt),
            "page_manifest_path": str(page_manifest), "page_manifest_sha256": sha256(page_manifest),
            "reviewer": "independent", "wps_native_page_count": 1,
            "rendered_page_numbers": [1], "reviewed_page_range": "1-1", "all_pages_reviewed": True,
            "renderer_name": FORMAT_PROFILE["wps_release"]["standard_page_renderer"],
            "renderer_path": str(renderer_path), "renderer_sha256": renderer_sha,
            "render_dpi": int(FORMAT_PROFILE["wps_release"]["standard_render_dpi"]),
            "current_feedback_revision": 1, "review_feedback_revision": 1, "reviewed_from_page_one": True,
            "wps_pdf_mode": "text", "font_embedding_status": "PASS", "text_search_copy_status": "PASS",
            "toc_field_refresh_status": "PASS", "page_field_refresh_status": "PASS",
            "image_aspect_ratio_review_status": "PASS",
        }
        evidence_path.write_text(json.dumps(good_evidence, ensure_ascii=False, indent=2), encoding="utf-8")
        evidence_result = validate_wps_evidence(good_evidence, good_result["docx_sha256"], good, evidence_path)
        rows.append({"id": "WL1", "name": "valid feasibility DOCX and WPS evidence", "expected": "PASS", "actual": "PASS" if good_result["status"] == evidence_result["status"] == "PASS" else "FAIL", "matched": good_result["status"] == evidence_result["status"] == "PASS"})

        centered = root / "centered.docx"
        minimal_docx(centered, table_align="center", table_indent_chars="200")
        centered_result = inspect_fixture(centered)
        rows.append({"id": "WL2", "name": "centered indented table fails", "expected": "FAIL", "actual": centered_result["status"], "matched": centered_result["status"] == "FAIL"})

        wrong_font = root / "songti.docx"
        minimal_docx(wrong_font, font="宋体")
        wrong_font_result = inspect_fixture(wrong_font)
        rows.append({"id": "WL3", "name": "noncover Songti fails feasibility profile", "expected": "FAIL", "actual": wrong_font_result["status"], "matched": wrong_font_result["status"] == "FAIL"})

        missing_page = dict(good_evidence)
        missing_page["rendered_page_numbers"] = []
        missing_page_result = validate_wps_evidence(missing_page, good_result["docx_sha256"], good, evidence_path)
        rows.append({"id": "WL4", "name": "missing WPS page fails", "expected": "FAIL", "actual": missing_page_result["status"], "matched": missing_page_result["status"] == "FAIL"})

        image_false_pass = dict(good_evidence)
        image_false_pass["wps_pdf_mode"] = "image_due_restricted_font"
        image_result = validate_wps_evidence(image_false_pass, good_result["docx_sha256"], good, evidence_path)
        rows.append({"id": "WL5", "name": "image PDF cannot pass font and search", "expected": "FAIL", "actual": image_result["status"], "matched": image_result["status"] == "FAIL"})

        missing_chapter_break = root / "missing-chapter-break.docx"
        minimal_docx(missing_chapter_break, chapter_page_break_before=False)
        missing_chapter_break_result = inspect_fixture(missing_chapter_break)
        rows.append({"id": "WL6", "name": "every body Heading 1 must start a new page", "expected": "FAIL", "actual": missing_chapter_break_result["status"], "matched": missing_chapter_break_result["status"] == "FAIL"})

        undersized_regular_table = root / "undersized-regular-table.docx"
        minimal_docx(undersized_regular_table, table_size_half_points=18)
        undersized_regular_table_result = inspect_fixture(undersized_regular_table)
        rows.append({"id": "WL7", "name": "ordinary body table must use 12pt text", "expected": "FAIL", "actual": undersized_regular_table_result["status"], "matched": undersized_regular_table_result["status"] == "FAIL"})

        financial_table = root / "financial-appendix-table.docx"
        minimal_docx(financial_table, chapter_title="第十三章 附表、附图和附件", table_size_half_points=18, table_header_text="财务评价指标")
        financial_table_result = inspect_fixture(
            financial_table,
            role="financial_appendix_narrow",
            parent_heading="第十三章 附表、附图和附件",
            context_anchor="财务评价指标",
        )
        rows.append({"id": "WL8", "name": "V3 financial appendix table rejects 9pt text", "expected": "FAIL", "actual": financial_table_result["status"], "matched": financial_table_result["status"] == "FAIL"})

        blank_push = root / "blank-paragraph-page-push.docx"
        minimal_docx(blank_push, chapter_blank_paragraphs=3)
        blank_push_result = inspect_fixture(blank_push)
        rows.append({"id": "WL9", "name": "blank paragraphs cannot be used to push a chapter", "expected": "FAIL", "actual": blank_push_result["status"], "matched": blank_push_result["status"] == "FAIL"})

        toc_too_deep = root / "toc-depth-1-3.docx"
        minimal_docx(toc_too_deep, toc_range="1-3")
        toc_too_deep_result = inspect_fixture(toc_too_deep)
        rows.append({"id": "WL10", "name": "feasibility TOC must contain levels 1-2 only", "expected": "FAIL", "actual": toc_too_deep_result["status"], "matched": toc_too_deep_result["status"] == "FAIL"})

        distorted = displayed_ratio_matches_source(1000, 1000, 2000000, 1000000)
        rows.append({"id": "WL11", "name": "non-proportional image display fails", "expected": "FAIL", "actual": "PASS" if distorted else "FAIL", "matched": not distorted})

        stale_profile = dict(good_evidence)
        stale_profile["format_profile_id"] = "legacy"
        stale_profile_result = validate_wps_evidence(stale_profile, good_result["docx_sha256"], good, evidence_path)
        rows.append({"id": "WL12", "name": "WPS evidence must bind current format profile", "expected": "FAIL", "actual": stale_profile_result["status"], "matched": stale_profile_result["status"] == "FAIL"})

        stale_fields = dict(good_evidence)
        stale_fields["toc_field_refresh_status"] = "STALE"
        stale_fields_result = validate_wps_evidence(stale_fields, good_result["docx_sha256"], good, evidence_path)
        rows.append({"id": "WL13", "name": "TOC and page fields must be refreshed", "expected": "FAIL", "actual": stale_fields_result["status"], "matched": stale_fields_result["status"] == "FAIL"})

        automatic_numbering = root / "automatic-chapter-numbering.docx"
        minimal_docx(automatic_numbering, automatic_chapter_number=True)
        automatic_numbering_result = inspect_fixture(automatic_numbering, parent_heading="概述")
        rows.append({"id": "WL14", "name": "native automatic Chinese chapter numbering passes", "expected": "PASS", "actual": automatic_numbering_result["status"], "matched": automatic_numbering_result["status"] == "PASS"})

        no_headers = root / "missing-header-footer.docx"
        minimal_docx(no_headers, include_headers_footers=False)
        no_headers_result = inspect_fixture(no_headers)
        rows.append({"id": "WL15", "name": "missing cover/body header-footer roles fail", "expected": "FAIL", "actual": no_headers_result["status"], "matched": no_headers_result["status"] == "FAIL"})

        plain_header = root / "plain-single-line-header.docx"
        minimal_docx(plain_header)
        with zipfile.ZipFile(plain_header) as source:
            parts = {name: source.read(name) for name in source.namelist()}
        parts["word/header2.xml"] = re.sub(rb"<w:pBdr>.*?</w:pBdr>", b"", parts["word/header2.xml"])
        with zipfile.ZipFile(plain_header, "w", zipfile.ZIP_DEFLATED) as target:
            for name, data in parts.items():
                target.writestr(name, data)
        plain_header_result = inspect_fixture(plain_header)
        plain_header_types = {item.get("type") for item in plain_header_result.get("findings", [])}
        rows.append({"id": "WL27", "name": "body header without double bottom rule fails", "expected": "FAIL", "actual": plain_header_result["status"], "matched": plain_header_result["status"] == "FAIL" and "body_header_bottom_border" in plain_header_types})

        no_borders = root / "missing-table-borders.docx"
        minimal_docx(no_borders, include_table_borders=False)
        no_borders_result = inspect_fixture(no_borders)
        rows.append({"id": "WL16", "name": "missing table border grammar fails", "expected": "FAIL", "actual": no_borders_result["status"], "matched": no_borders_result["status"] == "FAIL"})

        no_cover_roles = root / "missing-cover-roles.docx"
        minimal_docx(no_cover_roles, include_cover_roles=False)
        no_cover_roles_result = inspect_fixture(no_cover_roles)
        rows.append({"id": "WL17", "name": "missing formal cover role styles fail", "expected": "FAIL", "actual": no_cover_roles_result["status"], "matched": no_cover_roles_result["status"] == "FAIL"})

        no_table_roles_result = inspect_docx(good)
        rows.append({"id": "WL18", "name": "table role manifest is mandatory", "expected": "FAIL", "actual": no_table_roles_result["status"], "matched": no_table_roles_result["status"] == "FAIL"})

        page_image.write_bytes(b"tampered-render")
        tampered_page_result = validate_wps_evidence(good_evidence, good_result["docx_sha256"], good, evidence_path)
        rows.append({"id": "WL19", "name": "rendered page hash drift fails physical WPS evidence", "expected": "FAIL", "actual": tampered_page_result["status"], "matched": tampered_page_result["status"] == "FAIL"})

        dense_bypass = root / "fake-dense-body.docx"
        minimal_docx(dense_bypass, table_size_half_points=18)
        dense_bypass_result = inspect_fixture(
            dense_bypass,
            role="dense_body",
            reason="调用方声称信息密集",
        )
        rows.append({"id": "WL20", "name": "ordinary body table cannot self-declare dense to use 9pt", "expected": "FAIL", "actual": dense_bypass_result["status"], "matched": dense_bypass_result["status"] == "FAIL"})

        real_dense = root / "real-dense-body.docx"
        minimal_docx(real_dense, table_size_half_points=18, table_header_text="时间阶段主要任务责任接口")
        real_dense_result = inspect_fixture(
            real_dense,
            role="dense_body",
            reason="实施进度与责任接口密集管理表",
            context_anchor="时间阶段主要任务责任接口",
        )
        rows.append({"id": "WL21", "name": "V3 dense management table rejects 9pt", "expected": "FAIL", "actual": real_dense_result["status"], "matched": real_dense_result["status"] == "FAIL"})

        manual_pdf = root / "manual-not-wps.pdf"
        manual_pdf.write_bytes(
            b"%PDF-1.4\n1 0 obj<</Type /Catalog /Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type /Pages /Kids[3 0 R] /Count 1>>endobj\n"
            b"3 0 obj<</Type /Page /Parent 2 0 R /MediaBox[0 0 595 842]>>endobj\n%%EOF\n"
        )
        tiny_page = root / "tiny-page.png"
        tiny_page.write_bytes(
            base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
            )
        )
        manual_manifest = root / "manual-page-manifest.json"
        manual_manifest.write_text(
            json.dumps(
                {
                    "candidate_docx_sha256": good_result["docx_sha256"],
                    "wps_export_pdf_sha256": sha256(manual_pdf),
                    "pages": [{"page": 1, "path": str(tiny_page), "sha256": sha256(tiny_page)}],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        manual_evidence = dict(good_evidence)
        manual_evidence.update(
            {
                "wps_export_pdf_path": str(manual_pdf),
                "wps_export_pdf_sha256": sha256(manual_pdf),
                "page_manifest_path": str(manual_manifest),
                "page_manifest_sha256": sha256(manual_manifest),
            }
        )
        manual_evidence_path = root / "manual-wps-evidence.json"
        manual_evidence_path.write_text(json.dumps(manual_evidence, ensure_ascii=False, indent=2), encoding="utf-8")
        manual_result = validate_wps_evidence(manual_evidence, good_result["docx_sha256"], good, manual_evidence_path)
        rows.append({"id": "WL22", "name": "handmade PDF plus 1x1 image cannot pass WPS-native evidence", "expected": "FAIL", "actual": manual_result["status"], "matched": manual_result["status"] == "FAIL"})

        other_pdf = root / "other-wps.pdf"
        write_selftest_wps_pdf(other_pdf, visible_text="另一份完全无关的报告", title="另一份报告", draw_marker=True)
        other_render_root = root / "other-rendered"
        other_render_root.mkdir()
        other_pages, _, _ = render_pdf_pages(
            other_pdf,
            other_render_root,
            int(FORMAT_PROFILE["wps_release"]["standard_render_dpi"]),
        )
        wrong_page_manifest = root / "wrong-page-manifest.json"
        wrong_page_manifest.write_text(
            json.dumps(
                {
                    "candidate_docx_sha256": good_result["docx_sha256"],
                    "wps_export_pdf_sha256": sha256(pdf),
                    "pages": [{"page": 1, "path": str(other_pages[0]), "sha256": sha256(other_pages[0])}],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        wrong_page_evidence = dict(good_evidence)
        wrong_page_evidence.update(
            {
                "page_manifest_path": str(wrong_page_manifest),
                "page_manifest_sha256": sha256(wrong_page_manifest),
            }
        )
        wrong_page_evidence_path = root / "wrong-page-evidence.json"
        wrong_page_evidence_path.write_text(json.dumps(wrong_page_evidence, ensure_ascii=False, indent=2), encoding="utf-8")
        wrong_page_result = validate_wps_evidence(wrong_page_evidence, good_result["docx_sha256"], good, wrong_page_evidence_path)
        rows.append({"id": "WL23", "name": "page images rendered from another PDF fail", "expected": "FAIL", "actual": wrong_page_result["status"], "matched": wrong_page_result["status"] == "FAIL"})

        def validate_alternate_pdf(alt_pdf: Path, label: str) -> dict[str, Any]:
            alt_render_root = root / f"{label}-rendered"
            alt_render_root.mkdir()
            alt_pages, _, _ = render_pdf_pages(
                alt_pdf,
                alt_render_root,
                int(FORMAT_PROFILE["wps_release"]["standard_render_dpi"]),
            )
            alt_manifest = root / f"{label}-manifest.json"
            alt_manifest.write_text(
                json.dumps(
                    {
                        "candidate_docx_sha256": good_result["docx_sha256"],
                        "wps_export_pdf_sha256": sha256(alt_pdf),
                        "pages": [{"page": 1, "path": str(alt_pages[0]), "sha256": sha256(alt_pages[0])}],
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            alt_evidence = dict(good_evidence)
            alt_evidence.update(
                {
                    "wps_export_pdf_path": str(alt_pdf),
                    "wps_export_pdf_sha256": sha256(alt_pdf),
                    "page_manifest_path": str(alt_manifest),
                    "page_manifest_sha256": sha256(alt_manifest),
                }
            )
            alt_evidence_path = root / f"{label}-evidence.json"
            alt_evidence_path.write_text(json.dumps(alt_evidence, ensure_ascii=False, indent=2), encoding="utf-8")
            return validate_wps_evidence(alt_evidence, good_result["docx_sha256"], good, alt_evidence_path)

        headings_only_pdf = root / "headings-only-wps.pdf"
        write_selftest_wps_pdf(headings_only_pdf)
        headings_only_result = validate_alternate_pdf(headings_only_pdf, "headings-only")
        rows.append({"id": "WL24", "name": "same cover and Heading 1 without body or table content fails", "expected": "FAIL", "actual": headings_only_result["status"], "matched": headings_only_result["status"] == "FAIL"})

        old_body_pdf = root / "old-body-wps.pdf"
        write_selftest_wps_pdf(
            old_body_pdf,
            visible_text="示例项目名称 可行性研究报告 第一章 概述 这是同项目旧版本正文和旧表格数据",
        )
        old_body_result = validate_alternate_pdf(old_body_pdf, "old-body")
        rows.append({"id": "WL25", "name": "same project and headings with old body content fails", "expected": "FAIL", "actual": old_body_result["status"], "matched": old_body_result["status"] == "FAIL"})

        same_text_new_sha = root / "same-text-new-sha.docx"
        shutil.copy2(good, same_text_new_sha)
        with zipfile.ZipFile(same_text_new_sha, "a", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("customXml/nonvisible-version-marker.xml", "<marker version='B'/>")
        fresh_render_root = root / "same-text-rendered"
        fresh_render_root.mkdir()
        fresh_good_pages, _, _ = render_pdf_pages(
            pdf,
            fresh_render_root,
            int(FORMAT_PROFILE["wps_release"]["standard_render_dpi"]),
        )
        same_text_manifest = root / "same-text-page-manifest.json"
        same_text_manifest.write_text(
            json.dumps(
                {
                    "candidate_docx_sha256": sha256(same_text_new_sha),
                    "wps_export_pdf_sha256": sha256(pdf),
                    "pages": [{"page": 1, "path": str(fresh_good_pages[0]), "sha256": sha256(fresh_good_pages[0])}],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        same_text_evidence = dict(good_evidence)
        same_text_evidence.update(
            {
                "candidate_docx_path": str(same_text_new_sha),
                "candidate_docx_sha256": sha256(same_text_new_sha),
                "page_manifest_path": str(same_text_manifest),
                "page_manifest_sha256": sha256(same_text_manifest),
            }
        )
        same_text_evidence_path = root / "same-text-evidence.json"
        same_text_evidence_path.write_text(json.dumps(same_text_evidence, ensure_ascii=False, indent=2), encoding="utf-8")
        same_text_result = validate_wps_evidence(
            same_text_evidence,
            sha256(same_text_new_sha),
            same_text_new_sha,
            same_text_evidence_path,
        )
        rows.append({"id": "WL26", "name": "same visible text but different DOCX SHA cannot reuse prior export receipt", "expected": "FAIL", "actual": same_text_result["status"], "matched": same_text_result["status"] == "FAIL"})

    errors = [row["id"] for row in rows if not row["matched"]]
    return {"status": "PASS" if not errors else "FAIL", "checks": len(rows), "fixture_regressions": rows, "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--docx", type=Path)
    parser.add_argument("--cover-paragraphs", type=int, default=1)
    parser.add_argument("--table-role-manifest", type=Path)
    parser.add_argument("--wps-evidence", type=Path)
    parser.add_argument("--historical-review", action="store_true", help="Explicitly inspect an existing V1/V2 artifact; never use old profiles for new work")
    parser.add_argument("--figure-caption-alignment", choices=("left", "center"), help="Default left (profile). Register center only when the client or teacher explicitly asked; every figure caption must then be centred")
    args = parser.parse_args()
    if args.self_test:
        report = self_test()
    elif args.docx:
        docx_report = inspect_docx(
            args.docx,
            cover_paragraphs=args.cover_paragraphs,
            table_role_manifest=args.table_role_manifest,
            historical_review=args.historical_review,
            figure_caption_alignment=args.figure_caption_alignment,
        )
        report = {"status": docx_report["status"], "docx": docx_report}
        if args.wps_evidence:
            evidence = json.loads(args.wps_evidence.read_text(encoding="utf-8"))
            wps_report = validate_wps_evidence(
                evidence,
                docx_report["docx_sha256"],
                args.docx,
                args.wps_evidence,
                historical_review=args.historical_review,
            )
            report["wps"] = wps_report
            if wps_report["status"] != "PASS":
                report["status"] = "FAIL"
        else:
            report["wps"] = {"status": "FAIL", "findings": ["WPS_EVIDENCE_REQUIRED"]}
            report["status"] = "FAIL"
        report["historical_artifact_review"] = args.historical_review
        report["review_mode"] = "historical_artifact_audit" if args.historical_review else "current_release_validation"
        report["audit_status"] = ("HISTORICAL_AUDIT_PASS" if report["status"] == "PASS" else "HISTORICAL_AUDIT_FAIL") if args.historical_review else None
        report["release_eligible"] = report["status"] == "PASS" and not args.historical_review
    else:
        parser.error("provide --self-test or --docx")
    report["validator"] = {
        "name": "validate_feasibility_word_layout",
        "version": VALIDATOR_VERSION,
        "path": str(Path(__file__).resolve()),
        "sha256": sha256(Path(__file__).resolve()),
        "format_profile_sha256": report.get("docx", {}).get("format_profile_sha256", sha256(FORMAT_PROFILE_PATH)),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
