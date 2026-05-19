#!/usr/bin/env node

import fs from "node:fs/promises";
import fsSync from "node:fs";
import path from "node:path";
import os from "node:os";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const workRoot = process.cwd();
const bundledNodeModules = path.join(
  os.homedir(),
  ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules",
);
const fallbackNodeModuleDirs = [
  process.env.CODEX_NODE_MODULES,
  path.join(__dirname, "node_modules"),
  path.resolve(__dirname, "../../../..", "tools/editable-pptx/node_modules"),
  bundledNodeModules,
].filter(Boolean);

function pnpmModuleDirs(name) {
  const pnpmRoot = path.join(bundledNodeModules, ".pnpm");
  try {
    return fsSync
      .readdirSync(pnpmRoot, { withFileTypes: true })
      .filter((entry) => entry.isDirectory() && entry.name.startsWith(`${name}@`))
      .map((entry) => path.join(pnpmRoot, entry.name, "node_modules"));
  } catch {
    return [];
  }
}

function loadModule(name) {
  try {
    return require(name);
  } catch (firstError) {
    for (const moduleDir of [...fallbackNodeModuleDirs, ...pnpmModuleDirs(name)]) {
      try {
        return require(path.join(moduleDir, name));
      } catch {
        // Try the next dependency location.
      }
    }
    throw firstError;
  }
}

const JSZip = loadModule("jszip");

function countMatches(text, pattern) {
  return [...text.matchAll(pattern)].length;
}

function officeUnsafeShapeExtents(xml) {
  const shapes = [...xml.matchAll(/<p:sp\b[\s\S]*?<\/p:sp>/g)].map((match) => match[0]);
  return shapes
    .map((shape, index) => {
      const id = shape.match(/<p:cNvPr id="([^"]+)"/)?.[1] || String(index + 1);
      const name = shape.match(/<p:cNvPr id="[^"]+" name="([^"]*)"/)?.[1] || "";
      const ext = shape.match(/<a:ext cx="(-?\d+)" cy="(-?\d+)"\/>/);
      if (!ext) return null;
      const cx = Number(ext[1]);
      const cy = Number(ext[2]);
      if (cx > 0 && cy > 0) return null;
      return { id, name, cx, cy };
    })
    .filter(Boolean);
}

function slideNumber(fileName) {
  return Number(path.basename(fileName).match(/slide(\d+)\.xml/)?.[1] || 0);
}

function parseArgs(argv) {
  return {
    pptxPath: path.resolve(workRoot, argv[0] || "outputs/pptx/editable-pptx-demo/deck.pptx"),
    manifestPath: argv[1] ? path.resolve(workRoot, argv[1]) : null,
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
    const unsafeExtents = officeUnsafeShapeExtents(xml);
    const expected = manifest?.slides?.[i];
    const minObjects = expected?.minObjects || (i === 0 ? 5 : 8);

    const checks = {
      meetsMinObjects: objectCount >= minObjects,
      hasNativeText: textRunCount > 0,
      hasNativeObjects: nativeObjectCount > 0,
      notSingleRasterSlide: !(pictureCount === objectCount && textRunCount === 0),
      hasOfficeSafeExtents: unsafeExtents.length === 0,
    };

    const result = {
      slide: i + 1,
      file,
      objectCount,
      shapeCount,
      pictureCount,
      graphicFrameCount,
      textRunCount,
      unsafeExtents,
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
