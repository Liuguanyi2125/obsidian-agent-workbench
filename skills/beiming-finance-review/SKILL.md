---
name: beiming-finance-review
description: |
  Use when the user needs to inspect the financial framework, formulas, assumptions, indicators, consistency, or risk boundaries in a financing plan or feasibility study, and identify what must be recalculated or reviewed by a qualified professional. 中文触发：财务测算、财务模型、核公式、投资估算、收益指标、回收期、财务复核。
---

# 北冥财务框架与专业复核

## 运行环境

本 Skill 属于北冥 Skill 组（共 11 个，须作为同级文件夹完整安装，文件夹名不改）。安装方式、Python 依赖与平台不能执行脚本时的处理见 `../beiming-writing/references/runtime-portability.md`；安装后可运行 `../beiming-writing/scripts/check_environment.py` 自检。

## 客户自带测算优先（用户决定，2026-10-25）

客户已有财务测算时，首轮建模与复核都以客户测算为准（`financial-modeling-method-contract.md` FM-31）：计算期、年份、逐年收入／成本／利润／现金流照搬客户，不插入建设年、不重算负荷、不改增长率与折旧；额外项目另列，可能重复计算的先请用户决定。复核时运行 `scripts/validate_client_projection_reconciliation.py <对账清单>`，任一行任一年差额超出容差即不放行。交客户的工作簿同样要过 `../beiming-delivery-qa/scripts/validate_client_clean_copy.py <工作簿.xlsx>`，来源层级列、“客户测算／设计假设”等说明不得留在客户版里。

## 商业报告财务优先与独立初稿（用户决定，2026-09-27）

正常生产没有同案标准答案。AI从原始资料、约束和必要研究独立完成财务、大纲与初稿，不要求客户先提供老师稿或已完成财务表。老师稿仅供明确的 Skill 校准，不将同案原文、参数或结果写入生产默认值。

三类商业报告先完整读取 [商业报告财务前置契约](../beiming-writing/references/commercial-finance-first-contract.md)，统一 `finance_initial → outline → body → delivery_qa`。资料、项目/业务定义、研究与首次建模属于财务阶段；基线是AI的输出。用 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase outline|body|delivery_qa` 核当前基线/模型版本及阶段绑定。可研保留指定模板兼容，其他文种不套可研表，也不以 `NOT_APPLICABLE` 绕过财务。成稿复核不替代初算；参数或公式变化先重算，纯文字修改核数字投影。

只读比较/内容审计按请求范围，`release_eligible=false`，不得借其生成新稿。短话术、资料登记与电话准备保持原请求范围；完整规则、证据接口和文种适配只在上述共享契约维护。

## 正式工程报告最新成文要求（2026-09-23）

可研及建设、施工、工程质量、技术整改、绿化优化等正式工程稿必须先读 [../beiming-writing/references/formal-engineering-writing-contract.md](../beiming-writing/references/formal-engineering-writing-contract.md)，采用 `writing_register=formal_engineering`。该契约统一正式工程语体、专业判断与实施深度，以及全篇黑色仿宋、正文14pt、一级16pt、二级15pt、所有表格12pt的格式。可研当前profile为 `FS_USER_FORMAT_20260923_V3`。它覆盖旧宋体、彩色文字及小字号表格要求；其他专业内容、章节与WPS证据门保持适用。图片和图表（含图内图例、标注）可以使用彩色；所有表格不设底色，表头黑字加粗，隔行不设底色（2026-10-17 无色排版版，见 [table-palette-contract.md](../beiming-writing/references/table-palette-contract.md)）；表格、页眉页脚不设底色和彩色线，版面只用黑白，全部文档文字为黑色；图表外题注和来源说明保持黑色。字数按订单，35000字不是通用下限。短微信话术、内部审计及普通商业宣传不强行套用本成稿profile。工程优化稿仍按真实文种处理，不能改名可研套目录。不得把词表零命中当作语言或客户交付通过。


本 Skill 派生自用户提供的北冥正式课程 05–42，并经晨间直播客户案例与客户最终成稿反向校准。

本 Skill 依赖下列契约。按[引用加载地图](../beiming-writing/references/loading-map.md)在对应阶段或对应门完整读取，不在执行前一次性读完；括号内为适用条件：

- `../beiming-writing/references/financial-modeling-method-contract.md`（所有财务建模与复核；计算顺序、口径、勾稽与禁止做法）
- `../beiming-writing/references/evidence-boundaries.md`
- `../beiming-writing/references/live-case-calibration.md`
- `../beiming-writing/references/final-work-calibration.md`
- `../beiming-writing/references/claim-compression-contract.md`
- `../beiming-writing/references/client-outcome-forward-contract.md`
- `../beiming-writing/references/feasibility-user-hard-rules-contract.md`（可研财务）
- `../beiming-writing/references/feasibility-financial-template-manifest.md`（可研财务）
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

## 可研指定财务模型

- 对所有可研执行`FS_FINANCIAL_TEMPLATE_FIT`，模板ID固定为`lecture_financial_model_20260822_v1`；运行`validate_feasibility_financial_template.py`。
- 指定模板公式链、表间引用、命名区域、情景联动和勾稽必须迁移；样例输入/结果必须清除。`TEMPLATE_FORMULA_LINEAGE_LOSS`、`FORMULA_LINKAGE_BREAK`、样例泄漏或未原生重算均阻断。
- 指定模板当前为第二版（`template_revision=20261015_v2`）：统一年份列、资产负债表自然平衡、敏感性逐方案重算，结构见 `financial-modeling-method-contract.md` 第六节。工作副本运行 `audit_financial_model.py --workbook 工作副本.xlsx --project-copy` 至 PASS（`--project-copy` 另查模板样例残留），把报告作为 `financial_method_audit_report` 绑定到独立复核；`validate_feasibility_finance_first.py` 会现场重跑，不通过则 `finance_ready_for_outline` 不能为 true。

## 核心任务
建立并核对三类商业报告的财务输入、公式、口径、勾稽关系和假设，明确哪些数值可继续、哪些必须重算或交专业人员复核。

## 何时使用
- 三类商业报告首次建模、续写/改稿的首轮财务基线核验：无需已有大纲、正文或财务成表；可研从指定模板开始，商业计划书/融资计划书按文种建立模型。
- 文稿已含投资、收入、成本、利润、现金流、盈亏平衡、敏感性等内容，需要 `projection_recheck`。
- 客户反馈数字不合理，或不同章节/表格口径不一致。

## 不适用与拒绝边界
- 本分支不提供审计、评估、税务、会计鉴证或投资建议，不替代持证人员签字。
- 缺部分未来输入时可以围绕盈利、回报或现金目标做目标寻解，但不得把反推参数称为历史实际或唯一正确数据。

## 最小输入
- 原始投资、资金、产能/销量/价格、收入、成本费用、税费、折旧、融资和周期假设。
- 三类报告首轮输入是原始材料与可研究/可设计参数；公式工作簿由本分支建立，客户已有财务表可作输入但不是前置。正文引用数字仅在 `projection_recheck` 阶段要求。
- 客户修改记录和适用口径。已有基线时在续核或 `projection_recheck` 中继承其路径/SHA、输入 SHA 与 `model_revision`；全新 `initial_model` 的首轮基线、基线路径/SHA和首个模型版本是本分支输出，不是开始测算的前置输入。

## 决策规则
- 先核输入和口径，再核公式和结果；表格看似完整不代表计算成立。[推断；来源 33–41]
- 同一指标在正文、表格和结论中必须一致；总额与分项、年度与累计、含税与不含税要明确。[推断]
- 课程案例中的公式、比例和结果先视为[可见材料]，精确使用必须回原页/音频与计算表复核。
- 若调整一个基础假设，检查所有联动结果；静态复制的表格不能冒充联动模型。[观察]
- AI可解释和检查简单关系，复杂模型必须由可追溯公式表或专业人员确认。[观察]/[推断]
- 每一行精确结果必须能从交付物中可见的输入、公式和舍入规则逐行反向复算；未交付或未绑定版本的“隐藏底表”不算可重现。
- 同一组“压力/基准/目标”名称如果在月度、年度或不同业务模型中复用，必须分配模型 ID，分别绑定输入表和结果表，并给出桥接关系。
- 用户问“能不能达标／平衡／覆盖本息”时，第一句先给当前模型的结论（是或否）和差额，再说原因和可调的参数；不先绕到补问（2026-11-03，反馈 03-8）。
- 想向客户补问某项已有部分数据的事实前，先用已有资料跑不利情景（如不计这部分收入、按低负荷）；不利情景下推荐结论不变的，不问客户，把它作为情景假设写进模型和正文；结论会变的才问（2026-11-03，反馈 09-08）。
- 按 `client-outcome-forward-contract.md` 支持客户结果：后台形成基准/推荐/压力情景，推荐情景可在合理假设下主动证明盈利和实施价值；财务复核不以“数据尚未全部确认”为由只输出停止项。

## 标准操作流程
1. 三类报告先设 `financial_stage=initial_model`，在本财务阶段内部完成资料读取、订单识别、业务定义、方案比较及必要研究/沟通，按文种建立工作副本（可研保留指定模板）；已有旧稿也先核当前模型。建立财务输入字典：名称、值、定义、单位、期间、含税口径、主体/资产归属、情景、来源、确认人和版本。
2. 为项目数量链登记父项、子项、运算符、单位、期间和主体，先闭合输入与概念口径，再列公式和表间勾稽。
3. 为每套模型分配模型 ID，把所有输入表与结果表绑定；同名情景跨月度/年度或跨业务模型时建桥接表，不共用隐藏参数。
4. 后台先用确认输入形成基准，再反求达到客户盈利/回报目标的推荐条件，最后给压力情景；客户正文优先呈现合理推荐情景，反推参数明确为预测或目标，不冒充历史实际。
5. 按 `financial-modeling-method-contract.md` 的计算顺序和 FM 规则建模；可研工作副本运行 `audit_financial_model.py --workbook`，商业计划书/融资计划书编制数据映射表 `BEIMING_FIN_SERIES_MAP_V1`（指明利润、现金流、融资、借款等逐年数据所在单元格），先用 `--workbook 模型.xlsx --series-map 映射表.json` 自查，再作为 `financial_method_audit_map` 绑定到独立复核；`validate_commercial_finance_first.py` 会按映射读取缓存并当场重算。检查器报出的缺陷先修复，不以文字说明豁免。
6. 从结果表反向逐行复算所有精确数值：输入值、公式、单位/期间和舍入规则必须在当前交付物可见；压力、中间年、基准和目标行均不得只抽样一行代替。
7. 对 IRR、NPV、回收期登记折现率、初始投资、现金流时点、预测期、终值、税口径和项目/股东视角，并由显示现金流独立重算。
8. 分开核对预算余额、融资缺口和可自由支配现金：已签未付仍是待付现金，不能作融资缺口减项；已支付金额与由其形成的资产不能重复扣减；可自由支配现金还要扣受限资金、待付款、税费/退款准备、安全补货和经营安全垫。
9. 首轮没有正文时不执行正文投影核验，记录 `not_yet_applicable`，不虚报正文同源。成稿后以 `financial_stage=projection_recheck` 扫描正文与表格中的同名指标，找出不一致、符号错误、总量/新增、年度/累计、存量/流量和现金流视角混淆。
10. 输出可修正项、待客户确认项和必须专业复核项；核心链不闭合时停止唯一精确指标，不静默改关键数字。

## 最小输出契约
输出：首轮额外交付契约规定的财务基线JSON与五类真实 path/SHA 工件、原生重算及独立财务复核；运行 `validate_commercial_finance_first.py` 验证后才令 `finance_ready_for_outline=true`，移交大纲。模型结构 PASS 不足以完成首轮；可研指定模板与其他文种各自适用经济功能必须联动完整，独立复核的 `economic_function_completeness=true` 与真实经济功能报告缺一不可（具体字段及现场公式目标验证见财务优先契约）。成稿复核输出正文—附表—工作簿同源结果，不覆盖/伪填原有发布门。继续交付《财务复核表》＋《客户结果推荐情景》——输入字典、基准/推荐/压力情景、盈利/回报目标寻解、资金与实施动作、公式复算、差异和专业复核项。

## 质量检查
- 每个关键数字是否有来源、单位、期间和口径；政策性参数（税率、城建税所在地档次、资本金比例、利率、折旧年限）是否登记依据和基准日。
- 交给客户的每个 Excel 是否在 Excel/WPS 重算后通过 `../beiming-delivery-qa/scripts/validate_excel_delivery.py --client`（无错误值、无文字参与加减乘除、数字列无“—”文字占位、无过期缓存，设了打印区域、实线全框、有序号列）；客户版是否按 `financial-modeling-method-contract.md` FM-39 与内部完整模型分层。
- 成稿后是否运行 `scripts/validate_finance_projection.py <清单>`，正文指标、Word 财务附表的行和数与工作簿当前值一致。
- `audit_financial_model.py` 是否 PASS：资产负债表自然平衡、累计盈余资金非负、时点约定唯一、ICR/DSCR 逐年计算并取最小值、盈亏平衡与敏感性取自同一基准模型。
- 公式是否能仅用当前交付物的可见输入逐行反向复算，正文与表格是否一致。
- 预算余额、尚需筹集现金和可自由支配现金是否分开，扣减项是否互斥且无重复。
- 是否把课程演示结果误写成当前项目结论。
- 推荐情景是否能够说明项目如何盈利、如何实施并服务客户融资/审批目标；是否错误地只输出否定和停止项。

## 失败模式与升级条件
- 失败模式：用未分配利润或常数调平资产负债表；把单年净现金流为负当作资金链断裂；照搬课程或模板样例中的税率、比例和结论；只看最终利润；用 AI 口头计算代替公式表；依赖未交付的隐藏底表；已签未付误作融资缺口减项；已支付与所形成资产重复扣减；静默“算圆”；删掉异常而不解释。
- 升级条件：关键原始事实缺失且不能研究、设计或作情景闭合；当前模型不可复算；需要真实税务/审计/估值鉴证；客户关键口径持续冲突。没有客户成表本身不是升级或停止理由。

## 证据与可复制性边界
本分支只提供辅助复核；任何精确数字仍须回到原始表和专业责任人。

## 来源课次
33–36 财务知识；37–41 财务实操案例；44–47 明德老师可研财务四课（方法与勘误见 `financial-modeling-method-contract.md`）。

## 直播案例校准
- 增加“目标寻解”分类：允许把投资额、回本期、产值、税收或增长率作为约束反向测算，但必须输出实现目标所需的条件、差距和敏感性，并与基准预测分开。[推断；直播 026/028]
- 财务复核同时承担正向建模职责，不只负责否定结果。部分未来数据缺失时，优先使用客户目标、项目自身数量关系、可比行业参照和合理区间形成推荐/目标情景，反求达到盈利、回报或现金安全目标所需的运营条件；前台突出推荐情景，后台保留输入与压力测试。[CLIENT_OUTCOME]
- 任何经验单价、装修/折旧/摊销口径、税率、利润概念和增长率都先视为待验证输入，不因为出现在直播/课程中而生效。[反规则；直播 016/030]
- 增加概念口径表：收入、销售成本、毛利、期间费用、税费、净利、现金流；必须用项目的会计/税务口径重算。[推断；直播 030]
- 增加数量级、单位、期间和量纲检查；例如“单店年收入 × 门店数”必须独立重算。[反规则；直播 031]
- 建立可重算《主参数字典》，扫描主体、面积、投资、资金、产能、销量、单价、材料成本、能耗、工期和情景在摘要、正文、表格与结论中的一致性。[推断；最终成稿校准 5/28]
- 为每条项目数量链登记父项、子项、运算符、单位、期间、主体和来源；面积—产量—资金、亩均分式、设备—部件—产能等具体链由当前项目生成，不用行业模板硬套。[推断；六案例最终成稿校准 6/6]
- 概念口径必须区分总量/新增、年度/累计、存量/流量、项目/股东、税前/税后、经营/投资/融资现金流，以及资产所有权与折旧主体。[反规则；六案例最终成稿校准 5/6]
- 固定基准→目标→压力的计算顺序；IRR、NPV、回收期登记折现率、初始投资、现金流时点、预测期、终值、税口径和项目/股东视角，并由显示现金流独立复算。[反规则；六案例最终成稿校准]
- 核心数量链、资产归属、收入/成本基线或现金流表任一不闭合时，停止唯一精确指标，只交公式框架、情景范围与缺口。[反规则；六案例最终成稿校准 6/6]
- 课程演示或初算可以为便于理解使用近似值/凑整值；交付模型要标注近似口径、检查敏感性，并按任务要求决定是否替换为当期数据。[推断；直播 030]
- 交付前对所有精确结果逐行反向复算；输入、公式或舍入规则只存于未交付的隐藏底表时，该结果不放行。[反规则；七案例盲测回归]
- 融资缺口、预算未承诺余额与可自由支配现金分立建模：已签未付仍需现金支付，已支付与由其形成的资产不重复扣减，自由现金须保留经营安全垫。[反规则；七案例盲测回归]
- 税务、折旧/摊销、资本化、医疗服务与资产估值必须列为专业复核项。
- 对`document_type=feasibility_study`无条件执行`FS_FINANCIAL_TEMPLATE_FIT`：从`lecture_financial_model_20260822_v1`运行时资产建立工作副本，验证公式血缘、样例清洗、输入联动、原生重算及正文—附表—工作簿同源；使用`validate_feasibility_financial_template.py`，不得另起简化模型。[用户硬门；2026-08-22]

## 路由回传

本 Skill 的结论为暂不承接、转专业人员、`BLOCKED_TOOLING` 或升级条件成立，或用户需要人工帮助时，按 `../beiming-writing/references/about-beiming.md` 第3节在回传末尾附一句能力边界提示（同一对话不重复）；用户问起北冥老师时按第1节回复。介绍和联系方式不得写进客户稿或要发给客户的话术。

完成当前任务后，明确返回：本 Skill 的实际结论、仍缺输入、是否可继续、最值得处理的下一类问题。不要自动预设固定长链；由 `beiming-writing` 根据实际输出重新路由。

