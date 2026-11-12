# 北冥商业计划书｜前台专业术语与标题功能契约

## 1. 适用范围

本契约适用于全部 `business_plan`，解决后台商业建模字段被原样写入客户目录，以及为压缩章节临时创造抽象栏目名的问题。它与 `business-plan-project-identity-contract.md` 并行生效：身份契约负责把产品和交易判断正确，本契约负责把判断翻译成客户可见的专业标题。

## 2. 2026-08-24 老师反馈校准

来源为用户提供的北冥老师反馈视频 `775494753dbc13b4602dbd61378e7981.mp4`，SHA-256 为 `9bbc580d7c915687752dedfa1ee0789f16f7304be3504dba2a03e10992587aec`。音轨低电平，但画面与多轮短区间转写一致确认：

1. “项目定位与购买对象”中的“购买对象”不专业，应按内容改为项目定位、应用对象或应用场景；
2. “核心方案与交付结构”中的“交付结构”命名不成立，相同内容应按产品功能或产品说明组织；
3. 全部客户资料应先形成项目本身的说明，再进入采购、收费和验收论证。

新反馈使此前同案内容、语言、决策和发布 PASS 失效；修订后按当前 `feedback_revision` 全文复核。

## 3. 后台字段与前台标题严格隔离

下列名称是后台工件或字段，只用于分析、复核和绑定，不得原样成为封面、目录、一级/二级/三级标题或项目概述标签：

- 《客户购买对象卡》、`customer_buying_object`；
- `payer`、`buyer_job`、`purchased_deliverable`；
- 《资料角色图》、`source_role_map`；
- `external_product_identity`、《后台主张台账》及同类工作台字段。

后台判断必须按段落功能翻译：

| 后台问题 | 客户前台的专业表达 |
|---|---|
| 项目是什么 | 项目概述、项目定位、项目基本情况 |
| 服务谁 | 应用对象、服务对象、目标客户 |
| 在哪里使用 | 应用场景、业务场景、使用场景 |
| 产品提供什么 | 产品功能、产品说明、产品与服务内容、解决方案 |
| 为客户创造什么结果 | 核心价值、客户价值、建设目标、项目价值 |
| 谁采购、合同怎样组织 | 采购主体、采购机制、合同范围、收费模式；放在商业模式或市场进入章节 |
| 怎样实施和验收 | 交付组织、交付流程、实施流程、验收机制；放在实施或生产交付章节 |

“谁付款、买什么、怎样验收”仍是后台必答题，但不能直接编译成项目概述标题。

## 4. 第一章默认功能顺序

无强制模板或老师/用户明确目录时，商业计划书第一章优先按以下功能组织，可合并但不得串位：

`项目基本情况 → 项目定位 → 应用对象与应用场景 → 产品功能与服务内容 → 客户价值与建设目标`

允许根据项目事实使用“服务对象”“目标客户”“业务场景”“核心价值”等等价专业标题。采购任务、合同范围、收费方式和买方经济性进入市场、商业模式或市场进入章节，不提前占据项目概述。

标题优先级为：

1. 当前强制模板；
2. 用户或老师最新明确标题；
3. 同文种、同用途已认可参考中的行业通用标题；
4. 客户资料的原生专业术语；
5. 在上述专业本体范围内、能准确概括正文功能的自拟标题。

“不得照抄参考内容”不禁止迁移“项目定位、应用场景、产品功能”等行业通用栏目名。改写已认可的通用标题时必须记录理由。强制模板或用户/老师确需使用超出专业本体清单的特殊标题时，必须在写作前将原文、来源SHA、功能、父章和正反用例加入当前任务批准清单并更新回归；不得在交付阶段临时写入或用例外理由放过。

## 5. `BP_FRONTSTAGE_TERMINOLOGY_FIT`

出现以下任一项即 FAIL，且不得由事实、财务、决策完整或 WPS 版式抵消：

1. 后台工件或字段原样进入客户标题；
2. 项目概述使用“购买对象”代替应用对象、服务对象或目标客户；
3. 产品功能/服务内容被临时命名为“交付结构”；
4. 无客户材料、专业规范、强制模板或认可语料支持而创造抽象复合标题；
5. 标题虽语法通顺，但专业读者无法判断本节在介绍项目、场景、产品、采购还是实施。

“合法关键词＋抽象尾巴”仍属于生造词。例如“项目定位与价值耦合引擎”不能因包含“项目定位”而通过。六类关键标题默认只能采用本契约列出的专业本体及其明确等价组合；特殊标题只有在生成前完成用户/老师确认、来源SHA登记和回归更新后才可进入批准清单。

## 6. `HEADING_CONTENT_ALIGNMENT_FIT`

每个关键标题建立《标题功能—正文锚点表》，至少登记：

- `heading`；
- `heading_function`；
- `section_role`；
- `parent_heading`；
- 大纲/Markdown阶段的 `occurrence_index`，正式DOCX阶段的唯一 `paragraph_id`；
- `body_anchor`；
- 当前正文 SHA 与候选文件 SHA。

同时输出 `chapter_role_map`，把真实一级章编号/标题映射到 `project_overview`、`market`、`product`、`value`、`business_model`、`market_entry`、`procurement`、`implementation`、`production_delivery`、`operations`、`team_governance`、`finance_funding`、`risk_control` 或 `social_value`。`section_role`必须由当前正文中的真实父章推导，不能只由写作者自报。

正式文件阶段将该表输出为 JSON：顶层至少包含 `document_type=business_plan`、`candidate_sha256`、`docx_sha256`、`feedback_revision`、`chapter_role_map`、`frontstage_heading_map` 和独立术语盲审记录；每行保留上述实例、功能、父章、锚点和来源字段。调用 `validate_master_regression_artifacts.py` 时必须同时传入 `--document-type business_plan` 与 `--business-plan-heading-map-json`。缺失、文种不一致、SHA不一致、标题漏报、父章/章节角色错位或正文锚点不存在均直接失败。

功能与位置要求：

| `heading_function` | 标题应表达 | 允许的主要章节角色 |
|---|---|---|
| `project_background` | 项目背景、建设背景、行业背景、项目缘起 | `project_overview` |
| `project_status` | 项目进展、项目现状、发展阶段、阶段成果 | `project_overview` |
| `project_positioning` | 项目定位、项目概述、项目基本情况 | `project_overview` |
| `application_scope` | 应用对象、应用场景、服务对象、目标客户、业务场景 | `project_overview`、`market` |
| `product_function` | 产品功能、产品说明、产品与服务内容、解决方案 | `project_overview`、`product` |
| `customer_value` | 核心价值、客户价值、建设目标、项目价值 | `project_overview`、`value` |
| `procurement_contract` | 采购主体、采购机制、合同范围、收费模式、商业模式 | `business_model`、`market_entry`、`procurement` |
| `delivery_execution` | 交付组织、交付流程、实施流程、验收流程、验收机制 | `implementation`、`production_delivery`、`operations` |
| `other_professional` | 其他已明确说明专业功能的二/三级标题 | 与真实父章一致；必须填写`professional_title_reason`并接受独立盲审 |

标题图谱必须覆盖全稿全部二、三级标题。正文中存在而图谱漏报时直接 FAIL。六类关键标题使用专业本体；其他专业标题记`heading_function=other_professional`并写明`professional_title_reason`，再由独立盲审逐项判断。标题采用去编号后的精确匹配，不能用双向子串匹配；同名标题每次出现分别绑定`occurrence_index/paragraph_id`，不能只登记处在正确父章的那一次。正文锚点必须位于该标题所属小节内，不能借用其他章节的同一句话。标题未出现在当前正文、真实父章与 `parent_heading/section_role` 不一致、正文锚点不存在、标题功能与实际内容不一致，或采购/交付术语进入错误章节角色时，`HEADING_CONTENT_ALIGNMENT_FIT=FAIL`。

标题正确不代表观察角度正确。项目概述中的项目定位、应用对象/场景、产品功能和客户价值，首个普通段落只负责说明项目性质、服务对象、适用范围、功能和价值；其中出现“购买、采购、订购、选购、购置、买单、买入、购入、采买、认购、承购、下单、订单、销售、售卖、出售、发售、推销、成交、合同、签约、签订、签署、协议、契约、商务条款、商业条款、收费、报价、定价、价格、售价、单价、客单价、计价、计费、服务费、费用、租金、订阅费、许可费、授权费、使用费、佣金、付款、付费、付钱、支付、缴费、交费、收款、结算、结款、回款、账期、应收、预付款、尾款、分期、订阅、续费、租赁、租用、授权许可、有偿、对价、招标、投标、中标、开票、发票、验收条款、交易方式/模式/结构”任一信号即触发`HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE`。相关交易概括必须移到第二段或商业模式/市场进入章节。可继续登记结构化`opening_semantic_anchors`（`value + category`，类别限`project_name/industry_object/service_object/application_scene/business_process/product_function`）用于增强具体性，但任何锚点都不能授权交易语言回到首段；同一`value`跨类别重复只计一次。

## 7. 独立术语盲审

正式签发前增加一轮只读盲审：复核人第一轮只看当前目录和各节首段，不读取《客户购买对象卡》《资料角色图》、章节主责表或写作者自检，回答：

1. 专业人士是否会这样命名本节；
2. 标题能否准确复述正文功能；
3. 是否存在后台字段泄漏或抽象生造词；
4. 采购和交付语言是否位于正确章节。

盲审后再与后台工件核对，不得用“与后台卡片一致”替代专业术语判断。

盲审记录至少写明复核人、复核时间、只读范围、`backstage_materials_withheld=true`、当前候选/DOCX SHA、`feedback_revision`、结论，以及独立 `review_artifact_path/review_artifact_sha256`。复核工件必须为可解析JSON，真实存在、哈希匹配且不得与候选或DOCX为同一文件；其`reviewed_heading_instances`逐项记录`paragraph_id`、标题、真实`opening_excerpt`、`detected_role`、`expected_role`和结论，并覆盖当前图谱全部实例。验证器从DOCX重新提取每个实例的真实首段，要求`opening_excerpt`是其规范化前缀，并独立计算`detected_role`；审查JSON自报角色或另写一句专业开场均不能通过。没有与当前成品绑定的独立盲审工件，只能记 `NOT_ASSESSED`，不得签发。

## 8. 永久回归夹具

- FAIL：`项目定位与购买对象`；
- FAIL：正文为功能/服务/成果概览，标题却为`核心方案与交付结构`；
- FAIL：`客户购买对象卡`、`source_role_map`等进入客户标题；
- PASS：`项目定位`、`应用对象与应用场景`、`产品功能与服务内容`；
- PASS：`采购主体与合同范围`位于商业模式/市场进入章节；
- PASS：`交付组织与验收流程`位于实施/生产交付章节，并确有责任、时序、成果和验收内容。

## 9. 成品抗绕过规则

1. Markdown 同时识别 ATX、Setext、HTML `h1–h6` 和纯编号标题；生产调用必须显式传入 `--document-type`，商业计划书专属词不得污染其他文种。
2. DOCX 同时识别 Heading 样式、样式/段落 `outlineLvl`、章标题、普通样式的多级编号标题和`numPr`自动编号，并遍历`w:sdt`内容控件、表格单元格、页眉和页脚；不得用嵌套目录、手工加粗、全角编号或普通样式绕过。
3. 封面前置短段、目录条目、图题、表题、页眉页脚和短独立标签同步扫描；正文标题改正但目录未更新、表题或页眉仍沿用旧词时同样失败。
4. 当前 DOCX 中全部二/三级标题必须逐实例进入图谱，并以`paragraph_id`、真实父章、所属小节正文锚点和当前 SHA 复核；同名标题不能合并，漏报不是例外。
5. `frontstage_heading_terminology`、`frontstage_visible_label_terminology`、`heading_content_alignment`、`document_type_binding`与`terminology_review_binding`为不可豁免硬失败，不接受通用“理由够长”例外。若强制模板确实要求特殊标题，应先把标题及真实来源登记为当前任务的明确输入并重新生成专业映射，不在签发阶段用例外清零。
6. release-state 的 `document_type`、命令行 `--document-type` 和成品可见标题/文件名三方不一致、冲突或无法识别时直接失败；不得通过漏填、错拼文种或在正文插入“实施方案”等章节词跳过商业计划书专属门。
