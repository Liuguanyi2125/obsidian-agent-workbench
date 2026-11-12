# 北冥篇幅目标控制契约

版本：`LENGTH_CONTROL_20261018_V1`

用户于 2026-10-18 反馈：测试用户要 260 页的报告写成了 350 页，要 30 页的报告写成了 10 页。篇幅跑偏的根本原因是写作前没有把页数目标换算成逐章字符预算，写作中不跟踪，成稿后也不按实际页数核对。本契约把篇幅目标变成一道可测量的门 `LENGTH_TARGET_FIT`，适用于北冥全部文种。

## 1. 冻结篇幅目标（订单阶段）

客户或用户给出页数或字数时，在《交付规格卡》登记 `length_target`：

```json
{
  "unit": "pages",
  "target": 260,
  "tolerance_pct": 10,
  "source": "client_order",
  "source_detail": "客户微信原话：大概260页",
  "count_scope": "whole_document"
}
```

- `unit`：客户说“页”就用 `pages`，说“字”就用 `chars`，不自行换算单位后登记。
- 允许偏差默认 ±10%，且不小于 ±2 页；客户给出明确范围（如“250—270 页”）时，改用 `min`/`max` 登记原话范围。
- `count_scope` 默认 `whole_document`，即 WPS 导出 PDF 的总页数（含封面、目录、附表）。客户明确说只算正文时登记 `body_only`。
- 客户没有给篇幅时，按《交付规格卡》中同稿型、同用途的已确认成稿或文种模板确定一个目标并登记来源，不得不设目标。项目建议书标准模板约 22 页，不能写成数百页。
- 底稿修订任务（`operation=revise_client_base`）如果没有另给篇幅，`length_target` 默认取底稿的 WPS 页数，容差 ±15%，`source=client_base_draft`。表格数不得超过底稿表格数加用户明确要求新增的数量（22-3）。
- 只后台运行时没有 WPS 页数。`check --pdf-source libreoffice` 在范围内只给 `NOT_VERIFIED`，交付说明照实写“页数为后台渲染估计”，不得写成已达标（19-D04）。
- 正式完整可研的有效正文 35000 字符下限继续有效。页数目标换算后低于该下限时，`plan` 会报 `CONFLICT_FS_MIN_BODY`，写作前告诉用户，由用户决定改篇幅目标还是改报告模式，不自行取舍。

## 2. 换算逐章预算（大纲阶段）

大纲冻结时运行：

```bash
python3 beiming-delivery-qa/scripts/validate_length_target.py plan --spec length_spec.json --out-json length_budget.json
```

- `fixed_pages` 登记封面、目录、附表附图等不随正文伸缩的预计页数。
- `chars_per_page` 是每页非空白字符数。首次渲染前用默认估算：正式工程稿（仿宋 14 pt、1.5 倍行距）约 500，商业计划书、融资计划书约 650；表图多的稿件应调低。有同版式的前稿时，用前稿实测值。
- `chapters` 给每章一个权重，权重按决策风险和章节功能分配（见《章节预算表》），脚本把正文字符按权重分到各章，各章合计等于正文总预算。
- 《章节预算表》的“有效字符范围”列直接采用脚本输出的 `min_chars`—`max_chars`，不另估一套。

## 3. 写作中逐章跟踪

每写完一章，对当前 Markdown 草稿运行：

```bash
python3 beiming-delivery-qa/scripts/validate_length_target.py draft --spec length_budget.json --markdown 正文.md
```

已写完的章节偏离本章预算超过 15% 时，先修这一章，再写下一章。分多轮生成的长报告必须每轮核对累计字数，不能写完全文才发现偏了几十页。

## 4. 渲染后核对页数（正式文件阶段）

形成 DOCX 并由 WPS（或 Word）导出 PDF 后运行：

```bash
python3 beiming-delivery-qa/scripts/validate_length_target.py check --spec length_budget.json --docx 报告.docx --pdf 报告.pdf --pdf-source wps
```

- 实际页数在允许范围内才记 `LENGTH_TARGET_FIT=PASS`。LibreOffice 等预览页数只能作调整参考，脚本记 `NOT_VERIFIED`，不能放行。
- 超出或不足时，脚本按本稿实测每页字符数算出需要增删的字符数，并列出偏离最大的章节。按这个清单逐章修改，再重新导出、重新核对，直到 PASS。
- 第一次渲染后，用实测的 `measured_chars_per_page` 更新预算，再做后续调整。

## 5. 只能改内容，不能改版式

- 篇幅不足时，补本章缺少的论证、数据、方案比较和必要表图；不得用重复段落、套话、空表、大段政策原文或无关背景凑页。
- 篇幅超出时，先删跨章重复、套话、作者说明和不属于本章主责的内容，再压缩次要细节；不得删除决定性条件、财务口径、风险或文种必需章节。
- 不得为凑页数或压页数改字号、行距、页边距、表格字号，不得插空白页、空段推页或缩放图片。版式仍按各文种 profile 和对应校验器执行。

## 6. 放行

`LENGTH_TARGET_FIT` 属于 C 门（交付完整性与文件形态）。报告需绑定当前 DOCX/PDF SHA；文件改动后旧结果失效，重新核对。篇幅达标不能抵消内容、事实、财务或版式门的失败，内容门通过也不能抵消篇幅失败。
