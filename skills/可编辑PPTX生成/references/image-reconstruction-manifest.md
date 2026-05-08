# 图片重建 Manifest 规则

这个 reference 用于把单张 PNG / 截图 / 海报重建成可编辑 PPTX。目标是让重建过程有工程记录：每张源图有独立目录、像素坐标清单和裁剪素材，而不是只凭肉眼临摹。

## 适用场景

- 用户给一张普通截图、AI 生成 PPT 页面、海报或混合视觉图，要求转成可编辑 PPT。
- 页面不是以复杂数据图表为主体；如果是 chart page / figure plate，先走 `chart-asset-routing.md`。
- 需要尽量保留原图布局、相对位置和视觉层级，同时让文字、数字、色块、卡片和线条可编辑。

## 输出目录契约

每张源图都要有自己的重建目录。当前工具会在输出目录下生成：

```text
outputs/pptx/<project-name>/
  deck.pptx
  manifest.json
  assets/
    png-rebuild-s01-<source-stem>/
      reconstruction-manifest.json
      source.png                  # 仅在 keepSourceImage=true 时保留
      crops/
        visual-1.png
        visual-2.png
```

- `manifest.json`：整个 deck 的总清单。
- `assets/png-rebuild-s01-<source-stem>/reconstruction-manifest.json`：这一张源图的像素级重建清单。
- `crops/`：从源图裁出来的照片、logo、icon、复杂插画或不可稳定重画区域。

## 像素坐标优先

普通新 deck 可以用百分比或英寸；图片重建优先用源图像素坐标。坐标基于源图左上角：

```json
{
  "type": "text",
  "unit": "px",
  "bbox": [80, 72, 760, 72],
  "content": "原图标题",
  "style": {
    "fontSize": 34,
    "bold": true,
    "color": "#111111"
  }
}
```

`bbox` 表示 `[x, y, width, height]`。也可以使用：

```json
{ "unit": "px", "bbox_xyxy": [80, 72, 840, 144] }
```

当源图尺寸是 `1440 x 810` 时，`x=80` 就是距离左边 `80px`。工具会把像素坐标映射到 PowerPoint slide 坐标。

## 对象拆分策略

- 文本、数字、标题、正文、页脚：写成 `type: "text"`，保持 PPT 原生可编辑。
- 色块、卡片、分割线、底栏、侧栏、圆角盒：写成 `type: "shape"`，保持 PPT 原生可编辑。
- 照片、logo、复杂 icon、人物、纹理、复杂插画：保留为 `type: "image"`，从源图裁剪成独立图片对象。
- 不要把整张源图作为最终背景；`keepSourceImage` 只用于参考或 trace，不作为默认交付层。

## 输入 JSON 示例

```json
{
  "projectName": "screenshot-rebuild",
  "title": "截图重建",
  "slides": [
    {
      "kind": "png-rebuild",
      "title": "截图重建页",
      "sourcePng": "/absolute/path/to/source.png",
      "minObjects": 6,
      "reconstruction": {
        "autoDetectShapes": true,
        "objects": [
          {
            "type": "text",
            "unit": "px",
            "bbox": [80, 72, 760, 72],
            "content": "看得清的标题文字",
            "style": {
              "fontSize": 34,
              "bold": true,
              "color": "#111111",
              "valign": "top"
            }
          },
          {
            "type": "shape",
            "unit": "px",
            "bbox": [80, 180, 520, 210],
            "shape": "roundRect",
            "style": {
              "fill": "#FFFFFF",
              "line": "#D7DED8"
            }
          }
        ]
      }
    }
  ]
}
```

## 生成后的检查

- `deck.pptx` 不是单图 PPT。
- 总 `manifest.json` 里每个 `png-rebuild` slide 有 `reconstructionManifest` 字段。
- 每张源图的 `reconstruction-manifest.json` 包含 `slide_size_px`、`crop_dir` 和 `elements`。
- 复杂视觉素材在 `crops/` 下，不散落在总 `assets/` 根目录。
- 手工识别出来的标题、正文、数字和关键标签在 PPT 里是原生文本框。
