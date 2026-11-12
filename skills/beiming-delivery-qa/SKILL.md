---
name: beiming-delivery-qa
description: |
  Use when a commercial document is ready for pre-delivery review, including source traceability, factual and numerical consistency, hallucination checks, chart and layout checks, client-requirement coverage, unresolved placeholders, and handoff boundaries. 中文触发：交付前质检、文稿检查、数据核对、幻觉检查、格式检查、交稿前审一遍。
---

# 北冥文稿交付质检

## 运行环境

本 Skill 属于北冥 Skill 组（共 11 个，须作为同级文件夹完整安装，文件夹名不改）。安装方式、Python 依赖与平台不能执行脚本时的处理见 `../beiming-writing/references/runtime-portability.md`；安装后可运行 `../beiming-writing/scripts/check_environment.py` 自检。

## 商业报告财务优先与独立初稿（用户决定，2026-09-27）

正常生产没有同案标准答案。AI从原始资料、约束和必要研究独立完成财务、大纲与初稿，不要求客户先提供老师稿或已完成财务表。老师稿仅供明确的 Skill 校准，不将同案原文、参数或结果写入生产默认值。

三类商业报告先完整读取 [商业报告财务前置契约](../beiming-writing/references/commercial-finance-first-contract.md)，统一 `finance_initial → outline → body → delivery_qa`。资料、项目/业务定义、研究与首次建模属于财务阶段；基线是AI的输出。用 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase outline|body|delivery_qa` 核当前基线/模型版本及阶段绑定。可研保留指定模板兼容，其他文种不套可研表，也不以 `NOT_APPLICABLE` 绕过财务。成稿复核不替代初算；参数或公式变化先重算，纯文字修改核数字投影。

只读比较/内容审计按请求范围，`release_eligible=false`，不得借其生成新稿。短话术、资料登记与电话准备保持原请求范围；完整规则、证据接口和文种适配只在上述共享契约维护。

## 客户自带测算与客户可见文件洁净（用户决定，2026-10-25）

- 客户自己做了财务测算的，交付前先核 FM-31：计算期、年份和逐年收入、成本、利润、现金流与客户一致，运行 `../beiming-finance-review/scripts/validate_client_projection_reconciliation.py <对账清单>` 为 PASS。只核报告内部前后一致不能代替与客户原件对账；插入建设年、按负荷重算首年收入都是财务硬伤（FS-R73）。
- 客户洁净检查覆盖所有交付给客户的文稿文件：Markdown、最终 DOCX、交客户的 XLSX 各跑一次 `scripts/validate_client_clean_copy.py`（FS-R74）。电话准备材料（packet、电话卡、纪要）由 `validate_client_liaison.py` 和电话契约管，不跑本检查；不同交付物用不同的 `--document-type`（2026-11-03）：
  - 填写式资料清单这类交给客户的文件用 `client_request`，允许“请提供”“需提供…资料”这类正常请求（R21-M2、R22-M1）。
  - 发给客户或中间人的微信、短消息、补问消息、会后确认消息用 `client_message`。这类消息还允许“待客户确认”“客户提供的资料已收到”“初稿下周五发您”“沟通记录”“本轮修改”这类进度说法和转述说法；联系方式、字段名、SHA、工作台痕迹照样拦（R24-M1）。
- 发给客户的消息（含 packet 里的 `first_wechat_reply`、`post_call.confirmation_message`）发出前再跑 `scripts/validate_message_answer_forms.py <消息.md 或 packet.json>`，辅助检查每条是否只要一种答复（minimal-intake 第 9 条）。这是词面启发式检查，有误报也有漏报，不是门：判 FAIL 的条目逐条看，确实混了就拆开，例如把“核对已说的面积”和“补二、三期面积”拆成两条；属于误报的保留原句，在内部说明记理由。PASS 不等于话术适当。电话卡里的问题归电话契约管，本检查不读。

## 只后台运行、交付留存与反馈写回（2026-11-03，北冥老师 25 组反馈）

- **只后台运行**：用户要求不占桌面时，登记 `execution_surface=background_only`，按 `../beiming-writing/references/runtime-portability.md`“只在后台运行”执行。不打开 WPS、Excel 界面，不用 osascript。原生门记 `BLOCKED_BY_USER_BACKGROUND_POLICY`，交付件标“审阅稿（未经 WPS 原生验收）”（OFF-R06、OFF-R27）。版面预检用 `scripts/render_docx_background.py <文稿.docx> --out-dir <目录> --page-images`，脚本会自动带上中文字体配置，并核对 PDF 里的中文和 DOCX 一致。
- **交付留存**：每次交付当刻另存只读副本，文件名带版本号，不覆盖同名文件。回复里写清交付件的绝对路径和 SHA（OFF-R26）。
- **反馈写回**：有用户反馈的任务，交付时附《Skill 写回候选清单》（`skill_writeback_candidates`）。缺了它，`scripts/validate_master_regression_artifacts.py` 判 `FEEDBACK_SKILL_WRITEBACK_FIT=FAIL`（MRC §8 第 8 条）。
- **底稿修订**：用户说“在这版上改”时，按 `../beiming-writing/references/mode-contracts.md` 的 `revise_client_base` 执行；标注修改稿登记 `marked_revision_copy`（OFF-R24 例外）。

## 正式工程稿验收接线

可研及工程实施/技术优化稿必须对当前DOCX执行 `scripts/validate_formal_engineering_copy.py --input <当前DOCX> --review-json <独立审稿JSON> --out-json <结果JSON>` 和 `scripts/validate_formal_engineering_format.py <当前DOCX> --out-json <格式结果JSON>`（旧参数 `--output` 仍兼容）。语体review按验证器schema绑定全文段落及当前DOCX SHA；只有扫描没有独立审稿不能通过。主回归入口追加 `--formal-engineering-review-json <独立审稿JSON>`，每次现场复查当前DOCX而非相信已生成的PASS。五项独立判断覆盖项目判断、作用机制、实施动作、事实与建议状态、数值边界；格式结构PASS不能代替WPS全页验收。

工程实施稿在当前发布载荷标记 `writing_register=formal_engineering`。主回归还会按工程标题识别适用性，不能通过漏填字段逃避。V1/V2格式仅可带 `--historical-review` 做历史审计，报告保持 `release_eligible=false`。

## 正式工程报告最新成文要求（2026-09-23）

可研及建设、施工、工程质量、技术整改、绿化优化等正式工程稿必须先读 [../beiming-writing/references/formal-engineering-writing-contract.md](../beiming-writing/references/formal-engineering-writing-contract.md)，采用 `writing_register=formal_engineering`。该契约统一正式工程语体、专业判断与实施深度，以及全篇黑色仿宋、正文14pt、一级16pt、二级15pt、所有表格12pt的格式。可研当前profile为 `FS_USER_FORMAT_20260923_V3`。它覆盖旧宋体、彩色文字及小字号表格要求；正式完整可研有效正文不少于35000字符，短模式和其他非可研文种按各自交付规格执行。图片和图表（含图内图例、标注）可以使用彩色；所有表格不设底色，表头黑字加粗，隔行不设底色（2026-10-17 无色排版版，见 [table-palette-contract.md](../beiming-writing/references/table-palette-contract.md)）；表格、页眉页脚不设底色和彩色线，版面只用黑白，全部文档文字为黑色；图表外题注和来源说明保持黑色。短微信话术、内部审计及普通商业宣传不强行套用本成稿profile。工程优化稿仍按真实文种处理，不能改名可研套目录。不得把词表零命中当作语言或客户交付通过。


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
- `../beiming-writing/references/user-feedback-regression-contract.md`
- `../beiming-writing/references/teacher-feedback-feasibility-20260818.md`
- `../beiming-writing/references/frontstage-completeness-contract.md`
- `../beiming-writing/references/market-analysis-contract.md`
- `../beiming-writing/references/feasibility-outline-profiles.md`
- `../beiming-writing/references/feasibility-outline-source-manifest.md`
- `../beiming-writing/references/feasibility-template-pack-catalog-20260819.md`
- `references/word-layout-standard.md`
- `../beiming-writing/references/feasibility-user-hard-rules-contract.md`
- `../beiming-writing/references/feasibility-approved-corpus-contract.md`
- `../beiming-writing/references/feasibility-approved-corpus-profiles.md`
- `../beiming-writing/references/feasibility-wps-native-contract.md`
- `../beiming-writing/references/feasibility-financial-template-manifest.md`（仅在任务为可研时）
- `../beiming-writing/references/teacher-feasibility-course-contract.md`
- `../beiming-writing/references/feasibility-reference-format-contract.md`
- `../beiming-writing/references/business-plan-project-identity-contract.md`
- `../beiming-writing/references/business-plan-frontstage-terminology-contract.md`（商业计划书任务强制读取）
- `../beiming-writing/references/master-regression-contract.md`
- `../beiming-writing/references/chapter-boundary-contract.md`
- `../beiming-writing/references/government-front-matter-contract.md`

需要精确术语、案例或原始证据时，查阅 `glossary.md`、`case-library.md` 与 `source-map.md`，并回到原始逐字稿、客户材料或最终成稿复核。
逐字稿语义完整时不要为了形式完整额外索要录音。

可研任务另必须完整读取 `../beiming-writing/references/feasibility-site-selection-factor-contract.md`、`../beiming-writing/references/feasibility-basis-principles-contract.md`、`../beiming-writing/references/feasibility-teacher-approved-practical-depth-profile-20261005.md`、`../beiming-writing/references/feasibility-report-decision-boundary-contract.md`、`../beiming-writing/references/feasibility-section-template-pack-20261007.md` 与 `../beiming-writing/references/formal-engineering-writing-contract.md`，并把 `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT`、`FS_BASIS_PRINCIPLES_FIT`、`FS_REPORT_TYPE_MATURITY_ROUTING_FIT`、`FS_TEACHER_APPROVED_FULL_REPORT_FIT`、`FS_REPORT_DECISION_BOUNDARY_FIT`、`FS_SECTION_TEMPLATE_PACK_FIT` 和 `FS_FORMAL_ENGINEERING_LANGUAGE_FIT` 作为正式 DOCX 前独立硬门。

## 共享永久回归硬门

- 全部任务执行 `BEIMING_MASTER_REGRESSION_FIT`，先建立任务级《历史问题回归清单》，再扫描当前完整正文、表格、附件、封面和文件名。
- 《历史问题关闭表》是正式客户 DOCX/PDF 与 `RELEASE_PASS` 的发布前提；缺失时仍可完成本分支的资料整理、财务核验、内容草稿、内部工作稿、测量候选或只读 QA，但产物必须保持非发布状态（如 `content_draft`、`content_measurement_candidate` 或 `release_eligible=false`），不得冒充正式客户交付。
- 正式签发前必须完成并绑定当前 SHA 的独立语言、事实财务、客户决策和 WPS 原生全页视觉复核；文种专属门同时通过，才可签 `RELEASE_PASS`。
- 用户指出新问题时，相关旧判断待复核；将问题追加到任务清单和共享永久回归记录，直接更新受影响真源及正反测试并按北冥范围同步，禁止从历史生成器全量回写。新候选正式签发仍须当前版本完整验收，不能继承旧页面 PASS。
- 所有长文执行 `CHAPTER_BOUNDARY_FIT`：先建立章节主责矩阵，再写作和交付；同一事实只能由一个章节主责，摘要/概述/结论只能压缩回引，跨章重复展开直接 FAIL。
- 候选、正式文件、WPS导出和四路报告绑定同一递增 `feedback_revision`；新反馈后不得继承旧页面 PASS。正式签发前必须运行 `beiming-delivery-qa/scripts/validate_master_regression_artifacts.py`，DOCX真实标题中的后台/非专业术语、页边界、低密度、语义重复、章节归属和参考量化差异未清零时直接 FAIL。
- 政府/正式报送可研执行 `FS_FRONT_MATTER_FIT`：无受理机关或客户明确要求时，不得生成空白“签署页”或批准/审核/校核/编写签字表。
- 可研课程第七课校准执行 `FS_TEACHER_COURSE_FIT`，详见 `teacher-feasibility-course-contract.md`：概述简洁、第二章三节均衡、市场研究支撑财务；节能按实体生产/建设形态与高负荷数字设施触发，纯信息化项目在影响效果章分析实际用能。
- 用户指定可研参考报告控制成稿格式时执行 `FS_REFERENCE_FORMAT_FIT`：完整逐页提炼章节配比、叙述/表图关系和视觉语法。工业实体建设项目另执行 `FS_INDUSTRIAL_TEMPLATE_FIT` 与 `feasibility-industrial-entity-template-profile-20261003.md`；只换颜色或复制局部表样不得进入正式 DOCX，表格一律按无色 `table_palette` 处理。
- 可研必须先登记 `report_mode`、`report_decision_boundary=paper_decision_support_not_approval` 和 `section_template_profile_ids`。凡用户下单制作或修改一份可行性研究报告，默认使用 `formal_feasibility_full_report`，默认目标是客户可交付的正式可研；不要求用户额外说“正式版”“标准答案”或“交客户”。`formal_feasibility_full_report` 保留教师认可同稿型的章内功能、市场/工程/运营/财务展开和两类附录；`investment_decision_review` 只能用于用户明确要求的内部投决审查、投决 memo、预可研、资料初审或内部工作稿，文件名、封面和结论必须显式标记，不能把短版冒充正式可研。正式完整可研有效正文不少于35000字符，并执行说明式/对比式/否定式/标签冒号、黑色仿宋和字号硬门。验收只判断纸面论证与交付质量，不把上会或审批结果倒推为报告 PASS/FAIL。
- 所有可研无条件执行 `FS_UNIVERSAL_REFERENCE_TEMPLATE_FIT` 与 `feasibility-universal-reference-template-profile-20261003.md`；工业 Profile 只作为条件 overlay，不能替代统一模板。统一模板缺失、章节/版式/横节/WPS 证据未绑定当前 DOCX 时不得签发。
- 所有可研无条件执行`FS_USER_FORMAT_20260923_V3`和`feasibility-default-format-contract.md`：一级章结构化另起页、目录只到二级、所有正文表及财务附表统一12 pt；表格一律无色（不设底色，表头黑字加粗，见 `../beiming-writing/references/table-palette-contract.md`）；空段推页、图片变形、字段未刷新或把101页写死均直接FAIL。
- 项目建议书执行 `PROJECT_PROPOSAL_TEMPLATE_FIT`：载入 `project-proposal-template-profile-20261003.md`，检查 8 章项目建议书目录、建议书/可研文种边界、宽表横向 section、表号/目录字段、WPS 原生页和《历史问题关闭表》；不得因建设类项目自动套用可研 13 章。

## 可研专属签发脚本

- `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT` 必须读取当前 DOCX 与同 SHA《选址与建设条件要素覆盖表》，逐项核验场址 Profile、现行来源、正文锚点和项目方案响应；只有章节标题、调用方自报、旧 DOCX 或旧覆盖表时直接 FAIL。
- 正式订单给 `validate_feasibility_teacher_depth.py` 显式传入任务冻结的 `--profile-json`；输出 `profile_source=builtin_fallback` 时不得作为通过依据（10-19，2026-11-03）。客户或老师要求图题居中时，在表格角色清单写 `figure_caption_alignment=center`，并写 `figure_caption_alignment_source`（原话出处），登记后全稿统一（05-06）。
- 正式可研必须运行`scripts/validate_feasibility_teacher_depth.py <当前DOCX> --mode formal_feasibility_full_report`、`scripts/validate_feasibility_hard_rules.py`、`scripts/validate_feasibility_positive_argumentation.py`、`scripts/export_feasibility_wps_pdf.py`、`scripts/validate_feasibility_word_layout.py`和`scripts/validate_feasibility_corpus_leakage.py`；任一非PASS不得签发。投决审查版运行同一结构脚本但使用`--mode investment_decision_review`，并核对角色标识。PDF必须由受控导出脚本从当前DOCX的同SHA UUID工作副本实际调用WPS生成并形成回执；Word验证同时提供`--docx --table-role-manifest --wps-evidence`，报告返回`format_profile_id=FS_USER_FORMAT_20260923_V3`并实际检查章分页、目录层级、表格角色与统一12pt字号、封面、页眉页脚、边框/隔行色、页边距与空段推页。`--release`顶层再物理绑定DOCX路径/SHA、WPS导出回执路径/SHA、Word报告路径/SHA和反馈版本，现场重跑并重新读取WPS PDF、页图manifest及每张页图复算；同文本但不同DOCX SHA的旧PDF不得复用。`validate_client_clean_copy.py`的PASS只称`CLIENT_CLEAN_LEXICAL_PASS`，不得称为客户语言或发布PASS。生成与填写审阅工件时完整读取`references/feasibility-positive-argumentation-review.md`。
- WPS执行`WPS_IMAGE_PDF_EVIDENCE_SPLIT`、表内全左齐、横向最小单元、低密度页面角色、联页边界、图字打印、附件方向和反馈失效检查；当前DOCX/PDF/1—N页图/SHA/复核人/反馈版本必须绑定。

## 只读比较与稳定候选

`operation=compare_existing_drafts` 只绑定两份现有稿的路径/SHA、比较范围与当前引文定位，按章节功能比较论证、来源状态和数字口径；原表可作为范围内证据。未实际验证的财务准确性、工程参数或排版写 `NOT_ASSESSED`，不得借比较签发新稿。`content_review` 只审已有文字；两者不要求新建财务基线、DOCX、WPS 导出或全页发布工件。

生产修改先集中形成稳定候选，再执行当前文件的完整最终验收。相同输入指纹、检查器版本和反馈版本下已完成的检查，不无故重复跑；新事实或缺陷按影响回流。同一根因连续两轮失败时先定位原因再生成下一候选，禁止反复出 attempt 碰运气。任何最终 DOCX 变化仍须新同 SHA WPS 导出及独立全页复核，此条不允许继承旧页面 PASS。

正式工程内容审阅先看实际章节论证，再处置字面信号。必要性、工程、运营、概述及综合结论的判断与当前文字锚点绑定；字数、表图数量和无禁词不能代替内容深度。新生产使用 `FORMAL_ENGINEERING_REVIEW_20260927_V2` 的独立章级记录，具体字段由共享正式工程契约与检查器定义。

## 核心任务
在发给客户前，对商业文稿做事实、数字、来源、结构、图表、格式和未决项检查，给出“可放行 / 有条件放行 / 不放行”。

## 何时使用
- 文稿已经形成，需要交付前总检。
- 客户提出修改意见，需要确认修改是否贯穿全文。

## 不适用与拒绝边界
- 本分支只验收现有产物，不替代缺失的资料整理、财务重算或专业审查。
- 存在虚假数据、未解决的关键公式、签章/合规缺口时不得放行。

## 最小输入
- 新制/修订三类商业报告必须绑定当前财务首轮基线与阶段载荷，运行 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase delivery_qa` 为 PASS；首轮 `initial_model` 与成稿 `projection_recheck` 分开，最终复核不能冒充首次测算。历史只读审计可用显式历史模式，但不能签新稿。
- 当前文稿及所有图表/附件；客户最新需求与修改记录。
- 资料证据映射、关键数字表、财务复核结果、未决项清单。
- 写作前冻结的《交付规格卡》《目标答卷蓝图》《功能完整度矩阵》《章节预算表》；可编辑源文件、导出件与渲染页。
- 写作前冻结的《语言系统卡》《后台主张台账》、`claim-compression-contract.md` 与 `project-language-system.md`；客户稿中的完成态、合作、功效、审批等主张必须能绑定同一 `claim_id`/正文锚点。可研还须提供 `fs_argumentation_voice`、详细条件集中位置和适用的受保护内容清单。
- 写作前冻结的 `summary_budget`、`market_analysis_profile`、《市场研究覆盖矩阵》与 `market-analysis-contract.md`；正式完整可研另冻结`body_scope`、`frozen_body_min_chars>=35000`、`body_threshold_basis`并建立《核心市场数据—图表—项目参数映射表》。短模式和其他文种按各自规格，市场/需求分析不得记`NOT_APPLICABLE`。
- 商业计划书另提供《客户购买对象卡》《资料角色图》《原始专业术语登记表》、`chapter_role_map`、逐节 `frontstage_heading_map`（含真实 `parent_heading`、本小节 `body_anchor`、`occurrence_index` 和正式DOCX唯一`paragraph_id`）、绑定当前候选/DOCX SHA与`feedback_revision`且标明 `backstage_materials_withheld=true` 的 `terminology_review` 盲审记录及真实 `review_artifact_path/review_artifact_sha256`、完整四项反事实测试、从当前成稿提取的 `frontstage_product_identities` 与 `frontstage_purchase_claims`、`buyer_economics_profile` 与对应买方经济性、官方评分指标及逐项客户可见映射、《一级章主责表》，以及六个身份/命题门、`BP_FRONTSTAGE_TERMINOLOGY_FIT`、`HEADING_CONTENT_ALIGNMENT_FIT` 和 `BP_ARTIFACT_BINDING_FIT` 的独立状态与依据。
- 可研另提供 `delivery_context`、`outline_profile`、`outline_source_id`、`outline_source_sha`、当前一级目录提取结果和《目录交叉映射表》；显式指定课程13章时必须单独验收。
- 可研另提供 `site_factor_profile`、《选址与建设条件要素覆盖表》及其路径／SHA；实体场址项目逐项提供行政区位、区域综合交通、场址接入、气候气象、公用工程及其他适用自然条件的来源、当前 DOCX 正文锚点和项目方案响应。

## 决策规则
- 客户最新确认优先于旧草稿；修改一个数字或名称后要扫描全文及所有表格。[推断]
- AI生成内容必须二次加工：删除模板残留、重复解释、异常序号、格式不一和明显套话。[观察；来源 06、16–32]
- 正式客户稿必须是从内部工作稿转译出的《客户洁净稿》：正文不出现证据标签、输入隔离、参数冻结、复算/门控日志、QA 状态和作者自辩。
- A 门增加 `CLIENT_OUTCOME_FIT`：适用的竞赛、合作、融资和审批/增资可研必须有客户结果、推荐/目标情景、盈利/回报和实施路径。后台严谨、风险完整和漂亮版式均不能补偿客户价值缺失。
- 商业计划书A门完整读取 `business-plan-project-identity-contract.md` 与 `business-plan-frontstage-terminology-contract.md`，独立判定购买对象、资料角色、前台标题术语、标题—内容—章节角色一致性、适用的买方经济性、评分可见证据和目录压缩。内部平台/参考案例串位、后台字段进入标题、卖方利润替代买方价值或标题不能概括正文时，其他A/B/C门通过也不得放行。
- `ROLE_FIT` 必须独立判定：文件按《交付规格卡》冻结的 `document_type × decision_mode` 说话。竞赛商业计划书由项目方向评审陈述项目；融资计划书面向投资人解释资金如何转化为增长和回报；可研面向立项/审批或内部决策者论证必要性、方案可行性和风险可控性。任何模式都不得在字面洁净后仍以审稿人或写作教练的言语功能组织正文。
- `DECISION_FIT` 必须按模式专属门盲读：`competition_judging` 回答“为什么更强、为什么值得选择”；`investor_fundraising` 回答“为什么值得本轮投资、资金如何转化为增长/回报”；`government_approval` 使用 `FS_DECISION_FIT` 回答建设是否必要、方案是否可行、风险是否可控，并给出四态结论。不得用一个模式的说服逻辑替代另一个模式。
- `CLAIM_COMPRESSION_FIT` 按 `claim-compression-contract.md` 执行：客户正文直接呈现优势、机制、关键结果和决策价值，后台主张卡核对依据、对象、状态、范围、期间、单位和情景。不得要求客户段落逐项说明证据类别、样本和取证过程；只有洁净稿时证据充分性记 `NOT_ASSESSED`。
- `ADVANTAGE_FIT` 只在 `persuasion_profile=advantage_forward` 时执行：客户正文中的关键优势必须有判断、机理、关键事实/结果和当前决策价值，后台有支撑与状态；不得把早期可积累能力写成既有高壁垒。融资交易要素、可研条件/四态结论、尽调红旗和实施责任均为受保护内容，不能因价值放大而删除。
- `LANGUAGE_SYSTEM_FIT` 是独立硬门：商业/合作/融资文件检查项目方声线、用户/客户场景、行动主语和经营/资金结果；政府/企业可研检查正式论证角色、主体/方案/参数/条件，不得反向强迫人物故事、广告语或“我们深信”。多组“A 负责 X”并列功能映射与名词化概念替代过程时 FAIL。
- `FS_ARGUMENTATION_VOICE_FIT` 是可研专属独立硬门：摘要、章节结论与总体结论应按四态先给项目/企业基础、必要性/战略适配或决定性原因、用途/推荐方案、经营财务判断和结论；详细条件集中到决策条件、风险或工作建议。预审意见/条件通知语体、连续否定式指令、并列业务功能映射、抽象管理动词/条件堆叠替代分析或咨询备忘录式路径解释时 FAIL；删除决定性条件、四态结论、财务口径或交易边界同样 FAIL。
- `FS_POSITIVE_ARGUMENTATION_FIT` 按 `teacher-feedback-feasibility-20260818.md` 执行。全文出现“最终结果取决于、能否落地取决于、并不在同一时点、再决定是否纳入、待……后再……”等否定/说明式结构时逐项人工判断；能改为主体动作、资金先后和经营结果却仍保留时 FAIL。重大条件仍须集中保留。
- `CLIENT_OUTCOME_FIT` 按 `client-outcome-forward-contract.md` 执行。数据不完整但能够用合理假设、行业参照和目标寻解形成推荐情景时，不得因谨慎而拒绝测算；只列缺口、不证明盈利/实施价值时 FAIL。虚构历史、静默改参、明显不合理假设或保证结果同样 FAIL。
- `FS_MATURITY_FIT` 只看文件是否达到其名称和决策动作声称的成熟度。最终股权投资可研若仍把出资主体、完整用途预算、净资金缺口、融资方式比较、交易安排和投资方回报/退出列作后续工作，直接 FAIL；改名为预可研或投资储备材料后按相应阶段复核。
- `FS_STANDARD_OUTLINE_UNIVERSAL_FIT` / `FS_OUTLINE_PROFILE_FIT` 独立检查可研目录身份。所有 `document_type=feasibility_study` 均必须使用指定13章且顺序一致（统一 profile：`teacher_course_practical_13_chapter`）；节能和实施计划必须独立，第三章变体二选一。命中企业10章或其他自定义一级目录直接 FAIL，只证明内容在别章已覆盖不能抵消目录错配。任务卡登记 `standard_outline_policy=authority_mandated_directory` 时，这两道门不按 13 章判定，改由下文 `FS_AUTHORITY_DIRECTORY_FIT` 判定；依据不全或例外不成立时仍判 FAIL。
- `FS_OUTLINE_STRUCTURE_FIT` 必须对当前 DOCX 运行 `scripts/validate_feasibility_overview.py`，实体检查项目概况九项的逐字题名、前六项各一个正文段且不超过两句/约150字、七八项子层级及固定表名；正文写成“以企业投资项目参考大纲为结构基础”或类似路由污染也直接 FAIL。
- `FS_AUTHORITY_DIRECTORY_FIT`：可研启用受理机关目录例外（`standard_outline_policy=authority_mandated_directory`）时，对当前 DOCX 运行 `scripts/validate_feasibility_authority_directory.py <当前DOCX> --map <映射JSON>`，核对书面依据、一级目录、13 章题项映射、对照表和各标准章节深度单元；同时给 `validate_feasibility_overview.py`、`validate_feasibility_teacher_depth.py` 传 `--authority-directory-map <映射JSON>`，按映射定位，不按“第一章”“1.1”编号定位。
- `FS_BASIS_PRINCIPLES_FIT` 必须再运行 `scripts/validate_feasibility_basis_principles.py`，实体检查第一章编制依据清单、文件名称/文号来源、`1.3.1 编制依据`、`1.3.2 编制原则`以及科学性、合理性、合规性、可持续性四项原则；缺项、臆造文号或迁入模板示例参数直接 FAIL。
- `FS_OUTLINE_STRUCTURE_FIT` 独立检查课程大纲的章内结构。《可研标准大纲（2）》被指定时，二级题项、项目概况9项、资金用途/来源层级与固定表名任一不符即FAIL；汇总表不得代替逐项列示。
- `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT` 独立检查选址建设条件的语义完整性。实体场址的行政地理位置、区域综合交通、场址接入、气候气象和公用工程默认适用；其他自然与专业条件按 Profile 逐项登记。验证器必须从当前 DOCX 可见文字和覆盖表中找到所属章节、事实锚点与工程／运营响应；标题齐全、场址图存在、总字数达标和 WPS 视觉 PASS 均不能抵消缺项。
- `FS_REFERENCE_FORMAT_FIT` 按 `feasibility-reference-format-contract.md` 独立检查。指定参考可研时须有页级格式提炼表和当前成稿关闭表；章节体量、叙述/表图关系、封面目录标题表格及横向页语法只匹配一部分，或成稿仍呈财务工作簿化时 FAIL。
- `USER_FEEDBACK_REGRESSION_FIT` 按 `user-feedback-regression-contract.md` 执行。最新反馈立即使对应旧 PASS 失效；必须扫描全文、记录允许例外并输出《历史问题关闭表》。只查 diff、用白名单冻结问题文字、机械保留无新增判断的“本章结论”或让作者免责继续出现在第一章，均直接 FAIL。
- `SUMMARY_BUDGET_FIT` 按写作前冻结的页数/字符和当前模式必答决策要素检查。竞赛商业计划书无另行要求时默认一页；617 字只作对应教师案例锚点。摘要超预算、重复正文 SKU/SOP/计算细节、遗漏必答信息，或靠缩小字号挤页时 FAIL。
- `MARKET_ANALYSIS_FIT` 按 `market-analysis-contract.md` 检查。研究必须在大纲和正文前完成，市场/需求数据须在对应判断处带年份、地域/范围、口径和短来源；未来问卷/试销不能替代当前分析，不设孤立“主要公开资料”章。竞赛、合作、融资、政府可研和企业可研分别使用自己的功能 profile，模式污染时 FAIL。
- `FS_CONTENT_DEPTH_MARKET_VISUAL_FIT` 是所有可研正式文件前硬门：本项目有效正文门槛必须由客户模板、强制格式、指定参考稿、交付规格或章节预算冻结，并以当前DOCX、`measure_docx_delivery.py`计数工件及其SHA物理复算；有效正文低于门槛、重复凑字、必需章节未展开均FAIL。项目实际行业整体规模必须完成研究；全部核心量化市场主张逐项绑定同口径图表、底表和`market_visual_manifest`真实图片路径/SHA；每个决策相关主张必须进入建设/运营决策和财务或公共产出参数。一张总览图、正文数据表、调用方自报PASS或行业规模直接计入项目收入均不能通过。
- 完成态假力量按同一主张判定：计划/进行中/测算被客户正文升级为“已形成/已签约/已实现”时 FAIL；另一经来源核验的既有成果不得误杀。普通食品功效、医疗或审批强主张另按合规/专业证据判定。
- 客户材料已经给出且后台能够回查的测试、专利、调查、模型、合作及比较结论，正文可以直接陈述，不因未显示申请过程、样本量、测试方法或证据附件而自动降调。事实造假、同一主张状态升级、同一数字锚点冲突和受监管/模式专属必要披露缺失为不可抵消硬失败。
- 完整度门不可被总分、字数、财务或版式抵消。分别检查 `PROJECT_PROPOSITION`、文种专属 `FUNCTIONAL_COMPLETENESS`、`FRONTSTAGE_DECISION_FIT`、`EVIDENCE_FINANCE_FIT` 和 `DELIVERY_FIT`；任一核心门失败，整体不放行。
- 没有同案标准答案时，按写作前冻结的《目标答卷蓝图》与文种功能矩阵判断完整性；有同案成稿时只作解盲后的差距校准，不得把看过答案后的相似度冒充输入泛化能力。
- 自然声线先服从已冻结的稿型和模板。正式商业计划书、可研和政府报送文件检查专业精准、平铺直叙、章节论证完整，不以散文化开头、连续设问、口号链或碎片小条制造“人味”。程式连词、形容词和“不是……而是”类防御句只作人工改写信号，不对单个词机械硬禁。
- 主文只保留对客户决策必要的表格；单日排班、问题处理、周会程序、字段说明、详细 SOP 等实施表合并、压缩或转入实施附录，不得用表格数量替代叙事和论证。
- 图表要可读、来源明确、与正文一致；先按信息关系选载体，精确数值/明细用表，趋势、对比、构成和流程在图形更清楚时使用对应图表，不把所有信息都做成表格。复杂表格不因“看起来整齐”而放行。[观察；2026-08-10 教师反馈]
- 课程展示的通用校对、目录更新、页眉页码、导出等属于交付检查，但不能替代事实与财务审查。[观察]
- 除可研外，客户或指定模板没有明确版式时，正式 Word 文档采用 `references/word-layout-standard.md`。所有可研始终优先采用`FS_USER_FORMAT_20260923_V3`与`feasibility-default-format-contract.md`，不得回退通用宋体版式。[用户格式确认；2026-08-26]
- 非可研文种中，客户、赛事或申报模板的明确版式优先于课程通用参数。可研默认格式强制执行，当前机器门不接受运行时自由例外；法定、受理机关或客户强制模板发生冲突时，先停止签发，逐字段登记后建立经用户确认的新版profile，并同步修改验证器和正反测试。新版未通过前继续按`FS_USER_FORMAT_20260923_V3`失败，不得用“客户有模板”整体豁免。
- 客户指定的更高字数、政府公文行文、测算表入章和 Excel 附件范围仅对已写入当前《交付规格卡》的任务生效；正式完整可研的35000字符属于北冥统一硬门，短模式和其他文种另行记录。
- 任何关键未决项存在时只能有条件放行或不放行。
- 正式完整可研的有效正文最低35000字符，再叠加当前客户模板、同稿型参考稿或交付规格的更高门槛；短模式例外必须在写作前登记并显式标记。章节功能覆盖优先于机械凑数。
- 样本来源按 `mode-contracts.md` 分级记录：`teacher_direct_quote`、`teacher_explicit_approval_fragment`、`teacher_displayed_third_party`、`ai_mediated_interpretation`、`whole_document_acceptance`。作者归属、客户最终稿状态、评审范围和日期另列字段，彼此不得互相替代；教师当场否认作者归属的对照稿不得标为“老师成稿”。
- 最新客户/教师对当前文件的明确反馈高于旧规格、旧评分和旧 PASS；一旦否定了文件角色、稿型、事实或版式，对应门立即失效并回退。

## 标准操作流程
1. 锁定客户最新版本和验收范围，不混用旧稿。
2. 建立《客户/教师点评闭环矩阵》，逐条检查修订在摘要、正文、表格、图、附件和文件名中的状态：原评价/对应对象和页码/修改动作/证据/复核结果/已落实、由客户或授权验收人确认拒绝、待确认。拒绝必须记录确认人、理由、日期与影响范围，写作方不得自行把修改判为“明确拒绝”。
3. 做需求覆盖与 A 门客户适配检查。商业计划书先由独立复核人只看当前目录和各节首段，执行 `BP_FRONTSTAGE_TERMINOLOGY_FIT` 与 `HEADING_CONTENT_ALIGNMENT_FIT`；不得先读后台购买对象卡或写作者自检。除标题本体、父章和正文锚点外，逐节判断`opening_excerpt`的`detected_role/expected_role`：项目定位、应用对象/场景、产品功能和客户价值的首个普通段落只允许项目本体表达，出现购买、采购、合同、收费、付款、付费、验收条款或交易方式任一信号，即触发`HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE`；采购概括必须位于第二段或商业模式/市场进入章节，`opening_semantic_anchors`不能构成例外。再执行 `BP_PROJECT_PROPOSITION_FIT`、`BP_CUSTOMER_BUYING_OBJECT_FIT`、`BP_SOURCE_ROLE_FIT`、适用的 `BP_BUYER_ECONOMICS_FIT`、竞赛 `BP_SCORE_EVIDENCE_FIT` 和 `BP_OUTLINE_COMPRESSION_FIT`，最后执行 `BP_ARTIFACT_BINDING_FIT`，确认身份/命题工件、标题图谱与当前成稿SHA及真实锚点一致，项目没有被内部平台/案例/资料体量劫持。随后执行适用的 `CLIENT_OUTCOME_FIT`：确认项目价值、推荐情景、盈利/回报、资金用途和实施里程碑已经成为前台主线，再执行其他语言、成熟度和回归门。
4. 独立判定五个不可抵消门：`PROJECT_PROPOSITION`、`FUNCTIONAL_COMPLETENESS`、`FRONTSTAGE_DECISION_FIT`、`EVIDENCE_FINANCE_FIT`、`DELIVERY_FIT`。商业计划书专属命题门任一失败时，前三门不得PASS。未进入正式文件子阶段时，`DELIVERY_FIT=NOT_ASSESSED`，该状态不等于失败，但也绝不等于通过，整体不得标记 `final_delivery`。竞赛商业计划书在蓝图和成稿阶段分别记 `BLUEPRINT_COVERAGE_SCORE` 与 `DRAFT_QUALITY_SCORE`；两者八项总分均至少 32/40，且定位、比较优势、商业闭环、执行/团队各至少 4。蓝图分不得报为成稿分，核心项失败不能由总分补偿。
5. 做 B 门事实/专业检查：唯一主数据、公式与量纲、主张来源/政策有效性、主体/资产/建设边界和受监管结论。参数状态先在内部字典中标明；只有不披露会把预测误读为业绩、改变财务/审批结论或违反强制要求时，才在客户正文保留必要限定。
6. 做 C 门交付检查：先用 `scripts/measure_docx_delivery.py` 采集 DOCX 可见字符、段落、表格、媒体与渲染页等可重现指标；计数记录必须写明脚本版本/哈希、源 DOCX 哈希和口径。默认主指标是 `word/document.xml` 中去除空白后的 `w:t` 主文档字符，表格单元格纳入，页眉页脚不纳入；目录、纯参考文献、图题/脚注、附件和主文分项报告，不得与主指标静默混算，必须分列。再人工扣除重复、套话、空表和纯占位，逐章对照预算与功能表图/附件清单；摘要必须按实际渲染页数检查，不得只用原始字符数声称一页。脚本只提供计数证据，不代替语义有效性判断。
6b. 做表格配色门 `TABLE_PALETTE_FIT`：所有文种按 `../beiming-writing/references/table-palette-contract.md`（无色排版版）核对 `table_palette` 登记无色固定值、全部表格无底色、表头黑字加粗、页眉页脚无底纹和彩色线；可研由 `validate_feasibility_word_layout.py` 机器检查，其他文种在 WPS 逐页复核中核对。
6c. 做 Excel 交付门 `EXCEL_DELIVERY_FIT`：凡交给客户的 Excel（测算工作簿、投资估算表、附表），先在 Excel 或 WPS 完全重算并保存，再运行 `scripts/validate_excel_delivery.py --client <工作簿>`，客户版另查打印区域、全框线和序号列；成稿另跑 `../beiming-finance-review/scripts/validate_finance_projection.py`，核对正文、Word 附表与 Excel 当前值（2026-11-03）。只后台运行、无法在 Excel/WPS 重算时，按 `runtime-portability.md` 记 `CACHE_NOT_RECALCULATED`，不得打开 Excel 界面。没有计算结果、出现 `#VALUE!` 等错误值、加减乘除引用文字格、数字列用“—”文字占位，任一项都判 FAIL，不得交付。金额为零填 0，用数字格式显示“—”，合计用 `SUM`（见 `financial-modeling-method-contract.md` 第五、七节）。
6d. 做篇幅门 `LENGTH_TARGET_FIT`：按 `../beiming-writing/references/length-control-contract.md` 运行 `scripts/validate_length_target.py check --spec <篇幅预算JSON> --docx <当前DOCX> --pdf <WPS导出PDF> --pdf-source wps`。实际页数（或字符数）超出允许偏差即 FAIL，按报告列出的章节和差额改内容后重新导出复核；LibreOffice 页数只记 `NOT_VERIFIED`。订单没有登记 `length_target` 时同样 FAIL，先补登记。
6e. 做正文版式门 `TEXT_LAYOUT_FIT`：按 `../beiming-writing/references/text-layout-contract.md` 运行 `scripts/validate_docx_text_layout.py <当前DOCX>`，检查 Markdown 残留、公式与符号说明排版、编制依据清单格式。所有文种的最终 DOCX 都要运行。以下各项默认检查（2026-11-03）：白字、空目录、目录 `\n` 开关、目录同级行距、重复样式 ID、重复章编号、图表号顺序、样式级彩色边框、单元格内数字与单位拆行。目录行距按模板登记时，加 `--toc-line-spacing`。`CELL_NUMBER_UNIT_SPLIT` 只查显式断行，渲染后的折行要看页图，需要时加 `--estimate-cell-wrap` 估算。`validate_master_regression_artifacts.py` 会自动调用本检查，Markdown 残留不能用例外豁免；项目建议书使用 `--document-type project_proposal`。
7. 做客户洁净字面门：运行 `scripts/validate_client_clean_copy.py --document-type <当前文种>` 扫描客户 Markdown 源稿，**并对最终 DOCX（含表格单元格、页眉页脚）和每个交客户的 XLSX 各跑一次**（1.11.0 起支持；`source_attribution_labels` 拦截“客户测算表／客户提供／待客户确认／客户事实／设计假设／来源层级／模型第X年”等来源说明，2026-10-25 SAV 回归 FS-R74）；北冥五种文件之外的报告（如季度报告、工作汇报）用 `--document-type other`；项目建议书用 `--document-type project_proposal`，方案类用 `implementation_plan`。1.12.0 起另拦过程词和改稿痕迹（`AUTHOR_PROCESS_TERM`、`REVISION_HISTORY_LEAK`，如“初稿”“本轮修改”“原报告”“继续采用”“本次调整”“客户口述”）、`[1]` 式引用角标、文种叠词（如“项目项目建议书”）以及表格说明/备注列的专项词；单独出现的“暂按”只作复核信号（2026-11-03）。硬失败项包括七类证据标签、“本版/当前材料/隔离输入/冻结/复算/门控/放行/回填证据包”、模型 ID、QA/哈希、未解析占位符、作者自辩、写作规则复述（如“不把计划内容写成已完成成果”“未将意向表述为已签约”“如实表述”“措辞应谨慎”“本节不展开”），以及商业计划书标题中的“购买对象”“交付结构”和所有文种标题中的后台工件/字段名；ATX、Setext、HTML标题和纯编号标题均扫描。输出只可记录为`CLIENT_CLEAN_LEXICAL_PASS/FAIL`，`release_eligible=false`；不得把字面PASS升级成客户正文语言PASS。
8. 先独立执行 `LANGUAGE_SYSTEM_FIT` 与可研 `FS_ARGUMENTATION_VOICE_FIT`；随后对全部普通叙述段执行 `FS_POSITIVE_ARGUMENTATION_FIT`。可研使用`scripts/validate_feasibility_positive_argumentation.py`生成当前SHA信号清单，把正文、表格、图题和登记的图内可见文字逐项标记为“正向改写／集中条件／法定财务例外”，并绑定`feedback_revision`、独立复核人和从首段开始的全文审阅。任一未处置信号、漏审可见图文、旧SHA、只审改动页或人工状态缺失时直接FAIL并禁止生成Word；`DIRECT_NON_EQUIVALENCE`和老师点名句型不允许用专业例外洗白。通过后再执行 `FS_MATURITY_FIT`、`FS_OUTLINE_PROFILE_FIT`、当期适用的 `FS_OUTLINE_STRUCTURE_FIT` 与 `USER_FEEDBACK_REGRESSION_FIT`。Word构建器统一由`scripts/guard_feasibility_word_generation.py`启动，并校验候选SHA、审阅SHA、反馈版本及门控令牌；不得直接绕过守卫调用。老师/用户指定大纲、用户最新反馈、成熟度和全文正向表达任一门失败时，旧内容/版式 PASS 立即失效。
9. 对正式 DOCX 或客户指定的可编辑源文件执行版式与文件检查：可研先按`FS_USER_FORMAT_20260923_V3`和`feasibility-default-format-contract.md`，其他文种按客户模板或 `references/word-layout-standard.md`，核对节属性、正文与三级标题样式、封面、目录、页眉、页脚和页码；可研另运行`scripts/validate_feasibility_word_layout.py --docx <当前文件> --table-role-manifest <当前清单> --wps-evidence <当前证据>`，实际拦截Heading 1未结构化另页、空段推页、目录非1—2级、表格角色与统一12pt字号、边框/隔行色、重复表头/行不拆分、封面、页眉页脚、页边距和图片比例错误。WPS证据必须物理绑定PDF、页图manifest及1—N页图SHA，不传WPS证据即失败。再导出并实际渲染全部页面，逐页检查字体、页码、目录、横竖页、截断、乱码、空白异常、图表清晰度和可编辑性。对每个横向页与下一页执行页对检查；横向页仍有空间却把表后说明切到纵向页时，`LANDSCAPE_CONTINUITY_FIT=FAIL`。
  流程图、组织图和关系图另执行 `OFF-R13`，逐一检查连接线避让、箭头方向和关系语义；穿框、穿字、交叉歧义或虚假层级直接失败。随后运行 `scripts/validate_master_regression_artifacts.py --document-type <当前文种>`，输入当前候选、DOCX、WPS PDF、章节主责JSON、参考格式量化JSON、反馈版本状态JSON和例外JSON；商业计划书必须另以 `--business-plan-heading-map-json` 输入绑定当前候选SHA、DOCX SHA、`feedback_revision`、`chapter_role_map`、真实父章、标题实例、章节角色、本小节正文锚点及 `terminology_review` 的标题图谱，缺失即失败。DOCX通过Heading样式、直接/样式`outlineLvl`、章标题、普通样式多级编号和`numPr`自动编号识别标题，并递归扫描`w:sdt`内容控件、表格单元格、封面前置短段、目录条目、图题、表题、页眉、页脚和短独立标签；全稿二/三级标题实例漏报、后台/非专业术语、标题内容错位、父章/角色错位、跨小节借锚点、采购视角误写项目概述、旧目录/表题/页眉残留或盲审未绑定当前成品均直接失败且不可由普通例外豁免。
  页边界、低密度、语义重复、章节归属、作者导航、参考量化差异及 `feedback_revision` 绑定任一未清零时同样失败。表格、图片、图题和页眉页脚必须留在可打印区域及装订安全区内；超出页边距、装订线、裁切或遮挡均判失败。交付证据必须绑定当前源文件、导出件、附件的版本、修改时间、SHA-256 与 `feedback_revision`，并保留全页文件清单；任一对象或用户反馈改变后旧渲染与 C 门证据失效，WPS 从第1页重新验收。
10. 分别给出 A/B/C 门结论；A 门必须通过适用的 `CLIENT_OUTCOME_FIT` 及其他子门。不能用事实严谨替代客户结果，也不能用客户结果覆盖事实/公式错误。

## 最小输出契约
输出：《交付质检单》增加 `CLIENT_OUTCOME_FIT` 与《客户结果推荐情景》对照；商业计划书另输出《前台标题术语与内容一致性表》《客户购买对象卡—正文一致性表》《资料主角色唯一性表》《四项反事实关闭表》《买方经济性关闭表》《官方评分逐项前台证据表》《一级章主责与重复决策问题表》，并分别记录 `BP_FRONTSTAGE_TERMINOLOGY_FIT`、`HEADING_CONTENT_ALIGNMENT_FIT`、`BP_PROJECT_PROPOSITION_FIT`、`BP_CUSTOMER_BUYING_OBJECT_FIT`、`BP_SOURCE_ROLE_FIT`、适用的 `BP_BUYER_ECONOMICS_FIT`、竞赛 `BP_SCORE_EVIDENCE_FIT`、`BP_OUTLINE_COMPRESSION_FIT` 及成稿 `BP_ARTIFACT_BINDING_FIT`；可研另输出《否定/说明式表达处理表》《历史问题关闭表》《核心市场数据—图表—项目参数映射表》《选址与建设条件要素覆盖表》、`FS_SITE_SELECTION_FACTOR_COVERAGE_FIT`、`FS_BASIS_PRINCIPLES_FIT`、`FS_CONTENT_DEPTH_MARKET_VISUAL_FIT`、`FS_OUTLINE_PROFILE_FIT` 目录对照、`FS_OUTLINE_STRUCTURE_FIT` 章内结构对照和绑定 `FS_USER_FORMAT_20260923_V3` 的 Word 版式验证报告，同时保留事实／财务、可研专属门和正式文件证据。

## 质量检查
- 是否核对了客户最新要求，而非只做错别字检查。
- 是否有证据支持“通过”，且所有阻断项已关闭。
- 是否保留可编辑源文件与最终交付版的对应关系。
- 是否在写作前冻结门槛，并使用规范化有效正文而非文件字节数、目录或重复内容作为体量证明。
- 可研体量门槛是否达到正式完整可研35000字符，并核对当前客户模板、受理要求、参考稿、交付规格或章节预算的更高要求及必需章节实际展开度。
- 可研是否研究项目实际行业整体规模；每项核心量化市场主张是否绑定真实图表；市场结论是否回扣建设、运营和财务/公共产出参数。
- 可研 `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT` 是否通过：实体场址的行政区位、区域综合交通、场址接入、气候气象、公用工程及其他适用建设条件是否逐项绑定现行来源、当前 DOCX 正文锚点和项目方案响应；是否错误地把标题、图片、后续勘察或场内交通当作完整覆盖。
- 是否实际打开/渲染了最终文件的全部页面，而非把文件存在或导出成功当作交付证明。
- `LANDSCAPE_CONTINUITY_FIT` 是否通过：每个横向页与下一页是否成对检查；表后单位说明、数据结论、来源注和直接解释是否优先留在所属横向小节，没有出现“横页大留白＋次页竖排续文”。
- `OFF-R13` 是否通过：所有流程图、组织图和关系图是否逐一核对连接线不穿框/穿字，箭头起止与方向符合真实流程、汇报关系或数据流，并列节点没有被误画成上下级。
- `OFF-R14`、`OFF-R15`、`OFF-R16` 是否分别通过：数字单位、复合词、主体名和孤续文页边界是否为零；目录尾页与过渡页低密度候选是否逐项关闭；新反馈后是否真正从第1页重审，而非继承像素相同页面。
- `BM-R19/BM-R20` 是否通过：相邻改写式重复、重复数字组、正文归属错位和作者导航是否清零；候选、文件、WPS和四路报告是否绑定同一 `feedback_revision` 与当前 SHA。
- 对外 DOCX/PDF 是否只来自客户洁净稿，并且内部证据标签、工作流词和作者推理痕迹为零。
- 商业计划书的当前 Markdown 与真实 DOCX 标题是否均清除“购买对象”“交付结构”和后台工件/字段名；`frontstage_heading_map` 的每个标题、功能、章节角色、正文锚点和当前SHA是否一致；盲审是否在未读取后台卡片的情况下完成。
- `ROLE_FIT`、`DECISION_FIT` 与 `CLAIM_COMPRESSION_FIT` 是否分别通过；启用优势强化时 `ADVANTAGE_FIT` 是否通过；`LANGUAGE_SYSTEM_FIT` 是否独立通过；是否错误要求竞赛稿逐句举证，或反过来把融资/可研/尽调/实施的必要条件压进后台。
- 可研 `FS_ARGUMENTATION_VOICE_FIT` 是否独立通过；是否把条件完整误当成可以在摘要、业务、财务和总体结论中反复列清单；是否在去除预审意见感时又删掉了决定性条件、财务口径或交易边界。
- 可研 `FS_POSITIVE_ARGUMENTATION_FIT` 是否扫描全文；老师点名的三类原句和同义结构是否已改为直接关系，是否错误地只检查摘要和结论。
- `CLIENT_OUTCOME_FIT` 是否通过：融资/审批材料是否真正证明项目能够盈利、能够实施和值得支持，还是只把缺口、风险和不确定性写得很完整。
- 商业计划书购买对象是否闭合：付款方、独立交付物、外部产品、内部能力、参考案例、首个交易、买方结果和排除范围能否由盲读人复述。
- 复杂B2B是否先证明客户为什么购买，再证明项目方如何盈利；评分二级指标是否客户可见；一级章是否按独立决策问题压缩。
- 可研 `FS_MATURITY_FIT` 是否独立通过；正式可研名称是否真的能够支持审批/投资决定，而非仅支持纳入储备或继续论证。
- 可研 `FS_REPORT_DECISION_BOUNDARY_FIT` 是否通过：报告是否把项目纸面论证、上会研讨和最终审批结果分开；是否形成必要性、推荐方案、投入产出、实施路径和重大条件的完整纸面依据；是否没有把“建议审议/有条件推进”写成“已经通过/保证获批”。
- 可研 `FS_FORMAL_ENGINEERING_LANGUAGE_FIT` 是否通过：全文是否采用正式连续工程咨询书面语；说明式、对比式、否定式修辞、无编号标签和“标签＋冒号”是否清除；有效正文是否不少于35000字符；黑色仿宋、正文/标题/表格字号、表内零缩进和自动目录字段是否通过。
- 可研 `FS_SECTION_TEMPLATE_PACK_FIT` 是否通过：工程方案、节能分析、招投标和建设投资估算的适用模板是否完成结构映射、项目事实清洗、统一13章编号映射、表格/公式勾稽和 WPS 宽表检查。
- 可研 `FS_STANDARD_OUTLINE_UNIVERSAL_FIT` / `FS_OUTLINE_PROFILE_FIT` 是否独立通过；所有可研的13章数量、名称、顺序、独立节能/实施章与第三章变体是否全部通过（受理机关目录例外改查 `FS_AUTHORITY_DIRECTORY_FIT`），企业10章目录是否零命中，模板内置指令和项目参数是否零泄漏。
- 可研 `FS_OUTLINE_STRUCTURE_FIT` 是否独立通过；项目概况9项、生产规模/建设内容层级、资金用途/来源层级、“项目建设内容及指标一览表”和“投资估算概览表”是否命中。
- `USER_FEEDBACK_REGRESSION_FIT` 是否基于当前全文通过；是否有《历史问题关闭表》，以及旧 PASS、差异白名单或事实冻结是否错误豁免了问题文字。
- 适用的 `SUMMARY_BUDGET_FIT` 是否通过并按实际渲染验证；适用的 `MARKET_ANALYSIS_FIT` 是否通过，公开研究、正文数据上下文、机会/必要性因果和模式隔离是否闭合。
- 是否核对了 2–4 个语义锚点、主语链、纵向因果、具体承接、标题/修辞承重位置和完成态；是否依文种区分商业场景化与可研正式论证。
- 是否在硬痕迹为零后仍完成自然声线人工盲读，并将三句段、控制腔、主语密度和表格统计仅作方向性信号。
- 日常排班、问题处理、会议程序和详细 SOP 是否已移入实施附录，而非占据主文。
- 正式报告是否符合已冻结模板和平铺直叙的专业行文，而非以散文化场景、设问、口号链或碎片小条充当论证。
- 图表载体是否与信息关系匹配，表格、图片和页眉页脚内容是否完全位于可打印区域与装订安全区。

## 失败模式与升级条件
- 失败模式：只运行自动校对；把 PDF 导出成功当成内容通过；为了交付删除未决标记；语言、财务和WPS通过后仍未检查项目是否卖错产品；用资料最丰富平台/案例替代客户购买对象；只检查购买对象卡内容正确，却不检查客户标题是否专业；装配脚本把旧标题重新写回 DOCX 后仍沿用源稿 PASS。
- 失败模式：选址章标题和场址图存在就判内容完整；4.2 只写后续勘察，4.3 只写场内交通，未核行政区位、气候气象和区域综合交通；官方覆盖门只读调用方自报列表，未读取当前 DOCX 与覆盖表。
- 升级条件：事实无法回查、财务未通过、客户要求冲突、专业审查缺失、文件损坏或不可编辑。

## 证据与可复制性边界
质量门槛是课程展示动作与跨课归纳；“放行”只针对当前文件和当前范围。

## 来源课次
06 图表制作；16–32 文稿制作过程；42 综合密训。

## 直播案例校准
- 交付前执行 `CHAPTER_BOUNDARY_FIT`：逐章核对主责事实、允许回引和重复展开，不能因为每章单独成立就放行跨章同功能重复。[反规则；用户2026-08-19反馈]
- 增加“真实用途—客户口述—申报叙述”三向核对；不一致即为阻断。[反规则；直播 029]
- 对项目主体、资产主体、实施主体、并购/租赁/购置状态和建设阶段扫描全文。[推断；直播 012/014/018]
- 增加语境检查：设备、投资、产值、收入、成本、税收、增长率和回本期要标明是既有事实、客户设定、暂估、基准预测还是目标情景；暂估和目标寻解只要逻辑可重现、条件透明即可继续。[推断；直播 013/018/026/027/028/030]
- 教学稿中的人物/联系人占位符可以保留在内部稿；对外交付前必须替换为客户确认信息，或在不误导的前提下删除/转写为正式条件。客户正文不得保留“待补/待确认”占位符。医疗效果/资质/转诊分成、费用合规与学术代写另行做专业和合规检查。[推断；直播 013/020/026/031]
- 所有乘除、合计、单位、期间、毛利/净利/税收和正文—表格一致性必须独立重算，不信任直播、课程或 AI 结果。[反规则；直播 030/031]
- 增加“原话/原材料—参数字典—成稿”三向追溯，扫描旧稿污染、多口径残留、无来源精确参数、目录/编号/重复段落和表格合计。[推断；最终成稿校准 5/24、5/28]
- 放行单拆为 A 门“客户适配”和 B 门“事实/数字/政策/专业正确”；只有两门都通过，整体结论才可写“可交付定稿”。历史成稿可凭用户确认通过 A 门，但不能据此跳过 B 门。[推断；六案例最终成稿校准 6/6]
- 新增 C 门“交付完整性与文件形态”：核对写作前冻结的《交付规格卡》和《章节预算表》，重算规范化有效正文，检查必需章节、功能表图/附件、可编辑 DOCX、导出件、实际渲染页和逐页视觉质检。A/B/C 三门全通过才可写“作业过关/可交付定稿”。[反规则；七案例成稿体量校准]
- C 门新增 `LANDSCAPE_CONTINUITY_FIT`：逐一成对检查每个横向页及其下一页。横向页有明显剩余空间，而表后单位说明、数据结论、来源注、风险解释或实施说明被分节符赶到下一张竖页时直接 FAIL；必须把所属小节的标题、表前说明、表题、表格和直接解释作为一个方向连续单元重新排版。[反规则；2026-08-18 怡宁 V4 横竖页连续性反馈]
- `LANDSCAPE_CONTINUITY_FIT` 另查前置标题孤页与空白优先级：一级标题后立即进入横向小节时，标题必须随小节横排；允许表前合理留白，但表格下方有空间时必须优先承接表后说明和结论。[反规则；2026-08-18 怡宁 V4 第16页二次反馈]
- B 门阻断项包括主参数冲突、客户关键修改未闭环、公式不可复算、现行政策未核、主体/资产/建设串线、受监管主张无责任人；格式整齐、PDF 导出或客户满意不能覆盖这些阻断。[反规则；六案例最终成稿校准 6/6]
- B 门对每行精确结果做“可见输入→公式→舍入→结果”反向复算；依赖未交付隐藏底表、把已签未付当融资缺口减项、已支付与已形成资产重复扣减、或未保留经营安全垫，均不放行。[反规则；七案例盲测回归]
- 客户修改必须逐条检查摘要、正文、表格、图、附件和文件名，状态只能是已落实/由客户或授权验收人确认拒绝/待确认；拒绝需记录确认人、理由、日期与影响范围。QA 同时输出“可吸收方法”和“不得吸收反例”，避免把参数漂移和事实升级再次学回 Skill。[推断；六案例最终成稿校准]
- 客户洁净硬扫描为零不等于自然成稿；还要人工复核三句段模板、“项目/团队”主语密度、“先—再—若—决定”控制腔和 SOP 表占主文等问题。自动统计只作定位信号，不作机械配额。[推断；V4 客户稿独立文风评估]
- 自然声线必须先服从稿型。对正式商业计划书和可研，人工门检查专业精准、平铺直叙、模板章节论证、散文化开头、设问推进、无实质连词/形容词、口号链、“不是……而是”类防御句和碎片小条；不以增加场景叙事作为“去 AI”手段，也不机械硬禁单个词。[反规则；2026-08-10 教师直接反馈]
- 客户洁净扫描为零不能阻止“修辞角色后台”：如果整段在审核、提醒、限制、校正或教读者如何判断项目，即使没有内部标签也判 `ROLE_FIT` 失败。`competition_judging` 的开篇优先建立项目优势、商业路径、价值和阶段目标；其他模式按各自决策门组织，不设全稿型通用的机械百分比。风险位置服从 `risk_posture`。[反规则；2026-08-11 教师视频直接反馈]
- 可研另做 `FS_ARGUMENTATION_VOICE_FIT`：区分“项目/方案论证”与“投委会预审意见、整改清单或前置条件通知”。摘要和总体结论中的项目基础、必要性/战略适配、用途、经营财务判断与四态结论应先于详细条件；决定性条件、财务口径和交易边界必须保留，但集中呈现，不得反复外溢为否定式指令链。[反规则；2026-08-17 怡宁 V3.2 全文复核]
- 可研增加 `FS_MATURITY_FIT`：文件名称、研究阶段、核心输入闭合度和实际决策动作必须一致。只能支持继续论证的股权投资材料不得因版式完整或条件披露充分而标为最终可研。[反规则；2026-08-17 怡宁 V3.3 成熟度复核]
- 客户/教师已指出的问题进入 `USER_FEEDBACK_REGRESSION_FIT`：保存《历史问题回归清单》，每个新版本对完整正文复核并输出《历史问题关闭表》。旧 PASS、差异白名单、事实冻结和版式验收均不能覆盖用户最新反馈。[反规则；2026-08-17 怡宁 V3.3 复发问题复核]
- 老师对怡宁稿的直接批示要求全文去除否定式、说明式声线。交付 QA 必须对正文全部普通叙述段执行 `FS_POSITIVE_ARGUMENTATION_FIT`，不能只复核摘要和结论；“最终结果取决于、并不在同一时点、再决定是否纳入”等同义结构未改为直接经营/资金关系时 FAIL。[teacher_direct_quote；2026-08-18；见 teacher-feedback-feasibility-20260818.md]
- 交付 QA 新增 `CLIENT_OUTCOME_FIT`：不能因为后台事实/财务检查完整，就放行一份没有推荐情景、盈利/回报结论和实施价值的融资或审批材料；也不能因为数据为预测/目标情景就自动降调。只有虚构历史、静默改参、明显不合理假设或保证结果时才作硬失败。[CLIENT_OUTCOME]
- 历史规则曾把“35000 字、政府公文行文、Excel 全表附后”视为客户规格示例；自用户2026-10-07明确后，正式完整可研的有效正文35000字符成为北冥统一硬门，短模式和其他文种仍按各自规格执行。[历史规则已被当前用户决定覆盖]
- 历史案例中的客户最终成稿可证明客户适配与写作结果，无需另补验收记录；当前新稿的事实、数字、专业与格式放行仍由本分支独立完成。
- 可研正式签发必须运行`validate_feasibility_hard_rules.py`、`validate_feasibility_positive_argumentation.py`、`validate_feasibility_word_layout.py`与`validate_feasibility_corpus_leakage.py`。其中正向论证审阅必须绑定正文与补充可见文字来源，固定拦截“不直接等同于本项目租赁需求”“不能写成区域市场均价或已实现出租率”等回归反例。WPS纯图PDF只承担外观证据，字体嵌入、检索和复制不得签PASS；页图必须严格覆盖1—N并绑定当前SHA和`feedback_revision`。[WPS全量学习；2026-08-23；用户2026-08-26反馈]
- 可研新增`FS_CONTENT_DEPTH_MARKET_VISUAL_FIT`：正式完整可研先满足35000字符统一硬门，再叠加当前规格冻结的更高有效正文门槛；市场研究实际行业整体规模，逐项完成核心市场数据图表映射和市场—项目—财务/公共产出衔接；只有一张总览图不得签发。[用户硬门；2026-10-07覆盖旧体量口径]
- 可研新增`FS-R49/FS_USER_FORMAT_20260923_V3`：所有项目的一级章必须结构化另起页，目录只到二级，所有正文表、密集表及财务附表统一12 pt，图片等比且字段刷新；禁止沿用空段推页、图片压扁、固定101页或4页目录。[用户格式确认；2026-08-26]
- 可研新增 `FS-R50/FS_SITE_SELECTION_FACTOR_COVERAGE_FIT`：实体场址必须原子化覆盖行政区位、区域综合交通、场址接入、气候气象、公用工程及适用自然条件；每项绑定现行来源、当前 DOCX 正文锚点和项目方案响应。只有标题、图片、后续勘察、场内交通或自报覆盖状态时直接 FAIL。[用户硬门；2026-08-27]

## 路由回传

本 Skill 的结论为暂不承接、转专业人员、`BLOCKED_TOOLING` 或升级条件成立，或用户需要人工帮助时，按 `../beiming-writing/references/about-beiming.md` 第3节在回传末尾附一句能力边界提示（同一对话不重复）；用户问起北冥老师时按第1节回复。介绍和联系方式不得写进客户稿或要发给客户的话术。

完成当前任务后，明确返回：本 Skill 的实际结论、仍缺输入、是否可继续、最值得处理的下一类问题。不要自动预设固定长链；由 `beiming-writing` 根据实际输出重新路由。
