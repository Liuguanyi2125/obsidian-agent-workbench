import fs from "node:fs";
import os from "node:os";
import path from "node:path";

export const API_KEY_HELP =
  "ELEVENLABS_API_KEY is not set. Export it, set ELEVENLABS_API_KEY_FILE, or store it in ~/.config/elevenlabs/api_key.";

function readKeyFile(filePath) {
  try {
    const stat = fs.statSync(filePath);
    if (!stat.isFile()) {
      return "";
    }
    return fs.readFileSync(filePath, "utf8").trim();
  } catch {
    return "";
  }
}

export function readApiKey() {
  if (process.env.ELEVENLABS_API_KEY) {
    return process.env.ELEVENLABS_API_KEY.trim();
  }

  const files = [];
  if (process.env.ELEVENLABS_API_KEY_FILE) {
    files.push(process.env.ELEVENLABS_API_KEY_FILE);
  }
  files.push(path.join(os.homedir(), ".config", "elevenlabs", "api_key"));

  for (const filePath of files) {
    const apiKey = readKeyFile(filePath);
    if (apiKey) {
      return apiKey;
    }
  }

  return "";
}
