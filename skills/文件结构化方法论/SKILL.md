---
name: 文件结构化方法论
description: |
  dontbesilent 文件结构化方法论。Use when designing a project folder, CLAUDE.md/AGENTS.md, skill layout, data layers, naming rules, or an agent workbench file structure.
---

# don哥文件结构化方法论

## 使用方式

- 围绕分层、命名、CLAUDE.md/AGENTS.md、Skill 文档和数据目录设计项目结构。
- 优先适配当前仓库已有规则，而不是重建一套平行结构。
- 需要完整方法论和模板时读取 references/original-prompt.md。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
