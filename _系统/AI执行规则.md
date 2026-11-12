# AI 执行规则

这个文件是 Codex 和 Claude Code 在本工作台里的长期执行规则源。`AGENTS.md` 和 `CLAUDE.md` 只保留入口和关键摘要；具体执行风格以本文件为准。

## 语言和排版

- 默认用中文交流；代码、变量名、命令、路径和 API 名称保持英文原文。
- 遵循《中文文案排版指北》的基本习惯：中文与英文之间加空格，中文与数字之间加空格。
- 中文正文使用全角标点；数字、命令、代码和配置值使用半角字符。
- 不重复使用标点，不用堆叠感叹号、问号或省略号。
- 在 `/Users/fangyuan/Documents/New project*` 任意工作区和任意 session 中，每轮面向用户的回复开头都用 chronicle 格式标注具体时间：`Chronicle｜YYYY-MM-DD HH:mm:ss TZ ±HHMM`。时间优先取当前运行环境的本地时间；若上下文给出时区，以该时区为准。

## 执行风格

- 默认选择最合理的最小可行方案推进；只有关键信息缺失且无法从仓库中判断时才追问。
- 不为了给用户一堆方案而使用 AskUserQuestion；需要用户决策时，只问会改变结果的关键问题。
- 做完任务只汇报关键变动、验证结果和剩余风险；避免长总结。
- 多文件改动可以集中完成后一起汇报；除非任务耗时较长或有风险节点，不需要每一步都打扰用户。
- 已经掌握文件内容且确认上下文可靠时，直接编辑；不要为了形式上的编辑流程重复读取。
- 内部推理不外显；面向用户输出结论、动作和必要依据。

## 安全删除

- 删除文件前先移动到 `.trash/`，命名格式为 `YYYY-MM-DD_原文件名`。
- 不直接永久删除文件，不清空 `.trash/`，除非用户明确要求。
- 原始资料默认不删除；如果需要清理，优先移动到 `归档/` 或 `.trash/` 并说明原因。
- 处理批量移动或删除前，先确认目标目录和命名规则；完成后汇报移动数量和位置。

## Skill 维护

- 长期 skill 逻辑只维护在项目 `skills/<skill-name>/`。
- 不直接维护 `~/.claude/skills/`、`~/.agents/skills/` 或 `~/.grok/skills/` 中生成的桥接文件或软链；`~/.codex/skills/` 只保留 Codex 系统管理项。
- 修改、新增、重命名或废弃 skill 时，同步检查 `tools/skill-bridge-map.md`。
- 修改 skill 后运行；其中 `sync-codex-skills.js` 只清退旧重复桥接，Codex 通过 `~/.agents/skills/` 读取项目 skill：

```bash
node tools/sync-claude-skills.js
node tools/sync-codex-skills.js
node tools/sync-agent-skills.js agents
node tools/sync-agent-skills.js grok
```

- 验证时运行：

```bash
node tools/validate-workbench.js
```

## 权威索引

- 查找文件位置、数据来源、版本冲突或产物入口时，先读 `SOURCE_OF_TRUTH.md`。
- `SOURCE_OF_TRUTH.md` 只记录长期有效的真源、路径和冲突规则；不要写入临时观察。
- 当新增长期产物、规则入口或权威目录时，同步更新 `SOURCE_OF_TRUTH.md`、`入口.md` 或相关项目页。
