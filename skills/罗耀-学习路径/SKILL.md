---
name: 罗耀-学习路径
description: |
  罗耀 S89 学习路径与设计认知子 skill。Use when the user asks about 罗耀S89, 版式设计学习路径, 视觉期, 过渡期, 认知期, 设计法则, 设计构成, 形式美与功能美, or how to learn layout design systematically.
---

# 罗耀-学习路径

把版式学习从表层技巧推进到审美判断、设计法则和跨学科认知。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/学习路径与设计认知.md`
- 知识网络：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.md`
- 全量索引：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/全量知识点索引.md`
- 机器关系数据：`/Users/fangyuan/Documents/New project/outputs/luoyao_s89_knowledge_network/knowledge_graph.json`
- 最新课程总览：`/Users/fangyuan/Documents/New project/outputs/qwen/luoyao-s89-video-understanding-20260504/课程总览.qwen.md`
- 课程清单：`/Users/fangyuan/Documents/New project/outputs/qwen/luoyao-s89-video-understanding-20260504/manifest.json`

## 2026-05-04 总览定位

- 对应课题：L01-L02。
- 主归属模块：模块一，负责把视觉期、过渡期、认知期这条学习链定下来；后续所有版式判断都要回到这条链路里看自己处在哪一层。
- 交叉关系：模块二、四、六会反复要求把学习结果落回信息组织、对比张力和色彩可用性，所以这不是纯概念课，而是后续判断的起点。

## 工作流

1. 明确用户是在问概念解释、版面诊断、视觉机制选择、案例练习，还是要生成交付物。
2. 先对照 2026-05-04 qwen 总览，确认主归属模块和交叉课题，再判断页面的信息目的和受众阅读路径；不要只从“好看不好看”开始。
3. 先从对应主题页和原子知识点里取框架，再用本地检索脚本补课程来源。
4. 输出时区分“罗耀 S89 资料里的视觉机制”和“当前任务的具体判断”。
5. 如果用户处理的是商业 PPT，罗耀负责视觉机制解释；页面任务、论证结构和交付动作再结合 `自由的晶体` skill 家族。
6. 如果需要做图表、图示、PPT、Figma 或图片产物，再建议调用相应外部 skill，不要把本 skill 当成制图工具。

## 本地检索

常用检索：

```bash
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "版式设计知识树" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "视觉期" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "过渡期" --limit 6
```

## 核心知识点

- [[主题/罗耀S89版式设计原理/知识点/版式设计知识树|版式设计知识树]]：罗耀把版式学习拆成视觉期、过渡期和认知期：先掌握视觉表现，再提升审美与思维融合，最后进入底层理论和跨学科认知。
- [[主题/罗耀S89版式设计原理/知识点/比例规则|比例规则]]：通过网格、空间划分、黄金比例、音乐比例和构图结构来建立版面秩序。
- [[主题/罗耀S89版式设计原理/知识点/过渡期|过渡期]]：从表象形式走向审美判断和思维融合的阶段，通过艺术设计鉴赏、审美分析和找模型、找原型来突破纯技术模仿。
- [[主题/罗耀S89版式设计原理/知识点/认知期|认知期]]：用现代设计理论、色彩心理学、设计心理学、传播学、符号学和美学解释设计为什么成立。
- [[主题/罗耀S89版式设计原理/知识点/设计法则|设计法则]]：用于组织视觉的原则集合，包括视觉动线、视觉原则、构成法则和空间层次等。
- [[主题/罗耀S89版式设计原理/知识点/设计构成|设计构成]]：把平面构成、色彩构成、立体构成和形态构成合在一起，解释元素如何组合成形式。
- [[主题/罗耀S89版式设计原理/知识点/视觉期|视觉期]]：以视觉表现为主的基础阶段，关注图片、文字、色彩、版式、图表、视觉动线、构成法则和空间层次等可见形式。
- [[主题/罗耀S89版式设计原理/知识点/视觉形式|视觉形式]]：图片、文字、色彩、版式和图表等直接呈现给观众的形式层，是版式设计最先被感知的部分。
- [[主题/罗耀S89版式设计原理/知识点/形式美与功能美|形式美与功能美]]：形式美解决审美和秩序，功能美解决传达和使用；成熟设计需要二者共同成立。

## 输出格式

- **问题定位**：用户现在卡在哪个视觉机制或版面判断。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前版面、视觉想法或练习任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程、转写或 PDF 路径。
