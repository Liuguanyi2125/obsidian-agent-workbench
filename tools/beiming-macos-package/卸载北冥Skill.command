#!/bin/zsh

set -euo pipefail

QUIET=false
PURGE=false
for arg in "$@"; do
  [[ "$arg" == "--quiet" ]] && QUIET=true
  [[ "$arg" == "--purge" ]] && PURGE=true
done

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

host_root="$HOME/.agents/skills"
for skill in "${SKILLS[@]}"; do
  target="$host_root/$skill"
  if [[ -L "$target" ]] && [[ "$(readlink "$target")" == "$CURRENT_LINK/skills/$skill" ]]; then
    rm "$target"
  fi
done

if $PURGE; then
  TRASH_TARGET="$HOME/.Trash/北冥Skill工作台-$(date +%Y%m%d-%H%M%S)-$$"
  mkdir -p "$HOME/.Trash"
  [[ -e "$INSTALL_BASE" ]] && mv "$INSTALL_BASE" "$TRASH_TARGET"
fi

$QUIET || print -- "已移除北冥 Skill 的受管入口。历史版本和备份默认保留。"
$QUIET || $PURGE || print -- "如确认不再需要，可重新运行并加参数 --purge 将安装库和备份移入废纸篓。"
