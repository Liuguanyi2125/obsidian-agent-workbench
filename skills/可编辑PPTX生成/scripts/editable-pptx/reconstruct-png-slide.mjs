#!/usr/bin/env node

import fs from "node:fs/promises";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const workRoot = process.cwd();

function slugify(value) {
  const ascii = String(value)
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return ascii || "png-rebuild";
}

function parseArgs(argv) {
  const args = {
    sourcePng: null,
    projectName: null,
    title: "PNG 重建可编辑 Slide",
    output: null,
    keepSourceImage: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--project") {
      args.projectName = argv[i + 1];
      i += 1;
    } else if (arg === "--title") {
      args.title = argv[i + 1];
      i += 1;
    } else if (arg === "--output") {
      args.output = argv[i + 1];
      i += 1;
    } else if (arg === "--keep-source-image") {
      args.keepSourceImage = true;
    } else if (!args.sourcePng) {
      args.sourcePng = arg;
    }
  }
  if (!args.sourcePng) {
    throw new Error("Usage: node reconstruct-png-slide.mjs /path/to/source.png [--project name] [--title title]");
  }
  args.sourcePng = path.resolve(workRoot, args.sourcePng);
  args.projectName = args.projectName || slugify(path.basename(args.sourcePng, path.extname(args.sourcePng)));
  args.output = path.resolve(workRoot, args.output || `outputs/pptx/${args.projectName}`);
  return args;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  await fs.mkdir(args.output, { recursive: true });
  const inputPath = path.join(args.output, "input.json");
  const input = {
    projectName: args.projectName,
    title: args.title,
    outputDir: args.output,
    subtitle: "PNG 参考图重建为可编辑对象",
    audience: "需要把 AI 生成 PNG PPT 页面改成可编辑 slide 的用户",
    slides: [
      {
        kind: "png-rebuild",
        title: args.title,
        sourcePng: args.sourcePng,
        minObjects: 3,
        reconstruction: {
          autoDetectShapes: true,
          keepSourceImage: args.keepSourceImage,
          objects: [
            {
              type: "text",
              unit: "percent",
              x: 5,
              y: 5,
              w: 52,
              h: 8,
              content: args.title,
              style: {
                fontSize: 24,
                bold: true,
                color: "#17211B"
              }
            }
          ],
        },
      },
    ],
  };
  await fs.writeFile(inputPath, `${JSON.stringify(input, null, 2)}\n`, "utf8");

  const generator = path.join(__dirname, "generate-editable-pptx.mjs");
  const result = spawnSync(process.execPath, [generator, inputPath, "--output", args.output], {
    cwd: workRoot,
    env: process.env,
    encoding: "utf8",
  });
  if (result.stdout) process.stdout.write(result.stdout);
  if (result.stderr) process.stderr.write(result.stderr);
  if (result.status !== 0) process.exit(result.status || 1);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
