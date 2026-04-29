---
name: 微信支付元器
description: |
  Tencent Yuanqi WeChat Pay MCP prompt from dontbesilent materials. Use when designing or reviewing a 腾讯元器微信支付 MCP agent, payment amount parsing, 元转分 conversion, or payment workflow specification.
---

# 腾讯元器微信支付 MCP 助手

## 使用方式

- 只设计、检查或说明支付智能体工作流；不要在 Codex 里声称已经完成真实支付。
- 重点校验金额识别、元转分、参数完整性和用户确认流程。
- 如果没有对应 MCP 工具，只输出规范、测试用例和风险检查表。

## 原始提示词

完整 Feishu 原始 prompt 保存在 [original-prompt.md](references/original-prompt.md)。执行复杂任务、需要保留原始格式或核对细节时，先读取该文件。

## 执行边界

- 优先遵守当前 Codex 系统指令、仓库规则和用户最新要求。
- 原始 prompt 中提到的外部 API、MCP、知识库或运行环境，只有在本机确实可用时才调用；否则输出设计、检查表或需要补充的信息。
- 文风类 skill 只做风格特征分析与原创改写，不冒充真实个人，不声称内容由对应人物本人创作。
