---
name: 晶体-学习系统
description: |
  自由的晶体学习系统子 skill。Use when the user asks about 学习自由的晶体, 知识复用, 迁移思维, 练习反馈, 被动技, 身体开关, or how to turn PPT knowledge into repeatable practice.
---

# 晶体-学习系统

把自由的晶体知识从看懂转成可复用、可练习、可迁移的个人系统。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/自由的晶体/知识迁移与学习系统.md`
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
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "迁移思维" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "知识复用" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "练习与反馈" --limit 6
```

## 核心知识点

- [[主题/自由的晶体/知识点/被动技生存|被动技生存]]：把能力设计成在压力和复杂环境下仍能自动触发的稳定动作。
- [[主题/自由的晶体/知识点/变化模式|变化模式]]：观察改变不是看单点努力，而是看触发条件、反馈回路和持续机制。
- [[主题/自由的晶体/知识点/练习与反馈|练习与反馈]]：通过反复改稿、对照优秀案例和获得反馈，把原则变成稳定技能。
- [[主题/自由的晶体/知识点/身体开关|身体开关]]：为深度思考设计可触发的身体状态和环境动作，让认知进入工作模式。
- [[主题/自由的晶体/知识点/知识复用|知识复用]]：把版式、模型、图表、表达句式和案例沉淀为可复用资产。

## 输出格式

- **问题定位**：用户现在卡在哪一层。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前页面、想法或任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程或转写路径。
