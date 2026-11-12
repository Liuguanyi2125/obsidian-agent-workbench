#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


W = 13.333333
H = 7.5
NAVY = RGBColor(0x08, 0x17, 0x2A)
BLUE = RGBColor(0x18, 0x4E, 0x77)
GOLD = RGBColor(0xD4, 0xA7, 0x2C)
IVORY = RGBColor(0xF5, 0xF1, 0xE8)
MUTED = RGBColor(0x68, 0x72, 0x7C)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def rect(slide, x, y, w, h, color, line=None):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
    return shape


def text(
    slide,
    value,
    x,
    y,
    w,
    h,
    size,
    color,
    *,
    bold=False,
    align=PP_ALIGN.LEFT,
    font="Microsoft YaHei",
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    run = paragraph.add_run()
    run.text = value
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def add_header(slide, test_no: str, title: str, note: str) -> None:
    rect(slide, 0, 0, W, H, IVORY)
    rect(slide, 0, 0, W, 0.12, GOLD)
    text(
        slide,
        f"TEST {test_no}  /  PPT OOXML IMPORTER",
        0.62,
        0.35,
        5.8,
        0.24,
        9.5,
        BLUE,
        bold=True,
        font="Arial",
    )
    text(slide, title, 0.62, 0.72, 11.9, 0.58, 24, NAVY, bold=True)
    text(slide, note, 0.64, 1.42, 11.8, 0.38, 10.5, MUTED)
    rect(slide, 0.64, 2.05, 12.05, 0.018, GOLD)


def build(output: Path) -> None:
    if output.exists():
        raise FileExistsError(output)
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    blank = prs.slide_layouts[6]

    cover = prs.slides.add_slide(blank)
    rect(cover, 0, 0, W, H, NAVY)
    rect(cover, 0.68, 0.72, 0.11, 5.9, GOLD)
    text(
        cover,
        "PPT 原生资源调用 PoC",
        1.22,
        1.33,
        10.7,
        0.72,
        31,
        WHITE,
        bold=True,
    )
    text(
        cover,
        "跨 PPTX 整页动画 · 组合对象 · 原生图表",
        1.25,
        2.25,
        9.8,
        0.38,
        15,
        GOLD,
        bold=True,
    )
    text(
        cover,
        "目标：直接继承资源文件中的 OOXML 对象与依赖，而不是重新绘制或栅格化。",
        1.25,
        3.15,
        10.6,
        0.45,
        12,
        IVORY,
    )
    text(
        cover,
        "源文件只读 · 导入失败时关闭 · PowerPoint/WPS 双端验收",
        1.25,
        6.45,
        10.4,
        0.26,
        9.5,
        MUTED,
        font="Arial",
    )

    group_slide = prs.slides.add_slide(blank)
    add_header(
        group_slide,
        "02",
        "跨文件导入组合对象：7 张图片胶卷带",
        "验收：组合结构、7 个图片关系、裁切与世界坐标保持；可选择、可取消组合。",
    )
    # Deliberately allocate additional destination shape IDs before importing.
    for index in range(5):
        marker = group_slide.shapes.add_shape(
            MSO_SHAPE.OVAL,
            Inches(0.65 + index * 0.33),
            Inches(2.35),
            Inches(0.16),
            Inches(0.16),
        )
        marker.fill.solid()
        marker.fill.fore_color.rgb = GOLD if index == 0 else BLUE
        marker.line.fill.background()

    chart_slide = prs.slides.add_slide(blank)
    add_header(
        chart_slide,
        "03",
        "跨文件导入原生图表：数据与样式闭包",
        "验收：chart.xml、内嵌 Excel、style 与 colors 全部保留，图表仍可打开数据表编辑。",
    )
    rect(chart_slide, 0.64, 2.52, 3.45, 3.82, WHITE, line=RGBColor(0xD9, 0xD9, 0xD9))
    text(chart_slide, "必须保留", 0.95, 2.85, 2.7, 0.30, 12, NAVY, bold=True)
    for idx, item in enumerate(
        ["原生 chart 对象", "嵌入 workbook", "图表 style / colors", "源数据可修改"]
    ):
        text(chart_slide, f"{idx + 1:02d}  {item}", 0.95, 3.42 + idx * 0.56, 2.8, 0.28, 10.5, MUTED)

    prs.core_properties.title = "PPT 原生资源调用 PoC"
    prs.core_properties.subject = "跨 PPTX OOXML 原生对象导入能力验证"
    prs.core_properties.author = "Codex"
    output.parent.mkdir(parents=True, exist_ok=True)
    prs.save(output)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.output)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
