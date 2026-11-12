# 北冥 Skill 组｜引用加载地图

本文件规定各契约**什么时候读**。各 SKILL.md 中笼统列出的“完整读取”“必须读取”“无条件读取”清单，按本表的阶段执行：到达该阶段或执行该门时读取全文，不在路由前一次性载入全部契约。契约内容本身不因本表改变。

**本表不推迟以下两类读取**：

- 契约自身规定的读取时机。`master-regression-contract.md` 规定“任何北冥任务开始前必须完整读取”，因此它属于 P0，任何北冥任务一开始就读。
- Skill 启动步骤中逐项点名的契约，在该 Skill 启动时读取。例如 `beiming-client-liaison` 启动第 1 步点名的四份契约。

## 加载规则

1. **按阶段读全文**：进入某阶段或执行某门时，完整读取该行列出的文件；未到阶段的文件不预读。例外：`client-liaison-question-profiles.md` 按客户对接 Skill 启动第 4 步，只读匹配的 Profile。
2. **不重复读**：同一会话已完整读取、且此后未修改的文件，不必重读。
3. **压缩后重读**：会话发生上下文压缩/摘要后，放行任何门之前重新读取该门对应契约；不得凭摘要记忆声明 PASS。
4. **读取可核**：报告生产各门的工作记录登记 `contracts_read`（本门实际读取的契约文件名），未登记的门不得记 PASS。客户对接 packet 的字段以 `validate_client_liaison.py` 的 schema 为准，本条不向 packet 新增字段。
5. **脚本门不可替代**：门规定的校验脚本无法运行（缺依赖、缺文件、报错）时，状态记 `BLOCKED_TOOLING` 并说明原因；不得以人工判断代替脚本 PASS。依赖：Python 3 + `openpyxl`、`pypdf`、`python-docx`，poppler（`pdftoppm`），可研签发另需 WPS。
6. **冲突优先级**：用户在当前任务中的最新明确决定 > 契约文件全文 > SKILL.md 中的摘要。SKILL.md 摘要与契约不一致时以契约为准，并在任务结束时报告该不一致。本表只决定读取时机，不得被用来跳过 Skill 启动步骤或契约自身要求的读取。

## 阶段 × 文件

表中路径均相对 `beiming-writing/references/`；以 `beiming-` 开头的路径相对 skills 根目录。体量为约数。

### P0 路由与红线（任何请求）

| 文件 | 体量 | 用途 |
|---|---|---|
| `evidence-boundaries.md` | 9K | 共同证据与安全边界、红线预检 |
| `master-regression-contract.md` | 41K | 永久历史问题总回归；契约自身要求任何北冥任务开始前完整读取，并建立任务级《历史问题回归清单》 |
| `client-message-minimal-intake.md` | 5K | 仅当用户只要微信话术/简短补问 |
| `bid-technical-proposal-contract.md` | 9K | 仅当请求是投标文件技术部分的撰写或改写 |

路由本身只需上述文件和 `beiming-writing/SKILL.md`。

### P1 `finance_initial`（三类商业报告的首阶段，含订单字段冻结）

| 文件 | 体量 | 适用 |
|---|---|---|
| `commercial-finance-first-contract.md` | 12K | 三类报告 |
| `mode-contracts.md` | 64K | 三类报告；冻结 `document_type`、`decision_mode` 等订单字段 |
| `client-outcome-forward-contract.md` | 5K | 竞赛、合作、融资及申请立项/增资/审批 |
| `business-plan-project-identity-contract.md` | 13K | 商业计划书 |
| `feasibility-finance-first-contract.md` | 10K | 可研 |
| `feasibility-financial-template-manifest.md` | 2K | 可研 |
| `feasibility-nantong-standard-template-profile-20261024.md` + 同名 JSON + `../assets/feasibility-templates/` 南通原件 | 10K | 可研（2026-10-24 北冥老师指定的标准模板；写大纲前必读并打开原件，登记 `template_profile_id`） |
| `feasibility-teacher-approved-practical-depth-profile-20261005.md` + 同名 JSON | 14K | 可研（冻结 `report_mode`） |
| `feasibility-report-decision-boundary-contract.md` | 5K | 可研 |
| `feasibility-special-bond-profile.md` | 5K | 可研，资金来源含地方政府专项债券，或用户、专家提到专项债、收益与融资平衡、覆盖倍数时 |
| `debt-financing-plan-profile.md` | 6K | 融资计划书，融资方式为银行贷款、流动资金贷款、采购融资、授信或其他债权时 |

### P2 `outline`（大纲与写作计划）

| 文件 | 体量 | 适用 |
|---|---|---|
| `chapter-boundary-contract.md` | 5K | 全部 |
| `claim-compression-contract.md` | 10K | 全部 |
| `project-language-system.md` | 21K | 全部 |
| `market-analysis-contract.md` | 10K | 全部 |
| `frontstage-completeness-contract.md` | 18K | 全部 |
| `business-plan-frontstage-terminology-contract.md` | 13K | 商业计划书 |
| `feasibility-standard-outline-universal-contract.md` | 6K | 可研 |
| `feasibility-basis-principles-contract.md` | 4K | 可研 |
| `feasibility-universal-reference-template-profile-20261003.md` + 同名 JSON | 14K | 可研 |
| `feasibility-outline-profiles.md` | 31K | 可研 |
| `feasibility-outline-source-manifest.md` | 5K | 可研 |
| `feasibility-template-pack-catalog-20260819.md` | 5K | 可研 |
| `feasibility-site-selection-factor-contract.md` | 7K | 可研 |
| `feasibility-section-template-pack-20261007.md` + 同名 JSON | 12K | 可研 |
| `teacher-feasibility-course-contract.md` | 3K | 可研 |
| `government-front-matter-contract.md` | 1K | 可研 |
| `feasibility-teacher-feedback-general-requirements.md` | 10K | 可研 |
| `teacher-feedback-feasibility-20260818.md` | 4K | 可研 |
| `feasibility-approved-corpus-contract.md` | 7K | 可研 |
| `feasibility-approved-corpus-profiles.md` | 25K | 可研 |
| `feasibility-industrial-entity-template-profile-20261003.md` + 同名 JSON | 15K | 可研，命中工厂/生产基地/园区/生产线/大型设备时 |
| `project-proposal-template-profile-20261003.md` + 同名 JSON | 8K | 项目建议书 |

### P3 `body`（正文写作）

| 文件 | 体量 | 适用 |
|---|---|---|
| `client-final-voice.md` | 30K | 全部 |
| `live-case-calibration.md` | 13K | 全部 |
| `final-work-calibration.md` | 28K | 全部 |
| `patterns.md` | 9K | 全部 |
| `advantage-amplification-overlay.md` | 7K | 设定了 `advantage_target` 时 |
| `formal-engineering-writing-contract.md` | 23K | 可研及建设、施工、工程质量、技术整改等正式工程稿 |
| `feasibility-user-hard-rules-contract.md` | 28K | 可研 |
| `feasibility-reference-format-contract.md` | 10K | 可研 |

### P4 正式文件（`layout_candidate`）

| 文件 | 体量 | 适用 |
|---|---|---|
| `feasibility-default-format-contract.md` | 11K | 可研 |
| `feasibility-wps-native-contract.md` | 12K | 可研 |
| `beiming-delivery-qa/references/word-layout-standard.md` | 7K | 全部 Word 交付 |
| `beiming-delivery-qa/references/feasibility-word-wps-standard.md` | 11K | 可研 |
| `beiming-delivery-qa/references/feasibility-user-format-profile-20260923.json` | 8K | 可研 |
| `beiming-delivery-qa/references/formal-engineering-format-20260923.json` | 3K | 正式工程稿 |

### P5 `delivery_qa`

| 文件 | 体量 | 适用 |
|---|---|---|
| `master-regression-contract.md` | 41K | 全部（P0 已读且未压缩可不重读；签发前扫描《历史问题关闭表》） |
| `user-feedback-regression-contract.md` | 29K | 全部 |
| `formal-engineering-review-contract.md` | 5K | 正式工程稿 |
| `beiming-delivery-qa/references/feasibility-positive-argumentation-review.md` | 5K | 可研 |

### 非三类报告文种（2026-11-03；不走 `finance_initial`，接单确认文种后读取）

| 触发 | 文件 | 读取时机 |
|---|---|---|
| 活动、营销、运营、策划、工作方案，工程专项优化方案，咨询说明稿（`document_type=implementation_plan`） | `plan-document-contract.md`（10K） | 接单确认文种后、出大纲前；工程专项另按 P3/P4 读 `formal-engineering-writing-contract.md` |
| 按受理机关申报指南编写的申报书、资金申请书、试点申报材料 | `application-form-contract.md`（4K） | 接单确认文种后、动笔前 |
| 土地复垦方案 | `land-reclamation-profile.md`（7K） | 接单确认文种后、首轮资料清单前 |

### 随时触发

| 触发 | 文件 |
|---|---|
| 客户电话、会议、录音/转写、会后确认 | 启动时：`master-regression-contract.md`（P0 已读可不重读）、`evidence-boundaries.md`、`mode-contracts.md`、`client-liaison-contract.md`；需要项目型问题时：`client-liaison-question-profiles.md` 中匹配的 Profile |
| 用户只要微信话术、简短补问或经派单人转达 | `client-message-minimal-intake.md`（P0），并按 `beiming-client-liaison` 或当前 Skill 的短消息路由执行 |
| 用户在任务中给出新反馈 | `user-feedback-regression-contract.md` |
| 用户要发给客户、项目方或第三方填写的 Word 资料清单、问卷、调查表或申请表 | `client-fillable-form-contract.md`（4K） |
| 用户要按已有报告出同项目的分县、分址、分主体版本 | `plan-document-contract.md` 第 10 节（全部文种适用） |
| 用户提供标准答案并要求对照、修订 Skill | `business-plan-external-optimized-calibration-20261008.md`（商业计划书）或当前文种的校准契约 |
| Skill 校准、盲测或声称泛化能力 | `input-only-validation-protocol.md` |

### 只在需要时查阅（不要求读全文）

`source-map.md`（课次来源）、`case-library.md`（案例）、`glossary.md`（术语）、`cheatsheet.md`（速查）、`feasibility-government-general-2023-user-copy-full.md`、`feasibility-practical-working-template-full.md`（大纲原文提取）、`feasibility-approved-corpus-fingerprints.json`（仅由脚本读取）。
