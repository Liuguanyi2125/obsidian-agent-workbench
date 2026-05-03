---
name: 可编辑PPTX生成
description: >
  生成真正可编辑的 PowerPoint / PPTX，或把 AI 生成的 PNG 格式 PPT 页面重建为可编辑 slide。
  Use when the user asks for 可编辑 PPT、可编辑 PPTX、PNG 转可编辑 PPT、图片 PPT 转可编辑、
  原生对象分层、分图层 PPT、editable PowerPoint, or wants Codex to turn a topic, outline,
  notes, article, rough idea, or PNG slide screenshot into a layered `.pptx` where text,
  shapes, charts, tables, icons, and images remain separately selectable instead of being baked into one image.
---

# 可编辑 PPTX 生成

使用项目工具 `tools/editable-pptx/` 生成高可编辑 `.pptx`。目标是 PPT 原生对象分层，不是整页图片。

## 核心原则

- 文字用 PPT 原生文本框。
- 色块、线条、卡片和装饰元素用 PPT 原生 shape。
- 表格和图表优先用 PPT 原生 table / chart。
- `SVG` 优先承载图标、流程图、结构图、简单插画和需要继续拆层的结构元素。
- `PNG` 优先承载照片、复杂合成、主视觉、截图、纹理和不可拆的视觉参考。
- 两者都可选时，优先选 `SVG` 作为结构资产，`PNG` 只作为参考图或不可拆的视觉素材。
- 图片只做复杂主视觉、插画、背景氛围图或局部素材。
- 不把标题、正文和关键版式烘焙进图片。
- 生成后必须运行验证脚本，确认不是单图 PPT。

## 审美控制层

生成新 deck 或大幅重建页面前，必须先读取 `references/aesthetic-control.md`，完成一份简短的风格规范，再写输入 JSON。不要直接套默认模板。

风格规范必须先定下：

- `visualDirection`：一句话说明视觉方向，不使用“高级感、科技感、简约风”这类空泛词。
- `theme`：字体、背景、主色、强调色、线条色和弱化文字色；最终必须写入输入 JSON 的 `theme`。
- `layoutGrammar`：标题区、内容区、数据区、引用区、页脚和留白的固定规则。
- `objectPolicy`：哪些元素必须是 PPT 原生文本 / shape / chart / table，哪些复杂视觉允许作为图片。
- `densityRule`：每页信息密度、最大文本行数和最小字号。

生成 JSON 时，把风格规范落到具体对象：

- 通用页可用 `cover`、`principle`、`workflow`，但必须覆盖默认 `theme`。
- 需要明显审美差异的页面优先用 `custom`，显式写 `elements`，不要只依赖默认布局。
- 图片只承载氛围、照片、插画或复杂背景；标题、正文、数据和关键结构必须保留为可编辑对象。
- 每页都要能说明“为什么这页长这样”，不能只说“更美观”。

## Chart / Table 支持边界

当前 v1 只承诺简单 PPT 原生 chart / table：

- chart：单系列 `labels + values + seriesName`，默认 `bar`，可以透传 `chartType` 给 `pptxgenjs`，但未建立复杂图表 schema 和验证。
- table：二维 `rows`，首行 header，统一边框、基础字体和填色。
- shape：仅稳定支持 `rect`、`roundRect`、`parallelogram`、`ellipse`。

不要承诺当前工具已经支持多系列、堆叠、双轴、组合图、散点、瀑布、treemap、sankey、network、复杂统计图、复杂透视表或条件格式表。

超出边界时：

- 优先改用 Presentations 处理 native chart / table、真实渲染和 Office 级修补。
- 如果必须继续使用本工具，先扩展 `tools/editable-pptx/generate-editable-pptx.mjs`，再补样例和验证。
- `custom` 和 `png-rebuild` 中可以手写 `type: "chart"` / `type: "table"` 对象，但必须提供完整数据和样式。
- 从 PNG 重建图表时，只有标签和数值可读才重建为 native chart / table；否则裁成独立图片并标记为不可编辑例外。
- 外部图表工具输出只能作为参考、原型或位图例外；不能作为“可编辑 PPTX 图表能力”的证据。

验证脚本通过后仍需人工检查 `manifest.json`、预览图和 chart / table 可读性；当前 XML 验证不等于 chart / table 语义验证。

## 使用流程

1. 读用户需求，提取：主题、受众、页数、核心内容、风格偏好。
2. 读取 `references/aesthetic-control.md`，先写 5-8 行风格规范；如果用户给了参考图 / 截图 / 小红书笔记，先把参考拆成可复用的版式规则，而不是照抄图片。
3. 如果用户没给页数，默认生成 3 页：封面、观点页、流程 / 数据页。
4. 基于 `tools/editable-pptx/examples/editable-demo.json` 或 `tools/editable-pptx/examples/aesthetic-demo.json` 的结构，创建一个输入 JSON：
   - 默认放在 `outputs/pptx/<project-name>/input.json`
   - `projectName` 使用英文或拼音短名，避免空格和特殊符号
   - `slides[].kind` 优先使用当前工具支持的 `cover`、`principle`、`workflow`、`custom`、`png-rebuild`
5. 调用生成脚本输出 `deck.pptx`、`assets/`、`manifest.json` 和预览图。
6. 调用验证脚本解析 `.pptx` 内部 XML。
7. 抽看生成的 `preview-slide-*.png`。如果明显错位、重叠、文字溢出或审美方向失控，修正输入或工具后重跑。
8. 最终只告诉用户关键路径、验证结果和剩余限制。

## PNG → 可编辑 slide 工作流

当用户给一张 AI 生成的 PNG / 截图，并要求“变成可编辑 PPT”时：

1. 明确告诉自己：PNG 不能恢复原始图层，只能重建为近似可编辑版。
2. 读取 / 查看 PNG，识别：背景色、标题、正文、卡片、色块、图标、表格 / 图表、复杂插画。
3. 创建 `png-rebuild` 输入 JSON：
   - `sourcePng` 使用图片绝对路径
   - 能看清的文字写进 `reconstruction.objects` 的 `text` 对象
   - 明确色块 / 卡片写成 `shape` 对象
   - 复杂插画、人物、照片和难以拆解的区域交给工具自动裁成独立图片对象
   - 坐标优先用 `unit: "percent"`，便于按截图比例估算
   - 如果同时有 `SVG` 和 `PNG`，优先把 `SVG` 当结构来源，把 `PNG` 当视觉校准；不要把 `PNG` 当结构真源
4. 运行 `generate-editable-pptx.mjs`，不要只运行粗重建包装命令，除非用户只要快速初版。
5. 运行验证脚本；如果对象太少、文字未重建、布局明显偏差，修改 JSON 后重跑。

快速粗重建可用：

```bash
NODE_PATH=/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node \
tools/editable-pptx/reconstruct-png-slide.mjs /absolute/path/to/source.png \
  --project <project-name> \
  --title "PNG 重建页"
```

## 命令模板

优先先调用 `load_workspace_dependencies` 获取本机 Node 路径和 Node modules 路径。若不可用，使用下面的默认 Codex bundled runtime：

```bash
NODE_PATH=/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node \
tools/editable-pptx/generate-editable-pptx.mjs outputs/pptx/<project-name>/input.json
```

验证：

```bash
NODE_PATH=/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node \
tools/editable-pptx/validate-editable-pptx.mjs \
outputs/pptx/<project-name>/deck.pptx \
outputs/pptx/<project-name>/manifest.json
```

## 输入 JSON 最小结构

```json
{
  "projectName": "my-editable-deck",
  "title": "PPT 标题",
  "subtitle": "副标题",
  "audience": "目标观众",
  "slides": [
    {
      "kind": "cover",
      "title": "封面标题",
      "subtitle": "封面副标题",
      "visualPrompt": "abstract background, no text"
    },
    {
      "kind": "principle",
      "title": "观点页标题",
      "claim": "这一页的核心判断。",
      "items": [
        { "label": "第一点", "body": "说明文字。" },
        { "label": "第二点", "body": "说明文字。" },
        { "label": "第三点", "body": "说明文字。" }
      ]
    },
    {
      "kind": "workflow",
      "title": "流程页标题",
      "claim": "这一页的核心判断。",
      "steps": ["步骤一", "步骤二", "步骤三", "步骤四", "步骤五"],
      "chart": {
        "labels": ["方案 A", "方案 B", "方案 C"],
        "values": [20, 60, 90]
      }
    }
  ]
}
```

## PNG 重建输入结构

```json
{
  "projectName": "png-rebuild-demo",
  "title": "PNG 重建可编辑 Slide",
  "slides": [
    {
      "kind": "png-rebuild",
      "title": "重建页标题",
      "sourcePng": "/absolute/path/to/source.png",
      "reconstruction": {
        "objects": [
          {
            "type": "text",
            "unit": "percent",
            "x": 8,
            "y": 10,
            "w": 45,
            "h": 12,
            "content": "从 PNG 看出的标题",
            "style": { "fontSize": 30, "bold": true, "color": "#17211B" }
          },
          {
            "type": "shape",
            "unit": "percent",
            "x": 8,
            "y": 32,
            "w": 30,
            "h": 22,
            "shape": "roundRect",
            "style": { "fill": "#FFFFFF", "line": "#D7DED8" }
          }
        ]
      }
    }
  ]
}
```

## 当前限制

- 当前工具是 v1，本地支持 `cover`、`principle`、`workflow`、`custom`、`png-rebuild` 页面。
- 图表和表格能力只覆盖基础 PPT 原生对象；复杂图表或数据密集 deck 优先交给 Presentations。
- PNG 重建不是“恢复原始图层”；它是视觉临摹。文本和语义对象需要 Codex 视觉判断后写入 JSON。
- AI 生图还没有接真实 API，复杂图片先用本地占位素材；如果用户要求真实主视觉，需要先扩展 `tools/editable-pptx/generate-editable-pptx.mjs` 的 `createAssets()`。
- 预览图是工具生成的 layout 预览，不等同于 PowerPoint / Keynote 的真实渲染；最终仍以 `.pptx` XML 验证和人工预览为准。
