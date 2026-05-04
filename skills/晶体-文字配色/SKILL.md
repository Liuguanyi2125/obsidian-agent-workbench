---
name: 晶体-文字配色
description: |
  自由的晶体文字配色子 skill。Use when the user asks about PPT配色, 减法配色, 色彩功能, 主题色, 背景色, 强调色, 字体层级, 断舍替, 文字精简, or 商务审美. Anchored to the 2026-05-04 qwen 101-lecture overview.
---

# 晶体-文字配色

用文字、配色和视觉规范降低认知负荷，不用装饰感冒充专业感。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 2026-05-04 qwen 总览：`/Users/fangyuan/Documents/New project/outputs/qwen/free-crystal-video-understanding-20260504/课程总览.qwen.md`
- 2026-05-04 qwen 视频索引：`/Users/fangyuan/Documents/New project/outputs/qwen/free-crystal-video-understanding-20260504/video-index.qwen.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/自由的晶体/文字配色与视觉规范.md`
- 知识网络：`/Users/fangyuan/Documents/New project/主题/自由的晶体/自由的晶体知识网络.md`
- 机器关系数据：`/Users/fangyuan/Documents/New project/outputs/free_crystal_knowledge_network/knowledge_graph.json`

## 模块定位

- **6 模块**：视觉规范与极致效率（表现篇）
- **主分区**：文字配色与视觉规范
- **常见交叉分区**：单页构建与版式系统、图表与数据表达
- **交叉规则**：主分区负责定判断，交叉分区负责修正和扩展，不要反客为主。

## Lesson 锚点

- 【颜色篇专享1】工作型PPT：用减法思维实现专业配色
- 【PPT配色完结篇】AI无法理解的商业PPT配色规范
- 【版式篇3】关于商业PPT模板几个问题的回答
- 【技巧篇6】6分钟完成PPT默认表格商务化调整
- 【荣耀时刻1】自由的晶体的荣誉周报发布啦，统计时间：2023年6月19日-6月25日
- 【文字篇1】“断舍替”PPT文字精简思路

## 工作流

1. 先读 qwen 总览和视频索引，确认这个分区在 101 讲里的角色。
2. 再从对应主题页和原子知识点里取框架，用本地转写检索脚本补来源证据。
3. 输出时区分“自由的晶体资料里的原则”和“当前任务的具体判断”；若跨分区，先给主判断，再补交叉分区修正。
4. 如果需要做图表、图示、PPT、Figma 或图片产物，再建议调用相应外部 skill，不要把本 skill 当成制图工具。

## 本地检索

常用检索：

```bash
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "PPT配色" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "减法配色" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/自由的晶体/scripts/search_crystal_pdfs.py" --query "断舍替" --limit 6
```

## 核心知识点

- [[主题/自由的晶体/知识点/背景色与强调色|背景色与强调色]]：背景负责承托，强调色负责引导，二者不能争夺注意力。
- [[主题/自由的晶体/知识点/短字块|短字块]]：把长句拆成短小可扫读的文字单元，适合页面视觉阅读。
- [[主题/自由的晶体/知识点/断舍替|断舍替]]：把文字处理成删除、舍弃和替换三个动作，保留真正承载信息的表达。
- [[主题/自由的晶体/知识点/减法配色|减法配色]]：减少颜色数量和装饰冲动，只保留帮助识别和强调的颜色。
- [[主题/自由的晶体/知识点/色彩功能|色彩功能]]：颜色承担分组、强调、状态、警示、品牌识别等功能。
- [[主题/自由的晶体/知识点/商务审美|商务审美]]：服务可信、清晰和专业的审美，不以炫技为目标。
- [[主题/自由的晶体/知识点/文字精简|文字精简]]：用更少文字表达更明确的判断，减少受众阅读负担。
- [[主题/自由的晶体/知识点/主题色|主题色]]：整套页面中稳定出现的主导颜色，用于维持一致性和品牌感。
- [[主题/自由的晶体/知识点/字体层级|字体层级]]：通过字号、粗细、颜色和位置建立阅读层级。
- [[主题/自由的晶体/知识点/PPT配色|PPT配色]]：为信息层级和品牌语境服务的颜色系统，不是装饰性调色。

## 输出格式

- **问题定位**：用户现在卡在哪一层。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前页面、想法或任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程或转写路径。
