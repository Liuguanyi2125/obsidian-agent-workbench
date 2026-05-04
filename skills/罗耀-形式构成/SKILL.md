---
name: 罗耀-形式构成
description: |
  罗耀 S89 形式构成与材质图形子 skill。Use when the user asks about 节奏, 比例, 数量, 变形, 纹理, 肌理, 拟态, 正负形, 动势, 视觉张力, or graphic composition.
---

# 罗耀-形式构成

把节奏、比例、数量、变形、纹理、肌理和拟态转化成可识别的图形语言。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/形式构成与材质图形.md`
- 知识网络：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.md`
- 全量索引：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/全量知识点索引.md`
- 机器关系数据：`/Users/fangyuan/Documents/New project/outputs/luoyao_s89_knowledge_network/knowledge_graph.json`
- 最新课程总览：`/Users/fangyuan/Documents/New project/outputs/qwen/luoyao-s89-video-understanding-20260504/课程总览.qwen.md`
- 课程清单：`/Users/fangyuan/Documents/New project/outputs/qwen/luoyao-s89-video-understanding-20260504/manifest.json`

## 2026-05-04 总览定位

- 对应课题：L34-L41，外加 L30 的放射与 L07-L08 的线条引导。
- 主归属模块：模块四和模块五的后半段，负责节奏、比例、数量、变形、纹理、肌理、拟态和故事性。
- 交叉关系：模块二的重复与秩序提供骨架，模块三的动线和放射提供方向；形式构成不是孤立的造型题，而是让结构可读、可记。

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
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "节奏" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "比例" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "数量" --limit 6
```

## 核心知识点

- [[主题/罗耀S89版式设计原理/知识点/比例|比例]]：比例控制元素之间的尺寸、空间和整体结构关系，是秩序和美感的重要来源。
- [[主题/罗耀S89版式设计原理/知识点/变形|变形]]：通过拉伸、扭曲、切割、错位等方式改变形态，使图形脱离默认状态并产生表现力。
- [[主题/罗耀S89版式设计原理/知识点/动势|动势]]：元素的不稳定角度、运动趋势和方向暗示，会让静态版面出现运动感。
- [[主题/罗耀S89版式设计原理/知识点/肌理|肌理]]：物体表面的物理属性在视觉中的再现，会唤起触摸经验并强化视感。
- [[主题/罗耀S89版式设计原理/知识点/节奏|节奏]]：视觉元素在大小、方向、重复和间隔上的变化形成节奏，让版面不再平铺直叙。
- [[主题/罗耀S89版式设计原理/知识点/拟态|拟态]]：通过模拟某些事物或形态来表现其机能和结构，让观众更快识别设计意图。
- [[主题/罗耀S89版式设计原理/知识点/视觉张力|视觉张力]]：对比、失衡、跳跃、动势和材质联想共同形成让人愿意继续看的张力。
- [[主题/罗耀S89版式设计原理/知识点/数量|数量]]：元素数量会改变密度、节奏和视觉重量；数量不是越多越丰富，而要服务结构。
- [[主题/罗耀S89版式设计原理/知识点/纹理|纹理]]：具有重复性和规律性的纹路或图案，会增加视觉重量、质感和主题气息。
- [[主题/罗耀S89版式设计原理/知识点/正负形|正负形]]：正形是看得见的实体形，负形是由空白或缺口形成的隐性形；二者共同决定构成。

## 输出格式

- **问题定位**：用户现在卡在哪个视觉机制或版面判断。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前版面、视觉想法或练习任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程、转写或 PDF 路径。
