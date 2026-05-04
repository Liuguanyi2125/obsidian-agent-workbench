---
name: 罗耀-空间平衡
description: |
  罗耀 S89 空间层次与视觉平衡子 skill。Use when the user asks about 留白, 视觉重量, 重心与平衡, 尺寸关系, 版面跳跃率, 退底, 边界, 点缀, 立体, or page spatial balance.
---

# 罗耀-空间平衡

用留白、重心、重量、边界、退底和立体关系控制页面层次与稳定感。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/空间层次与视觉平衡.md`
- 知识网络：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.md`
- 全量索引：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/全量知识点索引.md`
- 机器关系数据：`/Users/fangyuan/Documents/New project/outputs/luoyao_s89_knowledge_network/knowledge_graph.json`
- 最新课程总览：`/Users/fangyuan/Documents/New project/outputs/qwen/luoyao-s89-video-understanding-20260504/课程总览.qwen.md`
- 课程清单：`/Users/fangyuan/Documents/New project/outputs/qwen/luoyao-s89-video-understanding-20260504/manifest.json`

## 2026-05-04 总览定位

- 对应课题：L09、L12-L19。
- 主归属模块：模块二，负责留白、重心、重量、边界和稳定感；这条线决定页面先稳不稳。
- 交叉关系：模块四的对比与张力会改变重量感，模块五的立体、软硬和纹理会改变空间气质，所以空间平衡不是单独算空白，而是算关系。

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
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "留白与版面关系" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "留白与对象关系" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "视觉重量" --limit 6
```

## 核心知识点

- [[主题/罗耀S89版式设计原理/知识点/版面跳跃率|版面跳跃率]]：通过图片、文字和模块尺寸的大小变化制造类似音乐节奏的跳跃感。
- [[主题/罗耀S89版式设计原理/知识点/边界|边界]]：边界是元素轮廓、对齐线和视觉弥补共同形成的范围，不等同于物理外框。
- [[主题/罗耀S89版式设计原理/知识点/尺寸关系|尺寸关系]]：元素之间的大小关系决定张力和主次；没有大小对比，就很难产生可感知的尺寸关系。
- [[主题/罗耀S89版式设计原理/知识点/点缀|点缀]]：用小面积元素增强版面层级、节奏和兴趣点，但不能抢走主体信息。
- [[主题/罗耀S89版式设计原理/知识点/立体|立体]]：通过透视、光影、厚度、前后关系或物理联想，让平面元素获得空间感。
- [[主题/罗耀S89版式设计原理/知识点/留白与版面关系|留白与版面关系]]：留白影响版面整体结构：它决定页面是否拥挤、是否稳定，以及主要信息有没有呼吸空间。
- [[主题/罗耀S89版式设计原理/知识点/留白与对象关系|留白与对象关系]]：留白在对象之间建立远近、主次和分组关系，使元素不是简单摆放，而是互相解释。
- [[主题/罗耀S89版式设计原理/知识点/视觉重量|视觉重量]]：元素的大小、深浅、纹理、肌理、密度、虚实和物理联想都会形成重量，并影响版面平衡。
- [[主题/罗耀S89版式设计原理/知识点/退底|退底]]：通过抠图、裁剪和轮廓处理让图片脱离原背景，再与文字、完形和蒙太奇结合制造张力。

## 输出格式

- **问题定位**：用户现在卡在哪个视觉机制或版面判断。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前版面、视觉想法或练习任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程、转写或 PDF 路径。
