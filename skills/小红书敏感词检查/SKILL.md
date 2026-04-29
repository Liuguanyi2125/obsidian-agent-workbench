---
name: 小红书敏感词检查
description: |
  dontbesilent 小红书敏感词检查智能体。Use when the user asks for 小红书敏感词、违禁词、限流风险、广告法风险、内容审核, or safer rewrite suggestions for Xiaohongshu posts.
---

# 小红书敏感词检查

## 使用方式

- 扫描绝对化用语、医疗/功效承诺、金融收益承诺、诱导交易、低俗攻击等风险。
- 按风险等级列出原文片段、问题原因和替代表达。
- 这是发布前审稿建议，不保证平台一定通过。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
