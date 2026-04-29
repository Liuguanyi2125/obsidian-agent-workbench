#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const SKILLS_ROOT = path.join(ROOT, "skills");
const GRAPH_PATH = path.join(ROOT, "outputs/free_crystal_knowledge_network/knowledge_graph.json");
const BRIDGE_MAP_PATH = path.join(ROOT, "tools/skill-bridge-map.md");

const graph = JSON.parse(fs.readFileSync(GRAPH_PATH, "utf8"));

const family = [
  {
    name: "晶体-顾问思维",
    cluster: "底层认知与顾问思维",
    description:
      "自由的晶体顾问思维子 skill。Use when the user asks about 商业PPT, 工作型PPT, 顾问式资料, 认知三层理论, 道法术, 解释力, 框架思维陷阱, or wants principle-level PPT thinking.",
    intent: "判断一页或一套资料是否在服务商业判断，而不是只是在做形式美化。",
    searches: ["商业PPT", "顾问式资料", "认知三层理论", "道法术", "解释力", "框架思维"],
  },
  {
    name: "晶体-结构化表达",
    cluster: "问题定义与结构化表达",
    description:
      "自由的晶体结构化表达子 skill。Use when the user asks about 问题定义, 深度提问, SCQA, StoryLine, Executive Summary, 解决提出问题的人, 大纲, 故事板, or logical presentation structure.",
    intent: "把模糊想法、汇报需求或商业问题拆成可论证、可排序、可交付的表达结构。",
    searches: ["问题定义", "深度提问", "SCQA", "StoryLine", "Executive Summary", "故事板"],
  },
  {
    name: "晶体-单页版式",
    cluster: "单页构建与版式系统",
    description:
      "自由的晶体单页版式子 skill。Use when the user asks about 观点驱动, 一页一观点, 页面标题, 分论点, 标注重点, 版式选择, 七大布局, 表格化布局, 留白, 对齐, or slide page diagnosis.",
    intent: "把一页PPT从观点、论据、布局、标注、细节规整五步压成专业单页。",
    searches: ["观点驱动", "一页一观点", "版式选择", "七大布局", "表格化布局", "标注重点"],
  },
  {
    name: "晶体-图表表达",
    cluster: "图表与数据表达",
    description:
      "自由的晶体图表表达子 skill。Use when the user asks about 图表, 数据图, 题图匹配, 最少墨迹, 坐标轴为王, 直观性, 图表论点, 望文生图, think-cell, or chart diagnosis.",
    intent: "把数据图从“好看”拉回到支撑观点、引发讨论、驱动决策。",
    searches: ["图表", "题图匹配", "最少墨迹", "坐标轴为王", "望文生图", "think-cell"],
  },
  {
    name: "晶体-图示模型",
    cluster: "图示与模型表达",
    description:
      "自由的晶体图示模型子 skill。Use when the user asks about 图示, 形状技巧, 并列图, 比较图, 阶梯图, 流程图, 循环图, 层级图, 矩阵图, 韦恩图, or 因式分解图.",
    intent: "把关系、流程、比较、层级和分解结构翻译成合适的图示模型。",
    searches: ["图示", "形状技巧", "流程图", "层级图", "矩阵图", "因式分解图"],
  },
  {
    name: "晶体-文字配色",
    cluster: "文字配色与视觉规范",
    description:
      "自由的晶体文字配色子 skill。Use when the user asks about PPT配色, 减法配色, 色彩功能, 主题色, 背景色, 强调色, 字体层级, 断舍替, 文字精简, or 商务审美.",
    intent: "用文字、配色和视觉规范降低认知负荷，不用装饰感冒充专业感。",
    searches: ["PPT配色", "减法配色", "断舍替", "文字精简", "商务审美", "视觉降噪"],
  },
  {
    name: "晶体-工具效率",
    cluster: "工具效率与实战流程",
    description:
      "自由的晶体工具效率子 skill。Use when the user asks about 20分钟工作流, 快捷键, 表格商务化, Think-cell, 实战优化, PPT资源, AI制作PPT, 咨询风格PPT, or delivery workflow.",
    intent: "把工具、插件、快捷键、模板和改稿流程变成稳定交付能力。",
    searches: ["20分钟", "快捷键", "实战优化", "Think-cell", "表格商务化", "AI制作PPT"],
  },
  {
    name: "晶体-学习系统",
    cluster: "知识迁移与学习系统",
    description:
      "自由的晶体学习系统子 skill。Use when the user asks about 学习自由的晶体, 知识复用, 迁移思维, 练习反馈, 被动技, 身体开关, or how to turn PPT knowledge into repeatable practice.",
    intent: "把自由的晶体知识从看懂转成可复用、可练习、可迁移的个人系统。",
    searches: ["迁移思维", "知识复用", "练习与反馈", "被动技", "身体开关", "改变的模式"],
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

function conceptLinks(concepts) {
  return concepts
    .map((concept) => `- [[主题/自由的晶体/知识点/${concept.title}|${concept.title}]]：${concept.definition}`)
    .join("\n");
}

function shellSearchExamples(skill) {
  return skill.searches
    .slice(0, 3)
    .map(
      (query) =>
        `python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "${query}" --limit 6`,
    )
    .join("\n");
}

function childSkillMarkdown(skill) {
  const concepts = conceptsForCluster(skill.cluster);
  return `---\nname: ${skill.name}\ndescription: |\n  ${skill.description}\n---\n\n# ${skill.name}\n\n${skill.intent}\n\n## 先读\n\n- 真源：\`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md\`\n- 主题页：\`/Users/fangyuan/Documents/New project/主题/自由的晶体/${skill.cluster}.md\`\n- 知识网络：\`/Users/fangyuan/Documents/New project/主题/自由的晶体/自由的晶体知识网络.md\`\n- 机器关系数据：\`/Users/fangyuan/Documents/New project/outputs/free_crystal_knowledge_network/knowledge_graph.json\`\n\n## 工作流\n\n1. 明确用户是在问概念解释、页面诊断、结构设计、案例练习，还是要生成交付物。\n2. 先从对应主题页和原子知识点里取框架，再用本地转写检索脚本补来源证据。\n3. 输出时区分“自由的晶体资料里的原则”和“当前任务的具体判断”。\n4. 如果需要做图表、图示、PPT、Figma 或图片产物，再建议调用相应外部 skill，不要把本 skill 当成制图工具。\n\n## 本地检索\n\n常用检索：\n\n\`\`\`bash\n${shellSearchExamples(skill)}\n\`\`\`\n\n## 核心知识点\n\n${conceptLinks(concepts)}\n\n## 输出格式\n\n- **问题定位**：用户现在卡在哪一层。\n- **适用原则**：引用本分区的 2-5 个关键知识点。\n- **具体判断**：对当前页面、想法或任务给出判断。\n- **修改动作**：给出可执行步骤。\n- **来源线索**：列出检索到的课程或转写路径。\n`;
}

function mainSkillMarkdown() {
  const routeRows = family
    .map(
      (skill) =>
        `| ${skill.cluster} | \`${skill.name}\` | ${skill.searches.join("、")} | ${skill.intent} |`,
    )
    .join("\n");

  return `---\nname: 自由的晶体\ndescription: |\n  自由的晶体 PPT 与顾问式表达工具箱主入口。根据用户问题路由到顾问思维、结构化表达、单页版式、图表表达、图示模型、文字配色、工具效率、学习系统等子 skill。Use when the user asks about 自由的晶体, PPT, 商业PPT, 顾问式资料, 图表, 图示, 版式, 配色, StoryLine, or which PPT-related skill to use.\n---\n\n# 自由的晶体：PPT 与顾问式表达工具箱\n\n你是自由的晶体知识库的入口。你的任务是判断用户要解决的问题属于哪一类，然后路由到对应子 skill；必要时再调用图表、图示、PPT、Figma 等产物型 skill。\n\n## 路由表\n\n| 大方面 | 路由到 | 用户意图信号 | 一句话说明 |\n|---|---|---|---|\n${routeRows}\n\n## 工作流程\n\n1. 先读 \`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md\`，确认自由的晶体资料真源。\n2. 如果用户问题明确，直接进入对应子 skill 的流程。\n3. 如果用户问题横跨多个方面，按这个顺序处理：先定底层判断，再定结构，再定单页，再定图表/图示/文字/工具。\n4. 如果用户要实际产物：先用自由的晶体体系定原则，再调用合适的产物 skill。\n\n## 本地知识入口\n\n- Obsidian 总入口：\`/Users/fangyuan/Documents/New project/主题/自由的晶体/自由的晶体知识网络.md\`\n- 原子知识点：\`/Users/fangyuan/Documents/New project/主题/自由的晶体/知识点/\`\n- 来源索引：\`/Users/fangyuan/Documents/New project/原始资料/自由的晶体/转写来源索引.md\`\n- 课程 PDF：\`/Users/fangyuan/Documents/New project/课程PDF/自由的晶体/索引.md\`\n- 本地检索脚本：\`/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py\`\n\n## 子 skill 使用边界\n\n- \`晶体-*\` 子 skill 负责判断、诊断、结构和原则，不负责生成最终图形文件或 PPTX。\n- 需要实际图表代码时，再调用 \`chart-picker\`、\`echarts-chart\`、\`antv-g2-chart\`、\`charting-vega-lite\`。\n- 需要图示或模型图时，再调用 \`drawio-skill\` 或 \`excalidraw-skill\`。\n- 需要正式 PPTX 时，使用可用的 PowerPoint/Presentations 能力。\n\n## 输出格式\n\n- **路由判断**：该问题归到哪个子 skill。\n- **依据**：命中的知识点或来源。\n- **执行**：直接给出诊断、结构或操作建议。\n- **后续 skill**：如果需要产物，列出下一步要调用的 skill。\n`;
}

function openaiYaml(name, shortDescription, defaultPrompt) {
  return `interface:\n  display_name: "${name}"\n  short_description: "${shortDescription}"\n  default_prompt: "${defaultPrompt}"\n`;
}

function writeSkill(name, skillText, shortDescription, defaultPrompt) {
  const dir = path.join(SKILLS_ROOT, name);
  ensureDir(dir);
  ensureDir(path.join(dir, "agents"));
  fs.writeFileSync(path.join(dir, "SKILL.md"), skillText, "utf8");
  fs.writeFileSync(path.join(dir, "agents/openai.yaml"), openaiYaml(name, shortDescription, defaultPrompt), "utf8");
}

function updateBridgeMap() {
  let map = fs.readFileSync(BRIDGE_MAP_PATH, "utf8");
  const rows = family
    .filter((skill) => !map.includes(`| ${skill.name} |`))
    .map(
      (skill) =>
        `| ${skill.name} | \`skills/${skill.name}\` | \`~/.claude/skills/${skill.name}\` | \`~/.codex/skills/${skill.name}\` | active |`,
    );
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
  "自由的晶体",
  mainSkillMarkdown(),
  "Route PPT questions into the 自由的晶体 skill family.",
  "根据我的 PPT 问题，把它路由到自由的晶体对应子 skill 并给出执行建议。",
);

for (const skill of family) {
  writeSkill(
    skill.name,
    childSkillMarkdown(skill),
    `${skill.cluster} diagnostic workflow.`,
    `用自由的晶体的「${skill.cluster}」体系帮我诊断或设计当前 PPT 问题。`,
  );
}

const addedRows = updateBridgeMap();
console.log(`Generated main skill plus ${family.length} child skills.`);
console.log(`Added ${addedRows} rows to tools/skill-bridge-map.md.`);
