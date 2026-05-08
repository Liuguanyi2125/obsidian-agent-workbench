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

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

function parseArgs(argv) {
  const args = {
    repo: REPO_URL,
    ref: SOURCE_REF,
    refsRoot: null,
    corsLimit: 120,
  };

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--repo") args.repo = argv[++i];
    else if (arg === "--ref") args.ref = argv[++i];
    else if (arg === "--refs-root") args.refsRoot = argv[++i];
    else if (arg === "--cors-limit") args.corsLimit = Number(argv[++i]);
    else if (arg === "--help" || arg === "-h") {
      console.log(`Usage: node audit.mjs [--repo ${REPO_URL}] [--ref ${SOURCE_REF}] [--refs-root PATH] [--cors-limit N]`);
      process.exit(0);
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }

  return args;
}

async function pathExists(value) {
  try {
    await fs.access(value);
    return true;
  } catch {
    return false;
  }
}

async function findGitRoot(start) {
  let current = path.resolve(start);
  while (true) {
    if (await pathExists(path.join(current, ".git"))) return current;
    const parent = path.dirname(current);
    if (parent === current) return null;
    current = parent;
  }
}

async function resolveRefsRoot(cliValue) {
  if (cliValue) return path.resolve(cliValue);
  if (process.env.ECHARTS_SKILL_REFS_ROOT) {
    return path.resolve(process.env.ECHARTS_SKILL_REFS_ROOT);
  }
  const gitRoot = await findGitRoot(__dirname);
  if (gitRoot) return gitRoot;
  return process.cwd();
}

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
    throw new Error(`Only branch refs are supported in Phase 1 audit: ${ref}`);
  }
  return ref.slice(prefix.length);
}

function getSourceCommit(repo, ref) {
  const output = run("git", ["ls-remote", repo, ref]);
  const firstLine = output.split(/\r?\n/).find(Boolean);
  if (!firstLine) throw new Error(`Cannot resolve ${ref} from ${repo}`);
  const [commit, resolvedRef] = firstLine.split(/\s+/);
  if (resolvedRef !== ref) {
    throw new Error(`Resolved unexpected ref: expected ${ref}, got ${resolvedRef}`);
  }
  return commit;
}

function shallowClone(repo, ref, targetDir) {
  const branch = gitBranchName(ref);
  run("git", [
    "clone",
    "--depth",
    "1",
    "--filter=blob:none",
    "--sparse",
    "--branch",
    branch,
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
  ]);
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

  const value =
    sandbox.module.exports?.default ??
    sandbox.exports?.default ??
    sandbox.module.exports;

  if (!Array.isArray(value)) {
    throw new Error(`Metadata did not evaluate to an array: ${filePath}`);
  }

  return value;
}

function scriptKindForPath(filePath) {
  return filePath.endsWith(".ts") ? ts.ScriptKind.TS : ts.ScriptKind.JS;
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

function normalizeModuleSyntax(source, fileName) {
  const sourceFile = ts.createSourceFile(fileName, source, ts.ScriptTarget.Latest, true, scriptKindForPath(fileName));
  const removals = [];

  function addRemoval(start, end) {
    if (start < end) removals.push([start, end]);
  }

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
        if (
          modifier.kind === ts.SyntaxKind.ExportKeyword ||
          modifier.kind === ts.SyntaxKind.DefaultKeyword
        ) {
          addRemoval(modifier.getStart(sourceFile), modifier.getEnd());
        }
      }
    }

    ts.forEachChild(node, visit);
  }

  visit(sourceFile);
  return applyRemovals(source, removals);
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
      target: ts.ScriptTarget.ES2020,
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

function scanExternalAssets(source, fileName) {
  const sourceFile = ts.createSourceFile(fileName, source, ts.ScriptTarget.Latest, true, scriptKindForPath(fileName));
  const flags = new Set();
  const stringHits = new Set();
  const callHits = new Set();

  function recordString(text) {
    if (!text) return;
    if (text.includes("ROOT_PATH")) flags.add("ROOT_PATH");
    if (text.includes("data/asset/") || text.includes("/data/asset/")) {
      flags.add("data/asset");
      stringHits.add(text);
    }
    if (/^https?:\/\//.test(text)) {
      flags.add("remote-url");
      stringHits.add(text);
    }
    if (text.includes("bmap") || text.includes("BMap")) flags.add("bmap");
    if (text.includes("d3.")) flags.add("d3");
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

  function expressionName(node) {
    if (ts.isIdentifier(node)) return node.text;
    if (ts.isPropertyAccessExpression(node)) return node.name.text;
    return null;
  }

  function visit(node) {
    if (ts.isIdentifier(node)) {
      if (node.text === "ROOT_PATH") flags.add("ROOT_PATH");
      if (node.text === "BMap") flags.add("BMap");
      if (node.text === "bmap") flags.add("bmap");
      if (node.text === "d3") flags.add("d3");
      if (node.text === "fetch") flags.add("fetch");
    } else if (ts.isStringLiteralLike(node)) {
      recordString(node.text);
    } else if (ts.isNoSubstitutionTemplateLiteral(node)) {
      recordString(node.text);
    } else if (ts.isTemplateExpression(node)) {
      recordString(node.head.text);
      for (const span of node.templateSpans) {
        recordString(span.literal.text);
      }
    } else if (ts.isPropertyAccessExpression(node) || ts.isElementAccessExpression(node)) {
      const prop = propertyName(node);
      const fullText = node.getText(sourceFile);
      if (["get", "getJSON", "ajax"].includes(prop) && isJQueryAccess(node)) {
        flags.add(prop === "ajax" ? "$.ajax" : `$.${prop}`);
        callHits.add(fullText);
      }
      if (["csv", "json"].includes(prop) && fullText.startsWith("d3.")) {
        flags.add(`d3.${prop}`);
        callHits.add(fullText);
      }
    } else if (ts.isCallExpression(node)) {
      const expr = node.expression;
      const name = expressionName(expr);
      if (name === "fetch") {
        flags.add("fetch");
        callHits.add("fetch");
      }
      if (ts.isPropertyAccessExpression(expr) || ts.isElementAccessExpression(expr)) {
        const prop = propertyName(expr);
        const text = expr.getText(sourceFile);
        if (["get", "getJSON", "ajax"].includes(prop) && isJQueryAccess(expr)) {
          flags.add(prop === "ajax" ? "$.ajax" : `$.${prop}`);
          callHits.add(text);
        }
        if (["csv", "json"].includes(prop) && text.startsWith("d3.")) {
          flags.add(`d3.${prop}`);
          callHits.add(text);
        }
      }
    }

    ts.forEachChild(node, visit);
  }

  visit(sourceFile);

  const urls = [...stringHits].map(toCorsUrl).filter(Boolean);

  return {
    flags: [...flags].sort(),
    stringHits: [...stringHits].sort(),
    callHits: [...callHits].sort(),
    urls: [...new Set(urls)].sort(),
    requiresExternalAsset: flags.size > 0 || stringHits.size > 0 || callHits.size > 0,
  };
}

function toCorsUrl(text) {
  if (/^https?:\/\//.test(text)) return text;
  const index = text.indexOf("data/asset/");
  if (index >= 0) {
    const normalized = text.slice(index).replace(/^\/+/, "");
    return `${EXAMPLES_BASE_URL}/${normalized}`;
  }
  return null;
}

async function headWithCors(url) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);
  try {
    const response = await fetch(url, {
      method: "HEAD",
      redirect: "follow",
      signal: controller.signal,
    });
    return {
      url,
      status: response.status,
      ok: response.ok,
      accessControlAllowOrigin: response.headers.get("access-control-allow-origin") || "",
      contentType: response.headers.get("content-type") || "",
    };
  } catch (error) {
    return {
      url,
      status: error.name === "AbortError" ? "TIMEOUT" : "ERROR",
      ok: false,
      accessControlAllowOrigin: "",
      contentType: "",
      error: error.name === "AbortError" ? "cors-check-timeout" : error.message,
    };
  } finally {
    clearTimeout(timeout);
  }
}

async function mapLimit(items, limit, mapper) {
  const results = [];
  let index = 0;
  const workers = Array.from({ length: Math.min(limit, items.length) }, async () => {
    while (index < items.length) {
      const current = index;
      index += 1;
      results[current] = await mapper(items[current], current);
    }
  });
  await Promise.all(workers);
  return results;
}

function categoriesFor(items) {
  const categories = new Set();
  let emptyCategoryCount = 0;
  for (const item of items) {
    if (!item.category?.length) emptyCategoryCount += 1;
    for (const category of item.category || []) categories.add(category);
  }
  return {
    count: categories.size,
    emptyCategoryCount,
    categories: [...categories].sort(),
  };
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

function detectSafePathCollisions(allItems) {
  const groups = new Map();
  for (const item of allItems) {
    const safePath = safePathForId(item.id);
    if (!groups.has(safePath)) groups.set(safePath, []);
    groups.get(safePath).push(item.id);
  }

  return [...groups.entries()]
    .filter(([, ids]) => ids.length > 1)
    .map(([safePath, ids]) => ({
      safePath,
      ids,
      resolved: ids.map((id) => `${safePath}-${shortHash(id)}`),
    }));
}

function formatDiagnostics(diagnostics) {
  return diagnostics
    .map((diagnostic) => ts.flattenDiagnosticMessageText(diagnostic.messageText, " "))
    .join("; ");
}

function compactText(value) {
  return value.replace(/\s+/g, " ").trim().slice(0, 180);
}

async function auditGroup({
  root,
  sourceCommit,
  name,
  metadataPath,
  codePrefix = "public/examples/ts",
  expectedCount,
  expectedCategoryCount,
}) {
  const metadataFile = path.join(root, metadataPath);
  const items = loadListData(metadataFile);
  const categoryInfo = categoriesFor(items);
  const records = [];
  const missingCode = [];
  const transpileFailures = [];
  const importExportResiduals = [];
  const requiresExternalAsset = [];
  const requiresManualReview = [];
  const corsUrls = new Set();

  for (const item of items) {
    const ext = item.ts ? "ts" : "js";
    const sourceRelativePath = `${codePrefix}/${item.id}.${ext}`;
    const sourcePath = path.join(root, sourceRelativePath);
    const record = {
      group: name,
      id: item.id,
      title: item.title || "",
      titleCN: item.titleCN || "",
      category: item.category || [],
      difficulty: item.difficulty ?? "",
      tags: item.tags || [],
      noExplore: Boolean(item.noExplore),
      sourceCommit,
      sourcePath: sourceRelativePath,
      safePath: safePathForId(item.id),
      flags: [],
    };

    if (!(await pathExists(sourcePath))) {
      record.flags.push("missing-code");
      missingCode.push(record);
      requiresManualReview.push({ ...record, reason: "missing-code" });
      records.push(record);
      continue;
    }

    const source = await fs.readFile(sourcePath, "utf8");
    const transpiled = transpileExample(source, sourcePath);
    if (transpiled.diagnostics.length) {
      record.flags.push("transpile-failure");
      const reason = formatDiagnostics(transpiled.diagnostics);
      transpileFailures.push({ ...record, reason });
      requiresManualReview.push({ ...record, reason: `transpile-failure: ${reason}` });
    }
    if (transpiled.importExportNodes.length) {
      record.flags.push("import-export-residual");
      importExportResiduals.push({ ...record, nodes: transpiled.importExportNodes });
      requiresManualReview.push({ ...record, reason: "import-export-residual" });
    }

    const external = scanExternalAssets(source, sourcePath);
    if (external.requiresExternalAsset) {
      record.flags.push("requires-external-asset");
      requiresExternalAsset.push({
        ...record,
        externalFlags: external.flags,
        calls: external.callHits,
        strings: external.stringHits,
        urls: external.urls,
      });
      for (const url of external.urls) corsUrls.add(url);
    }

    records.push(record);
  }

  return {
    name,
    metadataPath,
    expectedCount,
    expectedCategoryCount,
    actualCount: items.length,
    categoryInfo,
    records,
    missingCode,
    transpileFailures,
    importExportResiduals,
    requiresExternalAsset,
    requiresManualReview: dedupeByIdReason(requiresManualReview),
    corsUrls: [...corsUrls].sort(),
  };
}

function dedupeByIdReason(items) {
  const seen = new Set();
  const output = [];
  for (const item of items) {
    const key = `${item.group}:${item.id}:${item.reason}`;
    if (seen.has(key)) continue;
    seen.add(key);
    output.push(item);
  }
  return output;
}

function markdownTable(headers, rows) {
  const clean = (value) =>
    String(value ?? "")
      .replace(/\|/g, "\\|")
      .replace(/\r?\n/g, "<br>");
  return [
    `| ${headers.map(clean).join(" | ")} |`,
    `| ${headers.map(() => "---").join(" | ")} |`,
    ...rows.map((row) => `| ${row.map(clean).join(" | ")} |`),
  ].join("\n");
}

function idList(items, extraColumns = []) {
  return markdownTable(
    ["group", "id", "category", "title", ...extraColumns.map((column) => column.label)],
    items.map((item) => [
      item.group,
      item.id,
      (item.category || []).join(", "),
      item.title || item.titleCN || "",
      ...extraColumns.map((column) => column.value(item)),
    ]),
  );
}

function renderReport({ repo, ref, sourceCommit, cloneCommit, auditTime, refsRoot, groups, collisions, corsResults, corsLimit }) {
  const allManual = groups.flatMap((group) => group.requiresManualReview);
  const allExternal = groups.flatMap((group) => group.requiresExternalAsset);
  const allTranspileFailures = groups.flatMap((group) => group.transpileFailures);
  const allResiduals = groups.flatMap((group) => group.importExportResiduals);
  const allMissing = groups.flatMap((group) => group.missingCode);

  const summaryRows = groups.map((group) => [
    group.name,
    group.actualCount,
    group.expectedCount,
    group.categoryInfo.count,
    group.expectedCategoryCount,
    group.categoryInfo.emptyCategoryCount,
    group.requiresManualReview.length,
    group.requiresExternalAsset.length,
    group.missingCode.length,
    group.transpileFailures.length,
    group.importExportResiduals.length,
  ]);
  const countMismatches = groups.flatMap((group) => {
    const mismatches = [];
    if (group.actualCount !== group.expectedCount) {
      mismatches.push({
        group: group.name,
        field: "examples",
        actual: group.actualCount,
        expected: group.expectedCount,
      });
    }
    if (group.categoryInfo.count !== group.expectedCategoryCount) {
      mismatches.push({
        group: group.name,
        field: "categories",
        actual: group.categoryInfo.count,
        expected: group.expectedCategoryCount,
      });
    }
    return mismatches;
  });

  const report = [];
  report.push("# ECharts Official Examples Audit");
  report.push("");
  report.push("## Source");
  report.push("");
  report.push(markdownTable(
    ["field", "value"],
    [
      ["source repo", repo],
      ["source ref", ref],
      ["source commit", sourceCommit],
      ["clone commit", cloneCommit],
      ["audit time", auditTime],
      ["refs root", refsRoot],
    ],
  ));
  report.push("");
  report.push("## Count Reconciliation");
  report.push("");
  report.push(markdownTable(
    [
      "group",
      "actual examples",
      "expected examples",
      "actual categories",
      "expected categories",
      "empty category",
      "manual review",
      "external asset",
      "missing code",
      "transpile failures",
      "import/export residual",
    ],
    summaryRows,
  ));
  report.push("");
  report.push("## Count Mismatch Review");
  report.push("");
  report.push(countMismatches.length
    ? markdownTable(
      ["group", "field", "actual", "expected", "review"],
      countMismatches.map((item) => [
        item.group,
        item.field,
        item.actual,
        item.expected,
        "manual review required; audit exits 0 for count drift",
      ]),
    )
    : "No count mismatches detected.");
  report.push("");
  report.push("## Categories");
  for (const group of groups) {
    report.push("");
    report.push(`### ${group.name}`);
    report.push("");
    report.push(group.categoryInfo.categories.join(", ") || "(none)");
  }
  report.push("");
  report.push("## Requires Manual Review");
  report.push("");
  report.push(allManual.length
    ? idList(allManual, [{ label: "reason", value: (item) => item.reason }])
    : "No manual review items detected.");
  report.push("");
  report.push("## Requires External Asset");
  report.push("");
  report.push(allExternal.length
    ? idList(allExternal, [
      { label: "flags", value: (item) => item.externalFlags.join(", ") },
      { label: "url count", value: (item) => item.urls.length },
      { label: "calls", value: (item) => item.calls.join(", ") },
    ])
    : "No external asset usage detected.");
  report.push("");
  report.push("## CORS HEAD Checks");
  report.push("");
  report.push(`Checked ${corsResults.length} URL(s). CORS limit: ${corsLimit}.`);
  report.push("");
  report.push(corsResults.length
    ? markdownTable(
      ["status", "ok", "access-control-allow-origin", "content-type", "url", "error"],
      corsResults.map((item) => [
        item.status,
        item.ok,
        item.accessControlAllowOrigin,
        item.contentType,
        item.url,
        item.error || "",
      ]),
    )
    : "No CORS URLs detected.");
  report.push("");
  report.push("## Transpile Failures");
  report.push("");
  report.push(allTranspileFailures.length
    ? idList(allTranspileFailures, [{ label: "reason", value: (item) => item.reason }])
    : "No transpile failures detected.");
  report.push("");
  report.push("## AST Import / Export Residuals");
  report.push("");
  report.push(allResiduals.length
    ? idList(allResiduals, [
      {
        label: "nodes",
        value: (item) => item.nodes.map((node) => `${node.kind}@${node.line}: ${node.text}`).join("; "),
      },
    ])
    : "No residual import/export nodes detected after normalization.");
  report.push("");
  report.push("## Missing Code");
  report.push("");
  report.push(allMissing.length ? idList(allMissing) : "No missing code files detected.");
  report.push("");
  report.push("## Safe-id Collisions");
  report.push("");
  report.push(collisions.length
    ? markdownTable(
      ["safe path", "ids", "resolved"],
      collisions.map((item) => [item.safePath, item.ids.join(", "), item.resolved.join(", ")]),
    )
    : "No safe-id collisions detected.");
  report.push("");
  report.push("## Notes");
  report.push("");
  report.push("- `doc-example` entries are documentation-embedded examples from the upstream metadata; they are audited here but should be retrieval-downgraded in Phase 2.");
  report.push("- `requiresExternalAsset` is based on AST traversal over calls, property access, string literals, and template strings.");
  report.push("- Phase 1 does not generate skill references or run Playwright rendering smoke tests.");
  report.push("");

  return `${report.join("\n")}\n`;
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
  const refsRoot = await resolveRefsRoot(args.refsRoot);
  const sourceCommit = getSourceCommit(args.repo, args.ref);
  const tempRoot = await fs.mkdtemp(path.join(os.tmpdir(), "echarts-audit-"));
  const cloneDir = path.join(tempRoot, "echarts-examples");

  try {
    shallowClone(args.repo, args.ref, cloneDir);
    const cloneCommit = run("git", ["-C", cloneDir, "rev-parse", "HEAD"]);
    if (cloneCommit !== sourceCommit) {
      throw new Error(`Clone commit mismatch: ls-remote=${sourceCommit}, clone=${cloneCommit}`);
    }

    const groups = [];
    groups.push(await auditGroup({
      root: cloneDir,
      sourceCommit,
      name: "echarts",
      metadataPath: "src/data/chart-list-data.js",
      expectedCount: 377,
      expectedCategoryCount: 33,
    }));
    groups.push(await auditGroup({
      root: cloneDir,
      sourceCommit,
      name: "echarts-gl",
      metadataPath: "src/data/chart-list-data-gl.js",
      codePrefix: "public/examples/ts/gl",
      expectedCount: 59,
      expectedCategoryCount: 12,
    }));

    const allRecords = groups.flatMap((group) => group.records);
    const collisions = detectSafePathCollisions(allRecords);
    const allCorsUrls = [...new Set(groups.flatMap((group) => group.corsUrls))].sort();
    const corsSample = allCorsUrls.slice(0, args.corsLimit);
    const corsResults = await mapLimit(corsSample, 6, headWithCors);
    const auditTime = new Date().toISOString();
    const report = renderReport({
      repo: args.repo,
      ref: args.ref,
      sourceCommit,
      cloneCommit,
      auditTime,
      refsRoot,
      groups,
      collisions,
      corsResults,
      corsLimit: args.corsLimit,
    });

    const reportsDir = path.join(__dirname, "reports");
    await fs.mkdir(reportsDir, { recursive: true });
    const reportPath = path.join(reportsDir, `audit-${timestampForFile(new Date(auditTime))}.md`);
    const latestPath = path.join(reportsDir, "audit-latest.md");
    await fs.writeFile(reportPath, report, "utf8");
    await fs.copyFile(reportPath, latestPath);

    console.log(`source commit: ${sourceCommit}`);
    for (const group of groups) {
      console.log(`${group.name}: examples=${group.actualCount}/${group.expectedCount}, categories=${group.categoryInfo.count}/${group.expectedCategoryCount}, manualReview=${group.requiresManualReview.length}, externalAsset=${group.requiresExternalAsset.length}`);
    }
    console.log(`cors checked: ${corsResults.length}/${allCorsUrls.length}`);
    console.log(`report: ${reportPath}`);
    console.log(`latest: ${latestPath}`);
  } finally {
    await fs.rm(tempRoot, { recursive: true, force: true });
  }
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exit(1);
});
