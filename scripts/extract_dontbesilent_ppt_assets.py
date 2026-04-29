#!/usr/bin/env python3
"""Extract local text metadata from the dontbesilent Hangzhou PPTX.

This script only reads the PPTX package and writes local Markdown / JSON
indexes. It does not call OCR, online services, or export editable slide
artifacts.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import zipfile
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
SOURCE_PPT = Path(
    "/Users/fangyuan/Library/Containers/com.tencent.xinWeChat/Data/Documents/"
    "xwechat_files/wxid_z3bsmue9xcpa12_4b76/msg/file/2026-04/"
    "dontbesilent 4月杭州线下课 PPT_方源.pptx"
)
RAW_DIR = ROOT / "原始资料" / "dontbesilent杭州线下课PPT"
ATTACHMENT_DIR = ROOT / "附件" / "dontbesilent杭州线下课PPT"
LOCAL_PPT_NAME = "dontbesilent 4月杭州线下课 PPT_方源.pptx"

NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
TODAY = date.today().isoformat()


def slide_number(name: str) -> int:
    match = re.search(r"slide(\d+)\.xml$", name)
    if not match:
        return 10**9
    return int(match.group(1))


def extract_text(xml_bytes: bytes) -> str:
    root = ET.fromstring(xml_bytes)
    texts: list[str] = []
    for node in root.findall(".//a:t", NS):
        text = (node.text or "").strip()
        if text:
            texts.append(text)
    return "\n".join(texts)


def first_line(text: str) -> str:
    for line in text.splitlines():
        cleaned = line.strip()
        if cleaned:
            return cleaned[:80]
    return ""


def one_line(text: str, limit: int = 120) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1] + "…"


def md_escape_table(text: str) -> str:
    return text.replace("|", " / ").replace("\n", "<br>")


def screenshot_wikilink(slide: int, label: str = "截图") -> str:
    return f"[[附件/dontbesilent杭州线下课PPT/slide-{slide:03d}.png|{label}]]"


def main() -> None:
    if not SOURCE_PPT.exists():
        raise FileNotFoundError(f"Source PPT not found: {SOURCE_PPT}")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    ATTACHMENT_DIR.mkdir(parents=True, exist_ok=True)

    local_ppt = RAW_DIR / LOCAL_PPT_NAME
    if not local_ppt.exists() or local_ppt.stat().st_size != SOURCE_PPT.stat().st_size:
        shutil.copy2(SOURCE_PPT, local_ppt)

    slides: list[dict[str, object]] = []
    with zipfile.ZipFile(local_ppt) as archive:
        slide_names = sorted(
            [
                name
                for name in archive.namelist()
                if re.match(r"ppt/slides/slide\d+\.xml$", name)
            ],
            key=slide_number,
        )
        note_names = {
            slide_number(name): name
            for name in archive.namelist()
            if re.match(r"ppt/notesSlides/notesSlide\d+\.xml$", name)
        }

        for index, slide_name in enumerate(slide_names, start=1):
            text = extract_text(archive.read(slide_name))
            notes = ""
            if index in note_names:
                notes = extract_text(archive.read(note_names[index]))
            slides.append(
                {
                    "slide": index,
                    "title": first_line(text) or f"第 {index} 页",
                    "text": text,
                    "notes": notes,
                    "screenshot": f"附件/dontbesilent杭州线下课PPT/slide-{index:03d}.png",
                }
            )

    slides_json = {
        "source": str(local_ppt.relative_to(ROOT)),
        "originalSource": str(SOURCE_PPT),
        "generatedAt": TODAY,
        "slideCount": len(slides),
        "policy": "本文件只抽取 PPTX 内部文字和本地截图路径，不包含可编辑幻灯片元件。",
        "slides": slides,
    }
    (RAW_DIR / "slides.json").write_text(
        json.dumps(slides_json, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    full_lines = [
        "---",
        "aliases:",
        "  - dontbesilent杭州线下课PPT全文",
        "tags:",
        "  - 原始资料",
        "  - dontbesilent",
        "  - PPT",
        f"created: {TODAY}",
        "---",
        "",
        "# dontbesilent 4月杭州线下课 PPT 全文",
        "",
        f"来源 PPT：[[原始资料/dontbesilent杭州线下课PPT/{LOCAL_PPT_NAME}|{LOCAL_PPT_NAME}]]",
        "",
        "说明：本文来自 PPTX 内部文字抽取，不调用 OCR，不包含可编辑幻灯片元件。截图只链接到本地 PNG 位图。",
        "",
    ]
    for slide in slides:
        number = int(slide["slide"])
        full_lines.extend(
            [
                f"## 第 {number} 页：{slide['title']}",
                "",
                f"截图：{screenshot_wikilink(number)}",
                "",
                "```text",
                str(slide["text"]).strip(),
                "```",
                "",
            ]
        )
        if str(slide["notes"]).strip():
            full_lines.extend(
                [
                    "备注：",
                    "",
                    "```text",
                    str(slide["notes"]).strip(),
                    "```",
                    "",
                ]
            )
    (RAW_DIR / "课件全文.md").write_text("\n".join(full_lines), encoding="utf-8")

    index_lines = [
        "---",
        "aliases:",
        "  - dontbesilent杭州线下课PPT页码索引",
        "tags:",
        "  - 原始资料",
        "  - dontbesilent",
        "  - PPT",
        f"created: {TODAY}",
        "---",
        "",
        "# dontbesilent 4月杭州线下课 PPT 页码索引",
        "",
        f"来源 PPT：[[原始资料/dontbesilent杭州线下课PPT/{LOCAL_PPT_NAME}|{LOCAL_PPT_NAME}]]",
        "",
        "说明：本索引只链接本地 PNG 截图，不提供可编辑幻灯片元件。",
        "",
        "| 页码 | 标题 | 文字预览 | 截图 |",
        "|---:|---|---|---|",
    ]
    for slide in slides:
        number = int(slide["slide"])
        index_lines.append(
            f"| {number} | {md_escape_table(str(slide['title']))} | "
            f"{md_escape_table(one_line(str(slide['text'])))} | {screenshot_wikilink(number)} |"
        )
    (RAW_DIR / "课件页码索引.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")

    print(f"Copied PPT: {local_ppt.relative_to(ROOT)}")
    print(f"Extracted slides: {len(slides)}")
    print(f"Wrote: {(RAW_DIR / 'slides.json').relative_to(ROOT)}")
    print(f"Wrote: {(RAW_DIR / '课件全文.md').relative_to(ROOT)}")
    print(f"Wrote: {(RAW_DIR / '课件页码索引.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
