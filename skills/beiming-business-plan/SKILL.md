---
name: beiming-business-plan
description: |
  Use when the user wants to plan, draft, revise, or audit a business plan for a competition, partnership, internal strategy, or other non-fundraising decision context, especially when the document must prove value, profitability, implementation potential, and why the project deserves selection or cooperation. 中文触发：商业计划书、BP、创业大赛计划书、合作方案、写商业计划书、改商业计划书、审商业计划书。
---

# 北冥商业计划书制作

## 运行环境

本 Skill 属于北冥 Skill 组（共 11 个，须作为同级文件夹完整安装，文件夹名不改）。安装方式、Python 依赖与平台不能执行脚本时的处理见 `../beiming-writing/references/runtime-portability.md`；安装后可运行 `../beiming-writing/scripts/check_environment.py` 自检。

## 商业报告财务优先与独立初稿（用户决定，2026-09-27）

正常生产没有同案标准答案可直接复制。AI从原始资料、约束和必要研究独立完成财务、大纲与初稿，不要求客户先提供老师稿或已完成财务表。用户明确提供老师稿、客户终稿或标准答案并要求“对照、吸收、改 Skill”时，进入 `reference_calibration`：只提炼可迁移的结构、功能、信息排序、主文/附件边界、财务前台和对外语气；不把同案原文、项目事实、专名、参数、数字、政策、图片、收益率或完成态写入生产默认值。详细规则见 [商业计划书对外优化版校准契约](../beiming-writing/references/business-plan-external-optimized-calibration-20261008.md)。

三类商业报告先完整读取 [商业报告财务前置契约](../beiming-writing/references/commercial-finance-first-contract.md)，统一 `finance_initial → outline → body → delivery_qa`。资料、项目/业务定义、研究与首次建模属于财务阶段；基线是AI的输出。用 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase outline|body|delivery_qa` 核当前基线/模型版本及阶段绑定；独立复核须绑定数据映射表 `financial_method_audit_map`，验证器按映射读取模型并当场重算利润、现金流、融资与借款勾稽（见 `../beiming-writing/references/financial-modeling-method-contract.md` 第七节）。可研保留指定模板兼容，其他文种不套可研表，也不以 `NOT_APPLICABLE` 绕过财务。成稿复核不替代初算；参数或公式变化先重算，纯文字修改核数字投影。同一项目存在外部优化稿和内部投决签发稿时，两稿共享同一财务基线和模型版本，分别冻结 `delivery_track=external_optimized|investment_decision_signoff`，不得静默改数字或混装附件。

只读比较/内容审计按请求范围，`release_eligible=false`，不得借其生成新稿。短话术、资料登记与电话准备保持原请求范围；完整规则、证据接口和文种适配只在上述共享契约维护。

## 正式工程报告最新成文要求（2026-09-23）

可研及建设、施工、工程质量、技术整改、绿化优化等正式工程稿必须先读 [../beiming-writing/references/formal-engineering-writing-contract.md](../beiming-writing/references/formal-engineering-writing-contract.md)，采用 `writing_register=formal_engineering`。该契约统一正式工程语体、专业判断与实施深度，以及全篇黑色仿宋、正文14pt、一级16pt、二级15pt、所有表格12pt的格式。可研当前profile为 `FS_USER_FORMAT_20260923_V3`。它覆盖旧宋体、彩色文字及小字号表格要求；其他专业内容、章节与WPS证据门保持适用。图片和图表（含图内图例、标注）可以使用彩色；所有表格不设底色，表头黑字加粗，隔行不设底色（2026-10-17 无色排版版，见 [table-palette-contract.md](../beiming-writing/references/table-palette-contract.md)）；表格、页眉页脚不设底色和彩色线，版面只用黑白，全部文档文字为黑色；图表外题注和来源说明保持黑色。字数按订单，35000字不是通用下限。短微信话术、内部审计及普通商业宣传不强行套用本成稿profile。工程优化稿仍按真实文种处理，不能改名可研套目录。不得把词表零命中当作语言或客户交付通过。


本 Skill 派生自用户提供的北冥正式课程 05–42，并经晨间直播客户案例与客户最终成稿反向校准。

本 Skill 依赖下列契约。按[引用加载地图](../beiming-writing/references/loading-map.md)在对应阶段或对应门完整读取，不在执行前一次性读完；括号内为适用条件：

- `../beiming-writing/references/evidence-boundaries.md`
- `../beiming-writing/references/live-case-calibration.md`
- `../beiming-writing/references/final-work-calibration.md`
- `../beiming-writing/references/client-final-voice.md`
- `../beiming-writing/references/mode-contracts.md`
- `../beiming-writing/references/claim-compression-contract.md`
- `../beiming-writing/references/client-outcome-forward-contract.md`
- `../beiming-writing/references/project-language-system.md`
- `../beiming-writing/references/frontstage-completeness-contract.md`
- `../beiming-writing/references/market-analysis-contract.md`
- `../beiming-writing/references/business-plan-project-identity-contract.md`
- `../beiming-writing/references/business-plan-frontstage-terminology-contract.md`（商业计划书任务强制读取）
- `../beiming-writing/references/master-regression-contract.md`
- `../beiming-writing/references/chapter-boundary-contract.md`
- `../beiming-writing/references/government-front-matter-contract.md`

需要精确术语、案例或原始证据时，查阅 `glossary.md`、`case-library.md` 与 `source-map.md`，并回到原始逐字稿、客户材料或最终成稿复核。逐字稿语义完整时不要为了形式完整额外索要录音。

## 共享永久回归硬门

- 全部任务执行 `BEIMING_MASTER_REGRESSION_FIT`，先建立任务级《历史问题回归清单》，再扫描当前完整正文、表格、附件、封面和文件名。
- 《历史问题关闭表》是正式客户 DOCX/PDF 与 `RELEASE_PASS` 的发布前提；缺失时仍可完成本分支的资料整理、财务核验、内容草稿、内部工作稿、测量候选或只读 QA，但产物必须保持非发布状态（如 `content_draft`、`content_measurement_candidate` 或 `release_eligible=false`），不得冒充正式客户交付。
- 正式签发前必须完成并绑定当前 SHA 的独立语言、事实财务、客户决策和 WPS 原生全页视觉复核；文种专属门同时通过，才可签 `RELEASE_PASS`。
- 用户指出新问题时，相关旧判断待复核；将问题追加到任务清单和共享永久回归记录，直接更新受影响真源及正反测试并按北冥范围同步，禁止从历史生成器全量回写。新候选正式签发仍须当前版本完整验收，不能继承旧页面 PASS。
- 所有长文执行 `CHAPTER_BOUNDARY_FIT`：先建立章节主责矩阵，再写作和交付；同一事实只能由一个章节主责，摘要/概述/结论只能压缩回引，跨章重复展开直接 FAIL。
- 候选、正式文件、WPS导出和四路报告绑定同一递增 `feedback_revision`；新反馈后不得继承旧页面 PASS。正式签发前必须运行 `beiming-delivery-qa/scripts/validate_master_regression_artifacts.py`，DOCX真实标题中的后台/非专业术语、页边界、低密度、语义重复、章节归属和参考量化差异未清零时直接 FAIL。
- 政府/正式报送可研执行 `FS_FRONT_MATTER_FIT`：无受理机关或客户明确要求时，不得生成空白“签署页”或批准/审核/校核/编写签字表。
- 可研课程第七课校准执行 `FS_TEACHER_COURSE_FIT`，详见 `teacher-feasibility-course-contract.md`：概述简洁、第二章三节均衡、市场研究支撑财务；节能按实体生产/建设形态与高负荷数字设施触发，纯信息化项目在影响效果章分析实际用能。
- 用户指定可研参考报告控制成稿格式时执行 `FS_REFERENCE_FORMAT_FIT`：完整逐页提炼章节配比、叙述/表图关系和视觉语法，只换颜色或复制局部表样不得进入正式 DOCX。
- 正式 DOCX 执行 `TEXT_LAYOUT_FIT`（`../beiming-writing/references/text-layout-contract.md`，2026-10-18）：编制依据每条一行、不带评价；公式另起一行居中，“式中：”单独一行、每个符号一行；Markdown 残留（如 `### 4.6.3` 粘在上一段末尾）为零。运行 `../beiming-delivery-qa/scripts/validate_docx_text_layout.py <当前DOCX>`。
- 篇幅执行 `LENGTH_TARGET_FIT`（`../beiming-writing/references/length-control-contract.md`，2026-10-18）：冻结 `length_target`，用 `../beiming-delivery-qa/scripts/validate_length_target.py` 在大纲阶段 `plan` 出逐章字符预算，写作中每章 `draft` 核对，WPS 导出后 `check` 实际页数；超出或不足允许偏差时按章改内容，不改版式。



## 篇幅与正文版式（用户决定，2026-10-18）

写正文前读取 `../beiming-writing/references/length-control-contract.md` 和 `../beiming-writing/references/text-layout-contract.md`。每写完一章，运行 `../beiming-delivery-qa/scripts/validate_length_target.py draft --spec <篇幅预算JSON> --markdown <当前正文>`；已写完的章节偏离本章预算超过 15% 时先修这一章，再写下一章。正式 DOCX 导出后运行 `check` 核对实际页数，并运行 `validate_docx_text_layout.py`。篇幅不足时补论证、数据和必要表图，超出时删重复、套话和非本章主责内容；不改字号、行距、页边距，不插空白页。

## 核心任务
在事实和主张状态准确的前提下，按 `business_plan × decision_mode` 组织或审核商业计划书。竞赛评审稿用项目方的语言说清“项目为什么更强、为什么值得选择”；合作展示和内部战略分别服务对应决策，不照搬竞赛语气。

## 何时使用
- 已明确要制作或审核商业计划书，且它不是以融资交易为唯一核心的融资计划书。
- 需要写竞赛参赛商业计划书、合作展示计划书或内部商业战略文件。
- 现有稿件“把事情说明白了”，但没有证明比较优势、商业结果或值得被选择的原因。

## 不适用与拒绝边界
- 主要决策是投资人本轮出资、交易结构、回报与退出时，路由 `beiming-financing-plan`。
- 文件是政府/专业可研、尽调或实施方案时，分别使用对应模式，不迁移竞赛优势放大、风险后置或三年增长强制项。
- 不编造市场数据、团队履历、合作方、订单、专利、检测、政策、已实现收入或利润。

## 最小输入
以下完整蓝图、基线和论证卡由AI在财务/大纲阶段生成，正文入口继承；开始完整任务时用户只需原始资料与约束，不要求提供这些已完成成果。
- 项目与主体、产品/服务、用户与场景、痛点和现有替代、差异机理、商业模式、运营与供应、团队事实、财务输入。
- `decision_mode`（竞赛 `competition_judging`、合作展示 `partnership_showcase`、投资人融资 `investor_fundraising` 或内部战略）、`delivery_track`（`external_optimized`、`investment_decision_signoff` 或 `internal_working`）、评分表/强制模板、主要读者、决策动作、项目阶段、保密级别与风险姿态；`frontstage_evidence_mode`、`persuasion_profile`、`advantage_target` 与 `advantage_scope`。
- 已整理的证据矩阵、主参数字典、《事实底座与可设计空间表》《目标答卷蓝图》《功能完整度矩阵》《市场研究覆盖矩阵》、客户最新修改和可用参考样本的来源分级。
- 写作前冻结的 `summary_budget` 与 `market_analysis_profile`；市场研究需已覆盖当前模式所需的市场边界、规模/趋势、需求、用户行为、目标区域、具体竞争/替代和进入机会。
- 已冻结《语言系统卡》：项目方 `speech_role`、2–4 个 `semantic_anchors`、`subject_chain`、`vertical_progression`、具体承接、修辞/一人称边界和主张状态。
- 对外优化轨另冻结 `external_filename`、`confidentiality_level`、`risk_placement`、`summary_budget/body_budget/appendix_budget`、`artifact_role=external_optimized` 和 `DOCUMENT_IDENTITY_FIT` 所需的文件名—封面—目录—正文—core properties 一致性；不得把正式可研的 35,000 字符门机械迁移到商业计划书对外稿。
- 《客户结果推荐情景》：目标决策、盈利/价值主张、合理假设、资金动作和实施里程碑。
- 完整读取 `business-plan-project-identity-contract.md` 与 `business-plan-frontstage-terminology-contract.md`，并提供《客户购买对象卡》（分开 `submission_project_name` 与 `external_product_identity`）、每个 `source_id/source_sha256` 主角色唯一的《资料角色图》、《原始专业术语登记表》及 `source_native_terminology_register`、`chapter_role_map`、覆盖全稿H2/H3实例的 `frontstage_heading_map`（含`occurrence_index/paragraph_id`、父章、小节锚点与结构化`opening_semantic_anchors`）、互斥命题比较、四项反事实测试、`buyer_economics_profile` 与适用买方经济性、官方评分逐项前台证据映射和《一级章主责表》。

## 决策规则
- 先判断 `decision_mode`，再决定主张、证据、风险和章节深度；“商业计划书”不足以定义一套通用文风。
- 再判断 `delivery_track`。`external_optimized` 面向客户/投资人/合作方，优先呈现项目定位、经营基础、产品与场景、市场机会、资金用途、财务回报、实施价值和集中风险；`investment_decision_signoff` 面向内部决策层，可以保留方案比较、勾稽、敏感性、止损和尽调接口。两轨共享财务基线，主文和附件边界不同。
- 用户提供“标准答案/老师终稿/客户定稿”并要求对照时，先读取 [商业计划书对外优化版校准契约](../beiming-writing/references/business-plan-external-optimized-calibration-20261008.md)，输出《标准答案对照表》《可迁移规则清单》《不得迁移清单》和《参考稿自身缺陷表》，再更新 Skill 或写作规则。标准答案的存在不能跳过当前项目事实、财务和命名核验。
- 先执行 `BP_PROJECT_PROPOSITION_FIT`：项目命题由付款方、购买任务、独立交付物、外部产品、首个交易、买方结果和排除范围决定。内部平台、单一案例、文件名和资料体量不能自行决定产品身份。
- 《客户购买对象卡》与 `customer_buying_object/purchased_deliverable/source_role_map` 只用于后台交易判断，不得原样进入客户标题。前台标题先按“章节实际回答什么”命名，再按强制模板、客户/老师原话、同稿型认可成稿的通用专业标题和当前项目原始术语依次校准；后台字段不能参与标题命名。
- 项目概述通常按“项目基本情况—项目定位—应用对象与应用场景—产品功能与服务内容—客户价值与建设目标”完成前台翻译，但这是功能顺序，不是要求每稿机械使用同一标题。采购主体、合同范围、交付组织和验收流程只进入商业模式、市场进入、实施、交付或运营章节，不得代替项目定位、应用对象、应用场景和产品功能。
- 不能只换标题。项目定位、应用对象/场景、产品功能和客户价值小节的首个普通段落只说明项目性质、服务对象、适用范围、功能和价值，不得出现购买/采购/订购/选购/买单/买入/购入/采买/认购/承购/下单/订单、销售/售卖/出售/售价/成交、合同/签约/协议/商务条款、收费/报价/定价/价格/计费/服务费/许可费/租金、付款/付钱/支付/交费/结算/回款/账期、订阅/续费/租赁、招投标/开票、验收条款或交易方式；命中即`HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE`。相关交易内容统一放第二段或商业模式/市场进入章节。可登记结构化`opening_semantic_anchors`增强具体性，但锚点不能为首段交易语言提供例外。
- 关键材料分别标为外部产品、内部能力、参考案例、客户系统、第三方依赖、明确排除或评分证据；每个 `source_id` 只能有一个主角色，必须存在支持当前 `external_product_identity` 的外部产品材料。角色串位时 `BP_SOURCE_ROLE_FIT=FAIL`。
- 对外优化稿必须执行 `DOCUMENT_IDENTITY_FIT`：文件名、封面、目录、正文主称、项目主体、品牌/旧店别名和文档 core properties 的 title/subject 统一；存在别名时登记用途与允许位置。参考稿本身若出现文件名、封面、正文或元数据不一致，只记录为样本缺陷，不能照搬。
- 按 `complex_b2b/light_b2b/b2c/not_applicable` 冻结 `buyer_economics_profile`；复杂B2B先建立完整买方经济性，轻量B2B至少闭合购买理由、价值指标和收费依据，B2C闭合购买场景、支付意愿、替代与复购。只算卖方收入利润时 `BP_BUYER_ECONOMICS_FIT=FAIL`。
- 当期评分表存在时，二级指标必须进入客户可见正文；一级章按独立决策问题压缩，不按评分项、文件目录或认可稿章数机械拆分。
- 竞赛和合作展示默认 `advantage_forward` 并执行 `CLIENT_OUTCOME_FIT`。数据不完整时主动用客户目标、项目数量关系和可比参照形成推荐/目标情景，先证明值得选择、能够盈利和可以实施。
- 需要主动放大项目优势时启用 `advantage_forward`。竞赛稿强化创新、差异化、商业潜力、成长与社会价值；合作展示强化合作方收益、资源互补、共同交付和验收；内部战略只强化战略适配、资源效率与方案选择。三者不得互换价值对象。
- 对 `competition_judging`，每个核心章节至少证明一个与评委选择有关的结论：问题真实、方案创新、比较优势、生意成立、落地与成长可解释、或价值有真实因果链。
- 对 `external_optimized`，正文应直接让读者看懂“项目是什么、凭什么成立、钱用在哪、怎样形成收入/回报、怎样实施、主要风险和投资前提是什么”。财务摘要、融资章节、财务章节和财务附件必须共享同一模型版本；历史实绩、基础情景、目标增量和未量化业务分开表达，未量化增量不得重复计入基础收入。
- 对 `external_optimized`，风险采用“摘要少量重大条件—独立风险章完整措施—结论章压缩回扣”的位置策略；不得把每节写成审查通知，也不得删除会改变投资判断的条件。
- 优势在客户正文中连成“痛点/替代—项目做法与机理—关键事实/结果—成长或复制条件”；证据状态和来源绑定只进入内部《竞争优势证据表》，只有概念命名不算优势。
- 句子层保持专业、准确、平实；启用优势强化时采用“强主张、低修饰”，关键论证单元在内部覆盖优势判断、机理、关键事实/结果、决策价值及后台支撑，但不强制每段固定四步。竞赛正文可直接陈述经后台确认的强结论，不用高密度口号弥补论证。
- 语言系统按 `project-language-system.md` 独立控制：各章围绕已冻结语义锚点，优先写“用户问题→团队/岗位动作→交易/交付机理→经营结果”。不用多组“渠道 A 负责 X、渠道 B 负责 Y”或“认知、关系、半径”等名词标签代替获客、成交、复购和交付过程。
- 项目人味来自真实主体、用户场景、动作和责任。“我们”只在项目方真实选择、承诺或结语表态中使用；产品不被赋予多重人格和职责，修辞只放在少数承重位置。
- 强主张必须在后台有比较范围、机理、支撑与状态；主张的时态必须与“已完成/进行中/计划/测算/目标”一致。正文未展示测试方法、样本或证据附件，不构成自动降调理由。
- 竞赛前台完整度是不可抵消门：定位、用户问题、方案/创新、比较优势、商业闭环、执行/团队、增长/财务、价值/结论八项分别建立；不能用篇幅、财务或社会价值补偿核心定位、优势、商业闭环或执行缺失。
- 竞赛执行摘要承担决策压缩，不承担产品清单、渠道 SOP 或财务推导的重复展示。无客户/赛事另行要求时默认控制为一页，并在实际 DOCX/PDF 渲染后检查；617 字只作对应教师案例的参照，不是固定字数。
- 竞赛市场分析按功能组织为市场边界与规模趋势、需求与用户行为、目标区域和具体竞品/替代、由研究推导的市场机会与项目差异，以及只与当前任务直接相关的政策/上位趋势。正文用真实数据和具体比较支撑判断，写明年份、地域/范围、统计口径和短来源；来源随判断内嵌或脚注呈现，不另设孤立“主要公开资料”章节。未来问卷、访谈和试销仅用于后续验证项目专属假设，不能替代当前市场分析。

## 标准操作流程
1. 先验证当前首轮财务与大纲绑定（统一入口 `--target-phase body`）；缺失时由AI先完成财务、大纲，不要求客户补一份成表或标准答案。读取 `mode-contracts.md`、`client-outcome-forward-contract.md`、`business-plan-project-identity-contract.md`、`business-plan-frontstage-terminology-contract.md` 及 `business-plan-external-optimized-calibration-20261008.md`，冻结 `decision_mode`、`delivery_track`、目标读者、决策动作和保密级别。竞赛、合作展示和外部投资人稿先建立《客户结果推荐情景》；内部投决稿另建《投决底稿边界表》。
2. 继承财务阶段已经形成的《客户购买对象卡》《资料角色图》和《原始专业术语登记表》。财务阶段已比较项目身份的互斥命题并完成去平台、去案例、买方复述和首个外部交易四项测试；正文发现身份变化时回财务更新，随后把后台结论翻译为项目定位、应用对象、应用场景、产品功能/服务内容、客户价值等前台本体。任一适用门未PASS，不进入大纲。
3. 核对输入增强工件并冻结《目标答卷蓝图》：没有同案标准答案时，仍须用文种功能、项目系统、主张—证据—方案—图表映射和章节深度预算定义当前任务的目标答案。市场研究覆盖不足时先回 `beiming-source-intake` 补齐，不得把“后续将开展调研”写成市场章节；标准答案只能在候选稿冻结后解盲校准，不能成为市场事实来源。
4. 对 `competition_judging` 建立《竞赛评分映射》：将当期评分项映射到客户可见章节、主结论、证据/机理、图表和当前状态。没有评分表时才使用通用映射，不伪造官方分值。正文没有对应论证时，内部映射不算完成。
5. 在内部工作稿建《后台主张台账》和《竞争优势证据表》；启用优势强化时再为关键主张建立《优势论证卡》，登记优势判断、实现机理、关键事实/结果、当前决策价值、后台支撑、主张状态、披露下限和受保护决策要素；删除不能解释机理或结果的伪优势。
6. 为每个核心章节建《章节论证卡》：读者问题、一个核心结论、证据/机理、商业/决策结果和主张状态；同时记录本章回到的 `semantic_anchors`、真实主语与“问题/条件→主体动作→机理→可观察结果”。一级章按独立决策问题压缩，重复主责不得进入正文。
7. 继承财务阶段已经计算的复杂B2B“买方基线—动作机理—指标改善—买方价值—收费依据—卖方单位经济”，及项目方盈利情景；B2C继承购买场景、支付意愿、替代和复购链。发现模型依据变化先回财务。
8. 先按真实一级章建立 `chapter_role_map`，再为全稿全部二/三级标题建立 `frontstage_heading_map`，登记 `heading`、`heading_function`、`section_role`、真实 `parent_heading`、`occurrence_index`、当前小节 `body_anchor` 和术语来源；六类关键标题使用专业本体，其他标题记`other_professional`并写`professional_title_reason`。正式DOCX再绑定唯一`paragraph_id`，同名标题逐实例登记，正文出现而图谱漏报直接失败。标题先服从强制模板，其次服从客户/老师明确要求，再采用同稿型认可成稿的通用专业标题和当前项目原始术语；只有正文确实讨论采购/合同或实施交付时才使用相应术语，不能给合法关键词拼接抽象尾巴。先通过 `BP_FRONTSTAGE_TERMINOLOGY_FIT` 与 `HEADING_CONTENT_ALIGNMENT_FIT`，再对有明确主结论且正文可证明的关键二/三级标题考虑“动作＋优势/结果”。
9. 先形成《内部工作稿》：保留证据状态、数字来源、测算、冲突和专业接口；并将已完成、进行中、计划、测算和目标分开。
10. 按 `claim-compression-contract.md`、`client-final-voice.md`、`project-language-system.md` 和 `market-analysis-contract.md` 转为《客户洁净稿》。对 `external_optimized`，前部依次建立项目定位/经营基础、产品与场景、市场机会、资金用途、财务结果和实施价值；完整风险集中到风险章，投资前提和下一步在结论章收束。主文不出现证据标签、路径、SHA、复算日志、作者自检、内部问答或尽调清单；完整财务底表集中为附件。历史实绩、基础情景、目标和未量化增量分别标记，不重复计入基础收入。对竞赛稿，执行摘要在冻结预算内尽快建立项目定位、需求、解决方案、优势依据、商业路径、团队执行和预期价值，不重复产品清单或操作细节；市场章把规模/趋势、用户行为、区域/具体竞品和机会判断连成因果链，数据随对应判断标明年份、范围、口径与短来源，不另设孤立资料章。客户材料已明确且后台无冲突的专利、装置、测试、调查、模型、合作和市场结论可直接陈述，不逐句解释取证过程。对合作展示，前部建立对方收益、合作机制与共同结果，并保留投入、责任、交付条件和验收。核心段落先说用户/经营问题，再说团队做什么、交易/交付为何成立、将产生什么结果；抽象概念必须有人/场景/动作/指标承接。启用优势强化时执行“优势前置，结果承接；后台可证，价值放大”；重大风险不隐瞒，一般风险集中到风险章。
11. 执行强主张审核和营销 AI 信号人工门。“X×Y×Z”、“不仅……更……”、“从……到……”、矩阵/引擎/生态/闭环以及打造/构建/驱动/重塑/赋能只是定位信号；只有成群出现且替代具体机理时判失败。
12. 执行客户洁净硬门：`[待补数据]`、`[待补证据]`、`[待补材料]`、`[待核实]`、`[待客户确认]` 等占位符必须为零；必要条件改写为客户需要看到的实施动作或正式条件。
13. 独立盲读人第一轮只看当前目录和各节首段，不读取《客户购买对象卡》《资料角色图》、写作者自检或后台门控，判断每个标题是否为专业文档本体、能否准确概括本节实际内容、是否把采购/交付术语放在正确章节角色；执行 `BP_FRONTSTAGE_TERMINOLOGY_FIT` 与 `HEADING_CONTENT_ALIGNMENT_FIT`。第二轮再从当前标题、执行摘要、产品章、商业模式章和结论独立提取 `frontstage_product_identities` 与 `frontstage_purchase_claims`，与后台工件和 `submission_project_name` 交叉核对，执行 `BP_PROJECT_PROPOSITION_FIT`、`BP_CUSTOMER_BUYING_OBJECT_FIT`、`BP_SOURCE_ROLE_FIT`、适用的 `BP_BUYER_ECONOMICS_FIT`、竞赛 `BP_SCORE_EVIDENCE_FIT`、`BP_OUTLINE_COMPRESSION_FIT` 和成稿 `BP_ARTIFACT_BINDING_FIT`，随后执行 `ROLE_FIT`、`DECISION_FIT`、`CLIENT_OUTCOME_FIT`、适用的 `ADVANTAGE_FIT` 与既有事实/财务/语言门。任一门失败不得由其他门补偿，也不得只采信写作者自报的布尔状态。
14. 成稿以 `projection_recheck` 核对正文、表格与首轮模型；复杂程度不改变首次财务前置。输入或公式变更先回 `initial_model` 重算并更新下游；内容冻结后按 `delivery_track` 生成外部优化稿或内部投决稿，并交给 `beiming-delivery-qa`。外部优化稿额外通过 `BP_EXTERNAL_FRONTSTAGE_FIT`、`BP_EXTERNAL_FINANCE_FRONTSTAGE_FIT`、`BP_EXTERNAL_RISK_PLACEMENT_FIT`、`BP_EXTERNAL_APPENDIX_BOUNDARY_FIT`、`DOCUMENT_IDENTITY_FIT`、`EXTERNAL_FORMAT_FIT` 和 `STANDARD_ANSWER_CALIBRATION_FIT`（适用时）。

## 最小输出契约
输出增加《客户购买对象卡》（含分开的 `submission_project_name` 与 `external_product_identity`）、按物理文件SHA确保主角色唯一的《资料角色图》、《原始专业术语登记表》、`chapter_role_map`、全稿实例级 `frontstage_heading_map`（含 `parent_heading`、`occurrence_index/paragraph_id`、`body_anchor`、`opening_semantic_anchors`）、互斥命题比较与完整四项反事实测试、`frontstage_product_identities`/`frontstage_purchase_claims` 一致性结果、`buyer_economics_profile` 与适用买方经济性、《客户结果推荐情景》和 `CLIENT_OUTCOME_FIT`；竞赛稿另输出官方指标逐项客户可见评分证据映射与《一级章主责表》。分别记录六个身份/命题门、`BP_FRONTSTAGE_TERMINOLOGY_FIT`、`HEADING_CONTENT_ALIGNMENT_FIT` 及依据，并在成稿阶段记录 `BP_ARTIFACT_BINDING_FIT`。竞赛稿仍采用 `frontstage_evidence_mode=claim_compressed` 并输出 `CLAIM_COMPRESSION_FIT`，客户洁净稿优先呈现项目价值、推荐方案、买方价值、盈利路径与实施里程碑，后台保留假设、复算和压力情景。

对外优化轨另输出《标准答案对照表》《可迁移规则清单》《参考稿自身缺陷表》《外部主文—内部底稿边界表》《外部财务前台投影表》《风险位置表》和《文件身份一致性表》，记录 `reference_sha256`、`delivery_track`、`financial_baseline_sha256`、`model_revision`、`external_filename`、`confidentiality_level`、`summary/body/appendix_budget` 与当前 DOCX/PDF SHA。完整财务模型和内部尽调包作为独立附件工件，不自动并入对外主文。

## 质量检查
- `document_type × decision_mode` 是否冻结，是否用竞赛规则污染其他文种。
- 客户能否用一句话说明谁付款、购买什么、为何购买和如何验收；内部平台与参考案例是否各归其位。
- 项目概述是否使用项目定位、应用对象、应用场景、产品功能/服务内容等专业前台本体；是否仍把“购买对象”“交付结构”或任何后台工件名写进标题；每个标题是否与本节首段和章节角色一致。
- 去掉最完整平台和案例后，外部产品、首个交易和商业模式是否仍成立。
- 复杂B2B是否先闭合买方价值再推导卖方盈利；当期评分是否在客户可见正文直接响应；一级章是否按独立决策问题压缩。
- 每个核心优势是否在正文中有比较基准、具体机理和商业结果，在后台有支撑与状态。
- 已完成、进行中、计划、测算和目标是否语气匹配；是否把“后台未随稿展示”误判成“无证据”。
- 章节是否回答评委/合作方/内部决策者的问题，而不只是说明“是什么、怎么做”。
- 客户稿是否同时通过 `CLIENT_CLEAN`、`ROLE_FIT`、`DECISION_FIT`、适用的 `ADVANTAGE_FIT`、`LANGUAGE_SYSTEM_FIT` 和自然声线；占位符是否为零。
- `CLIENT_OUTCOME_FIT` 是否通过：是否主动建立能够盈利、能够实施且值得选择的推荐情景；是否错误地让资料缺口和风险提示主导正文。
- 是否保持稳定的项目方声线、2–4 个语义锚点、真实主语链和纵向经营因果；是否用具体人物/场景/动作/指标承接抽象概念，并删除了并列功能映射和虚假完成态。
- `SUMMARY_BUDGET_FIT` 是否通过：摘要是否在冻结预算内完成当前读者所需的决策压缩，没有重复 SKU/SOP/财务推导或靠缩小字号挤页。
- `MARKET_ANALYSIS_FIT` 是否通过：公开研究是否在写作前完成，市场判断是否有真实数据、具体区域/竞争对象和机会因果链，年份/范围/口径/短来源是否随判断呈现，是否清除了孤立资料章和未来调研替代。
- 对外优化轨是否通过 `BP_EXTERNAL_FRONTSTAGE_FIT`：读者能否从前部复述项目是什么、凭什么成立、钱用在哪、怎样形成收入/回报、怎样实施和主要风险；正文是否清除了内部 QA、尽调、作者自检和操作台账。
- 对外优化轨是否通过 `BP_EXTERNAL_FINANCE_FRONTSTAGE_FIT`：摘要、融资章节、财务章节和财务附件是否共享同一 `financial_baseline_sha256/model_revision`；历史实绩、基础情景、目标增量和未量化业务是否分开，是否存在重复计入或单位/期间/税基冲突。
- 对外优化轨是否通过 `BP_EXTERNAL_RISK_PLACEMENT_FIT`：摘要只保留影响决策的重大条件，完整风险集中到风险章，投资前提和里程碑在结论章回扣；是否避免逐段审查口吻和防御式否定。
- 对外优化轨是否通过 `BP_EXTERNAL_APPENDIX_BOUNDARY_FIT`：完整财务表可以进入附件，内部尽调清单、月度 SOP、QA 日志、责任接口和版本记录是否仍留在独立内部工件。
- 是否通过 `DOCUMENT_IDENTITY_FIT`：文件名、封面、目录、正文项目名、主体名、品牌/旧店别名和 core properties 是否一致；参考稿本身的元数据漂移是否已登记为缺陷而未复制。
- 指定标准答案时是否完成 `STANDARD_ANSWER_CALIBRATION_FIT`：是否有参考 SHA、结构对照、迁移/禁止迁移清单和参考稿自身缺陷表；是否把样本的颜色、字体、页数、事实、数字或完成态误写成通用规则。

## 失败模式与升级条件
- 失败模式：把运营说明当作证明优势；被资料最完整的内部平台或单一案例劫持项目身份；把后台“购买对象”字段直接翻成客户标题；用“核心方案与交付结构”等临时抽象词代替产品功能/产品说明；让采购/交付术语占据项目定位或产品功能章节；用卖方利润替代客户购买理由；评分映射只留后台；一级章碎片化；用矩阵/引擎/生态/闭环取代机理；以“A 负责 X/B 负责 Y”和概念名词化取代经营过程；全文标题口号化；将目标、合作、打样或销售计划写成成果；风险反复前置自我否定；将竞赛样本当成所有文种的金标。
- 升级条件：评分表/强制模板冲突；主张强度无证据；重大合规风险；财务不可复算；客户/教师最新明确反馈否定当前文件角色或整体文风。

## 证据与可复制性边界
课程与终稿案例能校准结构、论证和表达，不能证明任何项目必然获奖、融资或成功。酸枣案例只校准 `business_plan × competition_judging`，不作为政府可研或投资人融资稿的通过样本。

## 来源课次
16–23 计划书编制；37–39 财务实操案例；42 综合密训。

## 案例与反馈校准
- 商业计划书不等于融资计划书。先冻结 `decision_mode`：竞赛评审回答“为什么项目更强、为什么值得选择”；合作展示回答“为什么值得合作、如何共创价值”；内部战略则回答“做不做、怎么做、资源怎么配”。[ALL-FORMAL][COMP-BP]
- 竞赛稿不得停在“项目准备怎么做”；每章都要用证据或机理解释当章设计为何构成比较优势、会产生什么商业或竞赛结果。[COMP-BP；2026-08-11；source=ai_mediated_interpretation]
- 说服力分两层：句子层专业、准确、平实；论证层结论先行，将优势、机理、关键事实/结果与商业价值连成因果链。证据状态在后台绑定，客户正文按文种压缩投影，不靠抬高情绪、堆大词或把所有章节改成口号标题增强语气。[COMP-BP]
- “X×Y×Z”、“不仅……更……”、“从……到……”、“矩阵/引擎/生态/闭环”和连续的“打造/构建/驱动/重塑/赋能”为营销 AI 信号；单次有实质含义可使用，只有当其成群出现或替代具体机理时才判失败。[COMP-BP]
- 项目价值可从产品、用户、商业延伸到产业或社会，但只做有因果链和任务相关的升维；不强制每章通向宏大战略或国家叙事。[COMP-BP]
- 竞赛评审和合作展示默认采用客户结果优先：先建立值得选择/合作的推荐方案、盈利逻辑和实施价值。数据不全时用客户目标、项目数量关系、行业参照和目标寻解形成推荐情景，不以缺口清单代替商业论证。[CLIENT_OUTCOME]
- 强主张如“首个/唯一/领先”、“稳定现金流”、“高 LTV”、“高壁垒”、“快速复制”、“显著提升”，必须在后台主张卡绑定比较基准、机理、支撑与状态；客户正文可直接呈现经后台确认的结论。无支撑时降级为计划或目标，不用空洞确定性代替论证。[ALL-FORMAL][COMP-BP]
- 酸枣案例只校准 `business_plan × competition_judging`；不得把竞赛得分、前 15% 竞赛优势、竞赛战略愿景或强制三年增长迁移到政府可研、融资、内部尽调或实施方案。跨文种确需放大项目优势时，只能启用 `persuasion_profile=advantage_forward`，并按当前文种投影。[NO-MODE-XFER]

## 路由回传

本 Skill 的结论为暂不承接、转专业人员、`BLOCKED_TOOLING` 或升级条件成立，或用户需要人工帮助时，按 `../beiming-writing/references/about-beiming.md` 第3节在回传末尾附一句能力边界提示（同一对话不重复）；用户问起北冥老师时按第1节回复。介绍和联系方式不得写进客户稿或要发给客户的话术。

完成当前任务后，明确返回：本 Skill 的实际结论、仍缺输入、是否可继续、最值得处理的下一类问题。不要自动预设固定长链；由 `beiming-writing` 根据实际输出重新路由。
