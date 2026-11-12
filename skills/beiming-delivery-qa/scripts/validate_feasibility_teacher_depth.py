#!/usr/bin/env python3
"""Validate the teacher-approved full-report depth/profile routing for a DOCX.

This is a structural gate, not a substitute for subject-matter, financial, or WPS
review. It deliberately checks the current DOCX rather than a task card claim.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph


# 北冥老师指定南通标准模板（2026-10-24）：一级目录、二级下限、三级覆盖和附表索引。
DEFAULT_PROFILE = {
    "chapters": [
        "概述", "项目建设背景和必要性", "项目需求分析与产出方案", "项目选址与要素保障",
        "项目建设方案", "项目运营方案", "节能分析", "项目融资与财务方案", "项目招投标",
        "项目影响效果分析", "项目风险管控方案", "研究结论及建议", "附表、附图和附件",
    ],
    "min_sections": {"2": 3, "3": 3, "4": 3, "5": 5, "6": 4, "7": 5, "8": 5, "9": 3, "10": 5, "11": 2, "12": 2, "13": 2},
    "chapters_requiring_level3": [str(n) for n in range(1, 13)],
    "appendix_markers": ["主要政策和数据来源", "财务预测附表"],
    "forbidden_chapter_summary_patterns": ["^本章小结", "^第[一二三四五六七八九十]+章小结", "^本章从", "^本章(?:主要|重点)?(?:论证|分析|阐述)了"],
}

CHAPTER_RE = re.compile(r"^第([一二三四五六七八九十百]+)章\s*(.*)$")
SECTION_RE = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+))?(?:\.\d+)?\s*")
TOC_TAIL_RE = re.compile(r"(?:\t|\.{2,}|…{2,})\s*\d+\s*$")
CAPTION_RE = re.compile(r"^(?:续)?表\s*\d+\s*[-－—]\s*\d+\s*\S")
FRAGMENT_HEADING_RE = re.compile(
    r"^(?:为|经评估|经测算|按上述|以项目|由建设|通过上述|围绕|建成后|一是|二是|三是|项目为|本项目|项目位于|项目建立|项目落实|项目年)"
    r"|方面$|如下$|以下|[，。；：]|\*\*"
)
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def cn_to_int(text: str) -> int:
    if text == "十":
        return 10
    if text.startswith("十"):
        return 10 + CN_NUM.get(text[1:], 0)
    if "十" in text:
        tens, _, ones = text.partition("十")
        return CN_NUM.get(tens, 0) * 10 + CN_NUM.get(ones, 0)
    return CN_NUM.get(text, 0)


DEFAULT_PROFILE_PATH = Path(__file__).resolve().parents[2] / "beiming-writing/references/feasibility-nantong-standard-template-profile-20261024.json"
DEFAULT_TEMPLATE_PROFILE_ID = "FS_NANTONG_STANDARD_TEMPLATE_20261024_V1"


def load_profile(path: Path) -> dict:
    profile = dict(DEFAULT_PROFILE)
    # 10-19：输出里写明实际采用的深度 profile 来源，避免把内置南通数字误当成本案冻结大纲。
    profile["template_profile_id"] = DEFAULT_TEMPLATE_PROFILE_ID
    if not path.exists():
        profile["profile_source"] = "builtin_fallback"
        return profile
    profile["profile_source"] = "default_nantong_json" if path.resolve() == DEFAULT_PROFILE_PATH.resolve() else "explicit_profile_json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("template_profile_id"):
        profile["template_profile_id"] = str(data["template_profile_id"])
    for key in ("chapters", "chapters_requiring_level3", "appendix_markers", "forbidden_chapter_summary_patterns"):
        if data.get(key):
            profile[key] = data[key]
    counts = data.get("min_sections") or data.get("industrial_park_min_sections")
    if counts:
        # Older profile JSON used keys such as ``chapter_2``; normalize to Arabic chapter numbers.
        profile["min_sections"] = {
            (str(k).split("chapter_", 1)[1] if str(k).startswith("chapter_") else str(k)): int(v)
            for k, v in counts.items()
        }
    return profile


def is_toc(paragraph: Paragraph, text: str) -> bool:
    style = (paragraph.style.name if paragraph.style is not None else "").lower()
    return "toc" in style or bool(TOC_TAIL_RE.search(text))


def extract_structure(docx_path: Path) -> dict:
    doc = Document(str(docx_path))
    chapters: list[tuple[int, str]] = []
    sections: dict[str, set[str]] = {}
    level3: dict[str, set[str]] = {}
    summaries: list[str] = []
    orphan_tables: list[dict] = []
    all_text: list[str] = []
    body_paragraphs: list[str] = []
    heading_ids: list[tuple[str, str]] = []
    sequence: list[tuple[str, str]] = []  # ("heading", number) or ("body", "") in document order
    previous: tuple[str, str] | None = None  # (kind, text) of the previous non-empty body element

    for element in doc.element.body.iterchildren():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "tbl":
            table = Table(element, doc)
            for row in table.rows:
                for cell in row.cells:
                    all_text.extend(" ".join(p.text.split()).strip() for p in cell.paragraphs if p.text.strip())
            # 第十三章附表按模板用“××表（年份段）”命名，不编“表X-X”号。
            if chapters and chapters[-1][0] < 13 and previous is not None:
                kind, text = previous
                # A body table needs its caption directly above it; split continuation tables and
                # financial appendix tables that sit right under their x.y.z heading are allowed.
                if not (kind == "table" or (kind == "paragraph" and (CAPTION_RE.match(text) or SECTION_RE.match(text) or text.startswith(("单位", "续", "附表")) or text.endswith("估算表")))):
                    orphan_tables.append({"chapter": chapters[-1][0], "text_above": text[:60]})
            previous = ("table", "")
            sequence.append(("body", ""))
            continue
        if tag != "p":
            continue
        paragraph = Paragraph(element, doc)
        raw = paragraph.text
        text = " ".join(raw.split()).strip()
        if not text:
            continue
        all_text.append(text)
        if is_toc(paragraph, raw):
            continue
        body_paragraphs.append(text)
        previous = ("paragraph", text)
        chapter = CHAPTER_RE.match(text)
        if chapter and len(text) <= 30:
            chapters.append((cn_to_int(chapter.group(1)), chapter.group(2).strip()))
            sequence.append(("heading", f"{cn_to_int(chapter.group(1))}"))
            continue
        match = SECTION_RE.match(text)
        if not (match and len(text) <= 40):
            sequence.append(("body", ""))
        if match and len(text) <= 40:
            heading_ids.append((match.group(0).strip(), SECTION_RE.sub("", text).strip()))
            sequence.append(("heading", match.group(0).strip()))
            chapter_no, section_no, subsection_no = match.groups()
            sections.setdefault(chapter_no, set()).add(f"{chapter_no}.{section_no}")
            if subsection_no:
                level3.setdefault(chapter_no, set()).add(f"{chapter_no}.{section_no}.{subsection_no}")
    # A third/fourth-level heading followed straight by a heading that is not its own child is an empty shell.
    empty_headings = []
    for index, (kind, number) in enumerate(sequence):
        if kind != "heading" or number.count(".") < 2:
            continue
        following = sequence[index + 1] if index + 1 < len(sequence) else ("heading", "")
        if following[0] == "heading" and not following[1].startswith(number + "."):
            empty_headings.append(number)
    return {
        "empty_headings": empty_headings,
        "chapters": chapters,
        "sections": sections,
        "level3": level3,
        "orphan_tables": orphan_tables,
        "heading_ids": heading_ids,
        "body_paragraphs": body_paragraphs,
        "all_text": "\n".join(all_text),
    }


def validate(docx_path: Path, mode: str, profile_path: Path, authority_map: Path | None = None) -> tuple[bool, dict]:
    structure = extract_structure(docx_path)
    sections, all_text = structure["sections"], structure["all_text"]
    profile = load_profile(profile_path)
    counts = profile["min_sections"]
    issues: list[str] = []
    observed = {chapter: len(ids) for chapter, ids in sections.items()}
    authority_result = None

    if mode == "formal_feasibility_full_report" and authority_map is not None:
        # 受理机关目录例外：章节编号不再是统一 13 章，深度按映射中的深度单元核对。
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import validate_feasibility_authority_directory as authority

        authority_result = authority.validate(docx_path.resolve(), json.loads(authority_map.read_text("utf-8")))
        observed = {}
        for failure in authority_result["failures"]:
            issues.append(f"受理机关目录映射未通过：{failure['kind']}")
    if mode == "formal_feasibility_full_report":
        if authority_map is None:
            expected = profile["chapters"]
            actual_titles = [title for _, title in structure["chapters"]]
            if actual_titles != expected:
                issues.append(f"一级目录与南通标准模板不一致：期望 {expected}，实际 {actual_titles}")
            for chapter in profile["chapters_requiring_level3"]:
                if not structure["level3"].get(chapter):
                    issues.append(f"第{chapter}章没有三级标题（x.y.z），未按模板逐项展开")
        for chapter, minimum in ({} if authority_map is not None else counts).items():
            actual = observed.get(chapter, 0)
            if actual < minimum:
                issues.append(f"第{chapter}章二级功能单元 {actual} < {minimum}")
        for marker in profile["appendix_markers"]:
            if marker not in all_text:
                issues.append(f"缺少正式可研附件索引：{marker}")
        summary_res = [re.compile(p) for p in profile["forbidden_chapter_summary_patterns"]]
        for text in structure["body_paragraphs"]:
            if any(r.search(text) for r in summary_res):
                issues.append(f"出现章节小结段落：{text[:40]}")
        # 2026-10-24：拦截把段落开头机械切成三级标题、重复编号和同义重复标题的“凑层级”做法。
        seen: dict[str, str] = {}
        for number, title in structure["heading_ids"]:
            if number in seen:
                issues.append(f"标题编号重复：{number}（{seen[number]} / {title}）")
            seen.setdefault(number, title)
            if FRAGMENT_HEADING_RE.search(title):
                issues.append(f"标题像是从段落开头截出来的：{number} {title}")
        siblings: dict[str, list[str]] = {}
        for number, title in structure["heading_ids"]:
            parent = number.rsplit(".", 1)[0]
            core = re.sub(r"(?:方面|分析|情况)$", "", title)
            if core and core in siblings.get(parent, []):
                issues.append(f"同一节下标题重复：{number} {title}")
            siblings.setdefault(parent, []).append(core)
        # 正文长段落重复出现（依据清单条目允许在不同章节引用）。
        seen_paragraphs: set[str] = set()
        for text in structure["body_paragraphs"]:
            if len(text) <= 50 or re.match(r"^(?:（\d+）|\d+[.、])", text):
                continue
            if text in seen_paragraphs:
                issues.append(f"正文段落重复出现：{text[:30]}")
            seen_paragraphs.add(text)
        for number in structure["empty_headings"]:
            issues.append(f"标题下面没有内容：{number}")
        for orphan in structure["orphan_tables"]:
            issues.append(f"第{orphan['chapter']}章表格上方不是表题（表X-X 名称）：{orphan['text_above']}")
    elif mode == "investment_decision_review":
        if not any(marker in all_text for marker in ("投资决策审查", "投资决策复审", "复审闸门")):
            issues.append("投决审查模式缺少封面/正文角色标识")
    else:
        raise ValueError(f"unsupported mode: {mode}")

    payload = {
        "validator": "FS_TEACHER_APPROVED_FULL_REPORT_FIT",
        "docx": str(docx_path),
        "mode": mode,
        "template_profile_id": profile["template_profile_id"],
        "profile_source": profile["profile_source"],
        "profile_path": str(profile_path),
        "profile_warnings": (
            ["未找到 profile JSON，使用脚本内置南通模板数字；正式订单须传入任务冻结的 --profile-json。"]
            if profile["profile_source"] == "builtin_fallback" else []
        ),
        "observed_chapters": [title for _, title in structure["chapters"]],
        "observed_level3_counts": {chapter: len(ids) for chapter, ids in structure["level3"].items()},
        "observed_section_counts": observed,
        "required_section_counts": counts if mode == "formal_feasibility_full_report" else {},
        "authority_directory_map": str(authority_map) if authority_map else None,
        "authority_directory_result": authority_result["reason"] if authority_result else None,
        "issues": issues,
        "status": "PASS" if not issues else "FAIL",
    }
    return not issues, payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx", type=Path)
    parser.add_argument(
        "--mode",
        default="formal_feasibility_full_report",
        choices=("formal_feasibility_full_report", "investment_decision_review"),
        help="报告模式；普通可研订单默认使用正式完整可研模式。",
    )
    parser.add_argument(
        "--profile-json",
        type=Path,
        default=DEFAULT_PROFILE_PATH,
    )
    parser.add_argument("--authority-directory-map", type=Path, help="受理机关目录例外：按映射核对各标准章节的深度单元")
    args = parser.parse_args()
    try:
        ok, payload = validate(args.docx, args.mode, args.profile_json, args.authority_directory_map)
    except Exception as exc:  # pragma: no cover - CLI diagnostic path
        print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
