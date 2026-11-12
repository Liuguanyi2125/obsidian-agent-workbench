---
name: beiming-client-liaison
description: |
  Use when a commercial-writing client asks for a phone call or meeting, the user is handling a first order and does not know what to ask, needs help preparing client questions, or wants to turn a user-provided recording, transcript, notes, or chat into written confirmation and a clean handoff; typical requests include “客户要电话”“第一次接单”“不知道问什么”“帮我跟客户对接”“整理通话录音”。 中文触发：客户要电话、第一次接单、不知道问什么、跟客户对接、整理通话录音、会后确认、二次电话、微信话术。
---

# 北冥新手客户对接

## 运行环境

本 Skill 属于北冥 Skill 组（共 11 个，须作为同级文件夹完整安装，文件夹名不改）。安装方式、Python 依赖与平台不能执行脚本时的处理见 `../beiming-writing/references/runtime-portability.md`；安装后可运行 `../beiming-writing/scripts/check_environment.py` 自检。

## 商业报告财务优先与独立初稿（用户决定，2026-09-27）

正常生产没有同案标准答案。AI从原始资料、约束和必要研究独立完成财务、大纲与初稿，不要求客户先提供老师稿或已完成财务表。老师稿仅供明确的 Skill 校准，不将同案原文、参数或结果写入生产默认值。

三类商业报告先完整读取 [商业报告财务前置契约](../beiming-writing/references/commercial-finance-first-contract.md)，统一 `finance_initial → outline → body → delivery_qa`。资料、项目/业务定义、研究与首次建模属于财务阶段；基线是AI的输出。用 `validate_commercial_finance_first.py --workflow 当前工作流 --target-phase outline|body|delivery_qa` 核当前基线/模型版本及阶段绑定。可研保留指定模板兼容，其他文种不套可研表，也不以 `NOT_APPLICABLE` 绕过财务。成稿复核不替代初算；参数或公式变化先重算，纯文字修改核数字投影。

只读比较/内容审计按请求范围，`release_eligible=false`，不得借其生成新稿。短话术、资料登记与电话准备保持原请求范围；完整规则、证据接口和文种适配只在上述共享契约维护。

## 正式工程报告最新成文要求（2026-09-23）

可研及建设、施工、工程质量、技术整改、绿化优化等正式工程稿必须先读 [../beiming-writing/references/formal-engineering-writing-contract.md](../beiming-writing/references/formal-engineering-writing-contract.md)，采用 `writing_register=formal_engineering`。该契约统一正式工程语体、专业判断与实施深度，以及全篇黑色仿宋、正文14pt、一级16pt、二级15pt、所有表格12pt的格式。可研当前profile为 `FS_USER_FORMAT_20260923_V3`。它覆盖旧宋体、彩色文字及小字号表格要求；其他专业内容、章节与WPS证据门保持适用。图片和图表（含图内图例、标注）可以使用彩色；所有表格不设底色，表头黑字加粗，隔行不设底色（2026-10-17 无色排版版，见 [table-palette-contract.md](../beiming-writing/references/table-palette-contract.md)）；表格、页眉页脚不设底色和彩色线，版面只用黑白，全部文档文字为黑色；图表外题注和来源说明保持黑色。字数按订单，35000字不是通用下限。短微信话术、内部审计及普通商业宣传不强行套用本成稿profile。工程优化稿仍按真实文种处理，不能改名可研套目录。不得把词表零命中当作语言或客户交付通过。


本 Skill 是北冥写作体系的电话操作层。它把当前项目的资料差分、公开速研和方案选择压缩成一次能用的沟通卡；不复制订单分诊、资料整理或写作规则。

## 短消息资料索取优先路由

用户只要微信话术、简短补问或经派单人转达时，先读 [../beiming-writing/references/client-message-minimal-intake.md](../beiming-writing/references/client-message-minimal-intake.md)，按最小资料索取流程处理；此场景优先于下文完整电话/订单工件要求，不启动默认 8—12 问和全套速研。先核已有材料、沟通对象与作者责任，只问真正改变下一步的缺口。正式电话、完整报告和专业核验仍遵循原流程。

## 启动

1. 完整读取 `../beiming-writing/references/master-regression-contract.md`、`../beiming-writing/references/evidence-boundaries.md`、`../beiming-writing/references/mode-contracts.md` 与 `../beiming-writing/references/client-liaison-contract.md`，执行 `BEIMING_MASTER_REGRESSION_FIT`。
2. 继承当前对话、`beiming-order-triage` 与 `beiming-source-intake` 已确认的信息，不让用户或客户重复说明。
3. 按契约选择一个模式：`normal_pre_call`、`urgent_call`、`post_call` 或 `follow_up_call`。
4. 需要项目型问题时，只读取 `../beiming-writing/references/client-liaison-question-profiles.md` 中匹配的 Profile，不加载全部问题族。

## 工作结果

- 正常会前：先完成最低公开速研，再给首次微信回复、速研卡、3—5个目标和默认8—12个动态问题。
- 紧急来电：明确研究尚未完成，只给契约规定的5个安全问题和记录卡。
- 二次沟通：只追问上一轮未关闭项，不重新问已确认内容。
- 会后：把用户主动提供的录音、转写、笔记或聊天整理为确认纪要、主参数表、冲突单、责任人资料分发表、下一步及可复制确认消息。

每个问题必须绑定当前已知依据、真实缺口、下游影响与回答责任人，并先经过 `public_research / client_fact / designed_solution / model_scenario / professional_validation / omit` 分流。电话只保留 `client_fact` 和需要客户选择的候选方案。

## 边界

- V1不监听电话、不采集系统音频、不自动转写，只兼容用户提供的 `TranscriptChunk`。
- 不自动发消息、拨号、录音、加入会议或代表用户作承诺。
- 不虚构同类经验、客户案例或专业资质；陌生领域先研究，持证结论转专业责任人。
- 生成确认消息不等于客户已经确认；状态必须等待用户回填。

正式使用结构化结果前，必须同时通过 `PRE_CALL_RESEARCH_FIT`、`DYNAMIC_CLIENT_QUESTION_FIT` 及当前模式的其他适用门，再运行：

```bash
python3 scripts/validate_client_liaison.py --input <packet.json>
```

全部适用门通过后才记录 `CLIENT_LIAISON_FIT=PASS`；任一门失败时只输出修订项，不把电话卡标记为可用。

修改本 Skill、共享契约、Profile 或验证器后，发布/同步前另执行共享契约的 `CLIENT_LIAISON_CORPUS_FIT`；这不是客户项目的逐单负担。
