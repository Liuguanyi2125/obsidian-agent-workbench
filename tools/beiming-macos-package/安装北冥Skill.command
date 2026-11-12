#!/bin/zsh

set -euo pipefail

PACKAGE_ROOT="${0:A:h}"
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
RELEASE_NAME="${PACKAGE_ROOT:t}"
RELEASE_DIR="$INSTALL_BASE/releases/$RELEASE_NAME"
CURRENT_LINK="$INSTALL_BASE/current"
BACKUP_ROOT="$INSTALL_BASE/backups"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)-$$"
BACKUP_DIR="$BACKUP_ROOT/$TIMESTAMP"
STATE_DIR="$INSTALL_BASE/state/last-install"
BACKUP_CREATED=false

say() {
  $QUIET || print -- "$*"
}

backup_target() {
  local target="$1"
  local host_name="$2"
  local skill="$3"
  if [[ -e "$target" || -L "$target" ]]; then
    if [[ -L "$target" ]] && [[ "$(readlink "$target")" == "$CURRENT_LINK/skills/$skill" ]]; then
      rm "$target"
      return
    fi
    mkdir -p "$BACKUP_DIR/$host_name"
    mv "$target" "$BACKUP_DIR/$host_name/$skill"
    BACKUP_CREATED=true
  fi
}

[[ -d "$PACKAGE_ROOT/skills" ]] || {
  print -u2 -- "安装失败：压缩包内缺少 skills 目录。"
  exit 1
}

(
  cd "$PACKAGE_ROOT"
  /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null
) || {
  print -u2 -- "安装失败：压缩包校验未通过，请重新复制或重新解压。"
  exit 1
}

mkdir -p "$INSTALL_BASE/releases" "$BACKUP_ROOT" "$INSTALL_BASE/state"
rm -rf "$STATE_DIR"
mkdir -p "$STATE_DIR"
if [[ -L "$CURRENT_LINK" ]]; then
  readlink "$CURRENT_LINK" > "$STATE_DIR/previous-current-target.txt"
else
  : > "$STATE_DIR/previous-current-target.txt"
fi
print -- "$BACKUP_DIR" > "$STATE_DIR/backup-dir.txt"

if [[ -d "$RELEASE_DIR" ]] && [[ -f "$RELEASE_DIR/PACKAGE_MANIFEST.sha256" ]] \
  && cmp -s "$PACKAGE_ROOT/MANIFEST.sha256" "$RELEASE_DIR/PACKAGE_MANIFEST.sha256"; then
  say "已检测到相同版本，复用现有安装。"
else
  if [[ -e "$RELEASE_DIR" || -L "$RELEASE_DIR" ]]; then
    mkdir -p "$BACKUP_DIR/releases"
    mv "$RELEASE_DIR" "$BACKUP_DIR/releases/$RELEASE_NAME"
    BACKUP_CREATED=true
  fi
  TEMP_RELEASE="$INSTALL_BASE/releases/.install-$RELEASE_NAME-$$"
  rm -rf "$TEMP_RELEASE"
  mkdir -p "$TEMP_RELEASE"
  /usr/bin/ditto "$PACKAGE_ROOT/skills" "$TEMP_RELEASE/skills"
  /usr/bin/ditto "$PACKAGE_ROOT/MANIFEST.sha256" "$TEMP_RELEASE/PACKAGE_MANIFEST.sha256"
  mv "$TEMP_RELEASE" "$RELEASE_DIR"
fi

if [[ -e "$CURRENT_LINK" || -L "$CURRENT_LINK" ]]; then
  if [[ ! -L "$CURRENT_LINK" ]] || [[ "$(readlink "$CURRENT_LINK")" != "$RELEASE_DIR" ]]; then
    mkdir -p "$BACKUP_DIR/install-root"
    mv "$CURRENT_LINK" "$BACKUP_DIR/install-root/current"
    BACKUP_CREATED=true
  else
    rm "$CURRENT_LINK"
  fi
fi
ln -s "$RELEASE_DIR" "$CURRENT_LINK"

host_root="$HOME/.agents/skills"
mkdir -p "$host_root"
for skill in "${SKILLS[@]}"; do
  target="$host_root/$skill"
  backup_target "$target" agents "$skill"
  ln -s "$CURRENT_LINK/skills/$skill" "$target"
done

say "北冥 Skill 已安装到：$INSTALL_BASE"
$BACKUP_CREATED && say "原有同名内容已备份到：$BACKUP_DIR"
say "请重新打开 Skill 选择器；如果仍未刷新，请重启 Codex。"
