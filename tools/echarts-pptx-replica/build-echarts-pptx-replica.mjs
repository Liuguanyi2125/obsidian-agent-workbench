#!/usr/bin/env node
import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const require = createRequire(import.meta.url);
const bundledNodeModules = path.join(
  os.homedir(),
  ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules",
);
const bundledPython = path.join(
  os.homedir(),
  ".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3",
);

function loadModule(name) {
  try {
    return require(name);
  } catch {
    return require(path.join(bundledNodeModules, name));
  }
}

const pptxgen = loadModule("pptxgenjs");
const { chromium } = loadModule("playwright");

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "../..");
const outDir = path.join(repoRoot, "outputs/pptx/echarts-pptx-replica");
const officialDir = path.join(outDir, "echarts-official-examples");
const posterDir = path.join(outDir, "posters");
const videoDir = path.join(outDir, "videos");
const frameDir = path.join(outDir, "frames");
const staticPptxPath = path.join(outDir, "echarts-pptx-replica-static.pptx");
const animatedPptxPath = path.join(outDir, "echarts-pptx-replica-animated.pptx");
const manifestPath = path.join(outDir, "examples-manifest.json");
const validationPath = path.join(outDir, "validation-report.json");
const previewPath = path.join(outDir, "preview-contact-sheet.png");

let pptx = new pptxgen();

const W = 13.333;
const H = 7.5;
const FONT = "PingFang SC";
const C = {
  paper: "F4F3EF",
  surface: "FFFFFF",
  ink: "17211B",
  muted: "5F6B63",
  line: "C8D3CC",
  grid: "E5EAE6",
  soft: "E7EFE9",
  primary: "0F6B57",
  primary2: "2563EB",
  accent: "C7952D",
  orange: "E07A5F",
  rose: "C65C7A",
  purple: "6D4A7A",
  cyan: "14B8A6",
  red: "C44E52",
  green: "45A06F",
  blueSoft: "DDE9FB",
  goldSoft: "F4E7C8",
};
const seriesColors = [C.primary, C.primary2, C.accent, C.orange, C.rose, C.purple, C.cyan, C.green];
const mediaBox = { x: 1.12, y: 1.48, w: 11.08, h: 5.1 };

const VIDEO_CHARTS = new Set([
  "雷达图",
  "玉玦图（环形柱状图）",
  "南丁格尔玫瑰图",
  "饼图",
  "圆环图",
  "热力图",
  "箱型图",
  "和弦图",
  "桑基图",
  "矩形树图",
  "旭日图",
  "力导向图",
  "分级统计地图（Choropleth）",
]);

const OFFICIAL_EXAMPLE_BY_CHART = {
  "基础柱状图": "bar-simple.js",
  "分组柱状图": "bar1.js",
  "堆叠柱状图": "bar-stack.js",
  "百分比堆叠柱状图": "bar-stack-normalization.js",
  "条形图": "bar-y-category.js",
  "双向条形图（蝴蝶图）": "bar-negative2.js",
  "雷达图": "radar.js",
  "玉玦图（环形柱状图）": "bar-polar-stack-radial.js",
  "南丁格尔玫瑰图": "pie-roseType-simple.js",
  "饼图": "pie-simple.js",
  "圆环图": "pie-doughnut.js",
  "词云": "graphic-stroke-animation.js",
  "折线图": "line-simple.js",
  "面积图": "area-simple.js",
  "堆叠面积图": "area-stack.js",
  "百分比堆积面积图": "area-stack.js",
  "回归曲线图": "scatter-linear-regression.js",
  "直方图": "bar-histogram.js",
  "散点图": "scatter-simple.js",
  "气泡图": "bubble-gradient.js",
  "热力图": "heatmap-cartesian.js",
  "箱型图": "boxplot-multi.js",
  "弧长链接图": "graphic-stroke-animation.js",
  "和弦图": "chord-simple.js",
  "桑基图": "sankey-simple.js",
  "矩形树图": "treemap-simple.js",
  "旭日图": "sunburst-simple.js",
  "韦恩图": "graphic-stroke-animation.js",
  "力导向图": "graph-force.js",
  "点描法地图": "geo-map-scatter.js",
  "气泡地图": "geo-map-scatter.js",
  "分级统计地图（Choropleth）": "map-usa.js",
  "瀑布图": "bar-waterfall2.js",
  "漏斗图": "funnel.js",
  "K线图（股价图）": "candlestick-simple.js",
  "柱线组合图": "mix-line-bar.js",
  "柱状图 + 参考线": "line-markline.js",
  "帕累托图": "mix-line-bar.js",
  "双折线图": "line-stack.js",
  "分级统计地图 + 侧边条形排名": "map-usa.js",
  "漏斗图 + 转化率标注": "funnel.js",
};

function chartMode(chartName) {
  return VIDEO_CHARTS.has(chartName) ? "echarts-video" : "native-ppt";
}

function officialExample(chartName) {
  return OFFICIAL_EXAMPLE_BY_CHART[chartName] || null;
}

const charts = [
  ["基础柱状图", "对比类", drawBasicColumn],
  ["分组柱状图", "对比类", drawGroupedColumn],
  ["堆叠柱状图", "对比类", drawStackedColumn],
  ["百分比堆叠柱状图", "对比类", drawPercentStackedColumn],
  ["条形图", "对比类", drawHorizontalBar],
  ["双向条形图（蝴蝶图）", "对比类", drawButterfly],
  ["雷达图", "对比类", drawRadar],
  ["玉玦图（环形柱状图）", "对比类", drawRadialBars],
  ["南丁格尔玫瑰图", "对比类", drawNightingale],
  ["饼图", "对比类", drawPie],
  ["圆环图", "对比类", drawDonut],
  ["词云", "对比类", drawWordCloud],
  ["折线图", "趋势类", drawLineChart],
  ["面积图", "趋势类", drawAreaChart],
  ["堆叠面积图", "趋势类", drawStackedArea],
  ["百分比堆积面积图", "趋势类", drawPercentStackedArea],
  ["回归曲线图", "趋势类", drawRegression],
  ["直方图", "分布类", drawHistogram],
  ["散点图", "分布类", drawScatter],
  ["气泡图", "分布类", drawBubble],
  ["热力图", "分布类", drawHeatmap],
  ["箱型图", "分布类", drawBoxPlot],
  ["弧长链接图", "联系类", drawArcDiagram],
  ["和弦图", "联系类", drawChord],
  ["桑基图", "联系类", drawSankey],
  ["矩形树图", "联系类", drawTreemap],
  ["旭日图", "联系类", drawSunburst],
  ["韦恩图", "联系类", drawVenn],
  ["力导向图", "联系类", drawForceDirected],
  ["点描法地图", "地图类", drawDotMap],
  ["气泡地图", "地图类", drawBubbleMap],
  ["分级统计地图（Choropleth）", "地图类", drawChoropleth],
  ["瀑布图", "专用类", drawWaterfall],
  ["漏斗图", "专用类", drawFunnel],
  ["K线图（股价图）", "专用类", drawCandlestick],
  ["柱线组合图", "复合图表类", drawBarLineCombo],
  ["柱状图 + 参考线", "复合图表类", drawBarReferenceLine],
  ["帕累托图", "复合图表类", drawPareto],
  ["双折线图", "复合图表类", drawDualLine],
  ["分级统计地图 + 侧边条形排名", "复合图表类", drawChoroplethRanking],
  ["漏斗图 + 转化率标注", "复合图表类", drawFunnelConversion],
];

const chartSpecs = charts.map(([chart, category, draw], index) => ({
  slide: index + 1,
  chart,
  category,
  draw,
  mode: chartMode(chart),
  officialExample: officialExample(chart),
  officialUrl: officialExample(chart) ? `https://echarts.apache.org/examples/examples/js/${officialExample(chart)}` : null,
}));

const manifest = {
  title: "ECharts 官方动效复刻到 PPTX",
  generatedAt: new Date().toISOString(),
  slideCount: charts.length,
  outputDir: outDir,
  officialExamplesDir: officialDir,
  slides: [],
};

let buildVariant = "static";
let videoAssets = new Map();
let collectManifest = true;

function configurePptx(deck, title) {
  deck.layout = "LAYOUT_WIDE";
  deck.author = "Codex";
  deck.company = "Codex";
  deck.subject = title;
  deck.title = title;
  deck.lang = "zh-CN";
  deck.theme = {
    headFontFace: "PingFang SC",
    bodyFontFace: "PingFang SC",
    lang: "zh-CN",
  };
  deck.defineLayout({ name: "LAYOUT_WIDE", width: W, height: H });
}

function addSlide(chartName, category, index, draw) {
  const mode = chartMode(chartName);
  const example = officialExample(chartName);
  const slide = pptx.addSlide();
  slide.background = { color: C.paper };
  const animTargets = [];
  const ctx = {
    slide,
    index,
    chartName,
    category,
    animTargets,
    seq: 1,
    target(type, label) {
      const name = `ANIM_${String(index).padStart(2, "0")}_${String(this.seq).padStart(3, "0")}_${type}_${slug(label)}`;
      this.seq += 1;
      animTargets.push({ name, type, label });
      return name;
    },
  };

  drawChrome(ctx, mode);
  if (mode === "native-ppt") {
    draw(ctx);
  } else {
    addVideoContent(slide, chartName, buildVariant === "animated");
  }
  if (collectManifest) {
    manifest.slides.push({
      slide: index,
      chart: chartName,
      category,
      mode,
      officialExample: example,
      officialUrl: example ? `https://echarts.apache.org/examples/examples/js/${example}` : null,
      poster: videoAssets.get(chartName)?.posterPath || null,
      video: videoAssets.get(chartName)?.videoPath || null,
      animTargets,
    });
  }
}

function drawChrome(ctx, mode = "native-ppt") {
  const { slide, index, chartName, category } = ctx;
  txt(slide, `${String(index).padStart(2, "0")} / 41`, 0.58, 0.26, 0.8, 0.18, {
    fontSize: 8,
    color: C.muted,
    bold: true,
  });
  txt(slide, chartName, 0.58, 0.48, 5.7, 0.38, {
    fontSize: 22,
    bold: true,
    color: C.ink,
  });
  pill(slide, category, 10.88, 0.42, 1.62, 0.31, C.soft, C.primary, { fontSize: 9, bold: true });
  txt(slide, mode === "echarts-video" ? "单击播放官方动效视频 · 首帧海报先可见" : "单击开始 · 数据对象按阅读顺序构建 · 静态框架先可见", 0.6, 6.98, 5.8, 0.18, {
    fontSize: 8.2,
    color: C.muted,
  });
  line(slide, 0.58, 1.0, 12.18, 0, { color: C.line, width: 0.7 });
  roundRect(slide, 0.64, 1.25, 12.05, 5.55, { fill: C.surface, lineColor: C.line, radius: 0.06 });
}

function addVideoContent(slide, chartName, animated) {
  const asset = videoAssets.get(chartName);
  if (!asset) {
    throw new Error(`Missing video asset for ${chartName}`);
  }
  if (animated) {
    slide.addMedia({
      type: "video",
      path: asset.videoPath,
      cover: `data:image/png;base64,${asset.posterBase64}`,
      x: mediaBox.x,
      y: mediaBox.y,
      w: mediaBox.w,
      h: mediaBox.h,
    });
  } else {
    slide.addImage({
      path: asset.posterPath,
      x: mediaBox.x,
      y: mediaBox.y,
      w: mediaBox.w,
      h: mediaBox.h,
    });
  }
}

function slug(input) {
  return String(input)
    .replace(/[^\w]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 40) || "target";
}

function txt(slide, text, x, y, w, h, opts = {}) {
  slide.addText(text, {
    x,
    y,
    w,
    h,
    margin: 0,
    breakLine: false,
    fit: "shrink",
    fontFace: FONT,
    fontSize: opts.fontSize ?? 10,
    color: opts.color ?? C.ink,
    bold: opts.bold ?? false,
    italic: opts.italic ?? false,
    align: opts.align ?? "left",
    valign: opts.valign ?? "top",
    rotate: opts.rotate,
    objectName: opts.objectName,
  });
}

function rect(slide, x, y, w, h, opts = {}) {
  slide.addShape(pptx.ShapeType.rect, {
    x,
    y,
    w,
    h,
    fill: { color: opts.fill ?? C.surface, transparency: opts.transparency ?? 0 },
    line: opts.line === false ? { color: opts.fill ?? C.surface, transparency: 100 } : {
      color: opts.lineColor ?? C.line,
      width: opts.lineWidth ?? 0.7,
      transparency: opts.lineTransparency ?? 0,
    },
    objectName: opts.objectName,
  });
}

function roundRect(slide, x, y, w, h, opts = {}) {
  slide.addShape(pptx.ShapeType.roundRect, {
    x,
    y,
    w,
    h,
    rectRadius: opts.radius ?? 0.04,
    fill: { color: opts.fill ?? C.surface, transparency: opts.transparency ?? 0 },
    line: opts.line === false ? { color: opts.fill ?? C.surface, transparency: 100 } : {
      color: opts.lineColor ?? C.line,
      width: opts.lineWidth ?? 0.7,
      transparency: opts.lineTransparency ?? 0,
    },
    objectName: opts.objectName,
  });
}

function ellipse(slide, x, y, w, h, opts = {}) {
  slide.addShape(pptx.ShapeType.ellipse, {
    x,
    y,
    w,
    h,
    fill: { color: opts.fill ?? C.primary, transparency: opts.transparency ?? 0 },
    line: opts.line === false ? { color: opts.fill ?? C.primary, transparency: 100 } : {
      color: opts.lineColor ?? opts.fill ?? C.primary,
      width: opts.lineWidth ?? 0.7,
      transparency: opts.lineTransparency ?? 0,
    },
    objectName: opts.objectName,
  });
}

function line(slide, x, y, w, h, opts = {}) {
  slide.addShape(opts.shape || pptx.ShapeType.line, {
    x,
    y,
    w,
    h,
    line: {
      color: opts.color ?? C.line,
      width: opts.width ?? 1,
      transparency: opts.transparency ?? 0,
      dashType: opts.dashType,
      beginArrowType: opts.beginArrowType,
      endArrowType: opts.endArrowType,
    },
    objectName: opts.objectName,
  });
}

function trendLine(slide, x1, y1, x2, y2, opts = {}) {
  const rises = y2 < y1;
  line(slide, x1, Math.min(y1, y2), x2 - x1, Math.abs(y2 - y1), {
    shape: rises ? pptx.ShapeType.lineInv : pptx.ShapeType.line,
    color: opts.color ?? C.primary2,
    width: opts.width ?? 2,
    objectName: opts.objectName,
    transparency: opts.transparency,
  });
}

function poly(slide, x, y, w, h, normPoints, opts = {}) {
  const points = normPoints.map((p, i) => {
    if (p.close) return { close: true };
    return { x: p.x * w, y: p.y * h, moveTo: p.moveTo ?? i === 0 };
  });
  slide.addShape(pptx.ShapeType.custGeom, {
    x,
    y,
    w,
    h,
    points,
    fill: { color: opts.fill ?? C.primary, transparency: opts.transparency ?? 0 },
    line: opts.line === false ? { color: opts.fill ?? C.primary, transparency: 100 } : {
      color: opts.lineColor ?? opts.fill ?? C.primary,
      width: opts.lineWidth ?? 0.7,
      transparency: opts.lineTransparency ?? 0,
    },
    objectName: opts.objectName,
  });
}

function arc(slide, x, y, w, h, start, end, opts = {}) {
  slide.addShape(opts.shape ?? pptx.ShapeType.blockArc, {
    x,
    y,
    w,
    h,
    angleRange: [start, end],
    arcThicknessRatio: opts.thickness ?? 0.28,
    fill: { color: opts.fill ?? C.primary, transparency: opts.transparency ?? 0 },
    line: opts.line === false ? { color: opts.fill ?? C.primary, transparency: 100 } : {
      color: opts.lineColor ?? opts.fill ?? C.primary,
      width: opts.lineWidth ?? 0.5,
      transparency: opts.lineTransparency ?? 0,
    },
    objectName: opts.objectName,
  });
}

function pill(slide, text, x, y, w, h, fill, color, opts = {}) {
  roundRect(slide, x, y, w, h, { fill, line: false, radius: 0.12 });
  txt(slide, text, x + 0.09, y + 0.075, w - 0.18, h - 0.12, {
    fontSize: opts.fontSize ?? 8,
    color,
    bold: opts.bold ?? false,
    align: "center",
  });
}

function drawAxes(slide, x, y, w, h, opts = {}) {
  const ticks = opts.ticks ?? 4;
  for (let i = 0; i <= ticks; i += 1) {
    const yy = y + (h / ticks) * i;
    line(slide, x, yy, w, 0, { color: i === ticks ? "9BA79F" : C.grid, width: i === ticks ? 1.0 : 0.55 });
  }
  line(slide, x, y, 0, h, { color: "9BA79F", width: 1.0 });
}

function scaleY(value, max, y, h) {
  return y + h - (value / max) * h;
}

function addBar(ctx, x, baseY, w, h, color, label, type = "growYUp") {
  rect(ctx.slide, x, baseY - h, w, h, {
    fill: color,
    line: false,
    objectName: ctx.target(type, label),
  });
}

function addHBar(ctx, x, y, w, h, color, label, type = "growXRight") {
  rect(ctx.slide, x, y, w, h, {
    fill: color,
    line: false,
    objectName: ctx.target(type, label),
  });
}

function label(ctx, text, x, y, w, h, opts = {}) {
  txt(ctx.slide, text, x, y, w, h, {
    ...opts,
    objectName: ctx.target("fade", opts.label ?? text),
  });
}

function chartLabel(slide, text, x, y, w, h, opts = {}) {
  txt(slide, text, x, y, w, h, { fontSize: 8, color: C.muted, align: opts.align ?? "center" });
}

function drawVBarFrame(ctx, labels, values, max = Math.max(...values), opts = {}) {
  const slide = ctx.slide;
  const x = opts.x ?? 1.55;
  const y = opts.y ?? 1.75;
  const w = opts.w ?? 10.3;
  const h = opts.h ?? 4.55;
  drawAxes(slide, x, y, w, h);
  const gap = w / labels.length;
  const bw = Math.min(0.58, gap * 0.48);
  labels.forEach((l, i) => {
    const bh = (values[i] / max) * (h - 0.2);
    const bx = x + i * gap + gap / 2 - bw / 2;
    addBar(ctx, bx, y + h, bw, bh, seriesColors[i % seriesColors.length], `bar_${i + 1}`);
    label(ctx, String(values[i]), bx - 0.05, y + h - bh - 0.26, bw + 0.1, 0.16, {
      fontSize: 8,
      bold: true,
      color: C.ink,
      align: "center",
      label: `bar_${i + 1}_value`,
    });
    chartLabel(slide, l, bx - 0.2, y + h + 0.12, bw + 0.4, 0.16);
  });
}

function drawBasicColumn(ctx) {
  drawVBarFrame(ctx, ["华东", "华南", "华北", "西南", "海外"], [55, 82, 46, 68, 94], 100);
}

function drawGroupedColumn(ctx) {
  const x = 1.55, y = 1.78, w = 10.3, h = 4.45;
  const cats = ["Q1", "Q2", "Q3", "Q4"];
  const a = [38, 52, 61, 74], b = [30, 47, 56, 69], max = 80;
  drawAxes(ctx.slide, x, y, w, h);
  const group = w / cats.length;
  cats.forEach((c, i) => {
    const bw = 0.28;
    const bx = x + i * group + group / 2 - 0.35;
    addBar(ctx, bx, y + h, bw, (a[i] / max) * (h - 0.25), C.primary, `group_${i + 1}_A`);
    addBar(ctx, bx + 0.36, y + h, bw, (b[i] / max) * (h - 0.25), C.primary2, `group_${i + 1}_B`);
    chartLabel(ctx.slide, c, bx - 0.2, y + h + 0.12, 1.0, 0.16);
  });
  legend(ctx.slide, x + 7.55, y - 0.08, [["今年", C.primary], ["去年", C.primary2]]);
}

function drawStackedColumn(ctx) {
  const x = 1.55, y = 1.78, w = 10.3, h = 4.45;
  const cats = ["产品 A", "产品 B", "产品 C", "产品 D"];
  const data = [[28, 18, 12], [32, 22, 20], [20, 25, 18], [38, 20, 24]];
  const max = 90;
  drawAxes(ctx.slide, x, y, w, h);
  const group = w / cats.length;
  data.forEach((parts, i) => {
    const bw = 0.66;
    const bx = x + i * group + group / 2 - bw / 2;
    let base = y + h;
    parts.forEach((v, j) => {
      const bh = (v / max) * (h - 0.25);
      rect(ctx.slide, bx, base - bh, bw, bh, {
        fill: seriesColors[j],
        line: false,
        objectName: ctx.target("growYUp", `stack_${i + 1}_${j + 1}`),
      });
      base -= bh;
    });
    chartLabel(ctx.slide, cats[i], bx - 0.22, y + h + 0.12, bw + 0.44, 0.16);
  });
  legend(ctx.slide, x + 7.3, y - 0.08, [["线上", C.primary], ["渠道", C.primary2], ["门店", C.accent]]);
}

function drawPercentStackedColumn(ctx) {
  const x = 1.55, y = 1.78, w = 10.3, h = 4.45;
  const cats = ["新客", "复购", "会员", "流失"];
  const data = [[45, 35, 20], [32, 44, 24], [25, 39, 36], [54, 28, 18]];
  drawAxes(ctx.slide, x, y, w, h);
  const group = w / cats.length;
  data.forEach((parts, i) => {
    const bw = 0.66;
    const bx = x + i * group + group / 2 - bw / 2;
    let base = y + h;
    parts.forEach((v, j) => {
      const bh = (v / 100) * (h - 0.2);
      rect(ctx.slide, bx, base - bh, bw, bh, {
        fill: seriesColors[j],
        line: false,
        objectName: ctx.target("growYUp", `pct_stack_${i + 1}_${j + 1}`),
      });
      base -= bh;
    });
    chartLabel(ctx.slide, cats[i], bx - 0.22, y + h + 0.12, bw + 0.44, 0.16);
  });
  legend(ctx.slide, x + 7.35, y - 0.08, [["低", C.primary], ["中", C.primary2], ["高", C.accent]]);
}

function drawHorizontalBar(ctx) {
  const x = 2.1, y = 1.78, w = 9.2, h = 4.55;
  const labels = ["智能客服", "数据产品", "内容工具", "交易系统", "基础设施", "运营后台"];
  const values = [92, 76, 68, 54, 45, 38];
  values.forEach((v, i) => {
    const yy = y + i * 0.66;
    line(ctx.slide, x, yy + 0.18, w, 0, { color: C.grid, width: 0.55 });
    txt(ctx.slide, labels[i], 1.05, yy + 0.06, 0.85, 0.18, { fontSize: 8.5, color: C.muted, align: "right" });
    addHBar(ctx, x, yy, (v / 100) * w, 0.36, seriesColors[i % seriesColors.length], `hbar_${i + 1}`);
    label(ctx, String(v), x + (v / 100) * w + 0.12, yy + 0.08, 0.35, 0.16, {
      fontSize: 8,
      bold: true,
      label: `hbar_${i + 1}_value`,
    });
  });
}

function drawButterfly(ctx) {
  const x0 = 6.62, y = 1.8, maxW = 4.25, h = 0.38;
  const labels = ["18-24", "25-34", "35-44", "45-54", "55+"];
  const left = [38, 62, 71, 54, 30];
  const right = [45, 66, 58, 42, 26];
  line(ctx.slide, x0, y - 0.05, 0, 3.8, { color: C.line, width: 1 });
  labels.forEach((l, i) => {
    const yy = y + i * 0.68;
    txt(ctx.slide, l, x0 - 0.3, yy + 0.08, 0.6, 0.16, { fontSize: 8, color: C.muted, align: "center" });
    addHBar(ctx, x0 - (left[i] / 80) * maxW, yy, (left[i] / 80) * maxW, h, C.primary2, `butterfly_left_${i + 1}`, "growXLeft");
    addHBar(ctx, x0, yy, (right[i] / 80) * maxW, h, C.orange, `butterfly_right_${i + 1}`, "growXRight");
  });
  legend(ctx.slide, 1.4, 1.45, [["A 组", C.primary2], ["B 组", C.orange]]);
}

function drawRadar(ctx) {
  const slide = ctx.slide;
  const cx = 6.7, cy = 3.9, r = 1.9;
  const dims = ["速度", "质量", "成本", "体验", "安全", "扩展"];
  for (let ring = 1; ring <= 4; ring += 1) {
    const pts = dims.map((_, i) => polar(cx, cy, (r * ring) / 4, -90 + (360 / dims.length) * i));
    for (let i = 0; i < pts.length; i += 1) {
      const a = pts[i], b = pts[(i + 1) % pts.length];
      trendLine(slide, a.x, a.y, b.x, b.y, { color: C.grid, width: 0.7 });
    }
  }
  dims.forEach((d, i) => {
    const p = polar(cx, cy, r, -90 + (360 / dims.length) * i);
    line(slide, cx, cy, p.x - cx, p.y - cy, { color: C.grid, width: 0.7 });
    const lp = polar(cx, cy, r + 0.42, -90 + (360 / dims.length) * i);
    txt(slide, d, lp.x - 0.28, lp.y - 0.08, 0.56, 0.16, { fontSize: 8, color: C.muted, align: "center" });
  });
  const values = [0.82, 0.68, 0.54, 0.88, 0.64, 0.72];
  const pts = values.map((v, i) => polar(cx, cy, r * v, -90 + (360 / dims.length) * i));
  poly(slide, Math.min(...pts.map((p) => p.x)), Math.min(...pts.map((p) => p.y)),
    Math.max(...pts.map((p) => p.x)) - Math.min(...pts.map((p) => p.x)),
    Math.max(...pts.map((p) => p.y)) - Math.min(...pts.map((p) => p.y)),
    normalizePoints(pts), {
      fill: C.primary,
      transparency: 18,
      lineColor: C.primary,
      lineWidth: 1.5,
      objectName: ctx.target("fade", "radar_area"),
    });
  pts.forEach((p, i) => ellipse(slide, p.x - 0.055, p.y - 0.055, 0.11, 0.11, {
    fill: C.primary,
    line: false,
    objectName: ctx.target("fade", `radar_point_${i + 1}`),
  }));
}

function drawRadialBars(ctx) {
  const cx = 6.65, cy = 3.95;
  const values = [76, 64, 88, 52, 70];
  values.forEach((v, i) => {
    const d = 3.8 - i * 0.46;
    arc(ctx.slide, cx - d / 2, cy - d / 2, d, d, -90, -90 + (v / 100) * 300, {
      fill: seriesColors[i],
      thickness: 0.18,
      objectName: ctx.target("fade", `radial_bar_${i + 1}`),
    });
    txt(ctx.slide, `${v}%`, cx + 2.05, cy - 1.55 + i * 0.36, 0.42, 0.14, {
      fontSize: 8,
      color: C.muted,
    });
  });
  ellipse(ctx.slide, cx - 0.55, cy - 0.55, 1.1, 1.1, { fill: C.surface, lineColor: C.grid });
  txt(ctx.slide, "环形\n进度", cx - 0.3, cy - 0.18, 0.6, 0.36, { fontSize: 12, bold: true, align: "center" });
}

function drawNightingale(ctx) {
  const cx = 6.65, cy = 3.9;
  const vals = [42, 68, 88, 54, 72, 35];
  const angle = 360 / vals.length;
  vals.forEach((v, i) => {
    const d = 1.15 + (v / 100) * 2.9;
    arc(ctx.slide, cx - d / 2, cy - d / 2, d, d, -90 + i * angle, -90 + (i + 0.92) * angle, {
      shape: pptx.ShapeType.pie,
      fill: seriesColors[i],
      lineColor: C.surface,
      lineWidth: 1,
      objectName: ctx.target("fade", `rose_${i + 1}`),
    });
  });
  ellipse(ctx.slide, cx - 0.2, cy - 0.2, 0.4, 0.4, { fill: C.surface, line: false });
}

function drawPie(ctx) {
  const cx = 6.6, cy = 3.85, d = 3.3;
  const vals = [38, 26, 18, 11, 7];
  let start = -90;
  vals.forEach((v, i) => {
    const end = start + (v / 100) * 360;
    arc(ctx.slide, cx - d / 2, cy - d / 2, d, d, start, end, {
      shape: pptx.ShapeType.pie,
      fill: seriesColors[i],
      lineColor: C.surface,
      lineWidth: 1.2,
      objectName: ctx.target("fade", `pie_slice_${i + 1}`),
    });
    start = end;
  });
  legend(ctx.slide, 9.1, 2.35, vals.map((v, i) => [`${String.fromCharCode(65 + i)} ${v}%`, seriesColors[i]]));
}

function drawDonut(ctx) {
  const cx = 6.55, cy = 3.82, d = 3.25;
  const vals = [34, 29, 21, 16];
  let start = -90;
  vals.forEach((v, i) => {
    const end = start + (v / 100) * 360;
    arc(ctx.slide, cx - d / 2, cy - d / 2, d, d, start, end, {
      fill: seriesColors[i],
      thickness: 0.42,
      lineColor: C.surface,
      lineWidth: 1,
      objectName: ctx.target("fade", `donut_slice_${i + 1}`),
    });
    start = end;
  });
  ellipse(ctx.slide, cx - 0.58, cy - 0.58, 1.16, 1.16, { fill: C.surface, line: false });
  txt(ctx.slide, "100%", cx - 0.32, cy - 0.11, 0.64, 0.2, { fontSize: 16, bold: true, align: "center" });
}

function drawWordCloud(ctx) {
  const words = [
    ["增长", 34, 5.7, 3.0, C.primary],
    ["用户", 24, 3.7, 3.5, C.primary2],
    ["留存", 22, 7.6, 3.65, C.accent],
    ["转化", 20, 5.2, 4.25, C.orange],
    ["体验", 18, 6.8, 2.42, C.rose],
    ["供给", 15, 4.15, 2.55, C.cyan],
    ["效率", 16, 8.15, 2.82, C.purple],
    ["品牌", 13, 4.62, 4.88, C.green],
    ["成本", 12, 7.78, 4.72, C.muted],
  ];
  words.forEach(([word, size, x, y, color], i) => {
    txt(ctx.slide, word, x, y, 1.35, 0.45, {
      fontSize: size,
      bold: true,
      color,
      align: "center",
      objectName: ctx.target("fade", `word_${i + 1}`),
    });
  });
}

function drawLineChart(ctx) {
  const x = 1.45, y = 1.75, w = 10.45, h = 4.55;
  const vals = [42, 48, 43, 62, 58, 72, 86];
  const pts = linePoints(vals, 90, x, y, w, h);
  drawAxes(ctx.slide, x, y, w, h);
  drawLineSeries(ctx, pts, C.primary2, "line");
  ["1月", "2月", "3月", "4月", "5月", "6月", "7月"].forEach((m, i) => {
    chartLabel(ctx.slide, m, pts[i].x - 0.18, y + h + 0.12, 0.36, 0.16);
  });
}

function drawAreaChart(ctx) {
  const x = 1.45, y = 1.75, w = 10.45, h = 4.55;
  const vals = [25, 37, 42, 55, 64, 72, 83];
  const pts = linePoints(vals, 90, x, y, w, h);
  drawAxes(ctx.slide, x, y, w, h);
  const areaPts = [{ x: pts[0].x, y: y + h }, ...pts, { x: pts.at(-1).x, y: y + h }];
  poly(ctx.slide, x, y, w, h, normalizePoints(areaPts), {
    fill: C.primary2,
    transparency: 72,
    line: false,
    objectName: ctx.target("fade", "area_fill"),
  });
  drawLineSeries(ctx, pts, C.primary2, "area_line");
}

function drawStackedArea(ctx) {
  drawAreaStack(ctx, false);
}

function drawPercentStackedArea(ctx) {
  drawAreaStack(ctx, true);
}

function drawAreaStack(ctx, percent) {
  const x = 1.45, y = 1.75, w = 10.45, h = 4.55;
  const data = [
    [20, 24, 28, 32, 37, 42],
    [16, 20, 23, 26, 29, 31],
    [10, 13, 18, 21, 23, 25],
  ];
  const totals = data[0].map((_, i) => data.reduce((s, row) => s + row[i], 0));
  const max = percent ? 100 : Math.max(...totals) * 1.08;
  drawAxes(ctx.slide, x, y, w, h);
  let lower = Array(data[0].length).fill(0);
  data.forEach((row, j) => {
    const upper = row.map((v, i) => lower[i] + (percent ? (v / totals[i]) * 100 : v));
    const upperPts = linePoints(upper, max, x, y, w, h);
    const lowerPts = linePoints(lower, max, x, y, w, h).reverse();
    poly(ctx.slide, x, y, w, h, normalizePoints([...upperPts, ...lowerPts]), {
      fill: seriesColors[j],
      transparency: j === 0 ? 35 : 45,
      lineColor: C.surface,
      lineWidth: 0.8,
      objectName: ctx.target("fade", `stacked_area_${j + 1}`),
    });
    lower = upper;
  });
}

function drawRegression(ctx) {
  const x = 1.55, y = 1.78, w = 10.3, h = 4.45;
  drawAxes(ctx.slide, x, y, w, h);
  const pts = [[12, 26], [22, 31], [29, 36], [41, 45], [52, 49], [63, 61], [72, 66], [82, 79], [91, 83]];
  pts.forEach(([px, py], i) => {
    const sx = x + (px / 100) * w;
    const sy = y + h - (py / 100) * h;
    ellipse(ctx.slide, sx - 0.07, sy - 0.07, 0.14, 0.14, {
      fill: C.primary2,
      line: false,
      objectName: ctx.target("fade", `reg_point_${i + 1}`),
    });
  });
  const curve = [
    { x: x + 0.4, y: y + h - 0.65 },
    { x: x + 3.9, y: y + h - 1.75 },
    { x: x + 7.2, y: y + h - 2.85 },
    { x: x + 10.0, y: y + h - 3.75 },
  ];
  for (let i = 0; i < curve.length - 1; i += 1) {
    trendLine(ctx.slide, curve[i].x, curve[i].y, curve[i + 1].x, curve[i + 1].y, {
      color: C.orange,
      width: 2.4,
      objectName: ctx.target("fade", `reg_curve_${i + 1}`),
    });
  }
}

function drawHistogram(ctx) {
  drawVBarFrame(ctx, ["0-10", "10-20", "20-30", "30-40", "40-50", "50+"], [12, 28, 44, 37, 22, 8], 50);
}

function drawScatter(ctx) {
  const x = 1.55, y = 1.78, w = 10.3, h = 4.45;
  drawAxes(ctx.slide, x, y, w, h);
  const pts = [[12, 20], [18, 38], [25, 30], [32, 52], [44, 48], [52, 66], [66, 57], [71, 74], [84, 78], [91, 88]];
  pts.forEach(([px, py], i) => {
    ellipse(ctx.slide, x + (px / 100) * w - 0.075, y + h - (py / 100) * h - 0.075, 0.15, 0.15, {
      fill: seriesColors[i % 3],
      line: false,
      objectName: ctx.target("fade", `scatter_${i + 1}`),
    });
  });
}

function drawBubble(ctx) {
  const x = 1.55, y = 1.78, w = 10.3, h = 4.45;
  drawAxes(ctx.slide, x, y, w, h);
  const pts = [[15, 26, 0.22], [28, 58, 0.36], [43, 44, 0.28], [57, 72, 0.44], [71, 62, 0.32], [84, 86, 0.5]];
  pts.forEach(([px, py, d], i) => {
    ellipse(ctx.slide, x + (px / 100) * w - d / 2, y + h - (py / 100) * h - d / 2, d, d, {
      fill: seriesColors[i % seriesColors.length],
      transparency: 24,
      lineColor: seriesColors[i % seriesColors.length],
      lineWidth: 1,
      objectName: ctx.target("fade", `bubble_${i + 1}`),
    });
  });
}

function drawHeatmap(ctx) {
  const x = 2.05, y = 1.75, size = 0.58;
  const rows = ["周一", "周二", "周三", "周四", "周五"];
  const cols = ["早", "中", "晚", "夜", "深夜", "凌晨", "清晨"];
  const vals = [
    [2, 4, 6, 7, 5, 3, 1],
    [3, 5, 8, 9, 6, 3, 2],
    [1, 3, 7, 8, 7, 4, 2],
    [2, 4, 6, 9, 8, 5, 3],
    [3, 6, 9, 10, 9, 6, 4],
  ];
  rows.forEach((r, i) => txt(ctx.slide, r, x - 0.55, y + i * size + 0.18, 0.45, 0.14, { fontSize: 8, color: C.muted, align: "right" }));
  cols.forEach((c, i) => txt(ctx.slide, c, x + i * size + 0.08, y - 0.32, 0.44, 0.14, { fontSize: 8, color: C.muted, align: "center" }));
  vals.forEach((row, i) => row.forEach((v, j) => {
    rect(ctx.slide, x + j * size, y + i * size, size - 0.045, size - 0.045, {
      fill: heatColor(v),
      line: false,
      objectName: ctx.target("fade", `heat_${i + 1}_${j + 1}`),
    });
  }));
}

function drawBoxPlot(ctx) {
  const x = 2.1, y = 1.75, w = 8.8, h = 4.5;
  drawAxes(ctx.slide, x, y, w, h);
  const groups = [
    [25, 42, 55, 68, 82],
    [18, 36, 48, 62, 76],
    [30, 50, 58, 73, 88],
    [22, 39, 49, 57, 70],
  ];
  groups.forEach((g, i) => {
    const cx = x + (i + 0.7) * (w / groups.length);
    const yy = g.map((v) => y + h - (v / 100) * h);
    line(ctx.slide, cx, yy[0], 0, yy[4] - yy[0], { color: C.muted, width: 1.1, objectName: ctx.target("fade", `box_whisker_${i + 1}`) });
    rect(ctx.slide, cx - 0.38, yy[3], 0.76, yy[1] - yy[3], {
      fill: seriesColors[i],
      transparency: 22,
      lineColor: seriesColors[i],
      objectName: ctx.target("fade", `box_${i + 1}`),
    });
    line(ctx.slide, cx - 0.38, yy[2], 0.76, 0, { color: C.ink, width: 1.2, objectName: ctx.target("fade", `box_median_${i + 1}`) });
    chartLabel(ctx.slide, `G${i + 1}`, cx - 0.18, y + h + 0.12, 0.36, 0.16);
  });
}

function drawArcDiagram(ctx) {
  const x = 2.1, y = 4.75, step = 1.18;
  for (let i = 0; i < 7; i += 1) {
    ellipse(ctx.slide, x + i * step - 0.08, y - 0.08, 0.16, 0.16, {
      fill: C.primary,
      line: false,
      objectName: ctx.target("fade", `arc_node_${i + 1}`),
    });
  }
  const links = [[0, 2], [1, 4], [2, 5], [3, 6], [0, 6], [4, 6]];
  links.forEach(([a, b], i) => {
    const xx = x + a * step;
    const ww = (b - a) * step;
    arc(ctx.slide, xx, y - ww / 2, ww, ww, 180, 360, {
      shape: pptx.ShapeType.arc,
      fill: C.surface,
      lineColor: seriesColors[i % seriesColors.length],
      lineWidth: 1.4,
      objectName: ctx.target("fade", `arc_link_${i + 1}`),
    });
  });
}

function drawChord(ctx) {
  const cx = 6.65, cy = 3.88, d = 3.45;
  const starts = [-90, -20, 55, 135, 215];
  starts.forEach((s, i) => arc(ctx.slide, cx - d / 2, cy - d / 2, d, d, s, s + 48, {
    fill: seriesColors[i],
    thickness: 0.2,
    objectName: ctx.target("fade", `chord_ring_${i + 1}`),
  }));
  const pairs = [[0, 2], [1, 4], [2, 3], [4, 0]];
  pairs.forEach(([a, b], i) => {
    const p1 = polar(cx, cy, 1.35, starts[a] + 24);
    const p2 = polar(cx, cy, 1.35, starts[b] + 24);
    trendLine(ctx.slide, p1.x, p1.y, p2.x, p2.y, {
      color: seriesColors[i],
      width: 5,
      transparency: 35,
      objectName: ctx.target("fade", `chord_link_${i + 1}`),
    });
  });
}

function drawSankey(ctx) {
  const nodes = [
    [1.5, 2.0, 0.28, 3.2, C.primary],
    [5.1, 1.65, 0.28, 1.45, C.primary2],
    [5.1, 3.65, 0.28, 1.2, C.accent],
    [9.0, 1.55, 0.28, 1.65, C.orange],
    [9.0, 3.7, 0.28, 1.1, C.rose],
  ];
  nodes.forEach((n, i) => rect(ctx.slide, ...n.slice(0, 4), { fill: n[4], line: false, objectName: ctx.target("fade", `sankey_node_${i + 1}`) }));
  ribbon(ctx, 1.78, 2.1, 5.1, 1.9, 0.7, C.primary2, "sankey_flow_1");
  ribbon(ctx, 1.78, 3.45, 5.1, 4.0, 0.55, C.accent, "sankey_flow_2");
  ribbon(ctx, 5.38, 1.9, 9.0, 1.95, 0.6, C.orange, "sankey_flow_3");
  ribbon(ctx, 5.38, 4.05, 9.0, 4.15, 0.45, C.rose, "sankey_flow_4");
  ribbon(ctx, 5.38, 2.65, 9.0, 4.45, 0.36, C.primary, "sankey_flow_5");
}

function drawTreemap(ctx) {
  const x = 1.45, y = 1.65, w = 10.5, h = 4.7;
  const rects = [
    [x, y, 4.2, 2.8, C.primary, "A"],
    [x, y + 2.8, 4.2, 1.9, C.primary2, "B"],
    [x + 4.2, y, 3.0, 2.0, C.accent, "C"],
    [x + 4.2, y + 2.0, 3.0, 2.7, C.orange, "D"],
    [x + 7.2, y, 3.3, 1.55, C.rose, "E"],
    [x + 7.2, y + 1.55, 1.65, 3.15, C.purple, "F"],
    [x + 8.85, y + 1.55, 1.65, 3.15, C.cyan, "G"],
  ];
  rects.forEach((r, i) => {
    rect(ctx.slide, r[0], r[1], r[2], r[3], { fill: r[4], lineColor: C.surface, lineWidth: 1.2, objectName: ctx.target("fade", `tree_${i + 1}`) });
    txt(ctx.slide, r[5], r[0] + 0.12, r[1] + 0.1, 0.4, 0.2, { fontSize: 11, bold: true, color: C.surface });
  });
}

function drawSunburst(ctx) {
  const cx = 6.65, cy = 3.9;
  ellipse(ctx.slide, cx - 0.48, cy - 0.48, 0.96, 0.96, {
    fill: C.primary,
    line: false,
    objectName: ctx.target("fade", "sunburst_core"),
  });
  const segs = [
    [-90, 20, C.primary2], [20, 145, C.accent], [145, 270, C.orange],
    [-90, -20, C.rose], [-20, 20, C.purple], [20, 80, C.cyan], [80, 145, C.green], [145, 210, C.primary], [210, 270, C.primary2],
  ];
  segs.forEach((s, i) => {
    const d = i < 3 ? 2.4 : 3.5;
    arc(ctx.slide, cx - d / 2, cy - d / 2, d, d, s[0], s[1], {
      fill: s[2],
      thickness: i < 3 ? 0.33 : 0.22,
      lineColor: C.surface,
      lineWidth: 0.8,
      objectName: ctx.target("fade", `sunburst_${i + 1}`),
    });
  });
}

function drawVenn(ctx) {
  const items = [
    [4.75, 2.55, 2.35, 2.35, C.primary2],
    [6.2, 2.55, 2.35, 2.35, C.orange],
    [5.48, 3.45, 2.35, 2.35, C.primary],
  ];
  items.forEach((it, i) => ellipse(ctx.slide, it[0], it[1], it[2], it[3], {
    fill: it[4],
    transparency: 44,
    lineColor: it[4],
    lineWidth: 1.4,
    objectName: ctx.target("fade", `venn_${i + 1}`),
  }));
  txt(ctx.slide, "A", 5.25, 3.15, 0.3, 0.2, { fontSize: 14, bold: true, color: C.primary2 });
  txt(ctx.slide, "B", 7.35, 3.15, 0.3, 0.2, { fontSize: 14, bold: true, color: C.orange });
  txt(ctx.slide, "C", 6.35, 4.95, 0.3, 0.2, { fontSize: 14, bold: true, color: C.primary });
}

function drawForceDirected(ctx) {
  const nodes = [
    [6.4, 3.6, 0.38, C.primary], [4.8, 2.5, 0.28, C.primary2], [7.9, 2.55, 0.32, C.orange],
    [5.1, 4.9, 0.24, C.accent], [8.2, 4.65, 0.26, C.rose], [3.7, 3.8, 0.22, C.cyan], [9.2, 3.7, 0.22, C.purple],
  ];
  const links = [[0, 1], [0, 2], [0, 3], [0, 4], [1, 5], [2, 6], [3, 5], [4, 6], [1, 3], [2, 4]];
  links.forEach(([a, b], i) => {
    trendLine(ctx.slide, nodes[a][0], nodes[a][1], nodes[b][0], nodes[b][1], {
      color: C.line,
      width: 1.1,
      objectName: ctx.target("fade", `force_link_${i + 1}`),
    });
  });
  nodes.forEach((n, i) => ellipse(ctx.slide, n[0] - n[2] / 2, n[1] - n[2] / 2, n[2], n[2], {
    fill: n[3],
    line: false,
    objectName: ctx.target("fade", `force_node_${i + 1}`),
  }));
}

function drawDotMap(ctx) {
  mapBase(ctx.slide, 3.0, 1.65, 6.8, 4.6);
  const pts = [[4.4, 2.2], [5.1, 2.8], [6.8, 2.5], [7.9, 3.0], [6.1, 3.6], [4.8, 4.3], [7.3, 4.5], [8.5, 4.1], [5.7, 5.2], [6.7, 5.1], [7.8, 5.4]];
  pts.forEach((p, i) => ellipse(ctx.slide, p[0] - 0.045, p[1] - 0.045, 0.09, 0.09, {
    fill: C.primary,
    line: false,
    objectName: ctx.target("fade", `dotmap_${i + 1}`),
  }));
}

function drawBubbleMap(ctx) {
  mapBase(ctx.slide, 3.0, 1.65, 6.8, 4.6);
  const pts = [[4.4, 2.4, 0.35], [5.8, 3.2, 0.55], [7.6, 2.9, 0.42], [7.2, 4.8, 0.68], [5.0, 5.0, 0.3]];
  pts.forEach((p, i) => ellipse(ctx.slide, p[0] - p[2] / 2, p[1] - p[2] / 2, p[2], p[2], {
    fill: seriesColors[i],
    transparency: 24,
    lineColor: seriesColors[i],
    objectName: ctx.target("fade", `bubblemap_${i + 1}`),
  }));
}

function drawChoropleth(ctx) {
  mapRegions(ctx, 3.0, 1.65, 6.8, 4.6);
}

function drawWaterfall(ctx) {
  const x = 1.55, y = 1.75, w = 10.3, h = 4.5, base = y + h - 1.05;
  drawAxes(ctx.slide, x, y, w, h);
  const steps = [60, 22, -16, 28, -12, 82];
  const labels = ["起点", "新增", "退款", "扩容", "折扣", "终点"];
  let current = 0;
  const gap = w / steps.length;
  steps.forEach((v, i) => {
    const isTotal = i === 0 || i === steps.length - 1;
    const start = isTotal ? 0 : current;
    const end = isTotal ? v : current + v;
    const topVal = Math.max(start, end);
    const bottomVal = Math.min(start, end);
    const bh = ((topVal - bottomVal) / 100) * (h - 0.3);
    const by = base - (topVal / 100) * (h - 0.3);
    const bx = x + i * gap + gap / 2 - 0.34;
    const color = isTotal ? C.primary : v >= 0 ? C.primary2 : C.red;
    rect(ctx.slide, bx, by, 0.68, bh || 0.04, {
      fill: color,
      line: false,
      objectName: ctx.target(v >= 0 ? "growYUp" : "growYDown", `waterfall_${i + 1}`),
    });
    chartLabel(ctx.slide, labels[i], bx - 0.1, y + h + 0.12, 0.88, 0.16);
    if (!isTotal) current += v;
  });
}

function drawFunnel(ctx) {
  const x = 3.8, y = 1.72, w = 5.7, layerH = 0.78;
  const widths = [5.7, 4.8, 3.8, 2.85, 1.95];
  const labels = ["曝光 100%", "访问 68%", "注册 42%", "试用 25%", "付费 14%"];
  widths.forEach((ww, i) => {
    const nx = x + (w - ww) / 2;
    poly(ctx.slide, nx, y + i * layerH, ww, layerH - 0.05, [
      { x: 0.04, y: 0 }, { x: 0.96, y: 0 }, { x: 0.86, y: 1 }, { x: 0.14, y: 1 }, { close: true },
    ], {
      fill: seriesColors[i],
      line: false,
      objectName: ctx.target("fade", `funnel_${i + 1}`),
    });
    label(ctx, labels[i], x + 2.02, y + i * layerH + 0.22, 1.7, 0.18, {
      fontSize: 9,
      bold: true,
      color: C.surface,
      align: "center",
      label: `funnel_label_${i + 1}`,
    });
  });
}

function drawCandlestick(ctx) {
  const x = 1.6, y = 1.72, w = 10.1, h = 4.55;
  drawAxes(ctx.slide, x, y, w, h);
  const data = [
    [44, 58, 39, 53], [53, 62, 49, 50], [50, 68, 48, 64], [64, 70, 55, 58],
    [58, 76, 56, 72], [72, 82, 67, 78], [78, 80, 62, 66],
  ];
  const gap = w / data.length;
  data.forEach(([open, high, low, close], i) => {
    const cx = x + i * gap + gap / 2;
    const yHigh = scaleY(high, 90, y, h);
    const yLow = scaleY(low, 90, y, h);
    const yOpen = scaleY(open, 90, y, h);
    const yClose = scaleY(close, 90, y, h);
    const up = close >= open;
    line(ctx.slide, cx, yHigh, 0, yLow - yHigh, {
      color: up ? C.green : C.red,
      width: 1.1,
      objectName: ctx.target("fade", `candle_wick_${i + 1}`),
    });
    rect(ctx.slide, cx - 0.18, Math.min(yOpen, yClose), 0.36, Math.abs(yClose - yOpen) || 0.05, {
      fill: up ? C.green : C.red,
      line: false,
      objectName: ctx.target(up ? "growYUp" : "growYDown", `candle_body_${i + 1}`),
    });
  });
}

function drawBarLineCombo(ctx) {
  const x = 1.5, y = 1.75, w = 10.35, h = 4.55;
  const bars = [38, 56, 48, 72, 64, 84];
  const lineVals = [22, 34, 30, 46, 42, 58];
  drawAxes(ctx.slide, x, y, w, h);
  const gap = w / bars.length;
  const pts = [];
  bars.forEach((v, i) => {
    const bx = x + i * gap + gap / 2 - 0.24;
    addBar(ctx, bx, y + h, 0.48, (v / 90) * (h - 0.2), C.primary2, `combo_bar_${i + 1}`);
    pts.push({ x: x + i * gap + gap / 2, y: y + h - (lineVals[i] / 70) * (h - 0.4) });
  });
  drawLineSeries(ctx, pts, C.orange, "combo_line");
}

function drawBarReferenceLine(ctx) {
  const x = 1.55, y = 1.78, w = 10.3, h = 4.45;
  const vals = [48, 62, 74, 52, 88, 69];
  drawVBarFrame(ctx, ["A", "B", "C", "D", "E", "F"], vals, 100, { x, y, w, h });
  const refY = y + h - 0.7 * h;
  line(ctx.slide, x, refY, w, 0, {
    color: C.red,
    width: 1.5,
    dashType: "dash",
    objectName: ctx.target("fade", "reference_line"),
  });
  label(ctx, "目标线 70", x + w + 0.12, refY - 0.08, 0.65, 0.16, { fontSize: 8, color: C.red, label: "reference_label" });
}

function drawPareto(ctx) {
  const x = 1.55, y = 1.78, w = 10.3, h = 4.45;
  const vals = [42, 26, 14, 9, 6, 3];
  drawAxes(ctx.slide, x, y, w, h);
  const gap = w / vals.length;
  let acc = 0;
  const pts = [];
  vals.forEach((v, i) => {
    const bx = x + i * gap + gap / 2 - 0.28;
    addBar(ctx, bx, y + h, 0.56, (v / 45) * (h - 0.2), C.primary2, `pareto_bar_${i + 1}`);
    acc += v;
    pts.push({ x: bx + 0.28, y: y + h - (acc / 100) * (h - 0.2) });
  });
  drawLineSeries(ctx, pts, C.orange, "pareto_line");
}

function drawDualLine(ctx) {
  const x = 1.45, y = 1.75, w = 10.45, h = 4.55;
  drawAxes(ctx.slide, x, y, w, h);
  const a = linePoints([30, 46, 42, 58, 66, 78], 90, x, y, w, h);
  const b = linePoints([24, 34, 48, 52, 61, 70], 90, x, y, w, h);
  drawLineSeries(ctx, a, C.primary2, "dual_line_a");
  drawLineSeries(ctx, b, C.orange, "dual_line_b");
  legend(ctx.slide, x + 7.7, y - 0.06, [["实际", C.primary2], ["计划", C.orange]]);
}

function drawChoroplethRanking(ctx) {
  mapRegions(ctx, 1.35, 1.75, 5.7, 4.25);
  const x = 8.0, y = 2.0;
  const names = ["华东", "华南", "华北", "西南", "海外"];
  const vals = [92, 78, 64, 52, 41];
  vals.forEach((v, i) => {
    txt(ctx.slide, names[i], x - 0.55, y + i * 0.55 + 0.07, 0.45, 0.14, { fontSize: 8, color: C.muted, align: "right" });
    addHBar(ctx, x, y + i * 0.55, (v / 100) * 3.6, 0.32, seriesColors[i], `rank_bar_${i + 1}`);
  });
}

function drawFunnelConversion(ctx) {
  drawFunnel(ctx);
  const x = 9.7, y = 2.0;
  const rates = ["68%", "62%", "60%", "56%"];
  rates.forEach((r, i) => {
    roundRect(ctx.slide, x, y + i * 0.68, 0.76, 0.32, {
      fill: C.goldSoft,
      line: false,
      objectName: ctx.target("fade", `conversion_pill_${i + 1}`),
    });
    label(ctx, r, x + 0.14, y + i * 0.68 + 0.09, 0.48, 0.12, {
      fontSize: 8,
      bold: true,
      color: C.accent,
      align: "center",
      label: `conversion_label_${i + 1}`,
    });
  });
}

function legend(slide, x, y, items) {
  items.forEach(([name, color], i) => {
    rect(slide, x + i * 0.86, y, 0.12, 0.12, { fill: color, line: false });
    txt(slide, name, x + i * 0.86 + 0.16, y - 0.01, 0.6, 0.13, { fontSize: 7.5, color: C.muted });
  });
}

function polar(cx, cy, r, deg) {
  const rad = (deg * Math.PI) / 180;
  return { x: cx + Math.cos(rad) * r, y: cy + Math.sin(rad) * r };
}

function normalizePoints(points) {
  const minX = Math.min(...points.map((p) => p.x));
  const minY = Math.min(...points.map((p) => p.y));
  const maxX = Math.max(...points.map((p) => p.x));
  const maxY = Math.max(...points.map((p) => p.y));
  const w = maxX - minX || 1;
  const h = maxY - minY || 1;
  return points.map((p, i) => ({ x: (p.x - minX) / w, y: (p.y - minY) / h, moveTo: i === 0 })).concat([{ close: true }]);
}

function linePoints(values, max, x, y, w, h) {
  return values.map((v, i) => ({
    x: x + (i / (values.length - 1)) * w,
    y: y + h - (v / max) * h,
  }));
}

function drawLineSeries(ctx, pts, color, labelPrefix) {
  for (let i = 0; i < pts.length - 1; i += 1) {
    trendLine(ctx.slide, pts[i].x, pts[i].y, pts[i + 1].x, pts[i + 1].y, {
      color,
      width: 2.1,
      objectName: ctx.target("fade", `${labelPrefix}_segment_${i + 1}`),
    });
  }
  pts.forEach((p, i) => ellipse(ctx.slide, p.x - 0.065, p.y - 0.065, 0.13, 0.13, {
    fill: color,
    line: false,
    objectName: ctx.target("fade", `${labelPrefix}_point_${i + 1}`),
  }));
}

function heatColor(v) {
  const colors = ["EEF4EF", "DCEDE5", "BDE0D4", "8FC9B8", "56A994", "0F6B57"];
  return colors[Math.min(colors.length - 1, Math.floor(v / 2))];
}

function ribbon(ctx, x1, y1, x2, y2, thick, color, name) {
  const dy = thick / 2;
  poly(ctx.slide, Math.min(x1, x2), Math.min(y1, y2) - dy, Math.abs(x2 - x1), Math.abs(y2 - y1) + thick, [
    { x: 0, y: y1 <= y2 ? 0 : 1 - thick / (Math.abs(y2 - y1) + thick) },
    { x: 1, y: y1 <= y2 ? 1 - thick / (Math.abs(y2 - y1) + thick) : 0 },
    { x: 1, y: y1 <= y2 ? 1 : thick / (Math.abs(y2 - y1) + thick) },
    { x: 0, y: y1 <= y2 ? thick / (Math.abs(y2 - y1) + thick) : 1 },
    { close: true },
  ], {
    fill: color,
    transparency: 52,
    line: false,
    objectName: ctx.target("fade", name),
  });
}

function mapBase(slide, x, y, w, h) {
  const pts = [
    { x: 0.12, y: 0.14 }, { x: 0.45, y: 0.03 }, { x: 0.82, y: 0.16 },
    { x: 0.92, y: 0.46 }, { x: 0.72, y: 0.82 }, { x: 0.36, y: 0.92 },
    { x: 0.08, y: 0.67 }, { close: true },
  ];
  poly(slide, x, y, w, h, pts, { fill: "EEF3EF", lineColor: C.line, lineWidth: 1 });
  line(slide, x + w * 0.26, y + h * 0.2, w * 0.43, h * 0.52, { color: C.line, width: 0.8 });
  line(slide, x + w * 0.58, y + h * 0.08, -w * 0.17, h * 0.78, { shape: pptx.ShapeType.lineInv, color: C.line, width: 0.8 });
}

function mapRegions(ctx, x, y, w, h) {
  const regions = [
    [[0.12, 0.14], [0.45, 0.03], [0.5, 0.42], [0.27, 0.48], [0.08, 0.35]],
    [[0.45, 0.03], [0.82, 0.16], [0.7, 0.48], [0.5, 0.42]],
    [[0.08, 0.35], [0.27, 0.48], [0.24, 0.78], [0.08, 0.67]],
    [[0.27, 0.48], [0.5, 0.42], [0.55, 0.75], [0.36, 0.92], [0.24, 0.78]],
    [[0.5, 0.42], [0.7, 0.48], [0.92, 0.46], [0.72, 0.82], [0.55, 0.75]],
  ];
  regions.forEach((r, i) => {
    poly(ctx.slide, x, y, w, h, r.map(([px, py], idx) => ({ x: px, y: py, moveTo: idx === 0 })).concat([{ close: true }]), {
      fill: [C.primary2, C.primary, C.accent, C.orange, C.rose][i],
      transparency: 8 + i * 5,
      lineColor: C.surface,
      lineWidth: 1.1,
      objectName: ctx.target("fade", `region_${i + 1}`),
    });
  });
}

async function ensureDir(dir) {
  await fs.mkdir(dir, { recursive: true });
}

function videoTimingFor(chartName) {
  const long = new Set([
    "分级统计地图（Choropleth）",
    "和弦图",
    "桑基图",
    "矩形树图",
    "旭日图",
    "力导向图",
  ]);
  return {
    fps: 12,
    durationMs: long.has(chartName) ? 3200 : 2400,
  };
}

async function recordVideoAsset(browser, spec) {
  const example = spec.officialExample;
  if (!example) {
    throw new Error(`Missing official example mapping for video chart: ${spec.chart}`);
  }
  const examplePath = path.join(officialDir, example);
  await fs.access(examplePath);

  const base = `${String(spec.slide).padStart(2, "0")}-${slug(spec.chart)}`;
  const localFrameDir = path.join(frameDir, base);
  const localVideoPath = path.join(videoDir, `${base}.mp4`);
  const localPosterPath = path.join(posterDir, `${base}.png`);
  await ensureDir(localFrameDir);
  await ensureDir(videoDir);
  await ensureDir(posterDir);

  const [videoExists, posterExists] = await Promise.all([
    fs.access(localVideoPath).then(() => true).catch(() => false),
    fs.access(localPosterPath).then(() => true).catch(() => false),
  ]);
  if (videoExists && posterExists) {
    const frameCount = (await fs.readdir(localFrameDir).catch(() => [])).filter((name) => name.endsWith(".png")).length;
    return {
      slide: spec.slide,
      chart: spec.chart,
      category: spec.category,
      mode: spec.mode,
      officialExample: example,
      officialUrl: spec.officialUrl,
      posterPath: localPosterPath,
      posterBase64: (await fs.readFile(localPosterPath)).toString("base64"),
      videoPath: localVideoPath,
      frameDir: localFrameDir,
      frameCount,
      fps: videoTimingFor(spec.chart).fps,
      durationMs: videoTimingFor(spec.chart).durationMs,
    };
  }

  const page = await browser.newPage({
    viewport: { width: 1060, height: 590 },
    deviceScaleFactor: 2,
  });

  const resourcePayload = {};
  if (example === "map-usa.js") {
    resourcePayload["USA.json"] = JSON.parse(
      await fs.readFile(path.join(officialDir, "USA.json"), "utf8"),
    );
  } else if (example === "graph-force.js") {
    resourcePayload["les-miserables.json"] = JSON.parse(
      await fs.readFile(path.join(officialDir, "les-miserables.json"), "utf8"),
    );
  }

  try {
    await page.setContent(`<!doctype html><html><head><meta charset="utf-8"><style>
      html, body { margin: 0; width: 100%; height: 100%; background: #fff; overflow: hidden; }
      #chart { width: 1060px; height: 590px; }
    </style></head><body><div id="chart"></div></body></html>`);
    await page.addScriptTag({ path: path.join(officialDir, "echarts.min.js") });
    await page.evaluate(({ payload }) => {
      window.ROOT_PATH = "https://echarts.apache.org";
      window.__resourcePayload = payload;
      window.__exampleReady = false;
      const dom = document.getElementById("chart");
      window.myChart = echarts.init(dom, null, { renderer: "svg" });
      const originalSetOption = window.myChart.setOption.bind(window.myChart);
      window.myChart.setOption = (...args) => {
        const result = originalSetOption(...args);
        window.__exampleReady = true;
        return result;
      };
      window.$ = {
        get(url, cb) {
          const key = String(url).split("?")[0].split("/").pop();
          const value = window.__resourcePayload[key];
          if (value == null) {
            throw new Error(`Missing resource for ${url}`);
          }
          setTimeout(() => cb(value), 0);
        },
        getJSON(url, cb) {
          return this.get(url, cb);
        },
      };
    }, { payload: resourcePayload });

    const exampleJs = await fs.readFile(examplePath, "utf8");
    await page.addScriptTag({ content: exampleJs });
    await page.evaluate(() => {
      if (!window.__exampleReady && window.option) {
        window.myChart.setOption(window.option);
      }
    });
    await page.waitForFunction(() => window.__exampleReady === true, null, {
      timeout: 5000,
    });

    await page.locator("#chart").screenshot({ path: localPosterPath });
    const timing = videoTimingFor(spec.chart);
    const frameCount = Math.max(18, Math.round((timing.durationMs / 1000) * timing.fps));
    const interval = frameCount > 1 ? timing.durationMs / (frameCount - 1) : timing.durationMs;
    for (let i = 0; i < frameCount; i += 1) {
      if (i > 0) {
        await page.waitForTimeout(interval);
      }
      await page.locator("#chart").screenshot({
        path: path.join(localFrameDir, `frame_${String(i).padStart(3, "0")}.png`),
      });
    }

    const ffmpeg = spawnSync(
      "ffmpeg",
      [
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-framerate",
        String(timing.fps),
        "-i",
        path.join(localFrameDir, "frame_%03d.png"),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        localVideoPath,
      ],
      { stdio: "pipe" },
    );
    if (ffmpeg.status !== 0) {
      throw new Error(`ffmpeg failed for ${spec.chart}: ${ffmpeg.stderr?.toString("utf8") || ""}`);
    }

    return {
      slide: spec.slide,
      chart: spec.chart,
      category: spec.category,
      mode: spec.mode,
      officialExample: example,
      officialUrl: spec.officialUrl,
      posterPath: localPosterPath,
      posterBase64: (await fs.readFile(localPosterPath)).toString("base64"),
      videoPath: localVideoPath,
      frameDir: localFrameDir,
      frameCount,
      fps: timing.fps,
      durationMs: timing.durationMs,
    };
  } finally {
    await page.close().catch(() => {});
  }
}

async function buildVideoAssets(browser) {
  const assets = new Map();
  for (const spec of chartSpecs.filter((item) => item.mode === "echarts-video")) {
    console.log(`render video asset: ${String(spec.slide).padStart(2, "0")} ${spec.chart} -> ${spec.officialExample}`);
    const asset = await recordVideoAsset(browser, spec);
    assets.set(spec.chart, asset);
  }
  return assets;
}

async function buildPreviewContactSheet(browser) {
  const ordered = [...videoAssets.values()].sort((a, b) => a.slide - b.slide);
  const page = await browser.newPage({
    viewport: { width: 1600, height: 2100 },
    deviceScaleFactor: 1,
  });
  try {
    const cards = ordered
      .map((asset) => {
        const src = `data:image/png;base64,${asset.posterBase64}`;
        return `<figure class="card">
          <img src="${src}" alt="${asset.chart}" />
          <figcaption><span>${String(asset.slide).padStart(2, "0")}</span>${asset.chart}</figcaption>
        </figure>`;
      })
      .join("");
    await page.setContent(`<!doctype html><html><head><meta charset="utf-8"><style>
      html, body { margin: 0; padding: 0; background: #f4f3ef; font-family: PingFang SC, Arial, sans-serif; }
      .wrap { width: 1600px; padding: 24px 28px 32px; box-sizing: border-box; }
      .title { font-size: 28px; font-weight: 800; color: #17211B; margin: 0 0 16px; }
      .sub { font-size: 14px; color: #5F6B63; margin: 0 0 22px; }
      .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }
      .card { margin: 0; background: #fff; border: 1px solid #C8D3CC; border-radius: 10px; overflow: hidden; box-shadow: 0 8px 24px rgba(23,33,27,0.06); }
      .card img { display: block; width: 100%; height: auto; }
      .card figcaption { display: flex; gap: 10px; align-items: baseline; padding: 12px 14px; font-size: 13px; color: #17211B; }
      .card figcaption span { color: #0F6B57; font-weight: 800; }
    </style></head><body>
      <div class="wrap">
        <div class="title">ECharts 官方示例复刻预览</div>
        <div class="sub">以下为视频模式页面的首帧海报，用于检查复杂图表的视觉和播放入口。</div>
        <div class="grid">${cards}</div>
      </div>
    </body></html>`);
    await page.screenshot({ path: previewPath, fullPage: true });
  } finally {
    await page.close().catch(() => {});
  }
}

async function buildPresentation(animated) {
  pptx = new pptxgen();
  configurePptx(
    pptx,
    animated
      ? "ECharts 官方动效复刻到 PPTX（动画版）"
      : "ECharts 官方动效复刻到 PPTX（静态版）",
  );
  buildVariant = animated ? "animated" : "static";
  for (const spec of chartSpecs) {
    addSlide(spec.chart, spec.category, spec.slide, spec.draw);
  }
  const outputPath = animated ? animatedPptxPath : staticPptxPath;
  await pptx.writeFile({ fileName: outputPath });
  return outputPath;
}

async function main() {
  await ensureDir(outDir);
  await ensureDir(videoDir);
  await ensureDir(posterDir);
  await ensureDir(frameDir);

  const browser = await chromium.launch({ headless: true });
  try {
    videoAssets = await buildVideoAssets(browser);
    await buildPreviewContactSheet(browser);
  } finally {
    await browser.close();
  }

  collectManifest = true;
  const staticOut = await buildPresentation(false);
  collectManifest = false;
  const animatedOut = await buildPresentation(true);

  await fs.writeFile(manifestPath, JSON.stringify(manifest, null, 2), "utf8");

  const animationReportPath = path.join(outDir, "animation-validation-report.json");
  const patchedAnimatedOut = path.join(outDir, "echarts-pptx-replica-animated.patched.pptx");
  const apply = spawnSync(
    bundledPython,
    [
      path.join(__dirname, "apply-pptx-animations.py"),
      animatedOut,
      patchedAnimatedOut,
      manifestPath,
      animationReportPath,
    ],
    { stdio: "inherit" },
  );
  if (apply.status !== 0) {
    throw new Error(`Animation patch failed with code ${apply.status ?? "unknown"}`);
  }
  await fs.rename(patchedAnimatedOut, animatedOut);

  const zipCheck = spawnSync("unzip", ["-t", animatedOut], { encoding: "utf8" });
  if (zipCheck.status !== 0) {
    throw new Error(`unzip validation failed: ${zipCheck.stderr || zipCheck.stdout || ""}`);
  }

  const validation = {
    staticOut,
    animatedOut,
    manifestPath,
    animationReportPath,
    previewPath,
    zipCheckStatus: zipCheck.status,
    zipCheckOutput: (zipCheck.stdout || "") + (zipCheck.stderr || ""),
    slideCount: chartSpecs.length,
    nativeCount: chartSpecs.filter((item) => item.mode === "native-ppt").length,
    videoCount: chartSpecs.filter((item) => item.mode === "echarts-video").length,
    videoAssets: [...videoAssets.values()].map((asset) => ({
      slide: asset.slide,
      chart: asset.chart,
      posterPath: asset.posterPath,
      videoPath: asset.videoPath,
      frameCount: asset.frameCount,
      fps: asset.fps,
      durationMs: asset.durationMs,
    })),
    officialExamplesDir: officialDir,
  };
  await fs.writeFile(validationPath, JSON.stringify(validation, null, 2), "utf8");

  console.log(staticOut);
  console.log(animatedOut);
  console.log(manifestPath);
  console.log(validationPath);
}

await main();
