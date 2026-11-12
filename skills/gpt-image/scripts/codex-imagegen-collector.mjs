#!/usr/bin/env node

import fs from "fs";
import os from "os";
import path from "path";

const DEFAULT_ROOT = path.join(os.homedir(), ".codex", "generated_images");

function usage(exitCode = 0) {
  const text = `Usage:
  snapshot current Codex ImageGen files:
    node skills/gpt-image/scripts/codex-imagegen-collector.mjs snapshot --file before.json [--root DIR]

  collect files generated after snapshot:
    node skills/gpt-image/scripts/codex-imagegen-collector.mjs collect --snapshot before.json --out DIR [--count N] [--prefix P] [--start 1] [--digits 2] [--overwrite] [--allow-fewer] [--root DIR]

Notes:
  This script does not call ImageGen. Codex built-in ImageGen is a model tool,
  not a shell API. This script snapshots and copies auto-saved PNG files from
  ~/.codex/generated_images after the assistant has called ImageGen.
`;
  (exitCode === 0 ? console.log : console.error)(text);
  process.exit(exitCode);
}

function parseArgs(argv) {
  const out = { _: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (!arg.startsWith("--")) {
      out._.push(arg);
      continue;
    }
    const key = arg.slice(2);
    if (["overwrite", "allow-fewer"].includes(key)) {
      out[key] = true;
      continue;
    }
    const value = argv[i + 1];
    if (!value || value.startsWith("--")) {
      throw new Error(`Missing value for --${key}`);
    }
    out[key] = value;
    i += 1;
  }
  return out;
}

function walkPngFiles(root) {
  if (!fs.existsSync(root)) return [];
  const files = [];
  const stack = [root];
  while (stack.length) {
    const dir = stack.pop();
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        stack.push(full);
      } else if (entry.isFile() && entry.name.toLowerCase().endsWith(".png")) {
        const stat = fs.statSync(full);
        files.push({
          path: full,
          mtimeMs: stat.mtimeMs,
          size: stat.size,
        });
      }
    }
  }
  files.sort((a, b) => a.mtimeMs - b.mtimeMs || a.path.localeCompare(b.path));
  return files;
}

function snapshot(args) {
  const root = path.resolve(args.root || DEFAULT_ROOT);
  const file = args.file ? path.resolve(args.file) : null;
  if (!file) usage(2);

  const payload = {
    createdAt: new Date().toISOString(),
    root,
    files: walkPngFiles(root),
  };

  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, JSON.stringify(payload, null, 2));
  console.log(JSON.stringify({
    mode: "snapshot",
    file,
    root,
    count: payload.files.length,
  }, null, 2));
}

function collect(args) {
  const snapshotPath = args.snapshot ? path.resolve(args.snapshot) : null;
  const outDir = args.out ? path.resolve(args.out) : null;
  if (!snapshotPath || !outDir) usage(2);
  if (!fs.existsSync(snapshotPath)) throw new Error(`Snapshot not found: ${snapshotPath}`);

  const before = JSON.parse(fs.readFileSync(snapshotPath, "utf8"));
  const root = path.resolve(args.root || before.root || DEFAULT_ROOT);
  const beforeKeys = new Set((before.files || []).map((file) => `${file.path}|${file.size}|${file.mtimeMs}`));
  const beforePaths = new Set((before.files || []).map((file) => file.path));
  const after = walkPngFiles(root);

  let generated = after.filter((file) => !beforeKeys.has(`${file.path}|${file.size}|${file.mtimeMs}`));
  generated = generated.filter((file) => !beforePaths.has(file.path) || file.mtimeMs > Date.parse(before.createdAt || 0));
  generated.sort((a, b) => a.mtimeMs - b.mtimeMs || a.path.localeCompare(b.path));

  const expected = args.count ? Number(args.count) : null;
  if (expected && generated.length < expected && !args["allow-fewer"]) {
    throw new Error(`Expected at least ${expected} new PNG files, found ${generated.length}. Use --allow-fewer to copy partial results.`);
  }
  if (expected) generated = generated.slice(0, expected);

  const prefix = args.prefix || "image-";
  const start = args.start ? Number(args.start) : 1;
  const digits = args.digits ? Number(args.digits) : 2;
  const overwrite = Boolean(args.overwrite);

  fs.mkdirSync(outDir, { recursive: true });
  const copied = generated.map((file, idx) => {
    const index = String(start + idx).padStart(digits, "0");
    const target = path.join(outDir, `${prefix}${index}.png`);
    if (fs.existsSync(target) && !overwrite) {
      throw new Error(`Target exists: ${target}. Pass --overwrite to replace it.`);
    }
    fs.copyFileSync(file.path, target);
    return {
      index: start + idx,
      source: file.path,
      target,
      sourceMtimeMs: file.mtimeMs,
      sourceSize: file.size,
    };
  });

  const manifestPath = path.join(outDir, "codex-imagegen-collection-manifest.json");
  fs.writeFileSync(manifestPath, JSON.stringify({
    generatedAt: new Date().toISOString(),
    mode: "codex-built-in-imagegen-collector",
    root,
    snapshot: snapshotPath,
    outDir,
    copiedCount: copied.length,
    copied,
  }, null, 2));

  console.log(JSON.stringify({
    mode: "collect",
    root,
    outDir,
    copiedCount: copied.length,
    manifest: manifestPath,
  }, null, 2));
}

try {
  const args = parseArgs(process.argv.slice(2));
  const command = args._[0];
  if (!command || command === "help" || command === "--help") usage(0);
  if (command === "snapshot") snapshot(args);
  else if (command === "collect") collect(args);
  else throw new Error(`Unknown command: ${command}`);
} catch (error) {
  console.error(`error: ${error.message}`);
  process.exit(1);
}
