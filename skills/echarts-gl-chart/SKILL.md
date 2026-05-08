---
name: echarts-gl-chart
description: |
  ECharts GL 三维图表生成技能。当用户需要 globe、bar3D、surface、scatter3D、map3D、geo3D、WebGL 或明确要求 ECharts GL 时触发。
  触发词：ECharts GL、echarts-gl、3D 图表、三维图表、globe、bar3D、surface、scatter3D、map3D、WebGL
---

# ECharts GL 图表生成技能

## 使用前提

ECharts GL 依赖 `echarts-gl`、浏览器 WebGL 能力，以及很多官方示例的外部资产。默认假设运行环境可以联网，或已经镜像 `https://echarts.apache.org/examples` 下的官方资产。

## quick-start 官方示例

优先从这 3 个已确认存在的官方示例起步：

- `globe-echarts-gl-hello-world`：globe 入门。
- `bar3d-dataset`：bar3D + dataset。
- `simple-surface`：surface 基础曲面。

读取 `references/official-examples/index.json` 找到对应 `runtimePath`，再按用户数据改写 `option`。

## 官方示例库

- 轻量索引：`references/official-examples/index.json`
- 分类清单：`references/official-examples/manifest/<category>.json`
- 可读导航：`references/official-examples/index.md`
- 原始代码：`references/official-examples/source/`
- 转译 runtime：`references/official-examples/runtime/`

所有索引里的路径都相对 `references/official-examples/`。

## 输出规范

- 完整 HTML 必须同时加载 `echarts` 和 `echarts-gl`。
- 对 globe / map3D / lines3D 等联网示例，提示外部资产、贴图、地理数据和 CORS 风险。
- 如果用户只要商业报告里的普通二维图，不使用本 skill，改走 `echarts-chart`。
