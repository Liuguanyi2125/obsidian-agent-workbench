#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const SKILLS_ROOT = path.join(ROOT, "skills");
const GRAPH_PATH = path.join(ROOT, "outputs/free_crystal_knowledge_network/knowledge_graph.json");
const BRIDGE_MAP_PATH = path.join(ROOT, "tools/skill-bridge-map.md");
const QWEN_OVERVIEW_PATH = path.join(
  ROOT,
  "outputs/qwen/free-crystal-video-understanding-20260504/课程总览.qwen.md",
);
const QWEN_INDEX_PATH = path.join(
  ROOT,
  "outputs/qwen/free-crystal-video-understanding-20260504/video-index.qwen.md",
);
const QWEN_MANIFEST_PATH = path.join(
  ROOT,
  "outputs/qwen/free-crystal-video-understanding-20260504/manifest.json",
);

const graph = JSON.parse(fs.readFileSync(GRAPH_PATH, "utf8"));

const family = [
  {
    name: "晶体-顾问思维",
    cluster: "底层认知与顾问思维",
    module: "顾问思维底层代码（认知篇）",
    description:
      "自由的晶体顾问思维子 skill。Use when the user asks about 商业PPT, 工作型PPT, 顾问式资料, 认知三层理论, 道法术, 解释力, 框架思维陷阱, or wants principle-level PPT thinking. Anchored to the 2026-05-04 qwen 101-lecture overview.",
    intent: "判断一页或一套资料是否在服务商业判断，而不是只是在做形式美化。",
    cross: ["问题定义与结构化表达", "图示与模型表达", "知识迁移与学习系统"],
    anchors: [
      "【100个思考锦囊002】用被动技生存",
      "【100个思考锦囊003】没有标准答案的问题",
      "【100个思考锦囊007】增强对世界的“解释力”",
      "【100个思考锦囊011】被严重低估的SCQA模型",
      "【100个思考锦囊014】解决问题≈解决提出问题的人",
      "【100个思考锦囊017】“全局解”和“杠杆解”思维",
      "【100个思考锦囊018】商业人士如何利用AI制作PPT",
      "【100个思考锦囊019】设计你的深度思考“身体开关”",
    ],
    searches: ["商业PPT", "顾问式资料", "认知三层理论", "道法术", "解释力", "框架思维"],
  },
  {
    name: "晶体-结构化表达",
    cluster: "问题定义与结构化表达",
    module: "逻辑架构与故事线（结构篇）",
    description:
      "自由的晶体结构化表达子 skill。Use when the user asks about 问题定义, 深度提问, SCQA, StoryLine, Executive Summary, 解决提出问题的人, 大纲, 故事板, or logical presentation structure. Anchored to the 2026-05-04 qwen 101-lecture overview.",
    intent: "把模糊想法、汇报需求或商业问题拆成可论证、可排序、可交付的表达结构。",
    cross: ["底层认知与顾问思维", "单页构建与版式系统", "图示与模型表达"],
    anchors: [
      "【100个思考锦囊010】演示的“积木法则”",
      "【100个思考锦囊011】被严重低估的SCQA模型",
      "【100个思考锦囊012】如何深度提问",
      "【100个思考锦囊013】框架思维无用论",
      "【故事线1】用故事板呈StoryLine，实现Executive summary功能",
      "【故事线2】StoryLine 之 PPT 大纲故事线与页面结构的联动",
      "【100个思考锦囊014】解决问题≈解决提出问题的人",
    ],
    searches: ["问题定义", "深度提问", "SCQA", "StoryLine", "Executive Summary", "故事板"],
  },
  {
    name: "晶体-单页版式",
    cluster: "单页构建与版式系统",
    module: "单页工程与版式系统（骨架篇）",
    description:
      "自由的晶体单页版式子 skill。Use when the user asks about 观点驱动, 一页一观点, 页面标题, 分论点, 标注重点, 版式选择, 七大布局, 表格化布局, 留白, 对齐, or slide page diagnosis. Anchored to the 2026-05-04 qwen 101-lecture overview.",
    intent: "把一页PPT从观点、论据、布局、标注、细节规整五步压成专业单页。",
    cross: ["问题定义与结构化表达", "图表与数据表达", "文字配色与视觉规范", "工具效率与实战流程"],
    anchors: [
      "【版式篇1】快速制作商业PPT的行军装备--你没见过的商业PPT版式运用",
      "【版式篇2】商业顾问PPT模板奥义（上）",
      "【版式篇3】关于商业PPT模板几个问题的回答",
      "【版式篇4】商业顾问PPT模板奥义（中）",
      "【版式篇5】商业顾问PPT版式奥义（下）",
      "【版式篇6】最深刻的PPT版式理解",
      "【实战篇6】鉴赏和优化一页经典商业PPT幻灯片",
      "【实战篇9】商业顾问实战优化一页PPT",
      "【实战篇12】实战修改一页工作型PPT（数据图表）",
      "【技巧篇3】你不知道的PPT网格化布局思路",
      "【技巧篇6】6分钟完成PPT默认表格商务化调整",
    ],
    searches: ["观点驱动", "一页一观点", "版式选择", "七大布局", "表格化布局", "标注重点"],
  },
  {
    name: "晶体-图表表达",
    cluster: "图表与数据表达",
    module: "数据可视化与图表修辞（证据篇）",
    description:
      "自由的晶体图表表达子 skill。Use when the user asks about 图表, 数据图, 题图匹配, 最少墨迹, 坐标轴为王, 直观性, 图表论点, 望文生图, think-cell, or chart diagnosis. Anchored to the 2026-05-04 qwen 101-lecture overview.",
    intent: "把数据图从“好看”拉回到支撑观点、引发讨论、驱动决策。",
    cross: ["问题定义与结构化表达", "单页构建与版式系统", "图示与模型表达", "工具效率与实战流程"],
    anchors: [
      "【PPT图表篇】2.概述篇",
      "【PPT图表篇】3.1原则1：题图匹配",
      "【PPT图表篇】3.2原则2：最少墨迹（下）",
      "【PPT图表篇】3.4原则4：坐标轴为王（上）",
      "【PPT图表篇】4.1案例篇：望文生图1",
      "【PPT图表篇】4.3案例篇：望文生图3",
      "【实战篇1】挑战二十分钟制作一页工作型PPT＃像咨询顾问一样画片子【重制版】",
      "【实战篇3】商业顾问式PPT图表修改",
      "【实战篇8】商业顾问式PPT图表修改",
      "【实战篇10】商业PPT观点驱动思维(下)—两种咨询风格优化一页PPT",
      "【实战篇11】商业PPT“图表篇”(序章)",
      "【实战篇13】实战修改一页工作型PPT（数据图表2）",
    ],
    searches: ["图表", "题图匹配", "最少墨迹", "坐标轴为王", "望文生图", "think-cell"],
  },
  {
    name: "晶体-图示模型",
    cluster: "图示与模型表达",
    module: "定性逻辑与模型图示（逻辑篇）",
    description:
      "自由的晶体图示模型子 skill。Use when the user asks about 图示, 形状技巧, 并列图, 比较图, 阶梯图, 流程图, 循环图, 层级图, 矩阵图, 韦恩图, or 因式分解图. Anchored to the 2026-05-04 qwen 101-lecture overview.",
    intent: "把关系、流程、比较、层级和分解结构翻译成合适的图示模型。",
    cross: ["问题定义与结构化表达", "图表与数据表达", "单页构建与版式系统"],
    anchors: [
      "【100个思考锦囊020】一个很有趣的思考模型",
      "【PPT图表篇】3.2原则2：最少墨迹（下）",
      "【PPT图表篇】3.4原则4：坐标轴为王（上）",
      "【图示篇2】PPT图示_模型の奥义—迄今含金量最高的一期",
      "【技巧篇5】三分钟绘制正态分布图",
      "【技巧篇4】三分钟绘制PPT螺旋图",
      "【PPT图表篇】4.1案例篇：望文生图1",
      "【PPT图表篇】4.3案例篇：望文生图3",
    ],
    searches: ["图示", "形状技巧", "流程图", "层级图", "矩阵图", "因式分解图"],
  },
  {
    name: "晶体-文字配色",
    cluster: "文字配色与视觉规范",
    module: "视觉规范与极致效率（表现篇）",
    description:
      "自由的晶体文字配色子 skill。Use when the user asks about PPT配色, 减法配色, 色彩功能, 主题色, 背景色, 强调色, 字体层级, 断舍替, 文字精简, or 商务审美. Anchored to the 2026-05-04 qwen 101-lecture overview.",
    intent: "用文字、配色和视觉规范降低认知负荷，不用装饰感冒充专业感。",
    cross: ["单页构建与版式系统", "图表与数据表达"],
    anchors: [
      "【颜色篇专享1】工作型PPT：用减法思维实现专业配色",
      "【PPT配色完结篇】AI无法理解的商业PPT配色规范",
      "【版式篇3】关于商业PPT模板几个问题的回答",
      "【技巧篇6】6分钟完成PPT默认表格商务化调整",
      "【荣耀时刻1】自由的晶体的荣誉周报发布啦，统计时间：2023年6月19日-6月25日",
      "【文字篇1】“断舍替”PPT文字精简思路",
    ],
    searches: ["PPT配色", "减法配色", "断舍替", "文字精简", "商务审美", "视觉降噪"],
  },
  {
    name: "晶体-工具效率",
    cluster: "工具效率与实战流程",
    module: "视觉规范与极致效率（表现篇）",
    description:
      "自由的晶体工具效率子 skill。Use when the user asks about 20分钟工作流, 快捷键, 表格商务化, Think-cell, 实战优化, PPT资源, AI制作PPT, 咨询风格PPT, or delivery workflow. Anchored to the 2026-05-04 qwen 101-lecture overview.",
    intent: "把工具、插件、快捷键、模板和改稿流程变成稳定交付能力。",
    cross: ["单页构建与版式系统", "图表与数据表达", "文字配色与视觉规范"],
    anchors: [
      "【think-cell篇1】用Think-cell制作PPT高级商务图表【导入篇】",
      "【think-cell篇7】THINK-CELL柱自定义样式",
      "【think-cell篇8】堆积柱状图可视化技巧",
      "【think-cell篇9】堆积柱状图可视化进阶篇",
      "【think-cell篇10】Think-tell14新功能应用案例",
      "【版式篇2】商业顾问PPT模板奥义（上）",
      "【版式篇5】商业顾问PPT版式奥义（下）",
      "【技巧篇2】PPT快捷键让你鼠标0移动完成PPT",
      "【技巧篇3】你不知道的PPT网格化布局思路",
      "【技巧篇6】6分钟完成PPT默认表格商务化调整",
      "【介绍2个工作型PPT资源网站】",
    ],
    searches: ["20分钟", "快捷键", "实战优化", "Think-cell", "表格商务化", "AI制作PPT"],
  },
  {
    name: "晶体-学习系统",
    cluster: "知识迁移与学习系统",
    module: "视觉规范与极致效率（表现篇）",
    description:
      "自由的晶体学习系统子 skill。Use when the user asks about 学习自由的晶体, 知识复用, 迁移思维, 练习反馈, 被动技, 身体开关, or how to turn PPT knowledge into repeatable practice. Anchored to the 2026-05-04 qwen 101-lecture overview.",
    intent: "把自由的晶体知识从看懂转成可复用、可练习、可迁移的个人系统。",
    cross: ["底层认知与顾问思维", "工具效率与实战流程", "文字配色与视觉规范"],
    anchors: ["【荣耀时刻2】UP主荣誉周报发布！自由的晶体的本周关键词是：十分好评"],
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

function bullets(items, prefix = "- ") {
  return items.map((item) => `${prefix}${item}`).join("\n");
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
  return `---\nname: ${skill.name}\ndescription: |\n  ${skill.description}\n---\n\n# ${skill.name}\n\n${skill.intent}\n\n## 先读\n\n- 真源：\`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md\`\n- 2026-05-04 qwen 总览：\`${QWEN_OVERVIEW_PATH}\`\n- 2026-05-04 qwen 视频索引：\`${QWEN_INDEX_PATH}\`\n- 主题页：\`/Users/fangyuan/Documents/New project/主题/自由的晶体/${skill.cluster}.md\`\n- 知识网络：\`/Users/fangyuan/Documents/New project/主题/自由的晶体/自由的晶体知识网络.md\`\n- 机器关系数据：\`/Users/fangyuan/Documents/New project/outputs/free_crystal_knowledge_network/knowledge_graph.json\`\n\n## 模块定位\n\n- **6 模块**：${skill.module}\n- **主分区**：${skill.cluster}\n- **常见交叉分区**：${skill.cross.join("、")}\n- **交叉规则**：主分区负责定判断，交叉分区负责修正和扩展，不要反客为主。\n\n## Lesson 锚点\n\n${bullets(skill.anchors)}\n\n## 工作流\n\n1. 先读 qwen 总览和视频索引，确认这个分区在 101 讲里的角色。\n2. 再从对应主题页和原子知识点里取框架，用本地转写检索脚本补来源证据。\n3. 输出时区分“自由的晶体资料里的原则”和“当前任务的具体判断”；若跨分区，先给主判断，再补交叉分区修正。\n4. 如果需要做图表、图示、PPT、Figma 或图片产物，再建议调用相应外部 skill，不要把本 skill 当成制图工具。\n\n## 本地检索\n\n常用检索：\n\n\`\`\`bash\n${shellSearchExamples(skill)}\n\`\`\`\n\n## 核心知识点\n\n${conceptLinks(concepts)}\n\n## 输出格式\n\n- **问题定位**：用户现在卡在哪一层。\n- **适用原则**：引用本分区的 2-5 个关键知识点。\n- **具体判断**：对当前页面、想法或任务给出判断。\n- **修改动作**：给出可执行步骤。\n- **来源线索**：列出检索到的课程或转写路径。\n`;
}

function mainSkillMarkdown() {
  const routeRows = family
    .map(
      (skill) =>
        `| ${skill.module} | ${skill.cluster} | \`${skill.name}\` | ${skill.anchors.slice(0, 4).join("、")} | ${skill.cross.join("、")} | ${skill.intent} |`,
    )
    .join("\n");

  return `---\nname: 自由的晶体\ndescription: |\n  自由的晶体 PPT 与顾问式表达工具箱主入口。根据 2026-05-04 的 qwen 101 讲总览路由到顾问思维、结构化表达、单页版式、图表表达、图示模型、文字配色、工具效率、学习系统等子 skill。Use when the user asks about 自由的晶体, PPT, 商业PPT, 顾问式资料, 图表, 图示, 版式, 配色, StoryLine, 101讲, qwen 总览, or which PPT-related skill to use.\n---\n\n# 自由的晶体：PPT 与顾问式表达工具箱\n\n你是自由的晶体知识库的入口。先读 2026-05-04 的 qwen 总览和视频索引，再判断用户要解决的问题属于哪一类；先定主分区，再补交叉分区。\n\n## 101 讲新总览\n\n- **总判断**：这套课程不是只教 PPT 好看，而是在训练商业顾问式的结构化思维与可视化表达。\n- **6 模块**：顾问思维底层代码（认知篇）、逻辑架构与故事线（结构篇）、单页工程与版式系统（骨架篇）、数据可视化与图表修辞（证据篇）、定性逻辑与模型图示（逻辑篇）、视觉规范与极致效率（表现篇）。\n- **8 分区**：底层认知与顾问思维、问题定义与结构化表达、单页构建与版式系统、图表与数据表达、图示与模型表达、文字配色与视觉规范、工具效率与实战流程、知识迁移与学习系统。\n- **路由原则**：先判主机制，再看交叉覆盖；不要因为页面“看起来像配色问题”就直接跳到配色，先看它是不是观点、结构或图表问题。\n\n## 路由表\n\n| 6 模块 | 主分区 | 路由到 | 典型 lesson 锚点 | 常见交叉分区 | 一句话说明 |\n|---|---|---|---|---|---|\n${routeRows}\n\n## 路由顺序\n\n1. 先判断是观点/判断问题，还是结构/页面/图表/图示/文字/工具问题。\n2. 再定主分区；如果跨两个分区，先用主分区给出主判断，再补交叉分区的修正。\n3. 开放式“美化”“高级感”“专业感”请求，默认先回到观点与结构，不直接从装饰入手。\n4. 要实际产物时，先用自由的晶体体系定原则，再调用合适的产物 skill。\n\n## 本地知识入口\n\n- qwen 课程总览：\`${QWEN_OVERVIEW_PATH}\`\n- qwen 视频索引：\`${QWEN_INDEX_PATH}\`\n- qwen manifest：\`${QWEN_MANIFEST_PATH}\`\n- Obsidian 总入口：\`/Users/fangyuan/Documents/New project/主题/自由的晶体/自由的晶体知识网络.md\`\n- 图示案例库：\`/Users/fangyuan/Documents/New project/主题/自由的晶体/图示结构案例库.md\`\n- 原子知识点：\`/Users/fangyuan/Documents/New project/主题/自由的晶体/知识点/\`\n- 来源索引：\`/Users/fangyuan/Documents/New project/原始资料/自由的晶体/转写来源索引.md\`\n- 补充案例原始资料：\`/Users/fangyuan/Documents/New project/原始资料/自由的晶体/图示案例20241014（分享）/索引.md\`\n- 课程 PDF：\`/Users/fangyuan/Documents/New project/课程PDF/自由的晶体/索引.md\`\n- 本地检索脚本：\`/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py\`\n\n## 子 skill 使用边界\n\n- \`晶体-*\` 子 skill 负责判断、诊断、结构和原则，不负责生成最终图形文件或 PPTX。\n- 需要实际图表代码时，再调用 \`chart-picker\`、\`echarts-chart\`、\`antv-g2-chart\`、\`charting-vega-lite\`。\n- 需要图示或模型图时，再调用 \`drawio-skill\` 或 \`excalidraw-skill\`。\n- 需要正式 PPTX 时，使用可用的 PowerPoint/Presentations 能力。\n\n## 输出格式\n\n- **路由判断**：该问题归到哪个子 skill。\n- **依据**：命中的知识点或来源。\n- **执行**：直接给出诊断、结构或操作建议。\n- **后续 skill**：如果需要产物，列出下一步要调用的 skill。\n`;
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
  "Route PPT questions through the 2026-05-04 qwen 101-lecture router.",
  "先读自由的晶体 2026-05-04 的 qwen 总览和视频索引，再把我的 PPT 问题路由到对应子 skill 并给出执行建议。",
);

for (const skill of family) {
  writeSkill(
    skill.name,
    childSkillMarkdown(skill),
    `${skill.cluster} diagnostic workflow anchored to qwen 2026-05-04.`,
    `先读 qwen 总览与视频索引，再用自由的晶体的「${skill.cluster}」体系帮我诊断或设计当前 PPT 问题。`,
  );
}

const addedRows = updateBridgeMap();
console.log(`Generated main skill plus ${family.length} child skills.`);
console.log(`Added ${addedRows} rows to tools/skill-bridge-map.md.`);
