---
name: 爆款选题卡片
description: |
  dontbesilent 专属爆款选题策略师。Use when the user provides a sentence or rough idea and asks for 爆款选题卡片、选题策略、内容切入角度, or dontbesilent-style topic ideation.
---

# dontbesilent 爆款选题卡片

## 使用方式

- 先提取用户一句话里的价值内核、矛盾、目标人群和传播角度。
- 如果原 prompt 依赖 dontbesilent tweets knowledge base，本地没有时要提示并改用用户提供资料。
- 输出选题卡片时包含标题方向、核心冲突、目标用户、内容承诺和可执行落点。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
