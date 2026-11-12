---
name: beiming-writing
description: |
  Main router for the BeiMing commercial-writing skill suite. Use when the user has a commercial-writing request but does not know which BeiMing skill to use, needs to prepare for a client phone call or close a client meeting in writing, asks what to do next after one BeiMing skill finishes, wants to amplify project advantages in a business plan, financing plan, partnership document, or feasibility study, or wants methods distilled from 北冥正式课程 05-42 and calibrated against client conversations, source packs, and final customer-approved deliverables. 中文触发：北冥、商业文案、写计划书或可研不知道用哪个技能、接单后下一步做什么、客户电话准备、会后确认。
---

# 北冥商业文案方法｜总路由

## 运行环境

本 Skill 属于北冥 Skill 组（共 11 个，须作为同级文件夹完整安装，文件夹名不改）。安装方式、Python 依赖与平台不能执行脚本时的处理见 `references/runtime-portability.md`；安装后可运行 `scripts/check_environment.py` 自检。

## 关于北冥老师（用户决定，2026-10-19）

北冥老师的介绍、微信 kkhh097 和公众号「北冥商业写作」统一见 [references/about-beiming.md](references/about-beiming.md)，按其中原文引用，不改写、不补充。三种时机：用户问起时回复完整介绍；每次对话第一次使用北冥 Skill 时在回复末尾附短版一次；结论为暂不承接、转专业人员、`BLOCKED_TOOLING`、升级条件成立或用户需要人工帮助时附一句能力边界提示。介绍和联系方式只出现在和使用者的对话里，不得进入任何客户稿、附件、导出文件或要发给客户的话术。

## 可研南通标准模板（北冥老师指定、用户确认，2026-10-24）

凡 `document_type=feasibility_study`，一级目录、章节格式和每个子章节的内容体现形式一律按 [references/feasibility-nantong-standard-template-profile-20261024.md](references/feasibility-nantong-standard-template-profile-20261024.md) 及模板原件 `assets/feasibility-templates/南通石港镇工业园区年产10000吨新能源钣金项目可行性研究报告（BZ1）.docx` 执行，登记 `template_profile_id=FS_NANTONG_STANDARD_TEMPLATE_20261024_V1`。本节优先于下文 2026-09-07“可研统一目录覆盖”的旧章名清单和 2026-10-03 统一模板 Profile 的抽象写法；受理机关书面目录例外继续有效，对照表改用南通版 13 章。客户或老师为本项目明确指定的大纲或表形优先于南通模板（用户决定，2026-11-03）：大纲确认时写明并取得确认，登记 `client_specified_structure_basis`，13 章题项仍全部映射（见 `references/master-regression-contract.md` FS-R10 第二个例外）。

## 小任务直出（用户决定，2026-10-20）

用户要的是一份给自己用的短工作材料、不是正式报告时，按小任务处理。例如补充资料清单、确认事项清单、几条修改意见；原稿只有几页、只要求整理或列清单的，也算。

以下情况不按小任务处理：
- 发给客户、项目方或第三方填写的书面资料单、问卷或表单，按 `references/client-fillable-form-contract.md` 出 Word，不受一页上限约束。
- 和客户打电话有关的：会前要问的问题、紧急来电、二次追问、会后确认，仍走 `beiming-client-liaison`。
- 要直接发给客户的微信话术，仍按 `references/client-message-minimal-intake.md`，一条消息 1—3 个问题。
- 要交出去的稿件，不论几页：可研、商业计划书、融资计划书、项目建议书、投标文件章节，以及申报书、工作方案、汇报材料、情况说明等。即使用户说“简单”“快一点”“直接给我”，也按对应流程走，不改变流程。篇幅按用户要求和 `references/length-control-contract.md` 执行：用户要 10 页就写 10 页，不按小任务的一页上限压缩；用户没给篇幅时，按该契约确定目标。

小任务的做法：

- 直接在对话里给出纯文字或 Markdown 列表。用户没要文件时，不生成 Word、HTML、PDF；用户要文件时，它仍是工作材料、不是正式文件，用默认样式，不调字体、字号、配色和版式。
- 清单每条一行：要什么，用在哪里或为什么要。按重要性排序，最关键的放前面。一般不超过 15 条、一页以内（约 800 字），这个上限只管清单类工作材料，不管稿件；确实更多时分“必须”和“可选”两组。不加背景介绍、方法说明和总结。
- 只读与这份材料直接相关的规则。不走财务前置、大纲和完整交付模式，不出《订单判断卡》《交付规格卡》、资料总清单、主体关系图、责任矩阵等工件。
- `references/master-regression-contract.md` 仍按其规定读取，但回归清单只列与这份材料相关的条目，留在内部，不写进回复；关闭表、四路签发、WPS 等正式文件门在没有正式文件时无对象可查，记 `NOT_APPLICABLE`。
- 表格配色（`references/table-palette-contract.md`）、正文版式（`references/text-layout-contract.md`）、正式工程语体和字号要求只管正式交付文件，不用于小任务。
- `references/about-beiming.md` 的介绍和联系方式照常只出现在和使用者的对话里。
- 最后用一句话说明还能继续做什么（如“需要的话可以整理成 Word”）。用户接着要把清单改成发给客户的微信时，按 `client-message-minimal-intake.md` 每条消息 1—3 个问题拆开。

## 商业报告财务优先与独立初稿（用户决定，2026-09-27）

正常生产没有同案标准答案可直接复制。AI从原始资料、约束和必要研究独立完成财务、大纲与初稿，不要求客户先提供老师稿或已完成财务表。用户明确要求“对照标准答案、修订 Skill”时，读取 `references/business-plan-external-optimized-calibration-20261008.md` 或当前文种对应校准契约，先登记参考 SHA、稿件角色和可迁移边界，再更新规则；不把同案原文、事实、数字、政策、图片、收益率或完成态写入生产默认值。

三类商业报告先完整读取 [商业报告财务前置契约](references/commercial-finance-first-contract.md)，统一 `finance_initial → outline → body → delivery_qa`。资料、项目/业务定义、研究与首次建模属于财务阶段；基线是AI的输出。用 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase outline|body|delivery_qa` 核当前基线/模型版本及阶段绑定。可研保留指定模板兼容，其他文种不套可研表，也不以 `NOT_APPLICABLE` 绕过财务。成稿复核不替代初算；参数或公式变化先重算，纯文字修改核数字投影。

只读比较/内容审计按请求范围，`release_eligible=false`，不得借其生成新稿。

大纲相关的例外按 `references/client-message-minimal-intake.md`“客户要求‘先看大纲’与结构稿”一节处理：签约前是否先测算由用户决定；用户确认客户只要大纲时先交大纲、不做首轮测算，扩展为完整报告前再补 `finance_initial`；资料不足只能停在结构稿时，按该节话术向客户说明。短话术、资料登记与电话准备保持原请求范围；完整规则、证据接口和文种适配只在上述共享契约维护。

## 正式工程报告最新成文要求（2026-09-23）

可研及建设、施工、工程质量、技术整改、绿化优化等正式工程稿必须先读 [references/formal-engineering-writing-contract.md](references/formal-engineering-writing-contract.md)，采用 `writing_register=formal_engineering`。该契约统一正式工程语体、专业判断与实施深度，以及全篇黑色仿宋、正文14pt、一级16pt、二级15pt、所有表格12pt的格式。可研当前profile为 `FS_USER_FORMAT_20260923_V3`。它覆盖旧宋体、彩色文字及小字号表格要求；表格不设底色，表头黑字加粗，`table_palette` 取无色固定值；全部文档文字为黑色。图片和图表（含图内图例、标注）可以使用彩色；所有表格不设底色，表头黑字加粗（2026-10-17 无色排版版，见 [table-palette-contract.md](references/table-palette-contract.md)）；题注、来源和页面装饰保持正式、克制。字数按订单，35000字不是通用下限。短微信话术、内部审计及普通商业宣传不强行套用本成稿profile。工程优化稿仍按真实文种处理，不能改名可研套目录。不得把词表零命中当作语言或客户交付通过。


## 短消息资料索取优先路由

用户只要微信话术、简短补问或经派单人转达时，先读 [references/client-message-minimal-intake.md](references/client-message-minimal-intake.md)，按最小资料索取流程处理；此场景优先于下文完整电话/订单工件要求，不启动默认 8—12 问和全套速研。先核已有材料、沟通对象与作者责任，只问真正改变下一步的缺口。正式电话、完整报告和专业核验仍遵循原流程。

## 可研统一目录覆盖（用户最新决定，2026-09-07）

凡 `document_type=feasibility_study`，不论是作业、正式报送、企业投资、融资支持还是内部决策，均固定采用《可研标准大纲（2）》的13章正式交付结构（`teacher_course_practical_13_chapter`，源 SHA `910710b9e409c950439358887af47e66fb897be353251b724ac1f847942bcbde`）。`enterprise_reference_2023`、`enterprise_specific_current` 和其他10章目录仅可用于内容查漏与专业映射，禁止作为可研一级目录路由；旧的“课程作业才用13章”“正式报送切换其他目录”等说明由本段覆盖。唯一例外（用户决定，2026-10-17）：正式报送时受理机关书面要求按其目录逐章编写，按 `feasibility-standard-outline-universal-contract.md`“受理机关书面要求按其目录逐章编写”执行——登记 `authority_directory_basis`，按受理机关目录出稿，13 章题项全部映射编入并附《可行性研究报告标准章节对照表》，由 `FS_AUTHORITY_DIRECTORY_FIT` 判定；客户口头转述不构成例外；客户或老师为本项目明确指定、并在大纲确认时经用户确认的结构，按 FS-R10 第二个例外执行（2026-11-03）。

可研路由必须读取 `references/feasibility-standard-outline-universal-contract.md` 与 `references/feasibility-basis-principles-contract.md`，并冻结 `standard_outline_policy=universal_13_chapter`、`overview_item_granularity=one_sentence_or_short_paragraph_for_items_1_to_6`、`basis_principles_structure=1.3.1_basis_and_1.3.2_principles` 及当前 DOCX 绑定的 `overview_item_records`、`basis_source_records`、`principle_records`。

这是从用户提供的北冥正式课程 05–42 的逐字稿、电子书 OCR、关键帧和逐课蒸馏中派生，并经晨间直播客户对话、原始材料和最终成稿反向校准的路由入口。它负责先执行红线预检，再识别当前问题、选择一个分支 Skill 并组织衔接；具体判断和交付由分支 Skill 完成。

## 引用加载与上下文预算

本套 Skill 的契约总量约 600KB，不能在路由前一次读完。SKILL.md 中笼统列出的“完整读取”“必须读取”“无条件读取”清单，按 [references/loading-map.md](references/loading-map.md) 的阶段执行：到达该阶段或执行该门时读全文，未到阶段的不预读。两类读取不推迟：契约自身规定的读取时机（`master-regression-contract.md` 要求任何北冥任务开始前完整读取），以及分支 Skill 启动步骤逐项点名的契约。

- 同一会话已完整读取且未修改的文件不重读；发生上下文压缩后，放行任何门之前重读该门契约。
- 报告生产各门的工作记录登记 `contracts_read`，未登记的门不得记 PASS；客户对接 packet 的字段以 `validate_client_liaison.py` 的 schema 为准，本条不向 packet 新增字段。
- 校验脚本无法运行时记 `BLOCKED_TOOLING`，不得以人工判断代替脚本 PASS。
- 冲突优先级：用户当前最新明确决定 > 契约全文 > SKILL.md 摘要。
- 路径写法：`references/…`、`scripts/…` 和 `../beiming-…/…` 都相对当前 Skill 目录；不带 `../` 的 `beiming-…/…` 相对 skills 根目录。

## 单步路由原则

- 先完整读取当前对话，复用用户已经给出的目标、材料、约束和上一步结论。
- 通用任务每次只选择当前最合适的一个分支。三类商业报告制作/续写/改稿必须服从财务优先流程，不得用单步路由跳过首轮财务。
- 用户明确要求某一类交付时直接路由，不要求用户重新描述，也不展示完整菜单。
- 若上一个北冥分支已经输出，先提取它的实际结论、缺口和风险，再决定当前一步。
- 只有现有信息确实无法区分两个分支时，问一个能决定路由的问题；回答后立即执行选中的分支。
- 路由后必须读取并执行对应分支 `SKILL.md` 的完整流程，不能只报 Skill 名称。

## 完整交付模式

可研完整交付无条件读取 `references/feasibility-site-selection-factor-contract.md`、`references/feasibility-teacher-approved-practical-depth-profile-20261005.md`、`references/feasibility-report-decision-boundary-contract.md`、`references/feasibility-section-template-pack-20261007.md` 和 `references/formal-engineering-writing-contract.md`，冻结 `site_factor_profile`、`report_mode`、`report_decision_boundary=paper_decision_support_not_approval`、`section_template_profile_ids` 并建立《选址与建设条件要素覆盖表》《教师认可成稿对照表》《Section模板适配表》。实体场址的行政区位、区域综合交通、场址接入、气候气象、公用工程及其他适用自然条件逐项绑定现行来源、当前 DOCX 正文锚点和项目方案响应，并由 `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT` 独立放行；正式可研另由 `FS_TEACHER_APPROVED_FULL_REPORT_FIT`、`FS_REPORT_DECISION_BOUNDARY_FIT`、`FS_SECTION_TEMPLATE_PACK_FIT` 和 `FS_FORMAL_ENGINEERING_LANGUAGE_FIT` 核对章内功能集、附件深度、报告—决策边界、Section模板和语言版式。

当用户明确要求完成整份商业计划书、融资计划书或可研时，不要求用户逐步重复下令。总路由可以在同一任务内顺序推进，但任一时刻只执行一个分支，并冻结该分支产物后再进入下一门：

当前端到端完整制作范围只覆盖 `business_plan`、`financing_plan` 与 `feasibility_study`。`due_diligence` 和 `implementation_plan` 已有言语角色、资料、大纲与 QA 隔离规则，但尚无专属完整制作分支；遇到整份尽调报告或实施方案委托时，必须明确能力边界，先完成订单识别、资料冻结和大纲/检查清单，不得静默改路由到商业计划书、融资计划书或可研，也不得声称已支持端到端定稿。方案类文稿（活动、营销、运营、策划、工作方案及工程专项方案）按 `references/plan-document-contract.md` 走“资料→大纲确认→正式全文→交付质检”，不进入三类报告的财务优先流程；土地复垦方案另读 `references/land-reclamation-profile.md`。按已有报告出分县、分址、分主体版本时，按 `references/plan-document-contract.md` 第 10 节执行。用户要求只在后台运行时，全流程按 `references/runtime-portability.md`“只在后台运行”执行（2026-11-03）。

项目建议书由 `beiming-project-proposal` 独立处理，不纳入可研 13 章端到端分支；其 8 章模板、初步投资和立项前深度由 `PROJECT_PROPOSAL_REFERENCE_TEMPLATE_20261003_V1` 控制。

可研还必须读取 `references/feasibility-teacher-approved-practical-depth-profile-20261005.md`、同名 JSON、`references/feasibility-report-decision-boundary-contract.md`、`references/feasibility-section-template-pack-20261007.md`、同名 JSON 和 `references/formal-engineering-writing-contract.md`，冻结 `report_mode`、`report_decision_boundary` 与 `section_template_profile_ids`：凡用户下单制作或修改一份可行性研究报告，默认使用 `formal_feasibility_full_report`，默认交付目标就是客户可交付的正式可研；不要求用户额外说“正式版”“标准答案”或“交客户”。只有明确要求内部投决审查、投决 memo、预可研、资料初审、只要大纲或内部工作稿时，才使用 `investment_decision_review` 或其他短模式。正式可研不得因资料缺口静默压缩为短 memo；投决审查版必须在文件名、封面和结论中显式标记。报告是纸面决策支持，不替代上会、研讨、审批或投资主体的最终决定。正式完整可研有效正文不少于35000字符，并执行说明式/对比式/否定式/标签冒号及字体版式硬门；适用的工程、节能、招投标和建设投资估算模板必须完成 Section 映射。

0. 完整读取 `references/master-regression-contract.md`、`references/chapter-boundary-contract.md`、`references/government-front-matter-contract.md`、`references/teacher-feasibility-course-contract.md`、`references/feasibility-teacher-feedback-general-requirements.md`、`references/feasibility-reference-format-contract.md`、`references/business-plan-project-identity-contract.md` 和 `references/business-plan-frontstage-terminology-contract.md`，执行 `CHAPTER_BOUNDARY_FIT`；商业计划书另执行购买对象、资料角色、前台标题术语、标题—内容—章节角色一致性、适用买方经济性、评分可见证据和目录压缩门；可研另完整读取`references/feasibility-user-hard-rules-contract.md`、`references/feasibility-basis-principles-contract.md`、`references/feasibility-approved-corpus-contract.md`、`references/feasibility-approved-corpus-profiles.md`、`references/feasibility-default-format-contract.md`、`references/feasibility-wps-native-contract.md`、`references/feasibility-financial-template-manifest.md`和`references/feasibility-teacher-approved-practical-depth-profile-20261005.md`，无条件载入`format_profile_id=FS_USER_FORMAT_20260923_V3`并执行`FS_WORD_LAYOUT_TYPOGRAPHY_FIT`，同时执行`FS_PROJECT_SHAPE_ROUTING_FIT`、`FS_APPROVED_CORPUS_FIT`、`FS_FINANCIAL_TEMPLATE_FIT`、`FS_REPORT_TYPE_MATURITY_ROUTING_FIT`与`FS_TEACHER_APPROVED_FULL_REPORT_FIT`。
  政府/正式报送可研另执行 `FS_FRONT_MATTER_FIT`，课程第七课规则执行 `FS_TEACHER_COURSE_FIT`，用户指定参考可研控制成稿格式时执行 `FS_REFERENCE_FORMAT_FIT`，指定《可研标准大纲（2）》时执行 `FS_OUTLINE_STRUCTURE_FIT` 和 `FS_BASIS_PRINCIPLES_FIT`。建立任务级《历史问题回归清单》与《章节主责矩阵》，登记通用永久项和当前文种专属项。用户在任务中新增反馈时，递增 `feedback_revision`，旧 PASS 立即标记 `STALE_BY_NEW_USER_FEEDBACK`，并按永久追加协议更新共享注册表与正反测试。
0. 三类商业报告均在 `finance_initial` 内识别订单字段，不另列财务之前的资料或订单阶段。冻结 `document_type`、`decision_mode`、`primary_reader`、`decision_action`、`project_stage`、`mandatory_template`、`frontstage_evidence_mode`、`persuasion_profile`、`advantage_target`、`advantage_scope`、`summary_budget` 与 `market_analysis_profile`。
  商业计划书另分开冻结 `submission_project_name`、`external_product_identity`、`customer_buying_object`、`source_role_map`、`source_native_terminology_register`、`chapter_role_map`、`frontstage_heading_map`、`buyer_economics_profile`、`score_evidence_profile` 和 `outline_compression_policy`；后台交易字段先用于判断，再按专业文档本体翻译到前台，绝不把内部字段名直接改成标题。
  可研另冻结 `delivery_context`、`outline_profile`、`outline_source_id`、`outline_source_sha`、真实文种、单项目边界、`construction_asset_mode`、物理／高负荷触发、项目 Profile、`energy_presentation_mode`、`site_factor_profile`、`body_scope`、`frozen_body_min_chars`、`body_threshold_basis`、十五门状态字典和 `fs_financial_template_id=lecture_financial_model_20260822_v1`；不设置通用 3 万字，体量门槛由当前客户模板、强制格式、指定参考稿、交付规格或章节预算决定。大纲模板和财务模板分字段。所有可研一律选择 `teacher_course_practical_13_chapter`（统一 13 章），课程作业、正式报送或有指定模板时均不得改用官方默认目录或指定模板目录。
  竞赛、合作、融资及申请立项／增资／审批的可研默认 `persuasion_profile=advantage_forward`，完整读取 `references/client-outcome-forward-contract.md` 并建立《客户结果推荐情景》；中立审查才使用 `neutral_formal`。后台主张按 `references/claim-compression-contract.md` 管理，市场按 `references/market-analysis-contract.md` 管理；所有可研另建立《核心市场数据—图表—项目参数映射表》和《选址与建设条件要素覆盖表》，分别执行 `FS_CONTENT_DEPTH_MARKET_VISUAL_FIT` 与 `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT`。
1. 三类商业报告唯一首阶段为 `finance_initial`：执行 `beiming-finance-review` 的 `initial_model`，在内部调用资料读取、项目定义、参数研究与必要沟通，按文种完成建模、原生重算和独立财务复核，冻结当前基线路径/SHA与 `finance_ready_for_outline`；缺首轮完成证据时不得进入大纲。主体、主参数、客户修改、外部资产或公开研究未闭合时，在财务内部调用资料能力再回模型。商业计划书同时建立《客户购买对象卡》《资料角色图》，出现平台/案例材料显著更丰富时比较互斥命题；按 `references/frontstage-completeness-contract.md` 完成未知项六路分流，按 `references/market-analysis-contract.md` 建立《市场研究覆盖矩阵》并完成公开研究；可研在此阶段冻结 `report_mode`，普通可研订单默认使用 `formal_feasibility_full_report`，只有用户明确要求内部投决审查、预可研、资料初审或内部工作稿时才选择短模式；资料缺口不得静默删减正式可研的章内功能。客户事实、公开研究、未来方案设计、模型情景、真实验证/专业接口、删除必须分开。不得把所有未知都甩给客户，不得把可设计的未来方案误判为“不能写”，也不得把未来问卷、试销或访谈计划冒充已经完成的市场分析。
1.5. 用户需要客户电话/会议准备、突发来电保底、二次追问或会后确认时，完整读取 `references/client-liaison-contract.md`，执行 `beiming-client-liaison`。按 `normal_pre_call / urgent_call / post_call / follow_up_call` 选择 `liaison_mode`；正常模式先通过 `PRE_CALL_RESEARCH_FIT`，所有问题通过 `DYNAMIC_CLIENT_QUESTION_FIT`。会后结果回流资料能力更新主参数、冲突和责任；三类报告均返回 `finance_initial` 更新受影响模型并验证基线；模型未变时核有效身份，再决定后续阶段。
2. 三类报告先运行 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase outline`；真实首轮财务验证 PASS 后才执行 `beiming-outline-planning` 并继承当前基线 SHA；用户确认客户只要大纲时，以该脚本 `delivery_scope=outline_only` 的结果（退出码 3）进入大纲，只到大纲为止。
  完整读取 `references/claim-compression-contract.md`、`references/project-language-system.md`、`references/business-plan-project-identity-contract.md`、`references/business-plan-frontstage-terminology-contract.md` 与 `references/market-analysis-contract.md`，先形成《事实底座与可设计空间表》《后台主张台账》《未知项路由表》《外部研究证据包》《市场研究覆盖矩阵》《项目系统蓝图》《语言系统卡》和动态《目标答卷蓝图》，再形成最终大纲、《功能完整度矩阵》与《章节预算表》；商业计划书在大纲前完成四项反事实测试、买方经济性、评分可见映射、一级章主责压缩，并输出《原始专业术语登记表》、`chapter_role_map` 和逐节 `frontstage_heading_map`。
  全稿全部二/三级标题必须登记 `heading_function`、`section_role`、真实 `parent_heading`、`occurrence_index` 与当前小节 `body_anchor`；其他专业标题用`other_professional + professional_title_reason`，正式DOCX再绑定唯一`paragraph_id`，同名标题不得合并，正文中出现而图谱漏报直接失败；先通过 `BP_FRONTSTAGE_TERMINOLOGY_FIT` 和 `HEADING_CONTENT_ALIGNMENT_FIT` 再冻结目录；《语言系统卡》至少冻结 `speech_role`、2–4 个 `semantic_anchors`、`subject_chain`、`vertical_progression`、具体承接、修辞承重位置与 `frontstage_evidence_mode`。可研另冻结 `fs_argumentation_voice`、`report_mode` 和《教师认可成稿对照表》：摘要/章节结论/总体结论的信息优先级、详细条件集中位置、四态结论与受保护的条件/财务/交易边界；正式可研必须保留教师认可同稿型的章内功能和财务附录，投决审查版必须显式标记。
  摘要页数/字符和必答决策要素必须在写作前冻结；市场研究未达到当前 profile 的最低覆盖时，不得冻结市场章节标题和论证顺序。不得只有规格卡或历史目录就开始长文写作。
3. 三类报告进入正文前运行 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase body`，首轮财务与当前大纲均有效后才写作；按 `document_type` 执行 `beiming-business-plan`、`beiming-financing-plan` 或 `beiming-feasibility-study`，按章节预算形成完整内容草稿并登记实际有效体量。
4. 三类报告成稿后均以 `financial_stage=projection_recheck` 执行 `finance_repeat`，核正文—附表—当前工作簿同源；这不是首次测算。不得等复杂指标出现才首次进入财务。模型输入/公式变化立即失效当前基线，先回财务，再更新大纲、正文和受影响勾稽；纯语言修改不重新初算。
5. 内容与财务冻结后，将产物拆成内部工作稿与客户洁净稿。内部保留假设、复算和压力情景；客户稿先给推荐方案、盈利/回报、资金用途和实施价值。
6. 客户稿依次通过 `BEIMING_MASTER_REGRESSION_FIT`、商业计划书适用的六个购买对象／命题门及 `BP_FRONTSTAGE_TERMINOLOGY_FIT`、`HEADING_CONTENT_ALIGNMENT_FIT`、`CLIENT_CLEAN`、`ROLE_FIT`、`DECISION_FIT`、适用的 `CLIENT_OUTCOME_FIT`、`CLAIM_COMPRESSION_FIT`、`ADVANTAGE_FIT`、`LANGUAGE_SYSTEM_FIT`、`SUMMARY_BUDGET_FIT`、`MARKET_ANALYSIS_FIT` 和自然声线人工门；可研另逐项通过十五个用户硬门，其中 `FS_CONTENT_DEPTH_MARKET_VISUAL_FIT` 与 `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT` 须在正式文件形成前分别以当前 DOCX 计数／市场视觉工件和同 SHA 选址要素覆盖表先行通过，再执行 `FS_PROJECT_SHAPE_ROUTING_FIT`、`FS_NUMERICAL_SANITY_FIT`、`FS_SCOPE_MODEL_SYMMETRY_FIT`、`FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT`、`FS_FUNDING_STATUS_CAPACITY_FIT`、`FS_STAKEHOLDER_RETURN_FIT`、`FS_ENGINEERING_PROVENANCE_FIT`、`FS_APPROVED_CORPUS_FIT`、`FS_ARGUMENTATION_VOICE_FIT`、`FS_POSITIVE_ARGUMENTATION_FIT`、`FS_MATURITY_FIT`、`FS_OUTLINE_PROFILE_FIT` 和当期适用的 `FS_OUTLINE_STRUCTURE_FIT`，用户已有反馈时通过 `USER_FEEDBACK_REGRESSION_FIT`。`validate_client_clean_copy.py` 的 PASS 统一称为 `CLIENT_CLEAN_LEXICAL_PASS` 且 `release_eligible=false`，不得单独描述为客户语言通过。《历史问题关闭表》是正式客户 DOCX/PDF 与 `RELEASE_PASS` 的发布前提；缺失时仍可完成本分支的资料整理、财务核验、内容草稿、内部工作稿、测量候选或只读 QA，但产物必须保持非发布状态（如 `content_draft`、`content_measurement_candidate` 或 `release_eligible=false`），不得冒充正式客户交付。客户结果与事实正确互不替代。
7. 正式文件形成前，可研先运行`beiming-delivery-qa/scripts/validate_feasibility_positive_argumentation.py`；通过后，`guard_feasibility_word_generation.py`只生成非交付状态的`content_measurement_candidate` DOCX。随后运行`measure_docx_delivery.py`形成当前DOCX计数工件，并以`validate_feasibility_hard_rules.py --payload`单独验证`fs_content_depth_market_visual`载荷；失败时回到`content_draft`，不得把该DOCX提升为`layout_candidate`或继续正式排版。内容门通过后再进入正式文件子阶段。
  正式文件形成后，运行 `beiming-delivery-qa/scripts/validate_master_regression_artifacts.py`，关闭 DOCX 真实标题中的后台/非专业术语、图谱漏报、父章/章节角色错位、跨小节借用正文锚点、语义近重复、章节归属、作者导航、WPS页边界、低密度和参考格式量化差异；必须显式传入 `--document-type`，商业计划书再通过 `--business-plan-heading-map-json` 传入与当前候选及DOCX SHA绑定的标题图谱，缺失即失败。可研先运行`export_feasibility_wps_pdf.py --docx --pdf --receipt`，从当前DOCX同SHA的UUID工作副本实际调用WPS导出，形成`FS_WPS_EXPORT_RECEIPT_20260826_V1`；再运行`validate_feasibility_word_layout.py --docx --table-role-manifest --wps-evidence`形成物理Word版式报告，最后以`validate_feasibility_hard_rules.py --release`重跑含内容门、`FS_USER_FORMAT_20260923_V3`、Word版式和WPS证据的完整发布门。
  顶层发布载荷必须绑定当前DOCX路径/SHA、受控WPS导出回执路径/SHA、Word报告路径/SHA和`feedback_revision`；发布门重新读取表格角色清单、回执、WPS证据、PDF和每张页图并现场重跑当前validator，缺文件、旧SHA、同文本异SHA复用旧PDF、篡改报告或非PASS即停。并运行`validate_feasibility_positive_argumentation.py`、`validate_feasibility_corpus_leakage.py`和财务模板验证器；格式验证必须实际检查Heading 1结构化另页、目录1—2级、表格角色与统一12pt字号、重复表头、行不拆分、边框/隔行色、封面、页眉页脚、页边距、图片比例与字段刷新，不能只提交自报PASS。随后分别完成独立语言、独立事实财务、独立客户决策和 WPS 原生全页视觉复核；商业计划书的语言盲审第一轮只看当前目录与各节首段，不读取后台购买对象卡或写作者自检。四份结果必须绑定当前 SHA 与当前 `feedback_revision` 且全部 PASS。新反馈后WPS必须从第1页重新验收，不得用像素相同页面继承旧结论。
  最后执行 `beiming-delivery-qa`；主回归门、文种专属门、A 门客户适配、B 门事实/数字/政策/专业正确、C 门交付完整性与文件形态全部 PASS，才可签发 `RELEASE_PASS` 和“可交付定稿”。

可研 `content_measurement_candidate` 生成后，必须以 `validate_feasibility_hard_rules.py --payload` 分别验证 `fs_content_depth_market_visual` 和 `fs_site_selection_factor_coverage` 载荷；后者现场读取当前 DOCX、《选址与建设条件要素覆盖表》及二者 SHA。任一失败均回退 `content_draft`，不得进入正式排版或 WPS 签发。

每一门都复用上一步冻结的主参数与证据，不另建第二套事实。用户要求完整交付不等于授权编造缺失输入；遇到 B 门阻断项时，交付当前可安全完成的正文、情景或问题单，并明确不能放行的部分。

| 状态 | 进入条件 | 回退条件 |
|---|---|---|
| `content_draft` | 有内容稿，但尚未完成正式文件或任一内容/财务门未冻结 | 正文、主参数、财务、附件范围发生变化时，任何后续状态回退至此 |
| `layout_candidate` | 当前冻结内容已生成可编辑源文件、导出件与全页渲染，且版本/修改时间/哈希/页面清单绑定 | 只要源文件、导出件、附件或版式任一变化，旧导出、渲染和 C 门证据失效，保持/回退本状态并重跑 |
| `final_delivery` | `BEIMING_MASTER_REGRESSION_FIT`、文种专属门、A/B/C 三门及四路独立复核全为 PASS，且与当前文件哈希完全一致 | 新用户反馈或内容、数据、附件、文件、版式任一改变，旧 PASS 失效并按影响回退 `content_draft` 或 `layout_candidate` |

`CONDITIONAL` 或“有条件放行”永远不得映射为 `final_delivery`；任何修改后必须重跑受影响的门。

## 路由前语境与红线预检

涉及可研时必须同时读取 `references/feasibility-site-selection-factor-contract.md` 和 `references/feasibility-universal-reference-template-profile-20261003.md` 及同名 JSON；所有可研登记 `template_profile_id=FS_UNIVERSAL_REFERENCE_TEMPLATE_20261003_V1`。明确实体场址后，行政区位、区域综合交通、场址接入、气候气象和公用工程自动进入公开研究与正文覆盖清单。命中新建/扩建工厂、生产基地、工业园区、生产线或大型设备时，再读取 `references/feasibility-industrial-entity-template-profile-20261003.md`，登记工业 overlay。

在选择分支前，完整读取 `references/evidence-boundaries.md` 并执行下方红线检查；`references/master-regression-contract.md` 按其自身规定在任何北冥任务开始前完整读取。下列契约仍须完整读取，但按[引用加载地图](references/loading-map.md)推迟到对应阶段或对应门；分支 Skill 启动步骤逐项点名的契约在该分支启动时读取，不推迟：通用契约 `references/live-case-calibration.md`、`references/final-work-calibration.md`、`references/client-final-voice.md`、`references/mode-contracts.md`、`references/claim-compression-contract.md`、`references/project-language-system.md`、`references/user-feedback-regression-contract.md`、`references/frontstage-completeness-contract.md` 与 `references/market-analysis-contract.md`；客户电话、会议、录音/转写或会后确认读 `references/client-liaison-contract.md`；商业计划书读 `references/business-plan-project-identity-contract.md` 与 `references/business-plan-frontstage-terminology-contract.md`，并冻结《客户购买对象卡》《资料角色图》《原始专业术语登记表》和 `frontstage_heading_map`；可研读 `references/teacher-feedback-feasibility-20260818.md`、`references/feasibility-outline-profiles.md`、`references/feasibility-outline-source-manifest.md`、`references/feasibility-template-pack-catalog-20260819.md`、`references/feasibility-user-hard-rules-contract.md`、`references/feasibility-approved-corpus-contract.md`、`references/feasibility-approved-corpus-profiles.md`、`references/feasibility-wps-native-contract.md` 和 `references/feasibility-financial-template-manifest.md`。
进行 Skill 校准、盲测或声称泛化能力时，另读 `references/input-only-validation-protocol.md`。然后检查请求是否包含：

- 教学演示中的人物/数据占位，或为了方便学员理解使用的“编、凑、倒推”等口语。
- 在客户确认的投资额、产值、融资额或回本期约束下进行暂估、情景测算或目标寻解。
- 把虚构的既有联系人、合同、订单、专利、学历、专业、经历、资产或业绩写成现实事实。
- 隐瞒真实用途、土地用途、资产归属、实施主体或未获得的资质。
- 将请客、送礼、返点或疏通关系包装为正常费用。
- 未经专业复核的医疗效果、行医资质、税务、会计、工程或法律结论。

不得只凭“编、凑、倒推”等字面词语阻断。教学占位可以继续用于教学稿；暂估和目标寻解可以进入可研模型，但要标明假设、约束、适用情景与实现条件。只有把虚构既有事实冒充现实、隐瞒已知真实情况，或命中需升级的合规/专业问题时，才停止正文、缩小范围或转有资质的专业人员。

## 任务前路由

| 当前意图 | 路由到 | 当前只解决什么 |
|---|---|---|
| 不清楚稿件类型、能否承接、风险或边界 | `beiming-order-triage` | 分类、边界与承接判断 |
| 资料散乱、客户信息不全、要索取或整理材料 | `beiming-source-intake` | 资料清单、证据标记与缺口 |
| 客户要电话、第一次接单不知道问什么、突发来电、二次追问或整理会后确认 | `beiming-client-liaison` | 会前速研卡、动态问题、记录卡与书面闭环 |
| 只要一份给自己用的短材料：补充资料清单、确认事项清单、几条修改意见（电话相关走上一行，发给客户的微信按短消息规则） | 本路由按上文“小任务直出”直接完成 | 一页以内的纯文字清单，不出文件、不调格式 |
| 要生成或审核计划书/可研大纲与写作计划 | `beiming-outline-planning` | 大纲、章节目标与证据映射 |
| 要制作或审核融资计划书 | `beiming-financing-plan` | 融资计划书完整任务 |
| 要制作或审核商业计划书（竞赛/合作/战略） | `beiming-business-plan` | 按决策模式完成商业计划书 |
| 要制作或审核可行性研究报告 | `beiming-feasibility-study` | 可研完整任务 |
| 要制作或审核项目建议书、工程建议书或立项建议书 | `beiming-project-proposal` | 项目建议书专用 8 章模板与初步立项论证 |
| 要制作活动、营销、运营、策划、工作方案，工程专项优化方案或咨询说明稿 | 本路由按 `references/plan-document-contract.md` 完成 | 资料→可审大纲（用户确认）→正式全文→交付质检；讨论稿不算交付 |
| 要按受理机关申报指南编写申报书、资金申请书 | 本路由按 `references/application-form-contract.md` 完成 | 官方表式逐行逐列保留，正文深度单独计数 |
| 要给客户、项目方或第三方发一份填写用的 Word 资料清单、问卷或调查表 | 本路由按 `references/client-fillable-form-contract.md` 完成 | 表头和首列预填、其余留白、不写说明 |
| 用户给出底稿并说“在这版上改”“大纲不变”“修改处标红/标黄” | 本路由按 `references/mode-contracts.md` 的 `operation=revise_client_base` 完成 | 先冻结《底稿修订范围卡》，清单外零改动 |
| 要撰写或改写投标文件技术部分（技术标、重点难点分析、实施方案、售后方案等），包括“去 AI 味” | 先 `beiming-order-triage` 过接单边界，再由本路由按 `references/bid-technical-proposal-contract.md` 完成 | 评分细则对照、评分导向写法、承诺确认清单 |
| 要完成整份内部尽调或实施方案 | `beiming-order-triage` | 明确当前只支持识别、资料、大纲与 QA；不误路由到三类完整制作分支 |
| 要核公式、财务假设、指标或勾稽关系 | `beiming-finance-review` | 财务框架与专业复核边界 |
| 文稿已接近交付，要做事实、数字、图表和格式检查 | `beiming-delivery-qa` | 交付质检与放行判断 |

## 任务后导航

读取上一个分支的“实际结论”。三类商业报告制作/续写/改稿优先按状态路由：当前首轮财务证据未验证，进入 `finance_initial`；已验证财务但未冻结大纲，进入 `outline`；财务与大纲有效后进入 `body`；正文投影复核和既有发布门通过后进入 `delivery_qa`。已有旧稿同样先核财务。参数变化先回财务并使下游失效。以下通用信号不得覆盖这个优先链：

- 判断为资料不足或来源冲突：三类报告在财务阶段内调用资料能力并回到财务；其他独立资料请求路由 `beiming-source-intake`。
- 用户要准备客户电话且真实缺口已经冻结：路由 `beiming-client-liaison`；公开速研或资料差分未完成时先回 `beiming-source-intake`。
- `beiming-client-liaison` 完成会后纪要后，先回 `beiming-source-intake` 回填确认、冲突、责任人和主参数；三类报告关闭后返回财务更新或核验当前基线，再进入已验证的下游阶段。
- 三类报告类型已明确但结构未定：先验证首轮财务，再路由 `beiming-outline-planning`。结构未定不豁免财务；只有用户确认客户只要大纲时按只交大纲例外处理。
- 已明确要完成三类商业报告：先进入财务首阶段，再大纲、对应正文分支。
- 三类报告始终先财务；正文形成后只触发投影复核，不能代替首轮。旧稿缺首轮基线时先回财务核验，不能因已有正文跳过。
- 内容与财务已冻结，但尚未形成与当前版本绑定的 `layout_candidate`：回到商业计划书、融资计划书或可研制作分支执行“正式文件子阶段”。
- 已形成可编辑源文件、导出件和全页渲染，且版本/修改时间/哈希/页面清单与当前 `layout_candidate` 绑定：才路由 `beiming-delivery-qa`。
- 若用户原始目标是完整交付，完成当前分支后按“完整交付模式”自动继续下一门；不要求用户再次选择 Skill，也不把财务复核与 QA 并行执行。
- 若用户改变目标，以最新明确目标为准，不机械沿用上述信号。

“核心冲突”包括：主体/资产/建设边界不清，主参数存在两个以上未决现行值，客户关键修改未闭环，外部资产归属未定，或财务公式输入不可闭合。存在核心冲突时不得自行选择“更合理”或“更好看”的版本。

## 分支清单

- `beiming-order-triage`：识别稿件类型、交付对象、能力边界、风险与缺口，给出承接、补充信息、拒绝或升级判断。
- `beiming-source-intake`：完成资料索取准备、分类、公开研究、标记、冲突检查与超大资料包整理，产出可追溯的资料清单和真实缺口包。
- `beiming-client-liaison`：把当前项目的真实缺口和候选决策转成会前速研卡、少量客户可回答问题、手动通话支持和会后书面确认；不监听、不录音、不自动联系客户。
- `beiming-outline-planning`：根据报告类型、客户要求和资料覆盖生成或审核大纲，并把大纲转为分章写作计划、证据映射和待补项。
- `beiming-business-plan`：根据商业计划书的实际决策模式完成结构化制作或审核；竞赛评审、合作展示与内部战略不共用一套说服规则。
- `beiming-financing-plan`：以来源约束为前提完成融资计划书的结构化制作或审核；明确每章输入、产出、证据和财务复核点。
- `beiming-feasibility-study`：以来源和适用规范为前提完成可研的结构化制作或审核；区分事实、测算、假设与需持证专业判断的内容。
- `beiming-project-proposal`：按项目建议书专用 8 章模板完成立项前的需求、建设内容、初步方案、投资、实施、效益和风险论证；不改路由为可研。
- `beiming-finance-review`：核对财务输入、公式、指标、勾稽关系和假设边界；不代替会计、审计、评估、税务或持证专业结论。
- `beiming-delivery-qa`：在交付前执行事实、数字、引用、图表、结构、格式、客户要求覆盖与未决项检查，输出问题清单和放行判断。

## 共同证据边界

所有分支都必须先遵守 `references/master-regression-contract.md` 及共享证据、模式、压缩、语言、完整度和市场契约，执行 `BEIMING_MASTER_REGRESSION_FIT`。竞赛、合作、融资及申请立项/增资/审批的可研另读 `references/client-outcome-forward-contract.md` 并执行 `CLIENT_OUTCOME_FIT`。商业计划书另执行 `BP_PROJECT_PROPOSITION_FIT`、`BP_CUSTOMER_BUYING_OBJECT_FIT`、`BP_SOURCE_ROLE_FIT`、`BP_BUYER_ECONOMICS_FIT`、`BP_SCORE_EVIDENCE_FIT`、`BP_OUTLINE_COMPRESSION_FIT`、`BP_FRONTSTAGE_TERMINOLOGY_FIT` 和 `HEADING_CONTENT_ALIGNMENT_FIT`；成稿阶段再用 `BP_ARTIFACT_BINDING_FIT` 证明身份/命题工件来自当前正文，并以 DOCX 标题扫描证明后台术语未在装配阶段回流。任一失败都不得进入正文或签发。商业计划书、融资计划书和可研分别完成各自专属门；新用户反馈自动使旧 PASS 失效并追加永久回归项。

项目建议书分支：命中 `document_type=project_proposal` 时，读取 `references/project-proposal-template-profile-20261003.md` 及同名 JSON，执行 `PROJECT_PROPOSAL_TEMPLATE_FIT`，使用建议书专用 8 章结构和初步立项论证深度；不得路由到可研 13 章。建议书与可研同时委托时分别冻结大纲、事实边界和交付状态。

工业实体建设补充：命中新建/扩建工厂、生产基地、工业园区、生产线或大型设备时，除上述共享契约外，读取 `references/feasibility-industrial-entity-template-profile-20261003.md`，冻结 `reference_profile_id=FS_INDUSTRIAL_ENTITY_BUILD_20261003_V1`，并执行 `FS_INDUSTRIAL_TEMPLATE_FIT`；表格一律无色（`table_palette` 取无色固定值，表头黑字加粗），全部文字保持黑色，样本项目事实和固定色值不得迁移。

统一模板补充：所有可研无条件读取 `references/feasibility-universal-reference-template-profile-20261003.md` 及同名 JSON，冻结 `template_profile_id=FS_UNIVERSAL_REFERENCE_TEMPLATE_20261003_V1`，并执行 `FS_UNIVERSAL_REFERENCE_TEMPLATE_FIT`；工业、数字化、存量改造、文旅、农业、公共服务和轻资产只作为内容 overlay，不得替换统一模板。

商业计划书对外校准补充：当用户提供标准答案并要求对照或修订 Skill 时，读取 `references/business-plan-external-optimized-calibration-20261008.md`。先冻结 `delivery_track=external_optimized|investment_decision_signoff|internal_working`、参考稿 SHA、财务基线 SHA 和模型版本，再执行 `STANDARD_ANSWER_CALIBRATION_FIT`。外部优化稿与内部投决稿共享财务基线，分别执行 `BP_EXTERNAL_FRONTSTAGE_FIT`、`BP_EXTERNAL_FINANCE_FRONTSTAGE_FIT`、`BP_EXTERNAL_RISK_PLACEMENT_FIT`、`BP_EXTERNAL_APPENDIX_BOUNDARY_FIT`、`DOCUMENT_IDENTITY_FIT`、`REFERENCE_FINANCE_SCENARIO_CONFLICT_FIT`、`REFERENCE_VISUAL_ROLE_FIT`、`REFERENCE_MAIN_BODY_COMPLETENESS_FIT` 和 `EXTERNAL_FORMAT_FIT`；标准稿的项目事实、数字、固定体量、字体、颜色、页数和自身缺陷不得直接迁移。
