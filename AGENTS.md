# Agent 工作台规则

这个项目同时承担两件事：

- 可以直接用 Obsidian 打开的 Markdown 知识仓库；
- Claude Code 和 Codex 共用 agent 资产的真源工作台。

## 真源

- 处理本项目任务前，先读 `_系统/AI执行规则.md`；执行风格、中文排版、安全删除和校验要求以它为准。
- 查找项目数据、生成产物或判断哪个文件权威前，先读 `SOURCE_OF_TRUTH.md`。
- 整理 Obsidian 笔记或判断笔记放哪里前，先读 `_系统/仓库规则.md`。
- 续接 `codex://threads/<thread-id>` 时，线程 ID 本身优先于任何通用交接文件：
  - 先查 `~/.codex/session_index.jsonl` 和 `~/.codex/sessions/`、`~/.codex/archived_sessions/` 中匹配该 ID 的会话日志。
  - 以匹配日志里的最后用户消息、最后 `task_complete` / `last_agent_message` 为当前任务真源。
  - 只有在用户没有给 thread ID，或匹配日志不可用时，才把 `SESSION_HANDOFF.md` 当作 fallback。
  - 不要因为工作区存在 `SESSION_HANDOFF.md` 就假设它属于当前 `codex://threads/<thread-id>`；除非文件内明确引用同一个 thread ID。
- 长期 skill 逻辑维护在 `skills/<skill-name>/`。
- `~/.claude/skills/` 和 `~/.codex/skills/` 是生成出来的运行时桥接目录。
- `~/.agents/skills/` 不作为当前工作台的 Codex skill 真源或运行目录；如果再次出现 live `SKILL.md`，按 `SOURCE_OF_TRUTH.md` 先移动备份并保留空目录。
- 不要把长期 skill 逻辑直接维护在 Claude 或 Codex 的运行目录里。
- Codex 系统管理的 skill 不纳入本工作台：`~/.codex/skills/.system` 和 `~/.codex/skills/codex-primary-runtime`。

## 强执行规则

- 默认中文交流；代码、变量、命令和路径保持英文原文。
- 中文与英文、数字之间加空格；中文正文使用全角标点。
- 每轮面向用户的回复开头使用 chronicle 格式标注具体时间：`Chronicle｜YYYY-MM-DD HH:mm:ss TZ ±HHMM`。
- 默认做最合理的最小可行改动；只有关键信息无法判断时才追问。
- 做完只汇报关键变动、验证结果和剩余风险，不写长总结。
- 删除文件先移动到 `.trash/YYYY-MM-DD_原文件名`；未经明确要求不永久删除。
- 已掌握文件内容且确认上下文可靠时直接编辑，不为形式重复读取。

## Obsidian 仓库工作流

- Obsidian 负责 Markdown 浏览、反向链接、关系图谱和手动编辑。
- Codex 可以把同一个文件夹当成文件系统工作目录直接操作。
- `入口.md` 是人类入口页。
- `_系统/仓库规则.md` 记录目录含义和笔记移动规则。
- 未处理资料保存在 `原始资料/`。
- 飞书云文档导入遵守 `_系统/飞书入库规则.md`：先生成 `原始资料/飞书/` 快照，再提升到 `知识库/`、`项目/` 或 `主题/`。
- 活动项目写入 `项目/`。
- 主题导航写入 `主题/`。
- 稳定长期笔记写入 `知识库/`。
- 生成产物写入 `outputs/`。
- 笔记附件写入 `附件/`。
- 未经用户明确要求，不删除原始资料。
- 创建长期笔记前先用 `rg` 搜索，避免重复概念。

## Skill 编辑流程

1. 修改项目源文件：`skills/<skill-name>/`。
2. 保持每个 `SKILL.md` 的 frontmatter 稳定：`name` 必须匹配目录名，`description` 必须说明触发时机。
3. 修改源文件后运行两个同步脚本：

```bash
node tools/sync-claude-skills.js
node tools/sync-codex-skills.js
```

4. 新增、重命名或废弃 skill 时，检查 `tools/skill-bridge-map.md`。

## 桥接规则

- 默认桥接文件是很薄的 `SKILL.md`，只指回项目源码。
- 桥接文件可以随时重新生成。
- 如果薄桥接 skill 需要脚本、引用或资产，从项目源码目录解析路径，不从宿主运行目录解析。
- 少数需要导出后自包含的 skill 可以由同步脚本完整复制源目录；当前例外是 `可编辑PPTX生成`。
- 同步脚本创建的备份放在 `~/.claude/backups/` 和 `~/.codex/backups/`。

## 验证

修改 skill 或同步工具后运行：

```bash
find skills -mindepth 2 -maxdepth 2 -name SKILL.md | wc -l
node tools/sync-claude-skills.js --dry-run
node tools/sync-codex-skills.js --dry-run
node tools/validate-workbench.js
```

Claude 和 Codex 的桥接 skill 集合应该与项目 `skills/` 集合一致；Codex 可以额外保留系统管理目录。
