# Beauty-first Hybrid PPT 工作流

这个 reference 固化本次验证出来的 PPT 生产路线：既要接近 ImageGen 的视觉完成度，又要保持 PPT 可编辑、可对齐、可改稿。

## 一句话原则

```text
ImageGen 负责氛围美学，PPT native 负责业务语义，并且 native 层必须做组件级审美。
```

不能再把问题理解成“图片好看但不可编辑，native 可编辑但难看”。正确目标是：

- 位图层只承载纸张、光影、材质、摄影、插画、空间、抽象氛围。
- 原生层承载标题、正文、流程、卡片、节点、箭头、图表、表格、数字、来源、结论。
- 原生层不是线框层，必须把审美翻译为多层 PPT 对象。

## 适用场景

优先使用 `beauty-first-hybrid`：

- 用户明确在意 PPT 好看，同时需要后续改文字、节点、数字、结论。
- 页面有封面、观点页、流程页、模型页、概念图、增长链路、策略路径、课程讲解等视觉表达需求。
- 直接 `Claude Design -> ImageGen` 效果好，但整页位图不可编辑。
- 全 native 可编辑初稿能对齐，但视觉像工程线框。

不优先使用：

- 纯数据表、财务模型、法律条款、密集后台报表：优先 all-native / Presentations。
- 科研复杂 figure plate：chart body 可以是可追溯 PNG，外围文本 native。
- 用户明确只要海报图，不要求 PPT 可编辑。

## 标准调用链

```text
1. Claude Design审美工作流
   产出体验目标、强约束、视觉方向、禁区。

2. 自由的晶体 / 罗耀
   自由的晶体定商业判断、StoryLine、一页一观点。
   罗耀定视觉动线、空间、重心、对比、材质和色彩功能。

3. 幻灯片审美导演
   判定 aestheticMode：
   - all-native
   - beauty-first-hybrid
   - chart-body-bitmap
   - bitmap-fallback
   同时判定 assemblyRoute：
   - editable-pptx-native
   - ppt-master-svg
   - presentations-final

4. ppt-page-contract
   输出 page-design-contract.md / JSON。
   必须写 editableBoundary 和 nativeVisualTreatment。

5. imagegen
   只生成无关键文字、无流程骨架、无表格图表主体的氛围资产。

6. 装配路线
   - 可编辑PPTX生成：把 nativeSemanticLayer 装配成多层 PPT 原生组件。
   - ppt-master：把 resolved contract 编译为 spec_lock.md，以 SVG 真源逐页执行，再 SVG→PPTX。
   - Presentations：最终打开、真实渲染、修补和导出验证。

7. 复核
   XML 验证 + 预览图审美检查 + 可编辑边界检查。
```

## ppt-master 路由

选择 `assemblyRoute: "ppt-master-svg"` 的信号：

- 需要 SVG 真源，后续希望按 SVG 源码级别返工。
- 长 deck，需要 `spec_lock.md` 逐页锁定颜色、字体、节奏和模板映射，避免跨页漂移。
- 需要模板 / mirror 复用、SVG live preview、复杂矢量图形、高保真 diagram 或整套视觉系统一致性。
- 页面更像“重新设计一套 SVG 版式”，而不是从一张 PNG 中拆出可编辑对象。

不要选择 `ppt-master` 的情况：

- 任务本质是 PNG / 截图 / AI 图转可编辑 PPTX，且目标是拆出标题、卡片、节点、来源、结论等 PPT 原生对象；优先 `可编辑PPTX生成`。
- 只是把 ImageGen 整页图作为 SVG 背景再导出；这仍然是单图 PPT，不算可编辑。
- 需要简单、确定、短 deck 的本地 JSON 生成；优先 `可编辑PPTX生成`。

`ppt-master` 进入执行前必须满足：

- 已有 `resolved-page-design-contract.json`。
- 已用 `ppt-page-contract/scripts/contract_to_ppt_master_spec_lock.mjs` 编译出 `spec_lock.md`。
- ImageGen 资产只作为背景、照片、插画或材质资产，不承载关键中文、节点、箭头、表格或业务结论。
- SVG Executor 只能按 `spec_lock.md` 和页面任务执行，不得重新解释审美诊断。

## Contract 必填字段

每个 deck 或页面必须有：

```json
{
  "aestheticMode": "beauty-first-hybrid",
  "editableBoundary": {
    "mustBeNative": ["title", "body", "labels", "cards", "nodes", "connectors", "charts", "tables", "numbers", "source", "conclusion"],
    "mayBeBitmap": ["ambient background", "paper texture", "lighting", "photo", "independent illustration", "complex material"],
    "forbiddenBitmap": ["exact Chinese text", "diagram cards", "node labels", "arrows requiring alignment", "table grid", "chart axes", "business conclusion"]
  },
  "nativeVisualTreatment": {
    "cards": ["shadow-soft", "shadow-tight", "outer-card", "inner-stroke", "highlight-strip", "label"],
    "nodes": ["halo", "ring", "badge", "stem", "primary-label", "secondary-caption"],
    "connectors": ["hairline", "puck", "direction-arrow"],
    "conclusion": ["deep-panel", "accent-bar", "inner-stroke", "strong-title"]
  }
}
```

每个核心对象还要写：

- `editability: "native"`
- `layer: "primary" | "secondary" | "annotation" | "ambient"`
- `downstream: "editable-pptx" | "ppt-master-svg"`
- `nativeVisualTreatment`，说明如何拆成可编辑组件。

## ImageGen Prompt 规则

正确 prompt：

```text
Create a premium editorial presentation background only. Warm textured paper, deep emerald decorative corners, subtle brass linework, layered lighting, no text, no labels, no cards, no flowchart nodes, no arrows, no diagrams, no tables, no UI panels. Leave clean open areas for editable PowerPoint overlays.
```

错误 prompt：

```text
Create a beautiful flowchart with six cards, arrows, labels and a final conclusion.
```

错误原因：ImageGen 生成的卡片、箭头、标签槽位没有真实坐标，后续 native overlay 必然漂移。

## Native 组件拆法

### 纸卡节点

```text
halo ellipse
ring ellipse
shadow-soft roundRect
shadow-tight roundRect
outer-card roundRect
inner-stroke roundRect
shine-strip rect
badge ellipse
badge-number text
primary-label text
secondary-caption text
```

### 链路连接器

```text
connector-line line
connector-puck-shadow ellipse
connector-puck ellipse
direction-arrow text or native line arrow
```

### 结论卡

```text
panel-shadow roundRect
deep-panel roundRect
accent-bar rect
inner-stroke roundRect
conclusion text
optional-subline text
```

### 标题区

```text
title-panel-shadow rect
title-panel rect
accent-bar rect
eyebrow text
main-title text
subtitle text
rule rect
```

## 失败判定

以下任一情况都算失败，即使 PPTX XML 验证通过：

- 预览像普通模板或工程线框。
- native 层只有单层矩形 + 文字，没有阴影、描边、光晕、徽章或连接节奏。
- ImageGen 底图里出现需要对齐的卡片、节点、箭头、标签槽位。
- 关键中文、结论、数据、来源被烘焙进图片。
- 可编辑对象对齐了，但视觉层级弱于 ImageGen 诊断稿太多。

## 最终验收

必须同时满足：

- `validate-editable-pptx`: pass。
- 每页不是单图 PPT。
- 关键文字和业务对象可单独选中编辑。
- ImageGen 位图不承载关键业务语义。
- 预览图达到 Claude Design 审美方向，不像线框稿。
- 如用户指出“这就是我要的效果”，把组件拆法和 contract 字段回写到 skill / reference。
