#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const LUOYAO_GRAPH_PATH = path.join(ROOT, "outputs/luoyao_s89_knowledge_network/knowledge_graph.json");
const CRYSTAL_GRAPH_PATH = path.join(ROOT, "outputs/free_crystal_knowledge_network/knowledge_graph.json");
const OUTPUT_DIR = path.join(ROOT, "outputs/luoyao_crystal_cross_index");
const INDEX_PATH = path.join(ROOT, "主题/自由的晶体/罗耀S89交叉索引.md");

const luoyaoGraph = JSON.parse(fs.readFileSync(LUOYAO_GRAPH_PATH, "utf8"));
const crystalGraph = JSON.parse(fs.readFileSync(CRYSTAL_GRAPH_PATH, "utf8"));

const entries = [
  {
    theme: "商业目的与信息传达",
    luoyao: ["信息的传达", "理解-提炼-布置", "视觉形式"],
    crystal: ["商业PPT", "工作型PPT", "页面目的", "受众决策", "观点驱动", "一页一观点"],
    bridge: "罗耀把“看见什么、按什么顺序看”拆成视觉机制；自由的晶体把这个机制收束到商业判断和页面观点。",
    action: "先写清本页要推动的判断，再用罗耀的理解、提炼、布置检查元素权重。没有服务判断的视觉元素直接删或降级。",
  },
  {
    theme: "页面标题与结论先行",
    luoyao: ["信息的传达", "文字易读性", "视觉动线"],
    crystal: ["页面标题", "结论先行", "So What", "分论点", "论据"],
    bridge: "罗耀解释文字能不能被顺利识别和读取；自由的晶体要求标题直接承载结论，而不是只写栏目名。",
    action: "把标题改成判断句，再检查受众视线是否先看到标题、再进入分论点和证据。",
  },
  {
    theme: "页面结构与模块安置",
    luoyao: ["亲密与远离", "排列与秩序", "重复与构成", "比例规则"],
    crystal: ["单页信息结构", "单页构建逻辑", "七大布局版式", "表格化布局", "网格化布局", "对齐"],
    bridge: "罗耀讲元素之间怎样形成组、边界和秩序；自由的晶体把这些视觉规律变成可复用的商业页面版式。",
    action: "先判断页面是单模块、多模块还是逻辑推导，再用亲密、远离、对齐和比例检查模块边界。",
  },
  {
    theme: "留白与信息密度",
    luoyao: ["留白", "留白与版面关系", "留白与对象关系", "边界"],
    crystal: ["留白", "信息密度", "视觉降噪", "细节规整", "商务审美"],
    bridge: "罗耀把留白看成组织关系的空间元素；自由的晶体把留白用于控制信息密度和商务可信感。",
    action: "先删掉不承载判断的噪声，再用留白区分标题、模块、证据和来源，避免把页面填满。",
  },
  {
    theme: "阅读路径与视觉引导",
    luoyao: ["视觉动线", "重心与平衡", "视觉重量", "点缀"],
    crystal: ["视觉动线", "标注与视觉引导", "标注重点", "导航栏"],
    bridge: "罗耀解释视线如何进入、移动和停留；自由的晶体把动线落到标注、导航和重点引导上。",
    action: "给页面设置一个入口、一个主停留点和一个结论出口；标注只服务这条路径。",
  },
  {
    theme: "主次强调与注意力",
    luoyao: ["尺寸对比", "形状对比", "明暗对比", "字体对比", "差异", "孤立", "强调色"],
    crystal: ["字体层级", "背景色与强调色", "标注重点", "断舍替", "短字块"],
    bridge: "罗耀提供注意力形成机制；自由的晶体把这些机制变成页面里的字体、颜色、标注和短字块处理。",
    action: "每页只设少数强调对象；用尺寸、字重、色彩或孤立其中一种主手段，不要同时堆满。",
  },
  {
    theme: "图表表达",
    luoyao: ["视觉形式", "设计法则", "比例", "色彩视觉识别", "色彩功能"],
    crystal: ["图表", "图表论点", "题图匹配", "最少墨迹", "坐标轴为王", "直观性", "图表标题"],
    bridge: "罗耀解释图表作为视觉形式如何被识别；自由的晶体要求图表先服务论点，再选择坐标、标题和墨迹。",
    action: "先写图表论点，再反推坐标轴和图表类型；颜色只承担分组、强调和状态功能。",
  },
  {
    theme: "图示与关系模型",
    luoyao: ["正负形", "虚实对比", "形状对比", "变形", "拟态", "动势"],
    crystal: ["图示", "形状技巧", "关系构建法则", "流程图", "层级图", "矩阵图", "因式分解图"],
    bridge: "罗耀解释形状、虚实、动势如何产生识别；自由的晶体把关系、流程、层级和分解结构翻译成图示模型。",
    action: "先写清对象关系，再选择流程、层级、矩阵或因式分解图；形状变化只用于强化关系，不做装饰。",
  },
  {
    theme: "色彩系统",
    luoyao: ["色彩基本原理", "色彩视觉识别", "色彩功能", "色盲模式", "色彩可访问性", "强调色"],
    crystal: ["PPT配色", "减法配色", "色彩功能", "主题色", "背景色与强调色", "商务审美"],
    bridge: "罗耀补色彩识别和可访问性的底层解释；自由的晶体把色彩收束为主题色、背景色和强调色的商务系统。",
    action: "先定主题色和背景色，再定强调色；检查颜色是否真的承担分组、强调、状态或品牌功能。",
  },
  {
    theme: "审美、专业感与高级感",
    luoyao: ["形式美与功能美", "视觉张力", "节奏", "比例", "数量", "纹理", "肌理", "立体"],
    crystal: ["专业高级感", "高级感误区", "兼融贯", "咨询风格PPT", "经典商业PPT鉴赏", "杀手级页面"],
    bridge: "罗耀解释形式为什么有秩序、张力和质感；自由的晶体提醒专业感来自逻辑、证据和版式融合。",
    action: "先判断页面是否一眼能读懂，再谈质感；纹理、立体和节奏必须服务内容气质和主次关系。",
  },
  {
    theme: "图片、故事与视觉叙事",
    luoyao: ["故事性", "面孔", "吸引力", "退底", "拟态", "动势"],
    crystal: ["数据故事", "故事板", "望文生图", "图示", "杀手级页面", "设计思维"],
    bridge: "罗耀解释图像如何触发联想和吸引；自由的晶体把这种吸引力放回故事线、页面角色和关键判断。",
    action: "图片不是氛围素材，要承担证据、场景、冲突或情绪角色；退底和动势只用于强化这个角色。",
  },
  {
    theme: "文字规范与可读性",
    luoyao: ["字体与字形", "文字易读性", "字体对比"],
    crystal: ["文字精简", "字体层级", "短字块", "断舍替"],
    bridge: "罗耀解释字体形态和阅读体验；自由的晶体把文字处理成删除、舍弃、替换和层级化动作。",
    action: "先删减长句，再做字体层级；字体对比只保留到受众能扫读重点为止。",
  },
  {
    theme: "材质、明暗与视觉重量",
    luoyao: ["视觉重量", "明暗", "明暗对比", "软硬", "纹理", "肌理"],
    crystal: ["视觉降噪", "专业高级感", "形状技巧", "商务审美"],
    bridge: "罗耀说明重量来自尺寸、明暗、材质和密度；自由的晶体要求这些重量最终服务清晰、可信和专业。",
    action: "检查页面是否头重脚轻、局部过密或装饰抢主；用明暗和材质调重量，而不是用更多元素补。",
  },
  {
    theme: "学习路径与能力迁移",
    luoyao: ["版式设计知识树", "视觉期", "过渡期", "认知期", "设计构成"],
    crystal: ["道法术", "认知三层理论", "知识复用", "迁移思维", "练习与反馈", "被动技生存"],
    bridge: "罗耀提供从视觉期到认知期的学习路径；自由的晶体把学习变成原理、方法、工具和反馈循环。",
    action: "把每次改稿拆成一个可复用原则、一个可复用版式和一个练习反馈点，形成自己的页面资产库。",
  },
];

function conceptMap(graph) {
  return new Map(graph.concepts.map((concept) => [concept.title, concept]));
}

function wiki(concept) {
  const file = concept.file.replace(/\.md$/, "");
  return `[[${file}|${concept.title}]]`;
}

function validateEntries(luoyaoByTitle, crystalByTitle) {
  const missing = [];
  for (const entry of entries) {
    for (const title of entry.luoyao) {
      if (!luoyaoByTitle.has(title)) missing.push(`罗耀：${title}`);
    }
    for (const title of entry.crystal) {
      if (!crystalByTitle.has(title)) missing.push(`自由的晶体：${title}`);
    }
  }
  if (missing.length > 0) {
    throw new Error(`Missing concepts:\n${missing.join("\n")}`);
  }
}

function conceptList(titles, byTitle) {
  return titles.map((title) => wiki(byTitle.get(title))).join("、");
}

function indexMarkdown(luoyaoByTitle, crystalByTitle) {
  const rows = entries
    .map((entry) => {
      return `## ${entry.theme}\n\n| 罗耀 S89 视觉机制 | 自由的晶体交付方法 |\n|---|---|\n| ${conceptList(entry.luoyao, luoyaoByTitle)} | ${conceptList(entry.crystal, crystalByTitle)} |\n\n**连接逻辑**：${entry.bridge}\n\n**使用动作**：${entry.action}\n`;
    })
    .join("\n");

  return `---\ntags:\n  - 自由的晶体\n  - 罗耀S89\n  - 交叉索引\nsource: outputs/luoyao_crystal_cross_index/cross_index.json\n---\n\n# 罗耀 S89 与自由的晶体交叉索引\n\n这页把罗耀 S89 的版式机制和自由的晶体的商业 PPT 交付方法接在一起。罗耀负责解释“为什么这样看得懂、看得顺、有张力”，自由的晶体负责解释“工作里应该怎样组织页面、图表、图示和表达”。\n\n## 总入口\n\n- 罗耀入口：[[主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络|罗耀 S89 版式设计原理知识网络]]\n- 自由的晶体入口：[[主题/自由的晶体/自由的晶体知识网络|自由的晶体知识网络]]\n\n## 使用方法\n\n- 做页面诊断时，先从自由的晶体确定页面任务，再用罗耀检查视觉机制。\n- 做版式练习时，先从罗耀选择一个机制，再到自由的晶体里找对应的商业交付动作。\n- 本页只连接 PPT / 版式表达图谱；其他主题图谱不纳入本页。\n\n${rows}\n## 维护规则\n\n- 结构化映射数据见 \`outputs/luoyao_crystal_cross_index/cross_index.json\`。\n- 更新本页时优先修改 \`scripts/build_luoyao_crystal_cross_index.cjs\`，再重跑脚本生成。\n`;
}

function jsonData() {
  return {
    generated_at: new Date().toISOString(),
    luoyao_graph: "outputs/luoyao_s89_knowledge_network/knowledge_graph.json",
    crystal_graph: "outputs/free_crystal_knowledge_network/knowledge_graph.json",
    index_file: "主题/自由的晶体/罗耀S89交叉索引.md",
    entry_count: entries.length,
    entries,
  };
}

function main() {
  const luoyaoByTitle = conceptMap(luoyaoGraph);
  const crystalByTitle = conceptMap(crystalGraph);
  validateEntries(luoyaoByTitle, crystalByTitle);

  fs.mkdirSync(path.dirname(INDEX_PATH), { recursive: true });
  fs.mkdirSync(OUTPUT_DIR, { recursive: true });
  fs.writeFileSync(INDEX_PATH, indexMarkdown(luoyaoByTitle, crystalByTitle), "utf8");
  fs.writeFileSync(path.join(OUTPUT_DIR, "cross_index.json"), `${JSON.stringify(jsonData(), null, 2)}\n`, "utf8");

  console.log(`Generated ${entries.length} cross-index entries.`);
  console.log(`Index: ${INDEX_PATH}`);
  console.log(`Data: ${path.join(OUTPUT_DIR, "cross_index.json")}`);
}

main();
