# Animated Chart Selection

Use this reference before animating charts in PPTX or Remotion when the chart type is not already fixed. It condenses chart-picker's selection rules into animation-specific guidance.

## First Decide the Chart

Pick exactly one visualization: either one chart or one compound chart in the same frame. Do not recommend side-by-side dashboards as the default.

Priority order:

1. **Dual task**: If the user wants to show two things at once and they share the same categories/time axis, choose a compound chart.
2. **Hard data shape**: Time + number usually means line; category + number usually means bar/horizontal bar; two numbers usually means scatter; geography + number usually means map.
3. **User goal**: compare, trend, composition, distribution, relationship, flow, geography.
4. **Readability**: too many categories or long names push column charts toward horizontal bar charts.
5. **Audience**: for normal audiences, prefer bar, horizontal bar, line, scatter, pie/donut, map, funnel, bar+line, or bar+reference line.

Ask one plain-language question only when goal and shape are both ambiguous.

## Chart Type to Animation Primitive

| Chart job | Typical chart | Preferred animation |
|---|---|---|
| Compare categories | Column/bar chart | Grow from baseline. Vertical bars use bottom-up height growth; horizontal bars grow left-to-right. |
| Compare many/long categories | Horizontal bar chart | Sort if helpful; reveal bars top-to-bottom with width growth. |
| Compare with target | Bar + reference line | Show target/reference line first or after axes, then grow bars against it. |
| Trend over time | Line chart | Draw line from left to right; reveal point labels after the segment reaches them. |
| Amount + rate | Bar + line combo | Grow bars first for amount; draw rate line second. Keep axes visually distinct. |
| Actual vs target over time | Dual line chart | Draw baseline/target first, then actual; highlight gaps after both are visible. |
| Composition | Pie/donut/stacked chart | Reveal segments in logical order; avoid random slice spinning. Keep total context stable. |
| Total + composition over time | Stacked bar/area | Build total shape first if total matters, then reveal segments; avoid making non-baseline segments look directly comparable. |
| Distribution | Histogram/box plot | Build bins from baseline or reveal distribution as a whole, then highlight outliers/range. |
| Relationship | Scatter/bubble | Plot points by group or sequence; animate bubble size only if size is part of the message. |
| Flow/conversion | Funnel/Sankey | Reveal in process order; annotate conversion/drop-off after each step. |
| Geography | Choropleth/bubble map | Fade regions/points in, then highlight rank/outlier; do not animate map position unless geography is the story. |

## Rules From Chart-Picker Worth Preserving

- One chart recommendation per task. Avoid "also consider" lists when deciding the visual.
- Use compound charts only when the user truly has two questions and both share the same frame.
- For normal audiences, do not pick complex forms just to look advanced.
- Never let animation compensate for a wrong chart. If the chart type does not match the analytical goal, change the chart first.

## Common Dual-Task Patterns

- Quantity + rate: bar + line.
- Actual + target by category: bar + reference line.
- Actual + planned over time: dual line.
- Category value + cumulative percentage: Pareto chart.
- Funnel stage count + conversion: funnel + conversion labels.
- Geographic value + precise ranking: choropleth + side ranking bars.
