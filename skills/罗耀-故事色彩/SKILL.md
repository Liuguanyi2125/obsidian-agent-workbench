---
name: 罗耀-故事色彩
description: |
  罗耀 S89 故事性与色彩可用性子 skill。Use when the user asks about 故事性, 色彩基本原理, 色彩视觉识别, 强调色, 色盲模式, 色彩可访问性, 色彩功能, or usable color design.
---

# 罗耀-故事色彩

让视觉元素承载故事、主题和功能，并让色彩在识别、强调和可访问性上成立。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/故事性与色彩可用性.md`
- 知识网络：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.md`
- 全量索引：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/全量知识点索引.md`
- 机器关系数据：`/Users/fangyuan/Documents/New project/outputs/luoyao_s89_knowledge_network/knowledge_graph.json`
- 最新课程总览：`/Users/fangyuan/Documents/New project/outputs/qwen/luoyao-s89-video-understanding-20260504/课程总览.qwen.md`
- 课程清单：`/Users/fangyuan/Documents/New project/outputs/qwen/luoyao-s89-video-understanding-20260504/manifest.json`

## 2026-05-04 总览定位

- 对应课题：L41-L45，外加 L02 的信息目的和 L21 的立体表现。
- 主归属模块：模块六，负责色彩原理、识别、强调和无障碍，让颜色从装饰变成功能。
- 交叉关系：模块五的故事性决定色彩是不是在讲同一件事，模块一和二决定颜色是不是服务于信息层级而不是遮盖问题。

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
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "故事性" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "色彩基本原理" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "色彩视觉识别" --limit 6
```

## 核心知识点

- [[主题/罗耀S89版式设计原理/知识点/故事性|故事性]]：视觉元素必须让观众产生联想和思考；有故事的图形比纯形式更容易传达主题。
- [[主题/罗耀S89版式设计原理/知识点/强调色|强调色]]：强调色用来引导注意、区分重点和建立状态，面积和位置都要克制。
- [[主题/罗耀S89版式设计原理/知识点/色彩功能|色彩功能]]：色彩不是装饰，它承担分组、强调、状态、情绪、品牌和可访问性功能。
- [[主题/罗耀S89版式设计原理/知识点/色彩基本原理|色彩基本原理]]：理解色相、明度、纯度、色彩对比和色彩心理，是建立色彩判断的基础。
- [[主题/罗耀S89版式设计原理/知识点/色彩可访问性|色彩可访问性]]：颜色设计要照顾色盲、色弱等用户，让不同功能和状态即使在异常视觉模式下也能被区分。
- [[主题/罗耀S89版式设计原理/知识点/色彩视觉识别|色彩视觉识别]]：颜色要承担识别任务，让观众能区分信息类别、状态和视觉层级。
- [[主题/罗耀S89版式设计原理/知识点/色盲模式|色盲模式]]：用色盲模拟检查颜色在特殊视觉人群中的可区分性，避免功能状态被误读。

## 输出格式

- **问题定位**：用户现在卡在哪个视觉机制或版面判断。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前版面、视觉想法或练习任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程、转写或 PDF 路径。
