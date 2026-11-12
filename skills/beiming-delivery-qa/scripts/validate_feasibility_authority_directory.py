#!/usr/bin/env python3
"""Validate a feasibility DOCX written to an acceptance authority's mandated directory.

User decision 2026-10-17: when the acceptance authority requires in writing that
the report follow its own directory chapter by chapter, the report uses that
directory and appends a crosswalk to the standard 13 chapters. This gate checks
the current DOCX against the registered map: written basis, level-1 heading
sequence, every standard chapter item mapped to a real heading, the crosswalk
table, and per-chapter depth units. Standard-library OOXML parsing only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
MAP_SCHEMA = "BEIMING_FS_AUTHORITY_DIRECTORY_MAP_V1"
PROFILE_JSON = (
    Path(__file__).resolve().parents[2]
    / "beiming-writing/references/feasibility-nantong-standard-template-profile-20261024.json"
)

# 南通标准模板（北冥老师指定，2026-10-24）：标准章节对照表改用南通版 13 章。
STANDARD_CHAPTERS = [
    "概述", "项目建设背景和必要性", "项目需求分析与产出方案", "项目选址与要素保障",
    "项目建设方案", "项目运营方案", "节能分析", "项目融资与财务方案", "项目招投标",
    "项目影响效果分析", "项目风险管控方案", "研究结论及建议", "附表、附图和附件",
]
STANDARD_SUBSECTIONS = {
    "概述": ["项目概况", "项目单位概况", "可行性研究编制依据和原则", "主要结论和建议"],
    "项目建设背景和必要性": ["项目建设背景", "政策符合性分析", "项目建设必要性"],
    "项目需求分析与产出方案": ["市场需求分析", "建设规模分析", "项目产出方案"],
    "项目选址与要素保障": ["项目选址或选线", "项目建设条件", "要素保障分析"],
    "项目建设方案": ["产品与技术要求", "生产工艺方案", "设备方案", "工程方案", "数字化建设方案", "建设管理方案"],
    "项目运营方案": ["运营模式", "生产运营组织", "安全生产与职业健康", "运营绩效管理"],
    "节能分析": ["相关法律法规、规划与产业政策", "相关设计标准与规范", "项目能源消耗总量分析", "节能措施体系", "节能效果与评估结论"],
    "项目融资与财务方案": ["项目投资估算", "财务盈利能力评价", "项目融资方案", "财务持续能力评价", "结论"],
    "项目招投标": ["招标依据及标准", "招标政策", "项目招标方案"],
    "项目影响效果分析": ["经济影响", "社会影响", "生态环境影响", "资源能源利用影响", "碳排放影响"],
    "项目风险管控方案": ["风险识别与评价", "风险管控机制"],
    "研究结论及建议": ["研究结论", "实施建议"],
    "附表、附图和附件": ["主要政策和数据来源", "财务预测附表"],
}
THIRD_CHAPTER_VARIANTS = [
    ["市场需求分析", "建设规模分析", "项目产出方案"],
]
OVERVIEW_ITEMS = [
    "项目名称", "建设单位", "建设地点", "建设性质", "土地性质", "建设期限",
    "项目建设目标和任务", "生产规模及建设内容", "项目总投资及资金筹措", "项目经济预期", "项目绩效目标",
]
FIXED_TABLE_NAMES = ["项目建设内容及主要技术指标一览表", "项目投资构成概览表"]
BASIS_FIELDS = ["issuer", "document_title", "document_no_or_date", "requirement_quote", "source_sha256", "obtained_via"]
OBTAINED_VIA = {"authority_document", "authority_written_reply"}
CLIENT_BASIS_FIELDS = ["specifier_role", "instruction_quote", "source_kind", "source_ref", "confirmed_at"]
SPECIFIER_ROLES = {"client", "teacher"}
CLIENT_SOURCE_KINDS = {"client_file", "chat_message", "teacher_review"}
INTERNAL_TERMS = ["北冥", "统一13章", "统一 13 章", "我们的规范", "内部规则"]
# The quote must order chapter-by-chapter compliance; "参照" style wording only sets content or format.
DIRECTIVE_RE = re.compile(r"(?:须|必须|应当|应|一律)[^。；]{0,12}(?:按|按照|依照|依)[^。；]{0,20}(?:目录|章节)[^。；]{0,16}(?:逐章|编制|编写|撰写)")
WEAK_RE = re.compile(r"参照|参考|可按|可以按|格式见|样式")
NON_AUTHORITY_ISSUER_RE = re.compile(r"客户|转述|口头|公司|企业|集团|我方|北冥")
MAX_NA_SHARE = 0.2
MAX_ITEMS_PER_HEADING = 2


def authority_quote_ok(quote: str) -> bool:
    return bool(DIRECTIVE_RE.search(quote or "")) and not WEAK_RE.search(quote or "")


def sha_ok(value: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-f]{64}", value or "")) and len(set(value)) > 4


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def norm(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def style_levels(archive: ZipFile) -> dict[str, int]:
    """Map paragraph style ids to heading levels via style name or outline level."""
    levels: dict[str, int] = {}
    try:
        root = ET.fromstring(archive.read("word/styles.xml"))
    except KeyError:
        return levels
    for style in root.findall("w:style", NS):
        sid = style.get(f"{{{W}}}styleId", "")
        name = style.find("w:name", NS)
        name_val = (name.get(f"{{{W}}}val", "") if name is not None else "").lower()
        match = re.fullmatch(r"heading (\d)", name_val)
        outline = style.find("w:pPr/w:outlineLvl", NS)
        if match:
            levels[sid] = int(match.group(1))
        elif outline is not None:
            levels[sid] = int(outline.get(f"{{{W}}}val", "9")) + 1
    return levels


def heading_level(paragraph: ET.Element, levels: dict[str, int]) -> int | None:
    outline = paragraph.find("w:pPr/w:outlineLvl", NS)
    if outline is not None:
        value = int(outline.get(f"{{{W}}}val", "9"))
        return value + 1 if value < 9 else None
    node = paragraph.find("w:pPr/w:pStyle", NS)
    sid = node.get(f"{{{W}}}val", "") if node is not None else ""
    if sid in levels:
        return levels[sid]
    match = re.fullmatch(r"(?:Heading|heading)?([1-9])", sid)
    return int(match.group(1)) if match else None


def is_toc(paragraph: ET.Element) -> bool:
    node = paragraph.find("w:pPr/w:pStyle", NS)
    sid = (node.get(f"{{{W}}}val", "") if node is not None else "").lower()
    return sid.startswith("toc")


def read_blocks(path: Path) -> list[dict]:
    with ZipFile(path) as archive:
        levels = style_levels(archive)
        root = ET.fromstring(archive.read("word/document.xml"))
    body = root.find("w:body", NS)
    blocks: list[dict] = []
    for element in list(body) if body is not None else []:
        if element.tag == f"{{{W}}}p":
            text = "".join(n.text or "" for n in element.findall(".//w:t", NS)).strip()
            level = None if is_toc(element) else heading_level(element, levels)
            blocks.append({"kind": "paragraph", "text": text, "level": level})
        elif element.tag == f"{{{W}}}tbl":
            cells = ["".join(n.text or "" for n in tc.findall(".//w:t", NS)) for tc in element.findall(".//w:tc", NS)]
            blocks.append({"kind": "table", "text": "\n".join(cells), "level": None})
    return blocks


def depth_minimums() -> dict[str, int]:
    data = json.loads(PROFILE_JSON.read_text("utf-8"))
    counts = data.get("min_sections") or data.get("industrial_park_min_sections", {})
    result = {}
    for key, value in counts.items():
        number = int(str(key).replace("chapter_", ""))
        result[STANDARD_CHAPTERS[number - 1]] = int(value)
    return result


def location_ok(value, headings: set[str]) -> bool:
    if isinstance(value, str):
        return norm(value) in headings
    if isinstance(value, dict):
        return bool(str(value.get("not_applicable_reason", "")).strip()) and norm(value.get("explained_at", "")) in headings
    return False


def validate(docx: Path, mapping: dict) -> dict:
    failures: list[dict] = []
    if mapping.get("schema") != MAP_SCHEMA:
        failures.append({"kind": "map_schema_invalid", "expected": MAP_SCHEMA, "actual": mapping.get("schema")})

    client_basis = mapping.get("client_specified_structure_basis")
    basis_kind = "client_or_teacher_specified" if client_basis and not mapping.get("authority_directory_basis") else "authority_written"
    if basis_kind == "client_or_teacher_specified":
        # User decision 2026-11-03: a structure the client or teacher explicitly specifies for this project
        # takes priority over the fixed 13 chapters, provided it was confirmed at outline confirmation.
        missing_client = [f for f in CLIENT_BASIS_FIELDS if not str(client_basis.get(f, "")).strip()]
        if missing_client:
            failures.append({"kind": "client_structure_basis_incomplete", "missing": missing_client})
        if client_basis.get("specifier_role") and client_basis["specifier_role"] not in SPECIFIER_ROLES:
            failures.append({"kind": "client_structure_specifier_invalid", "specifier_role": client_basis["specifier_role"]})
        if client_basis.get("source_kind") and client_basis["source_kind"] not in CLIENT_SOURCE_KINDS:
            failures.append({"kind": "client_structure_source_invalid", "source_kind": client_basis["source_kind"]})
        if client_basis.get("source_kind") == "client_file" and not sha_ok(str(client_basis.get("source_sha256", ""))):
            failures.append({"kind": "client_structure_source_sha_invalid"})
        if client_basis.get("outline_confirmed") is not True:
            failures.append({"kind": "client_structure_not_confirmed_at_outline"})
    else:
        basis = mapping.get("authority_directory_basis") or {}
        missing_basis = [f for f in BASIS_FIELDS if not str(basis.get(f, "")).strip()]
        if missing_basis:
            failures.append({"kind": "authority_basis_incomplete", "missing": missing_basis})
        if basis.get("obtained_via") and basis.get("obtained_via") not in OBTAINED_VIA:
            failures.append({"kind": "authority_basis_not_written_by_authority", "obtained_via": basis.get("obtained_via")})
        if basis.get("source_sha256") and not sha_ok(str(basis.get("source_sha256"))):
            failures.append({"kind": "authority_basis_sha_invalid"})
        if basis.get("requirement_quote") and not authority_quote_ok(str(basis["requirement_quote"])):
            failures.append({"kind": "authority_basis_not_directory_requirement", "quote": basis["requirement_quote"]})
        if basis.get("issuer") and NON_AUTHORITY_ISSUER_RE.search(str(basis["issuer"])):
            failures.append({"kind": "authority_basis_issuer_not_authority", "issuer": basis["issuer"]})
        if mapping.get("delivery_context") != "formal_submission":
            failures.append({"kind": "not_formal_submission", "delivery_context": mapping.get("delivery_context")})

    blocks = read_blocks(docx)
    headings = {norm(b["text"]) for b in blocks if b["kind"] == "paragraph" and b["level"] and b["text"]}
    trailing = [norm(t) for t in mapping.get("trailing_appendix_headings", [])]
    level1 = [norm(b["text"]) for b in blocks if b["kind"] == "paragraph" and b["level"] == 1 and b["text"]]
    level1_body = [t for t in level1 if t not in trailing]
    directory = [norm(t) for t in mapping.get("authority_directory", [])]
    if not directory or level1_body != directory:
        failures.append({"kind": "level1_not_authority_directory", "expected": mapping.get("authority_directory"), "actual": level1_body})

    energy_mode = mapping.get("energy_presentation_mode", "standalone_chapter")
    chapters = [c for c in STANDARD_CHAPTERS if not (c == "节能分析" and energy_mode == "embedded_resource_energy_effect")]
    standard_mapping = mapping.get("standard_mapping") or {}
    unmapped: list[str] = []
    item_total = 0
    na_items: list[str] = []
    host_load: dict[str, list[str]] = {}
    expected_items: dict[str, list[str]] = {}
    for chapter in chapters:
        entry = standard_mapping.get(chapter) or {}
        if chapter == "项目需求分析与产出方案":
            variant = next((v for v in THIRD_CHAPTER_VARIANTS if set(v) <= set(entry)), THIRD_CHAPTER_VARIANTS[0])
            expected = variant
        else:
            expected = STANDARD_SUBSECTIONS[chapter]
        expected_items[chapter] = expected
        for item in expected:
            value = entry.get(item)
            item_total += 1
            if not location_ok(value, headings):
                unmapped.append(f"{chapter} / {item}")
            elif isinstance(value, dict):
                if len(str(value.get("not_applicable_reason", "")).strip()) < 10:
                    unmapped.append(f"{chapter} / {item}（不适用理由过短）")
                na_items.append(f"{chapter} / {item}")
            else:
                host_load.setdefault(norm(value), []).append(f"{chapter} / {item}")
    if energy_mode == "embedded_resource_energy_effect" and not location_ok(mapping.get("embedded_energy_location"), headings):
        unmapped.append("节能分析 / 资源能源使用（编入位置）")
    if unmapped:
        failures.append({"kind": "standard_item_unmapped", "items": unmapped})
    if item_total and len(na_items) / item_total > MAX_NA_SHARE:
        failures.append({"kind": "not_applicable_overuse", "items": na_items, "max_share": MAX_NA_SHARE})
    crowded = {host: items for host, items in host_load.items() if len(items) > MAX_ITEMS_PER_HEADING}
    if crowded:
        failures.append({"kind": "mapping_concentrated", "headings": crowded, "max_items_per_heading": MAX_ITEMS_PER_HEADING})

    overview = mapping.get("overview_items") or {}
    missing_overview = [item for item in OVERVIEW_ITEMS if not location_ok(overview.get(item), headings)]
    if missing_overview:
        failures.append({"kind": "overview_item_unmapped", "items": missing_overview})

    paragraph_text = "\n".join(norm(b["text"]) for b in blocks if b["kind"] == "paragraph")
    missing_tables = [name for name in FIXED_TABLE_NAMES if name not in paragraph_text]
    if missing_tables:
        failures.append({"kind": "fixed_table_missing", "tables": missing_tables})

    title = norm(mapping.get("crosswalk_title", ""))
    crosswalk_blocks = blocks
    delivery = mapping.get("crosswalk_delivery")
    # A client-specified structure keeps the 13-chapter crosswalk in the working papers unless the client wants it.
    if delivery == "separate_file" or (delivery == "working_paper" and basis_kind == "client_or_teacher_specified"):
        # Only when the authority forbids extra appendices; the separate file is checked the same way.
        separate = Path(str(mapping.get("crosswalk_file", ""))).expanduser()
        reason_ok = delivery == "working_paper" or str(mapping.get("separate_file_reason", "")).strip()
        if not reason_ok or not separate.is_file():
            failures.append({"kind": "crosswalk_separate_file_invalid", "file": mapping.get("crosswalk_file")})
            crosswalk_blocks = []
        else:
            crosswalk_blocks = read_blocks(separate)
    blocks_for_title = crosswalk_blocks
    title_index = next((i for i, b in enumerate(blocks_for_title) if b["kind"] == "paragraph" and title and title in norm(b["text"])), None)
    table = None
    if not title or "对照表" not in title or title_index is None:
        failures.append({"kind": "crosswalk_title_missing", "expected": mapping.get("crosswalk_title")})
    else:
        table = next((b for b in blocks_for_title[title_index + 1:title_index + 4] if b["kind"] == "table"), None)
        if table is None:
            failures.append({"kind": "crosswalk_table_missing"})
    if table is not None:
        table_text = norm(table["text"])
        missing_chapters = [c for c in chapters if c not in table_text]
        missing_items = [f"{c} / {i}" for c, items in expected_items.items() for i in items if norm(i) not in table_text]
        locations = set()
        for entry in standard_mapping.values():
            for value in (entry or {}).values():
                target = value if isinstance(value, str) else (value or {}).get("explained_at", "")
                if target:
                    locations.add(target)
        missing_locations = sorted(t for t in locations if norm(t) not in table_text)
        if missing_chapters or missing_locations or missing_items:
            failures.append({"kind": "crosswalk_incomplete", "chapters": missing_chapters, "items": missing_items, "locations": missing_locations})
        leaked = [term for term in INTERNAL_TERMS if norm(term) in table_text or norm(term) in title]
        if leaked:
            failures.append({"kind": "crosswalk_internal_terms", "terms": leaked})

    units = mapping.get("depth_units") or {}
    minimums = depth_minimums()
    shortfalls = {}
    seen: dict[str, str] = {}
    for chapter, minimum in minimums.items():
        if chapter not in chapters:
            continue
        valid = []
        for unit in units.get(chapter, []):
            key = norm(unit)
            if key in headings and key not in seen:
                seen[key] = chapter
                valid.append(unit)
        if len(valid) < minimum:
            shortfalls[chapter] = {"required": minimum, "valid_units": len(valid)}
    if shortfalls:
        failures.append({"kind": "depth_units_short", "chapters": shortfalls})

    return {
        "validator": "FS_AUTHORITY_DIRECTORY_FIT",
        "status": "FAIL" if failures else "PASS",
        "reason": "FS_AUTHORITY_DIRECTORY_FIT_FAIL" if failures else "FS_AUTHORITY_DIRECTORY_FIT_PASS",
        "docx_path": str(docx),
        "docx_sha256": sha256(docx),
        "basis_kind": basis_kind,
        "level1_headings": level1_body,
        "failures": failures,
    }


# ---------------------------------------------------------------- self-test

def _paragraph(text: str, style: str | None = None) -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{ppr}<w:r><w:t>{text}</w:t></w:r></w:p>"


def _table(rows: list[list[str]]) -> str:
    body = "".join("<w:tr>" + "".join(f"<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>" for c in r) + "</w:tr>" for r in rows)
    return f"<w:tbl>{body}</w:tbl>"


def _write_docx(path: Path, parts: list[str]) -> None:
    styles = (
        f'<w:styles xmlns:w="{W}">'
        + "".join(f'<w:style w:type="paragraph" w:styleId="{i}"><w:name w:val="heading {i}"/></w:style>' for i in (1, 2, 3))
        + "</w:styles>"
    )
    document = f'<w:document xmlns:w="{W}"><w:body>{"".join(parts)}</w:body></w:document>'
    content_types = (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        "</Types>"
    )
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    root_rels = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="word/document.xml"/></Relationships>'
    )
    doc_rels = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{rel}/styles" Target="styles.xml"/></Relationships>'
    )
    with ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("word/_rels/document.xml.rels", doc_rels)
        archive.writestr("word/document.xml", document)
        archive.writestr("word/styles.xml", styles)


def _fixture(tmp: Path, *, crosswalk_leak: bool = False, reorder: bool = False, crosswalk_chapters_only: bool = False) -> tuple[Path, dict]:
    minimums = depth_minimums()
    directory = [f"第{n}章 受理目录第{n}章" for n in "一二三四五六七八"]
    parts: list[str] = []
    mapping = {
        "schema": MAP_SCHEMA,
        "authority_directory_basis": {
            "issuer": "某区发展和改革局", "document_title": "某区政府投资项目可行性研究报告编制指南",
            "document_no_or_date": "2026年9月", "requirement_quote": "可行性研究报告须按本指南附件目录逐章编制",
            "source_sha256": hashlib.sha256(b"guide").hexdigest(), "obtained_via": "authority_document",
        },
        "delivery_context": "formal_submission",
        "authority_directory": directory,
        "energy_presentation_mode": "standalone_chapter",
        "trailing_appendix_headings": ["附表 可行性研究报告标准章节对照表"],
        "crosswalk_title": "附表 可行性研究报告标准章节对照表",
        "standard_mapping": {}, "overview_items": {}, "depth_units": {},
    }
    order = list(reversed(directory)) if reorder else directory
    rows = [["标准章节", "本报告位置", "说明"]]
    for index, chapter in enumerate(STANDARD_CHAPTERS):
        host = directory[min(index // 2, len(directory) - 1)]
        mapping["standard_mapping"][chapter] = {}
        units = []
        for position, item in enumerate(STANDARD_SUBSECTIONS[chapter], 1):
            heading = f"{host[:3]} 第{index + 1}组第{position}节"
            mapping["standard_mapping"][chapter][item] = heading
            units.append(heading)
            rows.append([chapter if crosswalk_chapters_only else f"{chapter}／{item}", heading, "编入"])
        extra = [f"{host[:3]} 第{index + 1}组深度单元{k}" for k in range(max(0, minimums.get(chapter, 0) - len(units)))]
        mapping["depth_units"][chapter] = units + extra
    for item in OVERVIEW_ITEMS:
        mapping["overview_items"][item] = f"第一章 概况·{item}"
    for chapter_heading in order:
        parts.append(_paragraph(chapter_heading, "1"))
        prefix = chapter_heading[:3]
        for chapter, units in mapping["depth_units"].items():
            for unit in units:
                if unit.startswith(prefix):
                    parts.append(_paragraph(unit, "2"))
                    parts.append(_paragraph("正文。"))
        if chapter_heading == directory[0]:
            for item in OVERVIEW_ITEMS:
                parts.append(_paragraph(f"第一章 概况·{item}", "3"))
                parts.append(_paragraph("正文。"))
            parts.append(_paragraph("表1-1 项目建设内容及主要技术指标一览表"))
            parts.append(_paragraph("表1-2 项目投资构成概览表"))
    if crosswalk_leak:
        rows.append(["说明", "按北冥统一13章编写", ""])
    parts.append(_paragraph(mapping["crosswalk_title"], "1"))
    parts.append(_table(rows))
    path = tmp / ("leak.docx" if crosswalk_leak else "reorder.docx" if reorder else "chapters-only.docx" if crosswalk_chapters_only else "ok.docx")
    _write_docx(path, parts)
    return path, mapping


def self_test() -> dict:
    cases = []
    with tempfile.TemporaryDirectory(prefix="beiming-authority-dir-") as raw:
        tmp = Path(raw)
        ok_docx, ok_map = _fixture(tmp)
        cases.append(("clean_pass", validate(ok_docx, ok_map)["status"] == "PASS"))
        bad = json.loads(json.dumps(ok_map))
        bad["authority_directory_basis"]["obtained_via"] = "client_preference"
        cases.append(("client_preference_rejected", any(f["kind"] == "authority_basis_not_written_by_authority" for f in validate(ok_docx, bad)["failures"])))
        bad = json.loads(json.dumps(ok_map))
        bad["authority_directory_basis"]["requirement_quote"] = ""
        cases.append(("basis_quote_required", any(f["kind"] == "authority_basis_incomplete" for f in validate(ok_docx, bad)["failures"])))
        bad = json.loads(json.dumps(ok_map))
        del bad["standard_mapping"]["项目风险管控方案"]["风险管控机制"]
        cases.append(("unmapped_item_fails", any(f["kind"] == "standard_item_unmapped" for f in validate(ok_docx, bad)["failures"])))
        bad = json.loads(json.dumps(ok_map))
        bad["standard_mapping"]["节能分析"]["节能措施体系"] = {"not_applicable_reason": "", "explained_at": bad["standard_mapping"]["节能分析"]["节能效果与评估结论"]}
        cases.append(("na_needs_reason", any(f["kind"] == "standard_item_unmapped" for f in validate(ok_docx, bad)["failures"])))
        bad = json.loads(json.dumps(ok_map))
        bad["depth_units"]["项目建设方案"] = bad["depth_units"]["项目建设方案"][:3]
        cases.append(("depth_short_fails", any(f["kind"] == "depth_units_short" for f in validate(ok_docx, bad)["failures"])))
        for weak in ("参照本指南附件章节格式编制", "附表格式见第三章"):
            bad = json.loads(json.dumps(ok_map))
            bad["authority_directory_basis"]["requirement_quote"] = weak
            cases.append((f"weak_quote_rejected:{weak}", any(f["kind"] == "authority_basis_not_directory_requirement" for f in validate(ok_docx, bad)["failures"])))
        bad = json.loads(json.dumps(ok_map))
        bad["authority_directory_basis"].update(issuer="客户转述", source_sha256="0" * 64)
        kinds = {f["kind"] for f in validate(ok_docx, bad)["failures"]}
        cases.append(("self_reported_basis_rejected", {"authority_basis_issuer_not_authority", "authority_basis_sha_invalid"} <= kinds))
        bad = json.loads(json.dumps(ok_map))
        bad["delivery_context"] = "teacher_course_assignment"
        cases.append(("course_assignment_rejected", any(f["kind"] == "not_formal_submission" for f in validate(ok_docx, bad)["failures"])))
        bad = json.loads(json.dumps(ok_map))
        host = directory_first = bad["authority_directory"][0]
        for chapter, entry in bad["standard_mapping"].items():
            for item in entry:
                entry[item] = {"not_applicable_reason": "本项目不涉及该项内容，理由见正文说明", "explained_at": host}
        cases.append(("blanket_not_applicable_rejected", any(f["kind"] == "not_applicable_overuse" for f in validate(ok_docx, bad)["failures"])))
        bad = json.loads(json.dumps(ok_map))
        for chapter, entry in bad["standard_mapping"].items():
            for item in entry:
                entry[item] = directory_first
        cases.append(("concentrated_mapping_rejected", any(f["kind"] == "mapping_concentrated" for f in validate(ok_docx, bad)["failures"])))
        reorder_docx, reorder_map = _fixture(tmp, reorder=True)
        cases.append(("reordered_directory_fails", any(f["kind"] == "level1_not_authority_directory" for f in validate(reorder_docx, reorder_map)["failures"])))
        thin_docx, thin_map = _fixture(tmp, crosswalk_chapters_only=True)
        cases.append(("crosswalk_without_items_rejected", any(f["kind"] == "crosswalk_incomplete" and f["items"] for f in validate(thin_docx, thin_map)["failures"])))
        client = json.loads(json.dumps(ok_map))
        del client["authority_directory_basis"]
        client["delivery_context"] = "client_review"
        client["client_specified_structure_basis"] = {
            "specifier_role": "client", "instruction_quote": "请按我们给的12章大纲写", "source_kind": "chat_message",
            "source_ref": "2026-11-01 客户微信", "confirmed_at": "2026-11-02 大纲确认", "outline_confirmed": True,
        }
        cases.append(("client_specified_structure_pass", validate(ok_docx, client)["status"] == "PASS"))
        bad = json.loads(json.dumps(client))
        bad["client_specified_structure_basis"]["outline_confirmed"] = False
        cases.append(("client_structure_needs_outline_confirmation", any(f["kind"] == "client_structure_not_confirmed_at_outline" for f in validate(ok_docx, bad)["failures"])))
        bad = json.loads(json.dumps(client))
        bad["client_specified_structure_basis"].update(source_kind="client_file", source_sha256="")
        cases.append(("client_file_needs_sha", any(f["kind"] == "client_structure_source_sha_invalid" for f in validate(ok_docx, bad)["failures"])))
        bad = json.loads(json.dumps(client))
        del bad["standard_mapping"]["项目风险管控方案"]["风险管控机制"]
        cases.append(("client_structure_still_maps_13_chapters", any(f["kind"] == "standard_item_unmapped" for f in validate(ok_docx, bad)["failures"])))
        leak_docx, leak_map = _fixture(tmp, crosswalk_leak=True)
        cases.append(("internal_terms_fail", any(f["kind"] == "crosswalk_internal_terms" for f in validate(leak_docx, leak_map)["failures"])))
    failed = [name for name, passed in cases if not passed]
    return {"self_test": "FAIL" if failed else "PASS", "cases": len(cases), "failed": failed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx", type=Path, nargs="?")
    parser.add_argument("--map", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        result = self_test()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["self_test"] == "PASS" else 1
    if not args.docx or not args.map:
        parser.error("docx and --map are required")
    docx = args.docx.expanduser().resolve()
    if not docx.is_file():
        print(json.dumps({"status": "FAIL", "reason": "DOCX_NOT_FOUND", "path": str(docx)}, ensure_ascii=False, indent=2))
        return 1
    mapping = json.loads(args.map.read_text("utf-8"))
    result = validate(docx, mapping)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
