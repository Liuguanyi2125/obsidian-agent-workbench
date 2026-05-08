#!/usr/bin/env node

import crypto from "node:crypto";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import * as ts from "typescript";

const REPO_URL = "https://github.com/apache/echarts-examples.git";
const SOURCE_REF = "refs/heads/gh-pages";
const EXAMPLES_BASE_URL = "https://echarts.apache.org/examples";
const CREDIT_LINK_URLS = new Set([
  "http://www.census.gov/popest/data/datasets.html",
  "https://worldcoffeeresearch.org/work/sensory-lexicon/",
]);

const FALLBACK_CDN = {
  echarts: "5.5.0",
  echartsGl: "2.0.9",
  jquery: "3.7.1",
  d3: "7.9.0",
};

const CDN_FILES = {
  echarts: { packageName: "echarts", file: "dist/echarts.min.js" },
  echartsGl: { packageName: "echarts-gl", file: "dist/echarts-gl.min.js" },
  jquery: { packageName: "jquery", file: "dist/jquery.min.js" },
  d3: { packageName: "d3", file: "dist/d3.min.js" },
};

const GROUPS = [
  {
    name: "echarts",
    skillName: "echarts-chart",
    metadataPath: "src/data/chart-list-data.js",
    codePrefix: "public/examples/ts",
    expectedCount: 377,
    expectedCategoryCount: 33,
    officialUrl: (id) => `${EXAMPLES_BASE_URL}/zh/editor.html?c=${encodeURIComponent(id)}`,
  },
  {
    name: "echarts-gl",
    skillName: "echarts-gl-chart",
    metadataPath: "src/data/chart-list-data-gl.js",
    codePrefix: "public/examples/ts/gl",
    expectedCount: 59,
    expectedCategoryCount: 12,
    officialUrl: (id) => `${EXAMPLES_BASE_URL}/zh/editor.html?c=${encodeURIComponent(id)}&gl=1`,
  },
];

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const repoRoot = path.resolve(__dirname, "../..");

function run(command, args, options = {}) {
  return execFileSync(command, args, {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
    ...options,
  }).trim();
}

function gitBranchName(ref) {
  const prefix = "refs/heads/";
  if (!ref.startsWith(prefix)) {
    throw new Error(`Only branch refs are supported: ${ref}`);
  }
  return ref.slice(prefix.length);
}

function parseArgs(argv) {
  const args = {
    repo: REPO_URL,
    ref: SOURCE_REF,
    sourceCommit: null,
    skipSkillMap: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--repo") args.repo = argv[++i];
    else if (arg === "--ref") args.ref = argv[++i];
    else if (arg === "--source-commit") args.sourceCommit = argv[++i];
    else if (arg === "--skip-skill-map") args.skipSkillMap = true;
    else if (arg === "--help" || arg === "-h") {
      console.log("Usage: node sync.mjs [--source-commit SHA] [--repo URL] [--ref refs/heads/gh-pages]");
      process.exit(0);
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }
  return args;
}

function sourceCommitFromAudit() {
  const auditPath = path.join(__dirname, "reports", "audit-latest.md");
  const text = readFileSync(auditPath, "utf8");
  const match = text.match(/\|\s*source commit\s*\|\s*([a-f0-9]{40})\s*\|/);
  if (!match) throw new Error(`Cannot find source commit in ${auditPath}`);
  return match[1];
}

function parseCorsResultsFromAudit() {
  const auditPath = path.join(__dirname, "reports", "audit-latest.md");
  const text = readFileSync(auditPath, "utf8");
  const rows = new Map();
  const section = text.split("## CORS HEAD Checks")[1]?.split("\n## ")[0] || "";
  for (const line of section.split(/\r?\n/)) {
    if (!line.startsWith("| ")) continue;
    if (line.includes("| status |") || line.includes("| --- |")) continue;
    const cells = line
      .slice(1, -1)
      .split("|")
      .map((cell) => cell.trim());
    if (cells.length < 6) continue;
    const [status, ok, accessControlAllowOrigin, contentType, url, error] = cells;
    if (!/^https?:\/\//.test(url)) continue;
    rows.set(url, {
      status,
      ok: ok === "true",
      accessControlAllowOrigin,
      contentType,
      url,
      error,
    });
  }
  return rows;
}

async function pathExists(value) {
  try {
    await fs.access(value);
    return true;
  } catch {
    return false;
  }
}

async function cloneAtCommit({ repo, ref, sourceCommit, targetDir }) {
  run("git", [
    "clone",
    "--filter=blob:none",
    "--sparse",
    "--no-checkout",
    "--branch",
    gitBranchName(ref),
    "--single-branch",
    repo,
    targetDir,
  ]);
  run("git", [
    "-C",
    targetDir,
    "sparse-checkout",
    "set",
    "src/data",
    "public/examples/ts",
    "LICENSE",
    "package.json",
  ]);
  run("git", ["-C", targetDir, "fetch", "--depth", "1", "origin", sourceCommit]);
  run("git", ["-C", targetDir, "checkout", "--detach", sourceCommit]);
}

function loadListData(filePath) {
  const source = readFileSync(filePath, "utf8");
  const transpiled = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2020,
      esModuleInterop: true,
    },
    fileName: filePath,
    reportDiagnostics: true,
  });
  const errors = (transpiled.diagnostics || []).filter(
    (diagnostic) => diagnostic.category === ts.DiagnosticCategory.Error,
  );
  if (errors.length) {
    throw new Error(`Failed to transpile metadata ${filePath}: ${formatDiagnostics(errors)}`);
  }
  const exportsObject = {};
  const sandbox = {
    exports: exportsObject,
    module: { exports: exportsObject },
    require: (specifier) => {
      throw new Error(`Metadata import is not allowed: ${specifier}`);
    },
  };
  vm.runInNewContext(transpiled.outputText, sandbox, { filename: filePath });
  const value = sandbox.module.exports?.default ?? sandbox.exports?.default ?? sandbox.module.exports;
  if (!Array.isArray(value)) throw new Error(`Metadata did not evaluate to an array: ${filePath}`);
  return value;
}

function scriptKindForPath(filePath) {
  return filePath.endsWith(".ts") ? ts.ScriptKind.TS : ts.ScriptKind.JS;
}

function normalizeModuleSyntax(source, fileName) {
  const sourceFile = ts.createSourceFile(fileName, source, ts.ScriptTarget.Latest, true, scriptKindForPath(fileName));
  const removals = [];
  const addRemoval = (start, end) => {
    if (start < end) removals.push([start, end]);
  };
  function visit(node) {
    if (
      ts.isImportDeclaration(node) ||
      ts.isImportEqualsDeclaration(node) ||
      ts.isExportDeclaration(node) ||
      ts.isExportAssignment(node)
    ) {
      addRemoval(node.getFullStart(), node.getEnd());
      return;
    }
    if (node.modifiers?.length) {
      for (const modifier of node.modifiers) {
        if (modifier.kind === ts.SyntaxKind.ExportKeyword || modifier.kind === ts.SyntaxKind.DefaultKeyword) {
          addRemoval(modifier.getStart(sourceFile), modifier.getEnd());
        }
      }
    }
    ts.forEachChild(node, visit);
  }
  visit(sourceFile);
  return applyRemovals(source, removals);
}

function collectImportExportNodes(source, fileName, scriptKind = scriptKindForPath(fileName)) {
  const sourceFile = ts.createSourceFile(fileName, source, ts.ScriptTarget.Latest, true, scriptKind);
  const nodes = [];
  function visit(node) {
    if (
      ts.isImportDeclaration(node) ||
      ts.isImportEqualsDeclaration(node) ||
      ts.isExportDeclaration(node) ||
      ts.isExportAssignment(node)
    ) {
      nodes.push({
        kind: ts.SyntaxKind[node.kind],
        text: compactText(node.getText(sourceFile)),
        line: sourceFile.getLineAndCharacterOfPosition(node.getStart(sourceFile)).line + 1,
      });
    }
    ts.forEachChild(node, visit);
  }
  visit(sourceFile);
  return nodes;
}

function applyRemovals(source, removals) {
  const sorted = removals
    .sort((a, b) => b[0] - a[0])
    .filter(([start, end], index, arr) => {
      const previous = arr[index - 1];
      return !previous || !(start >= previous[0] && end <= previous[1]);
    });
  let result = source;
  for (const [start, end] of sorted) {
    result = result.slice(0, start) + result.slice(end);
  }
  return result;
}

function transpileExample(source, fileName) {
  const normalized = normalizeModuleSyntax(source, fileName);
  const result = ts.transpileModule(normalized, {
    compilerOptions: {
      module: ts.ModuleKind.None,
      target: ts.ScriptTarget.ES2017,
      removeComments: false,
    },
    fileName,
    reportDiagnostics: true,
  });
  const diagnostics = (result.diagnostics || []).filter(
    (diagnostic) => diagnostic.category === ts.DiagnosticCategory.Error,
  );
  const importExportNodes = collectImportExportNodes(result.outputText, `${fileName}.runtime.js`, ts.ScriptKind.JS);
  return {
    outputText: result.outputText,
    diagnostics,
    importExportNodes,
  };
}

function rootPathInfo(source, fileName) {
  const sourceFile = ts.createSourceFile(fileName, source, ts.ScriptTarget.Latest, true, scriptKindForPath(fileName));
  let referenced = false;
  let declared = false;
  function visit(node) {
    if (ts.isIdentifier(node) && node.text === "ROOT_PATH") referenced = true;
    if (ts.isVariableDeclaration(node) && ts.isIdentifier(node.name) && node.name.text === "ROOT_PATH") declared = true;
    if (ts.isFunctionDeclaration(node) || ts.isFunctionExpression(node) || ts.isArrowFunction(node)) {
      for (const parameter of node.parameters || []) {
        if (ts.isIdentifier(parameter.name) && parameter.name.text === "ROOT_PATH") declared = true;
      }
    }
    ts.forEachChild(node, visit);
  }
  visit(sourceFile);
  return { referenced, declared, inject: referenced && !declared };
}

function scanExternalAssets(source, fileName, corsByUrl) {
  const sourceFile = ts.createSourceFile(fileName, source, ts.ScriptTarget.Latest, true, scriptKindForPath(fileName));
  const assets = new Map();
  const callFlags = new Set();
  let hasRootPath = false;
  let hasDataAssetString = false;
  let hasBMap = false;
  let hasEcStat = false;
  let hasCdnPath = false;
  let hasGetScript = false;
  const mapNames = new Set();
  const registeredMapNames = new Set();

  function addAsset(asset) {
    const key = `${asset.assetKind}:${asset.url || ""}:${asset.detail || ""}`;
    if (!assets.has(key)) assets.set(key, asset);
  }

  function corsStatusFor(url) {
    if (!url) return "not-applicable";
    const result = corsByUrl.get(url);
    if (!result) return "not-checked";
    if (result.status === "TIMEOUT") return "timeout";
    if (result.ok) return "ok";
    return "failed";
  }

  function addUrlAsset(url, detail) {
    const normalized = normalizeUrl(url);
    let assetKind = "remote-data";
    if (CREDIT_LINK_URLS.has(normalized)) assetKind = "credit-link";
    if (
      normalized.includes("/examples/data/asset/") ||
      normalized.includes("/examples/data-gl/asset/") ||
      normalized.includes("data/asset/") ||
      normalized.includes("data-gl/asset/")
    ) {
      assetKind = "data-asset";
    }
    addAsset({
      assetKind,
      url: normalized,
      detail: detail || normalized,
      corsCheckStatus: corsStatusFor(normalized),
    });
  }

  function recordString(text) {
    if (!text) return;
    if (text.includes("ROOT_PATH")) hasRootPath = true;
    if (text.includes("CDN_PATH")) hasCdnPath = true;
    if (text.includes("ecStat")) hasEcStat = true;
    if (
      text.includes("data/asset/") ||
      text.includes("/data/asset/") ||
      text.includes("data-gl/asset/") ||
      text.includes("/data-gl/asset/")
    ) {
      hasDataAssetString = true;
      addAsset({
        assetKind: "data-asset",
        url: toCorsUrl(text),
        detail: compactText(text),
        corsCheckStatus: corsStatusFor(toCorsUrl(text)),
      });
    }
    const urls = text.match(/https?:\/\/[^\s"'`),\]}]+/g) || [];
    for (const url of urls) addUrlAsset(url, text);
    if (text.includes("BMap") || text.includes("bmap")) hasBMap = true;
  }

  function propertyName(node) {
    if (ts.isPropertyAccessExpression(node)) return node.name.text;
    if (ts.isElementAccessExpression(node) && ts.isStringLiteralLike(node.argumentExpression)) {
      return node.argumentExpression.text;
    }
    return null;
  }

  function receiverText(node) {
    if (ts.isPropertyAccessExpression(node) || ts.isElementAccessExpression(node)) {
      return node.expression.getText(sourceFile);
    }
    return "";
  }

  function isJQueryAccess(node) {
    const receiver = receiverText(node);
    return receiver === "$" || receiver === "jQuery";
  }

  function callText(node) {
    return compactText(node.getText(sourceFile));
  }

  function visit(node) {
    if (ts.isIdentifier(node)) {
      if (node.text === "ROOT_PATH") hasRootPath = true;
      if (node.text === "CDN_PATH") hasCdnPath = true;
      if (node.text === "ecStat") hasEcStat = true;
      if (node.text === "BMap" || node.text === "bmap") hasBMap = true;
    } else if (ts.isStringLiteralLike(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
      recordString(node.text);
    } else if (ts.isTemplateExpression(node)) {
      recordString(node.head.text);
      for (const span of node.templateSpans) recordString(span.literal.text);
    } else if (ts.isCallExpression(node)) {
      const expr = node.expression;
      if (
        ts.isPropertyAccessExpression(expr) &&
        expr.expression.getText(sourceFile) === "echarts" &&
        expr.name.text === "registerMap" &&
        node.arguments.length &&
        ts.isStringLiteralLike(node.arguments[0])
      ) {
        registeredMapNames.add(node.arguments[0].text);
      }
      if (ts.isIdentifier(expr) && expr.text === "fetch") {
        callFlags.add("fetch");
      }
      if (ts.isPropertyAccessExpression(expr) || ts.isElementAccessExpression(expr)) {
        const prop = propertyName(expr);
        const text = expr.getText(sourceFile);
        if (["get", "getJSON", "ajax"].includes(prop) && isJQueryAccess(expr)) {
          callFlags.add(prop === "ajax" ? "$.ajax" : `$.${prop}`);
        }
        if (prop === "getScript" && isJQueryAccess(expr)) {
          hasGetScript = true;
        }
        if (["csv", "json"].includes(prop) && text.startsWith("d3.")) {
          callFlags.add(`d3.${prop}`);
        }
      }
      for (const argument of node.arguments || []) {
        if (ts.isStringLiteralLike(argument) || ts.isNoSubstitutionTemplateLiteral(argument)) {
          recordString(argument.text);
        }
      }
    } else if (ts.isPropertyAssignment(node)) {
      const name = ts.isIdentifier(node.name) || ts.isStringLiteralLike(node.name) ? node.name.text : "";
      if ((name === "map" || name === "mapType") && ts.isStringLiteralLike(node.initializer)) {
        mapNames.add(node.initializer.text);
      }
    }
    ts.forEachChild(node, visit);
  }

  visit(sourceFile);

  if (hasBMap) {
    addAsset({
      assetKind: "runtime-dependency",
      url: "",
      detail: "BMap / bmap runtime",
      corsCheckStatus: "not-applicable",
    });
  }
  for (const mapName of [...mapNames].sort()) {
    if (!registeredMapNames.has(mapName)) {
      addAsset({
        assetKind: "data-asset",
        url: "",
        detail: `map registration required: ${mapName}`,
        corsCheckStatus: "not-checked",
      });
    }
  }
  if (hasEcStat) {
    addAsset({
      assetKind: "runtime-dependency",
      url: "",
      detail: "ecStat runtime",
      corsCheckStatus: "not-applicable",
    });
  }
  if (hasCdnPath || hasGetScript) {
    addAsset({
      assetKind: "runtime-dependency",
      url: "",
      detail: "CDN_PATH / $.getScript runtime",
      corsCheckStatus: "not-applicable",
    });
  }
  if (callFlags.size && hasDataAssetString && ![...assets.values()].some((asset) => asset.assetKind === "data-asset")) {
    addAsset({
      assetKind: "data-asset",
      url: "",
      detail: `${[...callFlags].sort().join(", ")} dynamic official data asset`,
      corsCheckStatus: "not-checked",
    });
  }
  if (callFlags.size && !hasDataAssetString && ![...assets.values()].some((asset) => asset.assetKind === "remote-data")) {
    addAsset({
      assetKind: "remote-data",
      url: "",
      detail: `${[...callFlags].sort().join(", ")} dynamic data request`,
      corsCheckStatus: "not-checked",
    });
  }
  if (hasRootPath && !hasDataAssetString && !callFlags.size) {
    addAsset({
      assetKind: "credit-link",
      url: "",
      detail: "ROOT_PATH reference without detected data request",
      corsCheckStatus: "not-applicable",
    });
  }

  const externalAssets = [...assets.values()].sort((a, b) => {
    const left = `${a.assetKind}:${a.url}:${a.detail}`;
    const right = `${b.assetKind}:${b.url}:${b.detail}`;
    return left.localeCompare(right);
  });
  const assetKinds = [...new Set(externalAssets.map((asset) => asset.assetKind))].sort();
  const requiresExternalAsset = externalAssets.some((asset) =>
    ["data-asset", "remote-data", "runtime-dependency"].includes(asset.assetKind),
  );
  return {
    externalAssets,
    assetKinds,
    requiresExternalAsset,
    offlineRunnable: !requiresExternalAsset,
    corsCheckStatus: aggregateCorsStatus(externalAssets),
  };
}

function aggregateCorsStatus(externalAssets) {
  const statuses = externalAssets
    .map((asset) => asset.corsCheckStatus)
    .filter((status) => status && status !== "not-applicable");
  if (!statuses.length) return "not-applicable";
  if (statuses.includes("timeout")) return "timeout";
  if (statuses.includes("failed")) return "failed";
  if (statuses.includes("not-checked")) return "not-checked";
  return "ok";
}

function normalizeUrl(url) {
  return url.replace(/[.;,]+$/, "");
}

function toCorsUrl(text) {
  if (!text) return "";
  if (/^https?:\/\//.test(text)) return normalizeUrl(text);
  const dataIndex = text.indexOf("data/asset/");
  const glIndex = text.indexOf("data-gl/asset/");
  const index = dataIndex >= 0 ? dataIndex : glIndex;
  if (index >= 0) {
    const normalized = text.slice(index).replace(/^\/+/, "");
    return `${EXAMPLES_BASE_URL}/${normalized}`;
  }
  return "";
}

function safePathForId(id) {
  return id
    .split("/")
    .map((segment) => {
      const safe = segment.replace(/[^A-Za-z0-9._-]/g, "_");
      if (!safe || safe === "." || safe === "..") return "_";
      return safe;
    })
    .join("/");
}

function shortHash(value) {
  return crypto.createHash("sha1").update(value).digest("hex").slice(0, 8);
}

function resolveSafePaths(items) {
  const seen = new Map();
  const output = new Map();
  for (const item of items) {
    const safe = safePathForId(item.id);
    if (!seen.has(safe)) seen.set(safe, []);
    seen.get(safe).push(item.id);
  }
  for (const item of items) {
    const safe = safePathForId(item.id);
    const ids = seen.get(safe);
    output.set(item.id, ids.length > 1 ? `${safe}-${shortHash(item.id)}` : safe);
  }
  return output;
}

function categoryInfo(items) {
  const categories = new Set();
  let empty = 0;
  for (const item of items) {
    if (!item.category?.length) empty += 1;
    for (const category of item.category || []) categories.add(category);
  }
  return { categories: [...categories].sort(), emptyCategoryCount: empty };
}

function manifestCategory(item) {
  return item.category?.length ? item.category[0] : "uncategorized";
}

function categoriesForManifest(item) {
  return item.category?.length ? item.category : ["uncategorized"];
}

function writeJson(filePath, value) {
  return fs.writeFile(filePath, `${JSON.stringify(value, null, 2)}\n`, "utf8");
}

async function ensureFreshDirectory(dir, label) {
  if (!(await pathExists(dir))) {
    await fs.mkdir(dir, { recursive: true });
    return null;
  }
  const trashDir = path.join(repoRoot, ".trash");
  await fs.mkdir(trashDir, { recursive: true });
  const backupName = `${dateStamp()}_${label}-${timestampForFile()}`;
  const backupPath = path.join(trashDir, backupName);
  await fs.rename(dir, backupPath);
  await fs.mkdir(dir, { recursive: true });
  return backupPath;
}

async function writeText(filePath, value) {
  await fs.mkdir(path.dirname(filePath), { recursive: true });
  await fs.writeFile(filePath, value, "utf8");
}

async function copyFileEnsured(source, target) {
  await fs.mkdir(path.dirname(target), { recursive: true });
  await fs.copyFile(source, target);
}

function formatDiagnostics(diagnostics) {
  return diagnostics
    .map((diagnostic) => ts.flattenDiagnosticMessageText(diagnostic.messageText, " "))
    .join("; ");
}

function compactText(value) {
  return String(value || "").replace(/\s+/g, " ").trim().slice(0, 220);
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

function dateStamp(date = new Date()) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function normalizeVersion(value, fallback) {
  if (!value) return fallback;
  const match = String(value).match(/\d+\.\d+\.\d+/);
  return match ? match[0] : fallback;
}

function readPackageVersions(root) {
  const packagePath = path.join(root, "package.json");
  let packageJson = {};
  try {
    packageJson = JSON.parse(readFileSync(packagePath, "utf8"));
  } catch {
    packageJson = {};
  }
  const deps = {
    ...packageJson.dependencies,
    ...packageJson.devDependencies,
    ...packageJson.peerDependencies,
  };
  return {
    echarts: normalizeVersion(deps.echarts, FALLBACK_CDN.echarts),
    echartsGl: normalizeVersion(deps["echarts-gl"], FALLBACK_CDN.echartsGl),
    jquery: normalizeVersion(deps.jquery, FALLBACK_CDN.jquery),
    d3: normalizeVersion(deps.d3, FALLBACK_CDN.d3),
  };
}

async function resolveCdnDependencies(versions) {
  const entries = {};
  for (const [key, spec] of Object.entries(CDN_FILES)) {
    const version = versions[key] || FALLBACK_CDN[key];
    const url = `https://cdn.jsdelivr.net/npm/${spec.packageName}@${version}/${spec.file}`;
    entries[key] = {
      packageName: spec.packageName,
      version,
      url,
      sri: await computeSRI(url),
    };
  }
  return entries;
}

async function computeSRI(url) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch(url, { signal: controller.signal });
    if (!response.ok) return "unavailable";
    const buffer = Buffer.from(await response.arrayBuffer());
    return `sha384-${crypto.createHash("sha384").update(buffer).digest("base64")}`;
  } catch {
    return "unavailable";
  } finally {
    clearTimeout(timeout);
  }
}

function bannerFor(record) {
  return [
    "/**",
    ` * Source: ${record.officialUrl}`,
    ` * Source commit: ${record.sourceCommit}`,
    ` * Requires external assets: ${record.assetKinds.length ? record.assetKinds.join(", ") : "none"}`,
    ` * CORS check: ${record.corsCheckStatus}`,
    ` * ROOT_PATH injected: ${record.rootPathInjected}`,
    " */",
    "",
  ].join("\n");
}

async function generateGroup({ root, sourceCommit, group, corsByUrl, cdnDependencies }) {
  const skillRoot = path.join(repoRoot, "skills", group.skillName);
  const refsRoot = path.join(skillRoot, "references", "official-examples");
  const movedOldRefs = await ensureFreshDirectory(refsRoot, `${group.skillName}-official-examples`);
  for (const child of ["source", "runtime", "manifest"]) {
    await fs.mkdir(path.join(refsRoot, child), { recursive: true });
  }

  const items = loadListData(path.join(root, group.metadataPath));
  const safePaths = resolveSafePaths(items);
  const records = [];
  const index = [];
  const transpileFailures = [];
  const missingCode = [];
  const categories = new Map();

  for (const item of items) {
    const ext = item.ts ? "ts" : "js";
    const sourceRelativePath = `${group.codePrefix}/${item.id}.${ext}`;
    const upstreamSourcePath = path.join(root, sourceRelativePath);
    const safePath = safePaths.get(item.id);
    const sourceOut = `source/${safePath}.${ext}`;
    const runtimeOut = `runtime/${safePath}.js`;
    const primaryManifest = `manifest/${safePathForId(manifestCategory(item))}.json`;
    const record = {
      ...item,
      sourcePath: sourceOut,
      runtimePath: runtimeOut,
      manifestPath: primaryManifest,
      officialUrl: group.officialUrl(item.id),
      sourceCommit,
      externalAssets: [],
      assetKinds: [],
      requiresExternalAsset: false,
      offlineRunnable: true,
      corsCheckStatus: "not-applicable",
      rootPathInjected: false,
      transpileStatus: "success",
      transpileError: "",
    };

    if (!(await pathExists(upstreamSourcePath))) {
      record.transpileStatus = "failed";
      record.transpileError = `missing source code: ${sourceRelativePath}`;
      missingCode.push(record);
      records.push(record);
      addRecordToCategories(categories, item, record);
      continue;
    }

    const source = await fs.readFile(upstreamSourcePath, "utf8");
    await writeText(path.join(refsRoot, sourceOut), source);
    const assetScan = scanExternalAssets(source, upstreamSourcePath, corsByUrl);
    Object.assign(record, assetScan);

    const rootInfo = rootPathInfo(source, upstreamSourcePath);
    record.rootPathInjected = rootInfo.inject;

    const transpiled = transpileExample(source, upstreamSourcePath);
    if (transpiled.diagnostics.length || transpiled.importExportNodes.length) {
      record.transpileStatus = "failed";
      const reasons = [];
      if (transpiled.diagnostics.length) reasons.push(formatDiagnostics(transpiled.diagnostics));
      if (transpiled.importExportNodes.length) {
        reasons.push(`import/export residual: ${JSON.stringify(transpiled.importExportNodes)}`);
      }
      record.transpileError = reasons.join("; ");
      transpileFailures.push(record);
    } else {
      const injectedRoot = rootInfo.inject
        ? "var ROOT_PATH = 'https://echarts.apache.org/examples';\n\n"
        : "";
      await writeText(
        path.join(refsRoot, runtimeOut),
        `${bannerFor(record)}${injectedRoot}${transpiled.outputText}${autoSetOptionFooter()}`,
      );
      index.push(indexRecord(record));
    }

    records.push(record);
    addRecordToCategories(categories, item, record);
  }

  for (const [category, categoryRecords] of [...categories.entries()].sort(([a], [b]) => a.localeCompare(b))) {
    const manifestPath = path.join(refsRoot, "manifest", `${safePathForId(category)}.json`);
    await writeJson(manifestPath, categoryRecords.map((record) => ({ ...record, manifestPath: `manifest/${safePathForId(category)}.json` })));
  }
  await writeJson(path.join(refsRoot, "index.json"), index.sort((a, b) => a.id.localeCompare(b.id)));
  await writeText(path.join(refsRoot, "index.md"), renderIndexMarkdown(group, items, index));
  await copyFileEnsured(path.join(root, "LICENSE"), path.join(refsRoot, "LICENSE"));
  await writeText(path.join(refsRoot, "NOTICE.md"), renderNotice({
    group,
    sourceCommit,
    cdnDependencies,
    records,
  }));
  await writeSkillMarkdown(group, skillRoot);

  return {
    group: group.name,
    skillName: group.skillName,
    expectedCount: group.expectedCount,
    actualCount: items.length,
    expectedCategoryCount: group.expectedCategoryCount,
    categoryInfo: categoryInfo(items),
    indexedCount: index.length,
    manifestCount: records.length,
    transpileFailures,
    missingCode,
    movedOldRefs,
  };
}

function autoSetOptionFooter() {
  return `

try {
  if (typeof option !== 'undefined' && option && typeof myChart !== 'undefined' && myChart && typeof myChart.setOption === 'function') {
    myChart.setOption(option);
  }
} catch (error) {
  setTimeout(function () {
    throw error;
  });
}
`;
}

function addRecordToCategories(categories, item, record) {
  for (const category of categoriesForManifest(item)) {
    if (!categories.has(category)) categories.set(category, []);
    categories.get(category).push(record);
  }
}

function indexRecord(record) {
  return {
    id: record.id,
    title: record.title || "",
    titleCN: record.titleCN || "",
    category: record.category || [],
    tags: record.tags || [],
    difficulty: record.difficulty ?? "",
    sourcePath: record.sourcePath,
    runtimePath: record.runtimePath,
    manifestPath: record.manifestPath,
    officialUrl: record.officialUrl,
    offlineRunnable: record.offlineRunnable,
    requiresExternalAsset: record.requiresExternalAsset,
    assetKinds: record.assetKinds,
    corsCheckStatus: record.corsCheckStatus,
    sourceCommit: record.sourceCommit,
  };
}

function renderIndexMarkdown(group, items, index) {
  const info = categoryInfo(items);
  const byCategory = new Map();
  for (const item of index) {
    for (const category of categoriesForManifest(item)) {
      if (!byCategory.has(category)) byCategory.set(category, []);
      byCategory.get(category).push(item);
    }
  }
  const lines = [];
  lines.push(`# ${group.skillName} official examples`);
  lines.push("");
  lines.push(`Source: ${REPO_URL}`);
  lines.push("");
  lines.push(`- Examples: ${index.length} indexed / ${items.length} manifest records`);
  lines.push(`- Categories: ${info.categories.length}`);
  lines.push("- Paths are relative to `references/official-examples/`.");
  lines.push("");
  for (const category of [...byCategory.keys()].sort()) {
    const entries = byCategory.get(category).sort((a, b) => a.id.localeCompare(b.id));
    lines.push(`## ${category}`);
    lines.push("");
    for (const entry of entries) {
      const status = entry.offlineRunnable ? "offline" : `external:${entry.assetKinds.join("+")}`;
      lines.push(`- \`${entry.id}\` - ${entry.title || entry.titleCN || "(untitled)"} (${status})`);
    }
    lines.push("");
  }
  return `${lines.join("\n")}\n`;
}

function renderNotice({ group, sourceCommit, cdnDependencies, records }) {
  const external = records.filter((record) => record.requiresExternalAsset);
  const creditTimeouts = records.flatMap((record) =>
    record.externalAssets.filter((asset) => asset.assetKind === "credit-link" && asset.corsCheckStatus === "timeout"),
  );
  const lines = [];
  lines.push(`# ${group.skillName} Official Examples Notice`);
  lines.push("");
  lines.push("ECharts examples are licensed under Apache License 2.0, Copyright Apache Software Foundation.");
  lines.push("");
  lines.push(`Source repo: ${REPO_URL}`);
  lines.push(`Source ref: ${SOURCE_REF}`);
  lines.push(`Source commit: ${sourceCommit}`);
  lines.push(`Generated at: ${new Date().toISOString()}`);
  lines.push("");
  lines.push("## Runtime CDN Dependencies");
  lines.push("");
  for (const [key, dep] of Object.entries(cdnDependencies)) {
    lines.push(`- ${key}: ${dep.packageName}@${dep.version} (${dep.url}), SRI: ${dep.sri || "unavailable"}`);
  }
  lines.push("");
  lines.push("## Known Network Risks");
  lines.push("");
  lines.push(`- Examples requiring external assets: ${external.length}`);
  lines.push("- External assets are not mirrored into this repository; rendering behavior depends on network and host runtime availability.");
  if (creditTimeouts.length) {
    lines.push("- Credit-link timeout URLs:");
    for (const asset of creditTimeouts) lines.push(`  - ${asset.url}`);
  }
  return `${lines.join("\n")}\n`;
}

async function writeSkillMarkdown(group, skillRoot) {
  await fs.mkdir(skillRoot, { recursive: true });
  const content = group.name === "echarts"
    ? echartsSkillMarkdown()
    : echartsGlSkillMarkdown();
  await writeText(path.join(skillRoot, "SKILL.md"), content);
}

function echartsSkillMarkdown() {
  return `---
name: echarts-chart
description: |
  ECharts 图表生成技能。当用户需要生成数据可视化图表、柱状图、折线图、饼图、组合图表，或明确要求使用 ECharts / Apache ECharts 示例时触发。
  触发词：图表、画图、可视化、echarts、柱状图、折线图、饼图、双Y轴、数据展示
---

# ECharts 图表生成技能

## 使用原则

用 ECharts 生成可直接运行的图表 HTML / JS。优先产出清晰、可复用的 \`option\`，再根据需要补完整 HTML。

## 三档检索流程

1. **quick-start**：常见商业图优先使用 \`references/chart-templates.md\` 里的 6 个手写模板，适合柱状图、折线图、饼图、散点图、雷达图、柱线组合图。
2. **离线 official examples**：复杂图形或用户点名某类图时，先查 \`references/official-examples/index.json\`，优先选择 \`offlineRunnable: true\` 的示例，再读取对应 \`runtimePath\` 或 \`manifestPath\`。
3. **联网 official examples**：用户接受联网或需要 map / graph / sankey / tree / treemap / custom 等依赖外部资产的示例时，再放开 \`requiresExternalAsset: true\`，并提示外部资产和 CORS 风险。

## 官方示例库

- 轻量索引：\`references/official-examples/index.json\`
- 分类清单：\`references/official-examples/manifest/<category>.json\`
- 可读导航：\`references/official-examples/index.md\`
- 原始代码：\`references/official-examples/source/\`
- 转译 runtime：\`references/official-examples/runtime/\`

所有索引里的路径都相对 \`references/official-examples/\`。

## 输出规范

- 如果用户要完整页面，输出包含容器、依赖和 \`echarts.init\` 的 HTML。
- 如果用户在现有工程中使用，只输出 \`option\` 和必要的依赖说明。
- 对联网 official examples，保留示例自带的 \`ROOT_PATH\`；如 runtime banner 标记 \`ROOT_PATH injected: true\`，说明脚本已注入官方示例资产根路径。
- 不把官方示例的数据资产内联进答案，除非用户明确要求做离线改写。

## 参考文档

- [常用图表模板](./references/chart-templates.md)
- [配置项说明](./references/config-guide.md)
- [官方示例索引](./references/official-examples/index.md)
`;
}

function echartsGlSkillMarkdown() {
  return `---
name: echarts-gl-chart
description: |
  ECharts GL 三维图表生成技能。当用户需要 globe、bar3D、surface、scatter3D、map3D、geo3D、WebGL 或明确要求 ECharts GL 时触发。
  触发词：ECharts GL、echarts-gl、3D 图表、三维图表、globe、bar3D、surface、scatter3D、map3D、WebGL
---

# ECharts GL 图表生成技能

## 使用前提

ECharts GL 依赖 \`echarts-gl\`、浏览器 WebGL 能力，以及很多官方示例的外部资产。默认假设运行环境可以联网，或已经镜像 \`https://echarts.apache.org/examples\` 下的官方资产。

## quick-start 官方示例

优先从这 3 个已确认存在的官方示例起步：

- \`globe-echarts-gl-hello-world\`：globe 入门。
- \`bar3d-dataset\`：bar3D + dataset。
- \`simple-surface\`：surface 基础曲面。

读取 \`references/official-examples/index.json\` 找到对应 \`runtimePath\`，再按用户数据改写 \`option\`。

## 官方示例库

- 轻量索引：\`references/official-examples/index.json\`
- 分类清单：\`references/official-examples/manifest/<category>.json\`
- 可读导航：\`references/official-examples/index.md\`
- 原始代码：\`references/official-examples/source/\`
- 转译 runtime：\`references/official-examples/runtime/\`

所有索引里的路径都相对 \`references/official-examples/\`。

## 输出规范

- 完整 HTML 必须同时加载 \`echarts\` 和 \`echarts-gl\`。
- 对 globe / map3D / lines3D 等联网示例，提示外部资产、贴图、地理数据和 CORS 风险。
- 如果用户只要商业报告里的普通二维图，不使用本 skill，改走 \`echarts-chart\`。
`;
}

async function updateChartPickerRouting() {
  const filePath = path.join(repoRoot, "skills", "chart-picker", "SKILL.md");
  let text = await fs.readFile(filePath, "utf8");
  if (text.includes("## Downstream Code Generation Routing")) return false;
  text = `${text.trimEnd()}

## Downstream Code Generation Routing

This skill only recommends the chart. If the user then asks for code generation, route the implementation by chart family:

| Need | Downstream skill |
| --- | --- |
| Ordinary ECharts chart, web chart, or PPT chart-body reconstruction | \`echarts-chart\` |
| 3D / WebGL / globe / surface / bar3D / scatter3D / map3D | \`echarts-gl-chart\` |
| Statistical chart with AntV G2 style or grammar | \`antv-g2-chart\` |
| Network / graph / relationship layout | \`antv-g6-graph\` |
| Compact declarative chart spec | \`charting-vega-lite\` |
`;
  await fs.writeFile(filePath, text, "utf8");
  return true;
}

async function updateSkillBridgeMap() {
  const filePath = path.join(repoRoot, "tools", "skill-bridge-map.md");
  let text = await fs.readFile(filePath, "utf8");
  if (text.includes("| echarts-gl-chart |")) return false;
  const row = "| echarts-gl-chart | `skills/echarts-gl-chart` | `~/.claude/skills/echarts-gl-chart` | `~/.codex/skills/echarts-gl-chart` | active |";
  const anchor = "| echarts-chart | `skills/echarts-chart` | `~/.claude/skills/echarts-chart` | `~/.codex/skills/echarts-chart` | active |";
  if (!text.includes(anchor)) throw new Error("Cannot find echarts-chart row in skill bridge map");
  text = text.replace(anchor, `${anchor}\n${row}`);
  await fs.writeFile(filePath, text, "utf8");
  return true;
}

async function updateSourceOfTruth() {
  const filePath = path.join(repoRoot, "SOURCE_OF_TRUTH.md");
  let text = await fs.readFile(filePath, "utf8");
  if (text.includes("## ECharts 官方示例 skill")) return false;
  const section = `

## ECharts 官方示例 skill

更新时间：2026-05-08

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| ECharts 普通图表 skill | \`skills/echarts-chart/\` | 生成二维 ECharts 图表，包含官方示例索引和离线 / 联网检索规则 |
| ECharts GL 三维图表 skill | \`skills/echarts-gl-chart/\` | 生成 globe、bar3D、surface、scatter3D、map3D 等 WebGL 图表 |
| 官方示例审计与同步脚本 | \`tools/echarts-examples/\` | 从 \`apache/echarts-examples\` 锁定 commit 生成 official examples 引用库、索引和冒烟测试 |
| 普通图表示例库 | \`skills/echarts-chart/references/official-examples/\` | 普通 ECharts 官方示例 source、runtime、manifest、index 和 NOTICE |
| GL 图表示例库 | \`skills/echarts-gl-chart/references/official-examples/\` | ECharts GL 官方示例 source、runtime、manifest、index 和 NOTICE |
`;
  text = `${text.trimEnd()}${section}\n`;
  await fs.writeFile(filePath, text, "utf8");
  return true;
}

function renderSyncReport({ sourceCommit, cloneCommit, cdnDependencies, groupResults, chartPickerUpdated, skillMapUpdated, sourceOfTruthUpdated }) {
  const lines = [];
  lines.push("# ECharts Official Examples Sync");
  lines.push("");
  lines.push("## Source");
  lines.push("");
  lines.push(`- repo: ${REPO_URL}`);
  lines.push(`- ref: ${SOURCE_REF}`);
  lines.push(`- source commit: ${sourceCommit}`);
  lines.push(`- clone commit: ${cloneCommit}`);
  lines.push(`- sync time: ${new Date().toISOString()}`);
  lines.push("");
  lines.push("## CDN Dependencies");
  lines.push("");
  for (const [key, dep] of Object.entries(cdnDependencies)) {
    lines.push(`- ${key}: ${dep.packageName}@${dep.version}, SRI: ${dep.sri || "unavailable"}`);
  }
  lines.push("");
  lines.push("## Generated Groups");
  lines.push("");
  lines.push("| group | skill | manifest records | index records | categories | transpile failures | missing code |");
  lines.push("| --- | --- | ---: | ---: | ---: | ---: | ---: |");
  for (const result of groupResults) {
    lines.push(`| ${result.group} | ${result.skillName} | ${result.manifestCount} | ${result.indexedCount} | ${result.categoryInfo.categories.length} | ${result.transpileFailures.length} | ${result.missingCode.length} |`);
  }
  lines.push("");
  lines.push("## Updated Workbench Files");
  lines.push("");
  lines.push(`- chart-picker routing: ${chartPickerUpdated ? "updated" : "already present"}`);
  lines.push(`- skill bridge map: ${skillMapUpdated ? "updated" : "already present"}`);
  lines.push(`- SOURCE_OF_TRUTH: ${sourceOfTruthUpdated ? "updated" : "already present"}`);
  lines.push("");
  lines.push("## Transpile Failures");
  lines.push("");
  const failures = groupResults.flatMap((result) => result.transpileFailures.map((item) => ({ group: result.group, item })));
  if (!failures.length) {
    lines.push("No transpile failures.");
  } else {
    for (const failure of failures) {
      lines.push(`- ${failure.group} / ${failure.item.id}: ${failure.item.transpileError}`);
    }
  }
  return `${lines.join("\n")}\n`;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const sourceCommit = args.sourceCommit || sourceCommitFromAudit();
  const corsByUrl = parseCorsResultsFromAudit();
  const tempRoot = await fs.mkdtemp(path.join(os.tmpdir(), "echarts-sync-"));
  const cloneDir = path.join(tempRoot, "echarts-examples");

  try {
    await cloneAtCommit({
      repo: args.repo,
      ref: args.ref,
      sourceCommit,
      targetDir: cloneDir,
    });
    const cloneCommit = run("git", ["-C", cloneDir, "rev-parse", "HEAD"]);
    if (cloneCommit !== sourceCommit) {
      throw new Error(`Clone commit mismatch: expected ${sourceCommit}, got ${cloneCommit}`);
    }

    const packageVersions = readPackageVersions(cloneDir);
    const cdnDependencies = await resolveCdnDependencies(packageVersions);
    const groupResults = [];
    for (const group of GROUPS) {
      groupResults.push(await generateGroup({
        root: cloneDir,
        sourceCommit,
        group,
        corsByUrl,
        cdnDependencies,
      }));
    }

    const chartPickerUpdated = await updateChartPickerRouting();
    const skillMapUpdated = args.skipSkillMap ? false : await updateSkillBridgeMap();
    const sourceOfTruthUpdated = await updateSourceOfTruth();

    const report = renderSyncReport({
      sourceCommit,
      cloneCommit,
      cdnDependencies,
      groupResults,
      chartPickerUpdated,
      skillMapUpdated,
      sourceOfTruthUpdated,
    });
    const reportsDir = path.join(__dirname, "reports");
    await fs.mkdir(reportsDir, { recursive: true });
    const reportPath = path.join(reportsDir, `sync-${timestampForFile()}.md`);
    const latestPath = path.join(reportsDir, "sync-latest.md");
    await fs.writeFile(reportPath, report, "utf8");
    await fs.copyFile(reportPath, latestPath);
    const latestJson = {
      sourceCommit,
      cloneCommit,
      generatedAt: new Date().toISOString(),
      cdnDependencies,
      groupResults: groupResults.map((result) => ({
        group: result.group,
        skillName: result.skillName,
        manifestCount: result.manifestCount,
        indexedCount: result.indexedCount,
        categoryCount: result.categoryInfo.categories.length,
        transpileFailures: result.transpileFailures.length,
        missingCode: result.missingCode.length,
      })),
    };
    await writeJson(path.join(reportsDir, "sync-latest.json"), latestJson);

    console.log(`source commit: ${sourceCommit}`);
    for (const result of groupResults) {
      console.log(`${result.group}: manifest=${result.manifestCount}, index=${result.indexedCount}, categories=${result.categoryInfo.categories.length}, transpileFailures=${result.transpileFailures.length}`);
    }
    console.log(`report: ${latestPath}`);

    const failureCount = groupResults.reduce((sum, result) => sum + result.transpileFailures.length + result.missingCode.length, 0);
    if (failureCount > 5) {
      console.error(`sync generated with ${failureCount} failed example(s), above threshold 5`);
      process.exitCode = 1;
    }
  } finally {
    await fs.rm(tempRoot, { recursive: true, force: true });
  }
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exit(1);
});
