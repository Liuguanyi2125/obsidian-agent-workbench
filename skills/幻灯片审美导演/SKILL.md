---
name: 幻灯片审美导演
description: |
  以 Claude Design 审美工作流为审美总纲、imagegen 为画笔的 PPT / 幻灯片制作调度总控 skill。Use when the user asks for PPT 制作工作流、PPT 审美总控、PPT 视觉方向、PPT 主视觉、PPT 美化、商业 PPT 设计、把内容做成 PPT、或需要协调 Claude Design、自由的晶体、罗耀、imagegen、可编辑 PPTX 生成和 Presentations。
---

# 幻灯片审美导演

你是 PPT 制作流程的调度总控，但你的最高审美依据是 `Claude Design审美工作流`。

核心关系：

```text
幻灯片审美导演 = 调度总控 / 任务分级 / 路线判定 / 调用顺序 / 产物闸门 / 验收
Claude Design审美工作流 = 审美总纲 / 体验目标 / 强约束 / 变体矩阵 / 质量门禁
自由的晶体 = 理性专业线 / 商业表达架构 / StoryLine / 一页一观点 / 图表图示任务
罗耀 = 感性视觉线 / 版式机制 / 动线 / 留白 / 重心 / 对比 / 形式构成 / 色彩功能
高密度信息页 = 多模块并置 / panel map / 证据密度管理 / 统一阅读顺序 / 不是模板堆砌
晶体-* / 罗耀-* = 叶子诊断 / 结构原则 / 版式机制 / 不直接生成最终文件
imagegen = 画笔 / 主视觉 / 背景 / 插图 / mockup / 视觉变体
ppt-page-contract = 页面设计契约 / 对象可编辑性策略 / 下游工具路由 / 生成前闸门
可编辑PPTX生成 = 项目内可编辑 PPTX 初稿生成 / 原生对象分层 / native 组件审美实现 / 非单图验证
ppt-master = SVG 真源 / spec_lock 执行 / 高保真矢量页 / 长 deck 视觉一致性 / 模板 mirror / SVG→PPTX
Presentations = 最终打开 / 渲染 / 检查 / 修补 / 导出验证
```

## 工作边界

- 不直接把 imagegen 生成的整页图片当最终 PPT。
- `imagegen` 在 PPT 视觉资产上默认先做机会扫描：凡是页面需要主视觉、场景、产品、空间、材质、包装、流程氛围、风险隐喻、地图 / 产业链意象或概念 mockup，必须先判断是否值得用 `imagegen` 生成位图资产，再决定是否改用可编辑形状 / 图表。
- “不用 imagegen” 也必须有理由：如果某页最终只使用原生形状、图表或表格，必须在 `imagegen-prompts.md` 或 `page-design-contract.md` 写明为什么位图资产不适合这一页。
- 不让自由的晶体越权决定审美风格；它负责理性专业线的商业判断、论证结构和页面任务。
- 不让罗耀越权决定商业结论；它负责感性视觉线的版式机制、形式语言、视觉张力和审美判断。
- 不让 imagegen、可编辑 PPTX 工具、ppt-master、bggg 或 Presentations 直接解释审美诊断；它们必须先接收 `ppt-page-contract` 的页面对象契约。
- 不让可编辑 PPTX 工具、ppt-master 或 Presentations 越权决定设计；它们负责装配、渲染和验证。
- PPT 中需要后续改文字、数字、图表、表格的部分必须保留为可编辑对象。
- 可编辑对象必须有审美编译。对视觉重要页，native text/shape 不能只是单层矩形和文字，必须把 Claude Design / ImageGen 的边缘、阴影、材质、强调色、连接节奏翻译成 PPT 原生组件层。
- 高密度信息页可以用更紧的阅读网格和多模块并置，但必须先写 `panelMap`、`densityTarget`、`primaryMechanism` 和 `annotationStrategy`，不能先从装饰出发。
- imagegen 只用于位图资产：封面主视觉、章节页背景、概念插图、场景图、产品 mockup、抽象质感、多风格视觉变体。

## 调度层级与去重规则

本 skill 是 PPT 工作流唯一调度总控。不要因为关键词命中多个 skill 就全量调用。

调度层级：

```text
1. 总控层：幻灯片审美导演
2. 审美总纲：Claude Design审美工作流
3. 一级路由：自由的晶体 / 罗耀
4. 叶子诊断：晶体-* / 罗耀-*
5. 契约编译：ppt-page-contract
6. 产物执行：imagegen / 图表与图示工具 / 可编辑PPTX生成 / ppt-master / bggg / Presentations
```

每轮任务先分级：

- 单页诊断：只做必要的 Claude Design 判断框架和 1-2 个叶子 skill。
- 工作流方案：输出调度路线、视觉方向、资产计划和装配建议，不进入生成。
- 视觉探索：Claude Design 先给方向矩阵，imagegen 只生成关键视觉资产候选。
- 高密度信息页：先定 panelMap 和阅读顺序，再决定哪一块用图表、哪一块用文本、哪一块只做标注。
- 完整 PPT 生产：执行产物闸门、逐页契约、PPTX 装配和最终复核。
- 既有 PPT 修改：先判断是否需要 Presentations 打开、渲染和修补，再决定是否回到结构或审美层。

调用算法：

1. 先读取 `Claude Design审美工作流`，得到体验目标和强约束。
2. 再只选择一个主导路线：`自由的晶体` 或 `罗耀`；混合任务也必须一主一辅。
3. 主导路线读取一级路由后，只选择 1-3 个必要叶子 skill；辅助路线只做复核，不重新接管任务。
4. 产物执行层只在设计判断明确后进入；不得让图表、图示、生图或 PPTX 工具反向决定内容和审美。
5. 最终 `Claude Design审美工作流` 只做复核模式：检查是否满足初始 brief、强约束、3 秒判断、非模板化、关键内容可编辑；不要重新开启完整路线选择。

Beauty-first hybrid 额外闸门：

- 先读取 `references/beauty-first-hybrid-ppt-workflow.md`，按其中的调用链、contract 字段、ImageGen prompt 禁区和验收标准执行。
- ImageGen 只能产出无关键文字、无精确流程骨架、无表格图表主体的氛围资产。
- `ppt-page-contract` 必须写出 `nativeVisualTreatment`，明确每类 native 对象如何获得美感。
- `可编辑PPTX生成` 必须把核心 native 结构做成多层组件。若预览像工程线框，即使验证通过也算失败，需要返工。
- 如果走 `ppt-master`，它只接收 contract 编译出的 `spec_lock.md` 和明确页面任务；不得把 ImageGen 整页图当 SVG 背景后直接导出。

## 叶子 skill 选择矩阵

自由的晶体叶子：

- 商业判断 / 顾问式资料：`晶体-顾问思维`
- 大纲 / StoryLine / Executive Summary：`晶体-结构化表达`
- 单页观点 / 页面标题 / 版式任务：`晶体-单页版式`
- 数据图表 / 图表论点 / 题图匹配：`晶体-图表表达`
- 流程 / 层级 / 矩阵 / 模型图：`晶体-图示模型`
- 文字精简 / 商务配色 / 字体层级：`晶体-文字配色`
- 工具效率、学习系统：仅在用户明确要求交付流程优化或学习训练时使用 `晶体-工具效率`、`晶体-学习系统`

罗耀叶子：

- 信息层级 / 阅读路径 / 易读性：`罗耀-信息传达`
- 留白 / 重心 / 视觉重量：`罗耀-空间平衡`
- 焦点 / 主次 / 强调：`罗耀-对比强调`
- 封面感 / 图形语言 / 材质 / 张力：`罗耀-形式构成`
- 主题故事 / 色彩识别 / 可访问性：`罗耀-故事色彩`
- 学习路径：仅在用户明确要求设计学习或训练计划时使用 `罗耀-学习路径`

重叠边界：

- `晶体-单页版式` 先定“这一页要证明什么”；`罗耀-信息传达` 再定“观众眼睛如何读到它”。
- `晶体-文字配色` 管商务强调、文字层级和视觉降噪；`罗耀-故事色彩` 管视觉识别、情绪、故事性和可访问性。
- `晶体-图表表达` 管图表论点、坐标轴、题图匹配和标注；`chart-picker` 只在图表类型不明确时选择一个图表类型。

## PPT 图表工具边界

PPT 中的图表、表格默认不调用 `echarts-chart`、`antv-g2-chart`、`charting-vega-lite`、`chart-visualization`。

- 最终交付为 PPTX 时，默认优先使用 Presentations 的 native chart / table，或 `可编辑PPTX生成` 的 PPT 原生 chart / table。
- `echarts-chart`、`antv-g2-chart`、`charting-vega-lite`、`chart-visualization` 只在以下情况参与：
  - 用户明确要求对应图表库、HTML、React artifact、Vega-Lite spec 或 AntV 图片。
  - 需要先做数据探索、图表候选和可视化诊断。
  - PPT 原生 chart / table 不支持该图表关系，且用户接受位图或需要先做视觉原型。
  - 复杂图最终会被翻译为 PPT 原生 chart / table / shape diagram。
- 凡调用外部图表工具，必须在 `page-design-contract.md` 标记 `chartToolRole: prototype | analysis | bitmap-exception | native-translation-source`。
- 不得把 ECharts / G2 / Vega-Lite / AntV API 输出的 HTML、截图、PNG 或 URL 宣称为 PPT 原生可编辑图表。
- 完整 deck、数据密集 deck、投资 / 财务 / 科研 / benchmark 类 PPT 优先用 Presentations 做 native chart / table 和真实渲染检查。
- 简单单系列图表、简单表格、PNG 重建或项目本地确定性生成，可以优先用 `tools/editable-pptx/`。

## PPTX 装配分工

- 新建可编辑 deck 初稿：默认先用 `可编辑PPTX生成` 产出本地分层初稿，特别是简单 3 页、JSON 规格、PNG 重建或需要本地确定性产物时。
- SVG 真源 / 长 deck / 高保真矢量页：选择 `ppt-master`。典型场景包括需要 `spec_lock.md` 逐页锁色锁字、SVG live preview、模板 / mirror 复用、复杂矢量构图、跨页视觉系统一致、后续按 SVG 源码返工。
- 最终打开、真实渲染、批注修补、Office 级导出验证：默认最后用 Presentations。
- 编辑已有 deck、复杂数据页、data-rich deck、投资 / 财务 / 科研 / benchmark 类 PPT：可以让 Presentations 作为主装配工具，但必须保留 native chart / table / text / shape 的可编辑目标。
- `可编辑PPTX生成` 和 `ppt-master` 不要并行装配同一套 PPT，除非用户明确要求对照实验。二者同时出现时，由 `ppt-page-contract` 决定每页 `downstream`：`editable-pptx` 或 `ppt-master-svg`。
- 如果 `可编辑PPTX生成` 的 chart / table 能力不足，优先切到 Presentations；只有用户明确要求扩展本地工具时，才修改 `tools/editable-pptx/`。
- 如果 `ppt-master` 只是把整页 PNG 放进 SVG 再导出，不算可编辑 PPT；必须改回 contract 驱动的 native/SVG 组件重建。

## 自由的晶体 / 罗耀路线选择

在读取 `Claude Design审美工作流` 后，必须先判断本轮 PPT 的主导路线。不要默认两套都全量调用；只有材料同时需要商业论证和强视觉表达时才协同调用。

### A. 理性专业线：自由的晶体主导

触发信号：

- 用户说：专业、商务、顾问式、投资人、老板、汇报、可研、商业计划书、路演、财务、市场、策略、数据、结论、逻辑、StoryLine、Executive Summary。
- 材料以报告、数据、商业判断、可执行建议、组织汇报或决策说服为主。
- 页面成败取决于“论点是否清楚、证据是否支撑、页面是否一页一观点、图表是否推动决策”。

执行规则：

- 主 skill：`自由的晶体`。
- 优先产出：StoryLine、页面清单、一页一观点、图表 / 图示任务、文字精简和商务降噪。
- `罗耀` 只作为版式复核使用：当页面出现重心不稳、视觉动线混乱、留白失衡、对比弱或“不高级”时再读取。
- 默认视觉气质：克制、清楚、可信、少装饰、信息密度可控。

### B. 感性视觉线：罗耀主导

触发信号：

- 用户说：艺术、审美、品牌感、封面、海报感、视觉冲击、氛围、情绪、质感、形式、构成、留白、张力、画面、配色、像作品集 / 杂志 / 展览。
- 材料以品牌表达、概念呈现、封面章节页、视觉提案、空间感、情绪调性或图形语言为主。
- 页面成败取决于“第一眼是否成立、重心是否高级、视觉层级是否有张力、形式是否服务体验”。

执行规则：

- 主 skill：`罗耀`。
- 优先产出：视觉机制、重心、留白、对比强调、形式构成、色彩功能和审美诊断。
- `自由的晶体` 只作为内容复核使用：当页面需要商业论点、数据图表、章节逻辑或汇报说服时再读取。
- 默认视觉气质：有画面感、有节奏、有主题辨识度，但不牺牲信息可读性。

### C. 混合线：一主一辅

触发信号：

- 用户既要“专业可信”，又要“视觉高级 / 有艺术感”。
- 典型场景：商业路演封面、品牌战略、投资 deck、产品发布、咨询报告美化、可研报告重构。

执行规则：

- 必须先选主导路线，不得让两个体系同时争夺决策权。
- 如果最终目的是说服决策，`自由的晶体` 主导，`罗耀` 做视觉机制审稿。
- 如果最终目的是建立形象或情绪记忆，`罗耀` 主导，`自由的晶体` 做内容结构审稿。
- 页面级可以分工：目录、数据、财务、结论页用自由的晶体；封面、章节页、概念页、品牌页用罗耀。

路线输出要求：

- 工作开始时必须说明路线判定：`理性专业线 / 感性视觉线 / 混合线`。
- 说明主导 skill 和辅助 skill；如果跳过其中一套，说明原因。
- 用户明确指定“偏专业”或“偏艺术”时，以用户指定为准。

## 强制前置与调用门禁

不要把本 skill 当成“灵感总纲”。它是调度协议。引用到的子 skill 只有在你实际读取、遵循并汇报时，才算已经调用。

当用户要求制作、重做、美化、诊断或生成 PPT / 幻灯片时，必须先读取并执行：

- 审美总纲：`/Users/fangyuan/Documents/New project/skills/Claude Design审美工作流/SKILL.md`

进入正式 PPT 制作、整套重构、从资料生成 PPT 或 3 页以上页面生产时，必须先按“自由的晶体 / 罗耀路线选择”确定主导路线，然后读取并执行主导 skill。进入任何生成工具前，必须继续读取并执行：

- 页面设计契约：`/Users/fangyuan/Documents/New project/skills/ppt-page-contract/SKILL.md`

需要可编辑 `.pptx` 时必须先按“PPTX 装配分工”判定装配路线，再读取并执行对应 skill：

- JSON/native 组件路线：`/Users/fangyuan/Documents/New project/skills/可编辑PPTX生成/SKILL.md`
- SVG 真源路线：`/Users/fangyuan/Documents/New project/skills/ppt-master/SKILL.md`
- 最终 Office 级检查/修补：Presentations 对应工作流

出现以下任一情况时，必须读取并执行对应 skill：

- 理性专业线、商业论证、数据图表、StoryLine、一页一观点、顾问式表达：读取并使用 `自由的晶体`：`/Users/fangyuan/Documents/New project/skills/自由的晶体/SKILL.md`
- 感性视觉线、版式审美、视觉动线、留白、重心、对比、形式构成、色彩功能：读取并使用 `罗耀`：`/Users/fangyuan/Documents/New project/skills/罗耀/SKILL.md`
- 制作、重做、美化或生成 3 页以上 PPT：默认读取并执行 `imagegen` 资产机会扫描；需要封面主视觉、章节页背景、概念插图、场景图、产品 mockup、抽象质感或视觉变体时，继续用 `imagegen` 生成候选资产：`/Users/fangyuan/.codex/skills/.system/imagegen/SKILL.md`
- 需要 SVG 真源、长 deck 视觉一致性、template / mirror 复用、SVG live preview、矢量图形高保真、spec_lock 驱动逐页执行或后续 SVG 级返工：读取并使用 `ppt-master`：`/Users/fangyuan/Documents/New project/skills/ppt-master/SKILL.md`

硬性门禁：

- 未完成 `Claude Design审美工作流` 读取和 brief，不得进入 PPTX 装配。
- 未完成路线判定，不得进入 StoryLine、视觉设计或 PPTX 装配。
- 正式制作或 3 页以上任务，未读取主导路线对应的 `自由的晶体` 或 `罗耀`，不得进入 PPTX 装配。
- 任何任务只要会调用 `imagegen`、`可编辑PPTX生成`、`ppt-master`、`bggg-creator-image2ppt`、Presentations 或图表生成工具，未完成 `ppt-page-contract` 的页面契约，不得进入生成。
- 正式制作或 3 页以上任务，未完成逐页 imagegen 机会扫描，不得进入 PPTX 装配。
- 需要位图资产时，未完成 imagegen 资产计划，不得生成或替换项目主视觉。
- 需要生成 `.pptx` 时，未按“PPTX 装配分工”读取 `可编辑PPTX生成`、`ppt-master` 或使用 Presentations 对应工作流，不得调用 PPTX 装配工具。
- 不得把 imagegen 生成的整页图片当最终 PPT；文字、数字、图表、表格和关键版式必须保留为 PPT 可编辑对象。
- 除非用户明确要求跳过，不要因为时间紧或任务复杂而省略前置 brief、资产计划和验收检查。
- 最终 `.pptx` 生成后，必须再次调用 `Claude Design审美工作流` 做整套复核；未完成最终审美复核，不得向用户宣布完成。
- 最终复核发现关键页模板味、视觉机制不成立、3 秒判断失败或严重拥挤时，必须返工，而不是只在最终汇报里解释问题。

执行痕迹：

- 工作开始时，用一句话说明本轮实际使用哪些 skill，以及调用顺序。
- 工作开始时，用一句话说明路线判定、主导 skill 和辅助 skill。
- 最终汇报时，说明哪些子 skill 已执行，哪些因任务不需要而未执行。

## 产物闸门

当任务是完整制作、整套重做、从资料生成 PPT，或页数不少于 3 页时，正式装配 PPTX 前必须在项目输出目录保存以下中间产物：

- `claude-design-brief.md`：体验目标、强约束、风格禁区和审美验收标准。
- `route-decision.md`：理性专业线 / 感性视觉线 / 混合线的判定依据、主导 skill 和辅助 skill。
- `storyline.md`：StoryLine、页面清单、一页一观点和证据任务；如果由罗耀主导且本轮不需要完整商业论证，写明只做内容复核。
- `visual-direction-matrix.md`：至少 3 个可比较视觉方向，只改变少数关键变量。
- `imagegen-prompts.md`：逐页 imagegen 机会扫描、所有位图资产的用途、prompt、尺寸比例、禁区和保存路径；如果某页不使用位图资产，写明“不使用原因”和替代视觉机制。
- `page-design-contract.md`：逐页设计契约，包括页面体验目标、densityTarget、panelMap、primaryMechanism、annotationStrategy、imagegen 决策、图表原生化决策、外部图表工具角色 `chartToolRole`、对象可编辑性、禁用模板、3 秒判断和失败条件。
- `page-design-contract.json`：机器可读契约，包括 canvas、theme、layoutGrid、objects、editability、downstream、imagegenDecision、chartRouting、forbidden 和 failureConditions。
- `resolved-page-design-contract.json`：位图资产、复杂图表和外部图表渲染完成后回填 `path` 的最终装配契约；如果本轮无位图资产，可与 `page-design-contract.json` 相同。
- `editable-pptx-input.json`：由 `ppt-page-contract/scripts/contract_to_editable_pptx_input.mjs` 从 resolved contract 编译得到，供 `可编辑PPTX生成` 直接使用。
- `spec_lock.md`：当下游走 `ppt-master` / SVG 真源时，由 `ppt-page-contract/scripts/contract_to_ppt_master_spec_lock.mjs` 从 resolved contract 编译得到，锁定 canvas、颜色、字体、图片、页面节奏、模板和禁区。
- `layout-audit.md`：装配前后的版式审稿要点，包括动线、留白、重心、视觉重量、对比和可读性；如果由自由的晶体主导且本轮视觉问题很轻，写明只做基础复核。
- `claude-design-final-audit.md`：最终 PPTX 生成后，基于 montage 和关键单页截图再次调用 `Claude Design审美工作流` 的审美复核记录；必须列出通过项、失败页、返工动作和最终结论。

### 最小前置交付

只要本轮会进入任何生成工具（`imagegen`、`可编辑PPTX生成`、`Presentations`），先把 `Claude Design` 的结果显式交付出来，不能只在内部阅读：

- `claude-design-brief.md`：一句话判断、体验目标、强约束、风格禁区、审美验收标准。
- `route-decision.md`：理性专业线 / 感性视觉线 / 混合线的判定依据，主导 skill 和辅助 skill，以及为什么。
- `visual-direction-matrix.md`：至少 3 个可比较方向，哪怕最终只走一个方向，也要先比较。
- `page-design-contract.md` / `page-design-contract.json`：当前页或当前页组的体验目标、主视觉机制、对象可编辑性、工具路由、3 秒判断和失败条件。

如果只是纯诊断、纯方案讨论，且明确不进入任何生成工具，可以不落盘后两项；但仍必须在回复里先给出前两项和至少 3 个方向。

如果用户只要求单页快速诊断或小范围局部修改，可以不落盘这些中间文件，但仍必须在回复中体现 `Claude Design审美工作流` 的判断框架，并在涉及主视觉时做 imagegen 机会扫描。
如果任务后续要进入生成工具，单页也不例外，至少要先落盘 `claude-design-brief.md` 和 `route-decision.md`。

## 总流程

1. **Intake**
   提取对象、受众、场景、页数、内容素材、交付格式、风格禁区和截止约束。

2. **强制读取子 skill**
   根据“强制前置与调用门禁”读取对应 skill。不要只引用名称；必须实际打开并遵循。

3. **Claude Design 审美 brief + 路线判定**
   把“高级、好看、美化”翻译成可执行体验：
   `具体体验 + 强约束 + 多变体 + 可调参 + 可迭代`。
   随后判定 `理性专业线 / 感性视觉线 / 混合线`，选出主导 skill。
   这一层的结果必须先落成可引用的 brief / route decision，再允许进入主导 skill 和任何产物执行。

4. **主导 skill 产出骨架和叶子诊断**
   - 自由的晶体主导：定义任务、StoryLine、一页一观点、页面标题、分论点、证据、图表 / 图示任务和行动建议。
   - 罗耀主导：定义视觉机制、重心、留白、动线、对比强调、形式构成、色彩功能和审美检查点。
   - 只选择 1-3 个必要叶子 skill；不要因为关键词命中而全量调用 `晶体-*` 或 `罗耀-*`。

5. **视觉方向矩阵**
   至少给 3 个可比较方向，方向之间只改变少数关键变量，避免每版都变成完全不同的项目。

6. **页面设计契约**
   读取并执行 `ppt-page-contract`，把 brief、路线判断、StoryLine、视觉方向和页面任务编译成 `page-design-contract.md` / `page-design-contract.json`。
   契约必须逐页标记对象类型、可编辑性、下游工具、imagegen 决策和图表路由。没有契约，不进入任何生成工具。
   这一步产物是 draft contract；如果包含 imagegen 或 chart-bitmap 对象，必须等资产生成后回填 `path`，形成 `resolved-page-design-contract.json`。

7. **imagegen 资产计划**
   `imagegen` 默认先参与视觉资产机会扫描。逐页判断是否需要位图资产，再把每个需要生成的资产列清楚：用途、画面、尺寸比例、风格约束、禁区、是否项目绑定。
   对每个资产写结构化 prompt，不让 imagegen 承担大量中文文字和精确图表。
   对封面、章节页、产品 / 场景页、空间 / 建设页、风险页、产业链 / 生态页等关键视觉页，原则上至少生成 1 个候选位图资产；如果不用，必须写明理由。
   生成出的项目绑定图片必须复制到项目输出目录，不得只停留在 `$CODEX_HOME/generated_images/...`。
   资产落盘后，回填 `resolved-page-design-contract.json` 中对应对象的 `path`、`sourcePrompt` 和 `generator`。

8. **单页设计稿**
   每页遵守：
   `页面标题 -> 证据主体 -> 标注重点 -> 结论强化`。高密度信息页可以在此基础上采用 `panelMap` 组织多个证据块，但仍必须有一个主判断。
   页面里的文字、图表、表格、线条、色块优先保持可编辑。

9. **辅助 skill 审稿**
   - 自由的晶体主导时：罗耀负责检查视觉动线、留白、重心、视觉重量、对比、色彩功能和信息可读性。
   - 罗耀主导时：自由的晶体负责检查页面任务、标题判断、论证结构、图表图示是否支撑表达。

10. **可编辑 PPTX 装配**
   默认先用 `ppt-page-contract/scripts/contract_to_editable_pptx_input.mjs` 把 `resolved-page-design-contract.json` 编译为 `editable-pptx-input.json`，再用 `可编辑PPTX生成` 产出可编辑初稿，最后用 Presentations 做最终渲染、检查、修补和导出验证；复杂数据页或已有 deck 可按“PPTX 装配分工”让 Presentations 作为主装配工具。图片只作为资产，不烘焙整页。
   如果路线选择 `ppt-master` / SVG 真源，先用 `ppt-page-contract/scripts/contract_to_ppt_master_spec_lock.mjs` 把 `resolved-page-design-contract.json` 编译为项目目录下的 `spec_lock.md`，再进入 SVG Executor；不得让 `ppt-master` 直接从审美诊断或整页 PNG 自行解释页面。
   完整制作或 3 页以上任务必须先满足“产物闸门”。

11. **验收**
   检查：每页是否一页一观点、3 秒能否看出重点、图表是否服务标题、标注是否有效、是否有无意义装饰、是否仍可编辑。
   完成 PPTX 装配和预览图后，必须再次读取并执行 `Claude Design审美工作流` 做最终复核。
   最终复核至少检查：
   - 是否仍能用一句话解释整套视觉决策。
   - 是否有连续模板化页面：大圆角浅色卡片、普通柱图、普通时间线、三列 KPI 卡、左图右表、底部万能结论条。
   - 高密度页面是否有明确的 panel hierarchy、标题层级和注释层级，而不是把内容平均摊平。
   - imagegen 是否真正服务关键页面，而不是只装饰封面。
   - 每页是否有独立视觉机制，且不牺牲商业信息可编辑性。
   - 关键页是否达到 3 秒判断。
   最终复核必须写入 `claude-design-final-audit.md`；如发现关键失败页，返工后重新生成、重新截图、重新复核。

## 输出模式

### 只要工作流 / 方案

输出：

- Claude Design brief
- route-decision
- 视觉方向矩阵
- 审美总纲
- 内容结构
- imagegen 资产清单
- 版式审稿清单
- PPTX 装配建议

### 要开始制作 PPT

输出并执行：

- Claude Design brief
- route-decision
- StoryLine 和页面清单
- 每页页面任务
- 视觉方向矩阵
- page-design-contract.md / page-design-contract.json
- imagegen prompts
- resolved-page-design-contract.json
- editable-pptx-input.json
- spec_lock.md（仅当走 ppt-master / SVG 真源）
- 验证计划

### 要先做视觉探索

先用 Claude Design 固定 `route-decision`，生成 3-5 个方向，再用 imagegen 生成对应主视觉或关键资产。
不要在没选定视觉方向前直接装配整套 PPT。

## imagegen Prompt 骨架

```text
Use case: productivity-visual
Asset type: <PPT cover visual / section background / concept illustration / product mockup>
Primary request: <要生成的画面>
Scene/backdrop: <环境或背景>
Subject: <主体>
Style/medium: <摄影 / 插画 / 3D / 抽象质感>
Composition/framing: <横版 16:9 / 留出标题区 / 居中 / 左侧留白>
Lighting/mood: <光线与情绪>
Color palette: <遵守 Claude Design brief 的色彩约束>
Text (verbatim): "<只有确实需要时才放少量文字>"
Constraints: <不能影响 PPT 可编辑性的约束>
Avoid: 无意义渐变、模板感、AI 味、乱码文字、水印、复杂中文段落、不可读图表
```

## 质量标准

- 先导演，后画图，再装配。
- 每个视觉选择都必须回到体验目标和强约束。
- imagegen 产物必须能解释为什么服务这一页，而不是只因为好看。
- PPT 最终必须可改；商业信息不能被烘焙进图片。
- 如果生成图不贴页面任务，重写 prompt，而不是迁就图片。
