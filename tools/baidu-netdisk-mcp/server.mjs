#!/usr/bin/env node

import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WORKSPACE_ROOT = path.resolve(__dirname, "../..");
const DEFAULT_ENV_FILE = path.join(WORKSPACE_ROOT, ".env.baidu-netdisk-mcp");
const DEFAULT_BIN = path.join(
  __dirname,
  ".venv",
  "bin",
  "iflow-mcp_baidu-netdisk-netdisk-mcp-server",
);

function parseEnvFile(filePath) {
  if (!fs.existsSync(filePath)) return {};

  const output = {};
  const lines = fs.readFileSync(filePath, "utf8").split(/\r?\n/);
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;

    const index = line.indexOf("=");
    if (index === -1) continue;

    const key = line.slice(0, index).trim();
    let value = line.slice(index + 1).trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    output[key] = value;
  }
  return output;
}

const envFilePath = process.env.BAIDU_NETDISK_MCP_ENV_FILE || DEFAULT_ENV_FILE;
const mergedEnv = {
  ...process.env,
  ...parseEnvFile(envFilePath),
};

if (!mergedEnv.BAIDU_NETDISK_ACCESS_TOKEN) {
  console.error(
    `缺少百度网盘 MCP 配置：BAIDU_NETDISK_ACCESS_TOKEN。请编辑 ${envFilePath} 后重试。`,
  );
  process.exit(1);
}

if (!fs.existsSync(DEFAULT_BIN)) {
  console.error(
    `找不到百度网盘 MCP 启动器：${DEFAULT_BIN}。请先运行 npm --prefix tools/baidu-netdisk-mcp run setup。`,
  );
  process.exit(1);
}

const child = spawn(DEFAULT_BIN, [], {
  env: mergedEnv,
  stdio: "inherit",
});

child.on("exit", (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal);
    return;
  }
  process.exit(code ?? 0);
});

