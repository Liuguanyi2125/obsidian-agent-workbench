# WeChat MCP

This local MCP server exposes the minimal WeChat Official Account workflow needed for publishing:

- check config
- get token
- upload article images
- upload permanent cover material
- create draft
- list drafts
- submit publish
- query publish status

## Files

- Server: [server.mjs](/Users/fangyuan/Documents/New%20project/tools/wechat-mcp/server.mjs:1)
- Env template: [.env.wechat-mcp.example](/Users/fangyuan/Documents/New%20project/.env.wechat-mcp.example:1)
- Live env file: [.env.wechat-mcp](/Users/fangyuan/Documents/New%20project/.env.wechat-mcp:1)

## Local setup

1. Open Safari and sign in to [微信公众平台](https://mp.weixin.qq.com/).
2. In the public account backend, copy the AppID and AppSecret.
3. Add the current public egress IP to the account's API IP whitelist.
4. Fill `.env.wechat-mcp`.
5. Restart Codex so it reloads the new MCP config.
6. Run `wechat_mp_check_config` first.

## Notes

- The server defaults to the stable token API.
- Draft cover images use the `thumb` permanent material API.
- Images inside article HTML must come from `wechat_mp_upload_article_image`; external image URLs are filtered by WeChat.
- The official publish guide currently states that from July 2025, personal entities, unverified enterprise entities, and entities that cannot be certified may lose publish API access.

## Official references

- Stable token: <https://developers.weixin.qq.com/doc/service/api/base/api_getstableaccesstoken.html>
- Legacy token: <https://developers.weixin.qq.com/doc/service/api/base/api_getaccesstoken.html>
- Upload article image: <https://developers.weixin.qq.com/doc/service/api/material/permanent/api_uploadimage>
- Upload permanent material: <https://developers.weixin.qq.com/doc/service/api/material/permanent/api_addmaterial>
- Create draft: <https://developers.weixin.qq.com/doc/service/api/draftbox/draftmanage/api_draft_add>
- List drafts: <https://developers.weixin.qq.com/doc/service/api/draftbox/draftmanage/api_draft_batchget>
- Publish draft: <https://developers.weixin.qq.com/doc/service/api/public/api_freepublish_submit>
- Publish status: <https://developers.weixin.qq.com/doc/service/api/public/api_freepublish_get>
