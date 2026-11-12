#!/usr/bin/env python3
"""Scan a delivered DOCX for text-layout defects that format validators miss.

Checks (all document types):

* ``MARKDOWN_RESIDUE``: Markdown syntax left in visible text, e.g. a heading
  marker glued to the end of the previous paragraph (``……展开。### 4.6.3 指标``),
  ``**bold**``, backticks, table separators, links or list markers.
* ``FORMULA_INLINE_WITH_TEXT``: a formula appended to a lead-in sentence
  (``设计流量按推理公式计算：Q = ψ × q × F``) instead of its own centred line.
* ``FORMULA_SYMBOLS_INLINE``: ``式中：`` followed by several symbol definitions
  in one paragraph instead of one symbol per line.
* ``BASIS_ITEMS_INLINE``: under a 编制依据 heading, several documents run
  together in one paragraph instead of one document per line.
* ``PROMOTION_LEAK``: the BeiMing teacher introduction or WeChat contact in a
  client file (about-beiming.md section 5).
* ``BASIS_ITEM_COMMENTARY``: a 编制依据 item that carries evaluation or
  argument after the document name and number.

General Word checks added 2026-11-03 (checklist item 24, all document types;
default on unless marked opt-in):

* ``TEXT_INVISIBLE``: white text on no/white fill, or text colour equal to
  its cell/paragraph fill.
* ``TOC_EMPTY``: a TOC field without cached entries, a 目录 title with no
  entries under it, or fewer cached entries than level-1 headings.
* ``TOC_PAGE_NUMBER_HIDDEN``: a TOC field carrying the ``\n`` switch.
* ``TOC_LINE_SPACING_INCONSISTENT``: TOC entries of one level with different
  effective line spacing.  ``--toc-line-spacing`` (opt-in) additionally binds
  the expected value (``TOC_LINE_SPACING_MISMATCH``).
* ``DUPLICATE_STYLE_ID``: one styleId defined more than once in styles.xml.
* ``DUPLICATE_HEADING_NUMBER``: “五、五、” style doubled prefixes, manual
  numbers typed on top of automatic heading numbering, or one chapter number
  used by two level-1 headings (dotted numbers at any level).
* ``CAPTION_SEQUENCE``: 图/表 X-Y captions out of order, duplicated or skipped.
* ``STYLE_BORDER_COLOR``: a coloured border defined at style level
  (styles.xml) on a style the document actually uses.
* ``CELL_NUMBER_UNIT_SPLIT``: a number and its unit split inside one table
  cell by a paragraph break or line break.  This is a structural proxy;
  render-time wrapping needs a renderer.  ``--estimate-cell-wrap`` (opt-in)
  adds a width estimate (``CELL_NUMBER_UNIT_MAY_WRAP``).
* ``DUPLICATED_TITLE_WORD``: “项目项目建议书”“报告报告” in text, headers,
  document title or file name.

The script only reads the file. It reports locations for the author to fix;
it does not rewrite the document.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

VERSION = "DOCX_TEXT_LAYOUT_20261103_V2"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

MARKDOWN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("atx_heading", re.compile(r"#{2,6}\s*\S|(?:^|[。；：！？）)\s])#\s+\S")),
    ("bold_or_italic", re.compile(r"\*\*[^*\n]+\*\*|__[^_\n]+__")),
    ("inline_code", re.compile(r"`[^`\n]+`")),
    ("table_separator", re.compile(r"\|\s*:?-{3,}")),
    ("link", re.compile(r"\[[^\]\n]+\]\([^)\n]+\)")),
    ("html_break", re.compile(r"<br\s*/?>", re.IGNORECASE)),
]
LIST_MARKER = re.compile(r"^\s*(?:[-*+]|>)\s+\S")
PROMOTION = re.compile(r"kkhh097|北冥老师|北冥阿姨|北冥学堂|北冥商业写作|AI商业文案写作私教营")

SYMBOL = r"[A-Za-zΑ-Ωα-ωψφηθλμνρστΔΣ][A-Za-z0-9_′'ₐ-ₜ₀-₉]*"
FORMULA_AFTER_TEXT = re.compile(
    r"[一-鿿]{2,}[^。；]{0,30}[:：]\s*" + SYMBOL + r"\s*[=＝]\s*\S"
)
FORMULA_SYMBOLS_LEAD = re.compile(r"^\s*式中\s*[:：]\s*(.*)$")
BASIS_HEADING = re.compile(r"编制依据|编制的依据|主要依据|依据文件|标准规范|技术标准与规范|法律法规")
# 2026-11-03（10-20）：“法律法规/标准规范”只在第一章（概述/总论）里视为依据清单标题；
# 其他章节（如 9.1 节能政策分析）的法律综合引用不按依据串列处理。
BASIS_HEADING_STRONG = re.compile(r"编制依据|编制的依据|主要依据|依据文件")
BASIS_HEADING_CHAPTER_ONE_ONLY = re.compile(r"标准规范|技术标准与规范|法律法规")
CHAPTER_ONE_HEADING = re.compile(r"^\s*(?:第一章|第1章|一[、.．\s]|1(?:[.．、\s]|$)(?!\d)|1\.\d)|概述|总论|总则|总说明")
BASIS_NUMBER_TAIL = re.compile(
    r"^[，,]\s*[^，,；;。]{0,60}(?:令|号|公告|决定|通过|发布|施行|修订|修正|印发)"
)
BASIS_EVALUATIVE_TAIL = re.compile(r"本项目|适用于|首要依据|重要依据|指导意义|提出了|明确了|为本")
HEADING_NUMBER = re.compile(
    r"^(?:第[一二三四五六七八九十百]+章|[一二三四五六七八九十]+、|\d+(?:\.\d+){0,3})\s*\S"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def paragraph_text(node: ET.Element) -> str:
    parts: list[str] = []
    for child in node.iter():
        if child.tag == W + "t" and child.text:
            parts.append(child.text)
        elif child.tag == W + "tab":
            parts.append("\t")
    return "".join(parts)


def style_levels(archive: zipfile.ZipFile) -> tuple[dict[str, int], set[str]]:
    levels: dict[str, int] = {}
    toc: set[str] = set()
    if "word/styles.xml" not in archive.namelist():
        return levels, toc
    root = ET.fromstring(archive.read("word/styles.xml"))
    for style in root.findall(W + "style"):
        if style.attrib.get(W + "type") != "paragraph":
            continue
        style_id = style.attrib.get(W + "styleId", "")
        name_node = style.find(W + "name")
        name = "" if name_node is None else name_node.attrib.get(W + "val", "")
        if "toc" in name.lower() or "目录" in name:
            toc.add(style_id)
            continue
        outline = style.find(f"{W}pPr/{W}outlineLvl")
        value = None if outline is None else outline.attrib.get(W + "val")
        match = re.search(r"(?:heading|标题)\s*([1-9])", name, re.IGNORECASE)
        if value is not None and value.isdigit() and int(value) <= 8:
            levels[style_id] = int(value) + 1
        elif match:
            levels[style_id] = int(match.group(1))
    return levels, toc


def body_records(archive: zipfile.ZipFile) -> list[dict[str, Any]]:
    levels, toc_styles = style_levels(archive)
    root = ET.fromstring(archive.read("word/document.xml"))
    body = root.find(W + "body")
    if body is None:
        raise ValueError("word/document.xml has no body")
    parents = {child: parent for parent in body.iter() for child in parent}
    records: list[dict[str, Any]] = []
    stack: list[tuple[int, str]] = []
    counter = 0
    for node in body.iter(W + "p"):
        text = paragraph_text(node).strip()
        if not text:
            continue
        ppr = node.find(W + "pPr")
        style_node = None if ppr is None else ppr.find(W + "pStyle")
        style = "" if style_node is None else style_node.attrib.get(W + "val", "")
        in_table = False
        ancestor = parents.get(node)
        while ancestor is not None:
            if ancestor.tag == W + "tc":
                in_table = True
                break
            ancestor = parents.get(ancestor)
        is_toc = style in toc_styles or style.lower().startswith("toc")
        direct = None if ppr is None else ppr.find(W + "outlineLvl")
        level = None
        if not is_toc and not in_table:
            if direct is not None and (direct.attrib.get(W + "val") or "").isdigit():
                level = int(direct.attrib[W + "val"]) + 1
            elif style in levels:
                level = levels[style]
        counter += 1
        if level is not None:
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, text))
        records.append({
            "id": f"P{counter:04d}",
            "text": text,
            "style": style,
            "is_heading": level is not None,
            "is_toc": is_toc,
            "in_table": in_table,
            "heading_path": [title for _, title in stack],
            "level": level,
        })
    return records


def part_records(archive: zipfile.ZipFile) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for name in sorted(n for n in archive.namelist() if re.fullmatch(r"word/(?:header|footer)\d+\.xml", n)):
        root = ET.fromstring(archive.read(name))
        for index, node in enumerate(root.iter(W + "p")):
            text = paragraph_text(node).strip()
            if text:
                records.append({"id": f"{name}#{index}", "text": text, "part": name})
    return records


def excerpt(text: str, start: int, end: int, width: int = 30) -> str:
    left = max(0, start - width)
    right = min(len(text), end + width)
    return ("…" if left else "") + text[left:right] + ("…" if right < len(text) else "")


def under_basis(record: dict[str, Any]) -> bool:
    path = record["heading_path"]
    if any(BASIS_HEADING_STRONG.search(title) for title in path):
        return True
    if path and CHAPTER_ONE_HEADING.search(path[0]):
        return any(BASIS_HEADING_CHAPTER_ONE_ONLY.search(title) for title in path)
    return False


def basis_item_commentary(text: str) -> bool:
    """True when a single-document basis line carries argument after its citation."""
    closing = text.rfind("》")
    if closing < 0:
        return False
    tail = text[closing + 1:]
    # Remove the document number / standard code and trailing punctuation.
    tail = re.sub(r"^[（(][^）)]{0,40}[）)]", "", tail)
    tail = re.sub(r"^\s*[A-Z]{1,4}(?:/T)?\s*[\d.]+\s*[—–-]\s*\d{4}", "", tail)
    # 04-17：“，国家金融监督管理总局令2024年第1号；”“，2024年12月25日……会议通过；”是文号/发布信息，不是评论。
    stripped = BASIS_NUMBER_TAIL.sub("", tail, count=1)
    if stripped != tail:
        rest = re.sub(r"[；;。，,、\s]+$", "", stripped)
        return len(re.findall(r"[一-鿿]", rest)) > 12 or bool(rest and BASIS_EVALUATIVE_TAIL.search(rest))
    tail = re.sub(r"[；;。，,、\s]+$", "", tail)
    return len(re.findall(r"[一-鿿]", tail)) > 12


# ---------------------------------------------------------------------------
# General Word checks (2026-11-03, checklist item 24).  Every check reads the
# OOXML directly and reports locations; nothing here renders the document.
# ---------------------------------------------------------------------------

UNIT_TOKEN = (
    r"(?:万元|亿元|千元|元|万|亿|%|％|‰|㎡|m²|m2|平方米|平方公里|亩|公顷|吨|t/a|t|kg|千克|公斤|公里|km|千米|米|m³|m3|立方米|"
    r"kWh|kW|MW|MWh|千瓦时|千瓦|兆瓦|度|个|台|套|座|栋|人|户|家|天|日|年|月|小时|h|元/㎡|元/吨)"
)
NUMBER_END = re.compile(r"\d[\d,，.]*\s*$")
UNIT_START = re.compile(r"^\s*[（(]?\s*" + UNIT_TOKEN + r"(?![A-Za-z])")
SPLIT_PAREN_UNIT_END = re.compile(r"[（(][万亿千百]?$")
SPLIT_PAREN_UNIT_START = re.compile(r"^(?:元|万元|亿元|㎡|吨|%|％)[）)]")
NUMBER_UNIT_TOKEN = re.compile(r"\d[\d,，.]*\s*" + UNIT_TOKEN)
DUPLICATED_TITLE = re.compile(
    r"(?:项目){2}(?:建议书|可行性研究报告|可行性|计划书|实施方案|申请报告|方案)|(?:报告){2}|(?:建议书){2}|(?:计划书){2}|(?:可行性研究){2}"
)
MANUAL_NUMBER = re.compile(
    r"^\s*(第[一二三四五六七八九十百零〇\d]+[章节篇部分]|[一二三四五六七八九十百]+、|[（(][一二三四五六七八九十百\d]+[）)]|\d+(?:\.\d+)*(?:[、．]|\.(?!\d)|\s))"
)
CAPTION = re.compile(r"^(?P<kind>图|表)\s*(?P<chapter>\d+)\s*(?:[-－—–.．]\s*(?P<index>\d+))?(?![\d.．-])")
TOC_TOKEN = re.compile(r"^\s*TOC\b", re.I)
TOC_HIDE_PAGE = re.compile(r"\\n(?=\s|$|\")")
TOC_OUTLINE = re.compile(r"\\o\s*\"?\s*(\d)\s*-\s*(\d)")
TOC_TITLE = re.compile(r"^\s*目\s*录\s*$")
TOC_TAIL_LINE = re.compile(r"(?:\t|\.{2,}|…{2,}|·{2,})\s*\d+\s*$")
NO_FILL = {"", "AUTO", "NIL", "NONE", "CLEAR", "FFFFFF"}


def w(name: str) -> str:
    return W + name


def wval(node: ET.Element | None, name: str = "val") -> str | None:
    return None if node is None else node.attrib.get(W + name)


class StyleBook:
    """Minimal style resolver: basedOn chains for rPr colour, pPr spacing/numPr/shd."""

    def __init__(self, archive: zipfile.ZipFile) -> None:
        self.styles: dict[str, ET.Element] = {}
        self.duplicates: list[str] = []
        self.default_paragraph = ""
        self.doc_default_rpr = None
        self.doc_default_ppr = None
        if "word/styles.xml" not in archive.namelist():
            return
        root = ET.fromstring(archive.read("word/styles.xml"))
        seen: set[str] = set()
        for style in root.findall(w("style")):
            sid = style.attrib.get(w("styleId"), "")
            if sid in seen and sid not in self.duplicates:
                self.duplicates.append(sid)
            seen.add(sid)
            self.styles.setdefault(sid, style)
            if style.attrib.get(w("type")) == "paragraph" and style.attrib.get(w("default")) in {"1", "true", "on"}:
                self.default_paragraph = sid
        self.doc_default_rpr = root.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr")
        self.doc_default_ppr = root.find(f"{W}docDefaults/{W}pPrDefault/{W}pPr")

    def chain(self, sid: str | None) -> list[ET.Element]:
        out: list[ET.Element] = []
        seen: set[str] = set()
        while sid and sid not in seen and sid in self.styles:
            seen.add(sid)
            style = self.styles[sid]
            out.insert(0, style)
            sid = wval(style.find(w("basedOn")))
        return out

    def name(self, sid: str) -> str:
        style = self.styles.get(sid)
        return "" if style is None else (wval(style.find(w("name"))) or "")

    def pick(self, layers: list[ET.Element | None], path: str) -> ET.Element | None:
        found = None
        for layer in layers:
            if layer is None:
                continue
            node = layer.find(path)
            if node is not None:
                found = node
        return found


def paragraph_style_id(paragraph: ET.Element, book: StyleBook) -> str:
    node = paragraph.find(f"{W}pPr/{W}pStyle")
    return wval(node) or book.default_paragraph


def run_color(run: ET.Element, paragraph: ET.Element, book: StyleBook) -> str | None:
    p_layers = [st.find(w("rPr")) for st in book.chain(paragraph_style_id(paragraph, book))]
    r_style = wval(run.find(f"{W}rPr/{W}rStyle"))
    r_layers = [st.find(w("rPr")) for st in book.chain(r_style)]
    node = book.pick([book.doc_default_rpr, *p_layers, *r_layers, run.find(w("rPr"))], w("color"))
    value = wval(node)
    return value.upper() if value else None


def run_hidden(run: ET.Element) -> bool:
    node = run.find(f"{W}rPr/{W}vanish")
    return node is not None and wval(node) not in {"0", "false", "off"}


def effective_spacing(paragraph: ET.Element, book: StyleBook) -> dict[str, str]:
    spacing: dict[str, str] = {}
    layers = [book.doc_default_ppr, *[st.find(w("pPr")) for st in book.chain(paragraph_style_id(paragraph, book))], paragraph.find(w("pPr"))]
    for layer in layers:
        if layer is None:
            continue
        node = layer.find(w("spacing"))
        if node is None:
            continue
        for key in ("line", "lineRule"):
            value = node.attrib.get(W + key)
            if value is not None:
                spacing[key] = value
    return {"line": spacing.get("line", "240"), "lineRule": spacing.get("lineRule", "auto")}


def numbering_levels(archive: zipfile.ZipFile) -> dict[tuple[str, str], str]:
    """(numId, ilvl) -> lvlText for non-bullet levels."""
    if "word/numbering.xml" not in archive.namelist():
        return {}
    root = ET.fromstring(archive.read("word/numbering.xml"))
    abstract: dict[str, dict[str, str]] = {}
    for node in root.findall(w("abstractNum")):
        levels: dict[str, str] = {}
        for lvl in node.findall(w("lvl")):
            fmt = wval(lvl.find(w("numFmt"))) or "decimal"
            text = wval(lvl.find(w("lvlText"))) or ""
            if fmt not in {"bullet", "none"} and text.strip():
                levels[lvl.attrib.get(w("ilvl"), "0")] = text
        abstract[node.attrib.get(w("abstractNumId"), "")] = levels
    out: dict[tuple[str, str], str] = {}
    for num in root.findall(w("num")):
        num_id = num.attrib.get(w("numId"), "")
        for ilvl, text in abstract.get(wval(num.find(w("abstractNumId"))) or "", {}).items():
            out[(num_id, ilvl)] = text
    return out


def effective_numbering(paragraph: ET.Element, book: StyleBook) -> tuple[str, str] | None:
    num_id = ilvl = None
    layers = [*[st.find(w("pPr")) for st in book.chain(paragraph_style_id(paragraph, book))], paragraph.find(w("pPr"))]
    for layer in layers:
        if layer is None:
            continue
        num_pr = layer.find(w("numPr"))
        if num_pr is None:
            continue
        if num_pr.find(w("numId")) is not None:
            num_id = wval(num_pr.find(w("numId")))
        if num_pr.find(w("ilvl")) is not None:
            ilvl = wval(num_pr.find(w("ilvl")))
    if not num_id or num_id == "0":
        return None
    return num_id, ilvl or "0"


def used_style_ids(archive: zipfile.ZipFile, book: StyleBook) -> set[str]:
    used: set[str] = {book.default_paragraph} if book.default_paragraph else set()
    for name in archive.namelist():
        if not re.fullmatch(r"word/(?:document|header\d*|footer\d*|footnotes|endnotes)\.xml", name):
            continue
        root = ET.fromstring(archive.read(name))
        for tag in ("pStyle", "rStyle", "tblStyle"):
            for node in root.iter(w(tag)):
                if wval(node):
                    used.add(wval(node) or "")
    closure: set[str] = set()
    for sid in used:
        for style in book.chain(sid):
            closure.add(style.attrib.get(w("styleId"), ""))
    return closure


def toc_fields(body: ET.Element) -> list[dict[str, Any]]:
    """Every TOC field with its instruction, cached entry paragraphs and text."""
    fields: list[dict[str, Any]] = []
    stack: list[dict[str, Any]] = []
    paragraphs = list(body.iter(w("p")))
    for paragraph in paragraphs:
        for node in paragraph.iter():
            if node.tag == w("fldSimple"):
                instr = node.attrib.get(w("instr"), "")
                if TOC_TOKEN.match(instr):
                    text = "".join(t.text or "" for t in node.iter(w("t")))
                    fields.append({"instr": instr, "entries": [text] if text.strip() else [], "paragraphs": {id(paragraph)}})
            elif node.tag == w("fldChar"):
                kind = node.attrib.get(w("fldCharType"))
                if kind == "begin":
                    stack.append({"instr": "", "separated": False, "entries": [], "paragraphs": set(), "current": None})
                elif kind == "separate" and stack:
                    stack[-1]["separated"] = True
                elif kind == "end" and stack:
                    field = stack.pop()
                    if TOC_TOKEN.match(field["instr"]):
                        fields.append(field)
            elif node.tag == w("instrText") and stack and not stack[-1]["separated"]:
                stack[-1]["instr"] += node.text or ""
            elif node.tag == w("t") and node.text:
                for field in stack:
                    if field["separated"] and TOC_TOKEN.match(field["instr"]):
                        if field["current"] is not paragraph:
                            field["current"] = paragraph
                            field["entries"].append("")
                        field["entries"][-1] += node.text
        for field in stack:
            field["paragraphs"].add(id(paragraph))
    for field in fields:
        field["entries"] = [entry for entry in field.get("entries", []) if entry.strip()]
    return fields


def parse_expected_spacing(value: str) -> dict[str, str]:
    """``1.5`` -> auto multiple; ``18pt`` -> exact 18 pt; ``atLeast:18pt``."""
    raw = value.strip().lower()
    rule = "exact"
    if raw.startswith(("atleast:", "at_least:")):
        rule, raw = "atLeast", raw.split(":", 1)[1]
    elif raw.startswith("exact:"):
        raw = raw.split(":", 1)[1]
    if raw.endswith("pt"):
        return {"line": str(round(float(raw[:-2]) * 20)), "lineRule": rule}
    return {"line": str(round(float(raw) * 240)), "lineRule": "auto"}


def text_width_twips(text: str, size_half_points: int) -> int:
    em = size_half_points * 10  # one em in twips (half-point * 10)
    width = 0.0
    for character in text:
        width += em * (0.5 if ord(character) < 0x2E80 else 1.0)
    return round(width)


def general_findings(
    archive: zipfile.ZipFile,
    records: list[dict[str, Any]],
    parts: list[dict[str, Any]],
    docx: Path,
    *,
    toc_line_spacing: str | None = None,
    estimate_cell_wrap: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    metrics: dict[str, Any] = {}
    book = StyleBook(archive)
    root = ET.fromstring(archive.read("word/document.xml"))
    body = root.find(w("body"))
    if body is None:
        return findings, metrics
    parents = {child: parent for parent in body.iter() for child in parent}
    numbering = numbering_levels(archive)

    def ancestor(node: ET.Element, tag: str) -> ET.Element | None:
        node = parents.get(node)
        while node is not None and node.tag != w(tag):
            node = parents.get(node)
        return node

    # DUPLICATE_STYLE_ID
    for sid in book.duplicates:
        findings.append({"rule_id": "DUPLICATE_STYLE_ID", "style_id": sid,
                         "fix": "styles.xml 中同一 styleId 只能定义一次；改默认标题样式时覆盖原定义，不另建同名样式。"})

    # STYLE_BORDER_COLOR: coloured borders defined on styles the document uses.
    used = used_style_ids(archive, book)
    for sid in sorted(used):
        style = book.styles.get(sid)
        if style is None:
            continue
        for container_tag in ("pBdr", "tblBorders", "tcBorders"):
            for container in style.iter(w(container_tag)):
                for edge in container:
                    if (edge.attrib.get(W + "val") or "").lower() in {"nil", "none"}:
                        continue
                    color = (edge.attrib.get(W + "color") or "").upper()
                    if color not in {"", "AUTO", "000000"}:
                        findings.append({"rule_id": "STYLE_BORDER_COLOR", "style_id": sid, "style_name": book.name(sid),
                                         "border": f"{container_tag}/{edge.tag.rsplit('}', 1)[-1]}", "color": color,
                                         "fix": "样式层（styles.xml）的边框和分隔线也只能是黑色；只清段落边框清不掉样式边框。"})

    # TEXT_INVISIBLE
    for paragraph in body.iter(w("p")):
        cell = ancestor(paragraph, "tc")
        table = ancestor(paragraph, "tbl")
        if table is not None:
            table_style = wval(table.find(f"{W}tblPr/{W}tblStyle"))
            if any(st.find(w("tblStylePr")) is not None for st in book.chain(table_style)):
                continue  # conditional table-style fills are not resolved here
        background = ""
        if cell is not None:
            background = (wval(cell.find(f"{W}tcPr/{W}shd"), "fill") or "").upper()
        paragraph_fill = (wval(paragraph.find(f"{W}pPr/{W}shd"), "fill") or "").upper()
        if paragraph_fill not in NO_FILL:
            background = paragraph_fill
        for run in paragraph.iter(w("r")):
            text = "".join(t.text or "" for t in run.findall(w("t")))
            if not text.strip() or run_hidden(run):
                continue
            color = run_color(run, paragraph, book)
            if not color or color == "AUTO":
                continue
            run_fill = (wval(run.find(f"{W}rPr/{W}shd"), "fill") or "").upper()
            highlight = (wval(run.find(f"{W}rPr/{W}highlight")) or "").lower()
            local = run_fill if run_fill not in NO_FILL else ("" if highlight in {"", "none"} else "HIGHLIGHT")
            effective = local or background
            invisible = (color == "FFFFFF" and effective in NO_FILL) or (effective not in NO_FILL and effective == color)
            if invisible:
                findings.append({"rule_id": "TEXT_INVISIBLE", "color": color, "background": effective or "none",
                                 "in_table": cell is not None, "excerpt": text[:40],
                                 "fix": "文字颜色与底色相同（含无底色的白字），读者看不见；改为黑字或补齐对应底色。"})

    # TOC checks
    fields = toc_fields(body)
    heading1_count = sum(1 for record in records if record.get("level") == 1)
    for index, field in enumerate(fields, 1):
        instr = re.sub(r"\s+", " ", field["instr"]).strip()
        if TOC_HIDE_PAGE.search(field["instr"]):
            findings.append({"rule_id": "TOC_PAGE_NUMBER_HIDDEN", "toc": index, "instruction": instr,
                             "fix": "目录域带 \\n 开关会隐藏页码；删除 \\n 后在 WPS/Word 中更新整个目录。"})
        if not field["entries"]:
            findings.append({"rule_id": "TOC_EMPTY", "toc": index, "instruction": instr, "kind": "field_without_cached_entries",
                             "fix": "目录域没有缓存条目，打开后只剩“目录”二字；更新目录或按最终页码生成静态目录。"})
            continue
        outline = TOC_OUTLINE.search(field["instr"])
        if outline and outline.group(1) == "1" and heading1_count and len(field["entries"]) < heading1_count:
            findings.append({"rule_id": "TOC_EMPTY", "toc": index, "kind": "fewer_entries_than_level1_headings",
                             "entries": len(field["entries"]), "level1_headings": heading1_count,
                             "fix": "目录条目少于一级标题数，目录未更新或漏收章节；在最终分页后全量更新目录。"})
    if not fields:
        texts = [(record["text"], record) for record in records if not record["in_table"]]
        for position, (text, record) in enumerate(texts):
            if not TOC_TITLE.match(text):
                continue
            following = texts[position + 1: position + 4]
            if not any(item["is_toc"] or TOC_TAIL_LINE.search(value) for value, item in following):
                findings.append({"rule_id": "TOC_EMPTY", "paragraph": record["id"], "kind": "title_without_entries",
                                 "fix": "有“目录”标题但下面没有目录条目；插入目录域或按最终页码生成静态目录。"})

    # TOC line spacing
    toc_spacing: dict[str, set[tuple[str, str]]] = {}
    for paragraph in body.iter(w("p")):
        sid = paragraph_style_id(paragraph, book)
        name = book.name(sid).lower().replace(" ", "")
        match = re.match(r"toc(\d)", name) or re.match(r"toc(\d)", sid.lower())
        if not match or not "".join(t.text or "" for t in paragraph.iter(w("t"))).strip():
            continue
        spacing = effective_spacing(paragraph, book)
        toc_spacing.setdefault(match.group(1), set()).add((spacing["line"], spacing["lineRule"]))
    metrics["toc_line_spacing"] = {level: [{"line": a, "lineRule": b} for a, b in sorted(values)] for level, values in sorted(toc_spacing.items())}
    for level, values in sorted(toc_spacing.items()):
        if len(values) > 1:
            findings.append({"rule_id": "TOC_LINE_SPACING_INCONSISTENT", "toc_level": level,
                             "observed": [{"line": a, "lineRule": b} for a, b in sorted(values)],
                             "fix": "同级目录条目行距不一致；统一 TOC 样式行距，不在个别条目上直接改行距。"})
    if toc_line_spacing:
        expected = parse_expected_spacing(toc_line_spacing)
        metrics["toc_line_spacing_expected"] = expected
        for level, values in sorted(toc_spacing.items()):
            for line, rule in sorted(values):
                if (line, rule) != (expected["line"], expected["lineRule"]):
                    findings.append({"rule_id": "TOC_LINE_SPACING_MISMATCH", "toc_level": level,
                                     "actual": {"line": line, "lineRule": rule}, "expected": expected,
                                     "fix": "目录行距与登记值不一致；不得为凑页数或压页数改目录行距。"})

    # DUPLICATE_HEADING_NUMBER
    body_paragraphs = list(body.iter(w("p")))
    text_to_paragraph: dict[int, ET.Element] = {}
    record_index = 0
    for paragraph in body_paragraphs:
        if paragraph_text(paragraph).strip():
            if record_index < len(records):
                text_to_paragraph[record_index] = paragraph
            record_index += 1
    seen_numbers: dict[tuple[str, str], str] = {}
    for index, record in enumerate(records):
        if record["is_toc"] or record["in_table"]:
            continue
        text = record["text"]
        doubled = MANUAL_NUMBER.match(text)
        second = MANUAL_NUMBER.match(text[doubled.end():]) if doubled else None
        if doubled and second and second.group(1).strip() == doubled.group(1).strip():
            findings.append({"rule_id": "DUPLICATE_HEADING_NUMBER", "kind": "doubled_prefix", "paragraph": record["id"],
                             "excerpt": text[:30], "fix": "编号重复（如“五、五、”）；删除手工编号或关闭自动编号，只保留一套。"})
            continue
        if not record["is_heading"]:
            continue
        paragraph = text_to_paragraph.get(index)
        if paragraph is not None and doubled:
            num = effective_numbering(paragraph, book)
            if num is not None and numbering.get(num):
                findings.append({"rule_id": "DUPLICATE_HEADING_NUMBER", "kind": "manual_number_on_auto_numbering",
                                 "paragraph": record["id"], "excerpt": text[:30], "auto_number_format": numbering[num],
                                 "fix": "标题已有自动编号，又手工输入了编号，显示会叠成两层；二者只留其一。"})
        if doubled:
            number = doubled.group(1).strip().rstrip("、．.")
            level = record.get("level")
            dotted = bool(re.fullmatch(r"\d+(?:\.\d+)+", number))
            if level == 1 or dotted:
                key = ("dotted" if dotted else str(level), number)
                if key in seen_numbers:
                    findings.append({"rule_id": "DUPLICATE_HEADING_NUMBER", "kind": "repeated_number", "paragraph": record["id"],
                                     "number": number, "first": seen_numbers[key], "excerpt": text[:30],
                                     "fix": "同一章（节）编号出现两次；按物理顺序重排编号。"})
                else:
                    seen_numbers[key] = record["id"]

    # CAPTION_SEQUENCE
    sequences: dict[tuple[str, str], list[tuple[int, str]]] = {}
    for record in records:
        if record["is_toc"] or record["in_table"] or record["is_heading"]:
            continue
        text = record["text"].strip()
        match = CAPTION.match(text)
        if not match or len(text) > 60 or re.search(r"[，。；]", text) or TOC_TAIL_LINE.search(text):
            continue
        kind = match.group("kind")
        if match.group("index") is not None:
            key, number = (kind, match.group("chapter")), int(match.group("index"))
        else:
            key, number = (kind, "*"), int(match.group("chapter"))
        sequences.setdefault(key, []).append((number, record["id"]))
    for (kind, chapter), items in sorted(sequences.items()):
        expected = 1
        for number, paragraph_id in items:
            if number != expected:
                label = f"{kind}{chapter}-{number}" if chapter != "*" else f"{kind}{number}"
                findings.append({"rule_id": "CAPTION_SEQUENCE", "kind": kind, "chapter": None if chapter == "*" else chapter,
                                 "paragraph": paragraph_id, "caption": label, "expected_index": expected, "actual_index": number,
                                 "fix": "图（表）号须按物理顺序从 1 连续编号，不重复、不跳号；新插入图表后重排同章编号和正文引用。"})
            expected = number + 1

    # CELL_NUMBER_UNIT_SPLIT
    for cell in body.iter(w("tc")):
        segments: list[str] = []
        for paragraph in cell.findall(w("p")):
            current = ""
            for node in paragraph.iter():
                if node.tag == w("t") and node.text:
                    current += node.text
                elif node.tag in (w("br"), w("cr")):
                    segments.append(current)
                    current = ""
            segments.append(current)
        segments = [segment for segment in segments if segment.strip()]
        for left, right in zip(segments, segments[1:]):
            if (NUMBER_END.search(left) and UNIT_START.match(right)) or (SPLIT_PAREN_UNIT_END.search(left.strip()) and SPLIT_PAREN_UNIT_START.match(right.strip())):
                findings.append({"rule_id": "CELL_NUMBER_UNIT_SPLIT", "excerpt": f"{left.strip()[-12:]}⏎{right.strip()[:12]}",
                                 "fix": "单元格内数字与单位（或“（万/元）”）被分段或换行拆开；放在同一行，必要时加宽列或改写表头。"})
        if estimate_cell_wrap:
            width = cell.find(f"{W}tcPr/{W}tcW")
            if width is None or (width.attrib.get(W + "type") or "dxa") != "dxa":
                continue
            available = int(width.attrib.get(W + "w") or 0) - 216
            for paragraph in cell.findall(w("p")):
                text = "".join(t.text or "" for t in paragraph.iter(w("t")))
                if not NUMBER_UNIT_TOKEN.search(text):
                    continue
                sizes = [int(wval(run.find(f"{W}rPr/{W}sz")) or 0) for run in paragraph.iter(w("r"))]
                size = max(sizes) if sizes and max(sizes) else 21
                needed = text_width_twips(text, size)
                if available > 0 and needed > available:
                    findings.append({"rule_id": "CELL_NUMBER_UNIT_MAY_WRAP", "excerpt": text[:30], "estimated_twips": needed,
                                     "available_twips": available,
                                     "fix": "估算单元格内容宽于列宽，数字和单位可能被折到两行；以渲染页图确认后调整列宽或精度。"})

    # DUPLICATED_TITLE_WORD
    sources: list[tuple[str, str]] = [(record["id"], record["text"]) for record in records + parts]
    if "docProps/core.xml" in archive.namelist():
        core = ET.fromstring(archive.read("docProps/core.xml"))
        for node in core.iter():
            if node.tag.endswith("}title") and node.text:
                sources.append(("docProps/core.xml#title", node.text))
    sources.append(("file_name", docx.name))
    for where, text in sources:
        for match in DUPLICATED_TITLE.finditer(text):
            findings.append({"rule_id": "DUPLICATED_TITLE_WORD", "paragraph": where, "match": match.group(),
                             "excerpt": excerpt(text, match.start(), match.end()),
                             "fix": "文种名叠词（如“项目项目建议书”）；项目名以“项目”结尾时只接“建议书”。"})
    return findings, metrics


def validate(docx: Path, *, toc_line_spacing: str | None = None, estimate_cell_wrap: bool = False) -> dict[str, Any]:
    data = docx.read_bytes()
    findings: list[dict[str, Any]] = []
    with zipfile.ZipFile(docx) as archive:
        records = body_records(archive)
        parts = part_records(archive)
        general, general_metrics = general_findings(
            archive, records, parts, docx, toc_line_spacing=toc_line_spacing, estimate_cell_wrap=estimate_cell_wrap,
        )

    for record in records + parts:
        text = record["text"]
        for kind, pattern in MARKDOWN_PATTERNS:
            for match in pattern.finditer(text):
                findings.append({
                    "rule_id": "MARKDOWN_RESIDUE", "kind": kind, "paragraph": record["id"],
                    "match": match.group(), "excerpt": excerpt(text, match.start(), match.end()),
                    "fix": "删除 Markdown 符号；标题必须是独立段落并使用对应级别的标题样式。",
                })
        for match in PROMOTION.finditer(text):
            findings.append({
                "rule_id": "PROMOTION_LEAK", "paragraph": record["id"],
                "match": match.group(), "excerpt": excerpt(text, match.start(), match.end()),
                "fix": "北冥老师的介绍和联系方式只能出现在和使用者的对话里，从客户文件中删除。",
            })
        if "part" not in record and not record.get("is_toc") and LIST_MARKER.match(text):
            findings.append({
                "rule_id": "MARKDOWN_RESIDUE", "kind": "list_marker", "paragraph": record["id"],
                "match": text[:4], "excerpt": excerpt(text, 0, 4),
                "fix": "删除列表符号，改为编号段落或连续正文。",
            })

    for record in records:
        if record["is_heading"] or record["is_toc"] or record["in_table"]:
            continue
        text = record["text"]
        if not text.startswith(("注", "表", "图")):
            match = FORMULA_AFTER_TEXT.search(text)
            if match:
                findings.append({
                    "rule_id": "FORMULA_INLINE_WITH_TEXT", "paragraph": record["id"],
                    "excerpt": excerpt(text, match.start(), match.end()),
                    "fix": "引导句单独成段并以冒号结尾，公式另起一行居中、不缩进。",
                })
        lead = FORMULA_SYMBOLS_LEAD.match(text)
        if lead and lead.group(1).strip():
            findings.append({
                "rule_id": "FORMULA_SYMBOLS_INLINE", "paragraph": record["id"],
                "excerpt": excerpt(text, 0, min(len(text), 40)),
                "fix": "“式中：”单独一行，每个符号的含义和单位各占一行，前几行以分号结尾，最后一行以句号结尾；计算步骤另起正文段。",
            })
        if under_basis(record):
            titles = text.count("《")
            if titles >= 2:
                findings.append({
                    "rule_id": "BASIS_ITEMS_INLINE", "paragraph": record["id"], "document_count": titles,
                    "excerpt": excerpt(text, 0, min(len(text), 50)),
                    "fix": "编制依据每条文件单独一行，格式为“（序号）《文件名称》（文号）；”，不在同一段串列。",
                })
            elif titles == 1 and basis_item_commentary(text):
                findings.append({
                    "rule_id": "BASIS_ITEM_COMMENTARY", "paragraph": record["id"],
                    "excerpt": excerpt(text, 0, min(len(text), 60)),
                    "fix": "编制依据条目只写文件名称、文号或标准编号；政策评价、适用论证移到对应章节。",
                })

    findings.extend(general)
    status = "PASS" if not findings else "FAIL"
    return {
        "validator": "validate_docx_text_layout",
        "validator_version": VERSION,
        "docx": str(docx.resolve()),
        "docx_sha256": sha256_bytes(data),
        "status": status,
        "finding_count": len(findings),
        "findings": findings,
        "metrics": general_metrics,
        "options": {"toc_line_spacing": toc_line_spacing, "estimate_cell_wrap": estimate_cell_wrap},
        "release_eligible": False,
        "note": "PASS only clears these text-layout signals; it does not replace format, language or WPS review.",
    }


def self_test() -> int:
    samples = {
        "资金需求集中。### 4.6.3 指标合理性判断": "MARKDOWN_RESIDUE",
        "设计流量按推理公式计算：Q = ψ × q × F": "FORMULA_INLINE_WITH_TEXT",
        "式中：Q 为设计流量，单位为升每秒；ψ 为径流系数。": "FORMULA_SYMBOLS_INLINE",
    }
    failures = []
    for text, expected in samples.items():
        hits = [kind for kind, p in MARKDOWN_PATTERNS if p.search(text)]
        if expected == "MARKDOWN_RESIDUE" and not hits:
            failures.append(text)
        if expected == "FORMULA_INLINE_WITH_TEXT" and not FORMULA_AFTER_TEXT.search(text):
            failures.append(text)
        if expected == "FORMULA_SYMBOLS_INLINE":
            lead = FORMULA_SYMBOLS_LEAD.match(text)
            if not (lead and lead.group(1).strip()):
                failures.append(text)
    if not PROMOTION.search("如需帮助请加北冥老师微信 kkhh097。"):
        failures.append("promotion leak not detected")
    clean = ["1#泵站位于城区东侧。", "式中：", "Q——设计流量，L/s；", "管网密度为每平方公里14.47公里。"]
    for text in clean:
        if any(p.search(text) for _, p in MARKDOWN_PATTERNS) or FORMULA_AFTER_TEXT.search(text):
            failures.append("false positive: " + text)
    if not basis_item_commentary("《室外排水设计标准》GB 50014—2021，规定排水体制选择、设计流量计算，是本项目管道工程设计的首要依据。"):
        failures.append("basis commentary not detected")
    if basis_item_commentary("（1）《政府投资条例》（中华人民共和国国务院令第712号）；"):
        failures.append("false positive: clean basis item")
    for clean_item in ("（2）《固定资产贷款管理办法》，国家金融监督管理总局令2024年第1号；",
                       "《中华人民共和国增值税法》，2024年12月25日第十四届全国人民代表大会常务委员会第十三次会议通过；"):
        if basis_item_commentary(clean_item):
            failures.append("false positive: comma-separated document number " + clean_item)
    print(json.dumps({"status": "PASS" if not failures else "FAIL", "failures": failures}, ensure_ascii=False))
    return 0 if not failures else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("docx", type=Path, nargs="?")
    parser.add_argument("--out-json", type=Path)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--toc-line-spacing", help="Opt-in: expected TOC line spacing, e.g. 1.5 (multiple), 18pt (exact) or atLeast:18pt")
    parser.add_argument("--estimate-cell-wrap", action="store_true", help="Opt-in: estimate whether number+unit cells are wider than their column")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.docx is None or not args.docx.is_file():
        parser.error("a DOCX path is required")
    try:
        report = validate(args.docx, toc_line_spacing=args.toc_line_spacing, estimate_cell_wrap=args.estimate_cell_wrap)
    except (OSError, ValueError, KeyError, ET.ParseError, zipfile.BadZipFile) as exc:
        report = {"validator": "validate_docx_text_layout", "status": "ERROR", "error": str(exc), "release_eligible": False}
    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_json:
        args.out_json.write_text(output + "\n", "utf-8")
    print(output)
    return 0 if report["status"] == "PASS" else (2 if report["status"] == "ERROR" else 1)


if __name__ == "__main__":
    sys.exit(main())
