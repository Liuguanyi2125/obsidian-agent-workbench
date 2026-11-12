---
name: beiming-outline-planning
description: |
  Use when the user needs to choose, generate, or review an outline for a business plan, financing plan, feasibility study, or other commercial document, and turn source requirements into a section-by-section writing plan. 中文触发：写大纲、审大纲、章节规划、写作计划、可研13章大纲、商业计划书目录。
---

# 北冥大纲与写作计划

## 运行环境

本 Skill 属于北冥 Skill 组（共 11 个，须作为同级文件夹完整安装，文件夹名不改）。安装方式、Python 依赖与平台不能执行脚本时的处理见 `../beiming-writing/references/runtime-portability.md`；安装后可运行 `../beiming-writing/scripts/check_environment.py` 自检。

## 商业报告财务优先与独立初稿（用户决定，2026-09-27）

正常生产没有同案标准答案。AI从原始资料、约束和必要研究独立完成财务、大纲与初稿，不要求客户先提供老师稿或已完成财务表。老师稿仅供明确的 Skill 校准，不将同案原文、参数或结果写入生产默认值。

三类商业报告先完整读取 [商业报告财务前置契约](../beiming-writing/references/commercial-finance-first-contract.md)，统一 `finance_initial → outline → body → delivery_qa`。资料、项目/业务定义、研究与首次建模属于财务阶段；基线是AI的输出。用 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase outline|body|delivery_qa` 核当前基线/模型版本及阶段绑定。可研保留指定模板兼容，其他文种不套可研表，也不以 `NOT_APPLICABLE` 绕过财务。成稿复核不替代初算；参数或公式变化先重算，纯文字修改核数字投影。用户确认客户只要大纲时，按该契约的只交大纲例外，以 `validate_commercial_finance_first.py` 的 `delivery_scope=outline_only` 结果规划大纲，大纲不写未经测算的数值结论。

只读比较/内容审计按请求范围，`release_eligible=false`，不得借其生成新稿。短话术、资料登记与电话准备保持原请求范围；完整规则、证据接口和文种适配只在上述共享契约维护。

## 正式工程报告最新成文要求（2026-09-23）

可研及建设、施工、工程质量、技术整改、绿化优化等正式工程稿必须先读 [../beiming-writing/references/formal-engineering-writing-contract.md](../beiming-writing/references/formal-engineering-writing-contract.md)，采用 `writing_register=formal_engineering`。该契约统一正式工程语体、专业判断与实施深度，以及全篇黑色仿宋、正文14pt、一级16pt、二级15pt、所有表格12pt的格式。可研当前profile为 `FS_USER_FORMAT_20260923_V3`。它覆盖旧宋体、彩色文字及小字号表格要求；其他专业内容、章节与WPS证据门保持适用。图片和图表（含图内图例、标注）可以使用彩色；所有表格不设底色，表头黑字加粗，隔行不设底色（2026-10-17 无色排版版，见 [table-palette-contract.md](../beiming-writing/references/table-palette-contract.md)）；表格、页眉页脚不设底色和彩色线，版面只用黑白，全部文档文字为黑色；图表外题注和来源说明保持黑色。字数按订单，35000字不是通用下限。短微信话术、内部审计及普通商业宣传不强行套用本成稿profile。工程优化稿仍按真实文种处理，不能改名可研套目录。不得把词表零命中当作语言或客户交付通过。


## 可研统一目录覆盖（用户最新决定，2026-09-07）

项目建议书另走 `beiming-project-proposal` 与 `PROJECT_PROPOSAL_REFERENCE_TEMPLATE_20261003_V1`，采用 8 章项目建议书结构；不得因项目涉及建设就切换为可研 13 章。

凡 `document_type=feasibility_study`，均固定采用《可研标准大纲（2）》13章正式交付结构（`teacher_course_practical_13_chapter`，源 SHA `910710b9e409c950439358887af47e66fb897be353251b724ac1f847942bcbde`）。作业、政府报送、企业投资、融资支持和内部决策分开记录用途，但不分开目录路由；企业参考大纲只能查漏，禁止进入可研呈现路由。唯一例外（用户决定，2026-10-17）：正式报送时受理机关书面要求按其目录逐章编写，按 `feasibility-standard-outline-universal-contract.md`“受理机关书面要求按其目录逐章编写”执行——登记 `authority_directory_basis`，按受理机关目录出稿，13 章题项全部映射编入并附《可行性研究报告标准章节对照表》，由 `FS_AUTHORITY_DIRECTORY_FIT` 判定；客户口头转述、客户自有模板不构成例外。

大纲规划必须读取 `feasibility-standard-outline-universal-contract.md` 与 `feasibility-basis-principles-contract.md`，输出并冻结 `standard_outline_policy=universal_13_chapter`、`basis_principles_structure=1.3.1_basis_and_1.3.2_principles`，任何其他一级目录或缺失依据/原则子层级均判定为 `FS_STANDARD_OUTLINE_UNIVERSAL_FIT=FAIL` 或 `FS_BASIS_PRINCIPLES_FIT=FAIL`。启用受理机关目录例外时，改为冻结 `standard_outline_policy=authority_mandated_directory`、`authority_directory_basis`、受理机关目录和映射 JSON，目录身份改由 `FS_AUTHORITY_DIRECTORY_FIT` 判定；编制依据和编制原则仍须作为两个独立标题存在，位置按映射。

本 Skill 派生自用户提供的北冥正式课程 05–42，并经晨间直播客户案例与客户最终成稿反向校准。

本 Skill 依赖下列契约。按[引用加载地图](../beiming-writing/references/loading-map.md)在对应阶段或对应门完整读取，不在执行前一次性读完；括号内为适用条件：

- `../beiming-writing/references/evidence-boundaries.md`
- `../beiming-writing/references/live-case-calibration.md`
- `../beiming-writing/references/final-work-calibration.md`
- `../beiming-writing/references/client-final-voice.md`
- `../beiming-writing/references/mode-contracts.md`
- `../beiming-writing/references/claim-compression-contract.md`
- `../beiming-writing/references/project-language-system.md`
- `../beiming-writing/references/frontstage-completeness-contract.md`
- `../beiming-writing/references/market-analysis-contract.md`
- `../beiming-writing/references/feasibility-outline-profiles.md`
- `../beiming-writing/references/feasibility-outline-source-manifest.md`
- `../beiming-writing/references/feasibility-template-pack-catalog-20260819.md`
- `../beiming-writing/references/feasibility-user-hard-rules-contract.md`
- `../beiming-writing/references/feasibility-approved-corpus-contract.md`
- `../beiming-writing/references/feasibility-approved-corpus-profiles.md`（仅在任务为可研时）
- `../beiming-writing/references/teacher-feasibility-course-contract.md`
- `../beiming-writing/references/feasibility-reference-format-contract.md`
- `../beiming-writing/references/business-plan-project-identity-contract.md`
- `../beiming-writing/references/business-plan-frontstage-terminology-contract.md`（商业计划书任务强制读取）
- `../beiming-writing/references/master-regression-contract.md`
- `../beiming-writing/references/chapter-boundary-contract.md`
- `../beiming-writing/references/government-front-matter-contract.md`

需要精确术语、案例或原始证据时，查阅 `glossary.md`、`case-library.md` 与 `source-map.md`，并回到原始逐字稿、客户材料或最终成稿复核。
逐字稿语义完整时不要为了形式完整额外索要录音。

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
- 正式 DOCX 执行 `TEXT_LAYOUT_FIT`（`../beiming-writing/references/text-layout-contract.md`，2026-10-18）：编制依据每条一行、不带评价；公式另起一行居中，“式中：”单独一行、每个符号一行；Markdown 残留（如 `### 4.6.3` 粘在上一段末尾）为零。运行 `../beiming-delivery-qa/scripts/validate_docx_text_layout.py <当前DOCX>`。
- 篇幅执行 `LENGTH_TARGET_FIT`（`../beiming-writing/references/length-control-contract.md`，2026-10-18）：冻结 `length_target`，用 `../beiming-delivery-qa/scripts/validate_length_target.py` 在大纲阶段 `plan` 出逐章字符预算，写作中每章 `draft` 核对，WPS 导出后 `check` 实际页数；超出或不足允许偏差时按章改内容，不改版式。

## 可研升级大纲门

- 先选政府/企业/课程基础大纲，再叠加`feasibility-approved-corpus-profiles.md`项目overlay；Profile只改变章节研究对象和深度，不删除基础功能。
- 所有可研保留需求、建设内容、建设方案和独立实施计划；公用工程与节能章按资产形态分流，应急/绩效/培训/社区合作按国家功能归位，财务正文简述且完整附表后置。

## 核心任务
把客户要求、适用模板和证据覆盖转成可执行大纲与分章写作计划，先暴露缺口，再进入正文。

## 何时使用
- 需要生成或审核商业计划书、融资计划书、可研等长文档的大纲。
- 已有模板或旧报告，但不确定哪些章节应保留、合并、补证或删除。

## 不适用与拒绝边界
- 资料包尚未形成、文稿用途不明时不生成“看起来完整”的大纲。
- 法定/政府报送模板不得凭课程记忆替代当期有效要求。

## 最小输入
- 可研先提供当前 `financial_baseline_path`、`financial_baseline_sha256`、`model_revision` 与工作流载荷；运行 `validate_feasibility_finance_first.py --target-phase outline` 为 PASS 才可规划/冻结新大纲。首轮未完成或输入SHA变化先回财务，不因已有旧纲豁免。 用户确认客户只要大纲时，按只交大纲例外以 `delivery_scope=outline_only` 运行同一脚本（退出码 3），不提供基线。
- `document_type × decision_mode`、主要读者、决策动作、受众/审批对象、强制模板或目录要求；以及 `frontstage_evidence_mode`、`persuasion_profile`、`advantage_target`、`advantage_scope`、`summary_budget` 与 `market_analysis_profile`。
- 可研另登记 `delivery_context`、`outline_profile`、`outline_source_id`、`outline_source_sha` ，以及“是否有客户或受理机关指定模板”（有则登记模板来源与 SHA，并建立《指定模板—13 章交叉映射表》）；课程作业与正式报送的一级目录同为统一 13 章，只在内容覆盖与深度上区分；正式报送时受理机关书面要求按其目录逐章编写的，登记 `authority_directory_basis` 和映射 JSON，按其目录出稿并附标准章节对照表。
- 已整理资料包、《事实底座与可设计空间表》《未知项路由表》《外部研究证据包》《市场研究覆盖矩阵》、证据映射、缺口与冲突单。
- `project-language-system.md` 及上游《语言系统输入表》；已冻结《语言系统卡》时不重建第二套语义锚点。
- 商业计划书另需 `business-plan-project-identity-contract.md` 与 `business-plan-frontstage-terminology-contract.md`、已通过的《客户购买对象卡》《资料角色图》、《原始专业术语登记表》、`chapter_role_map`、覆盖全稿H2/H3实例的`frontstage_heading_map`及结构化`opening_semantic_anchors`、互斥命题比较、买方经济性输入和评分证据要求。

## 决策规则
- 有强制模板时先满足模板；无强制模板时再根据用途组合章节。[观察；来源 14–15]
- 每章必须同时写清目标、所需证据、预期输出和未决项；没有证据的章节不直接生成事实内容。[推断]
- 重复章节合并，标题与正文层级保持一致；大纲阶段只做结构，不提前生成整篇正文。[观察；来源 14–15]
- 融资计划书侧重投资人理解与融资逻辑；可研侧重项目必要性、方案、投资、财务、风险及决策依据。[推断；来源 14–15]
- 商业计划书的竞赛评审、合作展示和内部战略必须分别选择章节结论与证据；不因目录相似就共用一套优势宣传。
- 商业计划书未通过 `BP_PROJECT_PROPOSITION_FIT`、`BP_CUSTOMER_BUYING_OBJECT_FIT` 和 `BP_SOURCE_ROLE_FIT` 时不得冻结目录。后台“购买对象/独立交付物/资料角色”只用于判断项目卖什么，不是客户标题；目录另执行 `BP_FRONTSTAGE_TERMINOLOGY_FIT` 和 `HEADING_CONTENT_ALIGNMENT_FIT`。一级章按独立决策问题设置，产品、生命周期、场景、技术和评分项发生重复主责时必须压缩，不使用认可稿章数作固定门槛；未完成该压缩时 `BP_OUTLINE_COMPRESSION_FIT=FAIL`。
- 商业计划书标题优先级固定为：强制模板 → 用户/老师最新明确要求 → 同稿型认可成稿的通用专业标题 → 当前项目材料的原始专业术语 → 有理由的自拟标题。认可稿的项目事实和整段原文不得迁移，但“项目定位、应用对象、应用场景、产品功能”等通用文档本体必须作为正向校准，不得因“避免照抄”而发明不专业的新词。
- 大纲卡同时冻结各项目概述小节的`opening_role`：项目定位首段只写项目性质，应用对象/场景首段只写服务对象与适用范围，产品功能首段只写提供什么，客户价值首段只写解决什么；购买、采购、合同、收费、付款、验收条款和交易方式全部后移到第二段或商业模式/市场进入章节。结构化`opening_semantic_anchors`只用于增强具体性，不构成首段采购语言例外。
- 最终目录必须由动态《目标答卷蓝图》推出，而不是从历史标准答案倒推。蓝图先冻结读者的核心决策问题、文种专属功能、主结论、证据/机理、表图/附件、深度预算和放行条件。
- 执行摘要预算必须按当前文种、用途、读者和真实版式冻结。竞赛商业计划书无另行要求时默认一页；617 字只可作为对应教师案例的篇幅锚点，不是所有摘要的固定阈值。
- 市场或需求章节必须从已完成的《市场研究覆盖矩阵》推出。研究未覆盖当前 `market_analysis_profile` 的市场边界、需求/客户、区域、竞争/供给、机会/必要性和必要上位因素时，只能回到资料分支补研究，不能先定标题再留“后续调研”占位。
- 可研必须读取 `feasibility-outline-profiles.md`、`feasibility-outline-source-manifest.md` 和 `feasibility-template-pack-catalog-20260819.md`，分别选择“内容覆盖 profile”和“目录呈现 profile”。所有可研的一级目录一律使用统一 13 章（`teacher_course_practical_13_chapter`，见 `../beiming-writing/references/feasibility-standard-outline-universal-contract.md`）；正式报送、受理机关或客户指定模板时也不改目录，而是建立《指定模板—13 章交叉映射表》，把指定模板的章节、表式、附件和必填项逐项嵌入 13 章正文、表格或附件；确有无法映射的硬性冲突时如实告诉用户，由用户与客户或受理机关确认（用户决定，2026-10-15）。受理机关书面要求按其目录逐章编写时，按其目录出稿，13 章题项全部映射编入并附《可行性研究报告标准章节对照表》（用户决定，2026-10-17）。不得把竞赛叙事迁入可研；若 `persuasion_profile=advantage_forward`，只在可研角色内强化必要性、推荐方案相对优势、效益与实施保障，不隐藏条件或改变四态结论。
- 可研大纲阶段先冻结统一13章 `teacher_course_practical_13_chapter` 及其源 SHA，再冻结 `fs_argumentation_voice`：摘要、章节结论和总体结论分别优先回答什么，详细审批/交易/资金条件集中在哪一节，哪些决定性条件、四态结论、财务口径、交易边界、敏感性和止损不得因语言优化删除。

## 标准操作流程
1. 三类报告先用统一入口验证当前首轮财务基线和输入 SHA（`--target-phase outline`），财务冻结后才建立本次大纲；大纲工件登记相同基线 SHA 与当前模型版本。读取 `mode-contracts.md`、`claim-compression-contract.md`、`project-language-system.md`、`frontstage-completeness-contract.md` 与 `market-analysis-contract.md`，锁定 `document_type`、`decision_mode`、读者、决策动作、强制要求、`frontstage_evidence_mode`、`persuasion_profile`、`advantage_target`、`advantage_scope`、`summary_budget` 与 `market_analysis_profile`；启用 `advantage_forward` 时再完整读取 `advantage-amplification-overlay.md`。商业计划书另读 `business-plan-project-identity-contract.md` 与 `business-plan-frontstage-terminology-contract.md`，核验购买对象与资料角色，并冻结 `source_native_terminology_register`；可研另读 `feasibility-outline-profiles.md`、`feasibility-outline-source-manifest.md` 和 `feasibility-template-pack-catalog-20260819.md`，锁定 `delivery_context × outline_profile × outline_source_sha`。
2. 继承财务阶段按项目实际需要形成的项目定义、系统方案和增长机理；命题未冻结时回财务阶段比较，而不是在大纲首次决定业务。不把多个项目故事混写。商业计划书的命题选择同时执行去内部平台、去参考案例、买方复述和首个外部交易四项测试。
3. 形成动态《目标答卷蓝图》和文种专属《功能完整度矩阵》：列出 5–10 个读者决策问题、必备模块、主张—证据—方案—图表映射、正文/附件分工与不可抵消门。商业计划书先建立“一级章—唯一决策问题—主责结论”表，关闭重复一级章；复杂B2B继承财务阶段的买方价值与卖方单位经济，按实际读者组织呈现；竞赛评分映射必须有客户可见落点。先核对《市场研究覆盖矩阵》已经满足当前 profile，再把市场/需求研究转成相应章节的判断、数据、比较和机会/必要性因果链；不得把竞赛市场章的标题硬塞给融资或可研。
4. 读取《交付规格卡》，冻结《语言系统卡》和摘要预算：按当前文种确定 `speech_role`、2–4 个 `semantic_anchors`、`subject_chain`、具体场景/条件/动作/指标、标题与修辞承重位置、一人称边界、主张状态和 `frontstage_evidence_mode`。摘要预算同时写明页数/字符、当前读者必答决策要素、不得重复的正文细节和渲染检验方式。政府/企业可研使用正式论证角色，以主体、方案、参数和条件具体化，不强迫人物故事或广告语；另在《语言系统卡》中填写 `fs_argumentation_voice`，把摘要/章节结论/总体结论的信息优先级、详细条件集中位置和受保护内容锁定。为每章建立《章节论证卡》（读者问题、一个核心结论、关键事实/机理、商业/决策结果、主张状态和披露下限），同时标记“问题/条件 → 主体动作 → 机理 → 可观察结果” `vertical_progression`；启用 `advantage_forward` 的关键章节另写优势判断、当前读者的价值和受保护决策要素。建立“章节—决策问题—客户要求—后台支撑/机理—前台投影—有效字符范围—必需表图/附件—负责人—唯一主参数字段—放行条件—状态”《章节预算表》；摘要、正文和结论只引用主字段。
5. 按决策风险分配章节体量：风险高、审查重和机理复杂章节获得更多证据、表图和字符预算；不平均铺字，不用套话填充。
6. 按文件角色划分决策主稿与技术/财务附录，删除重复项，标注缺证章节和需专业复核章节。商业计划书先建立真实一级章 `chapter_role_map`，再为全稿全部二/三级标题建立 `frontstage_heading_map`，登记 `heading`、`heading_function`、`section_role`、真实 `parent_heading`、`occurrence_index`、本小节 `body_anchor`、术语来源和来源SHA；六类关键标题使用专业本体，其他标题记`other_professional`并写`professional_title_reason`。正式DOCX再绑定唯一`paragraph_id`，同名标题逐实例登记，正文有标题而图谱漏报直接失败。项目概述优先用项目定位、应用对象与应用场景、产品功能与服务内容、客户价值等专业本体，采购/合同和交付/验收术语只能放入相应商业模式、市场进入、实施、交付或运营角色；“专业关键词＋抽象生造尾巴”不得通过。逐节通过两个标题门后，只在关键二/三级标题有明确主结论且正文可证明时使用“动作＋优势/结果”，不强制全文利益口号化。可研若启用用户 13 章实务模板，必须建立其与当前强制模板/官方 profile 的逐项映射，并清除所有示例项目参数。
7. 输出分章写作顺序。章节内部展开顺序可调；可研外层财务→大纲→正文顺序固定，大纲冻结后正文必须继承同一当前财务基线。其他文种不预设后续分支。

## 最小输出契约
交给客户的只有客户版大纲；下列登记字段、卡片和台账都是内部工件，写在单独的内部说明里，不进入客户版大纲（见 `../beiming-writing/references/client-message-minimal-intake.md` 第三种情况）。

输出：最终大纲、`document_type × decision_mode × frontstage_evidence_mode`、`persuasion_profile × advantage_target × advantage_scope`、`summary_budget × market_analysis_profile`、`delivery_context × outline_profile × outline_source_sha`、《交付规格卡》《项目系统蓝图》《后台主张台账》《市场研究覆盖矩阵》《语言系统卡》（`speech_role`、`semantic_anchors`、`subject_chain`、`vertical_progression`、具体承接、修辞/一人称边界、主张状态与证据投影；可研另含 `fs_argumentation_voice`）、商业计划书适用的《客户购买对象卡》《资料角色图》《原始专业术语登记表》、`chapter_role_map`、逐节 `frontstage_heading_map`（含 `parent_heading`）、反事实测试、买方经济性、评分可见映射和一级章主责压缩表、《创新树》《增长路径》《目标答卷蓝图》《功能完整度矩阵》《主张—证据—方案—图表映射表》《章节论证卡》《章节预算表》、标题选择记录、决策问题与章节目标、唯一主参数引用、正文/附件层级、证据映射、缺口/冲突、需确认问题、每章放行条件。启用优势强化时另输出内部《优势论证卡》和 `ADVANTAGE_FIT` 检查点；客户稿必须通过 `CLAIM_COMPRESSION_FIT`、`LANGUAGE_SYSTEM_FIT`、商业计划书适用的六个身份/命题门、`BP_FRONTSTAGE_TERMINOLOGY_FIT`、`HEADING_CONTENT_ALIGNMENT_FIT`、可研适用的 `FS_ARGUMENTATION_VOICE_FIT`、`FS_OUTLINE_PROFILE_FIT`、适用的 `SUMMARY_BUDGET_FIT` 与 `MARKET_ANALYSIS_FIT`；可研额外输出 profile 选择、来源优先级、当期模板交叉映射及实务模板变量清洗记录。

## 质量检查
- 强制要求是否逐项覆盖。
- 章节是否服务真实用途，而非照搬模板。
- 商业计划书是否已把后台交易字段翻译成专业前台标题；是否用“购买对象”“交付结构”或后台工件名污染目录；每个标题的功能、章节角色和正文锚点是否一致。
- `FS_STANDARD_OUTLINE_UNIVERSAL_FIT` / `FS_OUTLINE_PROFILE_FIT` 是否通过：所有可研一级章数、名称和顺序是否完全一致，节能/实施章是否仍独立，重复第三章是否已二选一，企业10章目录是否零命中。
- `FS_OUTLINE_STRUCTURE_FIT` 是否通过：章内题项、项目概况9项、资金用途/来源层级和固定表名是否与《可研标准大纲（2）》完全一致。
- 每章是否能回到证据或明确标为假设/待补证。
- 《语言系统卡》是否服务当前文种；可研是否没有被强迫故事化，商业/融资/合作文件是否已建立可持续的主语链和纵向经营因果。
- 摘要预算是否在写作前按当前模式冻结；市场/需求章节是否来自已完成研究，并按当前文种投影而非复制竞赛模板。

## 失败模式与升级条件
- 失败模式：一键生成超长大纲；把目录当正文；重复章节；无证据也承诺完成。
- 升级条件：模板冲突、用途改变、关键章节无来源、规范版本无法确认。

## 证据与可复制性边界
大纲结构是课程演示与跨课抽象，不构成法定模板。[观察]/[推断]

## 来源课次
14. 计划书大纲生成；15. 可研大纲生成。

## 直播案例校准
- 大纲必须同时冻结章节主责矩阵：目录覆盖不等于内容可在各章重复展开；每个事实/判断只有一个主责章节，摘要、概述和结论只能压缩回引。[CHAPTER_BOUNDARY_FIT]
- 大纲的第一列不是章节，而是读者要做的决策；每章要回答一个决策问题，并绑定证据。[推断；直播 013/022/023]
- 找不到模板时，先查现行标准、报送要求和当地口径；相似案例只是候选结构，不是标准。[推断；直播 018/019]
- 如果同一需求实际包含可研、初步设计、融资、上会方案或落地手册，先拆交付物与责任人，不把多份报告塞进一个目录。[推断；直播 015/018/025/026]
- 客户资料的分类轴不等于报告章节轴：资源、产品或“吃住行游购娱”等清单先映射到决策问题，再分配到市场、商业模式、建设/履约、投资、效益和风险。[推断；最终成稿校准 5/24]
- 按决策风险和审查卡点分配章节深度、表格数和专业接口，不平均铺字数；每章写清决策问题、输入、输出表和放行条件。[推断；最终成稿校准 5/28]
- 把《交付规格卡》转成《章节预算表》：每章登记决策问题、证据/机理、有效字符范围、必需表图/附件、责任人和放行条件；篇幅按风险加权，不平均分配，也不允许用重复、套话、空表或无来源细节补量。[推断；七案例成稿体量校准]
- 《章节预算表》的“有效字符范围”由 `validate_length_target.py plan` 按冻结的 `length_target` 生成：订单没有登记篇幅目标时，先按 `length-control-contract.md` 第1节补登记目标和来源；各章权重按决策风险分配，各章合计等于正文总预算。页数目标换算后与正式可研 35000 字符下限冲突时，先告诉用户，由用户决定。[用户反馈；2026-10-18 篇幅跑偏]
- 每个关键数字只指定一个主参数字段/主表；摘要、正文、其他表格和结论只引用或由同一数据源生成，不重新手录第二套数。[反规则；六案例最终成稿校准 6/6]
- 按文件角色分层：低阅读门槛路演可用“决策主稿＋技术/财务附录”，政府或专业审查则保留强制目录和专业接口（可研除外：一级目录固定统一 13 章，指定模板要求映射嵌入）；不把项目专属检查固化为所有项目章节。[推断；六案例最终成稿校准]
- “建设—产出—运营”可检查缺口，但不能强行变成所有项目的章节名。

## 路由回传

本 Skill 的结论为暂不承接、转专业人员、`BLOCKED_TOOLING` 或升级条件成立，或用户需要人工帮助时，按 `../beiming-writing/references/about-beiming.md` 第3节在回传末尾附一句能力边界提示（同一对话不重复）；用户问起北冥老师时按第1节回复。介绍和联系方式不得写进客户稿或要发给客户的话术。

完成当前任务后，明确返回：本 Skill 的实际结论、仍缺输入、是否可继续、最值得处理的下一类问题。不要自动预设固定长链；由 `beiming-writing` 根据实际输出重新路由。
