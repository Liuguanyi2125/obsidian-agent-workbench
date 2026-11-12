#!/usr/bin/env python3
"""Report deterministic DOCX delivery metrics and a bound effective-body count."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
EP = "{http://schemas.openxmlformats.org/officeDocument/2006/extended-properties}"
APPENDIX_HEADING_PATTERN = re.compile(
    r"^(?:(?:第[一二三四五六七八九十百0-9]+章|\d+(?:\.\d+)*[.、]?)\s*)?"
    # ``与`` is the wording used by the current customer-facing report
    # (``附表、附图与主要资料来源``); retain ``和`` for older candidates.
    r"(?:(?:附表、附图(?:与|和)附件|附表、附图(?:与|和)主要资料来源|附录|附件|附表|附图|支撑材料|补充材料|参考资料)"
    r"(?:$|[：:（(、])"
    # 2026-11-03（10-21）：带编号的附件/附录标题，如“附件一 财务测算附表”“附件1：……”。
    # 只放宽附件/附录；“附表1 投资估算表”“附表3-1 ……”这类表题仍不当作附录起点。
    r"|(?:附件|附录)(?:[一二三四五六七八九十]{1,3}|\d{1,3})(?:$|[：:（(、]|\s+\S))"
)


def node_text(node: ET.Element) -> str:
    pieces: list[str] = []
    for child in node.iter():
        if child.tag == W + "t" and child.text:
            pieces.append(child.text)
        elif child.tag == W + "tab":
            pieces.append("\t")
        elif child.tag in {W + "br", W + "cr"}:
            pieces.append("\n")
    return "".join(pieces)


def paragraph_style(paragraph: ET.Element) -> str:
    ppr = paragraph.find(W + "pPr")
    if ppr is None:
        return ""
    style = ppr.find(W + "pStyle")
    if style is None:
        return ""
    return style.attrib.get(W + "val", "")


def is_toc_paragraph(paragraph: ET.Element) -> bool:
    style = paragraph_style(paragraph).lower()
    instr = " ".join(t.text or "" for t in paragraph.iter(W + "instrText")).lower()
    return style.startswith("toc") or " toc " in f" {instr} "


def nonspace(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measure_effective_body(
    docx: Path, body_start_regex: str, body_end_regex: str | None,
) -> dict[str, object]:
    """Count only paragraphs after the frozen start heading and before appendices."""
    start_pattern = re.compile(body_start_regex)
    end_pattern = re.compile(body_end_regex) if body_end_regex else None
    with zipfile.ZipFile(docx) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    paragraphs = list(root.iter(W + "p"))
    parents = {child: parent for parent in root.iter() for child in parent}
    texts = [node_text(paragraph).strip() for paragraph in paragraphs]
    start_matches = [
        index
        for index, (paragraph, text) in enumerate(zip(paragraphs, texts))
        if not is_toc_paragraph(paragraph) and start_pattern.search(text)
    ]
    end_matches = (
        [
            index
            for index, (paragraph, text) in enumerate(zip(paragraphs, texts))
            if not is_toc_paragraph(paragraph)
            and end_pattern
            and end_pattern.search(text)
        ]
        if end_pattern
        else []
    )
    start_index = start_matches[0] if len(start_matches) == 1 else None
    if end_pattern:
        valid_end_matches = [index for index in end_matches if start_index is not None and index > start_index]
        end_index = valid_end_matches[0] if len(valid_end_matches) == 1 else None
        end_mode = "heading_regex"
    else:
        valid_end_matches = []
        end_index = len(paragraphs)
        end_mode = "document_end"

    start_style = paragraph_style(paragraphs[start_index]) if start_index is not None else ""
    end_style = (
        paragraph_style(paragraphs[end_index])
        if end_index is not None and end_index < len(paragraphs)
        else ""
    )
    # Appendix boundaries are semantic document boundaries, not style
    # boundaries.  A clean report may use a dedicated ``Front Body Heading``
    # style for its appendix title while the body starts with ``Heading 1``;
    # requiring the two styles to match made the measurement fail after the
    # summary/front-matter block was removed.  The anchored heading pattern is
    # deliberately strict enough to avoid matching ordinary body prose.
    appendix_heading_matches = [
        index
        for index, text in enumerate(texts)
        if start_index is not None
        and index > start_index
        and APPENDIX_HEADING_PATTERN.search(text)
    ]
    first_appendix_index = appendix_heading_matches[0] if appendix_heading_matches else None
    first_appendix_text = (
        texts[first_appendix_index] if first_appendix_index is not None else ""
    )

    effective_nodes: list[str] = []
    if start_index is not None and end_index is not None:
        paragraph_indexes = {id(paragraph): index for index, paragraph in enumerate(paragraphs)}
        toc_paragraph_ids = {id(p) for p in paragraphs if is_toc_paragraph(p)}
        for text_node in root.iter(W + "t"):
            ancestor = parents.get(text_node)
            while ancestor is not None and ancestor.tag != W + "p":
                ancestor = parents.get(ancestor)
            if ancestor is None:
                continue
            index = paragraph_indexes[id(ancestor)]
            if start_index < index < end_index and id(ancestor) not in toc_paragraph_ids:
                effective_nodes.append(text_node.text or "")
    effective_text = "".join(effective_nodes)
    excluded_components = ["cover", "toc", "header_footer"]
    if end_pattern:
        excluded_components.append("appendices")
    return {
        "body_scope": "main_body_excluding_appendices",
        "body_start_regex": body_start_regex,
        "body_end_regex": body_end_regex,
        "body_end_mode": end_mode,
        "body_start_style": start_style,
        "body_end_style": end_style,
        "first_appendix_heading_text": first_appendix_text,
        "body_end_is_first_appendix_heading": (
            end_mode == "heading_regex"
            and end_index is not None
            and end_index == first_appendix_index
        ),
        "body_start_match_count": len(start_matches),
        "body_end_match_count": len(valid_end_matches) if end_pattern else 0,
        "body_effective_cjk_characters": len(re.findall(r"[\u3400-\u9fff]", effective_text)),
        "body_effective_nonspace_characters": nonspace(effective_text),
        "excluded_components": excluded_components,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx", type=Path)
    parser.add_argument("--render-dir", type=Path)
    parser.add_argument("--body-start-regex")
    parser.add_argument("--body-end-regex")
    parser.add_argument("--json-output", type=Path)
    args = parser.parse_args()

    if not args.docx.is_file():
        raise SystemExit(f"missing DOCX: {args.docx}")

    with zipfile.ZipFile(args.docx) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
        paragraphs = list(root.iter(W + "p"))
        parents = {child: parent for parent in root.iter() for child in parent}
        paragraph_texts = [node_text(p).strip() for p in paragraphs]
        nonempty_paragraphs = [text for text in paragraph_texts if text]
        toc_paragraph_ids = {id(p) for p in paragraphs if is_toc_paragraph(p)}
        body_text_nodes: list[str] = []
        for text_node in root.iter(W + "t"):
            ancestor = parents.get(text_node)
            while ancestor is not None and ancestor.tag != W + "p":
                ancestor = parents.get(ancestor)
            if ancestor is None or id(ancestor) not in toc_paragraph_ids:
                body_text_nodes.append(text_node.text or "")
        body_without_toc = "".join(body_text_nodes)
        raw_visible = "".join(t.text or "" for t in root.iter(W + "t"))
        tables = list(root.iter(W + "tbl"))
        rows = list(root.iter(W + "tr"))
        cells = list(root.iter(W + "tc"))
        media = [name for name in archive.namelist() if name.startswith("word/media/") and not name.endswith("/")]

        duplicate_pool = [re.sub(r"\s+", "", text) for text in nonempty_paragraphs if nonspace(text) >= 20]
        duplicate_counts = Counter(duplicate_pool)
        duplicate_nonspace = sum(len(text) * (count - 1) for text, count in duplicate_counts.items() if count > 1)

        app: dict[str, int | str] = {}
        if "docProps/app.xml" in archive.namelist():
            app_root = ET.fromstring(archive.read("docProps/app.xml"))
            for key in ("Pages", "Words", "Characters", "CharactersWithSpaces", "Paragraphs", "Lines"):
                value = app_root.findtext(EP + key)
                if value:
                    app[key] = int(value) if value.isdigit() else value

    render_pages = None
    if args.render_dir:
        if not args.render_dir.is_dir():
            render_pages = 0
        else:
            images = [
                path for path in args.render_dir.iterdir()
                if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
            ]
            page_images = [
                path for path in images
                if re.fullmatch(r"page[-_ ]?\d+\.(?:png|jpe?g|webp)", path.name, flags=re.I)
            ]
            render_pages = len(page_images or images)

    body_nonspace = nonspace(body_without_toc)
    result = {
        "docx": str(args.docx.resolve()),
        "docx_sha256": sha256(args.docx),
        "measurement_tool_path": str(Path(__file__).resolve()),
        "measurement_tool_sha256": sha256(Path(__file__)),
        "raw_visible_characters": len(raw_visible),
        "raw_nonspace_characters": nonspace(raw_visible),
        "cjk_characters": len(re.findall(r"[\u3400-\u9fff]", raw_visible)),
        "body_nonspace_excluding_toc": body_nonspace,
        "exact_duplicate_paragraph_nonspace": duplicate_nonspace,
        "diagnostic_unique_nonspace_excluding_toc": max(0, body_nonspace - duplicate_nonspace),
        "paragraphs": len(paragraphs),
        "nonempty_paragraphs": len(nonempty_paragraphs),
        "tables": len(tables),
        "table_rows": len(rows),
        "table_cells": len(cells),
        "media_files": len(media),
        "rendered_page_images": render_pages,
        "app_properties": app,
        "note": "Counts are diagnostics. Manually exclude boilerplate, empty tables, unsupported claims and semantic repetition before C-gate release.",
    }
    if args.body_start_regex:
        result.update(
            measure_effective_body(
                args.docx.resolve(), args.body_start_regex, args.body_end_regex
            )
        )
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.json_output:
        args.json_output.write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
