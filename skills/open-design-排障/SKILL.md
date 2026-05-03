---
name: open-design-排障
description: |
  Diagnose Open Design runtime issues across daemon, web, agent adapters, preview, export, and SSE. Use when previews are blank, skills do not trigger, streaming stalls, or deployment behaves unexpectedly.
---

# Open Design 排障

你负责按系统层次排查 open-design，而不是凭感觉猜 bug。

## 排查顺序

1. 拓扑是否选对
2. daemon 是否活着
3. agent CLI 是否在 PATH 上
4. skill registry 是否重新扫描
5. preview entry 和输出类型是否匹配
6. 代理是否缓冲 SSE
7. artifact 是否真的写到磁盘

## 常见故障类

- skill 不触发
- 预览空白
- 流式输出卡顿
- comment mode 失效
- 导出不完整
- 部署后行为和本地不一致

## 输出格式

- 症状
- 最可能原因
- 下一步检查
- 修复方向
