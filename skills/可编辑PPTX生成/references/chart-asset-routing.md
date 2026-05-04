# 图表页 / Figure Plate 路由

这个 reference 固化一条约定：当页面的核心信息由数据可视化承担时，不把 chart body 拆成很多小 shape / text，而是先生成图表 HTML，再渲染成 PNG 作为单个图层进入 PPTX。

## 适用页面

- 散点图、森林图、组合图、气泡图、瀑布图、关系图、桑基图等
- 论文风多面板 figure plate
- 咨询图板、经营分析图、带大量标注的 data-viz 页面
- 一张 PNG 里虽然元素很多，但主信息显然是图表本体的页面

## 路由

1. 先判断页面是不是 chart page，而不是普通截图页。
2. 如果图表类型不明确，先用 `chart-picker` 选出唯一推荐图形。
3. 如果需要图表代码或 option，再用 `echarts-chart` 生成 ECharts / HTML。
4. 用 headless Chromium 打开 HTML，等待图表渲染完成，再截图为 PNG。
5. 在 PPTX 中，chart body 用单个 `image` 资产；标题、结论、来源、页脚继续用原生 text / shape。

## 页面契约字段

- `chartIntent`
- `dataSource`
- `chartType`
- `chartToolRole: prototype`
- `renderMode: echarts-png`
- `editablePolicy: chart as PNG, title/annotation/source as PPT native text`
- `html`
- `png`
- `data`
- `chart-manifest`

## Fallback 规则

- 如果没有数据或图表 option，只能把 chart body 当作位图资产嵌入，不做细碎拆层。
- `png-rebuild` 只用于非图表 PNG，例如普通截图、海报、混合视觉、照片页。
- 这条路由的目标是 chart body 保真，不是把图表像素重新解释成 native chart。

## 最小示例

```json
{
  "slideId": "s03",
  "title": "新增收入的来源已经从规模扩张转向高价值客户深耕",
  "chartIntent": "展示各客群对季度新增 ARR 的贡献结构，以及总新增收入的走势。",
  "dataSource": "fake-customer-growth-source.json",
  "chartType": "ECharts stacked-bar + total line",
  "chartToolRole": "prototype",
  "renderMode": "echarts-png",
  "editablePolicy": "chart as PNG, title/annotation/source as PPT native text",
  "html": "charts/s03-revenue-contribution.html",
  "png": "charts/s03-revenue-contribution.png",
  "data": "data/s03-revenue-contribution.json"
}
```
