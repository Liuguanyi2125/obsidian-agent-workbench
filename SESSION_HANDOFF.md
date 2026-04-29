# SESSION HANDOFF

Generated: 2026-04-25 16:17:25 CST

Scope: this handoff is for the social MCP session covering WeChat, Xiaohongshu, and Douyin. If the user provides a `codex://threads/<thread-id>` URL, do not treat this file as authoritative unless it explicitly matches that thread ID; inspect the matching `~/.codex` session log first.

This file is for continuing the work in a fresh Codex conversation without relying on compressed chat history.

## Operating Context

- Workspace: `/Users/fangyuan/Documents/New project`
- Project role: source-of-truth workbench for shared Claude Code and Codex agent assets.
- Follow `AGENTS.md`: durable skill logic belongs under `skills/<skill-name>/`; runtime skill folders under `~/.claude/skills/` and `~/.codex/skills/` are generated bridges.
- Current user preference: direct, pragmatic, concise engineering communication.

## Main Goal

The user wanted Codex MCP integrations for:

- WeChat Official Account / 微信公众号
- Xiaohongshu / 小红书
- Douyin / 抖音

Then the user tested WeChat publishing capability, Xiaohongshu login, and started testing whether following an account can be automated.

## Files Created Or Modified

Created:

- `/Users/fangyuan/Documents/New project/tools/social-mcp/package.json`
- `/Users/fangyuan/Documents/New project/tools/social-mcp/package-lock.json`
- `/Users/fangyuan/Documents/New project/tools/social-mcp/README.md`

Modified:

- `/Users/fangyuan/.codex/config.toml`
- `/Users/fangyuan/Documents/New project/.env.wechat-mcp`

Backup created:

- `/Users/fangyuan/.codex/config.toml.backup-20260425-social-mcp`

Do not include or reveal secrets. `.env.wechat-mcp` contains the WeChat AppSecret and should be treated as sensitive.

## MCP Configuration Status

The Codex MCP settings page showed these enabled:

- `wechat_mp`
- `xiaohongshu`
- `douyin`
- `douyin_link`
- existing `excalidraw`, `figma`, `codex_apps`

The added Codex config entries point to local pinned packages under:

```text
/Users/fangyuan/Documents/New project/tools/social-mcp/node_modules/
```

Important Xiaohongshu browser env:

```text
PUPPETEER_EXECUTABLE_PATH=/Users/fangyuan/Library/Caches/ms-playwright/chromium-1217/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing
```

## WeChat MCP Status

WeChat MCP is working.

Validated with:

- `wechat_mp_check_config` with `verify_token=true`, `force_refresh=true`
- Result: stable access token succeeded, expires in 7200 seconds
- `wechat_mp_list_drafts` with `count=5`, `no_content=true`
- Result: draft list read succeeded

Known WeChat local config:

- File: `/Users/fangyuan/Documents/New project/.env.wechat-mcp`
- Account name set: `一颗胆识盎`
- AppID set and validated: `wx8222...64a8`
- AppSecret present: yes, do not reveal
- Token mode: stable
- API base: `https://api.weixin.qq.com`

IP whitelist issue was solved. During debugging, WeChat API reported the actual calling IP as:

```text
124.160.203.88
```

Earlier `curl https://api.ipify.org` returned:

```text
163.5.8.192
```

Both were recommended to be kept in the official account IP whitelist.

Draft read test found one draft:

```text
Title: 没有特长的普通人，请死磕这个副业——AI写作
Media ID: EiQ5WTjTLYtYANsozcBVfXpnjeRfnynFeDxsTYljqNj5yHNHjieWJovicJbhEPlR
```

Publishing was not executed. If user asks to publish, require explicit confirmation because it is an external write action.

## Xiaohongshu MCP Status

Xiaohongshu MCP is logged in and working.

Cookie file:

```text
/Users/fangyuan/.xhs-mcp/cookies.json
```

Validated with:

```bash
PUPPETEER_EXECUTABLE_PATH="/Users/fangyuan/Library/Caches/ms-playwright/chromium-1217/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing" \
XHS_HEADLESS=false \
tools/social-mcp/node_modules/.bin/xhs-mcp status
```

Result:

```json
{
  "success": true,
  "loggedIn": true,
  "status": "logged_in",
  "profile": {
    "userId": "65b794d1000000000e02508c",
    "profileUrl": "https://www.xiaohongshu.com/user/profile/65b794d1000000000e02508c"
  }
}
```

The user asked to follow `裸辞小张`.

Search was executed:

```bash
PUPPETEER_EXECUTABLE_PATH="..." XHS_HEADLESS=true \
tools/social-mcp/node_modules/.bin/xhs-mcp search -k '裸辞小张'
```

Search located the likely target account:

```text
Nickname: 裸辞小张
User ID: 605834bc0000000001009926
Avatar: https://sns-avatar-qc.xhscdn.com/avatar/61f0fe8ae152b6fab8e9de8b.jpg?imageView2/2/w/80/format/jpg
Profile URL: https://www.xiaohongshu.com/user/profile/605834bc0000000001009926
```

The search results repeatedly showed this same user ID across notes. Example note titles from that account:

- 老天奶，技术恐惧症也用上Ai了！
- 裸辞人的专属播客推荐：找到方向、搞到钱！
- 普通人想当博主，一定要撑过0-1000粉！

No follow action has been successfully executed yet.

Attempted browser automation to open the profile and inspect buttons failed quickly with:

```text
TypeError: page.waitForTimeout is not a function
```

No follow, like, comment, publish, or other write action happened before the interruption.

Recommended next step for following:

1. Use Puppeteer with an explicit `await new Promise(r => setTimeout(r, 3000))` instead of `page.waitForTimeout`.
2. Load cookies from `~/.xhs-mcp/cookies.json`.
3. Open the profile URL above.
4. Inspect visible buttons and click only if a clear `关注` button belongs to `裸辞小张`.
5. Recheck button text to confirm state changed to `已关注` or equivalent.

This is a write action. Confirm with the user before executing if there is any ambiguity about the target account.

## Douyin MCP Status

Two Douyin MCPs were configured:

- `douyin`: `douyin-automation-mcp@1.0.1`, intended for creator center browser automation, publishing, comments, stats.
- `douyin_link`: `@yc-w-cn/douyin-mcp-server@1.0.4`, link parsing and download only.

Both passed `tools/list`.

Risk note:

- `douyin-automation-mcp@1.0.1` claims publishing/comment capabilities, but the repository listed in its package metadata was not accessible during audit. Treat it as higher risk for account operations.
- `@yc-w-cn/douyin-mcp-server@1.0.4` is narrower and only parses/downloads Douyin share links.

Do not publish/comment/reply on Douyin without explicit user confirmation.

## Current Process Note

At handoff time, `ps` showed multiple `xhs-mcp` MCP server processes:

```text
xhs-mcp ... dist/xhs-mcp.cjs mcp
```

They appear to be MCP server processes, not the failed follow attempt. Do not kill them unless you are intentionally cleaning up or restarting MCP.

## Useful Commands

WeChat config check:

```bash
# Use MCP tool:
# wechat_mp_check_config({ "verify_token": true, "force_refresh": true })
```

WeChat list drafts:

```bash
# Use MCP tool:
# wechat_mp_list_drafts({ "count": 5, "offset": 0, "no_content": true })
```

Xiaohongshu status:

```bash
PUPPETEER_EXECUTABLE_PATH="/Users/fangyuan/Library/Caches/ms-playwright/chromium-1217/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing" \
XHS_HEADLESS=false \
tools/social-mcp/node_modules/.bin/xhs-mcp status
```

Xiaohongshu search:

```bash
PUPPETEER_EXECUTABLE_PATH="/Users/fangyuan/Library/Caches/ms-playwright/chromium-1217/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing" \
XHS_HEADLESS=true \
tools/social-mcp/node_modules/.bin/xhs-mcp search -k '裸辞小张'
```

MCP list smoke tests:

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | \
/Users/fangyuan/.codex/tools/node/node-v24.14.0-darwin-arm64/bin/node \
'/Users/fangyuan/Documents/New project/tools/social-mcp/node_modules/xhs-mcp/dist/xhs-mcp.cjs' mcp

printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | \
/Users/fangyuan/.codex/tools/node/node-v24.14.0-darwin-arm64/bin/node \
'/Users/fangyuan/Documents/New project/tools/social-mcp/node_modules/douyin-automation-mcp/dist/index.js'

printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | \
WORK_DIR='/Users/fangyuan/Documents/New project/tools/social-mcp/.data' \
/Users/fangyuan/.codex/tools/node/node-v24.14.0-darwin-arm64/bin/node \
'/Users/fangyuan/Documents/New project/tools/social-mcp/node_modules/@yc-w-cn/douyin-mcp-server/dist/index.js'
```

## Safety Rules For Continuation

- Do not expose AppSecret, Cookies, tokens, SMS codes, or phone numbers.
- Read-only actions can be run directly.
- Publishing, following, commenting, replying, deleting, liking, or account changes require explicit user confirmation or a very clear current instruction.
- Prefer official APIs where available. WeChat is using official API. Xiaohongshu and Douyin creator operations are browser automation and are more fragile.
