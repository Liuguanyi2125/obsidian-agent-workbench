#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = process.cwd();
const TODAY = "2026-04-28";

function firstExistingPath(...relativePaths) {
  const fullPaths = relativePaths.map((relativePath) => path.join(ROOT, relativePath));
  return fullPaths.find((fullPath) => fs.existsSync(fullPath)) || fullPaths[0];
}

const DON_DIR = firstExistingPath("主题/don哥4.24", ".trash/2026-04-28_don哥4.24");
const DBS_DIR = firstExistingPath("主题/dbs线下课4.24-4.26", ".trash/2026-04-28_dbs线下课4.24-4.26");
const DBS_ATOM_DIR = path.join(DBS_DIR, "知识点");
const DBS_QUESTION_DIR = path.join(DBS_DIR, "问题");
const CROSS_INDEX = path.join(DBS_DIR, "DBS线下课-don哥4.24交叉索引.md");
const OLD_UNION_DIR = path.join(ROOT, "主题/dontbesilent联合知识图谱");

const FINAL_DIR = path.join(ROOT, "主题/dontbesilent");
const FINAL_ATOM_DIR = path.join(FINAL_DIR, "DBS原子补丁");
const FINAL_QUESTION_DIR = path.join(FINAL_DIR, "问题");
const OUTPUT_DIR = path.join(ROOT, "outputs/dontbesilent_final_kb");
const PPT_SOURCE_DIR = "原始资料/dontbesilent杭州线下课PPT";
const PPT_ATTACHMENT_DIR = "附件/dontbesilent杭州线下课PPT";
const PPT_SLIDE_COUNT = 393;
const DBS_TRANSCRIPT_ROOT = "outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426";

const SOURCE_LINKS = new Map([
  ["音频转写索引", "原始资料/don哥4.24/音频转写索引"],
  ["AI课提示词与Skill资料", "原始资料/don哥4.24/AI课提示词与Skill资料"],
  ["4.26-Agent工作台音频索引", "原始资料/don哥4.24/4.26-Agent工作台音频索引"],
  ["4.26-ClaudeCode与Agent深度解析音频索引", "原始资料/don哥4.24/4.26-ClaudeCode与Agent深度解析音频索引"],
  ["线上录播课14节索引", "原始资料/don哥4.24/线上录播课14节索引"],
]);

const pptSupplements = new Map([
  ["内容商业操作系统", [
    { slides: [9], point: "元方法先把自然语言问题翻译成形式逻辑，再用案例和模型重新解释问题。", quote: "步骤 1 - 中译中；步骤 2 - 案例归纳；步骤 3 - 建立思维模型；步骤 4 - 重新解释问题。" },
    { slides: [18], point: "产品阶梯问题也要先中译中，转成低价产品销售与高价产品销售的关系。", quote: "实际问题是：《低价产品销售 与 高价产品销售的关系》。" },
  ]],
  ["公众号与私域用途", [
    { slides: [5, 6, 7], point: "私域不是自动成交，而是场域流程和心智流程是否同步推进。", quote: "场域流程：公域 → 私域 → 沟通 → 成交；心智流程：注意 → 兴趣 → 信任 → 购买；匹配才有效。" },
    { slides: [10], point: "私域首先是触达渠道和场域工具，不是用户所有权。", quote: "微信加 500 人不等于拥有 500 个顾客，只是获得 500 次说话机会。私域是场域工具，不是成交保证。" },
    { slides: [13, 14, 19], point: "引流款的关键不是低价，而是在流量大处获客，在自己控制的空间交付。", quote: "引流款：在流量大的地方获客/售卖，在方便交付利润款的地方交付。" },
  ]],
  ["内容合集与产品阶梯", [
    { slides: [14, 19], point: "引流款负责把用户迁移到可控空间，为利润款创造转化条件。", quote: "引流款卖点 + 引流款交付 + 利润款卖点，其中引流款交付是建立信任、降低转化阻力的核心环节。" },
    { slides: [20], point: "产品价格带可以用十倍定价法检查是否存在产品缺口。", quote: "不同价格带产品之间的理想价格差距为 10 倍，浮动区间为 5-15 倍。" },
    { slides: [22, 23], point: "并非所有产品都应该利润最大化，有些产品承担战略占位、引流或生态培育任务。", quote: "产品作为引流或入门级产品，通过低利润甚至亏损获客，为后续高价值产品转化铺路。" },
  ]],
  ["泛词拆解", [
    { slides: [26, 29, 30], point: "赛道是危险泛词，同一品类可能对应完全不同的生意模式。", quote: "「同赛道」是假象，实际是「不同生意模式的产品重叠」。" },
    { slides: [36, 40, 42, 53], point: "干货不能只靠公共定义，要拆到用户认知缺口、门槛和认知链完整度。", quote: "过于复杂，没人能用这套公式制作一条抖音短视频；真正的问题是公式无法逆向，无法辅助创作。" },
    { slides: [51, 52], point: "遇到泛词时，要判断是维持原词汇继续拆，还是废弃原词汇重建问题。", quote: "维持原词汇的元方法；废弃原词汇的元方法。" },
  ]],
  ["思维模型与观点深化", [
    { slides: [9, 18, 28, 41], point: "观点深化的稳定路径是中译中、案例归纳、建立模型、重新解释问题。", quote: "元方法：生成方法的方法。" },
    { slides: [50], point: "爆款归因不能只复制爆款形式，要回到观众问题。", quote: "我要的不是同一种爆款拍 100 次；我要的是拍 100 种不同的爆款，它们都能解决观众的问题。" },
  ]],
  ["复盘与数据资产表", [
    { slides: [44, 57], point: "内容决策要能数据化，平台公开信号可以作为复盘字段来源。", quote: "数据化决策；推特公开算法评分权重列表。" },
  ]],
  ["素材-观点-选题", [
    { slides: [100, 101, 102], point: "选题、标题、开头要拆开看；选题负责用户是否想知道这件事。", quote: "【选题】我干了一个 nb 的事情；你想不想知道我是怎么干的。" },
    { slides: [114, 115, 116], point: "素材提取先拆数据、权威、金句、认知冲突和痛点。", quote: "请先从我的文案中提取以下素材：数据、权威、金句、认知冲突、痛点。" },
  ]],
  ["A类B类选题", [
    { slides: [104, 105, 106, 107, 108, 109], point: "A 类和 B 类选题会决定标题、开头的包装难度和入口写法。", quote: "A、B 类选题与标题开头方法论。" },
  ]],
  ["标题-封面-开头", [
    { slides: [110, 111, 112, 113], point: "标题像广告，开头像试用装，二者不是同一个钩子。", quote: "通过类比，理解「标题」和「开头」；为什么标题是广告；为什么开头是试用装。" },
    { slides: [117, 118], point: "写标题前先提取素材变量，而不是直接套公式。", quote: "提示词示例（写标题）：数据、权威、金句、认知冲突、痛点。" },
    { slides: [119, 120, 121], point: "开头不能假设用户看过标题，必须独立、完整、短。", quote: "长度：1-2 句话，不超过 30 字；独立性：不能假设用户看了标题；完整性：必须包含完整话题信息。" },
  ]],
  ["内容影响力分层", [
    { slides: [76], point: "六类影响力可以对应不同用户行为，不是只看播放或点赞。", quote: "告知对应点赞，启发对应评论，引导对应转发，植入对应关注，改造对应付费，控制对应狂热付费。" },
    { slides: [94], point: "内容影响力可以交给智能体做 3x3 分析，但前提是表格口径清楚。", quote: "智能体：3x3 内容影响力分析。" },
  ]],
  ["内容影响力二维六格", [
    { slides: [77], point: "PPT 明确口径是行为层、认知层、本体层，以及信息传递、框架替换、身份建构。", quote: "告知 Inform：行为层 + 信息传递；引导 Guide：行为层 + 框架替换；启发 Inspire：认知层 + 信息传递；植入 Implant：认知层 + 框架替换；改造 Transform：本体层 + 框架替换；控制 Control：本体层 + 身份建构。" },
    { slides: [78, 79, 80, 81], point: "告知和引导的差别在于是否解构旧方法、提供新方案。", quote: "告知是陈述事实；引导是解构旧方法，提供新方案。" },
    { slides: [83, 90, 91, 92], point: "植入、改造和本体层技巧会进入更深的认知与身份结构。", quote: "植入 = 让你放弃旧想法，接受新想法；使用本体层技巧。" },
  ]],
  ["本体层与身份认同", [
    { slides: [77, 92], point: "本体层是行为层、认知层之后的第三层，直接处理自我认同和身份框架。", quote: "改造 Transform：解构自我认同，植入新身份框架；控制 Control：建构社会身份，制造群体边界。" },
  ]],
  ["AI-上下文工程-Skill", [
    { slides: [69, 73, 74, 75], point: "用户提示词和知识库上下文要分开看，知识库内容能被读取才会影响输出。", quote: "蓝色是用户提示词；知识库里面的内容可以被读取；来自正规军的建议；符合国情的野路子建议。" },
    { slides: [360], point: "方法论文档是 Skill 和 AI 工作流长期复用的真源。", quote: "总之，我有一份方法论文档：写开头。" },
  ]],
  ["Agent工作台与AI创作系统", [
    { slides: [180], point: "Agent 和普通聊天机器人的核心差异是做事闭环，而不是回答文字。", quote: "Manus：自主执行任务的代理人；国内智能体：对话式问答助手。核心能力：做事 vs 说话。" },
    { slides: [300], point: "人和 Agent 要分工，人负责方向、判断和素材，Agent 负责可接口化执行。", quote: "思考人和 Agent 的分工；如何利用现有素材。" },
    { slides: [318, 320, 321], point: "上下文不够时，要用项目文件、切片和长期资产解决，而不是只继续聊天。", quote: "上下文不够用了，怎么办。" },
    { slides: [380], point: "Agent 的闭环来自 LLM 生成指令、接口执行、获得反馈、再判断是否继续。", quote: "LLM + 接口：Agent；形成闭环，因为有反馈。" },
  ]],
  ["Claude Code与Agent工具深度解析", [
    { slides: [227, 230, 240], point: "Claude Code 的优势来自真实文件系统、Shell/CLI 和操作系统接口。", quote: "接口类型：Shell/Bash/CLI；真实文件系统访问；Claude Code。" },
    { slides: [260], point: "token 是 Agent 上下文成本和能力边界的底层约束。", quote: "什么是 token；中英文对应 token 的不同。" },
    { slides: [280], point: "Claude Code 的多个核心工具集服务于用户体验和操作意图透明。", quote: "Use specialized tools instead of bash commands when possible；操作意图对系统透明。" },
  ]],
  ["Agent工作台与Skill桥接", [
    { slides: [350, 360], point: "之前 PPT 梳理过的规则应沉淀为方法论文档，再被 Agent 工作台调用。", quote: "我们之前的 PPT 梳理过的规则；总之，我有一份方法论文档。" },
    { slides: [370, 374, 376, 377, 389], point: "Skill 需要持续迭代，桥接目录不是长期真源。", quote: "迭代 Claude Code skills；第 23 页 PPT：有没有发现漏了什么？" },
  ]],
  ["Skill设计原则", [
    { slides: [327, 333, 370], point: "Skill 的触发和输出质量取决于方法论文档、触发词和持续迭代。", quote: "迭代 Claude Code skills；方法论文档：写开头。" },
    { slides: [389], point: "Skill 设计要检查是否遗漏关键条件和版本规则。", quote: "第 23 页 PPT：有没有发现漏了什么？" },
  ]],
]);

const categories = [
  {
    title: "选题与素材",
    nodes: ["素材-观点-选题", "A类B类选题", "选题天花板", "高光素材与KOL", "状态跃迁表达", "思维模型与观点深化"],
  },
  {
    title: "平台与分发",
    nodes: ["平台流量机制", "第一眼原理", "抖音开头留存", "小红书封面标题", "视频号社交货币", "公众号与私域用途", "平台异常诊断"],
  },
  {
    title: "包装与表达",
    nodes: ["标题-封面-开头", "泛词拆解", "内容影响力分层", "内容影响力二维六格", "本体层与身份认同", "正当影响与PUA边界"],
  },
  {
    title: "账号与商业",
    nodes: ["内容商业操作系统", "内容合集与产品阶梯", "对标账号拆解", "复盘与数据资产表"],
  },
  {
    title: "AI 与工作流",
    nodes: [
      "AI-上下文工程-Skill",
      "Skill设计原则",
      "AI产品化质量闸门",
      "AI调研模式",
      "默会知识显性化",
      "Agent工作台与AI创作系统",
      "Claude Code与Agent工具深度解析",
      "Agent工具边界",
      "Agent工作台与Skill桥接",
      "Agent Team聊天室",
      "AI创作流程-素材到发布",
      "文风反推与语料工程",
      "提示词工程化迭代",
    ],
  },
];

const nodeDescriptions = new Map([
  ["素材-观点-选题", "素材是原料，观点是判断，选题是面向人群的一句话问题。"],
  ["A类B类选题", "A 类靠事件本身吸引，B 类靠包装和切入。"],
  ["选题天花板", "选题决定流量上限，但高天花板不一定适合你的商业模式。"],
  ["高光素材与KOL", "KOL 是用户想成为的人，高光素材是投射和信任材料。"],
  ["状态跃迁表达", "低迷状态、跃迁词、高能量状态共同构成封面和标题的吸引结构。"],
  ["思维模型与观点深化", "观点不是文笔，是学科模型、社会结构、经济激励和用户心理的组合。"],
  ["平台流量机制", "平台不是渠道，而是不同用户决策场景和分发机制。"],
  ["第一眼原理", "用户先看见什么，什么就承担第一层筛选任务。"],
  ["抖音开头留存", "抖音先看到视频，开头负责防划走。"],
  ["小红书封面标题", "小红书先看到封面和标题，点击前就要完成解释。"],
  ["视频号社交货币", "视频号重公开点赞、转发和熟人关系中的身份表达。"],
  ["公众号与私域用途", "公众号、朋友圈、社群不是推荐流，先问目的再选工具。"],
  ["平台异常诊断", "限流、标签、违规、账号身份和敏感时期要分开判断。"],
  ["标题-封面-开头", "三者不是同一个钩子，而是不同 UI 场景下的不同任务。"],
  ["泛词拆解", "拒绝用下钩子、干货、吸引人、赛道这类泛词替代具体判断。"],
  ["内容影响力分层", "不是判断内容好不好，而是判断内容在用户哪里产生影响。"],
  ["内容影响力二维六格", "按 PPT 的六类影响力，把行为层、认知层、本体层和信息传递、框架替换、身份建构对应起来。"],
  ["本体层与身份认同", "把行为和你是什么样的人绑定，是最深影响层之一。"],
  ["正当影响与PUA边界", "深层影响不是天然错误，关键看是否开放、透明、可退出、无隐藏强迫。"],
  ["内容商业操作系统", "内容、信任、交付、复盘和 AI / Skill 是一个系统。"],
  ["内容合集与产品阶梯", "账号不是单条集合，而是流量、信任、变现三类合集。"],
  ["对标账号拆解", "不要只看爆款，要按人群、痛点、合集、产品入口拆一年内容。"],
  ["复盘与数据资产表", "所有判断最终都要回填到数据和资产。"],
  ["AI-上下文工程-Skill", "AI 的价值来自上下文资产，不是单次提示词。"],
  ["Skill设计原则", "Skill 不是固定流水线，要能反问、拒绝、找来源、升级判断。"],
  ["AI产品化质量闸门", "自动化前先设计输入质量、确认点、返工和人工介入。"],
  ["AI调研模式", "广度、深度、扫盲、验证是四种不同任务。"],
  ["默会知识显性化", "把我感觉这个可以拆成触发材料、判断理由和结果回填。"],
  ["Agent工作台与AI创作系统", "Agent 工作台把项目文件、素材、规则和 AI 创作流程连成长期系统。"],
  ["Claude Code与Agent工具深度解析", "理解 Agent 原理、终端权限、循环机制、Plan Mode 和人机分工。"],
  ["Agent工具边界", "判断什么时候靠 Agent，什么时候必须由人控制。"],
  ["Agent工作台与Skill桥接", "把长期 Skill 真源留在项目里，让 Claude Code / Codex 共用。"],
  ["Agent Team聊天室", "用多角色讨论扩素材、澄清问题和生成观点。"],
  ["AI创作流程-素材到发布", "从粗糙素材到选题、开头、正文、逻辑延续和平台包装。"],
  ["文风反推与语料工程", "文风复制前先清洗和分组语料。"],
  ["提示词工程化迭代", "用版本、输入、输出、反馈记录提示词来时路。"],
]);

const explicitPatchTargets = new Map([
  ["DBS-私域要还原为销售场域变更", "公众号与私域用途"],
  ["DBS-加微信不是私域完成", "公众号与私域用途"],
  ["DBS-销售动线比渠道名更重要", "公众号与私域用途"],
  ["DBS-个人签名也是成交触点", "公众号与私域用途"],
  ["DBS-线下到线上再回到线下是一条动线", "公众号与私域用途"],
  ["DBS-做IP不是一个动作", "高光素材与KOL"],
  ["DBS-执行力拖延要问不做的好处", "泛词拆解"],
  ["DBS-旧话题仍可从底层问题重讲", "思维模型与观点深化"],
  ["DBS-平台问题先定义限流", "平台异常诊断"],
  ["DBS-骂平台要证明自己是对的", "视频号社交货币"],
  ["DBS-用户情绪需要逻辑体系接住", "内容影响力分层"],
  ["DBS-问题拆解先写四列表", "泛词拆解"],
  ["DBS-话题标签不是发布选题", "素材-观点-选题"],
  ["DBS-选题先于标题", "素材-观点-选题"],
  ["DBS-选题不成立就不发", "素材-观点-选题"],
  ["DBS-案例可以服务更大问题", "素材-观点-选题"],
  ["DBS-起号优先展示稀缺结果", "高光素材与KOL"],
  ["DBS-短视频外要做值得关注的事", "高光素材与KOL"],
  ["DBS-爆款结构可正抄反抄", "标题-封面-开头"],
  ["DBS-换主题换场景保留句式骨架", "标题-封面-开头"],
  ["DBS-过度替换会稀释结构", "标题-封面-开头"],
  ["DBS-百万博主开头优先参考", "标题-封面-开头"],
  ["DBS-十万播放以上可参考结构", "标题-封面-开头"],
  ["DBS-书名不是停留理由", "标题-封面-开头"],
  ["DBS-AI改开头前先补事实", "AI创作流程-素材到发布"],
  ["DBS-先问完疑问再让客户重写", "AI创作流程-素材到发布"],
  ["DBS-开头可以不靠爆款但要明确情绪", "标题-封面-开头"],
  ["DBS-表达欲和流量要通过审核层连接", "内容影响力分层"],
  ["DBS-用户痛感比知识背景更先出现", "标题-封面-开头"],
  ["DBS-产品案例要切到大众问题", "素材-观点-选题"],
  ["DBS-反常识要匹配受众前置知识", "选题天花板"],
  ["DBS-五秒低要用整体完播补", "抖音开头留存"],
  ["DBS-低于大盘处要回看原句", "复盘与数据资产表"],
  ["DBS-发一百条的目的不是机械堆量", "复盘与数据资产表"],
  ["DBS-抖音是相对确定的数据世界", "抖音开头留存"],
  ["DBS-一键分发会牺牲平台适配", "平台流量机制"],
  ["DBS-商家流量池会改变竞争对象", "平台流量机制"],
  ["DBS-视频号审核有价值观倾向", "视频号社交货币"],
  ["DBS-Agent是项目环境不是聊天框", "Agent工作台与AI创作系统"],
  ["DBS-启动目录决定Agent能看见什么", "Agent工作台与Skill桥接"],
  ["DBS-项目规则定义做事方式", "Agent工作台与Skill桥接"],
  ["DBS-常用Skill要记关键词", "Skill设计原则"],
  ["DBS-Skill自动更新依赖重启", "Skill设计原则"],
  ["DBS-版本号不变可能不会更新", "Skill设计原则"],
  ["DBS-不要复制两份项目资产", "Agent工作台与Skill桥接"],
  ["DBS-聊天记录不是长期资产", "Agent工作台与AI创作系统"],
  ["DBS-有效结论要写回Markdown", "Agent工作台与AI创作系统"],
  ["DBS-跨设备优先同步文件不是聊天", "Agent工作台与AI创作系统"],
  ["DBS-权威索引用来约束找文件", "Agent工作台与Skill桥接"],
  ["DBS-找到文件不代表按权威路径找", "Agent工作台与Skill桥接"],
  ["DBS-长文不能假设模型读完", "Claude Code与Agent工具深度解析"],
  ["DBS-长文要切片或派Subagent", "Claude Code与Agent工具深度解析"],
  ["DBS-AgentTeam适合多视角调查", "Agent Team聊天室"],
  ["DBS-规则歧义要用语言哲学消除", "Agent工作台与Skill桥接"],
  ["DBS-官方规范能弥合项目差距", "Agent工具边界"],
  ["DBS-排版规则也是项目执行约束", "Agent工作台与Skill桥接"],
  ["DBS-原始语料优先于压缩总结", "文风反推与语料工程"],
  ["DBS-笔记产品可能喂给模型的是压缩语料", "默会知识显性化"],
  ["DBS-STT质量决定后续分析上限", "默会知识显性化"],
  ["DBS-ElevenLabs用于第一次精加工", "默会知识显性化"],
  ["DBS-长录音要切片保留JSON", "默会知识显性化"],
  ["DBS-可读稿和原始稿要并存", "默会知识显性化"],
  ["DBS-说话人标签不能跨切片固定", "默会知识显性化"],
  ["DBS-问答暴露真实需求", "默会知识显性化"],
  ["DBS-问答要拆隐含假设", "默会知识显性化"],
  ["DBS-原话片段是知识点证据", "默会知识显性化"],
  ["DBS-内容库要按问题和判断分类", "文风反推与语料工程"],
  ["DBS-大语料要先降噪再分析", "文风反推与语料工程"],
  ["DBS-高质量语料能减少后续返工", "文风反推与语料工程"],
  ["DBS-联网检索比提示词更基础", "AI调研模式"],
  ["DBS-来源分歧要被显式汇总", "AI调研模式"],
]);

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function stripFrontmatter(text) {
  if (!text.startsWith("---\n")) return text;
  const end = text.indexOf("\n---", 4);
  return end === -1 ? text : text.slice(end + 4).replace(/^\n+/, "");
}

function frontmatter({ aliases = [], tags = [] }) {
  const aliasLines = aliases.map((alias) => `  - ${alias}`).join("\n") || "  - dontbesilent";
  const tagLines = tags.map((tag) => `  - ${tag}`).join("\n");
  return `---\naliases:\n${aliasLines}\ntags:\n${tagLines}\ncreated: ${TODAY}\n---\n\n`;
}

function readMdFiles(dir) {
  return fs
    .readdirSync(dir)
    .filter((file) => file.endsWith(".md"))
    .sort()
    .map((file) => ({
      name: file.replace(/\.md$/, ""),
      path: path.join(dir, file),
      text: fs.readFileSync(path.join(dir, file), "utf8"),
    }));
}

function extractSection(text, heading) {
  const escaped = heading.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const re = new RegExp(`## ${escaped}\\s+([\\s\\S]*?)(?=\\n## |\\n$)`);
  const match = text.match(re);
  return match ? match[1].trim() : "";
}

function extractCoreJudgment(text) {
  return extractSection(text, "核心判断") || extractSection(text, "原子判断");
}

function extractCluster(text) {
  const match = text.match(/分区：\[\[([^\]]+)\]\]/);
  return match ? match[1].trim() : "未分区";
}

function extractQuestion(text) {
  return extractSection(text, "问题").replace(/\s+/g, " ").trim();
}

function parseCrossIndex() {
  const text = fs.readFileSync(CROSS_INDEX, "utf8");
  return text
    .split(/\r?\n/)
    .filter((line) => line.startsWith("| [[主题/don哥4.24/"))
    .map((line) => {
      const rowMatch = line.match(/^\| \[\[主题\/don哥4\.24\/([^|\]]+)\|[^\]]+\]\] \| (.*?) \| (.*?) \|$/);
      if (!rowMatch) throw new Error(`Unable to parse cross-index row: ${line}`);
      return {
        donNode: rowMatch[1],
        dbsNodes: [...rowMatch[2].matchAll(/\[\[([^\]|]+)(?:\|[^\]]+)?\]\]/g)].map((match) => match[1]),
        relation: rowMatch[3],
      };
    });
}

function finalDonLink(name, label = name) {
  return `[[主题/dontbesilent/${name}|${label}]]`;
}

function finalIndexLink(label = "全量知识点索引") {
  return `[[主题/dontbesilent/全量知识点索引|${label}]]`;
}

function finalAtomLink(name, label = name) {
  return `[[主题/dontbesilent/DBS原子补丁/${name}|${label}]]`;
}

function finalAtomTableLink(name) {
  return `[[主题/dontbesilent/DBS原子补丁/${name}]]`;
}

function finalQuestionLink(name, label = name) {
  return `[[主题/dontbesilent/问题/${name}|${label}]]`;
}

function finalQuestionTableLink(name) {
  return `[[主题/dontbesilent/问题/${name}]]`;
}

function sourceLink(target, label = target) {
  const source = SOURCE_LINKS.get(target);
  return source ? `[[${source}|${label}]]` : null;
}

function rewriteWikiLinks(text, knownDonNames, atomNames, questionNames) {
  return text.replace(/\[\[([^\]]+)\]\]/g, (full, raw) => {
    const [targetWithHeading, label] = raw.split("|");
    const [target, heading] = targetWithHeading.split("#");
    const cleanTarget = target.trim();
    const display = label || cleanTarget;
    if (!cleanTarget) return full;
    if (cleanTarget.includes("/")) return full;
    if (cleanTarget === "don哥4.24") return `[[知识库/dontbesilent|${display === cleanTarget ? "dontbesilent" : display}]]`;
    if (cleanTarget === "全量知识点索引") return finalIndexLink(display);
    if (knownDonNames.has(cleanTarget)) return finalDonLink(cleanTarget, display);
    if (atomNames.has(cleanTarget)) return finalAtomLink(cleanTarget, display);
    if (questionNames.has(cleanTarget)) return finalQuestionLink(cleanTarget, display);
    const mappedSource = sourceLink(cleanTarget, display);
    if (mappedSource) return mappedSource;
    if (heading) return `[[${cleanTarget}#${heading}${label ? `|${label}` : ""}]]`;
    return full;
  });
}

function removeWikiAliasesInTableRows(text) {
  return text.split("\n").map((line) => {
    if (!line.trimStart().startsWith("|")) return line;
    return line.replace(/\[\[([^\]|]+)\|[^\]]+\]\]/g, "[[$1]]");
  }).join("\n");
}

function patchRows(atoms, patchTypeByAtom) {
  if (!atoms.length) return "暂无。";
  return [
    "| DBS 原子补丁 | 核心判断 | 触发条件 |",
    "|---|---|---|",
    ...atoms.map((atom) => {
      const judgment = extractCoreJudgment(atom.text).replace(/\|/g, " / ");
      const trigger = extractSection(atom.text, "触发条件").replace(/\|/g, " / ");
      return `| ${finalAtomTableLink(atom.name)} | ${judgment} | ${trigger} |`;
    }),
  ].join("\n");
}

function pptScreenshotLink(slide) {
  return `[[${PPT_ATTACHMENT_DIR}/slide-${String(slide).padStart(3, "0")}.png]]`;
}

function pptScreenshotLinks(slides) {
  return slides.map((slide) => pptScreenshotLink(slide)).join("、");
}

function pptPageTitle(slides) {
  return `PPT 第 ${slides.join("、")} 页`;
}

function pptSupplementBlocks(nodeName) {
  const rows = pptSupplements.get(nodeName) || [];
  if (!rows.length) return "";
  return rows.map((row) => [
    `### ${pptPageTitle(row.slides)}`,
    "",
    `补强点：${row.point}`,
    "",
    `课件原文摘录：${row.quote}`,
    "",
    `截图：${pptScreenshotLinks(row.slides)}`,
  ].join("\n")).join("\n\n");
}

const dbsOriginalFallbackAtoms = new Map([
  ["AI-上下文工程-Skill", ["DBS-Agent是项目环境不是聊天框", "DBS-项目规则定义做事方式", "DBS-Skill自然语言触发有失败率"]],
  ["AI产品化质量闸门", ["DBS-AI改开头前先补事实", "DBS-先问完疑问再让客户重写", "DBS-AI学习准确性先看产品机制"]],
  ["A类B类选题", ["DBS-起号优先展示稀缺结果", "DBS-反常识要匹配受众前置知识", "DBS-人口公约数决定上限"]],
  ["内容合集与产品阶梯", ["DBS-线下到线上再回到线下是一条动线", "DBS-销售动线比渠道名更重要", "DBS-加微信不是私域完成"]],
  ["内容商业操作系统", ["DBS-销售动线比渠道名更重要", "DBS-私域要还原为销售场域变更", "DBS-线下到线上再回到线下是一条动线"]],
  ["内容影响力二维六格", ["DBS-用户情绪需要逻辑体系接住", "DBS-表达欲和流量要通过审核层连接", "DBS-公开转发需要正当理由"]],
  ["本体层与身份认同", ["DBS-用户情绪需要逻辑体系接住", "DBS-表达欲和流量要通过审核层连接", "DBS-视频号第一眼包含熟人身份"]],
  ["正当影响与PUA边界", ["DBS-公开转发需要正当理由", "DBS-视频号审核有价值观倾向", "DBS-骂平台要证明自己是对的"]],
  ["选题系统", ["DBS-素材不是选题", "DBS-观点必须是一句判断", "DBS-选题不成立就不发"]],
  ["第一眼原理", ["DBS-小红书第一眼是封面标题", "DBS-五秒完播决定初始分发", "DBS-视频号第一眼包含熟人身份"]],
  ["状态跃迁表达", ["DBS-起号优先展示稀缺结果", "DBS-用户痛感比知识背景更先出现", "DBS-反常识要匹配受众前置知识"]],
  ["对标账号拆解", ["DBS-十万播放以上可参考结构", "DBS-百万博主开头优先参考", "DBS-过度替换会稀释结构"]],
  ["提示词工程化迭代", ["DBS-版本号不变可能不会更新", "DBS-新功能不能等模型自己知道", "DBS-有效结论要写回Markdown"]],
]);

function extractPreciseQuoteBlocks(atomText) {
  const section = extractSection(atomText, "精准原文");
  if (!section) return [];
  const blocks = [];
  let current = [];
  for (const line of section.split(/\r?\n/)) {
    if (line.startsWith(">")) {
      current.push(line);
      continue;
    }
    if (!line.trim()) {
      if (current.length) {
        blocks.push(current.join("\n"));
        current = [];
      }
      continue;
    }
    if (current.length) current.push(line);
  }
  if (current.length) blocks.push(current.join("\n"));
  return blocks.filter((block) => block.includes("来源："));
}

const dbsTranscriptCache = new Map();

function normalizeTranscriptText(text) {
  return text.replace(/[^\p{Script=Han}A-Za-z0-9]+/gu, "").toLowerCase();
}

function compactTranscriptIndex(relativePath) {
  const fullPath = path.join(ROOT, relativePath);
  if (dbsTranscriptCache.has(fullPath)) return dbsTranscriptCache.get(fullPath);
  if (!fs.existsSync(fullPath)) return null;
  const text = fs.readFileSync(fullPath, "utf8");
  let compact = "";
  const indexMap = [];
  for (let index = 0; index < text.length; index += 1) {
    const char = text[index];
    if (/[\p{Script=Han}A-Za-z0-9]/u.test(char)) {
      compact += char.toLowerCase();
      indexMap.push(index);
    }
  }
  const indexed = { text, compact, indexMap };
  dbsTranscriptCache.set(fullPath, indexed);
  return indexed;
}

function quoteParts(block) {
  const quoteLines = [];
  let sourceLine = "";
  for (const line of block.split(/\r?\n/)) {
    if (!line.startsWith(">")) continue;
    const content = line.replace(/^>\s?/, "").trim();
    if (!content) continue;
    if (content.startsWith("来源：")) sourceLine = content;
    else quoteLines.push(content);
  }
  return {
    quoteText: quoteLines.join(" "),
    sourceLine,
  };
}

function sentenceStart(text, position) {
  const min = Math.max(0, position - 1200);
  let boundaries = 0;
  for (let index = position - 1; index >= min; index -= 1) {
    if ("。！？\n".includes(text[index])) {
      boundaries += 1;
      if (boundaries >= 2) return index + 1;
    }
  }
  return min;
}

function sentenceEnd(text, position) {
  const max = Math.min(text.length, position + 1400);
  let boundaries = 0;
  for (let index = position; index < max; index += 1) {
    if ("。！？\n".includes(text[index])) {
      boundaries += 1;
      if (boundaries >= 2) return index + 1;
    }
  }
  return max;
}

function findQuoteInTranscript(quoteText, indexed) {
  const compactQuote = normalizeTranscriptText(quoteText);
  if (compactQuote.length < 24) return null;
  const windowSize = Math.min(48, Math.max(24, Math.floor(compactQuote.length / 5)));
  const starts = [
    Math.floor(compactQuote.length * 0.4),
    Math.floor(compactQuote.length * 0.15),
    Math.floor(compactQuote.length * 0.65),
    0,
  ].filter((start) => start + windowSize <= compactQuote.length);
  for (const start of starts) {
    const needle = compactQuote.slice(start, start + windowSize);
    const found = indexed.compact.indexOf(needle);
    if (found !== -1) {
      return {
        start: indexed.indexMap[found],
        end: indexed.indexMap[found + needle.length - 1] + 1,
      };
    }
  }
  return null;
}

function expandQuoteToTranscriptParagraph(block) {
  const { quoteText, sourceLine } = quoteParts(block);
  const sourcePath = sourceLine.match(/`([^`]+)`/)?.[1];
  const indexed = sourcePath ? compactTranscriptIndex(sourcePath) : null;
  if (!indexed) return block;
  const match = findQuoteInTranscript(quoteText, indexed);
  if (!match) return block;
  const start = sentenceStart(indexed.text, match.start);
  const end = sentenceEnd(indexed.text, match.end);
  const paragraph = indexed.text
    .slice(start, end)
    .replace(/\s+/g, " ")
    .trim();
  if (!paragraph) return block;
  return [
    `> ${paragraph}`,
    ">",
    `> ${sourceLine}`,
  ].join("\n");
}

function chineseNgrams(text) {
  const normalized = text
    .replace(/DBS-/g, "")
    .replace(/[^\p{Script=Han}A-Za-z0-9]+/gu, "")
    .replace(/这个|那个|一个|一种|不是|必须|可以|需要|如果|时候|什么|为什么|怎么|就是|因为|所以|用户|内容/g, "");
  const grams = new Set();
  for (const size of [2, 3, 4]) {
    for (let index = 0; index <= normalized.length - size; index += 1) {
      grams.add(normalized.slice(index, index + size));
    }
  }
  return [...grams];
}

function selectPreciseQuoteBlock(atom, nodeName) {
  const blocks = extractPreciseQuoteBlocks(atom.text);
  if (!blocks.length) return "";
  const evidenceText = [
    atom.name,
    nodeName,
    extractCoreJudgment(atom.text),
    extractSection(atom.text, "触发条件"),
  ].join("");
  const grams = chineseNgrams(evidenceText);
  const scored = blocks.map((block, index) => {
    const compactBlock = block.replace(/\s+/g, "");
    const score = grams.reduce((sum, gram) => {
      const weight = gram.length;
      return compactBlock.includes(gram) ? sum + weight : sum;
    }, 0);
    return { block, index, score };
  });
  scored.sort((a, b) => b.score - a.score || a.index - b.index);
  return expandQuoteToTranscriptParagraph(scored[0].block);
}

function dbsEvidenceAtoms(nodeName, patches, atomByName) {
  const names = [
    ...(patches.get(nodeName) || []),
    ...(dbsOriginalFallbackAtoms.get(nodeName) || []),
  ];
  const seen = new Set();
  return names
    .filter((name) => {
      if (seen.has(name)) return false;
      seen.add(name);
      return atomByName.has(name);
    })
    .slice(0, 3)
    .map((name) => atomByName.get(name));
}

function dbsOriginalSection(nodeName, patches, atomByName) {
  const atoms = dbsEvidenceAtoms(nodeName, patches, atomByName);
  const sections = atoms.map((atom) => {
    const quote = selectPreciseQuoteBlock(atom, nodeName);
    if (!quote) return "";
    return [
      `### ${atom.name}`,
      "",
      `补丁页：${finalAtomLink(atom.name)}`,
      "",
      quote,
    ].join("\n");
  }).filter(Boolean);
  if (!sections.length) return "";
  return [
    "## DBS 线下课原文",
    "",
    "以下片段来自 DBS 线下课 4.24-4.26 三天完整录音转写，已替代本节点原先引用的 don 哥 4.24 转写原文。这里保留 1-3 段最贴近本节点的完整段落；更多原文见下方 DBS 线下课补丁。",
    "",
    sections.join("\n\n"),
  ].join("\n");
}

function replaceOldOriginalQuoteSections(body, nodeName, patches, atomByName) {
  const section = dbsOriginalSection(nodeName, patches, atomByName);
  if (!section) return body;
  let inserted = false;
  return body.replace(/(^|\n)## (?:Don 哥原文|小年原文)\n\n[\s\S]*?(?=\n## |$)/g, (match, prefix) => {
    if (inserted) return "";
    inserted = true;
    return `${prefix}${section}\n`;
  });
}

function classifyFallback(atom) {
  const cluster = extractCluster(atom.text);
  const title = atom.name;
  if (explicitPatchTargets.has(title)) return explicitPatchTargets.get(title);
  if (cluster === "问题拆解与概念消歧") return "泛词拆解";
  if (cluster === "内容与选题") {
    if (/(开头|标题|书名|焦虑|痛感|句式|百万|十万)/.test(title)) return "标题-封面-开头";
    if (/(起号|值得关注|IP)/.test(title)) return "高光素材与KOL";
    if (/(天花板|公约数|反常识)/.test(title)) return "选题天花板";
    return "素材-观点-选题";
  }
  if (cluster === "数据与平台") {
    if (/(五秒|完播|留存|抖音)/.test(title)) return "抖音开头留存";
    if (/(小红书)/.test(title)) return "小红书封面标题";
    if (/(视频号|转发)/.test(title)) return "视频号社交货币";
    if (/(限流|标签|异常|审核)/.test(title)) return "平台异常诊断";
    return "平台流量机制";
  }
  if (cluster === "Agent工作台") {
    if (/(Skill|版本|更新|触发)/.test(title)) return "Skill设计原则";
    if (/(ClaudeCode|Codex|目录|规则|权威|桥接|Markdown|同步)/.test(title)) return "Agent工作台与Skill桥接";
    if (/(长文|模型|工具壳|功能)/.test(title)) return "Claude Code与Agent工具深度解析";
    if (/(Team|多视角)/.test(title)) return "Agent Team聊天室";
    return "Agent工作台与AI创作系统";
  }
  if (cluster === "隐性知识与语料工程") {
    if (/(调研|联网|来源|准确)/.test(title)) return "AI调研模式";
    if (/(文风|语料|内容库|降噪|返工)/.test(title)) return "文风反推与语料工程";
    return "默会知识显性化";
  }
  return "内容商业操作系统";
}

function trashPath(targetPath) {
  const trashDir = path.join(ROOT, ".trash");
  ensureDir(trashDir);
  const parsed = path.parse(targetPath);
  let candidate = path.join(trashDir, `${TODAY}_${parsed.base}`);
  let index = 1;
  while (fs.existsSync(candidate)) {
    candidate = path.join(trashDir, `${TODAY}_${parsed.name}-${index}${parsed.ext}`);
    index += 1;
  }
  return candidate;
}

function archiveOldUnionGraph() {
  if (!fs.existsSync(OLD_UNION_DIR)) return null;
  const destination = trashPath(OLD_UNION_DIR);
  fs.renameSync(OLD_UNION_DIR, destination);
  return destination;
}

function clearGeneratedFinalDirs() {
  ensureDir(FINAL_DIR);
  ensureDir(FINAL_ATOM_DIR);
  ensureDir(FINAL_QUESTION_DIR);
  for (const dir of [FINAL_ATOM_DIR, FINAL_QUESTION_DIR]) {
    for (const file of fs.readdirSync(dir)) {
      if (file.endsWith(".md")) fs.unlinkSync(path.join(dir, file));
    }
  }
}

function write(relPath, content) {
  const filePath = path.join(ROOT, relPath);
  ensureDir(path.dirname(filePath));
  fs.writeFileSync(filePath, content, "utf8");
}

function copyDbsAtom(atom, knownDonNames, atomNames, questionNames) {
  const body = rewriteWikiLinks(stripFrontmatter(atom.text), knownDonNames, atomNames, questionNames)
    .replace(/上级：.*\n/, "上级：[[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]\n")
    .replace(/分区：\[\[([^\]]+)\]\]/, "来源分区：$1")
    .replace(/^## 原子判断$/m, "## 核心判断");
  const content = frontmatter({
    aliases: [`dontbesilent补丁-${atom.name}`],
    tags: ["主题", "dontbesilent", "DBS原子补丁"],
  }) + body;
  write(`主题/dontbesilent/DBS原子补丁/${atom.name}.md`, content);
}

function copyDbsQuestion(question, knownDonNames, atomNames, questionNames) {
  const body = rewriteWikiLinks(stripFrontmatter(question.text), knownDonNames, atomNames, questionNames)
    .replace(/上级：.*\n/, "上级：[[主题/dontbesilent/问题库|问题库]]\n")
    .replace(/分区：([^\n]+)/, "来源分区：$1");
  const content = frontmatter({
    aliases: [`dontbesilent问题-${question.name}`],
    tags: ["主题", "dontbesilent", "问题节点"],
  }) + body;
  write(`主题/dontbesilent/问题/${question.name}.md`, content);
}

function copyDonNode(donFile, knownDonNames, atomNames, questionNames, patches, patchTypeByAtom, atomByName) {
  let body = rewriteWikiLinks(stripFrontmatter(donFile.text), knownDonNames, atomNames, questionNames);
  body = removeWikiAliasesInTableRows(body);
  body = body.replace(/上级：.*\n/, `上级：${finalIndexLink()}\n`);
  body = replaceOldOriginalQuoteSections(body, donFile.name, patches, atomByName);
  const pptBlocks = pptSupplementBlocks(donFile.name);
  if (pptBlocks) {
    body += `\n\n## PPT 课件补充\n\n这些补充来自 dontbesilent 4 月杭州线下课 PPT。PPT 用作模型、公式和页码证据；截图均为本地 PNG 位图，不包含可编辑幻灯片元件。完整页码见 [[${PPT_SOURCE_DIR}/课件页码索引|课件页码索引]]。\n\n${pptBlocks}\n`;
  }
  const nodePatches = patches.get(donFile.name) || [];
  if (nodePatches.length) {
    const atoms = nodePatches.map((name) => atomByName.get(name)).filter(Boolean);
    body += `\n\n## DBS 线下课补丁\n\n这些补丁来自 DBS 线下课 4.24-4.26。它们不替代本节点，而是把本节点拆到更细的操作层；每个补丁页都保留「精准原文」。\n\n${patchRows(atoms, patchTypeByAtom)}\n`;
  }
  const content = frontmatter({
    aliases: [`dontbesilent-${donFile.name}`],
    tags: ["主题", "dontbesilent", "最终版"],
  }) + body;
  write(`主题/dontbesilent/${donFile.name}.md`, content);
}

function buildCanvas(finalNodes) {
  const nodes = [
    { id: "entry", type: "file", file: "知识库/dontbesilent.md", x: 0, y: 0, width: 320, height: 120 },
    { id: "index", type: "file", file: "主题/dontbesilent/全量知识点索引.md", x: 0, y: 180, width: 320, height: 120 },
    { id: "patch", type: "file", file: "主题/dontbesilent/DBS线下课补丁索引.md", x: 420, y: 180, width: 320, height: 120 },
    { id: "qa", type: "file", file: "主题/dontbesilent/问题库.md", x: -420, y: 180, width: 320, height: 120 },
  ];
  const edges = [
    { id: "entry-index", fromNode: "entry", fromSide: "bottom", toNode: "index", toSide: "top" },
    { id: "entry-patch", fromNode: "entry", fromSide: "right", toNode: "patch", toSide: "top" },
    { id: "entry-qa", fromNode: "entry", fromSide: "left", toNode: "qa", toSide: "top" },
  ];
  finalNodes.slice(0, 12).forEach((name, index) => {
    const id = `node-${index}`;
    nodes.push({
      id,
      type: "file",
      file: `主题/dontbesilent/${name}.md`,
      x: -660 + (index % 6) * 260,
      y: 420 + Math.floor(index / 6) * 160,
      width: 220,
      height: 110,
    });
    edges.push({ id: `index-${id}`, fromNode: "index", fromSide: "bottom", toNode: id, toSide: "top" });
  });
  return `${JSON.stringify({ nodes, edges }, null, 2)}\n`;
}

function main() {
  const archivedUnion = archiveOldUnionGraph();
  clearGeneratedFinalDirs();
  ensureDir(OUTPUT_DIR);

  const donFiles = readMdFiles(DON_DIR).filter((file) => file.name !== "全量知识点索引" && file.name !== "图谱说明");
  const atoms = readMdFiles(DBS_ATOM_DIR);
  const questions = readMdFiles(DBS_QUESTION_DIR);
  const knownDonNames = new Set(donFiles.map((file) => file.name));
  const atomNames = new Set(atoms.map((file) => file.name));
  const questionNames = new Set(questions.map((file) => file.name));
  const atomByName = new Map(atoms.map((file) => [file.name, file]));
  const questionByName = new Map(questions.map((file) => [file.name, file]));
  const crossRows = parseCrossIndex();

  const patches = new Map();
  const patchTypeByAtom = new Map();
  function addPatch(donNode, atomName, type) {
    if (!knownDonNames.has(donNode) || !atomNames.has(atomName)) return;
    if (!patches.has(donNode)) patches.set(donNode, []);
    if (!patches.get(donNode).includes(atomName)) patches.get(donNode).push(atomName);
    if (!patchTypeByAtom.has(atomName)) patchTypeByAtom.set(atomName, type);
  }
  for (const row of crossRows) {
    for (const atomName of row.dbsNodes) addPatch(row.donNode, atomName, "重合细化");
  }
  for (const atom of atoms) {
    if (patchTypeByAtom.has(atom.name)) continue;
    addPatch(classifyFallback(atom), atom.name, "新增补丁");
  }

  for (const atom of atoms) copyDbsAtom(atom, knownDonNames, atomNames, questionNames);
  for (const question of questions) copyDbsQuestion(question, knownDonNames, atomNames, questionNames);
  for (const donFile of donFiles) copyDonNode(donFile, knownDonNames, atomNames, questionNames, patches, patchTypeByAtom, atomByName);

  const allPatchAtoms = [...patches.values()].flat();
  const unassigned = atoms.map((atom) => atom.name).filter((name) => !allPatchAtoms.includes(name));

  const categorySections = categories.map((category) => {
    const rows = category.nodes
      .filter((name) => knownDonNames.has(name))
      .map((name) => `- ${finalDonLink(name)}：${nodeDescriptions.get(name) || "待补充说明。"}`)
      .join("\n");
    return `## ${category.title}\n\n${rows}`;
  }).join("\n\n");

  const mainLineSection = [
    "## 怎么读这张索引",
    "",
    "这张索引只有下面 5 个大类。阅读顺序就是这 5 块从上到下走。",
    "",
    "- 第 1 块：[[#选题与素材|选题与素材]]，把素材、观点、人群痛点变成可发布选题。",
    "- 第 2 块：[[#平台与分发|平台与分发]]，判断内容在哪个平台、哪种分发场景里被看见。",
    "- 第 3 块：[[#包装与表达|包装与表达]]，把选题改成用户愿意点击、停留、收藏或转发的入口。",
    "- 第 4 块：[[#账号与商业|账号与商业]]，把单条内容放进账号信任、产品阶梯和复盘系统里。",
    "- 第 5 块：[[#AI 与工作流|AI 与工作流]]，把素材、规则、复盘和方法沉淀成 AI 可以调用的上下文。",
    "",
    "其中 [[主题/dontbesilent/内容商业操作系统|内容商业操作系统]] 是「账号与商业」里的总框架节点，不是第 6 个大类。",
  ].join("\n");

  const index = `${frontmatter({
    aliases: ["dontbesilent全量知识点索引"],
    tags: ["主题", "dontbesilent", "索引"],
  })}# 全量知识点索引\n\n上级：[[知识库/dontbesilent|dontbesilent]]\n\n这是最终版 dontbesilent 知识库的唯一主索引。它只负责导航：按原 \`don哥4.24\` 的五个大类组织主干知识点；DBS 线下课的细颗粒度内容已经补进对应知识点页面末尾；杭州线下课 PPT 作为模型、公式和页码证据补进相关主干节点。\n\n${mainLineSection}\n\n${categorySections}\n\n## 补丁与问题\n\n- [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]：DBS 线下课原子补丁总表；平时优先从上面的主干知识点进入。\n- [[主题/dontbesilent/问题库|问题库]]：真实提问和回答路径。\n- [[主题/dontbesilent/来源索引|来源索引]]：原始录音、转写、PPT 课件和生成脚本位置。\n`;

  const patchByTarget = [...patches.entries()].sort(([a], [b]) => a.localeCompare(b, "zh-Hans-CN"));
  const patchIndexRows = patchByTarget.map(([donNode, atomList]) => {
    const rows = atomList
      .map((atomName) => {
        const atom = atomByName.get(atomName);
        const judgment = extractCoreJudgment(atom.text).replace(/\|/g, " / ");
        return `| ${finalAtomTableLink(atomName)} | ${judgment} |`;
      })
      .join("\n");
    return `## 补到：${finalDonLink(donNode)}\n\n| 原子补丁 | 核心判断 |\n|---|---|\n${rows}`;
  }).join("\n\n");
  const patchIndex = `${frontmatter({
    aliases: ["dontbesilent-DBS线下课补丁索引"],
    tags: ["主题", "dontbesilent", "DBS原子补丁"],
  })}# DBS 线下课补丁索引\n\n上级：${finalIndexLink()}\n\n这里不是第三个知识库，而是最终版 dontbesilent 的补丁层。每个补丁只讲一个判断，并保留 DBS 线下课精准原文。\n\n全部 DBS 原子补丁：${atoms.length} 个。\n\n${patchIndexRows}\n`;

  const questionRows = questions.map((question) => `| ${finalQuestionTableLink(question.name)} | ${extractQuestion(question.text).replace(/\|/g, " / ")} |`).join("\n");
  const questionIndex = `${frontmatter({
    aliases: ["dontbesilent问题库"],
    tags: ["主题", "dontbesilent", "问题库"],
  })}# 问题库\n\n上级：${finalIndexLink()}\n\n问题库单独维护。主干节点回答“一个判断是什么”，问题节点回答“真实学员具体卡在哪里”。\n\n## don 哥观众问答\n\n- [[主题/dontbesilent/观众提问与don哥回复清单|观众提问与 don 哥回复清单]]\n\n## DBS 线下课独立问题节点\n\n| 问题节点 | 问题 |\n|---|---|\n${questionRows}\n`;

  const sourceIndex = `${frontmatter({
    aliases: ["dontbesilent来源索引"],
    tags: ["主题", "dontbesilent", "来源索引"],
  })}# 来源索引\n\n上级：${finalIndexLink()}\n\n最终版 dontbesilent 是唯一阅读入口；旧图谱已从 Obsidian 可见主目录移出，原始资料、转写目录和 PPT 课件只作为来源证据保留。\n\n## 最终入口\n\n- [[知识库/dontbesilent|dontbesilent 稳定入口]]\n- [[主题/dontbesilent/全量知识点索引|全量知识点索引]]\n- [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]\n- [[主题/dontbesilent/问题库|问题库]]\n- [dontbesilent.canvas](dontbesilent.canvas)\n\n## 来源资料\n\n- [[原始资料/don哥4.24/音频转写索引|don哥4.24 音频转写索引]]\n- [[原始资料/dbs线下课4.24-4.26/音频转写索引|DBS 线下课音频转写索引]]\n- [[outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/READABLE_TRANSCRIPT|DBS 线下课带时间戳可读转写]]\n- [[${PPT_SOURCE_DIR}/课件页码索引|dontbesilent 4 月杭州线下课 PPT 页码索引]]\n- [[${PPT_SOURCE_DIR}/课件全文|dontbesilent 4 月杭州线下课 PPT 全文抽取]]\n\n## PPT 截图证据\n\n- [[${PPT_SOURCE_DIR}/dontbesilent 4月杭州线下课 PPT_方源.pptx|PPT 原文件本地副本]]：仅保存在本地仓库，用于追溯来源。\n- [[${PPT_SOURCE_DIR}/slides.json|slides.json]]：PPTX 内部文字抽取和截图路径索引。\n- [[${PPT_ATTACHMENT_DIR}/slide-001.png|slide-001.png]] 到 [[${PPT_ATTACHMENT_DIR}/slide-${PPT_SLIDE_COUNT}.png|slide-${PPT_SLIDE_COUNT}.png]]：${PPT_SLIDE_COUNT} 张本地 PNG 位图截图，不包含可编辑幻灯片元件。\n\n## 旧入口归档\n\n- \`项目/don哥4.24.md\`、\`项目/don哥4.24.canvas\`、\`主题/don哥4.24/\` 已移入 \`.trash/2026-04-28_*\`。\n- \`项目/dbs线下课4.24-4.26入库项目.md\`、\`知识库/dbs线下课4.24-4.26.md\`、\`主题/dbs线下课4.24-4.26/\` 已移入 \`.trash/2026-04-28_*\`。\n- 这些归档只用于必要时追溯旧结构，不再作为 Obsidian 阅读入口。\n\n## 生成脚本\n\n- \`scripts/build_dontbesilent_final_kb.cjs\`：生成最终版单库、DBS 原子补丁、问题节点、PPT 课件补充、映射 JSON 和 Canvas。\n- \`scripts/extract_dontbesilent_ppt_assets.py\`：复制本地 PPT 并抽取课件文字、页码索引和 slides.json。\n- \`scripts/export_dontbesilent_ppt_pngs.py\`：通过 PowerPoint 渲染导出 ${PPT_SLIDE_COUNT} 张 PNG 截图。\n- \`outputs/dontbesilent_final_kb/final_manifest.json\`：机器可读统计。\n`;

  const entry = `${frontmatter({
    aliases: ["dontbesilent", "dontbesilent知识库"],
    tags: ["知识库", "dontbesilent", "最终版"],
  })}# dontbesilent\n\n这是最终版 dontbesilent 单一知识库入口。\n\n它以原 \`don哥4.24\` 的主干梳理方式为骨架，把 DBS 线下课 4.24-4.26 的 109 个原子知识点作为补丁补入，并保留每个 DBS 补丁的「精准原文」；杭州线下课 PPT 作为模型、公式和页码证据补进主干节点。\n\n## 打开入口\n\n- [[主题/dontbesilent/全量知识点索引|全量知识点索引]]\n- [[主题/dontbesilent/DBS线下课补丁索引|DBS 线下课补丁索引]]\n- [[主题/dontbesilent/问题库|问题库]]\n- [[主题/dontbesilent/来源索引|来源索引]]\n- [[原始资料/dontbesilent杭州线下课PPT/课件页码索引|PPT 课件页码索引]]\n- [dontbesilent.canvas](../主题/dontbesilent/dontbesilent.canvas)\n\n## 阅读方式\n\n- 先按 [[主题/dontbesilent/全量知识点索引|全量知识点索引]] 读主干。\n- 在主干节点末尾看「PPT 课件补充」和「DBS 线下课补丁」。\n- 要查原话，进入具体的 [[主题/dontbesilent/DBS线下课补丁索引|DBS 原子补丁页]]，每页都有「精准原文」。\n- 要查课件画面，进入 [[原始资料/dontbesilent杭州线下课PPT/课件页码索引|PPT 课件页码索引]]，每页链接到本地 PNG 截图。\n\n## 当前规模\n\n| 类型 | 数量 |\n|---|---:|\n| 主干知识节点 | ${donFiles.length} |\n| DBS 原子补丁 | ${atoms.length} |\n| DBS 问题节点 | ${questions.length} |\n| PPT 截图页 | ${PPT_SLIDE_COUNT} |\n| PPT 补强主干节点 | ${pptSupplements.size} |\n| 最终版主题文件 | ${donFiles.length + atoms.length + questions.length + 4} |\n`;

  write("知识库/dontbesilent.md", entry);
  write("主题/dontbesilent/全量知识点索引.md", index);
  write("主题/dontbesilent/DBS线下课补丁索引.md", patchIndex);
  write("主题/dontbesilent/问题库.md", questionIndex);
  write("主题/dontbesilent/来源索引.md", sourceIndex);
  write("主题/dontbesilent/dontbesilent.canvas", buildCanvas(categories.flatMap((category) => category.nodes).filter((name) => knownDonNames.has(name))));

  const manifest = {
    generatedAt: TODAY,
    policy: "最终版单一知识库。don哥4.24 为主干，DBS 线下课为原子补丁和问题层。",
    archivedUnion,
    counts: {
      finalMainNodes: donFiles.length,
      dbsAtomicPatches: atoms.length,
      dbsQuestionNodes: questions.length,
      pptSlides: PPT_SLIDE_COUNT,
      pptSupplementedNodes: pptSupplements.size,
      pptSupplementRows: [...pptSupplements.values()].reduce((sum, rows) => sum + rows.length, 0),
      overlapPatches: [...patchTypeByAtom.values()].filter((type) => type === "重合细化").length,
      newPatches: [...patchTypeByAtom.values()].filter((type) => type === "新增补丁").length,
      unassignedPatches: unassigned.length,
    },
    entry: "知识库/dontbesilent.md",
    themeRoot: "主题/dontbesilent/",
    ppt: {
      sourceDir: PPT_SOURCE_DIR,
      attachmentDir: PPT_ATTACHMENT_DIR,
      slideCount: PPT_SLIDE_COUNT,
      policy: "PPT 课件补充只引用本地 PNG 位图截图，不生成单页 PPTX、PDF、SVG、EMF 或可编辑版式产物。",
    },
    patchTargets: Object.fromEntries([...patches.entries()]),
  };
  write("outputs/dontbesilent_final_kb/final_manifest.json", `${JSON.stringify(manifest, null, 2)}\n`);

  console.log(`Generated final dontbesilent KB: ${donFiles.length} main nodes, ${atoms.length} DBS patches, ${questions.length} questions.`);
  if (archivedUnion) console.log(`Archived old union graph to ${path.relative(ROOT, archivedUnion)}`);
}

main();
