#!/usr/bin/env python3
"""Fail-closed check for the feasibility report basis/principles section.

Uses standard-library OOXML parsing so the gate does not depend on python-docx.
It verifies the user-required structure and catches template/example leakage;
it cannot independently prove that every citation is legally current.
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
EXPECTED_PRINCIPLES = ["科学性原则", "合理性原则", "合规性原则", "可持续性原则"]
LEAKAGE = ["19.88亩", "3.5%", "低空经济", "人形机器人", "特斯拉Optimus", "Tesla Optimus", "5类主营业务"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def paragraph_text(element: ET.Element) -> str:
    return "".join(node.text or "" for node in element.findall(".//w:t", NS)).strip()


TOC_TAIL = re.compile(r"(?:\t|\.{2,}|…{2,}|·{2,})\s*\d+\s*$|[^\d.]\d{1,3}$")


def style_info(archive: ZipFile) -> tuple[dict[str, str], dict[str, int]]:
    """styleId -> lower-cased name, and styleId -> heading level (outlineLvl or heading N name)."""
    names: dict[str, str] = {}
    levels: dict[str, int] = {}
    if "word/styles.xml" not in archive.namelist():
        return names, levels
    root = ET.fromstring(archive.read("word/styles.xml"))
    for style in root.findall("w:style", NS):
        sid = style.get(f"{{{W}}}styleId", "")
        name_node = style.find("w:name", NS)
        name = (name_node.get(f"{{{W}}}val", "") if name_node is not None else "").lower()
        names[sid] = name
        outline = style.find("w:pPr/w:outlineLvl", NS)
        match = re.search(r"(?:heading|标题)\s*([1-9])", name)
        if outline is not None and (outline.get(f"{{{W}}}val") or "").isdigit():
            levels[sid] = int(outline.get(f"{{{W}}}val")) + 1
        elif match:
            levels[sid] = int(match.group(1))
    return names, levels


def paragraph_records(path: Path) -> list[dict[str, object]]:
    """Top-level body paragraphs with TOC membership and heading level.

    07-07: the 编制依据 locator used to take the first text match, which is
    usually the 目录 line ``1.3.1 编制依据……3``.  TOC paragraphs are those in a
    TOC field result, with a toc-named style, or ending in a page-number tail
    while the matching heading exists later in the body.
    """
    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
        names, levels = style_info(archive)
    records: list[dict[str, object]] = []
    toc_stack: list[bool] = []
    instr = ""
    for node in root.findall(".//w:body/w:p", NS):
        in_toc_field = any(toc_stack)
        for child in node.iter():
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "fldChar":
                kind = child.get(f"{{{W}}}fldCharType")
                if kind == "begin":
                    toc_stack.append(False)
                    instr = ""
                elif kind == "separate" and toc_stack:
                    toc_stack[-1] = bool(re.match(r"\s*TOC\b", instr, re.I))
                    in_toc_field = in_toc_field or toc_stack[-1]
                elif kind == "end" and toc_stack:
                    toc_stack.pop()
            elif tag == "instrText":
                instr += child.text or ""
            elif tag == "fldSimple" and re.match(r"\s*TOC\b", child.get(f"{{{W}}}instr", ""), re.I):
                in_toc_field = True
        style_node = node.find("w:pPr/w:pStyle", NS)
        sid = style_node.get(f"{{{W}}}val", "") if style_node is not None else ""
        name = names.get(sid, sid.lower())
        direct = node.find("w:pPr/w:outlineLvl", NS)
        level = int(direct.get(f"{{{W}}}val")) + 1 if direct is not None and (direct.get(f"{{{W}}}val") or "").isdigit() else levels.get(sid)
        toc_style = name.replace(" ", "").startswith("toc") or "目录" in name or sid.lower().startswith("toc")
        records.append({"text": paragraph_text(node), "style": sid, "is_toc": bool(in_toc_field or toc_style), "level": level})
    return records


def paragraphs(path: Path) -> list[str]:
    return [str(record["text"]) for record in paragraph_records(path)]


def locate_heading(records: list[dict[str, object]], pattern: str, preferred: str | None = None) -> tuple[int | None, str]:
    """First non-TOC match, preferring the numbered title and a styled heading; returns (index, how)."""
    candidates = [i for i, record in enumerate(records) if marker(str(record["text"]), pattern)]
    if not candidates:
        return None, "missing"
    non_toc = [i for i in candidates if not records[i]["is_toc"]]
    if preferred:
        numbered = [i for i in non_toc if marker(str(records[i]["text"]), preferred)]
        if numbered:
            non_toc = numbered
    headed = [i for i in non_toc if records[i]["level"] is not None]
    if headed:
        return headed[0], "heading_style"
    untailed = [i for i in non_toc if not TOC_TAIL.search(str(records[i]["text"]).replace(" ", ""))]
    if untailed:
        return untailed[0], "text_match_outside_toc"
    if non_toc:
        return non_toc[0], "text_match_with_page_tail"
    return candidates[0], "toc_only"


def marker(text: str, pattern: str) -> bool:
    return re.search(pattern, text.replace(" ", ""), flags=re.I) is not None


DEFAULT_SECTION_END = r"^(?:1\.4|主要结论与建议|（四）)"


def validate(path: Path, section_end_regex: str = DEFAULT_SECTION_END) -> dict[str, object]:
    records = paragraph_records(path)
    ps = [str(record["text"]) for record in records]
    text = "\n".join(ps)
    failures: list[dict[str, object]] = []
    basis_heading, basis_how = locate_heading(records, r"(?:1\.3\.1|编制依据)", r"^1\.3\.1")
    principle_heading, principle_how = locate_heading(records, r"(?:1\.3\.2|编制原则)", r"^1\.3\.2")
    if basis_heading is None:
        failures.append({"kind": "basis_heading_missing", "expected": "1.3.1 编制依据"})
    elif basis_how == "toc_only":
        failures.append({"kind": "basis_heading_only_in_toc", "expected": "正文中的 1.3.1 编制依据 标题", "toc_text": ps[basis_heading]})
    if principle_heading is None:
        failures.append({"kind": "principles_heading_missing", "expected": "1.3.2 编制原则"})
    elif principle_how == "toc_only":
        failures.append({"kind": "principles_heading_only_in_toc", "expected": "正文中的 1.3.2 编制原则 标题", "toc_text": ps[principle_heading]})
    args = argparse.Namespace(section_end_regex=section_end_regex)

    basis_records: list[str] = []
    if basis_heading is not None:
        end = principle_heading if principle_heading is not None and principle_heading > basis_heading else next((i for i in range(basis_heading + 1, len(ps)) if not records[i]["is_toc"] and marker(ps[i], args.section_end_regex)), len(ps))
        basis_records = [v for i, v in enumerate(ps[basis_heading + 1:end], basis_heading + 1) if v and not records[i]["is_toc"]]
        titles = [v for v in basis_records if "《" in v or re.search(r"[《〈].+[》〉]", v)]
        if len(titles) < 3:
            failures.append({"kind": "basis_list_too_short", "title_like_records": len(titles), "basis_records": basis_records[:20]})
        if any(re.search(r"文号\s*(待补|待确认|不详)|〔?\s*待补", v) for v in basis_records):
            failures.append({"kind": "basis_placeholder_number", "message": "文号不得以待补占位进入正式依据清单"})

    principle_records: list[str] = []
    if principle_heading is not None:
        end = next((i for i in range(principle_heading + 1, len(ps)) if not records[i]["is_toc"] and marker(ps[i], args.section_end_regex)), len(ps))
        principle_records = [v for i, v in enumerate(ps[principle_heading:end], principle_heading) if v and not records[i]["is_toc"]]
        missing = [label for label in EXPECTED_PRINCIPLES if label not in "\n".join(principle_records)]
        if missing:
            failures.append({"kind": "principles_missing", "missing": missing})
        # The four principles are a fixed set; extra numbered principle labels are a drift signal.
        labels = re.findall(r"(?:[1-4][、.．]\s*|（[1-4]）\s*)(?!\d)([^：:。\n]{2,12}原则)", "\n".join(principle_records))
        extras = sorted(set(labels) - set(EXPECTED_PRINCIPLES))
        if extras:
            failures.append({"kind": "unexpected_extra_principles", "extras": extras})

    leakage = [token for token in LEAKAGE if token.lower() in text.lower()]
    if leakage:
        failures.append({"kind": "template_example_leakage", "tokens": leakage})

    result = {
        "status": "FAIL" if failures else "PASS",
        "reason": "FS_BASIS_PRINCIPLES_FIT_FAIL" if failures else "FS_BASIS_PRINCIPLES_FIT_PASS",
        "docx_path": str(path.resolve()),
        "docx_sha256": sha256(path),
        "basis_heading_index": basis_heading,
        "principles_heading_index": principle_heading,
        "basis_heading_text": ps[basis_heading] if basis_heading is not None else None,
        "basis_heading_located_by": basis_how,
        "principles_heading_located_by": principle_how,
        "basis_records": basis_records,
        "principle_records": principle_records,
        "expected_principles": EXPECTED_PRINCIPLES,
        "failures": failures,
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx", type=Path)
    parser.add_argument("--section-end-regex", default=DEFAULT_SECTION_END, help="受理机关目录例外：依据和原则所在节之后的下一个标题")
    args = parser.parse_args()
    path = args.docx.expanduser().resolve()
    if not path.is_file():
        print(json.dumps({"status": "FAIL", "reason": "DOCX_NOT_FOUND", "path": str(path)}, ensure_ascii=False, indent=2))
        return 1
    result = validate(path, args.section_end_regex)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
