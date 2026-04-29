# Feishu/Lark MCP Bridge

Pinned local wrapper for the official Feishu/Lark OpenAPI MCP package:

- npm: `@larksuiteoapi/lark-mcp@0.5.1`
- GitHub: `larksuite/lark-openapi-mcp`

## Local Files

- Wrapper: `tools/feishu-mcp/server.mjs`
- Credentials: `.env.feishu-mcp`
- Example: `.env.feishu-mcp.example`

## Configure

Create a Feishu app in the Feishu Open Platform, add the permissions needed for your use case, then fill:

```bash
cp .env.feishu-mcp.example .env.feishu-mcp
```

Required:

```env
FEISHU_APP_ID=cli_xxxxxxxxxxxxxxxx
FEISHU_APP_SECRET=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

Optional:

```env
FEISHU_DOMAIN=https://open.feishu.cn
FEISHU_MCP_TOOLS=preset.doc.default,docx.v1.document.get
FEISHU_MCP_LANGUAGE=zh
FEISHU_TOOL_NAME_CASE=dot
FEISHU_OAUTH=false
FEISHU_TOKEN_MODE=user_access_token
FEISHU_OAUTH_SCOPE=offline_access search:docs:read docx:document:readonly wiki:wiki:readonly wiki:node:read
```

## Commands

```bash
npm --prefix tools/feishu-mcp run feishu:mcp
npm --prefix tools/feishu-mcp run feishu:login
npm --prefix tools/feishu-mcp run feishu:import-doc -- '<feishu_doc_url>'
```

Extra CLI flags are passed through to the official package. Example, if OAuth port `3000` is occupied:

```bash
npm --prefix tools/feishu-mcp run feishu:login -- --port 3001
```

Then set the Feishu developer console OAuth redirect URL to the same port.

Use `feishu:login` only when you need user identity access. In the Feishu developer console, set the OAuth redirect URL to:

```text
http://localhost:3001/callback
```

The current desktop has Excalidraw MCP listening on port `3000`, so this workbench uses port `3001` for Feishu OAuth:

```bash
npm --prefix tools/feishu-mcp run feishu:login -- --port 3001
```

For title-based document search, enable and publish these user identity permissions in Feishu Open Platform:

```text
search:docs:read
docx:document:readonly
wiki:wiki:readonly
wiki:node:read
```

## Notes

- Default domain is China Feishu: `https://open.feishu.cn`.
- Use `https://open.larksuite.com` only for international Lark apps.
- `feishu:import-doc` writes raw snapshots to `原始资料/飞书/` and updates `原始资料/飞书/索引.md`.
- Private docs must be accessible to the app identity. If a doc cannot be read, share it with the Feishu app/bot or enable OAuth and log in.
- Title-based cloud document search requires OAuth user identity and the permissions listed above. It searches documents visible to the logged-in user, not every document in the tenant.
- Keep `.env.feishu-mcp` private.
