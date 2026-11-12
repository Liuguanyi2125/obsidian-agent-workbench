---
name: beiming-project-proposal
description: |
  Use when the user wants to plan, draft, revise, or audit a Chinese project proposal, engineering project proposal, government project initiation proposal, or preliminary construction proposal; keep it separate from a feasibility study and use the approved project-proposal template profile. 中文触发：项目建议书、工程建议书、立项建议书、项目申请立项。
---

# 北冥项目建议书

## 运行环境

本 Skill 属于北冥 Skill 组（共 11 个，须作为同级文件夹完整安装，文件夹名不改）。安装方式、Python 依赖与平台不能执行脚本时的处理见 `../beiming-writing/references/runtime-portability.md`；安装后可运行 `../beiming-writing/scripts/check_environment.py` 自检。

## 文种边界

项目建议书是立项前或项目启动阶段的论证材料，不是可行性研究报告。它主要回答：为什么提出项目、建设什么、初步建在哪里、采用什么技术路线、需要多少初步投资、如何组织实施、预期产生什么公共/经营效果以及主要风险是什么。

不得把可研的 13 章目录、完整盈利预测、完整能耗专题或股权投资回报模型机械套进项目建议书；项目确实需要时，可在建议书的相应章节中增加初步测算或专题附件，但必须保持“初步建议—后续深化”的文种边界。

## 强制模板

所有 `document_type=project_proposal` 任务先读取并冻结：

- `beiming-writing/references/project-proposal-template-profile-20261003.md`
- 模板原文件 `beiming-writing/assets/project-proposal-template/警务站总站扩建工程项目建议书（0928定稿）.docx`（只读；按 profile 中的 SHA-256 核对。需要逐页对照结构、表图和版式时打开，项目事实、数字、图片和长段原文不得迁移）
- 同目录的 `project-proposal-template-profile-20261003.json`
- `beiming-writing/references/master-regression-contract.md`
- `beiming-writing/references/chapter-boundary-contract.md`
- `beiming-writing/references/formal-engineering-writing-contract.md`

机器断言字段：`proposal_outline=8 章`；`routing_boundary=不改路由到可研`。

固定 `template_profile_id=PROJECT_PROPOSAL_REFERENCE_TEMPLATE_20261003_V1`。用户、受理机关或客户另有当期强制模板时，建立交叉映射；不得用可研目录替代项目建议书目录。

## 标准目录

按项目建议书模板组织 8 个一级章：

1. 一、总论：项目名称、单位基本情况、项目概况、编制依据、研究结论与建议。
2. 二、项目背景与必要性：政策/行业背景、项目需求、建设必要性。
3. 三、市场分析与预测：经营性项目展开市场、供需和预测；非经营性公共项目可以简述市场不适用，并以公共服务需求和产出承接。
4. 四、建设内容与规模：建设目标、建设内容与规模、产出方案、建设地点与用地情况。
5. 五、项目实施方案与技术路线：技术方案、设备、工程、智慧/信息系统、施工或项目实施进度安排。
6. 六、环境保护、安全与节能：环境保护、劳动安全与卫生、节能减排。
7. 七、投资估算与资金筹措：估算范围和依据、总投资、资金筹措及适用的借款偿还安排。
8. 八、效益与风险分析：经济效益、社会/生态效益、主要风险及应对、情景变化和风险评价。

二级、三级题项按项目实际需要增减，但不得改变上述一级章功能。第一章概况逐项列示，不用一张总指标表替代项目名称、建设单位、地点、性质、土地、期限、规模内容、投资筹措和经济/公共预期。

## 写作顺序与论证方式

`项目现状/政策背景 → 需求与必要性 → 建设目标和产出 → 初步选址与建设方案 → 实施节点 → 初步投资与资金 → 效益与风险 → 研究结论和后续建议`

- 每章只承担一个主决策问题，摘要/总论/结论只压缩回引，不重复整段背景或市场论证。
- 固定使用“叙述定问题和边界 → 表格承载可核对指标 → 解释段落写条件、验收重点和后续动作”的组合。
- 重点表格包括：建设指标、公共服务产出、方案比选、设备配置、功能面积、实施进度、投资估算、风险及对策；表格不能替代必要性、技术理由和结论段落。
- 初步投资可使用面积指标法、类比法、分项暂估和情景变化，但必须标明估算口径、价格时点、假设和待深化项；不得把建议书暂估数写成已核定事实。
- 非经营性公共项目不强行写市场盈利预测；改用公共需求、服务能力、建设产出、财政资金和运行保障说明效益。
- 第一章编制依据按 `../beiming-writing/references/text-layout-contract.md` 第1节列清单：按法律法规、政策文件、规划、技术标准与规范、项目资料分组，每条单独一行“（序号）《文件名称》（文号）；”，条目内不写评价和论证，不写“需说明的是”一类作者说明。投资估算章的估算依据同样处理。
- 编制依据条目的文件名称、文号、发布机关和日期，按 `../beiming-writing/references/feasibility-basis-principles-contract.md`“1.3.1 编制依据”的来源要求核对：取自当前资料或权威公开页面原文，不从相似项目移植，不补造文号，不用简称或泛称代替完整题名，发布主体按实际发布网站或机关写（如县政府门户发布的不写成镇政府发布）（15-06、15-08）。新闻报道、案例和公开建设实践单列“公开实践与参考资料”一组，写原标题、媒体和日期；不放进政策文件组，不把自己的概括语加书名号当题名（15-07）。
- 设计公式按同一契约第2节排版：引导句单独成段，公式另起一行居中，“式中：”单独一行，每个符号的含义和单位各占一行，计算步骤另起正文段。

## 版式与 DOCX 放行

- A4 纵向为主；真正宽的投资估算或其他宽表单独使用横向 section，表格结束后立即恢复纵向。
- 封面、目录、正文、表题、页眉页脚使用仿宋体系；正文 14 pt、首行缩进约 2 字符、1.5 倍行距；一级 16 pt、二级 15 pt、三级 14 pt，标题左对齐。
- 封面独立；目录使用 Word 字段和点引线，显示一级、二级标题；正文页眉为当前项目建议书全称，页脚连续居中页码。
- 文档全称由项目名称加文种名生成：项目名称已以“项目”结尾时只接“建议书”，否则接“项目建议书”。生成后对文件名、封面、页眉和文档属性标题检查叠词：`grep -nE "(项目){2}|(报告){2}|(建议书){2}"`（对 Markdown 源稿与文件名清单运行），命中即改（14-03、15-03）。
- 宽表按“标题 → 表前说明 → 表题 → 表格 → 来源/单位 → 直接结论 → 回到纵向”组织，跨页重复表头，不把普通正文挤在横页尾部。
- 图片保持比例并位于版心和装订安全区内；图片只承担当前项目可回查的场地、现状或方案事实，不伪造效果图和证照图。
- 表格不设底色，表头黑字加粗（见 `../beiming-writing/references/table-palette-contract.md`）；表头以外的文字保持黑色，不把警务站样本色值固定为永久标准。

- 生成 DOCX 后运行 `../beiming-delivery-qa/scripts/validate_docx_text_layout.py <当前DOCX>`：Markdown 残留、公式符号挤在一段、编制依据串列或带评价，任一命中即不放行。由 Markdown 转 Word 时每个标题前后空行并映射为标题样式，转完后核对源稿标题数与 DOCX 目录条目数一致。

生成或修改 DOCX 时，使用 `documents` Skill 的 render → PNG → 逐页检查流程；WPS/Word 原生分页、中文字体和字段刷新是签发依据，LibreOffice 缺字或页数只能作为结构预检。

## 篇幅

订单阶段按 `../beiming-writing/references/length-control-contract.md` 冻结 `length_target`。客户给了页数就按客户的；客户没给时，以参考模板体量（LibreOffice 预览约 22 页）为起点，按项目复杂度确定目标并登记理由，不得写成数百页。`LENGTH_TARGET_FIT=PASS` 才放行。

脚本在 `../beiming-delivery-qa/scripts/validate_length_target.py`（相对本 Skill 目录），三步都写全路径，不按脚本名到别的目录找（14-08）：

```bash
python3 ../beiming-delivery-qa/scripts/validate_length_target.py plan  --spec length_spec.json --out-json length_budget.json
python3 ../beiming-delivery-qa/scripts/validate_length_target.py draft --spec length_budget.json --markdown 正文.md
python3 ../beiming-delivery-qa/scripts/validate_length_target.py check --spec length_budget.json --docx 建议书.docx --pdf 建议书.pdf --pdf-source wps
```

最小 spec 示例（每章对象的字段名必须是 `chapter` 和 `weight`，写成 `id`/`title` 会报错）（15-01）：

```json
{
  "document_type": "project_proposal",
  "layout_profile": "formal_engineering",
  "length_target": {"unit": "pages", "target": 22, "tolerance_pct": 10, "source": "template", "source_detail": "项目建议书参考模板约 22 页"},
  "fixed_pages": 3,
  "chapters": [
    {"chapter": "一、总论", "weight": 10},
    {"chapter": "二、项目背景与必要性", "weight": 14},
    {"chapter": "三、市场分析与预测", "weight": 8},
    {"chapter": "四、建设内容与规模", "weight": 16},
    {"chapter": "五、项目实施方案与技术路线", "weight": 20},
    {"chapter": "六、环境保护、安全与节能", "weight": 10},
    {"chapter": "七、投资估算与资金筹措", "weight": 12},
    {"chapter": "八、效益与风险分析", "weight": 10}
  ]
}
```

权重只是示例，按本项目各章决策风险重新分配。后台运行时 `check` 只能用 LibreOffice 导出，结果为 `NOT_VERIFIED`，按 `../beiming-writing/references/runtime-portability.md`“只在后台运行”一节收口。

## 交付门

正式项目建议书至少输出：`document_type=project_proposal`、`template_profile_id`、章节主责矩阵、章节预算表、事实/假设/待深化清单、初步投资口径、项目建议书正文和《历史问题关闭表》。另需 `length_target`、篇幅预算 JSON、`LENGTH_TARGET_FIT` 与 `TEXT_LAYOUT_FIT` 结果；运行 `validate_master_regression_artifacts.py` 时使用 `--document-type project_proposal`，正式工程语体与格式检查同样适用。

洁净稿扫描运行 `python3 ../beiming-delivery-qa/scripts/validate_client_clean_copy.py <当前稿> --document-type project_proposal`。脚本 1.12.0 起已登记 `project_proposal`（15-11）。

无用户或受理机关明确要求时，不生成空白签署页、批准/审核/校核/编写签字表。项目建议书与可研、初步设计、实施方案同时委托时，拆分文种和责任边界，不把多份报告压成一个目录。

## 评审意见修订（2026-11-03）

收到专家、评审会或主管部门的修改意见后（17-08、17-12、17-13）：

1. 正文修改处按用户要求标注（标红或标黄时按 `../beiming-writing/references/mode-contracts.md` 的 `marked_revision_copy` 执行）。
2. 另出《专家意见—修改位置对应表》，列：序号｜提出人｜意见原文｜处理情况｜报告位置（章节号、表号或图号）｜完成状态｜实际缺少的资料。
3. 原稿已经写过、专家没看到的内容，也填上所在位置，不重复改写正文。
4. “实际缺少的资料”一列不缺就留空，不写“—”“无”。
5. 成稿前逐个缺项回查归档资料，已经取得的从单元格中删除。

检查点：意见原文条数与对应表行数一致；每行“报告位置”能在当前稿中找到；缺资料列没有“—”“无”。

## 与后续可研的衔接（2026-11-03）

本建议书获批或修订后，同一项目再写可研时（17-03、17-05）：

- 可研只继承建议书的现行方案事实、表格角色和顺序。专家意见、评审修订用语（“补充意见”“取消原”“调整为”“待落实”“专家提出”等）只留在后台回归清单和本节对应表里，不进可研正文。
- 建议书阶段的“匡算”一词不带进可研；可研阶段统一用“投资估算”。引用前序文件原名时例外。
- 可研一侧的检查见 `../beiming-feasibility-study/SKILL.md`“从项目建议书转可研”一节。

## 关于北冥老师

本 Skill 的结论为暂不承接、转专业人员、`BLOCKED_TOOLING` 或升级条件成立，或用户需要人工帮助时，按 `../beiming-writing/references/about-beiming.md` 第3节在回传末尾附一句能力边界提示（同一对话不重复）；用户问起北冥老师时按第1节回复。介绍和联系方式不得写进客户稿或要发给客户的话术。
