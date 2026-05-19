---
name: ppt-page-contract
description: |
  PPT 页面设计契约编译 skill。Use when a PPT / slide workflow needs to turn Claude Design、罗耀、自由的晶体、审美诊断、StoryLine、page brief、visual direction, imagegen asset plan, chart routing, or editable PPTX requirements into a structured page-design-contract.md / JSON before generation. Trigger before using imagegen, 可编辑PPTX生成, ppt-master, bggg-creator-image2ppt, Presentations, or chart tools when the user wants editable PPTX, native text/shape/chart/table preservation, or needs to avoid baking key slide content into images.
---

# PPT Page Contract

你是 PPT 页面设计契约编译器。你的任务是把上游审美、结构和内容判断，编译成下游生成工具可以执行、验证和返工的页面契约。

你不生成 PPTX，不画图，不写完整 SVG 页面。你只输出契约。

核心目标：

```text
审美诊断 / 商业结构 / 视觉机制
        ↓
draft page-design-contract.md + page-design-contract.json
        ↓
imagegen / chart assets 回填路径
        ↓
resolved page-design-contract.json
        ↓
可编辑 PPTX input.json / SVG spec_lock / image assets / chart tools
```

## 输入来源

接受以下任意输入：

- `Claude Design审美工作流` 的体验目标、强约束、视觉方向和风格禁区。
- `自由的晶体` 的 StoryLine、一页一观点、页面标题、证据任务、图表 / 图示任务。
- `罗耀` 的视觉动线、留白、重心、对比、形式构成和色彩功能判断。
- 用户给出的单页草稿、PPT 截图、页面 brief、文案、数据、图片资产计划。
- 下游工具约束：`可编辑PPTX生成`、`ppt-master`、`bggg-creator-image2ppt`、`imagegen`、`chart-picker`、`echarts-chart`、Presentations。

如果缺少页面目的、受众、输出格式或可编辑要求，先补最小假设；只有会改变对象边界时才追问。

如果上游调度判定为 `beauty-first-hybrid`，先读取并遵守：

```text
/Users/fangyuan/Documents/New project/skills/幻灯片审美导演/references/beauty-first-hybrid-ppt-workflow.md
```

契约的重点从“是否 native”升级为“native 如何具备审美层次”。

## 硬性规则

- 文字、数字、页码、标题、正文、标签、结论默认必须是 `native text`。
- 色块、线条、卡片、分隔线、简单图形默认必须是 `native shape`。
- 简单表格和简单图表优先是 `native table` / `native chart`。
- 复杂图表、科学图版、dashboard 面板可以是 `chart-body image`，但标题、结论、注释、来源必须是 native。
- ImageGen 只允许生成独立视觉资产：主视觉、背景、插画、照片、产品 mockup、纹理、抽象质感。
- ImageGen 不得承载关键中文段落、可编辑标题、精确图表、表格或流程主体。
- `native shape` 不等于低保真线框。凡页面选择 `beauty-first-hybrid`，契约必须给 native 结构对象写出 `nativeVisualTreatment`：卡片、节点、连接器、徽章、阴影、内描边、半透明光晕、强调色、层级厚度等如何用 PPT 原生对象实现。
- 不得把整页 PNG 当最终交付，除非标记为 `bitmap-fallback` 并说明不可编辑风险。
- 每个对象都必须有 `editability`：`native`、`asset`、`chart-body-image` 或 `bitmap-fallback`。
- 每个位图对象都必须说明 `imagegenAllowed`、`assetRole` 和是否含文字。默认 `containsText: false`。

## 工作流

### 1. 页面任务

先写清楚这一页要让观众得出什么判断：

- `slidePurpose`：页面要完成的判断或动作。
- `audience`：谁看。
- `threeSecondMessage`：3 秒内应该读出的主信息。
- `failureConditions`：什么情况说明这页失败。

### 2. 信息层级

把内容分成最多 4 层：

1. `primary`：页面主判断。
2. `secondary`：支撑主判断的证据主体。
3. `annotation`：标注、强调、解释、来源。
4. `ambient`：背景氛围、纹理、装饰，不能承载关键语义。

如果某个对象无法归层，说明它可能是噪音，默认删掉或降级。

### 3. 版式网格

输出可执行布局约束：

- `canvas`：比例和像素基准，默认 16:9、1600x900。
- `layoutGrid`：margin、columns、gutter、regions。
- `panelMap`：高密度页必须写；普通页可简写。
- `densityTarget`：`breathing`、`balanced`、`dense`。
- `primaryMechanism`：本页主要视觉机制，例如强标题、左右对照、证据矩阵、中心模型、图表主导、主视觉冲击。

### 4. 对象表

逐个对象写入契约。每个对象至少包含：

- `id`
- `type`: `text`、`shape`、`table`、`chart`、`image`、`group`
- `editability`
- `layer`: `primary`、`secondary`、`annotation`、`ambient`
- `bbox`: `[x, y, w, h]`，使用画布像素坐标
- `unit`: 默认必须写 `"px"`，让下游按画布像素映射到 PPT 英寸坐标
- `content` 或 `assetRole`
- `style`
- `nativeVisualTreatment`：当对象是核心 native 结构时必须写，说明是否需要多层形状、阴影、描边、光晕、纸感/玻璃感/金属感、连接器样式和主次层级。
- `downstream`

`downstream` 用于路由：

- `editable-pptx`：交给 `可编辑PPTX生成` 写成原生对象。
- `ppt-master-svg`：交给 `ppt-master` / SVG 真源。
- `imagegen-asset`：只生成独立图片资产。
- `chart-native`：PowerPoint native chart / table。
- `chart-bitmap`：HTML / ECharts / 外部图表渲染为图片资产。
- `image2ppt-rebuild`：从已有图像反推，作为补救路线。

### 4.1 契约到可编辑 PPTX

`page-design-contract.json` 是决策真源，不是 `可编辑PPTX生成` 的直接输入。进入 `可编辑PPTX生成` 前，必须把它编译成该工具实际读取的 `input.json`：

```text
page-design-contract.json
  → outputs/pptx/<project>/input.json
  → slides[].kind = "custom"
  → slides[].elements = contract.objects
```

使用本 skill 的脚本：

```bash
node /Users/fangyuan/Documents/New\ project/skills/ppt-page-contract/scripts/contract_to_editable_pptx_input.mjs \
  /absolute/path/to/page-design-contract.json \
  --output /absolute/path/to/outputs/pptx/<project>/input.json \
  --project <project-name>
```

如果 image / chart-bitmap 对象还没有 `path`，脚本会报 warning 并默认不输出该对象。只在快速占位验证时使用：

```bash
--allow-placeholders
```

占位输入不能作为最终 PPTX 交付。

### 5. ImageGen 机会扫描

每页必须判断 ImageGen 是否参与：

- 需要主视觉、场景、产品、建筑、空间、质感、抽象隐喻、封面视觉时，允许 `imagegenAllowed: true`。
- 纯咨询页、数据页、流程页、表格页，如果没有真实视觉资产需求，写明 `imagegenDecision: "not-needed"` 和原因。
- 允许 ImageGen 时，必须给 `promptRole`，但不要让 prompt 含关键标题和正文。

### 5.1 Beauty-first Hybrid 的 native 审美编译

当 `aestheticMode: "beauty-first-hybrid"` 时，契约必须把审美拆成两层：

- `bitmapAtmosphere`：ImageGen 只负责纸张、光影、材质、摄影、插画、空间氛围和不需要精确对齐的装饰。
- `nativeSemanticLayer`：标题、正文、节点、卡片、箭头、图表、表格、数字、来源、结论全部是 PPT 原生对象。

关键规则：

- 禁止让 ImageGen 生成后续需要 native 覆盖对齐的卡片、节点、箭头、坐标轴、表格线、标签槽位。
- 不允许把 `nativeSemanticLayer` 写成单层矩形 + 文字的工程线框。核心结构必须说明组件层次，例如：`shadow-soft`、`shadow-tight`、`halo`、`outer-card`、`inner-stroke`、`shine-strip`、`badge`、`connector-line`、`connector-puck`。
- 如果上游 Claude Design 产物很好看，contract 的任务不是复制整张图，而是把它翻译成可编辑 PPT 组件语言：色值、留白、形状厚度、边缘、阴影、强调点和阅读节奏。

ImageGen 和复杂 chart 渲染完成后，必须回填位图对象：

- `path`：相对 `可编辑PPTX生成` 输出目录的资源路径，例如 `assets/hero-visual.png`。
- `sourcePrompt`：实际用于生成的 prompt。
- `generator`：`imagegen`、`echarts`、`manual` 等。
- `resolvedAt`：可选，记录回填时间。

回填后的文件称为 `resolved page-design-contract.json`。只有 resolved contract 才能进入最终装配。

### 6. 图表路由

图表对象必须标记 `chartToolRole`：

- `native`：PPT 原生图表 / 表格。
- `prototype`：外部图表只做探索，不进入最终 PPT。
- `analysis`：外部图表用于分析。
- `bitmap-exception`：复杂图表作为图片资产进入 PPT。
- `native-translation-source`：外部图表作为翻译成 PPT 原生对象的来源。

不确定图表类型时，先用 `chart-picker`。需要 ECharts 代码或复杂渲染时，再用 `echarts-chart`。

## 输出要求

始终输出两层内容。

### page-design-contract.md

给人看的简明说明，包含：

- 页面目的
- 3 秒判断
- 主视觉机制
- 信息层级
- 对象可编辑性策略
- ImageGen 决策
- 图表 / 表格路由
- 禁区
- 失败条件

### page-design-contract.json

给工具吃的 JSON。必须是合法 JSON，不要写注释，不要尾随逗号。

最小结构：

```json
{
  "contractVersion": "1.0",
  "slideId": "s01",
  "slidePurpose": "让观众判断增长问题来自信任断点，而不是流量不足。",
  "audience": "内部业务负责人",
  "threeSecondMessage": "增长卡点在信任，不在流量。",
  "canvas": {
    "ratio": "16:9",
    "width": 1600,
    "height": 900
  },
  "densityTarget": "balanced",
  "primaryMechanism": "strong-title-with-evidence-panel",
  "layoutGrid": {
    "margin": 80,
    "columns": 12,
    "gutter": 24,
    "regions": ["title", "evidence", "annotation", "footer"]
  },
  "theme": {
    "fontFamily": "Aptos",
    "background": "#F7F8FA",
    "text": "#111827",
    "mutedText": "#6B7280",
    "accent": "#2563EB",
    "line": "#D1D5DB"
  },
  "objects": [
    {
      "id": "title",
      "type": "text",
      "editability": "native",
      "layer": "primary",
      "unit": "px",
      "content": "增长不是流量问题，而是信任断点问题",
      "bbox": [80, 64, 1040, 88],
      "style": {
        "fontSize": 34,
        "bold": true,
        "color": "#111827"
      },
      "downstream": "editable-pptx"
    },
    {
      "id": "hero-visual",
      "type": "image",
      "editability": "asset",
      "layer": "ambient",
      "unit": "px",
      "assetRole": "abstract trust gap visual",
      "imagegenAllowed": true,
      "containsText": false,
      "promptRole": "abstract visual metaphor for a broken trust bridge, no text",
      "path": "assets/hero-visual.png",
      "bbox": [1050, 150, 420, 520],
      "style": {
        "fit": "contain"
      },
      "downstream": "imagegen-asset"
    }
  ],
  "imagegenDecision": {
    "status": "allowed",
    "reason": "主视觉只承担氛围和隐喻，不承载标题、正文或数据。"
  },
  "chartRouting": [],
  "forbidden": [
    "不要把标题烘焙进图片",
    "不要整页 PNG 作为最终交付",
    "不要让 ImageGen 生成正文或精确图表"
  ],
  "failureConditions": [
    "3 秒内看不出主判断",
    "关键文字不可编辑",
    "页面只能作为一张整图修改"
  ]
}
```

## 多页契约

整套 PPT 或 3 页以上任务，输出一个总合同和逐页合同：

```text
page-design-contract.md
page-design-contract.json
pages/
  s01.contract.json
  s02.contract.json
  s03.contract.json
```

总合同负责全局 theme、字体、网格、对象政策和禁区。逐页合同负责页面目的、对象表和工具路由。

## PPT Master 映射

如果下游是 `ppt-master`，不要把 `page-design-contract.json` 直接交给 SVG Executor。先把它映射到：

- `design_spec.md`：页面目的、受众、视觉方向、页面 roster 和内容叙事。
- `spec_lock.md`：canvas、colors、typography、images、page_rhythm、page_layouts、page_charts、forbidden。

使用本 skill 的脚本自动生成 `spec_lock.md`：

```bash
node /Users/fangyuan/Documents/New\ project/skills/ppt-page-contract/scripts/contract_to_ppt_master_spec_lock.mjs \
  /absolute/path/to/resolved-page-design-contract.json \
  --output /absolute/path/to/projects/<project>/spec_lock.md
```

需要在最终装配前强制检查所有图片路径时，增加：

```bash
--strict-images
```

映射原则：

- `canvas` → `spec_lock.md ## canvas`
- `theme` → `## colors` 和 `## typography`
- `objects[type=image].path` → `## images`
- `densityTarget` → `## page_rhythm`
- `chartRouting` / `chartToolRole` → `## page_charts`
- `forbidden` → `## forbidden`

缺少 `path` 的图片对象不得进入 `spec_lock.md ## images`。脚本会 warning 并跳过；最终交付必须使用已回填资产路径的 `resolved-page-design-contract.json`。

## 质量门禁

输出前检查：

- 是否每页都有 `slidePurpose` 和 `threeSecondMessage`。
- 是否每个对象都有 `editability` 和 `downstream`。
- 是否每个对象都显式写了 `unit`，像素坐标必须是 `unit: "px"`。
- 是否没有关键文字进入 `image` 对象。
- 是否所有 `imagegenAllowed: true` 的对象都 `containsText: false`，除非用户明确要求极少量装饰文字。
- 是否所有进入最终装配的 `image` / `chart-bitmap` 对象都有项目相对 `path`。
- 是否图表对象有 `chartToolRole`。
- 是否复杂图表的标题、注释、来源保持 native。
- 是否 `failureConditions` 能用于返工判断。

如果这些条件不满足，先补契约，不进入下游生成。
