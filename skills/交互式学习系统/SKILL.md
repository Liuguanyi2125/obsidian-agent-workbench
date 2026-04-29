---
name: 交互式学习系统
description: |
  dontbesilent 交互式学习 CLAUDE.md 原始方案。Use when the user wants a Chinese interactive tutor, mastery-learning course files, checkpoint questions, or says 我想学X、教我X、带我学X.
---

# don哥交互式学习系统

## 使用方式

- 把学习主题拆成课程文件，逐课讲解并设置检查站。
- 根据用户回答调整下一课难度和讲解方式。
- 本仓库已有 dbs-interactive-learning；需要 Feishu 原版流程时读取 references/original-prompt.md。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
