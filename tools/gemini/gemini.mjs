#!/usr/bin/env node

import { existsSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { basename, dirname, extname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const SCRIPT_DIR = dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = resolve(SCRIPT_DIR, "../..");
const ENV_PATH = resolve(PROJECT_ROOT, ".env.gemini");
const INLINE_FILE_LIMIT_BYTES = 20 * 1024 * 1024;
const FILE_ACTIVE_TIMEOUT_MS = 10 * 60 * 1000;

function loadEnvFile(path) {
  if (!existsSync(path)) return;
  const text = readFileSync(path, "utf8");
  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const match = /^([A-Za-z_][A-Za-z0-9_]*)=(.*)$/.exec(line);
    if (!match) continue;
    const [, key, rawValue] = match;
    if (process.env[key] !== undefined) continue;
    process.env[key] = rawValue.replace(/^["']|["']$/g, "");
  }
}

function usage() {
  console.log(`Usage:
  node tools/gemini/gemini.mjs [options] "prompt"
  node tools/gemini/gemini.mjs --file /path/to/video.mp4 "summarize with timestamps"

Options:
  --model <name>        Gemini model. Default: GEMINI_MODEL or gemini-2.5-flash
  --file <path>         Attach a local image/audio/video file. Repeatable
  --uri <uri>           Attach a Gemini file URI or public video URL. Repeatable
  --mime <mime>         MIME type for the previous --uri. Default: video/mp4
  --upload-files        Force Gemini Files API upload for every --file
  --system <text>       System instruction
  --temperature <num>   Generation temperature
  --out <path>          Write text output to a file
  --json                Print full JSON response
  --help                Show this help

Environment:
  GEMINI_API_KEY or GOOGLE_API_KEY, optionally loaded from .env.gemini
`);
}

function parseArgs(argv) {
  const options = {
    files: [],
    uris: [],
    json: false,
    model: undefined,
    out: undefined,
    system: undefined,
    temperature: undefined,
    uploadFiles: false,
    promptParts: [],
  };

  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === "--help" || arg === "-h") {
      options.help = true;
    } else if (arg === "--json") {
      options.json = true;
    } else if (arg === "--model") {
      options.model = argv[++index];
    } else if (arg === "--file") {
      options.files.push(argv[++index]);
    } else if (arg === "--uri") {
      options.uris.push({ uri: argv[++index], mimeType: "video/mp4" });
    } else if (arg === "--mime") {
      if (options.uris.length === 0) {
        throw new Error("--mime must follow --uri");
      }
      options.uris[options.uris.length - 1].mimeType = argv[++index];
    } else if (arg === "--upload-files") {
      options.uploadFiles = true;
    } else if (arg === "--system") {
      options.system = argv[++index];
    } else if (arg === "--temperature") {
      options.temperature = Number(argv[++index]);
    } else if (arg === "--out") {
      options.out = argv[++index];
    } else if (arg.startsWith("--")) {
      throw new Error(`Unknown option: ${arg}`);
    } else {
      options.promptParts.push(arg);
    }
  }

  return options;
}

function mimeForPath(path) {
  const ext = extname(path).toLowerCase();
  const map = {
    ".avi": "video/avi",
    ".flac": "audio/flac",
    ".gif": "image/gif",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".m4a": "audio/mp4",
    ".mov": "video/mov",
    ".mp3": "audio/mpeg",
    ".mp4": "video/mp4",
    ".mpeg": "video/mpeg",
    ".mpg": "video/mpg",
    ".oga": "audio/ogg",
    ".ogg": "audio/ogg",
    ".png": "image/png",
    ".wav": "audio/wav",
    ".webm": "video/webm",
    ".webp": "image/webp",
    ".wmv": "video/wmv",
  };
  return map[ext] || "application/octet-stream";
}

function inlineFilePart(path) {
  const absolutePath = resolve(path);
  if (!existsSync(absolutePath)) {
    throw new Error(`File not found: ${absolutePath}`);
  }
  const size = statSync(absolutePath).size;
  if (size > INLINE_FILE_LIMIT_BYTES) {
    throw new Error(
      `File is ${Math.ceil(size / 1024 / 1024)}MB, above the 20MB inline limit: ${absolutePath}\n` +
        "Use a shorter clip/compressed file, or upgrade this tool to Gemini Files API upload.",
    );
  }
  return {
    inline_data: {
      mime_type: mimeForPath(absolutePath),
      data: readFileSync(absolutePath).toString("base64"),
    },
  };
}

function fileDataPart(fileUri, mimeType) {
  return {
    file_data: {
      mime_type: mimeType,
      file_uri: fileUri,
    },
  };
}

async function parseJsonResponse(response) {
  const text = await response.text();
  if (!text) return {};
  try {
    return JSON.parse(text);
  } catch {
    return { raw: text };
  }
}

async function uploadFile(apiKey, path) {
  const absolutePath = resolve(path);
  if (!existsSync(absolutePath)) {
    throw new Error(`File not found: ${absolutePath}`);
  }

  const size = statSync(absolutePath).size;
  const mimeType = mimeForPath(absolutePath);
  const displayName = basename(absolutePath);
  const startResponse = await fetch("https://generativelanguage.googleapis.com/upload/v1beta/files", {
    method: "POST",
    headers: {
      "x-goog-api-key": apiKey,
      "X-Goog-Upload-Protocol": "resumable",
      "X-Goog-Upload-Command": "start",
      "X-Goog-Upload-Header-Content-Length": String(size),
      "X-Goog-Upload-Header-Content-Type": mimeType,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ file: { display_name: displayName } }),
  });
  const uploadUrl = startResponse.headers.get("x-goog-upload-url");
  if (!startResponse.ok || !uploadUrl) {
    const errorJson = await parseJsonResponse(startResponse);
    throw new Error(`Gemini file upload start failed: ${errorJson?.error?.message || startResponse.statusText}`);
  }

  const uploadResponse = await fetch(uploadUrl, {
    method: "POST",
    headers: {
      "Content-Length": String(size),
      "X-Goog-Upload-Offset": "0",
      "X-Goog-Upload-Command": "upload, finalize",
    },
    body: readFileSync(absolutePath),
  });
  const uploadJson = await parseJsonResponse(uploadResponse);
  if (!uploadResponse.ok) {
    throw new Error(`Gemini file upload failed: ${uploadJson?.error?.message || uploadResponse.statusText}`);
  }

  const file = uploadJson.file;
  if (!file?.uri || !file?.name) {
    throw new Error("Gemini file upload did not return a usable file URI.");
  }

  const activeFile = await waitForFileActive(apiKey, file);
  return fileDataPart(activeFile.uri, activeFile.mimeType || mimeType);
}

async function waitForFileActive(apiKey, file) {
  const startedAt = Date.now();
  let current = file;
  while (current.state && current.state !== "ACTIVE") {
    if (current.state === "FAILED") {
      throw new Error(`Gemini file processing failed: ${current.name}`);
    }
    if (Date.now() - startedAt > FILE_ACTIVE_TIMEOUT_MS) {
      throw new Error(`Timed out waiting for Gemini file processing: ${current.name}`);
    }
    await new Promise((resolvePromise) => setTimeout(resolvePromise, 3000));
    const response = await fetch(`https://generativelanguage.googleapis.com/v1beta/${current.name}?key=${encodeURIComponent(apiKey)}`);
    const responseJson = await parseJsonResponse(response);
    if (!response.ok) {
      throw new Error(`Gemini file status failed: ${responseJson?.error?.message || response.statusText}`);
    }
    current = responseJson.file || responseJson;
  }
  return current;
}

async function buildFileParts(apiKey, options) {
  const parts = [];
  for (const path of options.files) {
    const absolutePath = resolve(path);
    const size = statSync(absolutePath).size;
    if (options.uploadFiles || size > INLINE_FILE_LIMIT_BYTES) {
      parts.push(await uploadFile(apiKey, absolutePath));
    } else {
      parts.push(inlineFilePart(absolutePath));
    }
  }
  for (const item of options.uris) {
    parts.push(fileDataPart(item.uri, item.mimeType));
  }
  return parts;
}

async function readPrompt(promptParts) {
  const inlinePrompt = promptParts.join(" ").trim();
  if (inlinePrompt) return inlinePrompt;
  if (process.stdin.isTTY) return "";
  return await new Promise((resolvePromise, rejectPromise) => {
    let data = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (chunk) => {
      data += chunk;
    });
    process.stdin.on("end", () => resolvePromise(data.trim()));
    process.stdin.on("error", rejectPromise);
  });
}

function extractText(responseJson) {
  const parts = responseJson?.candidates?.[0]?.content?.parts || [];
  return parts.map((part) => part.text || "").join("").trim();
}

async function main() {
  loadEnvFile(ENV_PATH);

  const options = parseArgs(process.argv.slice(2));
  if (options.help) {
    usage();
    return;
  }

  const apiKey = process.env.GEMINI_API_KEY || process.env.GOOGLE_API_KEY;
  if (!apiKey) {
    throw new Error(
      "Missing GEMINI_API_KEY. Create .env.gemini from .env.gemini.example and set your key.",
    );
  }

  const prompt = await readPrompt(options.promptParts);
  if (!prompt) {
    throw new Error("Missing prompt.");
  }

  const model = options.model || process.env.GEMINI_MODEL || "gemini-2.5-flash";
  const modelPath = model.startsWith("models/") ? model : `models/${model}`;
  const endpoint = `https://generativelanguage.googleapis.com/v1beta/${modelPath}:generateContent?key=${encodeURIComponent(apiKey)}`;

  const parts = [...(await buildFileParts(apiKey, options)), { text: prompt }];
  const body = {
    contents: [{ role: "user", parts }],
  };
  if (options.system) {
    body.system_instruction = { parts: [{ text: options.system }] };
  }
  if (Number.isFinite(options.temperature)) {
    body.generationConfig = { temperature: options.temperature };
  }

  const response = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const responseJson = await parseJsonResponse(response);
  if (!response.ok) {
    const message = responseJson?.error?.message || `${response.status} ${response.statusText}`;
    throw new Error(`Gemini API error: ${message}`);
  }

  const output = options.json ? JSON.stringify(responseJson, null, 2) : extractText(responseJson);
  if (options.out) {
    const outputPath = resolve(options.out);
    writeFileSync(outputPath, output + "\n", "utf8");
    console.error(`Wrote ${basename(outputPath)}`);
  } else {
    console.log(output);
  }
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
