#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const SOURCE_ROOT = path.join(ROOT, "outputs/elevenlabs/free-crystal-video-pdf-20260426");
const COLLECTIONS_ROOT = path.join(SOURCE_ROOT, "collections");
const THEME_DIR = path.join(ROOT, "主题/自由的晶体");
const ATOM_DIR = path.join(THEME_DIR, "知识点");
const RAW_DIR = path.join(ROOT, "原始资料/自由的晶体");
const OUTPUT_DIR = path.join(ROOT, "outputs/free_crystal_knowledge_network");
const COURSE_INDEX = "课程PDF/自由的晶体/索引.md";
const CASE_SCREENSHOT_DIR = "附件/自由的晶体案例截图";

const clusters = [
  ["底层认知与顾问思维", "解释自由的晶体体系里最底层的判断：PPT不是设计游戏，而是商业思考和顾问式表达的外化。"],
  ["问题定义与结构化表达", "把模糊问题变成可讨论、可论证、可交付的表达结构。"],
  ["单页构建与版式系统", "把观点、论据、模块、布局和视觉动线压缩到一页专业页面里。"],
  ["图表与数据表达", "把数据变成能支撑观点、引发讨论、驱动决策的图表。"],
  ["图示与模型表达", "把关系、流程、层级、比较和分解结构转成图示语言。"],
  ["文字配色与视觉规范", "用文字、颜色和基础视觉规范降低认知负荷，而不是制造装饰感。"],
  ["工具效率与实战流程", "把软件、快捷键、模板、资源和实战改稿变成稳定交付流程。"],
  ["知识迁移与学习系统", "把模型、案例、反馈和身体状态转成可复用的学习系统。"],
];

const rows = `
商业PPT|底层认知与顾问思维|以商业沟通和决策为目的的PPT，核心不是漂亮，而是让受众理解判断并采取行动。|商业目的;受众判断;观点表达;行动后果|工作型PPT,顾问式资料,受众决策,思维表达工具|商业PPT,PPT
工作型PPT|底层认知与顾问思维|在真实工作场景中承担汇报、说服、同步和决策功能的PPT。|工作任务;信息传达;决策场景;可交付结果|商业PPT,受众决策,20分钟工作流,实战优化|工作型PPT
顾问式资料|底层认知与顾问思维|以问题拆解、论证链条和专业交付标准组织的资料，而不是素材堆砌。|问题拆解;假设论证;结构化页面;专业交付|商业PPT,咨询风格PPT,观点驱动,单页构建逻辑|顾问式资料,商业顾问
受众决策|底层认知与顾问思维|页面最终要影响的是受众如何理解问题、权衡方案和做出选择。|受众;理解成本;判断依据;行动选择|商业PPT,页面目的,观点驱动,视觉动线|决策,受众
思维表达工具|底层认知与顾问思维|PPT是思维架构的可视化，不是文字、动画、配色或模板的拼装。|思维结构;表达载体;信息压缩;可视化呈现|商业PPT,观点驱动,单页信息结构,结构化表达|思维表达工具,思维架构
道法术|底层认知与顾问思维|把PPT能力分成原理原则、方法模型和操作技巧三层，避免只学工具动作。|道=原则;法=方法;术=技巧;层级判断|认知三层理论,原理层,结构层,工具效率与实战流程|道法术
认知三层理论|底层认知与顾问思维|用感知层、结构层、原理层拆解任何现象，逼迫自己从表面结果追到运转机制。|感知层;结构层;原理层;层间解释|感知层,结构层,原理层,解释力|认知三层理论
感知层|底层认知与顾问思维|可以直接看见、听见、感受到的结果层，例如页面样子、产品表现、财务结果。|可见现象;场景案例;结果呈现;外部感受|认知三层理论,结构层,改善思维,视觉降噪|感知层
结构层|底层认知与顾问思维|支撑结果的模型、机制、流程和范式，是从现象到原理之间的中间结构。|模型;范式;制度机制;组合方式|认知三层理论,原理层,迁移思维,框架思维的陷阱|结构层,认知层
原理层|底层认知与顾问思维|事物运转的最小规律和目标最短路径，是判断结构是否成立的底层依据。|目的;底层逻辑;最短路径;基本规律|认知三层理论,设计思维,道法术,解释力|原理层,第一性原理
改善思维|底层认知与顾问思维|从现状和理想状态的差距出发，找到修补路径和优化动作。|现状;理想状态;差距;改善动作|感知层,问题定义,实战优化,练习与反馈|改善思维,差距分析
迁移思维|底层认知与顾问思维|把一个领域的成熟范式抽象成本质，再迁移到另一个领域解决问题。|抽象本质;跨域类比;范式迁移;具象落地|结构层,知识复用,框架思维的陷阱,设计思维|迁移思维,迁移思考
设计思维|底层认知与顾问思维|从目标和原理重新设计方案，适合突破旧范式但成本高、效率不一定高。|目标定义;零基思考;原型;迭代|原理层,迁移思维,改善思维,没有标准答案的问题|设计思维,零基思考
解释力|底层认知与顾问思维|一个模型能否解释更多现象、预测更多变化、指导更多行动。|解释范围;因果链;预测能力;行动指导|认知三层理论,深度提问,问题定义,框架思维的陷阱|解释力
框架思维的陷阱|底层认知与顾问思维|把框架当答案会让人套模板而不思考，真正有用的是框架背后的问题定义和原理。|套用框架;忽略问题;失去解释力;伪结构化|结构层,问题定义,SCQA模型,迁移思维|框架思维,框架思维的陷阱
没有标准答案的问题|底层认知与顾问思维|复杂商业问题通常没有唯一答案，关键是找到可解释、可论证、可承担后果的路径。|复杂情境;多个可行解;判断标准;责任后果|问题定义,深度提问,受众决策,杠杆解|没有标准答案
被动技生存|知识迁移与学习系统|把能力设计成在压力和复杂环境下仍能自动触发的稳定动作。|默认动作;低消耗;环境压力;稳定输出|身体开关,快捷键系统,20分钟工作流,练习与反馈|被动技
变化模式|知识迁移与学习系统|观察改变不是看单点努力，而是看触发条件、反馈回路和持续机制。|起点;触发;反馈;稳定化|改善思维,练习与反馈,全局解,杠杆解|改变的模式,变化模式
二元对立思考|问题定义与结构化表达|通过对立面看清差异、边界和选择代价，但不能停留在非黑即白。|两个极端;差异边界;选择代价;超越二元|问题定义,比较图,多模块支撑,逻辑推导版式|二元对立
深度提问|问题定义与结构化表达|持续追问定义、原因、证据、代价和下一步，把表层问题推向可解决结构。|定义;原因;证据;代价;下一步|问题定义,解释力,SCQA模型,解决提出问题的人|深度提问
问题定义|问题定义与结构化表达|把“发生了什么”改写成“真正要解决什么、为谁解决、用什么标准判断”。|对象;目标;约束;评价标准|深度提问,没有标准答案的问题,受众决策,SCQA模型|问题定义,定义问题
解决提出问题的人|问题定义与结构化表达|很多项目不是只解决题面问题，还要解决提出问题者的真实焦虑、权责和沟通处境。|题面问题;提出者;真实动机;关系处境|受众决策,关系构建法则,深度提问,Executive Summary|解决问题≈解决提出问题的人
SCQA模型|问题定义与结构化表达|用情境、冲突、问题、答案建立表达入口，让受众知道为什么现在要听。|Situation;Complication;Question;Answer|问题定义,StoryLine故事线,Executive Summary,观点驱动|SCQA
积木法则|问题定义与结构化表达|把演示拆成可移动、可组合、可替换的论证模块，而不是线性堆稿。|模块;组合;替换;顺序|StoryLine故事线,单页信息结构,分论点,知识复用|积木法则
关系构建法则|问题定义与结构化表达|表达不是列点，而是在对象、原因、条件、结果之间建立可读关系。|对象关系;因果关系;条件关系;结果关系|逻辑推导版式,图示,比较图,层级图|关系构建法则,关系构建
全局解|问题定义与结构化表达|从系统整体优化问题，而不是只修补局部症状。|系统边界;整体目标;约束联动;副作用|杠杆解,问题定义,改善思维,受众决策|全局解
杠杆解|问题定义与结构化表达|找到能以小动作撬动大变化的关键节点，而不是平均用力。|关键节点;投入产出;连锁反应;优先级|全局解,标注重点,视觉动线,20分钟工作流|杠杆解
StoryLine故事线|问题定义与结构化表达|把全片组织成问题推进、判断递进和结论抵达的路径。|起点;冲突;递进;结论|SCQA模型,Executive Summary,故事板,大纲与页面联动|StoryLine,故事线
Executive Summary|问题定义与结构化表达|把全片最重要的判断和行动建议压缩成高层可快速决策的摘要。|核心判断;关键证据;行动建议;风险提示|StoryLine故事线,受众决策,结论先行,页面标题|Executive summary,摘要
故事板|问题定义与结构化表达|在正式制作前用页面草图安排故事线、证据顺序和页面角色。|页面顺序;草图;证据排布;角色分工|StoryLine故事线,大纲与页面联动,单页构建逻辑,积木法则|故事板
大纲与页面联动|问题定义与结构化表达|全片大纲决定每页承担的论证任务，每页结构反过来校验大纲是否成立。|大纲;页面角色;论证任务;反馈修正|StoryLine故事线,故事板,一页一观点,页面目的|大纲,页面结构
观点驱动|单页构建与版式系统|先定页面要表达的判断，再决定论据、结构和视觉呈现。|观点;假设;论据选择;呈现服务|结论先行,一页一观点,页面标题,论据|观点驱动
结论先行|单页构建与版式系统|先把结论放到受众最先看到的位置，再用内容逐层支撑。|结论;前置;支撑;验证|观点驱动,页面标题,Executive Summary,So What|结论先行
一页一观点|单页构建与版式系统|一页只承担一个核心判断，所有元素都围绕它服务。|一个判断;单页边界;支撑材料;删减无关|观点驱动,页面标题,分论点,页面目的|一页一观点
页面标题|单页构建与版式系统|页面标题不是栏目名，而是本页要让受众带走的结论、发现、洞察或建议。|结论;发现;洞察;建议|观点驱动,结论先行,So What,题图匹配|页面标题,标题
分论点|单页构建与版式系统|位于总观点之下的支撑性判断，用来把论据组织成可理解的层次。|支撑判断;逻辑分块;论证功能;层级关系|页面标题,论据,多模块支撑,单页信息结构|分论点
论据|单页构建与版式系统|支撑观点的事实、数据、案例或逻辑，不是越多越好，而是必须精准相关。|事实;数据;案例;逻辑|观点驱动,图表,分论点,专业名词与数据来源|论据
标注重点|单页构建与版式系统|用颜色、粗体、箭头或标签把受众视线引到观点需要的位置。|重点位置;视觉手段;标题呼应;视线引导|视觉动线,图表标注与视觉引导,杠杆解,题图匹配|标注重点,重点
So What|单页构建与版式系统|追问“所以呢”，逼迫页面从描述事实升级为有价值的判断。|事实;意义;判断;行动暗示|页面标题,观点驱动,受众决策,结论先行|so what,所以呢
单页信息结构|单页构建与版式系统|单页中标题、分论点、论据、来源、标注和版式之间的支撑关系。|标题;分论点;论据;来源;标注|观点驱动,单页构建逻辑,版式选择,页面目的|单页信息结构,页面结构
导航栏|单页构建与版式系统|告诉受众当前处在全片的哪个位置，降低迷路和焦虑。|当前位置;全片结构;进度感;方向感|StoryLine故事线,大纲与页面联动,单页信息结构,受众决策|导航栏
专业名词与数据来源|单页构建与版式系统|补足口径、定义和出处，让页面在专业场景里经得起追问。|名词定义;数据出处;口径说明;可信度|论据,细节规整,图表,受众决策|专业名词,数据来源,出处
页面目的|单页构建与版式系统|一页页面被保留下来的理由：它在全片里推进什么判断或动作。|页面角色;推进功能;受众动作;保留理由|一页一观点,大纲与页面联动,受众决策,单页信息结构|页面目的
单页构建逻辑|单页构建与版式系统|从观点到论据、可视化、标注、规整的单页生产顺序。|决定观点;收集论据;可视化;标注重点;细节规整|观点驱动,论据,标注重点,视觉降噪|单页构建逻辑,制作全流程
版式选择|单页构建与版式系统|版式由内容、思维深度、已有存量和交付标准共同决定，不由好看决定。|内容关系;思维层级;版式存量;交付标准|七大布局版式,表格化布局,视觉动线,专业高级感|版式选择,版式
七大布局版式|单页构建与版式系统|把大量商业PPT抽象成可复用的页面结构库，用于快速判断和构建页面。|单模块;多模块;对立;推导;时序;放大;表格|版式选择,单模块支撑,多模块支撑,逻辑推导版式|七大布局,七大版式
单模块支撑|单页构建与版式系统|用一整块图表、表格、图片或图示支撑一个页面观点。|一个支撑区;完整论据;整体阅读;观点上置|七大布局版式,图表,图示,页面标题|单模块支撑
多模块支撑|单页构建与版式系统|用多个并列、对立或递进模块共同支撑页面观点。|多个模块;共同支撑;关系清晰;不堆砌|七大布局版式,分论点,逻辑推导版式,二元对立思考|多模块支撑
逻辑推导版式|单页构建与版式系统|把因果、递进、现象到本质、整体到局部、过去到未来等关系做成可读布局。|因果;递进;现象本质;整体局部;时序|关系构建法则,视觉动线,七大布局版式,逻辑推导版式|逻辑推导,推导版式
表格化布局|单页构建与版式系统|把页面看成可安置信息的表格，使模块边界、行列关系和阅读顺序稳定。|行列;模块;边界;安置|网格化布局,版式选择,专业高级感,对齐|表格化布局
网格化布局|单页构建与版式系统|用隐形网格控制元素尺寸、位置和间距，减少随机摆放。|网格;尺寸;位置;间距|表格化布局,对齐,留白,视觉降噪|网格化布局
对齐|单页构建与版式系统|让元素在看不见的线和秩序上稳定，降低阅读摩擦。|边界线;基准线;模块关系;稳定感|网格化布局,留白,视觉降噪,商务审美|对齐
留白|单页构建与版式系统|用空白建立层次、分组和呼吸，而不是把页面填满。|区隔;层次;呼吸;重点保护|页面标题,视觉降噪,对齐,信息密度|留白
视觉动线|单页构建与版式系统|设计受众眼睛从哪里进入、经过哪里、最后停在哪里。|入口;路径;停留点;行动方向|标注重点,版式选择,受众决策,图表标注与视觉引导|视觉动线
专业高级感|单页构建与版式系统|专业感来自逻辑关系和版式融合，而不只是风格、配色和装饰。|逻辑关系;复合版式;规整之后的创新;隐形设计|高级感误区,兼融贯,商务审美,版式选择|专业高级,高级感
兼融贯|单页构建与版式系统|高级版式的三个特征：元素兼用、版式融合、模块贯通。|兼用;融合;贯通;智慧闪光|专业高级感,逻辑推导版式,表格化布局,视觉动线|兼融贯
模板奥义|单页构建与版式系统|模板不是换皮，而是一套可复用的信息安置和逻辑承载结构。|结构复用;版式约束;内容适配;交付效率|版式选择,表格化布局,知识复用,20分钟工作流|模板,模板奥义
杀手级页面|单页构建与版式系统|能以最短路径表达关键判断、承载足够证据并让受众一眼看懂的页面。|关键判断;证据密度;阅读路径;专业完成度|单页构建逻辑,专业高级感,观点驱动,视觉降噪|杀手级PPT,杀手级页面
高级感误区|单页构建与版式系统|把阴影、渐变、炫酷配色和复杂装饰误认为专业。|装饰感;风格崇拜;信息遮蔽;自我展示|专业高级感,商务审美,视觉降噪,PPT配色|高级感,看起来高级
视觉降噪|单页构建与版式系统|删掉不帮助理解和判断的视觉元素，让重点自然显现。|删冗余;保重点;低干扰;清晰层级|最少墨迹,留白,文字精简,标注重点|视觉降噪,噪音
图表|图表与数据表达|把数据结构化成可比较、可解释、可讨论的信息。|数据;结构化;关系;观点前提|论据,图表论点,题图匹配,数据故事|图表
题图匹配|图表与数据表达|图表内容、图表标题和页面观点必须互相呼应。|页面标题;图表标题;图形内容;一致性|页面标题,图表标题,图表论点,标注重点|题图匹配
最少墨迹|图表与数据表达|每个图表元素都必须有意义，重复和无效元素都应删除。|元素意义;去重复;去装饰;保留必要|视觉降噪,直观性,图表,文字精简|最少墨迹,笔墨
直观性|图表与数据表达|受众能迅速识别图表想让人看到的关系、趋势、异常或讨论点。|快速识别;关系;趋势;异常;讨论点|题图匹配,标注与视觉引导,坐标轴为王,数据故事|直观性,直观
坐标轴为王|图表与数据表达|横纵轴选择决定图表的解释视角，常比图表类型选择更重要。|横轴;纵轴;切入视角;解释方向|数据系列与类别,度量值与单位,图表类型选择,直观性|坐标轴为王,坐标轴
图表论点|图表与数据表达|图表最终要支持的判断，不等同于图表标题。|判断;观点;支撑关系;受众结论|图表标题,题图匹配,页面标题,数据故事|图表论点,论点
图表标题|图表与数据表达|描述图表在讲什么，通常说明对象、指标、时间或比较范围。|对象;指标;范围;描述|图表论点,题图匹配,页面标题,坐标轴为王|图表标题
数据系列与类别|图表与数据表达|决定数据按什么对象分组、比较和呈现，是图表视角的关键。|系列;类别;分组;比较对象|坐标轴为王,图表类型选择,数据故事,度量值与单位|数据系列,类别
度量值与单位|图表与数据表达|明确数值的起点、单位、量纲和刻度，避免误读。|单位;起点;刻度;量纲|坐标轴为王,数据系列与类别,图表标题,专业名词与数据来源|度量值,单位
标注与视觉引导|图表与数据表达|在图表中用标注指出关键变化、异常、对比和结论入口。|标注;异常点;对比点;视线入口|标注重点,直观性,题图匹配,视觉动线|标注,视觉引导
望文生图|图表与数据表达|根据文字命题反推应该用什么图形结构表达，而不是从图表模板出发。|文字命题;关系识别;图形选择;表达验证|图表类型选择,题图匹配,观点驱动,数据故事|望文生图,看文画图
图表类型选择|图表与数据表达|选择图表类型不是背规则，而是匹配比较、趋势、结构、构成和关系。|比较;趋势;结构;构成;关系|坐标轴为王,望文生图,数据系列与类别,图表|图表类型,用什么图
数据故事|图表与数据表达|从数据中提炼可讨论的变化、矛盾、异常和行动含义。|变化;矛盾;异常;含义|图表论点,直观性,受众决策,StoryLine故事线|数据故事
堆积柱状图|图表与数据表达|同时表达总量和构成的柱状图，关键在于让构成关系不遮蔽结论。|总量;构成;比较;层级|Think-cell,图表类型选择,数据系列与类别,最少墨迹|堆积柱状图
瀑布图|图表与数据表达|展示起点到终点之间各因素增减贡献的图表。|起点;增减项;贡献;终点|Think-cell,图表类型选择,数据故事,标注与视觉引导|瀑布图
折线图指数化|图表与数据表达|把变化趋势指数化处理，使不同基数的系列可以在同一视角下比较。|基准点;指数化;趋势;可比性|Think-cell,坐标轴为王,数据系列与类别,图表类型选择|指数化,折线图
气泡图变形|图表与数据表达|用气泡大小、位置和类别同时表达多维数据，并可根据目的做形态调整。|横轴;纵轴;面积;类别|Think-cell,数据系列与类别,图表类型选择,直观性|气泡图,气泡图变形
Think-cell|工具效率与实战流程|用于快速制作和调整商务图表的PPT插件，价值在于稳定效率而不是替代判断。|插件;图表效率;样式调整;商务交付|堆积柱状图,瀑布图,折线图指数化,图表修改|Think-cell,thinkcell,THINK-CELL
图示|图示与模型表达|把对象之间的关系、过程、层级、比较或循环转成视觉模型。|对象;关系;结构;视觉模型|关系构建法则,形状技巧,并列图,流程图|图示
形状技巧|图示与模型表达|用基础形状组合出稳定、干净、可复用的图示结构。|形状;组合;边界;复用|图示,并列图,比较图,流程图|形状技巧,PPT形状
并列图|图示与模型表达|表达多个对象处于同一层级、共同支撑一个观点。|同级对象;并排;共同支撑;差异说明|多模块支撑,分论点,图示,表格化布局|并列图
比较图|图示与模型表达|突出两个或多个对象之间的差异、优劣、前后或选择。|比较对象;维度;差异;判断|二元对立思考,比较图,多模块支撑,图示|比较图
阶梯图|图示与模型表达|表达阶段上升、能力进阶或层级递进。|阶段;递进;上升;门槛|层级图,逻辑推导版式,StoryLine故事线,图示|阶梯图
流程图|图示与模型表达|表达动作、节点、顺序和条件如何连接。|步骤;节点;顺序;条件|逻辑推导版式,大纲与页面联动,图示,20分钟工作流|流程图
循环图|图示与模型表达|表达反馈回路、迭代机制和持续发生的过程。|循环;反馈;迭代;闭环|变化模式,练习与反馈,图示,流程图|循环图
层级图|图示与模型表达|表达上位和下位、整体和部分、抽象和具体的关系。|上位;下位;整体;部分|认知三层理论,分论点,图示,阶梯图|层级图
矩阵图|图示与模型表达|用两个维度交叉定位对象，帮助比较策略位置和选择。|横轴;纵轴;象限;定位|坐标轴为王,比较图,图表类型选择,图示|矩阵图
韦恩图|图示与模型表达|表达集合之间的交集、差异和包含关系。|集合;交集;差集;包含|关系构建法则,比较图,图示,二元对立思考|韦恩图
因式分解图|图示与模型表达|把复杂问题拆成可组合、可追踪的因素结构。|拆分;因素;组合;追踪|问题定义,因式分解思维,全局解,图示|因式分解图,因式分解
因式分解思维|问题定义与结构化表达|把复杂问题拆到可操作的因素，再看因素之间如何相乘、相加或制约。|变量;拆解;关系;组合|因式分解图,问题定义,全局解,杠杆解|因式分解思维,文科生的因式分解
螺旋图|图示与模型表达|表达围绕中心不断推进、扩大或迭代的路径。|中心;旋转;推进;扩展|循环图,流程图,练习与反馈,图示|螺旋图
正态分布图|图示与模型表达|表达分布、集中趋势和尾部差异，适合讲概率和群体差异。|分布;均值;方差;尾部|图表类型选择,坐标轴为王,数据故事,图示|正态分布图
PPT配色|文字配色与视觉规范|为信息层级和品牌语境服务的颜色系统，不是装饰性调色。|品牌语境;信息层级;强调关系;一致性|减法配色,色彩功能,主题色,背景色与强调色|配色,PPT配色
减法配色|文字配色与视觉规范|减少颜色数量和装饰冲动，只保留帮助识别和强调的颜色。|少色;强调;统一;克制|PPT配色,色彩功能,视觉降噪,商务审美|减法配色,减法思维
色彩功能|文字配色与视觉规范|颜色承担分组、强调、状态、警示、品牌识别等功能。|分组;强调;状态;识别|PPT配色,主题色,背景色与强调色,标注重点|色彩功能,颜色
主题色|文字配色与视觉规范|整套页面中稳定出现的主导颜色，用于维持一致性和品牌感。|主导色;一致性;品牌感;重复出现|PPT配色,背景色与强调色,商务审美,色彩功能|主题色
背景色与强调色|文字配色与视觉规范|背景负责承托，强调色负责引导，二者不能争夺注意力。|背景;强调;对比;注意力|主题色,PPT配色,标注重点,视觉降噪|背景色,强调色
字体层级|文字配色与视觉规范|通过字号、粗细、颜色和位置建立阅读层级。|字号;字重;颜色;位置|页面标题,文字精简,短字块,视觉动线|字体层级,字体
断舍替|文字配色与视觉规范|把文字处理成删除、舍弃和替换三个动作，保留真正承载信息的表达。|删除;舍弃;替换;保留信息|文字精简,短字块,页面标题,视觉降噪|断舍替
文字精简|文字配色与视觉规范|用更少文字表达更明确的判断，减少受众阅读负担。|删冗余;改短句;保判断;降负荷|断舍替,短字块,So What,最少墨迹|文字精简
短字块|文字配色与视觉规范|把长句拆成短小可扫读的文字单元，适合页面视觉阅读。|短句;块状;扫读;停顿|文字精简,字体层级,页面标题,标注重点|短字块,字块
表格商务化|工具效率与实战流程|把默认表格调整为适合商业表达的清晰结构和视觉样式。|表头;线条;层级;强调|表格化布局,视觉降噪,对齐,商务审美|表格商务化,默认表格
快捷键系统|工具效率与实战流程|把高频操作变成低摩擦动作，释放思考资源给结构和判断。|高频动作;低摩擦;肌肉记忆;效率|被动技生存,20分钟工作流,身体开关,交付效率|快捷键
20分钟工作流|工具效率与实战流程|在有限时间内用固定步骤完成可交付页面，关键是顺序稳定和取舍明确。|限时;固定步骤;取舍;可交付|单页构建逻辑,快捷键系统,实战优化,模板奥义|二十分钟,20分钟
实战优化|工具效率与实战流程|基于真实页面进行诊断、重构和打磨，把原则落到交付物。|诊断;重构;打磨;验证|20分钟工作流,图表修改,经典商业PPT鉴赏,练习与反馈|实战优化,优化一页
咨询风格PPT|工具效率与实战流程|以顾问式思考、结构和视觉规范呈现的PPT风格，强调专业和决策沟通。|顾问思维;结构化;专业视觉;决策沟通|顾问式资料,商业PPT,版式选择,表格化布局|咨询风格PPT,咨询风格
部门级PPT|工具效率与实战流程|部门内部汇报和协同场景里的PPT，重点是清楚、可信、可执行。|内部受众;协同;可信信息;执行建议|工作型PPT,受众决策,实战优化,页面目的|部门级PPT
经典商业PPT鉴赏|工具效率与实战流程|通过拆解优秀页面识别结构、动线、证据和专业感来源。|样例;拆解;判断标准;迁移|专业高级感,练习与反馈,知识复用,版式选择|鉴赏,经典商业PPT
图表修改|工具效率与实战流程|对已有图表重新选择重点、坐标、标注和视觉层级，使其服务观点。|重点重选;坐标调整;标注补充;视觉简化|题图匹配,最少墨迹,标注与视觉引导,Think-cell|图表修改
PPT资源网站|工具效率与实战流程|提供素材、图标、模板或灵感的外部资源，但只能辅助不能替代判断。|素材;模板;灵感;取舍|模板奥义,知识复用,商务审美,视觉降噪|资源网站,PPT资源
AI制作PPT|工具效率与实战流程|用AI辅助资料收集、结构生成和页面初稿，但最终判断仍由人负责。|资料收集;结构初稿;页面辅助;人工判断|思维表达工具,观点驱动,模板奥义,知识复用|AI制作PPT,AI
知识复用|知识迁移与学习系统|把版式、模型、图表、表达句式和案例沉淀为可复用资产。|沉淀;索引;调用;迁移|迁移思维,模板奥义,积木法则,PPT资源网站|知识复用
练习与反馈|知识迁移与学习系统|通过反复改稿、对照优秀案例和获得反馈，把原则变成稳定技能。|练习;反馈;对照;内化|实战优化,经典商业PPT鉴赏,变化模式,身体开关|练习,反馈
身体开关|知识迁移与学习系统|为深度思考设计可触发的身体状态和环境动作，让认知进入工作模式。|身体动作;环境提示;进入状态;持续时间|被动技生存,快捷键系统,练习与反馈,变化模式|身体开关
商务审美|文字配色与视觉规范|服务可信、清晰和专业的审美，不以炫技为目标。|可信;清晰;克制;专业|专业高级感,PPT配色,高级感误区,视觉降噪|商务审美
信息密度|单页构建与版式系统|一页中信息量和可理解性之间的平衡，密度高不等于拥挤。|信息量;理解成本;层级;取舍|留白,单页信息结构,视觉降噪,文字精简|信息密度
交付效率|工具效率与实战流程|在质量要求下稳定产出页面的速度，来自流程、工具和复用资产。|时间;质量;流程;复用|20分钟工作流,快捷键系统,模板奥义,知识复用|交付效率,效率
结构化表达|问题定义与结构化表达|把想法按关系、层级和论证顺序组织，使受众能顺着结构理解。|关系;层级;顺序;论证|问题定义,StoryLine故事线,单页信息结构,图示|结构化表达
细节规整|单页构建与版式系统|在观点、论据和可视化确定后，统一口径、字体、箭头、来源和说明。|口径;字体;箭头;来源;一致性|专业名词与数据来源,视觉降噪,单页构建逻辑,商务审美|细节规整
`.trim();

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function sanitizeFileName(name) {
  return name.replace(/[\\/]/g, "／").replace(/:/g, "：").trim();
}

function rel(file) {
  return path.relative(ROOT, file);
}

function wikiConcept(title) {
  return `[[主题/自由的晶体/知识点/${sanitizeFileName(title)}|${title}]]`;
}

function wikiCluster(name) {
  return `[[主题/自由的晶体/${sanitizeFileName(name)}|${name}]]`;
}

function caseImageRel(concept) {
  return `${CASE_SCREENSHOT_DIR}/${sanitizeFileName(concept.title)}.jpg`;
}

function walk(dir, predicate, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full, predicate, out);
    else if (!predicate || predicate(full)) out.push(full);
  }
  return out;
}

function parseConcepts() {
  return rows.split("\n").map((line) => {
    const [title, cluster, definition, atoms, related, queries] = line.split("|");
    return {
      title: title.trim(),
      fileName: sanitizeFileName(title.trim()),
      cluster: cluster.trim(),
      definition: definition.trim(),
      atoms: atoms.split(";").map((x) => x.trim()).filter(Boolean),
      related: related.split(",").map((x) => x.trim()).filter(Boolean),
      queries: (queries || title).split(",").map((x) => x.trim()).filter(Boolean),
    };
  });
}

function parseTranscript(file) {
  const collection = path.basename(path.dirname(path.dirname(file))).replace(/^\d+-\d+-/, "");
  const base = path.basename(file, ".txt");
  const title = base.replace(/^\d+-\d+-BV[^-]+-/, "");
  const text = fs.readFileSync(file, "utf8");
  const pdf = path.join(path.dirname(path.dirname(file)), "pdfs", `${base}.pdf`);
  const segmented = file.replace(/\.txt$/, ".segmented.md");
  return { file, pdf, segmented, relPath: rel(file), pdfRel: rel(pdf), segmentedRel: rel(segmented), collection, title, text };
}

function normalizeForMatch(value) {
  return value
    .toLowerCase()
    .replace(/[\s"'“”‘’「」『』【】（）()《》<>_\-—#＃：:，,。.!！?？、/\\|·≈=+~`[\]{}]/g, "");
}

function sourceCandidates(concept, transcripts) {
  const weightedTerms = [
    ...concept.queries.map((term) => [term, 14]),
    [concept.title, 14],
    ...concept.atoms.slice(0, 2).map((term) => [term, term.length <= 2 ? 1 : 2]),
  ].filter(([term]) => term.length >= 2);
  const seenTerms = new Set();
  const terms = weightedTerms.filter(([term]) => {
    const normalized = normalizeForMatch(term);
    if (!normalized || seenTerms.has(normalized)) return false;
    seenTerms.add(normalized);
    return true;
  }).map(([term, weight]) => ({ term, normalized: normalizeForMatch(term), weight }));
  const scored = transcripts.map((item) => {
    let score = 0;
    const normalizedTitle = normalizeForMatch(item.title);
    const normalizedText = normalizeForMatch(item.text);
    for (const { term, normalized, weight } of terms) {
      if (item.title.includes(term)) score += weight * 8;
      if (normalizedTitle.includes(normalized)) score += weight * 10;
      const rawHits = item.text.split(term).length - 1;
      const normalizedHits = normalizedText.split(normalized).length - 1;
      score += Math.min(rawHits + normalizedHits, 8) * weight;
    }
    if (item.collection.includes(concept.cluster.replace(/与.*$/, ""))) score += 1;
    return { ...item, score };
  }).filter((item) => item.score > 0);

  scored.sort((a, b) => b.score - a.score || a.relPath.localeCompare(b.relPath, "zh-Hans-CN"));
  if (scored.length >= 3) return scored.slice(0, 6);

  const fallbackRules = [
    ["底层认知与顾问思维", ["100个顾问式思维锦囊", "PPT思维篇"]],
    ["问题定义与结构化表达", ["100个顾问式思维锦囊", "PPT故事线篇", "PPT思维篇"]],
    ["单页构建与版式系统", ["PPT思维篇", "PPT版式篇", "PPT实战篇"]],
    ["图表与数据表达", ["PPT图表篇", "think-cell篇", "PPT实战篇"]],
    ["图示与模型表达", ["PPT图示篇", "PPT技巧篇"]],
    ["文字配色与视觉规范", ["PPT颜色篇", "PPT文字篇"]],
    ["工具效率与实战流程", ["PPT实战篇", "PPT技巧篇", "think-cell篇", "PPT资源"]],
    ["知识迁移与学习系统", ["100个顾问式思维锦囊", "PPT实战篇"]],
  ];
  const fallbackCollections = fallbackRules.find(([cluster]) => cluster === concept.cluster)?.[1] || [];
  const fallback = transcripts
    .filter((item) => fallbackCollections.some((name) => item.collection.includes(name)))
    .slice(0, 6);
  return [...scored, ...fallback].slice(0, 6);
}

function caseObservation(concept) {
  const atoms = concept.atoms.slice(0, 3).join("、");
  const shared = `观察截图中 ${atoms} 如何支撑“${concept.title}”，不要只看页面是否好看。`;
  const byCluster = {
    底层认知与顾问思维: `看截图里的页面或讲解是否把 PPT 当成商业判断工具，而不是只展示形式效果。重点观察 ${atoms} 如何影响受众判断。`,
    问题定义与结构化表达: `看截图如何把问题、关系、顺序或论证路径显性化，判断“${concept.title}”是否让表达更可讨论。`,
    单页构建与版式系统: `看截图里的标题、模块、论据、版式和动线如何共同支撑“${concept.title}”，不要只看局部排版。`,
    图表与数据表达: `看截图中的图表标题、坐标、标注、颜色和数据关系是否共同服务图表论点。`,
    图示与模型表达: `看截图如何用形状、层级、流程、矩阵或关系图表达“${concept.title}”，重点判断关系是否更清楚。`,
    文字配色与视觉规范: `看截图中的文字层级、颜色数量、背景和强调关系是否降低阅读负担，而不是制造装饰感。`,
    工具效率与实战流程: `看截图中的操作、模板或流程如何提高交付稳定性，重点观察它能否复用到真实工作页。`,
    知识迁移与学习系统: `看截图里的案例、练习或反馈机制如何把“${concept.title}”从看懂变成可复用能力。`,
  };
  return byCluster[concept.cluster] || shared;
}

function caseSupportBlock(concept, sources) {
  const primary = sources[0];
  const sourceLine = primary
    ? `- 选图说明：截图由 \`scripts/extract_free_crystal_case_screenshots.py\` 按知识点标题、定义、最小要素和画面有效性，从候选 PDF 中匹配；实际 PDF、页码和评分见 \`outputs/free_crystal_knowledge_network/case_screenshots.json\`。\n- 候选 PDF：\`${primary.pdfRel}\`\n- 候选分段：\`${primary.segmentedRel}\``
    : "- 选图说明：待补充课程来源。";
  return `## 案例截图支撑\n\n![[${caseImageRel(concept)}]]\n\n${sourceLine}\n- 观察点：${caseObservation(concept)}\n`;
}

function noteForConcept(concept, sources, conceptTitles) {
  const validRelated = concept.related.filter((x) => x !== concept.title && conceptTitles.has(x));
  const backlinks = [];
  for (const title of validRelated) {
    backlinks.push(`- ${wikiConcept(title)}`);
  }
  const sourceLines = sources.map((source) => {
    return `- ${source.collection}｜${source.title}\n  - PDF：\`${source.pdfRel}\`\n  - 转写：\`${source.relPath}\`\n  - 分段：\`${source.segmentedRel}\``;
  });
  return `---\ntags:\n  - 自由的晶体\n  - 知识点\n  - ${concept.cluster}\ncluster: ${concept.cluster}\nsource: 自由的晶体 ElevenLabs 转写\n---\n\n# ${concept.title}\n\n上级：[[主题/自由的晶体/自由的晶体知识网络|自由的晶体知识网络]]  \n分区：${wikiCluster(concept.cluster)}\n\n## 精确定义\n\n${concept.definition}\n\n## 最小要素\n\n${concept.atoms.map((atom) => `- ${atom}`).join("\n")}\n\n## 判断边界\n\n- 如果一个页面或表达没有服务清晰判断，它最多只是形式好看，不算真正掌握了“${concept.title}”。\n- 如果这个概念无法被用于选择、删减、排序或验证，它还停留在口号层，需要继续下拆到可执行动作。\n\n## 关系\n\n${backlinks.join("\n")}\n\n${caseSupportBlock(concept, sources)}\n## 来源线索\n\n${sourceLines.join("\n")}\n\n相关课程入口：[[课程PDF/自由的晶体/索引|自由的晶体课程 PDF 索引]]\n`;
}

function clusterPage(clusterName, description, concepts) {
  const lines = concepts.map((concept) => `- ${wikiConcept(concept.title)}：${concept.definition}`);
  return `---\ntags:\n  - 自由的晶体\n  - 主题\n---\n\n# ${clusterName}\n\n上级：[[主题/自由的晶体/自由的晶体知识网络|自由的晶体知识网络]]\n\n${description}\n\n## 知识点\n\n${lines.join("\n")}\n`;
}

function networkIndex(concepts) {
  const byCluster = Map.groupBy(concepts, (concept) => concept.cluster);
  const sections = Array.from(byCluster.entries()).map(([clusterName, items]) => {
    return `## ${clusterName}\n\n${items.map((concept) => `- ${wikiConcept(concept.title)}：${concept.definition}`).join("\n")}`;
  });

  return `---\ntags:\n  - 自由的晶体\n  - 知识网络\n---\n\n# 自由的晶体知识网络\n\n这是一张从自由的晶体 15 个合集、101 个视频的 ElevenLabs 转写中整理出来的 Obsidian 知识网络。它不是课程目录，而是把课程中的认知压缩成可互相引用的原子知识点。\n\n## 怎么看\n\n- 想看全局结构：打开本页的 Local Graph，或打开 [[主题/自由的晶体/自由的晶体知识网络.canvas|Canvas 图谱]]。\n- 想按主题学习：从下方八个分区进入。\n- 想追溯来源：每个原子笔记底部都有转写路径和 [[课程PDF/自由的晶体/索引|PDF 索引]]。\n- 想把商业 PPT 方法和罗耀版式机制对齐：打开 [[主题/自由的晶体/罗耀S89交叉索引|罗耀 S89 与自由的晶体交叉索引]]。\n\n## 八个分区\n\n${clusters.map(([name, description]) => `- ${wikiCluster(name)}：${description}`).join("\n")}\n\n## 关键关系图\n\n\`\`\`mermaid\ngraph TD\n  A[商业PPT] --> B[观点驱动]\n  B --> C[页面标题]\n  C --> D[分论点]\n  D --> E[论据]\n  E --> F[图表]\n  E --> G[图示]\n  B --> H[版式选择]\n  H --> I[七大布局版式]\n  I --> J[表格化布局]\n  F --> K[题图匹配]\n  F --> L[最少墨迹]\n  F --> M[坐标轴为王]\n  G --> N[关系构建法则]\n  A --> O[受众决策]\n  O --> P[Executive Summary]\n  P --> Q[StoryLine故事线]\n  Q --> R[SCQA模型]\n\`\`\`\n\n${sections.join("\n\n")}\n`;
}

function sourceIndex(transcripts) {
  const byCollection = Map.groupBy(transcripts, (item) => item.collection);
  const sections = Array.from(byCollection.entries()).map(([collection, items]) => {
    const lines = items.map((item, index) => `| ${index + 1} | ${item.title} | \`${item.relPath}\` |`);
    return `### ${collection}\n\n| # | 视频 | 转写 |\n|---:|---|---|\n${lines.join("\n")}`;
  });
  return `# 自由的晶体转写来源索引\n\n来源权威目录：\`${rel(SOURCE_ROOT)}\`\n\n本索引用于支撑 [[主题/自由的晶体/自由的晶体知识网络|自由的晶体知识网络]]。原始转写不在这里重写，只记录可追溯路径。\n\n${sections.join("\n\n")}\n`;
}

function projectPage(concepts) {
  return `---\ntags:\n  - 项目\n  - 自由的晶体\ncreated: 2026-04-26\n---\n\n# 自由的晶体知识网络\n\n状态：已生成第一版原子知识网络，已接入罗耀 S89 交叉索引，并为每个知识点补充案例截图支撑。\n\n## 入口\n\n- 主题总入口：[[主题/自由的晶体/自由的晶体知识网络|自由的晶体知识网络]]\n- 交叉索引：[[主题/自由的晶体/罗耀S89交叉索引|罗耀 S89 与自由的晶体交叉索引]]\n- 案例截图目录：\`${CASE_SCREENSHOT_DIR}/\`\n- Canvas：[[主题/自由的晶体/自由的晶体知识网络.canvas|自由的晶体知识网络 Canvas]]\n- 来源索引：[[原始资料/自由的晶体/转写来源索引|自由的晶体转写来源索引]]\n- PDF 入口：[[课程PDF/自由的晶体/索引|自由的晶体课程 PDF 索引]]\n\n## 当前规模\n\n- 合集：15\n- 视频：101\n- 原子知识点：${concepts.length}\n- 分区：${clusters.length}\n- 交叉索引主题：14\n- 案例截图：${concepts.length}\n\n## 后续可由 Codex 处理\n\n- 对重点知识点继续补充第二、第三张截图，形成正反案例组。\n- 按你最关心的方向继续深挖，比如“商业 PPT 底层认知”“图表体系”“版式体系”“顾问式思维锦囊”。\n- 对每个原子笔记补充更细的案例页和练习页。\n`;
}

function canvas(concepts) {
  const nodes = [];
  const edges = [];
  nodes.push({
    id: "center",
    type: "file",
    file: "主题/自由的晶体/自由的晶体知识网络.md",
    x: 0,
    y: 0,
    width: 420,
    height: 260,
  });
  clusters.forEach(([name], idx) => {
    const angle = (Math.PI * 2 * idx) / clusters.length;
    const x = Math.round(Math.cos(angle) * 760);
    const y = Math.round(Math.sin(angle) * 480);
    const id = `cluster-${idx + 1}`;
    nodes.push({
      id,
      type: "file",
      file: `主题/自由的晶体/${sanitizeFileName(name)}.md`,
      x,
      y,
      width: 360,
      height: 220,
    });
    edges.push({
      id: `edge-center-${idx + 1}`,
      fromNode: "center",
      fromSide: "right",
      toNode: id,
      toSide: "left",
    });
  });
  const keyTitles = [
    "商业PPT",
    "观点驱动",
    "认知三层理论",
    "StoryLine故事线",
    "版式选择",
    "题图匹配",
    "图示",
    "PPT配色",
    "20分钟工作流",
  ];
  keyTitles.forEach((title, idx) => {
    const id = `key-${idx + 1}`;
    nodes.push({
      id,
      type: "file",
      file: `主题/自由的晶体/知识点/${sanitizeFileName(title)}.md`,
      x: -1000 + (idx % 3) * 500,
      y: 760 + Math.floor(idx / 3) * 240,
      width: 320,
      height: 180,
    });
    edges.push({
      id: `edge-key-${idx + 1}`,
      fromNode: "center",
      fromSide: "bottom",
      toNode: id,
      toSide: "top",
    });
  });
  return JSON.stringify({ nodes, edges }, null, 2);
}

function writeJson(concepts, transcripts) {
  const data = {
    generated_at: new Date().toISOString(),
    source_root: rel(SOURCE_ROOT),
    concept_count: concepts.length,
    transcript_count: transcripts.length,
    clusters: clusters.map(([name, description]) => ({ name, description })),
    concepts: concepts.map((concept) => ({
      title: concept.title,
      cluster: concept.cluster,
      definition: concept.definition,
      atoms: concept.atoms,
      related: concept.related,
      file: `主题/自由的晶体/知识点/${concept.fileName}.md`,
    })),
  };
  fs.writeFileSync(path.join(OUTPUT_DIR, "knowledge_graph.json"), JSON.stringify(data, null, 2), "utf8");
}

function main() {
  ensureDir(THEME_DIR);
  ensureDir(ATOM_DIR);
  ensureDir(RAW_DIR);
  ensureDir(OUTPUT_DIR);

  const concepts = parseConcepts();
  const conceptTitles = new Set(concepts.map((concept) => concept.title));
  const transcripts = walk(COLLECTIONS_ROOT, (file) => file.endsWith(".txt")).sort().map(parseTranscript);

  for (const concept of concepts) {
    const sources = sourceCandidates(concept, transcripts);
    const target = path.join(ATOM_DIR, `${concept.fileName}.md`);
    fs.writeFileSync(target, noteForConcept(concept, sources, conceptTitles), "utf8");
  }

  for (const [clusterName, description] of clusters) {
    const items = concepts.filter((concept) => concept.cluster === clusterName);
    fs.writeFileSync(path.join(THEME_DIR, `${sanitizeFileName(clusterName)}.md`), clusterPage(clusterName, description, items), "utf8");
  }

  fs.writeFileSync(path.join(THEME_DIR, "自由的晶体知识网络.md"), networkIndex(concepts), "utf8");
  fs.writeFileSync(path.join(THEME_DIR, "自由的晶体知识网络.canvas"), canvas(concepts), "utf8");
  fs.writeFileSync(path.join(RAW_DIR, "转写来源索引.md"), sourceIndex(transcripts), "utf8");
  fs.writeFileSync(path.join(ROOT, "项目/自由的晶体知识网络.md"), projectPage(concepts), "utf8");
  writeJson(concepts, transcripts);

  console.log(`Generated ${concepts.length} concept notes.`);
  console.log(`Indexed ${transcripts.length} transcripts.`);
  console.log(`Theme entry: ${path.join(THEME_DIR, "自由的晶体知识网络.md")}`);
  console.log(`Graph data: ${path.join(OUTPUT_DIR, "knowledge_graph.json")}`);
}

main();
