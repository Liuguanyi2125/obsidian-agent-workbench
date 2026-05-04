---
name: 晶体-学习系统
description: |
  自由的晶体学习系统子 skill。Use when the user asks about 学习自由的晶体, 知识复用, 迁移思维, 练习反馈, 被动技, 身体开关, or how to turn PPT knowledge into repeatable practice. Anchored to the 2026-05-04 qwen 101-lecture overview.
---

# 晶体-学习系统

把自由的晶体知识从看懂转成可复用、可练习、可迁移的个人系统。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 2026-05-04 qwen 总览：`/Users/fangyuan/Documents/New project/outputs/qwen/free-crystal-video-understanding-20260504/课程总览.qwen.md`
- 2026-05-04 qwen 视频索引：`/Users/fangyuan/Documents/New project/outputs/qwen/free-crystal-video-understanding-20260504/video-index.qwen.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/自由的晶体/知识迁移与学习系统.md`
- 知识网络：`/Users/fangyuan/Documents/New project/主题/自由的晶体/自由的晶体知识网络.md`
- 机器关系数据：`/Users/fangyuan/Documents/New project/outputs/free_crystal_knowledge_network/knowledge_graph.json`

## 模块定位

- **6 模块**：视觉规范与极致效率（表现篇）
- **主分区**：知识迁移与学习系统
- **常见交叉分区**：底层认知与顾问思维、工具效率与实战流程、文字配色与视觉规范
- **交叉规则**：主分区负责定判断，交叉分区负责修正和扩展，不要反客为主。

## Lesson 锚点

- 【荣耀时刻2】UP主荣誉周报发布！自由的晶体的本周关键词是：十分好评

## 工作流

1. 先读 qwen 总览和视频索引，确认这个分区在 101 讲里的角色。
2. 再从对应主题页和原子知识点里取框架，用本地转写检索脚本补来源证据。
3. 输出时区分“自由的晶体资料里的原则”和“当前任务的具体判断”；若跨分区，先给主判断，再补交叉分区修正。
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
