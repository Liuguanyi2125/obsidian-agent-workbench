#!/usr/bin/env node

const fs = require("fs");
const os = require("os");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const EXPORTS_DIR = path.join(os.tmpdir(), "dontbesilent-obsidian-exports");
const EXPORT_NAME = "dontbesilent";
const DATE = "2026-04-28";
const SELECTED_SKILLS = [
  "dbs",
  "dbs-action",
  "dbs-agent-migration",
  "dbs-ai-check",
  "dbs-benchmark",
  "dbs-chatroom",
  "dbs-chatroom-austrian",
  "dbs-content",
  "dbs-deconstruct",
  "dbs-diagnosis",
  "dbs-hook",
  "dbs-interactive-learning",
  "dbs-slowisfast",
  "dbs-xhs-title",
  "不沉默文风",
  "五步写作法",
  "交互式学习系统",
  "会话封存",
  "公众号商业洞察",
  "口播逻辑链大纲",
  "商业本体论分析",
  "小红书敏感词检查",
  "小红书标题重构",
  "少授权模式",
  "微信支付元器",
  "思考架构师",
  "抄袭分析申诉",
  "提示词迭代工坊",
  "数据权威索引",
  "文件结构化方法论",
  "无幻觉追问",
  "杂志封面生图",
  "爆款开头",
  "爆款开头军火库",
  "爆款标题",
  "爆款标题军火库",
  "爆款选题卡片",
  "第一性原理",
  "维特根斯坦文风",
  "芒格认知顾问",
  "观点生成",
  "进度更新模式",
  "阳人青文风",
  "陈浪浪封面标题",
];

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function uniqueDir(baseDir, name) {
  ensureDir(baseDir);
  let candidate = path.join(baseDir, name);
  let index = 1;
  while (fs.existsSync(candidate)) {
    candidate = path.join(baseDir, `${name}-${index}`);
    index += 1;
  }
  return candidate;
}

function copyFile(srcRel, destRel = srcRel) {
  const src = path.join(ROOT, srcRel);
  const dest = path.join(VAULT_DIR, destRel);
  ensureDir(path.dirname(dest));
  fs.copyFileSync(src, dest);
}

function copyDir(srcRel, destRel = srcRel, options = {}) {
  const srcRoot = path.join(ROOT, srcRel);
  if (!fs.existsSync(srcRoot)) return;
  const destRoot = path.join(VAULT_DIR, destRel);
  const shouldSkip = options.skip || (() => false);
  for (const entry of fs.readdirSync(srcRoot, { withFileTypes: true })) {
    const src = path.join(srcRoot, entry.name);
    const rel = path.relative(ROOT, src).replaceAll(path.sep, "/");
    if (shouldSkip(rel, entry)) continue;
    const dest = path.join(destRoot, entry.name);
    if (entry.isDirectory()) {
      copyDir(rel, path.relative(VAULT_DIR, dest).replaceAll(path.sep, "/"), options);
    } else if (entry.isFile()) {
      ensureDir(path.dirname(dest));
      fs.copyFileSync(src, dest);
    }
  }
}

function copySelectedFiles(srcDirRel, files) {
  for (const file of files) {
    copyFile(path.posix.join(srcDirRel, file));
  }
}

function writeText(relPath, content) {
  const target = path.join(VAULT_DIR, relPath);
  ensureDir(path.dirname(target));
  fs.writeFileSync(target, content, "utf8");
}

function readText(relPath) {
  return fs.readFileSync(path.join(VAULT_DIR, relPath), "utf8");
}

function rewriteTextFile(relPath, transform) {
  const filePath = path.join(VAULT_DIR, relPath);
  if (!fs.existsSync(filePath)) return;
  fs.writeFileSync(filePath, transform(fs.readFileSync(filePath, "utf8")), "utf8");
}

function walk(dir, files = []) {
  if (!fs.existsSync(dir)) return files;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(p, files);
    else if (entry.isFile()) files.push(p);
  }
  return files;
}

function sanitizeText(text) {
  return text
    .replaceAll(`${ROOT}/`, "")
    .replace(/\[\[don哥4\.24\]\]/g, "[[知识库/dontbesilent|dontbesilent]]")
    .replace(/\[\[项目\/don哥4\.24\|don哥4\.24\]\]/g, "[[知识库/dontbesilent|dontbesilent]]")
    .replace(/\[\[outputs\/dbs_offline_course_knowledge_network\/knowledge_graph\.json\|知识网络 JSON\]\]/g, "知识网络 JSON（未随导出包提供）")
    .replace(/\[\[(附件\/dontbesilent杭州线下课PPT\/slide-\d{3}\.png)\|截图\]\]/g, "[[$1]]")
    .replace(/\[\[主题\/dbs线下课4\.24-4\.26\/[^\]]+\|([^\]]+)\]\]/g, "$1")
    .replace(/\[\[项目\/dbs线下课4\.24-4\.26入库项目\|([^\]]+)\]\]/g, "$1")
    .replace(/\[\[知识库\/dbs线下课4\.24-4\.26\|([^\]]+)\]\]/g, "$1")
    .replaceAll("/Users/fangyuan/Desktop/dbs终极录音整理/dbs第一天完整录音.mp3", "dbs第一天完整录音.mp3")
    .replaceAll("/Users/fangyuan/Desktop/dbs终极录音整理/dbs第二天完整录音.mp3", "dbs第二天完整录音.mp3")
    .replaceAll("/Users/fangyuan/Desktop/dbs终极录音整理/dbs第三天完整录音.mp3", "dbs第三天完整录音.mp3")
    .replace(/\/Users\/fangyuan\/Library\/Containers\/com\.tencent\.xinWeChat\/Data\/Documents\/xwechat_files\/[^\s"']+/g, "原始 PPT 微信缓存路径已省略")
    .replace(/\/Users\/fangyuan\/Library\/[^\n"',，。]+/g, "本机缓存路径已省略")
    .replace(/\/Users\/fangyuan\/Desktop\/[^\n"',，。]+/g, "本机桌面路径已省略");
}

const EXPORT_ROOT = uniqueDir(EXPORTS_DIR, `dontbesilent-obsidian-${DATE}`);
const VAULT_DIR = path.join(EXPORT_ROOT, EXPORT_NAME);
ensureDir(VAULT_DIR);

copyFile("知识库/dontbesilent.md");
copyDir("主题/dontbesilent");
copyDir("附件/dontbesilent杭州线下课PPT", "附件/dontbesilent杭州线下课PPT", {
  skip: (rel) => !rel.endsWith(".png"),
});

copyFile("原始资料/dontbesilent杭州线下课PPT/课件全文.md");
copyFile("原始资料/dontbesilent杭州线下课PPT/课件页码索引.md");
copyFile("原始资料/dontbesilent杭州线下课PPT/slides.json");
copyDir("原始资料/don哥4.24");
copyDir("原始资料/dbs线下课4.24-4.26");

copyDir("课程PDF/AI工具课14节");

for (const skillName of SELECTED_SKILLS) {
  copyDir(`skills/${skillName}`, `skills/${skillName}`, {
    skip: (rel, entry) => entry.name === ".DS_Store",
  });
}

writeText("入口.md", `# dontbesilent

这是一个可直接用 Obsidian 打开的 dontbesilent 知识库导出包。

## 从这里开始

- [[知识库/dontbesilent|dontbesilent 稳定入口]]
- [[主题/dontbesilent/全量知识点索引|全量知识点索引]]
- [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]
- [[主题/dontbesilent/问题库|问题库]]
- [[主题/dontbesilent/来源索引|来源索引]]
- [[原始资料/dontbesilent杭州线下课PPT/课件页码索引|PPT 课件页码索引]]
- [[skills/README_安装说明|dontbesilent Skills 安装说明]]

## 导入方式

1. 解压这个 zip。
2. 在 Obsidian 里选择“打开本地仓库”。
3. 选择解压后的 \`dontbesilent\` 文件夹。

## 导出说明

- 本包只包含 Markdown、PNG 截图、PDF 和转写文本。
- PPT 原文件、MP3 原始录音、项目脚本和本机系统配置没有放进导出包。
- PPT 证据采用本地 PNG 位图截图，不能还原为可编辑 PPT 元件。
- \`skills/\` 只包含导出时指定的 dontbesilent skill 文档，不包含本机运行时桥接目录、备份目录或私有配置。
`);

writeText("README_导入说明.md", `# dontbesilent Obsidian 导入说明

解压后，用 Obsidian 打开本文件所在的 \`dontbesilent\` 文件夹即可。

建议先打开 [[入口]]，再进入 [[知识库/dontbesilent|dontbesilent 稳定入口]]。

本导出包已排除原 PPT、原始 MP3、工作台脚本和本机私有路径，只保留阅读需要的笔记、截图、PDF、转写文本和指定的 dontbesilent skill 文档。

如果要使用 skill，请打开 [[skills/README_安装说明|Skills 安装说明]]。
`);

writeText("skills/README_安装说明.md", `# dontbesilent Skills 安装说明

本目录包含导出时指定的 ${SELECTED_SKILLS.length} 个 dontbesilent skill 文档。每个 skill 是一个文件夹，核心文件是 \`SKILL.md\`；部分 skill 还带有 \`references/original-prompt.md\` 或少量配置文件。

## 安装到 Codex

把需要的 skill 文件夹复制到：

\`\`\`text
~/.codex/skills/
\`\`\`

复制后重启 Codex，或重新打开会话，让客户端重新加载 skill。

## 安装到 Claude

把需要的 skill 文件夹复制到：

\`\`\`text
~/.claude/skills/
\`\`\`

复制后重启 Claude Code，或重新打开会话。

## 全量复制命令

如果熟悉终端，可以在解压后的 \`dontbesilent\` 文件夹里运行：

\`\`\`bash
mkdir -p ~/.codex/skills ~/.claude/skills
for d in skills/*/; do cp -R "$d" ~/.codex/skills/; done
for d in skills/*/; do cp -R "$d" ~/.claude/skills/; done
\`\`\`

如果只想装其中几个，就只复制对应的文件夹。

## 使用方式

安装后，可以用 skill 名称或触发词调用，例如：

- \`/dbs\`：dontbesilent 商业工具箱入口。
- \`/dbs-hook\`：短视频开头优化。
- \`/dbs-xhs-title\`：小红书标题公式。
- \`/dbs-diagnosis\`：商业模式诊断。
- \`爆款开头\`、\`爆款标题\`、\`观点生成\`、\`不沉默文风\`：直接按名称触发。

## 隐私说明

本导出包只包含 skill 文档和少量随 skill 使用的 reference，不包含本机运行时桥接目录、API Key、token、备份目录、私有配置或用户个人路径。

## Skill 清单

${SELECTED_SKILLS.map((name) => `- \`${name}\``).join("\n")}
`);

rewriteTextFile("主题/dontbesilent/来源索引.md", (text) => text
  .replace(
    "- [[原始资料/dontbesilent杭州线下课PPT/dontbesilent 4月杭州线下课 PPT_方源.pptx|PPT 原文件本地副本]]：仅保存在本地仓库，用于追溯来源。",
    "- PPT 原文件本地副本：未放入本导出包；本包只保留 PNG 截图、课件文字索引和页码证据。",
  )
  .replace("最终版 dontbesilent 是唯一阅读入口；旧图谱已从 Obsidian 可见主目录移出，原始资料、转写目录和 PPT 课件只作为来源证据保留。", "最终版 dontbesilent 是唯一阅读入口；本导出包保留必要来源索引、转写文本、PDF 和 PPT 截图证据。")
);

for (const relPath of [
  "原始资料/dontbesilent杭州线下课PPT/课件页码索引.md",
  "原始资料/dontbesilent杭州线下课PPT/课件全文.md",
]) {
  rewriteTextFile(relPath, (text) => text.replace(
    /来源 PPT：\[\[原始资料\/dontbesilent杭州线下课PPT\/dontbesilent 4月杭州线下课 PPT_方源\.pptx\|dontbesilent 4月杭州线下课 PPT_方源\.pptx\]\]/,
    "来源 PPT：原文件未放入本导出包；本包只保留本地 PNG 截图和课件文字抽取。",
  ));
}

rewriteTextFile("原始资料/dontbesilent杭州线下课PPT/slides.json", (text) => {
  const data = JSON.parse(text);
  data.source = "PPT 原文件未放入本导出包；本包只保留 PNG 截图和课件文字抽取。";
  delete data.originalSource;
  return `${JSON.stringify(data, null, 2)}\n`;
});

writeText("原始资料/dbs线下课4.24-4.26/音频转写索引.md", `---
aliases:
  - dbs线下课4.24-4.26音频转写索引
tags:
  - 原始资料
  - dbs
  - 线下课
  - ElevenLabs
created: 2026-04-28
---

# dbs线下课4.24-4.26 音频转写索引

本页是导出包里的来源索引。原始 MP3 和完整转写全文没有放入导出包；最终知识已经并入 [[主题/dontbesilent/全量知识点索引|dontbesilent 全量知识点索引]] 和 [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]。

## 导出原则

- 知识点页保留必要的「精准原文」片段。
- 完整录音、完整转写、切片 JSON 和处理日志不随包提供。
- 朋友阅读时优先进入 [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]。

`);

writeText("原始资料/don哥4.24/音频转写索引.md", `---
aliases:
  - 音频转写索引
tags:
  - 原始资料
  - dontbesilent
  - don哥4-24
created: 2026-04-26
---

# 音频转写索引

本页是导出包里的来源索引。原始 MP3、完整转写全文和处理 JSON 没有放入导出包；最终知识已经整理进 [[知识库/dontbesilent|dontbesilent]]。

## 阅读入口

- [[主题/dontbesilent/全量知识点索引|全量知识点索引]]
- [[主题/dontbesilent/问题库|问题库]]
- [[主题/dontbesilent/来源索引|来源索引]]
- [[原始资料/don哥4.24/AI课提示词与Skill资料|AI课提示词与Skill资料]]
- [[原始资料/don哥4.24/线上录播课14节索引|线上录播课14节索引]]

## 导出原则

- 知识点页保留必要的课程原文片段。
- 原始录音、完整转写和处理日志不随包提供。
- 线上录播课的可见 PDF 入口保留在 [[课程PDF/AI工具课14节/索引|AI 工具课 14 节 PDF 索引]]。
`);

writeText("原始资料/don哥4.24/4.26-Agent工作台音频索引.md", `---
aliases:
  - 4.26-Agent工作台音频索引
tags:
  - 原始资料
  - dontbesilent
  - Agent
created: 2026-04-27
---

# 4.26 Agent 工作台音频索引

本页是导出包里的来源索引。完整转写未随包提供；相关知识已经整理进以下节点：

- [[主题/dontbesilent/Agent工作台与AI创作系统|Agent工作台与AI创作系统]]
- [[主题/dontbesilent/Agent工具边界|Agent工具边界]]
- [[主题/dontbesilent/Agent工作台与Skill桥接|Agent工作台与Skill桥接]]
- [[主题/dontbesilent/Agent Team聊天室|Agent Team聊天室]]
- [[主题/dontbesilent/AI创作流程-素材到发布|AI创作流程-素材到发布]]
- [[主题/dontbesilent/文风反推与语料工程|文风反推与语料工程]]
- [[主题/dontbesilent/提示词工程化迭代|提示词工程化迭代]]
`);

writeText("原始资料/don哥4.24/4.26-ClaudeCode与Agent深度解析音频索引.md", `---
aliases:
  - 4.26-ClaudeCode与Agent深度解析音频索引
tags:
  - 原始资料
  - dontbesilent
  - Agent
created: 2026-04-27
---

# 4.26 Claude Code 与 Agent 深度解析音频索引

本页是导出包里的来源索引。完整转写未随包提供；相关知识已经整理进以下节点：

- [[主题/dontbesilent/Claude Code与Agent工具深度解析|Claude Code与Agent工具深度解析]]
- [[主题/dontbesilent/Agent工作台与AI创作系统|Agent工作台与AI创作系统]]
- [[主题/dontbesilent/Agent工具边界|Agent工具边界]]
- [[主题/dontbesilent/Agent工作台与Skill桥接|Agent工作台与Skill桥接]]
- [[主题/dontbesilent/AI-上下文工程-Skill|AI-上下文工程-Skill]]
- [[主题/dontbesilent/提示词工程化迭代|提示词工程化迭代]]
`);

writeText("outputs/elevenlabs/transcripts/20260426-claude-code-agent-deep-dive/COURSE_NOTES.md", `# 课程笔记

完整转写资料未随本导出包提供。请阅读 [[主题/dontbesilent/Claude Code与Agent工具深度解析|Claude Code与Agent工具深度解析]]。
`);

writeText("outputs/elevenlabs/transcripts/20260426-claude-code-agent-deep-dive/QA_LIST.md", `# 问答清单

完整问答转写未随本导出包提供。请阅读 [[主题/dontbesilent/问题库|问题库]] 和 [[主题/dontbesilent/Claude Code与Agent工具深度解析|Claude Code与Agent工具深度解析]]。
`);

rewriteTextFile("主题/dontbesilent/来源索引.md", (text) => text.replace(
  "- [[outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/READABLE_TRANSCRIPT|DBS 线下课带时间戳可读转写]]",
  "- DBS 线下课带时间戳可读转写：未随导出包提供；最终知识点页已保留必要精准原文片段。",
));

rewriteTextFile("原始资料/don哥4.24/线上录播课14节索引.md", (text) => text.replace(
  "- 处理状态：[[outputs/elevenlabs/video-course-pdf-20260426/STATUS|AI 工具课 14 节 ElevenLabs 转写 PDF 状态]]",
  "- 处理状态：完整处理日志未随导出包提供；本包保留 [[课程PDF/AI工具课14节/索引|AI 工具课 14 节 PDF 索引]]。",
));

for (const file of walk(VAULT_DIR)) {
  if (!/\.(md|txt|json|canvas)$/i.test(file)) continue;
  fs.writeFileSync(file, sanitizeText(fs.readFileSync(file, "utf8")), "utf8");
}

console.log(VAULT_DIR);
