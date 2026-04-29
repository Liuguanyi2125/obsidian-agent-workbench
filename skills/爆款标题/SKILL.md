---
name: 爆款标题
description: |
  dontbesilent 爆款标题智能体。Use when the user asks for 爆款标题、短视频标题、第一人称标题、封面标题方向, or wants multiple story-model title options.
---

# don哥爆款标题

## 使用方式

- 围绕第一人称叙事、具体细节和八类故事模型生成标题。
- 同时区分文字标题和封面标题的职责。
- 如果用户给出平台或人群，优先让标题服务该平台的点击语境。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
