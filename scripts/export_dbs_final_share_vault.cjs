#!/usr/bin/env node

const fs = require("fs");
const os = require("os");
const path = require("path");
const { execFileSync } = require("child_process");

const ROOT = path.resolve(__dirname, "..");
const DESKTOP = path.join(os.homedir(), "Desktop");
const VAULT_NAME = "dbs最终最全知识库";
const VAULT_DIR = path.join(DESKTOP, VAULT_NAME);
const ZIP_PATH = path.join(DESKTOP, `${VAULT_NAME}.zip`);
const BACKUP_DIR = path.join(DESKTOP, "dbs导出旧版备份");

const copied = {
  files: 0,
  sanitizedFiles: 0,
  binaryFiles: 0,
};

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function exists(rel) {
  return fs.existsSync(path.join(ROOT, rel));
}

function timestamp() {
  return new Date().toISOString().replace(/[-:]/g, "").replace(/\..+$/, "");
}

function backupIfExists(target) {
  if (!fs.existsSync(target)) return;
  ensureDir(BACKUP_DIR);
  const backup = path.join(BACKUP_DIR, `${timestamp()}-${path.basename(target)}`);
  fs.renameSync(target, backup);
  console.log(`Backed up existing ${target} -> ${backup}`);
}

function isTextPath(file) {
  return /\.(md|txt|json|csv|canvas|css|js|html|yml|yaml)$/i.test(file);
}

function sanitizeText(text) {
  return text
    .replaceAll(`${ROOT}/`, "")
    .replaceAll(ROOT, ".")
    .replace(/\/Users\/fangyuan\/Library\/Containers\/DE495637-A529-42F3-BD0D-DA1B0396B239\/Data\/Documents\/[^"',\n\r|`]+/g, "原始得到大脑音频（未随分享包提供）")
    .replace(/\/Users\/fangyuan\/Library\/Containers\/com\.tencent\.xinWeChat\/Data\/Documents\/xwechat_files\/[^"',\n\r|`]+/g, "原始微信缓存路径（未随分享包提供）")
    .replace(/\/Users\/fangyuan\/Desktop\/dbs终极录音整理\/([^"',\n\r|`]+)/g, "$1（原始音频未随分享包提供）")
    .replace(/\/Users\/fangyuan\/Desktop\/[^"',\n\r|`]+/g, "本机桌面路径（未随分享包提供）")
    .replace(/\/Users\/fangyuan\/Library\/[^"',\n\r|`]+/g, "本机缓存路径（未随分享包提供）")
    .replace(/\/Users\/fangyuan\/Documents\/New project\/?/g, "");
}

function copyBinaryAbs(src, dest) {
  ensureDir(path.dirname(dest));
  fs.copyFileSync(src, dest);
  copied.files += 1;
  copied.binaryFiles += 1;
}

function copyTextAbs(src, dest) {
  ensureDir(path.dirname(dest));
  fs.writeFileSync(dest, sanitizeText(fs.readFileSync(src, "utf8")), "utf8");
  copied.files += 1;
  copied.sanitizedFiles += 1;
}

function copyFile(rel, destRel = rel, options = {}) {
  const src = path.join(ROOT, rel);
  const dest = path.join(VAULT_DIR, destRel);
  if (!fs.existsSync(src)) {
    if (options.optional) return;
    throw new Error(`Missing source file: ${src}`);
  }
  if (options.sanitize ?? isTextPath(src)) copyTextAbs(src, dest);
  else copyBinaryAbs(src, dest);
}

function shouldSkipCommon(entryName) {
  return entryName === ".DS_Store" || entryName === "__MACOSX";
}

function copyDir(rel, destRel = rel, options = {}) {
  const srcRoot = path.join(ROOT, rel);
  if (!fs.existsSync(srcRoot)) {
    if (options.optional) return;
    throw new Error(`Missing source dir: ${srcRoot}`);
  }
  const destRoot = path.join(VAULT_DIR, destRel);
  const skip = options.skip || (() => false);

  function walk(srcDir) {
    for (const entry of fs.readdirSync(srcDir, { withFileTypes: true })) {
      if (shouldSkipCommon(entry.name)) continue;
      const src = path.join(srcDir, entry.name);
      const sourceRelFromRoot = path.relative(ROOT, src).replaceAll(path.sep, "/");
      const sourceRelFromBase = path.relative(srcRoot, src).replaceAll(path.sep, "/");
      if (skip(sourceRelFromRoot, sourceRelFromBase, entry)) continue;
      const dest = path.join(destRoot, sourceRelFromBase);
      if (entry.isDirectory()) {
        walk(src);
      } else if (entry.isFile()) {
        if (options.sanitize ?? isTextPath(src)) copyTextAbs(src, dest);
        else copyBinaryAbs(src, dest);
      }
    }
  }

  walk(srcRoot);
}

function writeText(rel, text) {
  const dest = path.join(VAULT_DIR, rel);
  ensureDir(path.dirname(dest));
  fs.writeFileSync(dest, text, "utf8");
  copied.files += 1;
  copied.sanitizedFiles += 1;
}

function copyTranscriptDir(rel) {
  copyDir(rel, rel, {
    sanitize: true,
    skip: (_rootRel, baseRel, entry) => {
      const parts = baseRel.split("/");
      if (entry.isDirectory() && ["chunks", "chunk-json", "source-cache"].includes(entry.name)) return true;
      if (parts.includes("chunks") || parts.includes("chunk-json") || parts.includes("source-cache")) return true;
      if (entry.isFile()) return !/\.(md|txt|json|csv)$/i.test(entry.name);
      return false;
    },
  });
}

function copyVideoCourseStatus() {
  const rel = "outputs/elevenlabs/video-course-pdf-20260426";
  copyDir(rel, rel, {
    sanitize: true,
    skip: (_rootRel, baseRel, entry) => {
      const parts = baseRel.split("/");
      if (entry.isDirectory() && ["audio", "frames"].includes(entry.name)) return true;
      if (parts.includes("audio") || parts.includes("frames")) return true;
      if (entry.isFile()) return !/\.(md|csv|json|txt)$/i.test(entry.name);
      return false;
    },
  });
}

function writeObsidianConfig() {
  copyDir(".obsidian/themes/ITS Theme", ".obsidian/themes/ITS Theme", { sanitize: false });
  copyFile(".obsidian/snippets/隐藏技术文件.css", ".obsidian/snippets/隐藏技术文件.css");
  writeText(".obsidian/app.json", `${JSON.stringify({
    alwaysUpdateLinks: true,
    attachmentFolderPath: "附件",
    newFileLocation: "folder",
    newFileFolderPath: "每日",
    userIgnoreFilters: [
      "scripts/",
      "tools/",
      "temp_images/",
      ".trash/",
      ".DS_Store",
    ],
    promptDelete: false,
  }, null, 2)}\n`);
  writeText(".obsidian/appearance.json", `${JSON.stringify({
    enabledCssSnippets: ["隐藏技术文件"],
    theme: "obsidian",
    cssTheme: "ITS Theme",
    accentColor: "",
    translucency: false,
  }, null, 2)}\n`);
  writeText(".obsidian/core-plugins.json", `${JSON.stringify({
    "file-explorer": true,
    "global-search": true,
    "switcher": true,
    "graph": true,
    "backlink": true,
    "outgoing-link": true,
    "tag-pane": true,
    "page-preview": true,
    "daily-notes": false,
    "templates": false,
    "note-composer": true,
    "command-palette": true,
    "slash-command": false,
    "editor-status": false,
    "markdown-importer": false,
    "zk-prefixer": false,
    "random-note": false,
    "outline": true,
    "word-count": false,
    "slides": false,
    "audio-recorder": false,
    "workspaces": false,
    "file-recovery": true,
    "publish": false,
    "sync": false,
    "canvas": true,
    "footnotes": false,
    "properties": true,
    "bookmarks": true,
    "bases": false,
    "webviewer": false,
  }, null, 2)}\n`);
  writeText(".obsidian/community-plugins.json", "[]\n");
  writeText(".obsidian/canvas.json", `${JSON.stringify({
    snapToObjects: true,
    snapToGrid: true,
  }, null, 2)}\n`);
  writeText(".obsidian/bookmarks.json", `${JSON.stringify({
    items: [
      {
        type: "file",
        ctime: Date.now(),
        path: "入口.md",
        title: "入口",
      },
      {
        type: "file",
        ctime: Date.now(),
        path: "知识库/dontbesilent.md",
        title: "dontbesilent 最终入口",
      },
      {
        type: "file",
        ctime: Date.now(),
        path: "主题/dontbesilent/DBS612-614查漏补缺索引.md",
        title: "DBS612-614 查漏补缺索引",
      },
    ],
  }, null, 2)}\n`);
  writeText(".obsidian/graph.json", `${JSON.stringify({
    "collapse-filter": true,
    search: "path:\"主题/dontbesilent\" OR path:\"知识库/dontbesilent\" OR path:\"原始资料/dontbesilent杭州线下课PPT\" OR path:\"outputs/elevenlabs/transcripts\"",
    showTags: false,
    showAttachments: true,
    hideUnresolved: false,
    showOrphans: false,
    "collapse-color-groups": false,
    colorGroups: [
      { query: "path:\"主题/dontbesilent/DBS612-614查漏补缺\"", color: { a: 1, rgb: 14701138 } },
      { query: "path:\"主题/dontbesilent/DBS原子补丁\"", color: { a: 1, rgb: 16750848 } },
      { query: "path:\"附件/dontbesilent杭州线下课PPT\"", color: { a: 1, rgb: 6724095 } },
    ],
    "collapse-display": false,
    showArrow: false,
    textFadeMultiplier: 0,
    nodeSizeMultiplier: 1,
    lineSizeMultiplier: 1,
    "collapse-forces": false,
    centerStrength: 0.5,
    repelStrength: 10,
    linkStrength: 1,
    linkDistance: 250,
    scale: 0.4,
    close: false,
  }, null, 2)}\n`);
  writeText(".obsidian/workspace.json", `${JSON.stringify({
    main: {
      id: "main",
      type: "split",
      children: [
        {
          id: "main-tabs",
          type: "tabs",
          children: [
            {
              id: "entry",
              type: "leaf",
              state: {
                type: "markdown",
                state: {
                  file: "入口.md",
                  mode: "source",
                  source: false,
                },
                icon: "lucide-file",
                title: "入口",
              },
            },
            {
              id: "canvas",
              type: "leaf",
              state: {
                type: "canvas",
                state: {
                  file: "主题/dontbesilent/dontbesilent.canvas",
                },
                icon: "lucide-layout-dashboard",
                title: "dontbesilent",
              },
            },
          ],
          currentTab: 0,
        },
      ],
      direction: "vertical",
    },
    left: {
      id: "left",
      type: "split",
      children: [
        {
          id: "left-tabs",
          type: "tabs",
          children: [
            {
              id: "file-explorer",
              type: "leaf",
              state: {
                type: "file-explorer",
                state: {
                  sortOrder: "alphabetical",
                  autoReveal: true,
                },
                icon: "lucide-folder-closed",
                title: "文件列表",
              },
            },
            {
              id: "search",
              type: "leaf",
              state: {
                type: "search",
                state: {
                  query: "DBS612",
                  matchingCase: false,
                  explainSearch: false,
                  collapseAll: false,
                  extraContext: false,
                  sortOrder: "alphabetical",
                },
                icon: "lucide-search",
                title: "搜索",
              },
            },
            {
              id: "bookmarks",
              type: "leaf",
              state: {
                type: "bookmarks",
                state: {},
                icon: "lucide-bookmark",
                title: "书签",
              },
            },
          ],
          currentTab: 0,
        },
      ],
      direction: "horizontal",
      width: 300,
    },
    right: {
      id: "right",
      type: "split",
      children: [
        {
          id: "right-tabs",
          type: "tabs",
          children: [
            {
              id: "backlinks",
              type: "leaf",
              state: {
                type: "backlink",
                state: {
                  file: "入口.md",
                  collapseAll: false,
                  extraContext: false,
                  sortOrder: "alphabetical",
                  showSearch: false,
                  searchQuery: "",
                  backlinkCollapsed: false,
                  unlinkedCollapsed: true,
                },
                icon: "links-coming-in",
                title: "入口 的反向链接列表",
              },
            },
            {
              id: "tags",
              type: "leaf",
              state: {
                type: "tag",
                state: {
                  sortOrder: "frequency",
                  useHierarchy: true,
                  showSearch: false,
                  searchQuery: "",
                },
                icon: "lucide-tags",
                title: "标签",
              },
            },
          ],
          currentTab: 0,
        },
      ],
      direction: "horizontal",
      width: 320,
      collapsed: true,
    },
    "left-ribbon": {
      hiddenItems: {},
    },
    active: "entry",
    lastOpenFiles: [
      "知识库/dontbesilent.md",
      "主题/dontbesilent/全量知识点索引.md",
      "主题/dontbesilent/DBS612-614查漏补缺索引.md",
      "主题/dontbesilent/问题库.md",
      "主题/dontbesilent/dontbesilent.canvas",
      "outputs/elevenlabs/transcripts/dbs612-614-20260620/READABLE_TRANSCRIPT.md",
      "outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/READABLE_TRANSCRIPT.md",
    ],
  }, null, 2)}\n`);
}

function writeEntryFiles() {
  writeText("入口.md", `# dbs最终最全知识库

这是一个可直接用 Obsidian 打开的分享版知识库。它以 dontbesilent 最终库为主入口，合并了 4.24-4.26 DBS 线下课、6.12-6.14 得到大脑录音补充、PPT 证据截图、ElevenLabs 带时间戳转写和 Canvas 图谱。

## 从这里开始

- [[知识库/dontbesilent|dontbesilent 最终入口]]
- [[主题/dontbesilent/全量知识点索引|全量知识点索引]]
- [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]
- [[主题/dontbesilent/DBS612-614查漏补缺索引|DBS612-614 查漏补缺索引]]
- [[主题/dontbesilent/问题库|问题库]]
- [[主题/dontbesilent/来源索引|来源索引]]
- [[主题/dontbesilent/dontbesilent.canvas|dontbesilent Canvas]]
- [[outputs/dbs612-614-obsidian-vault/dbs612-614/入口|DBS612-614 独立 vault 入口]]

## 安装方式

1. 解压 \`${VAULT_NAME}.zip\`。
2. 在 Obsidian 里选择“打开本地仓库”。
3. 选择解压后的 \`${VAULT_NAME}\` 文件夹。

## 包含内容

- Markdown 知识点、问题节点、索引和课程结构。
- 393 张 PPT 本地 PNG 截图，以及原始 PPTX 本地副本。
- 4.24-4.26 DBS 线下课和 6.12-6.14 得到大脑录音的 ElevenLabs 可读转写、全文转写和分日转写。
- 14 节 AI 工具课 PDF。
- 分享版 .obsidian 配置、主题和默认工作区。

## 未包含内容

- ElevenLabs API key、任何 .env 文件、本机数据库和运行脚本。
- 原始 MP3 音频、切片 MP3、chunk-json 大体积中间文件。
- 本机缓存路径、微信缓存路径和得到大脑容器路径已清理为说明文字。
`);

  writeText("README_导入说明.md", `# dbs最终最全知识库导入说明

解压后，用 Obsidian 打开本文件所在的 \`${VAULT_NAME}\` 文件夹即可。建议先打开 [[入口]]。

如果 Obsidian 提示是否信任本地仓库，只需要阅读 Markdown、Canvas、PDF 和图片时，可以保持默认安全设置；分享包没有 API key、没有 .env、没有运行脚本。
`);
}

function buildVault() {
  backupIfExists(VAULT_DIR);
  backupIfExists(ZIP_PATH);
  ensureDir(VAULT_DIR);

  copyFile("知识库/dontbesilent.md");
  copyDir("主题/dontbesilent");
  copyDir("附件/dontbesilent杭州线下课PPT", "附件/dontbesilent杭州线下课PPT", {
    sanitize: false,
    skip: (_rootRel, _baseRel, entry) => entry.isFile() && !/\.png$/i.test(entry.name),
  });

  copyDir("原始资料/dontbesilent杭州线下课PPT", "原始资料/dontbesilent杭州线下课PPT", {
    skip: (_rootRel, _baseRel, entry) => entry.isFile() && !/\.(md|json|pptx)$/i.test(entry.name),
  });
  copyDir("原始资料/don哥4.24");
  copyDir("原始资料/dbs线下课4.24-4.26");
  copyDir("课程PDF/AI工具课14节", "课程PDF/AI工具课14节", {
    sanitize: false,
  });

  copyTranscriptDir("outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426");
  copyTranscriptDir("outputs/elevenlabs/transcripts/dbs612-614-20260620");
  copyTranscriptDir("outputs/elevenlabs/transcripts/20260425-course-stt");
  copyTranscriptDir("outputs/elevenlabs/transcripts/20260426-ai-agent-course");
  copyTranscriptDir("outputs/elevenlabs/transcripts/20260426-claude-code-agent-deep-dive");
  copyVideoCourseStatus();

  copyDir("outputs/dbs612-614-obsidian-vault/dbs612-614", "outputs/dbs612-614-obsidian-vault/dbs612-614");
  copyFile("outputs/dbs612-614-obsidian-vault/build_manifest.json");
  copyFile("outputs/dbs612-614-obsidian-vault/knowledge_graph.json");
  copyDir("outputs/dontbesilent_final_kb", "outputs/dontbesilent_final_kb");

  writeEntryFiles();
  writeObsidianConfig();

  return VAULT_DIR;
}

function zipVault() {
  execFileSync("/usr/bin/bsdtar", ["-a", "-cf", ZIP_PATH, VAULT_NAME], {
    cwd: DESKTOP,
    stdio: "inherit",
  });
}

function verifyVault() {
  const required = [
    "入口.md",
    "知识库/dontbesilent.md",
    "主题/dontbesilent/DBS612-614查漏补缺索引.md",
    "主题/dontbesilent/dontbesilent.canvas",
    "附件/dontbesilent杭州线下课PPT/slide-001.png",
    "附件/dontbesilent杭州线下课PPT/slide-393.png",
    "outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/READABLE_TRANSCRIPT.md",
    "outputs/elevenlabs/transcripts/dbs612-614-20260620/READABLE_TRANSCRIPT.md",
    "outputs/elevenlabs/transcripts/20260426-ai-agent-course/READABLE_TRANSCRIPT.md",
    "outputs/elevenlabs/transcripts/20260426-claude-code-agent-deep-dive/READABLE_TRANSCRIPT.md",
    "课程PDF/AI工具课14节/索引.md",
    ".obsidian/workspace.json",
    ".obsidian/themes/ITS Theme/theme.css",
  ];
  const missing = required.filter((rel) => !fs.existsSync(path.join(VAULT_DIR, rel)));
  if (missing.length) throw new Error(`Missing required export files:\n${missing.join("\n")}`);

  const sensitiveHits = [];
  const textExt = /\.(md|txt|json|csv|canvas)$/i;
  function walk(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(p);
      else if (entry.isFile() && textExt.test(entry.name)) {
        const rel = path.relative(VAULT_DIR, p).replaceAll(path.sep, "/");
        const text = fs.readFileSync(p, "utf8");
        if (/ELEVENLABS_API_KEY|api[_-]?key\s*=|sk_[A-Za-z0-9]/i.test(text)) sensitiveHits.push(rel);
      }
    }
  }
  walk(VAULT_DIR);
  if (sensitiveHits.length) throw new Error(`Potential secret text found:\n${sensitiveHits.join("\n")}`);
}

function main() {
  buildVault();
  verifyVault();
  zipVault();
  const fileCount = Number(execFileSync("/usr/bin/find", [VAULT_DIR, "-type", "f"], { encoding: "utf8" }).trim().split(/\n/).filter(Boolean).length);
  const vaultSize = execFileSync("/usr/bin/du", ["-sh", VAULT_DIR], { encoding: "utf8" }).trim().split(/\s+/)[0];
  const zipSize = execFileSync("/usr/bin/du", ["-sh", ZIP_PATH], { encoding: "utf8" }).trim().split(/\s+/)[0];
  console.log(JSON.stringify({
    vaultDir: VAULT_DIR,
    zipPath: ZIP_PATH,
    fileCount,
    vaultSize,
    zipSize,
    copied,
  }, null, 2));
}

main();
