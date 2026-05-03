#!/usr/bin/env node
/* eslint-disable no-console */

const crypto = require("crypto");
const fs = require("fs");
const os = require("os");
const path = require("path");

const DEFAULT_INDEX = path.resolve(
  "outputs/github-gpt-image-2-skill-prompts-2026-04-28.json",
);
const DEFAULT_BATCH_DIR = path.join(
  os.homedir(),
  "Desktop",
  "生图尝试",
  "github-indexed-20260428",
);
const DEFAULT_SIZE = "3840x2160";
const DEFAULT_QUALITY = "high";
const MODEL = "gpt-image-2";

const PLACEHOLDERS = new Map(
  Object.entries({
    subject: "a matte white ceramic coffee mug",
    object: "a matte white ceramic coffee mug",
    topic: "sustainable everyday design",
    product: "a reusable stainless-steel water bottle",
    brand: "Northstar Studio",
    company: "Northstar Studio",
    person: "a fictional young creative professional",
    character: "a fictional young creative professional",
    scene: "a bright modern studio",
    setting: "a bright modern studio",
    background: "a clean warm-gray studio backdrop",
    headline: "LAUNCH DAY",
    title: "LAUNCH DAY",
    text: "LAUNCH DAY",
    copy: "LAUNCH DAY",
    color: "teal and warm coral",
    palette: "teal and warm coral",
    style: "clean editorial product photography",
    mood: "calm, premium, optimistic",
    audience: "design-conscious urban professionals",
    format: "square social media image",
    "aspect ratio": "1:1",
    ratio: "1:1",
    intent: "poster",
    "body breakdown": "a two-column content area with one chart and three KPI cards",
    layout: "centered subject with generous negative space and clear hierarchy",
    "where things go": "centered subject with generous negative space and clear hierarchy",
    "exact quoted strings": "\"LAUNCH DAY\"",
    "3 5 adjectives": "calm, precise, premium, useful",
    adjectives: "calm, precise, premium, useful",
    "left sidebar": "left sidebar navigation, top header, and main content grid",
    nav: "left sidebar navigation, top header, and main content grid",
    header: "left sidebar navigation, top header, and main content grid",
    medium: "high-quality digital image",
    camera: "50mm lens, natural studio light",
    lighting: "soft directional studio lighting",
    location: "a bright modern studio",
    app: "a habit-tracking mobile app",
    screen: "mobile dashboard screen",
    feature: "daily progress tracking",
    data: "three simple comparison metrics",
    "chart type": "bar chart",
    name: "Northstar Studio",
    logo: "a simple geometric star mark",
  }),
);

function usage() {
  console.log(`Usage:
  node scripts/gpt-image2-batch-prompts.cjs prepare [--index FILE] [--batch-dir DIR]
  node scripts/gpt-image2-batch-prompts.cjs import-host [--batch-dir DIR] --marker FILE [--limit N]
  node scripts/gpt-image2-batch-prompts.cjs next [--batch-dir DIR] [--limit N]
  node scripts/gpt-image2-batch-prompts.cjs mark [--batch-dir DIR] --id ID --status STATUS [--reason TEXT]
  node scripts/gpt-image2-batch-prompts.cjs stats [--batch-dir DIR]

Commands:
  prepare      Fetch indexed GitHub prompt files, extract prompts, write manifests and prompt files.
  import-host  Import Codex host image_gen outputs newer than marker into the pending entries.
  next         Print the next pending prompts for host-side image_gen calls.
  mark         Mark one entry as deferred, skipped, failed, or pending and refresh manifests.
  stats        Print current manifest status counts.
`);
}

function parseArgs(argv) {
  const args = { _: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (!arg.startsWith("--")) {
      args._.push(arg);
      continue;
    }
    const key = arg.slice(2);
    const next = argv[i + 1];
    if (next && !next.startsWith("--")) {
      args[key] = next;
      i += 1;
    } else {
      args[key] = true;
    }
  }
  return args;
}

function mkdirp(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function readJson(file) {
  return JSON.parse(fs.readFileSync(file, "utf8"));
}

function writeJson(file, data) {
  fs.writeFileSync(file, `${JSON.stringify(data, null, 2)}\n`, "utf8");
}

function sha256(text) {
  return crypto.createHash("sha256").update(text).digest("hex");
}

function normalizePrompt(text) {
  return String(text || "")
    .replace(/\r/g, "")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();
}

function slugify(text, max = 64) {
  const slug = String(text || "")
    .replace(/\\/g, "/")
    .replace(/\.[a-z0-9]+$/i, (m) => `-${m.slice(1)}`)
    .replace(/[^a-zA-Z0-9._-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, max)
    .replace(/-+$/g, "");
  return slug || "source";
}

function repoSlug(repo) {
  return slugify(repo.replace("/", "-"), 48);
}

function sourceSlug(sourcePath) {
  return slugify(sourcePath, 72);
}

function csvEscape(value) {
  const s = value == null ? "" : String(value);
  if (/[",\n]/.test(s)) return `"${s.replace(/"/g, '""')}"`;
  return s;
}

function githubRawUrl(repo, branch, sourcePath) {
  const encodedPath = sourcePath.split("/").map(encodeURIComponent).join("/");
  return `https://raw.githubusercontent.com/${repo}/${encodeURIComponent(branch)}/${encodedPath}`;
}

async function fetchText(url, timeoutMs = 20000) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(url, {
      headers: { "User-Agent": "codex-gpt-image2-batch" },
      signal: controller.signal,
    });
    if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
    return response.text();
  } finally {
    clearTimeout(timeout);
  }
}

function walkJson(value, visit, pathParts = []) {
  if (Array.isArray(value)) {
    value.forEach((item, index) => walkJson(item, visit, pathParts.concat(index)));
    return;
  }
  if (value && typeof value === "object") {
    visit(value, pathParts);
    for (const [key, child] of Object.entries(value)) {
      walkJson(child, visit, pathParts.concat(key));
    }
  }
}

function metadataFromObject(obj) {
  const keys = [
    "id",
    "title",
    "name",
    "label",
    "category",
    "slug",
    "tags",
    "source",
    "sourceUrl",
    "source_url",
    "sourceMedia",
    "needReferenceImages",
    "requiresReferenceImage",
  ];
  const meta = {};
  for (const key of keys) {
    if (Object.prototype.hasOwnProperty.call(obj, key)) meta[key] = obj[key];
  }
  return meta;
}

function extractJsonPrompts(text, source) {
  const prompts = [];
  let parsed;
  try {
    parsed = JSON.parse(text);
  } catch {
    return prompts;
  }
  walkJson(parsed, (obj, pathParts) => {
    if (typeof obj.prompt !== "string") return;
    const prompt = cleanPrompt(obj.prompt);
    if (!looksLikePrompt(prompt, true)) return;
    prompts.push({
      originalPrompt: prompt,
      extraction: "json.prompt",
      locator: pathParts.join(".") || "$",
      metadata: metadataFromObject(obj),
      source,
    });
  });
  return prompts;
}

function stripFenceInfo(info) {
  return String(info || "").trim().toLowerCase().split(/\s+/)[0] || "";
}

function extractMarkdownPrompts(text, source) {
  const prompts = [];
  const fenceRe = /```([^\n]*)\n([\s\S]*?)```/g;
  let match;
  while ((match = fenceRe.exec(text))) {
    const info = stripFenceInfo(match[1]);
    const body = match[2].trim();
    if (!body) continue;
    if (/^(bash|sh|zsh|shell|python|py|js|javascript|ts|typescript|yaml|yml)$/i.test(info)) {
      if (!/prompt|提示词/i.test(body)) continue;
    }
    if (info === "json" || body.startsWith("{") || body.startsWith("[")) {
      const nested = extractJsonPrompts(body, source);
      if (nested.length) {
        nested.forEach((item) => {
          item.extraction = `markdown.fenced-json:${item.extraction}`;
          prompts.push(item);
        });
        continue;
      }
    }
    const prompt = cleanPrompt(body);
    if (
      isActionablePrompt(prompt)
      && looksLikePrompt(prompt, /prompt|template|txt|text|json|md|markdown/i.test(info))
    ) {
      prompts.push({
        originalPrompt: prompt,
        extraction: `markdown.fence${info ? `.${info}` : ""}`,
        locator: `char:${match.index}`,
        metadata: {},
        source,
      });
    }
  }

  const lines = text.split(/\r?\n/);
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const promptLine = line.match(
      /(?:^|[*_\-\s>`])(?:prompt|image prompt|final prompt|template|example prompt|提示词|最终提示词|模板|示例)\s*[:：]\s*(.+)$/i,
    );
    if (!promptLine) continue;
    let block = promptLine[1].trim();
    for (let j = i + 1; j < Math.min(lines.length, i + 8); j += 1) {
      const next = lines[j].trim();
      if (!next) break;
      if (/^#{1,6}\s+/.test(next)) break;
      if (/^\s*[-*]\s+\w+[:：]/.test(next)) break;
      if (next.length > 20) block += `\n${next.replace(/^>\s?/, "")}`;
    }
    const prompt = cleanPrompt(block);
    if (isActionablePrompt(prompt) && looksLikePrompt(prompt, true)) {
      prompts.push({
        originalPrompt: prompt,
        extraction: "markdown.prompt-line",
        locator: `line:${i + 1}`,
        metadata: {},
        source,
      });
    }
  }

  const quoteBlocks = [];
  let current = [];
  let startLine = 0;
  lines.forEach((line, index) => {
    if (/^\s*>\s?/.test(line)) {
      if (!current.length) startLine = index + 1;
      current.push(line.replace(/^\s*>\s?/, ""));
    } else if (current.length) {
      quoteBlocks.push({ text: current.join("\n"), line: startLine });
      current = [];
    }
  });
  if (current.length) quoteBlocks.push({ text: current.join("\n"), line: startLine });
  quoteBlocks.forEach((block) => {
    const prompt = cleanPrompt(block.text);
    if (isActionablePrompt(prompt) && looksLikePrompt(prompt, false)) {
      prompts.push({
        originalPrompt: prompt,
        extraction: "markdown.blockquote",
        locator: `line:${block.line}`,
        metadata: {},
        source,
      });
    }
  });

  const sections = splitMarkdownSections(text);
  sections.forEach((section) => {
    if (!/(prompt|template|example|generate|image|提示词|模板|示例|生图|图像)/i.test(section.heading)) {
      return;
    }
    const paragraphs = section.body
      .replace(/```[\s\S]*?```/g, "\n")
      .split(/\n\s*\n/)
      .map((part) => cleanPrompt(part.replace(/^\s*[-*]\s+/gm, "")))
      .filter(Boolean);
    paragraphs.slice(0, 4).forEach((paragraph, index) => {
      if (isActionablePrompt(paragraph) && looksLikePrompt(paragraph, true)) {
        prompts.push({
          originalPrompt: paragraph,
          extraction: "markdown.heading-section",
          locator: `heading:${section.heading};paragraph:${index + 1}`,
          metadata: { heading: section.heading },
          source,
        });
      }
    });
  });

  return prompts;
}

function extractYamlPrompts(text, source) {
  const prompts = [];
  const lines = text.split(/\r?\n/);
  for (let i = 0; i < lines.length; i += 1) {
    const match = lines[i].match(/^\s*(?:prompt|image_prompt|positive_prompt|base_prompt|description)\s*:\s*(.*)$/i);
    if (!match) continue;
    let value = match[1].trim();
    if (value === "|" || value === ">") {
      const block = [];
      const baseIndent = (lines[i].match(/^\s*/) || [""])[0].length;
      for (let j = i + 1; j < lines.length; j += 1) {
        const indent = (lines[j].match(/^\s*/) || [""])[0].length;
        if (lines[j].trim() && indent <= baseIndent) break;
        block.push(lines[j].replace(/^\s{2,}/, ""));
      }
      value = block.join("\n").trim();
    } else {
      value = value.replace(/^['"]|['"]$/g, "");
    }
    const prompt = cleanPrompt(value);
    if (isActionablePrompt(prompt) && looksLikePrompt(prompt, true)) {
      prompts.push({
        originalPrompt: prompt,
        extraction: "yaml.prompt-field",
        locator: `line:${i + 1}`,
        metadata: {},
        source,
      });
    }
  }
  return prompts;
}

function splitMarkdownSections(text) {
  const matches = [...text.matchAll(/^(#{1,4})\s+(.+)$/gm)];
  const sections = [];
  for (let i = 0; i < matches.length; i += 1) {
    const start = matches[i].index + matches[i][0].length;
    const end = i + 1 < matches.length ? matches[i + 1].index : text.length;
    sections.push({
      heading: matches[i][2].trim(),
      body: text.slice(start, end),
    });
  }
  return sections;
}

function cleanPrompt(text) {
  return String(text || "")
    .replace(/\r/g, "")
    .replace(/^\s*[-*]\s+/gm, "")
    .replace(/^\s*>\s?/gm, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function looksLikePrompt(text, strongSource) {
  const prompt = cleanPrompt(text);
  if (prompt.length < 60) return false;
  if (prompt.length > 12000) return false;
  const lower = prompt.toLowerCase();
  const proseStarts = [
    "this document teaches",
    "gpt image 2 (april",
    "openai's official cookbook recommends",
    "notice what's not",
    "the old \"magic word\" approach",
    "this skill",
    "the skill",
    "use this when",
    "when the user",
    "reads ",
    "writes ",
  ];
  if (proseStarts.some((signal) => lower.startsWith(signal))) return false;
  if (lower.includes("not the same") && lower.includes("previous generation")) return false;
  if (lower.includes("this document") && lower.includes("prompt")) return false;
  const codeSignals = [
    "npm install",
    "pnpm install",
    "pip install",
    "uv run",
    "git clone",
    "curl ",
    "openai_api_key",
    "from openai import",
    "client.images",
    "process.env",
    "#!/usr/bin",
  ];
  const visualSignals = [
    "image",
    "photo",
    "photograph",
    "poster",
    "illustration",
    "cinematic",
    "portrait",
    "logo",
    "product",
    "mockup",
    "infographic",
    "diagram",
    "render",
    "scene",
    "style",
    "visual",
    "character",
    "background",
    "typography",
    "ui",
    "screen",
    "layout",
    "camera",
    "lighting",
    "3d",
    "pixel art",
    "watercolor",
    "生成",
    "图片",
    "图像",
    "海报",
    "摄影",
    "插画",
    "产品",
    "角色",
    "场景",
    "风格",
    "生图",
  ];
  const visualCount = visualSignals.reduce((sum, signal) => (
    lower.includes(signal) ? sum + 1 : sum
  ), 0);
  const codeCount = codeSignals.reduce((sum, signal) => (
    lower.includes(signal) ? sum + 1 : sum
  ), 0);
  if (codeCount && visualCount < 2) return false;
  if (/^[-\w]+:\s*[-\w/.:]+$/i.test(prompt)) return false;
  return strongSource || visualCount > 0;
}

function isActionablePrompt(text) {
  const prompt = cleanPrompt(text).replace(/^["'`*_\s]+/, "");
  const lower = prompt.toLowerCase();
  if (!prompt) return false;
  if (/^(create|design|generate|make|produce|render|draw|illustrate|compose|photograph|depict|visualize|paint|craft|build)\b/.test(lower)) {
    return true;
  }
  if (/^(a|an|the)\s+.{10,}\b(photo|photograph|poster|illustration|logo|product|mockup|scene|portrait|render|diagram|infographic|character|ui|screen|layout)\b/.test(lower)) {
    return true;
  }
  if (lower.includes("use case:") && lower.includes("primary request:")) return true;
  if (lower.includes("asset type:") && lower.includes("primary request:")) return true;
  if (/^(生成|设计|创建|绘制|画|制作).{8,}/.test(prompt)) return true;
  return false;
}

function deferReason(prompt, metadata = {}) {
  const text = `${prompt}\n${JSON.stringify(metadata)}`.toLowerCase();
  if (metadata.needReferenceImages === true || metadata.requiresReferenceImage === true) {
    return "requires reference image";
  }
  const signals = [
    "reference image",
    "input image",
    "source image",
    "uploaded image",
    "provided image",
    "attached image",
    "use the image",
    "edit the image",
    "edit this image",
    "inpaint",
    "mask",
    "masked area",
    "replace the background",
    "combine two images",
    "multiple reference",
    "image-to-image",
    "参考图",
    "参考图片",
    "上传的图片",
    "输入图片",
    "原图",
    "改图",
    "局部重绘",
    "蒙版",
    "多图",
  ];
  const hit = signals.find((signal) => text.includes(signal));
  return hit ? `reference/edit signal: ${hit}` : "";
}

function placeholderValue(name) {
  const normalized = String(name || "")
    .replace(/[{}<>[\]$]/g, "")
    .replace(/[_-]+/g, " ")
    .trim()
    .toLowerCase();
  if (!normalized) return PLACEHOLDERS.get("subject");
  if (normalized.includes("intent")) return PLACEHOLDERS.get("intent");
  if (normalized.includes("body breakdown")) return PLACEHOLDERS.get("body breakdown");
  if (normalized.includes("layout") || normalized.includes("where things go")) {
    return PLACEHOLDERS.get("layout");
  }
  if (normalized.includes("exact quoted strings")) return PLACEHOLDERS.get("exact quoted strings");
  if (normalized.includes("adjective")) return PLACEHOLDERS.get("adjectives");
  if (normalized.includes("left sidebar") || normalized.includes("nav") || normalized.includes("header")) {
    return PLACEHOLDERS.get("left sidebar");
  }
  if (PLACEHOLDERS.has(normalized)) return PLACEHOLDERS.get(normalized);
  for (const [key, value] of PLACEHOLDERS) {
    if (normalized.includes(key)) return value;
  }
  return PLACEHOLDERS.get("subject");
}

function renderPlaceholders(prompt) {
  let rendered = prompt;
  const replace = (full, name) => {
    const trimmed = String(name || "").trim();
    if (!trimmed || trimmed.length > 120) return full;
    if (/https?:\/\//i.test(trimmed)) return full;
    return placeholderValue(trimmed);
  };
  rendered = rendered.replace(/<\s*([^>\n]{1,120})\s*>/g, replace);
  rendered = rendered.replace(/\{\{\s*([^{}\n]{1,120})\s*\}\}/g, replace);
  rendered = rendered.replace(/\{([A-Za-z][^{}\n]{0,119})\}/g, replace);
  rendered = rendered.replace(/\[([A-Za-z][^[\]\n]{0,119})\]/g, replace);
  return rendered;
}

async function prepare(args) {
  const indexFile = path.resolve(args.index || DEFAULT_INDEX);
  const batchDir = path.resolve(args["batch-dir"] || DEFAULT_BATCH_DIR);
  const index = readJson(indexFile);
  const sourceFiles = [];
  for (const repo of index.results || []) {
    for (const file of repo.promptFiles || []) {
      sourceFiles.push({
        repo: repo.full_name,
        branch: repo.default_branch || "main",
        path: file.path,
        githubUrl: file.github_url,
        rawUrl: githubRawUrl(repo.full_name, repo.default_branch || "main", file.path),
      });
    }
  }

  mkdirp(batchDir);
  mkdirp(path.join(batchDir, "images"));
  mkdirp(path.join(batchDir, "prompts"));

  const rawPrompts = [];
  const fetchErrors = [];
  for (let i = 0; i < sourceFiles.length; i += 1) {
    const source = sourceFiles[i];
    process.stderr.write(`fetch ${i + 1}/${sourceFiles.length} ${source.repo}/${source.path}\n`);
    try {
      const text = await fetchText(source.rawUrl);
      const extracted = /\.json$/i.test(source.path)
        ? extractJsonPrompts(text, source)
        : /\.ya?ml$/i.test(source.path)
          ? extractYamlPrompts(text, source)
          : extractMarkdownPrompts(text, source);
      extracted.forEach((prompt, indexInFile) => {
        rawPrompts.push({
          ...prompt,
          indexInFile: indexInFile + 1,
        });
      });
    } catch (error) {
      fetchErrors.push({ source, error: error.message });
    }
  }

  const entries = [];
  const deferred = [];
  const duplicates = [];
  const seen = new Map();
  for (const prompt of rawPrompts) {
    const renderedPrompt = renderPlaceholders(prompt.originalPrompt);
    const normalized = normalizePrompt(renderedPrompt);
    if (!normalized) continue;
    const hash = sha256(normalized);
    const existing = seen.get(hash);
    const source = {
      repo: prompt.source.repo,
      branch: prompt.source.branch,
      path: prompt.source.path,
      githubUrl: prompt.source.githubUrl,
      rawUrl: prompt.source.rawUrl,
      extraction: prompt.extraction,
      locator: prompt.locator,
      indexInFile: prompt.indexInFile,
      metadata: prompt.metadata || {},
    };
    if (existing) {
      existing.alternateSources.push(source);
      duplicates.push({ hash, duplicateSource: source, canonicalId: existing.id });
      continue;
    }
    const reason = deferReason(renderedPrompt, prompt.metadata || {});
    const seq = entries.length + deferred.length + 1;
    const id = [
      `G2I2-${String(seq).padStart(6, "0")}`,
      repoSlug(prompt.source.repo),
      sourceSlug(prompt.source.path),
      `p${String(prompt.indexInFile).padStart(4, "0")}`,
      hash.slice(0, 8),
    ].join("__");
    const entry = {
      id,
      sequence: seq,
      hash,
      hash8: hash.slice(0, 8),
      status: reason ? "deferred-reference-edit" : "pending",
      deferReason: reason,
      model: MODEL,
      size: DEFAULT_SIZE,
      quality: DEFAULT_QUALITY,
      outputImage: reason ? "" : `images/${id}.png`,
      promptFile: reason ? "" : `prompts/${id}.prompt.md`,
      originalPrompt: prompt.originalPrompt,
      renderedPrompt,
      source,
      alternateSources: [],
      generatedAt: "",
      backend: "",
      error: "",
    };
    seen.set(hash, entry);
    if (reason) deferred.push(entry);
    else entries.push(entry);
  }

  const manifest = {
    generatedAt: new Date().toISOString(),
    indexFile,
    batchDir,
    sourceFileCount: sourceFiles.length,
    rawPromptCount: rawPrompts.length,
    uniqueTextPromptCount: entries.length,
    deferredReferenceEditCount: deferred.length,
    duplicateCount: duplicates.length,
    fetchErrorCount: fetchErrors.length,
    model: MODEL,
    size: DEFAULT_SIZE,
    quality: DEFAULT_QUALITY,
    entries: entries.concat(deferred),
    duplicates,
    fetchErrors,
  };

  writePromptFiles(batchDir, manifest.entries.filter((entry) => entry.promptFile));
  writeManifests(batchDir, manifest);
  writeDeferred(batchDir, deferred);
  appendLog(batchDir, {
    ts: new Date().toISOString(),
    event: "prepare",
    sourceFileCount: sourceFiles.length,
    rawPromptCount: rawPrompts.length,
    uniqueTextPromptCount: entries.length,
    deferredReferenceEditCount: deferred.length,
    duplicateCount: duplicates.length,
    fetchErrorCount: fetchErrors.length,
  });

  console.log(JSON.stringify({
    batchDir,
    sourceFileCount: sourceFiles.length,
    rawPromptCount: rawPrompts.length,
    uniqueTextPromptCount: entries.length,
    deferredReferenceEditCount: deferred.length,
    duplicateCount: duplicates.length,
    fetchErrorCount: fetchErrors.length,
  }, null, 2));
}

function writePromptFiles(batchDir, entries) {
  for (const entry of entries) {
    const promptPath = path.join(batchDir, entry.promptFile);
    mkdirp(path.dirname(promptPath));
    fs.writeFileSync(promptPath, promptMarkdown(entry), "utf8");
  }
}

function promptMarkdown(entry) {
  const metadata = JSON.stringify(entry.source.metadata || {}, null, 2);
  const alternates = entry.alternateSources.length
    ? entry.alternateSources.map((source) => (
      `- ${source.repo}/${source.path} (${source.extraction}, ${source.locator})\n  ${source.githubUrl}`
    )).join("\n")
    : "None";
  return `# ${entry.id}

## Generation

- Status: ${entry.status}
- Model: ${entry.model}
- Size: ${entry.size}
- Quality: ${entry.quality}
- Image: ${entry.outputImage || "N/A"}

## Source

- Repository: ${entry.source.repo}
- File: ${entry.source.path}
- GitHub: ${entry.source.githubUrl}
- Raw: ${entry.source.rawUrl}
- Extraction: ${entry.source.extraction}
- Locator: ${entry.source.locator}
- Prompt index in file: ${entry.source.indexInFile}

## Source Metadata

\`\`\`json
${metadata}
\`\`\`

## Rendered Prompt

${entry.renderedPrompt}

## Original Prompt

${entry.originalPrompt}

## Alternate Sources

${alternates}
`;
}

function writeManifests(batchDir, manifest) {
  writeJson(path.join(batchDir, "manifest.json"), manifest);
  const csvRows = [[
    "id",
    "status",
    "repo",
    "source_path",
    "github_url",
    "extraction",
    "locator",
    "image",
    "prompt_file",
    "hash8",
    "defer_reason",
    "alternate_source_count",
    "error",
  ]];
  for (const entry of manifest.entries) {
    csvRows.push([
      entry.id,
      entry.status,
      entry.source.repo,
      entry.source.path,
      entry.source.githubUrl,
      entry.source.extraction,
      entry.source.locator,
      entry.outputImage,
      entry.promptFile,
      entry.hash8,
      entry.deferReason,
      entry.alternateSources.length,
      entry.error,
    ]);
  }
  fs.writeFileSync(
    path.join(batchDir, "manifest.csv"),
    `${csvRows.map((row) => row.map(csvEscape).join(",")).join("\n")}\n`,
    "utf8",
  );
  const lines = [];
  lines.push("# GPT Image 2 Batch Manifest");
  lines.push("");
  lines.push(`Generated: ${manifest.generatedAt}`);
  lines.push("");
  lines.push(`- Source files: ${manifest.sourceFileCount}`);
  lines.push(`- Raw prompts: ${manifest.rawPromptCount}`);
  lines.push(`- Unique text prompts: ${manifest.uniqueTextPromptCount}`);
  lines.push(`- Deferred reference/edit prompts: ${manifest.deferredReferenceEditCount}`);
  lines.push(`- Duplicates: ${manifest.duplicateCount}`);
  lines.push(`- Fetch errors: ${manifest.fetchErrorCount}`);
  lines.push("");
  lines.push("| # | ID | Status | Repo | Source | Image | Prompt |");
  lines.push("|---:|---|---|---|---|---|---|");
  manifest.entries.forEach((entry, index) => {
    const image = entry.outputImage ? `[png](${entry.outputImage})` : "";
    const prompt = entry.promptFile ? `[prompt](${entry.promptFile})` : "";
    lines.push(
      `| ${index + 1} | \`${entry.id}\` | ${entry.status} | ${entry.source.repo} | [${entry.source.path}](${entry.source.githubUrl}) | ${image} | ${prompt} |`,
    );
  });
  fs.writeFileSync(path.join(batchDir, "manifest.md"), `${lines.join("\n")}\n`, "utf8");
}

function writeDeferred(batchDir, deferred) {
  const lines = [];
  lines.push("# Deferred Reference/Edit Prompts");
  lines.push("");
  lines.push(`Count: ${deferred.length}`);
  lines.push("");
  for (const entry of deferred) {
    lines.push(`## ${entry.id}`);
    lines.push("");
    lines.push(`- Reason: ${entry.deferReason}`);
    lines.push(`- Source: [${entry.source.repo}/${entry.source.path}](${entry.source.githubUrl})`);
    lines.push(`- Extraction: ${entry.source.extraction}; ${entry.source.locator}`);
    lines.push("");
    lines.push("```text");
    lines.push(entry.renderedPrompt);
    lines.push("```");
    lines.push("");
  }
  fs.writeFileSync(path.join(batchDir, "deferred-reference-edit.md"), `${lines.join("\n")}\n`, "utf8");
}

function refreshDerivedFiles(batchDir, manifest) {
  manifest.deferredReferenceEditCount = manifest.entries
    .filter((entry) => entry.status === "deferred-reference-edit").length;
  writeManifests(batchDir, manifest);
  writeDeferred(
    batchDir,
    manifest.entries.filter((entry) => entry.status === "deferred-reference-edit"),
  );
}

function appendLog(batchDir, event) {
  fs.appendFileSync(path.join(batchDir, "run-log.jsonl"), `${JSON.stringify(event)}\n`, "utf8");
}

function loadManifest(batchDir) {
  return readJson(path.join(batchDir, "manifest.json"));
}

function importHost(args) {
  const batchDir = path.resolve(args["batch-dir"] || DEFAULT_BATCH_DIR);
  const marker = args.marker ? path.resolve(args.marker) : "";
  if (!marker || !fs.existsSync(marker)) {
    console.error("error: --marker FILE is required and must exist");
    process.exit(2);
  }
  const limit = args.limit ? Number(args.limit) : Infinity;
  const markerMtime = fs.statSync(marker).mtimeMs;
  const generatedRoot = path.join(os.homedir(), ".codex", "generated_images");
  const files = [];
  collectFiles(generatedRoot, files);
  const newImages = files
    .filter((file) => /\.png$/i.test(file))
    .map((file) => ({ file, mtime: fs.statSync(file).mtimeMs }))
    .filter((item) => item.mtime > markerMtime)
    .sort((a, b) => a.mtime - b.mtime)
    .slice(0, limit);
  const manifest = loadManifest(batchDir);
  const pending = manifest.entries.filter((entry) => entry.status === "pending").slice(0, newImages.length);
  if (pending.length !== newImages.length) {
    console.error(`error: pending entries ${pending.length} does not match new images ${newImages.length}`);
    process.exit(1);
  }
  pending.forEach((entry, index) => {
    const outPath = path.join(batchDir, entry.outputImage);
    mkdirp(path.dirname(outPath));
    fs.copyFileSync(newImages[index].file, outPath);
    entry.status = "generated-host";
    entry.backend = "codex-image_gen";
    entry.generatedAt = new Date().toISOString();
    entry.hostSourceImage = newImages[index].file;
    appendLog(batchDir, {
      ts: entry.generatedAt,
      event: "generated-host",
      id: entry.id,
      image: entry.outputImage,
      sourceImage: newImages[index].file,
    });
  });
  writeManifests(batchDir, manifest);
  console.log(JSON.stringify({ batchDir, imported: pending.length }, null, 2));
}

function collectFiles(dir, out) {
  if (!fs.existsSync(dir)) return;
  for (const name of fs.readdirSync(dir)) {
    const full = path.join(dir, name);
    const stat = fs.statSync(full);
    if (stat.isDirectory()) collectFiles(full, out);
    else out.push(full);
  }
}

function stats(args) {
  const batchDir = path.resolve(args["batch-dir"] || DEFAULT_BATCH_DIR);
  const manifest = loadManifest(batchDir);
  const counts = {};
  for (const entry of manifest.entries) {
    counts[entry.status] = (counts[entry.status] || 0) + 1;
  }
  console.log(JSON.stringify({
    batchDir,
    total: manifest.entries.length,
    sourceFileCount: manifest.sourceFileCount,
    rawPromptCount: manifest.rawPromptCount,
    duplicateCount: manifest.duplicateCount,
    fetchErrorCount: manifest.fetchErrorCount,
    counts,
  }, null, 2));
}

function nextPrompts(args) {
  const batchDir = path.resolve(args["batch-dir"] || DEFAULT_BATCH_DIR);
  const limit = args.limit ? Number(args.limit) : 10;
  const manifest = loadManifest(batchDir);
  const entries = manifest.entries
    .filter((entry) => entry.status === "pending")
    .slice(0, limit);
  for (const entry of entries) {
    console.log(JSON.stringify({
      id: entry.id,
      promptFile: entry.promptFile,
      outputImage: entry.outputImage,
      repo: entry.source.repo,
      sourcePath: entry.source.path,
      githubUrl: entry.source.githubUrl,
      locator: entry.source.locator,
      renderedPrompt: entry.renderedPrompt,
    }));
  }
}

function markEntry(args) {
  const batchDir = path.resolve(args["batch-dir"] || DEFAULT_BATCH_DIR);
  const id = args.id;
  const status = args.status;
  const reason = args.reason || "";
  if (!id || !status) {
    console.error("error: --id and --status are required");
    process.exit(2);
  }
  const manifest = loadManifest(batchDir);
  const entry = manifest.entries.find((item) => item.id === id || item.id.startsWith(id));
  if (!entry) {
    console.error(`error: no entry matches id ${id}`);
    process.exit(1);
  }
  entry.status = status;
  if (status === "pending") {
    entry.deferReason = "";
    entry.error = "";
  } else if (status === "deferred-reference-edit") {
    entry.deferReason = reason || entry.deferReason || "manual deferred reference/edit prompt";
    entry.outputImage = "";
  } else if (status.startsWith("skipped") || status === "failed") {
    entry.error = reason || entry.error;
    entry.outputImage = "";
  }
  const ts = new Date().toISOString();
  appendLog(batchDir, {
    ts,
    event: "mark",
    id: entry.id,
    status,
    reason,
  });
  refreshDerivedFiles(batchDir, manifest);
  console.log(JSON.stringify({
    batchDir,
    id: entry.id,
    status: entry.status,
    reason: reason || entry.deferReason || entry.error,
  }, null, 2));
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const command = args._[0];
  if (!command || command === "help" || command === "--help") {
    usage();
    return;
  }
  if (command === "prepare") await prepare(args);
  else if (command === "import-host") importHost(args);
  else if (command === "next") nextPrompts(args);
  else if (command === "mark") markEntry(args);
  else if (command === "stats") stats(args);
  else {
    console.error(`unknown command: ${command}`);
    usage();
    process.exit(2);
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
