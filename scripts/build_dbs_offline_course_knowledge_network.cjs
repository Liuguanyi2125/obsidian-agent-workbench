#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const TRANSCRIPT_ROOT = path.join(
  ROOT,
  "outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426"
);
const THEME_ROOT = path.join(ROOT, "主题/dbs线下课4.24-4.26");
const CONCEPT_ROOT = path.join(THEME_ROOT, "知识点");
const CLUSTER_ROOT = path.join(THEME_ROOT, "分区");
const OUTPUT_ROOT = path.join(ROOT, "outputs/dbs_offline_course_knowledge_network");

const daySources = [
  {
    label: "第一天",
    file: path.join(TRANSCRIPT_ROOT, "days/01-第一天-FULL_TRANSCRIPT.txt"),
  },
  {
    label: "第二天",
    file: path.join(TRANSCRIPT_ROOT, "days/02-第二天-FULL_TRANSCRIPT.txt"),
  },
  {
    label: "第三天",
    file: path.join(TRANSCRIPT_ROOT, "days/03-第三天-FULL_TRANSCRIPT.txt"),
  },
];

const clusters = [
  {
    name: "把事情搞清楚",
    description:
      "第一天主线：不要急着回答问题，先拆概念、假设、目的和手段，把浓缩词还原成可讨论的真实过程。",
  },
  {
    name: "内容与选题",
    description:
      "第二天主线：从素材到观点再到选题，判断人口公约数、第一眼和平台包装，而不是把话题当选题。",
  },
  {
    name: "数据与平台",
    description:
      "用五秒完播、整体完播和留存曲线定位内容问题，并理解平台流量池、审核和限流定义的差异。",
  },
  {
    name: "Agent工作台",
    description:
      "第三天主线：Claude Code、Codex、Skill、权威索引、项目文件夹和聊天记录的工程化边界。",
  },
  {
    name: "语料与隐性知识",
    description:
      "把录音、问答和经验转成原始语料、清洗语料、可复用知识库，再用 AI 继续分析。",
  },
];

const concepts = [
  {
    title: "DBS-把事情搞清楚",
    cluster: "把事情搞清楚",
    definition:
      "内容创作和商业诊断的第一步不是马上给答案，而是把一个问题背后的概念、假设、场景和因果链条讲清楚。",
    why:
      "很多内容失败不是表达技巧差，而是创作者自己没搞清楚要讲的事情。搞清楚之后，开头、案例和判断才有真正的稀缺性。",
    method: [
      "先问：这个词到底指什么问题，而不是直接解释这个词。",
      "把问题背后的定义、假设、目的、手段拆出来。",
      "用案例检验解释是否能覆盖现实中的多种情况。",
      "确认自己能用一句清楚的话讲出核心判断，再进入包装。",
    ],
    mistakes: [
      "把执行力、私域、IP、引流等浓缩词当成已经清楚的概念。",
      "用爆款技巧遮盖自己没有想清楚的问题。",
      "看见别人讲过同一话题，就误以为这个话题已经没有新东西可讲。",
    ],
    related: ["DBS-浓缩词拆解", "DBS-问题先翻译再回答", "DBS-创作前的研究周"],
    keywords: ["把话讲清楚", "搞清楚", "创作流程", "执行力", "愿意花一个星期"],
  },
  {
    title: "DBS-问题先翻译再回答",
    cluster: "把事情搞清楚",
    definition:
      "面对模糊问题时，先把自然语言问题翻译成更明确的结构化问题，再开始回答。",
    why:
      "用户问出的句子常常混合了定义、期望、场景和手段。如果不翻译，回答会在歧义里打转。",
    method: [
      "找出问题中的关键词和默认定义。",
      "识别提问者真正想达成的目的。",
      "把手段换成无歧义表述。",
      "重新定义要研究的关系，再回答。",
    ],
    mistakes: [
      "逐字回答原问题。",
      "把提问者使用的词当成权威定义。",
      "忽略问题里隐藏的“我本应该成功”的假设。",
    ],
    related: ["DBS-目的手段分析", "DBS-私域不是加微信"],
    keywords: ["翻译一下", "形式逻辑", "假设", "重新研究", "关系"],
  },
  {
    title: "DBS-浓缩词拆解",
    cluster: "把事情搞清楚",
    definition:
      "私域、IP、人设、引流、执行力等词是高度压缩的标签，必须拆成具体对象、动作、关系和场景。",
    why:
      "浓缩词会吞掉真正影响结果的细节，让完全不同的事情看起来像同一件事。",
    method: [
      "问这个词在当前问题里具体指哪个对象。",
      "把一个词拆成多个连续动作。",
      "比较同名动作背后的细节是否相同。",
      "用真实流程替代抽象标签。",
    ],
    mistakes: [
      "把“做 IP”当作方法，而不是结果标签。",
      "把“加私域”当作销售能力。",
      "把“发单货”当作别人有流量的全部原因。",
    ],
    related: ["DBS-销售动线与场域变更", "DBS-限流定义与平台流量池"],
    keywords: ["浓缩", "做 IP", "做人设", "引流", "每一个词"],
  },
  {
    title: "DBS-目的手段分析",
    cluster: "把事情搞清楚",
    definition:
      "把问题拆成目的和手段：先确认想达成什么，再判断所用手段是否真的服务于这个目的。",
    why:
      "许多商业问题看似是方法问题，实质是目的与手段之间的关系没有被验证。",
    method: [
      "明确目的：想卖掉、想涨粉、想让用户信任，还是想转化。",
      "明确手段：加微信、发内容、换标题、做活动。",
      "判断手段是否改变了关键条件。",
      "如果手段无效，回到目的重新找路径。",
    ],
    mistakes: [
      "只优化手段，不验证目的是否合理。",
      "把别人成功时出现过的动作当成充分条件。",
      "把场域迁移误认为关系增强。",
    ],
    related: ["DBS-问题先翻译再回答", "DBS-私域不是加微信"],
    keywords: ["目的和手段", "目的", "手段", "想卖掉", "关系"],
  },
  {
    title: "DBS-私域不是加微信",
    cluster: "把事情搞清楚",
    definition:
      "私域不是把人加到微信，而是一套由信任、信息、节奏、分组、触达和销售设计组成的关系系统。",
    why:
      "如果只把私域理解成加微信，就会忽略用户为什么愿意买、什么时候买、如何被反复影响。",
    method: [
      "先区分原有场域和新场域。",
      "检查迁移前后用户看到的信息是否变化。",
      "设计加微信之前、添加时、添加后、离店后等触点。",
      "把朋友圈、私聊、群、线下体验作为连续销售动线。",
    ],
    mistakes: [
      "以为加了几百人就应该出单。",
      "朋友圈内容和公众号内容完全一样。",
      "没有设计添加前的理由、添加后的信任和成交节奏。",
    ],
    related: ["DBS-销售动线与场域变更", "DBS-目的手段分析"],
    keywords: ["私域", "加微信", "卖掉", "销售场域", "个人签名"],
  },
  {
    title: "DBS-销售动线与场域变更",
    cluster: "把事情搞清楚",
    definition:
      "销售不是一个单点动作，而是用户在线上、线下、社交关系和交易场景之间连续移动的动线。",
    why:
      "同样叫引流，背后可能是完全不同的用户旅程。真正影响成交的是每个触点如何改变认知和信任。",
    method: [
      "画出用户第一次看到内容到成交后的所有触点。",
      "标出每个触点要解决的不确定性。",
      "判断场域变更是否增加了信息、信任或购买理由。",
      "不要用一个词概括整个销售过程。",
    ],
    mistakes: [
      "只看最终成交发生在哪个渠道。",
      "忽略评论区、个人签名、门店体验、销售跟进和售后。",
      "把线上到线下再回到线上的流程压成“私域”两个字。",
    ],
    related: ["DBS-私域不是加微信", "DBS-浓缩词拆解"],
    keywords: ["动线", "场域", "线上", "线下", "销售流程"],
  },
  {
    title: "DBS-执行力问题的隐藏收益",
    cluster: "把事情搞清楚",
    definition:
      "拖延和不执行表面上是损失，背后可能保护了某个更大的收益，例如避免失败、避免暴露、保留幻想或维持关系。",
    why:
      "执行力内容之所以容易讲烂，是因为多数回答只给方法，不解释人为什么不执行。",
    method: [
      "不要只问怎么提高执行力。",
      "问不做这件事给当事人带来了什么保护。",
      "用多个真实情境验证解释是否能覆盖。",
      "把隐藏收益讲清楚，再谈行动改变。",
    ],
    mistakes: [
      "把执行力等同于自律。",
      "用励志话术替代心理机制。",
      "没有解释为什么人明知有害还继续拖延。",
    ],
    related: ["DBS-把事情搞清楚", "DBS-创作前的研究周"],
    keywords: ["拖延", "执行力", "更大的好处", "心理咨询", "背后"],
  },
  {
    title: "DBS-创作前的研究周",
    cluster: "把事情搞清楚",
    definition:
      "一条真正有新意的内容，往往来自持续数天甚至数周的问题研究，而不是开拍前临时找观点。",
    why:
      "当创作者愿意把一个问题研究到能解释现实，内容就不再依赖包装技巧。",
    method: [
      "围绕一个没搞清楚的问题持续记录碎片想法。",
      "用 AI 辅助讨论，但不断检验答案能否解释身边案例。",
      "积累到能讲清楚后，再压缩为脚本。",
      "把研究过程留下来，成为后续选题素材。",
    ],
    mistakes: [
      "被要求今天拍一个话题时才开始想。",
      "把日更当成研究替代品。",
      "只攒存量经验，不继续研究新问题。",
    ],
    related: ["DBS-把事情搞清楚", "DBS-素材观点选题三分法"],
    keywords: ["花一个星期", "断断续续", "研究清楚", "有点想法我就发", "创作流程"],
  },
  {
    title: "DBS-素材观点选题三分法",
    cluster: "内容与选题",
    definition:
      "素材是原始问题和案例，观点是对素材的判断，选题是面向受众的一句完整表达，三者不能混用。",
    why:
      "很多人把别人问的问题、一个话题标签或一个案例当成选题，导致内容不聚焦也不吸引人。",
    method: [
      "先收集来自群聊、客户、评论和生活的素材。",
      "把相似素材交给 AI 或自己归纳出潜在判断。",
      "用一句完整的话写出这条内容到底讲什么。",
      "再判断这个选题是否有流量、是否能讲出结果。",
    ],
    mistakes: [
      "把“执行力”这种标签当选题。",
      "别人问什么就直接拍什么。",
      "没有把素材转换成清晰判断。",
    ],
    related: ["DBS-选题人口公约数", "DBS-创作前的研究周"],
    keywords: ["素材", "观点", "选题", "我想知道我的选题是什么", "话题类目"],
  },
  {
    title: "DBS-选题人口公约数",
    cluster: "内容与选题",
    definition:
      "选题能覆盖的共同经验越大，潜在传播上限越高；小范围反常识只能在小圈层内有效。",
    why:
      "爆款不仅取决于开头结构，还取决于选题本身能让多少人有感、愿意看、愿意转发。",
    method: [
      "判断这个问题是否需要大量前置知识。",
      "估计多少人经历过、羡慕过、痛过或误解过。",
      "把小案例放到更大的社会、商业或生活问题里。",
      "如果案例小，换成更大的上位问题。",
    ],
    mistakes: [
      "只因为自己感兴趣就认为大众会感兴趣。",
      "把果粉、专业人群的小反常识当大众选题。",
      "只抄开头，不检查选题覆盖面。",
    ],
    related: ["DBS-爆款开头结构复用", "DBS-素材观点选题三分法"],
    keywords: ["人口公约数", "覆盖", "更多人", "大多数人", "选题本身"],
  },
  {
    title: "DBS-爆款开头结构复用",
    cluster: "内容与选题",
    definition:
      "爆款开头可以抽取结构后复用，通过换主题、场景、人物、时间或反向表达迁移到新内容。",
    why:
      "开头决定五秒完播，成熟爆款结构已经被数据验证，可以作为新内容的第一眼模板。",
    method: [
      "收集十万播放以上内容，优先看百万博主。",
      "拆出前五秒的句式结构和情绪结构。",
      "保留核心结构，只替换主题、对象、场景或方向。",
      "避免过度改写导致结构失效。",
    ],
    mistakes: [
      "只抄主题，不抄结构。",
      "替换太多，失去原结构的停留力。",
      "忽略原创选题的人口公约数。",
    ],
    related: ["DBS-五秒完播优先级", "DBS-信息价值前置"],
    keywords: ["爆款开头", "照着它抄", "换主题", "换场景", "结构"],
  },
  {
    title: "DBS-信息价值前置",
    cluster: "内容与选题",
    definition:
      "开头要先告诉用户为什么这条内容值得看，而不是先介绍对象、背景或作者自己。",
    why:
      "用户不是因为一个书名、人物或行业介绍停留，而是因为他立刻看见了与自己有关的信息价值。",
    method: [
      "第一句话放用户能得到的价值、损失、冲突或身份变化。",
      "把对象介绍放到价值之后。",
      "让 AI 改开头时明确要求信息价值前置。",
      "对比百万博主和普通博主的同题开头。",
    ],
    mistakes: [
      "先讲这是什么书、谁写的、我为什么推荐。",
      "把知识背景当成用户停留理由。",
      "开头只有描述，没有利益或冲突。",
    ],
    related: ["DBS-爆款开头结构复用", "DBS-焦虑点开头"],
    keywords: ["信息价值前置", "重点前置", "用户为什么要看", "这本书", "开头"],
  },
  {
    title: "DBS-焦虑点开头",
    cluster: "内容与选题",
    definition:
      "当内容涉及避坑、风险或重大决策时，开头要站在当事人的焦虑处说话，而不是先铺陈背景。",
    why:
      "用户是否停留，取决于他是否立刻感到这件事和自己的损失、恐惧或愿望有关。",
    method: [
      "先补齐事实，让 AI 或自己真正理解案例。",
      "找出当事人最怕失去的东西。",
      "用具体损失和身份场景打开。",
      "再进入案例和解决方案。",
    ],
    mistakes: [
      "没有讲清业务角色和风险场景。",
      "先自我介绍资历。",
      "让 AI 在事实不足时硬写焦虑。",
    ],
    related: ["DBS-信息价值前置", "DBS-爆款开头结构复用"],
    keywords: ["焦虑", "妈妈", "被开发商", "激活", "开头"],
  },
  {
    title: "DBS-五秒完播优先级",
    cluster: "数据与平台",
    definition:
      "短视频爆款概率里，五秒完播通常比整体完播更关键，它决定内容是否进入下一轮分发。",
    why:
      "第一眼停不住，后面的结构再好也没有机会被看见。",
    method: [
      "把脚本开头单独当成一个产品打磨。",
      "参考已验证爆款结构。",
      "目标是五秒完播高于 50%。",
      "如果整体完播偏低，尽量把五秒完播拉高补偿。",
    ],
    mistakes: [
      "用一两小时写正文，却只花几分钟写开头。",
      "把账号粉丝量当作十万播放以上内容的主要原因。",
      "没有单独复盘前五秒。",
    ],
    related: ["DBS-留存曲线复盘", "DBS-爆款开头结构复用"],
    keywords: ["五秒完播", "百分之五十", "整体完播", "爆款概率", "前五秒"],
  },
  {
    title: "DBS-留存曲线复盘",
    cluster: "数据与平台",
    definition:
      "每条视频发布后，要用留存曲线定位用户在哪一秒离开，并把对应文案记录下来，形成复盘资产。",
    why:
      "留存曲线能把“感觉不好”变成具体句子、具体秒数和可迭代问题。",
    method: [
      "打开创作者中心看留存分析。",
      "记录低于大盘的秒点和当时说的话。",
      "判断是啰嗦、没讲清楚、关键词错误还是结构断裂。",
      "把一百条视频的掉点整理成文件，供后续文案检查。",
    ],
    mistakes: [
      "机械发一百条但不看曲线。",
      "只看播放量，不看掉点原因。",
      "没有把复盘数据变成可被 AI 读取的文档。",
    ],
    related: ["DBS-五秒完播优先级", "DBS-平台包装差异"],
    keywords: ["留存曲线", "大盘", "第八秒", "低于大盘", "复盘"],
  },
  {
    title: "DBS-平台包装差异",
    cluster: "数据与平台",
    definition:
      "抖音、小红书、视频号的第一眼和分发逻辑不同，同一内容不能只复制上传，要分别改包装。",
    why:
      "不同平台让用户停留、转发、点赞的理由不同，统一标题和封面会牺牲适配。",
    method: [
      "抖音优先开头、标题停留和留存曲线。",
      "小红书优先标题封面和双列信息流第一眼。",
      "视频号优先社交身份表达和转发理由。",
      "同一核心观点按平台重写外层包装。",
    ],
    mistakes: [
      "把一键分发当效率。",
      "忽略视频号用户愿不愿公开点赞和转发。",
      "在小红书只改正文，不改标题封面。",
    ],
    related: ["DBS-五秒完播优先级", "DBS-限流定义与平台流量池"],
    keywords: ["抖音", "小红书", "视频号", "一键分发", "包装"],
  },
  {
    title: "DBS-限流定义与平台流量池",
    cluster: "数据与平台",
    definition:
      "限流不是一个简单的开关，可能是账号标签、内容标签、流量池比例、审核策略和商业化目标共同作用的结果。",
    why:
      "用户感受到流量下降，不等于平台按用户理解的方式“限流”；必须先定义下降来自哪里。",
    method: [
      "先区分审核、标签、流量池、内容质量和平台策略。",
      "比较长期基准，而不是单条异常。",
      "理解商家、素人、大号可能被放进不同竞争池。",
      "判断是可恢复问题还是账号标签问题。",
    ],
    mistakes: [
      "所有异常都叫限流。",
      "删除内容后以为平台标签一定消失。",
      "把小红书经验直接套到抖音。",
    ],
    related: ["DBS-平台包装差异", "DBS-浓缩词拆解"],
    keywords: ["限流", "流量池", "标签", "小红书", "审核"],
  },
  {
    title: "DBS-起号结果证明",
    cluster: "内容与选题",
    definition:
      "起号最自然的逻辑不是硬凹观点，而是展示自己做成过、正在做或值得被关注的稀缺事情。",
    why:
      "互联网关注的原始理由是：这个人做了值得我关注的事。结果和经历本身就是关注资产。",
    method: [
      "如果有稀缺结果，优先讲清结果和过程。",
      "把短视频外的真实行动变成内容来源。",
      "用结果建立信任，再扩展观点。",
      "没有结果时，不要用观点硬装人设。",
    ],
    mistakes: [
      "以为起号只能天天找观点。",
      "短视频外不做值得关注的事。",
      "把晒结果理解成单纯炫耀。",
    ],
    related: ["DBS-素材观点选题三分法", "DBS-选题人口公约数"],
    keywords: ["起号", "我造了船", "值得被关注", "晒结果", "短视频以外"],
  },
  {
    title: "DBS-Agent工作台边界",
    cluster: "Agent工作台",
    definition:
      "Agent 工作台不是聊天框，而是带文件系统、规则、上下文、工具调用和执行边界的项目环境。",
    why:
      "创作者即使只写文案，也会遇到长文件、Skill、上下文、历史资料和多工具协作问题。",
    method: [
      "知道启动时加载哪些规则文件。",
      "知道模型、客户端壳子和本地工具的边界。",
      "长任务用项目文件夹承载，不依赖聊天记忆。",
      "新功能要人主动理解和调用，不等模型自己知道。",
    ],
    mistakes: [
      "以为任务简单就不用懂工具边界。",
      "把模型不知道新功能理解为工具没有这个功能。",
      "把所有东西塞进一个长聊窗口。",
    ],
    related: ["DBS-Skill手动调用与更新", "DBS-长文处理要用Subagent"],
    keywords: ["工具边界", "agent", "Cloud Code", "Codex", "壳子"],
  },
  {
    title: "DBS-Skill手动调用与更新",
    cluster: "Agent工作台",
    definition:
      "Skill 的自然语言触发和自动更新都有失败率，关键 Skill 要尽量手动调用、手动更新、检查运行目录。",
    why:
      "Skill 明明存在但没有被调用，用户常常察觉不到；自动更新也可能受网络、窗口重启和版本号影响。",
    method: [
      "常用 Skill 记住名称或关键词。",
      "通过斜杠菜单或明确名称手动调用。",
      "更新时优先用明确命令手动执行。",
      "检查本地运行目录和版本号，而不是只看界面搜索结果。",
    ],
    mistakes: [
      "完全依赖自然语言触发。",
      "窗口长期不重启，导致新版本不生效。",
      "版本号没变却以为自动更新会识别内容变化。",
    ],
    related: ["DBS-Agent工作台边界", "DBS-ClaudeCode与Codex共用项目"],
    keywords: ["skill", "自动更新", "手动更新", "版本号", "自然语言"],
  },
  {
    title: "DBS-ClaudeCode与Codex共用项目",
    cluster: "Agent工作台",
    definition:
      "Claude Code 和 Codex 可以共用同一个项目文件夹，长期规则、Skill 真源和产物都应留在项目内。",
    why:
      "复制两份项目会让规则、Skill 和产物逐渐分叉。共用文件夹加桥接目录才能保持真源一致。",
    method: [
      "两边打开同一个项目根目录。",
      "项目内维护 `AGENTS.md`、`CLAUDE.md` 和真源索引。",
      "Skill 源码放项目内，运行目录只放薄桥接。",
      "跨设备同步文件，不把聊天记录当长期资产。",
    ],
    mistakes: [
      "为了两个工具复制两份项目。",
      "在运行目录直接维护长期 Skill。",
      "过度依赖聊天记录迁移。",
    ],
    related: ["DBS-聊天记录转Markdown", "DBS-Skill手动调用与更新"],
    keywords: ["共用一个文件夹", "Claude Code", "Codex", "迁移", "桥接"],
  },
  {
    title: "DBS-聊天记录转Markdown",
    cluster: "Agent工作台",
    definition:
      "聊天记录不是长期知识库，有效结论要整理成 Markdown 文件，放回项目文件夹。",
    why:
      "聊天记录包含大量过程垃圾，跨设备迁移麻烦，也不适合被人和 Agent 稳定引用。",
    method: [
      "任务完成后把关键结论、决策和产物入口写入项目页。",
      "把可复用知识提升到主题或知识库。",
      "用 `SOURCE_OF_TRUTH` 记录权威位置。",
      "不把黑箱压缩记忆当作交接文件。",
    ],
    mistakes: [
      "以为聊天历史就是知识沉淀。",
      "换设备时优先迁移聊天记录，而不是同步项目文件。",
      "任务完成后没有写回项目页。",
    ],
    related: ["DBS-ClaudeCode与Codex共用项目", "DBS-隐性知识语料工程"],
    keywords: ["聊天记录", "Markdown", "保存下来", "有效东西", "项目文件夹"],
  },
  {
    title: "DBS-长文处理要用Subagent",
    cluster: "Agent工作台",
    definition:
      "长文档、海量语料和大上下文任务不能假设单个聊天窗口完整读完，应使用切片、Subagent、Agent Team 或 attention 类机制。",
    why:
      "模型可能在没读完的情况下仍然给出看似完整的回答，用户如果不了解边界就会误判结果。",
    method: [
      "先估算文本量是否超过当前模型有效上下文。",
      "把长文切片，让多个 agent 分别阅读。",
      "要求输出覆盖证明、引用路径和缺口。",
      "汇总后再生成总报告。",
    ],
    mistakes: [
      "把几十万字直接拖进网页聊天框。",
      "没有要求模型说明读了哪些部分。",
      "用精简回答替代全量阅读。",
    ],
    related: ["DBS-Agent工作台边界", "DBS-隐性知识语料工程"],
    keywords: ["Subagent", "agent T", "attention", "长文件", "读完"],
  },
  {
    title: "DBS-权威索引与找文件",
    cluster: "Agent工作台",
    definition:
      "项目里要有权威索引告诉 Agent 到哪里找文件，但自然语言要求它读索引仍有失败率，关键路径要显式检查。",
    why:
      "Agent 即使最终找到了文件，也可能没有按权威路径查找，导致慢、错或读到旧文件。",
    method: [
      "把权威文件、产物和冲突规则写进 `SOURCE_OF_TRUTH`。",
      "重要任务明确要求先读权威索引。",
      "必要时把找文件或更新索引做成 Skill。",
      "验证产物路径是否登记到索引。",
    ],
    mistakes: [
      "有索引但不维护。",
      "看到 Agent 找到了文件就以为流程正确。",
      "让临时搜索结果覆盖权威索引。",
    ],
    related: ["DBS-Skill手动调用与更新", "DBS-聊天记录转Markdown"],
    keywords: ["数据权威索引", "source", "找文件", "SOT", "先看"],
  },
  {
    title: "DBS-维特根斯坦消歧",
    cluster: "Agent工作台",
    definition:
      "用维特根斯坦式语言分析，让 AI 检查规则文档中的概念歧义、内部外部逻辑和可执行边界。",
    why:
      "项目规则的歧义会直接导致 Agent 误解任务。消除歧义比继续堆规则更重要。",
    method: [
      "把规则文档交给 AI，要求按语言歧义检查。",
      "识别哪些词没有定义清楚。",
      "结合官方规范或领域指南补足缺失知识。",
      "让 AI 逐项追问，直到规则可执行。",
    ],
    mistakes: [
      "把模糊规则写得更长。",
      "只让 AI 润色，不让它找歧义。",
      "不回答项目内部知识，要求 AI 自己猜。",
    ],
    related: ["DBS-Agent工作台边界", "DBS-权威索引与找文件"],
    keywords: ["维特根斯坦", "歧义", "内部逻辑", "官方文档", "规范"],
  },
  {
    title: "DBS-AI学习准确性",
    cluster: "语料与隐性知识",
    definition:
      "用 AI 学习专业知识时，准确性首先来自可靠工具和来源机制，其次才是提示词。",
    why:
      "如果产品不联网、不检索或不做多源验证，再好的提示词也可能得到编造答案。",
    method: [
      "优先选能联网检索、引用来源或多 agent 调查的产品。",
      "要求不同子 agent 用不同方法调查同一问题。",
      "让主 agent 汇总并标出分歧。",
      "对高风险知识做来源核验。",
    ],
    mistakes: [
      "只问聊天机器人，不看来源。",
      "把模型自信回答当准确。",
      "用提示词弥补工具本身不可靠。",
    ],
    related: ["DBS-长文处理要用Subagent", "DBS-隐性知识语料工程"],
    keywords: ["准确性", "联网", "agent team", "专业知识", "检索"],
  },
  {
    title: "DBS-隐性知识语料工程",
    cluster: "语料与隐性知识",
    definition:
      "一对一沟通、问答和经验录音要变成可复用知识，必须先保留原始语料，再清洗、分类、提炼和索引。",
    why:
      "隐性知识往往藏在回答问题的路径里。如果第一步语料就被压缩或转写错误，后面再分析也很难补救。",
    method: [
      "保存原始录音和高质量转写。",
      "按问题、行业、案例、可复用判断分类。",
      "保留原话片段作为追溯证据。",
      "把清洗后的知识变成 Markdown 和知识节点。",
    ],
    mistakes: [
      "直接在压缩后的笔记产品里问。",
      "只要总结，不保留原始语料。",
      "没有区分高价值和低价值片段。",
    ],
    related: ["DBS-ElevenLabs精加工", "DBS-问答变知识资产"],
    keywords: ["隐性知识", "原始语料", "录下来", "分类", "清洗"],
  },
  {
    title: "DBS-ElevenLabs精加工",
    cluster: "语料与隐性知识",
    definition:
      "长录音知识库的第一次加工要尽量用高质量语音转文字，减少错字、漏字和歧义。",
    why:
      "原始文字越清晰，后续 AI 分析、分类和知识提炼的成本越低。",
    method: [
      "优先使用高质量 STT 产出原始全文。",
      "长音频切片转写，保留每个切片 JSON。",
      "生成纯文本、分段稿和可读稿三种入口。",
      "把转写产物登记到权威索引。",
    ],
    mistakes: [
      "用低质量工具转写后直接总结。",
      "没有保留原始 JSON 和切片。",
      "转写完成后不建立 Obsidian 入口。",
    ],
    related: ["DBS-隐性知识语料工程", "DBS-长文处理要用Subagent"],
    keywords: ["ElevenLabs", "语言转文字", "精加工", "原始的文字", "错别字"],
  },
  {
    title: "DBS-问答变知识资产",
    cluster: "语料与隐性知识",
    definition:
      "学员问答不是课后碎片，而是最能暴露真实需求、概念歧义和隐性知识调用过程的资产。",
    why:
      "讲师回答问题时会调动大量未写入课程大纲的经验，问答整理能把这些默会判断显性化。",
    method: [
      "保留问题原貌，不急着改写。",
      "拆出提问者的隐含假设。",
      "记录回答中的判断、边界和可执行动作。",
      "把高频问题提升成知识点或 FAQ。",
    ],
    mistakes: [
      "只整理课程正文，忽略答疑。",
      "把问答压缩成一句结论，丢掉判断路径。",
      "没有把同类问题合并成主题。",
    ],
    related: ["DBS-隐性知识语料工程", "DBS-聊天记录转Markdown"],
    keywords: ["问答", "问题", "隐性知识", "回答", "可复用"],
  },
  {
    title: "DBS-反事实与因果分析",
    cluster: "把事情搞清楚",
    definition:
      "判断商业问题时，要区分相关性和因果关系，并用反事实思维问：如果没有这个因素，结果是否仍会发生。",
    why:
      "只看现象共现，很容易把打伞和下雨这类相关关系误判为因果。",
    method: [
      "先列出现象之间的相关性。",
      "提出可能的第三变量。",
      "设计反事实问题。",
      "让 AI 按因果链而不是相似案例推断。",
    ],
    mistakes: [
      "看见两个现象一起出现就判断因果。",
      "把模型的推理感当真正因果证明。",
      "没有追问如果条件不存在会怎样。",
    ],
    related: ["DBS-问题先翻译再回答", "DBS-把事情搞清楚"],
    keywords: ["反事实", "因果", "相关性", "打伞", "肺癌"],
  },
];

const qaItems = [
  {
    area: "问题拆解",
    question: "为什么不能直接回答“为什么加了私域还卖不掉”？",
    answer:
      "因为问题里默认了“加微信等于私域”“加了私域就应该卖掉”等假设。应先拆定义和目的手段，再讨论销售场域和用户动线。",
    action: "遇到类似问题，先写出定义、假设、目的、手段四行，再回答。",
    links: ["DBS-私域不是加微信", "DBS-目的手段分析"],
  },
  {
    area: "创作流程",
    question: "执行力这种被讲烂的话题还能怎么做出新内容？",
    answer:
      "不要从话题本身找新说法，而要研究背后的真实问题，例如拖延背后的隐藏收益。能解释更多现实情况时，内容就有新意。",
    action: "对一个常见话题连续研究数天，直到能解释身边案例，再写脚本。",
    links: ["DBS-执行力问题的隐藏收益", "DBS-创作前的研究周"],
  },
  {
    area: "爆款开头",
    question: "爆款开头应该怎么抄？",
    answer:
      "抄的是结构，不是主题。可以正向抄、反向抄、换主题、换场景、换人物，但不要把已验证结构改得太散。",
    action: "建立爆款开头库，每条拆成句式结构、情绪结构和可替换变量。",
    links: ["DBS-爆款开头结构复用", "DBS-五秒完播优先级"],
  },
  {
    area: "选题",
    question: "为什么同样用了爆款开头，数据仍然比原创低？",
    answer:
      "开头只是第一关，选题本身的人口公约数决定传播上限。原创可能切中了更大的共同痛点。",
    action: "改写开头前先评估选题覆盖面，判断有多少人不需要前置知识也会关心。",
    links: ["DBS-选题人口公约数", "DBS-爆款开头结构复用"],
  },
  {
    area: "数据复盘",
    question: "抖音视频发完后应该看什么？",
    answer:
      "看五秒完播、整体完播和留存曲线。重点记录低于大盘的秒点和当时文案，反推问题。",
    action: "建立留存曲线复盘表，每条视频记录掉点秒数、原文、原因和下次避免动作。",
    links: ["DBS-五秒完播优先级", "DBS-留存曲线复盘"],
  },
  {
    area: "开头修改",
    question: "AI 能不能直接帮客户改出爆款开头？",
    answer:
      "不能在事实不足时硬改。先补齐业务、客户、风险和案例，再给 AI 明确要求，比如激活妈妈的焦虑。",
    action: "让客户先回答所有背景问题，再让 AI 重排逻辑和改开头。",
    links: ["DBS-焦虑点开头", "DBS-信息价值前置"],
  },
  {
    area: "选题形成",
    question: "素材、话题和选题有什么区别？",
    answer:
      "群里问题和生活案例是素材，执行力这类标签是话题，选题必须是一句完整表达：这条内容到底要讲什么。",
    action: "把至少三条相似素材交给 AI，先问“我的选题是什么”，再写标题和开头。",
    links: ["DBS-素材观点选题三分法"],
  },
  {
    area: "起号",
    question: "新号起号是不是要先告诉别人我很牛？",
    answer:
      "如果有真实结果或稀缺经历，应该优先展示。关注的原始逻辑是这个人做了值得关注的事，而不是硬凹观点。",
    action: "盘点短视频外真正做成的事，把结果和过程转成起号素材。",
    links: ["DBS-起号结果证明"],
  },
  {
    area: "平台",
    question: "流量下降是不是限流？",
    answer:
      "要先定义限流。可能是审核、标签、流量池比例、内容质量或平台商业策略，不同平台逻辑不同。",
    action: "按平台分别建立异常诊断表，不把所有数据下降都叫限流。",
    links: ["DBS-限流定义与平台流量池", "DBS-平台包装差异"],
  },
  {
    area: "Skill",
    question: "Skill 会自动更新吗？",
    answer:
      "不可靠。自动更新依赖网络、窗口重启和版本号，且通常不会提示。关键 Skill 应手动更新。",
    action: "常用 Skill 维护清单，升级后重启窗口并检查运行目录。",
    links: ["DBS-Skill手动调用与更新"],
  },
  {
    area: "Agent工作台",
    question: "Claude Code 和 Codex 能共用同一个项目文件夹吗？",
    answer:
      "可以，而且应该共用。规则、Skill 真源、产物和索引留在同一项目内，两边运行目录只做桥接。",
    action: "不要复制两份项目，把规则和 Skill 真源固定到项目目录。",
    links: ["DBS-ClaudeCode与Codex共用项目"],
  },
  {
    area: "聊天记录",
    question: "跨设备时要不要同步 Agent 的聊天记录？",
    answer:
      "可以折腾，但不推荐作为主路径。聊天记录垃圾多，有效结论应转成 Markdown。",
    action: "每个任务结束后写项目页、索引和知识节点，不依赖历史聊天。",
    links: ["DBS-聊天记录转Markdown"],
  },
  {
    area: "长文处理",
    question: "为什么长文档丢给模型后回答很精简？",
    answer:
      "可能没有读完。长文需要切片、Subagent、Agent Team 或 attention 机制分别读取再汇总。",
    action: "处理超过上下文的材料时，要求模型输出覆盖证明和分片摘要。",
    links: ["DBS-长文处理要用Subagent"],
  },
  {
    area: "规则文档",
    question: "项目规则写了很多，Agent 还是误解怎么办？",
    answer:
      "可能是规则里的概念有歧义。可以让 AI 用维特根斯坦式语言分析或官方规范做消歧。",
    action: "让 AI 列出规则里的未定义词和内外部逻辑问题，逐条追问补齐。",
    links: ["DBS-维特根斯坦消歧", "DBS-权威索引与找文件"],
  },
  {
    area: "AI学习",
    question: "用 AI 学专业知识怎样确保准确？",
    answer:
      "先选可靠产品和来源机制，例如联网检索、多 agent 调查、多源交叉验证，再谈提示词。",
    action: "高风险问题要求来源、分歧和检索路径，不接受无来源结论。",
    links: ["DBS-AI学习准确性"],
  },
  {
    area: "隐性知识",
    question: "一对一沟通录音怎样变成自己没意识到的隐性知识？",
    answer:
      "先拿到高质量原始转写，再分类、清洗、保留原话片段，最后提炼可复用判断。",
    action: "把录音转成原始 Markdown 语料，再按问题、案例、判断和行动分类。",
    links: ["DBS-隐性知识语料工程", "DBS-ElevenLabs精加工"],
  },
  {
    area: "语料工具",
    question: "直接在笔记产品的转写里问可以吗？",
    answer:
      "风险很大，因为模型拿到的可能是压缩后的语料，不是原始全文。",
    action: "导出原始文字后再用 Claude、Codex 或本地脚本处理。",
    links: ["DBS-隐性知识语料工程"],
  },
];

const actionSections = [
  {
    title: "内容创作",
    items: [
      "建立素材库：群聊问题、客户案例、评论区问题、个人碎片想法。",
      "每个话题先写一句完整选题，不把话题标签当选题。",
      "每个常见话题至少研究到能解释 3 个现实案例再拍。",
      "建立爆款开头库，记录结构、变量、适用主题和原视频数据。",
      "每条脚本单独打磨前 5 秒，目标五秒完播高于 50%。",
      "给 AI 改开头前先补齐案例事实、用户痛点和目标情绪。",
    ],
  },
  {
    title: "数据复盘",
    items: [
      "为抖音建立留存曲线复盘表。",
      "记录每条视频低于大盘的秒点、对应原文和问题原因。",
      "区分五秒完播、整体完播和选题人口公约数的责任。",
      "把复盘表做成 AI 可读取的 Markdown，写新文案前先检查。",
      "按平台分别记录标题、封面、开头、转发理由和审核异常。",
    ],
  },
  {
    title: "Agent工作台",
    items: [
      "所有长期项目都放进明确项目文件夹。",
      "维护 `SOURCE_OF_TRUTH`，登记规则、产物、输入和冲突处理。",
      "常用 Skill 手动调用，关键 Skill 手动更新。",
      "Claude Code 和 Codex 共用项目真源，运行目录只保留桥接。",
      "任务结束后把有效结论写回 Markdown，不依赖聊天记录。",
      "处理长文件时使用切片、Subagent 或 Agent Team 汇总。",
    ],
  },
  {
    title: "隐性知识工程",
    items: [
      "原始录音先做高质量 STT，保存 JSON、纯文本和可读稿。",
      "把问答按问题、假设、回答、可执行结论四栏整理。",
      "从问答里提取重复概念，提升成知识点。",
      "保留原话片段作为每个知识点的来源证据。",
      "把清洗后的语料做成可复用内容库，而不是只留总结。",
    ],
  },
];

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function rel(absPath) {
  return path.relative(ROOT, absPath).replaceAll(path.sep, "/");
}

function sanitize(value) {
  return value.replace(/[\\/:*?"<>|]/g, "-").trim();
}

function obsidianLink(file, label = null) {
  return label ? `[[${file}|${label}]]` : `[[${file}]]`;
}

function loadSources() {
  return daySources.map((source) => ({
    ...source,
    text: fs.readFileSync(source.file, "utf8"),
  }));
}

function splitWindows(text, size = 260, step = 170) {
  const compact = text.replace(/\s+/g, " ").trim();
  const windows = [];
  for (let i = 0; i < compact.length; i += step) {
    const part = compact.slice(i, i + size);
    if (part.length > 80) windows.push({ start: i, text: part });
  }
  return windows;
}

function scoreSnippet(text, keywords) {
  let score = 0;
  for (const keyword of keywords) {
    if (!keyword) continue;
    const escaped = keyword.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const matches = text.match(new RegExp(escaped, "g"));
    if (matches) score += matches.length * Math.max(2, Math.min(8, keyword.length));
  }
  return score;
}

function findSnippets(sources, concept) {
  const candidates = [];
  for (const source of sources) {
    for (const item of splitWindows(source.text)) {
      const score = scoreSnippet(item.text, concept.keywords || []);
      if (score > 0) {
        candidates.push({
          day: source.label,
          source: rel(source.file),
          score,
          text: item.text,
        });
      }
    }
  }
  candidates.sort((a, b) => b.score - a.score);
  const selected = [];
  for (const candidate of candidates) {
    if (selected.some((item) => item.day === candidate.day && item.text.includes(candidate.text.slice(20, 80)))) {
      continue;
    }
    selected.push(candidate);
    if (selected.length >= 2) break;
  }
  return selected;
}

function frontmatter(title, aliases, tags) {
  const aliasLines = aliases.map((item) => `  - ${item}`).join("\n");
  const tagLines = tags.map((item) => `  - ${item}`).join("\n");
  return `---\naliases:\n${aliasLines}\ntags:\n${tagLines}\ncreated: 2026-04-28\n---\n\n# ${title}\n`;
}

function renderConcept(concept, sources) {
  const snippets = findSnippets(sources, concept);
  const related = (concept.related || [])
    .map((title) => `- [[${title}]]`)
    .join("\n");
  const method = concept.method.map((item) => `- ${item}`).join("\n");
  const mistakes = concept.mistakes.map((item) => `- ${item}`).join("\n");
  const snippetText = snippets.length
    ? snippets
        .map(
          (item) =>
            `> ${item.text}\n>\n> 来源：${item.day}，\`${item.source}\``
        )
        .join("\n\n")
    : "> 未自动匹配到足够清晰的原文片段，后续人工补强。";
  return `${frontmatter(concept.title, [`DBS知识点-${concept.title.replace(/^DBS-/, "")}`], [
    "主题",
    "dbs",
    "线下课",
    "知识点",
  ])}
上级：[[主题/dbs线下课4.24-4.26/dbs线下课4.24-4.26知识库|dbs线下课4.24-4.26知识库]]

分区：[[${concept.cluster}]]

## 它是什么

${concept.definition}

## 为什么重要

${concept.why}

## 怎么执行

${method}

## 常见错误

${mistakes}

## 相关节点

${related}

## 来源原文片段

${snippetText}
`;
}

function renderCluster(cluster, items) {
  const list = items
    .map((item) => `- [[${item.title}]]：${item.definition}`)
    .join("\n");
  return `${frontmatter(cluster.name, [`DBS分区-${cluster.name}`], [
    "主题",
    "dbs",
    "线下课",
    "分区",
  ])}
上级：[[主题/dbs线下课4.24-4.26/dbs线下课4.24-4.26知识库|dbs线下课4.24-4.26知识库]]

${cluster.description}

## 知识点

${list}
`;
}

function renderIndex() {
  const rows = concepts
    .map(
      (item) =>
        `| [[${item.title}]] | ${item.cluster} | ${item.definition.replace(/\|/g, "，")} |`
    )
    .join("\n");
  const clusterList = clusters
    .map((cluster) => `- [[${cluster.name}]]：${cluster.description}`)
    .join("\n");
  return `${frontmatter("全量知识点索引", ["dbs线下课4.24-4.26全量知识点索引"], [
    "主题",
    "dbs",
    "线下课",
    "索引",
  ])}
上级：[[主题/dbs线下课4.24-4.26/dbs线下课4.24-4.26知识库|dbs线下课4.24-4.26知识库]]

这是从 3 天完整录音转写中整理出的第一版知识点索引。后续补原文、增删节点和并入其他图谱时，以本页为入口。

## 分区

${clusterList}

## 知识点

| 知识点 | 分区 | 一句话 |
|---|---|---|
${rows}
`;
}

function renderStructure() {
  return `${frontmatter("三天课程结构", ["dbs线下课4.24-4.26三天课程结构"], [
    "主题",
    "dbs",
    "线下课",
  ])}
上级：[[主题/dbs线下课4.24-4.26/dbs线下课4.24-4.26知识库|dbs线下课4.24-4.26知识库]]

## 第一天：把事情搞清楚

第一天的主线是从“把话讲清楚”进入内容商业和商业诊断。课程反复强调，不要被“私域”“IP”“执行力”“引流”这类浓缩词带走，而要把问题翻译成定义、假设、目的、手段和真实动线。

核心节点：

- [[DBS-把事情搞清楚]]
- [[DBS-问题先翻译再回答]]
- [[DBS-浓缩词拆解]]
- [[DBS-目的手段分析]]
- [[DBS-私域不是加微信]]
- [[DBS-销售动线与场域变更]]
- [[DBS-执行力问题的隐藏收益]]
- [[DBS-创作前的研究周]]

## 第二天：选题、开头和数据

第二天围绕短视频内容操作展开：怎么复用爆款开头结构，怎么把信息价值前置，怎么从素材中提炼选题，怎么用五秒完播、整体完播和留存曲线做复盘，以及不同平台为什么要不同包装。

核心节点：

- [[DBS-素材观点选题三分法]]
- [[DBS-选题人口公约数]]
- [[DBS-爆款开头结构复用]]
- [[DBS-信息价值前置]]
- [[DBS-焦虑点开头]]
- [[DBS-五秒完播优先级]]
- [[DBS-留存曲线复盘]]
- [[DBS-平台包装差异]]
- [[DBS-限流定义与平台流量池]]
- [[DBS-起号结果证明]]

## 第三天：Agent 工作台和隐性知识

第三天主线转向 AI / Agent 工作台：Skill 自动更新和手动调用、Claude Code 与 Codex 共用项目、聊天记录转 Markdown、长文处理、权威索引、规则消歧、AI 学习准确性，以及如何把录音和一对一问答变成隐性知识库。

核心节点：

- [[DBS-Agent工作台边界]]
- [[DBS-Skill手动调用与更新]]
- [[DBS-ClaudeCode与Codex共用项目]]
- [[DBS-聊天记录转Markdown]]
- [[DBS-长文处理要用Subagent]]
- [[DBS-权威索引与找文件]]
- [[DBS-维特根斯坦消歧]]
- [[DBS-AI学习准确性]]
- [[DBS-隐性知识语料工程]]
- [[DBS-ElevenLabs精加工]]
- [[DBS-问答变知识资产]]
- [[DBS-反事实与因果分析]]

## 与既有 don哥4.24 图谱的关系

这组三天完整录音与 [[项目/don哥4.24|don哥4.24]] 图谱高度相关，但当前先保持独立。重合主题包括选题、标题封面开头、平台流量、AI 工作台和 Skill。独立保留的原因是：本组资料来自三段完整录音，粒度更长，问答和隐性知识工程比旧图谱更完整。
`;
}

function renderQA() {
  const grouped = {};
  for (const item of qaItems) {
    grouped[item.area] ||= [];
    grouped[item.area].push(item);
  }
  const sections = Object.entries(grouped)
    .map(([area, items]) => {
      const lines = items
        .map((item, index) => {
          const links = item.links.map((link) => `[[${link}]]`).join("、");
          return `### ${index + 1}. ${item.question}

答：${item.answer}

可执行结论：${item.action}

相关节点：${links}`;
        })
        .join("\n\n");
      return `## ${area}\n\n${lines}`;
    })
    .join("\n\n");
  return `${frontmatter("问答清单", ["dbs线下课4.24-4.26问答清单"], [
    "主题",
    "dbs",
    "线下课",
    "问答",
  ])}
上级：[[主题/dbs线下课4.24-4.26/dbs线下课4.24-4.26知识库|dbs线下课4.24-4.26知识库]]

说明：本清单是基于转写整理的“问题 - 回答 - 可执行结论”，不是逐字稿。需要追溯原话时，从 [[outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/READABLE_TRANSCRIPT|带时间戳可读转写]] 进入。

${sections}
`;
}

function renderActions() {
  const sections = actionSections
    .map((section) => {
      const items = section.items.map((item) => `- [ ] ${item}`).join("\n");
      return `## ${section.title}\n\n${items}`;
    })
    .join("\n\n");
  return `${frontmatter("行动清单", ["dbs线下课4.24-4.26行动清单"], [
    "主题",
    "dbs",
    "线下课",
    "行动清单",
  ])}
上级：[[主题/dbs线下课4.24-4.26/dbs线下课4.24-4.26知识库|dbs线下课4.24-4.26知识库]]

这份行动清单把三天录音里的可执行动作整理成后续工作项。

${sections}
`;
}

function renderCanvas() {
  const nodes = [];
  const edges = [];
  let nodeId = 1;
  const addFile = (file, x, y, width = 300, height = 180) => {
    const id = `n${nodeId++}`;
    nodes.push({ id, type: "file", file, x, y, width, height });
    return id;
  };
  const root = addFile("主题/dbs线下课4.24-4.26/dbs线下课4.24-4.26知识库.md", -420, -120, 360, 220);
  const index = addFile("主题/dbs线下课4.24-4.26/全量知识点索引.md", 20, -120, 340, 220);
  edges.push({ id: "e-root-index", fromNode: root, toNode: index });
  const clusterIds = {};
  clusters.forEach((cluster, i) => {
    const x = 460;
    const y = -520 + i * 230;
    const file = `主题/dbs线下课4.24-4.26/分区/${cluster.name}.md`;
    const id = addFile(file, x, y, 320, 180);
    clusterIds[cluster.name] = id;
    edges.push({ id: `e-index-${i}`, fromNode: index, toNode: id });
  });
  concepts.forEach((concept, i) => {
    const clusterIndex = clusters.findIndex((cluster) => cluster.name === concept.cluster);
    const col = Math.floor(i / 8);
    const row = i % 8;
    const id = addFile(
      `主题/dbs线下课4.24-4.26/知识点/${concept.title}.md`,
      900 + col * 380,
      -720 + row * 190 + clusterIndex * 8,
      320,
      150
    );
    edges.push({
      id: `e-concept-${i}`,
      fromNode: clusterIds[concept.cluster],
      toNode: id,
    });
  });
  return JSON.stringify({ nodes, edges }, null, "\t");
}

function writeFile(file, content) {
  ensureDir(path.dirname(file));
  fs.writeFileSync(file, content, "utf8");
}

function main() {
  ensureDir(CONCEPT_ROOT);
  ensureDir(CLUSTER_ROOT);
  ensureDir(OUTPUT_ROOT);
  const sources = loadSources();

  for (const concept of concepts) {
    writeFile(path.join(CONCEPT_ROOT, `${sanitize(concept.title)}.md`), renderConcept(concept, sources));
  }

  for (const cluster of clusters) {
    const items = concepts.filter((concept) => concept.cluster === cluster.name);
    writeFile(path.join(CLUSTER_ROOT, `${sanitize(cluster.name)}.md`), renderCluster(cluster, items));
  }

  writeFile(path.join(THEME_ROOT, "全量知识点索引.md"), renderIndex());
  writeFile(path.join(THEME_ROOT, "三天课程结构.md"), renderStructure());
  writeFile(path.join(THEME_ROOT, "问答清单.md"), renderQA());
  writeFile(path.join(THEME_ROOT, "行动清单.md"), renderActions());
  writeFile(path.join(THEME_ROOT, "dbs线下课4.24-4.26知识库.canvas"), renderCanvas());

  const graph = {
    source_root: rel(TRANSCRIPT_ROOT),
    generated_at: new Date().toISOString(),
    cluster_count: clusters.length,
    concept_count: concepts.length,
    qa_count: qaItems.length,
    clusters,
    concepts: concepts.map((concept) => ({
      title: concept.title,
      cluster: concept.cluster,
      definition: concept.definition,
      related: concept.related,
      path: rel(path.join(CONCEPT_ROOT, `${sanitize(concept.title)}.md`)),
    })),
  };
  writeFile(path.join(OUTPUT_ROOT, "knowledge_graph.json"), JSON.stringify(graph, null, 2));

  console.log(`Generated ${concepts.length} concepts, ${clusters.length} clusters, ${qaItems.length} QA items.`);
}

main();
