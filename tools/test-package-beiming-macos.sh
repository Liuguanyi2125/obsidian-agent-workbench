#!/bin/zsh

set -euo pipefail

SCRIPT_DIR="${0:A:h}"
REPO_ROOT="${SCRIPT_DIR:h}"
PACKAGER="$SCRIPT_DIR/package-beiming-macos.sh"

fail() {
  print -u2 -- "FAIL: $*"
  exit 1
}

[[ -x "$PACKAGER" ]] || fail "missing executable packager: $PACKAGER"

TEST_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/beiming-package-test.XXXXXX")"
trap 'rm -rf "$TEST_ROOT"' EXIT

OUTPUT_DIR="$TEST_ROOT/output"
UNPACK_DIR="$TEST_ROOT/unpacked"
TEST_HOME="$TEST_ROOT/测试 用户"
mkdir -p "$OUTPUT_DIR" "$UNPACK_DIR" "$TEST_HOME/.agents/skills/beiming-writing" "$TEST_HOME/.agents/skills/unrelated-skill"
print -- "old-install-marker" > "$TEST_HOME/.agents/skills/beiming-writing/old-marker.txt"
print -- "must-stay-byte-identical" > "$TEST_HOME/.agents/skills/unrelated-skill/marker.txt"
UNRELATED_HASH_BEFORE="$(/usr/bin/shasum -a 256 "$TEST_HOME/.agents/skills/unrelated-skill/marker.txt" | awk '{print $1}')"

"$PACKAGER" "$OUTPUT_DIR"

ZIP_FILES=("$OUTPUT_DIR"/*.zip(N))
(( ${#ZIP_FILES[@]} == 1 )) || fail "expected exactly one zip, found ${#ZIP_FILES[@]}"
ZIP_PATH="$ZIP_FILES[1]"
ZIP_SHA_PATH="$ZIP_PATH.sha256"
[[ -f "$ZIP_SHA_PATH" ]] || fail "missing zip checksum sidecar"
ZIP_SHA_TARGET="$(awk '{print $2}' "$ZIP_SHA_PATH")"
[[ "$ZIP_SHA_TARGET" == "${ZIP_PATH:t}" ]] || fail "zip checksum sidecar contains a non-portable path: $ZIP_SHA_TARGET"
(
  cd "$OUTPUT_DIR"
  /usr/bin/shasum -a 256 -c "${ZIP_SHA_PATH:t}" >/dev/null
)

/usr/bin/unzip -q "$ZIP_PATH" -d "$UNPACK_DIR"
PACKAGE_ROOTS=("$UNPACK_DIR"/北冥Skill全量迁移包_*(N/))
(( ${#PACKAGE_ROOTS[@]} == 1 )) || fail "expected exactly one package root"
PACKAGE_ROOT="$PACKAGE_ROOTS[1]"

EXPECTED_SKILLS=(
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

for skill in "${EXPECTED_SKILLS[@]}"; do
  [[ -f "$PACKAGE_ROOT/skills/$skill/SKILL.md" ]] || fail "missing $skill/SKILL.md"
  [[ -f "$PACKAGE_ROOT/skills/$skill/agents/openai.yaml" ]] || fail "missing $skill Chinese UI metadata"
done

[[ -f "$PACKAGE_ROOT/skills/beiming-writing/assets/feasibility-financial-template/讲课测算专用.xlsx" ]] || fail "missing financial template"
[[ -f "$PACKAGE_ROOT/skills/beiming-writing/assets/feasibility-outlines/可研标准大纲（2）-用户提供工作模板.docx" ]] || fail "missing feasibility outline"
[[ -x "$PACKAGE_ROOT/安装北冥Skill.command" ]] || fail "installer is not executable"
[[ -x "$PACKAGE_ROOT/验证北冥Skill.command" ]] || fail "validator is not executable"
[[ -x "$PACKAGE_ROOT/回滚上一次安装.command" ]] || fail "rollback tool is not executable"
[[ -x "$PACKAGE_ROOT/卸载北冥Skill.command" ]] || fail "uninstaller is not executable"
[[ -f "$PACKAGE_ROOT/MANIFEST.sha256" ]] || fail "missing checksum manifest"
[[ -f "$PACKAGE_ROOT/交给Codex安装的提示词.md" ]] || fail "missing Codex installation prompt"

SKILL_FILE_COUNT="$(find "$PACKAGE_ROOT/skills" -type f | wc -l | tr -d ' ')"
[[ "$SKILL_FILE_COUNT" == "141" ]] || fail "expected 141 complete skill files, found $SKILL_FILE_COUNT"

if /usr/bin/grep -R -n --exclude='*.docx' --exclude='*.xlsx' '/Users/fangyuan/' "$PACKAGE_ROOT/skills" >/dev/null; then
  fail "packaged text files still contain source-Mac absolute paths"
fi

(
  cd "$PACKAGE_ROOT"
  /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null
)

HOME="$TEST_HOME" "$PACKAGE_ROOT/安装北冥Skill.command" --quiet

for skill in "${EXPECTED_SKILLS[@]}"; do
  LINK_PATH="$TEST_HOME/.agents/skills/$skill"
  [[ -L "$LINK_PATH" ]] || fail "missing Agents link for $skill"
  [[ -f "$LINK_PATH/SKILL.md" ]] || fail "broken Agents link for $skill"
  [[ ! -e "$TEST_HOME/.codex/skills/$skill" && ! -L "$TEST_HOME/.codex/skills/$skill" ]] || fail "Codex duplicate entry created for $skill"
  [[ ! -e "$TEST_HOME/.claude/skills/$skill" && ! -L "$TEST_HOME/.claude/skills/$skill" ]] || fail "Claude entry should be opt-in, not default"
done

find "$TEST_HOME/Documents/北冥Skill工作台/backups" -name old-marker.txt -type f | /usr/bin/grep -q . \
  || fail "existing skill was not backed up"

UNRELATED_HASH_AFTER="$(/usr/bin/shasum -a 256 "$TEST_HOME/.agents/skills/unrelated-skill/marker.txt" | awk '{print $1}')"
[[ "$UNRELATED_HASH_AFTER" == "$UNRELATED_HASH_BEFORE" ]] || fail "unrelated skill was modified"

HOME="$TEST_HOME" "$PACKAGE_ROOT/验证北冥Skill.command" --quiet
HOME="$TEST_HOME" "$PACKAGE_ROOT/回滚上一次安装.command" --quiet
[[ -f "$TEST_HOME/.agents/skills/beiming-writing/old-marker.txt" ]] || fail "rollback did not restore previous skill"
[[ ! -e "$TEST_HOME/.agents/skills/beiming-order-triage" && ! -L "$TEST_HOME/.agents/skills/beiming-order-triage" ]] \
  || fail "rollback did not remove newly managed entry"

HOME="$TEST_HOME" "$PACKAGE_ROOT/安装北冥Skill.command" --quiet
HOME="$TEST_HOME" "$PACKAGE_ROOT/安装北冥Skill.command" --quiet
HOME="$TEST_HOME" "$PACKAGE_ROOT/验证北冥Skill.command" --quiet

HOME="$TEST_HOME" "$PACKAGE_ROOT/卸载北冥Skill.command" --quiet
for skill in "${EXPECTED_SKILLS[@]}"; do
  [[ ! -e "$TEST_HOME/.agents/skills/$skill" && ! -L "$TEST_HOME/.agents/skills/$skill" ]] \
    || fail "uninstaller left managed link: $skill"
done

print -- "PASS: portable Beiming macOS package installs, validates, reinstalls, backs up conflicts, and uninstalls safely"
