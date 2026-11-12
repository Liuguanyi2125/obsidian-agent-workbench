#!/usr/bin/env python3
"""Read actual DOCX formatting for BeiMing formal engineering reports.

This is a structural gate, never a WPS/native-layout or release certificate.
Run formatting checks after the final DOCX is saved. Inheritance follows
rPr/pPr layers with direct formatting last; all four font mappings are checked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS = {"w": W, "r": R, "a": A}
PROFILE_PATH = Path(__file__).resolve().parent.parent / "references/formal-engineering-format-20260923.json"
VERSION = "1.3.0-colorless"

# 2026-11-03 底稿修订标记稿（清单第6项 / 22-4）：客户要求“修改处标红/标黄”时，登记一种标记色，
# 只放行这一种 TEXT_COLOR 或 TEXT_HIGHLIGHT，其余规则照常；按章统计标记字符占比，超过 40% 给 WARN。
MARKED_REVISION_WARN_RATIO = 0.40
NAMED_MARK_COLORS = {"red": "FF0000"}


def parse_marked_revision(value: str | None) -> dict[str, str] | None:
    """Normalize ``red`` / ``yellow-highlight`` / ``highlight:<name>`` / ``RRGGBB`` to one mark."""
    if value is None or not str(value).strip():
        return None
    raw = str(value).strip()
    key = raw.lower()
    if key in NAMED_MARK_COLORS:
        return {"kind": "color", "value": NAMED_MARK_COLORS[key], "registered": raw}
    match = re.fullmatch(r"(?:highlight[:=]([a-z]+)|([a-z]+)-highlight)", key)
    if match:
        return {"kind": "highlight", "value": match.group(1) or match.group(2), "registered": raw}
    if re.fullmatch(r"#?[0-9a-f]{6}", key):
        hex_value = key.lstrip("#").upper()
        if hex_value == "000000":
            raise ValueError("marked revision color cannot be black (000000)")
        return {"kind": "color", "value": hex_value, "registered": raw}
    raise ValueError(f"unsupported --marked-revision-color: {raw!r} (use red, yellow-highlight, highlight:<name> or RRGGBB)")


def q(name: str) -> str:
    return "{" + W + "}" + name


def attrs(node: ET.Element | None) -> dict[str, str]:
    return {k.rsplit("}", 1)[-1]: v for k, v in node.attrib.items()} if node is not None else {}


def truth(value: str | None) -> bool:
    return value not in {"0", "false", "off"}


class Findings:
    def __init__(self) -> None:
        self.items: dict[str, dict[str, Any]] = {}

    def add(self, code: str, where: str, actual: Any, expected: Any) -> None:
        key = json.dumps([code, actual, expected], sort_keys=True, ensure_ascii=False)
        item = self.items.setdefault(key, {"code": code, "actual": actual, "expected": expected, "instances": 0, "examples": []})
        item["instances"] += 1
        if len(item["examples"]) < 5:
            item["examples"].append(where)


def merge_properties(state: dict[str, Any], node: ET.Element | None) -> None:
    """Merge one property layer, preserving higher-layer explicit overrides.

    Font theme values override literal names in the same layer. An explicit
    name in a later layer overrides lower-layer font/theme values for its slot.
    Color is atomic: a later explicit color replaces the lower color element.
    """
    if node is None:
        return
    for child in node:
        name = child.tag.rsplit("}", 1)[-1]
        val = attrs(child)
        if name == "rFonts":
            fonts = state.setdefault("fonts", {})
            for slot in ("ascii", "hAnsi", "eastAsia", "cs"):
                theme_key = slot + "Theme"
                theme = val.get(theme_key, val.get("cstheme") if slot == "cs" else None)
                if theme is not None:
                    fonts[slot] = {"theme": theme, "literal": val.get(slot)}
                elif slot in val:
                    fonts[slot] = {"literal": val[slot]}
        elif name in {"ind", "spacing"}:
            state.setdefault(name, {}).update(val)
        else:
            state[name] = val


class Styles:
    def __init__(self, root: ET.Element, findings: Findings) -> None:
        self.styles = {s.get(q("styleId"), ""): s for s in root.findall("w:style", NS)}
        self.defaults = {s.get(q("type")): s.get(q("styleId")) for s in root.findall("w:style", NS) if truth(s.get(q("default"), "0"))}
        self.r_default = root.find("w:docDefaults/w:rPrDefault/w:rPr", NS)
        self.p_default = root.find("w:docDefaults/w:pPrDefault/w:pPr", NS)
        self.findings = findings

    def chain(self, sid: str | None, where: str, seen: tuple[str, ...] = ()) -> list[ET.Element]:
        if not sid:
            return []
        if sid in seen:
            self.findings.add("STYLE_CYCLE", where, list(seen) + [sid], "acyclic style inheritance")
            return []
        style = self.styles.get(sid)
        if style is None:
            self.findings.add("STYLE_MISSING", where, sid, "defined style")
            return []
        parent = style.find("w:basedOn", NS)
        return self.chain(parent.get(q("val")) if parent is not None else None, where, seen + (sid,)) + [style]


def _luminance(hex_color: str) -> float:
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


NO_FILL_VALUES = {"", "AUTO", "NIL", "CLEAR", "NONE", "FFFFFF"}


def white_header_allowed(paragraph: ET.Element, parents: dict[ET.Element, ET.Element]) -> bool:
    """White text is allowed only in a table header row on a dark fill (user decision 2026-10-16).

    A header row is a row marked as a repeating header or the first row of its table. The cell
    fill must give white text a WCAG contrast of at least 4.5:1.
    """
    row = parent_of(paragraph, parents, "tr")
    cell = parent_of(paragraph, parents, "tc")
    table = parent_of(paragraph, parents, "tbl")
    if row is None or cell is None or table is None:
        return False
    first_row = table.find("w:tr", NS)
    if row.find("w:trPr/w:tblHeader", NS) is None and row is not first_row:
        return False
    shading = cell.find("w:tcPr/w:shd", NS)
    fill = (shading.get(q("fill")) if shading is not None else "") or ""
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", fill):
        return False
    return (1.05) / (_luminance(fill.upper()) + 0.05) >= 4.5


def full_width_title_cell(paragraph: ET.Element, parents: dict[ET.Element, ET.Element]) -> bool:
    """True for a single cell spanning the whole grid in one of a table's first two rows."""
    row = parent_of(paragraph, parents, "tr")
    table = parent_of(paragraph, parents, "tbl")
    if row is None or table is None or row not in table.findall("w:tr", NS)[:2]:
        return False
    cells = row.findall("w:tc", NS)
    span = cells[0].find("w:tcPr/w:gridSpan", NS) if len(cells) == 1 else None
    grid = len(table.findall("w:tblGrid/w:gridCol", NS))
    return span is not None and grid > 1 and span.get(f"{{{W}}}val") == str(grid)


def parent_of(node: ET.Element, parents: dict[ET.Element, ET.Element], tag: str) -> ET.Element | None:
    node = parents.get(node)
    while node is not None:
        if node.tag == q(tag):
            return node
        node = parents.get(node)
    return None


def fields_and_toc(root: ET.Element) -> tuple[list[str], set[ET.Element], bool]:
    fields: list[str] = []
    stack: list[dict[str, Any]] = []
    toc_paras: set[ET.Element] = set()
    balanced = True
    current_p = None
    for node in root.iter():
        if node.tag == q("p"):
            current_p = node
        if node.tag == q("fldSimple"):
            fields.append(node.get(q("instr"), ""))
            if re.match(r"\s*TOC\b", fields[-1], re.I):
                if current_p is not None:
                    toc_paras.add(current_p)
                toc_paras.update(node.iter(q("p")))
        elif node.tag == q("fldChar"):
            kind = node.get(q("fldCharType"))
            if kind == "begin":
                stack.append({"text": "", "paras": set()})
            elif kind == "end":
                if not stack:
                    balanced = False
                else:
                    field = stack.pop()
                    fields.append(field["text"])
                    if re.match(r"\s*TOC\b", field["text"], re.I):
                        toc_paras.update(field["paras"])
        elif node.tag == q("instrText") and stack:
            stack[-1]["text"] += node.text or ""
        for field in stack:
            if current_p is not None:
                field["paras"].add(current_p)
    return fields, toc_paras, balanced and not stack


def validate_docx(path: str | Path, profile_path: str | Path = PROFILE_PATH, task_contract: dict[str, Any] | None = None, marked_revision_color: str | None = None) -> dict[str, Any]:
    path = Path(path)
    profile = json.loads(Path(profile_path).read_text(encoding="utf-8"))
    findings = Findings()
    counters: Counter[str] = Counter()
    typography = profile["typography"]
    font_aliases = {s.casefold() for s in typography["accepted_font_aliases"]}
    task_contract = task_contract or {}
    mark = parse_marked_revision(marked_revision_color if marked_revision_color is not None else task_contract.get("marked_revision_color"))
    chapter_chars: dict[str, Counter[str]] = {}
    chapter_order: list[str] = []
    current_chapter = "front_matter"
    with zipfile.ZipFile(path) as package:
        names = set(package.namelist())
        document = ET.fromstring(package.read("word/document.xml"))
        style_root = ET.fromstring(package.read("word/styles.xml")) if "word/styles.xml" in names else ET.Element(q("styles"))
        styles = Styles(style_root, findings)
        fields, toc_paras, balanced = fields_and_toc(document)
        if not any(re.match(r"\s*TOC\b", f, re.I) for f in fields):
            findings.add("AUTOMATIC_TOC_MISSING", "word/document.xml", fields[:4], "TOC field")
        if not any(re.match(r"\s*PAGEREF\b", f, re.I) for f in fields):
            findings.add("TOC_PAGEREF_MISSING", "word/document.xml", None, "PAGEREF field")
        if not balanced:
            findings.add("FIELD_STRUCTURE_INVALID", "word/document.xml", "unbalanced field boundaries", "balanced begin/end fields")
        body_paras = list(document.iter(q("p")))
        toc_indices = [i for i, p in enumerate(body_paras) if p in toc_paras]
        cover_end = min(toc_indices) if toc_indices else -1
        parts = {"word/document.xml": document}
        rel_targets = {}
        rel_path = "word/_rels/document.xml.rels"
        if rel_path in names:
            import posixpath
            for rel in ET.fromstring(package.read(rel_path)):
                if rel.get("TargetMode") == "External":
                    continue
                target = rel.get("Target", "")
                rel_targets[rel.get("Id")] = posixpath.normpath(posixpath.join("word", target)) if not target.startswith("/") else target.lstrip("/")
        for kind in ("headerReference", "footerReference"):
            for ref in document.iter(q(kind)):
                target = rel_targets.get(ref.get("{" + R + "}id"))
                if target and target in names:
                    parts[target] = ET.fromstring(package.read(target))
                else:
                    findings.add("REFERENCED_PART_MISSING", kind, target, "readable header/footer part")
        for note in ("footnotes", "endnotes"):
            if list(document.iter(q(note[:-1] + "Reference"))):
                target = "word/" + note + ".xml"
                if target in names:
                    parts[target] = ET.fromstring(package.read(target))
        for name in sorted(names):
            if re.match(r"word/comments\d*\.xml$", name):
                comments = ET.fromstring(package.read(name))
                if list(comments.iter(q("comment"))):
                    findings.add("COMMENTS_PRESENT", name, "comment content", "no comments")
        sections = list(document.iter(q("sectPr")))
        if not sections:
            findings.add("PAGE_GEOMETRY_MISSING", "word/document.xml", None, "explicit A4 section geometry")
        for i, section in enumerate(sections, 1):
            size = attrs(section.find("w:pgSz", NS))
            try:
                dimensions = sorted([int(size["w"]), int(size["h"])])
            except (KeyError, ValueError):
                dimensions = [0, 0]
            if any(abs(a - b) > 5 for a, b in zip(dimensions, [11906, 16838])):
                findings.add("PAPER_SIZE", f"section[{i}]", dimensions, "A4 portrait or landscape")
            # 04-22：orient 标志必须和实际宽高一致；Word/WPS 按 w/h 排版，标志单独不能证明是横向页。
            orient = (size.get("orient") or "").lower()
            if orient in {"landscape", "portrait"} and dimensions != [0, 0]:
                physical = "landscape" if int(size["w"]) > int(size["h"]) else "portrait"
                if orient != physical:
                    findings.add("PAGE_ORIENTATION_MISMATCH", f"section[{i}]", {"orient": orient, "w": size.get("w"), "h": size.get("h")}, f"orient={physical} to match w/h")
            margin_contract = task_contract.get("page_geometry", {}).get("margins_mm", {})
            margins = attrs(section.find("w:pgMar", NS))
            for key, value in margin_contract.items():
                expected = round(float(value) * 1440 / 25.4)
                if key not in margins or abs(int(margins[key]) - expected) > 5:
                    findings.add("TASK_MARGIN", f"section[{i}]/{key}", margins.get(key), expected)
        for part_name, root in parts.items():
            parents = {child: parent for parent in root.iter() for child in parent}
            for bad in ("ins", "del", "moveFrom", "moveTo", "rPrChange", "pPrChange", "tblPrChange", "trPrChange", "tcPrChange", "sectPrChange", "cellIns", "cellDel", "cellMerge", "moveFromRangeStart", "moveToRangeStart", "commentRangeStart", "commentRangeEnd", "commentReference"):
                count = len(list(root.iter(q(bad))))
                if count:
                    findings.add("TRACKED_CHANGE_OR_COMMENT", part_name, {bad: count}, "clean copy")
            if list(root.iter("{" + A + "}t")):
                findings.add("DRAWING_TEXT_REQUIRES_REVIEW", part_name, "DrawingML visible text", "native review or ordinary Word text")
            for pi, paragraph in enumerate(root.iter(q("p")), 1):
                table = parent_of(paragraph, parents, "tbl")
                pp = paragraph.find("w:pPr", NS)
                sid_node = paragraph.find("w:pPr/w:pStyle", NS)
                sid = sid_node.get(q("val")) if sid_node is not None else styles.defaults.get("paragraph")
                pchain = styles.chain(sid, f"{part_name}/p[{pi}]")
                pstate: dict[str, Any] = {}
                rbase: dict[str, Any] = {}
                merge_properties(pstate, styles.p_default)
                merge_properties(rbase, styles.r_default)
                if table is not None:
                    tstyle = table.find("w:tblPr/w:tblStyle", NS)
                    tsid = tstyle.get(q("val")) if tstyle is not None else styles.defaults.get("table")
                    for st in styles.chain(tsid, f"{part_name}/table"):
                        merge_properties(pstate, st.find("w:pPr", NS))
                        merge_properties(rbase, st.find("w:rPr", NS))
                        # Conditional table styles can alter the actual appearance.
                        # Require explicit run overrides for affected properties,
                        # rather than guessing cnfStyle/tblLook precedence.
                        if list(st.findall("w:tblStylePr", NS)):
                            affected = {ch.tag.rsplit("}", 1)[-1] for cond in st.findall("w:tblStylePr", NS) for pr in cond if pr.tag in {q("rPr"), q("pPr")} for ch in pr}
                            if affected & {"rFonts", "color", "sz", "b", "ind", "jc", "highlight"}:
                                findings.add("CONDITIONAL_TABLE_STYLE_REQUIRES_RESOLUTION", f"{part_name}/p[{pi}]", sorted(affected), "flatten relevant conditional typography before structural pass")
                for st in pchain:
                    merge_properties(pstate, st.find("w:pPr", NS))
                    merge_properties(rbase, st.find("w:rPr", NS))
                merge_properties(pstate, pp)
                # Paragraph-mark rPr affects an empty mark, not existing text runs.
                text_preview = "".join(paragraph.itertext())[:60]
                where = f"{part_name}/p[{pi}] {text_preview}"
                if table is not None and any((t.text or "").strip() for t in paragraph.findall(".//w:t", NS)):
                    alignment = pstate.get("jc", {}).get("val", "left")
                    if alignment == "center" and full_width_title_cell(paragraph, parents):
                        alignment = "left"  # 南通标准模板：跨满整行的表内标题行居中
                    if alignment != "left":
                        findings.add("TABLE_ALIGNMENT", where, alignment, "left")
                    for key in ("left", "right", "firstLine", "hanging", "leftChars", "rightChars", "firstLineChars", "hangingChars", "start", "end", "startChars", "endChars"):
                        val = pstate.get("ind", {}).get(key, "0")
                        if val != "0":
                            findings.add("TABLE_TEXT_INDENT", where + "/" + key, val, "0")
                outline = pstate.get("outlineLvl", {}).get("val")
                style_names = " ".join(attrs(st.find("w:name", NS)).get("val", "") for st in pchain)
                heading = int(outline) + 1 if outline in {"0", "1", "2"} else None
                if heading is None:
                    found = re.search(r"(?:heading|标题)\s*([123])\b", style_names, re.I)
                    heading = int(found.group(1)) if found else None
                in_cover = part_name == "word/document.xml" and (pi - 1) < cover_end
                if part_name == "word/document.xml" and table is None and heading == 1 and not in_cover and paragraph not in toc_paras:
                    current_chapter = re.sub(r"\s+", " ", "".join(t.text or "" for t in paragraph.iter(q("t")))).strip()[:40] or f"heading_1@p[{pi}]"
                in_toc = paragraph in toc_paras or bool(re.search(r"\btoc\s*\d", style_names, re.I))
                expected_size = None
                if table is not None:
                    role, expected_size = "table", profile["tables"]["size_pt"]
                elif in_cover:
                    role = "cover"
                elif in_toc:
                    role = "toc"
                elif part_name != "word/document.xml":
                    role = "header_footer_or_note"
                elif heading:
                    role, expected_size = f"heading_{heading}", typography[f"heading_{heading}_size_pt"]
                else:
                    role, expected_size = "body", typography["body_size_pt"]
                if role == "body" and "body_line_spacing_multiple" in task_contract:
                    spacing = pstate.get("spacing", {})
                    expected_line = round(float(task_contract["body_line_spacing_multiple"]) * 240)
                    if spacing.get("lineRule", "auto") != "auto" or int(spacing.get("line", "240")) != expected_line:
                        findings.add("TASK_BODY_LINE_SPACING", where, spacing, {"lineRule": "auto", "line": str(expected_line)})
                for ri, run in enumerate(paragraph.findall(".//w:r", NS), 1):
                    # Ignore nested text-box paragraphs here; their own paragraph
                    # traversal gives them the correct paragraph style and role.
                    if parent_of(run, parents, "p") is not paragraph:
                        continue
                    text = "".join(run.itertext()) if run.find("w:sym", NS) is not None else "".join(t.text or "" for t in run.findall("w:t", NS))
                    if not text and run.find("w:sym", NS) is None:
                        continue
                    state: dict[str, Any] = json.loads(json.dumps(rbase))
                    rs = run.find("w:rPr/w:rStyle", NS)
                    for st in styles.chain(rs.get(q("val")) if rs is not None else None, where):
                        merge_properties(state, st.find("w:rPr", NS))
                    merge_properties(state, run.find("w:rPr", NS))
                    if any(key in state and truth(state[key].get("val")) for key in ("vanish", "webHidden")):
                        counters["hidden_runs_skipped"] += 1
                        continue
                    counters["visible_runs"] += 1
                    counters["text_characters"] += len(text)
                    marked_run = False
                    chapter_key = current_chapter if part_name == "word/document.xml" and role not in {"cover", "toc"} else ("front_matter" if part_name == "word/document.xml" else "header_footer_or_note")
                    counters[role + "_runs"] += 1
                    rwhere = where + f"/r[{ri}]"
                    for slot in typography["required_font_slots"]:
                        value = state.get("fonts", {}).get(slot, {})
                        if value.get("theme") is not None:
                            findings.add("THEME_FONT_FALLBACK", rwhere + "/" + slot, value, "explicit FangSong alias")
                        elif str(value.get("literal", "")).casefold() not in font_aliases:
                            findings.add("FONT_MAPPING", rwhere + "/" + slot, value.get("literal"), typography["canonical_font"])
                    color = state.get("color", {})
                    if any(k in color for k in ("themeColor", "themeTint", "themeShade")):
                        findings.add("THEME_COLOR_FALLBACK", rwhere, color, {"val": "000000"})
                    elif color.get("val", "").upper() != "000000":
                        if mark and mark["kind"] == "color" and color.get("val", "").upper() == mark["value"]:
                            marked_run = True  # registered revision mark (marked_revision_copy)
                        else:
                            # Colorless edition (2026-10-17): no white-header exception.
                            findings.add("TEXT_COLOR", rwhere, color.get("val"), "000000")
                    size = state.get("sz", {}).get("val")
                    if expected_size is not None and size != str(int(expected_size * 2)):
                        findings.add("FONT_SIZE", rwhere, {"role": role, "half_points": size}, expected_size)
                    if heading and role.startswith("heading_") and not ("b" in state and truth(state["b"].get("val"))):
                        findings.add("HEADING_BOLD", rwhere, False, True)
                    if state.get("highlight", {}).get("val", "none") != "none":
                        if mark and mark["kind"] == "highlight" and state["highlight"].get("val", "").lower() == mark["value"]:
                            marked_run = True
                        else:
                            findings.add("TEXT_HIGHLIGHT", rwhere, state["highlight"], "none")
                    if mark is not None:
                        if chapter_key not in chapter_chars:
                            chapter_chars[chapter_key] = Counter()
                            chapter_order.append(chapter_key)
                        chapter_chars[chapter_key]["visible"] += len(text)
                        if marked_run:
                            chapter_chars[chapter_key]["marked"] += len(text)
                            counters["marked_revision_characters"] += len(text)
                    if run.find("w:sym", NS) is not None:
                        findings.add("SYMBOL_FONT_REQUIRES_REVIEW", rwhere, attrs(run.find("w:sym", NS)), "explicitly reviewed symbol or ordinary text")
        # Colorless edition (2026-10-17): tables, headers and footers carry no fills or colored rules.
        for part_name, part_root in parts.items():
            for index, shading in enumerate(part_root.iter(q("shd"))):
                fill = (shading.get(q("fill")) or "").upper()
                if fill not in NO_FILL_VALUES:
                    findings.add("FILL_COLOR", f"{part_name}/shd[{index}]", fill, "no fill")
            for border_parent in ("tblBorders", "tcBorders", "pBdr"):
                for container in part_root.iter(q(border_parent)):
                    for edge in container:
                        edge_color = (edge.get(q("color")) or "").upper()
                        if edge_color not in {"", "AUTO", "000000"}:
                            findings.add("BORDER_COLOR", f"{part_name}/{border_parent}/{edge.tag.rsplit('}', 1)[-1]}", edge_color, "000000")
        if not counters["visible_runs"]:
            findings.add("EMPTY_VISIBLE_DOCUMENT", "word/document.xml", 0, "visible text")
    issues = list(findings.items.values())
    warnings: list[dict[str, Any]] = []
    marked_revision: dict[str, Any] | None = None
    if mark is not None:
        chapters = []
        for key in chapter_order:
            visible = chapter_chars[key]["visible"]
            marked = chapter_chars[key]["marked"]
            ratio = round(marked / visible, 4) if visible else 0.0
            warn = ratio > MARKED_REVISION_WARN_RATIO
            chapters.append({"chapter": key, "visible_characters": visible, "marked_characters": marked, "marked_ratio": ratio, "warn": warn})
            if warn:
                warnings.append({"code": "MARKED_REVISION_RATIO_HIGH", "chapter": key, "marked_ratio": ratio, "threshold": MARKED_REVISION_WARN_RATIO,
                                 "action": "该章标记超过 40%，先停下向用户确认是否确属局部修订，不得静默整章替换。"})
        marked_revision = {"registered": mark["registered"], "kind": mark["kind"], "value": mark["value"],
                           "warn_threshold_ratio": MARKED_REVISION_WARN_RATIO, "chapters": chapters,
                           "note": "Only this one mark is exempted from TEXT_COLOR/TEXT_HIGHLIGHT; tracked changes, comments and every other rule still apply."}
    return {
        "validator": "validate_formal_engineering_format", "validator_version": VERSION,
        "profile_id": profile["profile_id"], "docx_path": str(path.resolve()),
        "docx_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "status": "FORMAT_STRUCTURE_FAIL" if issues else "FORMAT_STRUCTURE_PASS",
        "structure_pass": not issues, "release_eligible": False,
        "native_wps_verification": "not performed by this structural validator",
        "metrics": dict(counters), "issue_instances": sum(i["instances"] for i in issues), "issues": issues,
        "warnings": warnings, "marked_revision": marked_revision,
        "word_count_policy": "task-specific; no universal 35000-character threshold",
        "unchecked": ["native WPS rendering and installed font availability", "automatic TOC refresh in WPS", "page-by-page visual layout", "text inside raster images", "financial-table relevance and placement", "task margins and line spacing unless a task contract is supplied"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("docx", type=Path)
    parser.add_argument("--profile", type=Path, default=PROFILE_PATH)
    parser.add_argument("--task-contract", type=Path, help="Optional JSON: page_geometry.margins_mm and body_line_spacing_multiple")
    # 2026-11-03：与同组脚本统一为 --out-json；--output 保留为兼容别名。
    parser.add_argument("--out-json", "--output", dest="out_json", type=Path, help="Write the JSON result here (--output is a deprecated alias)")
    parser.add_argument("--marked-revision-color", help="marked_revision_copy only: the one registered mark (red, yellow-highlight, highlight:<name> or RRGGBB)")
    args = parser.parse_args()
    try:
        contract = json.loads(args.task_contract.read_text(encoding="utf-8")) if args.task_contract else None
        result = validate_docx(args.docx, args.profile, contract, marked_revision_color=args.marked_revision_color)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        result = {"status": "FORMAT_STRUCTURE_FAIL", "structure_pass": False, "release_eligible": False, "error": str(exc)}
    serialized = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(serialized + "\n", encoding="utf-8")
    print(serialized)
    return 0 if result.get("structure_pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
