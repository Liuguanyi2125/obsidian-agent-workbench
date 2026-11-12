#!/bin/zsh

set -euo pipefail

SCRIPT_DIR="${0:A:h}"
REPO_ROOT="${SCRIPT_DIR:h}"
SOURCE_SKILLS="$REPO_ROOT/skills"
TEMPLATE_DIR="$SCRIPT_DIR/beiming-macos-package"
OUTPUT_DIR="${1:-$HOME/Desktop}"
PACKAGE_VERSION="20260907_v3"
PACKAGE_NAME="北冥Skill全量迁移包_${PACKAGE_VERSION}"
ZIP_PATH="$OUTPUT_DIR/$PACKAGE_NAME.zip"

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

for command_path in /usr/bin/ditto /usr/bin/find /usr/bin/perl /usr/bin/shasum /usr/bin/python3; do
  [[ -x "$command_path" ]] || {
    print -u2 -- "缺少 macOS 系统命令：$command_path"
    exit 1
  }
done

for skill in "${SKILLS[@]}"; do
  [[ -f "$SOURCE_SKILLS/$skill/SKILL.md" ]] || {
    print -u2 -- "缺少北冥 Skill：$skill"
    exit 1
  }
done

for template in 安装北冥Skill.command 验证北冥Skill.command 回滚上一次安装.command 卸载北冥Skill.command 使用说明.md 版本清单.md 交给Codex安装的提示词.md PACKAGE_INFO.json; do
  [[ -f "$TEMPLATE_DIR/$template" ]] || {
    print -u2 -- "缺少迁移包模板：$template"
    exit 1
  }
done

mkdir -p "$OUTPUT_DIR"
STAGING_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/beiming-package.XXXXXX")"
trap 'rm -rf "$STAGING_ROOT"' EXIT
PACKAGE_ROOT="$STAGING_ROOT/$PACKAGE_NAME"
mkdir -p "$PACKAGE_ROOT/skills" "$PACKAGE_ROOT/maintenance"

for skill in "${SKILLS[@]}"; do
  /usr/bin/ditto "$SOURCE_SKILLS/$skill" "$PACKAGE_ROOT/skills/$skill"
done

# 迁移副本不携带编译缓存、Finder 元数据或其他本机生成文件。
/usr/bin/find "$PACKAGE_ROOT/skills" -type d -name '__pycache__' -prune -exec rm -rf {} +
/usr/bin/find "$PACKAGE_ROOT/skills" -type f \( -name '*.pyc' -o -name '.DS_Store' -o -name '._*' \) -delete

# 迁移副本将活跃内部引用改成通用运行时路径，并把外置校准证据路径改成说明性占位。
while IFS= read -r text_file; do
  /usr/bin/perl -pi -e 's#/Users/fangyuan/Documents/New project/skills/#~/.agents/skills/#g; s#/Users/fangyuan/Documents/New project/tools/#[源工作台工具：运行包不依赖]/#g; s#/Users/fangyuan/Documents/北冥文案/#[源电脑外置校准资料：运行包未包含]/#g; s#/Users/fangyuan/Desktop/#[源电脑外置资料：运行包未包含]/#g; s#/Users/fangyuan/Library/Containers/#[源电脑外置客户资料：运行包未包含]/#g; s#/Users/fangyuan/#[源电脑外置路径]/#g' "$text_file"
done < <(/usr/bin/find "$PACKAGE_ROOT/skills" -type f \( -name '*.md' -o -name '*.json' -o -name '*.yaml' -o -name '*.py' \) | LC_ALL=C sort)

/usr/bin/ditto "$TEMPLATE_DIR/安装北冥Skill.command" "$PACKAGE_ROOT/安装北冥Skill.command"
/usr/bin/ditto "$TEMPLATE_DIR/验证北冥Skill.command" "$PACKAGE_ROOT/验证北冥Skill.command"
/usr/bin/ditto "$TEMPLATE_DIR/回滚上一次安装.command" "$PACKAGE_ROOT/回滚上一次安装.command"
/usr/bin/ditto "$TEMPLATE_DIR/卸载北冥Skill.command" "$PACKAGE_ROOT/卸载北冥Skill.command"
/usr/bin/ditto "$TEMPLATE_DIR/使用说明.md" "$PACKAGE_ROOT/使用说明.md"
/usr/bin/ditto "$TEMPLATE_DIR/版本清单.md" "$PACKAGE_ROOT/版本清单.md"
/usr/bin/ditto "$TEMPLATE_DIR/交给Codex安装的提示词.md" "$PACKAGE_ROOT/交给Codex安装的提示词.md"
/usr/bin/ditto "$TEMPLATE_DIR/PACKAGE_INFO.json" "$PACKAGE_ROOT/PACKAGE_INFO.json"
/usr/bin/ditto "$REPO_ROOT/tools/validate-beiming-display-names.js" "$PACKAGE_ROOT/maintenance/validate-beiming-display-names.js"

chmod +x "$PACKAGE_ROOT/安装北冥Skill.command" "$PACKAGE_ROOT/验证北冥Skill.command" "$PACKAGE_ROOT/回滚上一次安装.command" "$PACKAGE_ROOT/卸载北冥Skill.command"

if /usr/bin/find "$PACKAGE_ROOT/skills" -type f \( -name '*.md' -o -name '*.json' -o -name '*.yaml' -o -name '*.yml' -o -name '*.py' \) -print0 | /usr/bin/xargs -0 /usr/bin/grep -n '/Users/fangyuan/' >/dev/null; then
  print -u2 -- "迁移副本仍包含源 Mac 的绝对路径，停止打包。"
  exit 1
fi

(
  cd "$PACKAGE_ROOT"
  /usr/bin/find . -type f ! -name MANIFEST.sha256 | LC_ALL=C sort | while IFS= read -r file; do
    /usr/bin/shasum -a 256 "$file"
  done > MANIFEST.sha256
)

rm -f "$ZIP_PATH" "$ZIP_PATH.sha256"
# 使用 Python zipfile 写入 UTF-8 文件名，避免 macOS zip 命令对中文入口名产生乱码。
/usr/bin/python3 - "$STAGING_ROOT" "$ZIP_PATH" <<'PY'
import pathlib
import sys
import zipfile

staging_root = pathlib.Path(sys.argv[1])
zip_path = pathlib.Path(sys.argv[2])
package_root = next(path for path in staging_root.iterdir() if path.is_dir())
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for path in sorted(package_root.rglob("*")):
        if path.is_file():
            archive.write(path, path.relative_to(staging_root).as_posix())
PY
(
  cd "$OUTPUT_DIR"
  /usr/bin/shasum -a 256 "$PACKAGE_NAME.zip" > "$PACKAGE_NAME.zip.sha256"
)

print -- "$ZIP_PATH"
