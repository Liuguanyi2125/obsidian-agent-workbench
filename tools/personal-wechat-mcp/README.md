# personal-wechat-mcp

个人微信聊天 MCP 试验环境。当前只用于本机 Codex 连接测试，不作为稳定生产能力。

## 环境

- Python: `tools/personal-wechat-mcp/.venv/`
- UI 自动化 MCP: `wechat-mcp-server==0.2.0`
- 数据库读取 MCP: `wechat-mcp-macos==0.1.1`

## Codex MCP 注册

```bash
codex mcp add wechat_personal -- "/Users/fangyuan/Documents/New project/tools/personal-wechat-mcp/.venv/bin/wechat-mcp"
codex mcp add wechat_personal_db -- "/Users/fangyuan/Documents/New project/tools/personal-wechat-mcp/.venv/bin/wechat-mcp-macos"
```

## 当前测试结论

- `wechat_personal` 能启动并暴露工具：`fetch_messages_by_chat`、`reply_to_messages_by_chat`、`add_contact_by_wechat_id`、`publish_moment_without_media`。
- `wechat_personal` 在微信 Mac `4.1.1` 上未能识别新版 UI 的搜索框和消息列表，读取当前聊天失败。
- `wechat_personal_db` 能启动并暴露工具：`get_status`、`setup`、`list_chats`、`read_messages`、`check_new`、`search`、`list_groups`、`send`。
- `wechat_personal_db` 已检测到本机数据库目录，但尚未提取密钥；未执行重签名微信或 sudo 密钥扫描。

## 本机补丁

`wechat-mcp-macos==0.1.1` 默认查找 `/Applications/WeChat.app`，但本机路径是 `/Applications/微信.app`。已在虚拟环境内给 `wechat_mcp_macos/key_extractor.py` 加本机补丁：

- 优先识别 `/Applications/微信.app`；
- 给 `osascript` 查找应用路径增加 `timeout=5`，避免卡住状态检测。

如果重建 `.venv`，需要重新应用这个补丁，或在项目内维护一个正式 wrapper。

## 风险边界

- 数据库读取版要继续启用 `list_chats` / `read_messages`，需要先退出微信并重签名 `/Applications/微信.app`，再启动微信并提取数据库密钥；这会修改微信客户端签名。
- UI 自动化版包含发送消息、加联系人、发朋友圈工具；使用前应限制调用范围，避免误发。
- 图片、语音、视频、文件内容仍需要额外下载和解析层；当前两个社区 MCP 都不能直接无损读取所有附件内容。
