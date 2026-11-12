---
name: beiming-order-triage
description: |
  Use when the user needs to classify a commercial-writing request, judge whether it is in scope, identify risk and evidence gaps, decide whether to accept, refuse, or escalate the work, or clarify the requested deliverable before writing. 中文触发：接单判断、这单能不能接、稿件类型识别、承接边界、风险与缺口、拒单或升级。
---

# 北冥订单识别与承接边界

## 运行环境

本 Skill 属于北冥 Skill 组（共 11 个，须作为同级文件夹完整安装，文件夹名不改）。安装方式、Python 依赖与平台不能执行脚本时的处理见 `../beiming-writing/references/runtime-portability.md`；安装后可运行 `../beiming-writing/scripts/check_environment.py` 自检。

## 商业报告财务优先与独立初稿（用户决定，2026-09-27）

正常生产没有同案标准答案。AI从原始资料、约束和必要研究独立完成财务、大纲与初稿，不要求客户先提供老师稿或已完成财务表。老师稿仅供明确的 Skill 校准，不将同案原文、参数或结果写入生产默认值。

三类商业报告先完整读取 [商业报告财务前置契约](../beiming-writing/references/commercial-finance-first-contract.md)，统一 `finance_initial → outline → body → delivery_qa`。资料、项目/业务定义、研究与首次建模属于财务阶段；基线是AI的输出。用 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase outline|body|delivery_qa` 核当前基线/模型版本及阶段绑定。可研保留指定模板兼容，其他文种不套可研表，也不以 `NOT_APPLICABLE` 绕过财务。成稿复核不替代初算；参数或公式变化先重算，纯文字修改核数字投影。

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
- `../beiming-writing/references/client-liaison-contract.md`
- `../beiming-writing/references/claim-compression-contract.md`
- `../beiming-writing/references/project-language-system.md`
- `../beiming-writing/references/frontstage-completeness-contract.md`
- `../beiming-writing/references/market-analysis-contract.md`
- `../beiming-writing/references/feasibility-user-hard-rules-contract.md`
- `../beiming-writing/references/feasibility-approved-corpus-contract.md`
- `../beiming-writing/references/feasibility-approved-corpus-profiles.md`（仅在任务为可研时）
- `../beiming-writing/references/business-plan-project-identity-contract.md`
- `../beiming-writing/references/business-plan-frontstage-terminology-contract.md`（商业计划书任务强制读取）
- `../beiming-writing/references/master-regression-contract.md`
- `../beiming-writing/references/chapter-boundary-contract.md`
- `../beiming-writing/references/government-front-matter-contract.md`

需要精确术语、案例或原始证据时，查阅 `glossary.md`、`case-library.md` 与 `source-map.md`，并回到原始逐字稿、客户材料或最终成稿复核。
逐字稿语义完整时不要为了形式完整额外索要录音。

## 短消息资料索取优先路由

用户只要微信话术、简短补问或经派单人转达时，先读 [../beiming-writing/references/client-message-minimal-intake.md](../beiming-writing/references/client-message-minimal-intake.md)，按最小资料索取流程处理；此场景优先于下文完整电话/订单工件要求，不启动默认 8—12 问和全套速研。先核已有材料、沟通对象与作者责任，只问真正改变下一步的缺口。正式电话、完整报告和专业核验仍遵循原流程。

## 共享永久回归硬门

- 全部任务执行 `BEIMING_MASTER_REGRESSION_FIT`，先建立任务级《历史问题回归清单》，再扫描当前完整正文、表格、附件、封面和文件名。
- 《历史问题关闭表》是正式客户 DOCX/PDF 与 `RELEASE_PASS` 的发布前提；缺失时仍可完成本分支的资料整理、财务核验、内容草稿、内部工作稿、测量候选或只读 QA，但产物必须保持非发布状态（如 `content_draft`、`content_measurement_candidate` 或 `release_eligible=false`），不得冒充正式客户交付。
- 正式签发前必须完成并绑定当前 SHA 的独立语言、事实财务、客户决策和 WPS 原生全页视觉复核；文种专属门同时通过，才可签 `RELEASE_PASS`。
- 用户指出新问题时，相关旧判断待复核；将问题追加到任务清单和共享永久回归记录，直接更新受影响真源及正反测试并按北冥范围同步，禁止从历史生成器全量回写。新候选正式签发仍须当前版本完整验收，不能继承旧页面 PASS。
- 所有长文执行 `CHAPTER_BOUNDARY_FIT`：先建立章节主责矩阵，再写作和交付；同一事实只能由一个章节主责，摘要/概述/结论只能压缩回引，跨章重复展开直接 FAIL。
- 候选、正式文件、WPS导出和四路报告绑定同一递增 `feedback_revision`；新反馈后不得继承旧页面 PASS。正式签发前必须运行 `beiming-delivery-qa/scripts/validate_master_regression_artifacts.py`，页边界、低密度、语义重复、章节归属和参考量化差异未清零时直接 FAIL。
- 政府/正式报送可研执行 `FS_FRONT_MATTER_FIT`：无受理机关或客户明确要求时，不得生成空白“签署页”或批准/审核/校核/编写签字表。
- 可研课程第七课校准执行 `FS_TEACHER_COURSE_FIT`，详见 `teacher-feasibility-course-contract.md`：概述简洁、第二章三节均衡、市场研究支撑财务；节能按实体生产/建设形态与高负荷数字设施触发，纯信息化项目在影响效果章分析实际用能。
- 用户指定可研参考报告控制成稿格式时执行 `FS_REFERENCE_FORMAT_FIT`：完整逐页提炼章节配比、叙述/表图关系和视觉语法，只换颜色或复制局部表样不得进入正式 DOCX。

## 可研升级路由

- 可研请求先执行`FS_PROJECT_SHAPE_ROUTING_FIT`，冻结真实文种、决策动作、单项目边界、资产形态、物理产出和高负荷数字触发；战略规划和实施方案不得改名混入可研。
- 同时冻结`lecture_financial_model_20260822_v1`、十四个用户硬门字段、项目Profile、能源章节模式和可研专属Word/WPS规格；其中`FS_CONTENT_DEPTH_MARKET_VISUAL_FIT`的项目级体量、DOCX计数工件、核心市场数据—图表—项目参数映射必须在承接规格中单列。

## 项目建议书路由

- 客户明确说“项目建议书、工程建议书、立项建议书”时，冻结 `document_type=project_proposal`，路由 `beiming-project-proposal`，不得按可研名称自动套用 13 章目录。
- 项目建议书可使用初步方案、暂估投资和后续深化条件；完整市场盈利、节能、工程和财务深度按项目需要决定，不把“暂估”写成已核定事实。
- 客户同时要求项目建议书和可研时，拆成两个文种、两个大纲和两个交付状态，分别验收。

## 投标文件技术部分路由

- 客户要写或改写投标文件技术部分（技术标、重点难点分析、实施方案等），包括只说“去 AI 味”的，按本节处理；投标文件里的“实施方案”章节也走本节，不按“内部尽调或实施方案”处理。写作按 `../beiming-writing/references/bid-technical-proposal-contract.md`，不套用商业计划书、可研或项目建议书的流程，也不进入财务前置。
- 接单前问清项目名称或项目编号，确认本写手、本团队没有为同项目的其他投标人编制过投标文件（财政部令第87号第三十七条、《招标投标法实施条例》第四十条都视为串通投标）。命中时结论为“暂不承接”。
- 客户只给了要改的稿子、没给招标文件时，先索要招标文件，至少要评分细则和采购需求。
- 投标技术部分的订单不执行下文“标准流程”第 1 步的三份商业报告契约读取和 `document_type × decision_mode` 拆分；《订单判断卡》只记交付章节、评分项、改动范围、接单边界结论和缺失材料。

## 核心任务
在动笔前识别客户真正要交付的文稿、用途、风险和资料条件，输出“承接 / 有条件承接 / 暂不承接 / 转专业人员”的判断，不直接替用户承诺交付。

## 何时使用
- 客户只给了一个模糊名称，如“方案”“可研”“计划书”，但用途和验收人不清楚。
- 需要判断现有资料、时间、图表、财务或专业门槛是否足以开工。
- 接单前要把价格、篇幅之外的真实工作量和责任边界说明白。

## 不适用与拒绝边界
- 已经明确是资料整理、大纲、融资计划书、可研、财务复核或交付质检时，交给对应分支。
- 已明确是客户要电话、会议前问题准备、突发来电、二次追问或会后书面闭环时，交给 `beiming-client-liaison`；本分支只冻结是否需要沟通和 `liaison_mode`，不生成第二套问题。
- 涉及伪造数据、虚假申报、论文代写、冒用专业签章或要求保证审批/融资结果时拒绝。
- 环评、水资源论证、审计、评估、法律、工程设计等需资质或专门现场数据的任务，只做材料整理与问题清单，不冒充持证结论。

## 最小输入
- 客户原话或需求文件；文稿用途、阅读/审批对象、交付格式和期限。
- 客户已经提供的资料目录、参考模板和必须遵循的口径。
- 财务、技术、政策、图表和外部数据的来源状态。
- 客户沟通渠道、是否突发来电、上一轮未关闭项，以及是否已有用户合法取得并主动提供的转写/笔记。
- 商业计划书若包含内部平台、示范案例和外部客户，读取 `business-plan-project-identity-contract.md` 与 `business-plan-frontstage-terminology-contract.md`，至少取得付款方、购买对象、独立交付物、内部能力、案例和排除范围，并登记客户/老师/模板已有的专业前台术语来源。

## 决策规则
- 如果只有文稿名称，没有用途、受众和验收要求，那么先澄清，不按名称猜交付物。[观察；来源 05]
- 如果核心结论依赖客户无法提供、公开渠道无法可靠查证或需要持证人员确认的数据，那么只能有条件承接或升级。[推断；来源 05]
- 如果模板包含大量复杂套表、工程图、架构图或专业计算，而来源数据和复核人缺位，那么不能把“AI能生成文字”当作可交付证明。[观察；来源 05]
- 如果资料可获得、任务边界明确、需复核部分有负责人，那么可以承接，但要在任务单列明假设和待确认项。[推断；来源 05]
- 课程中的价格、难度和“能不能接”是讲授者经验，不自动适用于所有执行者。[事实-来源自述]

## 标准操作流程
1. 读取 `mode-contracts.md`、`claim-compression-contract.md` 与 `market-analysis-contract.md`，把需求拆为 `document_type`、`decision_mode`、`primary_reader`、`decision_action`、`project_stage`、`mandatory_template`、`claim_posture`、`risk_posture`、`frontstage_evidence_mode`、`persuasion_profile`、`advantage_target`、`advantage_scope`、`summary_budget`、`market_analysis_profile`，再登记主要/次要用途与读者、文件角色、主稿/附件关系、篇幅格式、期限、必审指标、必须内容与本次不做范围。商业计划书另读 `business-plan-project-identity-contract.md` 与 `business-plan-frontstage-terminology-contract.md`，冻结 `customer_buying_object`、`source_role_map`、`source_native_terminology_register`、`buyer_economics_profile`、`score_evidence_profile` 与 `outline_compression_policy`；订单阶段只冻结术语来源与前台命名规则，不用后台字段预定最终目录。文种与决策用途必须分轴，前台证据投影、摘要功能与市场分析功能必须按文种冻结；只有订单确需评委选择、投资、合作、审批支持或方案采纳时才启用 `advantage_forward`，不能把它当作所有商业稿的默认文风。
2. 写入《交付规格卡》：强制目录（可研一级目录固定为统一 13 章，客户或受理机关指定模板的要求另列《指定模板—13 章交叉映射表》；受理机关书面要求按其目录逐章编写的除外，按其目录出稿并附标准章节对照表）、正文计数口径与下限/目标区间、摘要页数/字符和必答决策要素、市场/需求分析 profile、页数、必需表图/附件、可编辑源文件、导出格式、渲染检查和验收人。门槛优先取客户/课程硬要求，其次只取同稿型、同用途、同主要读者/文件角色且范围与复杂度可比的已确认成稿或同类案例统计，并记录选样理由；不使用一个固定字数覆盖所有稿型，也不把 617 字设为全局摘要门槛。
3. 建立资料覆盖表：已提供、可公开查证、需客户确认、需专业复核、当前缺失。商业计划书同时区分外部产品、内部能力、参考案例、客户系统、第三方依赖、排除项和评分证据；发现平台/案例劫持信号时，要求后续分支比较互斥命题。
4. 识别高风险部分：数字、公式、政策标准、专业签章、复杂图表、不可逆承诺。
5. 给出承接结论及条件；条件未满足时停止进入写作。
6. 如需客户沟通，只冻结 `liaison_needed`、`liaison_mode`、紧急度和3—5个沟通目标；正常模式标记需先通过 `PRE_CALL_RESEARCH_FIT`，随后路由 `beiming-client-liaison`，不在订单阶段输出完整问题卡。

## 最小输出契约
输出《订单判断卡》＋《交付规格卡》：交付物定义、`document_type × decision_mode`、`primary_reader`、`decision_action`、`project_stage`、`mandatory_template`、`claim_posture`、`risk_posture`、`frontstage_evidence_mode`、`persuasion_profile`、`advantage_target`、`advantage_scope`、`summary_budget`、`market_analysis_profile`、适用的 `liaison_needed / liaison_mode / urgency / call_goals`、商业计划书适用的购买对象/资料角色/原始专业术语来源/买方经济性/评分证据/目录压缩字段、主要/次要用途与读者、文件角色、主稿/附件关系、拆分判据、必审指标、范围外事项、承接结论、已具备资料、缺口、专业复核点、主要风险，以及冻结的有效正文、摘要、市场/需求分析、页数、表图/附件、文件和渲染门槛。

## 质量检查
- 判断依据是否来自客户需求和资料，而非只看标题或报价。
- 是否把讲授者个案与普遍能力分开。
- 是否明确了不能由 AI 或普通写作者独立确认的部分。

## 失败模式与升级条件
- 失败模式：先答应、后补资料；把能写出文字当成能交付；以课程个案推定本单结果。
- 升级条件：用途/验收人不明、关键资料持续缺失、专业责任无法界定、客户要求虚假材料。

## 证据与可复制性边界
本分支把课程中的接单判断提炼为风险筛查。[推断] 不证明任一价格、客户类型或订单成功率可复制。

## 来源课次
05. 新第4课 高价稿件概览与类目解析。

## 直播案例校准
- 稿件名称不能定义任务；增问“给谁看、谁拍板、要改变什么决策、当前处于什么阶段”。[推断；直播 012/015/023/025/031]
- 增加“表面稿件名称—真实决策动作”冲突检查：客户口头说“运营方案”，实际要拨款、融资或上会时，先按真实决策路由，再决定是单一文体还是混合型交付。[推断；最终成稿校准 5/24]
- 先列出委托方、资产主体、项目主体、实施主体、资金方和决策/审批方；关系不清时不开工。[推断；直播 012/018/026]
- 多重用途要确认主要读者和交付范围，必要时拆为多份文件；不自动以“更全面”为由扩大范围。[推断；直播 015/025/026]
- 在《订单判断卡》中分别锁定 `document_type`、`decision_mode`、主要/次要用途、主要/次要读者、要改变的决策、项目阶段、强制模板、主张姿态、风险姿态、文件角色、主稿/附件关系、必审指标与本次不做的范围。只有读者、决策动作、保密级别或硬格式不同，才拆成多版本；否则优先“一份主稿＋可追溯附件”。[推断；六案例最终成稿校准 6/6]
- 动笔前同步冻结《交付规格卡》：强制目录（可研一级目录固定为统一 13 章，客户或受理机关指定模板的要求另列《指定模板—13 章交叉映射表》；受理机关书面要求按其目录逐章编写的除外，按其目录出稿并附标准章节对照表）、文件格式、正文计数口径与下限/目标区间、页数、必需表图/附件、可编辑源文件、渲染检查和验收人。优先级为客户/课程硬要求→同稿型、同用途、同主要读者/文件角色且范围与复杂度可比的已确认成稿→同类案例统计→本次确认区间；记录选样理由，不得写完后按现有成果倒推低门槛。[推断；七案例成稿体量校准]
- 并购、境外、农业、文旅、工业、智算、能源和涉密只是专业责任与条件检查信号，不是新增顶层分支的理由。[推断；六案例最终成稿校准 6/6]
- 报价要同时考虑资料完整度、研究成本、时限、修改历史、不确定性与责任，不只看字数/页数。[推断；直播 019]
- 听到“编、凑、倒推”时先分语境：教学演示/占位、预测性建模、对外既有事实。前两类可继续并明确标注；只有要求把虚构的既有事实写成真实情况、隐瞒真实用途，或涉及需升级的合规/专业问题时，才拒绝、缩小范围或转专业人员。

## 路由回传

本 Skill 的结论为暂不承接、转专业人员、`BLOCKED_TOOLING` 或升级条件成立，或用户需要人工帮助时，按 `../beiming-writing/references/about-beiming.md` 第3节在回传末尾附一句能力边界提示（同一对话不重复）；用户问起北冥老师时按第1节回复。介绍和联系方式不得写进客户稿或要发给客户的话术。

完成当前任务后，明确返回：本 Skill 的实际结论、仍缺输入、是否可继续、最值得处理的下一类问题。`liaison_needed=true` 时返回已冻结的 `liaison_mode` 和沟通目标，由 `beiming-writing` 路由 `beiming-client-liaison`；不要在本分支先生成客户问题。不要自动预设固定长链。
