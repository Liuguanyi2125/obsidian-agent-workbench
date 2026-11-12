#!/usr/bin/env node

const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const ROOT = path.resolve(__dirname, "..");
const DATE = "2026-06-20";
const COURSE_SLUG = "dbs612-614";
const COURSE_TITLE = "dbs612-614 得到大脑录音笔记知识库";
const DB_PATH = "/Users/fangyuan/Library/Containers/DE495637-A529-42F3-BD0D-DA1B0396B239/Data/Documents/note_database.db";
const TRANSCRIPT_ROOT = path.join(ROOT, "outputs/elevenlabs/transcripts/dbs612-614-20260620");
const OUTPUT_ROOT = path.join(ROOT, "outputs/dbs612-614-obsidian-vault");
const VAULT_DIR = path.join(OUTPUT_ROOT, COURSE_SLUG);
const THEME_ROOT = path.join(VAULT_DIR, `主题/${COURSE_SLUG}`);
const CONCEPT_ROOT = path.join(THEME_ROOT, "知识点");
const QUESTION_ROOT = path.join(THEME_ROOT, "问题");
const CLUSTER_ROOT = path.join(THEME_ROOT, "分区");
const SOURCE_NOTE_ROOT = path.join(VAULT_DIR, "原始资料/得到大脑课程总结");
const TRANSCRIPT_DEST_ROOT = path.join(VAULT_DIR, "outputs/elevenlabs/transcripts/dbs612-614-20260620");
const GRAPH_DEST_ROOT = path.join(VAULT_DIR, "outputs/dbs612-614-knowledge-network");

const sessionMatchers = [
  { index: 1, match: /dbs6\.12上午/, shortTitle: "dbs6.12 上午：反共识与 AI 基础概念" },
  { index: 2, match: /dbs6\.12下午1/, shortTitle: "dbs6.12 下午 1：AI 内容创作与研究方法" },
  { index: 3, match: /dbs6\.12下午2/, shortTitle: "dbs6.12 下午 2：AI 结合短视频创作" },
  { index: 4, match: /dbs6\.12晚/, shortTitle: "dbs6.12 晚：线下商业与 AI 创业问答" },
  { index: 5, match: /dbs6\.13上午/, shortTitle: "dbs6.13 上午：选题标题开头与分层" },
  { index: 6, match: /dbs6\.13下午1/, shortTitle: "dbs6.13 下午 1：短视频创作与运营" },
  { index: 7, match: /dbs6\.13下午2/, shortTitle: "dbs6.13 下午 2：AI 加短视频小班课" },
  { index: 8, match: /dbs6\.13晚/, shortTitle: "dbs6.13 晚：AI 应用与自媒体答疑" },
  { index: 9, match: /dbs6\.14上午/, shortTitle: "dbs6.14 上午：AI Agent 搭建演示" },
  { index: 10, match: /dbs6\.14下午/, shortTitle: "dbs6.14 下午：Agent 工具与创作协作" },
];

const clusters = [
  ["反共识与语言考古", "从大众共识、刻板印象、概念原始语境和词义迁移里，找到内容创作的可反转空间。"],
  ["AI 研究与内容协作", "把 AI 用作研究、群聊专家、负反馈规则和关键增量生成系统，而不是只写标题的工具。"],
  ["短视频选题开头结构", "把选题、标题、封面、开头、故事、供需和平台第一眼拆成可执行的内容生产判断。"],
  ["商业自媒体与变现", "区分产品广告型内容、个人 IP 型内容、小班课筛选、团队搭建和商业转化动线。"],
  ["Agent 工作台与知识库", "用本地文件、项目级规则、Skill、索引和 Agent 产品壳搭建可复用的个人知识工作台。"],
  ["语料工程与规则沉淀", "把录音、转写、问答、低质量草稿和反复修改过程，沉淀成可追溯、可调用的知识资产。"],
];

function kw(value) {
  return value.split(/[，,]/).map((item) => item.trim()).filter(Boolean);
}

function atom(title, cluster, judgment, trigger, action, mistake, related, keywords, source) {
  return { title, cluster, judgment, trigger, action, mistake, related, keywords: kw(keywords), source };
}

function question(title, area, q, a, action, links, keywords, source) {
  return { title, area, q, a, action, links, keywords: kw(keywords), source };
}

const concepts = [
  atom("DBS612-反常识要先还原为反共识", "反共识与语言考古", "有效流量内容反的不是小圈层常识，而是大众已经接受的共识。", "看到一个“反常识”选题，但不确定它为什么能让人点。", "先写出大众共识，再判断反向观点是否能让普通人立刻感到冲突。", "把行业黑话、小圈层偏见当成大众共识。", ["DBS612-大众共识决定反转价值", "DBS612-小众反转无法获得大众流量"], "反常识,反共识,大众共识,涨粉越快越不赚钱", 1),
  atom("DBS612-大众共识决定反转价值", "反共识与语言考古", "反转对象越接近大众普遍刻板印象，点击和停留的天然势能越强。", "准备写“越 X 越 Y”类标题。", "问：这句话反的是多数人的默认想法，还是只反同温层的想法？", "只看观点是否聪明，不看大众是否有前置认知。", ["DBS612-反常识要先还原为反共识"], "大众,刻板印象,默认,共识,反转", 1),
  atom("DBS612-小众反转无法获得大众流量", "反共识与语言考古", "如果用户原本没有那个认知，反过来说不会形成冲击。", "创始人 IP、AI 工具鄙视链、行业圈层观点被拿来做反常识。", "估计目标平台多数用户是否真的持有这个想法。", "把圈内人惊讶误判为大众惊讶。", ["DBS612-大众共识决定反转价值"], "创始人 IP,小圈子,用豆包,Claude,大众", 1),
  atom("DBS612-反共识需要被合理化", "反共识与语言考古", "反共识只是把人拉进来，真正产生认同要靠后续论证把冲突合理化。", "标题已经能制造反差，但正文难以承接。", "用案例、机制、反事实和学科理论解释为什么反向判断成立。", "只负责惊讶，不负责说服。", ["DBS612-开头和正文可以弱对齐但要交付价值"], "合理化,说服,点赞,关注,反常识的观点", 1),
  atom("DBS612-刻板印象是压缩中间层", "反共识与语言考古", "人不是直接把握全部现实，而是通过压缩后的中间模型理解世界。", "需要解释为什么一个大众观点会被反转。", "找出用户脑中的简化模型，再指出它压缩掉了什么条件或结构。", "直接骂用户认知错，而不解释模型为什么会错。", ["DBS612-刻板印象错误来自过度简化条件丢失结构凝固"], "李普曼,公众舆论,压缩,中间层,刻板印象", 1),
  atom("DBS612-刻板印象错误来自过度简化条件丢失结构凝固", "反共识与语言考古", "大众共识常见错误包括过度简化、条件丢失和结构凝固，这些错误可以成为内容反转点。", "想系统地产生反共识观点。", "让 AI 检查一个观点是否丢失细节、条件或场景结构。", "只让 AI 随机生成反常识金句。", ["DBS612-用李普曼框架让 AI 找反转点"], "过度简化,条件丢失,结构凝固,刻板印象", 1),
  atom("DBS612-用李普曼框架让 AI 找反转点", "反共识与语言考古", "给 AI 一个传播学框架，比直接命令它写爆款反常识更稳定。", "需要从热门内容里找可反转的错误点。", "先喂入李普曼刻板印象框架，再让 AI 识别文稿里的共识错误。", "让 AI 直接“写 10 个反常识标题”。", ["DBS612-选题不变观点反转"], "李普曼,提示词,识别,反转,热门内容", 1),
  atom("DBS612-选题不变观点反转", "反共识与语言考古", "借热门选题的流量势能，反转其中观点，比重新造一个陌生选题更稳。", "看到一个正在跑量的热门话题。", "保留用户已经关心的题材，只反转里面逻辑松散或条件缺失的判断。", "换掉选题，只保留“反常识”形式。", ["DBS612-欲望投射型内容不适合反转"], "选题不变,观点反转,热门选题,流量势能", 1),
  atom("DBS612-欲望投射型内容不适合反转", "反共识与语言考古", "用户已经把欲望投射进去的内容，反转它通常不会获得认同，只会引发对立。", "准备反转强情绪、强身份、强立场内容。", "先判断用户是在寻找事实解释，还是在维护愿望和身份。", "以为所有热门观点都适合反向写。", ["DBS612-选题不变观点反转"], "欲望投射,预先持有立场,反转,对立", 1),
  atom("DBS612-语言考古要追词的原始场景", "反共识与语言考古", "商业内容里的很多词是从其他领域挪来的，搞清原始语境才能判断它现在是否被误用。", "遇到人设、IP、私域、执行力、Agent 这类浓缩词。", "查原始出处、原本解决的问题、原本成立的条件，再看当前用法丢了什么。", "只问这个词“什么意思”。", ["DBS612-概念挪用会丢失核心特征"], "语言考古,原始含义,出处,词汇,适用场景", 1),
  atom("DBS612-概念挪用会丢失核心特征", "反共识与语言考古", "一个词跨场景使用时，常常保留了外壳，却丢掉了原场景里的关键条件。", "行业里流行一个词，但大家越说越糊。", "对照原始场景和新场景，列出哪些特征被保留、哪些被删除。", "默认热门词在所有场景里含义相同。", ["DBS612-语言考古要追词的原始场景"], "挪用,核心特征,概念偷换,结论错误", 1),
  atom("DBS612-开头和正文可以弱对齐但要交付价值", "反共识与语言考古", "短视频开头可以用钩子制造冲突，即使不完全证明钩子，也必须交付用户真正想要的价值。", "反常识开头和正文论证对不上。", "检查正文是否仍解决了用户点击时的核心需求。", "把不对齐当成纯标题党，或反过来用钩子骗完就不交付。", ["DBS612-反共识需要被合理化", "DBS612-钩子本质是让观众脑中冒出问题"], "开头,内容没对上,提供有价值,干货,钩子", 1),

  atom("DBS612-任务理解先于工具技巧", "AI 研究与内容协作", "AI 创作效果的上限首先取决于你是否理解任务，而不是会不会某个工具技巧。", "换了很多 AI 工具仍然做不出内容。", "把任务拆成研究、判断、风格、素材、输出和校验，再选工具。", "把失败归因于模型不够强。", ["DBS612-先广度后深度研究"], "任务本身,理解,工具技巧,内容创作", 2),
  atom("DBS612-先广度后深度研究", "AI 研究与内容协作", "复杂主题先做广度搜索，知道全局地图后再深挖关键点。", "对一个陌生领域既怕漏点又怕研究太散。", "先让多子 Agent 分头探索，再提取值得深挖的问题交给深度研究工具。", "一开始就问一个大而全的问题。", ["DBS612-多 Agent 分工覆盖知识盲区"], "广度搜索,深度研究,先广后深,关键点", 2),
  atom("DBS612-多 Agent 分工覆盖知识盲区", "AI 研究与内容协作", "多个不同角色的子 Agent 可以覆盖不同方向，减少单一路径的盲区。", "要做产品规划、设计、开发、研究或复杂内容项目。", "把大任务拆给不同角色，再由主 Agent 汇总和追问。", "让一个聊天窗口从头到尾凭直觉回答。", ["DBS612-AI专家群聊需要独立上下文"], "子 Agent,不同角色,分工,复杂任务", 2),
  atom("DBS612-负反馈要沉淀成规则", "AI 研究与内容协作", "每一次“不满意”都应该转成可复用规则，而不是只让 AI 重写一次。", "AI 生成结果总是差一点，但你说不清哪里差。", "把不满意点写成规则：名字、解释、例句、反例。", "反复输入“再高级一点”“再像我一点”。", ["DBS612-挑不出毛病时要引入高水平人工诊断"], "负反馈,规则,不满意,例句,反例", 2),
  atom("DBS612-挑不出毛病时要引入高水平人工诊断", "AI 研究与内容协作", "如果你不满意却说不出问题，可能是审美或文案判断力不足，需要外部高手帮你抠。", "你觉得 AI 文案差，但自己找不到具体问题。", "请擅长文字或短视频的人逐句指出问题，并把原因沉淀为规则。", "把无法表达的不满意直接交给模型猜。", ["DBS612-负反馈要沉淀成规则"], "挑不出毛病,不满意,写作水平,诊断,规则", 10),
  atom("DBS612-AI专家群聊需要独立上下文", "AI 研究与内容协作", "专家群聊不是多个角色轮流自言自语，而是每个角色有独立上下文，并能参考前面发言。", "想让 AI 帮你把一个模糊话题聊清楚。", "设置多个专家、随机发言顺序、主持人和上下文继承规则。", "只在一个 prompt 里列一堆专家名字。", ["DBS612-主持人角色负责收束分歧"], "专家群聊,独立上下文,发言顺序,主持人", 2),
  atom("DBS612-主持人角色负责收束分歧", "AI 研究与内容协作", "多专家讨论必须有人整理分歧、追问缺口、形成下一轮议题。", "多个 Agent 输出很多观点但不成体系。", "增加主持人 Agent，让它总结共识、冲突和下一步问题。", "把多个回答拼接在一起就当研究完成。", ["DBS612-AI专家群聊需要独立上下文"], "主持人,ClubHouse,群聊,整理,分歧", 2),
  atom("DBS612-关键增量生成优先找缺失的一点", "AI 研究与内容协作", "好内容常常不是重写全部，而是找到让观点成立的关键增量。", "素材已有，但总觉得不够有新意或说服力。", "让 AI 找“这段内容缺少的唯一关键增量是什么”。", "一不满意就要求从头再写。", ["DBS612-任务理解先于工具技巧"], "关键增量,生成,观点创新,缺少", 2),

  atom("DBS612-行业头部内容枯竭会释放机会", "短视频选题开头结构", "很多赛道不是没有机会，而是头部变现后内容投入下降，新人可以靠呈现和细节切入。", "判断一个短视频赛道还能不能做。", "看头部是否内容重复、质量下滑、平台是否继续扶持新账号。", "因为已有头部就认为赛道已死。", ["DBS612-短视频竞争是细节问题"], "头部,内容枯竭,新创作者,平台扶持", 3),
  atom("DBS612-短视频竞争是细节问题", "短视频选题开头结构", "常规赛道不是方向没人做，而是细节优化决定谁能赢。", "你想换赛道逃避当前账号问题。", "先复盘选题、开头、结构、呈现、情绪和人设细节。", "把所有问题都解释成方向错了。", ["DBS612-行业头部内容枯竭会释放机会"], "不是方向问题,细节问题,常规赛道", 3),
  atom("DBS612-AI做短视频的核心价值是高质量量产", "短视频选题开头结构", "AI 的价值不是替代创作者，而是提高输入、理解和输出速度，让高质量内容可持续量产。", "内容焦虑、团队能力不稳定、脚本产能不足。", "把 AI 放进学习、素材理解、脚本生成和复盘流程。", "指望 AI 一键写出可发布爆款。", ["DBS612-AI创作不是一键出稿"], "高质量内容量产,内容焦虑,一小时,文案", 3),
  atom("DBS612-选题标题开头封面本质是一回事", "短视频选题开头结构", "选题、标题、开头和封面都在回答用户为什么要停下来看，本质不能割裂处理。", "稿子写完了才让 AI 起标题。", "在选题阶段同步写标题、开头和封面承诺；写不出来就回到选题。", "先写正文，最后包装标题。", ["DBS612-标题写不出来选题就不值得做"], "选题,标题,开头,封面,一次性", 5),
  atom("DBS612-标题写不出来选题就不值得做", "短视频选题开头结构", "如果一个选题写不出有吸引力的标题，它本身大概率不值得做。", "AI 给出一堆标题都很普通。", "停止润色标题，回去重看选题有没有冲突、受众和结果感。", "继续让 AI 换 100 个标题。", ["DBS612-选题标题开头封面本质是一回事"], "标题写不出来,选题不值得做,选题定生死", 5),
  atom("DBS612-平台第一眼决定内容入口", "短视频选题开头结构", "不同平台的第一眼不同，封面、标题、熟人关系和开头承担的任务也不同。", "同一条内容跨平台发，数据差异很大。", "先判断用户在这个平台第一眼看到什么，再设计入口信息。", "把抖音开头逻辑直接套到小红书和视频号。", ["DBS612-封面标题是小红书第一眼"], "平台特性,第一眼,标题,封面,开头", 5),
  atom("DBS612-封面标题是小红书第一眼", "短视频选题开头结构", "小红书的封面和标题承担强入口任务，不能只按抖音开头逻辑优化。", "小红书点击低，但正文质量还可以。", "把封面标题当成第一句开头来写，突出对象、结果和冲突。", "只改视频前 3 秒。", ["DBS612-平台第一眼决定内容入口"], "小红书,封面,标题,第一眼", 5),
  atom("DBS612-供需关系决定流量上限", "短视频选题开头结构", "需求大、供给少的内容天然更容易跑，不要在供需饱和处硬卷。", "选题相似但流量差很多。", "估算需求强度、供给数量和时效窗口。", "只看拍摄和剪辑质量。", ["DBS612-热点现场是供给稀缺"], "供需关系,需求大,供给少,流量上限", 6),
  atom("DBS612-热点现场是供给稀缺", "短视频选题开头结构", "热点发生现场的一手内容，哪怕粗糙，也可能因为供给稀缺获得流量。", "遇到热点、赛事、线下事件。", "尽快获取现场素材和第一视角，而不是等完美制作。", "在强时效内容里追求后期精修。", ["DBS612-供需关系决定流量上限"], "世界杯,现场,热点,第一时间,供给", 6),
  atom("DBS612-钩子本质是让观众脑中冒出问题", "短视频选题开头结构", "开头不是把话说漂亮，而是让观众产生一个必须继续看的问题。", "短视频前几秒留不住人。", "用身份反差、极端处境、未完成答案和反向否定制造问题。", "第一句自我介绍或直接给答案。", ["DBS612-第二句不要把钩子拆掉"], "钩子,脑袋里面冒出一个问题,身份反差,极端处境", 1),
  atom("DBS612-第二句不要把钩子拆掉", "短视频选题开头结构", "第一句抛出钩子后，第二句要延长问题，而不是立刻解释答案。", "开头第一句不错，但留存仍然掉。", "第二句否定观众的默认答案，制造新的追问。", "第一句提出问题，第二句马上讲原因。", ["DBS612-钩子本质是让观众脑中冒出问题"], "第二句,别给答案,钩子白抛了,那是为什么", 1),
  atom("DBS612-故事比干货更立人设", "短视频选题开头结构", "故事能把经历、需求和人格一起打出来，穿透力常常比纯干货强。", "账号缺信任、主页缺成交素材。", "把真实经历改成有结构的故事，并让故事服务行业和产品。", "只输出方法点，不展示人为什么可信。", ["DBS612-需求强度决定故事传播上限"], "故事,干货,穿透力,立人设,主页", 6),
  atom("DBS612-需求强度决定故事传播上限", "短视频选题开头结构", "同样是故事，背后的需求越大，传播上限越高。", "两个故事结构都不错，但数据差很多。", "判断故事抓的是赚钱、还债、母爱、健康、身份还是职业风险。", "只看故事写法，不看需求人群。", ["DBS612-故事比干货更立人设"], "需求,故事,母爱,赚钱,传播", 6),
  atom("DBS612-爆款结构可以交给 AI 反推", "短视频选题开头结构", "今天拆爆款结构不必全靠手抠，可以让 AI 从样本里推结构。", "看到一条强故事或强开头。", "把全文给 AI，让它拆出结构、节奏、变量和可替换部分。", "只收藏视频，不把结构沉淀成模板。", ["DBS612-故事比干货更立人设"], "推结构,丢给 AI,结构,故事", 6),
  atom("DBS612-内容影响力要分层优化", "短视频选题开头结构", "内容影响力不是一个总分，应拆成流量、信任、成交、传播和长期资产等层级。", "一条内容播放高但不成交，或成交强但播放低。", "先判断这条内容承担哪一层影响力，再优化对应指标。", "用播放量评价所有内容。", ["DBS612-选题标题开头封面本质是一回事"], "影响力分层,流量,信任,成交,内容优化", 5),

  atom("DBS612-产品广告型内容不必追求泛流量", "商业自媒体与变现", "如果目标是获客成交，内容可以是产品广告，不必伪装成泛流量个人 IP。", "担心内容不够垂直或播放量不大。", "先判断内容是否精准投给目标客户，再看成交路径。", "用泛流量标准评价获客内容。", ["DBS612-个人 IP 型内容围绕个人标签展开"], "产品广告型,精准投放,目标客户,成交", 4),
  atom("DBS612-个人 IP 型内容围绕个人标签展开", "商业自媒体与变现", "个人 IP 型内容以人作为核心，可以宽泛，但必须服务稳定标签。", "账号既想讲产品又想讲人。", "把内容分成产品广告型和个人 IP 型，分别设计选题边界。", "把所有内容都强绑具体产品。", ["DBS612-产品广告型内容不必追求泛流量"], "个人 IP,个人标签,选题范围,产品广告", 4),
  atom("DBS612-新手直接对标已验证爆款", "商业自媒体与变现", "无经验时，最快的确定性来自对标已经验证的爆款选题。", "不知道第一批选题怎么定。", "收集同领域已跑通的选题，判断受众和元素，再迁移。", "闭门造一套未经市场验证的选题。", ["DBS612-选题先判断受众而不是垂直"], "对标,爆款选题,新手,确定性", 4),
  atom("DBS612-选题先判断受众而不是垂直", "商业自媒体与变现", "所谓垂直不如受众匹配重要，关键是这个元素吸引谁。", "一个账号想讲多个方向。", "逐条判断选题会吸引什么人、是否和目标客户重合。", "为形式上的垂直放弃有效选题。", ["DBS612-新手直接对标已验证爆款"], "选题受众,垂直,元素,目标人群", 4),
  atom("DBS612-小班课先做需求匹配再收人", "商业自媒体与变现", "高客单小班课应先咨询匹配，确认体系能帮到对方，再决定是否招收。", "第一次推出高价实操产品。", "通过调研表和咨询判断行业、账号、IP、变现路径和 AI 使用水平。", "只要交钱就收，导致交付风险上升。", ["DBS612-四天实操要围绕个人卡点"], "咨询,相互选择,调研表,小班课,高客单", 7),
  atom("DBS612-四天实操要围绕个人卡点", "商业自媒体与变现", "实操课的价值在于现场解决个人流程、账号问题、内容诊断和方法论整理。", "用户听完课仍然不会落地。", "把服务设计成调研、诊断、搭建、带练、纠错和复盘。", "只增加理论课时。", ["DBS612-小班课先做需求匹配再收人"], "四天实操,个人卡点,诊断,带练,纠错", 7),
  atom("DBS612-团队搭建先从任务流程拆人", "商业自媒体与变现", "团队不是先招岗位名，而是先拆业务流程和关键任务，再判断需要什么人。", "准备做内容团队或 AI 创业项目。", "列出获客、交付、内容、运营、技术和销售流程，再配角色。", "看到别人有某岗位就照抄。", ["DBS612-产品广告型内容不必追求泛流量"], "团队搭建,流程,岗位,任务,创业", 4),

  atom("DBS612-本地文件夹就是最小知识库", "Agent 工作台与知识库", "最简单的知识库不是复杂系统，而是本地可读、可索引、可调取的一组文件。", "想搭个人知识库但被向量库、RAG 和平台配置吓住。", "先把资料保存成 Markdown、CSV、JSON、PDF 索引等可读文件。", "一开始就追求复杂知识库产品。", ["DBS612-不要把简单问题复杂化"], "知识库,本地存储,文件夹,向量库", 9),
  atom("DBS612-不要把简单问题复杂化", "Agent 工作台与知识库", "很多知识库和 Agent 需求先用文件系统就能跑通，复杂工具应在确有瓶颈后加入。", "为了搭系统不断换平台。", "先用文件夹、命名、索引和规则解决 80% 问题。", "把工具复杂度当专业度。", ["DBS612-本地文件夹就是最小知识库"], "不要复杂化,文件集合,额外配置,本地", 9),
  atom("DBS612-项目级系统提示词定义协作方式", "Agent 工作台与知识库", "项目级系统提示词不是聊天技巧，而是规定 Agent 如何读取、写入、验证和协作。", "同一个项目多次让 AI 工作，结果风格和路径不稳定。", "把目录、输出格式、禁止事项、验证方式写进项目规则。", "每次在用户消息里临时解释一遍。", ["DBS612-Skill 是可复用工作流模块"], "系统提示词,项目级,规则,协作,AGENTS", 9),
  atom("DBS612-Skill 是可复用工作流模块", "Agent 工作台与知识库", "Skill 把一套稳定方法、参考资料和脚本封装成 Agent 可调用的工作流模块。", "个人方法论重复使用，但每次都要重新解释。", "把触发条件、操作步骤、引用资料和脚本写成 Skill。", "把 Skill 当成普通提示词文件。", ["DBS612-个人方法论可以做成 Skill"], "Skill,模块化,调用,工作流,方法论", 9),
  atom("DBS612-个人方法论可以做成 Skill", "Agent 工作台与知识库", "个人创作流程、审核流程和表达框架都可以沉淀为专属 Skill。", "你有一套做内容的方法，但难以稳定复制。", "把流程步骤、判断标准、输入输出和例子整理成 Skill。", "一直靠口头对 AI 描述个人习惯。", ["DBS612-Skill 是可复用工作流模块"], "个人专属 Skill,方法论,审核视频,流程", 7),
  atom("DBS612-文风 DNA 提取要靠样本和负反馈", "Agent 工作台与知识库", "文风复刻不是形容几个风格词，而是用样本、差异诊断和负反馈规则逼近。", "AI 写出来不像本人。", "提供高质量样本，比较不像在哪里，把差异沉淀成规则。", "只告诉 AI“更像我一点”。", ["DBS612-有效迭代需要保留上下文"], "文风 DNA,风格复刻,样本,负反馈", 9),
  atom("DBS612-有效迭代需要保留上下文", "Agent 工作台与知识库", "AI 创作要持续变好，必须保留项目上下文、历史规则和迭代痕迹。", "一遍遍让 AI 重新写，观点越来越同质。", "把项目资料、失败版本、修改规则和最终稿放进同一工作台。", "每次新开窗口从零开始。", ["DBS612-文风 DNA 提取要靠样本和负反馈"], "上下文,迭代,同质化,项目资料", 7),
  atom("DBS612-Agent 和 Chatbot 的本质差别是行动", "Agent 工作台与知识库", "Chatbot 主要是对话，Agent 的核心是能围绕目标调工具、改文件和完成动作。", "分不清 chatbot、agent、增强版 chatbot。", "看它是否能自主执行任务、调用工具、读写文件和反馈状态。", "只因为能联网或能上传文件就叫 Agent。", ["DBS612-产品壳和模型能力要分开理解"], "Chatbot,Agent,行动,对话,工具", 1),
  atom("DBS612-产品壳和模型能力要分开理解", "Agent 工作台与知识库", "一个 AI 产品的体验来自模型、产品壳、工具权限和工作流，不应混成一个能力判断。", "比较 ChatGPT、Claude、Codex、豆包、腾讯元器等产品。", "分别判断模型能力、工具能力、文件权限、Agent 流程和交互壳。", "把产品体验全部归因于模型强弱。", ["DBS612-Agent 和 Chatbot 的本质差别是行动"], "产品壳,模型能力,Codex,Claude,豆包", 1),
  atom("DBS612-Studio 类工具是 Agent 工作台入口", "Agent 工作台与知识库", "能调工具、读文件、安装 Skill 的 Studio 类环境，才适合做复杂内容和知识库工作。", "课程后半段需要现场安装和配置。", "先确保有可用 Agent 工作台，再把资料、Skill 和项目规则接进去。", "只在网页聊天框里处理长期项目。", ["DBS612-Skill 是可复用工作流模块"], "Studio,安装,Agent,工具,文件夹", 10),

  atom("DBS612-Unix 一切皆文档适合知识资产", "语料工程与规则沉淀", "课程、问答、方法论、复盘表都应落成可读取文档，才能被人和 Agent 长期调用。", "资料散在聊天、笔记产品和录音里。", "优先保存为 Markdown、CSV、JSON 等开放文本格式。", "只保存在封闭 App 的压缩总结里。", ["DBS612-原始语料优先于压缩总结"], "Unix,一切皆文档,markdown,csv,json", 4),
  atom("DBS612-原始语料优先于压缩总结", "语料工程与规则沉淀", "知识库要保留原始转写和可读稿，不能只保存 AI 总结。", "得到大脑里已有总结，但还要深整理。", "保存音频索引、转写 JSON、FULL、CHUNKED、READABLE 和课程总结。", "只复制 App 自动摘要。", ["DBS612-说话人标签只在切片内可靠"], "原始语料,转写,总结,可读稿,FULL_TRANSCRIPT", 9),
  atom("DBS612-说话人标签只在切片内可靠", "语料工程与规则沉淀", "长录音切片后的 speaker_0、speaker_1 只能在相邻片段中参考，不能跨全天固定身份。", "准备用转写做问答、引用或讲师区分。", "引用时带上录音名、切片和时间戳，不把 speaker 编号当真人名。", "把 speaker_0 全程视为同一个人。", ["DBS612-原始语料优先于压缩总结"], "speaker_0,diarization,切片,说话人", 9),
  atom("DBS612-课程问答要拆出真实需求", "语料工程与规则沉淀", "现场问答暴露的是学员真实卡点，不应只作为课程尾声处理。", "整理晚课、答疑和学员追问。", "把每个问题拆成表层问题、隐含假设、回答路径和可执行动作。", "只摘讲师最终结论。", ["DBS612-问题库要按可执行动作组织"], "问答,真实需求,隐含假设,回答路径", 8),
  atom("DBS612-问题库要按可执行动作组织", "语料工程与规则沉淀", "问题库的目标不是存问句，而是让下次遇到同类场景能直接调用动作。", "积累了很多课程问题。", "给每个问题标注适用场景、判断、行动和关联知识点。", "按时间顺序堆问题。", ["DBS612-课程问答要拆出真实需求"], "问题库,行动,场景,判断", 8),
  atom("DBS612-AI创作不是一键出稿", "语料工程与规则沉淀", "AI 创作通常要把流程拆成研究、结构、风格、事实、修改和审核，而不是一键生成。", "团队推 AI 后只做到 60 到 70 分。", "拆流程、定标准、保留上下文，用 AI 处理每个环节。", "把一键出稿当 AI 创作目标。", ["DBS612-AI做短视频的核心价值是高质量量产"], "一键出稿,六十分,七十分,流程拆掉", 7),
];

const questions = [
  question("DBS612-Q-怎么判断一个反常识能不能火", "反共识", "一个反常识观点，怎么判断它有没有流量潜力？", "先判断它反的是大众共识还是小圈层共识，再看正文能否把反向观点合理化。", "写出“原共识 - 反向判断 - 说服路径 - 证据案例”四列。", ["DBS612-反常识要先还原为反共识", "DBS612-反共识需要被合理化"], "反常识,共识,流量", 1),
  question("DBS612-Q-为什么创始人 IP 反常识不吸引人", "反共识", "为什么创始人 IP 这类圈内反转，经常没有大众流量？", "因为大众未必持有这个前置认知，反转不会形成冲突。", "先估算目标平台普通用户是否知道并相信这个概念。", ["DBS612-小众反转无法获得大众流量"], "创始人 IP,小圈层,大众", 1),
  question("DBS612-Q-怎样用 AI 研究陌生领域", "AI 研究", "遇到陌生主题，怎样用 AI 研究而不是让它瞎总结？", "先做广度搜索，识别学科、专家和关键分支，再对关键点深度研究。", "使用“广度报告 - 关键问题 - 深度研究 - 交叉验证”的四步流程。", ["DBS612-先广度后深度研究", "DBS612-多 Agent 分工覆盖知识盲区"], "陌生领域,广度,深度,研究", 2),
  question("DBS612-Q-AI 写得不满意但说不出问题怎么办", "负反馈", "AI 文案不满意，但我说不出哪里不好，怎么办？", "要么把模糊不满意转成规则，要么找高水平人工诊断，再把诊断原因沉淀给 AI。", "每次修改后新增一条规则，包含名字、解释、例句和反例。", ["DBS612-负反馈要沉淀成规则", "DBS612-挑不出毛病时要引入高水平人工诊断"], "不满意,规则,诊断", 10),
  question("DBS612-Q-选题标题开头到底谁先做", "短视频", "短视频到底是先写稿，还是先写标题开头？", "选题、标题、开头、封面本质要同步确定；标题写不出来，选题通常不成立。", "在开写正文前先完成选题句、标题、开头和封面承诺。", ["DBS612-选题标题开头封面本质是一回事", "DBS612-标题写不出来选题就不值得做"], "选题,标题,开头,封面", 5),
  question("DBS612-Q-为什么同样结构别人能爆我不能", "短视频", "同样用了爆款结构，为什么数据还是差很多？", "结构只是入口，传播上限还受需求强度、供需关系和受众规模影响。", "对比两个选题背后的需求人群，而不是只对比句式。", ["DBS612-供需关系决定流量上限", "DBS612-需求强度决定故事传播上限"], "爆款结构,需求,供需", 6),
  question("DBS612-Q-短视频开头第二句怎么写", "短视频", "第一句有钩子后，第二句应该怎么写？", "第二句不要立刻给答案，要延长问题，最好否定观众默认答案。", "写完第一句后检查第二句是否把悬念拆掉了。", ["DBS612-钩子本质是让观众脑中冒出问题", "DBS612-第二句不要把钩子拆掉"], "钩子,第二句,答案", 1),
  question("DBS612-Q-故事和干货哪个更适合起号", "短视频", "起号时应该讲故事还是讲干货？", "如果需要立人设、建立信任和主页成交，故事的穿透力更强；但故事仍要服务需求和行业。", "把经历改成结构化故事，再接到行业能力或产品可信度。", ["DBS612-故事比干货更立人设", "DBS612-需求强度决定故事传播上限"], "故事,干货,起号,人设", 6),
  question("DBS612-Q-产品广告型内容要不要追泛流量", "商业自媒体", "卖产品的内容一定要做泛流量吗？", "不一定。产品广告型内容可以精准投给目标客户，播放量不是唯一指标。", "先定义获客目标，再评估内容是否匹配目标客户。", ["DBS612-产品广告型内容不必追求泛流量"], "产品广告,泛流量,获客", 4),
  question("DBS612-Q-账号垂直是不是最重要", "商业自媒体", "自媒体账号是不是一定要垂直？", "形式上的垂直不如受众匹配重要，每个选题都要看吸引谁。", "为每条选题标注目标人群和商业目标。", ["DBS612-选题先判断受众而不是垂直"], "垂直,受众,目标人群", 4),
  question("DBS612-Q-高客单小班课为什么要筛选人", "商业自媒体", "为什么小班课不能谁交钱就收？", "第一次高价实操课交付风险高，需要先确认体系能解决对方卡点。", "用调研和咨询筛出行业、账号、IP、AI 使用和变现路径匹配的人。", ["DBS612-小班课先做需求匹配再收人", "DBS612-四天实操要围绕个人卡点"], "小班课,筛选,咨询,交付", 7),
  question("DBS612-Q-个人知识库要不要上向量库", "Agent 工作台", "搭个人知识库，需不需要一开始就上向量库？", "不需要。先把资料变成可读文件、命名清楚、索引清楚，文件夹就是最小知识库。", "先用 Markdown、索引和项目规则跑通，再决定是否加复杂检索。", ["DBS612-本地文件夹就是最小知识库", "DBS612-不要把简单问题复杂化"], "知识库,向量库,文件夹", 9),
  question("DBS612-Q-Agent 和 Chatbot 到底区别在哪", "Agent 工作台", "Agent 和 Chatbot 的核心区别是什么？", "Chatbot 主要是对话，Agent 的关键是围绕目标调用工具并完成动作。", "判断一个产品时看它是否能读写文件、调工具、执行任务和反馈状态。", ["DBS612-Agent 和 Chatbot 的本质差别是行动", "DBS612-产品壳和模型能力要分开理解"], "Agent,Chatbot,行动,工具", 1),
  question("DBS612-Q-我的方法论怎么做成 Skill", "Agent 工作台", "我自己的内容流程或审核流程，怎么沉淀成 Skill？", "把流程拆成触发条件、输入、步骤、判断标准、输出格式、例子和禁止事项。", "先写一个最小可用 Skill，再用真实任务迭代。", ["DBS612-Skill 是可复用工作流模块", "DBS612-个人方法论可以做成 Skill"], "Skill,方法论,流程", 7),
  question("DBS612-Q-AI 写作为什么越来越同质化", "Agent 工作台", "为什么用 AI 写多了，观点和表达越来越同质？", "因为缺少个人上下文、样本、负反馈规则和持续迭代。", "建立项目级上下文，把失败版本、修改原因和样本沉淀进工作台。", ["DBS612-文风 DNA 提取要靠样本和负反馈", "DBS612-有效迭代需要保留上下文"], "同质化,上下文,文风", 9),
  question("DBS612-Q-得到大脑总结够不够用", "语料工程", "得到大脑已经有总结了，还要不要转写全文？", "要。总结适合快速浏览，但深整理需要原始转写、时间戳、说话人和可追溯证据。", "同时保留课程总结、FULL、CHUNKED、READABLE 和 manifest。", ["DBS612-原始语料优先于压缩总结", "DBS612-说话人标签只在切片内可靠"], "得到大脑,总结,全文转写", 9),
  question("DBS612-Q-现场问答怎么整理成知识库", "语料工程", "晚课和答疑怎么从聊天式记录变成知识库？", "不要只记答案，要拆出真实需求、隐含假设、回答路径和可执行动作。", "按问题节点整理，每个问题链接到相关知识点和原始转写。", ["DBS612-课程问答要拆出真实需求", "DBS612-问题库要按可执行动作组织"], "问答,知识库,隐含假设", 8),
  question("DBS612-Q-AI 创作能不能一键出稿", "语料工程", "AI 内容创作是不是以后就一键出稿？", "不是。稳定高质量输出要拆流程、定规则、保留上下文和持续复盘。", "把研究、结构、风格、事实、修改、审核分别交给 AI 协作。", ["DBS612-AI创作不是一键出稿", "DBS612-AI做短视频的核心价值是高质量量产"], "一键出稿,AI创作,流程", 7),
  question("DBS612-Q-这次 6.12 到 6.14 相比 4.24 新增什么", "总览", "这次课程相对 4.24 的 dontbesilent 知识库，主要新增什么？", "新增了反共识和语言考古的内容创作框架、AI 研究工作流、Agent 工作台落地、AI+短视频产品化实践，以及短视频一线操盘案例。", "把这次先做成独立 vault，再决定是否作为新补丁并入 dontbesilent 最终库。", ["DBS612-反常识要先还原为反共识", "DBS612-本地文件夹就是最小知识库", "DBS612-故事比干货更立人设"], "6.12,6.14,4.24,新增", 9),
];

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function archiveExisting(dir) {
  if (!fs.existsSync(dir)) return;
  const trash = path.join(path.dirname(dir), ".trash");
  ensureDir(trash);
  const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\..+$/, "");
  fs.renameSync(dir, path.join(trash, `${stamp}-${path.basename(dir)}`));
}

function write(file, content) {
  ensureDir(path.dirname(file));
  fs.writeFileSync(file, content, "utf8");
}

function read(file) {
  return fs.readFileSync(file, "utf8");
}

function relFromVault(file) {
  return path.relative(VAULT_DIR, file).replaceAll(path.sep, "/");
}

function sanitizeFileName(name) {
  return name.replace(/[\\/:*?"<>|]/g, "-").replace(/\s+/g, " ").trim();
}

function decodeHtml(text) {
  return text
    .replaceAll("&nbsp;", " ")
    .replaceAll("&amp;", "&")
    .replaceAll("&lt;", "<")
    .replaceAll("&gt;", ">")
    .replaceAll("&quot;", "\"")
    .replaceAll("&#39;", "'");
}

function summaryToMarkdown(text) {
  return sanitizePortableText(decodeHtml(text || "")
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim());
}

function cleanExcerpt(text) {
  return sanitizePortableText(text)
    .replace(/\s+/g, " ")
    .replace(/[「」]/g, "")
    .trim();
}

function frontmatter(title, aliases = [], tags = [], extra = {}) {
  const lines = ["---", `title: ${JSON.stringify(title)}`];
  if (aliases.length) {
    lines.push("aliases:");
    for (const alias of aliases) lines.push(`  - ${JSON.stringify(alias)}`);
  }
  if (tags.length) {
    lines.push("tags:");
    for (const tag of tags) lines.push(`  - ${JSON.stringify(tag)}`);
  }
  lines.push(`created: ${JSON.stringify(DATE)}`);
  lines.push(`source: ${JSON.stringify(COURSE_SLUG)}`);
  for (const [key, value] of Object.entries(extra)) {
    lines.push(`${key}: ${JSON.stringify(value)}`);
  }
  lines.push("---", "");
  return `${lines.join("\n")}\n`;
}

function obsidianLink(relPath, label) {
  const clean = relPath.replace(/\.md$/, "");
  return `[[${clean}|${label}]]`;
}

function runSqlJson(sql) {
  const out = execFileSync("sqlite3", ["-json", DB_PATH, sql], {
    encoding: "utf8",
    maxBuffer: 120 * 1024 * 1024,
  });
  return JSON.parse(out || "[]");
}

function loadSessions() {
  const rows = runSqlJson("select id, noteId, noteJson from Task order by timestamp");
  const parsed = rows.map((row) => {
    const note = JSON.parse(row.noteJson);
    return { rowId: row.id, noteId: row.noteId, note };
  });

  const transcriptManifest = JSON.parse(read(path.join(TRANSCRIPT_ROOT, "manifest.json")));
  return sessionMatchers.map((spec, i) => {
    const row = parsed.find((item) => spec.match.test(item.note.title || ""));
    if (!row) throw new Error(`Missing 得到大脑 note for ${spec.shortTitle}`);
    const manifestDay = transcriptManifest.days[i];
    if (!manifestDay) throw new Error(`Missing transcript manifest day ${spec.index}`);
    const sourceSummary = summaryToMarkdown(row.note.content || row.note.body_text || "");
    const dayBase = path.basename(manifestDay.readable_transcript, "-READABLE_TRANSCRIPT.md");
    const readableSource = manifestDay.readable_transcript;
    const fullSource = manifestDay.full_transcript;
    const chunkedSource = manifestDay.chunked_transcript;
    return {
      index: spec.index,
      matcher: spec.match.toString(),
      shortTitle: spec.shortTitle,
      title: row.note.title,
      noteId: row.note.note_id || row.noteId,
      createdAt: row.note.created_at || "",
      duration: manifestDay.duration_seconds,
      textChars: manifestDay.text_chars,
      chunkCount: manifestDay.chunk_count,
      sourceAudioBasename: path.basename(manifestDay.source_audio || ""),
      manifestLabel: manifestDay.label,
      dayBase,
      sourceSummary,
      summaryText: cleanExcerpt(sourceSummary),
      readableSource,
      fullSource,
      chunkedSource,
      readableText: read(readableSource),
      fullText: read(fullSource),
      sourceNoteRel: `原始资料/得到大脑课程总结/${String(spec.index).padStart(2, "0")}-${sanitizeFileName(spec.shortTitle)}.md`,
      readableRel: `outputs/elevenlabs/transcripts/dbs612-614-20260620/days/${path.basename(readableSource)}`,
      fullRel: `outputs/elevenlabs/transcripts/dbs612-614-20260620/days/${path.basename(fullSource)}`,
      chunkedRel: `outputs/elevenlabs/transcripts/dbs612-614-20260620/days/${path.basename(chunkedSource)}`,
    };
  });
}

function findInText(text, keywords) {
  let best = -1;
  for (const keyword of keywords) {
    const index = text.indexOf(keyword);
    if (index >= 0 && (best < 0 || index < best)) best = index;
  }
  return best;
}

function findTimestamp(readableText, keywords) {
  const lines = readableText.split(/\n/);
  for (const line of lines) {
    if (keywords.some((keyword) => line.includes(keyword))) {
      const match = line.match(/`(\d{2}:\d{2}:\d{2})`/);
      if (match) return match[1];
    }
  }
  return "";
}

function sourceEvidence(item, sessions) {
  const session = sessions[item.source - 1] || sessions[0];
  let sourceType = "ElevenLabs 全文转写";
  let sourceText = session.fullText;
  let pos = findInText(sourceText, item.keywords);
  if (pos < 0) {
    sourceType = "得到大脑课程总结";
    sourceText = session.summaryText;
    pos = findInText(sourceText, item.keywords);
  }
  if (pos < 0) pos = 0;
  const start = Math.max(0, pos - 90);
  const end = Math.min(sourceText.length, pos + 520);
  const excerpt = cleanExcerpt(sourceText.slice(start, end));
  const timestamp = sourceType === "ElevenLabs 全文转写" ? findTimestamp(session.readableText, item.keywords) : "";
  return { session, sourceType, excerpt, timestamp };
}

function copySanitizedText(src, dest) {
  const raw = read(src);
  const sanitized = sanitizePortableText(raw);
  write(dest, sanitized);
}

function sanitizePortableText(text) {
  return text
    .replace(/\[([0-9]{2}:[0-9]{2}:[0-9]{2})\]\(https:\/\/getnotes\.seek:\d+\)/g, "[$1]")
    .replace(/\[([0-9]{2}:[0-9]{2})\]\(https:\/\/getnotes\.seek:\d+\)/g, "[$1]")
    .replace(/https:\/\/getnotes\.seek:\d+/g, "getnotes.seek")
    .replaceAll(`${ROOT}/`, "")
    .replace(/\/Users\/fangyuan\/Library\/Containers\/DE495637-A529-42F3-BD0D-DA1B0396B239\/Data\/Documents\/(class_audio-[\w.-]+\.mp3)/g, "$1")
    .replace(/\/Users\/fangyuan\/Documents\/New project\/outputs\/elevenlabs\/transcripts\/dbs612-614-20260620\//g, "outputs/elevenlabs/transcripts/dbs612-614-20260620/")
    .replace(/"source_audio":\s*"[^"]+\/(class_audio-[\w.-]+\.mp3)"/g, '"source_audio_basename": "$1"');
}

function renderConcept(item, sessions) {
  const fileName = `${sanitizeFileName(item.title)}.md`;
  const evidence = sourceEvidence(item, sessions);
  const sourceLine = [
    `来源：${obsidianLink(evidence.session.readableRel, `${evidence.session.shortTitle} 可读转写`)}`,
    evidence.timestamp ? `约 \`${evidence.timestamp}\`` : "",
    `类型：${evidence.sourceType}`,
  ].filter(Boolean).join("；");
  return {
    rel: `主题/${COURSE_SLUG}/知识点/${fileName}`,
    content: `${frontmatter(item.title, [item.title.replace(/^DBS612-/, "")], ["主题", "dbs612-614", "原子知识点", item.cluster], {
      cluster: item.cluster,
      session: evidence.session.shortTitle,
    })}上级：[[主题/${COURSE_SLUG}/${COURSE_SLUG}知识库|${COURSE_SLUG} 知识库]]

## 核心判断

${item.judgment}

## 触发场景

${item.trigger}

## 使用动作

${item.action}

## 常见误区

${item.mistake}

## 来源证据

> ${sourceLine}
>
> ${evidence.excerpt}

## 关联

${item.related.map((link) => `- [[主题/${COURSE_SLUG}/知识点/${link}|${link}]]`).join("\n")}
`,
  };
}

function renderQuestion(item, sessions) {
  const fileName = `${sanitizeFileName(item.title)}.md`;
  const evidence = sourceEvidence(item, sessions);
  const sourceLine = [
    `来源：${obsidianLink(evidence.session.readableRel, `${evidence.session.shortTitle} 可读转写`)}`,
    evidence.timestamp ? `约 \`${evidence.timestamp}\`` : "",
    `类型：${evidence.sourceType}`,
  ].filter(Boolean).join("；");
  return {
    rel: `主题/${COURSE_SLUG}/问题/${fileName}`,
    content: `${frontmatter(item.title, [item.title.replace(/^DBS612-Q-/, "")], ["主题", "dbs612-614", "问题库", item.area], {
      area: item.area,
      session: evidence.session.shortTitle,
    })}上级：[[主题/${COURSE_SLUG}/问题库|问题库]]

## 问题

${item.q}

## 回答

${item.a}

## 可执行动作

${item.action}

## 关联知识点

${item.links.map((link) => `- [[主题/${COURSE_SLUG}/知识点/${link}|${link}]]`).join("\n")}

## 来源证据

> ${sourceLine}
>
> ${evidence.excerpt}
`,
  };
}

function renderRootPage(sessions) {
  const totalChars = sessions.reduce((sum, item) => sum + item.textChars, 0);
  const totalSeconds = sessions.reduce((sum, item) => sum + item.duration, 0);
  return `${frontmatter(`${COURSE_SLUG}知识库`, [COURSE_TITLE], ["知识库", "dbs612-614", "线下课"])}# ${COURSE_TITLE}

这是一份从 \`得到大脑\` 课程总结和 ElevenLabs \`scribe_v2\` 带时间戳转写整理出的独立 Obsidian 知识库。

## 从这里开始

- [[主题/${COURSE_SLUG}/课程结构|课程结构]]
- [[主题/${COURSE_SLUG}/全量知识点索引|全量知识点索引]]
- [[主题/${COURSE_SLUG}/问题库|问题库]]
- [[主题/${COURSE_SLUG}/来源索引|来源索引]]
- [[主题/${COURSE_SLUG}/${COURSE_SLUG}.canvas|Canvas 图谱]]

## 当前规模

- 录音：${sessions.length} 条
- 转写字符：${totalChars.toLocaleString("zh-CN")} 字
- 总时长：${formatDuration(totalSeconds)}
- 原子知识点：${concepts.length} 个
- 问题节点：${questions.length} 个
- 分区：${clusters.length} 个

## 整理原则

- 得到大脑课程总结负责提供主题骨架。
- ElevenLabs 可读转写负责保留时间戳和切片内说话人。
- 原子知识点只写可复用判断，不把完整课堂笔记塞进单页。
- \`speaker_0\`、\`speaker_1\` 等说话人标签只在切片内可靠，不跨整天固定身份。

## 课程主线

1. 反共识与语言考古：从大众共识、刻板印象和词义原始场景里找内容反转。
2. AI 研究与内容协作：用广度搜索、深度研究、负反馈规则和专家群聊把模糊问题聊清楚。
3. 短视频选题开头结构：把供需、第一眼、故事、钩子和内容影响力分层拆成操作。
4. 商业自媒体与变现：区分产品广告型、个人 IP 型、实操小班课和团队搭建。
5. Agent 工作台与知识库：用本地文件、项目规则、Skill 和 Agent 工具落地个人知识库。
`;
}

function renderCourseStructure(sessions) {
  return `${frontmatter("课程结构", [`${COURSE_SLUG}课程结构`], ["主题", "dbs612-614", "课程结构"])}上级：[[主题/${COURSE_SLUG}/${COURSE_SLUG}知识库|${COURSE_SLUG} 知识库]]

## 10 条录音

${sessions.map((session) => `### ${session.index}. ${session.shortTitle}

- 得到大脑标题：${session.title}
- 授课时间：${session.createdAt || "未知"}
- 时长：${formatDuration(session.duration)}
- 切片：${session.chunkCount} 个
- 转写字符：${session.textChars.toLocaleString("zh-CN")}
- 课程总结：${obsidianLink(session.sourceNoteRel, `${session.shortTitle} 总结`)}
- 可读转写：${obsidianLink(session.readableRel, `${session.shortTitle} 可读转写`)}
- 分段转写：${obsidianLink(session.chunkedRel, `${session.shortTitle} 分段转写`)}
`).join("\n")}
`;
}

function renderConceptIndex() {
  const grouped = new Map(clusters.map(([name]) => [name, []]));
  for (const item of concepts) grouped.get(item.cluster).push(item);
  return `${frontmatter("全量知识点索引", [`${COURSE_SLUG}全量知识点索引`], ["主题", "dbs612-614", "索引"])}上级：[[主题/${COURSE_SLUG}/${COURSE_SLUG}知识库|${COURSE_SLUG} 知识库]]

${[...grouped.entries()].map(([cluster, items]) => `## ${cluster}

${items.map((item) => `- [[主题/${COURSE_SLUG}/知识点/${item.title}|${item.title}]]：${item.judgment}`).join("\n")}
`).join("\n")}
`;
}

function renderQuestionIndex() {
  const grouped = new Map();
  for (const item of questions) {
    if (!grouped.has(item.area)) grouped.set(item.area, []);
    grouped.get(item.area).push(item);
  }
  return `${frontmatter("问题库", [`${COURSE_SLUG}问题库`], ["主题", "dbs612-614", "问题库"])}上级：[[主题/${COURSE_SLUG}/${COURSE_SLUG}知识库|${COURSE_SLUG} 知识库]]

${[...grouped.entries()].map(([area, items]) => `## ${area}

${items.map((item) => `- [[主题/${COURSE_SLUG}/问题/${item.title}|${item.q}]]`).join("\n")}
`).join("\n")}
`;
}

function renderClusterPage(cluster, description) {
  const items = concepts.filter((item) => item.cluster === cluster);
  return `${frontmatter(cluster, [`${COURSE_SLUG}${cluster}`], ["主题", "dbs612-614", "分区"])}上级：[[主题/${COURSE_SLUG}/${COURSE_SLUG}知识库|${COURSE_SLUG} 知识库]]

${description}

## 知识点

${items.map((item) => `- [[主题/${COURSE_SLUG}/知识点/${item.title}|${item.title}]]：${item.judgment}`).join("\n")}
`;
}

function renderSourceIndex(sessions) {
  return `${frontmatter("来源索引", [`${COURSE_SLUG}来源索引`], ["主题", "dbs612-614", "来源"])}上级：[[主题/${COURSE_SLUG}/${COURSE_SLUG}知识库|${COURSE_SLUG} 知识库]]

## 生成脚本

- 主库脚本：\`scripts/build_dbs612_614_obsidian_vault.cjs\`
- 4.24 参考脚本：\`scripts/build_dbs_offline_course_atomic_network.cjs\`
- 4.24 最终库导出脚本：\`scripts/export_dontbesilent_obsidian_vault.cjs\`

## ElevenLabs 转写

- 状态页：[[outputs/elevenlabs/transcripts/dbs612-614-20260620/STATUS|STATUS]]
- 总可读转写：[[outputs/elevenlabs/transcripts/dbs612-614-20260620/READABLE_TRANSCRIPT|READABLE_TRANSCRIPT]]
- 总分段转写：[[outputs/elevenlabs/transcripts/dbs612-614-20260620/CHUNKED_TRANSCRIPT|CHUNKED_TRANSCRIPT]]
- 纯文本全文：\`outputs/elevenlabs/transcripts/dbs612-614-20260620/FULL_TRANSCRIPT.txt\`
- 便携 manifest：\`outputs/elevenlabs/transcripts/dbs612-614-20260620/manifest.sanitized.json\`

## 得到大脑课程总结

${sessions.map((session) => `- ${obsidianLink(session.sourceNoteRel, session.shortTitle)}：${session.title}`).join("\n")}

## 使用注意

- 本 vault 不包含原始 MP3 和得到大脑云端链接。
- ElevenLabs 说话人标签来自 30 分钟切片内 diarization，只能作为片段内参考。
- 若要追溯原话，优先进入对应的可读转写，使用时间戳定位。
`;
}

function renderEntry() {
  return `# ${COURSE_TITLE}

这是一个可直接用 Obsidian 打开的独立知识库。

## 从这里开始

- [[知识库/${COURSE_SLUG}|${COURSE_TITLE}]]
- [[主题/${COURSE_SLUG}/课程结构|课程结构]]
- [[主题/${COURSE_SLUG}/全量知识点索引|全量知识点索引]]
- [[主题/${COURSE_SLUG}/问题库|问题库]]
- [[主题/${COURSE_SLUG}/来源索引|来源索引]]

## 导入方式

在 Obsidian 里选择“打开本地仓库”，打开本文件所在的 \`${COURSE_SLUG}\` 文件夹。
`;
}

function renderReadme() {
  return `# ${COURSE_TITLE} 导入说明

用 Obsidian 打开本目录即可。建议先读 [[入口]]，再进入 [[知识库/${COURSE_SLUG}|${COURSE_TITLE}]]。

本包包含 Markdown 知识点、问题节点、得到大脑课程总结、ElevenLabs 文本转写和 Canvas 图谱；不包含原始 MP3、API key、云端分享链接或本机私有配置。
`;
}

function renderCanvas() {
  const nodes = [];
  const edges = [];
  let id = 1;
  function add(file, x, y, width = 320, height = 120) {
    const node = { id: `n${id++}`, type: "file", file, x, y, width, height };
    nodes.push(node);
    return node.id;
  }
  const root = add(`主题/${COURSE_SLUG}/${COURSE_SLUG}知识库.md`, -480, -120, 360, 180);
  const index = add(`主题/${COURSE_SLUG}/全量知识点索引.md`, -60, -120, 340, 180);
  const questionsNode = add(`主题/${COURSE_SLUG}/问题库.md`, -60, 120, 340, 180);
  edges.push({ id: `e${edges.length + 1}`, fromNode: root, toNode: index });
  edges.push({ id: `e${edges.length + 1}`, fromNode: root, toNode: questionsNode });
  clusters.forEach(([cluster], i) => {
    const c = add(`主题/${COURSE_SLUG}/分区/${cluster}.md`, 360, -520 + i * 180, 340, 130);
    edges.push({ id: `e${edges.length + 1}`, fromNode: index, toNode: c });
    concepts.filter((item) => item.cluster === cluster).slice(0, 6).forEach((item, j) => {
      const node = add(`主题/${COURSE_SLUG}/知识点/${item.title}.md`, 780 + j * 350, -520 + i * 180, 310, 110);
      edges.push({ id: `e${edges.length + 1}`, fromNode: c, toNode: node });
    });
  });
  return JSON.stringify({ nodes, edges }, null, 2);
}

function renderGraph(sessions) {
  return {
    title: COURSE_TITLE,
    generated_at: new Date().toISOString(),
    sessions: sessions.map((session) => ({
      index: session.index,
      title: session.title,
      short_title: session.shortTitle,
      duration_seconds: session.duration,
      text_chars: session.textChars,
      source_note: session.sourceNoteRel,
      readable_transcript: session.readableRel,
      source_audio_basename: session.sourceAudioBasename,
    })),
    clusters: clusters.map(([name, description]) => ({
      name,
      description,
      concepts: concepts.filter((item) => item.cluster === name).map((item) => item.title),
    })),
    concepts,
    questions,
  };
}

function formatDuration(seconds) {
  const total = Math.round(Number(seconds) || 0);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h) return `${h} 小时 ${m} 分 ${s} 秒`;
  return `${m} 分 ${s} 秒`;
}

function copyTranscriptBundle(sessions) {
  ensureDir(TRANSCRIPT_DEST_ROOT);
  for (const name of ["STATUS.md", "READABLE_TRANSCRIPT.md", "CHUNKED_TRANSCRIPT.md", "FULL_TRANSCRIPT.txt"]) {
    copySanitizedText(path.join(TRANSCRIPT_ROOT, name), path.join(TRANSCRIPT_DEST_ROOT, name));
  }
  ensureDir(path.join(TRANSCRIPT_DEST_ROOT, "days"));
  for (const session of sessions) {
    copySanitizedText(session.readableSource, path.join(VAULT_DIR, session.readableRel));
    copySanitizedText(session.fullSource, path.join(VAULT_DIR, session.fullRel));
    copySanitizedText(session.chunkedSource, path.join(VAULT_DIR, session.chunkedRel));
  }
  const sanitizedManifest = {
    course_name: COURSE_TITLE,
    generated_at: new Date().toISOString(),
    source_transcript_dir: "outputs/elevenlabs/transcripts/dbs612-614-20260620",
    days: sessions.map((session) => ({
      index: session.index,
      label: session.manifestLabel,
      title: session.title,
      duration_seconds: session.duration,
      chunk_count: session.chunkCount,
      text_chars: session.textChars,
      source_audio_basename: session.sourceAudioBasename,
      readable_transcript: session.readableRel,
      full_transcript: session.fullRel,
      chunked_transcript: session.chunkedRel,
    })),
  };
  write(path.join(TRANSCRIPT_DEST_ROOT, "manifest.sanitized.json"), `${JSON.stringify(sanitizedManifest, null, 2)}\n`);
}

function writeSourceNotes(sessions) {
  for (const session of sessions) {
    write(path.join(VAULT_DIR, session.sourceNoteRel), `${frontmatter(session.shortTitle, [session.title], ["原始资料", "得到大脑", "课程总结"], {
      note_id: session.noteId,
      transcript: session.readableRel,
    })}# ${session.shortTitle}

- 得到大脑标题：${session.title}
- 授课时间：${session.createdAt || "未知"}
- 时长：${formatDuration(session.duration)}
- 可读转写：${obsidianLink(session.readableRel, `${session.shortTitle} 可读转写`)}

## 得到大脑智能总结

${session.sourceSummary}
`);
  }
}

function build() {
  if (!fs.existsSync(DB_PATH)) throw new Error(`Missing 得到大脑 database: ${DB_PATH}`);
  if (!fs.existsSync(TRANSCRIPT_ROOT)) throw new Error(`Missing transcript root: ${TRANSCRIPT_ROOT}`);

  const sessions = loadSessions();
  archiveExisting(VAULT_DIR);
  ensureDir(VAULT_DIR);
  ensureDir(CONCEPT_ROOT);
  ensureDir(QUESTION_ROOT);
  ensureDir(CLUSTER_ROOT);
  ensureDir(SOURCE_NOTE_ROOT);
  ensureDir(GRAPH_DEST_ROOT);

  write(path.join(VAULT_DIR, "入口.md"), renderEntry());
  write(path.join(VAULT_DIR, "README_导入说明.md"), renderReadme());
  write(path.join(VAULT_DIR, `知识库/${COURSE_SLUG}.md`), renderRootPage(sessions));
  write(path.join(THEME_ROOT, `${COURSE_SLUG}知识库.md`), renderRootPage(sessions));
  write(path.join(THEME_ROOT, "课程结构.md"), renderCourseStructure(sessions));
  write(path.join(THEME_ROOT, "全量知识点索引.md"), renderConceptIndex());
  write(path.join(THEME_ROOT, "问题库.md"), renderQuestionIndex());
  write(path.join(THEME_ROOT, "来源索引.md"), renderSourceIndex(sessions));
  write(path.join(THEME_ROOT, `${COURSE_SLUG}.canvas`), renderCanvas());

  for (const [cluster, description] of clusters) {
    write(path.join(CLUSTER_ROOT, `${sanitizeFileName(cluster)}.md`), renderClusterPage(cluster, description));
  }
  for (const item of concepts) {
    const rendered = renderConcept(item, sessions);
    write(path.join(VAULT_DIR, rendered.rel), rendered.content);
  }
  for (const item of questions) {
    const rendered = renderQuestion(item, sessions);
    write(path.join(VAULT_DIR, rendered.rel), rendered.content);
  }

  writeSourceNotes(sessions);
  copyTranscriptBundle(sessions);

  const graph = renderGraph(sessions);
  write(path.join(GRAPH_DEST_ROOT, "knowledge_graph.json"), `${JSON.stringify(graph, null, 2)}\n`);
  write(path.join(OUTPUT_ROOT, "knowledge_graph.json"), `${JSON.stringify(graph, null, 2)}\n`);
  write(path.join(OUTPUT_ROOT, "build_manifest.json"), `${JSON.stringify({
    generated_at: graph.generated_at,
    vault_dir: VAULT_DIR,
    sessions: sessions.length,
    concepts: concepts.length,
    questions: questions.length,
    clusters: clusters.length,
  }, null, 2)}\n`);

  console.log(`Built ${COURSE_TITLE}`);
  console.log(VAULT_DIR);
  console.log(`sessions=${sessions.length} concepts=${concepts.length} questions=${questions.length} clusters=${clusters.length}`);
}

build();
