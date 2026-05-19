# 可编辑 PPTX 审美控制层

这个 reference 用于把“漂亮”变成可执行的 PPTX 生成约束。目标不是先生成漂亮图片再转 PPT，而是先建立视觉规则，再把规则落成 PPT 原生对象。

## 工作顺序

1. 先判断 deck 类型：学术汇报、咨询汇报、产品方案、城市 / 政策分析、课程讲义、销售提案、活动发布或视觉作品集。
2. 为 deck 写一个具体的 `visualDirection`。它必须包含对象、媒介和情绪，例如“学术期刊 briefing：低饱和紫灰、细线网格、留白充足、数据像论文图版”，不能只写“高级感”。
3. 写 `theme`，并把它放进输入 JSON：
   - `fonts.heading`
   - `fonts.body`
   - `colors.background`
   - `colors.surface`
   - `colors.ink`
   - `colors.muted`
   - `colors.primary`
   - `colors.accent`
   - `colors.soft`
   - `colors.line`
4. 写 `layoutGrammar`：标题区、正文区、数据区、图像区、页脚和留白规则。
5. 写 `objectPolicy`：文字、卡片、线条、图表和表格优先使用原生对象；复杂照片、插画、地图和氛围背景才允许是图片。图表页 / figure plate 的 chart body 可以作为单张位图资产保留，但标题、注释、来源和页脚仍要原生可编辑。
6. 再写 `slides`。如果默认 `cover`、`principle`、`workflow` 不够表达审美，就改用 `custom`，并在 `elements` 中逐个声明文本、shape、chart、table 或 image。

### Native 组件审美

“可编辑”不等于“粗糙”。如果页面希望接近 ImageGen 的视觉完成度，必须把 native 对象写成组件，而不是单个矩形：

- 具体组件拆法见 `references/native-component-recipes.md`。
- 卡片：`shadow-soft` + `shadow-tight` + `outer-card` + `inner-stroke` + `shine/highlight` + `label`。
- 节点：`halo/ring` + `badge` + `stem/connector` + `primary label` + `secondary caption`。
- 连接器：细线、间隔、方向符号、圆形中继点或强调色，不要只用一枚孤立箭头。
- 结论块：深色背板、强调边、内描边、明确文本层级，不要只放一个深色圆角矩形。
- 氛围底图可以提供纸张、光影、材质和装饰；业务结构必须由 native 组件复刻其节奏、边缘和层次。

### 对象策略补充

- `SVG` 优先承载图标、流程图、结构图、简单插画和需要继续拆层的结构元素。
- `PNG` 优先承载照片、复杂合成、主视觉、截图、纹理和不可拆视觉素材。
- 两者都可选时，优先 `SVG` 作为结构资产，`PNG` 只作为参考图或最终不可拆位图例外。
- 对图表页 / figure plate，优先把 chart body 视作单张位图资产，而不是拆成很多小对象；只让标题、注释、来源和其他外围信息保持可编辑。

## 风格规范模板

```text
visualDirection: ...
theme: heading/body 字体；background/surface/ink/muted/primary/accent/soft/line 色值。
layoutGrammar: ...
objectPolicy: ...
densityRule: ...
slidePlan: ...
```

## 可复用视觉方向

### 学术期刊 briefing

- 适合：论文综述、文献分析、研究进展。
- 视觉：大留白、细衬线标题、低饱和紫灰 / 墨黑、网格线极细。
- 版式：标题左上，英文 eyebrow 小字，引用或核心句右侧斜体，底部页脚像 journal folio。
- 避免：大面积渐变、厚重卡片、商务蓝模板。

推荐色值：

```json
{
  "background": "#F7F5F1",
  "surface": "#FFFFFF",
  "ink": "#1D1A1F",
  "muted": "#746B77",
  "primary": "#6D4A7A",
  "accent": "#B98A9A",
  "soft": "#ECE6EF",
  "line": "#D8D0D9"
}
```

### 城市政策暗色图谱

- 适合：城市更新、土地、产业、政策、空间规划。
- 视觉：深海军蓝背景、金色强调、细地图线、仪表盘式数据模块。
- 版式：左侧结论标题，右侧地图 / skyline / 数据卡，底部结论条。
- 避免：整页截图式背景承载文字；正文必须是原生文本。

推荐色值：

```json
{
  "background": "#071426",
  "surface": "#0D1C33",
  "ink": "#F4F1E8",
  "muted": "#A8B4C2",
  "primary": "#3E78B2",
  "accent": "#D8AA55",
  "soft": "#132A44",
  "line": "#2B4664"
}
```

### 咨询董事会 memo

- 适合：战略建议、商业分析、路线图、复盘。
- 视觉：克制白底、深墨绿 / 石墨黑、少量暖金，结构强于装饰。
- 版式：顶部一句话结论，主体三栏或 2x2，数据用小图表，页脚保留来源。
- 避免：大标题空话、卡片堆叠、装饰性图标泛滥。

推荐色值：

```json
{
  "background": "#F4F3EF",
  "surface": "#FFFFFF",
  "ink": "#17211B",
  "muted": "#5F6B63",
  "primary": "#0F6B57",
  "accent": "#C7952D",
  "soft": "#E7EFE9",
  "line": "#C8D3CC"
}
```

### 产品发布操作台

- 适合：SaaS、AI 产品、功能发布、增长实验。
- 视觉：浅灰操作台、深色侧栏或顶部栏、蓝绿强调、状态标签。
- 版式：左侧导航感，右侧主体模块，指标和步骤都像真实产品界面。
- 避免：营销站 hero 风、过大渐变球、纯装饰插画。

推荐色值：

```json
{
  "background": "#F3F6F8",
  "surface": "#FFFFFF",
  "ink": "#17202A",
  "muted": "#64748B",
  "primary": "#2563EB",
  "accent": "#14B8A6",
  "soft": "#E6EEF8",
  "line": "#CFD8E3"
}
```

## 审美质量闸门

生成前检查：

- 是否已经写出具体 `visualDirection`。
- `theme` 是否覆盖默认色，而不是沿用默认模板。
- 每页是否有清晰主视觉层级：一眼先看到结论，再看到证据。
- 页面是否只使用一种颜色的深浅变化；如果是，补一个功能性强调色。
- 字号是否匹配容器：标题大，卡片内标题小，正文稳定可读。
- 是否避免把文字、图表和关键结构烘焙进图片。

生成后检查：

- 运行 XML 验证，确认不是单图 PPT。
- 看 `preview-slide-*.png`，检查重叠、溢出、色块拥挤和页脚遮挡。
- 打开 `manifest.json`，确认每页对象数量合理，且文本、shape、chart / table 分层存在。
- 如果页面“像模板”，优先改 `layoutGrammar` 和 `custom.elements`，而不是只换颜色。
