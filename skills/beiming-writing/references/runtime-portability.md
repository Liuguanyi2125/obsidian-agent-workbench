# 北冥 Skill 组｜跨平台安装与运行

本套 Skill 遵循开放的 Agent Skills 规范：每个 Skill 是一个文件夹，根目录有带 `name`、`description` 的 `SKILL.md`。可在支持该规范的 Agent 中使用，例如 Claude Code、Codex、腾讯 WorkBuddy、字节 TRAE、豆包工作。各平台的导入入口和目录可能随版本变化，以平台当前文档为准。

## 安装要求

1. **11 个 Skill 必须全部安装，并作为同级文件夹放在同一个 skills 目录下，文件夹名保持原样**（`beiming-writing`、`beiming-order-triage` 等）。各 Skill 通过 `../beiming-writing/references/…` 共用契约。只装其中几个，或者平台把文件夹改了名，共享契约就会读不到。
2. 装完运行 `python3 beiming-writing/scripts/check_environment.py`（在 skills 目录下执行），确认 `suite_installed_as_siblings=true`，并且 `unresolved_cross_skill_references` 为空。
3. 校验脚本需要 Python 3.10 及以上版本（维护者于 2026-10-15 在 macOS 上用干净虚拟环境以 3.10、3.11、3.14 跑通全套测试；3.9 不支持），依赖安装命令：`python3 -m pip install -r beiming-writing/requirements.txt`。
   - 可研版式门另需系统工具 poppler（提供 `pdftoppm`）。
   - 可研正式签发另需 WPS Office，仅 macOS 和 Windows 可用。

## 平台导入方式（以平台当前界面为准）

- **整包目录方式**：把 11 个文件夹一起复制到平台的 skills 目录，然后重启平台。适用于支持本地 skills 目录的平台，例如：
  - Claude Code：`~/.claude/skills/`
  - TRAE：`~/.trae/skills/`，或项目下的 `.trae/skills/`、`.agents/skills/`
  - WorkBuddy：`~/.workbuddy/skills/`
- **逐个上传方式**：平台只接受“一个 zip 对应一个 Skill，且 `SKILL.md` 在 zip 根目录”时，使用导出包中“分包_逐个上传”目录里的 11 个 zip（每个 zip 根目录即该 Skill 的 `SKILL.md`），逐个上传，全部上传完再使用。上传后运行自检脚本，确认它们落在同一个目录、且文件夹名没变。如果平台改了文件夹名，改用整包目录方式。
- **单包大小**：最大的 `beiming-writing` 约 4MB，其余都在 1MB 以内，符合常见的 10MB 上限。

## 平台能力不足时

- **平台不能执行 Python 或命令行**：照常按 SKILL.md 与契约完成判断和写作。凡规定由脚本判定的门，一律记 `BLOCKED_TOOLING` 并说明原因，不得以人工判断冒充脚本 PASS（见 `loading-map.md`）。交付时向用户列出这些未能机器校验的门。
- **平台不能读本地文件或子目录**：这套 Skill 无法正常工作，因为契约分散在 references 中。请换用支持完整 Skill 目录的平台或模式。
- **上下文较小的模型**：严格按 `loading-map.md` 分阶段读取，不预读未到阶段的契约。

## 只在后台运行（execution_surface）

2026-11-03 起（来源：01-2、02-3/4、03-2、04-6/9/10/16、06-06、07-04/05、08-03、09-10、11-02/05/06/07、12-D03/D35、13-04、14-04、15-13、18—25 共 18 个项目）。

1. **接单时冻结运行方式**：`execution_surface: interactive | background_only`。用户说过“不要占用桌面/屏幕/鼠标键盘”“只在后台”，或其全局指令写了后台原则，一律记 `background_only`，本单全程不变。没说过的默认 `interactive`，但打开任何前台程序前仍要先告诉用户。
2. **background_only 下禁止**：启动 WPS、Excel、Word 的图形界面；`osascript` / System Events 点菜单；把窗口切到前台；弹出可见窗口的浏览器。`scripts/export_feasibility_wps_pdf.py` 在 macOS 上要操作 WPS 界面，因此本模式下不运行。登记 `BEIMING_EXECUTION_SURFACE=background_only`，或加 `--background-only` 后，脚本会直接返回 `BLOCKED_BY_USER_BACKGROUND_POLICY`，不会打开 WPS。
3. **background_only 下的替代证据**（全部无界面）：
   - 结构：OOXML 结构检查，以及全部适用的 `validate_*.py`。
   - 版面：用 `beiming-delivery-qa/scripts/render_docx_background.py <文稿.docx> --out-dir <目录> --page-images` 渲染。它会调用 LibreOffice `soffice --headless`，自动带上字体配置和一次性的用户目录，再用 `pdftoppm` 逐页出图；之后逐页看图。
   - 财务：Excel 公式缓存不能靠打开 Excel 重算。可以用 LibreOffice 无界面重算；若本机没有 LibreOffice，记 `CACHE_NOT_RECALCULATED`，交付时说明。不得改用 AppleScript 驱动 Excel。
4. **中文字体（后台渲染必做）**：
   - 渲染前运行 `check_environment.py`，看 `cjk_fonts`。
   - LibreOffice 无界面运行时看不到系统中文字体，中文会渲染成空白，PDF 抽字全是同一个字（2026-11-03 本机复现）。所以必须用绝对路径的 `FONTCONFIG_FILE` 指向 `beiming-writing/assets/fonts/beiming-fontconfig.conf`。这份配置含仿宋、宋体、黑体、楷体的映射，`render_docx_background.py` 已自动带上。
   - 渲染后先从 PDF 抽文字，核对中文字符和 DOCX 一致，再看页图。脚本给出以下结论：
     - `RENDER_PASS`：可以看版面。
     - `RENDER_FAIL_CJK_LOST`：中文丢了，这份 PDF 不能拿来看版面，先修字体。
     - `RENDER_PASS_FONT_SUBSTITUTED`：用了替代字体，交付说明要记 `FONT_SUBSTITUTED` 并写明替代字体。
     - `BLOCKED_TOOLING`：没装 LibreOffice 或渲染超时。
5. **目录页码**：后台渲染不能更新 WPS 目录字段，只能核对。核对用页脚印刷页码，不用 PDF 物理页序号。目录页码与正文落点不符时，不得手改成静态目录冒充已更新，应如实列为遗留项。
6. **收口状态**：
   - 原生验收门记 `BLOCKED_BY_USER_BACKGROUND_POLICY`，不记 PASS，也不记 FAIL。
   - 其余门照常判定。
   - 全部其余门 PASS 时，交付件状态记 `REVIEW_COPY_NOT_NATIVE_VERIFIED`，中文写“审阅稿（未经 WPS 原生验收）”，可以交给用户，不阻塞交付。交付说明须列出：未做的原生门；可能与 WPS 不同的地方（总页数、目录页码、个别换行）；用户愿意时如何补做一次原生验收（只需前台运行一次导出脚本）。
   - 不得写成“已签发”“终稿已验收”。
7. **工具超时**：后台命令超过 5 分钟没有结果时，停止该命令，记 `BLOCKED_TOOLING`，换其他后台路径。仍然不行就告诉用户，不得自行改为前台操作。

## 仅限维护者本机的内容

`beiming-client-liaison/references/client-liaison-corpus-release.json` 是客户对接 Skill 的资格认证清单，里面绑定的是维护者本机的绝对路径和私有语料。所以在其他电脑上运行发布校验器 `validate_client_liaison_release.py` 时，结果会是 FAIL。这是预期行为，不影响 Skill 的正常使用，也不代表规则失效。
