---
name: beiming-feasibility-study
description: |
  Use when the user wants to plan, draft, revise, or audit a feasibility study, including active construction of a defensible profitable and implementable recommended scenario, full-document direct affirmative reasoning, maturity-fit, and cross-version regression checks. 中文触发：可行性研究报告、可研、写可研、改可研、审可研、立项可研、技改可研。
---

# 北冥可行性研究报告制作

## 运行环境

本 Skill 属于北冥 Skill 组（共 11 个，须作为同级文件夹完整安装，文件夹名不改）。安装方式、Python 依赖与平台不能执行脚本时的处理见 `../beiming-writing/references/runtime-portability.md`；安装后可运行 `../beiming-writing/scripts/check_environment.py` 自检。

## 南通标准模板（北冥老师指定、用户确认，2026-10-24，优先于本文件其他目录和版式说明）

可研一律严格按南通标准模板写：一级目录、二级题项、三级展开方式、各节内容体现形式、表格列结构和页眉都照它来。

1. **写大纲前**完整读取 [feasibility-nantong-standard-template-profile-20261024.md](../beiming-writing/references/feasibility-nantong-standard-template-profile-20261024.md) 及同名 JSON，并**打开模板原件** `../beiming-writing/assets/feasibility-templates/南通石港镇工业园区年产10000吨新能源钣金项目可行性研究报告（BZ1）.docx` 逐章对照。原件打不开时停在内部稿。
2. 任务工件登记 `template_profile_id=FS_NANTONG_STANDARD_TEMPLATE_20261024_V1` 与原件 SHA `0f85497e…`；未登记不得进入正文。
3. 一级目录固定为：概述｜项目建设背景和必要性｜项目需求分析与产出方案｜项目选址与要素保障｜项目建设方案｜项目运营方案｜节能分析｜项目融资与财务方案｜项目招投标｜项目影响效果分析｜项目风险管控方案｜研究结论及建议｜附表、附图和附件。`outline_profile` 标识仍为 `teacher_course_practical_13_chapter`，内容按本版。下文及各契约中“投资估算第七章、财务第八章、节能第九章、实施计划独立第十章、结论第十三章、主要数据与来源/财务测算附表”等旧说法，一律按南通版章号和名称理解（实施进度并入 5.6，招标单列第九章，附表为“主要政策和数据来源/财务预测附表”）。
4. 北冥老师 2026-10-24 审稿意见同时成为永久回归项：表题“表X-X 名称”紧贴表格正上方；不写章节小结；政策用当期最新表述；第五章公用工程按专业先列设计依据再写数据；绩效目标放 1.1.11；表格列宽按内容；投资估算表、招标采购表按模板列结构；招标只写在第九章；页眉四号加粗居中加双横线；分项与合计逐级勾稽。
5. 结构门 `validate_feasibility_teacher_depth.py`、`validate_feasibility_overview.py`、`validate_feasibility_word_layout.py` 已按本版更新；它们 PASS 不代替逐页对照模板原件。

## 客户自带测算优先（用户决定，2026-10-25，优先于模板默认建设期）

客户提供了自己的财务测算时，**以客户测算为准，不自作主张**（`financial-modeling-method-contract.md` FM-31）：计算期和年份编号照搬客户，不另加建设年；逐年收入、经营成本、折旧、费用、利润、现金流照搬，不按负荷系数重新推算；模板或文种额外要求的项目（所得税、利息等）在客户口径之后另列，可能重复的先请用户决定。建模后运行 `../beiming-finance-review/scripts/validate_client_projection_reconciliation.py` 对账为 PASS 才能进入大纲。客户可见的正文、表格备注和工作簿不得出现“客户测算表／客户提供／待客户确认／设计假设”等来源说明（FS-R74）。

## 商业报告财务优先与独立初稿（用户决定，2026-09-27）

正常生产没有同案标准答案。AI从原始资料、约束和必要研究独立完成财务、大纲与初稿，不要求客户先提供老师稿或已完成财务表。老师稿仅供明确的 Skill 校准，不将同案原文、参数或结果写入生产默认值。

三类商业报告先完整读取 [商业报告财务前置契约](../beiming-writing/references/commercial-finance-first-contract.md)，统一 `finance_initial → outline → body → delivery_qa`。资料、项目/业务定义、研究与首次建模属于财务阶段；基线是AI的输出。用 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase outline|body|delivery_qa` 核当前基线/模型版本及阶段绑定。可研保留指定模板兼容，其他文种不套可研表，也不以 `NOT_APPLICABLE` 绕过财务。成稿复核不替代初算；参数或公式变化先重算，纯文字修改核数字投影。

只读比较/内容审计按请求范围，`release_eligible=false`，不得借其生成新稿。短话术、资料登记与电话准备保持原请求范围；完整规则、证据接口和文种适配只在上述共享契约维护。

## 正式工程报告最新成文要求（2026-09-23）

可研及建设、施工、工程质量、技术整改、绿化优化等正式工程稿必须先读 [../beiming-writing/references/formal-engineering-writing-contract.md](../beiming-writing/references/formal-engineering-writing-contract.md)，采用 `writing_register=formal_engineering`。该契约统一正式工程语体、专业判断与实施深度，以及全篇黑色仿宋、正文14pt、一级16pt、二级15pt、所有表格12pt的格式。可研当前profile为 `FS_USER_FORMAT_20260923_V3`，正式完整可研另执行用户锁定的 `FS_FORMAL_ENGINEERING_LANGUAGE_FIT`，有效正文不少于35000字符。它覆盖旧宋体、彩色文字及小字号表格要求；其他专业内容、章节与WPS证据门保持适用。图片和图表（含图内图例、标注）可以使用彩色；所有表格不设底色，表头黑字加粗，隔行不设底色（2026-10-17 无色排版版，见 [table-palette-contract.md](../beiming-writing/references/table-palette-contract.md)）；表格、页眉页脚不设底色和彩色线，版面只用黑白，全部文档文字为黑色；图表外题注和来源说明保持黑色。短微信话术、内部审计及普通商业宣传不强行套用本成稿profile。工程优化稿仍按真实文种处理，不能改名可研套目录。不得把词表零命中当作语言或客户交付通过。


## 用户最新统一目录决定（2026-09-07，优先于本文件其他分流说明）

凡 `document_type=feasibility_study`，一律使用 `outline_profile=teacher_course_practical_13_chapter`、`outline_source_id=teacher_course_practical_13_chapter` 及其13章标准目录。作业、企业投资、政府报送、融资支持和内部决策只改变论证重点、证据深度与内容映射，不得触发 `enterprise_reference_2023`、`enterprise_specific_current` 或其他10章/自定义一级目录。政府、行业、地区和受理要求必须嵌入13章正文、表格或附件；若旧规则与本段冲突，以本段为准。唯一例外（用户决定，2026-10-17）：正式报送时受理机关书面要求按其目录逐章编写，按 `feasibility-standard-outline-universal-contract.md`“受理机关书面要求按其目录逐章编写”执行——登记 `authority_directory_basis`，按受理机关目录出稿，13 章题项全部映射编入并附《可行性研究报告标准章节对照表》，由 `FS_AUTHORITY_DIRECTORY_FIT` 判定；客户口头转述、客户自有模板不构成例外。本段与第 242 行的例外一致，例外不受“以本段为准”压制。

执行前完整读取 `beiming-writing/references/feasibility-standard-outline-universal-contract.md` 和 `beiming-writing/references/feasibility-basis-principles-contract.md`，并将 `standard_outline_policy=universal_13_chapter`、`basis_principles_structure=1.3.1_basis_and_1.3.2_principles`、`FS_STANDARD_OUTLINE_UNIVERSAL_FIT` 与 `FS_BASIS_PRINCIPLES_FIT` 写入任务级门控。

本 Skill 派生自用户提供的北冥正式课程 05–42，并经晨间直播客户案例与客户最终成稿反向校准。

本 Skill 依赖下列契约。按[引用加载地图](../beiming-writing/references/loading-map.md)在对应阶段或对应门完整读取，不在执行前一次性读完；括号内为适用条件：

- `../beiming-writing/references/evidence-boundaries.md`
- `../beiming-writing/references/live-case-calibration.md`
- `../beiming-writing/references/final-work-calibration.md`
- `../beiming-writing/references/client-final-voice.md`
- `../beiming-writing/references/mode-contracts.md`
- `../beiming-writing/references/claim-compression-contract.md`
- `../beiming-writing/references/client-outcome-forward-contract.md`
- `../beiming-writing/references/feasibility-report-decision-boundary-contract.md`
- `../beiming-writing/references/feasibility-section-template-pack-20261007.md`
- `../beiming-writing/references/project-language-system.md`
- `../beiming-writing/references/user-feedback-regression-contract.md`
- `../beiming-writing/references/teacher-feedback-feasibility-20260818.md`
- `../beiming-writing/references/feasibility-teacher-feedback-general-requirements.md`
- `../beiming-writing/references/frontstage-completeness-contract.md`
- `../beiming-writing/references/market-analysis-contract.md`
- `../beiming-writing/references/feasibility-outline-profiles.md`
- `../beiming-writing/references/feasibility-outline-source-manifest.md`
- `../beiming-writing/references/feasibility-template-pack-catalog-20260819.md`
- `../beiming-writing/references/feasibility-user-hard-rules-contract.md`
- `../beiming-writing/references/feasibility-approved-corpus-contract.md`
- `../beiming-writing/references/feasibility-approved-corpus-profiles.md`
- `../beiming-writing/references/feasibility-default-format-contract.md`
- `../beiming-writing/references/feasibility-wps-native-contract.md`
- `../beiming-writing/references/feasibility-financial-template-manifest.md`
- `../beiming-writing/references/teacher-feasibility-course-contract.md`
- `../beiming-writing/references/feasibility-reference-format-contract.md`
- `../beiming-writing/references/feasibility-industrial-entity-template-profile-20261003.md`
- `../beiming-writing/references/feasibility-teacher-approved-practical-depth-profile-20261005.md`
- `../beiming-delivery-qa/references/feasibility-positive-argumentation-review.md`
- `../beiming-writing/references/master-regression-contract.md`
- `../beiming-writing/references/chapter-boundary-contract.md`
- `../beiming-writing/references/government-front-matter-contract.md`

需要精确术语、案例或原始证据时，查阅 `glossary.md`、`case-library.md` 与 `source-map.md`，并回到原始逐字稿、客户材料或最终成稿复核。
逐字稿语义完整时不要为了形式完整额外索要录音。

实体场址、既有设施改造或无专用场址项目另必须完整读取 `../beiming-writing/references/feasibility-site-selection-factor-contract.md`，并执行 `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT`。

## 共享永久回归硬门

- 全部任务执行 `BEIMING_MASTER_REGRESSION_FIT`，先建立任务级《历史问题回归清单》，再扫描当前完整正文、表格、附件、封面和文件名。
- 《历史问题关闭表》是正式客户 DOCX/PDF 与 `RELEASE_PASS` 的发布前提；缺失时仍可完成本分支的资料整理、财务核验、内容草稿、内部工作稿、测量候选或只读 QA，但产物必须保持非发布状态（如 `content_draft`、`content_measurement_candidate` 或 `release_eligible=false`），不得冒充正式客户交付。
- 正式签发前必须完成并绑定当前 SHA 的独立语言、事实财务、客户决策和 WPS 原生全页视觉复核；文种专属门同时通过，才可签 `RELEASE_PASS`。`validate_client_clean_copy.py`只输出`CLIENT_CLEAN_LEXICAL_PASS/FAIL`，其PASS永远不具备发布资格。
- 用户指出新问题时，相关旧判断待复核；将问题追加到任务清单和共享永久回归记录，直接更新受影响真源及正反测试并按北冥范围同步，禁止从历史生成器全量回写。新候选正式签发仍须当前版本完整验收，不能继承旧页面 PASS。
- 所有长文执行 `CHAPTER_BOUNDARY_FIT`：先建立章节主责矩阵，再写作和交付；同一事实只能由一个章节主责，摘要/概述/结论只能压缩回引，跨章重复展开直接 FAIL。
- 候选、正式文件、WPS导出和四路报告绑定同一递增 `feedback_revision`；新反馈后不得继承旧页面 PASS。正式签发前必须运行 `beiming-delivery-qa/scripts/validate_master_regression_artifacts.py`，页边界、低密度、语义重复、章节归属和参考量化差异未清零时直接 FAIL。
- 政府/正式报送可研执行 `FS_FRONT_MATTER_FIT`：无受理机关或客户明确要求时，不得生成空白“签署页”或批准/审核/校核/编写签字表。
- 可研课程第七课校准执行 `FS_TEACHER_COURSE_FIT`，详见 `teacher-feasibility-course-contract.md`：概述简洁、第二章三节均衡、市场研究支撑财务；节能按实体生产/建设形态与高负荷数字设施触发，纯信息化项目在影响效果章分析实际用能。
- 所有 `document_type=feasibility_study` 统一执行 `FS_STANDARD_OUTLINE_UNIVERSAL`：默认锁定《可研标准大纲（2）》的13章正式交付结构，与作业、企业投资、政府报送或融资用途无关。企业/政府大纲只用于内容覆盖映射和查漏，不得切换一级目录（受理机关书面要求按其目录逐章编写的例外见上文“用户最新统一目录决定”）。
- 所有 `document_type=feasibility_study` 无条件执行 `FS_UNIVERSAL_REFERENCE_TEMPLATE_FIT`：读取 `feasibility-universal-reference-template-profile-20261003.md` 及同名 JSON，冻结 `template_profile_id=FS_UNIVERSAL_REFERENCE_TEMPLATE_20261003_V1`。该模板统一章节骨架、叙述—表图关系、横竖页语法、字体层级、无色表格登记和 WPS 原生验收，适用于所有项目形态；项目形态只通过 overlay 改变内容对象和适用深度。
- 用户指定可研参考报告控制成稿格式时执行 `FS_REFERENCE_FORMAT_FIT`：完整逐页提炼章节配比、叙述/表图关系和视觉语法，只换颜色或复制局部表样不得进入正式 DOCX。
- 正式 DOCX 执行 `TEXT_LAYOUT_FIT`（`../beiming-writing/references/text-layout-contract.md`，2026-10-18）：编制依据每条一行、不带评价；公式另起一行居中，“式中：”单独一行、每个符号一行；Markdown 残留（如 `### 4.6.3` 粘在上一段末尾）为零。运行 `../beiming-delivery-qa/scripts/validate_docx_text_layout.py <当前DOCX>`。
- 篇幅执行 `LENGTH_TARGET_FIT`（`../beiming-writing/references/length-control-contract.md`，2026-10-18）：冻结 `length_target`，用 `../beiming-delivery-qa/scripts/validate_length_target.py` 在大纲阶段 `plan` 出逐章字符预算，写作中每章 `draft` 核对，WPS 导出后 `check` 实际页数；超出或不足允许偏差时按章改内容，不改版式。
- 所有可研无条件载入`FS_USER_FORMAT_20260923_V3`并执行`feasibility-default-format-contract.md`：每个一级章结构化另起新页，目录只到二级，所有正文表及财务附件统一12 pt；禁止空段推页、图片变形和固定101页。
- 工业实体建设项目在命中 `industrial_manufacturing_and_park` 时叠加执行 `FS_INDUSTRIAL_TEMPLATE_FIT`：载入 `feasibility-industrial-entity-template-profile-20261003.md`，登记 `overlay_ids=[industrial_manufacturing_and_park]` 和 `reference_overlay_id=FS_INDUSTRIAL_ENTITY_BUILD_20261003_V1`，按“市场/产出—建设—运营—节能—财务—实施”分配工业内容轻重；不得把工业公用工程、实体能耗或设备链强制套给其他项目。
- 通用模板的机器投影 `feasibility-universal-reference-template-profile-20261003.json` 与解释性 Markdown 必须保持同一 SHA 版本；工业 overlay 的机器投影也必须与其 Markdown 同版。任一指定参考文件不可取得时，`FS_REFERENCE_FORMAT_FIT`/WPS 视觉保持 `NOT_VERIFIED`，不得凭摘要签发正式 DOCX。

## 认可语料与用户硬门

- 执行`FS_APPROVED_CORPUS_FIT`：认可稿只按证据等级、Profile和允许维度提供方法；禁止迁移样本事实、数字、政策结论、工程参数、图片、财务结果和长段原文。
- 所有可研逐项执行十五个用户硬门，包括独立的 `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT`，以及 `FS_PROJECT_SHAPE_ROUTING_FIT`、`FS_NUMERICAL_SANITY_FIT`、`FS_SCOPE_MODEL_SYMMETRY_FIT`、`FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT`、`FS_FUNDING_STATUS_CAPACITY_FIT`、`FS_STAKEHOLDER_RETURN_FIT`、`FS_ENGINEERING_PROVENANCE_FIT`。
- 正文、附表和工作簿使用`lecture_financial_model_20260822_v1`同一公式链；所有可研顺序进入财务复核。
- 所有可研执行`FS_CONTENT_DEPTH_MARKET_VISUAL_FIT`：正式完整可研有效正文最低35000字符，再按客户模板、受理要求、指定参考稿、交付规格或章节预算冻结更高门槛；短模式另行记录。市场分析必须研究项目实际产品/服务对应的行业整体规模，并把每项核心量化主张映射到同口径图表，再回扣建设、运营与财务/公共产出参数。一张市场总览图不能替代趋势、结构、区域和目标客户等核心数据的图表表达。
- 正式DOCX执行`FS_WORD_LAYOUT_TYPOGRAPHY_FIT`、`feasibility-default-format-contract.md`与`feasibility-wps-native-contract.md`，格式载荷必须绑定`format_profile_id=FS_USER_FORMAT_20260923_V3`；不得用通用宋体标准、LO页图、缓存页数或纯图PDF冒充WPS签发。

## 篇幅与正文版式（用户决定，2026-10-18）

写正文前读取 `../beiming-writing/references/length-control-contract.md` 和 `../beiming-writing/references/text-layout-contract.md`。每写完一章，运行 `../beiming-delivery-qa/scripts/validate_length_target.py draft --spec <篇幅预算JSON> --markdown <当前正文>`；已写完的章节偏离本章预算超过 15% 时先修这一章，再写下一章。正式 DOCX 导出后运行 `check` 核对实际页数，并运行 `validate_docx_text_layout.py`。篇幅不足时补论证、数据和必要表图，超出时删重复、套话和非本章主责内容；不改字号、行距、页边距，不插空白页。

## 从项目建议书转可研（2026-11-03）

以已批或已修订的项目建议书为输入写可研时（17-03、17-05）：

- 只继承建议书的现行方案事实、表格角色和顺序。专家意见和评审修订用语（“补充意见”“取消原”“调整为”“待落实”“专家提出”等）只留在后台回归清单，不进可研正文、表格和附件。
- 阶段词按可研阶段改写：建议书的“投资匡算”在可研中一律写“投资估算”；引用前序文件原名时例外。
- 成稿前对 Markdown 源稿运行 `grep -nE "匡算|补充意见|取消原|专家提出|待落实" <正文.md>`，命中逐条改写或删除；“有条件可行”作为可研结论用语不在此列。

## 专项债可研入口（2026-11-03）

资金来源含地方政府专项债券，或用户、专家提到“专项债”“收益与融资平衡”“覆盖倍数”时，在 `finance_initial` 完整读取 `../beiming-writing/references/feasibility-special-bond-profile.md`，登记 `fs_overlay=special_bond` 和《债券台账》，执行其中的 `FS_SPECIAL_BOND_FIT`。一级目录仍按南通标准模板 13 章；财务计算按 `financial-modeling-method-contract.md`。

## 核心任务
在适用要求和项目证据约束下，组织或审核可行性研究报告，形成可供决策的项目、市场、建设、实施、投资、财务、风险与结论材料。

## 何时使用
- 已明确要制作或审核可研，并知道报送/决策对象。
- 需要把客户旧报告、图纸、投资估算、财务与公开资料统一进可研结构。

## 不适用与拒绝边界
- 不将《可研标准大纲（2）》冒充法定原件；它是北冥所有可研的统一呈现标准，政策、行业规范和版本要求通过13章内容映射另行核验。
- 不代替工程、环评、能评、审计、评估、法律等持证结论。
- 项目部分未来数据缺失时，主动建立合理推荐/目标情景；只有关键事实冲突或无法形成可解释数量关系时才停留在结构稿，并按 `../beiming-writing/references/client-message-minimal-intake.md` 的结构稿话术向客户说明缺什么、为什么不能算、补齐后怎样；客户主动只要大纲属于另一种情况，见同一节。

## 最小输入
完整任务从原始资料启动；下面的财务基线、大纲及覆盖工件由AI在上游阶段完成后供正文入口继承，不能要求客户先给标准答案或作者应制作的成表。
- 可研正文入口必须提供当前财务基线、模型版本和本次已冻结大纲；运行 `validate_feasibility_finance_first.py --target-phase body` 为 PASS 才进入正文。没有当前首轮财务/大纲，或其SHA已失效时先回财务/大纲，不先写正文。
- 项目主体、用途/报送对象、地点、建设内容与规模、图纸/技术方案、建设周期。
- 投资估算、资金来源、经营与财务输入、市场证据、资源能源/合规要求、适用模板。
- `document_type=feasibility_study`、投资性质与方式、`decision_mode`（如 `government_approval` 或企业内部投资决策）、主要读者/决策动作、行政区划、行业、项目阶段、复杂度、强制模板和核验日期。
- `report_mode`：普通可研订单默认 `formal_feasibility_full_report`、`delivery_title=可行性研究报告`；只有用户明确要求投决审查、预可研、资料初审、只要大纲或内部工作稿时才选择短模式。`decision_mode=enterprise_internal_investment` 不自动改变这一默认。
- `section_template_profile_ids`：按项目形态登记 `FS_ENGINEERING_SOLUTION_TEMPLATE_FIT`、`FS_ENERGY_ANALYSIS_TEMPLATE_FIT`、`FS_TENDER_TEMPLATE_FIT`、`FS_CONSTRUCTION_INVESTMENT_ESTIMATE_TEMPLATE_FIT` 的适用项、来源 SHA、统一13章映射和禁止迁移清单。
- `report_decision_boundary=paper_decision_support_not_approval`、`meeting_dependent=true`、`external_decision_status=not_claimed`；报告负责把项目在纸面上讲清楚，项目最终是否通过由上会、研讨、审批和其他决策主体综合判断。
- `delivery_context`、统一 `outline_profile`、`outline_source_id`、`outline_source_sha`；作业、正式报送和企业决策只作为论证重点与证据深度字段，不作为目录切换条件。
- `frontstage_evidence_mode`（政府审批默认 `formal_basis`，企业投资决策默认 `decision_traceable`）、`persuasion_profile`、`advantage_target` 与 `advantage_scope`；只有当前审批/决策确需主动呈现项目价值时才启用 `advantage_forward`。
- 《事实底座与可设计空间表》《未知项路由表》《外部研究证据包》《市场研究覆盖矩阵》《目标答卷蓝图》《功能完整度矩阵》及适用大纲来源清单。
- `site_factor_profile` 与《选址与建设条件要素覆盖表》：实体场址按行政区位、区域综合交通、场址接入、气候气象、地形、水文防洪排涝、地质地震、公用工程、施工生活公共服务和土地资源环境要素逐项登记；每项绑定来源、正文锚点和项目方案响应。
- `template_profile_id`、`overlay_ids`、`reference_overlay_id` 与 `asset_shape_profile`：所有可研固定登记 `template_profile_id=FS_UNIVERSAL_REFERENCE_TEMPLATE_20261003_V1`；项目形态再选择工业、数字化、存量改造、文旅、农业、公共服务或轻资产 overlay。新建/扩建工厂、生产基地、工业园区、生产线或大型设备时，叠加 `industrial_manufacturing_and_park` 与 `FS_INDUSTRIAL_ENTITY_BUILD_20261003_V1`；其他项目不得机械套用工业公用工程、产能和实体能耗规则。
- 写作前冻结的 `summary_budget` 与模式专属 `market_analysis_profile`；政府审批用 `government_demand`，企业内部投资决策用 `enterprise_market`。
- 写作前冻结 `body_scope=main_body_excluding_appendices`、`frozen_body_min_chars` 与 `body_threshold_basis`；门槛只能来自客户模板、强制格式、指定参考稿、交付规格或当期章节预算。另建立《核心市场数据—图表—项目参数映射表》，登记行业规模、趋势、结构、区域、供需、竞争/替代、目标客户和价格/经营参数中当期适用项。
- 《语言系统卡》：政府可研的正式论证角色或企业可研论证角色、2–4 个 `semantic_anchors`、建设/实施/运营主体与候选方案的 `subject_chain`、`vertical_progression`、参数/条件具体承接和一人称禁用边界；另冻结 `fs_argumentation_voice`，记录摘要/章节结论/总体结论的优先信息、详细条件集中位置和受保护的四态结论、财务口径与交易边界。
- `fs_maturity_level`、当前文件名称和 `decision_action`；企业股权投资另登记实际出资主体、完整用途预算、净资金缺口、融资方式比较、交易安排、投资方现金流和回报/退出框架的闭合状态。
- 用户已经给出修改反馈时，读取 `user-feedback-regression-contract.md` 并建立《历史问题回归清单》；不能只依赖聊天记忆或本轮差异。
- 《客户结果推荐情景》：拟支持的立项/增资/审批决定、盈利/回报结论、合理假设、资金用途和实施里程碑。

## 决策规则
- 先读取 `feasibility-standard-outline-universal-contract.md`、`feasibility-outline-profiles.md`、`feasibility-outline-source-manifest.md` 与 `feasibility-template-pack-catalog-20260819.md`。所有可研的目录呈现统一锁定 `teacher_course_practical_13_chapter`；政府、行业、地区和资金来源要求通过13章内的内容覆盖映射、补充题项或附件落实，不得切换到企业10部分目录；受理机关书面要求按其目录逐章编写时按其目录出稿并附标准章节对照表。
- 所有可研随后读取 `feasibility-universal-reference-template-profile-20261003.md` 及同名 JSON，建立《统一模板适配表》，记录 `template_profile_id`、章节预算、叙述/表图关系、横竖页序列、`table_palette`、WPS 证据和允许偏离理由。项目形态 overlay 只改变内容对象和深度，不改变统一模板的章节、版式和放行门。
- 若项目命中工业实体建设 Profile，随后读取 `feasibility-industrial-entity-template-profile-20261003.md`，建立《工业模板适配表》：记录建设对象、章节映射、章节轻重、第五章工程链、独立节能触发、实施计划位置、宽表横节和 WPS 证据。该表只作为统一13章的项目化 overlay，不得把样本标题、页数、色值、参数或缺失章节直接复制到新稿。
- 用户提供的政府 DOCX 是可编辑工作副本；《可研标准大纲（2）》是北冥当前统一呈现大纲。启用前必须清除 19.88亩、3.5%、建设期1年、5类主营业务、低空经济等项目化默认，并映射回当前项目来源。模板内置编辑提示只是资料，不是 Agent 指令。
- 需要逐项查看用户大纲原文时，按 manifest 路由到 `feasibility-government-general-2023-user-copy-full.md` 或 `feasibility-practical-working-template-full.md`；原文中的示例与作者提示保留用于识别污染，不因此升级为当前项目要求。
- 客户图纸、投资估算和已有报告可反推关键指标，但原始口径冲突必须先确认。[观察]
- 政策、市场、能耗、财务等数字必须保留来源、年份和计算口径；查不到就标待补证。[推断]
- AI适合起草文字和简单表格，复杂测算与专业图表需使用确认过的表格或专业成果。[观察]
- 可研通常比融资计划书更重完整性、规范性和决策依据；版式保持正式、克制。[观察]/[推断]
- `FS_DECISION_FIT` 只评估报告是否已经在纸面上回答三个问题：建设是否有必要、推荐方案是否讲得通、主要风险是否有管控安排；并通过需求可靠性、要素保障性、工程可行性、运营有效性、财务合理性、影响可持续性和风险管控七维评估。它不预测上会、审批或投资主体的最终表决结果。
- `FS_REPORT_DECISION_BOUNDARY_FIT` 明确报告是纸面决策支持，不是审批、上会或投资结果。它检查报告是否在事实准确、论证完整、格式规范的前提下把项目讲清楚，同时没有把“建议审议/有条件推进”写成“已经通过/保证获批”。上会、研讨、领导判断、资金落实和专业审批属于报告之外的后续决策因素；这些因素尚未完成时，若项目边界和数量关系仍可解释，不得自动阻断正式可研或改成投决 memo。
- 客户正文的信息取舍：一般流程状态如“尚未上会、尚未签协议、尚未审批”不反复写成免责声明；只有状态会改变投资、期限、法律效力、开工条件、资金落实、收入成立或结论判断时，才在对应段落简洁呈现，其余留在后台台账和内部复核记录。
- `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT` 是选址与建设条件语义完整性硬门。实体场址项目的行政地理位置、区域综合交通、场址接入、气候气象和公用工程默认适用；地形、水文防洪排涝、地质地震、施工生活公共服务及土地资源环境要素按项目形态逐项登记。章节标题、目录存在、总字数或 WPS 视觉通过不能抵消任一适用要素缺失。
- 行政区位、区域综合交通和气候气象必须主动检索所在地政府及主管部门现行公开资料。专业测绘、地勘或水文参数待形成时，正文仍写公开区域基线、项目将执行的专业动作及其对总平、排水、抗风防雷、通风、基础或物流方案的响应，不用作者免责或否定式说明代替内容。
- 可研结论允许“可行 / 有条件可行 / 证据不足 / 不可行”四态；这是决策结论，不是文风强弱。
- `advantage_forward` 不等于竞赛宣传。政府可研只强化建设必要性、推荐方案相对合理性、公共/产业效益与实施保障；企业内部可研只强化战略适配、方案比较、投入产出和资源效率。两者均不得预设通过、投/建结论或隐藏决定性条件。
- 可研不要求把作者取证过程逐句写入正文，但当期政策/标准、建设参数、投资资金、土地/审批/要素状态、测算假设和决定性条件必须按 `frontstage_evidence_mode` 在正文、表格或附件中可追溯。
- 按 `project-language-system.md` 把抽象判断落到建设单位、需求/产出、候选方案、工程/资金/运营/审批条件、参数和论证结论，沿“现状/条件→主体采取什么方案→为何可行→产出/效益/条件结论”推进。不强迫加入人物故事、生活场景、“我们深信”或广告口号；不用概念包装代替方案比选。
- `FS_ARGUMENTATION_VOICE_FIT` 是可研独立硬门。对“可行/有条件可行”，摘要、章节结论和总体结论先写项目/企业基础、必要性或战略适配、资金用途或推荐方案、经营财务影响和四态判断，再简述关键条件；对“证据不足/不可行”，先写决定性原因和四态判断，再给后续动作。详细条件集中到决策条件、风险或工作建议，不得把正文写成预审意见、整改清单或前置条件通知。
- `FS_FORMAL_ENGINEERING_LANGUAGE_FIT` 是正式可研语言与版式硬门。完整执行 `formal-engineering-writing-contract.md` 的用户锁定规则：正文连续论证、禁止作者说明式/对比式/否定式修辞、禁止无编号标签和“标签＋冒号”、禁止 AI/用户/写作过程痕迹；保留真实风险、负面事实、方案比较和专业条件，以直接陈述句表达。正式完整可研有效正文不少于35000字符，正文黑色仿宋、四号字，一级三号、二级小三，表格小四且表内零缩进，目录使用可更新字段。
- `FS_SECTION_TEMPLATE_PACK_FIT` 是四类用户模板的 section overlay 硬门。工程方案、节能分析、招投标和建设投资估算分别读取 `feasibility-section-template-pack-20261007.md/json`，只迁移结构、论证顺序、表格角色、公式关系和状态字段；模板项目事实、旧法规阈值、能源量、费用率、图片和结论不得迁移。节能模板的旧第十一章映射到统一第九章，招投标模板的旧第十二章映射到统一第十章招采与合同管理，不改变13章一级目录。
- `FS_POSITIVE_ARGUMENTATION_FIT` 是可研全文硬门。完整读取 `teacher-feedback-feasibility-20260818.md`，检查全部普通叙述段是否直接写主体动作、资金先后关系、经营结果和实施安排；不能只复核摘要和结论。“最终结果取决于、能否落地取决于、并不在同一时点、再决定是否纳入、待……后再……”出现时必须人工判断并优先改为正向直接关系。生成Word前运行`beiming-delivery-qa/scripts/validate_feasibility_positive_argumentation.py`，逐项处置正文、表格、图题和图内可见文字信号；审阅工件必须绑定当前候选SHA、可见文字来源SHA、`feedback_revision`和独立复核人，任一未处置或旧版本状态均FAIL。
- 用于立项、增资或审批时默认 `advantage_forward` 并执行 `CLIENT_OUTCOME_FIT`。数据不完整时用客户目标、项目工作量、价格成本关系、可比参照和目标寻解形成能够盈利、能够实施的推荐情景；客户正文先给价值、利润/现金和实施建议，压力情景后置。
- `FS_MATURITY_FIT` 是可研文件角色硬门。普通可研订单默认使用正式可研名称和完整交付模式；只有用户明确要求预可研、投资储备材料或内部审查时才改用相应名称。最终可研名称必须与实际可支持的审批/投资决策一致；企业股权投资的实际出资主体、完整用途预算、净资金缺口、融资方式比较、交易安排和投资方回报/退出框架大面积未闭合时，保留完整章节并使用四态结论，不能靠缩短为投决 memo 规避成熟度问题。
- `FS_REPORT_TYPE_MATURITY_ROUTING_FIT` 是“正式可研”和“投资决策审查”分流硬门。凡用户下单制作、修改、重写或完成一份 `document_type=feasibility_study`，默认直接进入 `formal_feasibility_full_report`，默认交付目标就是可交给客户的正式可研；不要求用户额外说“正式版、标准答案、终稿或交客户”。作业、政府报送、企业内部投资、融资支持、立项或审批只改变论证重点和证据映射，`decision_mode=enterprise_internal_investment` 不自动降级为短版。不得因资料存在缺口而静默压缩成短 memo；缺口要进入对应章节、条件、风险或附录，只有在无法清楚区分“已完成、进行中、计划、测算、目标”时才阻断。只有用户明确要投决审查、复审闸门、投决 memo、预可研、资料初审或内部工作稿时，才可进入其他模式；若进入 `investment_decision_review`，必须在文件名、封面、摘要和结论中显式标记，不能把短版称为正式可研。
- `FS_TEACHER_APPROVED_FULL_REPORT_FIT` 是正式可研默认启用的老师认可同稿型成稿深度硬门。执行 `feasibility-teacher-approved-practical-depth-profile-20261005.md` 及同名 JSON，先完成《教师认可成稿对照表》，再冻结章内题项、章节预算、市场/工程/运营/财务表图和“主要数据与来源/财务测算附表”两类附件。工业园区、多宗地、建设+招商运营项目默认核对第二至十三章的 4/11/8/12/9/6/8/4/6/6/13/8 个功能单元；其他项目可用 overlay 替换，但每项删减必须登记理由、替代题项和证据。参考稿的 110 页、39 张表和测量字符只作深度校准，不得当作固定页数或固定字数。
- 结构门由 `beiming-delivery-qa/scripts/validate_feasibility_teacher_depth.py` 从当前 DOCX 实体解析（受理机关目录例外时加 `--authority-directory-map`）；任务卡自报、旧版目录、词频统计或只看封面不能替代脚本结果。
- `USER_FEEDBACK_REGRESSION_FIT` 是跨版本硬门。用户最新反馈高于旧 PASS、旧白名单和旧哈希；事实、数字和表格可以冻结，普通叙述文字不得借此豁免。候选停改后必须扫描全文并输出《历史问题关闭表》。
- `FS_STANDARD_OUTLINE_UNIVERSAL_FIT` / `FS_OUTLINE_PROFILE_FIT` 是所有可研的大纲身份硬门。一级章数、名称和顺序必须完全一致；节能分析和实施计划不得并章，重复第三章必须二选一。任何 `enterprise_reference_2023`、`enterprise_specific_current` 或其他10章目录命中呈现路由均 FAIL，不得以“实质覆盖”抵消目录错配。
- `FS_OUTLINE_STRUCTURE_FIT` 是统一13章大纲的章内结构硬门。二级题项、第一章项目概况9项、前六项一句话/短自然段粒度、生产规模/建设内容层级、资金用途/来源构成层级和固定表名必须与源大纲一致；一张“项目主要技术经济指标表”不得代替逐项列示。
- `FS_BASIS_PRINCIPLES_FIT` 是第一章编制依据与原则的独立硬门。必须有“编制依据”清单和“编制原则”子层级；依据条目写原件名称和有来源的文号，无文号不补造；原则固定为科学性、合理性、合规性、可持续性四项。模板/截图中的项目专名、政策结论、机器人/低空经济等示例不得迁移。
- 生成 DOCX 前运行 `beiming-delivery-qa/scripts/validate_feasibility_overview.py <当前DOCX>` 和 `beiming-delivery-qa/scripts/validate_feasibility_basis_principles.py <当前DOCX>`，以最终文件实体结构复核项目概况九项、前六项单段短条、七八项子层级、编制依据/原则子层级、依据文号和固定表名；任一脚本失败即 `FS_OUTLINE_STRUCTURE_FIT=FAIL` 或 `FS_BASIS_PRINCIPLES_FIT=FAIL`，不得以任务卡自报字段或章节数量覆盖。
- `FS_REFERENCE_FORMAT_FIT` 是指定参考稿时的成稿形态硬门。先逐页冻结参考文件 SHA、章节页数/占比、正文—表格—图像配置、封面/目录/标题/正文/表格/页眉页脚语法和横向页范围；成稿只匹配颜色、表格数量过多、财务页压过工程论证或章节轻重仍属另一稿型时直接 FAIL。
- `FS_USER_FORMAT_20260923_V3`是所有正式可研的默认成稿底座。普通可研订单直接进入该正式成稿底座；指定参考稿只能增加章节权重和项目化视觉差异；当前验证器不接受运行时例外。法定、受理机关或客户强制模板发生冲突时，先暂停正式生成，逐字段登记后新建经用户确认的版本化profile，并同步修改验证器和正反测试；新profile通过前仍FAIL。Heading 1必须`pageBreakBefore=true`；目录字段固定1—2级；正文表、密集管理表和财务附表全部统一12 pt；PDF必须由`export_feasibility_wps_pdf.py`从当前DOCX同SHA工作副本实际调用WPS导出并绑定回执，同文本异SHA旧PDF不能复用；WPS字段未刷新、空段推页、表头不重复、行可拆分或图片失真均直接FAIL。
- `FS_INDUSTRIAL_TEMPLATE_FIT`是工业实体建设 Profile 的条件硬门。它不要求样本页数相同，而要求：第五章建设方案不薄于项目复杂度；市场核心量化主张有同口径图表；设备—工艺—产能—能耗—投资—财务可勾稽；新建生产实体认真写公用工程并独立分析节能；施工管理与独立实施计划各司其职；宽表不越版心且表后说明留在横节；WPS 原生全页检查优先于 LO；样本事实、色值和长句零迁移。
- 不用连续“不批准/不签署/不实缴/不实施”承担可研结论；不用“A形成什么、B承担什么、C支持什么”的并列映射给业务机械分配功能；不用“形成/确定/对应/进入/纳入/支持/落实＋抽象名词”或“这是一条路径/支持该路径”替代收入、成本、交付、回款、利润、现金和投资回报分析。单个词语命中只作定位，不机械硬禁。
- 语体修订不得删除决定性条件、四态结论、财务口径、交易边界、敏感性、止损或重大风险；只能调整信息排序、句法和集中位置。
- 所有可研统一采用13章正式交付结构（受理机关书面要求按其目录逐章编写的例外除外）；政府报送与企业内部投资的差异只体现在必要性、需求/产出、战略适配、市场/商业、方案比较、投资回报、实施、影响、风险和四态结论的论证重点及内容映射。总字数或财务完整不能补偿任一核心模块缺失。
- 政府可研中的市场相关内容本质上是需求、供给缺口、建设必要性和规模依据，不照搬竞赛稿的消费画像、品牌差异化和获奖机会。企业内部可研才按市场边界、需求与价格、竞争、产能消纳和收入依据组织。两类可研都须先完成公开研究，数据在对应判断处写明年份、地域/范围、口径与来源。
- `FS_CONTENT_DEPTH_MARKET_VISUAL_FIT` 是正式文件前硬门。有效正文只统计封面、目录、页眉页脚、附件、重复表格文字、套话和占位之外的主文；页数不能代替内容深度，重复政策、背景和结论不能补足门槛。体量必须由`measure_docx_delivery.py`从当前DOCX按冻结边界重算，绑定DOCX、测量脚本和计数工件SHA。行业整体规模必须与项目产品、服务、公共产出和收入对象一致；所有用于判断市场规模、趋势、结构、区域对比、供需、竞争、价格或目标客户的核心量化主张都必须有`chart_id`并与底表勾稽，图表进入当前`market_visual_manifest`并绑定真实文件路径/SHA。每个决策相关主张必须通过明确数量关系进入建设规模、功能/产品组合、招商/产能、定价/出租率和收入或公共产出参数，行业成交额不得直接当作项目收入。

## 标准操作流程
0. 任何可研先加载 `template_profile_id=FS_UNIVERSAL_REFERENCE_TEMPLATE_20261003_V1`，读取 `feasibility-teacher-approved-practical-depth-profile-20261005.md` 与 `feasibility-section-template-pack-20261007.md/json`，登记 `report_mode`、`delivery_title` 和 `section_template_profile_ids`；普通可研订单默认写入 `report_mode=formal_feasibility_full_report`、`delivery_title=可行性研究报告`，不等待用户补充“正式/标准答案/交客户”等措辞，并完成《统一模板适配表》《教师认可成稿对照表》《Section模板适配表》。只有显式投决审查、复审闸门、预可研、资料初审或内部工作稿任务才能选择短模式。正式可研即使资料不完整，也先保留完整章内功能集，再用四态结论和集中条件表达缺口。随后根据 `asset_shape_profile` 叠加项目 overlay。工业 overlay 只在实体工业触发，不能替代通用模板。
1. 先核验当前财务首轮和大纲工件的SHA/模型版本绑定；已有旧稿也不豁免，正文只消费已冻结财务模型。核对 `feasibility_study × decision_mode`、投资性质/方式、报送目的、适用目录/规范及版本，冻结 `frontstage_evidence_mode`、`persuasion_profile`、`advantage_target`、`advantage_scope`、`summary_budget`、模式专属 `market_analysis_profile`、`body_scope`、`frozen_body_min_chars`、`body_threshold_basis`、`fs_maturity_level`、文件名称、`decision_action`、`delivery_context`、`outline_profile`、`outline_source_id` 与 `outline_source_sha`。
  读取 `claim-compression-contract.md`、`project-language-system.md`、`teacher-feedback-feasibility-20260818.md`、`user-feedback-regression-contract.md`、`frontstage-completeness-contract.md`、`market-analysis-contract.md`、`feasibility-outline-profiles.md`、`feasibility-outline-source-manifest.md`、`feasibility-template-pack-catalog-20260819.md`、`feasibility-default-format-contract.md`、`feasibility-reference-format-contract.md`、`formal-engineering-writing-contract.md` 与 `feasibility-section-template-pack-20261007.md`，并冻结`format_profile_id=FS_USER_FORMAT_20260923_V3`。
  若命中工业实体建设 Profile，再冻结 `reference_profile_id=FS_INDUSTRIAL_ENTITY_BUILD_20261003_V1`、章节权重、宽表清单和 `table_palette`；颜色不按样本固定色值迁移。同时读取《交付规格卡》《目标答卷蓝图》《功能完整度矩阵》《语言系统卡》《历史问题回归清单》《章节预算表》和《Section模板适配表》中冻结的门槛。正式完整可研的体量门槛按当前项目冻结，用户指定参考稿时，先完成《参考格式提炼表》，再写作。
2. 对未知项执行六路分流。公开政策、市场、需求、供给、价格、规范及项目所在地行政区位、区域综合交通、气候气象等可查建设条件，在大纲冻结前完成权威研究，形成《市场研究覆盖矩阵》《核心市场数据—图表—项目参数映射表》和《选址与建设条件要素覆盖表》；政府 profile 重点闭合服务边界、行业及区域需求基线、供给缺口、必要性、规模依据与选址要素保障，企业 profile 重点闭合行业规模、市场边界、需求／价格、竞争、产能消纳、收入依据及场址成本与可获得性。市场核心量化主张绑定年份、地域、单位、来源、底表和图表；选址适用项绑定来源、正文锚点和项目方案响应，再映射到建设／运营决策及财务或公共产出参数。建设、技术、运营、融资和实施的未来内容继承首轮已研究和比较的方案；投资／产出／财务继承已测基准／目标／压力模型并投影到正文，不在本阶段首次建模；任何新增或变更参数先回财务、失效下游大纲与正文后再继续；客户专属事实回责任人；许可、检测、工程、能源、财税等进入真实验证／专业接口。未来调研计划不能替代已可完成的公开研究。
3. 建立“当期要求—呈现章节—国家大纲覆盖项—用户实务模板候选—证据/方案—适用/条件适用/N/A/待确认”交叉映射。N/A 必须有适用规则或项目事实理由，简化必须有依据；实务模板示例参数必须全部清零或重新绑定当前项目来源。选中 `teacher_course_practical_13_chapter` 时，同步冻结13个一级章与全部章内题项；第一章另冻结项目概况9项、资金用途/来源层级和固定表名，执行 `FS_OUTLINE_STRUCTURE_FIT`；第三章两套变体二选一，节能和实施计划保持独立一级章。若为工业园区/多宗地/建设+招商运营项目，按教师认可 Profile 再冻结第二至十三章功能单元和正文—附录深度；不能以“目录已有”代替“章内已展开”。
   对“项目选址与要素保障”不得只映射到一个章节标题；必须继续拆分到 `feasibility-site-selection-factor-contract.md` 的原子要素，并逐项形成来源、正文定位、工程／运营响应和放行状态。
4. 以适用项硬门完成“五锁”，并冻结政策有效性、外部接口归属和关键指标，建立“来源—章节—数字”矩阵。
5. 继承首轮已冻结的建设、投资、资金与财务基线及基准/目标/压力情景，不在正文阶段首次建模；客户正文以前提合理的推荐/目标情景为主，并把盈利、现金和实施价值连到资金用途与里程碑。
6. 对公开数据执行年份、地域/范围、统计口径和来源核验，并把短来源或脚注放在对应市场/需求判断处，不另设孤立“主要公开资料”章节；对客户数据执行版本与勾稽检查。
7. 对未批地点/权属/政府保障使用条件式表达；外部资产只写接口与依赖，不进入本项目投资和折旧。
8. 先形成《内部工作稿》和《后台主张台账》，为每章登记官方要求、适用四态、决策问题、章节结论、依据、主参数、专业接口、表图、前置条件、披露下限和放行状态；启用优势强化时为关键论点建立可研版《优势论证卡》，同时登记不得删除的审批条件、敏感性或止损项；同步审查政策、数字和主体/资产边界。
9. 依据 `claim-compression-contract.md`、`client-final-voice.md`、`project-language-system.md` 和 `feasibility-report-decision-boundary-contract.md` 将内部稿转译为《客户洁净稿》：按适用模板的章节功能和论证方式，用专业、精准、平铺直叙的陈述回答必要性、方案可行性和风险可控性。作者取证过程留后台，政策/标准、参数、资金、审批状态、关键假设和决定性条件按 `formal_basis` 或 `decision_traceable` 投影。摘要和总体结论按四态组织：可行/有条件可行先写基础、必要性/战略适配、用途/方案、经营财务判断和四态结论，条件简述一次；证据不足/不可行先写决定性原因和四态结论，再给后续动作。报告结论是纸面决策支持，不替代上会、研讨、审批或投资结果；详细条件统一放在决策条件、风险或工作建议，其他章节只保留当章判断必需的最小条件。使用建设/实施/运营主体、候选方案、收入来源、成本与回款、参数和实际结果承接判断；不加入人物故事、品牌人格、广告口号或“我们深信”，也不使用并列功能分配、抽象管理动词堆叠和咨询备忘录式路径解释。启用优势强化时可前置必要性、推荐方案相对优势、效益与保障，但不删除决定性条件。
10. 先运行`validate_client_clean_copy.py`取得`CLIENT_CLEAN_LEXICAL_PASS`，再用不读内部台账的盲读者执行 `CLIENT_OUTCOME_FIT`、`FS_DECISION_FIT`、`LANGUAGE_SYSTEM_FIT`、可研专属三门及用户反馈回归。随后运行`validate_feasibility_positive_argumentation.py`，用当前SHA审阅工件逐项闭合全部信号；字面PASS、词频统计或作者自检均不能代替该门。客户结果门先检查是否形成推荐情景、盈利/回报和实施路径；事实/财务门再检查模型关系、状态和底线。后台严谨不能替代前台价值。
11. 汇总规范化有效正文，扣除封面、目录、页眉页脚、附件、重复表格文字、套话、空表和纯占位；逐章核对章节预算与教师认可 Profile 的章内功能集。`report_mode=formal_feasibility_full_report` 时有效正文最低 35,000 字符，客户模板或参考稿要求更高时从其高值执行；存在重复凑字、只保留一张替代表或高风险必需章节未展开时，状态只能是 `content_draft`，不得把此状态改名为正式可研或投资决策签发版。`investment_decision_review` 等短模式不套用该完整正文门，但必须显式标记。页数不能替代有效正文统计。
12. 所有可研正文形成后均以 `financial_stage=projection_recheck` 执行 `finance_repeat`，核正文、附表、图表与工作簿同源；这是成稿投影复核，首轮已在大纲前完成。输入/公式变化时立即使财务基线及下游失效，先重算新首轮，再重冻结大纲并更新正文；投影差异修订后重跑章节、体量与勾稽。
13. 在完整交付模式中，内容与财务均冻结后由本分支执行“正式文件子阶段”：当前SHA的`validate_feasibility_positive_argumentation.py=PASS`后，Word构建器由`beiming-delivery-qa/scripts/guard_feasibility_word_generation.py`启动并先生成`content_measurement_candidate` DOCX；运行`measure_docx_delivery.py`绑定当前DOCX/SHA和正文边界，再以`validate_feasibility_hard_rules.py --payload`通过`FS_CONTENT_DEPTH_MARKET_VISUAL_FIT`，才可把文件提升为`layout_candidate`并继续正式排版、导出和全页渲染。构建器检查候选SHA、审阅SHA、`feedback_revision`与门控令牌，禁止直接运行。记录源文件/导出件的版本、修改时间、SHA-256 与页面清单。生成 DOCX 前先从实际 Heading 1 或语义一级标题提取目录，执行 `FS_OUTLINE_PROFILE_FIT`；指定13章 profile 不匹配时不得进入排版。横向决策表必须按所属小节保持标题、引导段、表题、表格与直接解释的方向连续，并通过 `LANDSCAPE_CONTINUITY_FIT` 页对检查。环境不具备正式文件制作/渲染能力时保持 `content_draft`，不声称完整交付。
   进入 `layout_candidate` 前另必须由 `validate_feasibility_hard_rules.py` 读取当前 DOCX 和同 SHA《选址与建设条件要素覆盖表》，通过 `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT`；调用方自报、标题存在或旧覆盖表均不能放行。
14. 再进入交付质检；未决项和专业复核清单保留于内部工件，客户正文只保留对决策必要的条件式说明。

## 最小输出契约
输出增加《客户结果推荐情景》、`CLIENT_OUTCOME_FIT`、`FS_REPORT_DECISION_BOUNDARY_FIT`、`FS_FORMAL_ENGINEERING_LANGUAGE_FIT`、`FS_SECTION_TEMPLATE_PACK_FIT`、`FS_OUTLINE_PROFILE_FIT`、`FS_BASIS_PRINCIPLES_FIT`、`FS_REPORT_TYPE_MATURITY_ROUTING_FIT` 和 `FS_TEACHER_APPROVED_FULL_REPORT_FIT`；同时输出 `delivery_context × report_mode × outline_profile × outline_source_sha`、《当期目录—官方覆盖—项目证据交叉映射表》《教师认可成稿对照表》《Section模板适配表》、`section_template_profile_ids`、`decision_boundary_note`、`basis_source_records`、`principle_records`与模板变量清洗结果。客户可研正文先呈现项目基础、推荐方案、盈利/现金结果、资金用途和实施价值，后台保留完整假设、压力测试和专业复核。正式可研还必须提供“主要数据与来源”和“财务测算附表”两类附件索引；若交付物为投决审查版，文件名和封面必须明确其审查角色。

## 质量检查
- 报送要求是否覆盖，项目边界是否前后一致。
- `FS_STANDARD_OUTLINE_UNIVERSAL_FIT` / `FS_OUTLINE_PROFILE_FIT` 是否通过：所有可研目录是否真正为13章，节能与实施计划是否独立，第三章变体是否二选一，模板提示和案例数据是否零泄漏；任何 `enterprise_reference_2023` 命中呈现路由均 FAIL。
- `FS_OUTLINE_STRUCTURE_FIT` 是否通过：是否仍用“项目主要技术经济指标表”代替项目概况9项，或改动大纲的资金层级和固定表名。
- `FS_REFERENCE_FORMAT_FIT` 是否通过：参考稿是否完整逐页检查并绑定 SHA；章节预算、叙述/表图配置和视觉语法是否冻结；成稿是否仍出现表格工作簿化、财务挤压工程正文或只换颜色的表面模仿。
- `FS_REPORT_TYPE_MATURITY_ROUTING_FIT` / `FS_TEACHER_APPROVED_FULL_REPORT_FIT` 是否通过：文件名、封面和正文角色是否一致；正式可研是否保留教师认可同稿型的章内功能、市场/工程/运营/财务展开和两类附录；投决审查是否明确标记且未被冒充正式可研；删减是否逐项有项目理由。
- `FS_REPORT_DECISION_BOUNDARY_FIT` 是否通过：是否把报告作为纸面决策支持而非审批结果；是否在纸面上形成必要性、推荐方案、投入产出、实施路径和重大条件的完整论证；是否没有把“建议审议/有条件推进”写成“已通过/保证获批”；是否没有因为会议、审批或专业手续尚未完成就自动降级报告模式。
- `FS_SECTION_TEMPLATE_PACK_FIT` 是否通过：适用的工程方案、节能、招投标和建设投资估算模板是否按当前项目完成结构映射；旧章节编号是否映射到统一13章；工程链、能源折标链、招标阈值链和投资估算勾稽链是否闭合；是否清除模板专属事实、旧法规阈值、费用率、能源量、图片和结论。
- `FS_UNIVERSAL_REFERENCE_TEMPLATE_FIT` 是否通过：所有可研是否使用统一模板 Profile，章节顺序、表图关系、横竖页连续性、字体层级、无色表格登记和 WPS 证据是否闭合；项目形态 overlay 是否只改变内容对象而未改变通用模板放行门。
- 命中 `FS_INDUSTRIAL_ENTITY_BUILD_20261003_V1` 时，是否通过工业模板适配：第五章工程链、独立节能、公用工程、运营深度、实施计划、宽表横节、表后解释和 WPS 原生证据是否闭合；是否清除了样本项目事实、偶发编号、超宽 grid、固定色值和机械尾句。
- 建设规模、投资、资金、收入成本、实施周期是否勾稽。
- 政策与市场数据是否可回查且版本适用。
- 是否把专业意见写成了普通写作者结论。
- 客户洁净稿是否只呈现项目论证与必要条件，而不暴露证据标签、内部参数状态、复算日志和作者思考。
- `CLAIM_COMPRESSION_FIT` 是否通过：一般结论没有被科研式举证拖累，政策/标准、参数、审批要素、关键假设和决定性条件又没有被压掉。
- `FS_DECISION_FIT` 是否通过：三大目标、七维与四态结论是否闭合；当期模板与官方基准是否有交叉映射。启用优势强化时，`ADVANTAGE_FIT` 是否在不预设审批/投资结论、不隐藏条件的前提下通过。
- `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT` 是否通过：实体场址的行政区位、区域综合交通、场址接入、气候气象、公用工程及适用的地形、水文防洪排涝、地质地震、施工生活公共服务和土地资源环境要素是否逐项闭合；公开基线是否有现行官方来源；正文锚点和项目方案响应是否真实存在于当前 DOCX；只有标题、调用方自报或旧 SHA 是否已被阻断。
- `LANGUAGE_SYSTEM_FIT` 是否通过：是否稳定使用正式论证角色、建设/实施/运营主体、方案/参数/条件和纵向因果，是否没有一人称/故事/广告污染或虚假完成态。
- `FS_FORMAL_ENGINEERING_LANGUAGE_FIT` 是否通过：全文是否采用连续工程咨询书面语，是否清除了说明式、对比式、否定式修辞、无编号标签和标签冒号，是否保留了真实风险与实质比较；有效正文是否达到35000字符，字体、字号、表格零缩进、自动目录和黑色仿宋要求是否通过。
- `FS_ARGUMENTATION_VOICE_FIT` 是否通过：摘要和总体结论是否先给基础、必要性/战略适配、用途/方案、经营财务判断与四态结论；详细条件是否集中；是否没有否定式指令链、并列映射、抽象管理动词/条件堆叠和咨询备忘录式路径解释；受保护内容是否完整。
- `FS_POSITIVE_ARGUMENTATION_FIT` 是否通过：是否全文直接写主体动作、资金先后和经营结果；“最终结果取决于、并不在同一时点、再决定是否纳入”“不直接等同于本项目租赁需求”“不能写成区域市场均价或已实现出租率”等否定/说明式表达是否已清理；正文、表格、图题和图内可见文字是否全部进入同SHA审阅工件；重大条件是否仍集中保留。
- `CLIENT_OUTCOME_FIT` 是否通过：数据不完整时是否仍主动形成合理的盈利/回报推荐情景，正文是否服务立项、增资或审批结果，而不是只展示谨慎和缺口。
- `FS_MATURITY_FIT` 是否通过：文件名称、研究阶段、报告承担的纸面决策支持功能和 `decision_action` 是否一致；企业股权投资是否已经把“由谁投、投多少、为什么投、如何回报和退出”的事实口径、测算情景和待决条件讲清楚。尚未上会、尚未签协议或尚未完成外部审批，不单独构成报告成熟度失败。
- `USER_FEEDBACK_REGRESSION_FIT` 是否通过：是否对当前全文而非修改区执行历史问题回归；第一章作者免责、机械“本章结论”、预审意见化和文件成熟度错配是否已关闭并有定位证据。
- `MARKET_ANALYSIS_FIT` 是否通过：政府可研是否以需求基线、供给缺口、必要性和规模依据为主，企业内部可研是否以需求/价格、竞争、消纳和收入依据为主；是否没有竞赛市场章污染。
- `FS_CONTENT_DEPTH_MARKET_VISUAL_FIT` 是否通过：本项目有效正文门槛及其依据是否在写作前冻结，主文是否达到门槛且无重复凑字；项目实际产品/服务的行业整体规模是否完成研究；全部核心量化市场主张是否逐项绑定同口径图表；市场结论是否回扣建设规模、运营参数与财务或公共产出模型；是否错误地把“一张总览图”或行业成交额当作完整市场图表与项目收入。
- `SUMMARY_BUDGET_FIT` 是否在适用时通过：摘要是否按当前报送/决策用途覆盖核心结论、关键依据、投资与决定性条件，并符合冻结预算。

## 失败模式与升级条件
- 失败模式：照搬其他项目；用旧政策或异地数据；AI生成公式后不核；为了页数重复内容；把某一项目的3万字要求升级为通用门槛；市场章缺少项目实际行业的整体规模，或以一张总览图替代核心趋势、结构、区域与目标客户数据图；用人物故事、“我们深信”或品牌口号替代可研论证；把未报批/未落实条件写成已获批/已具备；把摘要、章节结论或总体结论写成投委会预审意见、整改清单或前置条件通知；用户/老师已指定课程13章大纲却继续使用旧目录，或将模板作者提示与项目化参数带入客户稿。
- 失败模式：把“正式可研”在资料不完整时静默压缩成四十页左右的投资 memo，只保留概况、几张决策表和风险闸门；或把投决审查版的条件式结论误命名为老师认可的正式可研。修复方式是先分流 `report_mode`，正式可研保留完整章内功能和财务附录，投决审查明确改名并单独签发。
- 失败模式：项目选址与要素保障只保留章节标题或场址图，4.2 只写后续测绘勘察，4.3 只写场内交通组织，未写所在地行政区位、气候气象和区域综合交通；用一行“项目建设条件已覆盖”或自报布尔值代替原子要素、来源、正文定位和项目响应。
- 升级条件：规范不明、图纸/投资口径无法解释、财务无法勾稽、项目边界无法确定，或客户明确要求必须附带某项持证专业结论。专业审批尚未完成但可以准确写出区域基线、方案接口、办理安排和条件时，不自动阻断正式可研。

## 证据与可复制性边界
40–41 为具体可研案例，只能证明课程中展示过该流程，不证明结果可复制。

## 来源课次
24–32 可研编制；40–41 可研财务案例；42 综合密训。

## 直播案例校准
- 新增主体与阶段锁定：项目主体、资产主体、实施主体、已建/本次新建/未来扩建分开；不把未完成并购或别的公司资产写成当前事实。[推断；直播 014/018]
- `CHAPTER_BOUNDARY_FIT` 是可研大纲后的独立硬门：为 1.1/概述、背景/政策、市场/需求、必要性、结论分别登记主责事实；摘要与结论只压缩回引，不能把同一市场/政策/项目参数在多个章节完整展开。[反规则；用户2026-08-19反馈]
- 政府/正式报送可研默认不放空白“签署页”和批准/审核/校核/编写表；只有受理机关、客户正式模板或交付规格卡明确要求时才保留，并登记依据。[FS_FRONT_MATTER_FIT]
- 一级目录一律为统一 13 章；报送方当期模板或客户指定模板的内容要求优先覆盖，经《指定模板—13 章交叉映射表》逐项嵌入 13 章正文、表格或附件，不改用其目录；受理机关书面要求按其目录逐章编写的除外，按其目录出稿、13 章题项全部映射编入并附标准章节对照表，过 `FS_AUTHORITY_DIRECTORY_FIT`（`validate_feasibility_authority_directory.py`）；无强制模板时再参考经核验的同稿型模板及通用规则。行文使用专业、精准、平铺直叙的陈述，不以散文化开头、设问推进、口号链或碎片小条替代章节论证。[反规则；2026-08-10 教师直接反馈]
- 可研的正式感不能由条件清单和否定式指令承担。摘要、章节结论与总体结论应先呈现项目基础、必要性/战略适配、资金用途或推荐方案、经营财务影响和四态判断；详细条件集中到决策条件、风险或工作建议。不得用连续“不批准/不签署/不实缴”、并列业务功能分配、抽象管理动词堆叠或“这是一条路径/支持该路径”替代可研论证，同时不得删除决定性条件、财务口径和交易边界。[反规则；2026-08-17 怡宁 V3.2 全文复核]
- 可研文件名称、研究阶段与报告实际承担的纸面决策支持功能必须一致。若股权投资的实际出资主体、完整用途预算、净资金缺口、融资方式比较、投资方增量现金流和回报/退出框架尚未闭合，报告仍可按正式可研完整展开，但必须把这些事项作为条件、情景、风险和上会讨论事项准确呈现；只有项目边界或数量关系无法形成可解释报告时，才改为预可研或结构稿。不得用免责式语句掩盖状态，也不得把报告结论写成项目已经批准。[用户2026-10-07 决策边界修正]
- 用户已经指出的问题必须登记为跨版本回归项。事实、数字和表格可以冻结，普通叙述文字不得因修订白名单而豁免；交付前必须扫描全文而非仅检查修改章节，并输出《历史问题关闭表》。第一章出现作者方法说明/免责，机械“本章结论”没有新增决策信息，或同类问题未经授权再次出现时，`USER_FEEDBACK_REGRESSION_FIT=FAIL`。[反规则；2026-08-17 怡宁 V3.3 复发问题复核]
- 老师对怡宁稿明确要求“全文”清理否定式、说明式表达，并点名“最终经营结果取决于……”“并不在同一时点发生”“再决定是否纳入本次增资”。可研普通叙述段应直接写资金先后关系、经营结果和实施动作；重大条件集中呈现，不能让“取决于/能否/并不/再决定是否/待……后”成为全篇声线。[teacher_direct_quote；2026-08-18；见 teacher-feedback-feasibility-20260818.md]
- 用户2026-10-07补充：一般流程状态“尚未上会、尚未签协议、尚未审批”不在客户正文中反复强调；只有改变项目参数、法律效力、开工条件、资金落实、收入成立或结论判断时才就地说明，其余留后台台账。[用户硬门；2026-10-07]
- 用于立项、增资或审批的可研默认以客户结果为先：在合理假设、行业参照和项目数量关系基础上建立能够盈利、能够实施的推荐情景，前台先论证项目价值和建议。数据缺失不等于停止测算；只有假设明显不合理、公式不成立或把预测冒充历史事实时阻断。[CLIENT_OUTCOME；2026-08-18 用户明确要求]
- 横向表格按“所属小节”而不是“单张表”管理方向。小节标题、表前说明、表题、横向表、表后单位说明、数据结论和直接解释应优先留在同一横向分节；横向页仍有明显可用空间，却把表后文字强制切到下一张竖页时，`LANDSCAPE_CONTINUITY_FIT=FAIL`。[反规则；2026-08-18 怡宁 V4 横竖页连续性反馈]
- 横向页的空白控制以表后为先：允许表题和表格前保留合理留白，优先用表后说明、结论和直接解释填充表格下方；不得为了消灭表前空白而制造表后大留白。一级标题后首个小节需要横向时，一级标题必须随该小节进入横向页，并取消重复分页，禁止单独留在前一张竖页。[反规则；2026-08-18 怡宁 V4 第16页二次反馈]
- “建设—产出—运营”用于发现缺口，章节仍由现行规范、决策问题和项目类型决定。[推断；直播 012/023]
- 初步投资估算允许在客户确认的总投资约束下，用行业经验、比例法、类比法和暂估项反复分配；要保留估算方法、价格时点、适用范围、区间和待补清单，不把暂估设备写成已采购事实。[推断；直播 018/027/028]
- 报告结论必须允许不可行、有条件可行或证据不足，不得默认“论证挣钱/通过”。[反规则；直播 023]
- 可研订单明确需要强化项目优势时，可启用 `persuasion_profile=advantage_forward`。政府审批只强化建设必要性、推荐方案相对合理性、公共/产业效益与实施保障；企业内部决策只强化战略适配、方案比较与投入产出。不得迁入竞赛叙事，也不得改变四态结论、审批条件、敏感性或止损边界。[ADVANTAGE][NO-MODE-XFER]
- 可研可以论证“在一组未来条件下理论可行”，并允许围绕投资、产值、税收或回本目标迭代模型；若申报用途与已知真实用途不一致，或把目标情景表述为已经发生的事实时，不放行。[推断；直播 014/018/026/028/029]
- 开稿前完成“五锁”：用途/主要决策人，项目/资产/建设阶段，投资/资金口径，产品—产能—价格—成本经营链，能评/安评/工程/财务等专业接口。[推断；最终成稿校准 5/28]
- “五锁”是适用项硬门：同时核政策有效性、外部资产/供能/合作接口归属，并链接到资料、主参数或专业责任人；不适用项写 N/A 及理由。任一适用锁有核心冲突时先建立冲突说明和情景分支，不自行挑选更好看的数字；只有冲突使项目边界或数量关系无法解释时才停在结构稿。能够形成清楚的条件、方案和推荐情景时，仍可写正式可研，并把上会/审批事项交由决策主体判断。[用户2026-10-07 决策边界修正]
- 客户先给总投资、亩均指标或回本期时，同时输出基准正向测算、目标反向寻解和压力情景；结论写清目标成立条件，不以满产销量、无来源高增长或静默缩放设备作为唯一基准。[推断；六案例最终成稿校准 3/3 可研案]
- 未批准的地点/权属/政府保障使用“候选范围＋所需条件＋以批复/协议为准”；外部能源、合作设备与关联企业资产只写接口和依赖，不计入本项目建设、投资或折旧。[反规则；六案例最终成稿校准 3/3 可研案]
- 轻资产服务平台型项目同样必须有需求、建设内容和建设方案；建设对象改为团队、渠道、供应链、服务网络、交付标准、数字系统和组织机制，不机械套用传统土建或公用工程。[用户硬门；2026-08-22]
- 所有可研执行`FS_APPROVED_CORPUS_FIT`：认可成稿只按文种、Profile、证据等级和允许维度提供方法，不迁移项目事实、数字、工程参数、图片或长段原文；战略规划和实施方案不得作为可研N/A依据。[全量24份语料；2026-08-23]
- 所有可研无一例外使用`lecture_financial_model_20260822_v1`指定工作簿（当前为第二版 `20261015_v2`）；公式链、表间引用和勾稽关系必须迁移，样例输入与结果必须清除，工作副本经`audit_financial_model.py --workbook`检查为 PASS，并顺序进入`beiming-finance-review`。[用户硬门；2026-08-22；第二版 2026-10-15]
- 长稿必须读取《交付规格卡》和《章节预算表》，逐章记录实际有效字符、表图/附件与缺口。目录齐全但论证未展开、未达冻结体量下限或仅有 Markdown 时，只能标记 `content_draft`，不得写“完整成稿/作业过关”。[反规则；七案例成稿体量校准]
- 可研体量门槛：正式完整可研统一不少于35000字符，再叠加当前客户模板、受理要求、指定参考稿、交付规格或章节预算的更高要求；市场章须研究项目实际行业整体规模，把每项核心量化主张映射到同口径图表，并用数量关系回扣建设、运营和财务/公共产出参数；只有一张市场总览图时不得放行。[用户硬门；2026-10-07覆盖旧体量口径]
- 所有可研执行`FS_USER_FORMAT_20260923_V3`：一级章用`pageBreakBefore`另起页、目录只显示一二级、所有正文表、密集表及财务附表统一12 pt、纵横页边距与页眉页脚按profile统一，图片保持比例并刷新目录/页码字段；101页、4页目录、空段推页和清远项目图片均不泛化。[用户格式确认；2026-08-26]
- 实体场址可研不得把“项目建设条件”停留在标题层。行政地理位置、区域综合交通、场址接入、气候气象和公用工程为默认适用基线；地形、水文防洪排涝、地质地震、施工生活公共服务及土地资源环境要素按项目逐项判定。每项绑定来源、当前 DOCX 正文锚点和工程／运营响应，并由 `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT` 现场解析；只有 4.1／4.2／4.3 标题、后续勘察说明或场内交通文字时直接 FAIL。[用户硬门；2026-08-27]

## 路由回传

本 Skill 的结论为暂不承接、转专业人员、`BLOCKED_TOOLING` 或升级条件成立，或用户需要人工帮助时，按 `../beiming-writing/references/about-beiming.md` 第3节在回传末尾附一句能力边界提示（同一对话不重复）；用户问起北冥老师时按第1节回复。介绍和联系方式不得写进客户稿或要发给客户的话术。

完成当前任务后，明确返回：本 Skill 的实际结论、仍缺输入、是否可继续、最值得处理的下一类问题。不要自动预设固定长链；由 `beiming-writing` 根据实际输出重新路由。
