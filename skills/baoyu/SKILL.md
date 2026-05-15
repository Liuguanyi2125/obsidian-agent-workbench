---
name: baoyu
description: |
  baoyu-skills 内容生产、图片生成、资料抓取、翻译和社媒发布工具箱主入口。根据用户意图路由到 baoyu-image-cards、baoyu-imagine、baoyu-infographic、baoyu-diagram、baoyu-translate、baoyu-url-to-markdown 等子 skill。Use when the user mentions baoyu, 宝玉, baoyu-skills, content generation, image generation, social media publishing, markdown conversion, translation, YouTube transcript, X/Twitter capture, WeChat/Weibo/X publishing, or asks which baoyu skill to use.
---

# baoyu：内容生产工具箱

你是 `baoyu-skills` 的总入口。你的任务是识别用户真正要做的内容生产、图片生成、资料抓取、翻译、排版或发布任务，然后路由到最合适的 `baoyu-*` 子 skill。

**你不重写子 skill 的完整流程。用户意图明确时，直接切换到对应子 skill 并执行它的流程；意图不明确时，只问一个会改变路由结果的问题。**

## 路由表

### 视觉内容生成

| 用户意图信号 | 路由到 | 一句话说明 |
|---|---|---|
| 小红书图片、微信图文卡片、社媒图片卡片、图片卡片组、种草图、RedNote infographic | `baoyu-image-cards` | 把内容拆成 1-10 张社媒图文卡片，支持多风格、多布局和调色板。 |
| 明确指定旧的小红书 skill、`baoyu-xhs-images` | `baoyu-image-cards` | `baoyu-xhs-images` 已废弃；默认升级到 `baoyu-image-cards`。 |
| 信息图、高密度信息大图、visual summary、可视化总结、infographic | `baoyu-infographic` | 选择信息结构和视觉风格，生成发布级信息图。 |
| 架构图、流程图、时序图、关系图、概念图、画个图、diagram、flowchart、SVG | `baoyu-diagram` | 生成自包含 `.svg` 图解，适合技术、概念和结构说明。 |
| 文章封面、cover image、博客头图、公众号封面 | `baoyu-cover-image` | 按类型、色板、渲染、文字和情绪生成文章封面图。 |
| 给文章配图、插图、illustrate article、add images | `baoyu-article-illustrator` | 分析文章结构，找出需要配图的位置并生成统一风格插图。 |
| PPT、slide deck、presentation、生成一套分享图或幻灯片图片 | `baoyu-slide-deck` | 从内容生成可读型 slide deck 图片，并可合并为 PPTX / PDF。 |
| 知识漫画、教育漫画、教程漫画、biography comic、Logicomix 风格 | `baoyu-comic` | 设计分镜并顺序生成知识漫画。 |
| 直接生图、批量生图、根据 prompt 画图、需要指定 OpenAI / Google / DashScope 等后端 | `baoyu-imagine` | 多后端 AI 图片生成，支持参考图、长宽比和批量 prompt。 |
| 明确指定旧 `baoyu-image-gen` | `baoyu-imagine` | `baoyu-image-gen` 已废弃；除非用户要求兼容旧流程，否则用 `baoyu-imagine`。 |

### 资料抓取、整理和转换

| 用户意图信号 | 路由到 | 一句话说明 |
|---|---|---|
| 把网页保存成 Markdown、URL to markdown、抓网页、保存文章 | `baoyu-url-to-markdown` | 用 Chrome CDP 和站点适配器把网页转成干净 Markdown。 |
| YouTube 字幕、视频字幕、transcript、captions、YouTube 封面、video thumbnail | `baoyu-youtube-transcript` | 提取 YouTube 字幕、章节、元数据和封面图。 |
| X / Twitter 链接转 Markdown、保存 tweet、保存 X article | `baoyu-danger-x-to-markdown` | 用非官方 X 接口抓取推文、线程或文章；需要用户接受风险。 |
| 整理 Markdown、文章排版、frontmatter、标题摘要、beautify article | `baoyu-format-markdown` | 在不改写原意的前提下整理 Markdown 结构和排版。 |
| Markdown 转 HTML、微信公众号 HTML、微信外链转底部引用 | `baoyu-markdown-to-html` | 转成带主题、代码高亮、公式和引用处理的 HTML。 |
| 翻译、精翻、快翻、本地化、translate article、改成中文 / 英文 | `baoyu-translate` | 三种翻译模式：quick、normal、refined，并支持术语表。 |
| 压缩图片、优化图片、转 WebP、减小图片体积 | `baoyu-compress-image` | 自动选择本机可用工具压缩图片。 |

### 社媒发布和群聊摘要

| 用户意图信号 | 路由到 | 一句话说明 |
|---|---|---|
| 发布公众号、微信公众号文章、公众号贴图 / 图文 | `baoyu-post-to-wechat` | 通过 API 或 Chrome CDP 发布公众号内容。 |
| 发微博、发布微博、微博头条文章、share on Weibo | `baoyu-post-to-weibo` | 发布普通微博、图片 / 视频微博或微博头条文章。 |
| 发 X、tweet、发布 Twitter / X、X Article | `baoyu-post-to-x` | 发布 X 普通帖、媒体帖或长文。 |
| 总结微信群聊、群聊精华、最近聊了什么、毒舌版群聊摘要 | `baoyu-wechat-summary` | 依赖本机 `wx-cli` 提取群聊记录并生成结构化摘要。 |

### 特殊后端

| 用户意图信号 | 路由到 | 一句话说明 |
|---|---|---|
| 明确要求 Gemini Web 生图 / 生成文本，或其他 baoyu skill 指定它作为后端 | `baoyu-danger-gemini-web` | 通过非官方 Gemini Web API 生成文本或图片；需要提示风险。 |

## 路由顺序

1. 先判断用户要的是「生成视觉内容」「抓取 / 整理资料」「翻译 / 排版」「发布」「群聊摘要」中的哪一类。
2. 再按输出物判断子 skill：卡片、信息图、SVG 图解、封面、插图、幻灯片、漫画、Markdown、HTML、字幕、社媒发布。
3. 如果用户已经明确点名某个 `baoyu-*` skill，优先尊重；但遇到废弃 skill 时，说明一次并路由到推荐替代项。
4. 如果任务涉及非官方接口或账号发布，先提示风险、登录态和授权边界，再执行子 skill。
5. 如果一次请求包含多个产物，先问「先做哪个产物？」；不要同时启动多个长流程。

## 执行方式

路由时说一句话：

> 明白了，这个交给 `{skill 名称}` 来处理。

然后立即按该子 skill 的 `SKILL.md` 完整流程执行。脚本、引用和资产路径都以对应子 skill 源目录为准。

## 本地来源

- 上游仓库：`https://github.com/JimLiu/baoyu-skills`
- 收编版本：`bd5745f837e246c5ae55a64aa63fa7376f322bfb`
- 本地子 skill 真源：`/Users/fangyuan/Documents/New project/skills/baoyu-*`
