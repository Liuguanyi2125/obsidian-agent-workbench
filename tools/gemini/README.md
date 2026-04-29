# Gemini 调用工具

这个目录提供 Codex 可直接运行的 Gemini API 调用器。

## 配置

在仓库根目录创建私有文件：

```bash
cp .env.gemini.example .env.gemini
```

然后把 `.env.gemini` 里的 `GEMINI_API_KEY` 改成你的 Gemini API key。

`.env.gemini` 已被 `.gitignore` 忽略，不要把真实 key 写进 Markdown 笔记。

## 文本调用

```bash
node tools/gemini/gemini.mjs "用三句话解释多模态视频理解"
```

## 图片、音频或视频调用

小于 20MB 的图片、音频、视频会直接内联发送：

```bash
node tools/gemini/gemini.mjs --file /absolute/path/video.mp4 "总结这个视频，并按时间戳列出关键点"
```

大于 20MB 的文件会自动走 Gemini Files API 上传，等待处理完成后再提问。也可以强制所有文件都走上传：

```bash
node tools/gemini/gemini.mjs --upload-files --file /absolute/path/video.mp4 "总结这个视频，并按时间戳列出关键点"
```

也可以直接传 Gemini 文件 URI 或公开视频 URL：

```bash
node tools/gemini/gemini.mjs --uri "https://www.youtube.com/watch?v=..." --mime video/mp4 "总结这个视频"
```

## 常用参数

```bash
node tools/gemini/gemini.mjs --help
```

- `--model <name>`：覆盖模型，默认读取 `GEMINI_MODEL`，再 fallback 到 `gemini-2.5-flash`
- `--file <path>`：附加图片、音频或视频文件，可重复；大文件自动上传
- `--uri <uri>`：附加 Gemini 文件 URI 或公开视频 URL，可重复
- `--upload-files`：强制本地文件走 Gemini Files API
- `--system <text>`：系统指令
- `--out <path>`：把输出写入文件
- `--json`：输出完整 JSON 响应
