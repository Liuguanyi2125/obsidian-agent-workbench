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
STATE_DIR="$INSTALL_BASE/state/last-install"
HOST_ROOT="$HOME/.agents/skills"

[[ -d "$STATE_DIR" ]] || {
  print -u2 -- "没有找到可回滚的上一次安装记录。"
  exit 1
}

BACKUP_DIR="$(<"$STATE_DIR/backup-dir.txt")"
PREVIOUS_CURRENT="$(<"$STATE_DIR/previous-current-target.txt")"

for skill in "${SKILLS[@]}"; do
  target="$HOST_ROOT/$skill"
  if [[ -L "$target" ]] && [[ "$(readlink "$target")" == "$CURRENT_LINK/skills/$skill" ]]; then
    rm "$target"
  fi
  if [[ -e "$BACKUP_DIR/agents/$skill" || -L "$BACKUP_DIR/agents/$skill" ]]; then
    mv "$BACKUP_DIR/agents/$skill" "$target"
  fi
done

if [[ -e "$CURRENT_LINK" || -L "$CURRENT_LINK" ]]; then
  rm "$CURRENT_LINK"
fi
if [[ -n "$PREVIOUS_CURRENT" ]] && [[ -d "$PREVIOUS_CURRENT" ]]; then
  ln -s "$PREVIOUS_CURRENT" "$CURRENT_LINK"
fi

mv "$STATE_DIR" "$INSTALL_BASE/state/rolled-back-$(date +%Y%m%d-%H%M%S)-$$"
$QUIET || print -- "已恢复上一次安装前的北冥 Skill 入口与版本。"
