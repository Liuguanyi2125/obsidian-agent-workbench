#!/usr/bin/env node

import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const bundledNodeModules = path.join(
  os.homedir(),
  ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules",
);

function loadModule(name) {
  try {
    return require(name);
  } catch {
    return require(path.join(process.env.CODEX_NODE_MODULES || bundledNodeModules, name));
  }
}

const PptxGenJS = loadModule("pptxgenjs");
const JSZip = loadModule("jszip");
const { chromium } = loadModule("playwright");

const repoRoot = "/Users/fangyuan/Documents/New project";
const outDir = path.join(repoRoot, "outputs/pptx/chart-production-demo");
const dirs = {
  charts: path.join(outDir, "charts"),
  data: path.join(outDir, "data"),
  docs: path.join(outDir, "docs"),
  vendor: path.join(outDir, "vendor"),
  preview: path.join(outDir, "preview"),
};
const echartsSource = path.join(repoRoot, ".chart-render/node_modules/echarts/dist/echarts.min.js");
const echartsVendor = path.join(dirs.vendor, "echarts.min.js");
const deckPath = path.join(outDir, "customer-growth-diagnosis-demo.pptx");
const manifestPath = path.join(outDir, "chart-manifest.json");
const buildReportPath = path.join(outDir, "build-report.json");

const theme = {
  bg: "F7F8F3",
  ink: "18202A",
  muted: "667085",
  line: "D7DCCF",
  navy: "1D4E89",
  teal: "2A9D8F",
  green: "6FAF7C",
  coral: "E76F51",
  amber: "F2B84B",
  lilac: "7B61FF",
  white: "FFFFFF",
};

const slideW = 13.333;
const slideH = 7.5;

const revenueData = {
  unit: "百万元 ARR",
  quarters: ["2025Q1", "2025Q2", "2025Q3", "2025Q4"],
  series: [
    { name: "高端客户", values: [18, 24, 34, 46] },
    { name: "核心客户", values: [21, 23, 22, 19] },
    { name: "长尾客户", values: [14, 12, 9, 6] },
  ],
  total: [53, 59, 65, 71],
};

const bubbleData = {
  unit: {
    x: "可开发年收入潜力（百万元）",
    y: "当前渗透率（%）",
    size: "重点客户数",
  },
  segments: [
    { name: "制造业冠军客户", potential: 82, penetration: 24, accounts: 36, group: "focus" },
    { name: "连锁医疗集团", potential: 74, penetration: 31, accounts: 28, group: "focus" },
    { name: "区域零售龙头", potential: 58, penetration: 42, accounts: 22, group: "watch" },
    { name: "本地政企项目", potential: 46, penetration: 68, accounts: 18, group: "defend" },
    { name: "中小服务商", potential: 31, penetration: 53, accounts: 40, group: "efficiency" },
    { name: "教育培训机构", potential: 26, penetration: 29, accounts: 33, group: "nurture" },
  ],
};

const pageContracts = [
  {
    slideId: "s01",
    title: "华东高端服务业务增长诊断",
    pageClaim: "增长不是缺机会，而是机会集中在少数高价值客群。",
    visualMechanism: "封面用三项关键数字建立业务诊断语境，不使用位图主视觉。",
    chartToolRole: "none",
    editablePolicy: "all native text/shape",
  },
  {
    slideId: "s02",
    title: "诊断结论：收入继续增长，但增长结构正在变窄",
    pageClaim: "高端客户拉动增长，核心和长尾客户贡献开始收缩。",
    visualMechanism: "三条信号 + 一个判断，帮助读者先建立商业结论。",
    chartToolRole: "none",
    editablePolicy: "all native text/shape",
  },
  {
    slideId: "s03",
    title: "新增收入的来源已经从规模扩张转向高价值客户深耕",
    pageClaim: "2025Q4 高端客户贡献 65% 的新增 ARR，是唯一持续扩大来源。",
    chartIntent: "展示各客群对季度新增 ARR 的贡献结构，以及总新增收入的走势。",
    dataSource: "fake-customer-growth-source.json",
    chartType: "ECharts stacked-bar + total line",
    chartToolRole: "prototype",
    renderMode: "echarts-png",
    editablePolicy: "chart as PNG, title/annotation/source as PPT native text",
    html: "charts/s03-revenue-contribution.html",
    png: "charts/s03-revenue-contribution.png",
    data: "data/s03-revenue-contribution.json",
  },
  {
    slideId: "s04",
    title: "下阶段优先级：高潜力低渗透客群，而不是继续追长尾数量",
    pageClaim: "制造业冠军客户和连锁医疗集团同时具备高潜力、低渗透、可规模化切入。",
    chartIntent: "用气泡象限表达客群的潜力、当前渗透率和客户数。",
    dataSource: "fake-customer-growth-source.json",
    chartType: "ECharts bubble scatter with quadrant markArea",
    chartToolRole: "prototype",
    renderMode: "echarts-png",
    editablePolicy: "chart as PNG, title/annotation/source as PPT native text",
    html: "charts/s04-segment-bubble.html",
    png: "charts/s04-segment-bubble.png",
    data: "data/s04-segment-bubble.json",
  },
  {
    slideId: "s05",
    title: "90 天行动路线：把资源从泛触达转向两类高价值客群",
    pageClaim: "先用清单化打法验证高价值客群，再决定是否扩展到长尾自动化。",
    visualMechanism: "三阶段路线图，使用 PPT 原生 shape，保留可编辑性。",
    chartToolRole: "none",
    editablePolicy: "native text/shape roadmap",
  },
];

async function ensureDirs() {
  await Promise.all(Object.values(dirs).map((dir) => fs.mkdir(dir, { recursive: true })));
  await fs.copyFile(echartsSource, echartsVendor);
}

async function writeJson(filePath, value) {
  await fs.writeFile(filePath, `${JSON.stringify(value, null, 2)}\n`, "utf8");
}

function rel(filePath) {
  return path.relative(outDir, filePath).replaceAll(path.sep, "/");
}

function jsonScript(value) {
  return JSON.stringify(value, null, 2).replaceAll("</script>", "<\\/script>");
}

function revenueOption() {
  return {
    backgroundColor: "#FFFFFF",
    color: ["#1D4E89", "#2A9D8F", "#D0D5DD", "#E76F51"],
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    legend: {
      top: 12,
      right: 26,
      itemWidth: 12,
      itemHeight: 8,
      textStyle: { color: "#475467", fontSize: 12 },
    },
    grid: { left: 72, right: 46, top: 72, bottom: 58 },
    xAxis: {
      type: "category",
      data: revenueData.quarters,
      axisLine: { lineStyle: { color: "#D0D5DD" } },
      axisTick: { show: false },
      axisLabel: { color: "#475467", fontSize: 12 },
    },
    yAxis: {
      type: "value",
      name: "新增 ARR（百万元）",
      max: 80,
      splitLine: { lineStyle: { color: "#EEF1F4" } },
      axisLabel: { color: "#667085" },
      nameTextStyle: { color: "#667085", padding: [0, 0, 8, 0] },
    },
    series: [
      ...revenueData.series.map((item) => ({
        name: item.name,
        type: "bar",
        stack: "new-arr",
        barWidth: 46,
        data: item.values,
        emphasis: { focus: "series" },
      })),
      {
        name: "总新增收入",
        type: "line",
        data: revenueData.total,
        smooth: true,
        symbol: "circle",
        symbolSize: 8,
        lineStyle: { width: 3, color: "#E76F51" },
        itemStyle: { color: "#E76F51" },
        label: {
          show: true,
          position: "top",
          color: "#E76F51",
          fontSize: 12,
          formatter: "{c}",
        },
      },
    ],
  };
}

function bubbleOption() {
  const colors = {
    focus: "#E76F51",
    watch: "#F2B84B",
    defend: "#2A9D8F",
    efficiency: "#98A2B3",
    nurture: "#7B61FF",
  };
  return {
    backgroundColor: "#FFFFFF",
    grid: { left: 76, right: 44, top: 42, bottom: 76 },
    tooltip: {
      trigger: "item",
      formatter: "{b}<br/>潜力：{@[0]} 百万<br/>渗透率：{@[1]}%<br/>重点客户数：{@[2]}",
    },
    xAxis: {
      type: "value",
      name: bubbleData.unit.x,
      min: 20,
      max: 90,
      nameLocation: "middle",
      nameGap: 42,
      splitLine: { lineStyle: { color: "#EEF1F4" } },
      axisLine: { lineStyle: { color: "#D0D5DD" } },
      axisLabel: { color: "#667085" },
      nameTextStyle: { color: "#667085" },
    },
    yAxis: {
      type: "value",
      name: bubbleData.unit.y,
      min: 15,
      max: 75,
      splitLine: { lineStyle: { color: "#EEF1F4" } },
      axisLine: { lineStyle: { color: "#D0D5DD" } },
      axisLabel: { color: "#667085", formatter: "{value}%" },
      nameTextStyle: { color: "#667085", padding: [0, 0, 8, 0] },
    },
    series: [
      {
        type: "scatter",
        data: bubbleData.segments.map((item) => ({
          name: item.name,
          value: [item.potential, item.penetration, item.accounts],
          symbolSize: Math.max(22, Math.round(Math.sqrt(item.accounts) * 6.5)),
          itemStyle: {
            color: colors[item.group],
            opacity: item.group === "focus" ? 0.88 : 0.68,
            borderColor: "#FFFFFF",
            borderWidth: 2,
          },
          label: {
            show: true,
            formatter: "{b}",
            position: item.group === "focus" ? "right" : "top",
            color: item.group === "focus" ? "#18202A" : "#667085",
            fontSize: item.group === "focus" ? 12 : 10,
          },
        })),
        markArea: {
          silent: true,
          itemStyle: { color: "rgba(231,111,81,0.08)" },
          label: { show: true, color: "#E76F51", fontSize: 12, position: "insideTop" },
          data: [[{ name: "优先攻坚区", xAxis: 55, yAxis: 15 }, { xAxis: 90, yAxis: 45 }]],
        },
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { color: "#98A2B3", type: "dashed", width: 1 },
          label: { color: "#667085", fontSize: 11 },
          data: [{ xAxis: 55, name: "潜力阈值" }, { yAxis: 45, name: "渗透阈值" }],
        },
      },
    ],
  };
}

function chartHtml({ slideId, title, pageClaim, option, data, contract }) {
  return `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>${title}</title>
  <!--
    chart-slide-contract
    slideId: ${slideId}
    pageClaim: ${pageClaim}
    renderMode: echarts-png
    editablePolicy: chart as PNG; title, annotation, source and layout remain PPT native objects.
  -->
  <style>
    html, body {
      margin: 0;
      width: 100%;
      height: 100%;
      overflow: hidden;
      background: #ffffff;
      font-family: "PingFang SC", "Microsoft YaHei", Arial, sans-serif;
    }
    #capture {
      width: 1200px;
      height: 620px;
      background: #ffffff;
      border: 1px solid #e4e7ec;
      border-radius: 18px;
      box-sizing: border-box;
      overflow: hidden;
      position: relative;
    }
    #chart {
      width: 100%;
      height: 100%;
    }
    .corner-note {
      position: absolute;
      left: 24px;
      bottom: 18px;
      font-size: 12px;
      color: #98a2b3;
      pointer-events: none;
    }
  </style>
</head>
<body>
  <div id="capture">
    <div id="chart" aria-label="${title}"></div>
    <div class="corner-note">ECharts render · data and option saved beside this HTML</div>
  </div>
  <script src="../vendor/echarts.min.js"></script>
  <script>
    window.chartContract = ${jsonScript(contract)};
    window.chartData = ${jsonScript(data)};
    window.option = ${jsonScript(option)};
    const chart = echarts.init(document.getElementById("chart"), null, { renderer: "svg" });
    chart.setOption(window.option);
    window.myChart = chart;
    window.__chartReady = false;
    setTimeout(() => {
      chart.resize();
      window.__chartReady = true;
    }, 360);
  </script>
</body>
</html>
`;
}

async function writeCharts() {
  const chartSpecs = [
    {
      slideId: "s03",
      title: pageContracts[2].title,
      pageClaim: pageContracts[2].pageClaim,
      htmlPath: path.join(dirs.charts, "s03-revenue-contribution.html"),
      pngPath: path.join(dirs.charts, "s03-revenue-contribution.png"),
      dataPath: path.join(dirs.data, "s03-revenue-contribution.json"),
      data: revenueData,
      option: revenueOption(),
      contract: pageContracts[2],
    },
    {
      slideId: "s04",
      title: pageContracts[3].title,
      pageClaim: pageContracts[3].pageClaim,
      htmlPath: path.join(dirs.charts, "s04-segment-bubble.html"),
      pngPath: path.join(dirs.charts, "s04-segment-bubble.png"),
      dataPath: path.join(dirs.data, "s04-segment-bubble.json"),
      data: bubbleData,
      option: bubbleOption(),
      contract: pageContracts[3],
    },
  ];

  await writeJson(path.join(dirs.data, "fake-customer-growth-source.json"), {
    client: "华东某 B2B 高端服务公司（虚构）",
    period: "2025 年",
    notes: [
      "总新增 ARR 从 Q1 的 5300 万增长到 Q4 的 7100 万。",
      "高端客户贡献从 1800 万增长到 4600 万。",
      "核心客户和长尾客户贡献逐季变弱。",
      "高潜力低渗透客群集中在制造业冠军客户和连锁医疗集团。",
    ],
    revenueData,
    bubbleData,
  });

  for (const spec of chartSpecs) {
    await writeJson(spec.dataPath, spec.data);
    await fs.writeFile(
      spec.htmlPath,
      chartHtml(spec),
      "utf8",
    );
  }

  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1200, height: 620 }, deviceScaleFactor: 2 });
  for (const spec of chartSpecs) {
    await page.goto(pathToFileURL(spec.htmlPath).href, { waitUntil: "load" });
    await page.waitForFunction(() => window.__chartReady === true, null, { timeout: 5000 });
    await page.waitForTimeout(400);
    await page.locator("#capture").screenshot({ path: spec.pngPath });
  }
  await browser.close();

  return chartSpecs;
}

function pct(value) {
  return `${Math.round(value)}%`;
}

function addTopRule(slide, color = theme.teal) {
  slide.addShape("rect", {
    x: 0,
    y: 0,
    w: slideW,
    h: 0.08,
    fill: { color },
    line: { color, transparency: 100 },
  });
}

function addFooter(slide, text) {
  slide.addText(text, {
    x: 0.55,
    y: 7.12,
    w: 12.2,
    h: 0.18,
    fontFace: "Aptos",
    fontSize: 6.8,
    color: theme.muted,
    margin: 0,
  });
}

function addSlideTitle(slide, eyebrow, title, subtitle) {
  slide.addText(eyebrow, {
    x: 0.62,
    y: 0.42,
    w: 4.6,
    h: 0.2,
    fontFace: "Aptos",
    fontSize: 7.5,
    bold: true,
    color: theme.teal,
    charSpace: 0,
    margin: 0,
  });
  slide.addText(title, {
    x: 0.6,
    y: 0.7,
    w: 11.55,
    h: 0.62,
    fontFace: "PingFang SC",
    fontSize: 19,
    bold: true,
    color: theme.ink,
    margin: 0,
    fit: "shrink",
  });
  if (subtitle) {
    slide.addText(subtitle, {
      x: 0.62,
      y: 1.32,
      w: 10.4,
      h: 0.28,
      fontFace: "PingFang SC",
      fontSize: 8.8,
      color: theme.muted,
      margin: 0,
      fit: "shrink",
    });
  }
}

function addSectionLabel(slide, text, x, y, color = theme.ink) {
  slide.addText(text, {
    x,
    y,
    w: 2.4,
    h: 0.18,
    fontFace: "Aptos",
    fontSize: 6.8,
    bold: true,
    color,
    margin: 0,
    fit: "shrink",
  });
}

function addKpi(slide, label, value, note, x, y, color) {
  slide.addShape("rect", {
    x,
    y,
    w: 3.4,
    h: 0.95,
    fill: { color: theme.white, transparency: 0 },
    line: { color: theme.line, width: 0.7 },
  });
  slide.addShape("rect", {
    x,
    y,
    w: 0.08,
    h: 0.95,
    fill: { color },
    line: { color, transparency: 100 },
  });
  slide.addText(label, {
    x: x + 0.22,
    y: y + 0.14,
    w: 2.7,
    h: 0.14,
    fontFace: "PingFang SC",
    fontSize: 6.5,
    color: theme.muted,
    margin: 0,
  });
  slide.addText(value, {
    x: x + 0.22,
    y: y + 0.35,
    w: 1.8,
    h: 0.3,
    fontFace: "Aptos Display",
    fontSize: 19,
    bold: true,
    color,
    margin: 0,
  });
  slide.addText(note, {
    x: x + 1.85,
    y: y + 0.42,
    w: 1.2,
    h: 0.2,
    fontFace: "PingFang SC",
    fontSize: 6.5,
    color: theme.muted,
    margin: 0,
    fit: "shrink",
  });
}

function addTextBlock(slide, title, body, x, y, w, h, color = theme.navy) {
  slide.addShape("rect", {
    x,
    y,
    w,
    h,
    fill: { color: theme.white },
    line: { color: theme.line, width: 0.8 },
  });
  slide.addText(title, {
    x: x + 0.22,
    y: y + 0.18,
    w: w - 0.44,
    h: 0.24,
    fontFace: "PingFang SC",
    fontSize: 10.5,
    bold: true,
    color,
    margin: 0,
    fit: "shrink",
  });
  slide.addText(body, {
    x: x + 0.22,
    y: y + 0.54,
    w: w - 0.44,
    h: h - 0.68,
    fontFace: "PingFang SC",
    fontSize: 7.4,
    color: theme.ink,
    breakLine: false,
    fit: "shrink",
    valign: "top",
    margin: 0,
  });
}

function addCallout(slide, title, value, body, x, y, color) {
  slide.addShape("rect", {
    x,
    y,
    w: 3.0,
    h: 1.25,
    fill: { color: "FFFFFF" },
    line: { color: theme.line, width: 0.8 },
  });
  slide.addText(title, {
    x: x + 0.22,
    y: y + 0.15,
    w: 2.4,
    h: 0.16,
    fontFace: "PingFang SC",
    fontSize: 6.4,
    bold: true,
    color: theme.muted,
    margin: 0,
  });
  slide.addText(value, {
    x: x + 0.22,
    y: y + 0.36,
    w: 2.1,
    h: 0.34,
    fontFace: "Aptos Display",
    fontSize: 19,
    bold: true,
    color,
    margin: 0,
  });
  slide.addText(body, {
    x: x + 0.22,
    y: y + 0.82,
    w: 2.45,
    h: 0.23,
    fontFace: "PingFang SC",
    fontSize: 6.5,
    color: theme.ink,
    margin: 0,
    fit: "shrink",
  });
}

function setSlideBg(slide) {
  slide.background = { color: theme.bg };
}

function addCover(pptx) {
  const slide = pptx.addSlide();
  setSlideBg(slide);
  addTopRule(slide, theme.navy);
  slide.addText("SAMPLE CLIENT MATERIAL · CHART TO PPTX WORKFLOW", {
    x: 0.62,
    y: 0.54,
    w: 5.5,
    h: 0.18,
    fontFace: "Aptos",
    fontSize: 7,
    bold: true,
    color: theme.teal,
    margin: 0,
  });
  slide.addText("华东高端服务业务增长诊断", {
    x: 0.6,
    y: 1.18,
    w: 8.9,
    h: 0.72,
    fontFace: "PingFang SC",
    fontSize: 31,
    bold: true,
    color: theme.ink,
    margin: 0,
    fit: "shrink",
  });
  slide.addText("用假客户资料演示：资料整理 → 图表论点 → ECharts HTML → PNG 截图 → PPTX 同步交付", {
    x: 0.63,
    y: 2.12,
    w: 7.3,
    h: 0.32,
    fontFace: "PingFang SC",
    fontSize: 10.5,
    color: theme.muted,
    margin: 0,
    fit: "shrink",
  });
  slide.addShape("line", {
    x: 0.65,
    y: 2.78,
    w: 4.3,
    h: 0,
    line: { color: theme.ink, width: 1.2 },
  });
  addKpi(slide, "Q4 新增 ARR", "71", "百万元", 0.65, 3.45, theme.navy);
  addKpi(slide, "高端客户贡献", "65%", "Q4 占比", 0.65, 4.62, theme.coral);
  addKpi(slide, "优先客群", "2", "制造业 / 医疗", 0.65, 5.78, theme.teal);
  slide.addShape("rect", {
    x: 7.9,
    y: 1.0,
    w: 4.6,
    h: 5.35,
    fill: { color: "FFFFFF" },
    line: { color: theme.line, width: 0.8 },
  });
  slide.addText("工作流验证点", {
    x: 8.28,
    y: 1.38,
    w: 2.2,
    h: 0.25,
    fontFace: "PingFang SC",
    fontSize: 12,
    bold: true,
    color: theme.ink,
    margin: 0,
  });
  const bullets = [
    ["01", "图表不是先选模板，而是先定页面判断"],
    ["02", "ECharts 负责复杂视觉，PPT 负责交付表达"],
    ["03", "HTML、PNG、数据、PPTX 都有同步索引"],
    ["04", "复杂图表不冒充 PPT 原生可编辑对象"],
  ];
  bullets.forEach((item, index) => {
    const y = 1.92 + index * 0.85;
    slide.addText(item[0], {
      x: 8.3,
      y,
      w: 0.38,
      h: 0.22,
      fontFace: "Aptos",
      fontSize: 8.2,
      bold: true,
      color: index === 1 ? theme.coral : theme.teal,
      margin: 0,
    });
    slide.addText(item[1], {
      x: 8.84,
      y: y - 0.02,
      w: 2.9,
      h: 0.32,
      fontFace: "PingFang SC",
      fontSize: 8.5,
      color: theme.ink,
      margin: 0,
      fit: "shrink",
    });
  });
  addFooter(slide, "Demo generated by Codex · fake data · chart-production-demo");
}

function addSummary(pptx) {
  const slide = pptx.addSlide();
  setSlideBg(slide);
  addTopRule(slide, theme.teal);
  addSlideTitle(
    slide,
    "EXECUTIVE SUMMARY",
    "诊断结论：收入继续增长，但增长结构正在变窄",
    "不是总量问题，而是增长来源集中、可复制路径尚未沉淀。",
  );
  addTextBlock(slide, "信号 1 · 高端客户成为唯一持续扩大来源", "Q1-Q4 高端客户新增 ARR 从 1800 万提升到 4600 万，贡献占比从 34% 升至 65%。", 0.7, 1.8, 3.75, 1.6, theme.navy);
  addTextBlock(slide, "信号 2 · 核心客户增长进入平台期", "核心客户贡献从 2300 万附近回落到 1900 万，说明传统销售打法已经接近上限。", 4.78, 1.8, 3.75, 1.6, theme.teal);
  addTextBlock(slide, "信号 3 · 长尾客户规模不再带来质量增长", "长尾客户新增 ARR 从 1400 万降至 600 万，继续加大泛触达会稀释销售资源。", 8.85, 1.8, 3.75, 1.6, theme.coral);
  slide.addShape("rect", {
    x: 0.7,
    y: 4.02,
    w: 11.9,
    h: 1.25,
    fill: { color: "FFFFFF" },
    line: { color: theme.line, width: 0.8 },
  });
  slide.addText("页面判断", {
    x: 1.0,
    y: 4.32,
    w: 1.2,
    h: 0.2,
    fontFace: "PingFang SC",
    fontSize: 7,
    bold: true,
    color: theme.muted,
    margin: 0,
  });
  slide.addText("未来 90 天不应继续追求长尾数量，而应把资源转到“高潜力、低渗透、可规模化切入”的两类客群。", {
    x: 2.2,
    y: 4.26,
    w: 9.4,
    h: 0.42,
    fontFace: "PingFang SC",
    fontSize: 15.5,
    bold: true,
    color: theme.ink,
    margin: 0,
    fit: "shrink",
  });
  const rows = [
    ["资源配置", "从泛触达转向重点客户清单", "销售动作可控"],
    ["产品包装", "围绕制造业和医疗行业重写方案", "行业价值更具体"],
    ["管理节奏", "按客群监控转化率和客单价", "避免只看总销售额"],
  ];
  rows.forEach((row, index) => {
    const y = 5.65 + index * 0.36;
    slide.addText(row[0], { x: 1.0, y, w: 1.3, h: 0.18, fontFace: "PingFang SC", fontSize: 7.3, bold: true, color: theme.ink, margin: 0 });
    slide.addText(row[1], { x: 2.75, y, w: 4.1, h: 0.18, fontFace: "PingFang SC", fontSize: 7.3, color: theme.ink, margin: 0 });
    slide.addText(row[2], { x: 7.35, y, w: 3.3, h: 0.18, fontFace: "PingFang SC", fontSize: 7.3, color: theme.muted, margin: 0 });
  });
  addFooter(slide, "Source: fake customer interviews + CRM extract · all figures are invented for workflow validation");
}

function addRevenueChart(pptx) {
  const slide = pptx.addSlide();
  setSlideBg(slide);
  addTopRule(slide, theme.coral);
  addSlideTitle(
    slide,
    "CHART PAGE · ECHARTS PNG",
    pageContracts[2].title,
    "图表论点：高端客户不是一类收入，而是 2025 年后半段唯一持续扩大的增长来源。",
  );
  slide.addImage({
    path: path.join(dirs.charts, "s03-revenue-contribution.png"),
    x: 0.58,
    y: 1.62,
    w: 8.55,
    h: 4.42,
  });
  addCallout(slide, "Q4 高端客户贡献占比", "65%", "从 Q1 的 34% 提升到 Q4 的 65%", 9.55, 1.72, theme.coral);
  addCallout(slide, "长尾客户贡献", "-57%", "Q1 到 Q4 从 1400 万降至 600 万", 9.55, 3.12, theme.muted);
  slide.addShape("rect", {
    x: 9.55,
    y: 4.72,
    w: 3.0,
    h: 1.02,
    fill: { color: "FFFFFF" },
    line: { color: theme.line, width: 0.8 },
  });
  slide.addText("PPTX 同步策略", {
    x: 9.78,
    y: 4.9,
    w: 2.2,
    h: 0.18,
    fontFace: "PingFang SC",
    fontSize: 7.1,
    bold: true,
    color: theme.ink,
    margin: 0,
  });
  slide.addText("图表区域为 PNG；标题、结论、注释、来源均为 PPT 原生文本，可直接改。", {
    x: 9.78,
    y: 5.18,
    w: 2.35,
    h: 0.3,
    fontFace: "PingFang SC",
    fontSize: 6.6,
    color: theme.muted,
    margin: 0,
    fit: "shrink",
  });
  addSectionLabel(slide, "HTML: charts/s03-revenue-contribution.html", 0.66, 6.32, theme.muted);
  addFooter(slide, "Data: data/s03-revenue-contribution.json · Render: ECharts SVG renderer → headless Chromium screenshot");
}

function addBubbleChart(pptx) {
  const slide = pptx.addSlide();
  setSlideBg(slide);
  addTopRule(slide, theme.teal);
  addSlideTitle(
    slide,
    "CHART PAGE · ECHARTS PNG",
    pageContracts[3].title,
    "图表论点：两个行业客群同时满足高潜力、低渗透、客户数可规模化，优先级高于长尾扩张。",
  );
  slide.addImage({
    path: path.join(dirs.charts, "s04-segment-bubble.png"),
    x: 0.58,
    y: 1.6,
    w: 8.55,
    h: 4.42,
  });
  addTextBlock(slide, "优先攻坚", "制造业冠军客户、连锁医疗集团。共同特征是潜力高、当前渗透率低、账户数足够支撑标准化打法。", 9.55, 1.68, 3.05, 1.42, theme.coral);
  addTextBlock(slide, "保持防守", "本地政企项目已经高渗透，优先做续约和增购，不适合占用新客拓展主资源。", 9.55, 3.28, 3.05, 1.28, theme.teal);
  addTextBlock(slide, "降低投入", "中小服务商和教育培训机构需要自动化触达，不应继续配置高成本销售。", 9.55, 4.75, 3.05, 1.05, theme.muted);
  addSectionLabel(slide, "HTML: charts/s04-segment-bubble.html", 0.66, 6.32, theme.muted);
  addFooter(slide, "Data: data/s04-segment-bubble.json · Chart contract: chart-manifest.json");
}

function addRoadmap(pptx) {
  const slide = pptx.addSlide();
  setSlideBg(slide);
  addTopRule(slide, theme.navy);
  addSlideTitle(
    slide,
    "ACTION PLAN",
    "90 天行动路线：把资源从泛触达转向两类高价值客群",
    "路线图使用 PPT 原生形状，不依赖图表截图，后续可直接改文字和结构。",
  );
  const phases = [
    ["0-30 天", "建立高价值客群清单", "按行业、潜力、历史触点和现有渗透率筛选 80 个重点账户。", theme.navy],
    ["31-60 天", "重写行业化销售包", "制造业、医疗各做一套场景包，统一价值证明、案例和异议处理。", theme.coral],
    ["61-90 天", "验证转化并扩展节奏", "用转化率、客单价、销售周期决定是否扩大名单或收缩打法。", theme.teal],
  ];
  phases.forEach((phase, index) => {
    const x = 0.75 + index * 4.12;
    slide.addShape("rect", {
      x,
      y: 1.95,
      w: 3.45,
      h: 3.65,
      fill: { color: "FFFFFF" },
      line: { color: theme.line, width: 0.8 },
    });
    slide.addShape("rect", {
      x,
      y: 1.95,
      w: 3.45,
      h: 0.12,
      fill: { color: phase[3] },
      line: { color: phase[3], transparency: 100 },
    });
    slide.addText(phase[0], {
      x: x + 0.28,
      y: 2.28,
      w: 1.3,
      h: 0.2,
      fontFace: "Aptos",
      fontSize: 8,
      bold: true,
      color: phase[3],
      margin: 0,
    });
    slide.addText(phase[1], {
      x: x + 0.28,
      y: 2.66,
      w: 2.65,
      h: 0.34,
      fontFace: "PingFang SC",
      fontSize: 14,
      bold: true,
      color: theme.ink,
      margin: 0,
      fit: "shrink",
    });
    slide.addText(phase[2], {
      x: x + 0.28,
      y: 3.22,
      w: 2.7,
      h: 0.76,
      fontFace: "PingFang SC",
      fontSize: 8,
      color: theme.muted,
      margin: 0,
      fit: "shrink",
    });
    slide.addText(["清单", "话术", "验证"][index], {
      x: x + 0.28,
      y: 4.65,
      w: 0.95,
      h: 0.28,
      fontFace: "PingFang SC",
      fontSize: 8,
      bold: true,
      color: theme.white,
      fill: { color: phase[3] },
      margin: 0.03,
      align: "center",
      fit: "shrink",
    });
  });
  slide.addShape("line", {
    x: 2.95,
    y: 3.82,
    w: 1.36,
    h: 0,
    line: { color: theme.line, width: 1.4, beginArrowType: "none", endArrowType: "triangle" },
  });
  slide.addShape("line", {
    x: 7.08,
    y: 3.82,
    w: 1.36,
    h: 0,
    line: { color: theme.line, width: 1.4, beginArrowType: "none", endArrowType: "triangle" },
  });
  slide.addShape("rect", {
    x: 0.75,
    y: 6.05,
    w: 11.78,
    h: 0.58,
    fill: { color: "FFFFFF" },
    line: { color: theme.line, width: 0.8 },
  });
  slide.addText("验收指标：重点账户触达率 ≥ 80% · 两类客群有效商机 ≥ 24 个 · 平均客单价不低于 Q4 高端客户基线", {
    x: 1.04,
    y: 6.24,
    w: 10.8,
    h: 0.2,
    fontFace: "PingFang SC",
    fontSize: 8.2,
    bold: true,
    color: theme.ink,
    margin: 0,
    fit: "shrink",
  });
  addFooter(slide, "Roadmap uses native PPT shapes · no chart bitmap on this page");
}

async function writeDeck() {
  const pptx = new PptxGenJS();
  pptx.layout = "LAYOUT_WIDE";
  pptx.author = "Codex";
  pptx.company = "OpenAI";
  pptx.subject = "Chart production workflow demo";
  pptx.title = "华东高端服务业务增长诊断";
  pptx.lang = "zh-CN";
  pptx.theme = {
    headFontFace: "PingFang SC",
    bodyFontFace: "PingFang SC",
    lang: "zh-CN",
  };
  addCover(pptx);
  addSummary(pptx);
  addRevenueChart(pptx);
  addBubbleChart(pptx);
  addRoadmap(pptx);
  await pptx.writeFile({ fileName: deckPath });
}

function previewHtml() {
  const chart1 = "../charts/s03-revenue-contribution.png";
  const chart2 = "../charts/s04-segment-bubble.png";
  return `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>chart-production-demo preview</title>
  <style>
    * { box-sizing: border-box; }
    html, body { margin: 0; background: #e9ece6; font-family: "PingFang SC", "Microsoft YaHei", Arial, sans-serif; color: #18202a; }
    .sheet { padding: 28px; display: grid; grid-template-columns: repeat(2, 640px); gap: 24px; width: 1332px; }
    .slide { width: 640px; height: 360px; background: #f7f8f3; position: relative; overflow: hidden; border: 1px solid #d7dccf; box-shadow: 0 12px 30px rgba(24, 32, 42, 0.12); }
    .rule { position: absolute; inset: 0 0 auto 0; height: 5px; background: #2a9d8f; }
    .s1 .rule, .s5 .rule { background: #1d4e89; }
    .s3 .rule { background: #e76f51; }
    .eyebrow { position: absolute; left: 30px; top: 26px; font-size: 9px; font-weight: 700; color: #2a9d8f; letter-spacing: 0; }
    h1 { position: absolute; left: 30px; top: 54px; margin: 0; font-size: 19px; line-height: 1.16; width: 560px; }
    .sub { position: absolute; left: 30px; top: 108px; width: 540px; font-size: 9.5px; color: #667085; }
    .big-title { top: 68px; font-size: 26px; width: 340px; }
    .cover-box { position: absolute; right: 38px; top: 50px; width: 220px; height: 257px; background: white; border: 1px solid #d7dccf; padding: 22px 18px; }
    .cover-box strong { display: block; margin-bottom: 15px; font-size: 15px; }
    .cover-box p { margin: 0 0 13px; font-size: 10px; line-height: 1.35; }
    .kpis { position: absolute; left: 30px; top: 160px; display: grid; gap: 12px; }
    .kpi { width: 164px; height: 45px; background: #fff; border: 1px solid #d7dccf; padding: 8px 10px; border-left: 5px solid #1d4e89; }
    .kpi b { font-size: 20px; color: #1d4e89; }
    .kpi span { color: #667085; font-size: 9px; margin-left: 8px; }
    .cards { position: absolute; left: 34px; top: 98px; right: 34px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
    .card { background: white; border: 1px solid #d7dccf; padding: 13px 14px; min-height: 78px; }
    .card strong { display: block; font-size: 12px; margin-bottom: 8px; }
    .card p { margin: 0; color: #475467; font-size: 9px; line-height: 1.45; }
    .judge { position: absolute; left: 34px; right: 34px; top: 218px; background: white; border: 1px solid #d7dccf; padding: 17px 20px; font-size: 15px; font-weight: 700; }
    .chart { position: absolute; left: 28px; top: 90px; width: 410px; height: 212px; object-fit: contain; }
    .side { position: absolute; right: 34px; top: 94px; width: 150px; }
    .callout { background: #fff; border: 1px solid #d7dccf; padding: 12px 12px; margin-bottom: 12px; min-height: 58px; }
    .callout small { color: #667085; font-weight: 700; }
    .callout b { display: block; font-size: 24px; color: #e76f51; margin-top: 4px; }
    .callout p { margin: 6px 0 0; font-size: 9px; color: #475467; }
    .s5 h1 { width: 520px; font-size: 18px; }
    .s5 .sub { top: 112px; }
    .phase-row { position: absolute; left: 36px; right: 36px; top: 136px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }
    .phase { background: white; border: 1px solid #d7dccf; height: 176px; padding: 22px 14px 12px; border-top: 6px solid #1d4e89; }
    .phase:nth-child(2) { border-top-color: #e76f51; }
    .phase:nth-child(3) { border-top-color: #2a9d8f; }
    .phase small { color: #667085; font-weight: 700; }
    .phase strong { display: block; font-size: 15px; margin: 14px 0 10px; }
    .phase p { margin: 0; color: #475467; font-size: 9px; line-height: 1.5; }
  </style>
</head>
<body>
  <main class="sheet">
    <section class="slide s1"><div class="rule"></div><div class="eyebrow">SAMPLE CLIENT MATERIAL</div><h1 class="big-title">华东高端服务业务增长诊断</h1><div class="sub">资料整理 → 图表论点 → ECharts HTML → PNG 截图 → PPTX 同步交付</div><div class="kpis"><div class="kpi"><b>71</b><span>Q4 新增 ARR</span></div><div class="kpi" style="border-left-color:#e76f51"><b style="color:#e76f51">65%</b><span>高端客户贡献</span></div><div class="kpi" style="border-left-color:#2a9d8f"><b style="color:#2a9d8f">2</b><span>优先客群</span></div></div><div class="cover-box"><strong>工作流验证点</strong><p>图表不是先选模板，而是先定页面判断。</p><p>ECharts 负责复杂视觉，PPT 负责交付表达。</p><p>HTML、PNG、数据、PPTX 同步索引。</p></div></section>
    <section class="slide s2"><div class="rule"></div><div class="eyebrow">EXECUTIVE SUMMARY</div><h1>诊断结论：收入继续增长，但增长结构正在变窄</h1><div class="sub">不是总量问题，而是增长来源集中、可复制路径尚未沉淀。</div><div class="cards"><div class="card"><strong>高端客户扩大</strong><p>贡献占比从 34% 升至 65%。</p></div><div class="card"><strong>核心客户平台期</strong><p>传统销售打法已经接近上限。</p></div><div class="card"><strong>长尾客户下降</strong><p>继续泛触达会稀释销售资源。</p></div></div><div class="judge">未来 90 天应把资源转到“高潜力、低渗透、可规模化切入”的两类客群。</div></section>
    <section class="slide s3"><div class="rule"></div><div class="eyebrow">CHART PAGE · ECHARTS PNG</div><h1>新增收入的来源已经从规模扩张转向高价值客户深耕</h1><div class="sub">图表论点：高端客户是后半段唯一持续扩大的增长来源。</div><img class="chart" src="${chart1}" /><aside class="side"><div class="callout"><small>Q4 高端贡献</small><b>65%</b><p>从 Q1 的 34% 提升到 Q4 的 65%</p></div><div class="callout"><small>长尾贡献</small><b style="color:#667085">-57%</b><p>Q1 到 Q4 从 1400 万降至 600 万</p></div></aside></section>
    <section class="slide s4"><div class="rule"></div><div class="eyebrow">CHART PAGE · ECHARTS PNG</div><h1>下阶段优先级：高潜力低渗透客群，而不是继续追长尾数量</h1><div class="sub">制造业冠军客户和连锁医疗集团同时具备高潜力、低渗透、可规模化切入。</div><img class="chart" src="${chart2}" /><aside class="side"><div class="callout"><small>优先攻坚</small><p>制造业冠军客户、连锁医疗集团。</p></div><div class="callout"><small>保持防守</small><p>本地政企项目做续约和增购。</p></div><div class="callout"><small>降低投入</small><p>长尾客群走自动化触达。</p></div></aside></section>
    <section class="slide s5"><div class="rule"></div><div class="eyebrow">ACTION PLAN</div><h1>90 天行动路线：把资源从泛触达转向两类高价值客群</h1><div class="sub">路线图使用 PPT 原生形状，不依赖图表截图。</div><div class="phase-row"><div class="phase"><small>0-30 天</small><strong>建立高价值客群清单</strong><p>按行业、潜力、历史触点和现有渗透率筛选 80 个重点账户。</p></div><div class="phase"><small>31-60 天</small><strong>重写行业化销售包</strong><p>制造业、医疗各做一套场景包，统一价值证明、案例和异议处理。</p></div><div class="phase"><small>61-90 天</small><strong>验证转化并扩展节奏</strong><p>用转化率、客单价、销售周期决定是否扩大名单或收缩打法。</p></div></div></section>
  </main>
</body>
</html>
`;
}

async function renderPreview() {
  const htmlPath = path.join(dirs.preview, "preview-contact-sheet.html");
  const contactSheetPath = path.join(dirs.preview, "preview-contact-sheet.png");
  const slide3Path = path.join(dirs.preview, "preview-slide-03.png");
  const slide4Path = path.join(dirs.preview, "preview-slide-04.png");
  await fs.writeFile(htmlPath, previewHtml(), "utf8");
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1332, height: 970 }, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(htmlPath).href, { waitUntil: "load" });
  await page.screenshot({ path: contactSheetPath, fullPage: true });
  await page.locator(".s3").screenshot({ path: slide3Path });
  await page.locator(".s4").screenshot({ path: slide4Path });
  await browser.close();
  return { htmlPath, contactSheetPath, slide3Path, slide4Path };
}

async function writeDocs(previewPaths) {
  const docs = {
    "claude-design-brief.md": `# Claude Design Brief

体验目标：让客户在 3 秒内看出“增长并不缺总量，缺的是对高价值客群的集中打法”。

强约束：
- PPTX 必须能作为客户交付容器。
- 复杂图表不冒充 PPT 原生图表；以 ECharts PNG 进入 PPTX。
- 页面标题、结论、注释、来源保留为 PPT 原生文本。
- 每个图表保留 HTML、数据和 manifest，便于改数后重渲染。

风格禁区：
- 不用仪表盘堆砌，不用无意义科技渐变。
- 不把整页烘焙成图片。
- 不让图表类型压过页面判断。
`,
    "route-decision.md": `# Route Decision

路线判定：理性专业线。

主导 skill：自由的晶体 / 晶体-图表表达。

辅助：Claude Design 审美复核、echarts-chart 生成 HTML 图表、可编辑PPTX生成边界用于确认可编辑策略。

原因：本示例是客户经营诊断资料，成败取决于商业判断、图表论点、题图匹配和交付可追溯性，而不是封面视觉资产。
`,
    "storyline.md": `# StoryLine

1. 封面：说明这是一次 chart-to-PPTX 工作流验证。
2. 诊断结论：增长结构正在变窄。
3. 图表页 1：新增收入结构显示高端客户成为唯一持续扩大来源。
4. 图表页 2：客群象限显示两类高潜力低渗透客群应优先攻坚。
5. 行动路线：90 天内从泛触达转向重点客群清单、行业化销售包和转化验证。
`,
    "visual-direction-matrix.md": `# Visual Direction Matrix

采用方向：经营诊断白底报告风。

备选方向：
- 深色投委会风：更强压迫感，但不适合后续编辑。
- SaaS Dashboard 风：信息感强，但容易变成仪表盘而非 PPT 判断页。
- 咨询白底报告风：最适合客户汇报和可编辑交付。

最终选择理由：图表已经承载复杂视觉，PPT 页面应克制，让标题、标注和行动建议更清楚。
`,
    "imagegen-prompts.md": `# Imagegen Opportunity Scan

本示例不调用 imagegen。

原因：
- 主题是经营诊断和图表工作流验证，位图主视觉会分散注意力。
- 关键视觉资产是 ECharts 图表 PNG，不是照片、插画或概念场景。
- 封面和路线图均可用 PPT 原生 shape/text 完成。
`,
    "page-design-contract.md": `# Page Design Contract

\`\`\`json
${JSON.stringify(pageContracts, null, 2)}
\`\`\`
`,
    "layout-audit.md": `# Layout Audit

装配前：
- 每页标题必须直接承载判断，而不是只描述图表名称。
- 图表页采用“左图右判断”结构，避免图表孤立。
- ECharts 只负责图表区域，页面叙事用 PPT 原生文本。

装配后：
- 5 页均保留标题、注释、页脚为 PPT 原生对象。
- s03/s04 图表区域为 PNG，旁边同步标注 HTML 和数据路径。
- s05 路线图为 PPT 原生 shape/text。
`,
    "claude-design-final-audit.md": `# Claude Design Final Audit

预览图：
- contact sheet: ${rel(previewPaths.contactSheetPath)}
- slide 03: ${rel(previewPaths.slide3Path)}
- slide 04: ${rel(previewPaths.slide4Path)}

通过项：
- 每页有一句可判断标题。
- 图表页的图表和页面标题匹配。
- 图表不是整页截图，PPTX 仍有可编辑标题、结论、注释和来源。
- HTML、PNG、data、manifest、PPTX 同步落盘。

剩余限制：
- ECharts 图表本体在 PPTX 中是 PNG，不是 PowerPoint native chart。
- 由于本机没有 LibreOffice/soffice，预览图为同步 HTML 预览，不是 Office 渲染截图。
`,
  };
  await Promise.all(
    Object.entries(docs).map(([name, body]) => fs.writeFile(path.join(dirs.docs, name), body, "utf8")),
  );
}

async function validateDeck() {
  const buf = await fs.readFile(deckPath);
  const zip = await JSZip.loadAsync(buf);
  const slideFiles = Object.keys(zip.files).filter((name) => /^ppt\/slides\/slide\d+\.xml$/.test(name));
  const mediaFiles = Object.keys(zip.files).filter((name) => name.startsWith("ppt/media/"));
  return {
    deckPath,
    slideCount: slideFiles.length,
    mediaCount: mediaFiles.length,
    hasChartImages: mediaFiles.length >= 2,
  };
}

async function build() {
  await ensureDirs();
  const chartSpecs = await writeCharts();
  await writeJson(manifestPath, {
    project: "chart-production-demo",
    generatedAt: new Date().toISOString(),
    mode: "echarts-png-in-pptx",
    sourceMaterial: rel(path.join(dirs.data, "fake-customer-growth-source.json")),
    contracts: pageContracts,
    charts: chartSpecs.map((spec) => ({
      slideId: spec.slideId,
      title: spec.title,
      html: rel(spec.htmlPath),
      png: rel(spec.pngPath),
      data: rel(spec.dataPath),
      contract: spec.contract,
    })),
  });
  await writeDeck();
  const previewPaths = await renderPreview();
  await writeDocs(previewPaths);
  const validation = await validateDeck();
  await writeJson(buildReportPath, {
    validation,
    outputs: {
      deck: rel(deckPath),
      manifest: rel(manifestPath),
      contactSheet: rel(previewPaths.contactSheetPath),
      slide3Preview: rel(previewPaths.slide3Path),
      slide4Preview: rel(previewPaths.slide4Path),
      docs: rel(dirs.docs),
    },
  });
  console.log(JSON.stringify({ ok: true, validation, outDir }, null, 2));
}

build().catch((err) => {
  console.error(err);
  process.exit(1);
});
