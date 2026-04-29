# Baidu Netdisk Read-Only MCP Bridge

Local read-only wrapper for allowing Codex to inspect authorized Baidu Netdisk files without exposing write operations.

- Wrapper: `tools/baidu-netdisk-read-mcp/server.mjs`
- MCP server: `tools/baidu-netdisk-read-mcp/server.py`
- Reused SDK/runtime: `tools/baidu-netdisk-mcp/.venv/`
- Private credentials: `.env.baidu-netdisk-mcp`
- Cache directory: `outputs/baidu-netdisk-cache/`

## Setup

Use the existing Baidu Netdisk env file:

```bash
cp .env.baidu-netdisk-mcp.example .env.baidu-netdisk-mcp
```

Edit `.env.baidu-netdisk-mcp`:

```bash
BAIDU_NETDISK_ACCESS_TOKEN=your_access_token

# Optional but recommended: limit what Codex can read.
BAIDU_NETDISK_ALLOWED_PREFIX=/Codex可读

# Optional download/cache limits.
BAIDU_NETDISK_MAX_DOWNLOAD_BYTES=104857600
BAIDU_NETDISK_TEXT_PREVIEW_BYTES=524288
```

Install the shared pinned Python MCP package:

```bash
npm --prefix tools/baidu-netdisk-read-mcp run setup
```

Run locally:

```bash
npm --prefix tools/baidu-netdisk-read-mcp run baidu-netdisk-read:mcp
```

## Codex MCP Config

Register the read-only server:

```bash
codex mcp add baidu_netdisk_read \
  --env BAIDU_NETDISK_MCP_ENV_FILE="/Users/fangyuan/Documents/New project/.env.baidu-netdisk-mcp" \
  -- /Users/fangyuan/.codex/tools/node/node-v24.14.0-darwin-arm64/bin/node \
  "/Users/fangyuan/Documents/New project/tools/baidu-netdisk-read-mcp/server.mjs"
```

## Tools

- `list_files`
- `list_documents`
- `list_images`
- `list_videos`
- `search_files`
- `find_file_by_path`
- `get_file_meta`
- `download_file_to_cache`
- `read_text_file`
- `user_info`
- `get_quota`

This bridge intentionally exposes no delete, move, rename, share, upload, or overwrite tools.

## Safety Notes

- Keep `BAIDU_NETDISK_ACCESS_TOKEN` only in `.env.baidu-netdisk-mcp`.
- Set `BAIDU_NETDISK_ALLOWED_PREFIX` to a dedicated folder such as `/Codex可读` when possible.
- Downloaded files are cached locally under `outputs/baidu-netdisk-cache/`.
- `read_text_file` is for small text-like files. For PDFs, Office files, audio, or large files, use `download_file_to_cache` first and process the local cached file with a dedicated local tool.
