# 项目：Obsidian Codex 仓库

## 目标

把 `/Users/fangyuan/Documents/New project` 作为 Obsidian 仓库，同时让 Codex 把同一个文件夹当成文件型 agent 工作目录。

## 状态

- 状态：已初始化
- 下一步：开始把资料放入 `原始资料/`，由 Codex 整理成 `知识库/`、`主题/`、`项目/`
- 负责人：fangyuan
- 更新时间：2026-04-26

## 背景

采用第一类工作流：

- Obsidian 负责浏览、反向链接、关系图谱和手动编辑。
- Codex 负责读取文件、结构化编辑、整理笔记、生成索引和自动化处理。
- 基础工作流不依赖 Obsidian 插件。

## 来源文件

- `AGENTS.md`
- `SOURCE_OF_TRUTH.md`
- `_系统/仓库规则.md`
- `入口.md`

## 输出文件

- `.obsidian/app.json`
- `.obsidian/templates.json`
- `.obsidian/daily-notes.json`
- `模板/`
- `每日/`
- `原始资料/`
- `项目/`
- `主题/`
- `知识库/`
- `周报/`
- `归档/`
- `附件/`

## 决策

- 保留现有 agent skill 工作台 `skills/`，不改目录名。
- 在现有项目外层增加 Obsidian 仓库语义，不移动已有代码和产物。
- 用 `SOURCE_OF_TRUTH.md` 记录权威位置，用 `_系统/仓库规则.md` 记录笔记组织规则。

