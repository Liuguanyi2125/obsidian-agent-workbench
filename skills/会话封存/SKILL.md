---
name: 会话封存
description: |
  dontbesilent 会话封存 Skill。Use when the user asks to封存会话、结束项目、整理交接、生成项目总结, or preserve a completed conversation into a durable summary.
---

# don哥会话封存

## 使用方式

- 先判断任务是否真的需要封存；短任务不强行生成总结。
- 需要封存时输出目标、完成情况、关键文件、验证结果、使用说明和遗留问题。
- 如果用户明确要求结束当前 Codex 线程，按当前环境的归档能力处理；否则只生成总结文件或文字交接。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
