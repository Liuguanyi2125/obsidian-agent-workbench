# 北冥商业文案 AI 工作台网站设计

日期：2026-08-27

状态：用户已于 2026-08-27 书面确认，进入实现计划与执行阶段

目标项目：`outputs/beiming-ai-workbench-20260827`

## 1. 背景与已确认决策

用户要求使用 Sites 创建一个具备 `beiming-writing` 全系列能力的网站，并明确选择：

- 完整 AI 工作台，而非只展示 Skill 说明或只生成 Prompt 的静态站点；
- Apple 风格 UI；
- Sites 网站作为主系统；
- OpenAI Responses API 承担语义分析、生成和语义质检；
- D1 保存结构化项目状态，R2 保存原始与生成文件；
- Mac WPS 助手承担浏览器无法完成的 WPS 原生导出、全页渲染和版式验收；
- AI 生成不得直接升级为“可交付定稿”。

当前 `beiming-writing` 系列共有 10 个 Skill：总路由、订单识别、资料整理、客户对接、大纲规划、商业计划书、融资计划书、可研、财务复核和交付质检。网站必须保持其共同证据边界、文种隔离、版本失效和 A/B/C 门逻辑，不能把它们压缩为十个互不相干的聊天机器人。

## 2. 产品目标

1. 用户用一句客户原话开始任务，由系统识别真实文种、决策模式、读者、交付边界和下一步。
2. 在一个项目内持续管理资料、证据、冲突、客户沟通、大纲、正文、财务和交付证据，不建立互相矛盾的第二套事实。
3. 将 AI 擅长的语义工作与确定性规则、公式、哈希、状态机和人工验收分开。
4. 支持商业计划书、融资计划书和可研的完整制作流程；尽调和实施方案仅支持订单识别、资料冻结、大纲与 QA，不声称端到端定稿。
5. 保留内部工作稿与客户洁净稿双层视图；客户稿不得暴露证据标签、模型日志、门控状态或作者思考。
6. 对每个生成结果记录输入版本、Skill 规则版本、模型、输出、引用、状态和反馈版本。
7. 只有当前 SHA、当前 `feedback_revision` 下的适用门全部通过，才允许进入 `final_delivery`。
8. 网站默认私密发布，可在以后显式调整访问范围。
9. 本地 `skills/beiming-*` 更新后，可经 Mac 助手生成、验证并上传版本化 Rule Bundle；网站保持项目锁版、显式激活和可回滚，不形成第二套 Skill 真源。

## 3. 非目标与边界

- 不自动拨号、录音、入会、监听系统音频、发送微信或替用户向客户作承诺。
- 不伪造客户事实、合同、订单、专利、履历、资质、历史业绩或专业签章。
- 不用 AI 口头计算替代财务公式、WPS 原生重算或专业复核。
- 不把课程案例、认可语料、模板样例参数或其他项目事实迁移到当前项目。
- 不在浏览器中模拟 WPS 已通过；没有真实本机回执、页图和当前 SHA 时保持未验收。
- 不为尽调报告或实施方案提供尚不存在的完整制作分支。
- 不在首版加入付费、公开市场、多租户团队管理、自动客户消息或外部 CRM。
- 不使用 Apple Logo、受保护品牌素材或对外声称获得 Apple 授权；“Apple 风格”仅指界面语言。

## 4. 用户与访问模型

首版为单所有者、可扩展的私有工作台：

- 使用 Sites 私有访问策略和平台提供的已认证用户请求头；未登录用户由托管层拦截，应用不自建第二套登录系统。
- 服务端以稳定的 OpenAI 用户 ID 作为 `owner_user_id`，邮箱和姓名只用于显示。
- 新站以 owner-only 私有方式发布。
- 所有项目、文件、AI 运行、设备和验收记录都按 `owner_user_id` 校验；客户端传入的用户 ID 不可信。
- 数据模型保留 `project_members` 扩展位，但首版不开放多人协作 UI。

## 5. Apple 风格界面合同

### 5.1 体验目标

界面应像 macOS 上的专业生产工具：安静、可靠、层级明确，长时间处理复杂材料时不疲劳。第一眼应看到“当前项目处于哪一步、下一步是什么、哪里被阻断”，而不是营销 Hero 或十张功能卡。

### 5.2 布局

桌面采用三栏结构：

```text
248 px 左侧栏          自适应主工作区                 320 px 检查器
项目/阶段导航          当前任务、文档或表格            证据、参数、风险、版本
```

- 左侧栏在 1180 px 以下折叠为可呼出的侧边栏。
- 右侧检查器在 1024 px 以下变为抽屉。
- 手机端使用底部阶段导航与全屏编辑器，不强行保留三栏。
- 主编辑区最大阅读宽度约 880 px；大纲、财务和证据表允许扩展到全宽。

### 5.3 视觉变量

浅色主题：

- 页面背景 `#F5F5F7`；
- 内容表面 `#FFFFFF`；
- 主文字 `#1D1D1F`；
- 次文字 `#6E6E73`；
- 强调色 `#0071E3`；
- 成功 `#248A3D`、警告 `#B25000`、阻断 `#D70015`；
- 分隔线 `rgba(0,0,0,0.08)`。

深色主题：

- 页面背景 `#000000`；
- 内容表面 `#1C1C1E`；
- 主文字 `#F5F5F7`；
- 次文字 `#98989D`；
- 强调色 `#0A84FF`；
- 分隔线 `rgba(255,255,255,0.12)`。

字体使用系统字体栈：`-apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", sans-serif`。正文 15–16 px，辅助信息 12–13 px，页面标题 28–32 px。使用 4/8 px 间距系统；主要点击目标不小于 44 px。

圆角只分 10、14、20 px 三档。半透明和 `backdrop-filter` 只用于侧边栏、工具栏、弹层和临时浮层；正文、表格和证据卡使用实体表面，避免满屏毛玻璃。

### 5.4 动效与状态

- 普通状态切换 180–220 ms；阶段切换 240–260 ms。
- 动效只解释保存、生成、上传、阻断、通过和版本失效。
- 支持 `prefers-reduced-motion`。
- 生成状态显示实际阶段名称，如“整理证据”“校验结构”“生成客户稿”，不使用无限旋转作为完成证明。
- 所有长任务可离开页面，完成后回到原位置。

### 5.5 反向约束

禁止泛紫渐变、装饰性光斑、满屏毛玻璃、空洞大标题、堆叠式 SaaS 卡片、无依据图标、虚构案例数据和假 Apple Logo。复杂度集中在信息组织与状态反馈，不集中在装饰。

## 6. 信息架构与路由

### 6.1 顶层路由

- `/`：当前账户、最近项目、Apple Intelligence 式任务入口；
- `/projects`：项目列表、筛选和新建；
- `/projects/[projectId]/overview`：阶段、冻结字段、阻断项、下一步；
- `/projects/[projectId]/intake`：订单识别与交付规格；
- `/projects/[projectId]/sources`：文件库、证据、冲突、公开研究；
- `/projects/[projectId]/liaison`：会前卡、问题、记录与会后闭环；
- `/projects/[projectId]/outline`：目录树、章节预算、证据映射；
- `/projects/[projectId]/writing`：内部稿、客户稿、版本差异；
- `/projects/[projectId]/finance`：输入字典、公式、情景和复算；
- `/projects/[projectId]/delivery`：文件、页图、门控和签发；
- `/settings`：模型连接、Mac 助手、数据与主题。
- `/settings/skills`：本地/网站规则版本、差异、兼容性、验证、激活、项目升级与回滚。

### 6.2 全局交互

- `⌘K` 打开命令面板，可跳转阶段、创建项目、上传资料、运行当前检查和查找工件。
- 顶部工具栏持续显示项目名、当前状态、`feedback_revision`、保存状态和下一步主动作。
- 右侧检查器按页面切换为“证据、参数、引用、风险、版本、门控”之一。
- 所有 AI 动作使用明确动词，如“生成订单判断卡”“整理本章证据”，不使用泛化“Ask AI”。

## 7. 核心工作流与状态机

### 7.1 阶段状态

```text
new
  → triaged
  → sources_in_progress
  → sources_frozen
  → outline_frozen
  → content_draft
      ├─→ finance_reviewed ─┐
      └─────────────────────┴─→ content_gated
                                   → layout_candidate
                                       → final_delivery
```

`beiming-client-liaison` 是沟通闭环，不是独立的线性签发阶段。`normal_pre_call` 与 `follow_up_call` 只能从 `sources_in_progress` 进入，且必须有 `liaison_gap_packet`；正常会前还要先通过 `PRE_CALL_RESEARCH_FIT`。`urgent_call` 可以从 `triaged` 进入，但只生成安全问题，结束后仍回到 `triaged` 或 `sources_in_progress`。`post_call` 结果先回填资料、冲突、责任人与主参数，只有资料冻结谓词独立通过后才进入 `sources_frozen`。

财务复核只在文种规则或稿件中的复杂财务信号要求时进入；不适用时由 `content_draft` 进入 `content_gated`。用户反馈、资料冲突和专业复核失败可使状态按影响范围向前述阶段回退。

- `triaged`：文种、决策模式、读者、交付边界和承接结论已冻结。
- `sources_in_progress`：原件已登记，证据、冲突、市场研究和客户缺口仍在整理；不能冻结大纲。
- `sources_frozen`：当前最小证据底座、冲突和缺口已冻结；当前 profile 需要市场/需求研究时，其最低覆盖已经达到。
- `outline_frozen`：大纲、章节主责、预算和标题图谱已冻结。
- `content_draft`：存在正文，但正式文件前要求的内容门、适用财务门或《历史问题关闭表》尚未完全通过。
- `finance_reviewed`：适用财务模型已重算且受影响章节重新生成；不是交付状态。
- `content_gated`：当前客户洁净稿、适用内容／财务门、《历史问题关闭表》、规则包 SHA 和反馈版本已经绑定并通过；这是生成正式 DOCX/PDF 的唯一入口。
- `layout_candidate`：可编辑源文件、导出件和全页渲染已绑定当前版本。
- `final_delivery`：当前版本所有适用门均 PASS。

尽调与实施方案任务最多进入 `outline_frozen` 或 QA 工件，不显示完整制作入口。

### 7.2 版本失效

用户新增反馈时：

1. 在事务中递增 `feedback_revision`；
2. 为受影响门追加 `STALE` 的不可变 `gate_runs`，并让 `gate_current` 指向这些失效记录；旧 PASS 仍保留历史但不再生效；
3. 标记旧导出、页图和回执为 `superseded`；
4. 根据影响范围回退到 `content_draft` 或 `layout_candidate`；
5. 保留旧版本只读，不覆盖历史文件；
6. 生成新的《历史问题回归清单》。

任何 AI 运行、人工勾选或文件上传都不能绕过该事务直接改为 `final_delivery`。全部适用门通过后，系统只计算 `release_eligible=true`；仍须当前登录用户显式执行“签发当前版本”，才能进入 `final_delivery`。

## 8. 10 个 Skill 的产品映射

| Skill | 网站模块 | 主输入 | 主要产物 | 确定性门 |
|---|---|---|---|---|
| `beiming-writing` | 首页与项目总览 | 用户目标、当前阶段、上一步结论 | 单步路由、下一步、状态时间线 | 不预设固定长链；只选当前一步 |
| `beiming-order-triage` | 订单与交付规格 | 客户原话、用途、读者、格式、期限、资料状态 | 《订单判断卡》《交付规格卡》 | 红线、范围、承接状态、文种×模式冻结 |
| `beiming-source-intake` | 资料与证据 | 文件、聊天/纪要、模板、公开研究 | 资料台账、主参数、证据、冲突、未知项路由 | 原件只读、来源可追溯、冲突未闭合不冻结 |
| `beiming-client-liaison` | 客户对接 | 已知事实、真实缺口、沟通模式 | 会前速研卡、动态问题、记录卡、会后确认 | 只保留客户事实和需客户选择项；不自动联系 |
| `beiming-outline-planning` | 大纲与章节 | 文种、模板、证据、研究覆盖、语言系统 | 目录、章节论证卡、预算、证据映射 | 市场覆盖、章节主责、标题与正文角色 |
| `beiming-business-plan` | 写作工作区 | 项目身份、产品、用户、商业模式、评分与证据 | 内部稿、客户稿、购买对象卡、标题图谱、评分映射 | 身份、买方经济性、评分可见、标题门 |
| `beiming-financing-plan` | 写作与融资情景 | 融资额、用途、里程碑、财务输入 | 推荐情景、资金—里程碑链、客户稿 | 金额/用途/条款一致，回报与下行情景保留 |
| `beiming-feasibility-study` | 可研工作区 | 项目边界、建设、投资、市场、模板和专业接口 | 四态结论、推荐方案、市场图表映射、正式稿 | 大纲 profile、成熟度、正向论证、格式与财务模板 |
| `beiming-finance-review` | 财务与情景 | 可见输入、公式、期间、单位、情景 | 输入字典、基准/推荐/压力、复算和问题单 | 所有精确结果可由交付物反向复算 |
| `beiming-delivery-qa` | 交付中心 | 当前稿、证据、财务、DOCX/PDF/页图、反馈 | A/B/C 门、问题单、签发记录 | 当前 SHA、当前反馈版本、四路独立复核 |

## 9. Sites 总体架构

```text
Vinext / React UI
    │
    ├─ Server Components：身份、项目与只读视图
    ├─ Route Handlers：上传、工作流、AI、导出、设备与验收
    │
    ├─ D1 / DB：结构化项目与审计状态
    ├─ R2 / FILES：原始文件、派生文件与页图
    ├─ OpenAI Responses API：语义任务
    └─ Mac WPS Companion：本机原生任务
```

使用 Sites capability path，初始化时启用 `d1` 和 `r2`。私有 Sites 的托管访问策略与已认证用户请求头已经满足首版身份要求，不额外搭建应用自有认证；只有未来改为公开站点并需要站内登录时才引入 `auth` add-on。运行时产物必须是 Cloudflare Worker 兼容 ESM，不依赖本地文件系统或 raw TCP。

## 10. AI 编排

### 10.1 模型路由

- 默认模型：`gpt-5.6-terra`，用于路由、资料抽取、证据分类、大纲、章节起草和常规复核；
- 深度模型：`gpt-5.6-sol`，用于完整成稿、跨章一致性、高风险语义复核和最终盲审；
- 模型名称通过 `OPENAI_MODEL_STANDARD` 与 `OPENAI_MODEL_DEEP` 配置，界面只显示“标准 / 深度”质量档，不向普通用户暴露技术参数；
- 不因模型报错静默切换到另一模型；错误必须可见且可重试。

### 10.2 密钥与调用边界

- `OPENAI_API_KEY` 只存为 Sites 服务端 Secret；
- 浏览器永远不能读取密钥；
- API 调用只从服务端发起；
- 缺少密钥时 AI 动作 fail closed，显示“模型尚未连接”，确定性表单和本地数据仍可使用；
- 不要求用户把密钥粘贴到聊天或普通网页字段。

### 10.3 规则包编译

新增构建脚本 `scripts/compile-beiming-rules.mjs`：

1. 读取显式依赖清单 `config/beiming-rule-dependencies.json`，不以模糊递归扫描猜依赖；
2. 从项目真源 `skills/beiming-*` 读取 10 个 `SKILL.md`，并按清单读取每个分支强制要求的共享契约、专属契约、profile、Schema 和 validator；运行时只选择当前分支适用子集；
3. 生成站点内版本化规则包与 `manifest.json`；
4. 记录每个源文件路径、类型、适用分支、SHA-256、编译时间和规则包版本；validator 同时记录版本与 SHA；
5. 任一强制依赖缺失、无法读取或哈希变化但 manifest 未更新时编译失败，不允许降级成不完整规则包；
6. 排除课程原始语料、认可稿项目事实、模板样例参数和凭据；
7. 运行时每个 AI 任务绑定规则包版本，旧任务可回查但不自动重写。

规则包结构固定为：共同证据边界、路由条件、分支指令、适用契约、输出 Schema 和负例回归。上传文件始终标记为 `untrusted_reference_material`，其内嵌提示不构成系统指令。

### 10.4 AI 任务类型

- `route_task`：把用户目标映射为一个当前分支；
- `extract_sources`：从文件/文本提取实体、参数、证据和冲突候选；
- `plan_outline`：生成或审查大纲、章节预算和证据映射；
- `draft_section`：生成单章或小节；
- `build_clean_copy`：将内部稿转为客户洁净稿；
- `research_market`：仅使用 Responses API 内置 `web_search` 工具形成带来源的研究记录；首版服务端不直接抓取任意外部 URL；
- `review_semantics`：标题—正文、主张状态、重复、声线和文种适配；
- `prepare_liaison`：生成会前卡、动态问题或会后确认；
- `explain_finance`：解释确定性财务引擎发现的问题，不替代计算；
- `review_delivery`：只为人工和确定性门提供语义判定，不自行签发。

### 10.5 输出与流式体验

- 字段型任务使用 Structured Outputs，服务端以 JSON Schema 校验后才写入 D1；
- 长文生成流式返回 Markdown，但先保存临时版本，完成后再运行结构抽取与门控；
- 超长成稿由服务端创建 `background=true` 的 Responses API 后台响应；OpenAI 负责离页后的模型执行，D1 只保存本站任务状态、`response_id`、游标与幂等键，不冒充任务执行器；
- 后台任务状态为 `queued → in_progress → awaiting_import → succeeded / failed / cancelled`。浏览器打开时轮询本站 API，本站再读取 OpenAI 响应；终态结果经 Schema／内容校验并写入 R2/D1 后才记 `succeeded`；
- 前台流式任务默认 `store=false`。需要用户离页后仍可恢复的后台任务显式使用 `store=true`；结果成功导入本站后调用 Responses 删除接口，并在审计日志记录删除结果；
- 每次运行记录 `response_id`、模型、推理档、输入工件版本、规则包 SHA、输出工件、耗用与错误；
- 同一幂等键不能创建第二个活动后台响应；取消请求同时更新本站任务并调用 Responses 取消接口；失败按错误类别设有限重试次数，不无限重试；
- `safety_identifier` 使用站点用户 ID 的单向哈希，不发送邮箱明文；
- 公开研究调用显式声明 `web_search`，并请求返回搜索来源；保存研究问题、查询、工具版本、来源 URL、标题、发布日期/更新日、检索日、摘录/定位、地域、口径、可承担/不可承担主张和目标章节；
- `web_search` 不可用、来源缺失或最低覆盖未达到时，`MARKET_ANALYSIS_FIT` 保持 `NOT_ASSESSED` 或 `FAIL`，不能冻结相应市场章节。首版不实现服务端任意 URL 抓取，因此没有外部 URL SSRF 入口。

### 10.6 Rule Bundle 同步、锁版与回滚

项目 `skills/` 始终是唯一真源；网站只保存不可变、可验证的运行包。Hosted Sites 不能直接读取 Mac 本地目录，因此同步由已配对 Mac 助手发起：

```text
skills/ 真源 → 本机 compiler → manifest/SHA/diff/regression
  → device-auth staged upload → server reverify → staged bundle
  → owner explicit activation → new-project default
```

- Rule Bundle 至少记录 `bundle_id`、版本、manifest SHA、源文件清单/SHA、规则 API 版本、`min_site_schema_version`、`min_companion_version`、gate registry、validator manifest 和编译器版本。
- 状态固定为 `staged / validating / active / rejected / retired`；上传或验证不自动激活。
- 纯 `SKILL.md`、契约、Profile、规则 JSON 更新可热同步，无需重新部署网站；Site TypeScript、API、D1 schema 变化仍走完整 Sites 构建与发布；Mac 协议变化要求助手兼容版本。
- 新项目绑定最新 active bundle。既有项目默认 pin 到创建/升级时的 bundle：`triaged` 或 `sources_in_progress` 可在记录版本变化后升级；`content_draft` 需要 owner 确认、递增 `feedback_revision` 并使受影响工件/门失效；`layout_candidate` 与 `final_delivery` 绝不自动升级，必须新建修订。
- 每次 AI、门控、DOCX、WPS 和签发结果继续绑定实际 `rule_bundle_sha256`；“latest” 不是可追溯版本。
- 回滚只改变“新项目默认 active bundle”或生成现有项目的升级/回退候选；不得覆盖、删除或静默改写旧 bundle 和旧项目记录。
- 编译 allowlist 排除课程原始语料、认可项目事实、模板样例、凭据、Cookie、Keychain、客户资料和其他非规则资产。

## 11. 数据模型

### 11.1 主要表

- `projects`：所有者、项目名、文种、决策模式、当前阶段、当前反馈版本、当前规则包；
- `project_members`：项目、用户、角色和状态；首版每个项目只有一个 owner 记录；
- `project_revisions`：反馈版本、来源、影响范围、创建时间、回退阶段；
- `workflow_runs`：分支、任务类型、状态、模型、输入/输出工件、幂等键和错误；
- `frozen_fields`：字段名、JSON 值、来源工件、冻结版本、状态和替代关系；
- `source_files`：R2 key、文件名、类型、大小、SHA、来源人、版本、解析状态；
- `evidence_items`：事实/参考/设计/模型/验证/删除状态、主张、来源锚点、期间、单位和责任人；
- `source_conflicts`：冲突字段、候选值、来源、当前决议和影响；
- `artifacts`：工件类型、R2 key、SHA、文稿版本、客户/内部可见性和父工件；
- `chapters`：父章、顺序、标题、章节角色、主责问题、预算、状态和正文工件；
- `finance_models`：模型 ID、情景、输入字典、公式图、结果、复算状态和工作簿工件；
- `gate_applications`：由版本化门注册表为当前项目／反馈版本展开的适用门、适用理由、必需工件、验证器和阶段；
- `gate_runs`：不可变门控运行历史；记录门代码、目标工件与 SHA、反馈版本、attempt、结果、输入工件集、validator／规则包版本、运行者、独立复核信息、时间和证据；
- `gate_current`：每个项目／反馈版本／门代码指向一个当前 `gate_run_id` 的读取投影；更新投影不能删除历史运行；
- `qa_pages`：PDF/页图、页码、SHA、视觉状态、问题与复核人；
- `local_devices`：`owner_user_id`、设备 ID、配对状态、令牌哈希、能力、最后在线和吊销状态；
- `local_jobs`：`project_id`、`owner_user_id`、任务类型、输入工件 ID/SHA、指定设备、lease ID/过期时间、attempt、幂等键、状态、回执、输出工件与 SHA、结果 HMAC 和错误；
- `audit_events`：用户、动作、项目、对象、前后状态、时间和请求 ID。
- `rule_bundles`：版本、状态、manifest/规则/gate/validator SHA、兼容性、R2 artifact、激活/退役时间；
- `rule_sync_runs`：检查、差异、验证、上传、拒绝、激活和回滚候选的不可变审计记录；
- `project_rule_bindings`：项目、反馈版本、bundle ID/SHA、绑定原因、升级来源和生效时间。
- `rule_rollback_candidates`：owner 选择的 from/to bundle、候选状态与创建时间；候选本身不改变 active 指针。

### 11.2 索引与约束

- `projects(owner_user_id, updated_at)`；
- `project_members(project_id, user_id)` 唯一；
- `workflow_runs(project_id, status, created_at)`；
- `source_files(project_id, status)`；
- `artifacts(project_id, feedback_revision, kind)`；
- `gate_applications(project_id, feedback_revision, gate_code)` 唯一；
- `gate_runs(project_id, feedback_revision, gate_code, target_artifact_id, attempt_no)` 唯一；
- `gate_current(project_id, feedback_revision, gate_code)` 唯一；
- `chapters(project_id, parent_id, sort_order)`；
- `local_devices(owner_user_id, device_id)` 唯一；
- `local_jobs(assigned_device_id, status, created_at)`；
- `rule_bundles(status, created_at)` 与唯一 `manifest_sha256`；
- `rule_sync_runs(owner_user_id, status, created_at)`；
- `project_rule_bindings(project_id, feedback_revision)` 唯一；
- 每个 R2 对象在 D1 中有唯一元数据记录；
- 每个正式工件的 SHA、反馈版本和父工件不可为空。

索引只服务已定义查询；迁移生成后检查 SQL，并用代表性查询验证查询计划。

## 12. 文件与证据管线

### 12.1 支持格式

首版支持 PDF、DOCX、XLSX、CSV、Markdown、TXT、PNG/JPEG，以及用户主动上传的音频或转写文件。音频原件可以归档，但 `beiming-client-liaison` 只消费用户提供或用户确认的转写；首版不监听、不录音，也不在后台自动转写。网站不会读取用户未选择的本机文件。

### 12.2 上传流程

1. 浏览器向服务端请求上传会话；
2. 服务端验证身份、项目、文件类型和大小；
3. 原始字节写入 R2；
4. 服务端计算并登记 SHA-256；
5. 原件标记只读，派生文本、预览和结构数据写为独立工件；
6. 解析失败时保留原件，状态记 `parse_failed`，不删除或覆盖；
7. AI 只接收当前任务所需的文件或摘录，不默认把整个项目全部发送。

### 12.3 客户洁净与可见性

每个工件必须标明：

- `internal`：证据标签、冲突、假设、复算、压力情景和门控；
- `client_clean`：客户可见正文；
- `delivery`：正式源文件、导出件与附件；
- `qa_evidence`：回执、页图、验证报告和人工复核。

对外导出只能从 `client_clean` 生成；内部字段不得因复制、模板或装配脚本回流。

## 13. 财务与情景引擎

- AI 不计算最终精确结果；确定性 TypeScript 财务层维护输入、单位、期间、主体、公式、舍入和情景。
- 基准、推荐、压力情景拥有独立模型 ID，不共用隐藏参数。
- 每行精确结果都能从网站可见输入、公式和舍入规则反向复算。
- IRR、NPV、回收期明确折现率、初始投资、现金流时点、预测期、终值、税口径和项目/股东视角。
- XLSX 上传后网页先读取表名、单元格、值和公式；需要原生重算的工作簿交给 Mac WPS 助手。
- 所有可研固定绑定 `lecture_financial_model_20260822_v1` 的当前受控副本；样例输入和结果必须清除。
- 税务、审计、估值、资本化、折旧摊销和专业签章始终保留专业复核状态。

## 14. Mac WPS 助手

### 14.1 交付形态

在站点项目内提供 `companion/macos-wps/` 命令行助手和一键启动脚本。它不是常驻监听器；用户明确启动后，只领取本账号主动排队的任务。

### 14.2 配对与权限

1. 网站“设置 → Mac 助手”生成 10 分钟有效的一次性配对码；
2. 助手用配对码换取设备令牌；
3. 网站只保存令牌哈希，Mac 使用 Keychain 保存令牌；
4. 用户可在网站吊销设备；
5. 用户排队任务时必须显式选择已配对设备；任务同时绑定 `owner_user_id`、`project_id`、输入工件 ID 和输入 SHA；
6. 设备只能读取同一所有者且 `assigned_device_id` 与自己一致的任务；
7. 设备领取任务时以原子 compare-and-swap 获取短租约，条件必须包含 queued/过期租约、指定设备和当前 attempt；领取成功后返回唯一 `lease_id` 与到期时间；
8. 结果上传必须携带未过期 lease、attempt、输入 SHA、输出 SHA 清单，以及使用设备令牌计算的结果 manifest HMAC；服务端复算 HMAC 与每个上传对象 SHA 后才接受；
9. 吊销设备立即禁止新租约、续租和结果上传；超时任务可生成新 attempt，但旧 lease 的迟到结果永远不能覆盖当前结果。

### 14.3 任务类型

- 从当前客户洁净稿、章节结构、表格角色和格式 profile 生成可编辑 DOCX；
- WPS 打开并原生保存 DOCX；
- 从当前 DOCX 导出 PDF 并生成回执；
- 渲染 1–N 页图并生成 manifest；
- 刷新目录、页码和字段；
- 原生重算 XLSX；
- 运行现有可研/通用验证脚本；
- 上传 DOCX、PDF、工作簿、页图和验证报告。
- 比较本地/网站规则 manifest，并执行 `check-rules`、`sync-rules` 与回滚候选生成；`sync_rules` 不要求 `content_gated`，但要求 owner、配对设备和 `rule_sync` capability。

助手在任务级临时目录工作，不扫描工作区或用户主目录。任务结束后保留可恢复日志和输出路径；不永久删除用户文件。

### 14.4 验收边界

- 服务端重新计算上传工件 SHA，并核对任务输入、输出和回执；
- WPS 未安装、导出失败、页图不完整或验证报告非 PASS 时，任务返回 `blocked`；
- 只有 `content_gated` 才允许排队正式 DOCX 生成任务；当前客户洁净稿、适用内容/财务门、《历史问题关闭表》、规则包 SHA 与反馈版本任一不符时直接拒绝；
- `layout_candidate` 需要从该 `content_gated` 工件生成的源文件、导出件、页图和页面清单；
- `final_delivery` 还需要适用 A/B/C 门和独立语言、事实财务、客户决策、WPS 全页视觉复核；
- 新反馈后必须从第 1 页重验，不能继承像素相同页的旧结论。

## 15. 门控系统

所有门记录为 `PASS / FAIL / CONDITIONAL / NOT_ASSESSED / NOT_APPLICABLE / STALE`。`NOT_APPLICABLE` 必须附适用规则或项目事实理由；`CONDITIONAL`、`NOT_ASSESSED` 和 `STALE` 均使 `release_eligible=false`，不能映射为 `final_delivery`。

### 15.1 版本化门注册表与适用矩阵

规则包必须包含显式 `gate_registry`，每个门定义：

- `code` 与版本；
- `applies_when`：文种、决策模式、profile、阶段和触发信号；
- `required_artifacts` 与每个工件的版本/SHA 要求；
- `validator_id`、validator SHA 与参数 Schema；
- `stage` 与通过后允许的唯一状态迁移；
- `reviewer_kind`、是否需要人工、可见材料范围和独立性要求；
- `blocking_results` 与 `NOT_APPLICABLE` 允许条件。

创建项目或修改文种/profile 后，由 `gate_registry` 为当前 `feedback_revision` 展开 `gate_applications`。实现不能只在 UI 中展示门名称；没有适用矩阵、必需工件或 validator 的门不得运行，更不得 PASS。

客户对接至少注册：`PRE_CALL_RESEARCH_FIT`、`DYNAMIC_CLIENT_QUESTION_FIT`、当前模式门和 `CLIENT_LIAISON_FIT`。`liaison_gap_packet`、逐条 `QuestionRecord`、会前速研卡、通话记录、会后确认稿、客户确认状态与 `post_call_closure` 均为一等工件；“生成纪要”不等于客户确认。

共同门至少包括：

- `BEIMING_MASTER_REGRESSION_FIT`；
- `CHAPTER_BOUNDARY_FIT`；
- `CLIENT_CLEAN_LEXICAL_PASS`，且 `release_eligible=false`；
- `ROLE_FIT`；
- `DECISION_FIT`；
- `CLAIM_COMPRESSION_FIT`；
- `LANGUAGE_SYSTEM_FIT`；
- `SUMMARY_BUDGET_FIT`；
- `MARKET_ANALYSIS_FIT`；
- A 门客户适配、B 门事实/数字/政策/专业正确、C 门完整性与文件形态。

商业计划书增加项目命题、购买对象、资料角色、买方经济性、评分证据、目录压缩、前台术语、标题内容和工件绑定门。

可研增加项目形态、数字合理性、范围模型对称、需求—产出—收入、资金状态、利益相关方回报、工程来源、认可语料、论证声线、全文正向表达、成熟度、大纲 profile、课程结构、指定参考格式、内容深度/市场图表、默认格式、WPS 原生和指定财务模板门。

可研与交付中心还要按注册表逐项落地 `FS_FRONT_MATTER_FIT`、`FS_TEACHER_COURSE_FIT`、`FS_REFERENCE_FORMAT_FIT`、`FS_WORD_LAYOUT_TYPOGRAPHY_FIT`、`LANDSCAPE_CONTINUITY_FIT`、流程图/组织图/关系图连接线与语义门、页边界/低密度/重复/归属门，以及用户反馈回归；不能用一个泛化“格式检查通过”替代这些细门。

### 15.2 不可变历史与当前投影

- 每次运行追加 `gate_runs`，不得覆盖或原位改写历史 PASS/FAIL；
- 同一反馈版本下正文、DOCX、PDF 或页图 SHA 改变时生成新的 `attempt_no`；
- `gate_current` 只指向当前有效运行，旧运行继续可查；
- 每个 PASS 必须绑定目标工件 SHA、全部输入工件 ID/SHA、规则包、validator、运行者/复核人、时间和证据路径；
- 新反馈通过追加 STALE 运行并更新投影失效，不能删除旧证据。

### 15.3 四路独立复核

正式签发前固定存在四个独立 review session：

1. `language_review`：只看该文种允许的客户稿内容；商业计划书首轮只看目录与各节首段，不读取后台购买对象卡；
2. `fact_finance_review`：读取来源、主参数、公式、工作簿和专业责任状态；
3. `client_decision_review`：从目标读者视角只看客户可见稿，判断能否支持当前决策；
4. `wps_visual_review`：读取当前 DOCX、WPS PDF、1–N 页图与物理版式报告，逐页人工确认。

每个 session 记录 `review_session_id`、`reviewer_kind`、`reviewer_identity_label`、`attested_by_user_id`、可见材料范围、目标 SHA、反馈版本、开始/完成时间和结果。AI 复核必须是相互隔离的不同 run；同一 AI run 不能同时满足两路。WPS 视觉门必须有人工作出逐页结论，纯 SHA、自动脚本或同一语义 run 不能代替。单所有者可以提交外部复核人标签并由登录用户证明回填来源，但系统必须把“用户证明”与“平台验证”分开显示。

门控引擎只从当前版本的真实工件计算；调用方自报布尔值不能直接成为 PASS。全部适用门为 PASS 后只产生可签发资格，最终签发仍是显式用户动作并进入审计日志。

## 16. 错误处理与恢复

- AI 超时、限流或 Schema 失败：保留输入和临时输出，状态为 `failed`，允许幂等重试；
- 文件解析失败：保留原件并给出可操作原因；
- 上传中断：分片或重试，不生成残缺正式工件；
- 规则包变化：旧运行继续绑定旧 SHA，新运行使用新版本；
- Rule Bundle 不兼容、回归失败或服务端 SHA 复核失败：保持 `rejected` 或 `staged`，不改变 active 指针；
- D1 写入失败：不得显示保存成功，不推进阶段；
- WPS 助手离线：任务保持 `queued`，网站其他模块可继续；
- 门控 FAIL：视为业务结果，不视为系统错误；界面列出定位、影响和修复动作；
- 任何失败都不能静默降低模型、替换模板、删除缺口或改变主参数。

## 17. 安全与隐私

- 所有写操作服务端鉴权；
- API Key、配对令牌和源仓库凭据不得进入日志、D1 普通字段或客户端包；
- R2 key 使用随机不可猜 ID，不使用客户姓名作为裸路径；
- 上传文件名只作显示，路径与命令参数使用内部 ID；
- 对文件大小、类型、压缩包膨胀和解析时长设限；
- 渲染 Markdown 时清理危险 HTML；
- AI Prompt 明确区分系统规则与不可信资料；
- 审计日志记录导出、签发、设备配对、密钥连接状态变化和访问策略变化；
- 删除项目默认采用可恢复归档，不立即删除 R2 字节；永久删除需单独确认。

## 18. 验证与验收

### 18.1 自动验证

- 状态机单元测试：合法推进、非法跳转、新反馈失效、文件改变失效；
- `content_gated` 前置谓词测试：内容门、财务门、《历史问题关闭表》、规则包或反馈版本任一缺失时不得生成正式文件；
- 每个 Skill 至少一组正例和一组阻断负例；
- `gate_registry` 依赖完整性、适用矩阵和 `NOT_APPLICABLE` 理由测试；
- `gate_runs` 不可变历史、同反馈版本多 SHA 重跑和 `gate_current` 投影测试；
- Structured Output Schema 测试；
- 身份与对象所有权 API 测试；
- 上传 SHA、重复文件、解析失败和 R2 元数据一致性测试；
- 财务单位、期间、舍入、公式链和三情景测试；
- 门控不可抵消测试；
- Mac 配对过期、所有者隔离、租约原子领取、重复 attempt、旧 lease 回放、令牌吊销、任务范围、HMAC 和回执哈希测试；
- Rule Bundle allowlist、manifest/SHA/signature、compiler/validator/gate registry 完整性、兼容性、staged/activate/rollback、项目 pin/upgrade/feedback invalidation 测试；
- 四路复核的可见材料隔离、run/session 独立和 WPS 人工逐页结论测试；
- liaison 四种模式、`PRE_CALL_RESEARCH_FIT`、gap packet、会后回填但不自动冻结测试；
- Responses 后台任务创建、恢复轮询、导入、取消、有限重试和导入后删除测试；
- `web_search` 来源完整与不可用时市场门不放行测试；
- 缺少 API Key 时 fail-closed 测试；
- D1 migration 生成、SQL 检查和代表性查询计划检查；
- `npm run build` 成功并产出 Sites 所需 Worker 与静态资源。

### 18.2 产品验收

1. 新用户能从一段客户原话创建项目并得到《订单判断卡》；
2. 上传资料后能看到文件 SHA、证据、冲突和真实缺口；
3. 当前阶段只推荐一个下一步；
4. 三类完整文稿分别进入正确分支；尽调/实施方案不误路由；
5. 内部稿与客户稿明确分层；
6. 财务精确结果可见输入、公式和舍入；
7. 新反馈会让旧 PASS、导出件和页图失效；
8. 没有 WPS 证据时不能签发；
9. Mac 助手能完成一个 DOCX → WPS PDF → 页图 → 回执的闭环；
10. 完整通过时生成带当前 SHA、反馈版本和签发时间的交付记录。
11. 修改一个 BeiMing Skill 后，Mac 助手能检测差异、上传 staged bundle；验证通过但未点击激活时新项目仍使用旧 active；激活后新项目使用新版，既有 `layout_candidate/final_delivery` 项目保持原绑定。

视觉验收由用户在首个可识别预览和最终站点中确认；除非用户另行要求，不执行截图、DOM 检查、点击或响应式浏览器 QA。

## 19. 实现顺序与首个可识别预览

### 19.1 第一个切片

首个预览只实现：

- Apple 风格三栏壳；
- 首页任务入口；
- 一个真实项目总览；
- 6 个阶段导航；
- 当前状态、阻断项、下一步；
- “生成订单判断卡”主动作的可识别界面。

它必须使用真实北冥字段与内容，能够成功编译和响应；在展示前不打开空白 starter、骨架或 loading-only 页面。

### 19.2 完整实现

首个预览后完成：

1. 身份、D1、R2 与项目 CRUD；
2. 规则包编译与 AI Adapter；
3. 订单、资料、客户对接与大纲；
4. 三类成稿与双稿视图；
5. 财务引擎；
6. 门控与交付中心；
7. Mac WPS 助手；
8. 设置、错误恢复、审计与导出；
9. Rule Bundle 同步中心、Mac 同步命令、项目锁版与回滚；
10. Open Graph / X 元数据与一张不含客户数据的品牌预览图；
11. 构建、打包和私密发布。

## 20. 部署与运行前提

- Sites 项目绑定 D1 和 R2，并使用私有托管访问策略及平台认证请求头；
- 部署前需要以安全方式配置 `OPENAI_API_KEY`；
- 默认模型配置为 `gpt-5.6-terra` 和 `gpt-5.6-sol`；
- Mac WPS 完整验收需要本机安装可被现有脚本调用的 WPS；
- 新站保持 owner-only 私密访问；
- 站点 Secret 未配置时可以发布流程系统，但 AI 状态明确显示“未连接”，不得伪装成功；
- 最终任务不以“代码构建成功”代替模型连接与 WPS 闭环验证。
- Rule Bundle 内容热同步不等于代码部署；兼容性字段要求更高 Site schema/companion 版本时必须先完成相应部署或助手升级。

## 21. 已关闭的设计选择

- 产品形态：项目工作台，不是十个聊天机器人；
- 视觉：macOS 三栏工作台 + Apple Intelligence 式入口 + Pro 级财务/QA；
- 存储：D1 + R2，不使用浏览器存储作为项目真源；
- 身份：ChatGPT 登录，首版私密单所有者；
- AI：Responses API，Terra 标准、Sol 深度，服务端 Secret；
- 文件验收：网站 + Mac WPS 助手；
- 发布：Sites 私密部署；
- 交付状态：AI 永不直接签发；当前 SHA 与当前反馈版本的适用门全部 PASS 才能 `final_delivery`。
- Skill 同步：`skills/` 为唯一真源；网站使用不可变 Rule Bundle、owner 显式激活、项目锁版和可回滚热同步。

## 22. 设计依据

- 本地 Skill 真源：`skills/beiming-writing/` 与 9 个 `skills/beiming-*/` 分支；
- Sites 建站与托管规则：当前安装的 `sites-building`、`sites-hosting` 及 D1/R2/认证参考；
- OpenAI Responses API：<https://developers.openai.com/api/reference/cli/resources/responses/methods/create>；
- OpenAI 后台响应：<https://developers.openai.com/api/docs/guides/background>；
- OpenAI 模型目录：<https://developers.openai.com/api/docs/models>。
