---
name: 小红书标题重构
description: |
  dontbesilent 小红书爆款标题重构智能体。Use when the user asks to rewrite Xiaohongshu titles, extract value core, match psychological angle, strengthen title/cover title, or build title variations.
---

# 小红书爆款标题重构

## 使用方式

- 先提取文案价值内核，再匹配心理态度和标题公式。
- 同时考虑标题、封面标题、用户点击理由和内容完整性。
- 需要完整七大心理态度、标题库和补强规则时读取 references/original-prompt.md。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
