#!/bin/zsh

set -euo pipefail

QUIET=false
[[ "${1:-}" == "--quiet" ]] && QUIET=true

SKILLS=(
  beiming-writing
  beiming-order-triage
  beiming-client-liaison
  beiming-source-intake
  beiming-outline-planning
  beiming-business-plan
  beiming-financing-plan
  beiming-feasibility-study
  beiming-finance-review
  beiming-delivery-qa
)

INSTALL_BASE="$HOME/Documents/北冥Skill工作台"
CURRENT_LINK="$INSTALL_BASE/current"
FAILURES=0

report_failure() {
  print -u2 -- "失败：$*"
  FAILURES=$((FAILURES + 1))
}

[[ -L "$CURRENT_LINK" && -d "$CURRENT_LINK/skills" ]] || report_failure "当前版本链接不存在或已损坏"

for skill in "${SKILLS[@]}"; do
  [[ -f "$CURRENT_LINK/skills/$skill/SKILL.md" ]] || report_failure "缺少 $skill/SKILL.md"
  [[ -f "$CURRENT_LINK/skills/$skill/agents/openai.yaml" ]] || report_failure "缺少 $skill 中文界面配置"
  host_root="$HOME/.agents/skills"
  [[ -L "$host_root/$skill" ]] || report_failure "缺少 $host_root/$skill 入口"
  [[ -f "$host_root/$skill/SKILL.md" ]] || report_failure "$host_root/$skill 是悬空入口"
  [[ ! -e "$HOME/.codex/skills/$skill" && ! -L "$HOME/.codex/skills/$skill" ]] || report_failure "检测到重复的 Codex 专用入口：$skill"
done

if [[ -d "$CURRENT_LINK/skills" ]] && /usr/bin/grep -R -n --include='SKILL.md' '/Users/fangyuan/' "$CURRENT_LINK/skills" >/dev/null; then
  report_failure "仍包含源电脑绝对路径"
fi

if (( FAILURES > 0 )); then
  print -u2 -- "北冥 Skill 验证未通过，共 $FAILURES 项。"
  exit 1
fi

$QUIET || print -- "验证通过：10 个北冥 Skill、中文名称和通用 Agents 入口均正常。"
