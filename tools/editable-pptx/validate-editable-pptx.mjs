#!/usr/bin/env node

import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "../..");
const bundledNodeModules = path.join(
  os.homedir(),
  ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules",
);

function loadModule(name) {
  try {
    return require(name);
  } catch {
    return require(path.join(process.env.CODEX_NODE_MODULES || bundledNodeModules, name));
  }
}

const JSZip = loadModule("jszip");

function countMatches(text, pattern) {
  return [...text.matchAll(pattern)].length;
}

function slideNumber(fileName) {
  return Number(path.basename(fileName).match(/slide(\d+)\.xml/)?.[1] || 0);
}

function parseArgs(argv) {
  return {
    pptxPath: path.resolve(repoRoot, argv[0] || "outputs/pptx/editable-pptx-demo/deck.pptx"),
    manifestPath: argv[1] ? path.resolve(repoRoot, argv[1]) : null,
  };
}

async function readManifest(file) {
  if (!file) return null;
  try {
    return JSON.parse(await fs.readFile(file, "utf8"));
  } catch {
    return null;
  }
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const buffer = await fs.readFile(args.pptxPath);
  const zip = await JSZip.loadAsync(buffer);
  const manifest = await readManifest(args.manifestPath);

  const slideFiles = Object.keys(zip.files)
    .filter((name) => /^ppt\/slides\/slide\d+\.xml$/.test(name))
    .sort((a, b) => slideNumber(a) - slideNumber(b));

  const results = [];
  const failures = [];

  for (let i = 0; i < slideFiles.length; i += 1) {
    const file = slideFiles[i];
    const xml = await zip.file(file).async("string");
    const shapeCount = countMatches(xml, /<p:sp[\s>]/g);
    const pictureCount = countMatches(xml, /<p:pic[\s>]/g);
    const graphicFrameCount = countMatches(xml, /<p:graphicFrame[\s>]/g);
    const textRunCount = countMatches(xml, /<a:t>/g);
    const nativeObjectCount = shapeCount + graphicFrameCount;
    const objectCount = shapeCount + pictureCount + graphicFrameCount;
    const expected = manifest?.slides?.[i];
    const minObjects = expected?.minObjects || (i === 0 ? 5 : 8);

    const checks = {
      meetsMinObjects: objectCount >= minObjects,
      hasNativeText: textRunCount > 0,
      hasNativeObjects: nativeObjectCount > 0,
      notSingleRasterSlide: !(pictureCount === objectCount && textRunCount === 0),
    };

    const result = {
      slide: i + 1,
      file,
      objectCount,
      shapeCount,
      pictureCount,
      graphicFrameCount,
      textRunCount,
      minObjects,
      expectedLayoutObjects: expected?.objectCount,
      checks,
    };
    results.push(result);

    for (const [check, ok] of Object.entries(checks)) {
      if (!ok) {
        failures.push(`slide ${i + 1}: ${check} failed`);
      }
    }
  }

  const report = {
    pptxPath: args.pptxPath,
    manifestPath: args.manifestPath,
    slideCount: slideFiles.length,
    status: failures.length === 0 ? "pass" : "fail",
    results,
    failures,
  };
  console.log(JSON.stringify(report, null, 2));
  if (failures.length > 0) process.exit(1);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
