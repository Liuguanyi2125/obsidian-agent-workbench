#!/usr/bin/env python3
"""Validate the concrete first-chapter overview structure in a feasibility DOCX.

Uses standard-library OOXML parsing so the gate remains usable when
python-docx/lxml is unavailable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
# 南通标准模板（2026-10-24）：1.1.1—1.1.11，绩效目标排在经济预期之后。
EXPECTED_ITEMS = [
    "项目名称", "建设单位", "建设地点", "建设性质", "土地性质", "建设期限",
    "项目建设目标和任务", "生产规模及建设内容", "项目总投资及资金筹措", "项目经济预期", "项目绩效目标",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def paragraph_text(element: ET.Element) -> str:
    return "".join(node.text or "" for node in element.findall(".//w:t", NS)).strip()


def sentence_count(text: str) -> int:
    return len([part for part in re.split(r"[。！？!?；;]+", text) if part.strip()])


def cjk_count(text: str) -> int:
    return len(re.findall(r"[\u3400-\u9fff]", text))


def paragraph_style(element: ET.Element) -> str:
    node = element.find("w:pPr/w:pStyle", NS)
    return node.get(f"{{{W}}}val", "") if node is not None else ""


def heading_aliases(archive: ZipFile) -> dict[str, str]:
    """Map style IDs to ``HeadingN``; WPS saves heading styles under numeric IDs such as ``5``."""
    aliases: dict[str, str] = {}
    if "word/styles.xml" not in archive.namelist():
        return aliases
    for style in ET.fromstring(archive.read("word/styles.xml")).findall("w:style", NS):
        name = style.find("w:name", NS)
        match = re.fullmatch(r"heading\s*(\d)", (name.get(f"{{{W}}}val", "") if name is not None else "").strip(), re.I)
        if match:
            aliases[style.get(f"{{{W}}}styleId", "")] = f"Heading{match.group(1)}"
    return aliases


def blocks(path: Path) -> tuple[list[dict[str, object]], int]:
    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
        aliases = heading_aliases(archive)
    body = root.find("w:body", NS)
    result: list[dict[str, object]] = []
    table_count = 0
    if body is None:
        return result, 0
    for element in list(body):
        if element.tag == f"{{{W}}}p":
            style = paragraph_style(element)
            result.append({"kind": "paragraph", "text": paragraph_text(element), "style": aliases.get(style, style)})
        elif element.tag == f"{{{W}}}tbl":
            table_count += 1
            result.append({"kind": "table", "text": "", "style": ""})
    return result, table_count


def authority_mode(path: Path, doc_blocks: list[dict[str, object]], table_count: int, mapping: dict) -> int:
    """Locate the nine overview items by the registered authority-directory map."""
    items = mapping.get("overview_items") or {}
    is_heading = lambda b: b["kind"] == "paragraph" and str(b["style"]).lower().replace("heading", "") in {"1", "2", "3", "4"}
    failures: list[dict[str, object]] = []
    item_records: list[dict[str, object]] = []
    found: list[str] = []
    for position, name in enumerate(EXPECTED_ITEMS):
        target = re.sub(r"\s+", "", str(items.get(name, "")))
        index = next((i for i, b in enumerate(doc_blocks) if target and is_heading(b) and re.sub(r"\s+", "", str(b["text"])) == target), None)
        if index is None:
            failures.append({"kind": "authority_overview_item_missing", "item": name, "mapped_heading": items.get(name)})
            continue
        found.append(name)
        end = next((i for i in range(index + 1, len(doc_blocks)) if is_heading(doc_blocks[i])), len(doc_blocks))
        body_blocks = doc_blocks[index + 1:end]
        body_paragraphs = [str(b["text"]) for b in body_blocks if b["kind"] == "paragraph" and str(b["text"]).strip()]
        record = {
            "item_id": position + 1, "heading": name, "mapped_heading": items.get(name),
            "paragraph_count": len(body_paragraphs),
            "sentence_count": sum(sentence_count(text) for text in body_paragraphs),
            "cjk_char_count": sum(cjk_count(text) for text in body_paragraphs),
            "table_count": sum(1 for b in body_blocks if b["kind"] == "table"), "docx_sha256": sha256(path),
        }
        item_records.append(record)
        if position < 6 and (len(body_paragraphs) != 1 or record["sentence_count"] > 2 or record["cjk_char_count"] > 150):
            failures.append({"kind": "overview_item_granularity", "record": record})
    result = {
        "status": "FAIL" if failures else "PASS",
        "reason": "FS_OUTLINE_STRUCTURE_FIT_FAIL" if failures else "FS_OUTLINE_STRUCTURE_FIT_PASS",
        "mode": "authority_mandated_directory",
        "docx_path": str(path), "docx_sha256": sha256(path),
        "expected_items": EXPECTED_ITEMS, "actual_items": found,
        "overview_item_records": item_records, "document_table_count": table_count,
        "failures": failures,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx", type=Path)
    parser.add_argument("--authority-directory-map", type=Path, help="受理机关目录例外：按映射中的九项标题定位，不按 1.1 编号定位")
    args = parser.parse_args()
    path = args.docx.expanduser().resolve()
    if not path.is_file():
        print(json.dumps({"status": "FAIL", "reason": "DOCX_NOT_FOUND", "path": str(path)}, ensure_ascii=False, indent=2))
        return 1

    doc_blocks, table_count = blocks(path)
    if args.authority_directory_map:
        return authority_mode(path, doc_blocks, table_count, json.loads(args.authority_directory_map.read_text("utf-8")))
    overview_index = next((i for i, b in enumerate(doc_blocks) if b["kind"] == "paragraph" and b["text"] == "1.1 项目概况"), None)
    if overview_index is None:
        print(json.dumps({"status": "FAIL", "reason": "OVERVIEW_HEADING_MISSING", "docx_sha256": sha256(path)}, ensure_ascii=False, indent=2))
        return 1
    next_section = next((i for i in range(overview_index + 1, len(doc_blocks)) if doc_blocks[i]["kind"] == "paragraph" and doc_blocks[i]["style"] == "Heading2" and str(doc_blocks[i]["text"]).startswith("1.2 ")), len(doc_blocks))
    headings = [
        (i, str(b["text"])) for i, b in enumerate(doc_blocks[overview_index + 1:next_section], overview_index + 1)
        if b["kind"] == "paragraph" and b["style"] == "Heading3" and re.match(r"^1\.1\.\d+\s+", str(b["text"]))
    ]
    actual_items = [re.sub(r"^1\.1\.\d+\s+", "", text).strip() for _, text in headings]
    failures: list[dict[str, object]] = []
    if actual_items != EXPECTED_ITEMS:
        failures.append({"kind": "heading_sequence", "expected": EXPECTED_ITEMS, "actual": actual_items})

    item_records: list[dict[str, object]] = []
    for position, (heading_index, heading_text) in enumerate(headings):
        item_name = actual_items[position] if position < len(actual_items) else heading_text
        next_heading_index = headings[position + 1][0] if position + 1 < len(headings) else next_section
        body_blocks = doc_blocks[heading_index + 1:next_heading_index]
        body_paragraphs = [str(b["text"]) for b in body_blocks if b["kind"] == "paragraph" and str(b["text"]).strip()]
        local_tables = sum(1 for b in body_blocks if b["kind"] == "table")
        record = {
            "item_id": position + 1, "heading": item_name,
            "paragraph_count": len(body_paragraphs),
            "sentence_count": sum(sentence_count(text) for text in body_paragraphs),
            "cjk_char_count": sum(cjk_count(text) for text in body_paragraphs),
            "table_count": local_tables, "docx_sha256": sha256(path),
        }
        item_records.append(record)
        if position < 6 and (len(body_paragraphs) != 1 or record["sentence_count"] > 2 or record["cjk_char_count"] > 150):
            failures.append({"kind": "overview_item_granularity", "record": record})

    all_text = "\n".join(str(b["text"]) for b in doc_blocks if b["kind"] == "paragraph")
    if re.search(r"以[^。；\n]*企业投资项目可行性研究报告编写参考大纲[^。；\n]*(?:为结构基础|为编制基础|作为结构依据)", all_text):
        failures.append({"kind": "enterprise_outline_basis_leakage", "message": "正文把企业投资参考大纲写成结构基础"})

    result = {
        "status": "FAIL" if failures else "PASS",
        "reason": "FS_OUTLINE_STRUCTURE_FIT_FAIL" if failures else "FS_OUTLINE_STRUCTURE_FIT_PASS",
        "docx_path": str(path), "docx_sha256": sha256(path),
        "expected_items": EXPECTED_ITEMS, "actual_items": actual_items,
        "overview_item_records": item_records, "document_table_count": table_count,
        "failures": failures,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
