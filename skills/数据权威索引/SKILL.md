---
name: 数据权威索引
description: |
  dontbesilent 数据权威索引更新。Use when the user says /updateSourceOfTruth、更新数据权威索引、整理真源、维护 SOURCE_OF_TRUTH.md, or asks to establish which project files are authoritative.
---

# don哥数据权威索引更新

## 使用方式

- 先读取当前仓库的 SOURCE_OF_TRUTH.md，再判断是否需要新增、修改或合并权威索引。
- 只记录长期有效的真源、路径和冲突规则；不要把临时观察写进真源文件。
- 如果需要完整规则，读取 references/original-prompt.md 后执行。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
