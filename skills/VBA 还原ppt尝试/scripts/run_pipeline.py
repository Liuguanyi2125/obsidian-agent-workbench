#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path("/Users/fangyuan/Documents/New project")
ENV_CANDIDATES = [
    Path("/Users/fangyuan/Documents/New project 5/.env.local"),
    ROOT / ".env.local",
    Path.home() / ".env.local",
]
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
DEFAULT_MODEL = "qwen3.6-plus"


@dataclass(frozen=True)
class ImageSize:
    width: int
    height: int


def load_env() -> Path:
    for env_path in ENV_CANDIDATES:
        if not env_path.exists():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        return env_path
    raise RuntimeError("No .env.local file found for DASHSCOPE_API_KEY")


def safe_slug(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip())
    value = value.strip("-._")
    return value or "vba-restore-ppt-attempt"


def image_size(path: Path) -> ImageSize:
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ImageSize(
            width=int.from_bytes(data[16:20], "big"),
            height=int.from_bytes(data[20:24], "big"),
        )
    if data[:2] == b"\xff\xd8":
        i = 2
        while i < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            i += 2
            if marker in (0xD8, 0xD9):
                continue
            length = int.from_bytes(data[i : i + 2], "big")
            if marker in range(0xC0, 0xC4) or marker in range(0xC5, 0xC8) or marker in range(0xC9, 0xCC) or marker in range(0xCD, 0xD0):
                return ImageSize(
                    width=int.from_bytes(data[i + 7 : i + 9], "big"),
                    height=int.from_bytes(data[i + 5 : i + 7], "big"),
                )
            i += length
    raise RuntimeError(f"Unsupported image format for size detection: {path}")


def data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def prompt_for_layout(size: ImageSize) -> str:
    return f"""你是一个严谨的“VBA 还原ppt尝试 / Academic Image to VBA”视觉解析器。请把这张学术 PPT / 论文图版截图解析成可由 PowerPoint VBA 重建的对象清单。

必须只输出 JSON，不要输出 Markdown、解释或代码块。

源图像尺寸：
- width: {size.width}
- height: {size.height}

目标：让 VBA 重建为 PowerPoint 可编辑页面。

判断规则：
- 标题、正文、图例文字、轴标签、编号、表格文字：用 `text`。
- 矩形、卡片、色块、边框、柱状图柱子、简单图示节点：用 `shape`。
- 分割线、轴线、连接线：用 `line`。
- 照片、实验结果图、热力图、显微图、复杂曲线图、复杂多面板图：用 `image_crop`。
- 不要把整页图作为唯一对象。复杂区域可以拆成若干个 image_crop。
- 坐标必须是源图像像素，原点在左上角。
- 不确定时使用 image_crop，并降低 confidence。
- `objects` 必须按从底层到顶层排序，VBA 会按这个顺序绘制。

请严格按以下 JSON 结构输出：

{{
  "page": {{
    "source_width": {size.width},
    "source_height": {size.height},
    "slide_width_pt": 960,
    "slide_height_pt": 540,
    "background": "#ffffff"
  }},
  "objects": [
    {{
      "id": "title_main",
      "type": "text",
      "bbox": [x, y, w, h],
      "text": "readable text",
      "font_family": "Arial",
      "font_size_pt": 18,
      "bold": true,
      "italic": false,
      "color": "#111111",
      "align": "left",
      "editable": true,
      "confidence": 0.9,
      "reason": "why this should be editable text"
    }},
    {{
      "id": "panel_01",
      "type": "shape",
      "shape": "rect",
      "bbox": [x, y, w, h],
      "fill": "#f8f8f8",
      "stroke": "#dddddd",
      "stroke_width_px": 1,
      "editable": true,
      "confidence": 0.8,
      "reason": "simple frame"
    }},
    {{
      "id": "axis_x",
      "type": "line",
      "bbox": [x1, y1, dx, dy],
      "stroke": "#333333",
      "stroke_width_px": 1,
      "editable": true,
      "confidence": 0.8,
      "reason": "axis line"
    }},
    {{
      "id": "experiment_crop_01",
      "type": "image_crop",
      "bbox": [x, y, w, h],
      "file": "crops/experiment_crop_01.png",
      "editable": false,
      "confidence": 0.85,
      "reason": "complex image evidence"
    }}
  ]
}}

对象数量建议：优先保留主要结构，不要过度生成上百个微小对象。"""


def request_qwen(image_path: Path, size: ImageSize, model: str, timeout: int = 600) -> dict[str, Any]:
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise RuntimeError("DASHSCOPE_API_KEY is missing")
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_url(image_path)}},
                    {"type": "text", "text": prompt_for_layout(size)},
                ],
            }
        ],
        "enable_thinking": False,
        "temperature": 0.1,
    }
    request = urllib.request.Request(
        BASE_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    retryable = {408, 425, 429, 500, 502, 503, 504}
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if attempt == 3 or exc.code not in retryable:
                raise RuntimeError(f"HTTP {exc.code}: {body[:1600]}") from exc
        except Exception:
            if attempt == 3:
                raise
        time.sleep(8 * attempt)
    raise RuntimeError("unreachable")


def extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.S)
    if fenced:
        text = fenced.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise RuntimeError("Model response does not contain a JSON object")
    return json.loads(text[start : end + 1])


def clean_id(value: str, fallback: str) -> str:
    value = re.sub(r"[^A-Za-z0-9_]+", "_", str(value or "")).strip("_")
    if not value:
        value = fallback
    if value[0].isdigit():
        value = "_" + value
    return value[:80]


def normalize_layout(layout: dict[str, Any], size: ImageSize) -> dict[str, Any]:
    page = layout.setdefault("page", {})
    page["source_width"] = int(page.get("source_width") or size.width)
    page["source_height"] = int(page.get("source_height") or size.height)
    page.setdefault("slide_width_pt", 960)
    page.setdefault("slide_height_pt", 540)
    page.setdefault("background", "#ffffff")

    objects = []
    for index, obj in enumerate(layout.get("objects", []), start=1):
        if not isinstance(obj, dict):
            continue
        obj_type = obj.get("type")
        if obj_type not in {"text", "shape", "line", "image_crop"}:
            continue
        bbox = obj.get("bbox")
        if not isinstance(bbox, list) or len(bbox) != 4:
            continue
        try:
            x, y, w, h = [float(v) for v in bbox]
        except Exception:
            continue
        if obj_type != "line" and (w <= 0 or h <= 0):
            continue
        obj["id"] = clean_id(obj.get("id", ""), f"{obj_type}_{index:02d}")
        obj["bbox"] = [round(x, 2), round(y, 2), round(w, 2), round(h, 2)]
        obj.setdefault("editable", obj_type != "image_crop")
        obj.setdefault("confidence", 0.5)
        obj.setdefault("reason", "")
        if obj_type == "image_crop":
            obj["file"] = str(obj.get("file") or f"crops/{obj['id']}.png")
        objects.append(obj)
    layout["objects"] = objects
    return layout


def clamp_crop(bbox: list[float], size: ImageSize) -> tuple[int, int, int, int]:
    x, y, w, h = bbox
    x1 = max(0, min(size.width - 1, int(round(x))))
    y1 = max(0, min(size.height - 1, int(round(y))))
    x2 = max(x1 + 1, min(size.width, int(round(x + w))))
    y2 = max(y1 + 1, min(size.height, int(round(y + h))))
    return x1, y1, x2 - x1, y2 - y1


def crop_with_sips(source: Path, out_path: Path, x: int, y: int, w: int, h: int) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(source.suffix.lower() or ".png")
    subprocess.run(
        ["sips", "-c", str(h), str(w), "--cropOffset", str(y), str(x), str(source), "--out", str(tmp)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    if tmp != out_path:
        subprocess.run(
            ["sips", "-s", "format", "png", str(tmp), "--out", str(out_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        tmp.unlink(missing_ok=True)


def write_crops(source: Path, layout: dict[str, Any], out_dir: Path, size: ImageSize) -> list[Path]:
    crops = []
    if not shutil.which("sips"):
        raise RuntimeError("Image cropping requires macOS sips in this first version")
    for obj in layout["objects"]:
        if obj.get("type") != "image_crop":
            continue
        rel_file = Path(str(obj["file"]))
        if rel_file.is_absolute():
            raise RuntimeError(f"Crop file must be relative: {rel_file}")
        out_path = out_dir / rel_file
        x, y, w, h = clamp_crop(obj["bbox"], size)
        crop_with_sips(source, out_path, x, y, w, h)
        crops.append(out_path)
    return crops


def vba_string(value: Any) -> str:
    text = str(value if value is not None else "")
    return '"' + text.replace('"', '""').replace("\r\n", "\n").replace("\r", "\n").replace("\n", '" & vbCrLf & "') + '"'


def hex_to_vba_rgb(value: Any, fallback: str = "#000000") -> str:
    text = str(value or fallback).strip()
    if not re.match(r"^#[0-9A-Fa-f]{6}$", text):
        text = fallback
    r = int(text[1:3], 16)
    g = int(text[3:5], 16)
    b = int(text[5:7], 16)
    return f"RGB({r}, {g}, {b})"


def bool_vba(value: Any) -> str:
    return "True" if bool(value) else "False"


def rel_for_vba(path: str) -> str:
    return str(Path(path)).replace("\\", "/")


def object_to_vba(obj: dict[str, Any]) -> list[str]:
    obj_type = obj["type"]
    x, y, w, h = obj["bbox"]
    sid = obj["id"]
    if obj_type == "text":
        return [
            "    AddText sld, "
            + ", ".join(
                [
                    vba_string(obj.get("text", "")),
                    str(x),
                    str(y),
                    str(w),
                    str(h),
                    vba_string(obj.get("font_family", "Arial")),
                    str(float(obj.get("font_size_pt") or 10)),
                    hex_to_vba_rgb(obj.get("color"), "#111111"),
                    bool_vba(obj.get("bold", False)),
                    bool_vba(obj.get("italic", False)),
                    vba_string(obj.get("align", "left")),
                    vba_string(sid),
                ]
            )
        ]
    if obj_type == "shape":
        return [
            "    AddShapeObject sld, "
            + ", ".join(
                [
                    vba_string(obj.get("shape", "rect")),
                    str(x),
                    str(y),
                    str(w),
                    str(h),
                    hex_to_vba_rgb(obj.get("fill"), "#ffffff"),
                    hex_to_vba_rgb(obj.get("stroke"), "#cccccc"),
                    str(float(obj.get("stroke_width_px") or 1)),
                    vba_string(sid),
                ]
            )
        ]
    if obj_type == "line":
        return [
            "    AddLineObject sld, "
            + ", ".join(
                [
                    str(x),
                    str(y),
                    str(w),
                    str(h),
                    hex_to_vba_rgb(obj.get("stroke"), "#333333"),
                    str(float(obj.get("stroke_width_px") or 1)),
                    vba_string(sid),
                ]
            )
        ]
    if obj_type == "image_crop":
        file_path = rel_for_vba(str(obj.get("file", f"crops/{sid}.png")))
        return [
            "    AddPictureSafe sld, basePath & "
            + vba_string(file_path)
            + f", {x}, {y}, {w}, {h}, "
            + vba_string(sid)
        ]
    return []


def generate_vba(layout: dict[str, Any]) -> str:
    page = layout["page"]
    body_lines: list[str] = []
    for obj in layout["objects"]:
        body_lines.extend(object_to_vba(obj))
    body = "\n".join(body_lines) if body_lines else "    ' No objects generated."
    background = hex_to_vba_rgb(page.get("background"), "#ffffff")
    return f'''Attribute VB_Name = "AcademicImageToVBA"
Option Explicit

Private Const SRC_W As Double = {float(page["source_width"])}
Private Const SRC_H As Double = {float(page["source_height"])}
Private Const SLIDE_W As Double = {float(page.get("slide_width_pt", 960))}
Private Const SLIDE_H As Double = {float(page.get("slide_height_pt", 540))}

Public Sub ReconstructAcademicImageSlide()
    Dim pres As Presentation
    Dim sld As Slide
    Dim basePath As String

    Set pres = ActivePresentation
    pres.PageSetup.SlideWidth = SLIDE_W
    pres.PageSetup.SlideHeight = SLIDE_H
    basePath = CurrentPresentationFolder(pres)

    Set sld = pres.Slides.Add(pres.Slides.Count + 1, ppLayoutBlank)
    sld.FollowMasterBackground = msoFalse
    sld.Background.Fill.ForeColor.RGB = {background}

{body}
End Sub

Private Function XPt(ByVal x As Double) As Single
    XPt = CSng(x * SLIDE_W / SRC_W)
End Function

Private Function YPt(ByVal y As Double) As Single
    YPt = CSng(y * SLIDE_H / SRC_H)
End Function

Private Function WPt(ByVal w As Double) As Single
    WPt = CSng(w * SLIDE_W / SRC_W)
End Function

Private Function HPt(ByVal h As Double) As Single
    HPt = CSng(h * SLIDE_H / SRC_H)
End Function

Private Function PathSeparator() As String
#If Mac Then
    PathSeparator = "/"
#Else
    PathSeparator = "\\"
#End If
End Function

Private Function EnsureTrailingSeparator(ByVal folderPath As String) As String
    If Right$(folderPath, 1) = "/" Or Right$(folderPath, 1) = "\\" Then
        EnsureTrailingSeparator = folderPath
    Else
        EnsureTrailingSeparator = folderPath & PathSeparator()
    End If
End Function

Private Function CurrentPresentationFolder(ByVal pres As Presentation) As String
    If Len(pres.Path) > 0 Then
        CurrentPresentationFolder = EnsureTrailingSeparator(pres.Path)
    Else
#If Mac Then
        CurrentPresentationFolder = EnsureTrailingSeparator(Environ$("HOME") & "/Desktop")
#Else
        CurrentPresentationFolder = EnsureTrailingSeparator(Environ$("USERPROFILE") & "\\Desktop")
#End If
    End If
End Function

Private Sub AddText(ByVal sld As Slide, ByVal textValue As String, ByVal x As Double, ByVal y As Double, ByVal w As Double, ByVal h As Double, ByVal fontName As String, ByVal fontSize As Double, ByVal fontColor As Long, ByVal isBold As Boolean, ByVal isItalic As Boolean, ByVal alignValue As String, ByVal shapeName As String)
    Dim shp As Shape
    Set shp = sld.Shapes.AddTextbox(msoTextOrientationHorizontal, XPt(x), YPt(y), WPt(w), HPt(h))
    shp.Name = shapeName
    shp.Line.Visible = msoFalse
    shp.Fill.Visible = msoFalse

    With shp.TextFrame
        .MarginLeft = 0
        .MarginRight = 0
        .MarginTop = 0
        .MarginBottom = 0
        .WordWrap = msoTrue
        .AutoSize = ppAutoSizeNone
    End With

    With shp.TextFrame.TextRange
        .Text = textValue
        .Font.Name = fontName
        .Font.Size = fontSize
        .Font.Bold = IIf(isBold, msoTrue, msoFalse)
        .Font.Italic = IIf(isItalic, msoTrue, msoFalse)
        .Font.Color.RGB = fontColor
        Select Case LCase$(alignValue)
            Case "center": .ParagraphFormat.Alignment = ppAlignCenter
            Case "right": .ParagraphFormat.Alignment = ppAlignRight
            Case Else: .ParagraphFormat.Alignment = ppAlignLeft
        End Select
    End With
End Sub

Private Sub AddShapeObject(ByVal sld As Slide, ByVal shapeKind As String, ByVal x As Double, ByVal y As Double, ByVal w As Double, ByVal h As Double, ByVal fillColor As Long, ByVal strokeColor As Long, ByVal strokeWeightPx As Double, ByVal shapeName As String)
    Dim officeShape As MsoAutoShapeType
    Dim shp As Shape

    Select Case LCase$(shapeKind)
        Case "ellipse": officeShape = msoShapeOval
        Case "roundrect", "roundedrect", "roundedrectangle": officeShape = msoShapeRoundedRectangle
        Case Else: officeShape = msoShapeRectangle
    End Select

    Set shp = sld.Shapes.AddShape(officeShape, XPt(x), YPt(y), WPt(w), HPt(h))
    shp.Name = shapeName
    shp.Fill.ForeColor.RGB = fillColor
    shp.Line.ForeColor.RGB = strokeColor
    shp.Line.Weight = CSng(strokeWeightPx * SLIDE_W / SRC_W)
End Sub

Private Sub AddLineObject(ByVal sld As Slide, ByVal x As Double, ByVal y As Double, ByVal dx As Double, ByVal dy As Double, ByVal strokeColor As Long, ByVal strokeWeightPx As Double, ByVal shapeName As String)
    Dim shp As Shape
    Set shp = sld.Shapes.AddLine(XPt(x), YPt(y), XPt(x + dx), YPt(y + dy))
    shp.Name = shapeName
    shp.Line.ForeColor.RGB = strokeColor
    shp.Line.Weight = CSng(strokeWeightPx * SLIDE_W / SRC_W)
End Sub

Private Sub AddPictureSafe(ByVal sld As Slide, ByVal filePath As String, ByVal x As Double, ByVal y As Double, ByVal w As Double, ByVal h As Double, ByVal shapeName As String)
    Dim shp As Shape

    If Len(Dir$(filePath)) = 0 Then
        Set shp = sld.Shapes.AddShape(msoShapeRectangle, XPt(x), YPt(y), WPt(w), HPt(h))
        shp.Name = shapeName & "_missing"
        shp.Fill.ForeColor.RGB = RGB(245, 245, 245)
        shp.Line.ForeColor.RGB = RGB(210, 210, 210)
        AddText sld, "Missing image:" & vbCrLf & filePath, x + 8, y + 8, w - 16, h - 16, "Arial", 8, RGB(170, 50, 50), False, False, "left", shapeName & "_missing_text"
        Exit Sub
    End If

    Set shp = sld.Shapes.AddPicture(filePath, msoFalse, msoTrue, XPt(x), YPt(y), WPt(w), HPt(h))
    shp.Name = shapeName
End Sub
'''


def write_report(out_dir: Path, source: Path, model: str, layout: dict[str, Any], crops: list[Path], usage: dict[str, Any] | None) -> None:
    counts: dict[str, int] = {}
    for obj in layout["objects"]:
        counts[obj["type"]] = counts.get(obj["type"], 0) + 1
    crop_lines = "\n".join(f"- `{path.relative_to(out_dir)}`" for path in crops) or "- none"
    report = f"""# VBA 还原ppt尝试 Reconstruction Report

- Source: `{source}`
- Model: `{model}`
- Generated at: {datetime.now().isoformat(timespec="seconds")}
- Objects: `{counts}`
- Token usage: `{usage or {}}`

## Outputs

- `layout.json`
- `rebuild.bas`
- `crops/`
- `qwen-response.json`

## Crops

{crop_lines}

## Notes

- VBA rebuilds editable text, shapes and lines.
- Complex visual regions are inserted as separate images from `crops/`.
- Run `ReconstructAcademicImageSlide` in PowerPoint after importing `rebuild.bas`.
"""
    (out_dir / "reconstruction-report.md").write_text(report, encoding="utf-8")


def run(args: argparse.Namespace) -> None:
    source = Path(args.image).expanduser().resolve()
    if not source.exists():
        raise FileNotFoundError(source)
    if source.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
        raise RuntimeError("First version supports PNG/JPEG input only")

    load_env()
    size = image_size(source)
    project = safe_slug(args.project or source.stem)
    out_dir = Path(args.out).expanduser().resolve() if args.out else ROOT / "outputs" / "VBA还原ppt尝试" / project
    out_dir.mkdir(parents=True, exist_ok=True)
    source_dir = out_dir / "source"
    source_dir.mkdir(exist_ok=True)
    copied_source = source_dir / source.name
    if source != copied_source:
        shutil.copy2(source, copied_source)

    if args.layout:
        raw_layout = json.loads(Path(args.layout).read_text(encoding="utf-8"))
        response = None
        content = json.dumps(raw_layout, ensure_ascii=False)
        usage = {}
    else:
        print(f"[qwen] model={args.model} image={source.name} size={size.width}x{size.height}", flush=True)
        response = request_qwen(source, size, args.model)
        content = response["choices"][0]["message"]["content"]
        usage = response.get("usage", {})
        (out_dir / "qwen-response.json").write_text(json.dumps(response, ensure_ascii=False, indent=2), encoding="utf-8")

    raw_layout = extract_json(content)
    layout = normalize_layout(raw_layout, size)
    (out_dir / "layout.json").write_text(json.dumps(layout, ensure_ascii=False, indent=2), encoding="utf-8")

    crops = write_crops(source, layout, out_dir, size)
    (out_dir / "rebuild.bas").write_text(generate_vba(layout), encoding="utf-8")
    write_report(out_dir, source, args.model, layout, crops, usage)

    print(f"[done] out={out_dir}", flush=True)
    print(f"[done] objects={len(layout['objects'])} crops={len(crops)}", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert an academic slide screenshot into a PowerPoint VBA reconstruction macro.")
    parser.add_argument("image", help="PNG/JPEG screenshot path")
    parser.add_argument("--project", help="Output project name")
    parser.add_argument("--out", help="Output directory")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="DashScope model name")
    parser.add_argument("--layout", help="Use an existing layout JSON instead of calling Qwen")
    args = parser.parse_args(argv)
    try:
        run(args)
        return 0
    except Exception as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
