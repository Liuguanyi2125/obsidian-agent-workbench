#!/usr/bin/env node

import fs from "node:fs/promises";
import path from "node:path";

function parseArgs(argv) {
  const args = {
    input: null,
    output: null,
    projectName: null,
    title: null,
    allowPlaceholders: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--output") {
      args.output = argv[++i];
    } else if (arg === "--project") {
      args.projectName = argv[++i];
    } else if (arg === "--title") {
      args.title = argv[++i];
    } else if (arg === "--allow-placeholders") {
      args.allowPlaceholders = true;
    } else if (!args.input) {
      args.input = arg;
    } else {
      fail(`Unknown argument: ${arg}`);
    }
  }
  if (!args.input) fail("Usage: contract_to_editable_pptx_input.mjs <page-design-contract.json> --output <input.json> [--project name] [--title title] [--allow-placeholders]");
  if (!args.output) fail("--output is required");
  return args;
}

function fail(message) {
  console.error(`error: ${message}`);
  process.exit(1);
}

function slugify(value) {
  return String(value || "ppt-page-contract")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "ppt-page-contract";
}

function ensureArray(value) {
  return Array.isArray(value) ? value : [];
}

function normalizeTheme(theme = {}) {
  const fontFamily = theme.fontFamily || theme.font || theme.bodyFont || "PingFang SC";
  return {
    fonts: {
      heading: theme.headingFont || fontFamily,
      body: theme.bodyFont || fontFamily,
      mono: theme.monoFont || "Menlo",
    },
    colors: {
      background: theme.background || "#F7F8FA",
      surface: theme.surface || "#FFFFFF",
      ink: theme.text || theme.ink || "#111827",
      muted: theme.mutedText || theme.muted || "#6B7280",
      primary: theme.primary || theme.accent || "#2563EB",
      accent: theme.accent2 || theme.accent || "#2563EB",
      soft: theme.soft || "#E5E7EB",
      line: theme.line || "#D1D5DB",
    },
  };
}

function resolveSlideSize(contract) {
  const canvas = contract.canvas || {};
  if (canvas.slideWidthIn && canvas.slideHeightIn) {
    return { w: Number(canvas.slideWidthIn), h: Number(canvas.slideHeightIn) };
  }
  const ratio = String(canvas.ratio || contract.ratio || "16:9");
  if (ratio === "4:3") return { w: 10, h: 7.5 };
  return { w: 13.333, h: 7.5 };
}

function getSlides(contract) {
  if (Array.isArray(contract.slides) && contract.slides.length) return contract.slides;
  if (Array.isArray(contract.pages) && contract.pages.length) return contract.pages;
  return [contract];
}

function layerZ(layer, index) {
  const base = {
    background: 0,
    ambient: 20,
    secondary: 40,
    annotation: 60,
    primary: 80,
  }[layer] ?? 50;
  return base + index;
}

function roleFor(object) {
  if (object.role) return object.role;
  if (object.type === "text") return "editable-text";
  if (object.type === "shape") return object.layer === "background" ? "background" : "structure-shape";
  if (object.type === "chart" || object.type === "table") return "data-object";
  return "visual-asset";
}

function bboxFor(object) {
  const bbox = object.bbox || object.position?.bbox;
  if (!Array.isArray(bbox) || bbox.length < 4) {
    return { x: object.x ?? 0, y: object.y ?? 0, w: object.w ?? 160, h: object.h ?? 90 };
  }
  return { bbox: [Number(bbox[0]), Number(bbox[1]), Number(bbox[2]), Number(bbox[3])] };
}

function mapStyle(object, theme) {
  const style = { ...(object.style || {}) };
  if (style.fontSizePx && !style.fontSize) style.fontSize = style.fontSizePx;
  if (style.fontFamily && !style.fontFace) style.fontFace = style.fontFamily;
  if (object.type === "text") {
    style.fontFace ||= theme.fonts.body;
    style.color ||= theme.colors.ink;
  }
  if (object.type === "shape") {
    style.fill ||= object.fill || theme.colors.surface;
    style.line ||= object.line || style.fill || theme.colors.line;
  }
  return style;
}

function unresolvedMessage(object, slideId) {
  return `${slideId}.${object.id || object.type}: ${object.type} requires a project-relative path before PPTX generation`;
}

function placeholderFor(object, index, theme, reason) {
  const pos = bboxFor(object);
  return {
    id: `${object.id || `asset-${index + 1}`}-placeholder`,
    type: "shape",
    role: "visual-asset",
    unit: "px",
    ...pos,
    shape: "rect",
    zIndex: layerZ(object.layer, index),
    style: {
      fill: theme.colors.soft,
      line: theme.colors.primary,
      transparency: 18,
      strokeWidth: 1.2,
    },
    notes: reason,
  };
}

function mapObject(object, index, slideId, theme, warnings, allowPlaceholders) {
  const type = object.type || "text";
  const downstream = object.downstream || "";
  const pos = bboxFor(object);
  const base = {
    id: object.id || `${type}-${index + 1}`,
    type,
    role: roleFor(object),
    unit: object.unit || "px",
    ...pos,
    zIndex: object.zIndex ?? layerZ(object.layer, index),
    style: mapStyle(object, theme),
  };

  if (type === "text") {
    return {
      ...base,
      content: object.content || object.text || "",
    };
  }

  if (type === "shape") {
    return {
      ...base,
      shape: object.shape || "rect",
    };
  }

  if (type === "table") {
    return {
      ...base,
      rows: ensureArray(object.rows),
    };
  }

  if (type === "chart" && (downstream === "chart-native" || object.chartToolRole === "native")) {
    return {
      ...base,
      chartType: object.chartType || "bar",
      data: object.data || { labels: [], values: [], seriesName: object.seriesName || "Series" },
    };
  }

  if (type === "image" || downstream === "imagegen-asset" || downstream === "chart-bitmap") {
    const relPath = object.path || object.file || object.assetPath;
    if (!relPath) {
      const message = unresolvedMessage(object, slideId);
      warnings.push(message);
      if (allowPlaceholders) return placeholderFor(object, index, theme, message);
      return null;
    }
    if (path.isAbsolute(relPath)) {
      warnings.push(`${slideId}.${object.id || object.type}: image path should be relative to editable-pptx outputDir; got absolute path ${relPath}`);
    }
    return {
      ...base,
      type: "image",
      path: relPath,
    };
  }

  warnings.push(`${slideId}.${object.id || object.type}: unsupported object type/downstream (${type}/${downstream}); emitted as placeholder shape`);
  return allowPlaceholders ? placeholderFor(object, index, theme, "unsupported object") : null;
}

function mapSlide(slide, index, theme, warnings, allowPlaceholders) {
  const slideId = slide.slideId || slide.id || `s${String(index + 1).padStart(2, "0")}`;
  const objects = ensureArray(slide.objects);
  const elements = objects
    .map((object, objectIndex) => mapObject(object, objectIndex, slideId, theme, warnings, allowPlaceholders))
    .filter(Boolean);
  return {
    id: slideId,
    kind: "custom",
    title: slide.threeSecondMessage || slide.title || slide.slidePurpose || slideId,
    notes: slide.slidePurpose || "",
    minObjects: Math.max(3, elements.length),
    elements,
  };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const inputPath = path.resolve(args.input);
  const outputPath = path.resolve(args.output);
  const contract = JSON.parse(await fs.readFile(inputPath, "utf8"));
  const theme = normalizeTheme(contract.theme);
  const warnings = [];
  const slides = getSlides(contract).map((slide, index) =>
    mapSlide(slide, index, theme, warnings, args.allowPlaceholders),
  );
  const spec = {
    projectName: args.projectName || contract.projectName || slugify(contract.title || contract.slideId || "ppt-page-contract"),
    title: args.title || contract.title || contract.threeSecondMessage || contract.slidePurpose || "PPT Page Contract",
    subtitle: contract.subtitle || "",
    audience: contract.audience || "",
    ratio: contract.canvas?.ratio || contract.ratio || "16:9",
    slideSizeIn: resolveSlideSize(contract),
    theme,
    slides,
    sourceContract: path.relative(path.dirname(outputPath), inputPath),
    conversionWarnings: warnings,
  };
  await fs.mkdir(path.dirname(outputPath), { recursive: true });
  await fs.writeFile(outputPath, `${JSON.stringify(spec, null, 2)}\n`, "utf8");
  if (warnings.length) {
    console.error(`warnings: ${warnings.length}`);
    for (const warning of warnings) console.error(`- ${warning}`);
  }
  console.log(`wrote ${outputPath}`);
}

main().catch((error) => fail(error.message));
