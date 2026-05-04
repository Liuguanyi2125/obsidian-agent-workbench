---
name: 晶体-图示模型
description: |
  自由的晶体图示模型子 skill。Use when the user asks about 图示, 形状技巧, 并列图, 比较图, 阶梯图, 流程图, 循环图, 层级图, 矩阵图, 韦恩图, or 因式分解图. Anchored to the 2026-05-04 qwen 101-lecture overview.
---

# 晶体-图示模型

把关系、流程、比较、层级和分解结构翻译成合适的图示模型。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 2026-05-04 qwen 总览：`/Users/fangyuan/Documents/New project/outputs/qwen/free-crystal-video-understanding-20260504/课程总览.qwen.md`
- 2026-05-04 qwen 视频索引：`/Users/fangyuan/Documents/New project/outputs/qwen/free-crystal-video-understanding-20260504/video-index.qwen.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/自由的晶体/图示与模型表达.md`
- 知识网络：`/Users/fangyuan/Documents/New project/主题/自由的晶体/自由的晶体知识网络.md`
- 机器关系数据：`/Users/fangyuan/Documents/New project/outputs/free_crystal_knowledge_network/knowledge_graph.json`

## 模块定位

- **6 模块**：定性逻辑与模型图示（逻辑篇）
- **主分区**：图示与模型表达
- **常见交叉分区**：问题定义与结构化表达、图表与数据表达、单页构建与版式系统
- **交叉规则**：主分区负责定判断，交叉分区负责修正和扩展，不要反客为主。

## Lesson 锚点

- 【100个思考锦囊020】一个很有趣的思考模型
- 【PPT图表篇】3.2原则2：最少墨迹（下）
- 【PPT图表篇】3.4原则4：坐标轴为王（上）
- 【图示篇2】PPT图示_模型の奥义—迄今含金量最高的一期
- 【技巧篇5】三分钟绘制正态分布图
- 【技巧篇4】三分钟绘制PPT螺旋图
- 【PPT图表篇】4.1案例篇：望文生图1
- 【PPT图表篇】4.3案例篇：望文生图3

## 工作流

1. 先读 qwen 总览和视频索引，确认这个分区在 101 讲里的角色。
2. 再从对应主题页和原子知识点里取框架，用本地转写检索脚本补来源证据。
3. 输出时区分“自由的晶体资料里的原则”和“当前任务的具体判断”；若跨分区，先给主判断，再补交叉分区修正。
4. 如果需要做图表、图示、PPT、Figma 或图片产物，再建议调用相应外部 skill，不要把本 skill 当成制图工具。

## 本地检索

常用检索：

```bash
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "图示" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "形状技巧" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "流程图" --limit 6
```

## 核心知识点

- [[主题/自由的晶体/知识点/比较图|比较图]]：突出两个或多个对象之间的差异、优劣、前后或选择。
- [[主题/自由的晶体/知识点/并列图|并列图]]：表达多个对象处于同一层级、共同支撑一个观点。
- [[主题/自由的晶体/知识点/层级图|层级图]]：表达上位和下位、整体和部分、抽象和具体的关系。
- [[主题/自由的晶体/知识点/阶梯图|阶梯图]]：表达阶段上升、能力进阶或层级递进。
- [[主题/自由的晶体/知识点/矩阵图|矩阵图]]：用两个维度交叉定位对象，帮助比较策略位置和选择。
- [[主题/自由的晶体/知识点/流程图|流程图]]：表达动作、节点、顺序和条件如何连接。
- [[主题/自由的晶体/知识点/螺旋图|螺旋图]]：表达围绕中心不断推进、扩大或迭代的路径。
- [[主题/自由的晶体/知识点/图示|图示]]：把对象之间的关系、过程、层级、比较或循环转成视觉模型。
- [[主题/自由的晶体/知识点/韦恩图|韦恩图]]：表达集合之间的交集、差异和包含关系。
- [[主题/自由的晶体/知识点/形状技巧|形状技巧]]：用基础形状组合出稳定、干净、可复用的图示结构。
- [[主题/自由的晶体/知识点/循环图|循环图]]：表达反馈回路、迭代机制和持续发生的过程。
- [[主题/自由的晶体/知识点/因式分解图|因式分解图]]：把复杂问题拆成可组合、可追踪的因素结构。
- [[主题/自由的晶体/知识点/正态分布图|正态分布图]]：表达分布、集中趋势和尾部差异，适合讲概率和群体差异。

## 输出格式

- **问题定位**：用户现在卡在哪一层。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前页面、想法或任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程或转写路径。
