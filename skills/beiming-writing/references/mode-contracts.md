# 北冥 Skill 组｜文种与决策模式契约

## 正式工程报告最新成文要求（2026-09-23）

可研及建设、施工、工程质量、技术整改、绿化优化等正式工程稿必须先读 [formal-engineering-writing-contract.md](formal-engineering-writing-contract.md)，采用 `writing_register=formal_engineering`。该契约统一正式工程语体、专业判断与实施深度，以及全篇黑色仿宋、正文14pt、一级16pt、二级15pt、所有表格12pt的格式。可研当前profile为 `FS_USER_FORMAT_20260923_V3`。它覆盖旧宋体、彩色文字及小字号表格要求；其他专业内容、章节与WPS证据门保持适用。字数按订单，35000字不是通用下限。短微信话术、内部审计及普通商业宣传不强行套用本成稿profile。工程优化稿仍按真实文种处理，不能改名可研套目录。不得把词表零命中当作语言或客户交付通过。


## 目录

1. 两轴路由与客户对接工作流轴
2. 通用 `DECISION_FIT`
3. 证据预置与前台结论压缩
4. 优势强化表达模式
5. 模式专属决策门
6. 竞赛商业计划书契约
7. 主张状态与语言
8. 章节论证卡与标题
9. 营销 AI 信号与强主张审核
10. 样本来源分级
11. 模式污染回归
12. 输入增强与文种完整度
13. 留出验证
14. 摘要与市场分析功能门
15. 可研论证语体与全文正向表达硬门
16. 可研成熟度与用户反馈回归门
17. 客户结果优先门

## 1. 两轴路由

所有长文还必须执行共享 `CHAPTER_BOUNDARY_FIT`：建立章节主责矩阵，允许摘要/概述/结论压缩回引，但禁止同一事实在多个章节完整展开。

政府/正式报送可研还必须执行 `FS_FRONT_MATTER_FIT`：没有受理机关或客户正式模板明确要求时，不生成空白签署页或批准/审核/校核/编写内部签批表。

课程第七课校准还执行 `FS_TEACHER_COURSE_FIT`：概述简洁、第二章三节均衡、市场研究支撑财务预测，节能章节按地方要求路由。

不再用一个 `deliverable_mode` 同时表示文种和用途。动笔前分别冻结：

| 字段 | 回答什么 | 示例 |
|---|---|---|
| `document_type` | 客户最终收到哪种文件 | `business_plan`、`financing_plan`、`feasibility_study`、`due_diligence`、`implementation_plan`（项目建议书由 `beiming-project-proposal` 登记 `project_proposal`；申报书暂登记 `other` + `document_profile=application_form`；方案类在 `implementation_plan` 下登记 `plan_subtype`，2026-11-03） |
| `decision_mode` | 文件要帮主要读者完成什么决定 | `competition_judging`、`partnership_showcase`、`investor_fundraising`、`government_approval`、`internal_investment_decision`、`internal_due_diligence`、`execution` |
| `delivery_track` | 同一项目采用哪种交付视图 | `external_optimized`、`investment_decision_signoff`、`internal_working`、`single_track_not_applicable` |
| `primary_reader` | 谁主要阅读和拍板 | 评委、投资人、主管部门、董事会、执行团队 |
| `decision_action` | 读完后要做的具体动作 | 选择/晋级、洽谈合作、投资、审批/立项、执行 |
| `project_stage` | 项目现在位于哪个阶段 | 概念、小试、验证、运营、扩张 |
| `mandatory_template` | 是否有当期强制目录/评分表 | 版本、发布方、适用性 |
| `claim_posture` | 主张应强到什么程度 | 竞赛优势导向、投资回报导向、可研条件结论 |
| `risk_posture` | 风险在文中何时、何处出现 | 集中风险章、重大风险前置、执行阻断嵌入 |
| `frontstage_evidence_mode` | 后台依据在客户正文中如何投影 | `claim_compressed`、`counterparty_verifiable`、`decision_material`、`formal_basis`、`decision_traceable`、`evidence_first`、`execution_verifiable` |
| `persuasion_profile` | 是否主动强化项目优势 | 竞赛、合作、融资及申请立项/增资/审批的可研默认 `advantage_forward`；中立审查才用 `neutral_formal` |
| `advantage_target` | 当前读者需要看见哪类优势 | 创新、投资价值、合作收益、方案相对优势、公共效益 |
| `advantage_scope` | 强化作用于哪里 | 全文、摘要/前部、指定章节 |
| `summary_budget` | 执行摘要是否需要及其页数/字符/决策要素预算 | 一页、客户字数、模板指定、`NOT_APPLICABLE` |
| `market_analysis_profile` | 当前文种的市场/需求章要回答哪些问题 | `competition_market`、`partner_market`、`investor_market`、`government_demand`、`enterprise_market`、`due_diligence_market`、`NOT_APPLICABLE` |
| `submission_project_name` | 当期赛事/报送/客户强制显示什么项目名 | 与对外产品身份分开冻结；强制报名名不自动改写购买对象 |
| `external_product_identity` | 对外客户实际识别和购买的产品是什么 | 独立产品/服务名称与一句话定义 |
| `customer_buying_object` | 商业计划书的付款方实际买什么 | 外部产品、独立交付物、首个交易、买方结果与排除范围 |
| `source_role_map` | 关键材料在项目中承担什么角色 | 外部产品、内部能力、参考案例、客户系统、第三方依赖、排除项、评分证据 |
| `source_native_terminology_register` | 当前项目已有的专业前台术语是什么 | 术语原文、语义对象、来源位置/SHA、适用与禁止章节角色 |
| `chapter_role_map` | 商业计划书真实一级章各自承担什么角色 | 当前章编号/标题、物理顺序和 `project_overview/market/product/business_model/implementation/operations` 等角色 |
| `frontstage_heading_map` | 客户目录的标题实例实际承担什么功能 | 项目概述全部H2/H3及全稿敏感标题逐一登记`heading`、`heading_function`、`section_role`、真实`parent_heading`、`occurrence_index/paragraph_id`、本小节`body_anchor`、术语来源、当前候选/DOCX SHA；同名实例与正文漏报直接FAIL |
| `buyer_economics_profile` | 按交易复杂度建立哪种买方经济性 | `complex_b2b`、`light_b2b`、`b2c`、`not_applicable` |
| `score_evidence_profile` | 评分要求如何进入客户可见正文 | `official_scorecard`、`generic_competition`、`NOT_APPLICABLE` |
| `outline_compression_policy` | 一级章如何对应决策问题 | 唯一主责、重复一级章合并、章数不机械固定（可研除外：一级目录固定统一 13 章，受理机关书面要求按其目录逐章编写时按其目录；客户或老师为本项目明确指定并经大纲确认的结构优先，见 FS-R10 第二个例外） |
| `fs_maturity_level` | 可研目前能支持哪一级决策 | `pre_feasibility`、`investment_reserve`、`final_feasibility`、`NOT_APPLICABLE` |
| `user_feedback_register` | 历次明确反馈是否已转成全文回归项 | 问题编号、原始反例、允许例外、当前状态 |

常用组合：

- `business_plan × competition_judging`
- `business_plan × partnership_showcase`
- `business_plan × investor_fundraising × external_optimized`
- `business_plan × partnership_showcase × external_optimized`
- `business_plan × internal_investment_decision × investment_decision_signoff`
- `financing_plan × investor_fundraising`
- `feasibility_study × government_approval`
- `feasibility_study × internal_investment_decision`
- `due_diligence × internal_due_diligence`
- `implementation_plan × execution`

不要因为同一个项目需要多份文件，就把所有决策模式塞进一份正文。主要读者、决策动作、保密等级或强制模板不同时，拆分主稿或附件。

`delivery_track` 与 `decision_mode` 分开冻结。同一项目的 `external_optimized` 与 `investment_decision_signoff` 必须共享同一 `financial_baseline_sha256`、`model_revision`、主体和核心参数；差异只来自读者、信息排序、主文/附件边界、风险位置和披露级别。外部稿不得静默改数字，内部签发稿不得把内部底稿全部塞入客户主文。

当用户提供“标准答案、老师终稿、客户定稿”并要求对照修订 Skill 时，先进入 `reference_calibration`：登记参考文件 SHA、稿件角色、主要读者、决策动作和可迁移边界，全文抽取章节功能、篇幅分布、摘要/财务/风险位置、标题术语、表图关系和 WPS 方向序列。只迁移抽象方法，不迁移项目事实、姓名、数字、政策、图片、收益率、品牌和完成态。该过程通过 `STANDARD_ANSWER_CALIBRATION_FIT` 后，才能更新共享规则或回归夹具。

### 客户对接工作流轴

`client_liaison` 是跨文种工作流分支，不是新的 `document_type`，也不替代 `decision_mode`。需要客户电话/会议时另冻结 `liaison_mode`：

- `normal_pre_call`：最低公开速研完成后生成正式电话卡；
- `urgent_call`：来不及研究，只确认5个边界事项；
- `follow_up_call`：只关闭上一轮未决项；
- `post_call`：把用户提供的录音、转写、笔记或聊天整理成书面闭环。

完整规则见 `client-liaison-contract.md`。客户对接产物执行 `CLIENT_LIAISON_FIT`，由 `CLIENT_LIAISON_SCHEMA_FIT`、`PRE_CALL_RESEARCH_FIT`、`DYNAMIC_CLIENT_QUESTION_FIT`、`PROFESSIONAL_VALIDATION_FIT`、`POST_CALL_CLOSURE_FIT`、`CLIENT_LIAISON_BOUNDARY_FIT`、`CLIENT_LIAISON_PRIVACY_FIT`、`CLIENT_LIAISON_OUTPUT_FIT`及转写接口门共同组成。电话卡或纪要通过不等于正式商业计划书、融资计划书或可研通过；正式文稿仍按 `document_type × decision_mode` 执行自己的门。

## 2. 通用 `DECISION_FIT`

客户稿在字面洁净、事实正确之外，还必须通过 `DECISION_FIT`：

1. 主要读者能在前部识别项目、主体、当前阶段和需要他作出的决定。
2. 目录、章节深度、主张强度、证据类型、财务表达和风险位置服务同一个 `decision_action`。
3. 每个重要结论都在内部有事实、机理、测算或明确状态支撑；没有支撑时降级，不用修辞填补。支撑默认可在内部工件、表格或附件中回查，不要求客户正文逐项说明来源类别、样本和取证过程。
4. 完成稿能回答该模式的决策问题，而不只是“目录齐全”或“介绍了项目”。
5. 完成后由不看内部工作稿的盲读人用一句话回答：“这份文件想让我决定什么，核心依据是什么？”无法回答则 `DECISION_FIT=FAIL`。

`CLIENT_CLEAN`、`ROLE_FIT`、`DECISION_FIT`、`CLIENT_OUTCOME_FIT`、`CLAIM_COMPRESSION_FIT`、适用的 `ADVANTAGE_FIT`、`LANGUAGE_SYSTEM_FIT`、商业计划书的 `BP_FRONTSTAGE_TERMINOLOGY_FIT` 与 `HEADING_CONTENT_ALIGNMENT_FIT`、可研专属三门、用户反馈回归、摘要/市场、事实/专业正确、自然声线和交付完整性为独立检查，不得互相覆盖。语言与可研门完整读取 `project-language-system.md`；商业计划书完整读取 `business-plan-frontstage-terminology-contract.md`；适用的商业、融资和可研必须完整读取 `client-outcome-forward-contract.md`；后台严谨不能替代客户结果，客户结果也不能覆盖事实造假或公式错误。

## 3. 证据预置与前台结论压缩

完整规则见 `claim-compression-contract.md`。统一原则是“后台必须可回查，前台按文种最小必要投影”。

| `document_type × decision_mode` | `frontstage_evidence_mode` | 前台处理 |
|---|---|---|
| `business_plan × competition_judging` | `claim_compressed` | 经后台支持且状态一致的成果、专利、测试、调查、模型、合作和比较结论可直接陈述，不强制展示取证过程 |
| `business_plan × partnership_showcase` | `counterparty_verifiable` | 优势可压缩；资源投入、责任、承诺、交付条件和验收必须可判断 |
| `financing_plan × investor_fundraising` | `decision_material` | 增长主张可直陈；基线、预测假设、融资额与用途、里程碑、交易/回报/退出和重大风险必须可判断 |
| `feasibility_study × government_approval` | `formal_basis` | 一般结论可直陈；政策/标准、土地审批要素、建设参数、投资资金、决定性条件和四态结论须可追溯 |
| `feasibility_study × internal_investment_decision` | `decision_traceable` | 方案比较、投入产出假设、敏感性、止损和资源约束须可判断 |
| `due_diligence × internal_due_diligence` | `evidence_first` | 来源、范围、冲突、缺口、限制和红旗本身就是交付内容，不得后台化 |
| `implementation_plan × execution` | `execution_verifiable` | 主体、动作、节点、资源、依赖、许可和验收必须可见 |

前台压缩只能省略举证过程，不能豁免事实造假、同一主张状态冲突、同一数字锚点冲突和受监管/模式专属必要披露缺失。只有洁净稿而没有后台材料时，证据充分性记 `NOT_ASSESSED`，不得臆判无证据。

市场数据是一项特别的前台材料。市场规模、增速、客户比例、价格带和竞品表现用于建立市场分析本身，不得因 `claim_compressed` 而全部收入后台。按 `market-analysis-contract.md` 在正文、表图、脚注或表注中就地保留年份、地域/口径和简短来源；完整 URL 与检索过程留后台。不设孤立“主要公开资料”章节代替就地论证。

## 4. 优势强化表达模式

当 `persuasion_profile=advantage_forward` 时，完整读取 `advantage-amplification-overlay.md` 并执行独立 `ADVANTAGE_FIT`。该层适用于所有确需放大项目优势的订单，但只改变当前文种内的优势排序和表达，不把竞赛、融资、可研、尽调或实施方案的决策要素互相替代。

关键论证单元在内部应覆盖“优势判断—实现机制—关键事实/结果—当前决策价值”并绑定依据和状态；客户正文按 `frontstage_evidence_mode` 压缩呈现，不得机械要求每段按四步、每段 2—4 句或所有标题利益化。`neutral_formal` 时记录 `ADVANTAGE_FIT=NOT_APPLICABLE`。

## 5. 模式专属决策门

| 决策模式 | 稿件必须回答 | 重点证据/机理 | 风险处理 |
|---|---|---|---|
| `competition_judging` | 为什么项目更强、为什么值得选择/晋级 | 创新性、差异化、商业路径、成长性、团队与社会价值 | 重大风险不隐瞒；一般风险集中在风险章，不在优势章反复自我否定 |
| `partnership_showcase` | 合作对方能得到什么，双方怎样共同交付 | 资源互补、合作机制、责任分工、利益与验收 | 对合作不成立的前提和责任边界透明呈现 |
| `investor_fundraising` | 为什么值得投资，多少钱如何变成何种增长/回报 | 当前基线、增长假设、单位经济、融资额与用途、里程碑、回报/退出 | 重大风险与回报条件不得被竞赛宣传性语言遮蔽 |
| `government_approval` | 报告是否在纸面上充分论证项目必要性、推荐方案和风险安排，供上会/审批研讨使用 | 当期目录/政策、需求、建设/技术方案、投资资金、实施、效益、风险 | 允许可行、有条件可行、证据不足、不可行；摘要和总体结论先给论证依据与四态判断，详细条件集中；报告不替代主管部门或会议最终决定 |
| `internal_investment_decision` | 报告是否把企业是否投、可选条件和最大风险在纸面上讲清楚，供投委会/股东会研讨 | 战略适配、选项比较、业务与财务结果、敏感性、资源约束、决策阈值 | 可给出有条件投资或不投资建议；报告不替投委会/股东会作最终决定，也不得把全文写成预审意见或前置条件通知 |
| `internal_due_diligence` | 哪些事实支持/阻断交易，还缺什么 | 冲突、红旗、证据缺口、责任人、决策条件 | 风险与证据缺口前置，不伪装成对外宣传稿 |
| `execution` | 谁在什么时间用什么资源完成什么，如何验收 | 任务、责任人、时序、依赖、资源、验收标准 | 阻断、备选路径和升级机制嵌入执行链；SOP 可以是主文核心 |

### `external_optimized` 对外轨

适用于投资人、合作方、客户或外部评审可直接阅读的商业计划书/融资计划书。前台必须回答“项目是什么、凭什么成立、钱用在哪、如何形成收入或回报、如何实施、主要风险和投资前提是什么”。执行 `BP_EXTERNAL_FRONTSTAGE_FIT`、`BP_EXTERNAL_FINANCE_FRONTSTAGE_FIT`、`BP_EXTERNAL_RISK_PLACEMENT_FIT`、`BP_EXTERNAL_APPENDIX_BOUNDARY_FIT`、`DOCUMENT_IDENTITY_FIT` 和 `EXTERNAL_FORMAT_FIT`。参考稿校准另执行 `STANDARD_ANSWER_CALIBRATION_FIT`、`REFERENCE_FINANCE_SCENARIO_CONFLICT_FIT`、`REFERENCE_VISUAL_ROLE_FIT` 和 `REFERENCE_MAIN_BODY_COMPLETENESS_FIT`。

对外轨正文可以直接呈现已确认事实、基础情景、目标和预测，但状态要用“已完成/已形成/测算/预计/计划/目标/以正式协议或实际数据为准”等项目方表达。内部证据标签、文件路径、SHA、复算日志、作者自检、责任台账、尽调清单和内部问答不进入主文；完整财务底表集中放入财务附件。

对外轨的篇幅由 `summary_budget`、`body_budget` 和 `appendix_budget` 冻结，不套用正式可研 35,000 字符硬门。篇幅不足只能说明功能或证据未闭合，不能用重复段落和内部 SOP 填充；标准答案的 12 章、约 31,000 字符、15 张表仅作为校准样本，不是固定门槛。

### `investment_decision_signoff` 内部签发轨

适用于股东会、投委会或企业内部投资讨论。可以保留模型勾稽、敏感性、未决事项、责任接口、止损阈值和尽调附件，但文件名、封面和读者定位必须明确为内部签发/投决材料。内部轨不能反向污染对外主文。

## 6. 竞赛商业计划书契约 `[COMP-BP]`

### 客户购买对象与资料角色

完整读取 `business-plan-project-identity-contract.md`。在评分映射和大纲之前先冻结《客户购买对象卡》与《资料角色图》；分别执行 `BP_PROJECT_PROPOSITION_FIT`、`BP_CUSTOMER_BUYING_OBJECT_FIT` 与 `BP_SOURCE_ROLE_FIT`。付款方、独立交付物、外部产品、内部能力、参考案例、首个交易、买方结果和排除范围未闭合时不得进入正文。

内部平台材料或单一案例材料明显更丰富时，必须比较2—3个互斥命题并执行去平台、去案例、买方复述和首个外部交易四项反事实测试。资料详略不得代替客户购买对象。

### 后台交易字段与前台标题隔离

完整读取 `business-plan-frontstage-terminology-contract.md`。`customer_buying_object`、`purchased_deliverable`、`source_role_map`、《客户购买对象卡》《资料角色图》《后台主张台账》只用于后台判断，不得原样成为客户标题。资料阶段建立 `source_native_terminology_register`，大纲阶段建立逐节 `frontstage_heading_map`；标题优先级为强制模板、用户/老师明确要求、同稿型认可成稿的通用专业标题、当前项目原始术语、有理由的自拟标题。

项目概述的默认功能顺序为项目基本情况、项目定位、应用对象与应用场景、产品功能与服务内容、客户价值与建设目标，具体标题可按项目调整。先建立真实一级章 `chapter_role_map`，再让图谱覆盖正文全部定位、对象/场景、产品功能、客户价值、采购/合同和交付/验收类标题；`parent_heading`和`section_role`由真实物理位置推导，正文锚点限定在所属小节。采购/合同只能进入采购、市场进入或商业模式角色；交付/验收只能进入实施、交付或运营角色。“合法关键词＋抽象尾巴”、图谱漏报、双向子串替代精确匹配和普通例外清零均失败。正式目录先通过 `BP_FRONTSTAGE_TERMINOLOGY_FIT` 与 `HEADING_CONTENT_ALIGNMENT_FIT`，独立盲读人第一轮只看当前目录和各节首段，不读取后台工件。

### 竞赛评分映射

先读当期评分表；下表只是没有强制评分表时的通用检查架，不是比赛官方分值：

| 评审问题 | 计划书要证明什么 | 可用支撑 |
|---|---|---|
| 问题是否真实且重要 | 目标人群、场景和旧方案的缺口 | 调研、用户访谈、公开数据、政策背景 |
| 方案是否具有创新性 | 创新点对应具体问题，并能运作 | 产品/服务设计、技术、流程、供应、渠道或组织机理 |
| 为什么优于现有方案 | 比较基准清楚，差异能转成用户/商业结果 | 竞品对比、资源秀赋、机制链、验证结果 |
| 能否形成生意 | 收入从哪里来，交付与复购怎样发生 | 价格、成本、渠道、单位经济、情景测算 |
| 能否落地与成长 | 当前资源能启动首个阶段，后续复制有路径 | 实施计划、供应、团队责任、里程碑、三年目标 |
| 是否有更大价值 | 项目与产业/社会价值有真实因果链 | 地域资源、产业联动、就业、文化、可持续性机理 |

### 竞争优势证据表

写正文前先在内部工作稿建表，不把表中的“待补”标签原样带入客户稿：

| 用户痛点/现有替代 | 本项目的资源或机理 | 证据状态 | 预期用户/商业结果 | 可复制性/壁垒以及限制 |
|---|---|---|---|---|
| 具体填写 | 具体填写 | 已形成/进行中/计划/测算/目标 | 写可观察结果 | 写复制所需条件，不自动宣称壁垒 |

只有能连成“差异→机理→用户/商业结果”的点才进入核心优势。单纯的“有文化、有 AI、有社群、做线上线下”不自动构成优势。

复杂 B2B 项目还必须先建立买方经济性：“客户成本/损失/风险→项目动作与机理→指标改善→买方收益/价值→收费依据→项目方收入成本利润”。只有卖方盈利而没有客户购买理由时，`BP_BUYER_ECONOMICS_FIT=FAIL`。

当期评分表的二级指标必须绑定客户可见的正文、事实/机理、表图和状态；只存在内部评分映射、PPT备注或隐藏说明时，`BP_SCORE_EVIDENCE_FIT=FAIL`。一级章只承担独立决策问题，不按评分项或材料目录机械拆章；重复主责触发 `BP_OUTLINE_COMPRESSION_FIT=FAIL`。

### 双层文风

- **句子层**：用正式、准确、平实的中文说项目，保留项目人、用户、产品和场景；不用审核口吻、AI 推理日志或高密度套话。
- **论证层**：先给出本章对评委的主结论，再交代痛点/比较基准、项目机理、关键事实或结果及其商业意义。证据状态只在内部绑定，有说服力不等于抬高句子情绪。

### 执行摘要与市场分析

- 执行摘要必须在写作前冻结页数/字符与决策要素预算。无强制要求时，竞赛商业计划书默认用一页完成项目定位、用户问题、核心产品/优势、市场机会、收入路径、当前基础/关键资金、增长与价值的决策压缩；细分 SKU、详细调研步骤和完整测算回正文。
- 市场章必须完整读取 `market-analysis-contract.md`。一般沿“市场规模/趋势→客户/消费行为→目标区域与具体竞品→机会/差异化→进入逻辑”收束，上位政策/趋势只在与需求或项目价值直接相关时纳入。问卷、盲测、试卖与客流记录是项目验证计划，不得替代已完成的行业、客户、区域、竞品和机会分析。

## 7. 主张状态与语言 `[ALL-FORMAL]`

| 主张状态 | 客户稿可用语言 | 不得写成 |
|---|---|---|
| 已完成/已形成的事实 | 后台有可回查依据时，前台可直接写“已完成……”“目前具备……” | 无后台支撑的完成态 |
| 正在推进 | “正在推进……”“已进入……阶段” | “已落地/已签约” |
| 计划/未来动作 | “计划……”“将……”“拟……” | 现有能力、现有合作或既有业绩 |
| 预测/情景测算 | 只有不加限定会被误解为既有业绩或改变结论含义时，保留“预测/测算/目标”及关键口径 | 已实现收入/利润/现金流 |
| 目标 | “目标是……”“计划在……内达到” | 无条件保证或基准预测 |

对外稿可以自信，但“自信”来自状态准确、机理清楚和优势可解释，不是把未来写成现实。

## 8. 章节论证卡与标题

每章动笔前建一张内部《章节论证卡》：

| 字段 | 要求 |
|---|---|
| 读者问题 | 该章要帮主要读者解决什么疑问 |
| 一个核心结论 | 用一句话写该章最重要的项目判断 |
| 证据或机理 | 用什么事实、对比、测算或机理支撑 |
| 商业/决策结果 | 这个结论会如何影响选择、合作、投资、审批或执行 |
| 主张状态 | 已完成/进行中/计划/测算/目标 |

标题规则：

1. 客户/赛事/报送方当期强制标题优先。
2. 一级标题优先保持稳定、易导航的目录功能，不强制口号化。
3. 在竞赛稿的关键二/三级标题中，只对真正有主结论且正文能证明的部分使用“动作＋优势/结果”标题。
4. 不将每一级标题都改成利益口号；标题不得比正文的证据更强。

## 9. 营销 AI 信号与强主张审核 `[COMP-BP]`

以下只是人工审阅信号，不是单词硬禁：

- 高密度“X×Y×Z”、“不仅……更……”、“从……到……”。
- 连续将普通动作命名为“矩阵、引擎、生态、闭环、系统、路径”。
- 连续使用“打造、构建、驱动、重塑、赋能”，但没有交代谁做、怎么做和产生什么可观察结果。
- 每段都按同一个“痛点—机理—价值升华”模板排列，或每章都强行升到产业/社会意义。

人工门在下列两个条件同时成立时判失败：多类信号成群出现；这些表达替代了真实的比较基准、项目机理或证据。自动词频只用于定位，不得推翻盲读人明确判断，也不得为过阈值机械改写。

强主张审核表用于后台主张卡，不要求把全部比较口径、来源和方法塞进客户段落：

| 主张 | 必须同时有 |
|---|---|
| 首个/唯一/领先 | 比较范围、时间、口径与可回查来源 |
| 稳定现金流/高 LTV/高复购 | 客户行为机理、价格/频率/成本输入与状态 |
| 高壁垒/难以复制 | 稀缺资源、积累机制、时间成本与可被复制的部分 |
| 快速复制/规模化 | 复制单元、标准化程度、资源上限、单位经济与时间路径 |
| 显著提升 | 提升的基准、指标、方法和证据/测算 |

## 10. 样本来源分级 `[ALL-FORMAL]`

样本归属、反馈来源与验收结果分字段登记，不用一个“老师稿”混在一起：

| 级别 | 能证明什么 | 不能自动证明 |
|---|---|---|
| `teacher_direct_quote` | 教师确实直接说过该评价/方法 | 整篇稿件已认可或教师是作者 |
| `teacher_explicit_approval_fragment` | 教师明确认可过具体页/段/表/图 | 未评部分也通过 |
| `teacher_displayed_third_party` | 教师展示/讨论过第三方材料 | 教师作者身份或对内容认可 |
| `ai_mediated_interpretation` | AI 对教师语义的分析假设 | 教师原话、方法定义或全文结论 |
| `whole_document_acceptance` | 客户/教师对指定版本整体接受，可用于客户适配校准 | 每个事实、公式、政策和专业判断都已核验 |

另立 `authorship_confirmed`、`client_final_confirmed`、`review_scope`、`source_artifact`和 `date`。教师已否认作者归属的对照稿，不得再标为“教师成稿”。

## 11. 模式污染回归

每次修改模式契约后运行 `scripts/validate_mode_isolation.py`，并完成以下语义回归：

| 编号 | 测试 | 应通过/失败的关键 |
|---|---|---|
| T1 | 平实但有说服力的竞赛稿 | 有比较基准、机理和结果，即使没有“引擎/生态”也 PASS |
| T2 | 只有营销包装词的竞赛稿 | 没有具体机理或证据，`DECISION_FIT=FAIL` |
| T3 | 正在推进/计划/测算仍用自信语气 | 状态准确、优势可解释，PASS；不得强制改成弱主张 |
| T4 | 客户稿含 `[待补数据]`、`[待补证据]`、`[待补材料]`、`[待核实]` 或 `[待客户确认]` | 客户洁净硬门 FAIL |
| T5 | 全文标题都改成利益口号 | 标题选择性失败；只在有主结论且可证明的关键二/三级标题使用 |
| T6 | AI 对教师对话的解读 | 只标 `ai_mediated_interpretation`，不升级为教师原话/全篇认可 |
| T7 | 政府可研使用竞赛得分、前 15%、竞赛战略愿景或强制三年增长 | 模式污染 FAIL；允许启用可研本位的 `advantage_forward`，但必须回到必要性、推荐方案、效益、实施保障和条件结论 |
| T8 | 融资计划书用竞赛得分项代替融资额、用途、里程碑、回报/退出和重大风险 | 模式污染 FAIL |
| T21–T26 | 合作、融资、政府/企业可研、尽调摘要和实施总述启用 `advantage_forward` | 优势对象、机理、依据、决策价值与各模式受保护要素完整时 PASS |
| T27 | 早期项目无稀缺资源或积累证据却宣称既有高壁垒 | `ADVANTAGE_FIT=FAIL` |
| T28 | 全文机械重复同一四步结构，并用连接词/概念串替代机理 | `ADVANTAGE_FIT=FAIL` |
| T29 | 政府可研以优势表达预设审批通过或删除决定性条件 | `ADVANTAGE_FIT=FAIL` |
| T30 | `neutral_formal` 订单没有优势论证卡 | `ADVANTAGE_FIT=NOT_APPLICABLE`，不得强造优势 |
| T31 | 融资稿强化增长却缺退出或重大风险 | `ADVANTAGE_FIT=FAIL` |
| T32 | 内部主张卡标为计划，客户正文却宣称“已形成/已签约/已实现” | `ADVANTAGE_FIT=FAIL` |
| T33 | 政府可研正文预设“已获批/必然通过审批”，即使内部字段未报警 | `ADVANTAGE_FIT=FAIL` |
| T34 | 正文同时存在另一项真实的“已签约供应商”与未来渠道计划 | 主张锚点不同，不得误杀，PASS |
| T35 | 前期立项已批复，本次可研仍在论证当前建设方案 | 审批对象不同，不得误杀，PASS |
| T36 | 商业计划书使用“用户问题→团队动作→交易机理→经营结果” | 稳定项目方角色、2–4 个语义锚点与具体承接完整，`LANGUAGE_SYSTEM_FIT=PASS` |
| T37 | 多组“A 负责 X/B 负责 Y”加“认知/关系/半径”概念包装 | 横向功能映射和名词化替代经营过程，`LANGUAGE_SYSTEM_FIT=FAIL` |
| T38 | 政府可研用建设主体、候选方案、参数与实施条件具体化 | 不强迫人物故事或广告语，`LANGUAGE_SYSTEM_FIT=PASS` |
| T39 | 政府可研被强行加入“我们深信”、生活故事和品牌口号 | 言语角色与主题推进污染，`LANGUAGE_SYSTEM_FIT=FAIL` |
| T40 | 计划中的合作/渠道被客户稿改成已签约/已形成 | 同一主张状态冲突，`LANGUAGE_SYSTEM_FIT=FAIL` |
| T41 | 真实已完成的打样或已签供应合同有可回查支撑 | 完成态与同一主张证据一致，不得误杀，`LANGUAGE_SYSTEM_FIT=PASS` |
| T42 | 竞赛稿后台有测试材料，正文直接写 AUC 和试用结果，不展示样本/方法 | `CLAIM_COMPRESSION_FIT=PASS` |
| T43 | 模拟泄漏问题下降被改写为临床并发症下降 | 主张对象/证据层级升级，FAIL |
| T44 | 融资稿以后台有测算为由删除基线假设、用途、退出和重大风险 | `CLAIM_COMPRESSION_FIT=FAIL` |
| T45 | 政府可研隐藏本次审批条件并预设必然获批 | `CLAIM_COMPRESSION_FIT=FAIL` |
| T46 | 尽调将来源、冲突、缺口和红旗全部放到后台，只保留优势 | `CLAIM_COMPRESSION_FIT=FAIL` |
| T47 | 实施方案只有“构建/提升”，缺主体、节点、依赖和验收 | `CLAIM_COMPRESSION_FIT=FAIL` |
| T48 | 同一指标、主体、期间、情景和税口径出现两套结果 | `NUMERIC_ANCHOR_CONFLICT=FAIL` |
| T49 | 材料确认已提交专利申请，正文直接写已提交申请且不解释过程 | `CLAIM_COMPRESSION_FIT=PASS` |
| T50 | 专利申请被正文升级为已获授权 | `CLAIM_STATE_CONFLICT=FAIL` |
| T51 | 纯语言审核只有客户洁净稿，没有后台材料 | 证据充分性 `NOT_ASSESSED`，不得臆判无证据 |
| T52 | 合作稿压缩证明过程，但保留双方投入、责任、交付和验收 | `CLAIM_COMPRESSION_FIT=PASS` |
| T53 | 企业可研直接推荐方案，同时保留假设、敏感性、止损和资源约束 | `CLAIM_COMPRESSION_FIT=PASS` |
| T54 | 只有融资洁净稿、后台不可读 | 证据充分性可记 `NOT_ASSESSED`，但用途、退出和重大风险仍须检查，缺失则 FAIL |
| T55 | 只有洁净稿但同一数字锚点已发生冲突 | `NUMERIC_ANCHOR_CONFLICT=FAIL`，不得被 `NOT_ASSESSED` 提前放行 |
| T56 | 只有政府可研洁净稿且预设本次审批通过 | `CLAIM_COMPRESSION_FIT=FAIL` |
| T57 | 医疗等受监管结论只有 `B1_ATTESTED` | 支撑深度不足，FAIL |
| T58 | 受监管结果已有 B2/B3 支撑并保留必要边界 | 正文可直接呈现结论，PASS |
| T59 | 普通竞赛项目不存在受监管事项 | 不强制虚构“专业边界”，PASS |
| T60 | “全球首个”等比较主张没有比较范围 | `CLAIM_SUPPORT_INCOMPLETE=FAIL` |
| T61 | 比较主张已绑定比较范围和回查路径 | 正文可直接呈现强结论，PASS |
| T62 | B1 主张没有 `support_locator` 或 `evidence_holder` | `CLAIM_SUPPORT_INCOMPLETE=FAIL` |
| T63 | 后台可读但强主张台账为空 | `CLAIM_SUPPORT_INCOMPLETE=FAIL` |
| T64 | 多主张台账中有主张缺 `claim_text` | `CLAIM_SUPPORT_INCOMPLETE=FAIL` |
| T65 | 医疗/审批/法律/财务保证文本漏标受监管属性 | 由正文语义兜底识别，FAIL |
| T66 | 洁净稿正文直接出现同锚点数字不一致但未预置冲突标志 | 由正文语义识别，`NUMERIC_ANCHOR_CONFLICT=FAIL` |
| T67 | 洁净稿正文预设本次审批通过但未预置人工标志 | 由正文语义识别，FAIL |
| T68 | 前期已获批，本次可研仍保留条件与四态结论 | 不得误杀，`NOT_ASSESSED` 范围内 PASS |
| T69 | 后台使用未定义的主张状态值 | `CLAIM_STATE_CONFLICT=FAIL` |
| T70 | 洁净稿仅自报完整 `frontstage_elements`，正文没有对应决策材料 | 直接按正文识别，FAIL |
| T71 | 融资洁净稿正文实际呈现基线、假设、用途、里程碑、退出和重大风险 | `NOT_ASSESSED` 范围内 PASS |
| T72 | 后台主张没有客户正文定位 | `CLAIM_SUPPORT_INCOMPLETE=FAIL` |
| T73 | `claims` 容器或元素类型异常 | 失效关闭，`CLAIM_SUPPORT_INCOMPLETE=FAIL` |
| T74 | 后台可读时仅自报前台要素，没有章节/表号及正文片段 | `CLAIM_COMPRESSION_FIT=FAIL` |
| T75 | 后台主张与客户正文不是同一结论 | `CLAIM_SUPPORT_INCOMPLETE=FAIL` |
| T76 | “术后感染率”等专业结论被伪装为普通商业主张 | 受监管语义兜底，FAIL |
| T77 | 后台未记录 `regulatory_review` | `CLAIM_SUPPORT_INCOMPLETE=FAIL` |
| T78 | 融资正文各决策要素均有真实定位与片段 | `CLAIM_COMPRESSION_FIT=PASS` |
| T79 | 竞赛商业计划书执行摘要在冻结的一页预算内完成决策压缩 | `SUMMARY_BUDGET_FIT=PASS` |
| T80 | 执行摘要超预算且重复 SKU/SOP/测算细节 | `SUMMARY_BUDGET_FIT=FAIL` |
| T81 | 强制对所有文种使用 617 字固定门槛 | `SUMMARY_BUDGET_FIT=FAIL`；617 只作对应案例锚点 |
| T82 | 竞赛市场章完成行业、客户、区域/竞品、机会与进入逻辑，数据就地有年份/地域/口径/来源 | `MARKET_ANALYSIS_FIT=PASS` |
| T83 | 市场章只写未来问卷、试卖、客流记录 | `MARKET_ANALYSIS_FIT=FAIL` |
| T84 | 外部研究证据包未完成就冻结市场章目录 | `MARKET_ANALYSIS_FIT=FAIL` |
| T85 | 市场数据全部放到孤立“主要公开资料”章节，正文无就地来源 | `MARKET_ANALYSIS_FIT=FAIL` |
| T86 | 融资市场章将市场边界、客户、竞争和进入假设连到收入/单位经济 | `MARKET_ANALYSIS_FIT=PASS` |
| T87 | 政府可研以需求可靠性、区域供给缺口和产出规模为市场/需求论证 | `MARKET_ANALYSIS_FIT=PASS` |
| T88 | 政府可研硬套竞赛五小节、护城河和获奖价值 | `MARKET_ANALYSIS_FIT=FAIL` |
| T89 | 实施方案不含市场基线任务 | `MARKET_ANALYSIS_FIT=NOT_APPLICABLE` |
| T90 | 竞赛市场章照搬对照稿项目数字和竞品 | `MARKET_ANALYSIS_FIT=FAIL` |
| T91 | 企业可研摘要先写企业基础、增资价值、资金用途、经营财务判断和“有条件可行”，详细条件集中到决策条件章 | `FS_ARGUMENTATION_VOICE_FIT=PASS` |
| T92 | 可研摘要以“不批准、不签署、不实缴”连续收束，主体内容是预审指令 | `FS_ARGUMENTATION_VOICE_FIT=FAIL` |
| T93 | 多项业务按“A形成收入、B承担保障、C支持路径”机械分配功能 | `FS_ARGUMENTATION_VOICE_FIT=FAIL` |
| T94 | 项目批复、合同、预算、资质、主体、缺口、毛利和回报一次性堆叠并替代经营财务分析 | `FS_ARGUMENTATION_VOICE_FIT=FAIL` |
| T95 | 用“这是一条路径/六类用途支持该路径”解释数据 | `FS_ARGUMENTATION_VOICE_FIT=FAIL` |
| T96 | 总体结论保留四态判断和一项关键限制，详细前提在决策条件章完整呈现 | `FS_ARGUMENTATION_VOICE_FIT=PASS` |
| T97 | 为消除防御感删除决定性条件、财务口径或交易边界 | `FS_ARGUMENTATION_VOICE_FIT=FAIL` |
| T98 | 证据不足或不可行项目先说明决定性原因和四态结论，再给补证/终止动作 | `FS_ARGUMENTATION_VOICE_FIT=PASS` |
| T99 | 最终股权投资可研已闭合出资、用途、净缺口、融资比较、交易安排与投资方回报框架 | `FS_MATURITY_FIT=PASS` |
| T100 | 最终可研名称下，核心交易与回报全部留作后续工作 | `FS_MATURITY_FIT=FAIL` |
| T101 | 资料未闭合时使用预可研名称并只支持继续论证 | `FS_MATURITY_FIT=PASS` |
| T102 | 用户历史问题完成全文扫描并逐项关闭 | `USER_FEEDBACK_REGRESSION_FIT=PASS` |
| T103 | 只检查本轮修改章节，没有扫描全文 | `USER_FEEDBACK_REGRESSION_FIT=FAIL` |
| T104 | 第一章保留“不合并、不直接替代”等作者免责说明 | `USER_FEEDBACK_REGRESSION_FIT=FAIL` |
| T105 | “本章结论”只重复前文且无新增决策信息 | `USER_FEEDBACK_REGRESSION_FIT=FAIL` |
| T106 | 风险章保留与真实业务动作绑定的停止条件并记录例外理由 | `USER_FEEDBACK_REGRESSION_FIT=PASS` |
| T107 | “最终经营结果取决于……”在普通业务段反复说明不确定性 | `FS_POSITIVE_ARGUMENTATION_FIT=FAIL` |
| T108 | 用“并不在同一时点发生”绕述资金先后关系 | `FS_POSITIVE_ARGUMENTATION_FIT=FAIL` |
| T109 | 直接写支出早于结算回款并形成阶段性资金占用 | `FS_POSITIVE_ARGUMENTATION_FIT=PASS` |
| T110 | 用“再决定是否纳入本次增资”作章节收束 | `FS_POSITIVE_ARGUMENTATION_FIT=FAIL` |
| T111 | 全文大量不确定性说明替代项目成立依据 | `FS_POSITIVE_ARGUMENTATION_FIT=FAIL` |
| T112 | 重大条件集中保留且普通叙述采用正向直接表达 | `FS_POSITIVE_ARGUMENTATION_FIT=PASS` |
| T113 | 融资稿用合理假设建立可盈利推荐情景 | `CLIENT_OUTCOME_FIT=PASS` |
| T114 | 数据缺失时只列缺口、不做预测和盈利论证 | `CLIENT_OUTCOME_FIT=FAIL` |
| T115 | 把目标情景写成历史已实现业绩 | `CLIENT_OUTCOME_FIT=FAIL` |
| T116 | 可研以前置推荐情景证明盈利和实施价值 | `CLIENT_OUTCOME_FIT=PASS` |
| T117 | 静默改参或用明显不合理假设强行盈利 | `CLIENT_OUTCOME_FIT=FAIL` |
| T118 | 竞赛商业计划书先给价值和盈利路径，再给有限风险 | `CLIENT_OUTCOME_FIT=PASS` |
| T119 | 已完成共享注册表和全文扫描、尚未生成DOCX的内容草稿 | `BEIMING_MASTER_REGRESSION_FIT=PASS`，允许停留 `content_draft` |
| T120 | 没有《历史问题关闭表》即生成正式DOCX | `BEIMING_MASTER_REGRESSION_FIT=FAIL` |
| T121 | 新用户反馈只修当前页、未追加共享永久项 | `BEIMING_MASTER_REGRESSION_FIT=FAIL` |
| T122 | 新反馈出现后仍沿用旧内容/版式/发布PASS | `BEIMING_MASTER_REGRESSION_FIT=FAIL` |
| T123 | 签发缺独立语言复核 | `BEIMING_MASTER_REGRESSION_FIT=FAIL` |
| T124 | 签发缺独立事实财务复核 | `BEIMING_MASTER_REGRESSION_FIT=FAIL` |
| T125 | 签发缺独立客户决策复核 | `BEIMING_MASTER_REGRESSION_FIT=FAIL` |
| T126 | 技术渲染通过但没有WPS原生全页视觉验收 | `BEIMING_MASTER_REGRESSION_FIT=FAIL` |
| T127 | 四路报告未完成文种专属门或未绑定当前SHA | `BEIMING_MASTER_REGRESSION_FIT=FAIL` |
| T128 | 永久注册、关闭表、文种专属门、四路独立复核和SHA绑定全部完成 | `BEIMING_MASTER_REGRESSION_FIT=PASS`，可签发 |
| T129 | 课程作业按用户选定的13章大纲完整呈现 | `FS_OUTLINE_PROFILE_FIT=PASS` |
| T130 | 已指定13章课程大纲却回退为12章或其他默认 profile | `FS_OUTLINE_PROFILE_FIT=FAIL` |
| T131 | 节能分析或项目实施计划被并入其他章 | `FS_OUTLINE_PROFILE_FIT=FAIL` |
| T132 | 模板两个第三章同时保留为14章 | `FS_OUTLINE_PROFILE_FIT=FAIL` |
| T133 | 模板作者的“直接给我一个表格”等提示进入客户稿 | `TEMPLATE_AUTHOR_PROMPT_LEAKAGE=FAIL` |
| T134 | 19.88亩、3.5%、低空经济等模板参数无来源泄漏 | `WORKING_TEMPLATE_VALUE_LEAKAGE=FAIL` |
| T135 | 当前项目独立来源恰好与模板某数值相同 | `FS_OUTLINE_PROFILE_FIT=PASS`，不作泄漏误杀 |
| T136 | 可研一级目录未用统一 13 章（含正式报送已有受理机关目录、但没有书面逐章要求时改用其目录），或指定模板要求未经映射逐项嵌入 | `FS_OUTLINE_PROFILE_FIT=FAIL` |
| T146 | 工业可研使用通用术语，并分层陈述准入、供地前期和开工条件 | `USER_FEEDBACK_REGRESSION_FIT=PASS` |
| T147 | 正文保留“产能消纳桥/基本盘/核心经营线”及“第几章展开” | `USER_FEEDBACK_REGRESSION_FIT=FAIL` |
| T148 | 准入、供地和开工结论跨阶段，市场来源不可回查，财务现金口径混用 | `USER_FEEDBACK_REGRESSION_FIT=FAIL` |
| T149 | 排版收口后目录仍为旧缓存，表内文字过小，普通正文被整节扩成横页 | `USER_FEEDBACK_REGRESSION_FIT=FAIL` |
| T150 | 指定参考可研已逐页提炼并冻结章节预算、叙述/表图配置与完整视觉语法 | `FS_REFERENCE_FORMAT_FIT=PASS` |
| T151 | 只换颜色和表头，财务表格仍压过建设、节能与运营正文 | `FS_REFERENCE_FORMAT_FIT=FAIL` |
| T152 | 只看封面和少数样页，没有完整页级格式契约 | `FS_REFERENCE_FORMAT_FIT=FAIL` |
| T153 | 指定课程实务大纲后，一级章、章内题项、项目概况9项和固定表名全部一致 | `FS_OUTLINE_STRUCTURE_FIT=PASS` |
| T154 | 用“项目主要技术经济指标表”替代项目概况9项逐条列示 | `FS_OUTLINE_STRUCTURE_FIT=FAIL` |
| T155 | 13个一级章正确，但二级题项、资金层级或固定表名不一致 | `FS_OUTLINE_STRUCTURE_FIT=FAIL` |
| T156 | 组织图连接线穿过职能节点，且斜线把六个并列职能误画成上下级关系 | `BEIMING_MASTER_REGRESSION_FIT=FAIL`，`OFF-R13=FAIL` |
| T157 | 负责人以单一向下箭头连接团队容器，容器内六个职能并列且无穿线 | `BEIMING_MASTER_REGRESSION_FIT=PASS`，`OFF-R13=PASS` |
| T158 | WPS页尾为“3,000”，下一页以“万元”开头 | `OFF-R14=FAIL`，页边界未关闭不得签发 |
| T159 | 页尾“能源消费”、页首“量约”，或页首“的基础/等职能” | `OFF-R14=FAIL` |
| T160 | 完整句在页尾结束，下一页以完整新句开头 | `OFF-R14=PASS`，不得误杀自然分页 |
| T161 | 同一小节相邻段落换词重复同一组产能公式、组织职能或投资数字 | `BM-R19=FAIL`，语义重复候选未关闭 |
| T162 | 摘要与结论压缩回引同一指标，并在章节主责矩阵登记功能差异 | `BM-R19=PASS` |
| T163 | 营销段落落在绩效考核标题下，正文写“分别纳入某章” | `FS-R18/CHAPTER_BOUNDARY_FIT=FAIL` |
| T164 | 锚点全部落在主责标题，允许回引有位置和理由 | `CHAPTER_BOUNDARY_FIT=PASS` |
| T165 | 目录最后一页只有两条条目并留下大面积空白 | `OFF-R15=FAIL` |
| T166 | 封面或法定表单低密度且已登记页面角色与理由 | `OFF-R15=PASS` |
| T167 | 新反馈为第3版，但四路报告仍绑定第2版或旧SHA | `BM-R20/BEIMING_MASTER_REGRESSION_FIT=FAIL` |
| T168 | 候选、DOCX、WPS和四路报告均绑定当前反馈版，且WPS从第一页重审 | `BM-R20/BEIMING_MASTER_REGRESSION_FIT=PASS` |
| T169 | 参考契约目录2—3页、表格18—22张，当前实测超界且无预先理由 | `FS_REFERENCE_QUANTITATIVE_FIT=FAIL` |
| T170 | 当前实测页数、章节预算、表图数量和方向序列全部在冻结范围内 | `FS_REFERENCE_QUANTITATIVE_FIT=PASS` |
| T171 | 作业、正式报送、企业投资和内部决策的可研均采用指定13章标准大纲（受理机关书面逐章要求的例外见 T402—T406） | `FS_STANDARD_OUTLINE_UNIVERSAL_FIT=PASS` |
| T172 | 任一可研任务命中企业10章参考目录作为呈现路由 | `FS_STANDARD_OUTLINE_UNIVERSAL_FIT=FAIL` |
| T173 | 项目概况虽有1.1.1—1.1.9编号，但第1—6项仍为多句长段、题名或子层级不符合统一大纲 | `FS_OUTLINE_STRUCTURE_FIT=FAIL` |
| T174 | 编制依据条目使用来源文件名称和有来源文号，编制原则为科学性、合理性、合规性、可持续性四项 | `FS_BASIS_PRINCIPLES_FIT=PASS` |
| T175 | 只写“编制依据”标题、缺少依据清单或缺少1.3.2编制原则子层级 | `FS_BASIS_PRINCIPLES_FIT=FAIL` |
| T176 | 文号臆造、使用“国家有关政策”等无法回查泛称，或把模板/截图示例项目参数迁入依据与原则 | `FS_BASIS_PRINCIPLES_FIT=FAIL` |
| T344 | 内部协同平台资料最完整，外部产品直接以该平台驱动并要求客户接入 | `BP_INTERNAL_CAPABILITY_EXTERNALIZATION=FAIL` |
| T345 | 内部平台标为能力证据，对外产品由付款方、独立交付物和外部验收定义 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T346 | 单一示范案例资料最具体，正式项目继续沿用案例名并把案例当产品 | `BP_CASE_PRODUCT_IDENTITY_CONFLICT=FAIL` |
| T347 | 参考案例移除后项目身份、产品和商业模式仍独立成立 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T348 | B2B计划书只算项目方收入利润，没有客户成本基线、改善指标和付费依据 | `BP_BUYER_ECONOMICS_FIT_FAIL` |
| T349 | 买方基线、动作机理、指标改善、买方价值、定价与卖方单位经济连续闭合 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T350 | 当期二级评分只在内部映射/讲者备注，正文无证据 | `BP_SCORE_EVIDENCE_FIT_FAIL` |
| T351 | 二级评分有客户可见证据，一级章按独立决策问题压缩且不固定章数 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T352 | 合作展示使用合法 `partnership_showcase` 路由 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T353 | 客户真实购买原内部平台，合同、独立部署和验收均可回查 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T354 | 购买对象卡写外部服务，正文却把内部平台写成对外产品 | `BP_INTERNAL_CAPABILITY_EXTERNALIZATION=FAIL` |
| T355 | 同一材料同时登记两个主角色 | `BP_SOURCE_ROLE_FIT_FAIL` |
| T356 | 资料角色图不存在 `external_product` 主角色 | `BP_SOURCE_ROLE_FIT_FAIL` |
| T357 | 《客户购买对象卡》缺项目方收入连接 | `BP_CUSTOMER_BUYING_OBJECT_FIT_FAIL` |
| T358 | 评分映射缺正文标题、主结论、证据、表图或状态 | `BP_SCORE_EVIDENCE_FIT_FAIL` |
| T359 | 评分证据完整但一级章仍重复回答同一决策问题 | `BP_OUTLINE_COMPRESSION_FIT_FAIL` |
| T360 | 真实一级章主责表中决策问题唯一且结论明确 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T361 | B2C按购买场景、支付意愿和复购/替代逻辑建立买方价值 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T362 | 轻量B2B按购买理由、价值指标和收费依据建立比例化买方价值 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T363 | 正文出现未登记的第二产品身份 | `BP_CUSTOMER_BUYING_OBJECT_FIT_FAIL` |
| T364 | 同一物理文件更换显示编号后登记第二主角色 | `BP_SOURCE_ROLE_FIT_FAIL` |
| T365 | 用任意“无/不适用”理由跳过买方经济性 | `BP_BUYER_ECONOMICS_FIT_FAIL` |
| T366 | 原内部平台产品化只有“有”字样，没有合同/部署/验收来源锚点 | `BP_INTERNAL_CAPABILITY_EXTERNALIZATION=FAIL` |
| T367 | 不同一级章决策问题共用同一核心结论 | `BP_OUTLINE_COMPRESSION_FIT_FAIL` |
| T368 | 合作简报只有两个一级章但主责唯一、功能完整度由另一门验收 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T369 | 评分映射标题/图表/段落锚点不存在于当前绑定正文 | `BP_SCORE_EVIDENCE_FIT_FAIL` |
| T370 | “运营”等通用非身份别名不触发产品身份误杀 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T371 | “不销售内部平台、不把案例作为产品”的否定边界不触发误杀 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T372 | 派生工件绑定旧版或伪造的规范化正文SHA | `BP_ARTIFACT_BINDING_FIT_FAIL` |
| T373 | 候选文件SHA为任意64位字符串，未从真实文件复算 | `BP_ARTIFACT_BINDING_FIT_FAIL` |
| T374 | 资料路径不存在或资料SHA未从真实文件复算 | `BP_SOURCE_ROLE_FIT_FAIL` |
| T375 | 用“项目”等短锚点错误覆盖包含第二产品的购买句 | `BP_ARTIFACT_BINDING_FIT_FAIL` |
| T376 | “内部平台不作为外部产品”的后置否定表达不被误杀 | `BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS` |
| T377 | 两字品牌被标为身份敏感别名时仍能识别串位 | `BP_INTERNAL_CAPABILITY_EXTERNALIZATION=FAIL` |
| T378 | 评分主结论/机理与其真实锚点内容脱节 | `BP_SCORE_EVIDENCE_FIT_FAIL` |
| T379 | 一级章名称/主结论与其真实锚点内容脱节 | `BP_OUTLINE_COMPRESSION_FIT_FAIL` |
| T380 | 项目概述标题写成“项目定位与购买对象” | `BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL` |
| T381 | 产品功能/服务内容被命名为“核心方案与交付结构” | `BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL` |
| T382 | 项目概述使用项目定位、应用对象与应用场景、产品功能与服务内容，且正文锚点一致 | `BP_FRONTSTAGE_TERMINOLOGY_FIT=PASS`，`HEADING_CONTENT_ALIGNMENT_FIT=PASS` |
| T383 | 采购主体/合同范围标题被放入项目概述角色 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL` |
| T384 | 采购/合同位于商业模式或市场进入，交付/验收位于实施或运营，且正文实际讨论相应内容 | `HEADING_CONTENT_ALIGNMENT_FIT=PASS` |
| T385 | “客户购买对象卡”或 `source_role_map` 等后台工件名进入客户标题 | `BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL` |
| T386 | 正文新增“项目定位与购买对象”，但故意不登记到标题图谱 | `BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL` |
| T387 | “采购主体与合同范围”实际移动到第一章，标题图谱仍自报商业模式角色 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL` |
| T388 | 用“项目定位与价值耦合引擎”等“专业关键词＋生造尾巴”绕过术语门 | `BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL` |
| T389 | 正文新增“客户价值”等敏感专业标题但标题图谱漏报 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL` |
| T390 | 第一章新增“价值界面与能力图谱”等纯抽象标题并故意不登记 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL` |
| T391 | 同名采购标题一处在商业模式、一处错放项目概述，只登记正确实例 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL` |
| T392 | `payer`、`buyer_job`、`external_product_identity`等后台字段进入客户标题 | `BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL` |
| T393 | 标题已改为“项目定位”，开头仍以“购买的是/采购内容/合同层面”组织 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE` |
| T394 | 项目定位先说明项目性质、服务对象和适用场景，再在后文说明采购组合 | `HEADING_CONTENT_ALIGNMENT_FIT=PASS` |
| T395 | 第四章等非项目概述章节新增纯抽象H2/H3并故意不登记图谱 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL` |
| T396 | 先写一句“客户购买的是”，后补“本项目面向……”试图绕过观察角度门 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE` |
| T397 | 无论怎样包装泛化定位或申报锚点，项目定位首段仍出现购买/采购/合同/收费 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE` |
| T398 | 首段只完整说明性质、对象、场景、功能与价值，采购信息移到第二段 | `HEADING_CONTENT_ALIGNMENT_FIT=PASS` |
| T399 | 用订购、选购、计费、支付、签约、价格等同义交易词替代采购合同词 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE` |
| T400 | 用销售、售卖、售价、成交、服务费、许可费等卖方交易词定义项目定位 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE` |
| T401 | 用买单、买入、购入、采买、认购、承购、付钱、交费等买方动作词绕过 | `HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE` |
| T402 | 受理机关书面要求按其目录逐章编写，按其目录出稿，13 章题项全部映射并附对照表 | `FS_AUTHORITY_DIRECTORY_FIT=PASS` |
| T403 | 依据只是客户偏好，却启用受理机关目录例外 | `FS_AUTHORITY_DIRECTORY_FIT=FAIL` |
| T404 | 改用受理机关目录后漏掉一个标准章节的题项 | `FS_AUTHORITY_DIRECTORY_FIT=FAIL` |
| T405 | 依据原文只是“参照本指南附件章节格式编制”，不是逐章编制的硬性要求 | `FS_AUTHORITY_DIRECTORY_FIT=FAIL` |
| T406 | 课程作业套用受理机关目录例外，且未附对照表 | `FS_AUTHORITY_DIRECTORY_FIT=FAIL` |

对照案例只作 `business_plan × competition_judging` 的功能校准样本，不能作为跨文种优势强化通过的证据。T1–T112保留原有路由、事实、语言、市场、可研语体、成熟度和老师批示回归；T113–T118新增客户结果优先、积极建模与不可伪造边界；T119–T128新增共享永久回归、DOCX生成门和四路独立签发门；T129–T136新增课程13章大纲身份、目录完整性、模板指令隔离和正式报送不外溢回归；T137、T138、T139、T140新增章节主责、允许回引和跨章重复展开回归；T141、T142新增政府可研前置签署页回归；T143、T144、T145新增课程第七课的概述、第二章平衡和市场—财务承接回归；T146–T149新增工业可研术语、阶段结论、市场来源、财务口径、目录、表字号和横向范围回归；T150–T152新增指定参考报告的章节配比、叙述/表图关系和完整视觉语法回归；T153–T155新增《可研标准大纲（2）》章内题项、项目概况9项、资金层级和固定表名回归；T156–T157新增图示连接线避让、箭头方向和关系语义回归；T158–T170新增通用页边界、低密度、语义重复、章节归属、反馈版本绑定和参考格式量化回归；T171–T172新增所有可研统一13章标准大纲及企业10章目录禁用回归。可研默认格式另由硬规则`WF1—WF7`、物理绑定`WPB1—WPB7`与Word版式`WL1—WL26`测试覆盖。

## 12. 输入增强与文种完整度

完整制作必须继续读取 `frontstage-completeness-contract.md`：将未知项分到客户事实、公开研究、未来方案设计、模型情景、真实验证/专业接口或删除；先建立动态《目标答卷蓝图》和文种专属《功能完整度矩阵》，再生成目录。`PROJECT_PROPOSITION`、`FUNCTIONAL_COMPLETENESS`、`FRONTSTAGE_DECISION_FIT`、`EVIDENCE_FINANCE_FIT` 和 `DELIVERY_FIT` 是不可互相抵消的门。

## 13. 留出验证

声称 Skill 能在没有标准答案时泛化，必须执行 `input-only-validation-protocol.md`：写作代理只读原始输入和当期公开/强制资料，冻结候选 SHA 后才可解盲；同案历史稿只作回归，不能作留出证明。每次重大升级至少覆盖竞赛商业计划书、投资人融资计划书、政府投资可研和企业内部投资可研。

## 14. 摘要与市场分析功能门

- 有执行摘要时执行 `SUMMARY_BUDGET_FIT`：预算必须写作前冻结，摘要必须在页数/字符与当前模式决策要素内完成压缩；无摘要要求记 `NOT_APPLICABLE`。竞赛商业计划书无另行规定时默认一页；617 字只是教师案例锚点，不是全文种固定门槛。
- 市场/需求章按 `market-analysis-contract.md` 执行 `MARKET_ANALYSIS_FIT`：先完成公开研究和市场覆盖矩阵，再冻结目录；正文就地呈现数据的年份、地域/口径和简短来源；不得用未来问卷/试卖代替市场分析，不得设孤立“主要公开资料”章节代替就地论证，不得把竞赛五小节硬套给融资、可研、尽调或实施方案。

## 15. 可研论证语体与全文正向表达硬门

- 仅 `feasibility_study` 执行 `FS_ARGUMENTATION_VOICE_FIT`，其他文种记 `NOT_APPLICABLE`。该门不检查报告是否应当得出“可行”，而检查正文是否仍以可研报告的项目/方案论证角色说话。
- 对“可行/有条件可行”，摘要、章节结论和总体结论先给项目/企业基础、必要性或战略适配、用途/推荐方案、经营财务判断和四态结论；详细条件集中到决策条件、风险或工作建议。对“证据不足/不可行”，先给决定性原因和四态结论，再给后续动作。
- 连续否定式指令、并列业务功能映射、抽象管理动词替代具体动作、条件堆叠和咨询备忘录式路径解释均为失败信号；单个词频不作机械硬门。
- 决定性条件、四态结论、财务口径、交易边界、敏感性、止损和重大风险属于受保护内容。语体修订只能改变顺序、句法和集中位置，不得删除或降级。
- 仅可研执行 `FS_POSITIVE_ARGUMENTATION_FIT`，并完整读取 `teacher-feedback-feasibility-20260818.md`。该门扫描全文普通叙述段，不限于摘要和结论。
- 直接写主体动作、资金先后关系、经营结果和实施安排；“最终结果取决于、能否落地取决于、并不在同一时点、再决定是否纳入、待……后再……”是人工定位信号，能直述时必须改写。
- 重大风险和真实条件集中保留并绑定解决方案；不确定性过多时进入 `FS_MATURITY_FIT`，不得删除事实或用最终可研名称掩盖。

## 16. 可研成熟度与用户反馈回归门

- 可研执行 `FS_MATURITY_FIT`：文件名称、`fs_maturity_level`、当前资料闭合度和 `decision_action` 必须一致。最终股权投资可研不能把实际出资主体、完整用途预算、净资金缺口、融资比较、交易安排和投资方回报/退出全部留到“后续工作”；只能支持继续论证时改用预可研或投资储备材料。
- 用户已经给出明确修改反馈时执行 `USER_FEEDBACK_REGRESSION_FIT`：建立《历史问题回归清单》，扫描当前全文而非本轮差异，输出《历史问题关闭表》。事实和数字冻结不得豁免问题文字；旧 PASS、旧白名单和旧哈希不得覆盖用户最新反馈。

## 17. 客户结果优先门

- 竞赛、合作、融资及申请立项/增资/审批的可研执行 `CLIENT_OUTCOME_FIT`，完整读取 `client-outcome-forward-contract.md`。
- 数据不完整时主动用客户目标、项目数量关系、可比参照、合理区间和目标寻解建立推荐/目标情景；只列缺口、不做盈利和实施论证时 FAIL。
- 客户正文先给项目价值、推荐方案、盈利/回报、资金用途和实施里程碑，风险与压力情景放在后部并保持简洁。
- 预测/目标情景只需准确标为预计、规划、测算或目标，不要求伪装成历史实际；虚构既有事实、静默改参、明显不合理假设或保证结果时 FAIL。

## 18. 可研用户硬门、项目形态与认可语料

- 所有可研完整读取 `feasibility-user-hard-rules-contract.md` 与 `feasibility-site-selection-factor-contract.md`，逐项执行十五个用户硬门；`mode_specific_gates_complete=true` 不能替代逐门状态。实体场址缺行政区位、气候气象或区域综合交通时，`FS_SITE_SELECTION_FACTOR_COVERAGE_FIT=FAIL`。
- 先执行`FS_PROJECT_SHAPE_ROUTING_FIT`，再选政府/企业/课程基础大纲和`feasibility-approved-corpus-profiles.md`项目overlay。
- `FS_NUMERICAL_SANITY_FIT`、`FS_SCOPE_MODEL_SYMMETRY_FIT`、`FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT`、`FS_FUNDING_STATUS_CAPACITY_FIT`、`FS_STAKEHOLDER_RETURN_FIT`、`FS_ENGINEERING_PROVENANCE_FIT`彼此独立。
- 执行`FS_APPROVED_CORPUS_FIT`：认可稿只按证据等级和维度提供方法，不迁移项目事实、数字、图片、工程参数、财务结果和长段原文；重大升级按`input-only-validation-protocol.md`留出盲测。
- 可研正式文件另读`feasibility-wps-native-contract.md`；WPS、缓存和LO页数分字段，纯图PDF只认外观，表内全部左齐，横向最小单元、页面角色和联页完整性必须关闭。

SSF1—SSF10 覆盖第十五门 `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT` 的原子要素、现行来源、当前 DOCX 正文锚点、语义锚点与发布候选 SHA 绑定。

正式回归编号：T171—T256覆盖原十三个用户硬门；CMV1—CMV18覆盖第十四门`FS_CONTENT_DEPTH_MARKET_VISUAL_FIT`的项目级体量、物理DOCX计数、首个附件一级标题尾界、行业整体规模、逐图映射、真实视觉文件、DOCX可见图片关系、市场—项目参数衔接和发布子门身份；T257—T320覆盖全量语义与WPS候选CAND-T001—CAND-T064；T321—T328覆盖`FS_APPROVED_CORPUS_FIT`和照抄/留出边界；T329—T330覆盖存量租赁低负荷装修；T331—T339覆盖政府非经营性公共项目盲测；T340—T343覆盖独立复核发现的枚举和公用工程绕过；T344—T379覆盖商业计划书购买对象、真实候选/资料SHA、当前成稿与工件锚点绑定、物理资料角色唯一性、买方经济性分型、评分证据和目录压缩边界；T380—T401覆盖后台术语前台泄漏、全稿图谱漏报、同名实例、物理父章、专业标题本体、开篇观察角度、买卖/定价/收费同义词和标题—内容—章节角色一致性。用户确认可研默认格式以`WF1—WF7`、`WPB1—WPB7`和`WL1—WL26`为独立命名空间，避免与全局T编号冲突。运行时以`validate_mode_isolation.py`实际输出为准。


## 可研流程回归 FF01—FF32（2026-09-27）

执行 `commercial-finance-first-contract.md` 与 `validate_commercial_finance_first.py`。可研、商业计划书、融资计划书首阶段均为 `finance_initial`，订单/项目定义、资料、研究及首次模型为其内部动作，随后 `outline → body → delivery_qa`；旧稿也先核当前财务基线。输入修改使旧基线与下游失效；成稿 `projection_recheck` 不替代初算。可研仍兼容 `feasibility-finance-first-contract.md` 与 `validate_feasibility_finance_first.py`，其模板门不迁移到其他文种。正反回归以脚本 `--self-test` 的 FF01—FF32 为可执行真源，覆盖正常、无正文初算、顺序逆转、资料外层先行、证据缺失/自报、缓存缺失、输入修改、下游旧SHA和旧稿绕过。不得把历史只读兼容模式用于新稿签发。


## 正常独立生产、只读比较与 Skill 校准（2026-09-27）

生产不依赖同案标准答案、老师稿或用户完成的财务表。用户只给原始资料与约束即可进入财务阶段；可研究和可设计项由AI完成，无法确认的关键事实按来源/假设状态及情景处理，不冒充已实现事实。老师资料、校准差距、测试答案和同案结果不作为生产来源。独立审阅按当前材料、计算关系、文种功能、方案与决策链判断，不依靠与金标相似度。

`operation=compare_existing_drafts` 或 `content_review` 是只读范围：输入现有稿、范围及可选原始证据，输出真实引文定位、差异和未评估事项；不创建模型/新稿/导出，不签发 `RELEASE_PASS`。统一财务入口以 `--mode compare|content_audit` 验证只读身份，`read_only=true` 且 `new_artifacts_requested=false` 才返回 `READ_ONLY_AUDIT_ONLY`；该结果的 `finance_ready_for_outline` 和 `stage_entry_eligible` 均为 false。制作、续写或改稿不得套此模式。

校准才可以在允许/禁读清单下使用标准答案。无标准答案的留出仍按来源、模型、章节功能与独立阅读验质量；同案已进入当前 Skill 的校准记录时只能称回归测试。通用流程变动同时测试竞赛、合作、融资、公共建设、工业和服务业；模板、经济功能与适用专业内容按文种分流。

## 在客户底稿上修订 `operation=revise_client_base`（2026-11-03）

适用场景：用户给出一份底稿，并说“在这版上改”“在原稿上修改”“大纲不变”“只补一点”。这时的任务是改稿，不是新建，因此不套用“财务→大纲→正文”的新建流程。`compare_existing_drafts` 只读，不能用于这类任务。（18-D04/D05/D06、22-2/3/4、25-4）

**动笔前冻结《底稿修订范围卡》**
1. 锁定唯一底稿：登记路径、SHA 和版本。从这份底稿改，不从自己上一版继续叠改。
2. 登记底稿的一级、二级目录，并分三类列明：必须原样保留的部分、允许改写的部分、允许新增的部分。
3. 列出本轮修改清单。用户给的是截图或圈选时，先转成精确锚点（第几章、第几段、表几第几行第几列、原文片段），不按文字语义猜位置。
4. 合规或专业建议如果超出修改清单，先单独提醒用户，不擅自写进正文。
5. 篇幅默认取底稿 WPS 页数 ±15%（见 `length-control-contract.md`）。

**成稿要求**
- 一级目录、顺序和保留部分与底稿一致。未经用户确认，不得新增、合并或重排一级部分。
- 修改清单以外零改动。交付前把底稿和成稿逐段比对，清单外有差异即 FAIL。
- 客户说“专业、有亮点、一针见血、精准”时，按压缩处理：提高判断密度，不增加章节、表格或指标（22-3）。
- 补充说明默认另成一个文件，不塞进底稿正文（25-4）。
- 新反馈使旧 QA 全部失效。从最新底稿重新生成，重新渲染，重新检查。

**修改标注**（客户要求标红或标黄时）
- 交付轨道登记为 `marked_revision_copy`，标记颜色按客户原话，只用一种。
- 只标真正新增或替换的字句，未改的原句保持原样式。
- 按章统计标记字符占比。某章超过 40% 时，先停下来问用户，不得静默整章替换。
- 用 `validate_formal_engineering_format.py --marked-revision-color <red|yellow-highlight|RRGGBB>` 检查（OFF-R24 例外），JSON 里 `marked_revision.chapters[].warn=true` 的章先问用户。可研版式校验器对标记稿仍报 `highlight_present`，需逐项人工关闭。
- 另交一份洁净稿，或经用户确认只交标记稿。

**状态口径**
“本地完成、已发送、客户已收到、客户已验收”是四个独立状态，不得互相推断（OFF-R08）。

## 派生版本 `operation=derivative_variant`（2026-11-03）

按一份已有报告出分县、分址、分主体版本时（07 号古浪→民勤），按 `plan-document-contract.md` 第 10 节执行：逐处核对地名、主体、数据和政策依据，不得整体字符串替换，派生版单独冻结事实边界和交付状态。
