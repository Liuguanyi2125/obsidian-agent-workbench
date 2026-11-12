# 北冥可研｜认可成稿语料适配契约

版本：`FS_APPROVED_CORPUS_20260823_V1`  
语料范围：24份来源文件；原稿外置、只读，不进入Skill资产。2026-10-03 用户指定的南通 BZ1 作为统一可研成稿格式锚点，单独维护于 `feasibility-universal-reference-template-profile-20261003.md`；工业内容另维护于 `feasibility-industrial-entity-template-profile-20261003.md`，两者均不计入本内容语料的事实/原文指纹统计。
分析证据：23份可研候选与1份实施方案边界样本的全文/逐页分析，WPS原生1,946页、131张联系表。

## 正常写作不依赖认可稿

认可稿和老师稿是外置的校准材料，不是每次生产的启动输入。写作者从当前项目原始资料、当期研究、真实模板和已冻结模型完成初稿；运行中没有同案认可稿时继续独立写作，不要求用户索取答案。生产使用的 Profile 是去项目化的方法，不能携带校准案例的参数、结果或长段原文。当前老师稿只用于此次修订，已接触它的同案再写只作回归。章节质量由当前项目的来源、技术方案、量价与现金关系及综合判断验收，不以像老师稿或达到其页数证明合格。

## 一、核心原则

认可成稿只控制经过证据分级的写法，不控制当前项目事实。执行`FS_APPROVED_CORPUS_FIT`时必须同时回答：

1. 当前文件是否真是可研，而非战略规划、实施方案、合作提案或主体设立短稿；
2. 当前项目属于哪个基础大纲、资产形态和项目Profile；
3. 候选样本在哪个维度可用：结构、论证、语言、表图、视觉、事实政策、财务或专业接口；
4. 该规律由几份相对独立样本支持，是否只是同一工程母稿复用；
5. 当前项目的事实、数据、政策、工程参数、财务输入和图片是否来自当前资料；
6. 是否存在原句、项目专名、样本数字或长段文本泄漏。

老师/客户认可不能让事实、财务、工程或WPS版式自动PASS。当前WPS校准为`ELIGIBLE=0`、`CONDITIONAL=12`、`EXCLUDE=12`，没有整稿视觉金标。

## 二、语料角色

| 角色 | 数量 | 允许用途 |
|---|---:|---|
| 核心项目可研 | 17 | 按维度支持结构、项目对象、论证动作和正反例 |
| 专项决策/可研外壳 | 5 | 只支持合作、主体设立、业务承接等相应决策边界与负例 |
| 非可研文种 | 2 | 战略规划和实施方案只用于文种隔离，不能降低可研门 |

FSR-004、FSR-013、FSR-016共享明显工程母稿，工程规则按一个文本家族减权，不按三份独立证据投票。

## 三、规律证据等级

| 等级 | 使用方式 |
|---|---|
| `U-HARD` | 用户明确决定，直接进入硬门，不需要样本多数支持 |
| `PROFILE-3+` | 至少3个相对独立同类案例支持，可作为条件Profile并必须经过留出盲测 |
| `SHARED-3+` | 只支持共享功能层，项目差异过大，不能形成固定目录 |
| `CANDIDATE-2` | 双样本候选，只能局部调用，等待第三样本与盲测 |
| `CANDIDATE-1` | 单样本/强锚点，必须标为条件候选，不得泛化 |
| `EXCLUDE` | 只作文种边界或负例，不进入正向支持率 |

单一样本不得升级为所有可研的固定页数、固定占比、固定表图数、固定工程参数或固定财务结果。

## 四、当前Profile支持

- `industrial_manufacturing_and_park`：`PROFILE-3+`，由FSR-002、011、016支持；仍需去除母稿污染并做新项目盲测。
- `agricultural_physical_project_shared_base`：`SHARED-3+`；农业只有共享数量逻辑和专业接口，冷链、温室、养殖、资源化、育种分别保留子Profile。
- `culture_tourism_and_heritage`、`subsidiary_establishment_business_case`：`CANDIDATE-2`。
- 既有厂房产品导入、公共服务实体生产、养老医疗、复杂专业投资、分布式能源、高速能源合作等：`CANDIDATE-1`。
- `digital_information_ai`和`renovation_exhibition_overlay`来自用户硬规则，分别记`U-HARD`并等待留出验证。
- `urban_strategy_plan`与`implementation_plan`：`EXCLUDE`，不是可研Profile。

详细对象与章节overlay见`feasibility-approved-corpus-profiles.md`。

## 五、可迁移内容

只允许迁移：

- 文种和决策动作的路由方法；
- 基础大纲之上的项目Profile和章节重心；
- `事实依据→数据分析→方案论证→财务效益→风险结论`的论证链；
- 表格、数据图、客户图片和连续公文段落的功能分工；
- 横向页、低密度、页边界和附件方向的正反页面关系；
- 明确去项目化的回归夹具和匿名指纹。

不得迁移：

- 项目名称、主体、地点、政策结论、市场数字、设备参数、工程管径/型号、能源系数、财务输入/结果、原图、证照和整段原文；
- 样本静态IRR、NPV、回收期或无法原生重算的套表；
- 高亮、红字、占位符、字体混用、表内居中、小字号、横页大空白和其他原稿缺陷；
- 同一母稿的长段工程文字。

## 六、长段照抄检测

运行时只内置匿名指纹，不内置原稿正文。候选DOCX在签发前运行`validate_feasibility_corpus_leakage.py`：

1. 正常化候选段落，排除标题、法定名称、规范名、公式和短表项；
2. 对80字以上叙述段计算全文SHA与连续12字shingle哈希；
3. 与匿名语料指纹比较；完全段落匹配或连续匹配达到30个汉字时生成候选；
4. 人工区分法定固定文本、通用技术术语与样本事实/原句；
5. 样本项目事实、专属数字或表达结构被迁入时`FS_APPROVED_CORPUS_FIT=FAIL`；
6. 当前项目独立来源恰好支持同一数值或规范名时，登记当前来源后允许，不按字符命中误杀。

指纹只用于防泄漏，不用于自动生成文字或恢复原文。

## 七、`FS_APPROVED_CORPUS_FIT`

PASS需同时满足：

```yaml
corpus_version: FS_APPROVED_CORPUS_20260823_V1
source_corpus_read_only: true
document_role_classified: true
selected_profile_id: ""
profile_support_level: U-HARD | PROFILE-3+ | SHARED-3+ | CANDIDATE-2 | CANDIDATE-1 | NOT_APPLICABLE
selected_dimensions: []
sample_fact_import_count: 0
sample_numeric_import_count: 0
sample_image_import_count: 0
exact_long_passage_match_count: 0
unresolved_near_copy_count: 0
current_project_source_binding_complete: true
independent_holdout_required: true | false
independent_holdout_status: PASS | PENDING | NOT_APPLICABLE
```

直接失败：

- 文件名含“可研”便直接使用可研Profile；
- 用战略规划/实施方案样本证明可研市场、财务或工程可N/A；
- 把单样本规则升级成所有项目固定结构；
- 复制样本项目事实、数字、图、政策结论、工程参数或长段原文；
- 只记录“参考老师成稿”，没有样本角色、维度、支持级别和当前项目来源；
- 以老师认可覆盖当前事实财务、专业接口、用户Word规则或WPS验收；
- 重大升级未执行输入隔离盲测却声称能够泛化。

## 八、留出盲测

重大升级至少覆盖政府/公共建设、企业工业和文旅/非遗或服务项目。写作端只读当前原始资料、当期公开/强制资料和新版Skill，不得读取24份老师成稿正文。候选SHA冻结后才可解盲比较；解盲只评差距，不回写同一候选。
