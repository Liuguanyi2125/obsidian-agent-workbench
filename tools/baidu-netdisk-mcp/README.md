# Baidu Netdisk MCP Bridge

Local wrapper for the Baidu Netdisk MCP stdio uploader.

- Package: `iflow-mcp_baidu-netdisk-netdisk-mcp-server==0.1.2`
- Wrapper: `tools/baidu-netdisk-mcp/server.mjs`
- Private credentials: `.env.baidu-netdisk-mcp`
- Example credentials: `.env.baidu-netdisk-mcp.example`

## Setup

Create the private env file:

```bash
cp .env.baidu-netdisk-mcp.example .env.baidu-netdisk-mcp
```

Edit `.env.baidu-netdisk-mcp`:

```bash
BAIDU_NETDISK_ACCESS_TOKEN=your_access_token
```

Install the pinned Python MCP package:

```bash
npm --prefix tools/baidu-netdisk-mcp run setup
```

Run locally:

```bash
npm --prefix tools/baidu-netdisk-mcp run baidu-netdisk:mcp
```

## Codex MCP Config

After `.env.baidu-netdisk-mcp` is filled, register the server:

```bash
codex mcp add baidu_netdisk_upload \
  --env BAIDU_NETDISK_MCP_ENV_FILE="/Users/fangyuan/Documents/New project/.env.baidu-netdisk-mcp" \
  -- /Users/fangyuan/.codex/tools/node/node-v24.14.0-darwin-arm64/bin/node \
  "/Users/fangyuan/Documents/New project/tools/baidu-netdisk-mcp/server.mjs"
```

## Scope

This local stdio package exposes local-file upload. Baidu's remote SSE MCP exposes broader file listing, management, search, user info, and quota tools, but local-file upload is stdio-only.

For Codex read-only access to private Baidu Netdisk files, use the companion wrapper at `tools/baidu-netdisk-read-mcp/`. It reuses this pinned Python SDK/runtime and exposes no delete, move, rename, share, upload, or overwrite tools.
