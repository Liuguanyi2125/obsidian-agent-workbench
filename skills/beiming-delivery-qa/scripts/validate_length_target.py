#!/usr/bin/env python3
"""Plan and check a frozen page/character target for a BeiMing report.

Three subcommands, matching ``beiming-writing/references/length-control-contract.md``:

``plan``   turn the frozen target (pages or characters) into a body-character
           budget and per-chapter budgets before writing.
``draft``  measure a Markdown draft per chapter against the budget while writing.
``check``  measure the rendered DOCX + PDF and decide ``LENGTH_TARGET_FIT``.

Typical use::

    python3 validate_length_target.py plan --spec length_spec.json --out-json budget.json
    python3 validate_length_target.py draft --spec budget.json --markdown 正文.md
    python3 validate_length_target.py check --spec budget.json --docx 报告.docx --pdf 报告.pdf

Exit code 0 = PASS / ON_TRACK, 1 = FAIL / OFF_TRACK, 2 = input error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

VERSION = "LENGTH_TARGET_20261018_V1"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# Starting estimates of non-space characters per rendered page, before the
# first real render of the current document. Calibrated on a 2026-10-18 project
# proposal (仿宋 14 pt body, 1.5 line spacing, A4, with tables): 171,266
# characters over 326 WPS pages ≈ 525. The check step always replaces the
# estimate with the measured density of the current file.
DEFAULT_CHARS_PER_PAGE = {
    "formal_engineering": 500,  # 可研、项目建议书、工程方案：仿宋 14 pt
    "business_document": 650,   # 商业计划书、融资计划书：常见 12 pt 正文
}
DEFAULT_TOLERANCE_PCT = 10.0
MIN_TOLERANCE_PAGES = 2
FS_MIN_BODY_CHARS = 35000

CHAPTER_HEADING = re.compile(
    r"^(?:第[一二三四五六七八九十百零]+[章部分篇]|[一二三四五六七八九十]+、|附[件录表])"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def nonspace(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("spec must be a JSON object")
    return data


def target_of(spec: dict[str, Any]) -> dict[str, Any]:
    target = spec.get("length_target")
    if not isinstance(target, dict):
        raise ValueError("spec.length_target is required")
    unit = target.get("unit")
    value = target.get("target")
    if unit not in {"pages", "chars"} or not isinstance(value, (int, float)) or value <= 0:
        raise ValueError("length_target needs unit=pages|chars and a positive target")
    if not str(target.get("source", "")).strip():
        raise ValueError("length_target.source is required (client_order / template / delivery_spec / user)")
    return target


def bounds(target: dict[str, Any]) -> tuple[float, float]:
    value = float(target["target"])
    if "min" in target and "max" in target:
        return float(target["min"]), float(target["max"])
    pct = float(target.get("tolerance_pct", DEFAULT_TOLERANCE_PCT))
    delta = value * pct / 100
    if target["unit"] == "pages":
        delta = max(delta, MIN_TOLERANCE_PAGES)
    return value - delta, value + delta


def plan(spec: dict[str, Any]) -> dict[str, Any]:
    target = target_of(spec)
    profile = spec.get("layout_profile", "formal_engineering")
    cpp = float(spec.get("chars_per_page") or DEFAULT_CHARS_PER_PAGE.get(profile, 500))
    low, high = bounds(target)
    issues: list[str] = []
    if target["unit"] == "pages":
        fixed = float(spec.get("fixed_pages", 0))  # 封面、目录、附表等不随正文伸缩的页
        body_pages = float(target["target"]) - fixed
        if body_pages <= 0:
            raise ValueError("fixed_pages leaves no room for body pages")
        body_chars = round(body_pages * cpp)
        body_low = round(max(low - fixed, 0) * cpp)
        body_high = round((high - fixed) * cpp)
    else:
        body_chars = round(float(target["target"]))
        body_low, body_high = round(low), round(high)
    if spec.get("document_type") == "feasibility_study" and spec.get("report_mode", "formal_feasibility_full_report") == "formal_feasibility_full_report" and body_high < FS_MIN_BODY_CHARS:
        issues.append(
            f"CONFLICT_FS_MIN_BODY: 目标最多约 {body_high} 字符，低于正式可研 {FS_MIN_BODY_CHARS} 字符下限；写作前告知用户，由用户决定改篇幅目标还是改报告模式。"
        )
    chapters = spec.get("chapters") or []
    weight_total = sum(float(c.get("weight", 0)) for c in chapters)
    allocated = []
    if chapters:
        if weight_total <= 0:
            raise ValueError("chapters need positive weight values")
        running = 0
        for index, chapter in enumerate(chapters):
            share = float(chapter.get("weight", 0)) / weight_total
            chars = body_chars - running if index == len(chapters) - 1 else round(body_chars * share)
            running += chars
            allocated.append({
                "chapter": chapter["chapter"],
                "weight": chapter.get("weight"),
                "target_chars": chars,
                "min_chars": round(chars * 0.85),
                "max_chars": round(chars * 1.15),
                "target_pages_estimate": round(chars / cpp, 1),
            })
    return {
        "validator": "validate_length_target", "validator_version": VERSION, "mode": "plan",
        "status": "FAIL" if issues else "PASS",
        "length_target": target, "layout_profile": profile,
        "chars_per_page": cpp, "chars_per_page_basis": "spec" if spec.get("chars_per_page") else "default_estimate",
        "target_bounds": {"min": low, "max": high, "unit": target["unit"]},
        "body_chars": {"target": body_chars, "min": body_low, "max": body_high},
        "fixed_pages": spec.get("fixed_pages", 0),
        "chapters": allocated,
        "issues": issues,
        "note": "预算是写作前的估算；首次渲染后用 check 得到本稿实测每页字符数，再按差额逐章调整。",
    }


def markdown_chapters(text: str) -> list[dict[str, Any]]:
    chapters: list[dict[str, Any]] = []
    current = {"chapter": "<前置内容>", "chars": 0}
    for line in text.splitlines():
        stripped = line.strip()
        heading = re.match(r"^#\s+(.+)$", stripped)
        title = heading.group(1).strip() if heading else (stripped if CHAPTER_HEADING.match(stripped) and len(stripped) <= 40 else None)
        if title:
            chapters.append(current)
            current = {"chapter": title, "chars": 0}
            continue
        if re.match(r"^\s*\|?\s*:?-{3,}", stripped):
            continue
        current["chars"] += nonspace(re.sub(r"[#*`>|]", "", stripped))
    chapters.append(current)
    return [c for c in chapters if c["chars"] or c["chapter"] != "<前置内容>"]


def docx_chapters(docx: Path) -> tuple[list[dict[str, Any]], int]:
    with zipfile.ZipFile(docx) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
        toc_styles: set[str] = set()
        level_one: set[str] = set()
        if "word/styles.xml" in archive.namelist():
            for style in ET.fromstring(archive.read("word/styles.xml")).findall(W + "style"):
                style_id = style.attrib.get(W + "styleId", "")
                name_node = style.find(W + "name")
                name = "" if name_node is None else name_node.attrib.get(W + "val", "")
                if "toc" in name.lower() or "目录" in name:
                    toc_styles.add(style_id)
                outline = style.find(f"{W}pPr/{W}outlineLvl")
                if (outline is not None and outline.attrib.get(W + "val") == "0") or re.fullmatch(r"(?i)(heading|标题)\s*1", name):
                    level_one.add(style_id)
    chapters: list[dict[str, Any]] = []
    current = {"chapter": "<封面与目录>", "chars": 0}
    total = 0
    for paragraph in root.iter(W + "p"):
        text = "".join(t.text or "" for t in paragraph.iter(W + "t")).strip()
        if not text:
            continue
        style_node = paragraph.find(f"{W}pPr/{W}pStyle")
        style = "" if style_node is None else style_node.attrib.get(W + "val", "")
        if style in toc_styles or style.lower().startswith("toc"):
            continue
        direct = paragraph.find(f"{W}pPr/{W}outlineLvl")
        if style in level_one or (direct is not None and direct.attrib.get(W + "val") == "0"):
            chapters.append(current)
            current = {"chapter": text, "chars": 0}
            continue
        count = nonspace(text)
        current["chars"] += count
        total += count
    chapters.append(current)
    return [c for c in chapters if c["chars"] or c["chapter"] != "<封面与目录>"], total


def pdf_pages(pdf: Path) -> int:
    from pypdf import PdfReader  # listed in beiming-writing/requirements.txt

    return len(PdfReader(str(pdf)).pages)


def compare_chapters(actual: list[dict[str, Any]], budget: list[dict[str, Any]]) -> list[dict[str, Any]]:
    numerals = "一二三四五六七八九十"

    def ordinal(title: str) -> int | None:
        match = re.match(r"^\s*(?:第\s*([一二三四五六七八九十\d]+)\s*[章部分篇]|([一二三四五六七八九十]+)、|(\d+)[\s、.．])", title)
        if not match:
            return None
        raw = next(group for group in match.groups() if group)
        if raw.isdigit():
            return int(raw)
        if raw == "十":
            return 10
        if raw.startswith("十"):
            return 10 + numerals.index(raw[1]) + 1
        if raw.endswith("十"):
            return (numerals.index(raw[0]) + 1) * 10
        if "十" in raw:
            tens, ones = raw.split("十")
            return (numerals.index(tens) + 1) * 10 + numerals.index(ones) + 1
        return numerals.index(raw) + 1 if raw in numerals else None

    def key(title: str) -> str:
        return re.sub(r"[\s第章、.．0-9一二三四五六七八九十]+", "", title)[:12]

    by_ordinal = {ordinal(c["chapter"]): c for c in actual if ordinal(c["chapter"]) is not None}
    by_key = {key(c["chapter"]): c for c in actual}
    rows = []
    for item in budget:
        number = ordinal(item["chapter"])
        found = by_ordinal.get(number) if number is not None else None
        found = found or by_key.get(key(item["chapter"]))
        chars = found["chars"] if found else 0
        state = "ON_BUDGET"
        if chars < item["min_chars"]:
            state = "UNDER"
        elif chars > item["max_chars"]:
            state = "OVER"
        rows.append({
            "chapter": item["chapter"], "actual_chars": chars, "target_chars": item["target_chars"],
            "delta_chars": chars - item["target_chars"], "state": state, "matched": found is not None,
        })
    return rows


def draft(spec: dict[str, Any], markdown: Path) -> dict[str, Any]:
    chapters = markdown_chapters(markdown.read_text("utf-8"))
    total = sum(c["chars"] for c in chapters)
    body = spec.get("body_chars") or {}
    rows = compare_chapters(chapters, spec.get("chapters") or [])
    off = [r for r in rows if r["state"] != "ON_BUDGET" and r["actual_chars"] > 0]
    total_state = "ON_TRACK"
    if body and body.get("max") and total > body["max"]:
        total_state = "OVER"
    return {
        "validator": "validate_length_target", "validator_version": VERSION, "mode": "draft",
        "status": "OFF_TRACK" if off or total_state == "OVER" else "ON_TRACK",
        "markdown": str(markdown.resolve()), "markdown_sha256": sha256(markdown),
        "draft_total_chars": total, "body_chars_budget": body,
        "chapters": rows,
        "note": "已写完的章节超出或不足本章预算 15% 时，先修本章再写下一章；未开写的章节显示 UNDER 属正常。",
    }


def check(spec: dict[str, Any], docx: Path, pdf: Path | None, pdf_source: str) -> dict[str, Any]:
    target = target_of(spec)
    low, high = bounds(target)
    chapters, total_chars = docx_chapters(docx)
    pages = pdf_pages(pdf) if pdf else None
    issues: list[str] = []
    if target["unit"] == "pages":
        if pages is None:
            raise ValueError("a page target needs --pdf exported from the current DOCX")
        actual = pages
    else:
        actual = total_chars
    measured_cpp = round(total_chars / pages, 1) if pages else None
    within = low <= actual <= high
    gap = 0.0
    if actual < low:
        gap = float(target["target"]) - actual
    elif actual > high:
        gap = float(target["target"]) - actual
    if not within:
        if target["unit"] == "pages" and measured_cpp:
            chars_gap = round(gap * measured_cpp)
            issues.append(
                f"实际 {actual} 页，目标 {target['target']} 页（允许 {low:g}—{high:g}）；"
                f"按本稿实测约 {measured_cpp} 字符/页，需要{'增加' if gap > 0 else '删减'}约 {abs(chars_gap)} 字符。"
            )
        else:
            issues.append(f"实际 {actual} 字符，目标 {target['target']}（允许 {low:g}—{high:g}）。")
    if pdf_source not in {"wps", "word"}:
        issues.append("页数取自非 WPS/Word 导出件，只能作调整参考，不能作为 LENGTH_TARGET_FIT 放行依据。")
    rows = compare_chapters(chapters, spec.get("chapters") or [])
    status = "PASS" if within and pdf_source in {"wps", "word"} else "FAIL"
    if within and pdf_source not in {"wps", "word"}:
        status = "NOT_VERIFIED"
    return {
        "validator": "validate_length_target", "validator_version": VERSION, "mode": "check",
        "status": status,
        "docx": str(docx.resolve()), "docx_sha256": sha256(docx),
        "pdf": str(pdf.resolve()) if pdf else None, "pdf_sha256": sha256(pdf) if pdf else None,
        "pdf_source": pdf_source,
        "length_target": target, "allowed": {"min": low, "max": high},
        "actual": {"pages": pages, "nonspace_chars_excluding_toc": total_chars, "measured_chars_per_page": measured_cpp},
        "chapters": rows,
        "adjust_first": sorted(
            [r for r in rows if r["state"] != "ON_BUDGET"],
            key=lambda r: abs(r["delta_chars"]), reverse=True,
        )[:5],
        "issues": issues,
        "release_eligible": False,
        "note": "调整只能改内容：不足时补本章缺的论证、数据和表图，超出时删重复、套话和不属于本章的内容；不得改字号、行距、页边距或插空白页。",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    p_plan = sub.add_parser("plan")
    p_plan.add_argument("--spec", type=Path, required=True)
    p_plan.add_argument("--out-json", type=Path)
    p_draft = sub.add_parser("draft")
    p_draft.add_argument("--spec", type=Path, required=True, help="budget JSON produced by plan")
    p_draft.add_argument("--markdown", type=Path, required=True)
    p_draft.add_argument("--out-json", type=Path)
    p_check = sub.add_parser("check")
    p_check.add_argument("--spec", type=Path, required=True, help="budget JSON produced by plan")
    p_check.add_argument("--docx", type=Path, required=True)
    p_check.add_argument("--pdf", type=Path)
    p_check.add_argument("--pdf-source", choices=("wps", "word", "libreoffice", "other"), default="wps")
    p_check.add_argument("--out-json", type=Path)
    args = parser.parse_args(argv)
    try:
        spec = load_json(args.spec)
        if args.mode == "plan":
            report = plan(spec)
        elif args.mode == "draft":
            report = draft(spec, args.markdown)
        else:
            report = check(spec, args.docx, args.pdf, args.pdf_source)
    except (OSError, ValueError, KeyError, ImportError, ET.ParseError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        report = {"validator": "validate_length_target", "status": "ERROR", "error": str(exc)}
    output = json.dumps(report, ensure_ascii=False, indent=2)
    if getattr(args, "out_json", None):
        args.out_json.write_text(output + "\n", "utf-8")
    print(output)
    if report["status"] == "ERROR":
        return 2
    return 0 if report["status"] in {"PASS", "ON_TRACK"} else 1


if __name__ == "__main__":
    sys.exit(main())
