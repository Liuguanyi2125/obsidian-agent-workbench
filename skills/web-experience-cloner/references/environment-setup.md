# 环境与工具边界（本地安全版）

## 浏览器工具

- 只使用当前会话已经提供、来源受控的浏览器能力。
- 不自动运行 `npx -y`、`@latest`，不新增、移除或覆盖任何全局 MCP 配置。
- 若当前会话没有运行时拦截工具，明确记录能力降级，改用截图、DOM、Network、Performance 与本地源码证据。
- 需要 CDP／运行时观察时，仅连接全新的临时 profile 与专用端口；不得连接日常个人 profile。
- 远程目标只允许公开 HTTPS host，不携带 cookies、Authorization 或其他个人登录态。

## 其他工具
- `js-beautify`（反混淆）：仅使用项目已经固定并安装的版本，例如 `./node_modules/.bin/js-beautify`；不得临时下载。
- `node`（拆着色器脚本）：≥18 即可。
- 视频离线化需要 `ffmpeg` + `yt-dlp`（沙箱里常缺，缺则视频无法本地化，用 poster 兜底）。
- Chrome 本体需已安装（`/Applications/Google Chrome.app`）。

## 沙箱网络注意
- 网络受限时只记录外部 blocker，不绕过权限边界。
- 所有 URL 先校验 scheme、host、解析后的公网 IP、重定向目标和响应大小；日志先移除 query 与 fragment。
