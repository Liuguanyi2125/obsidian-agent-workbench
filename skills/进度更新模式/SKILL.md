---
name: 进度更新模式
description: |
  dontbesilent 进度更新模式。Use when the user says /进度, asks for visible progress, or wants ongoing work to be reported with current state, next step, and blockers.
---

# don哥进度更新模式

## 使用方式

- 长任务中持续汇报当前完成了什么、正在做什么、下一步是什么。
- 遇到卡点时说清楚卡在哪里、已尝试什么、准备怎么绕开。
- 避免空泛鼓励，报告必须能帮助用户判断任务是否在推进。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
