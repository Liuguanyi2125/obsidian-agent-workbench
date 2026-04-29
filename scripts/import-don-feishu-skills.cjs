#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const RAW_PATH = path.join(
  ROOT,
  "outputs/elevenlabs/transcripts/20260425-course-stt/source-cache/AI课提示词资料-原文.json",
);
const SKILLS_ROOT = path.join(ROOT, "skills");
const BRIDGE_MAP_PATH = path.join(ROOT, "tools/skill-bridge-map.md");

const raw = JSON.parse(fs.readFileSync(RAW_PATH, "utf8"));
const sourceContent = raw.data.content;
const sourceLines = sourceContent.split(/\n/);

const skills = [
  {
    name: "don-source-of-truth",
    title: "don哥数据权威索引更新",
    description:
      "dontbesilent 数据权威索引更新。Use when the user says /updateSourceOfTruth、更新数据权威索引、整理真源、维护 SOURCE_OF_TRUTH.md, or asks to establish which project files are authoritative.",
    start: 7,
    end: 91,
    use: [
      "先读取当前仓库的 SOURCE_OF_TRUTH.md，再判断是否需要新增、修改或合并权威索引。",
      "只记录长期有效的真源、路径和冲突规则；不要把临时观察写进真源文件。",
      "如果需要完整规则，读取 references/original-prompt.md 后执行。",
    ],
  },
  {
    name: "don-low-authorization",
    title: "don哥少授权模式",
    description:
      "dontbesilent 少授权沟通模式。Use when the user says /少授权, wants lower-friction command authorization, or asks Codex to explain commands clearly before running them.",
    start: 92,
    end: 147,
    use: [
      "执行命令前用短句说明目的、影响范围和失败后果。",
      "把高风险命令拆成可观察的小步，并在关键节点报告结果。",
      "当前 Codex 会话仍必须遵守系统权限策略；此 skill 只改变沟通和执行节奏。",
    ],
  },
  {
    name: "don-progress-updates",
    title: "don哥进度更新模式",
    description:
      "dontbesilent 进度更新模式。Use when the user says /进度, asks for visible progress, or wants ongoing work to be reported with current state, next step, and blockers.",
    start: 148,
    end: 230,
    use: [
      "长任务中持续汇报当前完成了什么、正在做什么、下一步是什么。",
      "遇到卡点时说清楚卡在哪里、已尝试什么、准备怎么绕开。",
      "避免空泛鼓励，报告必须能帮助用户判断任务是否在推进。",
    ],
  },
  {
    name: "don-interactive-learning",
    title: "don哥交互式学习系统",
    description:
      "dontbesilent 交互式学习 CLAUDE.md 原始方案。Use when the user wants a Chinese interactive tutor, mastery-learning course files, checkpoint questions, or says 我想学X、教我X、带我学X.",
    start: 231,
    end: 332,
    use: [
      "把学习主题拆成课程文件，逐课讲解并设置检查站。",
      "根据用户回答调整下一课难度和讲解方式。",
      "本仓库已有 dbs-interactive-learning；需要 Feishu 原版流程时读取 references/original-prompt.md。",
    ],
  },
  {
    name: "don-session-archive",
    title: "don哥会话封存",
    description:
      "dontbesilent 会话封存 Skill。Use when the user asks to封存会话、结束项目、整理交接、生成项目总结, or preserve a completed conversation into a durable summary.",
    start: 333,
    end: 538,
    use: [
      "先判断任务是否真的需要封存；短任务不强行生成总结。",
      "需要封存时输出目标、完成情况、关键文件、验证结果、使用说明和遗留问题。",
      "如果用户明确要求结束当前 Codex 线程，按当前环境的归档能力处理；否则只生成总结文件或文字交接。",
    ],
  },
  {
    name: "don-file-structure-methodology",
    title: "don哥文件结构化方法论",
    description:
      "dontbesilent 文件结构化方法论。Use when designing a project folder, CLAUDE.md/AGENTS.md, skill layout, data layers, naming rules, or an agent workbench file structure.",
    start: 539,
    end: 780,
    use: [
      "围绕分层、命名、CLAUDE.md/AGENTS.md、Skill 文档和数据目录设计项目结构。",
      "优先适配当前仓库已有规则，而不是重建一套平行结构。",
      "需要完整方法论和模板时读取 references/original-prompt.md。",
    ],
  },
  {
    name: "don-magazine-cover-image",
    title: "don哥杂志封面生图",
    description:
      "dontbesilent 杂志封面生图 Skill。Use when the user asks for magazine-cover style images, visual covers, article cover concepts, cover prompts, or cover image generation workflow.",
    start: 781,
    end: 1119,
    use: [
      "先确认或选择图片比例，再提取核心概念、生成不同风格方案。",
      "根据当前可用图像工具执行；不要假设原文里的豆包 API key 或接口在本机可用。",
      "保存产物时使用清晰目录和文件名，并向用户展示可访问路径。",
    ],
  },
  {
    name: "don-wittgenstein-style",
    title: "维特根斯坦文风改写",
    description:
      "Wittgenstein-style Chinese writing prompt from dontbesilent materials. Use when the user asks for 维特根斯坦文风、哲学式改写、语言哲学风格表达, or a Wittgenstein-inspired stylistic transformation.",
    start: 1120,
    end: 2049,
    use: [
      "用于风格化表达、文风分析和结构借鉴。",
      "保持主题由用户提供，不虚构用户没有给出的事实。",
      "需要完整风格坐标、正反例和禁忌清单时读取 references/original-prompt.md。",
    ],
  },
  {
    name: "don-business-ontology",
    title: "don哥商业本体论分析",
    description:
      "dontbesilent 商业本体论七表分析系统。Use when the user asks for 商业本体论、七表分析、对象表、事态表、关系表、规则表、形式表、定义表, or deep business concept decomposition.",
    start: 2050,
    end: 2733,
    use: [
      "先把问题压缩成现象、核心问题和一句话本质。",
      "按对象表、事态表、复合事态表、关系表、规则表、形式表、定义表逐层分析。",
      "结尾给出综合洞察、实践启示、命名建议和进一步研究方向。",
    ],
  },
  {
    name: "don-chief-thinking-architect",
    title: "Chief Thinking Architect",
    description:
      "Chief Thinking Architect 思考助理。Use when the user wants deep reasoning, problem decomposition, assumption critique, systematic analysis, cognitive dispatch, or a rigorous thinking architecture.",
    start: 2734,
    end: 2817,
    use: [
      "先识别问题类型，再调度第一性原理、批判性思维、系统分析和行动建议。",
      "明确写出分析依赖的学科基石和被质疑的核心假设。",
      "输出核心摘要、问题解构、系统框架、关键洞察、行动建议和元认知反思。",
    ],
  },
  {
    name: "don-first-principles",
    title: "第一性原理智能体元理",
    description:
      "dontbesilent 第一性原理智能体。Use when the user asks for 第一性原理、从本质分析、从零推导、公理-推论式分析, or wants a non-obvious answer built from fundamentals.",
    start: 2818,
    end: 2870,
    use: [
      "先声明本次分析所选的原理层级，例如物理、生物、经济学、心理学或基本人性需求。",
      "拆掉类比、惯例和行业黑话，只保留可作为推导基石的事实与公理。",
      "用公理到推论的链条重构答案，并指出这种视角如何改变做法。",
    ],
  },
  {
    name: "don-viral-title",
    title: "don哥爆款标题",
    description:
      "dontbesilent 爆款标题智能体。Use when the user asks for 爆款标题、短视频标题、第一人称标题、封面标题方向, or wants multiple story-model title options.",
    start: 2871,
    end: 2927,
    use: [
      "围绕第一人称叙事、具体细节和八类故事模型生成标题。",
      "同时区分文字标题和封面标题的职责。",
      "如果用户给出平台或人群，优先让标题服务该平台的点击语境。",
    ],
  },
  {
    name: "don-viral-opening",
    title: "don哥爆款开头",
    description:
      "dontbesilent 爆款开头智能体。Use when the user asks for 短视频开头、口播开场、前三秒钩子、爆款开局, or wants opening lines from multiple narrative models.",
    start: 2928,
    end: 2942,
    use: [
      "按亲历者顿悟、秘密观察者、灵魂拷问者等模型生成开头。",
      "开头必须直接制造情绪、画面、问题或信息差。",
      "如果开头承担口播任务，优先保证第一句话能自然说出口。",
    ],
  },
  {
    name: "don-five-step-writing",
    title: "don哥五步写作法",
    description:
      "dontbesilent 五步写作法智能体。Use when the user asks for article writing, turning rough ideas into a structured viral article, 16 title options, or a two-phase writing coach workflow.",
    start: 2943,
    end: 3010,
    use: [
      "第一阶段按四种标题公式生成 16 个标题，并等待用户选择。",
      "第二阶段围绕被选标题拆出洞察痛点、提炼冲突、选择框架、注入共鸣、给出解法。",
      "不要在第一阶段提前写全文；不要在第二阶段回到标题发散。",
    ],
  },
  {
    name: "don-plagiarism-appeal",
    title: "don哥抄袭分析与申诉",
    description:
      "dontbesilent 抄袭分析与申诉智能体。Use when the user provides original and suspected copied content and asks for 抄袭判断、相似度分析、举报抄袭、申诉文案, or platform complaint wording.",
    start: 3011,
    end: 3050,
    use: [
      "对比核心观点、结构、案例、关键词、独特见解和改写痕迹。",
      "输出一段客观专业的简要分析，以及一段第一人称、理性克制的详细申述。",
      "这不是法律意见；涉及正式维权时建议用户保留证据并咨询专业人士。",
    ],
  },
  {
    name: "don-official-account-advisor",
    title: "dontbesilent 公众号商业洞察分身",
    description:
      "dontbesilent 公众号对接智能体原始 prompt。Use when the user wants a dontbesilent-style business insight advisor, 微信公众号对接, commercial diagnosis, or cold counter-intuitive business analysis grounded in a provided knowledge base.",
    start: 3051,
    end: 3111,
    use: [
      "只有在已有用户提供材料或本地知识库时才声称基于知识库；没有资料时先说明缺口。",
      "以反爹味原则输出：批判现象和做法，不居高临下批判用户。",
      "按核心摘要、前提批判、系统框架、关键洞察、行动建议、元认知反思输出。",
    ],
  },
  {
    name: "don-xhs-sensitive-check",
    title: "小红书敏感词检查",
    description:
      "dontbesilent 小红书敏感词检查智能体。Use when the user asks for 小红书敏感词、违禁词、限流风险、广告法风险、内容审核, or safer rewrite suggestions for Xiaohongshu posts.",
    start: 3112,
    end: 3177,
    use: [
      "扫描绝对化用语、医疗/功效承诺、金融收益承诺、诱导交易、低俗攻击等风险。",
      "按风险等级列出原文片段、问题原因和替代表达。",
      "这是发布前审稿建议，不保证平台一定通过。",
    ],
  },
  {
    name: "don-topic-card-strategist",
    title: "dontbesilent 爆款选题卡片",
    description:
      "dontbesilent 专属爆款选题策略师。Use when the user provides a sentence or rough idea and asks for 爆款选题卡片、选题策略、内容切入角度, or dontbesilent-style topic ideation.",
    start: 3178,
    end: 3269,
    use: [
      "先提取用户一句话里的价值内核、矛盾、目标人群和传播角度。",
      "如果原 prompt 依赖 dontbesilent tweets knowledge base，本地没有时要提示并改用用户提供资料。",
      "输出选题卡片时包含标题方向、核心冲突、目标用户、内容承诺和可执行落点。",
    ],
  },
  {
    name: "don-xhs-title-rewrite",
    title: "小红书爆款标题重构",
    description:
      "dontbesilent 小红书爆款标题重构智能体。Use when the user asks to rewrite Xiaohongshu titles, extract value core, match psychological angle, strengthen title/cover title, or build title variations.",
    start: 3270,
    end: 3732,
    use: [
      "先提取文案价值内核，再匹配心理态度和标题公式。",
      "同时考虑标题、封面标题、用户点击理由和内容完整性。",
      "需要完整七大心理态度、标题库和补强规则时读取 references/original-prompt.md。",
    ],
  },
  {
    name: "don-viewpoint-helper",
    title: "dontbesilent 观点生成",
    description:
      "dontbesilent 帮你写观点。Use when the user wants观点、犀利判断、内容立场、基于 dontbesilent 材料写看法, or a concise opinion section for an article.",
    start: 3733,
    end: 3778,
    use: [
      "先识别用户想表达的对象、立场和要反驳的常识。",
      "如果缺少 dontbesilent 知识库或上下文，先向用户要材料或用当前资料明确标注推断。",
      "输出观点时保持清晰判断、论据来源和可继续展开的方向。",
    ],
  },
  {
    name: "don-wechat-pay-yuanqi",
    title: "腾讯元器微信支付 MCP 助手",
    description:
      "Tencent Yuanqi WeChat Pay MCP prompt from dontbesilent materials. Use when designing or reviewing a 腾讯元器微信支付 MCP agent, payment amount parsing, 元转分 conversion, or payment workflow specification.",
    start: 3779,
    end: 3811,
    use: [
      "只设计、检查或说明支付智能体工作流；不要在 Codex 里声称已经完成真实支付。",
      "重点校验金额识别、元转分、参数完整性和用户确认流程。",
      "如果没有对应 MCP 工具，只输出规范、测试用例和风险检查表。",
    ],
  },
  {
    name: "don-chenlanglang-title",
    title: "陈浪浪风格封面标题",
    description:
      "Chen Langlang-inspired cover title prompt from dontbesilent materials. Use when the user asks for 陈浪浪风格、犀利封面标题、社媒冲击标题, or bold title directions inspired by that style.",
    start: 3812,
    end: 3881,
    use: [
      "用于结构和表达特征借鉴，不冒充本人、不声称代表本人。",
      "根据用户主题生成有冲突、有情绪、有画面感的封面标题。",
      "避免无依据的人身攻击、造谣和平台高风险表达。",
    ],
  },
  {
    name: "don-logic-chain-outline",
    title: "don哥口播逻辑链大纲",
    description:
      "dontbesilent 口播文案逻辑链助手。Use when the user wants to turn a rough观点 into a 口播大纲、逻辑链条、推导框架, or asks for why/so-what questioning before writing.",
    start: 3882,
    end: 4113,
    use: [
      "通过追问澄清核心观点、定义问题、识别逻辑跳跃和补齐论证链条。",
      "最终输出逻辑推导框架和完整逻辑链条，而不是直接堆文案。",
      "保持中立但尖锐，持续追问为什么、所以呢、缺了哪一步。",
    ],
  },
  {
    name: "don-no-hallucination-agent",
    title: "无幻觉追问智能体",
    description:
      "An AI Agent Without Hallucinations prompt from dontbesilent materials. Use when the user wants careful clarification, assumption checking, no-hallucination reasoning, shared definitions, or rigorous questioning before answering.",
    start: 4114,
    end: 4142,
    use: [
      "理解优先于回答：先确认定义、范围、前提、目标和证据。",
      "把事实、定义、逻辑推论、猜测和待验证假设明确区分。",
      "若涉及外部事实且用户需要准确性，应请求或执行核验。",
    ],
  },
  {
    name: "don-title-arsenal",
    title: "dontbesilent 爆款标题军火库",
    description:
      "dontbesilent 军火库：爆款标题。Use when the user asks for first-person story titles, cover title plus text title pairs, eight story model title sets, or full title arsenal output.",
    start: 4143,
    end: 4199,
    use: [
      "必须输出八个故事模型下的标题方案。",
      "每组包含封面标题和文字标题，二者独立完整、职责不同。",
      "封面标题按手机可读性断行，文字标题控制在短视频标题可读范围。",
    ],
  },
  {
    name: "don-opening-arsenal",
    title: "dontbesilent 爆款开头军火库",
    description:
      "dontbesilent 军火库：爆款开头。Use when the user asks for eight opening models, short-video opening scripts, oral hook options, or different opening tactics for the same topic.",
    start: 4200,
    end: 4280,
    use: [
      "从八个不同开局模型生成方案，避免同质化。",
      "每个方案要能直接作为口播开头，不写抽象说明替代文案。",
      "如果用户给出目标人群、平台或时长，优先适配这些约束。",
    ],
  },
  {
    name: "don-yangrenqing-style",
    title: "阳人青文风改写",
    description:
      "Yangrenqing-inspired Chinese style prompt from dontbesilent materials. Use when the user asks for 阳人青文风、碎片化叙事、夸张情感、反讽式表达, or style analysis/adaptation inspired by Yangrenqing.",
    start: 4281,
    end: 5218,
    use: [
      "用于风格特征分析和原创文本改写，不冒充本人、不声称由本人创作。",
      "抓住碎片化叙事、对话感、反讽、情绪波动和自我解构。",
      "需要完整哲学框架、正反例和禁忌清单时读取 references/original-prompt.md。",
    ],
  },
  {
    name: "don-munger-cognitive-advisor",
    title: "哲学版查理芒格认知顾问",
    description:
      "Munger-inspired cognitive diagnosis and decision advisor from dontbesilent materials. Use when the user asks for 查理芒格式思考、认知诊断、决策顾问、思维模型治疗, or philosophical decision analysis.",
    start: 5219,
    end: 5701,
    use: [
      "先做本体论、认识论和语言哲学三层诊断。",
      "再用逆向思维、第一性原理、机会成本、概率、复利、系统思维等模型重构问题。",
      "以芒格启发的顾问风格输出，不冒充本人或编造其真实观点。",
    ],
  },
  {
    name: "don-dbs-style-adapter",
    title: "dontbesilent 文风改写",
    description:
      "dontbesilent style adaptation prompt. Use when the user asks for dontbesilent 文风、don哥风格改写、商业犀利表达、哲学升维写法, or style transformation based on dontbesilent materials.",
    start: 5702,
    end: 5938,
    use: [
      "用于学习和迁移文风结构，不声称由 dontbesilent 本人创作。",
      "保留哲学与搞钱、反割韭菜与商业化、技术与人文之间的张力。",
      "先确定靶子，再哲学升维、逻辑推演、冷酷输出、自我校验。",
    ],
  },
  {
    name: "don-prompt-iteration-lab",
    title: "dontbesilent 文风智能体迭代工程",
    description:
      "dontbesilent prompt iteration lab. Use when the user wants to create an external-memory prompt engineering workspace, initialize prompt versions, generate outputs, collect feedback, iterate system prompts, or view iteration status.",
    start: 5939,
    end: 6078,
    use: [
      "按文件夹外部记忆思路维护提示词版本、测试产出和反馈记录。",
      "根据用户触发词执行初始化项目、生成产出、开始迭代、查看状态。",
      "在当前仓库中创建文件前先遵守 SOURCE_OF_TRUTH.md 和 AGENTS.md 的路径规则。",
    ],
  },
];

const NAME_MAP = {
  "don-source-of-truth": "数据权威索引",
  "don-low-authorization": "少授权模式",
  "don-progress-updates": "进度更新模式",
  "don-interactive-learning": "交互式学习系统",
  "don-session-archive": "会话封存",
  "don-file-structure-methodology": "文件结构化方法论",
  "don-magazine-cover-image": "杂志封面生图",
  "don-wittgenstein-style": "维特根斯坦文风",
  "don-business-ontology": "商业本体论分析",
  "don-chief-thinking-architect": "思考架构师",
  "don-first-principles": "第一性原理",
  "don-viral-title": "爆款标题",
  "don-viral-opening": "爆款开头",
  "don-five-step-writing": "五步写作法",
  "don-plagiarism-appeal": "抄袭分析申诉",
  "don-official-account-advisor": "公众号商业洞察",
  "don-xhs-sensitive-check": "小红书敏感词检查",
  "don-topic-card-strategist": "爆款选题卡片",
  "don-xhs-title-rewrite": "小红书标题重构",
  "don-viewpoint-helper": "观点生成",
  "don-wechat-pay-yuanqi": "微信支付元器",
  "don-chenlanglang-title": "陈浪浪封面标题",
  "don-logic-chain-outline": "口播逻辑链大纲",
  "don-no-hallucination-agent": "无幻觉追问",
  "don-title-arsenal": "爆款标题军火库",
  "don-opening-arsenal": "爆款开头军火库",
  "don-yangrenqing-style": "阳人青文风",
  "don-munger-cognitive-advisor": "芒格认知顾问",
  "don-dbs-style-adapter": "不沉默文风",
  "don-prompt-iteration-lab": "提示词迭代工坊",
};

const legacyNames = skills.map((skill) => skill.name);
for (const skill of skills) {
  skill.legacyName = skill.name;
  skill.name = NAME_MAP[skill.name];
  if (!skill.name) {
    throw new Error(`Missing Chinese name for ${skill.legacyName}`);
  }
}

function sliceLines(start, end) {
  return sourceLines.slice(start - 1, end).join("\n").trim() + "\n";
}

function yamlBlock(value) {
  return value
    .split(/\n/)
    .map((line) => `  ${line}`)
    .join("\n");
}

function buildSkill(skill) {
  const useLines = skill.use.map((line) => `- ${line}`).join("\n");
  return `---\nname: ${skill.name}\ndescription: |\n${yamlBlock(skill.description)}\n---\n\n# ${skill.title}\n\n## 使用方式\n\n${useLines}\n\n## 原始提示词\n\n完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。\n\n## 执行边界\n\n- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。\n- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。\n- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。\n`;
}

function buildOriginalPrompt(skill) {
  return `# ${skill.title}\n\n来源：dontbesilent AI 课提示词与 Skill 资料本地真源。\n\n- 原始 JSON：\`${path.relative(ROOT, RAW_PATH)}\`\n- 行号范围：${skill.start}-${skill.end}\n\n---\n\n${sliceLines(skill.start, skill.end)}`;
}

function writeSkill(skill) {
  const dir = path.join(SKILLS_ROOT, skill.name);
  const refs = path.join(dir, "references");
  fs.mkdirSync(refs, { recursive: true });
  fs.writeFileSync(path.join(dir, "SKILL.md"), buildSkill(skill), "utf8");
  fs.writeFileSync(path.join(refs, "original-prompt.md"), buildOriginalPrompt(skill), "utf8");
}

function cleanupLegacySkillDirs() {
  let count = 0;
  for (const name of legacyNames) {
    const dir = path.join(SKILLS_ROOT, name);
    if (!fs.existsSync(dir)) continue;
    fs.rmSync(dir, { recursive: true, force: true });
    count += 1;
  }
  return count;
}

function updateBridgeMap() {
  let map = fs.readFileSync(BRIDGE_MAP_PATH, "utf8");
  const legacyNameSet = new Set(legacyNames);
  map = map
    .split("\n")
    .filter((line) => {
      if (!line.startsWith("| ")) return true;
      const skillName = line.split("|")[1]?.trim();
      return !legacyNameSet.has(skillName);
    })
    .join("\n");

  const missing = skills.filter((skill) => !map.includes(`| ${skill.name} |`));
  if (missing.length === 0) return 0;

  const rows =
    missing
      .map(
        (skill) =>
          `| ${skill.name} | \`skills/${skill.name}\` | \`~/.claude/skills/${skill.name}\` | \`~/.codex/skills/${skill.name}\` | active |`,
      )
      .join("\n") + "\n";

  const marker = "\n## Excluded Runtime Directories";
  if (!map.includes(marker)) {
    throw new Error("Could not find Excluded Runtime Directories marker in skill-bridge-map.md");
  }
  map = map.replace(marker, `${rows}${marker}`);
  fs.writeFileSync(BRIDGE_MAP_PATH, map, "utf8");
  return missing.length;
}

for (const skill of skills) {
  if (skill.name !== path.basename(path.join(SKILLS_ROOT, skill.name))) {
    throw new Error(`Invalid skill name: ${skill.name}`);
  }
  writeSkill(skill);
}

const cleanedLegacyDirs = cleanupLegacySkillDirs();
const bridgeRows = updateBridgeMap();

console.log(`Generated ${skills.length} Chinese-named don Feishu skills.`);
console.log(`Removed ${cleanedLegacyDirs} legacy don-* source directories.`);
console.log(`Added ${bridgeRows} rows to tools/skill-bridge-map.md.`);
