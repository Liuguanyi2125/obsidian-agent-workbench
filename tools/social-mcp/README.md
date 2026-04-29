# Social MCP Bridge

Pinned local MCP dependencies used by Codex.

## Servers

- `xhs-mcp@0.8.11`: Xiaohongshu login, search, notes, publishing, and comments.
- `douyin-server.mjs`: local Douyin MCP wrapper for login checks, account stats, guarded publishing, share-link parsing, video download, and the download -> transcribe -> summarize pipeline.
- `douyin-automation-mcp@1.0.1`: pinned upstream dependency kept for reference; the local wrapper is used because upstream stats selectors are inaccurate and comment tools are incomplete.
- `@yc-w-cn/douyin-mcp-server@1.0.4`: pinned upstream dependency kept for reference; its share-link parsing and download behavior has been folded into the local wrapper.

## Local State

- Xiaohongshu cookies: `~/.xhs-mcp/cookies.json`
- Douyin cookies: `~/.douyin/cookies.json`
- Douyin video pipeline outputs: `outputs/douyin-video-pipeline/` unless `DOUYIN_OUTPUT_ROOT` is set.
- ElevenLabs STT key: `ELEVENLABS_API_KEY`, `ELEVENLABS_API_KEY_FILE`, or `~/.config/elevenlabs/api_key`.

## Manual Login

Run these from the repository root after dependencies are installed:

```bash
npm --prefix tools/social-mcp run xhs:login
npm --prefix tools/social-mcp run douyin:mcp
```

The Douyin MCP opens a browser when a tool such as `douyin_check_login` is invoked.
Codex is configured to let Xiaohongshu use the Playwright Chrome installed at `~/Library/Caches/ms-playwright/chromium-1217/...`.

## Douyin Tool Notes

- `douyin_account_stats` parses the Creator Center profile text and returns `follows`, `fans`, and `likes` separately.
- `douyin_parse_video_info` parses a share text or short link and returns public video metadata plus a downloadable video URL.
- `douyin_get_download_link` returns only the downloadable URL and basic metadata.
- `douyin_download_video` downloads the public shared video into the local output directory.
- `douyin_transcribe_and_summarize` runs the full read-only pipeline: parse -> download -> extract audio with `tools/ffmpeg` -> ElevenLabs Scribe transcription -> local Markdown summary and manifest.
- `douyin_get_comments` and `douyin_reply_comment` intentionally return explicit "not implemented" errors until reliable selectors are added. They do not pretend to succeed.
- `douyin_publish_article` and `douyin_publish_video` are external write actions. Only call them after explicit user confirmation.

## Notes

These MCPs automate creator websites through local browsers. Keep cookies private and use conservative publishing frequency.
