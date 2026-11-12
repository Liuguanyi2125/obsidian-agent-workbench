# 正式工程独立审阅记录

生产契约：`FORMAL_ENGINEERING_REVIEW_20260927_V2`。本记录扩展既有五组 `overall`，用于回查独立审阅者对当前正文的章节判断，不新增正文语义自动评分器。

## 生成与身份

先运行 `beiming-delivery-qa/scripts/validate_formal_engineering_copy.py` 取得当前输入 SHA、真实段落编号、`chapter_inventory` 和空 `review_template`，再由实际独立审阅者阅读完整输入后填写。`author_id` 使用本次作者身份，`reviewer.id` 和 `reviewer.run_id` 使用真实审阅身份及运行标识；独立标志不能替代独立阅读。测试中的 fixture 身份仅为合成夹具，不能用于生产审阅。

`scope_paragraphs` 枚举全部当前段落。五组 `project_judgment`、`mechanism`、`implementation_actions`、`claim_state`、`numeric_boundaries` 均保留 `status`、`rationale`、`anchors`，增加非空 `chapter_judgments`。组内登记与该判断相关的实际章节，五组登记的并集覆盖全部有正文的章节；一章可承担多个任务，同组同章只登记一次。章节编号来自当前输入，不从模板或参考报告复制。

一个章节判断的结构如下，所有示例内容均为结构说明，正式记录应由真实阅读产生：

```json
{
  "chapter_id": "p0012",
  "status": "PASS",
  "topics": ["engineering"],
  "observation": "所读内容及其支持或遗漏的具体事项",
  "rationale": "上述内容为何支持或限制本组判断，仍有哪些决定条件",
  "anchors": [{"paragraph_id": "p0014", "quote": "当前该章正文中的真实引文"}],
  "source_state": "documented",
  "source_references": [{"source_id": "真实来源名称或编号", "locator": "图号、页码或来源条目"}]
}
```

`topics` 为 `overview`、`necessity`、`engineering`、`operations`、`conclusion`、`other` 中的实际任务。可研须覆盖前五项；工程实施专项只固定要求 `engineering`，其他任务按真实委托登记。不得把所有主题标签贴在无关段落上制造覆盖。各锚点须属于所登记章节的正文或表格等内容，仅引用标题不能支撑章节判断。

`source_state` 取 `documented`、`assumption`、`proposal`、`unresolved`、`not_applicable`。已形成依据的判断登记真实 `source_id` 与定位；其他状态填写 `limitation`，写清假设、拟议安排、待确认条件或不适用理由。未确认条件仍可以支持有条件的正文判断，审阅 PASS 不表示该条件已经落实。程序核对字段与定位记录存在，外部来源及其适用性仍须实际审阅。

## 理由与扫描候选

理由应能解释所读锚点与该项判断的关系，指出足够的依据、欠缺内容或条件。机器只检查观察和理由字段存在；不以最少字数、关键词、句式或图表数量推断理由实质。审阅者负责判断正文与理由是否充分，不能复制一句万能理由完成全部章节。

`signal_dispositions` 逐项绑定当前 `signal_id` 及包含命中文字的 `anchor`，并记录 `observation`、`rationale` 和来源状态。确需修改时填写 `action=revise`，保存正文后重新扫描和审阅。已确认真实含义及依据、决定保留时填写 `retain_reasoned`；必要数值边界、技术事实或规范引文仍可用 `retain_exception` 及对应 `exception_type`，规范引文另列 `source_reference`。保留理由须针对该段，任何一种 action 均不能批量豁免未读候选。程序不因一个词出现就证明该段错误，也不证明审阅者保留该词的判断正确。

## 兼容与效力

函数接口为 `validate(path, review=None, document_type="implementation_plan", *, historical_review=False)`。新生产默认要求 V2 及章级记录；只有旧五组总体 PASS 的记录会返回缺少当前审阅，不能借旧语言 PASS 发布新稿。

显式 `historical_review=True` 或 CLI `--historical-review` 可复核没有 `review_contract` 的旧记录，保留其原五组、身份、全文锚点和 SHA 校验。这仅用于历史实物，不迁移为 V2 生产依据，不省略原文种、事实财务、原生全页审阅或格式验收。所有模式的 `release_eligible` 均为 `false`。

机器 PASS 表示声明、版本、范围、锚点和理由记录满足接口；它不证明身份声明真实、工程技术成立、独立阅读充分、来源正确或正文语义优良。生产结论仍由真实独立审阅与原有交付质检共同形成。
