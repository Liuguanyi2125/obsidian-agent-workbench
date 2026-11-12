# 北冥可研｜项目选址与建设条件完整性契约

版本：`FS_SITE_SELECTION_FACTOR_COVERAGE_V1`  
适用范围：所有 `document_type=feasibility_study`。  
来源基准：发改投资规〔2023〕304号政府／企业大纲中“项目选址与要素保障—项目建设条件”；用户 2026-08-27 对清远可研第四章缺少地理位置、交通和气候的反馈。

## 一、硬门结论

`FS_SITE_SELECTION_FACTOR_COVERAGE_FIT` 是正式 Word 生成与签发前独立硬门。章节标题、目录存在、总字数、WPS 版式通过和调用方自报 `covered=true` 均不能替代本门。

本门同时回答三件事：

1. 场址及所在区域的建设条件是否逐项识别；
2. 每项事实或专业接口是否有来源并进入当前正文；
3. 每项条件是否回扣项目总平、工程、物流、运营或投资方案。

## 二、场址 Profile

| `site_factor_profile` | 适用情形 | 必须覆盖 |
|---|---|---|
| `dedicated_physical_site` | 新建、改扩建、临时／过渡性建设、园区、基地、市场、厂房、仓储及其他有明确实体场址的项目 | 全部 10 个原子要素 |
| `existing_facility_limited_intervention` | 租赁或自有既有设施，工程仅限装修、设备布置、接口调整或低负荷改造 | 区位、区域交通、场址接入、气候、公用工程与配套、施工生活公共服务 |
| `no_dedicated_site` | 纯线上、分布式服务或确无固定实体场址 | 登记项目事实依据；不得借此删除需求、建设内容和运营网络分析 |

## 三、原子要素清单

| `factor_id` | 中文检查项 | 正文至少回答 |
|---|---|---|
| `project_location_and_regional_position` | 行政地理位置与区域区位 | 位于哪里、邻接关系、服务半径或经济圈层，以及对项目功能的作用 |
| `regional_comprehensive_transport` | 区域综合交通 | 与项目物流或客流相关的公路、铁路、港口、机场、航道等区域通道；不相关方式按项目事实简化 |
| `site_access_and_internal_logistics` | 场址接入与内部交通物流 | 外部道路接入、出入口、车型、停车、装卸、客货分流和消防通行 |
| `climate_and_meteorology` | 气候气象 | 温度、降雨、湿度、风、雷暴或其他适用气象特征及其工程／运营影响 |
| `landform_and_topography` | 地形地貌与场地高程 | 地形、标高、竖向、土方和边坡等对总平及施工的影响 |
| `hydrology_flood_and_drainage` | 水文、防洪与排涝 | 水系、洪涝、汇水、场地标高、雨污分流和排水组织 |
| `geology_seismic_and_ground_conditions` | 地质、地震与地基条件 | 区域基线、勘察接口、抗震设防和基础方案响应 |
| `public_utilities_and_support` | 公用工程与配套 | 道路、水、电、气、热、消防、通信等适用系统的接入和容量响应 |
| `construction_living_public_services` | 施工、生活和公共服务依托 | 施工交通、临建、生活配套、医疗消防及公共服务依托 |
| `land_resource_environment_elements` | 土地、资源能源与环境要素 | 权属／供地、规划用途、资源能源、环境容量及项目要素保障方案 |

实体场址项目的行政区位、区域综合交通、场址接入、气候气象和公用工程默认 `applicable`，不能记为 `N/A` 或用“待勘察”替代。地形、水文、地质等专业参数尚未形成时，正文仍保留可核验的区域公开基线，并以正向项目动作承接专业测绘、勘察和设计接口。

## 四、写作前工件

建立《选址与建设条件要素覆盖表》，逐项登记：

```yaml
schema_version: FS_SITE_SELECTION_FACTOR_COVERAGE_V1
candidate_docx_sha256: ""
site_factor_profile: dedicated_physical_site | existing_facility_limited_intervention | no_dedicated_site
factors:
  - factor_id: climate_and_meteorology
    applicability: applicable | to_be_confirmed | N/A
    sources:
      - publisher: ""
        title: ""
        date_or_year: ""
        url_or_path: ""
        source_type: official_public | current_project_or_professional
        sha256: "" # 本地文件必填
    section_heading: ""
    body_anchor_text: ""
    project_response_anchor_text: ""
    basis: "" # to_be_confirmed 时必填
    responsible_party: "" # to_be_confirmed 时必填
    professional_interface: "" # to_be_confirmed 时必填
    n_a_basis: "" # N/A 时必填
```

公开区情优先使用所在地政府、统计、交通、自然资源、水务、气象及其他主管部门现行资料。客户航拍、红线图、总平图和位置截图承担场址事实，不承担区域气候、综合交通或专业地勘结论。

## 五、客户正文形态

每项使用“区域／场址事实 → 对项目的影响 → 项目方案响应”的正向结构。例如：当地汛期降雨集中，项目据此配置场地竖向、有组织排水和雨污分流。专业参数待下一阶段形成时，正文直接写项目将完成的测绘、勘察和设计动作，不写作者免责、证据缺口说明或推卸责任式否定句。

来源以简短脚注、表注或对应判断处的正式来源表达呈现；不另设“本章来源注”文本框，不把内部覆盖表、核验过程或 `factor_id` 写进客户正文。

## 六、机器放行

`validate_feasibility_hard_rules.py` 必须从当前 DOCX 和《选址与建设条件要素覆盖表》现场复核：

1. DOCX 路径与 SHA、覆盖表路径与 SHA、覆盖表内 DOCX SHA 完全一致；
2. 当前 Profile 的全部原子要素均有唯一记录；
3. 行政区位、区域交通、气候气象具有正式公开来源；
4. `body_anchor_text`、`project_response_anchor_text` 和所属章节标题真实存在于当前 DOCX 可见文字；
5. `applicable` 项有来源，`to_be_confirmed` 项有责任人与专业接口，`N/A` 有项目事实依据；
6. 调用方自报布尔值、只有章节标题、旧版 DOCX 或旧覆盖表均不能通过。

## 七、固定回归

- `SSF-NEG-1`：有 4.1／4.2／4.3 标题，4.2 只写“后续勘察”，4.3 只写场内客货分流，缺行政区位、气候和区域交通，必须 `FAIL`。
- `SSF-NEG-2`：覆盖表仅用“项目建设条件”一行标 `applicable`，没有原子要素、来源和正文锚点，必须 `FAIL`。
- `SSF-NEG-3`：载荷自报 `covered=true`，但当前 DOCX 没有对应正文，必须 `FAIL`。
- `SSF-NEG-4`：复用旧 DOCX 或旧覆盖表 SHA，必须 `FAIL`。
- `SSF-NEG-5`：选址覆盖表绑定的 DOCX 与顶层发布候选 DOCX 不一致，必须 `FAIL`。
- `SSF-NEG-6`：全部要素重复指向“项目条件总体良好／采取相应措施”等同一空泛锚点，必须 `FAIL`。
- `SSF-POS-1`：行政区位、区域交通和气候有现行官方来源，并分别回扣物流、排水防涝、抗风防雷和通风等项目方案，方可 `PASS`。
- `SSF-POS-2`：地勘或水文专业参数待形成，但正文保留公开基线、正向专业动作和工程响应，可按 `to_be_confirmed` 通过。
