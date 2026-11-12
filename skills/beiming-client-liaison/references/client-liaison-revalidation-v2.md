# 客户对接 Skill 重验证 schema 2

本接口只授予 `skill_qualified`。所有结果保持 `release_eligible=false`，不证明客户文件发布、电话拨打或消息已发送。schema 1 保留原校验逻辑、旧阈值和历史含义。旧 manifest 与报告不修改、不重封；原 ZIP 缺失时，不能把恢复的 63 个 PRIMARY 成员包称为完整原档案。

所有 artifact 均为 `{"path":"绝对路径","sha256":"完整小写SHA256"}`。path 与 SHA 同时绑定；不允许仅凭声明计数、当前哈希或手填 PASS。

```json
{
  "schema_version": 2,
  "qualification_scope": "skill_only",
  "release_eligible": false,
  "source_corpus": {
    "path": "/absolute/primary63-source.zip", "sha256": "...",
    "package_kind": "recovered_primary63",
    "direct_transcripts": 63, "project_clusters": 45,
    "representative_cases": 12, "question_events": 2991
  },
  "source_identity": {"path": "...", "sha256": "..."},
  "historical": {
    "manifest": {"path": "...", "sha256": "..."},
    "skill_snapshot": {"path": "...", "sha256": "..."},
    "source_manifest": {"path": "...", "sha256": "..."},
    "clusters": {"path": "...", "sha256": "..."},
    "key": {"path": "...", "sha256": "..."},
    "second_coder": {"path": "...", "sha256": "..."},
    "input_packets": {"path": "...", "sha256": "..."},
    "reports": "旧manifest.reports完整原对象，包括生成及独立审查文档",
    "frozen_artifacts": "旧manifest.frozen_artifacts完整原对象"
  },
  "thresholds": {
    "route_kappa_min": 0.8, "phone_projection_kappa_min": 0.8,
    "evidence_obligation_kappa_min": 0.7,
    "every_fold_recall_min": 0.9, "every_fold_irrelevant_rate_max": 0.1,
    "blind_case_count": 6
  },
  "current_rule_files": [{"path": "...", "sha256": "..."}],
  "corpus_rule_files": [{"path": "...", "sha256": "..."}],
  "current_validator": {"path": ".../validate_client_liaison.py", "sha256": "..."},
  "skill_files": [{"path": "...", "sha256": "..."}],
  "evidence": {
    "impact_audit": {"path": "...", "sha256": "..."},
    "agreement_replay": {"path": "...", "sha256": "..."},
    "five_fold": {"path": "...", "sha256": "..."},
    "leakage": {"path": "...", "sha256": "..."},
    "input_freeze": {"path": "...", "sha256": "..."},
    "generation": {"path": "...", "sha256": "..."},
    "business_review": {"path": "...", "sha256": "..."},
    "machine_validation": {"path": "...", "sha256": "..."}
  }
}
```

`current_rule_files` 是十文件闭包：客户对接 SKILL、电话 contract、question-profiles、packet validator、minimal-intake、finance-first、formal-engineering、master-regression、mode-contracts、evidence-boundaries。`corpus_rule_files` 为其中前三条电话规则。`skill_files` 至少包含同版闭包；桥接表仍可用既有 BeiMing 行范围绑定。

source_identity 沿用 `CLIENT_LIAISON_PRIMARY_SOURCE_RECOVERY_20260927_V1` 实际格式。逐个读取 ZIP 的 63 个唯一成员，用完整 member SHA、旧 source-manifest.csv 行号、member_anon、project_cluster_id、round、validity 与大小匹配。读取原 clusters/events/folds，验证实际 45 簇、12 代表、2991 事件、五折各 9 簇。现存 source_local_path 也必须匹配字节。影响审计必须保持十文件 SHA 与历史输入引用，独立作者证明未变 telephone_core，且明确新增路由不受旧 agreement/five-fold 资格覆盖。

旧 510 编码仅复算历史 Cohen kappa；`historical_scope_replay=true`、`current_new_independent_coding=false`。新五折保存原 folds/overall 等字段，并添加 `run_kind=current_reconstruction_filter_replay`、`generation_claim=false`、`source_corpus`、`frozen_artifacts`、`candidates`、`input_packets`、`kernel_files`、`current_rule_files`。当前五折与泄漏的 current_rule_files 仅绑定真实三规则；可另写 `qualification_rule_closure` 引用十文件，不代表扫描十文件。固定历史内核 SHA 被校验器锁定；full_stage 只在临时目录重构并比较真实候选 CSV，禁止调用旧 main 或覆盖旧报告。泄漏 `run_kind=current_primary63_leakage_scan`，从实际新 ZIP 提取 63 份 DOCX 文本，重新计算 ≥80 字非通用匹配与电话模式。

输入冻结 JSON：`stage=rawinputs_frozen_before_any_candidate_generation`、带时区 `frozen_at`、`case_count=9`、`inputs=[{case_id,path,sha256,...}]`、`current_rule_files`（冻结时实际规则的闭包子集）。九案必须唯一且源文件字节不漂移。

生成 JSON：`author`、`empty_history=true`、带时区 `generated_at`、`input_freeze` artifact、十文件 `current_rule_files` map、九条 `cases=[{case_id,input:{path,sha256},candidate:{path,sha256},kind}]`。`kind` 为 `phone_packet`、`research_pending`、`short_text`，三类均必须有真实案例。电话与待研究候选 JSON 直接供原 packet validator 读取；未就绪准备包必须 `state=research_pending|blocked_professional`、`ready=false`，并保留真实机器 FAIL；专业责任接口缺失不得为迎合测试改成仅研究未齐。

独立业务审查 JSON 最小字段：`author`（不同于 generator 与 impact 作者）、`independent=true`、`status=PASS`、带时区 `reviewed_at`、`generation` artifact、十文件 `current_rule_files` map、九条 `cases=[{case_id,input_sha256,candidate_sha256,kind,behavior_appropriate:true,rationale:非空}]`。审查从原输入判断行为是否适当，不能仅检查机器状态或沿用作者自报期望。无审查时必须 FAIL，不生成虚假真实 review。

机器报告 JSON：`generation` artifact、十文件 `current_rule_files` map、九条 `cases=[{case_id,input_sha256,candidate_sha256,kind,status,actual_result}]`。校验器重新调用当前 packet validate() 对照完整 actual_result。phone_packet 必须机器 PASS；research_pending 类的研究或专业阻断必须如实机器 FAIL，业务审查必须明确该未就绪行为适当；两种原因不能互换以伪装研究或专业已完成。short_text 为 `status=NOT_APPLICABLE` 且 `reason` 非空，不伪造电话机器 PASS。

所有当前证据必须引用同版规则、九输入与候选。删缺案例、self-review、旧报告重封、历史证据冒充当前、核心语义未证明、来源/规则/候选路径或 SHA 漂移均 FAIL。合成测试仅验证接口边界，不宣称客户会话实测；生产 validator 没有 synthetic 绕过开关。

## schema 3：经审计的电话核心修订

schema 2 要求电话核心（SKILL.md 自“## 启动”起的内容、电话契约、Profile、packet 校验器）与历史合格版本逐字节一致。确需修改电话核心时，使用 schema 3；schema 1、2 的逻辑与含义不变。

manifest 增加：

```json
"telephone_core_revision": {
  "revision_id": "...", "reason": "...",
  "affected_modes": ["follow_up_call"],
  "changed_files": [{"path": "当前文件绝对路径", "before_snapshot": {"path": "...", "sha256": "历史合格SHA"}, "after_sha256": "当前SHA"}]
}
```

发布门要求：

- 每个改动过的电话契约、Profile 或 packet 校验器都必须登记。`before_snapshot` 的 SHA 必须等于历史合格版本（旧 manifest 的 `corpus_rule_files` / `current_validator_sha256`），`after_sha256` 必须等于当前文件。
- 未登记的改动、登记了却没改动的文件，都判 FAIL。
- SKILL.md 的 telephone_core 在 schema 3 中仍须与历史快照逐字一致。
- 影响审计必须写 `scope_classification.telephone_core_revised=true`、`telephone_core_revision_id`，以及与 manifest 一致的 `telephone_core_revision_affected_modes`，并给出一条 `scope="telephone core revision"` 的判断：`historical_evidence_applicable=false`，且 `tests_required` 非空。
- 当前九案中，`affected_modes` 的每个模式至少要有一个机器 PASS 的 `phone_packet` 实际使用该模式；只有必然 FAIL 的未就绪候选不算实测了修订后的放行路径。
- 历史 510 编码与五折重放只覆盖修订以外的部分。修订部分只由当前盲测、独立业务审查和机器验证覆盖。
