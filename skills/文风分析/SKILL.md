---
name: 文风分析
description: |
  Style DNA analysis prompt from dontbesilent materials. Use when the user asks for 文风分析、风格拆解、文风 DNA、风格谱系、六维雷达图、逆向生成提示词, or wants an evidence-based philosophical and rhetorical analysis of a text's style.
---

# 文风 DNA 深度解析系统

## 使用方式

- 用于单篇文本、同一作者同一场景语料组的深度文风分析，以及从文本反推可复用的风格提示词。
- 先判断语料是否一致；如果话题、场景、受众或表达目的混杂，先分组，再分别分析，不要把不同切面硬压成一个总文风。
- 默认关注哲学基础、社会与权力、修辞与句法、身体与情感、美学与谱系，并给出六维雷达图、核心矛盾点和逆向生成提示词。
- 需要完整章节结构、原始措辞或细粒度评分标准时，读取 `references/original-prompt.md`。

## 原始提示词

完整 Feishu 风格 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂分析、需要保留完整输出章节或核对原始格式时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 每个关键判断都要尽量引用原文；如果文本太短、语料不一致或证据不足，要明确低置信度，不臆造作者背景、时代信息或真实意图。
- 风格分析用于理解、借鉴和生成原创表达，不冒充真实作者，不声称输出由对应人物本人创作。
