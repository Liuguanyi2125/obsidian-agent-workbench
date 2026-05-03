# PPT Skill Router

Use this reference when `自由的晶体` needs to recommend installed skills for a PPT task.

## Decision Table

### 自由的晶体子 skill

| User intent | Primary skill | Notes |
|---|---|---|
| 商业PPT底层判断、顾问式资料、认知三层、道法术、解释力 | `晶体-顾问思维` | 判断资料是否服务商业判断，而不是只服务形式美化。 |
| 问题定义、深度提问、SCQA、StoryLine、Executive Summary、故事板 | `晶体-结构化表达` | 先把表达结构打清楚，再进入单页和视觉。 |
| 观点驱动、一页一观点、页面标题、版式、表格化布局、留白、对齐、信息密度、高密度信息页 | `晶体-单页版式` | 诊断和构建单页 PPT 的主力子 skill。 |
| 图表、数据图、题图匹配、最少墨迹、坐标轴、think-cell | `晶体-图表表达` | 先判断图表是否服务观点，再考虑图表类型和工具。 |
| 图示、流程图、层级图、矩阵图、韦恩图、因式分解图 | `晶体-图示模型` | 负责模型和关系表达；需要产物时再接 drawio/excalidraw。 |
| 配色、文字精简、断舍替、字体层级、商务审美 | `晶体-文字配色` | 处理文字和视觉规范，不做装饰型审美建议。 |
| 20分钟工作流、快捷键、表格商务化、PPT资源、AI制作PPT | `晶体-工具效率` | 处理交付流程、工具和复用资产。 |
| 学习路线、迁移思维、练习反馈、知识复用、身体开关 | `晶体-学习系统` | 把自由的晶体知识转成长期练习系统。 |

### 产物型外部 skill

| User intent | Primary skill | Use with | Notes |
|---|---|---|---|
| Create or edit an actual PowerPoint deck | `PowerPoint` | `自由的晶体` first for knowledge grounding | Use when the output must be `.pptx`, slide deck, presentation, or editable slides. |
| Decide what chart fits the data | `chart-picker` | `自由的晶体` for chart principles | Returns one chart recommendation; does not draw or code. |
| Generate ECharts code | `echarts-chart` | `chart-picker` first if chart type is unclear | Best when final artifact is ECharts option/code. |
| Generate AntV G2 code | `antv-g2-chart` | `chart-picker` first if chart type is unclear | Use for G2 v5-specific implementation. |
| Generate portable interactive chart spec | `charting-vega-lite` | `chart-picker` first if chart type is unclear | Use for Vega-Lite JSON/spec-driven visualization. |
| Generate chart image by API | `chart-visualization` | `chart-picker` if chart type is unclear | Use when the user wants an image quickly, not code. |
| Work with pivot/cross/multidimensional tables | `antv-s2-expert` | none | Priority trigger for `交叉表`, `透视表`, `明细表`, `S2`, `@antv/s2`. |
| Explain or draw a process/model/framework diagram | `drawio-skill` | `自由的晶体` for PPT framing | Best for editable diagrams exported as PNG/SVG/PDF. |
| Work on a live hand-drawn diagram canvas | `excalidraw-skill` | `drawio-skill` only if conversion/export needed | Requires Excalidraw canvas server. |
| Turn structured knowledge into an infographic | `infographic-creator` | `自由的晶体` for source material | Good for visual summaries, concept maps, and one-page knowledge compression. |
| Implement a Figma design into code | `figma` + `figma-implement-design` | `figma-use` only for Figma write/programmatic actions | Use when a Figma URL/node is provided and output is code. |
| Create/update a Figma screen | `figma-generate-design` + `figma-use` | `自由的晶体` for PPT/layout logic if relevant | Use when output is a Figma screen, not code. |
| Build web/app prototype for a slide-like idea | `frontend-skill` or `ui-ux-pro-max` | chart/diagram skills as needed | Use when deliverable is UI, not PPT. |

## Retrieval Heuristics

Map PPT problem terms to 自由的晶体 collections:

| Problem terms | Search collections first |
|---|---|
| 图表, 数据图, 坐标轴, 题图匹配, 最少墨迹, 望文生图 | `PPT图表篇`, `PPT实战篇`, `think-cell篇` |
| 配色, 颜色, 商务感, 克制, 专业感 | `PPT颜色篇`, `PPT版式篇` |
| 版式, 模板, 页面结构, 对齐, 信息层级, 高密度信息页, 多模块并置 | `PPT版式篇`, `PPT思维篇`, `PPT实战篇` |
| 故事线, 大纲, Executive summary, 汇报逻辑 | `PPT故事线篇`, `PPT思维篇`, `100个顾问式思维锦囊` |
| 图示, 模型, 流程图, 层级图, 矩阵图, 韦恩图 | `主题/自由的晶体/图示结构案例库.md`, `PPT图示篇`, `drawio-skill`, `excalidraw-skill` |
| 技巧, 快捷键, 表格, 网格, 螺旋图 | `PPT技巧篇`, `PPT文字篇` |
| 咨询风格, 顾问式, 实战改稿 | `PPT实战篇`, `行业黑课技术`, `商业PPT制作与演示篇` |
| AI 做 PPT, 思考模型, 提问, 框架 | `100个顾问式思维锦囊`, `PPT思维篇` |

## Recommended Output Format

When routing skills, output a compact execution plan:

```text
建议调用：
1. 自由的晶体：检索/读取 ...
2. chart-picker：先判定图表类型 ...
3. echarts-chart：如果要落成 ECharts 代码 ...

不建议调用：
- PowerPoint：当前还不是生成 deck 阶段。
```

Avoid listing every related skill. Recommend only the skills that change the next action.
