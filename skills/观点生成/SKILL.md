---
name: 观点生成
description: |
  dontbesilent 帮你写观点。Use when the user wants观点、犀利判断、内容立场、基于 dontbesilent 材料写看法, or a concise opinion section for an article.
---

# dontbesilent 观点生成

## 使用方式

- 先识别用户想表达的对象、立场和要反驳的常识。
- 如果缺少 dontbesilent 知识库或上下文，先向用户要材料或用当前资料明确标注推断。
- 输出观点时保持清晰判断、论据来源和可继续展开的方向。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
