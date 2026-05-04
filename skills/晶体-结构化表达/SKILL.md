---
name: 晶体-结构化表达
description: |
  自由的晶体结构化表达子 skill。Use when the user asks about 问题定义, 深度提问, SCQA, StoryLine, Executive Summary, 解决提出问题的人, 大纲, 故事板, or logical presentation structure. Anchored to the 2026-05-04 qwen 101-lecture overview.
---

# 晶体-结构化表达

把模糊想法、汇报需求或商业问题拆成可论证、可排序、可交付的表达结构。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 2026-05-04 qwen 总览：`/Users/fangyuan/Documents/New project/outputs/qwen/free-crystal-video-understanding-20260504/课程总览.qwen.md`
- 2026-05-04 qwen 视频索引：`/Users/fangyuan/Documents/New project/outputs/qwen/free-crystal-video-understanding-20260504/video-index.qwen.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/自由的晶体/问题定义与结构化表达.md`
- 知识网络：`/Users/fangyuan/Documents/New project/主题/自由的晶体/自由的晶体知识网络.md`
- 机器关系数据：`/Users/fangyuan/Documents/New project/outputs/free_crystal_knowledge_network/knowledge_graph.json`

## 模块定位

- **6 模块**：逻辑架构与故事线（结构篇）
- **主分区**：问题定义与结构化表达
- **常见交叉分区**：底层认知与顾问思维、单页构建与版式系统、图示与模型表达
- **交叉规则**：主分区负责定判断，交叉分区负责修正和扩展，不要反客为主。

## Lesson 锚点

- 【100个思考锦囊010】演示的“积木法则”
- 【100个思考锦囊011】被严重低估的SCQA模型
- 【100个思考锦囊012】如何深度提问
- 【100个思考锦囊013】框架思维无用论
- 【故事线1】用故事板呈StoryLine，实现Executive summary功能
- 【故事线2】StoryLine 之 PPT 大纲故事线与页面结构的联动
- 【100个思考锦囊014】解决问题≈解决提出问题的人

## 工作流

1. 先读 qwen 总览和视频索引，确认这个分区在 101 讲里的角色。
2. 再从对应主题页和原子知识点里取框架，用本地转写检索脚本补来源证据。
3. 输出时区分“自由的晶体资料里的原则”和“当前任务的具体判断”；若跨分区，先给主判断，再补交叉分区修正。
4. 如果需要做图表、图示、PPT、Figma 或图片产物，再建议调用相应外部 skill，不要把本 skill 当成制图工具。

## 本地检索

常用检索：

```bash
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "问题定义" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "深度提问" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "SCQA" --limit 6
```

## 核心知识点

- [[主题/自由的晶体/知识点/大纲与页面联动|大纲与页面联动]]：全片大纲决定每页承担的论证任务，每页结构反过来校验大纲是否成立。
- [[主题/自由的晶体/知识点/二元对立思考|二元对立思考]]：通过对立面看清差异、边界和选择代价，但不能停留在非黑即白。
- [[主题/自由的晶体/知识点/杠杆解|杠杆解]]：找到能以小动作撬动大变化的关键节点，而不是平均用力。
- [[主题/自由的晶体/知识点/故事板|故事板]]：在正式制作前用页面草图安排故事线、证据顺序和页面角色。
- [[主题/自由的晶体/知识点/关系构建法则|关系构建法则]]：表达不是列点，而是在对象、原因、条件、结果之间建立可读关系。
- [[主题/自由的晶体/知识点/积木法则|积木法则]]：把演示拆成可移动、可组合、可替换的论证模块，而不是线性堆稿。
- [[主题/自由的晶体/知识点/结构化表达|结构化表达]]：把想法按关系、层级和论证顺序组织，使受众能顺着结构理解。
- [[主题/自由的晶体/知识点/解决提出问题的人|解决提出问题的人]]：很多项目不是只解决题面问题，还要解决提出问题者的真实焦虑、权责和沟通处境。
- [[主题/自由的晶体/知识点/全局解|全局解]]：从系统整体优化问题，而不是只修补局部症状。
- [[主题/自由的晶体/知识点/深度提问|深度提问]]：持续追问定义、原因、证据、代价和下一步，把表层问题推向可解决结构。
- [[主题/自由的晶体/知识点/问题定义|问题定义]]：把“发生了什么”改写成“真正要解决什么、为谁解决、用什么标准判断”。
- [[主题/自由的晶体/知识点/因式分解思维|因式分解思维]]：把复杂问题拆到可操作的因素，再看因素之间如何相乘、相加或制约。
- [[主题/自由的晶体/知识点/Executive Summary|Executive Summary]]：把全片最重要的判断和行动建议压缩成高层可快速决策的摘要。
- [[主题/自由的晶体/知识点/SCQA模型|SCQA模型]]：用情境、冲突、问题、答案建立表达入口，让受众知道为什么现在要听。
- [[主题/自由的晶体/知识点/StoryLine故事线|StoryLine故事线]]：把全片组织成问题推进、判断递进和结论抵达的路径。

## 输出格式

- **问题定位**：用户现在卡在哪一层。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前页面、想法或任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程或转写路径。
