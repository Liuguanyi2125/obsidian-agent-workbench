#!/usr/bin/env node

import process from "node:process";
import { API_KEY_HELP, readApiKey } from "./lib/api-key.mjs";

function usage() {
  return `Usage:
  node skills/elevenlabs-tts/scripts/list-voices.mjs [options]

Options:
  --search TEXT       Filter by voice name, category, or labels
  --limit N           Maximum rows to print
  --json              Print raw JSON
  --help, -h          Show this help

Environment:
  ELEVENLABS_API_KEY       Required
  ELEVENLABS_API_KEY_FILE  Optional path to a file containing only the API key

Fallback key file:
  ~/.config/elevenlabs/api_key`;
}

function fail(message, exitCode = 2) {
  console.error(`error: ${message}`);
  process.exit(exitCode);
}

function parseArgs(argv) {
  const options = { json: false };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--help" || arg === "-h") {
      console.log(usage());
      process.exit(0);
    }
    if (arg === "--json") {
      options.json = true;
      continue;
    }
    if (arg === "--search") {
      options.search = argv[i + 1];
      if (!options.search) fail("--search requires a value");
      i += 1;
      continue;
    }
    if (arg === "--limit") {
      const limit = Number(argv[i + 1]);
      if (!Number.isInteger(limit) || limit < 1) fail("--limit must be a positive integer");
      options.limit = limit;
      i += 1;
      continue;
    }
    fail(`unknown argument: ${arg}`);
  }
  return options;
}

function searchableText(voice) {
  const labels = voice.labels ? Object.values(voice.labels).join(" ") : "";
  return [voice.name, voice.category, labels, voice.description]
    .filter(Boolean)
    .join(" ")
    .toLowerCase();
}

function fit(value, width) {
  const text = String(value || "");
  if (text.length <= width) {
    return text.padEnd(width, " ");
  }
  if (width <= 1) {
    return text.slice(0, width);
  }
  return `${text.slice(0, Math.max(0, width - 3))}...`.slice(0, width);
}

async function main() {
  const options = parseArgs(process.argv.slice(2));
  const apiKey = readApiKey();
  if (!apiKey) {
    fail(API_KEY_HELP);
  }

  const response = await fetch("https://api.elevenlabs.io/v1/voices", {
    headers: {
      "xi-api-key": apiKey,
    },
  });

  if (!response.ok) {
    const responseText = await response.text();
    fail(`${response.status} from ElevenLabs: ${responseText.slice(0, 2000)}`, 1);
  }

  const data = await response.json();
  let voices = Array.isArray(data.voices) ? data.voices : [];
  if (options.search) {
    const needle = options.search.toLowerCase();
    voices = voices.filter((voice) => searchableText(voice).includes(needle));
  }
  if (options.limit) {
    voices = voices.slice(0, options.limit);
  }

  if (options.json) {
    console.log(JSON.stringify(voices, null, 2));
    return;
  }

  if (!voices.length) {
    console.log("No voices matched.");
    return;
  }

  console.log(`${fit("VOICE_ID", 22)}  ${fit("NAME", 24)}  ${fit("CATEGORY", 14)}  LABELS`);
  for (const voice of voices) {
    const labels = voice.labels
      ? Object.entries(voice.labels).map(([key, value]) => `${key}:${value}`).join(", ")
      : "";
    console.log(
      `${fit(voice.voice_id, 22)}  ${fit(voice.name, 24)}  ${fit(voice.category, 14)}  ${labels}`,
    );
  }
}

main().catch((error) => {
  fail(error && error.message ? error.message : String(error), 1);
});
