---
name: echarts-chart
description: |
  ECharts 图表生成技能。当用户需要生成数据可视化图表、柱状图、折线图、饼图、组合图表，或明确要求使用 ECharts / Apache ECharts 示例时触发。
  触发词：图表、画图、可视化、echarts、柱状图、折线图、饼图、双Y轴、数据展示
---

# ECharts 图表生成技能

## 使用原则

用 ECharts 生成可直接运行的图表 HTML / JS。优先产出清晰、可复用的 `option`，再根据需要补完整 HTML。

## 三档检索流程

1. **quick-start**：常见商业图优先使用 `references/chart-templates.md` 里的 6 个手写模板，适合柱状图、折线图、饼图、散点图、雷达图、柱线组合图。
2. **离线 official examples**：复杂图形或用户点名某类图时，先查 `references/official-examples/index.json`，优先选择 `offlineRunnable: true` 的示例，再读取对应 `runtimePath` 或 `manifestPath`。
3. **联网 official examples**：用户接受联网或需要 map / graph / sankey / tree / treemap / custom 等依赖外部资产的示例时，再放开 `requiresExternalAsset: true`，并提示外部资产和 CORS 风险。

## 官方示例库

- 轻量索引：`references/official-examples/index.json`
- 分类清单：`references/official-examples/manifest/<category>.json`
- 可读导航：`references/official-examples/index.md`
- 原始代码：`references/official-examples/source/`
- 转译 runtime：`references/official-examples/runtime/`

所有索引里的路径都相对 `references/official-examples/`。

## 输出规范

- 如果用户要完整页面，输出包含容器、依赖和 `echarts.init` 的 HTML。
- 如果用户在现有工程中使用，只输出 `option` 和必要的依赖说明。
- 生成可分发 HTML 时，先判断交付场景：
  - **联网轻量版**：HTML 可用 CDN 加载 `echarts.min.js`，文件最小，但离线不可保证。
  - **文件夹离线版**：多个 HTML 共用 `assets/echarts.min.js`；交付时必须把整个输出文件夹一起发走，适合一组图表统一交付。
  - **独立单文件版**：把 `echarts.min.js` 内联进 HTML，不依赖 `assets/`、CDN 或兄弟目录；代价是每个 HTML 增加约 1 MB。
- **默认规则**：所有“单独存在的单图 HTML”（例如 `charts/northport.html`、`charts/sales-q1.html`）默认必须使用独立单文件版，保证这个 HTML 被单独发送到第三台设备、断网打开时仍能正常运行。
- 只有在用户明确要求“文件更小”“整包发送”“共用 assets”“CDN 版”或“嵌入现有工程”时，才改用文件夹离线版、联网轻量版或只输出 `option`。
- 总览页、索引页或看板页可以按交付目标选择文件夹离线版或独立单文件版；但它不能替代每个单图 HTML 的独立离线能力。
- 生成 `manifest.json` 时记录依赖模式，例如 `dependencyMode: "cdn" | "shared-local" | "standalone-inline"`。
- 对联网 official examples，保留示例自带的 `ROOT_PATH`；如 runtime banner 标记 `ROOT_PATH injected: true`，说明脚本已注入官方示例资产根路径。
- 不把官方示例的数据资产内联进答案，除非用户明确要求做离线改写。
- 对依赖外部数据、图片、地图或第三方脚本的 official examples，仅内联 `echarts.min.js` 不等于完全离线；必须同时内联或镜像这些外部资产，才能承诺第三台设备离线可打开。

## 参考文档

- [常用图表模板](./references/chart-templates.md)
- [配置项说明](./references/config-guide.md)
- [官方示例索引](./references/official-examples/index.md)
