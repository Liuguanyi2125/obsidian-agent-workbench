# 可研财务测算优先契约

用户于 2026-09-27 明确：“财务测算是所有步骤最前面，先财务再大纲再正文，记住了。”本契约控制可研的生产、续写与改稿顺序，优先于旧课程顺序、完整交付链、单步路由和“文稿已有数字才复核”的触发条件；本文件是可研适配器；用户随后将财务前置扩展到商业计划书和融资计划书，三类报告的共同规则见 [commercial-finance-first-contract.md](commercial-finance-first-contract.md)。既有可研 schema、指定模板和全部经济功能门保留兼容，不能用本文件的非可研 NOT_APPLICABLE 绕过统一入口。

## 唯一外层顺序

`finance_initial → outline → body → delivery_qa`。资料读取、订单字段识别、模板工作副本、数量/价格/成本研究、方案参数设计、必要客户沟通、基准/推荐/压力情景、公式复算、原生重算和独立财务复核，均为 `finance_initial` 内部动作，不在财务之前另列资料或订单阶段。研究先于写作、市场支撑财务的旧规则继续有效；它们不要求先写市场正文或先冻结大纲。

- 无大纲、无正文或无项目财务表的新项目：直接进入 `finance_initial`，从指定模板建立模型，不要求客户先做作者受托编制的成果。
- 已有旧稿或旧大纲：本次续写/改稿也先核验当前模型及来源，形成本次运行的首轮财务基线；已有文件不豁免财务前置。
- 用户直接要可研大纲：首轮财务完成后才冻结大纲。例外：用户确认客户只要大纲（交付物仅为大纲）时，按 `commercial-finance-first-contract.md` 的只交大纲例外先交大纲，`validate_feasibility_finance_first.py` 以 `delivery_scope=outline_only` 放行到大纲（退出码 3）；扩展为完整可研时，进入正文前必须先完成 `finance_initial` 并复核大纲。直接要正文：首轮财务和大纲都完成后才写作。
- 财务阶段的可研究或可设计项由作者继续完成；仅对改变模型且无法合理研究、设计或作情景的专属事实追问。未闭合的关键冲突不能靠假定唯一精确结果放行。
- 纯资料整理/历史只读审计可以只完成请求范围，但不能因此宣称大纲、正文或新稿具备放行资格。

## 固定字段与首轮完成证据

冻结 `workflow_policy=FS_FINANCE_FIRST_20260927_V1`、`financial_stage=initial_model|projection_recheck`、`financial_baseline_path`、`financial_baseline_sha256`、`model_revision` 和 `finance_ready_for_outline`。首轮必须用 `financial_stage=initial_model`；成稿投影复核用 `projection_recheck`。

首轮财务基线 JSON 使用 `schema=FS_FINANCIAL_BASELINE_20260927_V1`，登记 `financial_stage=initial_model`、`model_revision`、`model_author`、`frozen_at` 和五类真实工件（均含绝对 `path` 与现场复算的 `sha256`）：

1. `workbook`：指定模板项目工作副本，保留公式链并清除样例。结构验证器现场重跑，不以旧报告或自报 PASS 替代。
2. `inputs`：当前参数字典/来源/单位/期间/税与主体边界，和工作流 `current_inputs` 绑定同一路径与 SHA。
3. `results`：本次模型的基准、推荐、压力情景、现金流和指标结果。
4. `native_recalculation`：真实 WPS/Excel 原生重算证据 JSON，须有 `status=PASS`、`engine=WPS|Excel`、`workbook_sha256`、`cache_signature_sha256`、`formula_error_count=0`。验证器现场读取 XLSX 全部公式缓存，拒绝缺缓存、非法缓存或错误；`t=n` 必须为有限数字（允许科学计数），`t=b` 仅为 0/1，`t=str` 允许有空 `v`、但缺 `v` 失败，Excel 错误值即使标成字符串仍失败；合法日期和共享字符串按其 OOXML 类型校验；该结构验算不能证明软件操作实际发生，仍须责任人根据真实操作证据签发回执，禁止脚本伪造原生 PASS。
5. `independent_financial_review`：独立财务复核 JSON，须有 `status=PASS`、`independent=true`、`reviewer`（不同于 `model_author`）、`financial_stage=initial_model`，并绑定 `workbook_sha256`、`inputs_sha256`、`results_sha256`；`checks` 中 `input_sources`、`units_period_tax`、`entity_boundary`、`formula_results`、`assumption_reasonableness`、`template_sample_clean`、`scenario_cashflow`、`economic_function_completeness` 全部为 `true`。复核 JSON 还须绑定 `financial_method_audit_report={path,sha256}`：`audit_financial_model.py --workbook` 对当前工作簿的检查报告，须 `status=PASS`、`mode=workbook`、`workbook_sha256` 等于当前工作簿。验证器会现场重跑检查器，缺报告、报告不属于当前工作簿或现场重跑不通过，都不能令 `finance_ready_for_outline=true`（方法规则见 `financial-modeling-method-contract.md`）。记录人须实际独立复核，不能只转录建模者自检；此为财务辅助复核，不冒称专业鉴证或客户批准。

## 首轮经济功能完成标准（本轮真实缺项回归）

指定模板的经济职责与行业适用性必须在首轮财务内完成，不能因表名齐全、总公式数量达标、主现金流正确或已取得原生缓存而跳过成本性态、盈亏平衡、单因素敏感性、税前指标、动态回收及权益/利息回报指标。多因素联合压力不自动替代单因素敏感；多产品餐饮可把单一产品产量改为有依据的收费营业额/收入负荷率，必须明确分类假设和适用范围，不把预算负荷称为实际产能利用率或法定公司 ROE。

独立财务 review 必须通过 `economic_function_completion_report={path,sha256}` 引用现场复核的独立经济功能报告。报告至少登记 `status=PASS`、`independent=true`、不同于模型作者的 `reviewer`、当前 `workbook_sha256`、`model_revision`、整数 `missing_required_functions_count=0`、`all_source_economic_roles_reviewed=true` 和 `industry_adaptations_reviewed=true`。`functions` 按固定键 `cost_nature`、`break_even`、`single_factor_sensitivity`、`pretax_irr_npv`、`discounted_payback`、`investment_and_project_funding_profitability`、`interest_coverage` 逐组登记 `status=implemented|industry_adapted`、非空 `source_economic_duties`、实际公式目标 `targets=[{sheet,cell}]`；行业适配还需 `adaptation_reason`。检查器现场打开当前工作簿核目标为真实公式，拒绝旧 SHA、静态标签、缺项、作者自签及缺少实际目标；专业语义完整性仍由独立审阅者实际逐职责复核，禁止把存在公式当作功能正确的充分证明。

经济报告是独立 review 的附属物理证据，和原五类基线工件一同纳入不可复用为大纲/正文的集合；不提前要求已存在正文。真实授信、实际公司出资能力、专业产能验证以及未提供的旧业务反事实资料仍按它们的实际证据状态分开，不以函数联动替代这些事实。历史基本模型可只读复核，但新增函数后的运行须重新冻结当前模型；不得给旧基线补写虚假完整性 PASS。

本契约的检查器是 `beiming-finance-review/scripts/validate_feasibility_finance_first.py`。`--inspect-workbook` 只输出缓存事实；不自动生成原生回执、独立复核或 PASS 基线。仅模板结构 PASS、口头“财务已完成”、缺失工件、自报 SHA 或无独立复核，都不能令 `finance_ready_for_outline=true`。

首轮不要求已存在正文，也不要求 `body_appendix_workbook_same_model=true`。现有 `FS_FINANCIAL_TEMPLATE_FIT` 的正文—附表—工作簿同源硬门原样保留于成稿投影/签发阶段，不得在无正文时提前填 true。

## 工作流载荷与入口验证

工作流 JSON 采用 `schema=FS_FINANCE_FIRST_WORKFLOW_20260927_V1`，包含上述政策、`document_type`、当前基线 path/SHA、当前 `model_revision`、`finance_ready_for_outline=true`、`current_inputs={path,sha256}` 和 `events`。每个事件含 `phase`、`completed_at`、`artifact={path,sha256}`、`financial_baseline_sha256`；`outline` 和 `body` 还必须显式登记 `artifact_role=outline|body`，值须与事件 phase 一致。首事件必须为 `finance_initial`，其 artifact 必须就是当前基线文件；`outline` 和 `body` 的工件分别为本次冻结/审核的大纲与正文，均须绑定同一当前基线；工件的真实路径与 SHA 均不得复用财务基线或五类财务工件，也不得彼此相同。XLSX/其他工作簿不能充当大纲或正文，改扩展名也不得绕过。此门只验角色/物理身份与阶段绑定，章节和正文内容完整性仍由原独立内容门检查，不以字数或声明代替。

进入大纲前运行 `--target-phase outline`，至少有已验证的 `finance_initial`；进入正文前运行 `--target-phase body`，还需当前大纲事件；进入交付 QA 前运行 `--target-phase delivery_qa`，还需当前正文事件。事件时间须单调且不早于财务冻结时间；历史旧文件只能作本次重新核验的输入，不能倒填生产记录。验证结果仅表示本阶段可进入，不是正式交付 PASS。

```sh
python3 /Users/fangyuan/Documents/New\ project/skills/beiming-finance-review/scripts/validate_feasibility_finance_first.py --payload /绝对路径/工作流.json --target-phase outline
python3 /Users/fangyuan/Documents/New\ project/skills/beiming-finance-review/scripts/validate_feasibility_finance_first.py --self-test
```

## 重算回流与成稿复核

`finance_repeat` 是重算/复核动作，不是把初算推迟到末尾的替代阶段。输入、税费、投资、工期、融资、数量/价格/成本或模型公式变化时，立即将旧 `finance_ready_for_outline=false`，废止下游大纲、正文和 QA 的当前基线绑定。以 `financial_stage=initial_model` 重建并验证新基线，保留旧运行作历史，开启新的 `finance_initial → outline → body → delivery_qa` 运行；必要资料补充仍在财务内部。

正文形成后以 `financial_stage=projection_recheck` 执行 `finance_repeat`，核正文数字、附表、图表和当前工作簿同源；不修改模型输入时保留首轮基线身份。该检查失败或发现输入变更，回流首轮，不在末尾首次建模。交付 QA 继续执行原有财务发布门和全部语言、内容、版式及 WPS 门。

## 历史审计边界

`--historical-read-only` 只对载荷显式 `historical_read_only=true` 且 `new_artifacts_requested=false` 的历史文件返回 `HISTORICAL_AUDIT_ONLY`，不产生 `finance_ready_for_outline` 或新稿放行。任何续写、改稿、生成新 DOCX/PDF 均须执行新门。此次修复不改变旧门的历史审计语义，也不重写历史报告或财务原件。
