#!/usr/bin/env node

import fs from "node:fs/promises";
import fsSync from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WORKSPACE_ROOT = path.resolve(__dirname, "../..");
const DEFAULT_ENV_FILE = path.join(WORKSPACE_ROOT, ".env.feishu-mcp");
const DEFAULT_RAW_DIR = path.join(WORKSPACE_ROOT, "原始资料", "飞书");
const DEFAULT_INDEX_FILE = path.join(DEFAULT_RAW_DIR, "索引.md");

function parseEnvFile(raw) {
  const result = {};
  for (const line of raw.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) {
      continue;
    }
    const eq = trimmed.indexOf("=");
    if (eq === -1) {
      continue;
    }
    const key = trimmed.slice(0, eq).trim();
    let value = trimmed.slice(eq + 1).trim();
    if (
      (value.startsWith("\"") && value.endsWith("\"")) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    result[key] = value;
  }
  return result;
}

function loadConfig() {
  const envFilePath = process.env.FEISHU_MCP_ENV_FILE || DEFAULT_ENV_FILE;
  const fileEnv = fsSync.existsSync(envFilePath) ? parseEnvFile(fsSync.readFileSync(envFilePath, "utf8")) : {};
  const merged = { ...fileEnv, ...process.env };

  const appId = merged.FEISHU_APP_ID || merged.LARK_APP_ID || "";
  const appSecret = merged.FEISHU_APP_SECRET || merged.LARK_APP_SECRET || "";
  const userAccessToken = merged.FEISHU_USER_ACCESS_TOKEN || merged.LARK_USER_ACCESS_TOKEN || "";
  const domain = (merged.FEISHU_DOMAIN || merged.LARK_DOMAIN || "https://open.feishu.cn").replace(/\/$/, "");

  if (!userAccessToken && (!appId || !appSecret)) {
    throw new Error(`Missing Feishu credentials. Edit ${envFilePath} first.`);
  }

  return { appId, appSecret, userAccessToken, domain };
}

function parseArgs(argv) {
  const args = [...argv];
  const options = {
    dryRun: false,
    rawDir: DEFAULT_RAW_DIR,
    indexFile: DEFAULT_INDEX_FILE,
  };
  const positionals = [];

  while (args.length) {
    const arg = args.shift();
    if (arg === "--help" || arg === "-h") {
      return { help: true };
    }
    if (arg === "--dry-run") {
      options.dryRun = true;
      continue;
    }
    if (arg === "--raw-dir") {
      options.rawDir = path.resolve(WORKSPACE_ROOT, args.shift() || "");
      options.indexFile = path.join(options.rawDir, "索引.md");
      continue;
    }
    positionals.push(arg);
  }

  return { ...options, input: positionals.join(" ").trim() };
}

function usage() {
  return [
    "Usage:",
    "  npm --prefix tools/feishu-mcp run feishu:import-doc -- '<feishu_doc_url>'",
    "",
    "Supported inputs:",
    "  https://example.feishu.cn/docx/<document_id>",
    "  https://example.feishu.cn/wiki/<wiki_node_token>",
    "  docx:<document_id>",
    "  wiki:<wiki_node_token>",
  ].join("\n");
}

function parseFeishuRef(input) {
  const trimmed = input.trim();
  const prefixed = trimmed.match(/^(docx|wiki|doc):(.+)$/i);
  if (prefixed) {
    return { type: prefixed[1].toLowerCase(), token: prefixed[2].trim(), sourceUrl: trimmed };
  }

  try {
    const url = new URL(trimmed);
    const parts = url.pathname.split("/").filter(Boolean).map(decodeURIComponent);
    const typeIndex = parts.findIndex((part) => ["docx", "wiki", "doc", "docs"].includes(part));
    if (typeIndex !== -1 && parts[typeIndex + 1]) {
      const type = parts[typeIndex] === "docs" ? "doc" : parts[typeIndex];
      return { type, token: parts[typeIndex + 1], sourceUrl: trimmed };
    }
  } catch {
    // Fall through to bare token handling.
  }

  if (/^[A-Za-z0-9_-]{8,}$/.test(trimmed)) {
    return { type: "docx", token: trimmed, sourceUrl: trimmed };
  }

  throw new Error(`Cannot parse Feishu document URL or token: ${input}`);
}

async function requestJson(config, accessToken, method, apiPath, { query = {}, data } = {}) {
  const url = new URL(`${config.domain}${apiPath}`);
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, String(value));
    }
  }

  const response = await fetch(url, {
    method,
    headers: {
      authorization: `Bearer ${accessToken}`,
      "content-type": "application/json; charset=utf-8",
    },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  const json = await response.json().catch(() => ({}));

  if (!response.ok || (json.code !== undefined && json.code !== 0)) {
    const code = json.code ?? response.status;
    const msg = json.msg || response.statusText || "Unknown Feishu API error";
    throw new Error(`Feishu API error ${code}: ${msg}`);
  }

  return json;
}

async function getAccessToken(config) {
  if (config.userAccessToken) {
    return config.userAccessToken;
  }
  const response = await fetch(`${config.domain}/open-apis/auth/v3/tenant_access_token/internal`, {
    method: "POST",
    headers: { "content-type": "application/json; charset=utf-8" },
    body: JSON.stringify({ app_id: config.appId, app_secret: config.appSecret }),
  });
  const json = await response.json().catch(() => ({}));
  if (!response.ok || json.code !== 0 || !json.tenant_access_token) {
    throw new Error(`Feishu auth failed ${json.code ?? response.status}: ${json.msg || response.statusText}`);
  }
  return json.tenant_access_token;
}

async function resolveDocument(config, accessToken, ref) {
  if (ref.type === "docx") {
    return { documentId: ref.token, type: "docx", sourceUrl: ref.sourceUrl };
  }

  if (ref.type === "wiki") {
    const json = await requestJson(config, accessToken, "GET", "/open-apis/wiki/v2/spaces/get_node", {
      query: { token: ref.token, obj_type: "wiki" },
    });
    const node = json.data?.node || json.data || {};
    const objType = node.obj_type || node.objType;
    const objToken = node.obj_token || node.objToken;
    if (objType !== "docx" || !objToken) {
      throw new Error(`Wiki node is ${objType || "unknown"}, not a docx document.`);
    }
    return {
      documentId: objToken,
      type: "wiki",
      wikiToken: ref.token,
      sourceUrl: ref.sourceUrl,
      wikiTitle: node.title,
    };
  }

  throw new Error("Legacy doc URLs are not supported by this importer yet. Use a docx or wiki URL.");
}

async function getDocument(config, accessToken, documentId) {
  const info = await requestJson(config, accessToken, "GET", `/open-apis/docx/v1/documents/${documentId}`);
  const raw = await requestJson(config, accessToken, "GET", `/open-apis/docx/v1/documents/${documentId}/raw_content`, {
    query: { lang: 0 },
  });
  const document = info.data?.document || info.data || {};
  const title = document.title || info.data?.title || "未命名飞书文档";
  const content = raw.data?.content || raw.data?.text || raw.content || "";

  return {
    title,
    revisionId: document.revision_id || document.revisionId || info.data?.revision_id,
    content: content || JSON.stringify(raw.data || raw, null, 2),
  };
}

function sanitizeFilePart(input) {
  return input
    .replace(/[\\/:*?"<>|#[\]^]/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 80)
    || "未命名飞书文档";
}

function toVaultRelative(absPath) {
  return path.relative(WORKSPACE_ROOT, absPath).replaceAll(path.sep, "/");
}

async function uniqueFilePath(rawDir, baseName) {
  let candidate = path.join(rawDir, `${baseName}.md`);
  let counter = 2;
  while (fsSync.existsSync(candidate)) {
    candidate = path.join(rawDir, `${baseName}-${counter}.md`);
    counter += 1;
  }
  return candidate;
}

function buildRawNote({ doc, resolved, ref, sourceUrl, importedAt }) {
  return [
    "---",
    "source: feishu",
    `source_url: ${JSON.stringify(sourceUrl)}`,
    `document_id: ${JSON.stringify(resolved.documentId)}`,
    `document_type: ${JSON.stringify(resolved.type)}`,
    `wiki_token: ${JSON.stringify(resolved.wikiToken || "")}`,
    `revision_id: ${JSON.stringify(doc.revisionId || "")}`,
    `imported_at: ${JSON.stringify(importedAt)}`,
    "---",
    "",
    `# ${doc.title}`,
    "",
    `> 来源：${sourceUrl}`,
    `> 导入时间：${importedAt}`,
    `> 飞书引用：${ref.type}:${ref.token}`,
    "",
    "## Codex 整理区",
    "",
    "- [ ] 提炼可复用知识，必要时写入 [[知识库]]。",
    "- [ ] 如果这是一个正在推进的事情，补充或更新 [[项目]] 页面。",
    "- [ ] 保留本页作为原始资料快照，不在这里做大幅改写。",
    "",
    "## 原文",
    "",
    doc.content.trim(),
    "",
  ].join("\n");
}

async function updateIndex(indexFile, notePath, title, sourceUrl, importedAt) {
  const rel = toVaultRelative(notePath).replace(/\.md$/, "");
  const line = `- ${importedAt.slice(0, 10)} [[${rel}|${title}]] - ${sourceUrl}`;
  let current = "";
  if (fsSync.existsSync(indexFile)) {
    current = await fs.readFile(indexFile, "utf8");
  }
  if (!current.trim()) {
    current = "# 飞书原始资料索引\n\n";
  }
  if (!current.includes(`[[${rel}|`)) {
    current = `${current.trimEnd()}\n${line}\n`;
  }
  await fs.writeFile(indexFile, current, "utf8");
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help || !args.input) {
    console.log(usage());
    process.exit(args.help ? 0 : 1);
  }

  const config = loadConfig();
  const ref = parseFeishuRef(args.input);
  const accessToken = await getAccessToken(config);
  const resolved = await resolveDocument(config, accessToken, ref);
  const doc = await getDocument(config, accessToken, resolved.documentId);
  const importedAt = new Date().toISOString();
  const date = importedAt.slice(0, 10);
  const baseName = `${date}-${sanitizeFilePart(doc.title)}`;
  const notePath = await uniqueFilePath(args.rawDir, baseName);
  const sourceUrl = ref.sourceUrl || args.input;
  const note = buildRawNote({ doc, resolved, ref, sourceUrl, importedAt });

  if (!args.dryRun) {
    await fs.mkdir(args.rawDir, { recursive: true });
    await fs.writeFile(notePath, note, "utf8");
    await updateIndex(args.indexFile, notePath, doc.title, sourceUrl, importedAt);
  }

  console.log(`title=${doc.title}`);
  console.log(`document_id=${resolved.documentId}`);
  console.log(`note=${notePath}`);
  console.log(`index=${args.indexFile}`);
  if (args.dryRun) {
    console.log("dry_run=true");
  }
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
});
