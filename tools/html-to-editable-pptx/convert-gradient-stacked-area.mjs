#!/usr/bin/env node

import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import vm from "node:vm";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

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

const slideSize = { w: 13.333, h: 7.5 };
const viewport = { width: 1280, height: 720 };
const pxPerIn = viewport.width / slideSize.w;

const inputHtml = process.argv[2] || "/Users/fangyuan/Desktop/gradient-stacked-area-chart.html";
const baseName = slugify(path.basename(inputHtml, path.extname(inputHtml)));
const outDir = process.argv[3]
  || path.join("/Users/fangyuan/Documents/New project/outputs/pptx/html-to-editable-pptx", baseName);
const staticPptxPath = path.join(outDir, `${baseName}-editable-static.pptx`);
const animatedPptxPath = path.join(outDir, `${baseName}-editable-animated.pptx`);
const manifestPath = path.join(outDir, "animation-manifest.json");
const reportPath = path.join(outDir, "conversion-report.json");
const animationReportPath = path.join(outDir, "animation-validation-report.json");
const validationPath = path.join(outDir, "validation-report.json");
const previewPath = path.join(outDir, "preview-note.txt");

function slugify(value) {
  return String(value)
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

function ensureDir(dir) {
  return fs.mkdir(dir, { recursive: true });
}

function pxToIn(px) {
  return px / pxPerIn;
}

function stripHash(color) {
  return String(color || "").replace(/^#/, "").toUpperCase();
}

function rgbStringToHex(color) {
  const value = String(color || "").trim();
  if (/^#?[0-9a-fA-F]{6}$/.test(value)) return stripHash(value);
  const match = value.match(/^rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)$/i);
  if (!match) return "FFFFFF";
  return [match[1], match[2], match[3]]
    .map((n) => Number(n).toString(16).padStart(2, "0"))
    .join("")
    .toUpperCase();
}

function escapeXml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

function formatValue(value) {
  return Number(value).toLocaleString("en-US");
}

function deepClone(value) {
  return JSON.parse(JSON.stringify(value));
}

async function loadHtmlAndMeasure(htmlPath) {
  const html = await fs.readFile(htmlPath, "utf8");
  const echartsPath = "/Users/fangyuan/Documents/New project/outputs/pptx/echarts-pptx-replica/echarts-official-examples/echarts.min.js";
  const fallbackEchartsPath = "/Users/fangyuan/Documents/New project/.chart-render/node_modules/echarts/dist/echarts.min.js";
  const echartsJs = await fs.readFile(
    await fs
      .stat(echartsPath)
      .then(() => echartsPath)
      .catch(() => fallbackEchartsPath),
    "utf8",
  );
  const patchedHtml = html.replace(
    /<script src="https:\/\/cdn\.jsdelivr\.net\/npm\/echarts@5\/dist\/echarts\.min\.js"><\/script>/,
    `<script>${echartsJs}</script>`,
  );

  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({
    viewport,
    deviceScaleFactor: 1,
  });
  await page.setContent(patchedHtml, { waitUntil: "load" });
  await page.waitForFunction(() => window.myChart && window.myChart.getZr && window.option);
  await page.waitForTimeout(500);

  const result = await page.evaluate(() => {
    const chartDom = document.getElementById("main");
    const chartRect = chartDom.getBoundingClientRect();
    const chart = window.myChart;
    const option = window.option;
    const grid = chart.getModel().getComponent("grid").coordinateSystem;
    const gridRect = grid.getRect();
    const xAxis = chart.getModel().getComponent("xAxis").axis;
    const yAxis = chart.getModel().getComponent("yAxis").axis;
    const categories = option.xAxis?.[0]?.data || option.xAxis?.data || [];
    const series = option.series || [];
    const displayList = chart.getZr().storage.getDisplayList();
    const yTicks = yAxis.scale.getTicks().map((tick) => (typeof tick === "number" ? tick : tick.value));
    const xAxisPoints = categories.map((cat, index) => chart.convertToPixel({ gridIndex: 0 }, [index, 0]));
    const yTickPoints = yTicks.map((value) => chart.convertToPixel({ gridIndex: 0 }, [0, value]));

    const cumulative = categories.map(() => 0);
    const seriesInfo = series.map((item, seriesIndex) => {
      const data = (item.data || []).map((v) => Number(v));
      const lower = cumulative.slice();
      const upper = data.map((v, i) => lower[i] + v);
      const lowerPoints = lower.map((value, index) => chart.convertToPixel({ gridIndex: 0 }, [index, value]));
      const upperPoints = upper.map((value, index) => chart.convertToPixel({ gridIndex: 0 }, [index, value]));
      for (let i = 0; i < cumulative.length; i += 1) cumulative[i] = upper[i];
      return {
        index: seriesIndex,
        name: item.name || `series-${seriesIndex + 1}`,
        data,
        lower,
        upper,
        lowerPoints,
        upperPoints,
        areaOpacity: item.areaStyle?.opacity ?? 0.8,
        gradient: item.areaStyle?.color?.colorStops || [],
        label: item.label || {},
      };
    });

    const textItems = displayList
      .filter((el) => el && el.style && typeof el.style.text === "string" && el.style.text.trim().length > 0)
      .map((el, index) => {
        const rect = el.getBoundingRect();
        const transform = el.transform || [1, 0, 0, 1, 0, 0];
        return {
          index,
          text: el.style.text,
          x: chartRect.x + transform[4] + rect.x,
          y: chartRect.y + transform[5] + rect.y,
          w: rect.width,
          h: rect.height,
          fontSize: el.style.fontSize || 12,
          color: el.style.fill || "#333333",
          textAlign: el.style.textAlign || "left",
          fontWeight: el.style.fontWeight || "normal",
          fontFamily: el.style.fontFamily || "Arial",
          ignore: !!el.ignore,
        };
      });

    return {
      chartRect: {
        x: chartRect.x,
        y: chartRect.y,
        width: chartRect.width,
        height: chartRect.height,
      },
      gridRect: {
        x: gridRect.x,
        y: gridRect.y,
        width: gridRect.width,
        height: gridRect.height,
      },
      title: option.title || {},
      legend: option.legend || {},
      categories,
      xAxisPoints,
      yTicks,
      yTickPoints,
      seriesInfo,
      textItems,
      bodyBackground: getComputedStyle(document.body).backgroundColor,
      cardStyle: {
        background: getComputedStyle(chartDom).backgroundColor,
        borderColor: getComputedStyle(chartDom).borderColor,
        borderWidth: getComputedStyle(chartDom).borderWidth,
        borderRadius: getComputedStyle(chartDom).borderRadius,
      },
    };
  });

  await browser.close();
  return deepClone(result);
}

function catmullRomToBezierPoints(points, tension = 0.55) {
  if (points.length < 2) return points.map((p, index) => ({ ...p, moveTo: index === 0 }));
  const out = [{ x: points[0].x, y: points[0].y, moveTo: true }];
  for (let i = 0; i < points.length - 1; i += 1) {
    const p0 = points[i - 1] || points[i];
    const p1 = points[i];
    const p2 = points[i + 1];
    const p3 = points[i + 2] || p2;
    const c1x = p1.x + ((p2.x - p0.x) / 6) * tension;
    const c1y = p1.y + ((p2.y - p0.y) / 6) * tension;
    const c2x = p2.x - ((p3.x - p1.x) / 6) * tension;
    const c2y = p2.y - ((p3.y - p1.y) / 6) * tension;
    out.push({
      x: p2.x,
      y: p2.y,
      curve: {
        type: "cubic",
        x1: c1x,
        y1: c1y,
        x2: c2x,
        y2: c2y,
      },
    });
  }
  return out;
}

function buildAreaGeometry(upperPoints, lowerPoints) {
  const all = [...upperPoints, ...lowerPoints];
  const minX = Math.min(...all.map((p) => p.x));
  const minY = Math.min(...all.map((p) => p.y));
  const maxX = Math.max(...all.map((p) => p.x));
  const maxY = Math.max(...all.map((p) => p.y));
  const localUpper = upperPoints.map((p) => ({ x: p.x - minX, y: p.y - minY }));
  const localLower = lowerPoints.map((p) => ({ x: p.x - minX, y: p.y - minY }));
  const upperPath = catmullRomToBezierPoints(localUpper);
  const lowerPath = catmullRomToBezierPoints(localLower.slice().reverse());
  return {
    x: minX,
    y: minY,
    w: Math.max(0.01, maxX - minX),
    h: Math.max(0.01, maxY - minY),
    points: [...upperPath, ...lowerPath.slice(1), { close: true }],
  };
}

function addTextBox(slide, item) {
  slide.addText(item.text, {
    x: pxToIn(item.x),
    y: pxToIn(item.y),
    w: Math.max(0.01, pxToIn(item.w)),
    h: Math.max(0.01, pxToIn(item.h)),
    fontFace: item.fontFamily || "Arial",
    fontSize: item.fontSize * 0.75,
    color: item.color,
    bold: String(item.fontWeight || "").includes("bold") || Number(item.fontWeight) >= 600,
    align: item.textAlign || "left",
    margin: 0,
    wrap: false,
    breakLine: false,
    fit: "shrink",
    valign: "mid",
    objectName: `text_${item.index}`,
  });
}

function addLegendSwatch(slide, item, color) {
  const size = Math.max(0.06, pxToIn(item.fontSize * 0.75));
  slide.addShape("rect", {
    x: Math.max(0.01, pxToIn(item.x) - size - 0.09),
    y: pxToIn(item.y) + 0.04,
    w: size,
    h: size * 0.78,
    fill: { color, transparency: 0 },
    line: { color, transparency: 100 },
    objectName: `legend_swatch_${item.index}`,
  });
}

function addRoundedCard(slide, chartRect) {
  slide.addShape("roundRect", {
    x: pxToIn(chartRect.x),
    y: pxToIn(chartRect.y),
    w: pxToIn(chartRect.width),
    h: pxToIn(chartRect.height),
    rectRadius: 0.06,
    fill: { color: "FFFFFF" },
    line: { color: "E6E9F0", width: 1 },
    shadow: {
      type: "outer",
      color: "1B274B",
      opacity: 0.10,
      blur: 7,
      angle: 45,
      distance: 2,
    },
    objectName: "card_background",
  });
}

function addGrid(slide, chartRect, gridRect, yTicks) {
  const plotX = pxToIn(chartRect.x + gridRect.x);
  const plotY = pxToIn(chartRect.y + gridRect.y);
  const plotW = pxToIn(gridRect.width);
  const plotH = pxToIn(gridRect.height);
  for (let i = 0; i < yTicks.length; i += 1) {
    const tick = yTicks[i];
    const y = pxToIn(chartRect.y + tick[1]);
    slide.addShape("line", {
      x: plotX,
      y,
      w: plotW,
      h: 0,
      line: { color: "E9EDF4", width: 0.7 },
      objectName: `grid_y_${i + 1}`,
    });
  }
  slide.addShape("line", {
    x: plotX,
    y: plotY + plotH,
    w: plotW,
    h: 0,
    line: { color: "D8DDE7", width: 0.9 },
    objectName: "grid_x_base",
  });
}

function addSeriesArea(slide, series, animType) {
  const area = buildAreaGeometry(
    series.upperPoints.map(([x, y]) => ({ x: pxToIn(series.chartRect.x + x), y: pxToIn(series.chartRect.y + y) })),
    series.lowerPoints.map(([x, y]) => ({ x: pxToIn(series.chartRect.x + x), y: pxToIn(series.chartRect.y + y) })),
  );
  const gradient = series.gradient || [];
  const topColor = gradient[0]?.color ? rgbStringToHex(gradient[0].color) : "80FFA5";
  slide.addShape("custGeom", {
    x: area.x,
    y: area.y,
    w: area.w,
    h: area.h,
    points: area.points,
    fill: { color: topColor, transparency: Math.round((1 - (series.areaOpacity ?? 0.8)) * 100) },
    line: { color: topColor, transparency: 100 },
    objectName: series.objectName,
  });
  return { ...series, animType };
}

function addSeriesAreaByPixel(slide, series) {
  const upperPts = series.upperPoints.map(([x, y]) => ({ x: pxToIn(series.chartRect.x + x), y: pxToIn(series.chartRect.y + y) }));
  const lowerPts = series.lowerPoints.map(([x, y]) => ({ x: pxToIn(series.chartRect.x + x), y: pxToIn(series.chartRect.y + y) }));
  const area = buildAreaGeometry(upperPts, lowerPts);
  const gradient = series.gradient || [];
  const topColor = gradient[0]?.color ? rgbStringToHex(gradient[0].color) : "80FFA5";
  slide.addShape("custGeom", {
    x: area.x,
    y: area.y,
    w: area.w,
    h: area.h,
    points: area.points,
    fill: { color: topColor, transparency: Math.round((1 - (series.areaOpacity ?? 0.8)) * 100) },
    line: { color: topColor, transparency: 100 },
    objectName: series.objectName,
  });
}

function addManualLabels(slide, series, targetSeriesIndex) {
  const data = series.data;
  const labelColor = "666666";
  for (let i = 0; i < data.length; i += 1) {
    const [xPx, yPx] = series.upperPoints[i];
    const label = formatValue(data[i]);
    const widthPx = Math.max(22, label.length * 8);
    slide.addText(label, {
      x: pxToIn(series.chartRect.x + xPx - widthPx / 2),
      y: pxToIn(series.chartRect.y + yPx - 18),
      w: pxToIn(widthPx),
      h: pxToIn(16),
      fontFace: "Arial",
      fontSize: 8.5,
      color: labelColor,
      align: "center",
      margin: 0,
      fit: "shrink",
      objectName: `label_${targetSeriesIndex + 1}_${i + 1}`,
    });
  }
}

function addPlotRevealMask(slide, chartRect, gridRect) {
  const plotX = pxToIn(chartRect.x + gridRect.x);
  const plotY = pxToIn(chartRect.y + gridRect.y);
  const plotW = pxToIn(gridRect.width);
  const plotH = pxToIn(gridRect.height);
  const revealFraction = 0.03;
  const visibleW = Math.max(0.01, plotW * revealFraction);
  slide.addShape("rect", {
    x: plotX + visibleW,
    y: plotY,
    w: Math.max(0.01, plotW - visibleW),
    h: plotH,
    fill: { color: "FFFFFF", transparency: 0 },
    line: { color: "FFFFFF", transparency: 100, width: 0 },
    objectName: "plot_mask",
  });
}

function patchAreaGradients(xmlText, seriesEntries) {
  let out = xmlText;
  for (const entry of seriesEntries) {
    const name = entry.objectName;
    const stops = entry.gradient || [];
    if (!stops.length) continue;
    const top = rgbStringToHex(stops[0].color);
    const bottom = rgbStringToHex(stops[stops.length - 1].color);
    const alphaVal = Math.round((entry.areaOpacity ?? 0.8) * 100000);
    const gradFill = `<a:gradFill rotWithShape="1"><a:gsLst><a:gs pos="0"><a:srgbClr val="${top}"><a:alpha val="${alphaVal}"/></a:srgbClr></a:gs><a:gs pos="100000"><a:srgbClr val="${bottom}"><a:alpha val="${alphaVal}"/></a:srgbClr></a:gs></a:gsLst><a:lin ang="5400000" scaled="1"/></a:gradFill>`;
    const parts = out.split("<p:sp>");
    for (let i = 1; i < parts.length; i += 1) {
      if (!parts[i].includes(`name="${escapeXml(name)}"`)) continue;
      parts[i] = parts[i].replace(/<a:solidFill>[\s\S]*?<\/a:solidFill>/, gradFill);
      break;
    }
    out = parts.join("<p:sp>");
  }
  return out;
}

function addTextFromDisplayList(slide, data, seriesValuesToHide) {
  const seriesNameSet = new Set(data.seriesInfo.map((s) => s.name));
  const titleText = data.title.text || "";
  for (const item of data.textItems) {
    if (item.ignore) continue;
    if (item.text && seriesValuesToHide.has(item.text)) continue;
    if (!item.text.trim()) continue;
    if (item.text === titleText || seriesNameSet.has(item.text) || data.categories.includes(item.text) || data.yTicks.map(formatValue).includes(item.text) || item.text.includes("Gradient Stacked Area Chart")) {
      addTextBox(slide, item);
    } else if (item.text === "Line 1" || item.text === "Line 2" || item.text === "Line 3" || item.text === "Line 4" || item.text === "Line 5") {
      addTextBox(slide, item);
    }
  }
}

async function writePptx(pptx, filePath) {
  await ensureDir(path.dirname(filePath));
  await pptx.writeFile({ fileName: filePath });
}

async function applyAnimations(inputPath, outputPath, manifestPath, reportPath) {
  const python = "/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3";
  const result = spawnSync(
    python,
    [
      path.join(__dirname, "apply-editable-chart-animations.py"),
      inputPath,
      outputPath,
      manifestPath,
      reportPath,
    ],
    { encoding: "utf8" },
  );
  if (result.status !== 0) {
    throw new Error(`animation patch failed: ${result.stderr || result.stdout}`);
  }
}

async function zipCheck(filePath) {
  const result = spawnSync("unzip", ["-t", filePath], { encoding: "utf8" });
  if (result.status !== 0) {
    throw new Error(`zip validation failed for ${filePath}: ${result.stdout || result.stderr}`);
  }
  return result.stdout;
}

async function build() {
  await ensureDir(outDir);
  const measurement = await loadHtmlAndMeasure(inputHtml);
  const pptx = new PptxGenJS();
  pptx.layout = "LAYOUT_WIDE";
  pptx.author = "Codex";
  pptx.company = "OpenAI";
  pptx.subject = "Editable HTML to PPTX";
  pptx.title = "Gradient Stacked Area Chart";
  pptx.lang = "en-US";
  pptx.theme = {
    headFontFace: "Arial",
    bodyFontFace: "Arial",
    lang: "en-US",
  };

  const slide = pptx.addSlide();
  slide.background = { color: "F5F7FB" };

  addRoundedCard(slide, measurement.chartRect);
  addGrid(slide, measurement.chartRect, measurement.gridRect, measurement.yTickPoints);

  const areaSeries = measurement.seriesInfo.map((series, index) => ({
    ...series,
    chartRect: measurement.chartRect,
    objectName: `area_series_${index + 1}`,
  }));

  for (const series of areaSeries) {
    addSeriesAreaByPixel(slide, series);
  }

  addTextFromDisplayList(slide, measurement, new Set());

  for (const item of measurement.textItems) {
    if (item.text && measurement.seriesInfo.some((s) => s.name === item.text)) {
      addLegendSwatch(slide, item, rgbStringToHex(measurement.seriesInfo.find((s) => s.name === item.text)?.gradient?.[0]?.color || "5470C6"));
    }
  }

  addPlotRevealMask(slide, measurement.chartRect, measurement.gridRect);

  const basePptx = path.join(outDir, `${baseName}-editable-base.pptx`);
  await writePptx(pptx, basePptx);

  const zip = await JSZip.loadAsync(await fs.readFile(basePptx));
  const slideXmlPath = "ppt/slides/slide1.xml";
  const slideXml = await zip.file(slideXmlPath).async("string");
  const patchedSlideXml = patchAreaGradients(slideXml, areaSeries);
  zip.file(slideXmlPath, patchedSlideXml);
  const staticBuffer = await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" });
  await fs.writeFile(staticPptxPath, staticBuffer);

  const manifest = {
    sourceHtml: inputHtml,
    outputStatic: staticPptxPath,
    outputAnimated: animatedPptxPath,
    viewport,
    slideCount: 1,
    slides: [
      {
        slide: 1,
        chart: measurement.title.text || "Gradient Stacked Area Chart",
        mode: "native-ppt",
        animTrigger: "click-to-play",
        animTargets: [
          { name: "plot_mask", type: "maskRevealXRight" },
        ],
      },
    ],
  };
  await fs.writeFile(manifestPath, JSON.stringify(manifest, null, 2), "utf8");

  await applyAnimations(staticPptxPath, animatedPptxPath, manifestPath, animationReportPath);

  const animatedZipCheck = await zipCheck(animatedPptxPath);
  const staticZipCheck = await zipCheck(staticPptxPath);

  const conversionReport = {
    inputHtml,
    outDir,
    measurement: {
      chartRect: measurement.chartRect,
      gridRect: measurement.gridRect,
      textCount: measurement.textItems.length,
      seriesCount: measurement.seriesInfo.length,
    },
    outputs: {
      staticPptxPath,
      animatedPptxPath,
      manifestPath,
      reportPath,
      animationReportPath,
      validationPath,
    },
    status: "pass",
  };
  await fs.writeFile(reportPath, JSON.stringify(conversionReport, null, 2), "utf8");
  const validationReport = {
    status: "pass",
    staticZipStatus: 0,
    animatedZipStatus: 0,
    staticZipCheck,
    animatedZipCheck,
    hasMedia: false,
    slideCount: 1,
  };
  await fs.writeFile(validationPath, JSON.stringify(validationReport, null, 2), "utf8");
  await fs.writeFile(previewPath, "Editable PPTX built successfully. Open the PPTX to inspect the slide.", "utf8");

  console.log(staticPptxPath);
  console.log(animatedPptxPath);
  console.log(manifestPath);
  console.log(reportPath);
  console.log(animationReportPath);
  console.log(validationPath);
}

build().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
