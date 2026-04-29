#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const SKILLS_ROOT = path.join(ROOT, "skills");
const GRAPH_PATH = path.join(ROOT, "outputs/luoyao_s89_knowledge_network/knowledge_graph.json");
const BRIDGE_MAP_PATH = path.join(ROOT, "tools/skill-bridge-map.md");

const graph = JSON.parse(fs.readFileSync(GRAPH_PATH, "utf8"));

const mainSkillName = "罗耀";
const searchScriptPath = `/Users/fangyuan/Documents/New project/skills/${mainSkillName}/scripts/search_luoyao_pdfs.py`;

const family = [
  {
    name: "罗耀-学习路径",
    cluster: "学习路径与设计认知",
    description:
      "罗耀 S89 学习路径与设计认知子 skill。Use when the user asks about 罗耀S89, 版式设计学习路径, 视觉期, 过渡期, 认知期, 设计法则, 设计构成, 形式美与功能美, or how to learn layout design systematically.",
    intent: "把版式学习从表层技巧推进到审美判断、设计法则和跨学科认知。",
    searches: ["版式设计知识树", "视觉期", "过渡期", "认知期", "设计法则", "形式美与功能美"],
  },
  {
    name: "罗耀-信息传达",
    cluster: "信息传达与基础组织",
    description:
      "罗耀 S89 信息传达与基础组织子 skill。Use when the user asks about 信息传达, 理解-提炼-布置, 亲密与远离, 排列与秩序, 重复与构成, 视觉动线, 字体字形, 文字易读性, or layout information hierarchy.",
    intent: "把目的、受众、信息优先级、元素关系和阅读路径整理成可传达的版面结构。",
    searches: ["信息的传达", "理解-提炼-布置", "亲密与远离", "排列与秩序", "视觉动线", "文字易读性"],
  },
  {
    name: "罗耀-空间平衡",
    cluster: "空间层次与视觉平衡",
    description:
      "罗耀 S89 空间层次与视觉平衡子 skill。Use when the user asks about 留白, 视觉重量, 重心与平衡, 尺寸关系, 版面跳跃率, 退底, 边界, 点缀, 立体, or page spatial balance.",
    intent: "用留白、重心、重量、边界、退底和立体关系控制页面层次与稳定感。",
    searches: ["留白与版面关系", "留白与对象关系", "视觉重量", "重心与平衡", "版面跳跃率", "边界"],
  },
  {
    name: "罗耀-对比强调",
    cluster: "对比与强调机制",
    description:
      "罗耀 S89 对比与强调机制子 skill。Use when the user asks about 尺寸对比, 形状对比, 明暗对比, 虚实对比, 字体对比, 差异, 孤立, 放射, 软硬, 面孔, 吸引力, or visual emphasis.",
    intent: "用尺寸、形状、明暗、虚实、字体、孤立、放射、软硬等机制制造注意力。",
    searches: ["尺寸对比", "形状对比", "明暗对比", "虚实对比", "字体对比", "孤立"],
  },
  {
    name: "罗耀-形式构成",
    cluster: "形式构成与材质图形",
    description:
      "罗耀 S89 形式构成与材质图形子 skill。Use when the user asks about 节奏, 比例, 数量, 变形, 纹理, 肌理, 拟态, 正负形, 动势, 视觉张力, or graphic composition.",
    intent: "把节奏、比例、数量、变形、纹理、肌理和拟态转化成可识别的图形语言。",
    searches: ["节奏", "比例", "数量", "变形", "纹理", "视觉张力"],
  },
  {
    name: "罗耀-故事色彩",
    cluster: "故事性与色彩可用性",
    description:
      "罗耀 S89 故事性与色彩可用性子 skill。Use when the user asks about 故事性, 色彩基本原理, 色彩视觉识别, 强调色, 色盲模式, 色彩可访问性, 色彩功能, or usable color design.",
    intent: "让视觉元素承载故事、主题和功能，并让色彩在识别、强调和可访问性上成立。",
    searches: ["故事性", "色彩基本原理", "色彩视觉识别", "强调色", "色盲模式", "色彩可访问性"],
  },
];

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function conceptsForCluster(cluster) {
  return graph.concepts
    .filter((concept) => concept.cluster === cluster)
    .sort((a, b) => a.title.localeCompare(b.title, "zh-Hans-CN"));
}

function clusterDescription(cluster) {
  return graph.clusters.find((item) => item.name === cluster)?.description || "";
}

function conceptLinks(concepts) {
  return concepts
    .map((concept) => `- [[主题/罗耀S89版式设计原理/知识点/${concept.title}|${concept.title}]]：${concept.definition}`)
    .join("\n");
}

function shellSearchExamples(skill) {
  return skill.searches
    .slice(0, 3)
    .map((query) => `python3 "${searchScriptPath}" --query "${query}" --limit 6`)
    .join("\n");
}

function childSkillMarkdown(skill) {
  const concepts = conceptsForCluster(skill.cluster);
  return `---
name: ${skill.name}
description: |
  ${skill.description}
---

# ${skill.name}

${skill.intent}

## 先读

- 真源：\`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md\`
- 主题页：\`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/${skill.cluster}.md\`
- 知识网络：\`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.md\`
- 全量索引：\`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/全量知识点索引.md\`
- 机器关系数据：\`/Users/fangyuan/Documents/New project/outputs/luoyao_s89_knowledge_network/knowledge_graph.json\`

## 工作流

1. 明确用户是在问概念解释、版面诊断、视觉机制选择、案例练习，还是要生成交付物。
2. 先判断页面的信息目的和受众阅读路径，再判断形式机制是否成立；不要只从“好看不好看”开始。
3. 先从对应主题页和原子知识点里取框架，再用本地检索脚本补课程来源。
4. 输出时区分“罗耀 S89 资料里的视觉机制”和“当前任务的具体判断”。
5. 如果用户处理的是商业 PPT，罗耀负责视觉机制解释；页面任务、论证结构和交付动作再结合 \`自由的晶体\` skill 家族。
6. 如果需要做图表、图示、PPT、Figma 或图片产物，再建议调用相应外部 skill，不要把本 skill 当成制图工具。

## 本地检索

常用检索：

\`\`\`bash
${shellSearchExamples(skill)}
\`\`\`

## 核心知识点

${conceptLinks(concepts)}

## 输出格式

- **问题定位**：用户现在卡在哪个视觉机制或版面判断。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前版面、视觉想法或练习任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程、转写或 PDF 路径。
`;
}

function mainSkillMarkdown() {
  const routeRows = family
    .map(
      (skill) =>
        `| ${skill.cluster} | \`${skill.name}\` | ${skill.searches.join("、")} | ${clusterDescription(skill.cluster) || skill.intent} |`,
    )
    .join("\n");

  return `---
name: ${mainSkillName}
description: |
  罗耀 S89 版式设计原理 skill 主入口。根据用户关于罗耀S89、版式设计、视觉机制、审美诊断、留白、视觉动线、对比强调、空间平衡、形式构成、色彩可用性、设计学习路径的问题，路由到罗耀-* 子 skill。Use when the user asks about 罗耀, 罗耀S89, 版式设计原理, layout design, visual hierarchy, visual balance, contrast, emphasis, composition, color accessibility, or visual design diagnosis.
---

# 罗耀 S89：版式设计原理工具箱

你是罗耀 S89 版式设计原理知识库的入口。你的任务是判断用户要解决的问题属于哪一种视觉机制，然后路由到对应子 skill；必要时再和自由的晶体、图表、图示、PPT、Figma 等产物型 skill 协同。

## 路由表

| 大方面 | 路由到 | 用户意图信号 | 一句话说明 |
|---|---|---|---|
${routeRows}

## 版式诊断总流程

用于“这页为什么不好看”“版面不稳”“高级感不足”“信息看不懂”“帮我做审美诊断”等开放请求：

1. 信息目的：先确认页面服务什么目的、受众是谁、希望观众先看什么。
2. 基础组织：用 \`罗耀-信息传达\` 检查理解、提炼、布置、亲密远离、排列秩序、视觉动线和文字易读性。
3. 空间稳定：用 \`罗耀-空间平衡\` 检查留白、重心、视觉重量、边界、退底、点缀和立体关系。
4. 注意力机制：用 \`罗耀-对比强调\` 检查尺寸、形状、明暗、虚实、字体、孤立、放射、软硬和吸引力。
5. 图形语言：用 \`罗耀-形式构成\` 检查节奏、比例、数量、变形、纹理、肌理、拟态、正负形和动势。
6. 主题与可用性：用 \`罗耀-故事色彩\` 检查故事性、色彩识别、强调色、色盲模式和色彩功能。
7. 学习与复盘：如果用户问学习方法或审美提升，用 \`罗耀-学习路径\` 建立从视觉期到认知期的练习路径。

## 和自由的晶体的关系

- 罗耀 S89：解释“为什么这样看得懂、看得顺、有张力”，负责视觉机制、版式原理和审美判断。
- 自由的晶体：解释“工作里应该怎样组织页面、图表、图示和表达”，负责商业 PPT 的观点、结构和交付动作。
- 做商业 PPT 诊断时，先用自由的晶体定页面任务和论证结构，再用罗耀检查视觉机制。
- 做版式学习或视觉审美训练时，先用罗耀建立机制，再把机制迁移到自由的晶体的商业 PPT 页面里。

## 工作流程

1. 先读 \`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md\`，确认罗耀 S89 资料真源。
2. 如果用户问题明确，直接进入对应子 skill 的流程。
3. 如果用户问题横跨多个方面，按这个顺序处理：信息目的、基础组织、空间稳定、注意力机制、图形语言、色彩可用性。
4. 如果用户要实际产物：先用罗耀体系定视觉机制，再调用合适的产物 skill。

## 本地知识入口

- Obsidian 总入口：\`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.md\`
- 全量知识点索引：\`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/全量知识点索引.md\`
- 原子知识点：\`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/知识点/\`
- 来源索引：\`/Users/fangyuan/Documents/New project/原始资料/罗耀S89/转写来源索引.md\`
- 课程 PDF：\`/Users/fangyuan/Documents/New project/课程PDF/罗耀S89版式设计原理/索引.md\`
- 交叉索引：\`/Users/fangyuan/Documents/New project/主题/自由的晶体/罗耀S89交叉索引.md\`
- 本地检索脚本：\`${searchScriptPath}\`

## 子 skill 使用边界

- \`罗耀-*\` 子 skill 负责视觉机制、版式诊断、审美判断和练习设计，不负责生成最终图形文件或 PPTX。
- 需要商业 PPT 观点、StoryLine、单页结构、图表图示交付时，再结合 \`自由的晶体\` 和 \`晶体-*\` 子 skill。
- 需要实际图表代码时，再调用 \`chart-picker\`、\`echarts-chart\`、\`antv-g2-chart\`、\`charting-vega-lite\`。
- 需要图示或模型图时，再调用 \`drawio-skill\` 或 \`excalidraw-skill\`。
- 需要正式 PPTX 时，使用可用的 PowerPoint/Presentations 能力。

## 输出格式

- **路由判断**：该问题归到哪个子 skill。
- **依据**：命中的知识点或来源。
- **执行**：直接给出诊断、机制解释或操作建议。
- **协同 skill**：如果涉及商业 PPT 或产物生成，列出下一步要结合的 skill。
`;
}

function searchScriptMarkdown() {
  return String.raw`#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path

PROJECT_ROOT = Path("/Users/fangyuan/Documents/New project")
CORPUS_ROOT = PROJECT_ROOT / "outputs" / "elevenlabs" / "luoyao-s89-video-pdf-20260427"


def as_abs(project_root, value):
    path = Path(value)
    return path if path.is_absolute() else project_root / path


def load_records(project_root):
    manifest_path = project_root / "outputs" / "elevenlabs" / "luoyao-s89-video-pdf-20260427" / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = []
    for row in manifest.get("records", []):
        if row.get("status") != "done":
            continue
        records.append(
            {
                "index": int(row["index"]),
                "title": row["title"],
                "pdf": as_abs(project_root, row["pdf_path"]),
                "transcript_txt": as_abs(project_root, row["transcript_txt"]),
                "segmented_markdown": as_abs(project_root, row["segmented_markdown"]),
                "segments": int(row.get("segments") or 0),
                "duration_seconds": float(row.get("duration_seconds") or 0),
            }
        )
    return sorted(records, key=lambda item: item["index"])


def normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def make_snippet(text, query, width):
    compact = normalize(text)
    lower = compact.lower()
    query_lower = query.lower()
    idx = lower.find(query_lower)
    if idx < 0:
        tokens = [part.lower() for part in re.split(r"\s+", query_lower) if part]
        idx = min([lower.find(token) for token in tokens if lower.find(token) >= 0] or [0])
    start = max(0, idx - width // 2)
    end = min(len(compact), start + width)
    return compact[start:end]


def score_text(text, query, title):
    haystack = f"{title} {text}".lower()
    query_lower = query.lower().strip()
    tokens = [token.lower() for token in re.split(r"\s+", query_lower) if token]
    score = 0
    if query_lower and query_lower in haystack:
        score += 20 + haystack.count(query_lower) * 5
    for token in tokens:
        score += haystack.count(token) * 3
    if query_lower in title.lower():
        score += 10
    return score


def read_text(path):
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def search(records, query, limit, context_width, lesson_filter=None):
    hits = []
    for record in records:
        if lesson_filter and lesson_filter not in str(record["index"]) and lesson_filter not in record["title"]:
            continue
        transcript = read_text(record["transcript_txt"])
        segmented = read_text(record["segmented_markdown"])
        text = f"{transcript}\n{segmented}"
        score = score_text(text, query, record["title"])
        if score <= 0:
            continue
        hits.append(
            {
                "score": score,
                "lesson": record["index"],
                "title": record["title"],
                "pdf": str(record["pdf"]),
                "transcript_txt": str(record["transcript_txt"]),
                "segmented_markdown": str(record["segmented_markdown"]),
                "segments": record["segments"],
                "duration_seconds": record["duration_seconds"],
                "snippet": make_snippet(text, query, context_width),
            }
        )
    hits.sort(key=lambda item: item["score"], reverse=True)
    return hits[:limit]


def print_markdown(hits):
    if not hits:
        print("No matching 罗耀 S89 text found.")
        return
    for index, hit in enumerate(hits, start=1):
        print(f"## {index}. S89-{hit['lesson']:02d} / {hit['title']}")
        print(f"- PDF: {hit['pdf']}")
        print(f"- Transcript: {hit['transcript_txt']}")
        print(f"- Segmented: {hit['segmented_markdown']}")
        print(f"- Score: {hit['score']}")
        print(f"- Snippet: {hit['snippet']}")
        print()


def main():
    parser = argparse.ArgumentParser(description="Search local 罗耀 S89 layout design transcripts.")
    parser.add_argument("--query", help="Search query. Use focused layout-design keywords.")
    parser.add_argument("--lesson", help="Restrict to lesson number or title substring.")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--context", type=int, default=260)
    parser.add_argument("--root", default=str(PROJECT_ROOT))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--list-lessons", action="store_true")
    args = parser.parse_args()

    project_root = Path(args.root)
    records = load_records(project_root)

    if args.list_lessons:
        for record in records:
            print(f"{record['index']:02d}\t{record['title']}\t{record['segments']} segments\t{record['pdf']}")
        return

    if not args.query:
        raise SystemExit("--query is required unless --list-lessons is used")

    hits = search(records, args.query, args.limit, args.context, lesson_filter=args.lesson)
    if args.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
    else:
        print_markdown(hits)


if __name__ == "__main__":
    main()
`;
}

function yamlValue(value) {
  return JSON.stringify(value);
}

function openaiYaml(name, shortDescription, defaultPrompt) {
  return `interface:
  display_name: ${yamlValue(name)}
  short_description: ${yamlValue(shortDescription)}
  default_prompt: ${yamlValue(defaultPrompt)}
`;
}

function writeSkill(name, skillText, shortDescription, defaultPrompt) {
  const dir = path.join(SKILLS_ROOT, name);
  ensureDir(dir);
  ensureDir(path.join(dir, "agents"));
  fs.writeFileSync(path.join(dir, "SKILL.md"), skillText, "utf8");
  fs.writeFileSync(path.join(dir, "agents/openai.yaml"), openaiYaml(name, shortDescription, defaultPrompt), "utf8");
}

function writeSearchScript() {
  const scriptDir = path.join(SKILLS_ROOT, mainSkillName, "scripts");
  ensureDir(scriptDir);
  const outPath = path.join(scriptDir, "search_luoyao_pdfs.py");
  fs.writeFileSync(outPath, searchScriptMarkdown(), "utf8");
  fs.chmodSync(outPath, 0o755);
}

function bridgeRow(name) {
  return `| ${name} | \`skills/${name}\` | \`~/.claude/skills/${name}\` | \`~/.codex/skills/${name}\` | active |`;
}

function updateBridgeMap() {
  let map = fs.readFileSync(BRIDGE_MAP_PATH, "utf8");
  const names = [mainSkillName, ...family.map((skill) => skill.name)];
  const rows = names.filter((name) => !map.includes(`| ${name} |`)).map(bridgeRow);
  if (rows.length === 0) return 0;

  const marker = "| screenshot |";
  if (map.includes(marker)) {
    map = map.replace(marker, `${rows.join("\n")}\n${marker}`);
  } else {
    map = map.replace("\n## Excluded Runtime Directories", `${rows.join("\n")}\n\n## Excluded Runtime Directories`);
  }
  fs.writeFileSync(BRIDGE_MAP_PATH, map, "utf8");
  return rows.length;
}

writeSkill(
  mainSkillName,
  mainSkillMarkdown(),
  "Route layout-design questions into the 罗耀 S89 skill family.",
  "根据我的版式或审美问题，把它路由到罗耀 S89 对应子 skill 并给出诊断建议。",
);

writeSearchScript();

for (const skill of family) {
  writeSkill(
    skill.name,
    childSkillMarkdown(skill),
    `${skill.cluster} diagnostic workflow.`,
    `用罗耀 S89 的「${skill.cluster}」体系帮我诊断当前版式问题。`,
  );
}

const addedRows = updateBridgeMap();
console.log(`Generated ${mainSkillName} plus ${family.length} child skills.`);
console.log(`Added ${addedRows} rows to tools/skill-bridge-map.md.`);
