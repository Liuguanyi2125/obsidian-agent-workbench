#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const DATE = "2026-06-20";
const GRAPH_PATH = path.join(ROOT, "outputs/dbs612-614-obsidian-vault/knowledge_graph.json");
const SOURCE_VAULT = path.join(ROOT, "outputs/dbs612-614-obsidian-vault/dbs612-614");
const THEME_ROOT = path.join(ROOT, "主题/dontbesilent");
const SUPPLEMENT_DIR = path.join(THEME_ROOT, "DBS612-614查漏补缺");
const QUESTION_DIR = path.join(THEME_ROOT, "问题");
const MANIFEST_PATH = path.join(ROOT, "outputs/dontbesilent_final_kb/dbs612_614_supplement_manifest.json");

const SUPPLEMENT_INDEX_REL = "主题/dontbesilent/DBS612-614查漏补缺索引";
const SUPPLEMENT_TITLE = "DBS612-614查漏补缺索引";

const evidenceOverrides = {
  "DBS612-选题不变观点反转": [
    "## 来源证据",
    "",
    "> 来源：[[outputs/elevenlabs/transcripts/dbs612-614-20260620/days/01-dbs6.12上午-自媒体内容创作与AI基础概念分享-READABLE_TRANSCRIPT|dbs6.12 上午：反共识与 AI 基础概念 可读转写]]；约 `00:30:00`；类型：ElevenLabs 全文转写",
    ">",
    "> 选题仍然是 AI 有没有风险这一类公共题材，变化的是支持或反对的观点立场。",
  ].join("\n"),
  "DBS612-短视频竞争是细节问题": [
    "## 来源证据",
    "",
    "> 来源：[[outputs/elevenlabs/transcripts/dbs612-614-20260620/days/03-dbs6.12下午2-短视频操盘手AI短视频分享-READABLE_TRANSCRIPT|dbs6.12 下午 2：AI 结合短视频创作 可读转写]]；约 `00:31:02`；类型：ElevenLabs 全文转写",
    ">",
    "> AI 做短视频不是一键爆款，而是创作者真的理解短视频每一个细节后，把细节交给 AI 交互细化。",
  ].join("\n"),
  "DBS612-说话人标签只在切片内可靠": [
    "## 来源证据",
    "",
    "> 来源：[[outputs/elevenlabs/transcripts/dbs612-614-20260620/days/03-dbs6.12下午2-短视频操盘手AI短视频分享-READABLE_TRANSCRIPT|dbs6.12 下午 2：AI 结合短视频创作 可读转写]]；位置：文件说明；类型：ElevenLabs diarization 转写说明",
    ">",
    "> 可读转写文件头部说明：说话人标签来自 ElevenLabs diarization，长录音按 30 分钟切片处理，speaker 编号只在相邻片段内有参考价值。",
  ].join("\n"),
  "DBS612-Q-产品广告型内容要不要追泛流量": [
    "## 来源证据",
    "",
    "> 来源：[[outputs/elevenlabs/transcripts/dbs612-614-20260620/days/04-dbs6.12晚-线下商业与AI创业问答-READABLE_TRANSCRIPT|dbs6.12 晚：线下商业与 AI 创业问答 可读转写]]；约 `00:01:24`；类型：ElevenLabs 全文转写",
    ">",
    "> 产品广告型内容可以直接服务目标客户和成交，不必把泛流量当成唯一指标。",
  ].join("\n"),
};

const targetByTitle = {
  "DBS612-反常识要先还原为反共识": "选题天花板",
  "DBS612-大众共识决定反转价值": "选题天花板",
  "DBS612-小众反转无法获得大众流量": "选题天花板",
  "DBS612-反共识需要被合理化": "思维模型与观点深化",
  "DBS612-刻板印象是压缩中间层": "思维模型与观点深化",
  "DBS612-刻板印象错误来自过度简化条件丢失结构凝固": "思维模型与观点深化",
  "DBS612-用李普曼框架让 AI 找反转点": "思维模型与观点深化",
  "DBS612-选题不变观点反转": "素材-观点-选题",
  "DBS612-欲望投射型内容不适合反转": "选题天花板",
  "DBS612-语言考古要追词的原始场景": "泛词拆解",
  "DBS612-概念挪用会丢失核心特征": "泛词拆解",
  "DBS612-开头和正文可以弱对齐但要交付价值": "标题-封面-开头",

  "DBS612-任务理解先于工具技巧": "AI创作流程-素材到发布",
  "DBS612-先广度后深度研究": "AI调研模式",
  "DBS612-多 Agent 分工覆盖知识盲区": "AI调研模式",
  "DBS612-负反馈要沉淀成规则": "提示词工程化迭代",
  "DBS612-挑不出毛病时要引入高水平人工诊断": "提示词工程化迭代",
  "DBS612-AI专家群聊需要独立上下文": "Agent Team聊天室",
  "DBS612-主持人角色负责收束分歧": "Agent Team聊天室",
  "DBS612-关键增量生成优先找缺失的一点": "AI创作流程-素材到发布",

  "DBS612-行业头部内容枯竭会释放机会": "对标账号拆解",
  "DBS612-短视频竞争是细节问题": "对标账号拆解",
  "DBS612-AI做短视频的核心价值是高质量量产": "AI创作流程-素材到发布",
  "DBS612-选题标题开头封面本质是一回事": "标题-封面-开头",
  "DBS612-标题写不出来选题就不值得做": "标题-封面-开头",
  "DBS612-平台第一眼决定内容入口": "第一眼原理",
  "DBS612-封面标题是小红书第一眼": "小红书封面标题",
  "DBS612-供需关系决定流量上限": "选题天花板",
  "DBS612-热点现场是供给稀缺": "平台流量机制",
  "DBS612-钩子本质是让观众脑中冒出问题": "标题-封面-开头",
  "DBS612-第二句不要把钩子拆掉": "抖音开头留存",
  "DBS612-故事比干货更立人设": "高光素材与KOL",
  "DBS612-需求强度决定故事传播上限": "选题天花板",
  "DBS612-爆款结构可以交给 AI 反推": "标题-封面-开头",
  "DBS612-内容影响力要分层优化": "内容影响力分层",

  "DBS612-产品广告型内容不必追求泛流量": "公众号与私域用途",
  "DBS612-个人 IP 型内容围绕个人标签展开": "高光素材与KOL",
  "DBS612-新手直接对标已验证爆款": "对标账号拆解",
  "DBS612-选题先判断受众而不是垂直": "素材-观点-选题",
  "DBS612-小班课先做需求匹配再收人": "内容商业操作系统",
  "DBS612-四天实操要围绕个人卡点": "内容商业操作系统",
  "DBS612-团队搭建先从任务流程拆人": "内容商业操作系统",

  "DBS612-本地文件夹就是最小知识库": "Agent工作台与AI创作系统",
  "DBS612-不要把简单问题复杂化": "Agent工作台与AI创作系统",
  "DBS612-项目级系统提示词定义协作方式": "Agent工作台与Skill桥接",
  "DBS612-Skill 是可复用工作流模块": "Skill设计原则",
  "DBS612-个人方法论可以做成 Skill": "Skill设计原则",
  "DBS612-文风 DNA 提取要靠样本和负反馈": "文风反推与语料工程",
  "DBS612-有效迭代需要保留上下文": "提示词工程化迭代",
  "DBS612-Agent 和 Chatbot 的本质差别是行动": "Agent工具边界",
  "DBS612-产品壳和模型能力要分开理解": "Agent工具边界",
  "DBS612-Studio 类工具是 Agent 工作台入口": "Agent工作台与AI创作系统",

  "DBS612-Unix 一切皆文档适合知识资产": "默会知识显性化",
  "DBS612-原始语料优先于压缩总结": "文风反推与语料工程",
  "DBS612-说话人标签只在切片内可靠": "默会知识显性化",
  "DBS612-课程问答要拆出真实需求": "默会知识显性化",
  "DBS612-问题库要按可执行动作组织": "默会知识显性化",
  "DBS612-AI创作不是一键出稿": "AI创作流程-素材到发布",
};

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function read(file) {
  return fs.readFileSync(file, "utf8");
}

function write(file, content) {
  ensureDir(path.dirname(file));
  fs.writeFileSync(file, content, "utf8");
}

function sanitizeFileName(name) {
  return name.replace(/[\\/:*?"<>|]/g, "-").trim();
}

function stripFrontmatter(text) {
  if (!text.startsWith("---\n")) return text;
  const end = text.indexOf("\n---", 4);
  if (end < 0) return text;
  return text.slice(end + 4).replace(/^\n+/, "");
}

function frontmatter(title, aliases, tags, extra = {}) {
  const lines = ["---", `aliases:`];
  for (const alias of aliases) lines.push(`  - ${alias}`);
  lines.push("tags:");
  for (const tag of tags) lines.push(`  - ${tag}`);
  lines.push(`created: ${DATE}`);
  for (const [key, value] of Object.entries(extra)) lines.push(`${key}: ${value}`);
  lines.push("---", "");
  return `${lines.join("\n")}\n`;
}

function transformConceptBody(body) {
  return body
    .replace(/^上级：.*$/m, `上级：[[${SUPPLEMENT_INDEX_REL}|DBS612-614 查漏补缺索引]]`)
    .replaceAll("[[主题/dbs612-614/知识点/", "[[主题/dontbesilent/DBS612-614查漏补缺/")
    .replaceAll("[[主题/dbs612-614/dbs612-614知识库|dbs612-614 知识库]]", `[[${SUPPLEMENT_INDEX_REL}|DBS612-614 查漏补缺索引]]`);
}

function transformQuestionBody(body) {
  return body
    .replace(/^上级：.*$/m, "上级：[[主题/dontbesilent/问题库|问题库]]")
    .replaceAll("[[主题/dbs612-614/知识点/", "[[主题/dontbesilent/DBS612-614查漏补缺/")
    .replace(
      "把这次先做成独立 vault，再决定是否作为新补丁并入 dontbesilent 最终库。",
      "从 [[主题/dontbesilent/DBS612-614查漏补缺索引|DBS612-614 查漏补缺索引]] 进入，按主干节点查看新增知识点；需要回看上下文时再跳到独立 vault 或带时间戳转写。"
    );
}

function applyEvidenceOverride(title, body) {
  const override = evidenceOverrides[title];
  if (!override) return body;
  const pattern = /## 来源证据\n\n[\s\S]*?(?=\n## 关联|$)/;
  if (pattern.test(body)) return body.replace(pattern, `${override}\n\n`);
  return `${body.trimEnd()}\n\n${override}\n`;
}

function writeConceptFiles(graph) {
  ensureDir(SUPPLEMENT_DIR);
  for (const item of graph.concepts) {
    const target = targetByTitle[item.title];
    if (!target) throw new Error(`Missing target mapping for ${item.title}`);
    const src = path.join(SOURCE_VAULT, `主题/dbs612-614/知识点/${item.title}.md`);
    let body = transformConceptBody(stripFrontmatter(read(src)));
    body = applyEvidenceOverride(item.title, body);
    body = body.replace(
      /^(上级：.*)$/m,
      `$1\n\n补到：[[主题/dontbesilent/${target}|${target}]]`
    );
    const content = `${frontmatter(
      item.title,
      [`dontbesilent查漏补缺-${item.title}`],
      ["主题", "dontbesilent", "DBS612-614查漏补缺"],
      { supplement_target: target }
    )}# ${item.title}\n\n${body}`;
    write(path.join(SUPPLEMENT_DIR, `${sanitizeFileName(item.title)}.md`), content);
  }
}

function writeQuestionFiles(graph) {
  ensureDir(QUESTION_DIR);
  for (const item of graph.questions) {
    const src = path.join(SOURCE_VAULT, `主题/dbs612-614/问题/${item.title}.md`);
    let body = transformQuestionBody(stripFrontmatter(read(src)));
    body = applyEvidenceOverride(item.title, body);
    const content = `${frontmatter(
      item.title,
      [`dontbesilent问题-${item.title}`],
      ["主题", "dontbesilent", "DBS612-614问题节点"],
      { source_batch: "dbs612-614" }
    )}# ${item.title}\n\n${body}`;
    write(path.join(QUESTION_DIR, `${sanitizeFileName(item.title)}.md`), content);
  }
}

function groupedConcepts(graph) {
  const groups = new Map();
  for (const item of graph.concepts) {
    const target = targetByTitle[item.title];
    if (!groups.has(target)) groups.set(target, []);
    groups.get(target).push(item);
  }
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b, "zh-Hans-CN"));
}

function conceptLink(item) {
  return `[[主题/dontbesilent/DBS612-614查漏补缺/${item.title}]]`;
}

function questionLink(item) {
  return `[[主题/dontbesilent/问题/${item.title}]]`;
}

function renderSupplementIndex(graph) {
  const rows = groupedConcepts(graph).map(([target, items]) => `## 补到：[[主题/dontbesilent/${target}|${target}]]\n\n| 查漏补缺节点 | 核心判断 |\n|---|---|\n${items.map((item) => `| ${conceptLink(item)} | ${item.judgment} |`).join("\n")}\n`).join("\n");
  return `${frontmatter(
    SUPPLEMENT_TITLE,
    ["dontbesilent-DBS612-614查漏补缺索引"],
    ["主题", "dontbesilent", "DBS612-614查漏补缺"]
  )}# DBS612-614 查漏补缺索引

上级：[[主题/dontbesilent/全量知识点索引|全量知识点索引]]

这批节点来自 \`得到大脑\` 中 \`dbs6.12\` 到 \`dbs6.14\` 的 10 条录音笔记，以及 ElevenLabs \`scribe_v2\` 带时间戳转写。它不是新的主库，而是对现有 dontbesilent 最终库的查漏补缺层。

## 规模

- 查漏补缺原子节点：${graph.concepts.length} 个
- 查漏补缺问题节点：${graph.questions.length} 个
- 来源录音：${graph.sessions.length} 条
- 来源转写：[[outputs/elevenlabs/transcripts/dbs612-614-20260620/READABLE_TRANSCRIPT|dbs612-614 总可读转写]]
- 独立 vault：[[outputs/dbs612-614-obsidian-vault/dbs612-614/入口|dbs612-614 独立 Obsidian vault]]

## 按主干节点补入

${rows}

## 问题节点

| 问题节点 | 问题 |
|---|---|
${graph.questions.map((item) => `| ${questionLink(item)} | ${item.q} |`).join("\n")}
`;
}

function replaceMarkedSection(text, marker, replacement) {
  const start = `<!-- ${marker}:START -->`;
  const end = `<!-- ${marker}:END -->`;
  const block = `${start}\n${replacement.trim()}\n${end}`;
  const pattern = new RegExp(`\\n?<!-- ${marker}:START -->[\\s\\S]*?<!-- ${marker}:END -->`, "m");
  if (pattern.test(text)) return text.replace(pattern, `\n\n${block}`);
  return `${text.trimEnd()}\n\n${block}\n`;
}

function updateMainNodeFiles(graph) {
  for (const [target, items] of groupedConcepts(graph)) {
    const file = path.join(THEME_ROOT, `${target}.md`);
    if (!fs.existsSync(file)) throw new Error(`Missing main node: ${file}`);
    const table = `## DBS612-614 查漏补缺\n\n这批补充来自 6.12-6.14 的新录音，用于补足本节点在反共识、AI 协作、短视频实操或 Agent 工作台上的新细节。\n\n| 查漏补缺节点 | 核心判断 |\n|---|---|\n${items.map((item) => `| ${conceptLink(item)} | ${item.judgment} |`).join("\n")}`;
    write(file, replaceMarkedSection(read(file), "DBS612-614-SUPPLEMENT", table));
  }
}

function updateKnowledgeEntry(graph) {
  const file = path.join(ROOT, "知识库/dontbesilent.md");
  let text = read(file);
  text = text.replace(
    "它以原 `don哥4.24` 的主干梳理方式为骨架，把 DBS 线下课 4.24-4.26 的 109 个原子知识点作为补丁补入，并保留每个 DBS 补丁的「精准原文」；杭州线下课 PPT 作为模型、公式和页码证据补进主干节点。",
    "它以原 `don哥4.24` 的主干梳理方式为骨架，把 DBS 线下课 4.24-4.26 的 109 个原子知识点作为补丁补入，并保留每个 DBS 补丁的「精准原文」；`dbs612-614` 的 58 个新录音知识点作为查漏补缺层继续补入；杭州线下课 PPT 作为模型、公式和页码证据补进主干节点。"
  );
  if (!text.includes("[[主题/dontbesilent/DBS612-614查漏补缺索引|DBS612-614 查漏补缺索引]]")) {
    text = text.replace(
      "- [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]",
      "- [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]\n- [[主题/dontbesilent/DBS612-614查漏补缺索引|DBS612-614 查漏补缺索引]]"
    );
  }
  text = text.replace(
    "- 在主干节点末尾看「PPT 课件补充」和「DBS 线下课补丁」。",
    "- 在主干节点末尾看「PPT 课件补充」、「DBS 线下课补丁」和「DBS612-614 查漏补缺」。"
  );
  if (!text.includes("要看 6.12-6.14 新录音补充")) {
    text = text.replace(
      "- 要查原话，进入具体的 [[主题/dontbesilent/DBS线下课补丁索引|DBS 原子补丁页]]，每页都有「精准原文」。",
      "- 要查原话，进入具体的 [[主题/dontbesilent/DBS线下课补丁索引|DBS 原子补丁页]]，每页都有「精准原文」。\n- 要看 6.12-6.14 新录音补充，进入 [[主题/dontbesilent/DBS612-614查漏补缺索引|DBS612-614 查漏补缺索引]]，每个节点都保留来源转写和时间点。"
    );
  }
  text = text.replace("| DBS 原子补丁 | 109 |", "| DBS 原子补丁 | 109 |");
  if (!text.includes("| DBS612-614 查漏补缺原子节点 |")) {
    text = text.replace(
      "| DBS 原子补丁 | 109 |",
      `| DBS 原子补丁 | 109 |\n| DBS612-614 查漏补缺原子节点 | ${graph.concepts.length} |`
    );
  }
  if (!text.includes("| DBS612-614 查漏补缺问题节点 |")) {
    text = text.replace(
      "| DBS 问题节点 | 20 |",
      `| DBS 问题节点 | 20 |\n| DBS612-614 查漏补缺问题节点 | ${graph.questions.length} |`
    );
  }
  write(file, text);
}

function updateFullIndex() {
  const file = path.join(THEME_ROOT, "全量知识点索引.md");
  let text = read(file);
  text = text.replace(
    "DBS 线下课的细颗粒度内容已经补进对应知识点页面末尾；杭州线下课 PPT 作为模型、公式和页码证据补进相关主干节点。",
    "DBS 线下课的细颗粒度内容已经补进对应知识点页面末尾；`dbs612-614` 新录音作为查漏补缺层继续补进对应主干节点；杭州线下课 PPT 作为模型、公式和页码证据补进相关主干节点。"
  );
  if (!text.includes("[[主题/dontbesilent/DBS612-614查漏补缺索引|DBS612-614 查漏补缺索引]]")) {
    text = text.replace(
      "- [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]：DBS 线下课原子补丁总表；平时优先从上面的主干知识点进入。",
      "- [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]：DBS 线下课 4.24-4.26 原子补丁总表；平时优先从上面的主干知识点进入。\n- [[主题/dontbesilent/DBS612-614查漏补缺索引|DBS612-614 查漏补缺索引]]：6.12-6.14 新录音补进最终库的原子节点和问题节点。"
    );
  }
  write(file, text);
}

function updatePatchIndex(graph) {
  const file = path.join(THEME_ROOT, "DBS线下课补丁索引.md");
  let text = read(file);
  if (text.includes("DBS612-614 查漏补缺原子节点：")) {
    text = text.replace(/DBS612-614 查漏补缺原子节点：\d+ 个。/, `DBS612-614 查漏补缺原子节点：${graph.concepts.length} 个。`);
  } else {
    text = text.replace("全部 DBS 原子补丁：109 个。", `全部 DBS 原子补丁：109 个。\n\nDBS612-614 查漏补缺原子节点：${graph.concepts.length} 个。`);
  }
  const block = `## DBS612-614 查漏补缺补充\n\n6.12-6.14 新录音不改写 4.24-4.26 的旧补丁，而是作为查漏补缺层补到主干节点。总入口见 [[主题/dontbesilent/DBS612-614查漏补缺索引|DBS612-614 查漏补缺索引]]。\n\n${groupedConcepts(graph).map(([target, items]) => `### 补到：[[主题/dontbesilent/${target}|${target}]]\n\n| 查漏补缺节点 | 核心判断 |\n|---|---|\n${items.map((item) => `| ${conceptLink(item)} | ${item.judgment} |`).join("\n")}`).join("\n\n")}`;
  write(file, replaceMarkedSection(text, "DBS612-614-PATCH-INDEX", block));
}

function updateQuestionIndex(graph) {
  const file = path.join(THEME_ROOT, "问题库.md");
  const table = `## DBS612-614 查漏补缺问题节点\n\n| 问题节点 | 问题 |\n|---|---|\n${graph.questions.map((item) => `| ${questionLink(item)} | ${item.q} |`).join("\n")}`;
  write(file, replaceMarkedSection(read(file), "DBS612-614-QUESTIONS", table));
}

function updateSourceIndex() {
  const file = path.join(THEME_ROOT, "来源索引.md");
  let text = read(file);
  if (!text.includes("[[outputs/elevenlabs/transcripts/dbs612-614-20260620/READABLE_TRANSCRIPT|DBS612-614 带时间戳可读转写]]")) {
    text = text.replace(
      "- [[outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/READABLE_TRANSCRIPT|DBS 线下课带时间戳可读转写]]",
      "- [[outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/READABLE_TRANSCRIPT|DBS 线下课带时间戳可读转写]]\n- [[outputs/elevenlabs/transcripts/dbs612-614-20260620/READABLE_TRANSCRIPT|DBS612-614 带时间戳可读转写]]\n- [[outputs/dbs612-614-obsidian-vault/dbs612-614/入口|DBS612-614 独立 Obsidian vault]]"
    );
  }
  if (!text.includes("scripts/integrate_dbs612_614_into_dontbesilent.cjs")) {
    text = text.replace(
      "- `outputs/dontbesilent_final_kb/final_manifest.json`：机器可读统计。",
      "- `outputs/dontbesilent_final_kb/final_manifest.json`：机器可读统计。\n- `scripts/build_dbs612_614_obsidian_vault.cjs`：生成 DBS612-614 独立 vault。\n- `scripts/integrate_dbs612_614_into_dontbesilent.cjs`：把 DBS612-614 作为查漏补缺层并入最终版 dontbesilent。\n- `outputs/dontbesilent_final_kb/dbs612_614_supplement_manifest.json`：DBS612-614 补充层机器可读统计。"
    );
  }
  write(file, text);
}

function updateSourceOfTruth(graph) {
  const file = path.join(ROOT, "SOURCE_OF_TRUTH.md");
  let text = read(file);
  text = text.replace(
    "该组资料当前先作为独立 vault 保留，尚未并入最终版 `dontbesilent` 单库。",
    "该组资料已经先生成独立 vault，并作为查漏补缺层并入最终版 `dontbesilent` 单库。"
  );
  const needle = "| 主题目录 | `outputs/dbs612-614-obsidian-vault/dbs612-614/主题/dbs612-614/` | 课程结构、知识点、问题库、来源索引和 Canvas |";
  const insert = `${needle}\n| 最终库查漏补缺索引 | \`主题/dontbesilent/DBS612-614查漏补缺索引.md\` | 6.12-6.14 新录音补入 dontbesilent 主干的总入口 |\n| 最终库查漏补缺目录 | \`主题/dontbesilent/DBS612-614查漏补缺/\` | ${graph.concepts.length} 个新录音原子知识点，按主干节点补入 |\n| 最终库新增问题节点 | \`主题/dontbesilent/问题/DBS612-Q-*.md\` | ${graph.questions.length} 个 6.12-6.14 新录音问题节点 |`;
  if (!text.includes("主题/dontbesilent/DBS612-614查漏补缺索引.md")) {
    text = text.replace(needle, insert);
  }
  if (!text.includes("scripts/integrate_dbs612_614_into_dontbesilent.cjs")) {
    text = text.replace(
      "| 生成脚本 | `scripts/build_dbs612_614_obsidian_vault.cjs` | 从得到大脑 SQLite 与 ElevenLabs 转写目录生成独立 vault |",
      "| 生成脚本 | `scripts/build_dbs612_614_obsidian_vault.cjs` | 从得到大脑 SQLite 与 ElevenLabs 转写目录生成独立 vault |\n| 并入最终库脚本 | `scripts/integrate_dbs612_614_into_dontbesilent.cjs` | 将独立 vault 的原子知识点和问题节点作为查漏补缺层补入 `主题/dontbesilent/` |"
    );
  }
  write(file, text);
}

function updateEntry(graph) {
  const file = path.join(ROOT, "入口.md");
  let text = read(file);
  text = text.replace(
    "当前尚未并入最终版 `dontbesilent` 单库。",
    `已作为查漏补缺层并入最终版 \`dontbesilent\` 单库，入口为 \`主题/dontbesilent/DBS612-614查漏补缺索引.md\`。`
  );
  write(file, text);
}

function writeManifest(graph) {
  const patchTargets = {};
  for (const [target, items] of groupedConcepts(graph)) {
    patchTargets[target] = items.map((item) => item.title);
  }
  write(MANIFEST_PATH, `${JSON.stringify({
    generatedAt: DATE,
    source: "outputs/dbs612-614-obsidian-vault/knowledge_graph.json",
    policy: "DBS612-614 新录音作为最终版 dontbesilent 的查漏补缺层，不覆盖 4.24-4.26 旧补丁。",
    counts: {
      concepts: graph.concepts.length,
      questions: graph.questions.length,
      sessions: graph.sessions.length,
      targets: Object.keys(patchTargets).length,
    },
    supplementIndex: "主题/dontbesilent/DBS612-614查漏补缺索引.md",
    supplementDir: "主题/dontbesilent/DBS612-614查漏补缺/",
    questionDir: "主题/dontbesilent/问题/",
    patchTargets,
  }, null, 2)}\n`);
}

function main() {
  if (!fs.existsSync(GRAPH_PATH)) throw new Error(`Missing graph: ${GRAPH_PATH}`);
  const graph = JSON.parse(read(GRAPH_PATH));
  for (const item of graph.concepts) {
    if (!targetByTitle[item.title]) throw new Error(`No target for ${item.title}`);
  }
  writeConceptFiles(graph);
  writeQuestionFiles(graph);
  write(path.join(THEME_ROOT, `${SUPPLEMENT_TITLE}.md`), renderSupplementIndex(graph));
  updateMainNodeFiles(graph);
  updateKnowledgeEntry(graph);
  updateFullIndex();
  updatePatchIndex(graph);
  updateQuestionIndex(graph);
  updateSourceIndex();
  updateSourceOfTruth(graph);
  updateEntry(graph);
  writeManifest(graph);
  console.log(`Integrated DBS612-614 into dontbesilent: concepts=${graph.concepts.length} questions=${graph.questions.length} targets=${groupedConcepts(graph).length}`);
}

main();
