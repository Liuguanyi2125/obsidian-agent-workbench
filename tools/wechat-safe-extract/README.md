# WeChat Safe Extract

本工具用于把用户**手动提供**的微信聊天截图、剪贴板文本或纯文本文件整理成 AI 可分析的 Markdown / JSON。

要把账号风控风险降到 0，前提是工作流必须停在“用户可见内容”这一层：你手动复制、手动截图或手动保存文本，本工具只处理这些输入。不要把它改造成自动控制微信、读取微信本地文件或接入个人微信 MCP 的工具。

安全边界：

- 不连接微信服务器。
- 不读取微信数据库。
- 不扫描微信进程内存。
- 不重签名微信客户端。
- 不注册或启动个人微信 MCP。
- 不发送消息、不加好友、不发朋友圈、不做自动化操作。
- 只处理你已经能在屏幕上看到、手动截图、手动复制或手动保存的内容。

这意味着它规避的是账号风控风险；但聊天内容本身仍然是隐私数据，后续发给 AI 前仍要自己判断是否需要脱敏。

## 用法

### 1. 从剪贴板导入

先在微信里手动选中消息并复制，然后运行：

```bash
python3 tools/wechat-safe-extract/safe_wechat_extract.py clipboard --chat-name "群名或联系人"
```

### 2. 从截图 OCR 导入

先手动截图保存到本地，然后运行：

```bash
python3 tools/wechat-safe-extract/safe_wechat_extract.py images /path/to/截图1.png /path/to/截图2.png --chat-name "群名或联系人"
```

也可以传一个目录：

```bash
python3 tools/wechat-safe-extract/safe_wechat_extract.py images ~/Desktop/wechat-shots --chat-name "群名或联系人"
```

### 3. 交互式截图

调用 macOS 自带截图工具，手动框选区域，然后自动 OCR：

```bash
python3 tools/wechat-safe-extract/safe_wechat_extract.py screenshot --chat-name "群名或联系人"
```

### 4. 从文本文件导入

```bash
python3 tools/wechat-safe-extract/safe_wechat_extract.py text chat.txt --chat-name "群名或联系人"
```

## 输出

默认输出到：

```text
outputs/wechat-safe-extract/<timestamp>/
```

主要文件：

- `chat_for_ai.md`：最适合直接交给 AI 分析的文本包。
- `messages.json`：结构化行记录。
- `raw_text.txt`：原始提取文本。
- `manifest.json`：来源、命令和安全边界说明。

## 自检

```bash
python3 tools/wechat-safe-extract/safe_wechat_extract.py self-check
```
