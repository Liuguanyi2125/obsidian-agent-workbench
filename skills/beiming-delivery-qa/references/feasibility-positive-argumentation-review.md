# 可研全文正向论证审阅工件

## 目的

`validate_client_clean_copy.py`只执行字面后台扫描，其PASS统一称为`CLIENT_CLEAN_LEXICAL_PASS`，不具备发布资格。可研在生成Word前必须运行`validate_feasibility_positive_argumentation.py`，把全文否定/说明式信号转成逐项可追溯的人工审阅工件。

## 生成审阅模板

```bash
python scripts/validate_feasibility_positive_argumentation.py \
  --candidate 客户洁净稿.md \
  --visual-manifest visual_manifest.json \
  --feedback-revision 2 \
  --init-review positive_argumentation_review.json
```

此命令固定返回FAIL，直到审阅完成。`visual_manifest.json`按1—N列出全部视觉资产的路径/SHA，并列出生成器或可见图文登记源的路径/SHA；验证器重新读取所有文件并自动推导视觉数量。模板绑定当前候选、视觉清单及补充来源SHA，并列出每个信号的章节、行号、原句和稳定`finding_id`。

```json
{
  "schema_version": "1.0",
  "assets": [
    {"id": 1, "path": "/absolute/path/figure-1.png", "sha256": "..."}
  ],
  "visible_text_sources": [
    {"path": "/absolute/path/build_report.py", "sha256": "..."}
  ]
}
```

资产编号必须严格连续，路径必须存在且SHA一致。最终发布时，`validate_master_regression_artifacts.py`再把审阅的视觉资产数量与DOCX实际媒体数量对账，数量少报同样FAIL。

## 逐项处置

当前仍存在的每个信号只能采用三种处置：

- `centralized_condition`：只允许位于风险、应急、决策条件或13.10下一阶段成果表；填写具体原因。
- `legal_financial_exception`：只允许真实法定要求、负向财务结果、应急停业、合同范围或专业条件；`exception_type`使用`statutory_requirement`、`financial_negative_result`、`emergency_stop`、`contract_scope`或`professional_condition`。
- `not_frontstage`：只允许补充生成器中不会进入客户可见文件的代码或日志文字。

需要正向改写的句子先修改候选源，再重新生成审阅模板；当前正文中仍存在的信号不得标记为`rewrite`后强行放行。每项`status`必须为`closed`，`reason`说明保留功能。

审阅顶层必须填写：

- `author_id`与`reviewer_id`，二者必须不同；
- `reviewer`及`reviewer_independence_attested=true`；
- `reviewed_full_text=true`；
- `reviewed_from_start=true`；
- `argumentation_voice_status=PASS`；
- `positive_argumentation_status=PASS`；
- `user_feedback_regression_status=PASS`；
- `visual_text_review_status=PASS`。
- `visual_artifact_count`与实际图表/图片数一致，`reviewed_visual_artifact_numbers`严格覆盖`1—N`；存在视觉资产时必须绑定生成器或可见图文登记源。

## 验证

```bash
python scripts/validate_feasibility_positive_argumentation.py \
  --candidate 客户洁净稿.md \
  --visual-manifest visual_manifest.json \
  --feedback-revision 2 \
  --review positive_argumentation_review.json \
  --json-output positive_argumentation_result.json
```

候选或补充来源SHA变化、反馈版本不一致、漏审任何信号、只检查修改页、可视文字未复核、审阅人缺失或四项人工状态任一非PASS，结果均为FAIL。最终`validate_feasibility_hard_rules.py --release`还必须接收`fs_positive_argumentation`门；缺门自动失败。

## 受控生成Word

可研Word生成命令统一由守卫脚本执行，不直接调用构建器：

```bash
python scripts/guard_feasibility_word_generation.py \
  --candidate 客户洁净稿.md \
  --review positive_argumentation_review.json \
  --visual-manifest visual_manifest.json \
  --feedback-revision 2 \
  -- python build_report_docx.py
```

守卫直接对实际候选重新运行字面扫描，并重新读取视觉清单、审阅工件和全部补充可见文字，再执行正向论证验证。任一绑定或人工门失败时不启动构建器；通过后向构建器传入当前候选SHA、审阅SHA、视觉清单SHA、反馈版本和门控令牌。项目构建器应检查这些环境变量，拒绝无令牌的直接调用。该令牌用于防止误调用，不作为对抗本机恶意进程的安全凭证；正式发布仍由全量硬门和最终DOCX媒体数量对账约束。

## 固定回归反例

- “数据反映区域农产品供给基础，但不直接等同于本项目租赁需求。”
- “18元/平方米·月和60%出租率不能写成区域市场均价或已实现出租率。”

上述句子即使获得`CLIENT_CLEAN_LEXICAL_PASS`，也必须被正向论证门拦截。推荐改为区域需求支撑、招商调查动作、基准经营情景和参数校准安排。
