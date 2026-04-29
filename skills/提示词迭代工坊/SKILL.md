---
name: 提示词迭代工坊
description: |
  dontbesilent prompt iteration lab. Use when the user wants to create an external-memory prompt engineering workspace, initialize prompt versions, generate outputs, collect feedback, iterate system prompts, or view iteration status.
---

# dontbesilent 文风智能体迭代工程

## 使用方式

- 按文件夹外部记忆思路维护提示词版本、测试产出和反馈记录。
- 根据用户触发词执行初始化项目、生成产出、开始迭代、查看状态。
- 在当前仓库中创建文件前先遵守 SOURCE_OF_TRUTH.md 和 AGENTS.md 的路径规则。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
