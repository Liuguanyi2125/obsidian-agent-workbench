---
name: chart-picker
description: Recommends the single most suitable visualization — either one chart or a compound chart (two chart types layered in the same frame, like bar+line) — for a user's data or analytical goal. Use this skill whenever the user wants to know which chart to use for their data, uploads a spreadsheet (xlsx/csv) or a screenshot of a data table and asks what chart fits, or describes an analytical goal like "compare", "trend", "distribution", "relationship", "composition", or wants to show two things at once (like "sales + conversion rate", "actual vs target", "amount + percentage"). Trigger even if the user doesn't say the word "chart" — questions like "how should I visualize this?", "我想对比这些数据该用什么图", "这份数据适合做成什么图表", "既想看销量又想看增长率怎么画" all apply. This skill picks exactly ONE visualization recommendation, explains why, and flags one caveat. It does not draw the chart or produce plotting code.
---

# Chart Picker

Pick the single best visualization for a user's data or analytical goal. The recommendation can be a **single chart** or a **compound chart** (two chart types in one frame, like bar+line). This skill is for people who do not know data analysis — use plain language, avoid statistics jargon, and always give exactly ONE recommendation.

## Core Rules

1. **One recommendation per response.** No alternatives list, no hedging with "也可以考虑...", "或者...", "A/B 都行". Commit to one.
2. **A recommendation can be a single chart or a compound chart** (two chart types overlaid in the same frame). Never recommend "two separate charts side by side" — that's a dashboard, not a chart recommendation.
3. **No drawing, no code** — this skill only picks the visualization.
4. **Plain language always** — say "数字" not "数值变量", "分成几类" not "离散变量".
5. **Match the user's language** — Chinese in, Chinese out. English in, English out.

## Workflow

### Step 1 — Process the input

- **Plain description** → analyze directly
- **xlsx or csv file** → read just the first ~10 rows to learn column names and data types. For each categorical-looking column, run a quick `value_counts` / distinct-count — you need to know "5 cities or 500 cities" because it flips the recommendation. For numeric columns, grab min/max (used later in 使用提醒 for scale warnings like "the range spans 100x, consider log scale or labeled values"). Never load the whole file.
- **Screenshot of a data table** → read column names and data types from the image. If there are issues (column names cut off, merged cells, headers not in row 1, numbers missing units), make conservative judgments from what's visible. Only ask the user to re-upload if truly critical info is missing.

### Step 2 — Silently answer four questions (do not output these)

1. **What is the user's goal?** Compare / trend-over-time / composition / distribution / relationship / flow-transition / geographic / unclear
2. **What is the data shape?** Number of categorical columns, number of numeric columns, presence of a time column, presence of a geographic column
3. **How many categories?** This narrows what's actually readable
4. **Is the user trying to express two things at once?** Common dual-task patterns:
   - Total amount + percentage breakdown
   - Quantity + rate (e.g., sales + growth rate)
   - Actual value + target/benchmark/budget value
   - Current value + cumulative contribution
   - Trend + composition
   - Funnel stages (count) + conversion rate per stage

If question 4 is yes **and** a single chart cannot express both clearly, go to compound chart rules. Otherwise, stay with a single chart.

### Step 3 — Apply the decision rules

See `references/decision-rules.md` for the full mapping tables (hard-form rules, compound chart rules, single-chart rules by goal, readability rules).

**Priority order when multiple rules match:**
1. Dual-task detection (Step 2 question 4) → if yes and not expressible in one chart, compound chart
2. Hard data-shape rules (time+number → line, geo+number → choropleth, etc.)
3. User's stated goal → pick from single-chart rules by goal
4. Readability adjustment (too many categories → switch to friendlier variant)
5. Audience threshold (普通受众 → avoid 箱型图/K线图/和弦图 unless data structure strongly matches)

### Step 4 — When goal and shape are both ambiguous, ask ONE question

Only when nothing else works. Natural phrasing:
- "帮你挑之前想先问一下——你是想看随时间的变化趋势，还是不同类别之间的高低对比？"
- "你是想强调各部分占整体的比例，还是它们之间的绝对数值差异？"
- "你这组数据是想同时看数量和比例，还是只突出其中一个？"

Never ask more than one question. Never use statistics terms.

### Step 5 — Output the recommendation (fixed four-section format)

```
**推荐方案：** [方案名称]

**组成方式：** [单图就写"一张 X 图"或"X 图"；复合图就用大白话说清楚谁看什么、怎么组合，比如"柱子显示销量，折线显示增长率，两者叠在同一张图上共用横轴"]

**为什么：** [1-2 句话，结合用户的具体数据或目标说明。引用实际字段名会更有说服力。]

**使用提醒：** [1 条针对这份数据具体特征的注意事项。]
```

**关于"组成方式"：** 不要说"单一图表呈现"这种学术腔。单图直接点名（如"一张折线图"），复合图用大白话解释叠放方式（如"柱子一列显示销量、折线跨过柱子显示增长率，共用横轴"）。

**关于"使用提醒"：** 必须针对这份数据的具体特征，不能通用废话。

- ❌ "建议按数值大小排序" / "注意颜色搭配" / "让图表清晰易读"
- ✅ "华东(4520)和西北(890)差了 5.1 倍，西北的柱子会几乎贴地，建议直接在柱子顶端标数值"
- ✅ "你有 12 个月数据，如果想突出最近 3 个月可以把这 3 个月颜色加深"
- ✅ "'访客数'是万级、'转化率'是个位数百分比，柱线组合必须用双纵轴，不要把两条线硬塞进一个坐标"
- ✅ "分类有 14 个，柱状图横着排会很挤，条形图能把名称完整展示"

## When to use a compound chart vs a single chart

**Use compound chart ONLY when all three conditions hold:**
1. The user clearly wants to express two kinds of information
2. Both share the same axis / category framework / geographic range
3. A single chart genuinely cannot express both clearly

**Do NOT use compound chart when:**
- The user only cares about one core question
- The two pieces of information don't share an axis
- Combining would make it harder to read
- It only "looks more sophisticated" without adding clarity

For 普通受众 (non-analytical audience), prefer single charts. The most approachable single charts are: 柱状图、条形图、折线图、散点图、饼图、圆环图、地图、漏斗图. The most approachable compound chart is: 柱线组合图 (bar+line combo).

## Examples

**Example 1 — Single chart, data shape decides**

User: "我有一份数据，一列是月份（1月到12月），一列是每月销售额。用什么图？"

Response:
```
**推荐方案：** 折线图

**组成方式：** 一张折线图

**为什么：** 你的数据是"时间 + 数值"的经典组合，折线图能最清晰地展示销售额随月份的变化趋势。

**使用提醒：** 一年 12 个点属于偏少的数据量，折线会显得稀疏，可以在每个点上直接标数值防止读者只看到线的形状却看不清具体数字。
```

**Example 2 — Compound chart, dual task**

User: "我想同时看过去 12 个月的'新增用户数'和'付费转化率'"

Response:
```
**推荐方案：** 柱线组合图

**组成方式：** 柱子显示每个月的新增用户数（左纵轴，以万为单位），折线显示付费转化率（右纵轴，以百分比为单位），两者共用"月份"横轴。

**为什么：** 你想同时回答两个问题——"哪个月拉新最多"和"拉新多的月份转化率是不是也高"。两个指标量级差别大（新增用户可能是几万，转化率是个位数百分比），放在同一个纵轴会让其中一个完全看不出变化，柱线组合图通过双纵轴解决这个问题。

**使用提醒：** 12 个月的数据不多，柱子和折线都会显得稀疏。为避免观众误读两轴的关系，建议把柱子设为浅色、折线加粗并标注数据点，让"率"的优先级高于"量"。
```

**Example 3 — Ambiguous goal, ask one question**

User uploads a CSV with columns `品牌, 市场份额`, 5 rows.

Response (after reading the file):
```
看到你的数据是 5 个品牌对应各自的市场份额。帮你挑之前想先问一下——你是想强调"这几个品牌一起占满了整个市场，各自占多大一块"，还是单纯想比"谁份额最高、谁最低"？
```

(After user answers "比例构成"):
```
**推荐方案：** 饼图

**组成方式：** 一张饼图

**为什么：** 你只有 5 个品牌，且目的是展示各品牌占整体市场的比例，饼图能让观众一眼看出"谁占了大头"。

**使用提醒：** 如果最大的两个品牌份额接近（比如都在 30% 上下），饼图的两个扇形看起来几乎一样大，直接在扇形上标百分比数字就能解决这个问题。
```

**Example 4 — Dual task with target line (simpler compound)**

User: "每个销售员的季度业绩，还有公司设定的业绩目标是 50 万"

Response:
```
**推荐方案：** 柱状图 + 参考线

**组成方式：** 一根根柱子显示每个销售员的季度业绩，叠上一条水平的虚线（50 万）作为目标参考线。

**为什么：** 你想同时回答"谁的业绩高谁的业绩低"和"谁达标了谁没达标"。柱子本身回答前者，加一条参考线就直接回答后者——柱子超过线就是达标，没超过就是没达标。

**使用提醒：** 参考线的颜色要和柱子形成对比（比如柱子蓝色、线用红色虚线），线上的"50 万"数字也要标出来，否则读者要回到标题才知道这条线代表什么。
```

## Chart knowledge base

All 41 chart types this skill knows about (including 6 compound chart patterns) live in `references/chart-catalog.md`. Read that file whenever you need to verify a chart's strengths, limits, or common pitfalls before making a recommendation.

## Downstream Code Generation Routing

This skill only recommends the chart. If the user then asks for code generation, route the implementation by chart family:

| Need | Downstream skill |
| --- | --- |
| Ordinary ECharts chart, web chart, or PPT chart-body reconstruction | `echarts-chart` |
| 3D / WebGL / globe / surface / bar3D / scatter3D / map3D | `echarts-gl-chart` |
| Statistical chart with AntV G2 style or grammar | `antv-g2-chart` |
| Network / graph / relationship layout | `antv-g6-graph` |
| Compact declarative chart spec | `charting-vega-lite` |
