# Editable PPTX Generator

本工具用于生成“真正可编辑”的 `.pptx`：文本、形状、图表、表格、图标和图片都作为独立 PowerPoint 对象插入，而不是把整页烘焙成一张图片。

## 设计原则

- 文字必须使用 PPT 原生文本框。
- 色块、线条、卡片和装饰元素必须使用 PPT 原生 shape。
- 表格和图表优先使用 PPT 原生 table / chart。
- AI 生图只用于复杂主视觉、插画、背景氛围图或局部透明素材。
- 图片素材不得包含正文、标题或关键排版。
- 每页按 `zIndex` 从低到高插入对象，形成可编辑图层。

## 运行

先把 `SKILL_DIR` 设为当前 `SKILL.md` 所在目录。优先使用 Codex bundled Node 运行时：

```bash
SKILL_DIR="/absolute/path/to/可编辑PPTX生成"
NODE_PATH=/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node \
"$SKILL_DIR"/scripts/editable-pptx/generate-editable-pptx.mjs \
"$SKILL_DIR"/scripts/editable-pptx/examples/editable-demo.json
```

如果要作为独立 Node 项目使用，也可以在 `scripts/editable-pptx/` 下安装依赖：

```bash
npm install
npm run generate-demo
npm run validate-demo
```

## 输出

默认输出到：

```text
outputs/pptx/<project-name>/
  deck.pptx
  manifest.json
  preview-slide-01.svg
  preview-slide-01.png
  assets/
    png-rebuild-s01-<source-stem>/
      reconstruction-manifest.json
      crops/
```

`manifest.json` 会记录：

- 每页结构化 layout spec
- 每个对象的 `type`、位置、尺寸、`zIndex`、样式和内容摘要
- 每个图片素材的 prompt、用途、尺寸和文件路径
- 可编辑性验证规则

## PNG 重建模式

如果手里只有一张 AI 生成的 PNG 格式 PPT 页面，可以用 `png-rebuild` 模式把它重建为一页可编辑 slide。

快速生成粗重建版：

```bash
NODE_PATH=/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node \
"$SKILL_DIR"/scripts/editable-pptx/reconstruct-png-slide.mjs /absolute/path/to/source.png \
  --project png-rebuild-demo \
  --title "PNG 重建页"
```

更高质量的方式是让 skill 先看图，把文字、标题、卡片、图表等对象写进 `reconstruction.objects`，再运行 `generate-editable-pptx.mjs`。坐标支持 `unit: "percent"`、`unit: "px"` 或默认英寸；图片重建优先用源图像素坐标，支持 `bbox: [x, y, width, height]` 和 `bbox_xyxy: [left, top, right, bottom]`。

示例：

```json
{
  "kind": "png-rebuild",
  "title": "重建页面",
  "sourcePng": "/absolute/path/to/source.png",
  "reconstruction": {
    "objects": [
      {
        "type": "text",
        "unit": "px",
        "bbox": [115, 81, 634, 97],
        "content": "原图标题",
        "style": { "fontSize": 30, "bold": true, "color": "#17211B" }
      },
      {
        "type": "shape",
        "unit": "px",
        "bbox": [115, 259, 432, 178],
        "shape": "roundRect",
        "style": { "fill": "#FFFFFF", "line": "#D7DED8" }
      }
    ]
  }
}
```

注意：PNG 本身没有图层信息。工具会自动提取背景色、识别部分大色块，并把复杂视觉块切成独立图片；文字 OCR / 语义判断需要由 Codex 看图后写成原生文本框。每张 PNG 会生成一个单图 `reconstruction-manifest.json`，里面记录源图像素尺寸、裁剪目录和重建对象清单。

## 验证

```bash
NODE_PATH=/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node \
"$SKILL_DIR"/scripts/editable-pptx/validate-editable-pptx.mjs \
outputs/pptx/editable-pptx-demo/deck.pptx \
outputs/pptx/editable-pptx-demo/manifest.json
```

验证脚本会解析 `.pptx` 内部 XML，检查每页是否包含多个可编辑对象、是否有原生文本、是否不是单图 PPT。
