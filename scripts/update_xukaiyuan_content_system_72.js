#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const workspace = "/Users/fangyuan/Documents/New project";
const systemRoot = path.join(workspace, "outputs/徐开源小宇宙内容结构化系统");
const vaultRoot = path.join(workspace, "outputs/徐开源小宇宙");
const manifestPath = path.join(vaultRoot, "原始资料/RSS/podcast_manifest.json");
const elevenRoot = path.join(workspace, "outputs/elevenlabs/transcripts/xukaiyuan-xiaoyuzhou-20260620");
const readableDaysRoot = path.join(elevenRoot, "days");
const sourceCopyRoot = path.join(systemRoot, "01-原始素材区/完整副本/小宇宙转写");
const stateRoot = path.join(systemRoot, "03-处理状态");
const rulesRoot = path.join(systemRoot, "00-规则与索引");
const unitRoot = path.join(systemRoot, "02-内容单元库");
const themeRoot = path.join(systemRoot, "05-主题地图");
const assemblyRoot = path.join(systemRoot, "06-选题装配");

const today = "2026-06-24";

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function readText(file) {
  return fs.readFileSync(file, "utf8");
}

function writeText(file, content) {
  ensureDir(path.dirname(file));
  fs.writeFileSync(file, content.endsWith("\n") ? content : `${content}\n`);
}

function copyIfChanged(src, dest) {
  const next = fs.readFileSync(src);
  if (fs.existsSync(dest)) {
    const current = fs.readFileSync(dest);
    if (Buffer.compare(current, next) === 0) return false;
  }
  ensureDir(path.dirname(dest));
  fs.writeFileSync(dest, next);
  return true;
}

function csvEscape(value) {
  return `"${String(value ?? "").replaceAll("\"", "\"\"")}"`;
}

function toCsv(rows) {
  return `${rows.map((row) => row.map(csvEscape).join(",")).join("\n")}\n`;
}

function stripMarkdown(text) {
  return String(text || "")
    .replace(/^---\n[\s\S]*?\n---\n?/, "")
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/!\[[^\]]*\]\([^)]+\)/g, " ")
    .replace(/^#{1,6}\s*/gm, "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\s+/g, " ")
    .trim();
}

function safeLinkName(file) {
  return path.basename(file, ".md");
}

function sourceId(index) {
  return `SRC-POD-${String(index).padStart(3, "0")}`;
}

const topicDefs = [
  {
    name: "找生意与对标",
    keywords: ["找对标", "对标", "找生意", "商业模式", "项目选择", "产品定价", "定价", "赛道", "副业项目", "从0到1"],
  },
  {
    name: "小红书与内容商业化",
    keywords: ["小红书", "内容策略", "内容创作", "账号", "限流", "店铺", "博主", "IP", "直播技巧", "获客"],
  },
  {
    name: "流量变现与投流",
    keywords: ["流量", "变现", "投流", "广告", "推流", "爆款", "成交", "私域", "付费流量", "免费流量"],
  },
  {
    name: "知识付费与社群产品",
    keywords: ["知识付费", "课程", "社群", "答疑群", "训练营", "咨询", "产品矩阵"],
  },
  {
    name: "出海、跨境与细分需求",
    keywords: ["出海", "跨境", "亚马逊", "海外", "北美", "特斯拉", "汽车配件", "台湾", "Line", "Reddit", "Product Hunt", "Kickstarter"],
  },
  {
    name: "AI 工具与效率应用",
    keywords: ["AI", "人工智能", "工具", "自动化", "应用"],
  },
  {
    name: "创业问答与个人能力",
    keywords: ["创业", "老板", "员工", "能力", "职业", "律师", "摆摊", "旅行社", "老板思维"],
  },
];

function inferTopics(episode) {
  const haystack = `${episode.title}\n${episode.description || ""}\n${episode.content || ""}`;
  const topics = [];
  for (const def of topicDefs) {
    if (def.keywords.some((keyword) => haystack.includes(keyword))) topics.push(def.name);
  }
  if (topics.length === 0 && /直播|回放|聊钱|聊赚钱/.test(episode.title)) topics.push("直播问答素材");
  return topics.length > 0 ? topics : ["待人工聚类"];
}

function makeRegistryRows(episodes) {
  return [
    ["source_id", "path", "source_type", "author", "status", "notes"],
    ...episodes.map((episode) => [
      sourceId(episode.index),
      `完整副本/小宇宙转写/${episode.label}-READABLE_TRANSCRIPT.md`,
      "小宇宙播客 ElevenLabs 转写",
      "dontbesilent / 徐开源",
      "已确认",
      `徐开源小宇宙第 ${episode.index} 集，ElevenLabs scribe_v2 speaker diarization readable transcript`,
    ]),
  ];
}

function parseProcessedRows() {
  const file = path.join(stateRoot, "已处理清单.csv");
  if (!fs.existsSync(file)) return [["path", "status", "source_type", "notes"]];
  const lines = readText(file).split("\n").filter(Boolean);
  return lines.map((line) => {
    const cells = [];
    let current = "";
    let inQuotes = false;
    for (let i = 0; i < line.length; i += 1) {
      const ch = line[i];
      if (ch === "\"") {
        if (inQuotes && line[i + 1] === "\"") {
          current += "\"";
          i += 1;
        } else inQuotes = !inQuotes;
      } else if (ch === "," && !inQuotes) {
        cells.push(current);
        current = "";
      } else current += ch;
    }
    cells.push(current);
    return cells;
  });
}

function upsertProcessedRow(relPath, status, notes) {
  const rows = parseProcessedRows();
  const header = rows[0] || ["path", "status", "source_type", "notes"];
  const data = rows.slice(1);
  const idx = data.findIndex((row) => row[0] === relPath);
  const next = [relPath, status, "小宇宙播客 ElevenLabs 转写", notes];
  if (idx >= 0) data[idx] = next;
  else data.push(next);
  data.sort((a, b) => a[0].localeCompare(b[0], "zh-Hans-CN"));
  writeText(path.join(stateRoot, "已处理清单.csv"), toCsv([header, ...data]));
}

function rebuildLedgers(episodes) {
  const processed = new Set(parseProcessedRows().slice(1).map((row) => row[0]));
  const rawRows = [["path", "category"]];
  const pendingRows = [["path", "status", "source_type", "notes"]];

  for (const episode of episodes) {
    const rel = `完整副本/小宇宙转写/${episode.label}-READABLE_TRANSCRIPT.md`;
    rawRows.push([rel, "完整副本"]);
    if (!processed.has(rel)) pendingRows.push([rel, "待处理", "小宇宙播客 ElevenLabs 转写", "已纳入 72 集素材系统，待按主题批次抽取内容单元"]);
  }

  writeText(path.join(stateRoot, "原始素材索引.csv"), toCsv(rawRows));
  writeText(path.join(stateRoot, "待处理清单.csv"), toCsv(pendingRows));
  return { rawCount: rawRows.length - 1, pendingCount: pendingRows.length - 1, processedCount: processed.size };
}

function buildEpisodeTables(episodes, textStats) {
  const rows = [["episode", "source_id", "title", "duration", "text_chars", "topics", "source_path", "episode_page"]];
  for (const episode of episodes) {
    const topics = inferTopics(episode);
    rows.push([
      String(episode.index),
      sourceId(episode.index),
      episode.title,
      episode.duration,
      String(textStats.get(episode.index)?.chars || 0),
      topics.join(" | "),
      `01-原始素材区/完整副本/小宇宙转写/${episode.label}-READABLE_TRANSCRIPT.md`,
      `outputs/徐开源小宇宙/播客单集/${episode.label}.md`,
    ]);
  }
  writeText(path.join(stateRoot, "72集素材总表.csv"), toCsv(rows));

  const topicMap = new Map();
  for (const episode of episodes) {
    for (const topic of inferTopics(episode)) {
      if (!topicMap.has(topic)) topicMap.set(topic, []);
      topicMap.get(topic).push(episode);
    }
  }

  const lines = [
    "# 72 集素材调用索引",
    "",
    `最后更新：${today}`,
    "",
    "## 用法",
    "",
    "1. 先按下方主题找到相关集数。",
    "2. 打开对应 `READABLE_TRANSCRIPT`，用时间戳和说话人标签回溯原文。",
    "3. 如果已有内容单元，优先调用内容单元；如果没有，再从原始转写中抽取新单元。",
    "4. 新增单元必须回填 `source_documents`，不要只写观点不留来源。",
    "",
    "## 总览",
    "",
    `- RSS 单集：${episodes.length} 集`,
    `- 已纳入原始副本：${episodes.length} 集`,
    `- ElevenLabs 模型：scribe_v2`,
    `- 说话人分离：已保留在可读转写中`,
    `- 素材总表：\`03-处理状态/72集素材总表.csv\``,
    "",
    "## 按主题调用",
    "",
  ];

  for (const [topic, items] of [...topicMap.entries()].sort((a, b) => a[0].localeCompare(b[0], "zh-Hans-CN"))) {
    lines.push(`### ${topic}`, "");
    for (const episode of items) {
      const copyName = `${episode.label}-READABLE_TRANSCRIPT`;
      lines.push(`- ${sourceId(episode.index)}｜${episode.duration}｜[[${copyName}]]｜${episode.title}`);
    }
    lines.push("");
  }

  lines.push("## 全量清单", "");
  lines.push("| # | 来源 ID | 标题 | 时长 | 字符 | 主题 |");
  lines.push("|---:|---|---|---:|---:|---|");
  for (const episode of episodes) {
    const topics = inferTopics(episode).join(" / ");
    const chars = textStats.get(episode.index)?.chars || 0;
    lines.push(`| ${episode.index} | ${sourceId(episode.index)} | ${episode.title.replaceAll("|", "/")} | ${episode.duration} | ${chars} | ${topics.replaceAll("|", "/")} |`);
  }

  writeText(path.join(rulesRoot, "72集素材调用索引.md"), lines.join("\n"));
}

function unitFile(typeDir, filename) {
  return path.join(unitRoot, typeDir, filename);
}

function writeCuratedUnits() {
  const units = [
    {
      dir: "问题单元",
      file: "QST-20260624-001_出海后为什么还是会卷中国人.md",
      body: `---
id: QST-20260624-001
type: 问题单元
title: 出海后为什么还是会卷中国人
source_documents:
  - SRC-POD-066
source_authors:
  - dontbesilent / 徐开源
themes:
  - 出海
  - 跨境电商
  - 竞争结构
keywords:
  - 出海
  - 华人商家
  - 价格战
  - 供应链
status: 样本已核对
canonical: true
version: 1
created_at: 2026-06-24
updated_at: 2026-06-24
question_text: 为什么很多人以为出海是在赚美金，实际做着做着仍然会回到和中国商家卷价格、卷供应链的结构里？
question_type: 判断问题
user_stage: 出海选品期
applicable_topics:
  - 跨境选品
  - 出海项目判断
relationships: []
---

## 核心内容

出海不自动等于竞争环境改善。只要供给端仍由中国商家主导，商品又容易被复制，最后就会变成同一批供应链玩家在海外平台继续打价格战。

这个问题的关键不是币种，而是竞争结构：你的客户可能在海外，但你的对手、发货地、供应链和打法仍然是中国系统。

## 来源依据

- \`SRC-POD-066\`：00:11:45 到 00:13:21 附近讨论“出海赚美金”与“最终还是中国商家竞争”。
- \`SRC-POD-066\`：00:17:28 到 00:18:01 附近讨论中国人参与的商品生意最终容易进入价格战。

## 使用场景

- 判断某个跨境项目是不是只是把国内内卷搬到海外。
- 评估出海品类是否有真实结构性差异。

## 关联单元

- [[CON-20260624-001_华人供应链竞争结构]]
- [[OPI-20260624-001_出海不是币种套利]]
- [[SOL-20260624-001_细分需求出海筛选法]]
`,
    },
    {
      dir: "概念单元",
      file: "CON-20260624-001_华人供应链竞争结构.md",
      body: `---
id: CON-20260624-001
type: 概念单元
title: 华人供应链竞争结构
source_documents:
  - SRC-POD-066
source_authors:
  - dontbesilent / 徐开源
themes:
  - 出海
  - 跨境电商
keywords:
  - 供应链
  - 价格战
  - 出海
status: 样本已核对
canonical: true
version: 1
created_at: 2026-06-24
updated_at: 2026-06-24
definition: 华人供应链竞争结构，是指目标市场在海外，但商家、货源、履约和价格竞争主要由中国供应链玩家主导的商业格局。
concept_scope: 适用于亚马逊、独立站、跨境电商、海外平台卖货和低差异化商品出海。
relationships:
  - type: 解释
    target: QST-20260624-001
    note: 解释为什么出海后仍然可能卷中国人
---

## 核心内容

这个概念提醒我们：判断出海机会时，不能只看客户在哪个国家，也要看竞争者是谁、供给从哪里来、商品是否容易复制、价格是否会被中国供应链快速打穿。

如果一个品类的主要供给仍来自同一批中国商家，那么它的海外市场并不天然更好，只是换了平台和货币单位。

## 来源依据

- \`SRC-POD-066\`：00:12:04 附近出现“出海也是赚人民币，一回事”的判断。
- \`SRC-POD-066\`：00:15:13 到 00:18:01 附近复盘多个商品品类被供应链和价格战打穿。

## 使用场景

- 出海选品前做竞争结构检查。
- 区分“海外需求真实存在”和“海外利润可持续存在”。

## 关联单元

- [[QST-20260624-001_出海后为什么还是会卷中国人]]
- [[OPI-20260624-001_出海不是币种套利]]
`,
    },
    {
      dir: "观点单元",
      file: "OPI-20260624-001_出海不是币种套利.md",
      body: `---
id: OPI-20260624-001
type: 观点单元
title: 出海不是币种套利
source_documents:
  - SRC-POD-066
source_authors:
  - dontbesilent / 徐开源
themes:
  - 出海
  - 商业判断
keywords:
  - 美金
  - 人民币
  - 竞争结构
  - 毛利
status: 样本已核对
canonical: true
version: 1
created_at: 2026-06-24
updated_at: 2026-06-24
core_claim: 出海不是把人民币收入换成美金收入，而是要找到竞争结构、需求密度和履约成本真正不同的市场。
claim_scope: 适用于跨境电商、海外独立站、海外私域和平台卖货项目判断。
why_it_matters: 如果只看汇率和客单价，容易忽略广告、库存、尾程配送、损耗和华人商家竞争，最后利润并不会比国内好。
relationships:
  - type: 回应
    target: QST-20260624-001
    note: 回应出海后为什么仍然会卷中国人
  - type: 解释
    target: CON-20260624-001
    note: 说明币种不是核心变量，竞争结构才是核心变量
---

## 核心内容

出海项目不能只看海外单价和汇率。真正要看的，是这个市场里有没有未被中国供应链充分覆盖的需求，广告和履约成本能否承受，以及商品是否会迅速被复制和打成低毛利。

如果这些条件不成立，所谓“赚美金”只是表面叙事，实际仍然是在一个高竞争、低毛利的商品系统里赚钱。

## 来源依据

- \`SRC-POD-066\`：00:10:49 到 00:12:04 附近讨论海外尾程、库存、广告和毛利。
- \`SRC-POD-066\`：00:13:09 到 00:14:35 附近讨论没有被洗过的市场与陌生细分需求。

## 使用场景

- 评估出海项目是否值得进入。
- 拆解“国内中产消失所以要出海”这类简单叙事。

## 关联单元

- [[QST-20260624-001_出海后为什么还是会卷中国人]]
- [[CON-20260624-001_华人供应链竞争结构]]
- [[SOL-20260624-001_细分需求出海筛选法]]
`,
    },
    {
      dir: "案例单元",
      file: "CAS-20260624-001_特斯拉配件出海红利衰退.md",
      body: `---
id: CAS-20260624-001
type: 案例单元
title: 特斯拉配件出海红利衰退
source_documents:
  - SRC-POD-066
source_authors:
  - dontbesilent / 徐开源
themes:
  - 出海
  - 跨境电商
  - 汽车配件
keywords:
  - 特斯拉
  - 汽车配件
  - 红利
  - 重复消费
status: 样本已核对
canonical: true
version: 1
created_at: 2026-06-24
updated_at: 2026-06-24
case_summary: 汽车配件老板早期吃到特斯拉 Model 3 / Model Y 增长红利，但随着竞争者进入、重复消费不足和价格战加剧，原来的细分机会开始衰退。
case_type: 商业案例
case_result: 从“躺着赚钱”的车型红利，转向寻找通用型、全球化、细分需求更强的产品。
relationships:
  - type: 证明
    target: OPI-20260624-001
    note: 证明出海和车型红利不能长期替代竞争结构判断
  - type: 证明
    target: CON-20260624-001
    note: 体现中国供应链进入后商品利润被压缩
---

## 案例过程

连线嘉宾做了多年特斯拉配件，早期因为 Model 3 / Model Y 的现象级增长和全球车型一致性吃到红利。但这类配件存在明显问题：新车主刚买车时愿意折腾，过了新鲜劲后重复消费不足；同时产品容易被复制，更多商家进入后利润被压低。

随后讨论转向通用型、全球化产品，比如头枕、靠枕、坐垫等，但又会面对广告成本、客单价、履约和品牌溢价难题。

## 来源依据

- \`SRC-POD-066\`：00:02:04 到 00:06:49 附近讨论特斯拉存量、重复消费和通用型产品方向。
- \`SRC-POD-066\`：00:09:03 到 00:12:04 附近讨论广告、尾程、库存、损耗和净利。

## 可复用启发

- 红利期来自供需错配，不等于长期竞争力。
- 出海品类要看重复消费、复制难度和履约成本。
- 单一车型或单一爆品增长后，往往要继续寻找更通用或更细分的需求。

## 关联单元

- [[OPI-20260624-001_出海不是币种套利]]
- [[SOL-20260624-001_细分需求出海筛选法]]
`,
    },
    {
      dir: "方案单元",
      file: "SOL-20260624-001_细分需求出海筛选法.md",
      body: `---
id: SOL-20260624-001
type: 方案单元
title: 细分需求出海筛选法
source_documents:
  - SRC-POD-066
source_authors:
  - dontbesilent / 徐开源
themes:
  - 出海
  - 需求调研
  - 选品
keywords:
  - 细分需求
  - Reddit
  - Kickstarter
  - Product Hunt
  - 私域
status: 样本已核对
canonical: true
version: 1
created_at: 2026-06-24
updated_at: 2026-06-24
solution_summary: 做出海选品时，不要先找大众品类，而要从海外生活场景、细分社区和未被中国商家充分覆盖的需求里找小而真实的机会。
applicable_stage: 出海项目筛选期
expected_outcome: 避开已被华人供应链打穿的大众商品，找到更小但利润和竞争结构更好的机会。
relationships:
  - type: 回应
    target: QST-20260624-001
    note: 给出避开出海内卷的筛选路径
  - type: 解释
    target: OPI-20260624-001
    note: 把出海判断从币种转到需求和竞争结构
---

## 操作路径

1. 先排除大众化、低差异、容易被义乌/深圳供应链快速复制的商品。
2. 再找海外原生生活场景里的细分痛点，例如船、车、户外、维修、地方平台和小众兴趣。
3. 去 Reddit、YouTube、Instagram、Kickstarter、Indiegogo、Product Hunt 等地方看真实讨论和预售数据。
4. 判断这个需求是否有中国商家大规模进入，如果已经进入，要重新评估毛利和广告成本。
5. 如果需求小但付费明确、竞争少、履约可控，可以把它当作个人财务自由型小生意，而不是平台级大赛道。

## 来源依据

- \`SRC-POD-066\`：00:26:22 到 00:28:18 附近讨论细分再细分的出海方向。
- \`SRC-POD-066\`：00:30:35 到 00:33:10 附近讨论 Reddit、Product Hunt、Kickstarter 和特斯拉汉堡托盘案例。

## 使用场景

- 跨境选品。
- 海外小众需求调研。
- 从“出海风口”改成“具体需求验证”。

## 关联单元

- [[QST-20260624-001_出海后为什么还是会卷中国人]]
- [[OPI-20260624-001_出海不是币种套利]]
- [[CAS-20260624-001_特斯拉配件出海红利衰退]]
`,
    },
  ];

  for (const unit of units) {
    writeText(unitFile(unit.dir, unit.file), unit.body);
  }
}

function writeThemeAndAssemblies(episodes) {
  writeText(
    path.join(themeRoot, "出海与细分需求.md"),
    `# 主题地图：出海与细分需求

## 主题定义

这个主题处理“出海是不是好机会”“跨境品类怎么选”“如何避开中国供应链内卷”等问题。核心不是海外市场天然更好，而是判断需求、竞争结构、履约成本和复制难度是否真的变了。

## 核心问题单元

- [[QST-20260624-001_出海后为什么还是会卷中国人]]

## 核心概念单元

- [[CON-20260624-001_华人供应链竞争结构]]

## 核心观点单元

- [[OPI-20260624-001_出海不是币种套利]]

## 核心案例单元

- [[CAS-20260624-001_特斯拉配件出海红利衰退]]

## 核心方案单元

- [[SOL-20260624-001_细分需求出海筛选法]]

## 可继续抽取的原始素材

- [[66-12 月 13 日连线汽车配件跨境电商老板-READABLE_TRANSCRIPT]]
- [[65-对话 15 年旅行社老板：从 0 到 100 的创业实录-READABLE_TRANSCRIPT]]
- [[72-12 月 4 日晚小红书直播回放-READABLE_TRANSCRIPT]]

## 常见装配路径

1. 问题：为什么出海后还是卷中国人。
2. 概念：华人供应链竞争结构。
3. 观点：出海不是币种套利。
4. 案例：特斯拉配件红利衰退。
5. 方案：从海外原生细分需求筛选机会。
`
  );

  writeText(
    path.join(themeRoot, "徐开源小宇宙72集素材主题地图.md"),
    `# 主题地图：徐开源小宇宙 72 集素材

## 主题定义

这张地图不是语义单元的最终全量抽取，而是 72 集原始转写进入内容结构化系统后的调用总图。写稿、诊断、选题装配时，先从这里定位集数，再进入内容单元或原始转写。

## 已纳入范围

- RSS 单集：72 集。
- ElevenLabs 可读转写：72 集。
- 原始副本：\`01-原始素材区/完整副本/小宇宙转写/\`。
- 来源 ID：\`SRC-POD-001\` 到 \`SRC-POD-072\`。

## 主要主题簇

${topicDefs
  .map((def) => {
    const matched = episodes.filter((episode) => inferTopics(episode).includes(def.name));
    const preview = matched.slice(0, 10).map((episode) => `  - ${sourceId(episode.index)}｜[[${episode.label}-READABLE_TRANSCRIPT]]｜${episode.title}`).join("\n");
    return `### ${def.name}\n\n${preview || "  - 待人工补充"}\n`;
  })
  .join("\n")}
### 直播问答素材

${episodes
  .filter((episode) => inferTopics(episode).includes("直播问答素材"))
  .slice(0, 20)
  .map((episode) => `- ${sourceId(episode.index)}｜[[${episode.label}-READABLE_TRANSCRIPT]]｜${episode.title}`)
  .join("\n")}

## 已校正内容单元入口

- [[小红书商业化与投流变现]]
- [[对标选择与找生意]]
- [[需求倒推与系统赚钱]]
- [[出海与细分需求]]

## 调用纪律

- 具体观点优先调用 \`02-内容单元库/\`。
- 没有内容单元时，回到对应 \`READABLE_TRANSCRIPT\`，以时间戳做来源依据。
- 新抽取单元必须写入 \`source_documents\`，并补关系与去重索引。
`
  );

  writeText(
    path.join(assemblyRoot, "2026-06-24_出海不是把人民币变美金_装配稿.md"),
    `# 选题装配：出海不是把人民币变美金

## 目标受众

正在考虑跨境电商、海外独立站、亚马逊或海外私域的人，尤其是把“国内卷，所以去海外”当成默认答案的人。

## 装配理由

这组选题能把出海热情拉回商业判断：海外客户、外币收入和更高客单价都不是充分条件，真正要看需求、竞争结构、履约成本和复制速度。

## 核心调用单元

### 问题

- [[QST-20260624-001_出海后为什么还是会卷中国人]]

### 概念

- [[CON-20260624-001_华人供应链竞争结构]]

### 观点

- [[OPI-20260624-001_出海不是币种套利]]

### 案例

- [[CAS-20260624-001_特斯拉配件出海红利衰退]]

### 方案

- [[SOL-20260624-001_细分需求出海筛选法]]

## 建议结构

1. 开头：很多人以为出海是把人民币换成美金，其实可能只是换个地方继续卷中国人。
2. 冲突：客户在海外不代表对手不在中国。
3. 展开：广告、库存、尾程、损耗和复制速度会吃掉汇率想象。
4. 案例：特斯拉配件早期吃车型红利，后期被竞争、重复消费不足和价格战拖住。
5. 方法：去海外原生社区找细分需求，优先找小而真实、竞争少、履约可控的需求。
6. 收束：出海不是逃离竞争，而是重新选择竞争结构。

## 可追加原始素材

- [[66-12 月 13 日连线汽车配件跨境电商老板-READABLE_TRANSCRIPT]]
- [[72-12 月 4 日晚小红书直播回放-READABLE_TRANSCRIPT]]
`
  );

  writeText(
    path.join(assemblyRoot, "2026-06-24_72集播客素材调用母版_装配稿.md"),
    `# 选题装配：72 集播客素材调用母版

## 目标受众

以后需要基于《徐开源小宇宙》持续写口播稿、拆选题、找案例、补观点和做内容诊断的人。

## 装配理由

72 集总时长超过 185 小时，不能每次写稿都从头听。这个母版负责把调用动作标准化：先主题定位，再调用内容单元，最后回到时间戳原文补证据。

## 调用顺序

1. 从 [[徐开源小宇宙72集素材主题地图]] 选择主题簇。
2. 如果主题已有校正单元，优先调用 \`02-内容单元库/\`。
3. 如果主题没有单元，打开 [[72集素材调用索引]] 找相关集数。
4. 从对应 \`READABLE_TRANSCRIPT\` 抽取 \`QST / CON / OPI / CAS / SOL\`。
5. 新增单元后运行关系、去重和链接脚本。

## 当前优先主题

- 小红书商业化与投流变现。
- 对标选择与找生意。
- 需求倒推与系统赚钱。
- 出海与细分需求。

## 质量要求

- 不把整段转写直接当成观点。
- 不复制长原文做口播稿。
- 每个新判断都至少回填 1 个 \`SRC-POD-###\`。
- 同主题内容先查去重候选，再决定新增、合并或保留为重复讲述。
`
  );
}

function updateStatusOverview(episodes, ledger) {
  const totalUnits = countMarkdown(path.join(systemRoot, "02-内容单元库"));
  const themes = countMarkdown(themeRoot);
  const assemblies = countMarkdown(assemblyRoot);
  const lines = [
    "# 处理状态总览",
    "",
    `最后更新：${today}`,
    "",
    "## 当前范围",
    "",
    "- 工程模式：样本模式，已完成 72 集原始素材纳入；未宣称 72 集语义全量结构化完成。",
    "- 纳入素材：`outputs/徐开源小宇宙/` 对应 RSS 共 72 集，以及 ElevenLabs `scribe_v2` 说话人分离可读转写。",
    "- 原始副本位置：`01-原始素材区/完整副本/小宇宙转写/`。",
    "- 来源 ID：`SRC-POD-001` 到 `SRC-POD-072` 与播客集数一一对应。",
    "- 当前校正样本：第 30、31、37、38、40、66 集。",
    "",
    "## 当前已完成",
    "",
    "- 工程骨架、规则文件、模板文件和脚本层已建立。",
    `- 72 个原始转写副本已复制并对齐。`,
    `- \`03-处理状态/来源注册表.csv\` 已确认 ${episodes.length} 个 \`SRC-POD-###\` 来源 ID。`,
    `- \`03-处理状态/原始素材索引.csv\` 已登记 ${ledger.rawCount} 条原始素材。`,
    `- \`03-处理状态/待处理清单.csv\` 当前剩余 ${ledger.pendingCount} 条待结构化素材。`,
    `- 已生成 ${totalUnits} 个校正版内容单元，覆盖 \`QST / CON / OPI / CAS / SOL\`。`,
    `- 已生成 ${themes} 张主题地图，新增 72 集素材总图和出海主题地图。`,
    `- 已生成 ${assemblies} 份选题装配稿，新增 72 集调用母版和出海选题装配。`,
    "- 已生成 `03-处理状态/72集素材总表.csv` 和 `00-规则与索引/72集素材调用索引.md`。",
    "- Obsidian 双链可继续通过 `fill-obsidian-links.js` 补全。",
    "",
    "## 当前未完成",
    "",
    "- 不宣称 72 集已经全部拆成内容单元。",
    `- 当前仍有 ${ledger.pendingCount} 集在待处理清单中，需要按主题批次继续抽取。`,
    "- 新增出海主题 5 个单元来自第 66 集，仍需后续用第 65、68、69、71、72 集补交叉证据。",
    "- 去重候选需要继续人工判断：完全重复和同义重复才默认合并。",
    "- 样本闸门尚未满足全量模式要求，不能直接宣称进入全量模式。",
    "",
    "## 下一步",
    "",
    "- 优先按主题抽取第二批样本：出海、直播问答、小红书内容商业化、知识付费转化。",
    "- 每批 5 到 10 集，先补内容单元，再更新主题地图和装配稿。",
    "- 运行关系、去重、链接和总览脚本，保持系统可重建。",
  ];
  writeText(path.join(stateRoot, "处理状态总览.md"), lines.join("\n"));
}

function countMarkdown(dir) {
  if (!fs.existsSync(dir)) return 0;
  let total = 0;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) total += countMarkdown(full);
    else if (entry.isFile() && entry.name.endsWith(".md")) total += 1;
  }
  return total;
}

function updateReadme() {
  writeText(
    path.join(systemRoot, "README.md"),
    `# 徐开源小宇宙内容结构化系统

这是一个用 \`dbs-content-system\` 搭建的本地内容资产工程，把《徐开源小宇宙》72 集 ElevenLabs 转写变成可追溯、可检索、可继续抽取和可重组的素材系统。

## 先看哪里

1. \`SOURCE_OF_TRUTH.md\`
2. \`AGENTS.md\`
3. \`03-处理状态/处理状态总览.md\`
4. \`00-规则与索引/72集素材调用索引.md\`
5. \`05-主题地图/徐开源小宇宙72集素材主题地图.md\`

## 当前真实基线

- RSS 单集：72 集。
- ElevenLabs 可读转写：72 集。
- 原始素材副本：72 个 \`READABLE_TRANSCRIPT.md\`。
- 来源注册：\`SRC-POD-001\` 到 \`SRC-POD-072\`，与播客集数一一对应。
- 内容单元：以 \`node 07-脚本与工具/summarize-system.js\` 输出为准。
- 主题地图：以 \`05-主题地图/\` 为准。
- 装配稿：以 \`06-选题装配/\` 为准。

## 当前核心目录

- \`00-规则与索引/\`
- \`01-原始素材区/\`
- \`02-内容单元库/\`
- \`03-处理状态/\`
- \`04-模板/\`
- \`05-主题地图/\`
- \`06-选题装配/\`
- \`07-脚本与工具/\`

## 处理入口

- 查看 72 集素材：\`00-规则与索引/72集素材调用索引.md\`
- 查看素材总表：\`03-处理状态/72集素材总表.csv\`
- 查看当前状态：\`03-处理状态/处理状态总览.md\`
- 基于真实单元重组新选题：\`node 07-脚本与工具/assemble-topic-from-units.js --title '你的选题' ...\`
- 生成关系索引：\`node 07-脚本与工具/generate-link-map.js\`
- 生成去重候选：\`node 07-脚本与工具/generate-duplicate-candidates.js\`
- 补全 \`Obsidian\` 链接：\`node 07-脚本与工具/fill-obsidian-links.js\`
- 输出系统总览：\`node 07-脚本与工具/summarize-system.js\`

## 使用边界

当前系统已经把 72 集全部纳入原始素材层，但不等于 72 集都已经完成语义单元抽取。后续写稿时，优先调用已校正内容单元；没有单元的主题，回到对应 \`READABLE_TRANSCRIPT\` 抽取新单元并补来源。
`
  );
}

function updateSourceOfTruth() {
  writeText(
    path.join(systemRoot, "SOURCE_OF_TRUTH.md"),
    `# 徐开源小宇宙内容结构化系统真源

本文件记录本工程内部的权威位置与冲突处理规则。

## 权威位置

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 工程说明 | \`README.md\` | 人类阅读入口 |
| 执行规则 | \`AGENTS.md\` | Agent 处理纪律和目录职责 |
| 当前状态 | \`03-处理状态/处理状态总览.md\` | 当前范围、已完成、未完成和下一步 |
| 72 集素材调用索引 | \`00-规则与索引/72集素材调用索引.md\` | 按主题和集数调用原始转写 |
| 72 集素材总表 | \`03-处理状态/72集素材总表.csv\` | 每集来源 ID、标题、时长、字符数、主题和路径 |
| 来源注册 | \`03-处理状态/来源注册表.csv\` | \`SRC-POD-001\` 到 \`SRC-POD-072\`，与播客集数一一对应 |
| 原始素材副本 | \`01-原始素材区/完整副本/小宇宙转写/\` | 72 个 ElevenLabs \`READABLE_TRANSCRIPT.md\` 副本，只用于回溯 |
| 内容单元 | \`02-内容单元库/\` | 当前有效的结构化内容资产 |
| 主题地图 | \`05-主题地图/\` | 按主题组织内容单元和原始素材 |
| 选题装配 | \`06-选题装配/\` | 基于内容单元重组出的表达骨架 |
| 规则文件 | \`00-规则与索引/\` | 字段、关系、去重、来源和流程规则 |
| 工具脚本 | \`07-脚本与工具/\` | 来源、索引、抽取、关系、去重、链接和总览脚本 |

## 冲突规则

- ElevenLabs 原始转写目录与本工程副本冲突时，以 \`outputs/elevenlabs/transcripts/xukaiyuan-xiaoyuzhou-20260620/days/\` 为原始转写真源。
- 原始素材与内容单元冲突时，内容单元代表当前结构化版本，原始素材保留来源证据。
- 来源 ID 与路径冲突时，以 \`03-处理状态/来源注册表.csv\` 为准。
- 内容单元之间冲突时，不直接覆盖，先写入关系或去重审计。
- 状态数字以脚本重建后的 \`03-处理状态/处理状态总览.md\` 和 \`node 07-脚本与工具/summarize-system.js\` 为准。
`
  );
}

function appendLog() {
  const logPath = path.join(stateRoot, "抽取日志.md");
  const existing = fs.existsSync(logPath) ? readText(logPath).trimEnd() : "# 抽取日志";
  const addition = [
    "",
    `## ${today} 72 集素材系统扩展`,
    "",
    "- 将《徐开源小宇宙》72 集 ElevenLabs `READABLE_TRANSCRIPT.md` 对齐到原始素材副本区。",
    "- 重建 `SRC-POD-001` 到 `SRC-POD-072` 来源注册表，使来源 ID 与播客集数一一对应。",
    "- 新增 72 集素材调用索引、素材总表和 72 集主题地图。",
    "- 从第 66 集校正抽取出海与细分需求主题的 5 个内容单元。",
  ].join("\n");
  writeText(logPath, `${existing}${addition}`);
}

function main() {
  const manifest = JSON.parse(readText(manifestPath));
  const episodes = manifest.episodes.slice().sort((a, b) => a.index - b.index);
  if (episodes.length !== 72) throw new Error(`Expected 72 episodes, got ${episodes.length}`);

  ensureDir(sourceCopyRoot);
  ensureDir(stateRoot);
  ensureDir(rulesRoot);
  ensureDir(themeRoot);
  ensureDir(assemblyRoot);

  const textStats = new Map();
  let copied = 0;
  const missing = [];

  for (const episode of episodes) {
    const src = path.join(readableDaysRoot, `${episode.label}-READABLE_TRANSCRIPT.md`);
    if (!fs.existsSync(src)) {
      missing.push(src);
      continue;
    }
    const dest = path.join(sourceCopyRoot, `${episode.label}-READABLE_TRANSCRIPT.md`);
    if (copyIfChanged(src, dest)) copied += 1;
    const text = readText(src);
    textStats.set(episode.index, { chars: stripMarkdown(text).length });
  }

  if (missing.length > 0) {
    throw new Error(`Missing readable transcripts:\n${missing.join("\n")}`);
  }

  const registryRows = makeRegistryRows(episodes);
  writeText(path.join(stateRoot, "来源注册表.csv"), toCsv(registryRows));
  writeText(path.join(stateRoot, "来源注册表_批量生成候选.csv"), toCsv(registryRows));

  const processed66 = "完整副本/小宇宙转写/66-12 月 13 日连线汽车配件跨境电商老板-READABLE_TRANSCRIPT.md";
  upsertProcessedRow(processed66, "已抽取校正样本", "样本抽取于 2026-06-24；保留出海、华人供应链竞争、细分需求和跨境选品相关单元");

  const ledger = rebuildLedgers(episodes);
  buildEpisodeTables(episodes, textStats);
  writeCuratedUnits();
  writeThemeAndAssemblies(episodes);
  updateStatusOverview(episodes, ledger);
  updateReadme();
  updateSourceOfTruth();
  appendLog();

  console.log(JSON.stringify({
    copiedOrUpdated: copied,
    episodes: episodes.length,
    sourceCopies: fs.readdirSync(sourceCopyRoot).filter((name) => name.endsWith("-READABLE_TRANSCRIPT.md")).length,
    ledger,
    totalUnits: countMarkdown(unitRoot),
    themeMaps: countMarkdown(themeRoot),
    assemblies: countMarkdown(assemblyRoot),
  }, null, 2));
}

main();
