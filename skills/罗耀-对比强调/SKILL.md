---
name: 罗耀-对比强调
description: |
  罗耀 S89 对比与强调机制子 skill。Use when the user asks about 尺寸对比, 形状对比, 明暗对比, 虚实对比, 字体对比, 差异, 孤立, 放射, 软硬, 面孔, 吸引力, or visual emphasis.
---

# 罗耀-对比强调

用尺寸、形状、明暗、虚实、字体、孤立、放射、软硬等机制制造注意力。

## 先读

- 真源：`/Users/fangyuan/Documents/New project/SOURCE_OF_TRUTH.md`
- 主题页：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/对比与强调机制.md`
- 知识网络：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.md`
- 全量索引：`/Users/fangyuan/Documents/New project/主题/罗耀S89版式设计原理/全量知识点索引.md`
- 机器关系数据：`/Users/fangyuan/Documents/New project/outputs/luoyao_s89_knowledge_network/knowledge_graph.json`
- 最新课程总览：`/Users/fangyuan/Documents/New project/outputs/qwen/luoyao-s89-video-understanding-20260504/课程总览.qwen.md`
- 课程清单：`/Users/fangyuan/Documents/New project/outputs/qwen/luoyao-s89-video-understanding-20260504/manifest.json`

## 2026-05-04 总览定位

- 对应课题：L15-L18、L22-L30、L31-L33、L34-L37。
- 主归属模块：模块四，是制造注意力和张力的主战场；尺寸、形状、明暗、虚实和字体对比都在这里汇合。
- 交叉关系：模块五的面孔、软硬、纹理和故事性会放大注意力，模块三的动线和放射会进一步把视线推到焦点上。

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
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "尺寸对比" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "形状对比" --limit 6
python3 "/Users/fangyuan/Documents/New project/skills/罗耀/scripts/search_luoyao_pdfs.py" --query "明暗对比" --limit 6
```

## 核心知识点

- [[主题/罗耀S89版式设计原理/知识点/差异|差异]]：差异让元素被识别，差异越明确，越容易形成注意力和判断边界。
- [[主题/罗耀S89版式设计原理/知识点/尺寸对比|尺寸对比]]：通过大小差异建立主次和焦点，是最直接的对比方式之一。
- [[主题/罗耀S89版式设计原理/知识点/放射|放射]]：通过中心向外或外部向中心的方向关系制造聚焦、扩散或能量感。
- [[主题/罗耀S89版式设计原理/知识点/孤立|孤立]]：当一个元素与其他元素保持明显距离或状态差异时，会因为孤立而成为焦点。
- [[主题/罗耀S89版式设计原理/知识点/面孔|面孔]]：人物面孔和健康体态会触发魅力偏见，影响观众对产品、品牌和页面的好感。
- [[主题/罗耀S89版式设计原理/知识点/明暗|明暗]]：明暗不仅是亮暗差异，也是元素在空间、材质和视觉重量中的相对关系。
- [[主题/罗耀S89版式设计原理/知识点/明暗对比|明暗对比]]：通过亮部和暗部的差异建立焦点、层次和重量关系。
- [[主题/罗耀S89版式设计原理/知识点/软硬|软硬]]：形状、颜色、渐变和密度会让元素产生柔软、锋利或坚硬的心理感受。
- [[主题/罗耀S89版式设计原理/知识点/吸引力|吸引力]]：眼睛、性感气质、动势和不对称都能提高版面对观众的吸引与停留。
- [[主题/罗耀S89版式设计原理/知识点/形状对比|形状对比]]：通过圆、三角、矩形、异形等形状差异制造识别和情绪差异。
- [[主题/罗耀S89版式设计原理/知识点/虚实对比|虚实对比]]：实体形和虚体形、正形和负形之间形成对比；看得见和看不见的形都参与构成。
- [[主题/罗耀S89版式设计原理/知识点/字体对比|字体对比]]：通过字体类型、粗细、大小、风格和字形结构差异强化文字层级。

## 输出格式

- **问题定位**：用户现在卡在哪个视觉机制或版面判断。
- **适用原则**：引用本分区的 2-5 个关键知识点。
- **具体判断**：对当前版面、视觉想法或练习任务给出判断。
- **修改动作**：给出可执行步骤。
- **来源线索**：列出检索到的课程、转写或 PDF 路径。
