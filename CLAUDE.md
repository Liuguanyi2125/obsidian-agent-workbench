# Claude Code 兼容层

先读 `AGENTS.md` 和 `_系统/AI执行规则.md`。这个文件只记录 Claude Code 在本共享工作台里的兼容说明。
查找项目数据、生成产物或判断哪个文件权威时，读 `SOURCE_OF_TRUTH.md`。
整理 Obsidian 笔记时，读 `_系统/仓库规则.md`。

## Obsidian 仓库模式

- 这个文件夹可以直接作为 Obsidian 仓库打开。
- Markdown 文件是 Obsidian 和 Claude Code 的连接层。
- 原始资料保存在 `原始资料/`；长期整理结果写入 `知识库/`、`主题/` 或 `项目/`。
- `入口.md` 是主要的人类入口页。

## 运行时 Skill

- Claude Code 应该从 `~/.claude/skills/` 加载生成的桥接 skill。
- 桥接 `SKILL.md` 文件指回本项目的 `skills/<skill-name>/SKILL.md` 源文件。
- 不要直接编辑生成的桥接文件。修改项目源码后运行：

```bash
node tools/sync-claude-skills.js
```

## 维护说明

- Claude 专用设置放在 `~/.claude/settings.json`。
- 共享 skill 行为放在项目 `skills/`。
- 历史备份应留在 `~/.claude/skills/` 外部，避免 Claude 把它们当成正在使用的 skill。
- 工作台结构和规则校验使用 `node tools/validate-workbench.js`。
