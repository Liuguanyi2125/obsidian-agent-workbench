#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = process.cwd();
const TOPIC_DIR = path.join(ROOT, "主题/don哥4.24");
const REPORT_DIR = path.join(ROOT, "outputs/don424_quote_enrichment");
const REPORT_PATH = path.join(REPORT_DIR, "quote_matches.md");

const EXCLUDE = new Set([
  "全量知识点索引.md",
  "图谱说明.md",
  "观众提问与don哥回复清单.md",
]);

const SOURCES = [
  {
    group: "content",
    label: "04月24日 16:08 录音",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/01-04月24日-16-08-录音_副本.txt",
  },
  {
    group: "content",
    label: "04月25日 14:16 录音",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/02-04月25日-14-16-录音_副本.txt",
  },
  {
    group: "content",
    label: "04月25日 15:16 录音",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/03-04月25日-15-16-录音_副本.txt",
  },
  {
    group: "content",
    label: "第二天上午小年 10:56 录音",
    speaker: "小年",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/04-第二天上午小年-10-56-录音_副本.txt",
  },
  {
    group: "content",
    label: "第二天下午后半段 16:16 录音",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/05-第二天下午,后半段16-16-录音_副本.txt",
  },
  {
    group: "agent",
    label: "第一天下午 Skill 文风录音",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/06-第一天下午用skill一件解决文风17-21-录音_副本.txt",
  },
  {
    group: "content",
    label: "流量与变现实战课程记录",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/07-抖音小红书视频号流量与变现实战课程记录-2026年04月25日-来自【Get-笔记】.txt",
  },
  {
    group: "agent",
    label: "AI 第一天下午 15:05 录音",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/08-Ai第一天下午,15-05-录音.txt",
  },
  {
    group: "content",
    label: "AI donts 11:46 录音",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/09-Aidonts-11-46-录音.txt",
  },
  {
    group: "content",
    label: "内容创作选题、标题与开头",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/10-内容创作选题、标题与开头的方法论分享-2026年04月25日-来自【Get-笔记】.txt",
  },
  {
    group: "agent",
    label: "AI 辅助内容创作方法论",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/11-AI辅助内容创作方法论分享-2026年04月25日-来自【Get-笔记】.txt",
  },
  {
    group: "content",
    label: "逆向平台算法到内容分层",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/12-从逆向平台算法到内容分层-新媒体内容运营经验分享-2026年04月25日-来自【Get-笔记】.txt",
  },
  {
    group: "content",
    label: "AI 应用与自媒体问答",
    link: "[[音频转写索引]]",
    file: "outputs/elevenlabs/transcripts/20260425-course-stt/13-AI应用与自媒体创作线下问答交流记录-2026年04月25日-来自【Get-笔记】.txt",
  },
  {
    group: "agent",
    label: "4.26 Agent 工作台音频",
    link: "[[4.26-Agent工作台音频索引]]",
    file: "outputs/elevenlabs/transcripts/20260426-ai-agent-course/FULL_TRANSCRIPT.txt",
  },
  {
    group: "agent",
    label: "4.26 Claude Code 与 Agent 深度解析",
    link: "[[4.26-ClaudeCode与Agent深度解析音频索引]]",
    file: "outputs/elevenlabs/transcripts/20260426-claude-code-agent-deep-dive/FULL_TRANSCRIPT.txt",
  },
];

for (const file of fs.readdirSync(path.join(ROOT, "outputs/elevenlabs/video-course-pdf-20260426/transcripts"))) {
  if (file.endsWith(".txt")) {
    SOURCES.push({
      group: "video",
      label: `线上录播课 14 节：${file.replace(/\.txt$/, "")}`,
      link: "[[线上录播课14节索引]]",
      file: `outputs/elevenlabs/video-course-pdf-20260426/transcripts/${file}`,
    });
  }
}

const TERMS = {
  "AI-上下文工程-Skill.md": ["Agent可以实现上下文工程", "上下文工程", "本地知识库", "知识库", "本地", "找我点赞量", "观点", "打破流程"],
  "AI产品化质量闸门.md": ["人工审核", "审核", "确认", "质量", "一键发布", "稳定", "自动化", "没有人工"],
  "AI创作流程-素材到发布.md": ["素材", "观点", "选题", "开头", "正文", "逻辑延续", "发布", "AI"],
  "AI调研模式.md": ["调研", "信息", "广度优先", "深度", "验证", "背景", "资料", "解决问题"],
  "Agent Team聊天室.md": ["Agentteam", "聊天室", "角色", "发言", "观点", "中立", "讨论", "筛选"],
  "Agent工作台与AI创作系统.md": ["工作台", "Agent", "Skill", "项目", "文件夹", "内容创作", "工作流", "方法论"],
  "Agent工作台与Skill桥接.md": ["桥接", "假的Skill", "真的Skill", "根目录", "迁移", "只改一份", "ClaudeCode", "Codex"],
  "Agent工具边界.md": ["边界", "工具", "模型", "界面", "客户端", "文件", "功能", "上下文"],
  "A类B类选题.md": ["A类选题", "B类选题", "选题", "马云", "南极", "高光", "吸引", "包装"],
  "Claude Code与Agent工具深度解析.md": ["ClaudeCode", "Codex", "Agent", "终端", "客户端", "界面", "模型", "工具"],
  "Skill设计原则.md": ["Skill", "触发", "系统提示词", "description", "name", "官方规范", "按需调用", "提示词"],
  "公众号与私域用途.md": ["公众号", "私域", "目的", "回答问题", "追送", "发文章", "社群", "朋友圈"],
  "内容合集与产品阶梯.md": ["合集", "变现系统", "产品", "交付", "老用户", "不断购买", "对标账号", "人群"],
  "内容商业操作系统.md": ["可变现", "内容系统", "变现系统", "合集", "人群", "产品", "交付", "账号"],
  "内容影响力二维六格.md": ["二维", "行为层", "认知层", "价值层", "本体层", "影响力", "分级", "改造"],
  "内容影响力分层.md": ["影响力", "行为层", "认知层", "价值层", "本体层", "控制层", "渗透", "分级"],
  "复盘与数据资产表.md": ["复盘", "数据", "五秒完播", "完播率", "点击率", "掉落", "不断测", "变量"],
  "对标账号拆解.md": ["对标账号", "一年", "文案", "人群", "合集", "变现密码", "最热", "白板"],
  "小红书封面标题.md": ["小红书", "封面", "标题", "十九个字", "二十个字", "四乘六", "封面和标题", "点击"],
  "平台异常诊断.md": ["异常", "限流", "标签", "人工审核", "删了", "账号", "流量", "违规"],
  "平台流量机制.md": ["平台", "抖音", "小红书", "视频号", "流量", "算法", "推荐", "用户"],
  "思维模型与观点深化.md": ["思维模型", "学科原理", "观点", "深化", "第一性原理", "维特根斯坦", "问题", "模型"],
  "抖音开头留存.md": ["抖音", "开头", "五秒完播", "语速", "字幕", "完播率", "三秒", "留存"],
  "提示词工程化迭代.md": ["提示词", "迭代", "V1", "V2", "V3", "反馈", "工程化", "历史记录"],
  "文风反推与语料工程.md": ["文风", "语料", "反推", "风格", "鲁迅", "清洗", "学习", "模仿"],
  "本体层与身份认同.md": ["本体层", "身份", "行为", "打标签", "什么样的人", "认同", "PUA", "人格"],
  "标题-封面-开头.md": ["标题", "封面", "开头", "下钩子", "马云", "语速", "字数", "高光"],
  "正当影响与PUA边界.md": ["PUA", "控制", "边界", "明牌", "无害", "为了你好", "封闭", "操控"],
  "泛词拆解.md": ["泛词", "下钩子", "吸引人", "干货", "说清楚", "颗粒度", "词", "误导"],
  "状态跃迁表达.md": ["A到B", "跃迁词", "低迷", "高能量", "状态", "系统一", "期许", "变好"],
  "第一眼原理.md": ["第一眼", "系统一", "封面", "标题", "开头", "停下来", "点击", "刷手机"],
  "素材-观点-选题.md": ["素材", "观点", "选题", "评论", "一句话", "讲透", "素材库", "AI"],
  "视频号社交货币.md": ["视频号", "社交货币", "小红心", "自我合理化", "熟人", "父母", "福报", "分享"],
  "选题天花板.md": ["选题", "天花板", "大流量", "小圈层", "多大的事", "流量瓶颈", "人群", "大众"],
  "选题系统.md": ["选题", "公众入口", "天花板", "人群", "A类", "B类", "开头", "素材"],
  "高光素材与KOL.md": ["最亮眼", "KOL的定义", "想要成为的人", "履历", "亮点", "案例", "稀缺", "高光素材"],
  "默会知识显性化.md": ["默会知识", "迈克尔波拉尼", "永远不可能", "每多说清楚一点", "隐性知识", "干货感", "复现", "记录"],
};

const GROUPS = {
  "AI-上下文工程-Skill.md": ["agent", "video"],
  "AI产品化质量闸门.md": ["agent", "video"],
  "AI创作流程-素材到发布.md": ["content", "agent"],
  "AI调研模式.md": ["content", "agent"],
  "Agent Team聊天室.md": ["agent"],
  "Agent工作台与AI创作系统.md": ["agent", "video"],
  "Agent工作台与Skill桥接.md": ["agent"],
  "Agent工具边界.md": ["agent", "content"],
  "Claude Code与Agent工具深度解析.md": ["agent"],
  "Skill设计原则.md": ["agent", "video"],
  "提示词工程化迭代.md": ["agent", "video"],
  "文风反推与语料工程.md": ["agent", "content"],
};

const DRY_RUN = process.argv.includes("--dry-run");
const MIN_CHARS = 100;
const MAX_CHARS = 420;
const QUOTES_PER_NOTE = 1;

function read(file) {
  return fs.readFileSync(path.join(ROOT, file), "utf8");
}

function stripMarkdown(text) {
  return text
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/^---[\s\S]*?---/m, " ")
    .replace(/^#+\s+/gm, " ")
    .replace(/\[\[([^\]|]+)\|([^\]]+)\]\]/g, "$2")
    .replace(/\[\[([^\]]+)\]\]/g, "$1")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/`([^`]+)`/g, "$1");
}

function normalizeText(text) {
  return stripMarkdown(text)
    .replace(/Cloud Code/g, "Claude Code")
    .replace(/cloud code/gi, "Claude Code")
    .replace(/CodeX/g, "Codex")
    .replace(/Donts/gi, "dontbesilent")
    .replace(/donts/gi, "dontbesilent")
    .replace(/[ \t\r]+/g, " ")
    .replace(/\n+/g, " ")
    .trim();
}

function splitSentences(text) {
  const normalized = normalizeText(text)
    .replace(/([。！？!?；;])\s*/g, "$1\n")
    .replace(/([，,])\s*(?=(首先|第二|第三|第四|第五|第六|所以|但是|因为|比如|如果|那|这|它|我们|你|我))/g, "$1\n");
  return normalized
    .split(/\n+/)
    .map((s) => s.trim())
    .filter((s) => s.length >= 18 && !/^[-*]\s/.test(s));
}

function cleanQuote(text) {
  let s = text
    .replace(/\s+/g, "")
    .replace(/[-—]{1,2}/g, "")
    .replace(/([我你他她它这那就])\1{1,}/g, "$1")
    .replace(/(呃|嗯|啊|哎|诶|哦)[，、。！？；]*/g, "")
    .replace(/(对吧|是吧|对不对|是不是)[？?，、。；]*/g, "，")
    .replace(/(就是说|也就是说)[，、]*/g, "")
    .replace(/然后呢[，、]*/g, "然后，")
    .replace(/所以呢[，、]*/g, "所以，")
    .replace(/但是呢[，、]*/g, "但是，")
    .replace(/比如说[，、]*/g, "比如，")
    .replace(/，{2,}/g, "，")
    .replace(/。{2,}/g, "。")
    .replace(/；{2,}/g, "；")
    .replace(/，([。！？；])/g, "$1")
    .replace(/([。！？；])，/g, "$1")
    .replace(/([。！？；])([。！？；])+/g, "$1")
    .replace(/,/g, "，")
    .replace(/\?/g, "？")
    .replace(/!/g, "！")
    .trim();

  s = s
    .replace(/AI/g, "AI")
    .replace(/skill/gi, "Skill")
    .replace(/agent/gi, "Agent")
    .replace(/codex/gi, "Codex")
    .replace(/claude code/gi, "Claude Code");

  s = s.replace(/[，、；：]+$/g, "");
  if (s && !/[。！？]$/.test(s)) s += "。";
  return s;
}

function termScore(text, terms) {
  const lower = text.toLowerCase();
  let score = 0;
  let unique = 0;
  for (const term of terms) {
    const t = term.toLowerCase();
    let i = lower.indexOf(t);
    let count = 0;
    while (i >= 0) {
      count += 1;
      i = lower.indexOf(t, i + t.length);
    }
    if (count) {
      unique += 1;
      score += Math.min(4, count) * Math.max(2, [...term].length);
    }
  }
  return { score, unique };
}

function buildCorpus() {
  const corpus = [];
  for (const source of SOURCES) {
    const abs = path.join(ROOT, source.file);
    if (!fs.existsSync(abs)) continue;
    const sentences = splitSentences(fs.readFileSync(abs, "utf8"));
    for (let i = 0; i < sentences.length; i += 1) {
      corpus.push({ source, sentences, index: i });
    }
  }
  return corpus;
}

function makeWindow(sentences, index) {
  const chunks = [];
  let start = Math.max(0, index - 1);
  let end = Math.min(sentences.length, index + 4);
  for (let i = start; i < end; i += 1) {
    chunks.push(sentences[i]);
    const raw = chunks.join("").trim();
    const joined = cleanQuote(raw);
    if (joined.length >= MIN_CHARS && joined.length <= MAX_CHARS && /[。！？!?]$/.test(raw)) return joined;
    if (joined.length > MAX_CHARS) break;
  }
  let s = cleanQuote(chunks.join(""));
  if (s.length > MAX_CHARS) {
    s = s.slice(0, MAX_CHARS).replace(/[，；、][^，；、。！？]*$/, "");
    if (!/[。！？]$/.test(s)) s += "。";
  }
  return s;
}

function noteTerms(fileName, noteText) {
  const candidates = (TERMS[fileName] || [])
    .map((t) => t.trim())
    .filter((t) => t.length >= 2);
  return [...new Set(candidates)];
}

function pickQuotes(fileName, noteText, corpus) {
  const terms = noteTerms(fileName, noteText);
  const allowedGroups = GROUPS[fileName] || ["content"];
  const scored = [];
  for (const item of corpus) {
    if (!allowedGroups.includes(item.source.group)) continue;
    const sentence = item.sentences[item.index];
    const initial = termScore(sentence, terms);
    if (initial.score < 8 && initial.unique < 1) continue;
    const quote = makeWindow(item.sentences, item.index);
    if (quote.length < MIN_CHARS) continue;
    const quoteScore = termScore(quote, terms);
    if (quoteScore.unique < 2 && quoteScore.score < 18) continue;
    scored.push({ score: quoteScore.score + quoteScore.unique * 10, unique: quoteScore.unique, quote, source: item.source });
  }

  scored.sort((a, b) => b.score - a.score);
  const chosen = [];
  const seen = new Set();
  const sourceSeen = new Set();
  for (const item of scored) {
    const key = item.quote.slice(0, 80).replace(/[^\u4e00-\u9fa5A-Za-z0-9]/g, "");
    if (seen.has(key)) continue;
    if (chosen.length >= 1 && sourceSeen.has(item.source.label) && chosen.length < QUOTES_PER_NOTE) continue;
    seen.add(key);
    sourceSeen.add(item.source.label);
    chosen.push(item);
    if (chosen.length >= QUOTES_PER_NOTE) break;
  }
  return { terms, chosen };
}

function renderSection(chosen) {
  const lines = [];
  const speakers = [...new Set(chosen.map((item) => item.source.speaker || "Don 哥"))];
  const headingSpeaker = speakers.length === 1 ? speakers[0] : "讲者";
  lines.push(`## ${headingSpeaker}原文`);
  lines.push("");
  lines.push("以下片段根据课程转写整理，已清理口头停顿、重复语气词和明显转写断句。");
  lines.push("");
  for (const item of chosen) {
    lines.push(`> “${item.quote}”`);
    lines.push(`>`);
    lines.push(`> 来源：${item.source.link} · ${item.source.label}`);
    lines.push("");
  }
  return lines.join("\n").trimEnd() + "\n";
}

function upsertSection(text, section) {
  const heading = /^## (?:Don 哥|小年|讲者)原文\s*$/m;
  const match = text.match(heading);
  if (match) {
    const start = match.index;
    const rest = text.slice(start + match[0].length);
    const next = rest.search(/\n(?=##\s+|相关：)/);
    if (next >= 0) {
      const end = start + match[0].length + next + 1;
      return text.slice(0, start) + section + "\n" + text.slice(end);
    }
    return text.slice(0, start) + section;
  }

  const relatedMatch = text.match(/\n相关：/);
  if (relatedMatch) {
    return text.slice(0, relatedMatch.index) + "\n\n" + section + text.slice(relatedMatch.index);
  }

  return text.replace(/\s*$/, "\n\n" + section);
}

function main() {
  const corpus = buildCorpus();
  const files = fs
    .readdirSync(TOPIC_DIR)
    .filter((f) => f.endsWith(".md") && !EXCLUDE.has(f))
    .sort();

  fs.mkdirSync(REPORT_DIR, { recursive: true });
  const report = [
    "# don哥4.24 知识点原文匹配报告",
    "",
    `生成时间：${new Date().toISOString()}`,
    "",
    `模式：${DRY_RUN ? "dry-run" : "write"}`,
    "",
  ];

  let changed = 0;
  let missing = 0;

  for (const fileName of files) {
    const abs = path.join(TOPIC_DIR, fileName);
    const text = fs.readFileSync(abs, "utf8");
    const { terms, chosen } = pickQuotes(fileName, text, corpus);
    report.push(`## ${fileName.replace(/\.md$/, "")}`);
    report.push("");
    report.push(`关键词：${terms.slice(0, 18).join("、")}`);
    report.push("");

    if (chosen.length === 0) {
      missing += 1;
      report.push("未匹配到可用原文。");
      report.push("");
      continue;
    }

    chosen.forEach((item, index) => {
      report.push(`${index + 1}. 分数：${item.score}；命中词数：${item.unique}；来源：${item.source.label}`);
      report.push("");
      report.push(`   > ${item.quote}`);
      report.push("");
    });

    const next = upsertSection(text, renderSection(chosen));
    if (next !== text) {
      changed += 1;
      if (!DRY_RUN) fs.writeFileSync(abs, next, "utf8");
    }
  }

  report.push("## 汇总");
  report.push("");
  report.push(`- 知识点文件：${files.length}`);
  report.push(`- ${DRY_RUN ? "将写入" : "已写入"}：${changed}`);
  report.push(`- 未匹配：${missing}`);
  report.push("");

  fs.writeFileSync(REPORT_PATH, report.join("\n"), "utf8");
  console.log(`${DRY_RUN ? "Dry run" : "Write"} complete.`);
  console.log(`Files: ${files.length}`);
  console.log(`${DRY_RUN ? "Would change" : "Changed"}: ${changed}`);
  console.log(`Missing: ${missing}`);
  console.log(`Report: ${path.relative(ROOT, REPORT_PATH)}`);
}

main();
