# 北冥可研｜用户永久硬门契约

## 正式工程报告最新成文要求（2026-09-23）

可研及建设、施工、工程质量、技术整改、绿化优化等正式工程稿必须先读 [formal-engineering-writing-contract.md](formal-engineering-writing-contract.md)，采用 `writing_register=formal_engineering`。该契约统一正式工程语体、专业判断与实施深度，以及全篇黑色仿宋、正文14pt、一级16pt、二级15pt、所有表格12pt的格式。可研当前profile为 `FS_USER_FORMAT_20260923_V3`。它覆盖旧宋体、彩色文字及小字号表格要求；其他专业内容、章节与WPS证据门保持适用。字数按订单，35000字不是通用下限。短微信话术、内部审计及普通商业宣传不强行套用本成稿profile。工程优化稿仍按真实文种处理，不能改名可研套目录。不得把词表零命中当作语言或客户交付通过。


版本：`FS_USER_HARD_RULES_20260827_V7`  
适用范围：所有 `document_type=feasibility_study`，包括政府/企业可研、课程作业、预可研和投资储备材料。  
来源：用户2026-08-22至2026-08-23明确决定。样本频率不得覆盖本契约。

## 一、总门

以下十五门彼此独立。可研生成正式 DOCX 前，所有适用门必须有任务级工件；签发前必须全部为 `PASS`。项目形态只决定公用工程、实体建设章、选址建设条件和节能章的适用方式，不能删除需求、建设内容、建设方案、指定财务模板、选址适用要素、市场数据图或 WPS 验收。

1. `FS_FINANCIAL_TEMPLATE_FIT`
2. `FS_DEMAND_BUILD_SOLUTION_FIT`
3. `FS_PUBLIC_UTILITY_APPLICABILITY_FIT`
4. `FS_NARRATIVE_TABLE_FIT`
5. `FS_FINANCIAL_REPORT_PROJECTION_FIT`
6. `FS_OFFICIAL_BASE_COVERAGE_FIT`
7. `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT`
8. `FS_CONDITIONAL_APPLICABILITY_FIT`
9. `FS_IMPLEMENTATION_PLAN_SEPARATION_FIT`
10. `FS_ENTITY_CONSTRUCTION_CHAPTER_FIT`
11. `FS_ENERGY_ANALYSIS_FIT`
12. `FS_OFFICIAL_MODULE_PLACEMENT_FIT`
13. `FS_VISUAL_EVIDENCE_LAYOUT_FIT`
14. `FS_WORD_LAYOUT_TYPOGRAPHY_FIT`
15. `FS_CONTENT_DEPTH_MARKET_VISUAL_FIT`

`FS_BASIS_PRINCIPLES_FIT` is an additional first-chapter structure gate, separate from the fifteen project-shape/format/content gates above. It applies to every feasibility study and checks the current DOCX, not a task-card assertion.

### `FS_BASIS_PRINCIPLES_FIT`

The first chapter must contain a basis/principles subsection with `1.3.1 编制依据` and `1.3.2 编制原则` (or the equivalent sub-level under the template's “可行性研究编制依据” title). Basis entries use source-provided document names and document numbers; a missing number is omitted, never invented. The principles are exactly **科学性原则、合理性原则、合规性原则、可持续性原则**, each connected to the current project's data, resource allocation, compliance interfaces and long-term effects. The current DOCX SHA, basis records and four principle records must be bound in the review artifact. Missing hierarchy, generic unsupported citations, placeholder/invented document numbers, extra principle labels or template-example leakage is FAIL.

## 二、任务级固定字段

```yaml
fs_contract_version: FS_USER_HARD_RULES_20260827_V7
fs_financial_template_id: lecture_financial_model_20260822_v1
fs_financial_template_required: true
financial_report_projection_policy: body_summary_full_schedules_at_end
source_template_sha256: 9c731cb1cc829ace99eda4992d7fc77636764d857ae08e6ae1c2b88d5d598f3e
runtime_asset_sha256: 811ffd3c8fff49674263af08b896df94602f9615d043684084194dc1c66034f8
runtime_content_fingerprint_sha256: 2d19883d19024ae9ad88ad7f6d96fe2a6230a838ddb8d447d89fd52ae8ae2bfc
financial_model_mode: commercial_revenue | public_non_revenue | mixed_public_incidental_revenue
fiscal_sustainability_extension_linked: true | false

project_output_mode: revenue_generating | public_non_revenue | mixed_public_incidental_revenue
revenue_role: primary | none | incidental_supported
risk_emergency_plan: 风险管控
project_emergency_service_function: 需求与产出 | 建设方案 | 运营

construction_asset_mode: new_build_factory_or_building | new_equipment_with_utility_load | existing_facility_actual_upgrade | existing_facility_direct_use | light_asset_operation | digital_system | mixed
site_mode: new_build | owned_existing | leased_existing | no_dedicated_site | mixed
building_scope: new | renovation | none
equipment_load_profile: large_increment | ordinary_increment | none
utility_capacity_change: new | expanded | unchanged | unknown
utility_capacity_change_material: true | false
utility_scope: full_new_build | incremental_modification | existing_direct_use | no_traditional_utility

physical_product_output: true | false
land_or_factory_approval: true | false
production_line_or_process_equipment: true | false
dedicated_digital_infrastructure: true | false
major_power_or_cooling_load: true | false
third_party_cloud_only: true | false
energy_asset_profile: physical_production_or_construction | pure_information_technology | existing_facility_low_load_renovation | hybrid_or_high_load_digital
energy_presentation_mode: standalone_chapter | embedded_resource_energy_effect

demand_analysis_required: true
construction_content_required: true
construction_solution_required: true
market_data_chart_required: true
body_scope: main_body_excluding_appendices
body_measurement_metric: cjk_characters | nonspace_characters
frozen_body_min_chars: 当前项目正整数
body_threshold_basis: client_template | mandatory_format | reference_report | delivery_spec | chapter_budget
docx_path: 当前正式DOCX绝对路径
docx_sha256: 当前正式DOCX SHA-256
body_measurement_path: 当前DOCX计数工件绝对路径
body_measurement_sha256: 当前DOCX计数工件 SHA-256
effective_count_excludes_nonbody: true
chapter_budget_complete: true
industry_market_scale_researched: true
industry_market_object_matches_project: true
core_market_data_chart_mapping_required: true
market_visual_manifest_path: 当前市场图表资产清单绝对路径
market_visual_manifest_sha256: 当前市场图表资产清单 SHA-256
market_project_parameter_link_required: true
client_image_inventory_required: true
site_selection_factor_coverage_required: true
site_factor_profile: dedicated_physical_site | existing_facility_limited_intervention | no_dedicated_site
site_factor_manifest_path: 当前《选址与建设条件要素覆盖表》绝对路径
site_factor_manifest_sha256: 当前覆盖表 SHA-256

document_font_family: 仿宋
body_font_size_pt: 14
heading_1_font_size_pt: 16
heading_2_font_size_pt: 15
body_first_line_indent_chars: 2
table_paragraph_indent: 0
table_paragraph_alignment: left
figure_paragraph_indent: 0
generated_figure_min_print_text_pt: 10.5
```

上述`required=true`字段是可研派生常量，不得被历史样本、模板作者提示或项目标签改成`false`。`frozen_body_min_chars`是任务级变量，不设置通用3万字：清远项目的3万字来自客户约100页模板，只能保留在该项目规格中。

## 三、十五门

### 1. `FS_FINANCIAL_TEMPLATE_FIT`

所有可研无一例外从运行时只读资产`assets/feasibility-financial-template/讲课测算专用.xlsx`建立项目工作副本。

- 固定模板ID：`lecture_financial_model_20260822_v1`；原始SHA：`9c731cb1cc829ace99eda4992d7fc77636764d857ae08e6ae1c2b88d5d598f3e`。
- 模板公式单元格、表间引用、命名区域、情景联动、勾稽关系和检查逻辑必须迁移。当前运行时资产为第二版（`template_revision=20261015_v2`，结构见 `financial-modeling-method-contract.md` 第六节）；不得恢复第一版的已知缺陷写法，工作副本须经 `beiming-finance-review/scripts/audit_financial_model.py --workbook` 检查为 PASS。
- 样例项目名、产能、价格、成本、税率、年限、融资参数和所有样例结果必须清除或绑定当前项目独立来源。
- 项目扩展表使用公式接入核心链，登记源/目标单元格、单位、期间、税口径和勾稽检查。
- 任一输入变化必须自动传导至收入、成本、利润、税费、现金流、IRR、NPV、回收期、盈亏平衡和敏感性。
- 正式放行以WPS或Excel原生重算为准；第三方解析器只作预检。
- 所有可研首先进入 `beiming-finance-review` 的 `initial_model`，按 `feasibility-finance-first-contract.md` 完成真实模型、原生重算与独立财务复核，冻结当前基线后才大纲、正文；资料和参数研究为财务内部动作。成稿后无条件做 `projection_recheck`，保留本门正文—附表—工作簿同源硬门，不以该成稿门阻止无正文首轮，也不得无正文先填同源 true。
- 三种身份必须分字段记录：用户原始模板`source_template_sha256`、隐私清理后的只读运行时资产`runtime_asset_sha256`、仅覆盖`xl/`模型内容的`runtime_content_fingerprint_sha256`。不得把原始SHA填入运行时SHA字段，也不得用项目工作副本的新SHA覆盖模板血缘。
- 政府非经营性公共项目使用`financial_model_mode=public_non_revenue`：财政拨款属于资金来源，不虚构经营收入；收入表按零或有依据的偶发收入重算；IRR、盈亏平衡等无根或不具决策意义时保留真实结果并注明不适用理由，不强行改参得到正值；另以公式接入财政可持续性与单位公共产出成本扩展表，并与投资、年度用款、运营成本和公共产出勾稽。

直接失败：未使用指定模板；另起简化表；公式改静态值；资产负债表用常数或未分配利润调平；恢复第一版模板的已知缺陷写法；样例值泄漏；扩展表断链；外链/循环引用/公式错误/勾稽未闭合；正文、附表和工作簿不是同一模型。

错误码：`TEMPLATE_CELL_INSTRUCTION_LEAKAGE`、`TEMPLATE_SAMPLE_VALUE_LEAKAGE`、`TEMPLATE_FORMULA_LINEAGE_LOSS`、`FORMULA_LINKAGE_BREAK`。

### 2. `FS_DEMAND_BUILD_SOLUTION_FIT`

所有项目都有需求、建设内容和建设方案，三项整体不得`N/A`。建立`需求依据→产出目标→建设内容→建设方案→投资→运营/效益`闭环。

- 实体项目：场地、建筑、工艺、设备、总平、公用工程、环保消防、施工和验收。
- 租赁/存量项目：本次实际装修、设备、布置、接口、组织和验收，不把房东既有工程写成本项目新建。
- 轻资产项目：团队、渠道、供应链、服务网络、交付标准、运营系统、数字能力和验收成果。
- 数字化项目：功能模块、数据、接口、算力/网络、安全、部署、迁移、运维和验收。

只有标题、设备清单或“平台/赋能”抽象词，没有范围、资源、步骤和验收时直接失败。

### 3. `FS_PUBLIC_UTILITY_APPLICABILITY_FIT`

公用工程按建设形态判定：

- 新建厂房/楼宇/园区/基地或新增大型设备负荷：逐项认真写给排水、供配电、暖通/通风、气汽/压缩空气、通信、道路物流、消防、环保、防洪排涝、计量和备用保障等适用系统。
- 租赁既有厂房直用配套且无扩容：不单设传统公用工程，只登记既有接口事实。
- 租赁/存量项目确有扩容改造：只写本次电力、通风、消防、环保等实际改造。
- 纯轻资产运营：不写传统公用工程。
- 数字化项目新增机房、电力、制冷、消防或网络实体负荷时按实际范围写；无实体负荷时不写。

`utility_capacity_change=unknown`且`utility_capacity_change_material=true`时保持阻断，不得擅自判“不需要”；不得把“unchanged_pending_verification”等复合文字塞入枚举绕过待确认状态。`construction_asset_mode=mixed`必须读取实际组件：含新建工程按完整新建，含存量实际改造按增量改造，存量直用或轻资产/纯数字按相应事实处理，不能因`mixed`本身落入无规则状态。

### 4. `FS_NARRATIVE_TABLE_FIT`

表格是正式文本表达形式。多对象、重复字段和横向比较优先表格；背景、政策符合性、必要性、方案机理和综合结论使用连续公文段落。

默认结构为`总述段→表格→分析结论段`。风险类别/识别/影响/措施/责任、竞品、设备、投资、进度等统一字段不重复写成长段；同时禁止连续多章表格化、工作簿化和用表格掩盖缺少分析。

### 5. `FS_FINANCIAL_REPORT_PROJECTION_FIT`

正文财务章只呈现测算范围与口径、核心假设、关键结果、决策简表、敏感因素和财务结论。完整输入与测算附表集中在主要结论之后，正文以准确表号引用。

正文简表、末尾附表和Excel均由同一工作簿公式生成并绑定工作簿SHA。不得把完整套表堆在正文、用截图代替可编辑附表、手录三套数或留下过期交叉引用。

### 6. `FS_OFFICIAL_BASE_COVERAGE_FIT`

国家政府／企业大纲的适用基础功能必须逐项落位。政府投资项目至少覆盖项目概述、背景和必要性、需求分析、建设内容和规模、项目产出方案、项目选址和建设条件、要素保障分析、建设方案、运营方案、投融资与财务、影响效果、风险管控及研究结论。调用方提交的 `official_required_functions` 只能增加当期要求，不能缩减国家大纲基础集合。

产品型项目可以增设产品与服务、产能配置和市场定位；增补项不得替代基础功能。第三章负责总体需求、建设规模和产出，第五章负责实现方案；若产品在第五章详细展开，第三章只压缩回引，禁止两章完整重复。

### 7. `FS_SITE_SELECTION_FACTOR_COVERAGE_FIT`

所有可研执行 `feasibility-site-selection-factor-contract.md`。本门把官方大纲中的“项目选址与要素保障—项目建设条件”拆成可验证的原子要素，不允许用一个章节标题或一行“项目建设条件已覆盖”抵消。

- 明确实体场址：逐项覆盖行政地理位置与区域区位、区域综合交通、场址接入与内部物流、气候气象、地形地貌、水文防洪排涝、地质地震、公用工程与配套、施工生活公共服务、土地资源能源环境要素。
- 既有设施有限改造：至少覆盖区位、区域交通、场址接入、气候、公用工程及施工生活公共服务；其余要素按实际工程范围登记。
- 无专用场址：登记项目事实依据，不机械编写传统场址内容。
- 行政区位、区域综合交通和气候气象是实体场址项目的公开基线，必须主动查找所在地政府及主管部门现行资料；专业测绘、地勘或水文参数待形成时，保留公开基线并写明正向专业动作和工程响应。
- 建立《选址与建设条件要素覆盖表》，逐项绑定 `factor_id/applicability/source/section_heading/body_anchor_text/project_response_anchor_text`。正式阶段同时绑定当前 DOCX 路径／SHA 与覆盖表路径／SHA。
- 发布门直接解析当前 DOCX 可见文字并核对正文锚点。目录、标题、总字数、WPS 视觉 PASS、自报布尔值或旧版本工件均不能替代本门。

直接失败：缺行政地理位置、气候气象或区域综合交通；4.1／4.2／4.3 标题存在但正文只写后续勘察或场内交通；适用项无来源、无正文锚点或无项目方案响应；覆盖表与当前 DOCX SHA 不一致。

### 8. `FS_CONDITIONAL_APPLICABILITY_FIT`

农用地转用、占补平衡、永久基本农田、用海用岛、围填海、征收补偿、矿产压覆和生态红线等只在项目实际触发时展开。

- `applicable`：写位置/规模、现状、审批、补偿或补划、责任和时点。
- `N/A`：内部保留依据；客户正文通常省略，受理表式要求时简写“不涉及”。
- `to_be_confirmed`：内部保留待确认；正文可用一句非承诺式合规概述，不得写成确定不涉及或已落实。

真实涉及却删除，或普通项目把全部条件句堆进正文，均失败。

### 9. `FS_IMPLEMENTATION_PLAN_SEPARATION_FIT`

建设方案章的施工组织只管施工阶段：招采合同、现场、质量、安全、成本、施工进度、监理、档案和工程验收。独立实施计划章管理场址/土地、报建报批、设计、资金、采购、施工、安装、联调、试运营、验收和全面运行准备。

两处引用唯一`master_schedule_id`。轻资产和数字化项目同样独立列团队、渠道、供应、系统开发/部署、试运行和验收。并章、漏前期/投运或出现两套工期直接失败。

### 10. `FS_ENTITY_CONSTRUCTION_CHAPTER_FIT`

实体新建生产项目建设方案标准五节：技术方案、设备方案、工程方案、智慧园区与信息系统建设、施工组织与管理方式。产品是核心时在技术方案前增补产品方案；产品不是重心时由第三章产出方案说明。

实体项目数字化属于建设方案，不独立设一级章，也不得只在运营章写应用。产品方案不能替代技术/设备/工程，第三章和第五章不得重复完整产品内容。

### 11. `FS_ENERGY_ANALYSIS_FIT`

所有可研必须说明资源能源利用，但章节形态按项目资产和负荷触发：

- 实物产品生产加工、征地建厂、新建/扩建基地、生产线/大型设备、自建机房/数据中心/算力中心、UPS/制冷/备用电源等任一触发：单列完整“节能分析”章。
- 纯软件、普通AI应用、数字平台或第三方云服务，且无上述高负荷实体设施：不单列，在项目影响效果章分析办公、终端、云资源和系统运行用能。
- 混合项目按高要求项处理。

存量租赁低负荷装修、展陈和普通数字终端项目，若不生产实物、不涉及征地建厂或生产线、不自建机房/算力设施，也没有大型供配电或制冷负荷，固定使用`energy_asset_profile=existing_facility_low_load_renovation`，在项目影响效果章说明照明、空调、终端和第三方云等实际用能。`construction_asset_mode=mixed`、存在装修施工或叠加多个业务Profile本身，都不能自动触发独立节能章；只有上列实体/高负荷事实触发项能够改变呈现方式。

独立节能章按设备数量×功率/单耗×负荷率×运行时间或产出×单位能耗推导实物量，使用现行有来源的折标系数计算综合能耗、吨标准煤和单位强度，并与设备、公用工程、指定财务模板燃料动力成本和碳排同边界。影响效果章只回引最终总量、强度和结论，不重复完整计算。

### 12. `FS_OFFICIAL_MODULE_PLACEMENT_FIT`

风险应急预案归风险管控；绩效管理归运营；培训按对象归运营组织、安全保障或实施计划；社区合作归运营或社会影响。受理机关、行业或客户指定模板要求单独呈现这些内容时，在统一 13 章内以独立节或附件呈现，并在《指定模板—13 章交叉映射表》登记依据和回引边界，不新增一级章（受理机关目录例外下按其目录的章节呈现），也不在原主责章重复展开。

“风险应急预案”与项目本身提供的应急储备、应急指挥、应急配送等公共服务功能是两个对象。前者用`risk_emergency_plan`并归风险管控；后者用`project_emergency_service_function`，按需求与产出、建设方案和运营分别论证，不得因为名称中含“应急”而全部塞入风险章。

### 13. `FS_VISUAL_EVIDENCE_LAYOUT_FIT`

- 所有正文图文单元“上文下图”，说明与图紧邻。
- 所有可研市场分析至少一张支撑核心判断的数据图；“至少一张”只是图表存在性底线，不代表图表覆盖通过。每项用于支持市场规模、趋势、结构、区域对比、供需、竞争、价格或目标客户判断的核心量化主张，都必须在`FS_CONTENT_DEPTH_MARKET_VISUAL_FIT`中绑定同口径图表；年份、地域/范围、数值、单位、口径、CAGR、历史/预测分界和来源与正文及底表一致。
- 信息化/数字化/AI项目必配项目专属总体技术架构图；存在网络、算力、数据或部署关系时增加拓扑/部署/数据流图。
- 装修、空间改造和展陈必配平面布置图与效果图；概念图标“方案示意”。
- 客户提供的产品、企业、场地、设备、资质、专利、荣誉、平面和效果图必须建立台账，使用或记录明确排除理由。

无来源装饰图、模糊水印图、其他项目图片或“此处插图”占位均失败。

### 14. `FS_WORD_LAYOUT_TYPOGRAPHY_FIT`

可研使用`FS_USER_FORMAT_20260923_V3`专属Word/WPS标准，不继承其他文种的通用宋体标准。完整执行`feasibility-default-format-contract.md`：

- 封面、目录、标题、正文、表格、题注、页眉页脚显式黑色仿宋；正文14 pt、两端对齐、首行2字符、1.5倍行距；Heading 1/2/3分别16/15/14 pt。
- Heading 1显示“第X章 标题”、左齐当前版心并设置`pageBreakBefore=true`；所有一级章从新页页首开始。禁止连续空段、回车或Tab推页，章号由自动编号或构建器稳定生成并与目录同步。
- 目录字段固定1—2级，紧随封面；目录和页码字段必须在当前WPS版本刷新，不固定目录页数或整稿页数。
- 纵向A4页边距上27、下25、左30、右25 mm，页眉页脚距13 mm；横向财务附表上/下15、左/右25 mm，页眉页脚距8 mm。
- 所有正文表、密集管理表及财务附表统一12 pt仿宋，表头以外为黑字。所有表格左齐、八项缩进为零、1.1倍行距、表头不设底色黑字加粗（见 `table-palette-contract.md`）、首行重复、每行不跨页拆分。
- 图片段落零缩进，图框位于当前section版心和装订安全区内；图片等比例缩放或裁切，不得拉伸压扁，图题与图片同页。
- 真实宽表进入独立横向节；横节最小单元为`标题→说明→表题→表→单位/来源→直接结论`，完成后再恢复纵向。
- 自制图中文使用仿宋，按最终打印尺寸不小于10.5 pt，100%打印清晰。
- WPS从第1页到末页检查章首、空白、少行溢出、孤题/孤表头、续表表头、横表后空白、联页词组、附件方向、目录页码和字段。

当前格式载荷必须含`format_profile_id=FS_USER_FORMAT_20260923_V3`。WPS PDF先由`export_feasibility_wps_pdf.py`从当前DOCX的同SHA UUID工作副本实际导出，并形成绑定源/副本/PDF、WPS应用身份、脚本SHA与导出时间的`FS_WPS_EXPORT_RECEIPT_20260826_V1`。发布载荷必须物理绑定当前DOCX路径/SHA、受控导出回执路径/SHA、表格角色清单路径/SHA、Word版式报告路径/SHA、WPS证据路径/SHA、WPS PDF路径/SHA、页图manifest及1—N每张页图SHA、独立复核人和`feedback_revision`；发布门现场重跑当前validator，以真实PDF解析器核WPS Creator、页树、MediaBox和DOCX全文内容块，并用绑定的`pdftoppm`按144 dpi重渲染PDF，与manifest页图逐页精确比对，不能信任调用方自报字段。相同文本但不同DOCX SHA的旧PDF不得复用回执。纯图PDF只承担外观证据，字体嵌入、检索、复制和字段状态记`NOT_ASSESSED`，不得签PASS。新反馈或任一文件变化使旧结构与视觉结论同时失效。

### 15. `FS_CONTENT_DEPTH_MARKET_VISUAL_FIT`

本门同时阻断“页数看似足够但正文未展开”“市场章缺行业整体规模”“数据齐全却只做一张总览图”和“市场分析未进入项目参数”四类问题。

#### 15.1 项目级体量门槛

- 写作前冻结`body_scope=main_body_excluding_appendices`、`frozen_body_min_chars`与`body_threshold_basis`。依据只能是客户模板、受理/强制格式、用户指定参考稿、交付规格或当期章节预算。
- 体量结果不得由写作者自报。运行`measure_docx_delivery.py`，用唯一`body_start_regex`和附件前`body_end_regex`从当前DOCX重算；尾界必须与正文起点使用同一一级标题样式，并等于当前DOCX中正文起点之后出现的第一个“附录/附件/附表附图/支撑材料”类一级标题，不能选择附件末尾或任意后置标题。计数工件绑定测量脚本SHA、DOCX路径/SHA、边界命中数、首个附件标题文本和排除项；发布门重新加载当前DOCX复算并比对。
- 不设置统一3万字。某项目因100页模板、受理要求或客户约定形成的字数，只能作为该项目门槛。
- 有效正文扣除封面、目录、页眉页脚、附件、重复表格文字、重复结论、政策原文堆砌、套话、空表和占位。页数不能代替有效字符统计。
- 《章节预算表》逐章登记决策问题、最低深度、实际有效字符、表图和缺口。总字符达标但任一必需章节未展开，仍为FAIL。
- 实际有效正文低于本项目冻结门槛、存在重复凑字或门槛未冻结时，只能停留在`content_draft`。

#### 15.2 行业整体规模与市场覆盖

- 市场研究对象必须与项目实际产品、服务、公共产出和收费对象一致，完成行业整体规模、变化趋势和目标区域研究；不得用上游原料、下游终端或更大概念市场替代当前对象。
- `market_required_dimensions`按`market_analysis_profile`冻结，至少包含`industry_scale`、`trend`、`target_region`和`project_entry_or_scale_basis`；结构、供需、竞争/替代、目标客户、价格/经营参数按项目适用性进入必选清单。
- 所有适用维度必须在《市场研究覆盖矩阵》中闭合年份、地域、口径、单位、来源、可承担主张和目标章节。

#### 15.3 核心数据—图表逐项映射

- 建立《核心市场数据—图表—项目参数映射表》。每项`core_quantitative_claim`必须具有唯一ID，并登记`dimension/source/year/geography/unit/chart_id`。
- 每个`chart_id`必须真实存在，列明来源、年份、地域、单位、所支持的主张ID并完成`data_tie_out`。一张图可以支持多个同口径主张，但任何核心主张不得没有图。
- 所有市场图进入`market_visual_manifest`，逐项绑定真实图片路径和SHA；发布门重新读取图片文件。主张与图表的来源、年份覆盖、地域和单位必须同口径，不能靠非空字段自报通过。
- “已有数据表”“正文已写数字”或“已经有一张市场总览图”都不能替代图表映射。非核心明细可保留为表格，是否属于核心以其是否支撑需求、规模、价格、竞争、招商/产能或财务参数判断为准。

#### 15.4 市场—项目—财务／公共产出衔接

- 每个`decision_relevant=true`的核心市场主张必须且只能绑定一条`market_to_project_link`，写明市场主张ID、项目参数、建设或运营决策、财务/公共产出参数及计算或推导关系。
- 市场分析应据此推导建设规模、功能/产品组合、产能或招商、定价、出租率/利用率、收入或公共产出；不能停在行业介绍。
- 行业成交额、社会消费额、商户销售额和区域产值不得直接作为项目收入。项目收入按自身计租面积、销量、服务量、价格、出租率、产能利用率或客户转化率独立计算。

直接失败：契约版本不一致；门槛未冻结；把3万字写成通用要求；DOCX、计数工件或测量脚本SHA未绑定；有效正文低于当期门槛；重复凑字；必需章节未展开；缺项目实际行业整体规模；适用市场维度没有真实主张和图表；任一核心量化主张无图、图表口径不一致或图片文件/SHA未绑定；任一决策相关市场主张未进入项目参数；行业规模直接计入项目收入。

## 四、发布状态

`content_draft` 允许门状态为 `PENDING`。进入 `layout_candidate` 前，财务模板、需求建设、公用工程适用性、官方基础覆盖、选址建设条件原子覆盖、章节结构、任务级体量、市场图表映射和内容门必须闭合。进入 `final_delivery` 前，十五门、`FS_PROJECT_SHAPE_ROUTING_FIT`、`FS_NUMERICAL_SANITY_FIT`、`FS_SCOPE_MODEL_SYMMETRY_FIT`、`FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT`、`FS_FUNDING_STATUS_CAPACITY_FIT`、`FS_STAKEHOLDER_RETURN_FIT`、`FS_ENGINEERING_PROVENANCE_FIT`、`FS_APPROVED_CORPUS_FIT` 和四路独立复核必须全部 `PASS` 并绑定当前 SHA。`FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT` 对经营项目校验需求—产出—收入，对 `public_non_revenue` 项目校验需求—公共产出—成本／财政负担，禁止为通过门而虚构收入，也禁止把三个对象留空获得假 PASS。
