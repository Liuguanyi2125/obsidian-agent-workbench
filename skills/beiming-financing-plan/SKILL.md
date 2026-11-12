---
name: beiming-financing-plan
description: |
  Use when the user wants to plan, draft, revise, or audit a financing plan, including active construction of a defensible profitable target scenario, investment value, use of funds, milestones, return, and exit when some future data is incomplete. 中文触发：融资计划书、天使轮、A轮、融资方案、资金用途、投资回报与退出。
---

# 北冥融资计划书制作

## 运行环境

本 Skill 属于北冥 Skill 组（共 11 个，须作为同级文件夹完整安装，文件夹名不改）。安装方式、Python 依赖与平台不能执行脚本时的处理见 `../beiming-writing/references/runtime-portability.md`；安装后可运行 `../beiming-writing/scripts/check_environment.py` 自检。

## 商业报告财务优先与独立初稿（用户决定，2026-09-27）

正常生产没有同案标准答案。AI从原始资料、约束和必要研究独立完成财务、大纲与初稿，不要求客户先提供老师稿或已完成财务表。老师稿仅供明确的 Skill 校准，不将同案原文、参数或结果写入生产默认值。

三类商业报告先完整读取 [商业报告财务前置契约](../beiming-writing/references/commercial-finance-first-contract.md)，统一 `finance_initial → outline → body → delivery_qa`。资料、项目/业务定义、研究与首次建模属于财务阶段；基线是AI的输出。用 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase outline|body|delivery_qa` 核当前基线/模型版本及阶段绑定；独立复核须绑定数据映射表 `financial_method_audit_map`，验证器按映射读取模型并当场重算利润、现金流、融资与借款勾稽（见 `../beiming-writing/references/financial-modeling-method-contract.md` 第七节）。可研保留指定模板兼容，其他文种不套可研表，也不以 `NOT_APPLICABLE` 绕过财务。成稿复核不替代初算；参数或公式变化先重算，纯文字修改核数字投影。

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
- 候选、正式文件、WPS导出和四路报告绑定同一递增 `feedback_revision`；新反馈后不得继承旧页面 PASS。正式签发前必须运行 `beiming-delivery-qa/scripts/validate_master_regression_artifacts.py`，页边界、低密度、语义重复、章节归属和参考量化差异未清零时直接 FAIL。
- 政府/正式报送可研执行 `FS_FRONT_MATTER_FIT`：无受理机关或客户明确要求时，不得生成空白“签署页”或批准/审核/校核/编写签字表。
- 可研课程第七课校准执行 `FS_TEACHER_COURSE_FIT`，详见 `teacher-feasibility-course-contract.md`：概述简洁、第二章三节均衡、市场研究支撑财务；节能按实体生产/建设形态与高负荷数字设施触发，纯信息化项目在影响效果章分析实际用能。
- 用户指定可研参考报告控制成稿格式时执行 `FS_REFERENCE_FORMAT_FIT`：完整逐页提炼章节配比、叙述/表图关系和视觉语法，只换颜色或复制局部表样不得进入正式 DOCX。
- 正式 DOCX 执行 `TEXT_LAYOUT_FIT`（`../beiming-writing/references/text-layout-contract.md`，2026-10-18）：编制依据每条一行、不带评价；公式另起一行居中，“式中：”单独一行、每个符号一行；Markdown 残留（如 `### 4.6.3` 粘在上一段末尾）为零。运行 `../beiming-delivery-qa/scripts/validate_docx_text_layout.py <当前DOCX>`。
- 篇幅执行 `LENGTH_TARGET_FIT`（`../beiming-writing/references/length-control-contract.md`，2026-10-18）：冻结 `length_target`，用 `../beiming-delivery-qa/scripts/validate_length_target.py` 在大纲阶段 `plan` 出逐章字符预算，写作中每章 `draft` 核对，WPS 导出后 `check` 实际页数；超出或不足允许偏差时按章改内容，不改版式。



## 篇幅与正文版式（用户决定，2026-10-18）

写正文前读取 `../beiming-writing/references/length-control-contract.md` 和 `../beiming-writing/references/text-layout-contract.md`。每写完一章，运行 `../beiming-delivery-qa/scripts/validate_length_target.py draft --spec <篇幅预算JSON> --markdown <当前正文>`；已写完的章节偏离本章预算超过 15% 时先修这一章，再写下一章。正式 DOCX 导出后运行 `check` 核对实际页数，并运行 `validate_docx_text_layout.py`。篇幅不足时补论证、数据和必要表图，超出时删重复、套话和非本章主责内容；不改字号、行距、页边距，不插空白页。

## 债权类融资计划书入口（2026-11-03）

融资方式是银行贷款、流动资金贷款、采购融资、授信或其他债权时，在 `finance_initial` 完整读取 `../beiming-writing/references/debt-financing-plan-profile.md`，登记 `financing_instrument`，执行其中的 `FIN_DEBT_SERVICE_FIT`（逐期还本付息、回款归集、全公司存量债务、合同偿付口径偿债指标、风控触发条件、主体登记字段）。本文件中面向股权投资人的估值、回报和退出要求，在债权类订单中按该 Profile 第 1 节改为还款与偿债要求（08-05、08-06、08-07、08-13，16 号）。

## 核心任务
在来源和财务边界明确的前提下，组织或审核融资计划书，使项目、市场、商业模式、运营、融资需求与财务表述相互一致。

## 何时使用
- 已明确要制作或审核融资计划书，而非仅做资料整理或财务验算。
- 需要把多种资料组合成投资人可理解的完整叙事。

## 不适用与拒绝边界
- 资料、融资目标或财务基础尚未确认时，先用合理假设形成推荐/目标情景；只有无法建立可解释关系时才保持草稿。
- 不编造市场数据、团队履历、合同、订单、估值或投资回报。
- 复杂财务表、估值、税务、审计结论交给财务复核或专业人员。

## 最小输入
开始完整任务仅需原始事实与约束；财务表、推荐情景、蓝图和论证卡由AI在上游阶段生成，以下为正文阶段消费的成果，不是用户必须提交的启动包。
- 公司与项目资料、产品/服务、目标客户、市场与竞品来源、商业模式、运营计划、团队事实。
- 原始融资目标、用途约束、经营事实与阶段目标；客户已有财务表可作输入，缺少时由AI建模，候选融资金额/方式按现金和里程碑测算。
- `frontstage_evidence_mode=decision_material`、`persuasion_profile=advantage_forward`、`advantage_target` 与 `advantage_scope`。
- 《客户结果推荐情景》：融资后收入、利润、现金、估值/退出和实施里程碑。
- 《事实底座与可设计空间表》《外部研究证据包》《市场研究覆盖矩阵》《目标答卷蓝图》《功能完整度矩阵》及主张—证据—方案—图表映射。
- 写作前冻结的 `summary_budget` 与 `market_analysis_profile=investor_market`。
- 《语言系统卡》：面向投资人的项目方 `speech_role`、2–4 个 `semantic_anchors`、客户/业务单元/资金动作/里程碑的 `subject_chain`、`vertical_progression` 与主张状态。

## 决策规则
- 投资人需要看懂“做什么、为什么成立、怎样赚钱、需要多少钱、钱用在哪、主要风险”，章节围绕这条逻辑组织。[推断；来源 16–23]
- 执行 `CLIENT_OUTCOME_FIT`：数据不完整时主动用目标寻解和合理参照建立可盈利、可增长、可退出的推荐情景；客户正文以前台价值和资金转化为主，压力情景后置。
- AI生成的复杂财务表不能直接使用；课程演示中财务表通常先行准备，再把表外说明写入正文。[观察；来源 16–23]
- 同一信息已在表格或前章讲清时，后章避免重复堆砌；融资计划书以清楚、紧凑为优先。[观察；来源 16–23]
- 客户材料和案例数据只按其证据等级使用；项目亮点不能由写作者补造。[推断]
- 每次人工调整 AI 内容、表格、图片和层级，使格式和叙事统一；“AI给什么就粘什么”不能放行。[观察]
- 融资前台完整度不可被竞赛亮点或总分抵消：当前基线、投资命题、市场/产品/商业模式、单位经济、融资额/方式/用途、里程碑、估值/治理/回报/退出和重大下行情景必须分别闭合。
- `advantage_forward` 在融资稿中只强化投资命题、增长机制、单位经济、资本效率、资金到里程碑和回报条件；不得把竞赛创新/社会价值包装当成投资证据，也不得压掉融资额、用途、交易条款、退出或重大下行风险。
- 客户材料明确给出的历史成果与经营数据可以在正文直接陈述，不逐句解释取证过程；预测、估值、回报和融资判断仍须呈现关键假设、交易条件与重大风险，不能以后台有测算为由全部压缩。
- 按 `project-language-system.md` 保持稳定的项目方对投资人声线：“当前基线/资源约束→公司采取什么动作→资金如何改变业务能力→哪个里程碑/现金流/回报条件发生变化”。不用“资金负责增长、渠道负责规模、品牌负责势能”或概念串代替投资转化过程。
- 融资市场分析服务投资判断，重点说明市场边界、规模与增长、客户需求、竞争结构、公司可获取范围及其与收入、单位经济和资金里程碑的关系。不得照搬竞赛稿的消费者画像—品牌差异化—社会价值结构，也不得用未来调研计划替代当前数据。

## 标准操作流程
1. 先验证首轮财务及当前大纲绑定（统一入口 `--target-phase body`）；缺失时先由AI建模，不要求已有老师稿或已完成财务表。读取 `client-outcome-forward-contract.md` 及既有契约，锁定 `financing_plan × investor_fundraising × decision_material`，默认 `advantage_forward`，先建立《客户结果推荐情景》。
2. 继承财务阶段完成的市场研究、增长/渠道/融资/实施方案及基准/目标/压力情景，客户正文以合理推荐/目标情景为主。数据缺失部分用项目关系、行业参照和区间补齐，不把行业数据冒充企业历史。
3. 继承财务阶段冻结的主方案融资额、用途、适用估值/比例、时间和交易条件；改变主参数先回财务，替代方案只作为 A/B 候选，不覆盖主方案。
4. 在《内部工作稿》建立“当前基线—本轮资金动作—阶段里程碑—验证指标—下一阶段门槛”与跨章关键数字表，区分现有/在研/计划能力和触达/用户/购买状态。该链条是写作与复核工具，不默认原样进入对外摘要。
5. 先形成《内部工作稿》和《后台主张台账》：外部数据保留来源，候选条款与假设显式标注；启用优势强化时建立投资版《优势论证卡》，将投资判断、增长/单位经济机理、关键事实或测算结果、资本转化/回报条件以及不可删除的交易/风险要素绑定；同步登记每章实际有效字符、表图/附件、缺口与放行状态。
6. 依据 `claim-compression-contract.md`、`client-final-voice.md`、`project-language-system.md` 和 `market-analysis-contract.md` 将内部稿转译为《客户洁净稿》：从项目方视角直接说明当前基线、市场增长与获取逻辑、单位经济、融资额与用途、里程碑、回报/退出条件和重大风险。市场数据在对应判断处标明年份、范围、口径和短来源，不另设孤立资料章。历史事实可压缩举证过程，预测/回报须保留关键假设与性质。以公司、客户、业务单元、资金动作和里程碑承担主语，将基线、动作、转化机理和结果连成纵向因果。启用优势强化时采用“强主张、低修饰”的投资人表达，但不携带证据标签、冻结/复算/放行过程和作者自辩，也不用竞赛得分项或宏大愿景取代融资决策。
7. 插入同一已验证财务基线生成的图表和财务表，解释业务与资金关系；模型无法验证时先解决财务问题，不用静态表替代。
8. 审核商业、融资、数字和事实状态；客户盲读必须通过 `CLIENT_OUTCOME_FIT`，能够回答为什么值得本轮投资、资金如何转化为增长/利润/现金/回报，再执行其他适用门。
9. 汇总规范化有效正文，扣除目录、页眉页脚、重复、套话、空表和纯占位；未达冻结下限或高风险必需章节未展开时，状态只能是 `content_draft`。
10. 成稿统一执行 `projection_recheck`，核正文/附表/工作簿同源；首次测算已在大纲前完成。输入或公式变化先回 `initial_model`，新基线验证后更新受影响章节与勾稽；纯文字修改不重新初算。
11. 在完整交付模式中，内容与财务均冻结后由本分支执行“正式文件子阶段”：只使用客户洁净稿生成客户指定的可编辑源文件（默认 DOCX）、导出件和全页渲染图；记录源文件/导出件的版本、修改时间、SHA-256 与页面清单，只在完成绑定后标 `layout_candidate`。横向决策表必须按所属小节保持标题、引导段、表题、表格与直接解释的方向连续，并通过 `LANDSCAPE_CONTINUITY_FIT` 页对检查。环境不具备正式文件制作/渲染能力时保持 `content_draft`，不声称完整交付。
12. 再进入交付质检；未决项保留在内部质检单，客户正文只保留对决策必要的条件式说明。

## 最小输出契约
输出增加《客户结果推荐情景》和 `CLIENT_OUTCOME_FIT`；融资正文优先给投资命题、盈利/回报、资金用途和里程碑，后台保留完整假设与压力情景。

## 质量检查
- 融资金额、用途、股权/债权口径和财务表是否一致。
- 市场与项目事实是否有来源，个案是否被写成普遍结果。
- 内容是否重复、图表是否可读、AI套话是否已清理。
- 客户洁净稿是否已清零证据标签、内部状态词、复算/门控日志和作者思考痕迹。
- `CLAIM_COMPRESSION_FIT` 是否通过：历史成果可直接陈述，预测/回报性质、融资用途、交易条件、退出和重大风险仍可判断；是否存在同一主张状态升级或同一数字锚点冲突。
- `ROLE_FIT` 与 `DECISION_FIT` 是否分别通过；启用优势强化时 `ADVANTAGE_FIT` 是否通过：读者能否复述当前基线、投资优势、增长逻辑、单位经济、融资额与用途、里程碑、回报/退出条件和重大风险。
- `CLIENT_OUTCOME_FIT` 是否通过：数据不完整时是否仍形成合理、可复算的盈利/回报推荐情景，而非只列缺口和风险。
- `LANGUAGE_SYSTEM_FIT` 是否通过：资金用途、业务动作、里程碑和回报条件是否构成纵向转化链，后台无支撑完成态和概念包装是否清零。
- `MARKET_ANALYSIS_FIT` 是否通过：市场规模、客户需求、竞争结构和可获取范围是否由已完成研究支撑，并进入收入、单位经济和资金里程碑逻辑；是否避免竞赛市场章污染。
- `SUMMARY_BUDGET_FIT` 是否在适用时通过：融资摘要是否覆盖当前基线、投资命题、融资额/用途、里程碑、回报/退出和重大风险，并符合写作前冻结的页数/字符预算。

## 失败模式与升级条件
- 失败模式：先写故事后补数据；让 AI 自算复杂财务；为“完整”而重复；把案例收益当承诺。
- 升级条件：融资结构不明、财务未确认、估值/税务/法律问题、关键事实冲突。

## 证据与可复制性边界
37–39 的融资案例仅作案例证据，不能推导同类项目必然成功。[可见材料]/[事实-来源自述]

## 来源课次
16–23 融资计划书编制；37–39 财务实操案例；42 综合密训。

## 直播案例校准
- 执行摘要先降低决策者获取“项目是什么、为什么成立、需要多少钱、钱怎么用、怎样赚钱、主要风险与退出条件”的成本；不代替完整尽调。[推断；直播 015/022/024]
- 融资计划书专门服务 `investor_fundraising`；执行摘要直接陈述项目、增长逻辑、融资需求、资金用途、里程碑、回报/退出条件和重大风险；不用竞赛得分项替代投资决策。[INVESTOR]
- 融资计划书默认 `persuasion_profile=advantage_forward` 并执行 `CLIENT_OUTCOME_FIT`。数据缺失时主动构造可复算的推荐/目标情景，说明资金如何转化为收入、利润、现金和退出价值；压力情景放在后部，不让谨慎提示主导前台。[CLIENT_OUTCOME]
- 当订单需要强化投资价值时，启用 `persuasion_profile=advantage_forward`：用“投资命题—增长/单位经济机理—关键事实或测算结果—资本转化与回报条件”建立说服力；历史成果可压缩举证过程，但不得省略预测假设、融资额、用途、交易条件、退出和重大下行风险。[INVESTOR][ADVANTAGE]
- 技术或专利驱动项目要建《专业责任接口表》：写作方管结构/表达，技术团队管真实性/细节确认。[推断；直播 020]
- 融资轮次、金额、估值、用途、时间、里程碑和退出条件必须有来源与确认，不能为“更吸引人”自行放大。[推断；直播 024]
- 可以把融资额、收益率或回本期作为目标约束做反向测算，输出达到目标所需的销量、收入、成本、资源与前提；必须标为目标情景，不得冒充基准预测或既有业绩。[推断；直播 026/028]
- 用“当前基线→本轮资金动作→阶段里程碑→验证指标→下一阶段门槛”连接弱现状与融资故事；弱数据可以压缩，但不得用无来源的强用户、订单、研发、盈利或现金流表述替代。[推断；六案例最终成稿校准 3/3 融资案]
- 长稿必须读取《交付规格卡》和《章节预算表》，逐章记录实际有效字符、表图/附件与缺口。目录齐全但章节只有数句、未达冻结体量下限或仅有 Markdown 时，只能标记 `content_draft`，不得写“完整成稿/作业过关”。[反规则；七案例成稿体量校准]
- 已冻结的融资额、用途、估值与交易条件是主方案；写作方可以提出方案 A/B，但替代金额、治理、退出、预算或估值必须标为候选并保留差异，不能静默覆盖主方案。[反规则；六案例最终成稿校准 3/3 融资案]
- 计划产品与当前产品、在研能力与已具备能力、覆盖/触达/注册/活跃/购买/复购必须按状态分开；语言化不能把潜在人群、合作意向或未来能力升级为现有事实。[反规则；六案例最终成稿校准]
- 医疗效果、转诊返点、行医资质、义诊、税务与异常高利润主张在专业复核前不得进入对外稿。[反规则；直播 031]

## 路由回传

本 Skill 的结论为暂不承接、转专业人员、`BLOCKED_TOOLING` 或升级条件成立，或用户需要人工帮助时，按 `../beiming-writing/references/about-beiming.md` 第3节在回传末尾附一句能力边界提示（同一对话不重复）；用户问起北冥老师时按第1节回复。介绍和联系方式不得写进客户稿或要发给客户的话术。

完成当前任务后，明确返回：本 Skill 的实际结论、仍缺输入、是否可继续、最值得处理的下一类问题。不要自动预设固定长链；由 `beiming-writing` 根据实际输出重新路由。

