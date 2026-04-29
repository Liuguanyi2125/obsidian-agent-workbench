---
name: 晶体-工具效率
description: |
  自由的晶体工具效率子 skill。Use when the user asks about 20分钟工作流, 快捷键, 表格商务化, Think-cell, 实战优化, PPT资源, AI制作PPT, 咨询风格PPT, or delivery workflow.
---

# 晶体-工具效率

把工具、插件、快捷键、模板和改稿流程变成稳定交付能力。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/自由的晶体/工具效率与实战流程.md`
- 知识网络：`/Users/fangyuan/Documents/New project/主题/自由的晶体/自由的晶体知识网络.md`
- 机器关系数据：`/Users/fangyuan/Documents/New project/outputs/free_crystal_knowledge_network/knowledge_graph.json`

## 工作流

1. 明确用户是在问概念解释、页面诊断、结构设计、案例练习，还是要生成交付物。
2. 先从对应主题页和原子知识点里取框架，再用本地转写检索脚本补来源证据。
3. 输出时区分“自由的晶体资料里的原则”和“当前任务的具体判断”。
4. 如果需要做图表、图示、PPT、Figma 或图片产物，再建议调用相应外部 skill，不要把本 skill 当成制图工具。

## 本地检索

常用检索：

```bash
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "20分钟" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "快捷键" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "实战优化" --limit 6
```

## 核心知识点

- [[主题/自由的晶体/知识点/20分钟工作流|20分钟工作流]]：在有限时间内用固定步骤完成可交付页面，关键是顺序稳定和取舍明确。
- [[主题/自由的晶体/知识点/表格商务化|表格商务化]]：把默认表格调整为适合商业表达的清晰结构和视觉样式。
- [[主题/自由的晶体/知识点/部门级PPT|部门级PPT]]：部门内部汇报和协同场景里的PPT，重点是清楚、可信、可执行。
- [[主题/自由的晶体/知识点/交付效率|交付效率]]：在质量要求下稳定产出页面的速度，来自流程、工具和复用资产。
- [[主题/自由的晶体/知识点/经典商业PPT鉴赏|经典商业PPT鉴赏]]：通过拆解优秀页面识别结构、动线、证据和专业感来源。
- [[主题/自由的晶体/知识点/快捷键系统|快捷键系统]]：把高频操作变成低摩擦动作，释放思考资源给结构和判断。
- [[主题/自由的晶体/知识点/实战优化|实战优化]]：基于真实页面进行诊断、重构和打磨，把原则落到交付物。
- [[主题/自由的晶体/知识点/图表修改|图表修改]]：对已有图表重新选择重点、坐标、标注和视觉层级，使其服务观点。
- [[主题/自由的晶体/知识点/咨询风格PPT|咨询风格PPT]]：以顾问式思考、结构和视觉规范呈现的PPT风格，强调专业和决策沟通。
- [[主题/自由的晶体/知识点/AI制作PPT|AI制作PPT]]：用AI辅助资料收集、结构生成和页面初稿，但最终判断仍由人负责。
- [[主题/自由的晶体/知识点/PPT资源网站|PPT资源网站]]：提供素材、图标、模板或灵感的外部资源，但只能辅助不能替代判断。
- [[主题/自由的晶体/知识点/Think-cell|Think-cell]]：用于快速制作和调整商务图表的PPT插件，价值在于稳定效率而不是替代判断。

## 输出格式

- **问题定位**：用户现在卡在哪一层。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前页面、想法或任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程或转写路径。
