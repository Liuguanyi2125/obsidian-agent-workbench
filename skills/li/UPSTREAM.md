# liskill 本机安装记录

- 作者：李同学（Li-TongXue / LTX）。
- 上游：<https://gitee.com/LTX12/liskill.git>。
- 版本：`1.0.7`。
- 固定提交：`bd7d506d4909f2e12ffa6ae308a9cb1d9cf0965d`。
- 收编日期：2026-08-27。
- 总入口：`/li`；也可显式提及 `$li`。
- 子入口：`li-conflict-topic`、`li-public-issue-reframing`、`li-short-video-eight-step-review`、`li-stasis`。

## 本机安装方式

五个 Skill 的源文件位于本工作台 `skills/`，通过工作台同步脚本生成运行时入口。Codex 从 `/Users/fangyuan/.agents/skills/` 的软链读取，不重复写入 `/Users/fangyuan/.codex/skills/`。

上游 `SKILL.md` 和 `references/` 保持原样。总入口额外保留上游 `README.md`、`VERSION`、`LICENSE` 及本安装记录。未安装或运行上游的发布脚本，未配置外部 API、账号或系统级权限。

## 后续更新

请让 Agent 从同一 Gitee 仓库获取新版，检查五个 Skill 的变更后更新项目真源，登记 `tools/skill-bridge-map.md` 与 `SOURCE_OF_TRUTH.md`，再按工作台规则同步和验证。不要只覆盖运行时目录，以免后续同步恢复旧版本。

## 使用许可

保留上游 [LICENSE](LICENSE)。上游注明 CC BY-NC 4.0；商业用途需要另行获得作者授权。本机安装不代表已经获得商用授权。
