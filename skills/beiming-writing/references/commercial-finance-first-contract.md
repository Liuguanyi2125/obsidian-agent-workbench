# 商业文书财务前置契约

适用于 `business_plan`、`financing_plan`、`feasibility_study` 的新建、大纲、续写与改稿。唯一生产顺序为 `finance_initial → outline → body → delivery_qa`；唯一例外是用户确认客户只要大纲（见下文“大纲相关请求”），此时只放行到大纲。资料读取、订单识别、来源研究、参数设计、必要客户沟通、模型建立、情景测算、原生重算与独立财务复核都在 `finance_initial` 内部完成。

没有基线、模型、大纲或完成稿时，AI直接从原始资料启动建模。客户无需先提供本次受托编制的成品；可研究、可设计项继续完成，未知关键成本可明确作情景。存在影响结论且不能通过研究、设计或情景处理的专属事实时才追问。启动建模不等于取得大纲或正文放行；进入下一阶段必须验证真实工件。已有旧稿仍先核当前模型。

大纲相关请求按 `client-message-minimal-intake.md`“客户要求‘先看大纲’与结构稿”一节分情况处理：已委托完整报告时，客户想先看大纲仍按本顺序，大纲在首轮财务之后与测算结果一并交付；尚未签约时，是否先投入首轮测算由用户决定；用户确认客户只要大纲时，先交付大纲、本阶段不做 `finance_initial`，大纲不得写未经测算的数值结论，之后扩展为完整报告的，进入正文前必须先完成 `finance_initial` 并复核大纲（`validate_commercial_finance_first.py` 以 `delivery_scope=outline_only`、绑定的用户决定记录与大纲文件放行，只放行到大纲，退出码 3，不是财务通过）；关键数量关系因客户事实缺失或冲突无法建立时停在结构稿，并按该节话术向客户说明。

## 文种经济功能

商业计划不套可研收益指标或指定模板。必须完成 `unit_economics`（单位经济，预算服务可适配为单位服务成本）、`operating_model`（收入或预算、成本与经营测算）、`cash_flow_and_funding`（现金流、资金需求与资金来源）、`scenario_sensitivity`（基准与压力假设及其影响）。预算型项目和新业务可以亏损或暂无收入；不得为过门强造正利润、收入、估值或退出回报。

融资计划必须完成 `funding_uses`（融资额与用途）、`cash_runway`（现金消耗、资金缺口与续航）、`milestone_funding`（资金与里程碑的阶段关系）、`scenario_sensitivity`。输入明确登记是否包含股权和债务：有股权时核 `equity_terms`（股权金额、份额及适用交易条件，估值仅在交易需要且有依据时使用）；有债务时核 `debt_service`（借款、偿付与债务风险）。无股权或无借款可以将对应组记为 `not_applicable`，但须独立审阅适用性并说明依据；不能免除现金、用途、续航和里程碑。

可研继续执行 [feasibility-finance-first-contract.md](feasibility-finance-first-contract.md) 的指定模板和全部旧硬门。统一入口委派 `validate_feasibility_finance_first.py`，兼容旧工作流及基线 schema/policy，不删除经济职责组、原生缓存、独立复核、事件、角色或现有正文投影硬门。禁止把 BP 或融资计划交给旧 FS 检查器得到 `NOT_APPLICABLE` 后作为放行。

经济功能不是表名、公式数量、主现金流存在或缓存完整的同义词。独立审阅者必须根据来源职责、具体公式目标、输出结果与适用性实际判断；检查器核物理证据和绑定，不能自动证明经济语义正确。

## 共用身份与基线

BP/融资工作流使用：

```json
{
  "schema": "COMMERCIAL_FINANCE_FIRST_WORKFLOW_20260927_V1",
  "workflow_policy": "COMMERCIAL_FINANCE_FIRST_20260927_V1",
  "document_type": "business_plan",
  "financial_stage": "initial_model",
  "financial_baseline_path": "/绝对路径/baseline.json",
  "financial_baseline_sha256": "现场计算的SHA256",
  "model_revision": 1,
  "finance_ready_for_outline": true,
  "current_inputs": {"path": "/绝对路径/inputs.json", "sha256": "现场计算的SHA256"},
  "events": []
}
```

示例字段说明不构成 PASS 工件。新 BP/融资基线 `schema=COMMERCIAL_FINANCIAL_BASELINE_20260927_V1`，登记同一 `document_type`、`financial_stage=initial_model`、正整数 `model_revision`、非空 `model_author` 和带时区且不在未来的 `frozen_at`。五类工件都用 `{path,sha256}` 引用真实文件，路径为绝对路径，现场逐个重算 SHA，并且五类路径及字节身份互不复用：

1. `workbook`：当前 `.xlsx`/`.xlsm` 模型，实际公式链有合法原生缓存；不存在缺缓存、非有限数字或 Excel 错误。
2. `inputs`：结构化参数和来源证据，须与 `current_inputs` 同路径同 SHA。
3. `results`：当前模型实际缓存结果，至少基准 `base` 与压力 `downside` 情景。
4. `native_recalculation`：依据真实 WPS/Excel 操作签发的原生回执及观察证据。
5. `independent_financial_review`：不同于模型作者的实际独立复核及附属经济功能报告。

`financial_stage=projection_recheck` 用于成稿后数字、正文、附表和模型同源复核；它不能替代首轮 `initial_model`，统一阶段入口不以该值签发新的初算资格。首轮禁止在没有正文时填 `body_appendix_workbook_same_model=true`。

## BP/融资工件内容接口

`inputs` JSON 使用 `schema=COMMERCIAL_FINANCIAL_INPUTS_20260927_V1`、`artifact_role=financial_inputs`、同一 `document_type`、`financing_structure={equity:boolean,debt:boolean}`。`sources` 是非空数组，每项含唯一非空 `id`、具体 `locator`、`basis=client_fact|researched|design_assumption`、`artifact={path,sha256}`。设计假设必须落盘注明依据和边界；来源文件不能是输入字典自身。`parameters` 是非空数组，每项含唯一 `name`、有限数字 `value`、非空 `definition`、`unit`、`period`、`tax_basis`、`entity`、`scenario` 和非空 `source_ids`（对应真实来源 id），并用非空 `targets=[{sheet,cell}]` 绑定模型参数单元格；单个单元格可用 `target={sheet,cell}` 简写，同时存在时全部核验。检查器现场逐一比较 value 与当前工作簿实际输入值或合法公式缓存，防止参数已改而模型仍旧。value/unit 使用进入模型后的量纲；来源原值到模型值的单位、税费、周期换算可另列参数或说明，不要求所有行业假设使用相同量纲。是否确实参与经济职责、换算是否合理仍由独立复核判断。把大纲/正文改名或仅填输入标签不能通过。

`results` JSON 使用 `schema=COMMERCIAL_FINANCIAL_RESULTS_20260927_V1`、`artifact_role=financial_results`、同一 `document_type` 和整数 `model_revision`，绑定 `workbook_sha256`、`inputs_sha256`。`scenarios` 每项含唯一 `kind=base|recommended|downside`、非空 `assumptions`、非空 `metrics`；至少含 `base` 与 `downside`。每个 metric 含非空 `name`、`unit`、`period`、有限数字 `value`、`target={sheet,cell}`。检查器现场核 target 为实际公式、value 与该公式缓存一致；负数和零不是失败理由。情景是否代表真实风险仍由独立复核判断，不能把两个标签当压力测试完成。

`native_recalculation` JSON 至少含 `status=PASS`、`engine=WPS|Excel`、当前 `workbook_sha256`、当前 `cache_signature_sha256`、整数 `formula_error_count=0`、`evidence_origin=native_application_observation`、非空 `observer`、`observed_actions`（含 `open`、`recalculate`、`save`）、真实操作时间 `observed_at` 和非空 `observation_artifacts=[{path,sha256}]`。观察时间不得晚于冻结时间。必须根据实际原生操作及保存版本签发，禁止脚本从缓存检查结果自动编造原生 PASS。检查器可以核证据引用、缓存与 SHA，无法独自证明 UI 操作或观察内容真实发生。

`independent_financial_review` JSON 至少含 `status=PASS`、`independent=true`、非空 `reviewer`（与 `model_author` 不同）、同一 `document_type`、整数 `model_revision`、`financial_stage=initial_model`、当前 `workbook_sha256`、`inputs_sha256`、`results_sha256`、非空 `review_judgement`、`reviewed_at`、`economic_function_completion_report={path,sha256}`。复核时间位于原生观察与冻结之间。`checks` 的 `input_sources`、`units_period_tax`、`entity_boundary`、`formula_results`、`assumption_reasonableness`、`scenario_cashflow`、`economic_function_completeness` 全部为 true；声明来自实际复核，不能转录作者自检。

附属经济功能报告绑定同一文种、整数版本和三个工件 SHA，含 `status=PASS`、`independent=true`、不同于作者的 `reviewer`、整数 `missing_required_functions_count=0`、`all_source_economic_roles_reviewed=true`、`source_role_reviews={来源id:非空职责判断}`。`functions` 以本文文种功能键登记：每组含 `applicability_reviewed=true`、非空 `economic_judgement`；适用组含 `status=implemented|industry_adapted`、非空 `source_economic_duties` 字符串数组、非空 `source_ids`、非空 `targets=[{sheet,cell}]`。每个 target 必须是当前工作簿实际公式且出现在 results 中。行业适配加非空 `adaptation_reason`；仅非适用股权/债务组可用 `status=not_applicable`，加非空 `applicability_reason`。经济语义判断必须独立进行，不能用公式存在替代实际职责审阅。

## 事件、失效与只读边界

每个完成事件含 `phase`、`completed_at`、`artifact={path,sha256}`、当前 `financial_baseline_sha256`。事件从 `finance_initial` 开始，无重复、不跳阶段、时间单调且不早于财务冻结。首事件 artifact 为当前 baseline；`outline`/`body` 还含 `artifact_role=outline|body`，角色与阶段一致。其路径/SHA 不得复用基线、财务工件、来源或原生观察证据，彼此不得复用；工作簿不能充当文稿，即使更换扩展名。章节和正文完整性继续由原内容门核验。

进入大纲须有首轮财务事件；进入正文须再有当前大纲事件；进入交付 QA 须再有当前正文事件。参数、来源、税费、主体边界、投资、工期、融资、数量/价格/成本或公式发生变化时，旧 `finance_ready_for_outline=false`，下游基线绑定失效。以增加后的 `model_revision` 重新建模、原生重算、独立复核并冻结新运行；保留历史记录，不能只改文稿数字。现场 SHA/current_inputs 和输出缓存绑定保证旧证据不能照搬。

纯比较、内容审计和历史只读核验允许无新基线，只完成请求范围。`--mode compare|content_audit` 要求显式 `read_only=true`（或 `historical_read_only=true`）且 `new_artifacts_requested=false`，返回 `READ_ONLY_AUDIT_ONLY`。该状态的 `finance_ready_for_outline`、`stage_entry_eligible`、`release_eligible` 均为 false；它只限定模式，不宣称审计内容已经通过。任何续写、改稿或新文件生成都回到生产门。

## 命令与验证范围

```sh
python3 skills/beiming-finance-review/scripts/validate_commercial_finance_first.py --payload /绝对路径/workflow.json --target-phase outline
python3 skills/beiming-finance-review/scripts/validate_commercial_finance_first.py --workflow /绝对路径/workflow.json --target-phase body
python3 skills/beiming-finance-review/scripts/validate_commercial_finance_first.py --payload /绝对路径/audit.json --mode compare
python3 skills/beiming-finance-review/scripts/validate_commercial_finance_first.py --inspect-workbook /绝对路径/model.xlsx
python3 skills/beiming-finance-review/scripts/validate_commercial_finance_first.py --self-test
python3 -m unittest discover -s skills/beiming-finance-review/scripts -p test_validate_commercial_finance_first.py -v
```

需包含 openpyxl 的 Python 环境；本机 `/opt/homebrew/bin/python3` 已安装 openpyxl 与 pypdf，Codex bundled Python 亦可。API 为 `assess(payload, target_phase='outline', audit_mode=None, historical=False)`。FS 既接受旧 schema/policy，也接受统一外层 schema/policy（转译至旧入口，仍使用旧 FS baseline schema）；统一外层须显式 `financial_stage=initial_model`，旧外层缺省字段仍兼容，但若声明了 financial_stage 也不能用 projection_recheck 冒充初算。PASS 只证明绑定证据与阶段入口；所有路径返回 `release_eligible=false`，财务辅助复核不冒称专业鉴证、客户批准或最终交付。

脚本只读，`--inspect-workbook` 只输出缓存事实，不生成模型、基线、原生回执或独立 PASS。测试文件中的人工缓存、原生观察和独立回执均明确为临时 synthetic fixture，只证明正反结构与失效规则，不是本项目财务实测结果。
