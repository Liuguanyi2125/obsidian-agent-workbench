# Layout Schema

`layout.json` 是 AI 视觉解析和 VBA 生成之间的契约。坐标默认使用源图像像素，原点在左上角。`objects` 按从底层到顶层排序，VBA 会按数组顺序绘制。

## 顶层结构

```json
{
  "page": {
    "source_width": 1920,
    "source_height": 1080,
    "slide_width_pt": 960,
    "slide_height_pt": 540,
    "background": "#ffffff"
  },
  "objects": []
}
```

## 通用字段

每个对象都必须包含：

```json
{
  "id": "title_main",
  "type": "text",
  "bbox": [72, 40, 820, 80],
  "editable": true,
  "confidence": 0.9,
  "reason": "title text is legible"
}
```

字段说明：

- `id`：VBA shape 名称，只使用英文字母、数字和下划线。
- `type`：`text`、`shape`、`line`、`image_crop`。
- `bbox`：`[x, y, w, h]`，单位为源图像像素。
- `editable`：是否重建为可编辑对象。
- `confidence`：0-1。
- `reason`：对象分类理由。

## text

```json
{
  "id": "title_main",
  "type": "text",
  "bbox": [72, 42, 980, 58],
  "text": "RESIDE SOTS-indoor results",
  "font_family": "Arial",
  "font_size_pt": 22,
  "bold": true,
  "italic": false,
  "color": "#14375f",
  "align": "left",
  "editable": true,
  "confidence": 0.92,
  "reason": "large title text is readable"
}
```

## shape

```json
{
  "id": "panel_chart",
  "type": "shape",
  "shape": "rect",
  "bbox": [72, 165, 760, 455],
  "fill": "#f8f9fb",
  "stroke": "#d2d6dc",
  "stroke_width_px": 1,
  "editable": true,
  "confidence": 0.8,
  "reason": "simple rectangular panel"
}
```

`shape` 支持：`rect`、`roundRect`、`ellipse`。

## line

```json
{
  "id": "axis_x",
  "type": "line",
  "bbox": [120, 490, 680, 0],
  "stroke": "#333333",
  "stroke_width_px": 1,
  "editable": true,
  "confidence": 0.78,
  "reason": "chart axis line"
}
```

`line` 的 `bbox` 使用 `[x1, y1, dx, dy]`。

## image_crop

```json
{
  "id": "experiment_crop_01",
  "type": "image_crop",
  "bbox": [930, 250, 220, 145],
  "file": "crops/experiment_crop_01.png",
  "editable": false,
  "confidence": 0.85,
  "reason": "photo-like experiment output should be preserved as crop"
}
```

`file` 可省略，脚本会用 `id` 自动生成到 `crops/<id>.png`。

## 降级策略

当模型无法可靠判断对象类型时：

- 如果文字可读，优先 `text`。
- 如果视觉结构简单，优先 `shape` 或 `line`。
- 如果局部复杂或 OCR 不可信，使用 `image_crop`。
- 不确定对象必须把 `confidence` 降低，并在 `reason` 中说明。
