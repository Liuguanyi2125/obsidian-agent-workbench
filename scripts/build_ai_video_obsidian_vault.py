#!/usr/bin/env python3
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, Union


ROOT = Path(__file__).resolve().parents[1]
VAULT = ROOT / "outputs" / "ai做视频"
TODAY = "2026-04-30"

DASHI_DIR = ROOT / "outputs" / "douyin-video-pipeline" / "dashi-ai-video-79099027493-20260430"
MYELC_DIR = ROOT / "outputs" / "douyin-video-pipeline" / "myelc-same-collection-20260429"
PAPERS_DIR = ROOT / "outputs" / "ai-video-papers-20260430"
COURSE_TRANSCRIPTS = ROOT / "outputs" / "elevenlabs" / "video-course-pdf-20260426" / "transcripts"
MATERIAL_TO_PUBLISH = ROOT / "主题" / "dontbesilent" / "AI创作流程-素材到发布.md"

MYELC_VIDEO_IDS = {
    "7612631899479648866",
    "7633792909620606562",
    "7628141286151509091",
    "7625061103076741218",
    "7622507059268337507",
}

THEME_NAMES = {
    "foundation_model": "基础大模型",
    "text_to_video": "文生视频",
    "image_to_video": "图生视频",
    "audio_video": "音画同步",
    "editing_control": "视频编辑与控制",
    "long_video": "长视频与多镜头",
    "human_digital_human": "数字人与角色表演",
    "efficiency_open_source": "开源与效率",
    "misc": "其他相关",
}


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def write(path: str, content: str) -> None:
    target = VAULT / path
    ensure_parent(target)
    target.write_text(content.rstrip() + "\n", encoding="utf-8")


def read(path: Path, default: str = "") -> str:
    if path.exists():
        return path.read_text(encoding="utf-8", errors="replace")
    return default


def slug(text: str, max_len: int = 80) -> str:
    text = re.sub(r"[\\/:*?\"<>|#\n\r\t]+", "-", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_len].strip(" .-_")


def wikilink(path_without_ext: str, label: Optional[str] = None) -> str:
    return f"[[{path_without_ext}|{label}]]" if label else f"[[{path_without_ext}]]"


def file_link(label: str, path: Union[Path, str]) -> str:
    return f"[{label}](<{path}>)"


def frontmatter(title: str, tags: list[str], source: str = "") -> str:
    tag_lines = "\n".join(f"  - {tag}" for tag in tags)
    source_line = f"\nsource: {json.dumps(source, ensure_ascii=False)}" if source else ""
    return f"""---
title: {json.dumps(title, ensure_ascii=False)}
created: {TODAY}
updated: {TODAY}
tags:
{tag_lines}{source_line}
---
"""


def section(text: str, heading: str) -> str:
    pattern = rf"(^## {re.escape(heading)}\n)(.*?)(?=^## |\Z)"
    match = re.search(pattern, text, flags=re.M | re.S)
    return match.group(2).strip() if match else ""


def externalize_wikilinks(text: str) -> str:
    def repl(match: re.Match) -> str:
        body = match.group(1)
        if "|" in body:
            target, label = body.split("|", 1)
            return f"{label}（外部原链：{target}）"
        return f"{body}（外部原链）"

    return re.sub(r"\[\[([^\]]+)\]\]", repl, text)


def parse_summary(path: Path) -> dict:
    text = read(path)
    title_match = re.search(r"^#\s+(.+)$", text, flags=re.M)
    video_id_match = re.search(r"^- 视频 ID：(.+)$", text, flags=re.M)
    author_match = re.search(r"^- 作者：(.+)$", text, flags=re.M)
    duration_match = re.search(r"^- 时长：(.+)$", text, flags=re.M)
    words_match = re.search(r"^- 转写字数：(.+)$", text, flags=re.M)
    return {
        "path": path,
        "dir": path.parent,
        "title": title_match.group(1).strip() if title_match else path.parent.name,
        "video_id": video_id_match.group(1).strip() if video_id_match else "",
        "author": author_match.group(1).strip() if author_match else "",
        "duration": duration_match.group(1).strip() if duration_match else "",
        "words": words_match.group(1).strip() if words_match else "",
        "core": section(text, "核心摘要"),
        "parts": section(text, "分段概要"),
        "products": section(text, "产物"),
        "raw": text,
    }


def collect_video_summaries(root: Path) -> list[dict]:
    items = []
    for path in sorted(root.glob("*/summary.md")):
        items.append(parse_summary(path))
    return items


def load_papers() -> list[dict]:
    return json.loads((PAPERS_DIR / "papers.json").read_text(encoding="utf-8"))


def local_pdf_for(paper: dict) -> Path:
    arxiv_id = paper["arxiv_id"].replace("/", "_")
    direct = PAPERS_DIR / "pdfs" / f"{arxiv_id}.pdf"
    if direct.exists():
        return direct
    candidates = sorted((PAPERS_DIR / "pdfs").glob(f"{arxiv_id}*.pdf"))
    return candidates[0] if candidates else direct


def write_obsidian_config() -> None:
    write(".obsidian/app.json", json.dumps({"promptDelete": False, "alwaysUpdateLinks": True}, ensure_ascii=False, indent=2))
    write(".obsidian/appearance.json", json.dumps({"baseFontSize": 16, "cssTheme": ""}, ensure_ascii=False, indent=2))
    write(".obsidian/core-plugins.json", json.dumps([
        "file-explorer",
        "global-search",
        "switcher",
        "graph",
        "backlink",
        "canvas",
        "outgoing-link",
        "tag-pane",
        "page-preview",
        "templates",
        "note-composer",
        "command-palette",
    ], ensure_ascii=False, indent=2))


def write_entry(papers: list[dict], dashi: list[dict], myelc: list[dict]) -> None:
    content = f"""{frontmatter("《ai做视频》入口", ["ai做视频/入口"])}
# 《ai做视频》

这是一个可直接用 Obsidian 打开的 AI 做视频知识库，整合本地课程、抖音教程、MyElc 系统课、前沿知识点、工具模型格局和可执行练习。

## 先从这里读

- {wikilink("00-导航/学习地图", "学习地图")}：按“先懂原理，再做作品，再看前沿知识点”的顺序进入。
- {wikilink("01-核心知识/AI生视频总览", "AI 生视频总览")}：一页建立全局框架。
- {wikilink("02-工作流/从想法到成片", "从想法到成片")}：把脚本、分镜、生成、编辑和发布串起来。
- {wikilink("03-提示词与分镜/提示词控制总框架", "提示词控制总框架")}：文生视频、图生视频、首尾帧和视频编辑的写法差异。
- {wikilink("05-前沿知识点/前沿知识网络", "前沿知识网络")}：直接读已经消化好的技术知识点。
- {wikilink("08-练习/六周学习路线", "六周学习路线")}：按周练习。

## 这套库包含什么

| 模块 | 入口 | 内容 |
|---|---|---|
| 核心知识 | {wikilink("01-核心知识/AI生视频总览", "AI 生视频总览")} | 原理、条件生成、时序一致性、主体一致性、镜头语言、诊断。 |
| 工作流 | {wikilink("02-工作流/从想法到成片", "从想法到成片")} | 剧情短视频、图生视频、动画漫剧、数字人、视频编辑。 |
| 提示词和分镜 | {wikilink("03-提示词与分镜/提示词控制总框架", "提示词控制")} | 文生视频、图生视频、首尾帧、多图参考、分镜模板。 |
| 工具与模型 | {wikilink("04-工具与模型/工具模型格局 2026-04-30", "工具模型格局")} | Veo、Seedance、Kling、Runway、Luma、Firefly、LPM、LibTV、Sora。 |
| 前沿知识点 | {wikilink("05-前沿知识点/知识点索引", "知识点索引")} | 后台技术资料已消化成可直接使用的概念节点。 |
| 案例拆解 | {wikilink("06-案例拆解/案例总览", "案例总览")} | 大师的 AI 小灶 {len(dashi)} 条、MyElc {len(myelc)} 条 AI 视频系统课。 |
| 来源 | {wikilink("07-来源与排除/来源总表", "来源总表")} | 原始转写、视频摘要、后台技术资料、非论文线索和排除记录。 |

## 总判断

AI 做视频不是“提示词越长越好”，而是把一个视频拆成可控变量：

```text
目标 / 受众
-> 脚本 / 观点
-> 角色和风格锚点
-> 分镜 / 景别 / 节奏
-> 文生视频 / 图生视频 / 视频生视频
-> 局部编辑 / 配音 / 对口型 / 字幕
-> 剪辑 / 发布 / 复盘
```

真正要练的是判断：哪些信息已经由图片、参考视频、角色卡和分镜锁死，哪些信息还需要用提示词、首尾帧、关键帧、多图参考或后期编辑补上。
"""
    write("入口.md", content)
    write("README.md", content.replace("# 《ai做视频》", "# ai做视频 Obsidian Vault"))


def write_navigation() -> None:
    write("00-导航/学习地图.md", f"""{frontmatter("学习地图", ["ai做视频/导航"])}
# 学习地图

## 第一层：先建立判断力

1. {wikilink("01-核心知识/AI生视频总览", "AI 生视频总览")}
2. {wikilink("01-核心知识/模型原理", "模型原理")}
3. {wikilink("01-核心知识/条件生成", "条件生成")}
4. {wikilink("01-核心知识/评估与诊断", "评估与诊断")}

## 第二层：再做出能剪的素材

1. {wikilink("02-工作流/从想法到成片", "从想法到成片")}
2. {wikilink("02-工作流/剧情短视频工作流", "剧情短视频工作流")}
3. {wikilink("03-提示词与分镜/文生视频提示词模板", "文生视频提示词模板")}
4. {wikilink("03-提示词与分镜/图生视频提示词模板", "图生视频提示词模板")}
5. {wikilink("03-提示词与分镜/分镜设计", "分镜设计")}

## 第三层：补专业能力

1. {wikilink("02-工作流/AI动画和漫剧工作流", "AI 动画和漫剧工作流")}
2. {wikilink("02-工作流/数字人口播工作流", "数字人口播工作流")}
3. {wikilink("02-工作流/视频编辑工作流", "视频编辑工作流")}
4. {wikilink("04-工具与模型/工具模型格局 2026-04-30", "工具模型格局")}

## 第四层：掌握前沿知识点

1. {wikilink("05-前沿知识点/前沿知识网络", "前沿知识网络")}
2. {wikilink("05-前沿知识点/知识点索引", "知识点索引")}
3. {wikilink("05-前沿知识点/知识点/diffusion-transformer-Diffusion Transformer（DiT）", "Diffusion Transformer")}
4. {wikilink("05-前沿知识点/知识点/character-performance-model-角色表演模型", "角色表演模型")}

## 第五层：做作品复盘

1. {wikilink("08-练习/20秒最小作品练习", "20 秒最小作品练习")}
2. {wikilink("08-练习/六周学习路线", "六周学习路线")}
3. {wikilink("08-练习/复盘表", "复盘表")}
""")
    write("00-导航/总索引.md", f"""{frontmatter("总索引", ["ai做视频/导航"])}
# 总索引

## 核心知识

- {wikilink("01-核心知识/AI生视频总览", "AI 生视频总览")}
- {wikilink("01-核心知识/模型原理", "模型原理")}
- {wikilink("01-核心知识/条件生成", "条件生成")}
- {wikilink("01-核心知识/时序一致性", "时序一致性")}
- {wikilink("01-核心知识/主体一致性", "主体一致性")}
- {wikilink("01-核心知识/镜头语言", "镜头语言")}
- {wikilink("01-核心知识/评估与诊断", "评估与诊断")}
- {wikilink("01-核心知识/术语表", "术语表")}

## 工作流

- {wikilink("02-工作流/从想法到成片", "从想法到成片")}
- {wikilink("02-工作流/剧情短视频工作流", "剧情短视频工作流")}
- {wikilink("02-工作流/素材到发布工作流", "素材到发布工作流")}
- {wikilink("02-工作流/图生视频工作流", "图生视频工作流")}
- {wikilink("02-工作流/AI动画和漫剧工作流", "AI 动画和漫剧工作流")}
- {wikilink("02-工作流/数字人口播工作流", "数字人口播工作流")}
- {wikilink("02-工作流/视频编辑工作流", "视频编辑工作流")}

## 来源

- {wikilink("07-来源与排除/来源总表", "来源总表")}
- {wikilink("07-来源与排除/非论文线索-LiblibAI", "非论文线索：LiblibAI")}
- {wikilink("07-来源与排除/排除记录", "排除记录")}
""")
    write("00-导航/标签索引.md", f"""{frontmatter("标签索引", ["ai做视频/导航"])}
# 标签索引

- `#ai做视频/核心`：核心原理。
- `#ai做视频/工作流`：可执行流程。
- `#ai做视频/提示词`：提示词和分镜模板。
- `#ai做视频/工具`：工具与模型。
- `#ai做视频/前沿知识点`：从技术资料消化出来的可用知识点。
- `#ai做视频/案例`：视频教程案例。
- `#ai做视频/来源`：来源、排除和元数据。
- `#ai做视频/练习`：练习路线和复盘表。
""")


def write_core_notes() -> None:
    notes = {
        "01-核心知识/AI生视频总览.md": f"""{frontmatter("AI 生视频总览", ["ai做视频/核心"])}
# AI 生视频总览

AI 生视频是把文本、图片、视频、音频等条件输入，转成连续画面和声音的创作流程。它不是单点工具，而是一条从想法到成片的链路。

## 五层知识栈

| 层级 | 必须理解什么 | 对应笔记 |
|---|---|---|
| 模型层 | 模型如何把条件变成连续帧。 | {wikilink("01-核心知识/模型原理", "模型原理")}、{wikilink("01-核心知识/条件生成", "条件生成")} |
| 创作层 | 视频是镜头组织，不是单张图动起来。 | {wikilink("01-核心知识/镜头语言", "镜头语言")}、{wikilink("03-提示词与分镜/分镜设计", "分镜设计")} |
| 控制层 | 不同模式有不同控制重点。 | {wikilink("03-提示词与分镜/提示词控制总框架", "提示词控制总框架")} |
| 后期层 | 生成视频只是素材，成片靠剪辑。 | {wikilink("02-工作流/视频编辑工作流", "视频编辑工作流")} |
| 评估层 | 失败要诊断变量，而不是盲目抽卡。 | {wikilink("01-核心知识/评估与诊断", "评估与诊断")} |

## 核心原则

- 文生视频先写清楚主体、动作、场景、镜头和风格。
- 图生视频先相信首帧，提示词只补动作、镜头运动和时间变化。
- 多镜头短片先做分镜，再逐镜生成，不把整段剧情塞进一条提示词。
- 视频编辑模型用来修局部、换元素、改背景和延展镜头，不把所有问题都交给重抽。
- 最终质量由脚本、分镜、生成、剪辑、声音、字幕共同决定。

相关：{wikilink("02-工作流/从想法到成片", "从想法到成片")}、{wikilink("08-练习/20秒最小作品练习", "20 秒最小作品练习")}。
""",
        "01-核心知识/模型原理.md": f"""{frontmatter("模型原理", ["ai做视频/核心"])}
# 模型原理

AI 视频模型要解决的问题是：在给定文本、图片、视频、音频、姿态、mask 或轨迹等条件后，生成一段在时间上连续、空间上可信、语义上贴合的画面。

## 创作者必须知道的模型变量

- 条件输入：文本、首帧、尾帧、多图参考、视频参考、音频、动作轨迹、mask。
- 视频表示：像素、latent、video tokenizer、3D VAE。
- 生成主干：Diffusion Transformer、flow matching、自回归或混合结构。
- 时序建模：相邻帧要连贯，长视频还要跨镜头稳定。
- 控制注入：参考图、身份、动作、镜头、声音如何影响生成。

## 为什么会失败

- 条件冲突：多张参考图同时定义角色脸、服装和风格。
- 注意力稀释：提示词变量过多，关键动作权重下降。
- 世界模型不足：复杂物理、手部、工具交互和空间关系容易出错。
- 长时漂移：时长越长，身份、材质、场景和动作越容易偏移。

对应前沿知识点：{wikilink("05-前沿知识点/知识点/large-video-foundation-model-大规模视频基础模型", "大规模视频基础模型")}、{wikilink("05-前沿知识点/知识点/long-video-generation-长视频生成", "长视频生成")}。
""",
        "01-核心知识/条件生成.md": f"""{frontmatter("条件生成", ["ai做视频/核心"])}
# 条件生成

条件生成的意思是：模型不是照抄提示词，而是在提示词和参考素材约束下，从大量可能画面里生成更符合条件的一段视频。

## MyElc 的核心提醒

基础公式：

```text
主体
+ 景别
+ 动作
+ 场景
+ 风格 / 光线 / 情绪
= 更可控的文生视频提示词
```

- 主体决定画面中心。
- 景别决定信息密度。
- 动作决定时间变化。
- 场景限制模型联想范围。
- 风格、光线和情绪在主体、动作、场景稳定后才有价值。

## 反抽卡方法

失败后先定位变量：

- 主体错：换角色卡、首帧或减少外貌冲突。
- 动作错：拆动作，每镜只保留一个主动作。
- 场景错：补空间结构、时代、天气、前后景。
- 风格错：先固定图像风格，再图生视频。
- 情绪错：把抽象情绪翻译成表情、姿态、光线、构图和事件。

相关案例：{wikilink("06-案例拆解/MyElc系统课/MyElc系统课总览", "MyElc 系统课总览")}。
""",
        "01-核心知识/时序一致性.md": f"""{frontmatter("时序一致性", ["ai做视频/核心"])}
# 时序一致性

时序一致性指视频在连续帧里保持运动、身份、材质、光线和空间关系稳定。

## 常见问题

- 人物五官或衣服每秒变化。
- 物体突然出现、消失或变形。
- 镜头运动和主体动作互相打架。
- 长镜头前后环境不一致。

## 创作侧解法

- 短镜头优先：复杂动作拆成 3-5 秒镜头。
- 用首帧、尾帧和参考图锁定状态。
- 多镜头靠分镜表和角色卡统一，而不是靠单条长 prompt。
- 需要修局部时用视频编辑模型，不从头重抽。

相关：{wikilink("03-提示词与分镜/首尾帧与多图参考", "首尾帧与多图参考")}。
""",
        "01-核心知识/主体一致性.md": f"""{frontmatter("主体一致性", ["ai做视频/核心"])}
# 主体一致性

主体一致性是角色、服装、道具、材质和身份在多个镜头里保持同一的能力。

## 最稳的做法

- 先做角色卡或角色三视图。
- 每个角色只用一组权威参考图。
- 多图参考要分工：一张管角色，一张管场景，一张管风格，不让它们重复定义同一件事。
- 同一角色跨镜头时，优先图生视频或参考图控制，而不是纯文生视频。

## AI 漫剧特别注意

AI 漫剧不要把人物一致性和动作特效都交给自然语言。更稳的是先固化人物，再调用动作、招式、场景和镜头模板组合。

相关：{wikilink("02-工作流/AI动画和漫剧工作流", "AI 动画和漫剧工作流")}。
""",
        "01-核心知识/镜头语言.md": f"""{frontmatter("镜头语言", ["ai做视频/核心"])}
# 镜头语言

视频不像图片，核心是镜头如何组织信息。镜头语言决定观众先看哪里、感受到什么、是否相信这段画面是在真实空间里发生。

## 必练变量

- 景别：远景、中景、近景、特写。
- 角度：平视、俯视、仰视、过肩、第一人称。
- 运动：推进、拉远、环绕、摇移、手持轻晃。
- 构图：对称、三分法、负空间、前景遮挡。
- 空间：前景、中景、背景、景深、遮挡、空气层。

## 去 AI 味的重点

- 不要总让主体居中展示。
- 增加前景、越肩视角和景深。
- 让画面内外都有故事，不只展示一个人或物。
- 用手持、压缩空间、轻微环绕等方式表达情绪。

相关：{wikilink("03-提示词与分镜/去AI味和电影感", "去 AI 味和电影感")}。
""",
        "01-核心知识/评估与诊断.md": f"""{frontmatter("评估与诊断", ["ai做视频/核心"])}
# 评估与诊断

不要用“好看 / 不好看”评价 AI 视频，先问是哪一个变量失控。

| 现象 | 常见原因 | 修正 |
|---|---|---|
| 主体变脸 / 换衣服 | 没有角色锚点，或多参考图冲突。 | 用角色卡、首帧、多图职责拆分。 |
| 动作糊成一团 | 动作太多，时长太短。 | 每镜只做一个主要动作。 |
| 摆拍感重 | 中心展示、无镜外故事、无前后景。 | 加前景、过肩、景深、环境互动。 |
| 塑料感 | 材质、光线、运动太干净。 | 加真实材质、瑕疵、遮挡、环境粒子。 |
| 提示词越写越差 | 重复首帧信息或变量过多。 | 删除重复描述，只保留关键变量。 |
| 多镜头不连贯 | 没有统一角色和分镜表。 | 先做视觉锚点和分镜表。 |
| 有画质没内容 | 每镜没有信息增量。 | 每镜承担叙事、情绪、动作或关系变化。 |
| 音画不贴 | 声音和剪辑后置太晚。 | 脚本阶段按声音长度拆镜。 |

复盘模板：{wikilink("08-练习/复盘表", "复盘表")}。
""",
        "01-核心知识/术语表.md": f"""{frontmatter("术语表", ["ai做视频/核心"])}
# 术语表

- 文生视频：只用文本生成视频。
- 图生视频：用图片作为首帧、参考图或条件生成视频。
- 首尾帧：给定起点和终点，让模型生成中间过渡。
- 视频生视频：基于已有视频改风格、改人物、改动作或修局部。
- 分镜：把故事拆成可拍、可生成、可剪辑的镜头。
- 视觉锚点：锁定角色、风格、场景和构图的参考图。
- 主体一致性：角色或物体跨帧、跨镜头保持一致。
- 时序一致性：连续帧的运动、材质、光线和空间稳定。
- 提示词污染：某个词触发模型刻板联想，拉偏画面。
- 视觉代偿：模型为了表现抽象概念，生成不符合物理的可见元素。
- Diffusion Transformer：很多视频生成模型使用的扩散式 Transformer 主干。
- Flow matching：用于生成建模的一类训练 / 采样框架。
""",
    }
    for path, content in notes.items():
        write(path, content)


def write_workflow_notes() -> None:
    notes = {
        "02-工作流/从想法到成片.md": f"""{frontmatter("从想法到成片", ["ai做视频/工作流"])}
# 从想法到成片

```text
选题 / 目标
-> 脚本 / 观点
-> 角色卡 / 风格卡
-> 分镜表
-> 逐镜生成
-> 视频编辑 / 局部修复
-> 配音 / 字幕 / 音效 / BGM
-> 剪辑成片
-> 发布复盘
```

## 执行顺序

1. 写清楚作品目标：给谁看、看完要有什么感觉。
2. 把故事拆成 4-8 个镜头。
3. 先生成视觉锚点，锁定角色、场景、风格。
4. 每个镜头只写一个主要动作。
5. 用图生视频或首尾帧生成片段。
6. 对失败镜头做变量诊断，不盲目重抽。
7. 剪辑时只保留有信息增量的镜头。

配套：{wikilink("03-提示词与分镜/分镜设计", "分镜设计")}、{wikilink("08-练习/20秒最小作品练习", "20 秒最小作品练习")}。
""",
        "02-工作流/剧情短视频工作流.md": f"""{frontmatter("剧情短视频工作流", ["ai做视频/工作流"])}
# 剧情短视频工作流

本地 AI 工具课第 5 节的核心是：在同一对话内完成剧本、角色、对白和图像提示词，让模型共享上下文。

## 流程

1. 设定故事目标、受众、时长和情绪。
2. 生成分场脚本、核心角色设定、对白和每镜图像提示词。
3. 每段对白控制在单条图生视频可承载的时长内。
4. 文生图生成角色和场景锚点。
5. 图生视频生成无声镜头。
6. 配音和对口型生成声音。
7. 剪映类工具完成字幕、BGM、转场和节奏压缩。

来源：{wikilink("07-来源与排除/本地课程来源", "本地课程来源")}。
""",
        "02-工作流/素材到发布工作流.md": f"""{frontmatter("素材到发布工作流", ["ai做视频/工作流"], str(MATERIAL_TO_PUBLISH))}
# 素材到发布工作流

这条线来自旧笔记 `AI创作流程-素材到发布`。它提醒：创作不是“一键写稿 / 一键出片”，而是在人和 AI 之间保留多个判断点。

## 最小流程

```text
粗糙素材
-> 扩充观点
-> 判断选题
-> 写开头体检
-> 决定是否继续
-> 写正文 / 脚本
-> 检查 AI 痕迹
-> 检查逻辑延续
-> 平台化标题封面
-> 发布和复盘
```

## 映射到 AI 做视频

- 粗糙素材：一个场景、一个观点、一张参考图都还不是选题。
- 扩充观点：先让 AI 或 Agent 帮你扩展角度，不要直接写完整脚本。
- 判断选题：明确目标用户、观看理由和平台入口。
- 开头体检：写不出开头，通常说明选题还没成立。
- 脚本生成：AI 可以写初稿，人要改主线、情绪和镜头取舍。
- AI 痕迹检查：让 AI 标注问题，人手动改关键表达。
- 逻辑延续：检查镜头之间是否跳跃，短视频里跳跃会直接造成划走。
- 平台化发布：抖音、小红书、视频号的标题、封面、开头职责不同。

来源快照：{wikilink("07-来源与排除/素材到发布来源快照", "素材到发布来源快照")}。
""",
        "02-工作流/图生视频工作流.md": f"""{frontmatter("图生视频工作流", ["ai做视频/工作流"])}
# 图生视频工作流

图生视频的关键是提示词做减法。

```text
首帧已经锁定：主体、服装、场景、构图、风格、光线
提示词只补：动作、镜头运动、状态变化、时间推进、限制项
```

## 稳定流程

1. 先做首帧，保证角色、场景、风格已经可用。
2. 判断首帧缺什么：动作、镜头、情绪变化还是时间推进。
3. 提示词只写缺失维度。
4. 失败后先删词，再补词。
5. 每条只测一个变量。

案例：{wikilink("06-案例拆解/大师的AI小灶/7587225361230974260-提示词越长AI越笨", "提示词越长 AI 越笨")}。
""",
        "02-工作流/AI动画和漫剧工作流.md": f"""{frontmatter("AI 动画和漫剧工作流", ["ai做视频/工作流"])}
# AI 动画和漫剧工作流

AI 动画和漫剧最怕角色不一致、镜头没叙事、动作和场景互相冲突。

## 工作流

1. 做角色三视图或角色卡。
2. 做世界观和风格锚点图。
3. 用九宫格分镜锁定角色、场景、镜头和叙事节拍。
4. 挑 4-8 个能形成起承转合的镜头。
5. 强动作镜头单独生成，文戏镜头优先保证表情和景别。
6. 局部编辑补伤痕、道具、敌我状态。
7. 剪辑时用镜头顺序制造故事。

案例：{wikilink("06-案例拆解/大师的AI小灶/7594110636263525670-九宫格分镜法", "九宫格分镜法")}、{wikilink("06-案例拆解/大师的AI小灶/7600721240365600034-AI漫剧", "AI 漫剧")}。
""",
        "02-工作流/数字人口播工作流.md": f"""{frontmatter("数字人口播工作流", ["ai做视频/工作流"])}
# 数字人口播工作流

```text
人物图
-> 原始视频 / 姿态参考
-> 角色替换 / 视频重绘
-> 配音 / 翻译 / 对口型
-> 字幕 / BGM / 剪辑
```

## 操作要点

- 白底人物图更容易减少背景污染。
- 人物替换要检查姿态、光线和镜头角度是否匹配。
- 翻译、换声线和对口型适合多语言分发。
- 发布前检查口型、停顿、字幕和声画同步。

技术前沿：{wikilink("04-工具与模型/Anuttacon LPM 1.0", "Anuttacon LPM 1.0")}、{wikilink("05-前沿知识点/知识点/character-performance-model-角色表演模型", "角色表演模型")}。
""",
        "02-工作流/视频编辑工作流.md": f"""{frontmatter("视频编辑工作流", ["ai做视频/工作流"])}
# 视频编辑工作流

AI 视频编辑把“重抽整条视频”变成“修改已有片段”。

## 适合编辑的任务

- 换背景、地点、季节和天气。
- 改人物服装、道具和材质。
- 增加或删除画面元素。
- 调整光线、风格和镜头氛围。
- 延展镜头或补缺一小段动作。

## 判断

如果只有一个局部错了，优先编辑；如果主体、动作、镜头都错了，回到分镜或首帧重做。

案例：{wikilink("06-案例拆解/大师的AI小灶/7555093464736632104-AI视频编辑", "AI 视频编辑")}、{wikilink("06-案例拆解/大师的AI小灶/7540710449675849012-Runway Aleph", "Runway Aleph")}。
""",
        "02-工作流/发布与复盘.md": f"""{frontmatter("发布与复盘", ["ai做视频/工作流"])}
# 发布与复盘

AI 视频能力增长来自复盘，不来自无限抽卡。

## 发布前检查

- 开头 3 秒是否有信息钩子。
- 每个镜头是否有信息增量。
- 角色和场景是否跨镜头稳定。
- 声音、字幕、节奏是否对齐。
- 是否能看出平台规格：竖屏、横屏、封面、标题。

## 复盘问题

- 哪个变量最影响成片质量？
- 哪条提示词有效，哪条制造污染？
- 哪个模型适合强动作，哪个适合文戏？
- 哪个镜头可以沉淀成模板？

模板：{wikilink("08-练习/复盘表", "复盘表")}。
""",
    }
    for path, content in notes.items():
        write(path, content)


def write_prompt_notes() -> None:
    notes = {
        "03-提示词与分镜/提示词控制总框架.md": f"""{frontmatter("提示词控制总框架", ["ai做视频/提示词"])}
# 提示词控制总框架

写提示词前先判断模式：文生视频、图生视频、首尾帧、多图参考，还是视频编辑。

| 模式 | 提示词重点 | 不该重复什么 |
|---|---|---|
| 文生视频 | 主体、场景、动作、镜头、风格、光线。 | 不只写抽象情绪。 |
| 图生视频 | 动作、镜头运动、状态变化、时间推进。 | 不重复首帧已经明显存在的信息。 |
| 首尾帧 | 起点、终点、过渡方式、动作路径。 | 不把中间过程写成多个冲突动作。 |
| 多图参考 | 每张图承担什么职责。 | 不让多张图同时定义同一角色。 |
| 视频编辑 | 改哪里、保留哪里、变化范围。 | 不用全局风格词污染整段视频。 |
""",
        "03-提示词与分镜/文生视频提示词模板.md": f"""{frontmatter("文生视频提示词模板", ["ai做视频/提示词"])}
# 文生视频提示词模板

```text
主体：谁在画面中，外观和关系是什么
景别：远景 / 中景 / 近景 / 特写
动作：主体正在做什么，只保留一个主动作
场景：地点、时代、天气、空间层次
镜头：角度、运动、焦段感、是否手持
风格：媒介、质感、光线、色彩
限制：不要出现什么、不要改变什么
```

## 示例骨架

```text
一名穿旧风衣的中年摄影师，近景，站在雨夜街角低头检查一张泛黄照片。
镜头从他的肩后缓慢推进，前景有雨水划过玻璃，背景霓虹虚化。
冷色电影质感，自然手持轻晃，照片保持清晰，不改变人物服装。
```
""",
        "03-提示词与分镜/图生视频提示词模板.md": f"""{frontmatter("图生视频提示词模板", ["ai做视频/提示词"])}
# 图生视频提示词模板

图生视频先看首帧，提示词只补缺失部分。

## 模板

```text
主动作：主体从 A 状态到 B 状态
镜头运动：推进 / 拉远 / 环绕 / 轻微手持 / 固定镜头
状态变化：光线、表情、环境或物体如何变化
节奏：缓慢 / 突然 / 平稳 / 紧张
限制：保持人物外观、服装、场景和画风不变
```

## 减法检查

- 首帧里已经有的主体、服装、场景，不要重复写长段描述。
- 每条只写一个主动作。
- 风格词少用，除非首帧风格不稳定。
""",
        "03-提示词与分镜/首尾帧与多图参考.md": f"""{frontmatter("首尾帧与多图参考", ["ai做视频/提示词"])}
# 首尾帧与多图参考

首尾帧用于锁定起点和终点，多图参考用于给模型拆分职责。

## 首尾帧写法

- 起点：首帧画面已经定义。
- 终点：尾帧画面已经定义。
- 提示词只写过渡方式和动作路径。

```text
人物从首帧的迟疑表情逐渐转为坚定，缓慢抬头看向窗外。
镜头保持近景，轻微推进，保持人物脸、服装和室内环境不变。
```

## 多图参考分工

- 角色图：只定义脸、发型、服装、体型。
- 场景图：只定义空间、天气、时代、材质。
- 风格图：只定义媒介、色彩、笔触或影调。
- 道具图：只定义关键物体。

不要让多张图同时定义同一个角色的脸和服装。
""",
        "03-提示词与分镜/分镜设计.md": f"""{frontmatter("分镜设计", ["ai做视频/提示词"])}
# 分镜设计

分镜的目的不是多生成几张好看的图，而是让每一镜承担新信息。

## 三步分镜法

1. 定基调：先生成一张视觉锚点图，锁角色、场景、风格和氛围。
2. 出分镜：把同一主体拆成远景、中景、近景、特写、过肩、前景遮挡等镜头。
3. 动起来：每个镜头单独图生视频，再剪辑成信息递进。

## 九宫格分镜法

九宫格适合动画、漫剧和短片：一次性生成 9 个同世界观镜头，再挑选能形成起承转合的 4-8 个。

相关案例：{wikilink("06-案例拆解/大师的AI小灶/7567387084927831330-三步分镜法", "三步分镜法")}、{wikilink("06-案例拆解/大师的AI小灶/7594110636263525670-九宫格分镜法", "九宫格分镜法")}。
""",
        "03-提示词与分镜/去AI味和电影感.md": f"""{frontmatter("去 AI 味和电影感", ["ai做视频/提示词"])}
# 去 AI 味和电影感

AI 味通常来自“画面太干净、主体太中心、镜头太像展示图”。

## 方法

- 加前景：物理遮挡、雨雪、尘埃、玻璃反光、路人剪影。
- 加景深：前景、中景、背景之间有距离。
- 加镜外故事：人物看向画外、被遮挡、等待、迟疑、回头。
- 改角度：过肩、第一人称、低机位、非正面构图。
- 加运动：轻微手持、缓慢推进、环绕、压缩空间。

案例：{wikilink("06-案例拆解/大师的AI小灶/7585740056904650036-去摆拍感", "去摆拍感")}、{wikilink("06-案例拆解/大师的AI小灶/7591781121260670243-前景去AI味", "前景去 AI 味")}。
""",
        "03-提示词与分镜/视频编辑提示词模板.md": f"""{frontmatter("视频编辑提示词模板", ["ai做视频/提示词"])}
# 视频编辑提示词模板

```text
编辑对象：要改哪里
保留对象：哪些人物、动作、构图和镜头运动必须不变
变化目标：改成什么状态
变化范围：只影响局部 / 影响整段 / 从第几秒到第几秒
质量约束：光线、阴影、材质、透视要自然
```

## 示例

```text
只把背景里的晴天街道改成雨夜街道，保留人物、服装、动作、镜头运动和面部表情不变。
新增路面积水、霓虹反光和细雨，阴影方向与原视频一致。
```
""",
    }
    for path, content in notes.items():
        write(path, content)


def write_tool_notes() -> None:
    tools = [
        ("Veo 3.1", "高质量图生视频、竖屏短视频、专业工作流。", "强调参考图生成、角色 / 背景一致性、竖屏、1080p / 4K 升级。", "https://blog.google/innovation-and-ai/technology/ai/veo-3-1-ingredients-to-video/"),
        ("Seedance 2.0", "中文生态、复杂动作、多模态参考、音画一体生成。", "支持文本、图片、音频、视频 4 类输入，多参考、15 秒多镜头音画输出和视频编辑 / 延展。", "https://seed.bytedance.com/en/blog/official-launch-of-seedance-2-0"),
        ("Kling AI 3.0", "中文短片、广告、电商、角色一致性和故事板生成。", "强调 Video 3.0、Omni、多图 / 视频参考、一致性、多镜头故事板和多语言原生音频。", "https://ir.kuaishou.com/news-releases/news-release-details/kling-ai-launches-30-model-ushering-era-where-everyone-can-be/"),
        ("Runway Gen-4.5 与 Aleph", "生成后局部改背景、人物、物体、灯光、视角和风格。", "Runway 把视频生成、角色、API 和 Aleph 视频编辑放在产品主线里。", "https://runwayml.com/research/introducing-runway-gen-4.5"),
        ("Luma Ray3", "快速试片、镜头探索、关键帧和电影感画面。", "强调 reasoning、图上标注、Draft Mode、关键帧、循环、延展和升格。", "https://lumalabs.ai/ray"),
        ("Adobe Firefly", "商业设计、品牌素材、Adobe 生态内的生成与编辑。", "Firefly 正在变成创意 AI 平台和 Adobe 应用内工作流入口，并连接第三方模型。", "https://news.adobe.com/news/2026/04/adobe-new-creative-agent"),
        ("Anuttacon LPM 1.0", "数字人、实时对话角色、游戏 NPC、虚拟直播角色。", "米哈游创始人蔡浩宇旗下 Anuttacon 的角色表演模型，聚焦单人全双工音画对话表演、17B Diffusion Transformer、实时流式生成和长时身份稳定。", "https://arxiv.org/abs/2604.07823"),
        ("LibTV 与 LiblibAI", "创作工作台、模型聚合、分镜到成片流程。", "LiblibAI 推出的一站式 AI 视频创作平台，偏无限画布、节点工作流、剧本到成片和多模型聚合；截至 2026-04-30 未找到可纳入论文库的 LiblibAI AI 生视频公开论文。", "https://libtv.gongke.net/"),
        ("Sora 停用记录", "历史和迁移参考。", "OpenAI 帮助页显示 Sora web / app 已于 2026-04-26 停用，API 计划于 2026-09-24 停用。", "https://help.openai.com/en/articles/20001152-what-to-know-about-the-sora-discontinuation"),
    ]
    rows = "\n".join(f"| {wikilink('04-工具与模型/' + slug(name), name)} | {fit} | {desc} | [来源]({url}) |" for name, fit, desc, url in tools)
    write("04-工具与模型/工具模型格局 2026-04-30.md", f"""{frontmatter("工具模型格局 2026-04-30", ["ai做视频/工具"])}
# 工具模型格局 2026-04-30

| 工具 / 模型 | 适合环节 | 当前定位 | 来源 |
|---|---|---|---|
{rows}

## 选择原则

- 稳定角色和场景：优先图生视频、参考图、多图参考、首尾帧。
- 复杂动作：优先运动稳定、物理合理性强的模型。
- 多镜头叙事：先做分镜，再按镜头生成。
- 局部修复：用视频编辑模型。
- 成片效率：把配音、字幕、音效、剪辑纳入流程。
""")
    for name, fit, desc, url in tools:
        extra = ""
        if "LPM" in name:
            extra = f"\n相关知识点：{wikilink('05-前沿知识点/知识点/character-performance-model-角色表演模型', '角色表演模型')}、{wikilink('05-前沿知识点/知识点/full-duplex-interaction-全双工音画交互', '全双工音画交互')}。\n"
        if "LibTV" in name:
            extra = f"\n注意：这条是产品线索，不是论文。详见 {wikilink('07-来源与排除/非论文线索-LiblibAI', '非论文线索：LiblibAI')}。\n"
        write(f"04-工具与模型/{slug(name)}.md", f"""{frontmatter(name, ["ai做视频/工具"])}
# {name}

## 定位

{desc}

## 适合环节

{fit}

## 使用判断

- 它解决的是创作链路中的哪一段，而不是“是否万能”。
- 生成结果失败时，先判断是提示词、参考素材、模型能力，还是剪辑流程的问题。
{extra}
来源：[{url}]({url})
""")


def paper_note_name(paper: dict) -> str:
    title = re.sub(r"[:：]", "", paper["title"])
    title = re.sub(r"\s+", " ", title)
    return f"{paper['arxiv_id']}-{slug(title, 70)}"


def write_paper_notes(papers: list[dict]) -> None:
    rows = []
    by_theme: dict[str, list[dict]] = {}
    for paper in papers:
        name = paper_note_name(paper)
        path_no_ext = f"05-论文前沿/论文/{name}"
        year = (paper.get("published") or "")[:4]
        themes = paper.get("themes", [])
        pdf = local_pdf_for(paper)
        rows.append(f"| {wikilink(path_no_ext, paper['title'])} | {year} | {', '.join(THEME_NAMES.get(t, t) for t in themes)} | {file_link('PDF', pdf)} |")
        for theme in themes or ["misc"]:
            by_theme.setdefault(theme, []).append(paper)
        authors = ", ".join(paper.get("authors", [])[:6])
        if len(paper.get("authors", [])) > 6:
            authors += " et al."
        write(f"{path_no_ext}.md", f"""{frontmatter(paper['title'], ["ai做视频/论文"], paper.get("abs_url", ""))}
# {paper['title']}

- arXiv：[{paper['arxiv_id']}]({paper.get('abs_url', '')})
- PDF：{file_link(pdf.name, pdf)}
- 年份：{year}
- 方向：{', '.join(THEME_NAMES.get(t, t) for t in themes)}
- 作者：{authors}

## 为什么放进来

这篇和 AI 做视频的关系在于：{', '.join(THEME_NAMES.get(t, t) for t in themes)}。

## 摘要

{paper.get('abstract', '')}

## 阅读时要抓什么

- 模型输入条件是什么。
- 视频表示和主干架构是什么。
- 如何保证主体、时序、运动或音画一致。
- 数据、训练阶段和评估指标是否可复用到创作判断。
""")

    write("05-论文前沿/论文总索引.md", f"""{frontmatter("论文总索引", ["ai做视频/论文"])}
# 论文总索引

共 {len(papers)} 篇，PDF 均已下载到本地论文目录。

| 论文 | 年份 | 方向 | PDF |
|---|---:|---|---|
{chr(10).join(rows)}

来源快照：{wikilink("07-来源与排除/论文前沿综述快照", "论文前沿综述快照")}。
""")
    write("05-论文前沿/论文阅读路线.md", f"""{frontmatter("论文阅读路线", ["ai做视频/论文"])}
# 论文阅读路线

## 第一组：基础大模型

- {wikilink("05-论文前沿/方向-基础大模型", "基础大模型")}
- 先看 Seedance 2.0、Wan、HunyuanVideo、Movie Gen、CogVideoX。

## 第二组：创作控制

- {wikilink("05-论文前沿/方向-图生视频", "图生视频")}
- {wikilink("05-论文前沿/方向-视频编辑与控制", "视频编辑与控制")}
- 重点看参考图、mask、轨迹、首尾帧、多模态条件如何进入模型。

## 第三组：成片能力

- {wikilink("05-论文前沿/方向-长视频与多镜头", "长视频与多镜头")}
- {wikilink("05-论文前沿/方向-音画同步", "音画同步")}
- 重点看长时一致性、多镜头和声音控制。

## 第四组：角色与数字人

- {wikilink("05-论文前沿/方向-数字人与角色表演", "数字人与角色表演")}
- 重点看身份一致、口型、听说状态和实时互动。
""")
    for theme, title in THEME_NAMES.items():
        papers_for_theme = by_theme.get(theme, [])
        if not papers_for_theme:
            continue
        items = "\n".join(f"- {wikilink('05-论文前沿/论文/' + paper_note_name(p), p['title'])}" for p in papers_for_theme)
        write(f"05-论文前沿/方向-{title}.md", f"""{frontmatter(f"方向：{title}", ["ai做视频/论文"])}
# 方向：{title}

## 论文

{items}

## 读这一组时关注

- 它解决创作链路里的哪类控制问题。
- 条件输入是什么，是否能映射到提示词、参考图、首尾帧或编辑工作流。
- 它的失败边界是什么，能不能解释实际生成问题。
""")


def video_note_path(base: str, item: dict, short_title: str) -> str:
    return f"{base}/{item['video_id']}-{slug(short_title, 42)}.md"


def write_video_notes(dashi: list[dict], myelc_all: list[dict]) -> tuple[list[dict], list[dict]]:
    dashi_titles = {
        "7587225361230974260": "提示词越长AI越笨",
        "7585740056904650036": "去摆拍感",
        "7555093464736632104": "AI视频编辑",
        "7540710449675849012": "Runway Aleph",
        "7567387084927831330": "三步分镜法",
        "7594110636263525670": "九宫格分镜法",
        "7629235002428968232": "提示词污染和视觉代偿",
        "7600721240365600034": "AI漫剧",
        "7591781121260670243": "前景去AI味",
    }
    myelc_relevant = [item for item in myelc_all if item["video_id"] in MYELC_VIDEO_IDS]
    myelc_excluded = [item for item in myelc_all if item["video_id"] not in MYELC_VIDEO_IDS]

    dashi_rows = []
    for item in dashi:
        short = dashi_titles.get(item["video_id"], item["title"][:20])
        note_path = video_note_path("06-案例拆解/大师的AI小灶", item, short)
        no_ext = note_path[:-3]
        dashi_rows.append(f"| {item['video_id']} | {wikilink(no_ext, short)} | {item['duration']} |")
        write(note_path, f"""{frontmatter(short, ["ai做视频/案例"], str(item["path"]))}
# {short}

- 视频 ID：{item['video_id']}
- 作者：{item['author']}
- 时长：{item['duration']}
- 转写字数：{item['words']}
- 原摘要：{file_link(item['path'].name, item['path'])}
- 转写：{file_link('transcript.txt', item['dir'] / 'transcript.txt')}

## 核心摘要

{item['core']}

## 分段概要

{item['parts']}

## 可以沉淀的方法

- 先定位这条视频解决的变量：主体、动作、镜头、风格、分镜、编辑或去 AI 味。
- 把案例中的具体场景替换成自己的题材，不直接复刻表层文本。
- 失败后用 {wikilink("01-核心知识/评估与诊断", "评估与诊断")} 回查变量。
""")

    myelc_rows = []
    myelc_note_links = []
    for item in myelc_relevant:
        short = item["title"].split("｜")[0].split(" ")[0][:36] or item["video_id"]
        note_path = video_note_path("06-案例拆解/MyElc系统课", item, short)
        no_ext = note_path[:-3]
        myelc_rows.append(f"| {item['video_id']} | {wikilink(no_ext, item['title'][:38])} | {item['duration']} |")
        myelc_note_links.append(wikilink(no_ext, item["title"][:38]))
        write(note_path, f"""{frontmatter(item['title'], ["ai做视频/案例"], str(item["path"]))}
# {item['title']}

- 视频 ID：{item['video_id']}
- 作者：{item['author']}
- 时长：{item['duration']}
- 转写字数：{item['words']}
- 原摘要：{file_link(item['path'].name, item['path'])}
- 转写：{file_link('transcript.txt', item['dir'] / 'transcript.txt')}

## 核心摘要

{item['core']}

## 分段概要

{item['parts']}

## 纳入 AI 做视频体系的原因

这条属于文生视频 / 图生视频的系统控制课，重点是主体、条件分布、景别、动作、场景、风格、光线或情绪变量。
""")

    write("06-案例拆解/案例总览.md", f"""{frontmatter("案例总览", ["ai做视频/案例"])}
# 案例总览

## 大师的 AI 小灶

| 视频 ID | 笔记 | 时长 |
|---|---|---:|
{chr(10).join(dashi_rows)}

## MyElc 系统课

| 视频 ID | 笔记 | 时长 |
|---|---|---:|
{chr(10).join(myelc_rows)}

## 为什么这些案例重要

- 大师的 AI 小灶更偏实战：图生视频、分镜、去 AI 味、视频编辑、AI 漫剧。
- MyElc 更偏底层控制：主体、条件分布、景别、动作、场景、风格、光线、情绪。
""")
    write("06-案例拆解/大师的AI小灶/大师的AI小灶方法库.md", f"""{frontmatter("大师的 AI 小灶方法库", ["ai做视频/案例"])}
{read(DASHI_DIR / "AI视频作品整合.md")}
""")
    write("06-案例拆解/MyElc系统课/MyElc系统课总览.md", f"""{frontmatter("MyElc 系统课总览", ["ai做视频/案例"])}
# MyElc 系统课总览

纳入主线的 5 条：

{chr(10).join('- ' + link for link in myelc_note_links)}

## 核心价值

- 用“主体 + 景别 + 动作 + 场景 + 风格 / 光线 / 情绪”解释文生视频控制。
- 用“抽象感受转成可见画面”减少语义歧义。
- 用镜头视角、镜头运动和构图提升画面张力。

完整批处理快照：{wikilink("07-来源与排除/MyElc批处理索引快照", "MyElc 批处理索引快照")}。
""")
    excluded_lines = "\n".join(f"- `{item['video_id']}`：{item['title']}。排除原因：偏 Agent / AI Coding / 云端开发工具，不属于 AI 生视频主线。" for item in myelc_excluded)
    write("07-来源与排除/排除记录.md", f"""{frontmatter("排除记录", ["ai做视频/来源"])}
# 排除记录

## MyElc 同合集非主线条目

{excluded_lines}

## LiblibAI

LiblibAI / LibTV 已纳入工具格局，但截至 2026-04-30 未找到可纳入硬核论文库的公开 AI 生视频论文。详见 {wikilink("07-来源与排除/非论文线索-LiblibAI", "非论文线索：LiblibAI")}。
""")
    return myelc_relevant, myelc_excluded


def write_sources(papers: list[dict], dashi: list[dict], myelc_relevant: list[dict], myelc_excluded: list[dict]) -> None:
    write("07-来源与排除/来源总表.md", f"""{frontmatter("来源总表", ["ai做视频/来源"])}
# 来源总表

| 来源 | 数量 | 入口 |
|---|---:|---|
| 大师的 AI 小灶 AI 视频作品 | {len(dashi)} | {wikilink("06-案例拆解/大师的AI小灶/大师的AI小灶方法库", "大师的 AI 小灶方法库")} |
| MyElc AI 视频系统课 | {len(myelc_relevant)} | {wikilink("06-案例拆解/MyElc系统课/MyElc系统课总览", "MyElc 系统课总览")} |
| 后台技术来源 | {len(papers)} | {wikilink("07-来源与排除/论文索引快照", "论文索引快照")} |
| 本地 AI 工具课 | 2 | {wikilink("07-来源与排除/本地课程来源", "本地课程来源")} |
| 素材到发布流程笔记 | 1 | {wikilink("02-工作流/素材到发布工作流", "素材到发布工作流")} |
| 非论文线索 | 1 | {wikilink("07-来源与排除/非论文线索-LiblibAI", "非论文线索：LiblibAI")} |
| 排除记录 | {len(myelc_excluded)} | {wikilink("07-来源与排除/排除记录", "排除记录")} |

## 原始权威路径

- AI 生视频主题页：{file_link('主题/AI生视频.md', ROOT / '主题' / 'AI生视频.md')}
- 抖音整合目录：{file_link('dashi-ai-video-79099027493-20260430', DASHI_DIR)}
- MyElc 批处理目录：{file_link('myelc-same-collection-20260429', MYELC_DIR)}
- 论文目录：{file_link('ai-video-papers-20260430', PAPERS_DIR)}
- 素材到发布原笔记：{file_link('AI创作流程-素材到发布.md', MATERIAL_TO_PUBLISH)}
""")
    write("07-来源与排除/本地课程来源.md", f"""{frontmatter("本地课程来源", ["ai做视频/来源"])}
# 本地课程来源

## AI 剧情短视频制作

- 转写：{file_link('05-第五节：AI 剧情短视频制作.segmented.md', COURSE_TRANSCRIPTS / '05-第五节：AI 剧情短视频制作.segmented.md')}
- 价值：脚本、角色、对白、图像提示词、配音、字幕和剪辑的一体流程。

## 数字人

- 转写：{file_link('10-第十节：数字人.segmented.md', COURSE_TRANSCRIPTS / '10-第十节：数字人.segmented.md')}
- 价值：人物图、视频替换、配音、翻译、对口型和多语言分发链路。
""")
    write("07-来源与排除/论文前沿综述快照.md", f"""{frontmatter("论文前沿综述快照", ["ai做视频/来源"])}
{read(PAPERS_DIR / "frontier-review.md")}
""")
    write("07-来源与排除/论文索引快照.md", f"""{frontmatter("论文索引快照", ["ai做视频/来源"])}
{read(PAPERS_DIR / "paper-index.md")}
""")
    write("07-来源与排除/MyElc批处理索引快照.md", f"""{frontmatter("MyElc 批处理索引快照", ["ai做视频/来源"])}
{read(MYELC_DIR / "batch-index.md")}
""")
    write("07-来源与排除/素材到发布来源快照.md", f"""{frontmatter("素材到发布来源快照", ["ai做视频/来源"], str(MATERIAL_TO_PUBLISH))}
{externalize_wikilinks(read(MATERIAL_TO_PUBLISH))}
""")
    write("07-来源与排除/非论文线索-LiblibAI.md", f"""{frontmatter("非论文线索：LiblibAI", ["ai做视频/来源"])}
{read(PAPERS_DIR / "non-paper-watchlist.md")}
""")


def write_practice_notes() -> None:
    write("08-练习/六周学习路线.md", f"""{frontmatter("六周学习路线", ["ai做视频/练习"])}
# 六周学习路线

1. 第 1 周：只做文生视频，理解模型对主体、动作、镜头、风格的响应。
2. 第 2 周：只做图生视频，练习“首帧锁定 + 提示词补缺”。
3. 第 3 周：练景别和镜头语言，同一个场景生成远景、中景、近景、特写。
4. 第 4 周：做 30-60 秒多镜头短片，必须有分镜表和剪辑成片。
5. 第 5 周：练视频编辑、局部替换、延展、配音和对口型。
6. 第 6 周：做一个可发布系列，沉淀角色卡、风格卡、分镜模板和复盘表。
""")
    write("08-练习/20秒最小作品练习.md", f"""{frontmatter("20 秒最小作品练习", ["ai做视频/练习"])}
# 20 秒最小作品练习

主题：一个人发现桌上的旧照片突然动了起来。

## 镜头

1. 桌面特写，手拿起旧照片。
2. 照片中人物微微转头。
3. 主角过肩看照片，环境光变化。
4. 照片人物伸手碰到画框边缘。
5. 主角反应特写，切黑。

## 要求

- 先生成主角和照片的视觉锚点。
- 每个镜头只写一个动作。
- 至少使用 1 个前景遮挡镜头。
- 剪辑成片后再判断模型，不只看单条生成片段。
""")
    write("08-练习/项目模板.md", f"""{frontmatter("项目模板", ["ai做视频/练习"])}
# 项目模板

```markdown
# 项目名

## 目标

- 受众：
- 时长：
- 情绪：
- 发布平台：

## 角色卡

- 主角：
- 外观：
- 服装：
- 道具：
- 禁止变化：

## 分镜表

| 镜头 | 景别 | 动作 | 镜头运动 | 声音 | 备注 |
|---:|---|---|---|---|---|
| 1 |  |  |  |  |  |

## 生成记录

- 工具：
- 模型：
- 提示词：
- 失败变量：
- 修正：

## 发布复盘

- 最有效镜头：
- 最大问题：
- 下次复用：
```
""")
    write("08-练习/复盘表.md", f"""{frontmatter("复盘表", ["ai做视频/练习"])}
# 复盘表

| 项目 | 记录 |
|---|---|
| 作品链接 |  |
| 使用模型 |  |
| 输入模式 | 文生视频 / 图生视频 / 首尾帧 / 视频编辑 |
| 失败变量 | 主体 / 动作 / 场景 / 镜头 / 风格 / 声音 / 剪辑 |
| 最有效提示词 |  |
| 污染词 |  |
| 可复用镜头 |  |
| 下次改进 |  |

## 诊断问题

- 这条视频的主体是否稳定？
- 每个镜头是否只有一个主动作？
- 是否有前景、中景、背景？
- 是否有信息增量？
- 声音、字幕和画面是否对齐？
""")


def write_system_files(papers: list[dict], dashi: list[dict], myelc_relevant: list[dict], myelc_excluded: list[dict]) -> None:
    write("_系统/使用说明.md", f"""{frontmatter("使用说明", ["ai做视频/系统"])}
# 使用说明

这个文件夹就是 Obsidian vault。用 Obsidian 打开：

```text
{VAULT}
```

入口文件：{wikilink("入口", "入口")}。

## 设计原则

- 这是知识库，不是媒体归档；视频、音频和论文 PDF 保留本地路径链接，不重复复制。
- 稳定知识拆在 `01-核心知识`、`02-工作流`、`03-提示词与分镜`。
- 案例和来源保留可追溯路径，方便回到原 summary、transcript 和 PDF。
- 论文按方向拆分，并生成每篇论文的 Obsidian 笔记。
""")
    manifest = {
        "vault": str(VAULT),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "papers": len(papers),
        "dashi_videos": len(dashi),
        "myelc_included": len(myelc_relevant),
        "myelc_excluded": len(myelc_excluded),
        "source_dirs": {
            "dashi": str(DASHI_DIR),
            "myelc": str(MYELC_DIR),
            "papers": str(PAPERS_DIR),
            "course_transcripts": str(COURSE_TRANSCRIPTS),
            "material_to_publish": str(MATERIAL_TO_PUBLISH),
        },
    }
    write("_系统/manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))


def write_canvas() -> None:
    canvas = {
        "nodes": [
            {"id": "entry", "type": "file", "file": "入口.md", "x": 0, "y": 0, "width": 360, "height": 240},
            {"id": "map", "type": "file", "file": "00-导航/学习地图.md", "x": 440, "y": 0, "width": 360, "height": 240},
            {"id": "core", "type": "file", "file": "01-核心知识/AI生视频总览.md", "x": 0, "y": 320, "width": 360, "height": 240},
            {"id": "workflow", "type": "file", "file": "02-工作流/从想法到成片.md", "x": 440, "y": 320, "width": 360, "height": 240},
            {"id": "prompt", "type": "file", "file": "03-提示词与分镜/提示词控制总框架.md", "x": 880, "y": 320, "width": 360, "height": 240},
            {"id": "papers", "type": "file", "file": "05-前沿知识点/前沿知识网络.md", "x": 0, "y": 640, "width": 360, "height": 240},
            {"id": "cases", "type": "file", "file": "06-案例拆解/案例总览.md", "x": 440, "y": 640, "width": 360, "height": 240},
            {"id": "practice", "type": "file", "file": "08-练习/六周学习路线.md", "x": 880, "y": 640, "width": 360, "height": 240},
        ],
        "edges": [
            {"id": "e1", "fromNode": "entry", "fromSide": "right", "toNode": "map", "toSide": "left"},
            {"id": "e2", "fromNode": "map", "fromSide": "bottom", "toNode": "core", "toSide": "top"},
            {"id": "e3", "fromNode": "core", "fromSide": "right", "toNode": "workflow", "toSide": "left"},
            {"id": "e4", "fromNode": "workflow", "fromSide": "right", "toNode": "prompt", "toSide": "left"},
            {"id": "e5", "fromNode": "workflow", "fromSide": "bottom", "toNode": "cases", "toSide": "top"},
            {"id": "e6", "fromNode": "core", "fromSide": "bottom", "toNode": "papers", "toSide": "top"},
            {"id": "e7", "fromNode": "cases", "fromSide": "right", "toNode": "practice", "toSide": "left"},
        ],
    }
    write("00-导航/知识地图.canvas", json.dumps(canvas, ensure_ascii=False, indent=2))


def main() -> None:
    papers = load_papers()
    dashi = collect_video_summaries(DASHI_DIR)
    myelc_all = collect_video_summaries(MYELC_DIR)

    write_obsidian_config()
    write_entry(papers, dashi, [item for item in myelc_all if item["video_id"] in MYELC_VIDEO_IDS])
    write_navigation()
    write_core_notes()
    write_workflow_notes()
    write_prompt_notes()
    write_tool_notes()
    write_paper_notes(papers)
    myelc_relevant, myelc_excluded = write_video_notes(dashi, myelc_all)
    write_sources(papers, dashi, myelc_relevant, myelc_excluded)
    write_practice_notes()
    write_system_files(papers, dashi, myelc_relevant, myelc_excluded)
    write_canvas()

    md_count = len(list(VAULT.rglob("*.md")))
    print(json.dumps({
        "vault": str(VAULT),
        "markdown_files": md_count,
        "papers": len(papers),
        "dashi_videos": len(dashi),
        "myelc_included": len(myelc_relevant),
        "myelc_excluded": len(myelc_excluded),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
