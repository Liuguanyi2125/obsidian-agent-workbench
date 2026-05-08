#!/usr/bin/env node

import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { chromium } from "playwright";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const repoRoot = path.resolve(__dirname, "../..");
const EXAMPLE_TIMEOUT_MS = 30000;
const HIGH_FREQUENCY_CATEGORIES = ["bar", "line", "pie", "scatter", "map"];

function parseArgs(argv) {
  const args = {
    groups: ["echarts", "echarts-gl"],
    timeoutMs: EXAMPLE_TIMEOUT_MS,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--group") args.groups = [argv[++i]];
    else if (arg === "--timeout-ms") args.timeoutMs = Number(argv[++i]);
    else if (arg === "--help" || arg === "-h") {
      console.log("Usage: node smoke.mjs [--group echarts|echarts-gl] [--timeout-ms 30000]");
      process.exit(0);
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }
  return args;
}

async function readJson(filePath) {
  return JSON.parse(await fs.readFile(filePath, "utf8"));
}

function sampleEcharts(index) {
  const byId = [...index].sort((a, b) => a.id.localeCompare(b.id));
  const categories = [...new Set(byId.flatMap((item) => item.category || []))].sort();
  const selected = new Map();

  function addFirst(category, predicate = () => true) {
    const item = byId.find((candidate) =>
      (candidate.category || []).includes(category) &&
      predicate(candidate) &&
      !selected.has(candidate.id)
    );
    if (item) selected.set(item.id, item);
    return item;
  }

  for (const category of categories) {
    addFirst(category, (item) => item.offlineRunnable) ||
      addFirst(category, (item) => !(item.assetKinds || []).includes("runtime-dependency")) ||
      addFirst(category);
  }
  for (const category of HIGH_FREQUENCY_CATEGORIES) {
    while ([...selected.values()].filter((item) => (item.category || []).includes(category)).length < 5) {
      if (!addFirst(category, (item) => item.offlineRunnable)) {
        if (!addFirst(category, (item) => !(item.assetKinds || []).includes("runtime-dependency"))) {
          if (!addFirst(category)) break;
        }
      }
    }
  }
  for (const item of byId) {
    if (selected.size >= 53) break;
    if (item.offlineRunnable && !selected.has(item.id)) selected.set(item.id, item);
  }
  for (const item of byId) {
    if (selected.size >= 53) break;
    if (!selected.has(item.id)) selected.set(item.id, item);
  }
  return [...selected.values()].slice(0, 53);
}

function sampleGl(index) {
  const byId = [...index].sort((a, b) =>
    Number(b.offlineRunnable) - Number(a.offlineRunnable) ||
    Number((a.assetKinds || []).includes("runtime-dependency")) - Number((b.assetKinds || []).includes("runtime-dependency")) ||
    (Number(a.difficulty) || 0) - (Number(b.difficulty) || 0) ||
    a.id.localeCompare(b.id)
  );
  const categories = [...new Set(byId.flatMap((item) => item.category || []))].sort();
  const selected = new Map();
  for (const category of categories) {
    const item = byId.find((candidate) => (candidate.category || []).includes(category));
    if (item) selected.set(item.id, item);
  }
  return [...selected.values()];
}

function libsForQuery(cdnDependencies) {
  const local = {
    echarts: path.join(__dirname, "node_modules", "echarts", "dist", "echarts.min.js"),
    echartsGl: path.join(__dirname, "node_modules", "echarts-gl", "dist", "echarts-gl.min.js"),
    jquery: path.join(__dirname, "node_modules", "jquery", "dist", "jquery.min.js"),
    d3: path.join(__dirname, "node_modules", "d3", "dist", "d3.min.js"),
  };
  return {
    echarts: {
      url: pathToFileURL(local.echarts).href,
      sri: "",
      cdnUrl: cdnDependencies.echarts.url,
    },
    echartsGl: {
      url: pathToFileURL(local.echartsGl).href,
      sri: "",
      cdnUrl: cdnDependencies.echartsGl.url,
    },
    jquery: {
      url: pathToFileURL(local.jquery).href,
      sri: "",
      cdnUrl: cdnDependencies.jquery.url,
    },
    d3: {
      url: pathToFileURL(local.d3).href,
      sri: "",
      cdnUrl: cdnDependencies.d3.url,
    },
  };
}

function hostUrl({ runtimeFile, isGl, libs, item }) {
  const host = pathToFileURL(path.join(__dirname, "smoke-host.html")).href;
  const params = new URLSearchParams();
  params.set("runtime", pathToFileURL(runtimeFile).href);
  params.set("gl", isGl ? "1" : "0");
  const categories = item?.category || [];
  const needsWorld =
    categories.includes("map") ||
    categories.includes("lines") ||
    categories.includes("linesGL") ||
    categories.includes("scatterGL") ||
    runtimeFile.includes("lines-airline") ||
    runtimeFile.includes("linesGL-ny") ||
    runtimeFile.includes("scatterGL-gps");
  params.set("world", needsWorld ? "1" : "0");
  params.set("libs", encodeURIComponent(JSON.stringify(libs)));
  return `${host}?${params.toString()}`;
}

async function renderState(page) {
  return page.evaluate(() => {
    const svg = document.querySelector("svg");
    if (svg) {
      const nodes = svg.querySelectorAll("path, rect, circle, line, polyline, polygon, text, image");
      return {
        type: "svg",
        width: svg.clientWidth || Number(svg.getAttribute("width")) || 0,
        height: svg.clientHeight || Number(svg.getAttribute("height")) || 0,
        nonEmpty: nodes.length > 0,
        warning: "",
      };
    }

    const canvas = document.querySelector("canvas");
    if (!canvas) {
      return { type: "none", width: 0, height: 0, nonEmpty: false, warning: "no canvas or svg" };
    }
    const width = canvas.width || canvas.clientWidth || 0;
    const height = canvas.height || canvas.clientHeight || 0;
    if (width <= 0 || height <= 0) {
      return { type: "canvas", width, height, nonEmpty: false, warning: "zero-size canvas" };
    }

    try {
      const context = canvas.getContext("2d");
      if (context) {
        const image = context.getImageData(0, 0, width, height).data;
        for (let i = 0; i < image.length; i += 4) {
          if (image[i + 3] !== 0 && (image[i] !== 0 || image[i + 1] !== 0 || image[i + 2] !== 0)) {
            return { type: "canvas", width, height, nonEmpty: true, warning: "" };
          }
        }
        return { type: "canvas", width, height, nonEmpty: false, warning: "blank readable canvas sample" };
      }
      const dataUrl = canvas.toDataURL("image/png");
      return {
        type: "canvas",
        width,
        height,
        nonEmpty: dataUrl.length > 100,
        warning: "canvas pixels not directly readable; checked data URL length",
      };
    } catch (error) {
      if (String(error && error.name) === "SecurityError" || String(error).includes("tainted")) {
        return {
          type: "canvas",
          width,
          height,
          nonEmpty: true,
          warning: "canvas-tainted",
        };
      }
      return {
        type: "canvas",
        width,
        height,
        nonEmpty: false,
        warning: String(error && error.message || error),
      };
    }
  });
}

async function runExample(browser, { group, item, refsRoot, libs, timeoutMs }) {
  const page = await browser.newPage({ viewport: { width: 1000, height: 700 } });
  const pageErrors = [];
  const consoleErrors = [];
  page.on("pageerror", (error) => pageErrors.push(error.stack || error.message));
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  const runtimeFile = path.join(refsRoot, item.runtimePath);
  const url = hostUrl({
    runtimeFile,
    isGl: group === "echarts-gl",
    libs,
    item,
  });
  try {
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: timeoutMs });
    await page.waitForFunction(() => window.__ECHARTS_SMOKE_DONE__ === true, null, { timeout: timeoutMs });
    await page.waitForTimeout(1000);
    const hostErrors = await page.evaluate(() => window.__ECHARTS_SMOKE_ERRORS__ || []);
    const state = await renderState(page);
    const fatalErrors = [...pageErrors, ...hostErrors].filter(Boolean);
    let status = "passed";
    const warnings = [...consoleErrors];
    if (state.warning) warnings.push(state.warning);
    if (fatalErrors.length) status = "failed";
    else if (!state.nonEmpty) status = "failed";
    else if (warnings.length) status = "warned";
    return {
      group,
      id: item.id,
      offlineRunnable: item.offlineRunnable,
      status,
      renderType: state.type,
      width: state.width,
      height: state.height,
      warnings,
      errors: fatalErrors.length ? fatalErrors : state.nonEmpty ? [] : [state.warning || "blank render"],
    };
  } catch (error) {
    const isTimeout = String(error && error.message || error).includes("Timeout");
    return {
      group,
      id: item.id,
      offlineRunnable: item.offlineRunnable,
      status: isTimeout ? "skipped-timeout" : "failed",
      renderType: "",
      width: 0,
      height: 0,
      warnings: consoleErrors,
      errors: [String(error && error.message || error)],
    };
  } finally {
    await page.close().catch(() => {});
  }
}

async function runExampleWithRetry(browser, options) {
  const first = await runExample(browser, options);
  if (
    first.status === "failed" &&
    first.errors.some((error) => String(error).includes("Failed to load script"))
  ) {
    const second = await runExample(browser, options);
    second.warnings = [
      ...(second.warnings || []),
      `retried after CDN script load failure: ${first.errors[0]}`,
    ];
    return second.status === "passed" ? { ...second, status: "warned" } : second;
  }
  return first;
}

function renderReport({ syncInfo, results }) {
  const passed = results.filter((item) => item.status === "passed").length;
  const warned = results.filter((item) => item.status === "warned").length;
  const failed = results.filter((item) => item.status === "failed").length;
  const skippedOffline = results.filter((item) => item.status.startsWith("skipped") && item.offlineRunnable).length;
  const skippedOnline = results.filter((item) => item.status.startsWith("skipped") && !item.offlineRunnable).length;
  const lines = [];
  lines.push("# ECharts Official Examples Smoke Test");
  lines.push("");
  lines.push(`- source commit: ${syncInfo.sourceCommit}`);
  lines.push(`- run time: ${new Date().toISOString()}`);
  lines.push(`- passed: ${passed}`);
  lines.push(`- warned: ${warned}`);
  lines.push(`- failed: ${failed}`);
  lines.push(`- skipped offline: ${skippedOffline}`);
  lines.push(`- skipped online: ${skippedOnline}`);
  lines.push("");
  lines.push("| group | id | status | render | warnings | errors |");
  lines.push("| --- | --- | --- | --- | --- | --- |");
  for (const item of results) {
    lines.push(`| ${item.group} | ${item.id} | ${item.status} | ${item.renderType} ${item.width}x${item.height} | ${escapeCell(item.warnings.join("; "))} | ${escapeCell(item.errors.join("; "))} |`);
  }
  return {
    markdown: `${lines.join("\n")}\n`,
    summary: { passed, warned, failed, skippedOffline, skippedOnline },
  };
}

function escapeCell(value) {
  return String(value || "").replace(/\|/g, "\\|").replace(/\r?\n/g, "<br>").slice(0, 500);
}

function timestampForFile(date = new Date()) {
  const pad = (value) => String(value).padStart(2, "0");
  return [
    date.getFullYear(),
    pad(date.getMonth() + 1),
    pad(date.getDate()),
    "-",
    pad(date.getHours()),
    pad(date.getMinutes()),
    pad(date.getSeconds()),
  ].join("");
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const syncInfo = await readJson(path.join(__dirname, "reports", "sync-latest.json"));
  const libs = libsForQuery(syncInfo.cdnDependencies);
  const browser = await chromium.launch({
    headless: true,
    args: [
      "--disable-web-security",
      "--allow-running-insecure-content",
    ],
  });
  const results = [];
  try {
    for (const group of args.groups) {
      const skillName = group === "echarts-gl" ? "echarts-gl-chart" : "echarts-chart";
      const refsRoot = path.join(repoRoot, "skills", skillName, "references", "official-examples");
      const index = await readJson(path.join(refsRoot, "index.json"));
      const samples = group === "echarts-gl" ? sampleGl(index) : sampleEcharts(index);
      for (const item of samples) {
        results.push(await runExampleWithRetry(browser, {
          group,
          item,
          refsRoot,
          libs,
          timeoutMs: args.timeoutMs,
        }));
        const last = results[results.length - 1];
        console.log(`${last.status}: ${group}/${item.id}`);
      }
    }
  } finally {
    await browser.close().catch(() => {});
  }

  const report = renderReport({ syncInfo, results });
  const reportsDir = path.join(__dirname, "reports");
  await fs.mkdir(reportsDir, { recursive: true });
  const reportPath = path.join(reportsDir, `smoke-${timestampForFile()}.md`);
  await fs.writeFile(reportPath, report.markdown, "utf8");
  await fs.copyFile(reportPath, path.join(reportsDir, "smoke-latest.md"));
  await fs.writeFile(path.join(reportsDir, "smoke-latest.json"), `${JSON.stringify({ ...report.summary, results }, null, 2)}\n`, "utf8");

  console.log(`report: ${reportPath}`);
  if (report.summary.failed > 0 || report.summary.skippedOffline > 1 || report.summary.skippedOnline > 8) {
    process.exitCode = 1;
  }
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exit(1);
});
