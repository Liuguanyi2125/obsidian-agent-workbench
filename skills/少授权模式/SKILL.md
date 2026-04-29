---
name: 少授权模式
description: |
  dontbesilent 少授权沟通模式。Use when the user says /少授权, wants lower-friction command authorization, or asks Codex to explain commands clearly before running them.
---

# don哥少授权模式

## 使用方式

- 执行命令前用短句说明目的、影响范围和失败后果。
- 把高风险命令拆成可观察的小步，并在关键节点报告结果。
- 当前 Codex 会话仍必须遵守系统权限策略；此 skill 只改变沟通和执行节奏。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
