#!/usr/bin/env python3
"""Inventory formal engineering prose and require an independent, source-bound review.

Regex hits are review candidates, not AI-authorship probabilities or findings of
false engineering facts. Zero hits never grants PASS. PASS covers this language
gate only, never factual accuracy, native layout acceptance, or final release.
Only the standard library is required. See --self-test for executable examples.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

VERSION = "2.0.0"
REVIEW_CONTRACT = "FORMAL_ENGINEERING_REVIEW_20260927_V2"
PROFILE = "formal_engineering"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
OVERALL_KEYS = (
    "project_judgment", "mechanism", "implementation_actions",
    "claim_state", "numeric_boundaries",
)
EXCEPTION_TYPES = {"numerical_boundary", "technical_fact", "normative_quote"}
TECHNICAL_CUES = re.compile(
    r"实测|检测|试验|检查|现场|运行|故障|损坏|失效|测定|调查记录|技术记录|"
    r"(?:电子表|工作簿)[^。！？\n]{0,24}(?:列示|计算|引用|联动|校验|勾稽)"
)
NUMERIC_CUES = re.compile(r"\d|[０-９]|百分之|成活率|保存率|分母|计价范围|计量范围|费用范围|统计范围")
NORMATIVE_SOURCE = re.compile(r"GB|JGJ|CJJ|DB\d|ISO|IEC|第[一二三四五六七八九十百\d]+条|《[^》]+》", re.I)
REVIEW_TOPICS = {"overview", "necessity", "engineering", "operations", "conclusion", "other"}
SOURCE_STATES = {"documented", "assumption", "proposal", "unresolved", "not_applicable"}


@dataclass(frozen=True)
class SignalRule:
    rule_id: str
    pattern: str
    explanation: str
    exceptions: tuple[str, ...] = ()


RULES = (
    SignalRule(
        "AUTHOR_SOURCE_COMMENTARY",
        r"(?:根据|依据)(?:客户|用户)(?:提供|描述|反馈|所述)|"
        r"(?:据|根据|依据)(?:目前|当前|现有|已提供)(?:材料|资料)|"
        r"(?:材料|资料)显示但尚未核实|(?:由于|因)资料有限|"
        r"原方案(?:所列|所述|中的表述|的表述|中写|写明|写到|未说明)|"
        r"未定位为|根据原稿|(?:本次|当前)(?:材料|资料)(?:只能|仅能|尚未|未能)",
        "作者在说明材料处理或资料局限；正式稿应呈现项目事实、判断或实施安排。",
    ),
    SignalRule(
        "AUTHOR_PROCESS_EXPLANATION",
        r"以下为修改后的|作为\s*AI|本(?:段|稿|版)(?:主要|重点|仅|只|将|用于|说明|分析)|"
        r"本段主要说明|这一部分需要论证|建议后续进一步完善|"
        r"(?:保留|注明|标明).{0,14}(?:时间界限|作者说明|资料局限)|"
        r"(?:只能|仅能).{0,10}(?:证明|说明|支持)|(?:避免|以免).{0,14}(?:误判|误读|混淆)",
        "说明写法、取证能力或读者应怎样理解，尚未转换为正式工程论证。",
    ),
    SignalRule(
        "NEGATIVE_CONTRAST",
        r"(?:并非|不是)[^。！？\n]{0,100}而是|不在于[^。！？\n]{0,100}而在于",
        "对立式表达应改为直接陈述主体、作用机制和工程结果。",
    ),
    SignalRule(
        "NEGATIVE_OR_PROHIBITIVE_FORM",
        r"不能|不宜|不以|不作为|不应|不等于|不代表|不得|严禁|禁止|"
        r"不直接(?:等同|代表|作为|用于|说明)|不可(?:将|直接|视为|认定|替代)",
        "否定/禁止形式需逐项检查并优先改为正向条件；数值边界、真实技术事实和必要规范原文可作窄例外。",
        ("numerical_boundary", "technical_fact", "normative_quote"),
    ),
    SignalRule(
        "PROMOTIONAL_ABSOLUTE",
        r"完全契合|充分确凿|爆发式增长|巨大市场|瞬间消化|入住率极高|天然保障|"
        r"必然成功|绝对安全|无可替代|远超预期|极为突出|极为稳健",
        "宣传性或绝对化判断应由有范围、有依据的专业评价替代。",
    ),
    SignalRule(
        "INLINE_LABEL_COLON",
        r"(?:核心结论(?:为)?|主要结论|具体表现(?:为)?|主要包括|主要原因(?:是)?|"
        r"优势体现(?:在)?|风险表现(?:为)?|测算结果(?:为)?|分析如下|结论如下|建议如下)\s*[:：]|"
        r"(?:要点|要求)(?:如下|为)?\s*[:：]|"
        r"^(?:问题|原因|措施|效果|现象|建议|结论|要点|亮点)\s*[:：]",
        "无编号标签加冒号应改为完整陈述，或采用规范编号标题。",
    ),
    SignalRule(
        "AUTHOR_NAVIGATION",
        r"本章|本节|下文将|后文将|下文(?:说明|分析|展开)|"
        r"第[一二三四五六七八九十百\d]+章.{0,12}(?:展开|说明)",
        "作者导航不能替代章节中的项目论证。",
    ),
    SignalRule(
        "FORMULAIC_CONNECTOR",
        r"首先|其次|然后|此外|同时|不仅[^。！？\n]{0,60}还|综上所述|"
        r"总体来看|总体而言|综合来看|由此可见|在此背景下|需要指出的是|值得注意的是",
        "检查连词是否承担真实时序或事实关系；删去仅用于推动段落的套话。",
        ("technical_fact", "normative_quote"),
    ),
)
RULE_BY_ID = {rule.rule_id: rule for rule in RULES}


def norm(text: str) -> str:
    return re.sub(r"\s+", "", str(text))


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def markdown_visible(text: str) -> str:
    text = re.sub(r"!?\[([^\]]*)\]\([^\n)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    return text.replace("**", "").replace("__", "").replace("`", "").strip()


def numbered_heading(text: str) -> bool:
    return bool(re.match(r"^(?:第[一二三四五六七八九十百\d]+[章节]|\d+(?:[.．]\d+)*(?:[、.．\s])|[一二三四五六七八九十百]+、|[（(][一二三四五六七八九十百\d]+[）)])", text))


def extract_markdown(data: bytes) -> list[dict[str, Any]]:
    text = data.decode("utf-8-sig")
    records: list[dict[str, Any]] = []
    buffer: list[str] = []
    first_line = 1
    section = ""
    code_fence = False

    def add(value: str, kind: str, locator: str) -> None:
        visible = markdown_visible(value)
        if visible:
            records.append({"text": visible, "kind": kind, "locator": locator, "section": section})

    def flush() -> None:
        if buffer:
            add("\n".join(buffer), "body", f"line:{first_line}")
            buffer.clear()

    for line_number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            flush()
            code_fence = not code_fence
            continue
        if not stripped:
            flush()
            continue
        heading = re.match(r"^#{1,6}\s+(.+)$", stripped)
        if heading:
            flush()
            section = markdown_visible(heading.group(1))
            add(section, "heading", f"line:{line_number}")
            records[-1]["heading_level"] = len(stripped) - len(stripped.lstrip("#"))
        elif stripped.startswith("|") and stripped.endswith("|"):
            flush()
            cells = re.split(r"(?<!\\)\|", stripped)[1:-1]
            if cells and all(re.fullmatch(r"\s*:?-{3,}:?\s*", cell) for cell in cells):
                continue
            for column, cell in enumerate(cells, 1):
                add(cell.replace("\\|", "|"), "table_cell", f"line:{line_number}/cell:{column}")
        elif stripped.startswith(">"):
            flush()
            add(re.sub(r"^>\s?", "", stripped), "quote", f"line:{line_number}")
        elif re.match(r"^(?:图|表)\s*[一二三四五六七八九十\d]+(?:[-—.．]\d+)?[\s、：:]", stripped):
            flush()
            add(stripped, "caption", f"line:{line_number}")
        elif code_fence:
            flush()
            add(stripped, "visible_code", f"line:{line_number}")
        else:
            if not buffer:
                first_line = line_number
            buffer.append(line)
    flush()
    return records


def extract_docx(data: bytes) -> list[dict[str, Any]]:
    from io import BytesIO
    with zipfile.ZipFile(BytesIO(data)) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
        style_levels: dict[str, str] = {}
        heading_levels: dict[str, int] = {}
        if "word/styles.xml" in archive.namelist():
            styles = ET.fromstring(archive.read("word/styles.xml"))
            for style in styles.findall(W + "style"):
                name = style.find(W + "name")
                title = name.get(W + "val", "") if name is not None else ""
                if re.search(r"heading|标题", title, re.I) or style.find("./" + W + "pPr/" + W + "outlineLvl") is not None:
                    style_levels[style.get(W + "styleId", "")] = "heading"
                    outline = style.find("./" + W + "pPr/" + W + "outlineLvl")
                    number = re.search(r"(?:heading|标题)\s*(\d+)", title, re.I)
                    heading_levels[style.get(W + "styleId", "")] = int(outline.get(W + "val", "0")) + 1 if outline is not None else (int(number.group(1)) if number else 1)
                elif re.search(r"caption|题注", title, re.I):
                    style_levels[style.get(W + "styleId", "")] = "caption"
        body = root.find(W + "body")
        if body is None:
            raise ValueError("DOCX has no document body")
        records: list[dict[str, Any]] = []
        section = ""
        physical_index = 0

        def walk(element: ET.Element, path: str, in_table: bool = False) -> None:
            nonlocal section, physical_index
            if element.tag == W + "del":
                return
            if element.tag == W + "p":
                physical_index += 1
                parts: list[str] = []
                # Text boxes have their own paragraphs; avoid duplicating their text here.
                def visible(node: ET.Element) -> None:
                    if node.tag in {W + "del", W + "txbxContent"}:
                        return
                    if node.tag == W + "t":
                        parts.append(node.text or "")
                    elif node.tag in {W + "tab", W + "br", W + "cr"}:
                        parts.append(" ")
                    for child in node:
                        visible(child)
                visible(element)
                value = "".join(parts).strip()
                if value:
                    pstyle = element.find("./" + W + "pPr/" + W + "pStyle")
                    style_id = pstyle.get(W + "val", "") if pstyle is not None else ""
                    kind = "table_cell" if in_table else style_levels.get(style_id, "body")
                    if not in_table and element.find("./" + W + "pPr/" + W + "outlineLvl") is not None:
                        kind = "heading"
                    if kind == "body" and re.match(r"^(?:图|表)\s*\d+", value):
                        kind = "caption"
                    if kind == "heading":
                        section = value
                    records.append({"text": value, "kind": kind, "locator": f"document.xml/{path}/p:{physical_index}", "section": section})
                    if kind == "heading":
                        outline = element.find("./" + W + "pPr/" + W + "outlineLvl")
                        records[-1]["heading_level"] = int(outline.get(W + "val", "0")) + 1 if outline is not None else heading_levels.get(style_id, 1)
                for index, box in enumerate(element.iter(W + "txbxContent"), 1):
                    walk(box, f"{path}/textbox:{index}", in_table)
                return
            for index, child in enumerate(element, 1):
                walk(child, f"{path}/{child.tag.rsplit('}', 1)[-1]}:{index}", in_table or child.tag == W + "tbl")
        walk(body, "body")
        return records


def extract_input(path: Path) -> tuple[bytes, list[dict[str, Any]]]:
    data = path.read_bytes()
    if path.suffix.lower() == ".docx":
        records = extract_docx(data)
    elif path.suffix.lower() in {".md", ".markdown"}:
        records = extract_markdown(data)
    else:
        raise ValueError("input must be .md or .docx")
    if not records:
        raise ValueError("input contains no visible paragraphs")
    for index, record in enumerate(records, 1):
        record["paragraph_id"] = f"p{index:04d}"
    return data, records


def scan(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    signals: list[dict[str, Any]] = []
    for paragraph in records:
        for rule in RULES:
            if rule.rule_id == "INLINE_LABEL_COLON" and paragraph["kind"] == "heading" and numbered_heading(paragraph["text"]):
                continue
            for match in re.finditer(rule.pattern, paragraph["text"]):
                if (
                    rule.rule_id == "FORMULAIC_CONNECTOR"
                    and match.group() == "同时"
                    and match.start() > 0
                    and paragraph["text"][match.start() - 1:match.end() + 1] == "不同时间"
                ):
                    # "不同时间" denotes different times; its internal "同时"
                    # is not the simultaneous-action connector. Other matches
                    # in the same paragraph must still be reviewed separately.
                    continue
                if (
                    rule.rule_id == "INLINE_LABEL_COLON"
                    and paragraph["kind"] == "table_cell"
                    and match.start() == 0 and match.end() == len(paragraph["text"])
                    and len(norm(paragraph["text"])) <= 9
                ):
                    # A standalone column/row label is table structure. A cell
                    # containing "主要原因是：..." remains narrative and is scanned.
                    continue
                fingerprint = f"{paragraph['paragraph_id']}|{rule.rule_id}|{match.start()}|{match.group()}"
                signals.append({
                    "signal_id": "s_" + sha256(fingerprint.encode())[:16],
                    "rule_id": rule.rule_id,
                    "paragraph_id": paragraph["paragraph_id"],
                    "kind": paragraph["kind"], "locator": paragraph["locator"],
                    "section": paragraph["section"], "text": paragraph["text"],
                    "match": match.group(), "start": match.start(), "end": match.end(),
                    "explanation": rule.explanation,
                    "allowed_exception_types": list(rule.exceptions),
                })
    return signals


def rationale_ok(value: Any) -> bool:
    # Presence is machine-checkable; the substance of a reason requires reading.
    return isinstance(value, str) and bool(value.strip())


def chapter_inventory(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Locate actual chapter spans without assigning topics from title keywords."""
    headings = [r for r in records if r["kind"] == "heading" and numbered_heading(r["text"])]
    if not headings:
        headings = [r for r in records if r["kind"] == "heading"]
    level = min((r.get("heading_level", 1) for r in headings), default=1)
    starts = {r["paragraph_id"] for r in headings if r.get("heading_level", 1) == level}
    chapters: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for record in records:
        if current is None or record["paragraph_id"] in starts:
            current = {"chapter_id": record["paragraph_id"] if record["paragraph_id"] in starts else "frontmatter",
                       "title": record["text"] if record["paragraph_id"] in starts else "Unheaded material",
                       "scope_paragraphs": [], "content_paragraphs": []}
            chapters.append(current)
        current["scope_paragraphs"].append(record["paragraph_id"])
        if record["kind"] != "heading":
            current["content_paragraphs"].append(record["paragraph_id"])
    return [c for c in chapters if c["content_paragraphs"]]


def source_record_errors(item: dict[str, Any]) -> list[str]:
    state = item.get("source_state")
    if not isinstance(state, str) or state not in SOURCE_STATES:
        return ["source_state must declare documented, assumption, proposal, unresolved or not_applicable"]
    if state == "documented":
        sources = item.get("source_references")
        if not isinstance(sources, list) or not sources or any(
            not isinstance(s, dict) or not rationale_ok(s.get("source_id")) or not rationale_ok(s.get("locator")) for s in sources
        ):
            return ["documented judgment requires source_id and a source locator"]
    elif not rationale_ok(item.get("limitation")):
        return ["non-documented judgment requires the assumption, proposal, unresolved condition or applicability reason"]
    return []


def check_anchor(anchor: Any, paragraphs: dict[str, dict[str, Any]], *, signal: dict[str, Any] | None = None) -> str | None:
    if not isinstance(anchor, dict):
        return "anchor must contain paragraph_id and quote"
    pid = anchor.get("paragraph_id")
    quote = anchor.get("quote")
    if not isinstance(pid, str) or pid not in paragraphs or not isinstance(quote, str) or not norm(quote):
        return "anchor references no current paragraph or has an empty quote"
    if norm(quote) not in norm(paragraphs[pid]["text"]):
        return "anchor quote does not occur in the current paragraph"
    if signal and (pid != signal["paragraph_id"] or norm(signal["match"]) not in norm(quote)):
        return "exception anchor must contain the exact current signal in its paragraph"
    return None


def inspect_review(review: Any, source_sha: str, records: list[dict[str, Any]], signals: list[dict[str, Any]], document_type: str = "implementation_plan", *, historical_review: bool = False) -> dict[str, Any]:
    errors: list[str] = []
    closed: list[str] = []
    revision_required = False
    paragraphs = {record["paragraph_id"]: record for record in records}
    if not isinstance(review, dict):
        return {"valid": False, "errors": ["A current independent review is required."], "closed_signal_ids": [], "revision_required": False}
    if review.get("input_sha256") != source_sha:
        errors.append("input_sha256 does not match the current physical input")
    if review.get("applicable_profile") != PROFILE:
        errors.append("applicable_profile must be formal_engineering")
    legacy = review.get("review_contract") is None and historical_review
    if not legacy and review.get("review_contract") != REVIEW_CONTRACT:
        errors.append(f"review_contract must be {REVIEW_CONTRACT}; old overall-only reviews are historical inputs")
    reviewer = review.get("reviewer")
    if not isinstance(reviewer, dict) or not isinstance(reviewer.get("id"), str) or not reviewer.get("id", "").strip() or reviewer.get("independent") is not True or reviewer.get("is_author") is not False:
        errors.append("reviewer must identify an independent reviewer with independent=true and is_author=false")
    if not legacy:
        if not rationale_ok(review.get("author_id")) or not isinstance(reviewer, dict) or not rationale_ok(reviewer.get("run_id")):
            errors.append("current review requires author_id and the independent reviewer's actual run_id")
        if isinstance(reviewer, dict) and review.get("author_id") == reviewer.get("id"):
            errors.append("reviewer id must differ from author_id")
    scope = review.get("scope_paragraphs")
    if not isinstance(scope, list) or not all(isinstance(pid, str) for pid in scope) or len(scope) != len(set(scope)) or set(scope) != set(paragraphs):
        errors.append("scope_paragraphs must enumerate every current paragraph exactly once")
    overall = review.get("overall")
    if not isinstance(overall, dict):
        errors.append("overall must contain five reasoned, anchored conclusions")
        overall = {}
    inventory = {item["chapter_id"]: item for item in chapter_inventory(records)}
    covered_chapters: set[str] = set()
    covered_topics: set[str] = set()
    for key in OVERALL_KEYS:
        item = overall.get(key)
        if not isinstance(item, dict):
            errors.append(f"overall.{key} is missing")
            continue
        if item.get("status") != "PASS":
            errors.append(f"overall.{key} is not PASS")
            revision_required = True
        if not rationale_ok(item.get("rationale")):
            errors.append(f"overall.{key} needs a substantive rationale")
        anchors = item.get("anchors")
        if not isinstance(anchors, list) or not anchors:
            errors.append(f"overall.{key} requires current text anchors")
        else:
            for anchor in anchors:
                error = check_anchor(anchor, paragraphs)
                if error:
                    errors.append(f"overall.{key}: {error}")
        if legacy:
            continue
        judgments = item.get("chapter_judgments")
        if not isinstance(judgments, list) or not judgments:
            errors.append(f"overall.{key} requires source-bound chapter_judgments")
            continue
        seen_chapters: set[str] = set()
        for index, judgment in enumerate(judgments):
            prefix = f"overall.{key}.chapter_judgments[{index}]: "
            if not isinstance(judgment, dict):
                errors.append(prefix + "judgment must be an object")
                continue
            chapter_id = judgment.get("chapter_id")
            if not isinstance(chapter_id, str) or chapter_id not in inventory or chapter_id in seen_chapters:
                errors.append(prefix + "chapter_id must identify a current chapter once per group")
                continue
            seen_chapters.add(chapter_id)
            covered_chapters.add(chapter_id)
            if judgment.get("status") != "PASS":
                errors.append(prefix + "chapter judgment is not PASS")
                revision_required = True
            if not rationale_ok(judgment.get("observation")) or not rationale_ok(judgment.get("rationale")):
                errors.append(prefix + "record the observed content and why it supports or limits this judgment")
            topics = judgment.get("topics")
            if not isinstance(topics, list) or not topics or any(not isinstance(t, str) or t not in REVIEW_TOPICS for t in topics):
                errors.append(prefix + "topics must identify the actual review topics")
            else:
                covered_topics.update(topics)
            anchors = judgment.get("anchors")
            if not isinstance(anchors, list) or not anchors:
                errors.append(prefix + "chapter judgment requires current content anchors")
            else:
                for anchor in anchors:
                    error = check_anchor(anchor, paragraphs)
                    if error:
                        errors.append(prefix + error)
                    elif anchor["paragraph_id"] not in inventory[chapter_id]["content_paragraphs"]:
                        errors.append(prefix + "anchor must occur in the claimed chapter's content, not its title")
            errors.extend(prefix + error for error in source_record_errors(judgment))
    if not legacy:
        if not inventory or covered_chapters != set(inventory):
            errors.append("chapter_judgments must cover every current chapter with content")
        required_topics = REVIEW_TOPICS - {"other"} if document_type == "feasibility_study" else {"engineering"}
        if not required_topics <= covered_topics:
            errors.append("chapter_judgments missing required topics: " + ", ".join(sorted(required_topics - covered_topics)))
    base_valid = not errors
    dispositions = review.get("signal_dispositions", [])
    if not isinstance(dispositions, list):
        errors.append("signal_dispositions must be a list")
        dispositions = []
    signal_map = {signal["signal_id"]: signal for signal in signals}
    seen: set[str] = set()
    for item in dispositions:
        if not isinstance(item, dict):
            errors.append("each signal disposition must be an object")
            continue
        sid = item.get("signal_id")
        if not isinstance(sid, str) or sid not in signal_map or sid in seen:
            errors.append("signal disposition has a stale, unknown or duplicate signal_id")
            continue
        seen.add(sid)
        signal = signal_map[sid]
        exception = item.get("exception_type")
        prefix = f"{sid}: "
        item_errors: list[str] = []
        action = item.get("action")
        if action not in ({"retain_exception"} if legacy else {"retain_exception", "retain_reasoned", "revise"}):
            item_errors.append("current prose must be physically rewritten; a rewritten/approved label cannot close a surviving signal")
        if action == "revise":
            revision_required = True
        if action == "retain_exception" and (exception not in signal["allowed_exception_types"] or exception not in EXCEPTION_TYPES):
            item_errors.append("this signal has no such permitted exception")
        if not rationale_ok(item.get("rationale")):
            item_errors.append("exception requires a substantive project-specific reason")
        anchor_error = check_anchor(item.get("anchor"), paragraphs, signal=signal)
        if anchor_error:
            item_errors.append(anchor_error)
        if not legacy:
            if not rationale_ok(item.get("observation")):
                item_errors.append("record what the current wording actually means before the disposition")
            item_errors.extend(source_record_errors(item))
        quote_value = item.get("anchor", {}).get("quote", "") if isinstance(item.get("anchor"), dict) else ""
        quote = quote_value if isinstance(quote_value, str) else ""
        if legacy and exception == "numerical_boundary" and not NUMERIC_CUES.search(quote):
            item_errors.append("numerical boundary exception must anchor a numerical or measurement boundary")
        if legacy and exception == "technical_fact" and not TECHNICAL_CUES.search(quote):
            item_errors.append("technical fact exception must anchor an observed/tested/operational or explicit workbook-computation state")
        if exception == "normative_quote":
            source = item.get("source_reference", "")
            is_quote = signal["kind"] == "quote" or any(
                match.start() <= signal["start"] and match.end() >= signal["end"]
                for match in re.finditer(r"“[^”]*”|「[^」]*」|『[^』]*』|\"[^\"]*\"", signal["text"])
            )
            if not is_quote or not isinstance(source, str) or not source.strip() or (legacy and not NORMATIVE_SOURCE.search(source)):
                item_errors.append("normative exception requires visibly quoted text and an identifiable standard/clause reference")
        errors.extend(prefix + error for error in item_errors)
        if base_valid and not item_errors and action != "revise":
            closed.append(sid)
    # Malformed or stale independent reviews cannot close any signal.
    if errors:
        closed = []
    return {"valid": not errors, "errors": errors, "closed_signal_ids": closed, "revision_required": revision_required,
            "audit_mode": "historical_artifact_review" if historical_review else "new_artifact_review", "legacy_review": legacy}


def validate(path: Path, review: Any = None, document_type: str = "implementation_plan", *, historical_review: bool = False) -> dict[str, Any]:
    if document_type not in {"feasibility_study", "implementation_plan", "project_proposal"}:
        raise ValueError("this gate only applies to formal engineering reports")
    data, records = extract_input(path)
    source_sha = sha256(data)
    signals = scan(records)
    result = inspect_review(review, source_sha, records, signals, document_type, historical_review=historical_review)
    unresolved = [item["signal_id"] for item in signals if item["signal_id"] not in result["closed_signal_ids"]]
    if review is None:
        # A wording candidate is not a finding that the prose needs rewriting.
        status = "NEEDS_INDEPENDENT_REVIEW"
    elif unresolved or result["revision_required"]:
        status = "REVISE"
    elif not result["valid"]:
        status = "NEEDS_INDEPENDENT_REVIEW"
    else:
        status = "PASS"
    return {
        "schema_version": "1.0", "validator": "validate_formal_engineering_copy", "validator_version": VERSION,
        "applicable_profile": PROFILE, "document_type": document_type,
        "review_contract": REVIEW_CONTRACT, "historical_artifact_review": historical_review,
        "status": status, "gate_pass": status == "PASS", "release_eligible": False,
        "input": {"path": str(path.resolve()), "sha256": source_sha, "bytes": len(data)},
        "paragraphs": records, "signals": signals,
        "chapter_inventory": chapter_inventory(records),
        "unclosed_signal_ids": unresolved, "review_validation": result,
        "review_template": {
            "input_sha256": source_sha, "applicable_profile": PROFILE, "review_contract": REVIEW_CONTRACT,
            "author_id": "", "reviewer": {"id": "", "run_id": "", "independent": True, "is_author": False},
            "scope_paragraphs": [record["paragraph_id"] for record in records],
            "overall": {key: {"status": "PENDING", "rationale": "", "anchors": [], "chapter_judgments": []} for key in OVERALL_KEYS},
            "signal_dispositions": [],
        },
        "notes": [
            "Signals identify wording for independent review; they are not AI-authorship probabilities or findings of false facts.",
            "No regex-only PASS is possible. Review identity is declared and text anchors are verified; the tool cannot prove reviewer independence by itself.",
            "Chapter coverage, source-status records and nonempty reasons are verified structurally; their semantic adequacy and source truth require independent reading. No word-count or wording blacklist grants quality PASS.",
            "Rewritten prose must be saved and rescanned; old SHA-bound reviews cannot approve a new file.",
            "Embedded image pixels are not OCR-scanned. Independent review must examine their visible text; this gate does not replace factual, technical, financial or WPS review.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--review-json", type=Path)
    parser.add_argument("--out-json", type=Path)
    parser.add_argument("--document-type", choices=("feasibility_study", "implementation_plan", "project_proposal"), default="implementation_plan")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--historical-review", action="store_true", help="Explicitly audit old overall-only reviews; never authorizes a new release.")
    args = parser.parse_args(argv)
    if args.self_test:
        completed = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("test_validate_formal_engineering_copy.py"))], capture_output=True, text=True)
        print(json.dumps({"status": "PASS" if completed.returncode == 0 else "FAIL", "details": completed.stdout + completed.stderr}, ensure_ascii=False, indent=2))
        return completed.returncode
    if not args.input:
        parser.error("--input is required outside --self-test")
    try:
        review = json.loads(args.review_json.read_text("utf-8")) if args.review_json else None
        report = validate(args.input, review, args.document_type, historical_review=args.historical_review)
    except (OSError, ValueError, KeyError, ET.ParseError, zipfile.BadZipFile) as exc:
        report = {"status": "ERROR", "gate_pass": False, "release_eligible": False, "error": str(exc)}
    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_json:
        args.out_json.write_text(output + "\n", "utf-8")
    print(output)
    return 0 if report["status"] == "PASS" else (2 if report["status"] == "ERROR" else 1)


if __name__ == "__main__":
    raise SystemExit(main())
