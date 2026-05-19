#!/usr/bin/env node

import fs from "node:fs/promises";
import path from "node:path";

const DEFAULT_CANVAS = { width: 1600, height: 900, ratio: "16:9" };
const DEFAULT_COLORS = {
  bg: "#F7F8FA",
  primary: "#2563EB",
  accent: "#10B981",
  secondary_accent: "#F59E0B",
  text: "#111827",
  text_secondary: "#6B7280",
  border: "#D1D5DB",
};
const DEFAULT_FONT_STACK = '"Microsoft YaHei", "PingFang SC", Arial, sans-serif';
const DEFAULT_CODE_STACK = 'Consolas, "Courier New", monospace';
const DEFAULT_FORBIDDEN = [
  "Mixing icon libraries",
  "rgba()",
  "<foreignObject>",
  "<script>",
  "<style>",
  "textPath",
  "@font-face",
  "<animate*>",
  "<iframe>",
  "<g opacity>",
  "HTML named entities in text",
  "Baking editable text into images",
  "Whole-slide PNG as final editable deliverable",
];

function parseArgs(argv) {
  const args = {
    input: null,
    output: null,
    format: null,
    iconLibrary: null,
    imageRendering: null,
    imagePalette: null,
    strictImages: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--output") {
      args.output = argv[++i];
    } else if (arg === "--format") {
      args.format = argv[++i];
    } else if (arg === "--icon-library") {
      args.iconLibrary = argv[++i];
    } else if (arg === "--image-rendering") {
      args.imageRendering = argv[++i];
    } else if (arg === "--image-palette") {
      args.imagePalette = argv[++i];
    } else if (arg === "--strict-images") {
      args.strictImages = true;
    } else if (!args.input) {
      args.input = arg;
    } else {
      fail(`Unknown argument: ${arg}`);
    }
  }
  if (!args.input) {
    fail("Usage: contract_to_ppt_master_spec_lock.mjs <page-design-contract.json> --output <spec_lock.md> [--format \"PPT 16:9\"] [--strict-images]");
  }
  if (!args.output) fail("--output is required");
  return args;
}

function fail(message) {
  console.error(`error: ${message}`);
  process.exit(1);
}

function ensureArray(value) {
  if (Array.isArray(value)) return value;
  if (value === undefined || value === null || value === "") return [];
  return [value];
}

function isObject(value) {
  return value && typeof value === "object" && !Array.isArray(value);
}

function dedupe(values) {
  return [...new Set(values.filter((value) => value !== undefined && value !== null && value !== ""))];
}

function getSlides(contract) {
  if (Array.isArray(contract.slides) && contract.slides.length) return contract.slides;
  if (Array.isArray(contract.pages) && contract.pages.length) return contract.pages;
  return [contract];
}

function mergeTheme(contract, slides) {
  return {
    ...(isObject(slides[0]?.theme) ? slides[0].theme : {}),
    ...(isObject(contract.theme) ? contract.theme : {}),
  };
}

function flattenObjects(objects) {
  const output = [];
  for (const object of ensureArray(objects)) {
    if (!isObject(object)) continue;
    output.push(object);
    output.push(...flattenObjects(object.objects));
    output.push(...flattenObjects(object.children));
    output.push(...flattenObjects(object.items));
  }
  return output;
}

function getAllObjects(slides) {
  return slides.flatMap((slide) => flattenObjects(slide.objects));
}

function slideId(slide, index) {
  return slide.slideId || slide.id || slide.pageId || `s${String(index + 1).padStart(2, "0")}`;
}

function pageKey(index) {
  return `P${String(index + 1).padStart(2, "0")}`;
}

function sanitizeKey(value, fallback = "item") {
  let key = String(value || fallback)
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_]+/g, "_")
    .replace(/^_+|_+$/g, "");
  if (!key) key = fallback;
  if (!/^[a-z]/.test(key)) key = `item_${key}`;
  return key;
}

function uniqueKey(base, used) {
  let key = base;
  let count = 2;
  while (used.has(key)) {
    key = `${base}_${count}`;
    count += 1;
  }
  used.add(key);
  return key;
}

function pick(...values) {
  return values.find((value) => value !== undefined && value !== null && value !== "");
}

function normalizeHex(value, fallback, key, warnings) {
  if (!value) return fallback;
  const text = String(value).trim();
  if (/^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/.test(text)) {
    return text.toUpperCase();
  }
  warnings.push(`theme.${key}: expected HEX color, used fallback ${fallback} instead of ${text}`);
  return fallback;
}

function inferFormat(canvas, args) {
  if (args.format) return args.format;
  if (canvas.format) return canvas.format;
  const ratio = String(canvas.ratio || DEFAULT_CANVAS.ratio);
  if (ratio === "4:3") return "PPT 4:3";
  return "PPT 16:9";
}

function resolveCanvas(contract, slides, args) {
  const raw = {
    ...(isObject(slides[0]?.canvas) ? slides[0].canvas : {}),
    ...(isObject(contract.canvas) ? contract.canvas : {}),
  };
  if (raw.viewBox) {
    const viewBox = Array.isArray(raw.viewBox) ? raw.viewBox.join(" ") : String(raw.viewBox);
    const parts = viewBox.trim().split(/\s+/).map(Number);
    return {
      width: Number(raw.width || parts[2] || DEFAULT_CANVAS.width),
      height: Number(raw.height || parts[3] || DEFAULT_CANVAS.height),
      ratio: raw.ratio || contract.ratio || DEFAULT_CANVAS.ratio,
      viewBox: viewBox.trim(),
      format: inferFormat(raw, args),
    };
  }
  const ratio = raw.ratio || contract.ratio || DEFAULT_CANVAS.ratio;
  let width = Number(raw.width || raw.w || DEFAULT_CANVAS.width);
  let height = Number(raw.height || raw.h || DEFAULT_CANVAS.height);
  if (!Number.isFinite(width) || width <= 0) width = DEFAULT_CANVAS.width;
  if (!Number.isFinite(height) || height <= 0) height = ratio === "4:3" ? 1200 : DEFAULT_CANVAS.height;
  return {
    width,
    height,
    ratio,
    viewBox: `0 0 ${Math.round(width)} ${Math.round(height)}`,
    format: inferFormat({ ...raw, ratio }, args),
  };
}

function normalizeColors(theme, args, hasAiImages, contract, warnings) {
  const colors = {
    bg: normalizeHex(pick(theme.bg, theme.background, theme.canvasBackground), DEFAULT_COLORS.bg, "background", warnings),
    primary: normalizeHex(pick(theme.primary, theme.accent), DEFAULT_COLORS.primary, "primary", warnings),
    accent: normalizeHex(pick(theme.accent2, theme.accent, theme.secondary), DEFAULT_COLORS.accent, "accent", warnings),
    secondary_accent: normalizeHex(
      pick(theme.secondaryAccent, theme.secondary_accent, theme.warning, theme.highlight),
      DEFAULT_COLORS.secondary_accent,
      "secondaryAccent",
      warnings,
    ),
    text: normalizeHex(pick(theme.text, theme.ink, theme.foreground), DEFAULT_COLORS.text, "text", warnings),
    text_secondary: normalizeHex(pick(theme.mutedText, theme.muted, theme.textSecondary), DEFAULT_COLORS.text_secondary, "mutedText", warnings),
    border: normalizeHex(pick(theme.line, theme.border, theme.stroke), DEFAULT_COLORS.border, "line", warnings),
  };
  if (hasAiImages) {
    colors.image_rendering = pick(args.imageRendering, theme.imageRendering, contract.imageRendering, "vector-illustration");
    colors.image_palette = pick(args.imagePalette, theme.imagePalette, contract.imagePalette, "cool-corporate");
  }
  return colors;
}

function quoteFontName(name) {
  const text = String(name || "").trim();
  if (!text) return "";
  if (/^["'].*["']$/.test(text)) return text;
  if (/\s/.test(text) || /[^\x00-\x7F]/.test(text)) return `"${text.replace(/"/g, '\\"')}"`;
  return text;
}

function normalizeFontStack(value, fallback) {
  const text = String(value || "").trim();
  if (!text) return fallback;
  if (text.includes(",")) return text;
  const quoted = quoteFontName(text);
  if (/mono|code|consolas|courier/i.test(text)) return `${quoted}, "Courier New", monospace`;
  if (/serif/i.test(text)) return `${quoted}, "Times New Roman", serif`;
  const fallbacks = [];
  if (!/^microsoft yahei$/i.test(text)) fallbacks.push('"Microsoft YaHei"');
  if (!/^arial$/i.test(text)) fallbacks.push("Arial");
  fallbacks.push("sans-serif");
  return [quoted, ...fallbacks].join(", ");
}

function numberValue(...values) {
  for (const value of values) {
    if (value === undefined || value === null || value === "") continue;
    const n = Number(String(value).replace(/px$/i, ""));
    if (Number.isFinite(n) && n > 0) return n;
  }
  return null;
}

function median(values) {
  const nums = values.filter((value) => Number.isFinite(value)).sort((a, b) => a - b);
  if (!nums.length) return null;
  const mid = Math.floor(nums.length / 2);
  if (nums.length % 2 === 1) return nums[mid];
  return Math.round((nums[mid - 1] + nums[mid]) / 2);
}

function inferTypography(theme, objects) {
  const textObjects = objects.filter((object) => (object.type || "text") === "text");
  const isPrimary = (object) => object.layer === "primary" || /title|headline|hero/i.test(String(object.id || object.role || ""));
  const isAnnotation = (object) => object.layer === "annotation" || /note|source|caption|annotation/i.test(String(object.id || object.role || ""));
  const bodySizes = textObjects
    .filter((object) => !isPrimary(object) && !isAnnotation(object))
    .map((object) => numberValue(object.style?.fontSize, object.style?.fontSizePx, object.fontSize, object.fontSizePx))
    .filter(Boolean);
  const primarySizes = textObjects
    .filter(isPrimary)
    .map((object) => numberValue(object.style?.fontSize, object.style?.fontSizePx, object.fontSize, object.fontSizePx))
    .filter(Boolean);
  const annotationSizes = textObjects
    .filter(isAnnotation)
    .map((object) => numberValue(object.style?.fontSize, object.style?.fontSizePx, object.fontSize, object.fontSizePx))
    .filter(Boolean);
  const body = Math.round(numberValue(theme.bodySize, theme.bodyFontSize, median(bodySizes), 22));
  const title = Math.round(numberValue(theme.titleSize, theme.titleFontSize, Math.max(...primarySizes, body * 1.55), body * 1.55));
  const subtitle = Math.round(numberValue(theme.subtitleSize, theme.subtitleFontSize, body * 1.2));
  const annotation = Math.round(numberValue(theme.annotationSize, theme.annotationFontSize, median(annotationSizes), body * 0.7));
  const fontFamily = normalizeFontStack(pick(theme.fontFamily, theme.font, theme.bodyFont), DEFAULT_FONT_STACK);
  return {
    font_family: fontFamily,
    title_family: normalizeFontStack(pick(theme.titleFont, theme.headingFont), fontFamily),
    body_family: normalizeFontStack(pick(theme.bodyFont), fontFamily),
    emphasis_family: normalizeFontStack(pick(theme.emphasisFont, theme.serifFont), fontFamily),
    code_family: normalizeFontStack(pick(theme.codeFont, theme.monoFont), DEFAULT_CODE_STACK),
    body,
    title,
    subtitle,
    annotation,
  };
}

function isImageLike(object) {
  const type = object.type || "";
  const downstream = object.downstream || "";
  return (
    type === "image" ||
    downstream === "imagegen-asset" ||
    downstream === "chart-bitmap" ||
    object.editability === "asset" ||
    object.editability === "chart-body-image"
  );
}

function isAiImage(object) {
  return Boolean(
    object.imagegenAllowed === true ||
      /imagegen|gpt-image|dall-e/i.test(String(object.generator || object.source || "")) ||
      object.downstream === "imagegen-asset",
  );
}

function needsNoCrop(object) {
  const text = `${object.downstream || ""} ${object.editability || ""} ${object.assetRole || ""} ${object.role || ""} ${object.id || ""}`;
  return Boolean(
    object.noCrop === true ||
      object.preserveAspectRatio === "meet" ||
      object.downstream === "chart-bitmap" ||
      object.editability === "chart-body-image" ||
      object.chartToolRole === "bitmap-exception" ||
      /chart|table|diagram|screenshot|certificate|document|map|dashboard|figure/i.test(text),
  );
}

function collectImages(slides, warnings, strictImages) {
  const used = new Set();
  const entries = [];
  for (const [slideIndex, slide] of slides.entries()) {
    const keyPrefix = pageKey(slideIndex).toLowerCase();
    for (const [objectIndex, object] of flattenObjects(slide.objects).entries()) {
      if (!isImageLike(object)) continue;
      const relPath = pick(object.path, object.file, object.assetPath, object.src, object.url);
      const objectLabel = `${slideId(slide, slideIndex)}.${object.id || `image-${objectIndex + 1}`}`;
      if (!relPath) {
        warnings.push(`${objectLabel}: image object omitted from spec_lock.md because path is missing`);
        continue;
      }
      if (path.isAbsolute(String(relPath))) {
        warnings.push(`${objectLabel}: image path should be project-relative for ppt-master; got absolute path ${relPath}`);
      }
      const base = sanitizeKey(object.id || object.assetRole || `${keyPrefix}_image_${objectIndex + 1}`, `${keyPrefix}_image`);
      const key = uniqueKey(base, used);
      const suffix = needsNoCrop(object) ? " | no-crop" : "";
      entries.push({
        key,
        value: `${relPath}${suffix}`,
        ai: isAiImage(object),
      });
    }
  }
  if (strictImages) {
    const unresolved = warnings.filter((warning) => warning.includes("path is missing"));
    if (unresolved.length) {
      fail(`strict image check failed: ${unresolved.length} image object(s) missing path`);
    }
  }
  return entries;
}

function collectIcons(contract, theme, objects, args) {
  const config = {
    ...(isObject(theme.icons) ? theme.icons : {}),
    ...(isObject(contract.icons) ? contract.icons : {}),
  };
  const inventory = [];
  inventory.push(...ensureArray(config.inventory));
  inventory.push(...ensureArray(config.icons));
  for (const object of objects) {
    if (object.type !== "icon" && object.downstream !== "icon") continue;
    inventory.push(pick(object.icon, object.iconName, object.name, object.id));
  }
  const cleanInventory = dedupe(inventory.map((name) => String(name).trim()).filter(Boolean));
  if (!cleanInventory.length && !config.library && !args.iconLibrary) return null;
  const library = pick(args.iconLibrary, config.library, "chunk-filled");
  const icons = {
    library,
  };
  if (config.brandLibrary || config.brand_library) icons.brand_library = config.brandLibrary || config.brand_library;
  if (/outline/i.test(library)) icons.stroke_width = pick(config.strokeWidth, config.stroke_width, 2);
  if (cleanInventory.length) icons.inventory = cleanInventory.join(", ");
  return icons;
}

function rhythmFor(slide) {
  const explicit = String(pick(slide.pageRhythm, slide.rhythm, "")).toLowerCase();
  if (["anchor", "dense", "breathing"].includes(explicit)) return explicit;
  const mechanism = String(pick(slide.primaryMechanism, slide.pageType, slide.type, slide.layoutTemplate, "")).toLowerCase();
  if (/cover|chapter|toc|agenda|opener|ending|closing|thanks|anchor|hero/.test(mechanism)) return "anchor";
  const density = String(pick(slide.densityTarget, slide.density, "")).toLowerCase();
  if (density === "breathing") return "breathing";
  if (density === "dense" || density === "balanced") return "dense";
  return "dense";
}

function normalizeTemplateName(value) {
  if (!value) return null;
  let text = String(value).trim();
  if (!text || /^(none|null|false|free|custom|no-template-match)$/i.test(text)) return null;
  text = text.replace(/\\/g, "/");
  text = path.posix.basename(text);
  text = text.replace(/\.svg$/i, "");
  if (!text || /^(none|null|false|free|custom|no-template-match)$/i.test(text)) return null;
  return text;
}

function lookupMapValue(map, slide, index) {
  if (!isObject(map)) return null;
  const keys = [pageKey(index), pageKey(index).toLowerCase(), slideId(slide, index), String(slideId(slide, index)).toLowerCase()];
  for (const key of keys) {
    if (map[key]) return map[key];
  }
  return null;
}

function collectPageLayouts(contract, slides) {
  const entries = [];
  for (const [index, slide] of slides.entries()) {
    const value = normalizeTemplateName(
      pick(
        lookupMapValue(contract.pageLayouts, slide, index),
        lookupMapValue(contract.page_layouts, slide, index),
        slide.pageLayout,
        slide.page_layout,
        slide.layoutTemplate,
        slide.templateLayout,
        slide.pptMasterLayout,
        slide.template?.basename,
        slide.template?.name,
      ),
    );
    if (value) entries.push({ key: pageKey(index), value });
  }
  return entries;
}

function routeMatchesSlide(route, slide, index, totalSlides) {
  if (!isObject(route)) return false;
  const routeSlide = pick(route.slideId, route.pageId, route.slide, route.page, route.id);
  if (!routeSlide) return totalSlides === 1;
  const candidates = new Set([pageKey(index), pageKey(index).toLowerCase(), slideId(slide, index), String(slideId(slide, index)).toLowerCase()]);
  return candidates.has(String(routeSlide)) || candidates.has(String(routeSlide).toLowerCase());
}

function extractChartTemplate(value) {
  if (!isObject(value)) return normalizeTemplateName(value);
  return normalizeTemplateName(
    pick(
      value.pptMasterChart,
      value.pageChart,
      value.chartTemplate,
      value.chart_template,
      value.chartTemplateName,
      value.referenceTemplate,
      value.referenceTemplatePath,
      value.template,
      value.templatePath,
    ),
  );
}

function collectPageCharts(contract, slides, warnings) {
  const entries = [];
  const globalRoutes = ensureArray(contract.chartRouting);
  for (const [index, slide] of slides.entries()) {
    const candidates = [];
    candidates.push(extractChartTemplate(lookupMapValue(contract.pageCharts, slide, index)));
    candidates.push(extractChartTemplate(lookupMapValue(contract.page_charts, slide, index)));
    candidates.push(extractChartTemplate(slide));
    for (const route of globalRoutes) {
      if (routeMatchesSlide(route, slide, index, slides.length)) candidates.push(extractChartTemplate(route));
    }
    for (const route of ensureArray(slide.chartRouting)) candidates.push(extractChartTemplate(route));
    for (const object of flattenObjects(slide.objects)) {
      if (object.type !== "chart" && object.downstream !== "chart-bitmap" && object.downstream !== "ppt-master-svg") continue;
      candidates.push(extractChartTemplate(object));
    }
    const clean = dedupe(candidates.filter(Boolean));
    if (clean.length > 1) warnings.push(`${slideId(slide, index)}: multiple ppt-master chart templates found; using ${clean[0]}`);
    if (clean[0]) entries.push({ key: pageKey(index), value: clean[0] });
  }
  return entries;
}

function collectForbidden(contract, slides) {
  const values = [
    ...ensureArray(contract.forbidden),
    ...slides.flatMap((slide) => ensureArray(slide.forbidden)),
    ...DEFAULT_FORBIDDEN,
  ];
  return dedupe(values.map((value) => String(value).trim()).filter(Boolean));
}

function writeSection(lines, name, entries) {
  if (!entries || !entries.length) return;
  lines.push(`## ${name}`);
  for (const [key, value] of entries) lines.push(`- ${key}: ${value}`);
  lines.push("");
}

function objectEntries(object) {
  return Object.entries(object).filter(([, value]) => value !== undefined && value !== null && value !== "");
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const inputPath = path.resolve(args.input);
  const outputPath = path.resolve(args.output);
  const contract = JSON.parse(await fs.readFile(inputPath, "utf8"));
  const slides = getSlides(contract);
  const theme = mergeTheme(contract, slides);
  const allObjects = getAllObjects(slides);
  const warnings = [];

  const images = collectImages(slides, warnings, args.strictImages);
  const hasAiImages = images.some((image) => image.ai);
  const canvas = resolveCanvas(contract, slides, args);
  const colors = normalizeColors(theme, args, hasAiImages, contract, warnings);
  const typography = inferTypography(theme, allObjects);
  const icons = collectIcons(contract, theme, allObjects, args);
  const layouts = collectPageLayouts(contract, slides);
  const charts = collectPageCharts(contract, slides, warnings);
  const forbidden = collectForbidden(contract, slides);

  const lines = [];
  writeSection(lines, "canvas", [
    ["viewBox", canvas.viewBox],
    ["format", canvas.format],
  ]);
  writeSection(lines, "colors", objectEntries(colors));
  writeSection(lines, "typography", objectEntries(typography));
  if (icons) writeSection(lines, "icons", objectEntries(icons));
  writeSection(
    lines,
    "images",
    images.map((image) => [image.key, image.value]),
  );
  writeSection(
    lines,
    "page_rhythm",
    slides.map((slide, index) => [pageKey(index), rhythmFor(slide)]),
  );
  writeSection(
    lines,
    "page_layouts",
    layouts.map((entry) => [entry.key, entry.value]),
  );
  writeSection(
    lines,
    "page_charts",
    charts.map((entry) => [entry.key, entry.value]),
  );
  writeSection(
    lines,
    "forbidden",
    forbidden.map((value, index) => [`rule_${String(index + 1).padStart(2, "0")}`, value]),
  );

  await fs.mkdir(path.dirname(outputPath), { recursive: true });
  await fs.writeFile(outputPath, `${lines.join("\n").replace(/\n{3,}/g, "\n\n").trim()}\n`, "utf8");

  if (warnings.length) {
    console.error(`warnings: ${warnings.length}`);
    for (const warning of warnings) console.error(`- ${warning}`);
  }
  console.log(`wrote ${outputPath}`);
}

main().catch((error) => fail(error.message));
