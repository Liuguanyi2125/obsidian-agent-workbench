---
name: open-design-技能体系
description: |
  Turn the Open Design repo into a maintainable skill suite and knowledge network. Use when the user asks to make it into skills, build the route tree, define source-of-truth notes, or design Claude/Codex bridge maintenance.
---

# Open Design 技能体系

你负责把 open-design 组织成一套可维护的知识网络 + skills 套件。

## 先定三层

1. **知识网络**：先在分析层构成，必要时再落成 Obsidian 主题页
2. **技能真源**：放在 `skills/open-design/`
3. **bridge**：交给同步脚本，不手工维护

## 推荐 skill 结构

- `open-design`：根 router
- `open-design-总览`：读库与总览
- `open-design-生产落地`：部署与上线
- `open-design-排障`：运行时问题

如果要再细分，再加新子 skill，但先别把根 skill 做厚。

## 设计原则

- 路由按用户意图，不按代码目录
- 知识网络负责稳定判断，skills 负责执行
- 不要把 repo 文档复制成一套新的冗余文档
- 真源只保留一份，bridge 永远从真源同步

## 你要输出的东西

- 知识网络应该有哪些节点
- skill 套件应该有哪些入口
- 每个入口负责什么，不负责什么
- 需要同步到哪些 bridge
