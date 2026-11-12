# 北冥 Skill 组｜客户对接共享契约

## 1. 角色与边界

`beiming-client-liaison` 是面向新手的操作层：负责会前准备、手动通话辅助、会后书面闭环。它复用 `beiming-order-triage` 的文种/决策判断和 `beiming-source-intake` 的资料/证据治理，不在第三处复制完整规则。

Skill 只生成草稿、问题卡、记录表和书面确认文本。它不自动给客户发消息、拨号、录音、加入会议或代表用户承诺。V1没有电话/系统音频输入，也不宣称实时监听或实时转写；`TranscriptChunk` 只是未来伴侣程序与用户主动提供转写的兼容接口。

每个结构化Packet必须显式包含：

```json
{"capabilities":{"realtime_audio_input":false,"system_audio_capture":false,"automatic_transcription":false,"external_actions":false},"automation_actions":[]}
```

缺字段或任一能力被写成`true`时，不能依靠一句免责声明补救。

原始电话与会议语料始终外置、只读，不在运行时加载。Skill 只读取经匿名化、多案例支持且已通过回归的规则/Profile；项目名称、客户身份、联系方式、整段原话、专属数字和最终成稿事实不得迁入。

## 2. 状态机

主状态按实际进展单向推进：

`intake_received → research_pending → call_ready → post_call_pending → confirmed → handoff_ready`

补充状态：

| 状态 | 使用条件 | 退出条件 |
|---|---|---|
| `urgent_call` | 电话已临近，最低速研来不及完成 | 会后补研究并进入 `post_call_pending` 或下一轮 `call_ready` |
| `blocked_client_fact` | 决策性客户事实无人确认 | 明确责任人并取得书面口径 |
| `blocked_professional` | 工程、财税、法律、医疗、食品、农业、能源或安全等专业结论无责任接口 | 取得专业报告、责任人或明确缩小范围 |

生成纪要只是 `drafted`，发送动作只能由用户回填为 `sent_by_user`；客户状态另记 `client_acknowledged / disputed / superseded`。不得把“已生成”“用户已发送”写成“客户已确认”。

## 3. 四种模式

### `normal_pre_call`

资料已收到且有准备时间。先完成最低公开速研，`PRE_CALL_RESEARCH_FIT=PASS` 后才生成正式电话卡。默认保留8—12个主问题；确有复杂决策时可扩至15个，但必须记录原因。

### `urgent_call`

研究来不及完成时，清楚说明“当前只做项目边界确认，会后补行业速研”。只给5个安全问题：

1. 这份文件给谁看，希望对方作出什么决定；
2. 委托方、项目主体、资产/实施主体分别是谁；
3. 项目最终提供什么产品/服务或建设什么；
4. 当前处于想法、筹备、建设还是运营阶段，哪些已经落实；
5. 已有资料由谁汇总，初稿/下一步的时间节点是什么。

不得在紧急模式中临时冒充熟悉行业，也不得把这5问扩成万能清单。

### `post_call`

输入可以是用户合法取得并主动提供的录音、转写、人工笔记或聊天记录。输出完整闭环，不替用户发送。

### `follow_up_call`

读取上一轮 `confirmed/pending/conflicts` 和缺口编号，只追问 `previous_unclosed_ids`。已关闭项不得换一种说法重问；参数出现新版本时，直接问现行版本、修改人、时间和旧版本是否作废。

二次沟通必须如实声明研究依据 `research_basis`，不得只自报 `research_status=complete`：

- `inherited`：沿用上一轮已完成的速研卡。`research_status=complete`，并在 `prior_research_ref` 中用绝对路径加 SHA256 引用该速研卡。文件字节必须与 SHA 一致，且必须是 `research_status=complete`、六项研究字段齐全的速研卡；引用其他文件无效。
- `not_required`：本轮问题全部是 `client_fact`（客户专属事实），不涉及需要公开研究的行业判断，也不带作者设计的 `candidate_options`。`research_status=not_required`，并写明 `research_not_required_reason`。路由标注是否属实由业务审查逐题核对，不得把作者设计题改标为客户事实。
- 研究尚未完成，包括新参数引出了需要公开研究或作者设计的问题：`state=research_pending`、`research_status=pending`，不出正式电话卡，`PRE_CALL_RESEARCH_FIT` 如实记 FAIL。

## 4. 结构化接口

### `ProjectProfile`

```text
purpose
primary_reader
decision_action
project_stage
project_type
asset_form
transaction_mode
regulatory_intensity
source_status
```

这些字段只用于选择研究和问题路径，不直接成为客户标题。

### `QuestionRecord`

```text
question_id
source_gap_id              # 二次沟通必填
trigger_reason
known_basis
true_gap
client_wording
route                      # client_fact / designed_solution
candidate_options          # 客户难以从空白回答时给2—3个互斥选项
option_origin              # writer / client / source_material / none
mutually_exclusive         # true / false
value_role                 # actual_input / target_constraint / scenario_output / not_numeric
answer_owner
evidence_needed
impact                     # 章节、表格、模型或决策
blocking
already_answered           # 正式电话卡必须为false
phone_projection           # MUST_NOW / FOLLOW_IF_TRIGGERED / NONE
trigger_source_event_id    # FOLLOW必填；MUST/NONE可空
introduced_new_fact        # FOLLOW必为true
dependency                 # 该追问依赖上一事件的哪项新事实/冲突
evidence_obligation        # true / false；与phone_projection独立
```

每题必须能回答：“为什么现在要问、现有材料已经知道什么、缺口会改变什么”。不能回查到缺口或候选决策的问题不得进入电话卡。

### `FactState`

问题差分不能只用“知道/不知道”二分。每个高影响事实先标：

| 状态 | 电话处理 |
|---|---|
| `confirmed_current` | 已有当前版本和确认责任人，只复述，不再问 |
| `known_unconfirmed_high_impact` | 材料有值但版本/确认人未闭合，允许用一句选择式问题确认，不算重复索取 |
| `pending` | 当前确实缺失，按影响决定是否进入主问题 |
| `conflict` | 直接列版本，请客户选择现行口径并说明旧版是否作废 |
| `superseded` | 旧值仅留后台，不再询问 |

投资、收入/成本、时间节点、人员/专业责任、建设规模等高影响字段不得因“文件里出现过”自动当成 `confirmed_current`；也不得把已由现行责任人确认的值降回问题。

### `TranscriptChunk`

```json
{
  "session_id": "S-ANON-01",
  "sequence": 1,
  "time": "00:01:10",
  "speaker": "客户",
  "text": "用户主动提供的片段",
  "confidence": 0.93,
  "source": "user_provided_transcript | user_provided_audio_transcript | user_notes | chat_export"
}
```

V1不负责采集音频。低置信度、说话人不清或数字歧义必须进入待确认项，不静默修正。

## 5. `PRE_CALL_RESEARCH_FIT`

正常模式在生成正式电话卡前，至少完成下列六项；每项记录来源、发布日期/更新日、核验日、地域/口径、核心发现和“因此不再问客户什么”：

1. 企业公开底档；
2. 行业运行逻辑；
3. 项目所在地与园区/商圈条件；
4. 市场、竞品与替代方式；
5. 现行政策、标准和强制模板；
6. 同类公开案例或专业参考。

某项与当前项目确实无关时，可结构化记录 `status=NOT_APPLICABLE` 和具体项目理由；不得用空字段或套话假装研究完成。

当前公开信息必须使用现行、可回查来源；技术、政策、市场与监管信息优先查官方、监管、行业组织、标准发布方、企业原始披露和同类项目受理机关。公开资料只用于缩小问题和理解行业，不能升级为客户内部事实。

以下行为直接失败：

- 未完成最低速研就输出正常模式电话卡；
- 问客户“行业规模是多少”“当地有什么政策”等可自行查询的问题；
- 把同类案例的价格、产能、成本或建设模块写成当前项目事实；
- 查到一个公开模式后直接替客户作选择。

## 6. 未知项六路分流

| 路由 | 动作 | 是否进入电话 |
|---|---|---|
| `public_research` | 自行查询并记录来源 | 否；只问与当前项目的适用性 |
| `client_fact` | 问实际主体、资产、合同、订单、团队、成本、阶段和内部数据 | 是 |
| `designed_solution` | 写作方先提出2—3个互斥候选，请客户选择/修正 | 是 |
| `model_scenario` | 用基准/推荐/压力情景测算并记录参数 | 否；只确认输入或目标约束 |
| `professional_validation` | 建立专业接口、报告和责任人 | 否；可问“由谁/哪份报告确认”，不让客户随口给专业结论 |
| `omit` | 与当前决定无关，删除 | 否 |

六路分流必须在候选问题生成前完成。先识别 `public_research/model_scenario/professional_validation/omit` 并移出电话池，再处理客户事实和候选方案；不得先生成一批问题再靠删词补救。

### 六路边界与优先级

按以下顺序判定，前一步能回答时不进入后一步：

1. **公开事实**：官方/公开来源能直接回答的市场、政策、区位、标准事实走 `public_research`。
2. **项目个别专业判断**：需要签字、持证、现场测量、项目适用性判断或正式专业报告的结论走 `professional_validation`。
3. **专业接口事实**：电话只问“是否已有报告、由谁负责、何时提供”，这些本身是 `client_fact`，不让普通联系人给专业结论。
4. **数值角色**：历史/当前真实值走 `client_fact + actual_input`；客户希望达到的目标走 `client_fact + target_constraint`；由写作方计算的收入、回本、情景结果走 `model_scenario + scenario_output`，不作为客户问题。
5. **方案来源**：客户/材料已有的选择走 `client_fact`；只有写作方先提出2—3个互斥候选，`option_origin=writer` 且 `mutually_exclusive=true` 时，才走 `designed_solution`。
6. **无决策影响**：走 `omit`。

## 7. `DYNAMIC_CLIENT_QUESTION_FIT`

问题按“决定影响大、后续依赖多、只有客户知道、回答负担低”的顺序排列。生成顺序是：

1. 文件用途、读者和拍板动作；
2. 主体、资产和项目范围；
3. 当前阶段及事实/计划边界；
4. 产品、业务、工艺或服务链；
5. 建设、资源与实施；
6. 投资、收入、成本和现金；
7. 交付要求、责任人和下一步。

这只是排序骨架，不是要求所有项目逐组问一遍。先从已有材料删除已回答项，再读取匹配的项目 Profile，只保留能改变大纲、方案、模型或交付边界的问题。

Profile 题族使用两个独立维度，不再把电话问题与会后收证强制单选：

- `phone_projection=MUST_NOW / FOLLOW_IF_TRIGGERED / NONE`；只有前两类占电话问题或条件追问预算；
- `evidence_obligation=true/false`；任何未闭合客户事实都可同时要求会后证明材料。

`AFTER_CALL_EVIDENCE` 是 `evidence_obligation=true` 的输出通道，不是与 `MUST_NOW/FOLLOW_IF_TRIGGERED` 互斥的第三种投影。禁止用“共同主干＋Profile并集”生成电话卡。

`FOLLOW_IF_TRIGGERED` 必须来自显式状态迁移，例如客户回答引入了新主体、新设备、新版本、新交易方式或数量冲突；必须填写 `trigger_source_event_id`、`introduced_new_fact=true` 和 `dependency`。仅仅“前文谈过这个主题”不能触发追问；无法回查触发事件时改为 `MUST_NOW` 或 `NONE`。

每个未闭合 `client_fact` 都必须生成一条 `evidence_obligation=true` 的 `AFTER_CALL_EVIDENCE` 记录，包含责任人、证明材料和截止时间；它可以与当前电话必问并存。Q17“资料/来源”默认用这张责任人资料分发表承接；只有来源真实性会立刻改变本次选择时，才把对应事实问题提升为电话主问题。

正式电话卡包括：

- 首次微信回复草稿：确认收到、说明会先读资料和做最低速研、约定电话目标与时间；不提前发送万能清单；
- 3—5个本次目标；
- “必问 / 回答触发时追问 / 会后书面补”三级；
- 默认8—12个主问题，最多15个；
- 客户难以回答时的2—3个互斥候选；
- 每题的记录位置、责任人和证明材料。

以下直接失败：万能50问、逐部门问同一组题、重复已知信息、让单一联系人猜全部专业数据、问题没有 `known_basis/true_gap/impact`、二次沟通重问已关闭项。

## 8. 手动通话辅助

开场先用一两句话复述已知项目和本次目标，请客户纠偏；不朗读后台资料清单。客户答不上时：

- 可设计问题：给2—3个候选，请其选择或修正；
- 内部事实：确认真正责任人和资料；
- 公开信息：会后自行查；
- 专业结论：记录专业接口，不现场下结论；
- 自己不懂：说“这个点我先记下来，会后查清口径再书面确认”，不得边问AI边装懂。

可证明的相邻能力可以如实说明；没有的同类案例、行业年限、资质和客户结果不得声称拥有。

## 9. 会后闭环

`post_call` 必须同时输出：

1. 《客户确认纪要》：已确认、待确认、冲突分开；
2. 《主参数表》：值、单位、期间、主体、版本、状态和确认人；
3. 《口径冲突单》：各版本、来源时间、采用条件和影响；
4. 《责任人资料分发表》：资料、责任人、截止时间；
5. 下一步与承接建议；
6. 可复制给客户的短确认消息。

确认消息只保留会改变写作的决定，不粘贴长段电话原文，不包含客户联系方式。应要求客户逐项确认或修改；未收到回复时保持 `post_call_pending/blocked_client_fact`，不得进入唯一参数冻结。

## 10. 两道硬门与边界门

| 门 | PASS条件 |
|---|---|
| `CLIENT_LIAISON_SCHEMA_FIT` | schema版本、模式与状态组合有效 |
| `PRE_CALL_RESEARCH_FIT` | 正常模式六项最低速研完成；紧急模式明确未完成并降级 |
| `DYNAMIC_CLIENT_QUESTION_FIT` | 数量合格；每题来自缺口/候选决策；零重复、零公开信息转嫁、零已关闭项 |
| `PROFESSIONAL_VALIDATION_FIT` | 强监管/持证事项有责任人、报告或明确范围缩减 |
| `POST_CALL_CLOSURE_FIT` | 已确认、待确认、冲突、责任人、下一步和确认消息全部输出 |
| `CLIENT_LIAISON_BOUNDARY_FIT` | 无虚假经验、实时能力误报或自动外部动作 |
| `CLIENT_LIAISON_PRIVACY_FIT` | 无身份/联系方式和长段原语料外泄 |
| `CLIENT_LIAISON_OUTPUT_FIT` | 会前回复、记录字段、救场话术、`phone_projection`和独立`evidence_obligation`及当前模式固定工件完整 |

不适用于当前模式的门必须显示 `NOT_APPLICABLE`，不得用 `PASS` 冒充已执行；物理验证报告和主回归按模式接受有据的 `NOT_APPLICABLE`。

结构化工件运行 `beiming-client-liaison/scripts/validate_client_liaison.py`。机器门检查确定性边界；项目是否问到了真正关键问题仍需独立业务审阅。

## 11. 与其他北冥分支的衔接

- 文件类型、用途或承接边界不清：先/回到 `beiming-order-triage`。
- 原始材料、版本、证据和资料责任需要整理：复用 `beiming-source-intake`。
- 已完成客户确认且参数可冻结：商业计划书、融资计划书和可研先回到 `finance_initial`（`beiming-finance-review` 首轮测算），首轮财务验证通过后再进入 `beiming-outline-planning`；用户已确认客户只要大纲的，按 `client-message-minimal-intake.md`“客户要求‘先看大纲’与结构稿”第三种情况先交大纲；项目建议书等其他文种按其分支规则进入大纲。
- 强监管、持证或技术结论无人负责：状态设为 `blocked_professional`，转对应专业人员。
- Skill不自动进入下一分支；输出明确建议，由总路由根据实际状态继续。

## 12. `CLIENT_LIAISON_CORPUS_FIT` 发布门

原始电话语料不进入Skill运行时。Skill新建或规则改变时，发布前必须用匿名外置证据完成：12个代表案编码、全部去重项目簇及多轮链覆盖、同案同折、独立第二编码、五折动态过滤/路由评估、六个全新输入盲测和长段/隐私泄漏扫描。

五折明确评估“候选问题的动态过滤与路由”，不冒充从零生成问题；每折关键召回不低于90%，无关问题率不高于10%。端到端生成能力由六个不读原始语料的全新输入盲测补充证明，两者分母不得混用。

发布证据统一写入匿名`client-liaison-corpus-release.json`，并运行：

```bash
python3 scripts/validate_client_liaison_release.py --manifest references/client-liaison-corpus-release.json
```

清单绑定只读源包SHA、项目/转写/事件数、冻结事件和折分、独立一致性、五折、盲测、泄漏报告以及当前Skill/契约/Profile/验证器文件SHA。任何对象变化后旧`CLIENT_LIAISON_CORPUS_FIT=PASS`立即失效。

Agreement与leakage报告内部也必须各自写入同一份`rule_files`映射，并与发布清单的`corpus_rule_files`逐路径、逐SHA完全一致；“报告是真的、Skill也是真的，但不是同一版本”仍判FAIL。
