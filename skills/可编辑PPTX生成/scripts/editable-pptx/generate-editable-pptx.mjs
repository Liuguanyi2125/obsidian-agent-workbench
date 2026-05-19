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

const PptxGenJS = loadModule("pptxgenjs");
const sharp = loadModule("sharp");

let slideSize = { w: 13.333, h: 7.5 };

function parseArgs(argv) {
  const args = { input: null, output: null, noPreview: false };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--output") {
      args.output = argv[i + 1];
      i += 1;
    } else if (arg === "--no-preview") {
      args.noPreview = true;
    } else if (!args.input) {
      args.input = arg;
    }
  }
  return args;
}

function stripHash(color) {
  return String(color || "").replace(/^#/, "").toUpperCase();
}

function withDefaults(spec) {
  const projectName = spec.projectName || slugify(spec.title || "editable-pptx-demo");
  const defaultTheme = {
    fonts: {
      heading: "PingFang SC",
      body: "PingFang SC",
      mono: "Menlo",
    },
    colors: {
      background: "#F7F6F1",
      surface: "#FFFFFF",
      ink: "#17211B",
      muted: "#5F6B63",
      primary: "#0F6B57",
      accent: "#E2A326",
      soft: "#E7EFE9",
      line: "#C8D3CC",
    },
    radius: 0.12,
    margin: 0.56,
    iconStyle: "thin-line-svg",
  };
  return {
    projectName,
    title: spec.title || "Editable PPTX Deck",
    subtitle: spec.subtitle || "",
    audience: spec.audience || "",
    ratio: spec.ratio || "16:9",
    slideSizeIn: spec.slideSizeIn || spec.slideSize || spec.slideSize_in,
    theme: mergeDeep(defaultTheme, spec.theme || {}),
    slides: Array.isArray(spec.slides) && spec.slides.length > 0 ? spec.slides : [],
  };
}

function resolveSlideSize(spec) {
  const raw = spec.slideSizeIn || spec.slideSize || spec.slideSize_in;
  if (Array.isArray(raw) && raw.length >= 2) {
    return { w: Number(raw[0]) || slideSize.w, h: Number(raw[1]) || slideSize.h };
  }
  if (raw && typeof raw === "object") {
    return { w: Number(raw.w || raw.width) || slideSize.w, h: Number(raw.h || raw.height) || slideSize.h };
  }
  return slideSize;
}

function mergeDeep(base, override) {
  const out = { ...base };
  for (const [key, value] of Object.entries(override)) {
    if (value && typeof value === "object" && !Array.isArray(value)) {
      out[key] = mergeDeep(base[key] || {}, value);
    } else {
      out[key] = value;
    }
  }
  return out;
}

function slugify(value) {
  const ascii = String(value)
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return ascii || "editable-pptx-demo";
}

async function ensureDir(dir) {
  await fs.mkdir(dir, { recursive: true });
}

function assetPath(outputDir, rel) {
  return path.join(outputDir, rel);
}

function resolveInputFile(file, inputDir = workRoot) {
  if (!file) return null;
  return path.isAbsolute(file) ? file : path.resolve(inputDir, file);
}

async function writeTextFile(file, text) {
  await ensureDir(path.dirname(file));
  await fs.writeFile(file, text, "utf8");
}

async function svgToPng(svg, file, width, height) {
  await ensureDir(path.dirname(file));
  await sharp(Buffer.from(svg)).resize(width, height).png().toFile(file);
}

async function createAssets(spec, outputDir) {
  const assetsDir = path.join(outputDir, "assets");
  await ensureDir(assetsDir);
  const colors = spec.theme.colors;
  const assets = [];

  const coverSvg = `
  <svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1200" viewBox="0 0 1600 1200">
    <defs>
      <linearGradient id="g" x1="0" x2="1" y1="0" y2="1">
        <stop offset="0" stop-color="${colors.soft}"/>
        <stop offset="1" stop-color="${colors.surface}"/>
      </linearGradient>
      <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%">
        <feDropShadow dx="0" dy="24" stdDeviation="28" flood-color="#0D1B18" flood-opacity="0.16"/>
      </filter>
    </defs>
    <rect width="1600" height="1200" fill="url(#g)"/>
    <path d="M242 899 C445 558 688 398 972 418 C1223 436 1393 301 1481 120 L1600 1200 L182 1200 Z" fill="${colors.primary}" opacity="0.12"/>
    <path d="M376 774 C538 590 782 502 1033 547 C1237 584 1392 513 1505 361" fill="none" stroke="${colors.primary}" stroke-width="34" stroke-linecap="round" opacity="0.42"/>
    <path d="M265 411 L980 201 L1334 773 L616 984 Z" fill="#FFFFFF" opacity="0.88" filter="url(#shadow)"/>
    <path d="M397 454 L952 291 L1201 704 L647 867 Z" fill="${colors.background}" stroke="${colors.line}" stroke-width="8"/>
    <circle cx="1030" cy="302" r="58" fill="${colors.accent}" opacity="0.88"/>
    <circle cx="1260" cy="803" r="36" fill="${colors.primary}" opacity="0.72"/>
    <g fill="none" stroke="${colors.primary}" stroke-width="10" stroke-linecap="round" opacity="0.65">
      <path d="M525 500 H915"/>
      <path d="M525 598 H1078"/>
      <path d="M525 696 H835"/>
    </g>
  </svg>`;
  const coverRel = "assets/cover-visual.png";
  await svgToPng(coverSvg, assetPath(outputDir, coverRel), 1600, 1200);
  assets.push({
    id: "cover-visual",
    type: "png",
    role: "cover main visual without text",
    file: coverRel,
    width: 1600,
    height: 1200,
    prompt:
      spec.slides[0]?.visualPrompt ||
      "abstract layered presentation system, editable objects, clean warm workspace, no text",
    generator: "local-placeholder",
    note: "占位主视觉；正式接入 AI 生图时替换为透明或无文字图片素材。",
  });

  const accentSvg = `
  <svg xmlns="http://www.w3.org/2000/svg" width="900" height="900" viewBox="0 0 900 900">
    <rect width="900" height="900" fill="none"/>
    <circle cx="450" cy="450" r="318" fill="${colors.primary}" opacity="0.11"/>
    <circle cx="450" cy="450" r="196" fill="${colors.accent}" opacity="0.22"/>
    <path d="M172 481 C270 220 522 131 730 268" fill="none" stroke="${colors.primary}" stroke-width="38" stroke-linecap="round" opacity="0.50"/>
    <path d="M249 642 C419 780 650 725 745 535" fill="none" stroke="${colors.accent}" stroke-width="30" stroke-linecap="round" opacity="0.72"/>
  </svg>`;
  const accentRel = "assets/transparent-accent.png";
  await svgToPng(accentSvg, assetPath(outputDir, accentRel), 900, 900);
  assets.push({
    id: "transparent-accent",
    type: "png",
    role: "transparent decorative visual asset",
    file: accentRel,
    width: 900,
    height: 900,
    prompt: "transparent abstract accent, layered circular motion, no text",
    generator: "local-placeholder",
  });

  for (const icon of [
    ["native-layer", "M7 11 L18 5 L29 11 L18 17 Z M7 18 L18 24 L29 18 M7 25 L18 31 L29 25"],
    ["asset-layer", "M8 28 H28 V8 H8 Z M12 24 L17 18 L21 22 L24 17 L28 24 M13 13 H18"],
    ["manifest-layer", "M10 6 H24 L30 12 V30 H10 Z M24 6 V13 H30 M14 17 H26 M14 22 H26 M14 27 H22"],
  ]) {
    const [id, d] = icon;
    const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 36 36">
      <path d="${d}" fill="none" stroke="${colors.primary}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>`;
    const rel = `assets/${id}.svg`;
    await writeTextFile(assetPath(outputDir, rel), svg);
    assets.push({
      id,
      type: "svg",
      role: "editable deck icon asset",
      file: rel,
      width: 36,
      height: 36,
      prompt: `thin-line ${id} icon`,
      generator: "local-svg",
    });
  }

  await createPngRebuildAssets(spec, outputDir, assets);

  return assets;
}

function rgbToHex(rgb) {
  return `#${rgb.map((value) => Math.max(0, Math.min(255, Math.round(value))).toString(16).padStart(2, "0")).join("").toUpperCase()}`;
}

function colorDistance(a, b) {
  return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
}

function quantizeColor(r, g, b, step = 12) {
  return [
    Math.round(r / step) * step,
    Math.round(g / step) * step,
    Math.round(b / step) * step,
  ];
}

function estimateBorderColor(raw, width, height) {
  const counts = new Map();
  const add = (x, y) => {
    const offset = (y * width + x) * 4;
    const key = quantizeColor(raw[offset], raw[offset + 1], raw[offset + 2]).join(",");
    counts.set(key, (counts.get(key) || 0) + 1);
  };
  const step = Math.max(1, Math.floor(Math.min(width, height) / 80));
  for (let x = 0; x < width; x += step) {
    add(x, 0);
    add(x, height - 1);
  }
  for (let y = 0; y < height; y += step) {
    add(0, y);
    add(width - 1, y);
  }
  const [winner] = [...counts.entries()].sort((a, b) => b[1] - a[1])[0] || [["247,246,241"]];
  return winner.split(",").map(Number);
}

function componentStats(raw, width, component) {
  const bboxArea = Math.max(1, (component.maxX - component.minX + 1) * (component.maxY - component.minY + 1));
  const fillRatio = component.count / bboxArea;
  const avg = component.sum.map((value) => value / component.count);
  let variance = 0;
  for (const index of component.pixels) {
    const offset = index * 4;
    variance += colorDistance([raw[offset], raw[offset + 1], raw[offset + 2]], avg);
  }
  return {
    fillRatio,
    avg,
    variance: variance / component.count,
    bboxArea,
    widthPx: component.maxX - component.minX + 1,
    heightPx: component.maxY - component.minY + 1,
  };
}

function findComponents(raw, width, height, background, options = {}) {
  const threshold = options.colorDistanceThreshold || 42;
  const minArea = options.minComponentArea || Math.max(96, Math.floor(width * height * 0.004));
  const mask = new Uint8Array(width * height);
  const visited = new Uint8Array(width * height);
  for (let index = 0; index < width * height; index += 1) {
    const offset = index * 4;
    const alpha = raw[offset + 3];
    const color = [raw[offset], raw[offset + 1], raw[offset + 2]];
    mask[index] = alpha > 20 && colorDistance(color, background) > threshold ? 1 : 0;
  }

  const components = [];
  const queue = [];
  for (let index = 0; index < width * height; index += 1) {
    if (!mask[index] || visited[index]) continue;
    queue.length = 0;
    queue.push(index);
    visited[index] = 1;
    const component = {
      pixels: [],
      count: 0,
      minX: width,
      minY: height,
      maxX: 0,
      maxY: 0,
      sum: [0, 0, 0],
    };

    while (queue.length > 0) {
      const current = queue.pop();
      const x = current % width;
      const y = Math.floor(current / width);
      const offset = current * 4;
      component.pixels.push(current);
      component.count += 1;
      component.minX = Math.min(component.minX, x);
      component.minY = Math.min(component.minY, y);
      component.maxX = Math.max(component.maxX, x);
      component.maxY = Math.max(component.maxY, y);
      component.sum[0] += raw[offset];
      component.sum[1] += raw[offset + 1];
      component.sum[2] += raw[offset + 2];

      for (const next of [current - 1, current + 1, current - width, current + width]) {
        if (next < 0 || next >= width * height || visited[next] || !mask[next]) continue;
        const nx = next % width;
        const ny = Math.floor(next / width);
        if (Math.abs(nx - x) + Math.abs(ny - y) !== 1) continue;
        visited[next] = 1;
        queue.push(next);
      }
    }

    if (component.count >= minArea) {
      components.push({ ...component, ...componentStats(raw, width, component) });
    }
  }
  return components.sort((a, b) => b.count - a.count);
}

function boxToSlide(component, width, height, pad = 0) {
  const x1 = Math.max(0, component.minX - pad);
  const y1 = Math.max(0, component.minY - pad);
  const x2 = Math.min(width - 1, component.maxX + pad);
  const y2 = Math.min(height - 1, component.maxY + pad);
  return {
    x: (x1 / width) * slideSize.w,
    y: (y1 / height) * slideSize.h,
    w: ((x2 - x1 + 1) / width) * slideSize.w,
    h: ((y2 - y1 + 1) / height) * slideSize.h,
  };
}

function boxToSourcePixels(component, sourceWidth, sourceHeight, analysisWidth, analysisHeight, pad = 6) {
  const scaleX = sourceWidth / analysisWidth;
  const scaleY = sourceHeight / analysisHeight;
  const left = Math.max(0, Math.floor(component.minX * scaleX) - pad);
  const top = Math.max(0, Math.floor(component.minY * scaleY) - pad);
  const right = Math.min(sourceWidth, Math.ceil((component.maxX + 1) * scaleX) + pad);
  const bottom = Math.min(sourceHeight, Math.ceil((component.maxY + 1) * scaleY) + pad);
  return {
    left,
    top,
    width: Math.max(1, right - left),
    height: Math.max(1, bottom - top),
  };
}

function sourcePixelBbox(box) {
  return [box.left, box.top, box.width, box.height];
}

function isLikelyFlatShape(component) {
  return component.fillRatio > 0.72 && component.variance < 38 && component.widthPx > 8 && component.heightPx > 8;
}

function isLikelyComplexVisual(component, analysisWidth, analysisHeight) {
  const areaRatio = component.count / (analysisWidth * analysisHeight);
  return areaRatio > 0.025 && component.widthPx > 24 && component.heightPx > 24;
}

async function analyzePngRebuildSlide(slide, slideIndex, spec, outputDir) {
  const sourcePath = resolveInputFile(slide.sourcePng, spec.inputDir);
  if (!sourcePath) {
    throw new Error(`png-rebuild slide ${slideIndex + 1} is missing sourcePng`);
  }
  const meta = await sharp(sourcePath).metadata();
  const sourceWidth = meta.width;
  const sourceHeight = meta.height;
  if (!sourceWidth || !sourceHeight) {
    throw new Error(`Cannot read image dimensions: ${sourcePath}`);
  }

  const analysisWidth = Math.min(260, sourceWidth);
  const analysisHeight = Math.max(1, Math.round((sourceHeight / sourceWidth) * analysisWidth));
  const raw = await sharp(sourcePath)
    .resize(analysisWidth, analysisHeight, { fit: "fill" })
    .ensureAlpha()
    .raw()
    .toBuffer();
  const background = estimateBorderColor(raw, analysisWidth, analysisHeight);
  const components = findComponents(raw, analysisWidth, analysisHeight, background, slide.reconstruction || {});
  const autoElements = [];
  const assets = [];
  const sourceStem = slugify(path.basename(sourcePath, path.extname(sourcePath)));
  const reconstructionDirRel = `assets/png-rebuild-s${slideIndex + 1}-${sourceStem}`;
  const cropDirRel = `${reconstructionDirRel}/crops`;
  await ensureDir(assetPath(outputDir, cropDirRel));
  let visualIndex = 1;

  for (const component of components.slice(0, 20)) {
    const pos = boxToSlide(component, analysisWidth, analysisHeight, 1);
    if (pos.w < 0.12 || pos.h < 0.08) continue;
    if (isLikelyFlatShape(component)) {
      const sourceBox = boxToSourcePixels(component, sourceWidth, sourceHeight, analysisWidth, analysisHeight, 0);
      autoElements.push({
        id: `png-auto-shape-${slideIndex + 1}-${autoElements.length + 1}`,
        type: "shape",
        role: "structure-shape",
        shape: component.fillRatio > 0.86 ? "rect" : "roundRect",
        ...pos,
        zIndex: 12 + autoElements.length,
        sourceBboxPx: sourcePixelBbox(sourceBox),
        style: {
          fill: rgbToHex(component.avg),
          line: rgbToHex(component.avg),
          transparency: 0,
        },
        source: "auto-detected-flat-region",
      });
    } else if (isLikelyComplexVisual(component, analysisWidth, analysisHeight)) {
      const crop = boxToSourcePixels(component, sourceWidth, sourceHeight, analysisWidth, analysisHeight);
      const rel = `${cropDirRel}/visual-${visualIndex}.png`;
      await sharp(sourcePath).extract(crop).png().toFile(assetPath(outputDir, rel));
      const asset = {
        id: `png-rebuild-s${slideIndex + 1}-visual-${visualIndex}`,
        type: "png",
        role: "cropped complex visual from source PNG",
        file: rel,
        sourceBboxPx: sourcePixelBbox(crop),
        width: crop.width,
        height: crop.height,
        prompt: "Source PNG crop; retained as independent image object because it is not reliably reconstructable as native shapes.",
        generator: "local-png-crop",
      };
      assets.push(asset);
      autoElements.push({
        id: `png-auto-image-${slideIndex + 1}-${visualIndex}`,
        type: "image",
        role: "visual-asset",
        assetId: asset.id,
        path: rel,
        ...pos,
        zIndex: 28 + visualIndex,
        sourceBboxPx: sourcePixelBbox(crop),
        source: "auto-cropped-complex-region",
      });
      visualIndex += 1;
    }
  }

  if (slide.reconstruction?.keepSourceImage) {
    const rel = `${reconstructionDirRel}/source.png`;
    await sharp(sourcePath).png().toFile(assetPath(outputDir, rel));
    assets.push({
      id: `png-rebuild-s${slideIndex + 1}-source`,
      type: "png",
      role: "full source PNG reference image",
      file: rel,
      width: sourceWidth,
      height: sourceHeight,
      prompt: "Full source PNG kept as reference image; not editable.",
      generator: "local-copy",
    });
    autoElements.push({
      id: `png-source-reference-${slideIndex + 1}`,
      type: "image",
      role: "reference-image",
      assetId: `png-rebuild-s${slideIndex + 1}-source`,
      path: rel,
      x: 0,
      y: 0,
      w: slideSize.w,
      h: slideSize.h,
      zIndex: 4,
      sourceBboxPx: [0, 0, sourceWidth, sourceHeight],
      source: "full-source-reference",
    });
  }

  return {
    sourcePath,
    sourceWidth,
    sourceHeight,
    analysisWidth,
    analysisHeight,
    reconstructionDirRel,
    cropDirRel,
    backgroundColor: rgbToHex(background),
    componentCount: components.length,
    autoElementCount: autoElements.length,
    components: components.slice(0, 12).map((component) => ({
      bbox: {
        x: component.minX,
        y: component.minY,
        w: component.widthPx,
        h: component.heightPx,
      },
      fillRatio: Number(component.fillRatio.toFixed(3)),
      avgColor: rgbToHex(component.avg),
      variance: Number(component.variance.toFixed(1)),
    })),
    assets,
    autoElements,
  };
}

async function createPngRebuildAssets(spec, outputDir, assets) {
  for (let index = 0; index < spec.slides.length; index += 1) {
    const slide = spec.slides[index];
    if (slide.kind !== "png-rebuild") continue;
    const analysis = await analyzePngRebuildSlide(slide, index, spec, outputDir);
    slide._pngRebuild = analysis;
    assets.push(...analysis.assets);
  }
}

function buildLayouts(spec, assets) {
  const slides = spec.slides.map((slide, index) => {
    if (slide.kind === "cover") return buildCoverSlide(spec, slide, index, assets);
    if (slide.kind === "custom") return buildCustomSlide(spec, slide, index);
    if (slide.kind === "png-rebuild") return buildPngRebuildSlide(spec, slide, index);
    if (slide.kind === "workflow") return buildWorkflowSlide(spec, slide, index, assets);
    return buildPrincipleSlide(spec, slide, index, assets);
  });
  return {
    slideSize,
    layerOrder: [
      "background",
      "structure-shape",
      "visual-asset",
      "data-object",
      "editable-text",
    ],
    slides,
  };
}

function normalizePosition(source, imageMeta) {
  const unit = source.unit || source.position?.unit || "in";
  const raw = source.position || source;
  const bbox = Array.isArray(raw.bbox)
    ? { x: raw.bbox[0], y: raw.bbox[1], w: raw.bbox[2], h: raw.bbox[3] }
    : Array.isArray(raw.bbox_xyxy)
      ? {
          x: raw.bbox_xyxy[0],
          y: raw.bbox_xyxy[1],
          w: raw.bbox_xyxy[2] - raw.bbox_xyxy[0],
          h: raw.bbox_xyxy[3] - raw.bbox_xyxy[1],
        }
      : null;
  const defaultW = unit === "px" ? 160 : unit === "in" ? 1 : 10;
  const defaultH = unit === "px" ? 90 : unit === "in" ? 1 : 10;
  const x = bbox?.x ?? raw.x ?? raw.xPct ?? 0;
  const y = bbox?.y ?? raw.y ?? raw.yPct ?? 0;
  const w = bbox?.w ?? raw.w ?? raw.wPct ?? defaultW;
  const h = bbox?.h ?? raw.h ?? raw.hPct ?? defaultH;
  if (unit === "percent") {
    return {
      x: (x / 100) * slideSize.w,
      y: (y / 100) * slideSize.h,
      w: (w / 100) * slideSize.w,
      h: (h / 100) * slideSize.h,
    };
  }
  if (unit === "px") {
    const sourceWidth = imageMeta?.sourceWidth || 1600;
    const sourceHeight = imageMeta?.sourceHeight || 900;
    return {
      x: (x / sourceWidth) * slideSize.w,
      y: (y / sourceHeight) * slideSize.h,
      w: (w / sourceWidth) * slideSize.w,
      h: (h / sourceHeight) * slideSize.h,
    };
  }
  return {
    x,
    y,
    w,
    h,
  };
}

function normalizeElement(spec, object, index, imageMeta) {
  const type = object.type || "text";
  const colors = spec.theme.colors;
  const zIndexDefaults = {
    shape: 22,
    image: 32,
    chart: 36,
    table: 36,
    text: 62,
  };
  const normalized = {
    ...object,
    id: object.id || `custom-object-${index + 1}`,
    role: object.role || (type === "text" ? "editable-text" : type === "shape" ? "structure-shape" : "visual-asset"),
    type,
    ...normalizePosition(object, imageMeta),
    zIndex: object.zIndex ?? zIndexDefaults[type] ?? 50,
  };
  if (type === "shape") {
    normalized.shape = object.shape || "rect";
    normalized.style = {
      fill: object.style?.fill || object.fill || colors.surface,
      line: object.style?.line || object.line || object.style?.fill || object.fill || colors.line,
      transparency: object.style?.transparency || object.transparency || 0,
      ...object.style,
    };
  } else if (type === "text") {
    normalized.content = object.content || object.text || "";
    normalized.style = {
      fontFace: object.style?.fontFace || spec.theme.fonts.body,
      fontSize: object.style?.fontSize || object.fontSize || 14,
      color: object.style?.color || object.color || colors.ink,
      bold: Boolean(object.style?.bold ?? object.bold),
      fit: object.style?.fit || "shrink",
      valign: object.style?.valign || "mid",
      ...object.style,
    };
  } else {
    normalized.style = object.style || {};
  }
  return normalized;
}

function buildCustomSlide(spec, slide, index) {
  const elements = (slide.elements || []).map((element, elementIndex) =>
    normalizeElement(spec, element, elementIndex),
  );
  if (!elements.some((element) => element.role === "background")) {
    elements.unshift(baseBg(spec, index));
  }
  return {
    id: slide.id || `slide-${String(index + 1).padStart(2, "0")}-custom`,
    kind: "custom",
    title: slide.title || spec.title,
    notes: slide.notes || "自定义对象页：按输入 spec 写入 PPT 原生对象。",
    minObjects: slide.minObjects || 5,
    elements,
  };
}

function buildPngRebuildSlide(spec, slide, index) {
  const analysis = slide._pngRebuild;
  const colors = spec.theme.colors;
  const manualObjects = slide.reconstruction?.objects || slide.objects || [];
  const backgroundColor = slide.reconstruction?.backgroundColor || analysis?.backgroundColor || colors.background;
  const elements = [
    {
      ...baseBg(spec, index),
      id: `png-rebuild-background-${index + 1}`,
      style: { fill: backgroundColor, line: backgroundColor },
    },
    ...(analysis?.autoElements || []),
    ...manualObjects.map((object, objectIndex) =>
      normalizeElement(spec, object, objectIndex, analysis),
    ),
  ].sort((a, b) => a.zIndex - b.zIndex);

  return {
    id: slide.id || `slide-${String(index + 1).padStart(2, "0")}-png-rebuild`,
    kind: "png-rebuild",
    title: slide.title || spec.title,
    notes:
      slide.notes ||
      "PNG 重建页：背景和可识别色块尽量转为 shape；文本由 skill 写成原生文本框；复杂视觉保留为独立图片对象。",
    minObjects: slide.minObjects || 5,
    sourcePng: slide.sourcePng,
    rebuildAnalysis: analysis
      ? {
          sourcePath: analysis.sourcePath,
          sourceWidth: analysis.sourceWidth,
          sourceHeight: analysis.sourceHeight,
          reconstructionDirRel: analysis.reconstructionDirRel,
          cropDirRel: analysis.cropDirRel,
          backgroundColor: analysis.backgroundColor,
          componentCount: analysis.componentCount,
          autoElementCount: analysis.autoElementCount,
          components: analysis.components,
        }
      : null,
    elements,
  };
}

function baseBg(spec, index) {
  return {
    id: `s${index + 1}-background`,
    type: "shape",
    role: "background",
    shape: "rect",
    x: 0,
    y: 0,
    w: slideSize.w,
    h: slideSize.h,
    zIndex: 0,
    style: { fill: spec.theme.colors.background, line: spec.theme.colors.background },
  };
}

function buildCoverSlide(spec, slide, index, assets) {
  const c = spec.theme.colors;
  const cover = assets.find((asset) => asset.id === "cover-visual");
  const elements = [
    baseBg(spec, index),
    {
      id: "cover-soft-field",
      type: "shape",
      role: "structure-shape",
      shape: "rect",
      x: 0,
      y: 0,
      w: slideSize.w,
      h: slideSize.h,
      zIndex: 5,
      style: { fill: c.soft, transparency: 42, line: c.soft },
    },
    {
      id: "cover-accent-rule",
      type: "shape",
      role: "structure-shape",
      shape: "rect",
      x: 0.56,
      y: 0.53,
      w: 1.28,
      h: 0.08,
      zIndex: 10,
      style: { fill: c.accent, line: c.accent },
    },
    {
      id: "cover-primary-plane",
      type: "shape",
      role: "structure-shape",
      shape: "parallelogram",
      x: 7.1,
      y: 0.72,
      w: 5.16,
      h: 5.92,
      zIndex: 18,
      style: { fill: c.primary, transparency: 86, line: c.primary },
    },
    {
      id: "cover-main-visual",
      type: "image",
      role: "visual-asset",
      assetId: cover.id,
      path: cover.file,
      x: 6.78,
      y: 0.48,
      w: 5.85,
      h: 6.34,
      zIndex: 30,
    },
    {
      id: "cover-kicker",
      type: "text",
      role: "editable-text",
      content: "EDITABLE PPTX WORKFLOW",
      x: 0.72,
      y: 0.76,
      w: 4.8,
      h: 0.28,
      zIndex: 60,
      style: { fontSize: 9.5, bold: true, color: c.primary, fontFace: spec.theme.fonts.body, charSpace: 1.3 },
    },
    {
      id: "cover-title",
      type: "text",
      role: "editable-text",
      content: slide.title || spec.title,
      x: 0.68,
      y: 1.26,
      w: 5.8,
      h: 1.22,
      zIndex: 62,
      style: { fontSize: 36, bold: true, color: c.ink, fontFace: spec.theme.fonts.heading, fit: "shrink" },
    },
    {
      id: "cover-subtitle",
      type: "text",
      role: "editable-text",
      content: slide.subtitle || spec.subtitle,
      x: 0.72,
      y: 2.72,
      w: 5.3,
      h: 0.72,
      zIndex: 62,
      style: { fontSize: 17, color: c.muted, fontFace: spec.theme.fonts.body, breakLine: false },
    },
    {
      id: "cover-principle",
      type: "text",
      role: "editable-text",
      content: "PPTX 管结构、排版和图层；AI 只生成复杂素材。",
      x: 0.72,
      y: 4.76,
      w: 5.6,
      h: 0.4,
      zIndex: 62,
      style: { fontSize: 14, bold: true, color: c.ink, fontFace: spec.theme.fonts.body },
    },
    {
      id: "cover-footnote",
      type: "text",
      role: "editable-text",
      content: "deck.pptx + assets/ + manifest.json",
      x: 0.72,
      y: 6.62,
      w: 5.8,
      h: 0.32,
      zIndex: 62,
      style: { fontSize: 10.5, color: c.muted, fontFace: spec.theme.fonts.mono },
    },
  ];
  return {
    id: "slide-01-cover",
    kind: "cover",
    title: slide.title || spec.title,
    notes: "封面使用独立主视觉图片，但标题、副标题、说明文字和装饰形状均为 PPT 原生对象。",
    minObjects: 5,
    elements,
  };
}

function buildPrincipleSlide(spec, slide, index, assets) {
  const c = spec.theme.colors;
  const icons = ["native-layer", "asset-layer", "manifest-layer"];
  const items = slide.items || [];
  const elements = [
    baseBg(spec, index),
    {
      id: "principle-title",
      type: "text",
      role: "editable-text",
      content: slide.title || "三层分工",
      x: 0.62,
      y: 0.54,
      w: 7.2,
      h: 0.58,
      zIndex: 40,
      style: { fontSize: 25, bold: true, color: c.ink, fontFace: spec.theme.fonts.heading },
    },
    {
      id: "principle-claim",
      type: "text",
      role: "editable-text",
      content: slide.claim || "",
      x: 0.64,
      y: 1.23,
      w: 8.7,
      h: 0.42,
      zIndex: 40,
      style: { fontSize: 13.8, color: c.muted, fontFace: spec.theme.fonts.body },
    },
    {
      id: "principle-accent",
      type: "image",
      role: "visual-asset",
      assetId: "transparent-accent",
      path: "assets/transparent-accent.png",
      x: 10.25,
      y: 0.04,
      w: 2.68,
      h: 2.68,
      zIndex: 20,
    },
  ];

  items.slice(0, 3).forEach((item, i) => {
    const x = 0.72 + i * 4.05;
    const icon = assets.find((asset) => asset.id === icons[i]);
    elements.push(
      {
        id: `principle-card-${i + 1}`,
        type: "shape",
        role: "structure-shape",
        shape: "roundRect",
        x,
        y: 2.08,
        w: 3.45,
        h: 3.58,
        zIndex: 18,
        style: { fill: c.surface, line: c.line, radius: 0.12 },
      },
      {
        id: `principle-icon-${i + 1}`,
        type: "image",
        role: "visual-asset",
        assetId: icon.id,
        path: icon.file,
        x: x + 0.26,
        y: 2.38,
        w: 0.42,
        h: 0.42,
        zIndex: 35,
      },
      {
        id: `principle-label-${i + 1}`,
        type: "text",
        role: "editable-text",
        content: item.label,
        x: x + 0.28,
        y: 3.02,
        w: 2.78,
        h: 0.36,
        zIndex: 40,
        style: { fontSize: 16, bold: true, color: c.ink, fontFace: spec.theme.fonts.heading },
      },
      {
        id: `principle-body-${i + 1}`,
        type: "text",
        role: "editable-text",
        content: item.body,
        x: x + 0.28,
        y: 3.68,
        w: 2.78,
        h: 1.05,
        zIndex: 40,
        style: { fontSize: 12.5, color: c.muted, fontFace: spec.theme.fonts.body, valign: "top", breakLine: false },
      },
    );
  });

  elements.push(
    {
      id: "principle-footer-rule",
      type: "shape",
      role: "structure-shape",
      shape: "rect",
      x: 0.72,
      y: 6.46,
      w: 11.85,
      h: 0.02,
      zIndex: 24,
      style: { fill: c.line, line: c.line },
    },
    {
      id: "principle-footer",
      type: "text",
      role: "editable-text",
      content: "检查点：删除任意图片后，标题、正文和形状仍然可编辑。",
      x: 0.72,
      y: 6.62,
      w: 9.6,
      h: 0.32,
      zIndex: 40,
      style: { fontSize: 10.5, color: c.muted, fontFace: spec.theme.fonts.body },
    },
  );

  return {
    id: `slide-${String(index + 1).padStart(2, "0")}-principle`,
    kind: "principle",
    title: slide.title || "三层分工",
    notes: "本页使用 PPT 原生文本框、圆角矩形和独立 SVG 图标，说明对象层级可编辑。",
    minObjects: 8,
    elements,
  };
}

function buildWorkflowSlide(spec, slide, index, assets) {
  const c = spec.theme.colors;
  const chart = slide.chart || {
    labels: ["整页图片", "半分层", "原生对象分层"],
    values: [12, 66, 94],
  };
  const steps = slide.steps || [];
  const elements = [
    baseBg(spec, index),
    {
      id: "workflow-title",
      type: "text",
      role: "editable-text",
      content: slide.title || "从需求到可编辑 deck",
      x: 0.62,
      y: 0.54,
      w: 7.4,
      h: 0.58,
      zIndex: 40,
      style: { fontSize: 25, bold: true, color: c.ink, fontFace: spec.theme.fonts.heading },
    },
    {
      id: "workflow-claim",
      type: "text",
      role: "editable-text",
      content: slide.claim || "",
      x: 0.64,
      y: 1.22,
      w: 8.7,
      h: 0.42,
      zIndex: 40,
      style: { fontSize: 13.8, color: c.muted, fontFace: spec.theme.fonts.body },
    },
    {
      id: "workflow-chart",
      type: "chart",
      role: "data-object",
      chartType: "bar",
      x: 7.38,
      y: 2.06,
      w: 5.18,
      h: 3.04,
      zIndex: 28,
      data: {
        labels: chart.labels,
        values: chart.values,
        seriesName: "可编辑性指数",
      },
      style: {
        color: c.primary,
        axis: c.muted,
        grid: c.line,
        fontFace: spec.theme.fonts.body,
      },
    },
    {
      id: "workflow-table",
      type: "table",
      role: "data-object",
      x: 7.52,
      y: 5.55,
      w: 4.9,
      h: 0.88,
      zIndex: 28,
      rows: [
        ["产物", "可编辑性"],
        ["整页图", "低"],
        ["原生对象", "高"],
      ],
      style: {
        border: c.line,
        headerFill: c.primary,
        headerColor: "#FFFFFF",
        fill: c.surface,
        color: c.ink,
        fontFace: spec.theme.fonts.body,
      },
    },
  ];

  steps.slice(0, 5).forEach((step, i) => {
    const y = 2.05 + i * 0.79;
    elements.push(
      {
        id: `workflow-dot-${i + 1}`,
        type: "shape",
        role: "structure-shape",
        shape: "ellipse",
        x: 0.82,
        y: y + 0.03,
        w: 0.34,
        h: 0.34,
        zIndex: 20,
        style: { fill: i === steps.length - 1 ? c.accent : c.primary, line: i === steps.length - 1 ? c.accent : c.primary },
      },
      {
        id: `workflow-line-${i + 1}`,
        type: "shape",
        role: "structure-shape",
        shape: "rect",
        x: 0.975,
        y: y + 0.36,
        w: 0.03,
        h: i === 4 ? 0 : 0.42,
        zIndex: 16,
        style: { fill: c.line, line: c.line },
      },
      {
        id: `workflow-step-${i + 1}`,
        type: "text",
        role: "editable-text",
        content: `${i + 1}. ${step}`,
        x: 1.42,
        y: y - 0.01,
        w: 4.8,
        h: 0.34,
        zIndex: 40,
        style: { fontSize: 14, bold: i === 0, color: c.ink, fontFace: spec.theme.fonts.body },
      },
    );
  });

  elements.push({
    id: "workflow-note",
    type: "text",
    role: "editable-text",
    content: "右侧为 PPT 原生图表和表格，不是截图。",
    x: 7.52,
    y: 6.58,
    w: 4.9,
    h: 0.28,
    zIndex: 40,
    style: { fontSize: 10.5, color: c.muted, fontFace: spec.theme.fonts.body },
  });

  return {
    id: `slide-${String(index + 1).padStart(2, "0")}-workflow`,
    kind: "workflow",
    title: slide.title || "从需求到可编辑 deck",
    notes: "本页使用 PPT 原生 chart 和 table 表达数据关系，流程节点由 shape 和 text 组成。",
    minObjects: 8,
    elements,
  };
}

function shapeType(pptx, name) {
  const map = {
    rect: pptx.ShapeType.rect,
    roundRect: pptx.ShapeType.roundRect,
    parallelogram: pptx.ShapeType.parallelogram,
    ellipse: pptx.ShapeType.ellipse,
    triangle: pptx.ShapeType.triangle,
    line: pptx.ShapeType.line,
  };
  return map[name] || pptx.ShapeType.rect;
}

function lineAsOfficeSafeRect(element) {
  const strokeWidthPt = Number(element.style?.strokeWidth || 0.75);
  const thickness = Math.max(0.012, strokeWidthPt / 72);
  const x1 = Number(element.x || 0);
  const y1 = Number(element.y || 0);
  const x2 = x1 + Number(element.w || 0);
  const y2 = y1 + Number(element.h || 0);
  const dx = x2 - x1;
  const dy = y2 - y1;
  const isVertical = Math.abs(dy) > Math.abs(dx);

  if (isVertical) {
    return {
      x: Math.min(x1, x2) - thickness / 2,
      y: Math.min(y1, y2),
      w: thickness,
      h: Math.max(thickness, Math.abs(dy)),
    };
  }

  return {
    x: Math.min(x1, x2),
    y: Math.min(y1, y2) - thickness / 2,
    w: Math.max(thickness, Math.abs(dx)),
    h: thickness,
  };
}

function renderElement(pptx, slide, element, outputDir) {
  const base = {
    x: element.x,
    y: element.y,
    w: element.w,
    h: element.h,
  };
  if (element.type === "shape") {
    if (element.shape === "line") {
      const color = stripHash(element.style?.line || element.style?.fill || "8A8A8A");
      slide.addShape(pptx.ShapeType.rect, {
        ...lineAsOfficeSafeRect(element),
        fill: { color, transparency: element.style?.lineTransparency || 0 },
        line: { color, transparency: 100, width: 0 },
      });
      return;
    }
    const fillColor = stripHash(element.style?.fill);
    slide.addShape(shapeType(pptx, element.shape), {
      ...base,
      fill: { color: fillColor, transparency: element.style?.transparency || 0 },
      line: { color: stripHash(element.style?.line || element.style?.fill || "FFFFFF"), transparency: element.style?.lineTransparency || 0, width: element.style?.strokeWidth || 0.75 },
      radius: element.style?.radius,
    });
  } else if (element.type === "text") {
    slide.addText(element.content || "", {
      ...base,
      fontFace: element.style?.fontFace,
      fontSize: element.style?.fontSize || 12,
      bold: Boolean(element.style?.bold),
      italic: Boolean(element.style?.italic),
      color: stripHash(element.style?.color || "17211B"),
      align: element.style?.align,
      breakLine: Boolean(element.style?.breakLine),
      fit: element.style?.fit || "resize",
      valign: element.style?.valign || "mid",
      margin: 0,
      charSpace: element.style?.charSpace,
    });
  } else if (element.type === "image") {
    slide.addImage({
      ...base,
      path: path.join(outputDir, element.path),
    });
  } else if (element.type === "chart") {
    const values = element.data?.values || [];
    const computedMax = Math.max(...values, 1);
    const valAxisMaxVal =
      element.style?.valAxisMaxVal ??
      Math.ceil((computedMax * 1.12) / 10) * 10;
    slide.addChart(
      pptx.ChartType[element.chartType || "bar"],
      [
        {
          name: element.data.seriesName || "Series",
          labels: element.data.labels,
          values: element.data.values,
        },
      ],
      {
        ...base,
        showLegend: false,
        showTitle: false,
        showValue: true,
        valAxisMinVal: 0,
        valAxisMaxVal,
        catAxisLabelFontFace: element.style?.fontFace,
        valAxisLabelFontFace: element.style?.fontFace,
        valGridLine: { color: stripHash(element.style?.grid || "C8D3CC"), transparency: 35 },
        catAxisLabelColor: stripHash(element.style?.axis || "5F6B63"),
        valAxisLabelColor: stripHash(element.style?.axis || "5F6B63"),
        chartColors: [stripHash(element.style?.color || "0F6B57")],
        showCatName: false,
      },
    );
  } else if (element.type === "table") {
    slide.addTable(
      element.rows.map((row, rowIndex) =>
        row.map((cell) => ({
          text: String(cell),
          options: {
            bold: rowIndex === 0,
            color: rowIndex === 0 ? stripHash(element.style.headerColor) : stripHash(element.style.color),
            fill: { color: stripHash(rowIndex === 0 ? element.style.headerFill : element.style.fill) },
            margin: 0.06,
          },
        })),
      ),
      {
        ...base,
        fontFace: element.style?.fontFace,
        fontSize: element.style?.fontSize || 8.8,
        color: stripHash(element.style?.color || "17211B"),
        border: { type: "solid", color: stripHash(element.style?.border || "C8D3CC"), pt: 0.75 },
        valign: "mid",
        fit: "shrink",
      },
    );
  }
}

async function renderPptx(spec, layout, outputDir) {
  const pptx = new PptxGenJS();
  pptx.defineLayout({ name: "CUSTOM_LAYOUT", width: layout.slideSize.w, height: layout.slideSize.h });
  pptx.layout = "CUSTOM_LAYOUT";
  pptx.author = "Codex";
  pptx.company = "Local";
  pptx.subject = "Editable layered PPTX generated from native objects";
  pptx.title = spec.title;
  pptx.lang = "zh-CN";
  pptx.theme = {
    headFontFace: spec.theme.fonts.heading,
    bodyFontFace: spec.theme.fonts.body,
    lang: "zh-CN",
  };

  for (const page of layout.slides) {
    const slide = pptx.addSlide();
    slide.background = { color: stripHash(spec.theme.colors.background) };
    for (const element of [...page.elements].sort((a, b) => a.zIndex - b.zIndex)) {
      renderElement(pptx, slide, element, outputDir);
    }
    slide.addNotes(page.notes);
  }

  const pptxPath = path.join(outputDir, "deck.pptx");
  await pptx.writeFile({ fileName: pptxPath });
  return pptxPath;
}

function summarizeElement(element) {
  const summary = {
    id: element.id,
    type: element.type,
    role: element.role,
    x: element.x,
    y: element.y,
    w: element.w,
    h: element.h,
    zIndex: element.zIndex,
  };
  if (element.content) summary.content = element.content;
  if (element.assetId) summary.assetId = element.assetId;
  if (element.path) summary.path = element.path;
  if (element.chartType) summary.chartType = element.chartType;
  if (element.source) summary.source = element.source;
  if (element.sourceBboxPx) summary.sourceBboxPx = element.sourceBboxPx;
  return summary;
}

function slideBoxToSourceBbox(element, sourceWidth, sourceHeight) {
  const left = Math.max(0, Math.round((element.x / slideSize.w) * sourceWidth));
  const top = Math.max(0, Math.round((element.y / slideSize.h) * sourceHeight));
  const right = Math.min(sourceWidth, Math.round(((element.x + element.w) / slideSize.w) * sourceWidth));
  const bottom = Math.min(sourceHeight, Math.round(((element.y + element.h) / slideSize.h) * sourceHeight));
  return [left, top, Math.max(1, right - left), Math.max(1, bottom - top)];
}

function elementToReconstructionEntry(element, sourceWidth, sourceHeight) {
  const bbox = element.sourceBboxPx || slideBoxToSourceBbox(element, sourceWidth, sourceHeight);
  const base = {
    id: element.id,
    type: element.type,
    role: element.role,
    bbox,
    zIndex: element.zIndex,
  };

  if (element.type === "text") {
    return {
      ...base,
      text: element.content || "",
      font: element.style?.fontFace,
      font_size: element.style?.fontSize,
      bold: Boolean(element.style?.bold),
      italic: Boolean(element.style?.italic),
      color: element.style?.color,
      align: element.style?.align || "left",
      valign: element.style?.valign || "mid",
    };
  }

  if (element.type === "shape") {
    return {
      ...base,
      shape: element.shape,
      fill: element.style?.fill,
      stroke: element.style?.line,
      opacity: element.style?.transparency != null ? 1 - element.style.transparency / 100 : 1,
      source: element.source,
    };
  }

  if (element.type === "image") {
    return {
      ...base,
      crop: element.source !== "full-source-reference",
      crop_name: element.path ? path.basename(element.path) : undefined,
      path: element.path,
      source: element.source,
    };
  }

  return base;
}

async function writePngRebuildSourceManifests(layout, outputDir) {
  for (const slide of layout.slides) {
    if (slide.kind !== "png-rebuild" || !slide.rebuildAnalysis?.reconstructionDirRel) continue;

    const analysis = slide.rebuildAnalysis;
    const manifestRel = `${analysis.reconstructionDirRel}/reconstruction-manifest.json`;
    const manifest = {
      source_image: analysis.sourcePath,
      output_pptx: path.posix.relative(analysis.reconstructionDirRel, "deck.pptx"),
      slide_size_px: [analysis.sourceWidth, analysis.sourceHeight],
      slide_size_in: [slideSize.w, slideSize.h],
      crop_dir: path.posix.relative(analysis.reconstructionDirRel, analysis.cropDirRel),
      background: analysis.backgroundColor,
      elements: slide.elements.map((element) =>
        elementToReconstructionEntry(element, analysis.sourceWidth, analysis.sourceHeight),
      ),
    };

    await writeTextFile(assetPath(outputDir, manifestRel), `${JSON.stringify(manifest, null, 2)}\n`);
    slide.reconstructionManifest = manifestRel;
  }
}

async function writeManifest(spec, layout, assets, outputDir, pptxPath, previewFiles) {
  const manifest = {
    generatedAt: new Date().toISOString(),
    generator: "scripts/editable-pptx/generate-editable-pptx.mjs",
    output: {
      pptx: path.relative(outputDir, pptxPath),
      assetsDir: "assets",
      previews: previewFiles.map((file) => path.relative(outputDir, file)),
    },
    deck: {
      projectName: spec.projectName,
      title: spec.title,
      subtitle: spec.subtitle,
      audience: spec.audience,
      ratio: spec.ratio,
    },
    theme: spec.theme,
    assets,
    slides: layout.slides.map((slide, index) => ({
      index: index + 1,
      id: slide.id,
      kind: slide.kind,
      title: slide.title,
      notes: slide.notes,
      sourcePng: slide.sourcePng,
      reconstructionManifest: slide.reconstructionManifest,
      rebuildAnalysis: slide.rebuildAnalysis,
      minObjects: slide.minObjects,
      objectCount: slide.elements.length,
      objectCountByType: countBy(slide.elements, "type"),
      objectCountByRole: countBy(slide.elements, "role"),
      elements: slide.elements.map(summarizeElement),
    })),
    validationRules: {
      coverMinObjects: 5,
      contentSlideMinObjects: 8,
      requiredNativeText: true,
      forbidSingleRasterSlide: true,
      expectedLayerOrder: layout.layerOrder,
    },
  };
  const manifestPath = path.join(outputDir, "manifest.json");
  await fs.writeFile(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`, "utf8");
  return manifestPath;
}

function countBy(items, key) {
  return items.reduce((acc, item) => {
    const value = item[key] || "unknown";
    acc[value] = (acc[value] || 0) + 1;
    return acc;
  }, {});
}

function escapeXml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function wrapText(text, maxChars = 16) {
  const words = String(text || "").split(/(?<=\S)/u);
  const lines = [];
  let line = "";
  for (const word of words) {
    if ((line + word).length > maxChars && line) {
      lines.push(line);
      line = word;
    } else {
      line += word;
    }
  }
  if (line) lines.push(line);
  return lines.slice(0, 4);
}

function renderPreviewSvg(slide, spec, outputDir, index) {
  const scale = 96;
  const width = Math.round(slideSize.w * scale);
  const height = Math.round(slideSize.h * scale);
  const parts = [
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${slideSize.w} ${slideSize.h}">`,
  ];
  for (const element of [...slide.elements].sort((a, b) => a.zIndex - b.zIndex)) {
    if (element.type === "shape") {
      if (element.shape === "line") {
        const strokeWidth = Math.max(0.004, (element.style?.strokeWidth || 0.75) / 72);
        parts.push(`<line x1="${element.x}" y1="${element.y}" x2="${element.x + element.w}" y2="${element.y + element.h}" stroke="${element.style.line || element.style.fill || spec.theme.colors.line}" stroke-width="${strokeWidth}"/>`);
        continue;
      }
      const rx = element.shape === "roundRect" ? 0.12 : 0;
      const fillOpacity = Math.max(0, 1 - (element.style.transparency || 0) / 100);
      const stroke = element.style.lineTransparency >= 100 ? "none" : (element.style.line || element.style.fill);
      const strokeOpacity = Math.max(0, 1 - (element.style.lineTransparency || 0) / 100);
      const strokeWidth = stroke === "none" ? 0 : Math.max(0.004, (element.style?.strokeWidth || 0.75) / 72);
      if (element.shape === "ellipse") {
        parts.push(`<ellipse cx="${element.x + element.w / 2}" cy="${element.y + element.h / 2}" rx="${element.w / 2}" ry="${element.h / 2}" fill="${element.style.fill}" fill-opacity="${fillOpacity}" stroke="${stroke}" stroke-opacity="${strokeOpacity}" stroke-width="${strokeWidth}"/>`);
      } else if (element.shape === "triangle") {
        const x1 = element.x + element.w / 2;
        const y1 = element.y;
        const x2 = element.x + element.w;
        const y2 = element.y + element.h;
        const x3 = element.x;
        const y3 = element.y + element.h;
        parts.push(`<polygon points="${x1},${y1} ${x2},${y2} ${x3},${y3}" fill="${element.style.fill}" fill-opacity="${fillOpacity}" stroke="${stroke}" stroke-opacity="${strokeOpacity}" stroke-width="${strokeWidth}"/>`);
      } else {
        parts.push(`<rect x="${element.x}" y="${element.y}" width="${element.w}" height="${element.h}" rx="${rx}" fill="${element.style.fill}" fill-opacity="${fillOpacity}" stroke="${stroke}" stroke-opacity="${strokeOpacity}" stroke-width="${strokeWidth}"/>`);
      }
    } else if (element.type === "image") {
      const imgPath = path.join(outputDir, element.path);
      if (fsSync.existsSync(imgPath)) {
        const ext = path.extname(imgPath).toLowerCase();
        const mime = ext === ".jpg" || ext === ".jpeg" ? "image/jpeg" : ext === ".webp" ? "image/webp" : ext === ".svg" ? "image/svg+xml" : "image/png";
        const data = fsSync.readFileSync(imgPath).toString("base64");
        parts.push(`<image x="${element.x}" y="${element.y}" width="${element.w}" height="${element.h}" preserveAspectRatio="xMidYMid slice" href="data:${mime};base64,${data}"/>`);
      } else {
        parts.push(`<rect x="${element.x}" y="${element.y}" width="${element.w}" height="${element.h}" fill="${spec.theme.colors.soft}" stroke="${spec.theme.colors.line}" opacity="0.72"/>`);
        parts.push(`<text x="${element.x + 0.12}" y="${element.y + 0.3}" font-size="0.13" fill="${spec.theme.colors.primary}">${escapeXml(element.assetId || "image")}</text>`);
      }
    } else if (element.type === "text") {
      const content = String(element.content || "");
      const explicitLines = content.split(/\r?\n/);
      const fitMode = element.style?.fit || "";
      const align = String(element.style?.align || "left").toLowerCase();
      const textAnchor = align === "center" ? "middle" : align === "right" ? "end" : "start";
      const xPos =
        align === "center"
          ? element.x + element.w / 2
          : align === "right"
            ? element.x + element.w
            : element.x;
      const lines =
        explicitLines.length > 1
          ? explicitLines
          : fitMode === "shrink"
            ? [content]
            : wrapText(content, Math.max(8, Math.floor(element.w * 4.4)));
      const fontSize = (element.style.fontSize || 12) / 72;
      const lineStep = element.style?.lineSpacing
        ? element.style.lineSpacing / 72
        : element.style?.lineSpacingMultiple
          ? fontSize * element.style.lineSpacingMultiple
          : fontSize;
      lines.forEach((line, lineIndex) => {
        const textLength = fitMode === "shrink" ? Math.max(0.01, element.w - 0.02) : null;
        parts.push(`<text x="${xPos}" y="${element.y + fontSize + lineStep * lineIndex}" font-size="${fontSize}" font-family="${escapeXml(element.style.fontFace || spec.theme.fonts.body)}" font-weight="${element.style.bold ? 700 : 400}" fill="${element.style.color || spec.theme.colors.ink}" text-anchor="${textAnchor}"${textLength ? ` textLength="${textLength}" lengthAdjust="spacingAndGlyphs"` : ""}>${escapeXml(line)}</text>`);
      });
    } else if (element.type === "chart") {
      parts.push(`<rect x="${element.x}" y="${element.y}" width="${element.w}" height="${element.h}" fill="${spec.theme.colors.surface}" stroke="${spec.theme.colors.line}"/>`);
      const max = Math.max(...element.data.values, 1);
      element.data.values.forEach((value, i) => {
        const barW = (element.w - 1.25) * (value / max);
        const y = element.y + 0.35 + i * 0.66;
        parts.push(`<text x="${element.x + 0.12}" y="${y + 0.18}" font-size="0.12" fill="${spec.theme.colors.muted}">${escapeXml(element.data.labels[i])}</text>`);
        parts.push(`<rect x="${element.x + 1.15}" y="${y}" width="${barW}" height="0.26" fill="${spec.theme.colors.primary}"/>`);
      });
    } else if (element.type === "table") {
      const rows = element.rows || [];
      const rowCount = Math.max(rows.length, 1);
      const colCount = Math.max(...rows.map((row) => row.length), 1);
      const rowH = element.h / rowCount;
      const colW = element.w / colCount;
      rows.forEach((row, rowIndex) => {
        row.forEach((cell, colIndex) => {
          const x = element.x + colIndex * colW;
          const y = element.y + rowIndex * rowH;
          const fill = rowIndex === 0 ? (element.style?.headerFill || spec.theme.colors.primary) : (element.style?.fill || spec.theme.colors.surface);
          const color = rowIndex === 0 ? (element.style?.headerColor || "#FFFFFF") : (element.style?.color || spec.theme.colors.ink);
          parts.push(`<rect x="${x}" y="${y}" width="${colW}" height="${rowH}" fill="${fill}" stroke="${element.style?.border || spec.theme.colors.line}" stroke-width="0.005"/>`);
          const fontSize = Math.max(0.07, Math.min(0.115, (element.style?.fontSize || 8.8) / 88));
          const lines = wrapText(String(cell), Math.max(5, Math.floor(colW * 4.2))).slice(0, 2);
          lines.forEach((line, lineIndex) => {
            parts.push(`<text x="${x + 0.06}" y="${y + 0.16 + lineIndex * (fontSize + 0.045)}" font-size="${fontSize}" font-family="${escapeXml(element.style?.fontFace || spec.theme.fonts.body)}" font-weight="${rowIndex === 0 ? 700 : 400}" fill="${color}">${escapeXml(line)}</text>`);
          });
        });
      });
    }
  }
  parts.push("</svg>");
  const svg = parts.join("\n");
  const svgPath = path.join(outputDir, `preview-slide-${String(index + 1).padStart(2, "0")}.svg`);
  return { svg, svgPath };
}

async function writePreviews(layout, spec, outputDir, noPreview) {
  if (noPreview) return [];
  const files = [];
  for (let i = 0; i < layout.slides.length; i += 1) {
    const { svg, svgPath } = renderPreviewSvg(layout.slides[i], spec, outputDir, i);
    await fs.writeFile(svgPath, svg, "utf8");
    files.push(svgPath);
    const pngPath = svgPath.replace(/\.svg$/, ".png");
    await sharp(Buffer.from(svg)).png().toFile(pngPath);
    files.push(pngPath);
  }
  return files;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const inputPath = args.input
    ? path.resolve(workRoot, args.input)
    : path.join(__dirname, "examples", "editable-demo.json");
  const raw = JSON.parse(await fs.readFile(inputPath, "utf8"));
  const spec = withDefaults(raw);
  spec.inputDir = path.dirname(inputPath);
  slideSize = resolveSlideSize(spec);
  const outputDir = path.resolve(workRoot, args.output || raw.outputDir || `outputs/pptx/${spec.projectName}`);
  await ensureDir(outputDir);

  const assets = await createAssets(spec, outputDir);
  const layout = buildLayouts(spec, assets);
  await writePngRebuildSourceManifests(layout, outputDir);
  const previewFiles = await writePreviews(layout, spec, outputDir, args.noPreview);
  const pptxPath = await renderPptx(spec, layout, outputDir);
  const manifestPath = await writeManifest(spec, layout, assets, outputDir, pptxPath, previewFiles);

  console.log(JSON.stringify({
    outputDir,
    pptxPath,
    manifestPath,
    previewFiles,
    slides: layout.slides.length,
  }, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
