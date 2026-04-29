#!/usr/bin/env node

import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WORKSPACE_ROOT = path.resolve(__dirname, "../..");
const DEFAULT_ENV_FILE = path.join(WORKSPACE_ROOT, ".env.feishu-mcp");
const LARK_MCP_BIN = path.join(__dirname, "node_modules", "@larksuiteoapi", "lark-mcp", "dist", "cli.js");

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

function coerceBoolean(value, defaultValue = false) {
  if (value == null || value === "") {
    return defaultValue;
  }
  return ["1", "true", "yes", "on"].includes(String(value).trim().toLowerCase());
}

function loadConfig() {
  const envFilePath = process.env.FEISHU_MCP_ENV_FILE || DEFAULT_ENV_FILE;
  let fileEnv = {};
  if (fs.existsSync(envFilePath)) {
    fileEnv = parseEnvFile(fs.readFileSync(envFilePath, "utf8"));
  }
  const merged = { ...fileEnv, ...process.env };

  return {
    envFilePath,
    appId: merged.FEISHU_APP_ID || merged.LARK_APP_ID || "",
    appSecret: merged.FEISHU_APP_SECRET || merged.LARK_APP_SECRET || "",
    domain: merged.FEISHU_DOMAIN || merged.LARK_DOMAIN || "https://open.feishu.cn",
    tools: merged.FEISHU_MCP_TOOLS || merged.LARK_MCP_TOOLS || "preset.doc.default,docx.v1.document.get",
    toolNameCase: merged.FEISHU_TOOL_NAME_CASE || merged.LARK_TOOL_NAME_CASE || "dot",
    language: merged.FEISHU_MCP_LANGUAGE || merged.LARK_MCP_LANGUAGE || "zh",
    oauth: coerceBoolean(merged.FEISHU_OAUTH || merged.LARK_OAUTH, false),
    tokenMode: merged.FEISHU_TOKEN_MODE || merged.LARK_TOKEN_MODE || "user_access_token",
    scope: merged.FEISHU_OAUTH_SCOPE || merged.LARK_OAUTH_SCOPE || "",
  };
}

function requireCredentials(config) {
  const missing = [];
  if (!config.appId) {
    missing.push("FEISHU_APP_ID");
  }
  if (!config.appSecret) {
    missing.push("FEISHU_APP_SECRET");
  }
  if (missing.length) {
    throw new Error(
      `缺少飞书 MCP 配置：${missing.join(", ")}。请编辑 ${config.envFilePath} 后重试。`,
    );
  }
  if (!fs.existsSync(LARK_MCP_BIN)) {
    throw new Error(`找不到 @larksuiteoapi/lark-mcp CLI：${LARK_MCP_BIN}。请先运行 npm install。`);
  }
}

function buildArgs(config, mode, extraArgs = []) {
  const args = [LARK_MCP_BIN, mode, "-a", config.appId, "-s", config.appSecret, "--domain", config.domain];

  if (config.tools && mode === "mcp") {
    args.push("-t", config.tools, "--tool-name-case", config.toolNameCase, "--language", config.language);
  }

  if (config.oauth) {
    if (mode === "mcp") {
      args.push("--oauth", "--token-mode", config.tokenMode);
    }
    if (mode === "login" && config.scope) {
      args.push("--scope", config.scope);
    }
  }

  return [...args, ...extraArgs];
}

function main() {
  const rawArgs = process.argv.slice(2);
  const mode = rawArgs[0] === "login" ? "login" : "mcp";
  const extraArgs = rawArgs[0] === "login" ? rawArgs.slice(1) : rawArgs;
  const config = loadConfig();
  requireCredentials(config);

  const child = spawn(process.execPath, buildArgs(config, mode, extraArgs), {
    stdio: "inherit",
    env: process.env,
  });

  child.on("exit", (code, signal) => {
    if (signal) {
      process.kill(process.pid, signal);
      return;
    }
    process.exit(code ?? 0);
  });
}

try {
  main();
} catch (error) {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
}
