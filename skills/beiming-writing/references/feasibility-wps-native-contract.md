# 北冥可研｜Word与WPS原生签发契约

2026-10-03颜色边界补充（正式工程稿）：图片和图表（含图内图例、标注）可以使用彩色；全部文档文字保持黑色。表格表头和隔行不设底色（见 `table-palette-contract.md`），表头黑字加粗。页面背景、装饰线、题注、来源说明、表格边框和页眉页脚只用黑白，无色处理不改变字体、字号、目录、页边距、表格角色和论证要求。

版本：`FS_WPS_NATIVE_20260923_V6`。本契约只适用于可研，优先于其他文种的通用Word字体标准，并与`feasibility-default-format-contract.md`及`FS_USER_FORMAT_20260923_V3`共同执行。

2026-10-03：所有可研另统一读取 `FS_UNIVERSAL_REFERENCE_TEMPLATE_20261003_V1`；本契约负责 WPS 原生证据和机器版式检查，项目形态 overlay 不能绕过这些通用门。

## 一、证据分层

| 证据 | 可以判断 | 不可以判断 |
|---|---|---|
| OOXML结构 | 样式/直接格式、字体字号、缩进、表内对齐、分节、图片尺寸、批注修订和字段 | WPS真实分页、字体替换后的字宽、浮动对象最终位置 |
| LibreOffice渲染 | 明显裁切、重叠、方向候选和技术预检 | WPS页数、目录页码、真实中文换行和最终签发 |
| WPS文字PDF | 当前WPS物理页、字体外观、目录、横竖页、表图、浮动对象和打印观感 | 不能替代事实、财务和专业正确性 |
| WPS纯图PDF | 页面外观、裁切、方向、留白和清晰度 | 字体嵌入、文本检索/复制、目录字段、字符回退和无障碍文本层 |

DOCX缓存页数、LO页数和WPS页数分别记录。当前视觉真源是WPS物理页；缓存和LO不能签发。

## 二、固定样式

```yaml
format_profile_id: FS_USER_FORMAT_20260923_V3
cover_font_exempt: false
all_visible_text_color: "000000"
all_visible_text_font_family: 仿宋
body_font_size_pt: 14
body_alignment: both
body_line_spacing_multiple: 1.5
heading_1_font_size_pt: 16
heading_2_font_size_pt: 15
heading_3_font_size_pt: 14
heading_1_alignment: left_text_area
heading_2_alignment: left_text_area
heading_1_page_break_before: true
toc_outline_range: 1-2
heading_1_left_indent: 0
heading_2_left_indent: 0
body_first_line_indent_chars: 2
regular_body_table_font_size_pt: 12
dense_body_table_allowed_sizes_pt: [12]
financial_appendix_wide_table_font_size_pt: 12
financial_appendix_narrow_table_font_size_pt: 12
table_paragraph_first_line_indent: 0
table_paragraph_hanging_indent: 0
table_paragraph_left_indent: 0
table_paragraph_right_indent: 0
table_paragraph_alignment: left
figure_paragraph_indent: 0
figure_frame_scope: within_current_section_text_area_and_binding_safe_zone
generated_figure_font_family: 仿宋
generated_figure_min_print_text_pt: 10.5
portrait_margins_mm: [top_27, bottom_25, left_30, right_25, header_13, footer_13]
landscape_financial_margins_mm: [top_15, bottom_15, left_25, right_25, header_8, footer_8]
```

- 封面、目录、各级标题、正文、表格、题注、页眉页脚，全部显式绑定黑色000000仿宋；ASCII、数字和符号字体也不得回退为Calibri/Times New Roman。
- Heading 1/2左齐当前section版心，零首行和零左右缩进；标题与后文保持连续。
- Heading 1显示“第X章 标题”并设置`pageBreakBefore=true`；禁止用空段、回车或Tab推章。章号由自动编号或构建器稳定生成，目录只显示1—2级并在WPS刷新字段。
- 普通正文使用真实`w:firstLineChars=200`，清除冲突`firstLine`；不用空格或Tab模拟。
- 三级以下字号由任务模板冻结，但不得大于一级/二级或与正文混淆。

纵向A4统一上27、下25、左30、右25 mm，页眉/页脚距边界13 mm；横向财务附表统一上/下15、左/右25 mm，页眉/页脚距边界8 mm。页数和目录页数随内容自然变化，不固定为101页或4页。

## 三、表格

正文决策表、密集管理表、财务宽表及窄表统一12pt仿宋，表内文字（含表头）全部为黑字；表格角色继续用于内容与版面判断，不产生缩小字号例外。

1. 每个单元格内每个段落的首行、悬挂、左右缩进全部为0，`w:jc=left`；表头、文字、数字、金额、比例、日期和单位全部左齐。
2. 表格本体`tblInd=0`，外边界不压入装订区。
3. 列宽按内容分配，短字段窄、说明字段宽；固定行高不得截字。
4. 跨页长表重复表头，必要时标“续表”；表题、表头和首批数据不得分离。
5. 表前说明比较目的/口径，表后接单位、来源和决策结论；正文不复述整张表。
6. 风险、设备、投资、进度、竞品和财务等统一字段适合表格；背景、必要性、机理和结论仍由连续段落承担。
7. 表头、隔行不设底色（`table_palette` 取无色固定值）。表头文字黑色加粗、黑色边框清晰；首行重复，每行设置不跨页拆分。表头靠加粗、重复标题行和边框与正文区分，须在 WPS 打印预览和黑白打印中核对。

## 四、图片与生成图

- 图文统一“上文下图”；说明与图优先同页，跨页时文字在前页末、图在次页首，中间不插无关内容。
- 图片段落零首行、零左右缩进。图框按当前section的`pageWidth-leftMargin-rightMargin-gutter`计算，不越页边距和装订安全区。
- 满版心使用适配画布并保持比例；可裁去无效白边或软件UI，不横向拉伸或纵向压缩。图与图题优先同页，图题14 pt黑色并统一左对齐。
- 行内对象优先；浮动对象必须在WPS检查锚点、环绕、跨页漂移和重叠。
- 自制数据图、架构图、拓扑图、流程图中文使用仿宋，按Word最终缩放后的打印尺寸不小于10.5pt；线条、箭头、单位、图例和来源在100%打印比例下清晰。
- 流程/组织/关系图连线不穿框、穿字或交叉歧义；箭头方向对应真实流程、汇报关系或数据流。

## 五、横向节

真实宽表无法在纵页以清晰字号和合理换行排下时，进入独立横向分节。不能靠越界、压装订区或过度缩字强塞。

横向节的最小完整单元为：

`所属一级/二级标题 → 表前说明 → 表题 → 宽表 → 单位/来源 → 直接解释/结论`

1. 标题和说明随首张宽表进入横节，不孤置在前一张纵页。
2. 横表利用横向版心；转横后仍满足打印字号和重复表头。
3. 表后空白优先由直接说明、来源和结论填充；表后空白优先于表前空白处理。
4. 直接论证完成后，从下一小节/功能单元恢复纵向。
5. 横向页页眉页码方向、位置和装订顺序保持一致。

“纸张已经横向”不等于通过。横表只占上部、下方大空白而说明转回下一张竖页时，`WPS_LANDSCAPE_MIN_UNIT_FIT=FAIL`与`OFF-R03=FAIL`。

## 六、低密度与联页

先识别页面角色，再判是否可无损重排。

### 直接失败

- 除页码外全空的普通正文页；
- 单行/两行正文、单行/三行尾表独占一页；
- 孤题、孤表头、只有少数续表行且无合法原因；
- 横表后大空白而直接说明在下一页；
- 连续“一张小表占一页”的低密度附件；
- 附件介绍/清单近空且可并入前页。

### 角色例外

完整封面、依法要求的独立签章/审批表、经设计的章起页和自然文末可低密度，但必须登记`page_role`、依据和不可合并理由。任意自由文本理由不能自动放行。

### 联页检查

逐页比较页尾与下一页页首，数字+单位、日期/年份、复合词、主体名称和页首“的/等/量/率/额”等孤续文必须为零或有逐项例外。完整句自然跨页不误杀。

## 七、附件方向

附件图片按主体、日期、来源、支持主张和保密范围索引。横向扫描件旋正或进入横向页；不能侧放在纵页要求读者旋转装订报告。重复、模糊、无关、身份不明或不宜公开的附件记录排除理由。

## 八、WPS身份与反馈失效

每次签发必须绑定：

```yaml
format_profile_id: FS_USER_FORMAT_20260923_V3
format_profile_sha256: ""
table_role_manifest_path: ""
table_role_manifest_sha256: ""
feedback_revision: 0
candidate_docx_path: ""
candidate_docx_sha256: ""
wps_evidence_path: ""
wps_evidence_sha256: ""
wps_export_receipt_path: ""
wps_export_receipt_sha256: ""
wps_export_pdf_path: ""
wps_export_pdf_sha256: ""
wps_pdf_mode: text | image_due_restricted_font
wps_native_page_count: 0
rendered_page_count: 0
rendered_page_range: 1-N
page_manifest_sha256: ""
page_manifest_path: ""
renderer_name: pdftoppm
renderer_path: ""
renderer_sha256: ""
render_dpi: 144
reviewed_page_range: 1-N
all_pages_reviewed: true
reviewer: ""
reviewed_at: ""
font_embedding_status: PASS | NOT_ASSESSED
text_search_copy_status: PASS | NOT_ASSESSED
wps_review_status: PASS | REVISE | FAIL
```

- 页图必须严格连续1—N，数量与WPS PDF页数一致；缺中间页直接失败。
- 每张页图在`page_manifest`中登记绝对/可解析路径和SHA；验证器重新读取WPS PDF、manifest与每张页图复算，文件缺失、SHA漂移或PDF页数不等于1—N均失败。
- WPS PDF用真实解析器读取页树、MediaBox、Creator和文本层；Creator必须包含WPS。DOCX除目录缓存与页眉页码外的封面、全部正文段落、表格单元格、图表题注和Heading 1形成有序内容块指纹，必须100%按序出现在PDF文本层；同项目旧版、只保留封面/章名或删正文PDF不得通过。验证器以绑定路径/SHA的`pdftoppm`按144 dpi现场重渲染当前PDF，与manifest页图逐页精确比较；手工PDF、1×1占位图或其他PDF页图不得通过。
- 发布门另物理绑定当前DOCX与`validate_feasibility_word_layout.py`报告的路径/SHA；表格角色清单、WPS证据或Word报告缺失时，自报字段全部为PASS也不得签发。
- PDF必须由`scripts/export_feasibility_wps_pdf.py`受控导出：脚本制作当前DOCX的唯一工作副本并核对同SHA；macOS调用WPS原生“输出为PDF”界面，Windows调用官方`kwps.application`自动化对象及`Document.ExportAsFixedFormat(..., 17)`。两端均记录源/工作副本/PDF路径与SHA、导出时段、脚本SHA、平台、WPS版本、可执行文件路径/SHA和平台预检；Windows完整运行验收还必须实际完成一次中文与空格路径DOCX的PDF导出，不得只验证COM注册。发布门校验`FS_WPS_EXPORT_RECEIPT_20260826_V1`；相同文本但不同DOCX SHA的旧PDF不得复用回执。
- 纯图PDF必须把字体嵌入、检索、复制和字段状态记`NOT_ASSESSED`；写成PASS即`WPS_IMAGE_PDF_EVIDENCE_SPLIT=FAIL`。
- DOCX、WPS PDF、页图、字体、字段、附件、反馈版本或任一SHA变化，旧视觉PASS立即作废，从第1页重新验收；“未变化页像素相同”不能继承旧PASS。

## 九、机器与人工分工

机器检查格式profile、字体/字号声明、Heading 1结构化另页、目录1—2级、正文缩进、表格统一12pt字号/重复表头/行不拆分、图片边界、分节方向和页边距、批注修订高亮、页图连续、反馈/SHA绑定和可检索性。

人工检查图表是否支撑正文、宽表是否真正需要横排、页面角色、横表后解释、生成图打印字号、目录页码、浮动对象和整稿正式观感。机器PASS不能替代WPS人工1—N页结论。

新稿统一采用V3。V1/V2仅接受显式历史实物审计；历史审计结果不能成为新稿RELEASE_PASS，所有历史路径保持release_eligible=false。正式工程语体另读共享formal-engineering-writing-contract.md，执行真实DOCX语体和格式门。

## 十、只后台运行与 WPS 回存文件（2026-11-03）

**只后台运行**
- 用户要求只在后台运行（`execution_surface=background_only`，定义见 `runtime-portability.md`“只在后台运行”）时，第八节的 WPS 导出和人工 1—N 页验收不执行。
- 发布门记 `BLOCKED_BY_USER_BACKGROUND_POLICY`。交付件状态是 `REVIEW_COPY_NOT_NATIVE_VERIFIED`（审阅稿，未经 WPS 原生验收），可以交付，但不得写成签发。
- LibreOffice 页图仍按第一节，只作预检证据，但必须逐页看完，并登记 SHA。页图用 `beiming-delivery-qa/scripts/render_docx_background.py --page-images` 生成，结论须是 `RENDER_PASS` 或 `RENDER_PASS_FONT_SUBSTITUTED`；`RENDER_FAIL_CJK_LOST` 说明中文没渲染出来，这样的页图不能当证据。
- 用户之后同意补一次前台导出时，按第八节从第 1 页重新验收。（01-2、02-4、03-2、04-10、15-13）

**修改 WPS 回存的 DOCX**
用户或 WPS 保存过的 DOCX，样式 ID、书签名和目录字段结构可能被 WPS 重写。修改这类文件时：
- 用样式名或大纲级别识别标题，不用硬编码的样式 ID（如 `Heading1`、`1`）或书签名。
- 修改前先把文件里实际存在的样式表、书签和 TOC 字段列出来。
- 不得用固定长句做字符串匹配后替换。匹配不到时停下来列出差异，不要退而整段重写。
- 更新目录后，抽查目录里有没有把页码和标题号拼在一起（如“4038”）。（01-11、01-12、03-18）

**目录页码口径**
- 目录页码一律指页脚印刷页码，不是 PDF 物理页序号。
- 封面、目录不编页码，或用罗马数字编页时，核对目录要先换算成印刷页码。（01-13）
