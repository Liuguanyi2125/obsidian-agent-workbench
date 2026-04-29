#!/usr/bin/env node

import fs from "node:fs";
import path from "node:path";
import process from "node:process";
import { API_KEY_HELP, readApiKey } from "./lib/api-key.mjs";

const DEFAULT_VOICE_ID = process.env.ELEVENLABS_VOICE_ID || "JBFqnCBsd6RMkjVDRZzb";
const DEFAULT_MODEL_ID = process.env.ELEVENLABS_MODEL_ID || "eleven_multilingual_v2";
const DEFAULT_OUTPUT_FORMAT = process.env.ELEVENLABS_OUTPUT_FORMAT || "mp3_44100_128";

const VALUE_FLAGS = new Map([
  ["-t", "text"],
  ["--text", "text"],
  ["-i", "input"],
  ["--input", "input"],
  ["-o", "output"],
  ["--output", "output"],
  ["--voice-id", "voiceId"],
  ["--model-id", "modelId"],
  ["--output-format", "outputFormat"],
  ["--language-code", "languageCode"],
  ["--stability", "stability"],
  ["--similarity-boost", "similarityBoost"],
  ["--style", "style"],
  ["--speed", "speed"],
  ["--speaker-boost", "speakerBoost"],
  ["--seed", "seed"],
  ["--previous-text", "previousText"],
  ["--next-text", "nextText"],
  ["--text-normalization", "textNormalization"],
  ["--optimize-streaming-latency", "optimizeStreamingLatency"],
  ["--enable-logging", "enableLogging"],
]);

function usage() {
  return `Usage:
  node skills/elevenlabs-tts/scripts/tts.mjs --text "Text to speak" [options]
  node skills/elevenlabs-tts/scripts/tts.mjs --input script.txt --output output.mp3 [options]

Required:
  --text, -t TEXT                Text to synthesize
  --input, -i FILE               Read text from a UTF-8 file instead

Options:
  --output, -o FILE              Output audio path (default: outputs/elevenlabs/<timestamp>.<ext>)
  --voice-id ID                  Voice ID (default: ELEVENLABS_VOICE_ID or George)
  --model-id ID                  Model ID (default: ELEVENLABS_MODEL_ID or eleven_multilingual_v2)
  --output-format FORMAT         Example: mp3_44100_128, wav_44100, pcm_24000
  --language-code CODE           ISO 639-1 language code, for example zh or en
  --stability NUMBER             Voice setting, 0.0 to 1.0
  --similarity-boost NUMBER      Voice setting, 0.0 to 1.0
  --style NUMBER                 Voice setting, 0.0 to 1.0
  --speed NUMBER                 Voice setting, 0.25 to 4.0
  --speaker-boost true|false     Voice setting
  --seed INTEGER                 Best-effort deterministic seed
  --previous-text TEXT           Context for stitched long-form output
  --next-text TEXT               Context for stitched long-form output
  --text-normalization auto|on|off
  --optimize-streaming-latency N Deprecated ElevenLabs latency knob
  --enable-logging true|false    Set false only when your plan supports zero retention mode
  --json                         Print machine-readable result
  --help, -h                     Show this help

Environment:
  ELEVENLABS_API_KEY             Required
  ELEVENLABS_API_KEY_FILE        Optional path to a file containing only the API key
  ELEVENLABS_VOICE_ID            Optional default voice
  ELEVENLABS_MODEL_ID            Optional default model
  ELEVENLABS_OUTPUT_FORMAT       Optional default output format

Fallback key file:
  ~/.config/elevenlabs/api_key`;
}

function fail(message, exitCode = 2) {
  console.error(`error: ${message}`);
  process.exit(exitCode);
}

function parseArgs(argv) {
  const options = {
    voiceId: DEFAULT_VOICE_ID,
    modelId: DEFAULT_MODEL_ID,
    outputFormat: DEFAULT_OUTPUT_FORMAT,
    json: false,
  };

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
    const key = VALUE_FLAGS.get(arg);
    if (!key) {
      fail(`unknown argument: ${arg}`);
    }
    const value = argv[i + 1];
    if (value === undefined || value.startsWith("-")) {
      fail(`${arg} requires a value`);
    }
    options[key] = value;
    i += 1;
  }

  return options;
}

function parseNumber(name, value, min, max) {
  if (value === undefined) {
    return undefined;
  }
  const number = Number(value);
  if (!Number.isFinite(number) || number < min || number > max) {
    fail(`${name} must be a number from ${min} to ${max}`);
  }
  return number;
}

function parseInteger(name, value, min, max) {
  if (value === undefined) {
    return undefined;
  }
  const number = Number(value);
  if (!Number.isInteger(number) || number < min || number > max) {
    fail(`${name} must be an integer from ${min} to ${max}`);
  }
  return number;
}

function parseBoolean(name, value) {
  if (value === undefined) {
    return undefined;
  }
  if (value === "true") {
    return true;
  }
  if (value === "false") {
    return false;
  }
  fail(`${name} must be true or false`);
}

function outputExtension(outputFormat) {
  if (outputFormat.startsWith("mp3_")) return ".mp3";
  if (outputFormat.startsWith("wav_")) return ".wav";
  if (outputFormat.startsWith("pcm_")) return ".pcm";
  if (outputFormat.startsWith("ulaw_")) return ".ulaw";
  if (outputFormat.startsWith("alaw_")) return ".alaw";
  if (outputFormat.startsWith("opus_")) return ".opus";
  return ".bin";
}

function timestamp() {
  const d = new Date();
  const pad = (value) => String(value).padStart(2, "0");
  return [
    d.getFullYear(),
    pad(d.getMonth() + 1),
    pad(d.getDate()),
    "-",
    pad(d.getHours()),
    pad(d.getMinutes()),
    pad(d.getSeconds()),
  ].join("");
}

async function readStdinIfPiped() {
  if (process.stdin.isTTY) {
    return "";
  }
  const chunks = [];
  for await (const chunk of process.stdin) {
    chunks.push(Buffer.from(chunk));
  }
  return Buffer.concat(chunks).toString("utf8");
}

function ensureParentDir(filePath) {
  fs.mkdirSync(path.dirname(path.resolve(filePath)), { recursive: true });
}

function buildVoiceSettings(options) {
  const voiceSettings = {};
  const stability = parseNumber("--stability", options.stability, 0, 1);
  const similarityBoost = parseNumber("--similarity-boost", options.similarityBoost, 0, 1);
  const style = parseNumber("--style", options.style, 0, 1);
  const speed = parseNumber("--speed", options.speed, 0.25, 4);
  const speakerBoost = parseBoolean("--speaker-boost", options.speakerBoost);

  if (stability !== undefined) voiceSettings.stability = stability;
  if (similarityBoost !== undefined) voiceSettings.similarity_boost = similarityBoost;
  if (style !== undefined) voiceSettings.style = style;
  if (speed !== undefined) voiceSettings.speed = speed;
  if (speakerBoost !== undefined) voiceSettings.use_speaker_boost = speakerBoost;

  return Object.keys(voiceSettings).length ? voiceSettings : undefined;
}

async function main() {
  const options = parseArgs(process.argv.slice(2));
  const apiKey = readApiKey();
  if (!apiKey) {
    fail(API_KEY_HELP);
  }

  let text = options.text;
  if (options.input) {
    text = fs.readFileSync(options.input, "utf8");
  }
  if (!text) {
    text = await readStdinIfPiped();
  }
  if (!text || !text.trim()) {
    fail("provide --text, --input, or pipe text on stdin");
  }

  const outputPath = options.output || path.join(
    process.cwd(),
    "outputs",
    "elevenlabs",
    `${timestamp()}-elevenlabs${outputExtension(options.outputFormat)}`,
  );

  const query = new URLSearchParams({ output_format: options.outputFormat });
  const optimizeStreamingLatency = parseInteger(
    "--optimize-streaming-latency",
    options.optimizeStreamingLatency,
    0,
    4,
  );
  const enableLogging = parseBoolean("--enable-logging", options.enableLogging);
  if (optimizeStreamingLatency !== undefined) {
    query.set("optimize_streaming_latency", String(optimizeStreamingLatency));
  }
  if (enableLogging !== undefined) {
    query.set("enable_logging", String(enableLogging));
  }

  const body = {
    text,
    model_id: options.modelId,
  };

  if (options.languageCode) body.language_code = options.languageCode;
  if (options.previousText) body.previous_text = options.previousText;
  if (options.nextText) body.next_text = options.nextText;
  if (options.textNormalization) body.apply_text_normalization = options.textNormalization;
  const seed = parseInteger("--seed", options.seed, 0, 4294967295);
  if (seed !== undefined) body.seed = seed;
  const voiceSettings = buildVoiceSettings(options);
  if (voiceSettings) body.voice_settings = voiceSettings;

  const url = `https://api.elevenlabs.io/v1/text-to-speech/${encodeURIComponent(options.voiceId)}?${query.toString()}`;
  const response = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "xi-api-key": apiKey,
    },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const responseText = await response.text();
    fail(`${response.status} from ElevenLabs: ${responseText.slice(0, 2000)}`, 1);
  }

  const audio = Buffer.from(await response.arrayBuffer());
  ensureParentDir(outputPath);
  fs.writeFileSync(outputPath, audio);

  const result = {
    output: path.resolve(outputPath),
    bytes: audio.length,
    requestId: response.headers.get("request-id") || response.headers.get("x-request-id"),
    characterCount: response.headers.get("x-character-count"),
    voiceId: options.voiceId,
    modelId: options.modelId,
    outputFormat: options.outputFormat,
  };

  if (options.json) {
    console.log(JSON.stringify(result, null, 2));
  } else {
    console.log(`Wrote ${result.output} (${result.bytes} bytes)`);
    if (result.characterCount) console.log(`Characters: ${result.characterCount}`);
    if (result.requestId) console.log(`Request ID: ${result.requestId}`);
  }
}

main().catch((error) => {
  fail(error && error.message ? error.message : String(error), 1);
});
