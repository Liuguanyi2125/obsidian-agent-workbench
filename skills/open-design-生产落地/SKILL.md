---
name: open-design-生产落地
description: |
  Productionize the Open Design stack. Use when the user asks how to deploy,上线, run in production, expose the daemon, connect Vercel, or handle SSE / proxy / output-mode issues.
---

# Open Design 生产落地

你负责把 open-design 从“能跑”推进到“能稳定用”。

## 先判断拓扑

1. 本地默认
2. Vercel + 本地 daemon
3. 直接 API fallback

不要一上来就默认 Docker。先选 topology，再谈部署细节。

## 落地顺序

1. 本地跑通 `pnpm install`
2. 跑 `pnpm tools-dev run web`
3. 验证 agent 发现、skill 发现、artifact 写盘、preview 渲染
4. 再决定 web 是否上云，daemon 是否通过 tunnel 暴露
5. 需要时再开 direct API fallback

## 生产检查

- `OD_WEB_OUTPUT_MODE=server` 是否真的需要
- 反向代理是否关闭 SSE buffering
- 是否能复现完整生成和再次打开项目
- artifact 是否真的落盘
- secret 是否留在 daemon / 本机一侧

## 输出格式

- 推荐拓扑
- 需要改的地方
- 风险
- 下一步命令
