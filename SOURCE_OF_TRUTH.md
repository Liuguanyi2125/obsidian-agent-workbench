# Agent 工作台真源

这个文件记录 Obsidian + Codex 仓库，以及 Claude Code / Codex 共享 agent 工作台的权威位置。

## 当前决策

当前目录是长期工作区。它可以直接在 Obsidian 中打开，也可以由 Codex 直接操作。

项目 `skills/` 是长期 skill 源码真源。

运行时目录是同步脚本生成出来的运行目录：默认是薄桥接，少数需要导出后自包含的 skill 可以完整复制源目录。

- Claude Code: `~/.claude/skills/`
- Codex 项目 skill 发现路径：`~/.agents/skills/`
- Codex 系统管理目录：`~/.codex/skills/`
- 通用 Agents: `~/.agents/skills/`
- Grok: `~/.grok/skills/`

2026-07-24 起，`~/.agents/skills/` 被正式纳入通用 Agents bridge 根目录，使用软链指向项目 `skills/<skill-name>/` 真源；`~/.grok/skills/` 使用专用薄 bridge，每个 Grok bridge 必须包含 `user_invocable: true` 并指回项目真源。2026-07-31 已确认当前 Codex 会同时扫描 `~/.codex/skills/` 与 `~/.agents/skills/`，因此项目 skill 只保留在 `~/.agents/skills/`，`~/.codex/skills/` 仅保留系统管理项，避免 `/` 菜单重复。2026-04-26 和 2026-04-28 的 `~/.agents/skills.disabled-*` 只作为历史备份保留，不再代表当前规则。以后不要手工维护运行时桥接；修改真源后重新运行同步脚本。

## Obsidian 仓库真源

| 区域 | 权威位置 | 说明 |
|---|---|---|
| 仓库入口 | `入口.md` | 人类导航入口和当前长期系统 |
| 仓库运行规则 | `_系统/仓库规则.md` | 目录含义和 Codex 笔记工作流 |
| AI 执行规则 | `_系统/AI执行规则.md` | Codex/Claude 长期执行风格、排版、安全删除和校验要求 |
| 仓库健康 | `_系统/仓库健康.md` | 维护清单和结构状态 |
| 开放结构问题 | `_系统/开放问题.md` | 尚未最终确定的结构决策 |
| 原始资料 | `原始资料/` | 保留原始或提取内容 |
| 飞书原始资料 | `原始资料/飞书/` | 飞书云文档导入后的本地 Markdown 快照 |
| 活动项目 | `项目/` | 一个项目一页 |
| 主题导航 | `主题/` | 概念地图和精选链接 |
| 长期知识 | `知识库/` | 稳定可复用的知识笔记 |
| 每日工作记录 | `每日/` | 按日期记录的临时工作 |
| 周度整理 | `周报/` | 复盘、清理和提升队列 |
| 可见课程 PDF 入口 | `课程PDF/` | Obsidian 里可见的课程 PDF 索引和链接 |
| 笔记附件 | `附件/` | Markdown 笔记引用的图片和文件 |
| 生成产物 | `outputs/` | 派生文件、报告、PDF、媒体、导出 |
| Agent skill 源码 | `skills/` | Claude/Codex 长期 skill 源码 |
| 自动化代码 | `tools/`、`scripts/` | 可运行的本地工具和脚本 |
| 事务清单 | `事务清单.md` | 唯一的待办事务清单，由 `start-doing` skill 读写；代办产物和待审 Skill 草稿在 `outputs/start-doing/` |

## Git 同步状态

更新时间：2026-04-30

- 当前目录已是本地 Git 仓库，主分支为 `main`。
- 已配置 `origin` 远端：`ssh://git@ssh.github.com:443/Liuguanyi2125/obsidian-agent-workbench.git`，`main` 已跟踪 `origin/main`。
- 首次 `push` 已完成，基础同步提交为 `70b9445 Configure Obsidian Git workspace sync`。
- `.gitignore` 已排除 `.env*`、Obsidian workspace、缓存、虚拟环境、`node_modules/`、`.trash/`、`outputs/`、旧版 PDF 归档、课程 PDF、超大 PPTX 原件和 PPT 截图附件。
- Git 当前管理 Markdown 笔记、Obsidian 基础配置、`skills/`、`tools/`、`scripts/` 和中小型附件；大型课程 PDF / PPT 原件 / PPT 截图保留在本机，不进 Git。

## 可编辑 PPTX 生成工具

更新时间：2026-05-21

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| VBA 还原ppt尝试 skill | `skills/VBA 还原ppt尝试/` | 把学术 PPT 截图、论文图版截图或静态页面图转成 PowerPoint VBA `.bas` 重建宏，输出 `layout.json`、`crops/`、`rebuild.bas` 和复原报告；对应视频里的 Academic Image to VBA 工作流尝试版 |
| VBA 还原ppt尝试生成脚本 | `skills/VBA 还原ppt尝试/scripts/run_pipeline.py` | 使用 `qwen3.6-plus` 解析图片布局，裁剪复杂图像区域，并生成 PowerPoint VBA 宏 |
| 小木审美 skill | `skills/小木审美/` | 基于小木 / 跟我学个P 三节审美课沉淀的 PPT 审美训练与审查 skill；与 `Claude Design审美工作流` 同域不同路径，偏案例库、四维拆解、wireframe、1:1 复刻、风格统一和素材改造；不直接生成最终 PPTX |
| PPT 页面设计契约 skill | `skills/ppt-page-contract/` | 审美诊断和 PPTX / SVG / imagegen / chart 生成之间的闸门层，输出 `page-design-contract.md`、`page-design-contract.json` 和 resolved contract |
| Beauty-first hybrid 工作流 | `skills/幻灯片审美导演/references/beauty-first-hybrid-ppt-workflow.md` | 视觉优先且要求可编辑的 PPT 标准路线：ImageGen 只做氛围，native 层做语义和组件级审美 |
| 页面契约转 PPTX 输入脚本 | `skills/ppt-page-contract/scripts/contract_to_editable_pptx_input.mjs` | 将 `page-design-contract.json` 编译为 `可编辑PPTX生成` 可直接读取的 `input.json` |
| 页面契约转 PPT Master 锁文件脚本 | `skills/ppt-page-contract/scripts/contract_to_ppt_master_spec_lock.mjs` | 将 `resolved-page-design-contract.json` 编译为 `ppt-master` / SVG Executor 读取的 `spec_lock.md` |
| 可编辑 PPTX 生成器 | `skills/可编辑PPTX生成/scripts/editable-pptx/` | 可随 skill 导出的内嵌生成器，使用 `pptxgenjs` 将结构化页面规格写成 PPT 原生对象分层的 `.pptx`；视觉重要页必须把 native shape/text 做成有阴影、描边、光晕、徽章和连接器节奏的组件，而不是低保真线框 |
| ppt-master 装配路线 | `skills/ppt-master/` | SVG 真源、长 deck 视觉一致性、模板 / mirror、live preview 和复杂矢量页路线；必须由 contract 编译 `spec_lock.md` 后进入，不直接解释整页 PNG |
| Native 组件审美 recipe | `skills/可编辑PPTX生成/references/native-component-recipes.md` | 纸卡节点、深色重点节点、连接器、结论卡和标题区的 PPT 原生多层组件拆法 |
| 工作台旧入口 | `tools/editable-pptx/` | 旧的工作台工具位置；新任务优先使用 skill 内嵌脚本，避免导出 skill 时漏掉生成器 |
| 开源仓库 | `https://github.com/Liuguanyi2125/editable-pptx-skill` | 可公开安装和二次开发的独立版本，MIT License |
| 生成脚本 | `skills/可编辑PPTX生成/scripts/editable-pptx/generate-editable-pptx.mjs` | 输入主题 / 大纲 / 风格 JSON，输出 `deck.pptx`、`assets/`、`manifest.json` 和预览图 |
| PNG 重建包装命令 | `skills/可编辑PPTX生成/scripts/editable-pptx/reconstruct-png-slide.mjs` | 输入一张 PNG，生成 `png-rebuild` 输入 JSON 并输出粗重建可编辑 slide |
| 图片重建 manifest 规则 | `skills/可编辑PPTX生成/references/image-reconstruction-manifest.md` | 规定 PNG / 截图转可编辑 PPT 时使用像素坐标、单图工作目录、独立 crops 和单图 `reconstruction-manifest.json` |
| 验证脚本 | `skills/可编辑PPTX生成/scripts/editable-pptx/validate-editable-pptx.mjs` | 解析 `.pptx` 内部 XML，检查是否为多对象、含原生文本、非单图 PPT |
| 样例输入 | `skills/可编辑PPTX生成/scripts/editable-pptx/examples/editable-demo.json` | 3 页 demo：封面、观点页、工作流 / 数据页 |
| 样例输出 | `outputs/pptx/editable-pptx-demo/` | 生成的 demo deck、素材、manifest 和预览图 |

## 飞书到 Obsidian 入库真源

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 飞书入库规则 | `_系统/飞书入库规则.md` | Codex 处理飞书文档链接时的操作流程 |
| 飞书 MCP wrapper | `tools/feishu-mcp/server.mjs` | 本地固定版本的 Feishu/Lark MCP 启动器 |
| 飞书文档导入脚本 | `tools/feishu-mcp/import-doc-to-obsidian.mjs` | 把 docx/wiki 链接导入为 Obsidian 原始资料 |
| 飞书凭证 | `.env.feishu-mcp` | 私有凭证文件，不写入笔记，不打印 secret |
| 飞书原始资料快照 | `原始资料/飞书/` | 从飞书拉取的文档纯文本快照 |
| 飞书原始资料索引 | `原始资料/飞书/索引.md` | 已导入飞书文档列表 |
| 联动项目页 | `项目/飞书-Obsidian-Codex-联动.md` | 当前集成状态和待确认事项 |

## 百度网盘 MCP Bridge

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 百度网盘 MCP wrapper | `tools/baidu-netdisk-mcp/server.mjs` | 本地固定版本的百度网盘 MCP stdio 上传启动器 |
| 百度网盘 MCP 说明 | `tools/baidu-netdisk-mcp/README.md` | 安装、运行、Codex 注册命令和能力边界 |
| 百度网盘只读 MCP wrapper | `tools/baidu-netdisk-read-mcp/server.mjs`、`tools/baidu-netdisk-read-mcp/server.py` | 本地只读桥接，提供列表、搜索、元信息、受控缓存下载和小文本读取 |
| 百度网盘只读 MCP 说明 | `tools/baidu-netdisk-read-mcp/README.md` | 只读工具、Codex 注册命令、安全边界和缓存目录说明 |
| 百度网盘只读缓存 | `outputs/baidu-netdisk-cache/` | `download_file_to_cache` 下载的网盘文件本地缓存 |
| 百度网盘 MCP 依赖 | `tools/baidu-netdisk-mcp/.venv/` | 使用 Codex bundled Python 3.12 安装的 `iflow-mcp_baidu-netdisk-netdisk-mcp-server==0.1.2` |
| 百度网盘凭证 | `.env.baidu-netdisk-mcp` | 私有凭证文件，不写入笔记，不打印 token |

## Gemini API 调用工具

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| Gemini 调用脚本 | `tools/gemini/gemini.mjs` | Codex 通过本地脚本调用 Gemini API，用于文本、图片和小视频理解 |
| Gemini 使用说明 | `tools/gemini/README.md` | 配置 `.env.gemini` 和运行示例 |
| Gemini 凭证模板 | `.env.gemini.example` | 示例配置；真实 `.env.gemini` 是私有凭证文件，不写入笔记，不打印 secret |

## 社交平台 MCP Bridge

更新时间：2026-04-29

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 社交平台 MCP 说明 | `tools/social-mcp/README.md` | 小红书、抖音本地 MCP 的能力边界、登录态和输出目录 |
| 抖音本地 MCP wrapper | `tools/social-mcp/douyin-server.mjs` | 登录检查、账号统计、受控发布、公开分享链接解析、视频下载、转写和总结流水线 |
| 抖音视频流水线输出 | `outputs/douyin-video-pipeline/` | `douyin_transcribe_and_summarize` 生成的视频、音频、转写 JSON/TXT、summary 和 manifest |
| 抖音 Cookie | `~/.douyin/cookies.json` | 私有登录态文件，不写入笔记，不打印内容 |
| 微信聊天安全提取工具 | `tools/wechat-safe-extract/` | 只处理用户手动提供的截图、剪贴板或文本文件，输出 AI 可分析的 Markdown / JSON；不读取微信数据库、不扫进程内存、不重签名微信、不注册个人微信 MCP、不发送消息 |

## wx-cli 本地部署

更新时间：2026-05-31

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| wx-cli 上游仓库 | `https://github.com/jackwener/wx-cli` | 从命令行查询本地微信数据的 Rust CLI；能力包括会话、聊天记录、搜索、联系人、群成员、收藏、朋友圈、公众号文章和附件提取 |
| wx-cli 本地源码 | `tools/wx-cli/` | 2026-05-31 从上游 `main` 克隆，本地 HEAD 为 `08af894`；作为本机部署资产，不纳入 Git 跟踪 |
| wx-cli 本地命令链接 | `tools/bin/wx`、`~/.local/bin/wx` | 指向 `tools/wx-cli/target/release/wx`，已验证 `wx 0.3.0` 可运行；当前 shell 的 `PATH` 已包含 `~/.local/bin` |
| wx-cli 初始化边界 | `sudo wx init` | 首次读取微信数据库需要扫描微信进程内存；本机微信应用路径为 `/Applications/微信.app`，旧文档里可能写作 `/Applications/WeChat.app`；未经用户明确确认不要自动执行重签或 TCC 重置 |

## 导入的源集合

初始项目源集合来自 `~/.codex/skills/` 中非系统管理的 Codex skills。

### 本机已安装 Skill 的收编真源

以下 Skill 于 2026-09-27 从本机现有 `~/.agents/skills/` 实体目录收编到项目；保留原有源码、配置、脚本和引用文件，不更改能力语义或第三方版本。运行时 Python 字节码缓存不属于长期真源。

| Skill | 权威位置 | 说明 |
|---|---|---|
| 素材安全改名 | `skills/fcs-rename/` | 原有 `SKILL.md`、`agents/openai.yaml` 与 4 个 Python 脚本；默认预演和正式改名的原有权限边界保持不变 |
| QWS 统一入口 | `skills/qws/` | 原有采访路由入口；依赖同一项目源集合中的 `skills/qws-interview/` |
| QWS 知识采访 | `skills/qws-interview/` | 原有入口、UI 元数据、3 份采访与写作协议及理论标注验证脚本 |

这三个 Skill 的 Agents / Codex 入口统一为指向上述项目目录的软链；Claude 和 Grok 入口由现有同步脚本生成薄桥接，脚本、引用和资源均从项目真源解析。

## 建筑施工图审查 skill

更新时间：2026-05-11

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 建筑施工图审查 skill 源码 | `skills/建筑施工图审查/` | 用本地《2020版建筑专业施工图审查要点0111.xls》审查建筑 CAD / DWG / DXF / PDF 图纸 |
| 原始审查要点表 | `skills/建筑施工图审查/assets/source/2020版建筑专业施工图审查要点0111.xls` | 用户提供的 Excel 原件，本 skill 的条款来源 |
| 结构化审查条款 | `skills/建筑施工图审查/references/review-items.csv`、`skills/建筑施工图审查/references/review-items.json` | 合并单元格展开后的 388 条审查项，保留 Excel 原始行号 |
| 条款检索脚本 | `skills/建筑施工图审查/scripts/search_review_items.py` | 按关键词、分类、分项检索审查项，例如 `卫生间 门洞` |

## photo-abstract-editorial GitHub 更新源

更新时间：2026-08-07

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/ZzzLc0405/photo-abstract-editorial` | 将上传照片编排为“原始摄影区域 + 照片派生的抽象记忆面板 + 英文标题”的竖向编辑作品 |
| 本地 Skill 真源 | `skills/photo-abstract-editorial/` | 从上游根目录收编，按本工作台 bridge 规范同步到 Claude、Codex / Agents 和 Grok |
| 收编版本 | 上游 `main` 提交 `82636602dcd386b38a3377df5a05a30702ad7e05` | 2026-08-07 通过 GitHub 归档下载收编；仓库未提供明确开源 License |

## fantasy-life-force-portrait-photography GitHub 更新源

更新时间：2026-08-14

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/dacnay816y62-hub/fantasy-life-force-portrait-photography` | Fantasy 生命感人像摄影工作流，覆盖普通照片升级、氛围感大片和原创生命感人像样片 |
| 本地 Skill 真源 | `skills/fantasy-life-force-portrait-photography/` | 从上游根目录完整收编，按本工作台 bridge 规范同步到 Claude、Codex / Agents 和 Grok |
| 收编版本 | 上游 `main` 提交 `4256e13162219adadc2749b42183baeec1b6c333` | 2026-08-14 使用固定 commit 安装；保留上游 `SKILL.md`、`README.md`、`agents/openai.yaml` 和示例图片资产 |
| 安全与许可 | 静态审计未发现脚本、可执行文件、安装钩子、外部上传或凭据读取 | 上游未提供 `LICENSE`，公开可访问不代表已明确授权再分发或商业使用 |

## img2threejs GitHub 更新源

更新时间：2026-09-09

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/img2threejs/img2threejs` | 将单张物体或人物参考图重建为可编辑、可审计、可动画扩展的程序化 Three.js TypeScript 模型 |
| 本地 Skill 真源 | `skills/img2threejs/` | 从上游仓库根目录完整收编，按本工作台 bridge 规范同步到 Claude、Codex / Agents 和 Grok |
| 收编版本 | 上游 `main` 提交 `6e60b5e22419464b4853e01ddb6c0e6f6659a733`，Skill 版本 `2.0.0` | 2026-09-09 使用 Codex `skill-installer` 从固定提交下载；来源记录见 `skills/img2threejs/UPSTREAM.md` |
| 运行时与边界 | Python 3.10+；核心 `forge/` 仅使用标准库 | 本地将上游顶层 `version` 调整为 `metadata.version` 以通过 Codex 校验；上游引用的 `runtime/scripts/export_mesh_geometry.mjs` 在固定快照中缺失，相关 gate 必须停止并如实报告；可选 `img2` harness、领域插件、Playwright 与 GLB 集成未随基础 Skill 安装 |
| Codex / Agents 入口 | `~/.agents/skills/img2threejs/` | 软链到项目真源；`~/.codex/skills/` 不保留重复项目入口；Claude 使用生成桥接，Grok 使用专用薄 bridge |

## reelbench-skills GitHub 更新源

更新时间：2026-09-14

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/eternityspring/reelbench-skills` | 面向 AI 视频的拉片与分镜信息同步视频 Skill 集合；Apache-2.0 |
| 本地 Skill 真源 | `skills/video-shots/`、`skills/video-sync/` | `video-shots` 生成逐镜头分析数据与交互报告；`video-sync` 消费兼容 `shots.json` 并合成分镜信息同步视频 |
| 收编版本 | 上游 `main` 提交 `18f2f63987337df0975a89973d38d50f3231ee31`，两个 Skill 均为 `1.0.0` | 使用 Codex `skill-installer` 从固定提交收编；来源记录见两个目录内的 `UPSTREAM.md`；仓库级演示视频和生成报告未收编 |
| 许可归档 | `licenses/reelbench-skills/LICENSE` | 标准 Apache License 2.0 原文 |
| 运行依赖 | Node.js `>=18`、`ffmpeg`、`ffprobe`；`video-sync` 另需 Chrome / Chromium / Edge | 本机安装时已验证 Node.js `v24.14.0`、FFmpeg / ffprobe `8.1` 和 Google Chrome 可用；零 npm 依赖、零 API key、无运行时联网调用 |
| 执行边界 | `skills/video-shots/SKILL.md`、`skills/video-sync/SKILL.md` | 安装不等于处理任意视频的授权；FFmpeg `-y` 会覆盖用户明确指定的同名输出，执行时须先核对输入、输出与验收范围 |
| Codex / Agents 入口 | `~/.agents/skills/video-shots/`、`~/.agents/skills/video-sync/` | 软链到项目真源；`~/.codex/skills/` 不保留重复项目入口；Claude 使用生成桥接，Grok 使用专用薄 bridge |

## Xmind Skill & CLI GitHub 更新源

更新时间：2026-08-30

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/xmindltd/xmind-cli` | Xmind Ltd 官方仓库；提供 Agent Skill 入口，本地 CLI 由 npm 包单独分发 |
| 本地 Skill 真源 | `skills/xmind-file/` | 保留官方 `SKILL.md` 与 MIT `LICENSE`，按本工作台 bridge 规范同步到 Claude、Codex / Agents 和 Grok |
| 收编版本 | npm `@xmindltd/xmind-cli@0.2.3` 内置 Skill；匹配上游提交 `9051636bcfcb6e1dd0de62d21092e123336a4202` | `SKILL.md` SHA-256 为 `cd8b8b11e2d2d088bbfff56e9375dc7076ce02842d903df20d6a0180e84f47cd`；审计时仓库 `main` 为 `8d3fe0e58379286a2cfdc47ee628b6d3e6fc6ce0`；更新记录见 `skills/xmind-file/UPSTREAM.md` |
| CLI 运行时 | `/Users/fangyuan/.local/bin/xmind` | `@xmindltd/xmind-cli@0.2.3`；Node.js 要求 `>=20`；安装包 npm integrity 与审计哈希记录在 `skills/xmind-file/UPSTREAM.md` |
| Codex / Agents 入口 | `~/.agents/skills/xmind-file/` | 软链到项目真源；`~/.codex/skills/` 不重复安装；Claude 使用生成桥接，Grok 使用专用薄 bridge |
| 能力与边界 | `skills/xmind-file/SKILL.md` | 创建、读取、编辑并校验本地原生 `.xmind`；文件命令需要 Xmind 账号认证，部分丰富结构可能消耗 Xmind credits；不等于 Xmind 云端协作 MCP；本机匿名遥测已关闭 |

## 李守洲业务认知体系协作搭建 Skill

更新时间：2026-09-01

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 原始安装包 | `/Users/fangyuan/Desktop/business-cognition-system-builder.zip` | 用户提供的本地包；SHA-256 为 `5b52e5c2d0ecd04a19eec0f9d5229fbab2d6dc2f5d2afc01994342dfec0b4a85`；包内未提供版本号、上游仓库或 `LICENSE`；安装后按用户要求仅给 Skill 名增加“李守洲”前缀 |
| Skill 真源 | `skills/李守洲business-cognition-system-builder/` | 完整保留 `SKILL.md`、`agents/openai.yaml`、3 个 `references/` 运行参考文件和 1 个 `assets/` 真源模板 |
| 调用入口 | `李守洲business-cognition-system-builder` | 从真实业务事件逐轮沉淀八维业务认知真源；只形成认知命题和议题认知卡，不直接创作成品内容 |
| Codex / Agents 运行时 | `~/.agents/skills/李守洲business-cognition-system-builder/` | 软链到项目真源；`~/.codex/skills/` 不重复安装 |
| 执行边界 | `skills/李守洲business-cognition-system-builder/SKILL.md` | 安装不等于授权读取业务资料、写入真源或联网回测；实际调用须服从当轮用户要求，包内“道德高地／道德敌人”框架不能覆盖用户最新决定 |

## 李守洲意识形态市场攻略 Skill

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| Skill 真源 | `skills/李守洲意识形态市场攻略/SKILL.md` | 用户于 2026-08-28 提供完整 Skill 文本并改为中文名称；2026-08-29 按用户要求在名称前增加“李守洲”，方法正文不变 |
| 调用入口 | `李守洲意识形态市场攻略` | 扫描赛道中的意识形态人群、比较商业价值、选择目标盘，并反推内容覆盖与验证策略；提供赛道扫描、产品选盘、完整攻略三种模式 |
| Codex / Agents 运行时 | `~/.agents/skills/李守洲意识形态市场攻略/` | 软链到项目真源；`~/.codex/skills/` 不重复安装 |

## 李守洲意识形态定位分析 Skill

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| Skill 真源 | `skills/李守洲意识形态定位分析/SKILL.md` | 用户于 2026-08-28 提供完整 Skill 文本，原名 `ideology-positioning-general`；2026-08-29 按用户要求在中文名称前增加“李守洲”，方法正文不变 |
| 调用入口 | `李守洲意识形态定位分析` | 从产品机制与购买价值取舍推演消费议题、目标人群、商业筛选、内容方向和验证计划；提供快速探索、完整定位、账号诊断三种模式 |
| Codex / Agents 运行时 | `~/.agents/skills/李守洲意识形态定位分析/` | 软链到项目真源；`~/.codex/skills/` 不重复安装；与市场优先的「李守洲意识形态市场攻略」分别保留 |

## 社会结构动力内容策略 Skill

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| Skill 真源 | `skills/李守洲ideology-structure-content-strategy/SKILL.md` | 用户于 2026-09-08 提供完整提示词；原文与 frontmatter 原样保留 |
| 调用入口 | `李守洲ideology-structure-content-strategy` | 在产品和目标意识形态人群确定后，分析主次社会结构、激活路径、种草母题、专业回落、账号承接和验证计划；不替代上游定位与市场选人 |
| Codex / Agents 运行时 | `~/.agents/skills/李守洲ideology-structure-content-strategy/` | 软链到项目真源；`~/.codex/skills/` 不重复安装 |

## 商务谈判 Skill

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| Skill 真源 | `skills/商务谈判/SKILL.md` | 2026-10-23 新建；备战、实战拆招、模拟对练、复盘四个模式 |
| 调用入口 | `商务谈判` | Claude Code 输入 `/商务谈判`；Claude / Agents / Grok 桥接已用 `--skill 商务谈判` 单独同步 |
| 对手子代理真源 | `skills/商务谈判/agents/negotiation-opponent.md` | 对练时扮演对方，持有隐藏底线 |
| 对手子代理运行时 | `~/.claude/agents/negotiation-opponent.md` | 手动复制，同步脚本不管这个目录；改真源后要重新复制：`cp "skills/商务谈判/agents/negotiation-opponent.md" ~/.claude/agents/` |
| 测试示例 | `skills/商务谈判/references/示例-供应商账期谈判.md` | 5 轮对练 + 复盘 + 实战拆招测试记录 |

## liskill Gitee 更新源

更新时间：2026-08-27

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://gitee.com/LTX12/liskill.git` | 李同学内容创作 Skill 集合；总入口为 `/li` |
| 本地 Skill 真源 | `skills/li/`、`skills/li-conflict-topic/`、`skills/li-public-issue-reframing/`、`skills/li-short-video-eight-step-review/`、`skills/li-stasis/` | 1 个总入口和 4 个子 Skill；保留上游技能正文与引用资料 |
| 收编版本 | `v1.0.7`，提交 `bd7d506d4909f2e12ffa6ae308a9cb1d9cf0965d` | 从用户指定的 Gitee 仓库收编，遵守本工作台真源与运行时分离规则 |
| Codex 入口 | `~/.agents/skills/li/` 及 4 个同名子 Skill 软链 | 指向项目真源；不向 `~/.codex/skills/` 重复安装 |
| 安装与更新说明 | `skills/li/UPSTREAM.md` | 记录上游来源、版本及本机更新路径 |
| 许可证 | `skills/li/LICENSE` | 上游采用 CC BY-NC 4.0，商业用途需另行获得作者授权 |

## nature-skills GitHub 更新源

更新时间：2026-05-11

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/Yuan1z0825/nature-skills` | Nature / CNS 科研写作、图表、引用、数据声明、审稿回复和论文转 PPT 的 skill 集合 |
| 本地 nature-skills 真源 | `skills/nature-citation`、`skills/nature-data`、`skills/nature-figure`、`skills/nature-paper2ppt`、`skills/nature-polishing`、`skills/nature-response` | 从上游 `skills/` 收编，按本工作台 bridge 规范同步到 Claude / Codex |
| 收编版本 | 上游 `main` 提交 `f9b2c8a17eea00ad524933a47bb5b0d33a20a870` | 2026-05-11 通过 GitHub ZIP 下载收编 |

## Kami GitHub 更新源

更新时间：2026-05-14

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/tw93/Kami` | 文档排版 skill，覆盖简历、一页纸、白皮书、信件、作品集、幻灯片、个股研报和更新日志 |
| 本地 Kami 真源 | `skills/kami/` | 从上游根目录收编，按本工作台 bridge 规范同步到 Claude / Codex |
| 收编版本 | 上游 `main` 提交 `3da9e303b7041500f383d942b9eab65805727b0f` | 2026-05-14 通过 GitHub 克隆收编；按上游 `scripts/package-skill.sh` 规则排除 `dist/`、商用中文字体 TTF 和示例插画 |

## baoyu-skills GitHub 更新源

更新时间：2026-05-15

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/JimLiu/baoyu-skills` | Baoyu 日常内容生产、图片生成、资料抓取、翻译和社媒发布 skill 集合 |
| 本地 baoyu 总入口 | `skills/baoyu/` | 新增的工具箱路由入口，按用户意图转交给具体 `baoyu-*` 子 skill |
| 本地 baoyu 子 skill 真源 | `skills/baoyu-*` | 从上游 `skills/baoyu-*` 收编，按本工作台 bridge 规范同步到 Claude / Codex |
| 收编版本 | 上游 `main` 提交 `bd5745f837e246c5ae55a64aa63fa7376f322bfb` | 2026-05-15 通过 GitHub 克隆收编；`baoyu-image-gen` 和 `baoyu-xhs-images` 保留为上游兼容入口，但总入口默认路由到推荐替代项 |

## bggg-skills GitHub 更新源

更新时间：2026-05-15

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/binggandata/bggg-skills` | BGGG 图片转可编辑 PPTX、图片转分层 PSD 和 skill 进化器集合 |
| 本地 bggg skill 真源 | `skills/bggg-creator-image2ppt`、`skills/bggg-creator-image2psd`、`skills/bggg-skill-taotie` | 从上游根目录 3 个 skill 收编，按本工作台 bridge 规范同步到 Claude / Codex |
| 收编版本 | 上游 `main` 提交 `ec844819e0a434150118b3dcd8baa293a579c147` | 2026-05-15 通过 GitHub 克隆收编 |

## GordenPPTSkill GitHub 更新源

更新时间：2026-05-29

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/GordenSun/GordenPPTSkill` | AI 友好的 PPTX 模板构建 skill，包含中文 PPT 模板、文本无损替换和 `python-pptx` 构建脚本；模板仅限个人学习和研究 |
| 本地 GordenPPTSkill 真源 | `skills/gorden-ppt-skill/` | 从上游根目录收编源码和模板资产；上游 `SKILL.md` 无 frontmatter，已保留为 `UPSTREAM_SKILL.md`，本地新增工作台入口 `SKILL.md` |
| 收编版本 | 上游 `main` 提交 `540663fba09780045a0faa0e875ef0ef554221af`，版本 `1.0.5` | 2026-05-29 通过 GitHub 克隆收编；代码为 MIT，`templates/` 下 PPTX 和预览图遵守上游 `NOTICE.md`，不可商用 |

## GordenSuperPPTSkills GitHub 更新源

更新时间：2026-06-11

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/GordenSun/GordenSuperPPTSkills` | Gorden Super PPT 技能包：先用 imagegen 生成图片型 PPT，再把图片 PPT 逆向还原成可编辑 PPTX |
| 本地 GordenSuperPPTSkills 真源 | `skills/GordenImagePPTGen/`、`skills/GordenImage2PPTX/`、`skills/GordenSuperPPTSkill/` | 从上游 3 个自包含 skill 目录收编；`GordenSuperPPTSkill` 依赖另外两个同级 skill |
| 本地 Python 依赖环境 | `.venv-gorden-super-ppt/` | 已安装 `python-pptx`、`Pillow`、`numpy`；运行该技能包自带 Python 脚本时优先用 `.venv-gorden-super-ppt/bin/python`，避免污染 Homebrew 管理的系统 Python |
| 收编版本 | 上游 `main` 提交 `8c05583dab8334182b71738e8dfbbec5c56a1951` | 2026-06-11 通过 GitHub 克隆收编；上游 README 声明可商用，但需标明 GitHub 出处或作者 `@Gorden Sun` |

## guizang-ppt-skill GitHub 更新源

更新时间：2026-05-30

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/op7418/guizang-ppt-skill` | 歸藏维护的横向翻页网页 PPT skill，生成单 HTML，包含电子杂志 × 电子墨水与瑞士国际主义两套模板 |
| 本地 guizang-ppt-skill 真源 | `skills/guizang-ppt-skill/` | 从上游根目录收编，保留 `assets/`、`references/`、`scripts/` 和原始 `SKILL.md`；按本工作台 bridge 规范同步到 Claude / Codex |
| 收编版本 | 上游 `main` 提交 `014c572454065e905477a7432ae331dfc0fe6070` | 2026-05-30 通过 GitHub 克隆收编；许可证为 AGPL-3.0 |

## yichen-skills GitHub 更新源

更新时间：2026-08-27

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/mcncarl/yichen-skills` | 面向内容创作、跨平台研究、收藏与内容归档、ASR、微信／企微本地数据、X 草稿和切片等工作流的 Skill 集合 |
| 锁定版本 | 上游提交 `259c3f322d939fb2d7aa10b5d79652e18b3b6034` | 2026-08-27 从固定提交安装；以后更新必须重新锁定提交、检查许可和静态审计，不跟随浮动 `main` |
| 本地 Skill 真源（研究与归档） | `skills/yichen-web-research/`、`skills/yichen-unified-search/`、`skills/yichen-content-archive/`、`skills/yichen-bookmarks-export/`、`skills/yichen-social-bookmarks-exporter/`、`skills/yichen-chatgpt-web-research/` | `yichen-social-bookmarks-exporter` 是旧名兼容入口；其余为当前维护实现或路由器 |
| 本地 Skill 真源（音视频与发布） | `skills/yichen-asr/`、`skills/yichen-volc-asr/`、`skills/yichen-video-content/`、`skills/yichen-jianying-editor/`、`skills/x-article-draft-uploader/`、`skills/yichen-x-slicer/` | 上游目录 `yichen-x-article-draft-uploader` 的 frontmatter 名为 `x-article-draft-uploader`，本地按规范名落盘 |
| 本地 Skill 真源（微信与企微） | `skills/yichen-mac-wechat-dual-open/`、`skills/yichen-wechat-local-vault/`、`skills/yichen-wechat-mp-batch-exporter/`、`skills/yichen-wechat-windows-reader/`、`skills/yichen-wecom-local-vault/`、`skills/yichen-wecom-operations/` | 涉及客户端、密钥、数据库、账号或外部云资源的动作仍必须遵守当轮授权边界 |
| 本地 Skill 真源（其他） | `skills/yichen-agent-memory/`、`skills/yichen-summary/`、`skills/yichen-grok-consult/` | `yichen-grok-consult` 同时通过 Codex 插件 `0.1.1` 安装，完整能力依赖其 MCP 和本机 Grok CLI |
| 许可与第三方声明 | `licenses/yichen-skills/LICENSE`、`licenses/yichen-skills/THIRD_PARTY_NOTICES.md`、`licenses/yichen-skills/licenses/` | 整个集合仅限个人学习、研究和非商业个人工作流；客户交付、付费产品／服务、公司内部部署、营收业务和公开再打包须先取得作者书面授权 |
| 安全执行边界 | `skills/yichen-wechat-local-vault/`、`skills/yichen-volc-asr/` | 安装不等于授权执行；前者涉及 Frida、微信副本和密钥材料，后者涉及媒体外传与 TOS 路径，使用前必须单独复核实现并取得精确确认 |
| 旧版兼容真源 | `skills/wechat-mp-batch-exporter/` | 2026-07-10 从旧提交 `694a0ea52d5e6dc976a1f4452f041cce477b8da3` 安装的无前缀入口；当前保留以兼容历史调用，不覆盖、不删除，新任务优先使用 `yichen-wechat-mp-batch-exporter` |

## 模板标签化尝试 skill

更新时间：2026-08-13

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 模板标签化尝试 skill 真源 | `skills/模板标签化尝试/` | 根据单页文案、信息结构和页面任务，从已标签化的 PPT 模板库中推荐候选模板页；只负责找版式，不默认生成最终 PPTX |
| 本地 PPT 资源包原件 | `/Users/fangyuan/Desktop/ppt/ppt/` | 用户本地资源包；索引只读引用原件，调用和制作时禁止覆盖该目录 |
| 本地 PPT 资源包总索引 | `outputs/模板标签化尝试/ppt-resource-pack/catalog.json` | 当前纳入 1,218 份有效演示文稿、23,700 页；包含稳定文件/页面 ID、原路径、SHA-256、重复关系、主题字体/颜色、页面文本与结构、用途标签和预览映射 |
| 本地 PPT 资源包人工清单 | `outputs/模板标签化尝试/ppt-resource-pack/模板资源包索引.md`、`outputs/模板标签化尝试/ppt-resource-pack/index.html` | Markdown 总览和可搜索静态画廊；文件首屏预览只用于检索筛选，具体候选页仍须在 PowerPoint/WPS 原生查看 |
| 本地 PPT 资源包建库工具 | `tools/ppt-template-catalog/` | 增量解析 OOXML/旧版 PPT 占位及图表类型、系列数、系列名和分类轴标签，生成 Quick Look 首屏预览与人类可浏览清单，并可用 LibreOffice + Poppler（大型文稿含临时逻辑单页 fallback）按需渲染候选具体页；`catalog.json` 是检索真源 |
| 模板库注册表 | `skills/模板标签化尝试/assets/indexes/library-registry.json` | `ppt-resource-pack` 指向本地资源包总索引；`business-section` 指向原有 292 页内置库 |
| 首个内置模板索引 | `skills/模板标签化尝试/assets/indexes/business-section.layout-index.json` | 来自 `商业板块.pptx` 的 292 页正式模板页级标签库，字段包括 `layout_family`、`content_pattern`、`text_capacity`、`best_for`、`rewrite_hint` 等 |
| 首个模板原件 | `/Users/fangyuan/Downloads/商业板块.pptx` | 健康检查时未在 Downloads 找到该原始 PPT；已生成的内置索引和预览产物仍可用，后续如需重建索引需重新提供原件 |
| 首个模板预览产物 | `outputs/模板标签化尝试/business-section/` | 保存全页 PNG、contact sheets、HTML gallery 和大 PDF；预览图较大，不放进 skill 源码 |
| 版式检索脚本 | `skills/模板标签化尝试/scripts/search-layout-index.mjs` | 按自然语言 query、库、集合、文件、资产类型或 `layout_family` 输出候选页、精确源文件和页码、预览路径、适配理由与文案压缩建议；默认跳过字节相同的重复副本 |

## scholar-paper-scraper skill

更新时间：2026-05-30

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 学者论文抓取 skill 真源 | `skills/scholar-paper-scraper/` | 根据学者姓名抓取 DBLP、OpenAlex 和可选个人主页 BibTeX / 全文链接，输出本地 CSV、JSON 和 Markdown 索引 |
| 学者论文抓取脚本 | `skills/scholar-paper-scraper/scripts/scrape_scholar_papers.py` | 支持 `--dblp-pid`、`--openalex-id`、`--official-url`、`--official-bib-url` 和 `--download-official-pdfs`；内置 `杨丽坤/杨立昆/Yann LeCun` 映射 |
| 默认输出目录 | `outputs/scholar-paper-scraper/` | 保存每位学者的 `README.md`、`dblp_publications.csv`、`openalex_works.csv`、`official_fulltext_links.csv` 和合并索引 |

## gstack GitHub 更新源

更新时间：2026-05-29

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/garrytan/gstack` | Garry Tan 的 AI 工程工作流 skill bundle，包含产品 office hours、CEO / Eng / Design / DevEx review、QA、浏览器测试、发布、复盘、安全审查等一组 `gstack-*` skills |
| 本地 gstack 运行根 | `skills/gstack/` | 从上游生成的 Codex host 版本收编；保留 `bin/`、`browse/`、`design/`、`make-pdf/`、`review/`、`qa/` 等运行资产；同步脚本按 portable skill 完整复制到运行目录 |
| 本地 gstack 子 skill 真源 | `skills/gstack-*` | 从上游 `.agents/skills/gstack-*` 生成物收编，按本工作台 bridge 规范同步到 Claude / Codex；本地目录名与 frontmatter `name` 已统一为 `gstack-*` |
| gstack 升级入口去重 | `skills/gstack-upgrade/SKILL.md` | 唯一对外调用入口；`skills/gstack/gstack-upgrade/SKILL.md` 是根 Skill 升级检查要读取的内联流程，不能移走。本机 `~/.codex/config.toml` 按 `~/.agents/skills/gstack/gstack-upgrade/SKILL.md` 的精确路径禁用该嵌套入口；修改配置后需重启 Codex 核验菜单 |
| 收编版本 | 上游 `main` 提交 `ce5fbfa99ffb82fe445cae23a398a130dd643952`，版本 `1.52.0.0` | 2026-05-29 通过 GitHub 克隆收编；许可证 MIT；Codex 版文档用 `bun@1.3.10` 临时生成，本机未全局安装 Bun；大型编译二进制由 `.gitignore` 排除 |

## nuwa-skill GitHub 更新源

更新时间：2026-05-22

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/alchaincyf/nuwa-skill` | 女娲 skill，用于调研并蒸馏人物 / 主题的思维方式，生成可运行的人物 perspective skill |
| 本地 nuwa skill 真源 | `skills/huashu-nuwa/` | 从上游根目录收编；上游 `SKILL.md` 的 `name` 为 `huashu-nuwa`，所以本地目录按 frontmatter 命名 |
| 收编版本 | 上游 `main` 提交 `ea4b9abfe0e60e5051ed946c70e51434402d3545` | 2026-05-22 通过 GitHub 克隆收编；上游 `examples/` 内的人物示例 skill 作为源码示例保留，不作为本次独立运行入口 |

## VoxCPM GitHub 更新源

更新时间：2026-05-29

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/OpenBMB/VoxCPM` | OpenBMB 多语言 TTS、音色设计、声音克隆、Web Demo 和微调项目；上游不是原生 Codex / Claude skill |
| 本地 VoxCPM skill 真源 | `skills/voxcpm/` | 从上游根目录收编源码快照，并新增本工作台 `SKILL.md` wrapper；按 bridge 规范同步到 Claude / Codex |
| 收编版本 | 上游 `main` 提交 `f3b65758c626b8bdeee51a42eacefbc8dbcd2dcf`，最新 release `2.0.3` | 2026-05-29 通过 GitHub 克隆收编；运行 VoxCPM 依赖 Python `>=3.10,<3.13`、PyTorch `>=2.5.0`，推荐 CUDA `>=12.0` |

## ppt-master GitHub 更新源

更新时间：2026-05-17

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/hugohe3/ppt-master` | AI 驱动的多格式 SVG 内容生成和 PPTX 导出 skill |
| 本地 ppt-master 真源 | `skills/ppt-master/` | 从上游 `skills/ppt-master` 收编，包含 `SKILL.md`、`scripts/`、`references/`、`templates/` 和 `workflows/` |
| 收编版本 | 上游 `main` 提交 `2bb651c8dcd4e721377924ae38a524551651890c` | 2026-05-17 通过 Git sparse checkout 收编子目录；运行时按本工作台 bridge 规范同步到 Claude / Codex |

## web-experience-cloner GitHub 更新源

更新时间：2026-07-16

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/Kris77z/web-experience-cloner` | 复杂 Web 体验的分类、证据取证、运行时观察、资源闭环与独立重写方法；上游 MIT |
| 本地 skill 真源 | `skills/web-experience-cloner/` | 固定 commit 收编的安全裁剪版；按本工作台 bridge 规范同步到 Claude / Codex |
| 收编版本 | 上游 commit `f8feb65c1b7f4557c831d89a87a76a594135a29e` | 2026-07-16 完成逐文件静态审计；不跟随浮动 `main` |
| 安全审计 | `skills/web-experience-cloner/SECURITY_AUDIT.md` | 默认禁用上游 `recon.sh`／`mirror-assets.sh`，禁止自动 `npx @latest`、MCP 全局改写、登录态捕获和原站专有 bundle 复用 |

当前默认只使用 `CLASSIFY → ATTRIBUTE → LOCK → TRACE → VERIFY`、截图对比与 L4 独立重写；
第三方网页内容一律视为不可信数据。再次更新前必须重新锁定 commit 并逐文件审计。

## dbskill GitHub 更新源

更新时间：2026-09-29

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/dontbesilent2025/dbskill` | dontbesilent 商业诊断 Agent Skills，当前收编版本为 `VERSION` 2.18.45，上游提交 `a0e6fa356c58eca1a6e804c319ea7aac3db4a9af` |
| 本地 dbskill 真源 | `skills/dbs/` 与官方同名的 `skills/dbs-*/` | 34 个官方入口（33 个业务 Skill 与 1 个更新器）从上游 `skills/` 收编，按本工作台 bridge 规范同步；本地 `dbs3x3内容影响力` 不属于官方更新范围 |
| 新增目标清晰化 skill | `skills/dbs-goal/` | v2.8.0 新增，用于把模糊目标审计成可检查交付物 |
| 新增好问题生成器 skill | `skills/dbs-good-question/` | v2.9.1 新增，用于把模糊问题改写成 Agent 可推理、可验证的问题说明书 |
| 新增交互式学习 skill | `skills/dbs-learning/` | v2.9.0 新增，用于根据上一篇学习反馈生成下一篇连续学习文章 |
| 新增个人决策系统 skill | `skills/dbs-decision/` | v2.12.0 新增，用于把长期跟踪领域做成本地知识工程和决策回填系统 |
| 新增内容结构化系统 skill | `skills/dbs-content-system/` | v2.14.0 新增，用于把大量本地文稿、推文、选题、案例和课程稿搭成可持续生长的内容资产工程 |
| 新增传播心理解码 skill | `skills/dbs-spread/` | v2.14.3 新增，用 5 个经典传播学理论分析内容为什么引起共鸣 |
| 内容受众与价值评估 | `skills/dbs-content-value/` | 评估内容受众、流量和商业价值；v2.18.45 明确与共鸣诊断、传播解读和开头优化的边界 |
| 新增文稿共鸣诊断 skill | `skills/dbs-resonate/` | v2.14.3 新增，用传播心理学框架诊断文稿是否刺中受众核心 |
| 新增微信公众号 HTML 生成 skill | `skills/dbs-wechat-html/` | v2.15.1 新增，把 Markdown 转成可粘贴到微信公众号后台的 HTML，内置 15 种发布风格 |
| 多端 Skill 安装与同步 | `skills/dbs-install-skill/` | v2.18.26 由 `dbs-bridge` 更名，安装和同步本地 Skill 到多个 Agent；旧入口不再维护 |
| 单个 Skill 制作器 | `skills/dbs-skill-maker/` | 把反复出现的问题制作成可安装、可分级验证的单个 Skill；公开发布需要另行明确授权 |
| 理论溯源与案例重释 | `skills/dbs-theory-grounding/` | v2.18.40 新增，审查经验命题、匹配可信理论并给出适用边界 |
| 短视频素材提取 | `skills/dbs-video-extract/` | v2.18.34 新增，v2.18.35 补充小红书、视频号数据查询与单次 15 秒等待限制 |
| 新增文件夹知识库 skill | `skills/dbs-knowledge/` | v2.17.12 新增，把本地文件夹变成 Agent 可查找、收录、维护的知识库 |
| 新增短视频逻辑延续检查 skill | `skills/dbs-script-flow/` | v2.17 系列新增，用于检查逐字稿段落衔接、信息密度和口播流畅度 |
| 官方移除项 | `dbs-slowisfast`、`dbs-skill-cleaner` | 分别于 v2.18.32、v2.18.33 退出正式集合；当前不再生成运行入口 |
| 新增 dbskill 更新器 | `skills/dbs-update/` | v2.17 系列新增，用于在支持通用安装命令的环境中更新官方 dbskill |
| dbskill 方法论知识包 | `知识库/Skill知识包/` | 上游 skill 引用的深度方法论材料 |
| dbskill 原子库 | `知识库/原子库/` | 上游 4,176 条结构化知识原子，供 RAG 或人工检索 |
| dbskill 高频概念词典 | `知识库/高频概念词典.md` | `dbs-deconstruct` 等 skill 的术语校准资料 |

不归本项目维护：

- `~/.codex/skills/.system`: Codex system skills if present.
- `~/.codex/skills/codex-primary-runtime`: bundled runtime skills.
- `~/.claude/skills/chart-picker.backup-20260423-032707`: historical backup if present, not a live skill.

## 北冥 Skill 套件与跨平台迁移包

更新时间：2026-09-27

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 北冥 Skill 源码真源 | `skills/beiming-writing/` 及其余 9 个 `skills/beiming-*` 固定目录 | 1 个总控和 9 个分支；长期逻辑只在项目真源维护 |
| 可研财务优先流程契约 | `skills/beiming-writing/references/feasibility-finance-first-contract.md` | 用户 2026-09-27 确认财务测算第一步，再大纲、正文和交付质检；资料与参数研究归入财务内部 |
| 工业实体建设类可研标准模板 Profile | `skills/beiming-writing/references/feasibility-industrial-entity-template-profile-20261003.md` 与同名 `.json` | 用户 2026-10-03 指定南通 BZ1 为工业实体建设类格式锚点；只迁移结构、章节轻重、版式和 WPS 规则，不迁移项目事实、数字、图片或固定色值 |
| 全可研统一成稿模板 Profile | `skills/beiming-writing/references/feasibility-universal-reference-template-profile-20261003.md` 与同名 `.json` | 用户 2026-10-03 后续确认该模板应用于所有可研；统一13章成稿语法、叙述/表图关系、横竖页、色板登记和 WPS 放行；工业文件仅作为条件 overlay |
| 项目建议书 Skill | `skills/beiming-project-proposal/` | 用户 2026-10-03 指定警务站总站扩建项目建议书为标准模板；独立于可研，采用 8 章项目建议书结构和初步立项论证深度 |
| 项目建议书标准模板 Profile | `skills/beiming-writing/references/project-proposal-template-profile-20261003.md` 与同名 `.json` | 记录项目建议书章节、表图、横竖页、字体和建议书/可研边界；不迁移警务站项目事实 |
| 财务前置工件与阶段验证 | `skills/beiming-finance-review/scripts/validate_feasibility_finance_first.py` | 核真实财务模型、原生缓存、独立复核、SHA 与阶段顺序；结构通过或记忆 note 不等于实际财务完成 |
| macOS 全量包生成器 | `tools/package-beiming-macos.sh` | 生成 macOS 安装、验证、回滚和卸载包 |
| Windows 全量包生成器 | `tools/package-beiming-windows.py` | 生成 Windows 10/11、PowerShell 5.1+ 的无管理员权限复制式安装包；剔除缓存和源电脑隐私路径 |
| Windows 包模板 | `tools/beiming-windows-package/` | 固定 10 项安装、SHA 验证、精确备份、回滚、漂移保护、回收站卸载和两级运行验证 |
| Windows 包测试 | `tools/test-package-beiming-windows.py` | 检查 ZIP/文件清单、中文路径、UTF-8 BOM、CRLF、隐私归一化、私有语料 fail-closed 和北冥 Python 回归 |

Windows 结构安装只证明 `CODEX_DISCOVERY_PASS`。完整运行还需目标 Windows 电脑通过 `verify.ps1 -FullRuntime`，实际验证受控 Python、`pypdf`、`reportlab`、`pdftoppm`、WPS `kwps.application`、中文路径 DOCX→PDF 和 408 项模式回归；macOS 上的语法解析和模拟测试不得冒充 Windows 实机 WPS 签发。

## 维护契约

- 在 `skills/<name>/` 修改源码。
- 在 `tools/skill-bridge-map.md` 中保持稳定命名。
- 用 `node tools/sync-claude-skills.js` 重新生成 Claude 桥接目录。
- 用 `node tools/sync-codex-skills.js` 清退 `~/.codex/skills/` 中的旧项目重复桥接；Codex 从 `~/.agents/skills/` 读取项目 skill。
- `可编辑PPTX生成` 是可导出自包含 skill，同步时完整复制源目录而不是只写薄 bridge。
- 不要把长期逻辑只放在宿主桥接目录里。

## 迁移状态

- 规则层：`AGENTS.md` 加薄兼容文件 `CLAUDE.md`。
- 执行规则层：`_系统/AI执行规则.md`。
- Skill 源码层：项目 `skills/`。
- 桥接映射：`tools/skill-bridge-map.md`。
- 同步脚本：`tools/sync-claude-skills.js` 和 `tools/sync-agent-skills.js`；`tools/sync-codex-skills.js` 是旧重复桥接清退入口。

## Claude Design Gallery 审美方法 skill

更新时间：2026-05-18

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| Claude Design 审美方法 skill 源码 | `skills/Claude Design审美工作流/` | 设计诊断、prompt 重写、变体矩阵、媒介建议和产物 skill 路由的长期入口 |
| Claude Design 审美方法开源仓库 | `https://github.com/Liuguanyi2125/claude-design-aesthetic-workflow-skill` | 2026-05-18 导出的独立公开仓库，包含 `SKILL.md`、`references/`、`README.md` 和 MIT License |
| Claude Design 审美研究手册 | `outputs/claude-design-gallery-aesthetic-manual-2026-04-27.md` | 从 9 个 Gallery 案例、7 个审美模块、prompt 框架和检查清单抽出的来源真源 |
| Claude Design 审美 reference | `skills/Claude Design审美工作流/references/` | 精简后的方法核心、案例卡和媒介 playbook；供 skill 按需读取 |

## dontbesilent 最终版知识库索引

更新时间：2026-04-28

本节记录最终版单一 `dontbesilent` 知识库。当前唯一主入口是 `知识库/dontbesilent.md`：以原 `don哥4.24` 的主干梳理为骨架，DBS 线下课 109 个原子知识点作为补丁补入，并在补丁页保留精准原文。

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 最终版稳定入口 | `知识库/dontbesilent.md` | Obsidian 中打开该页进入最终版单一知识库 |
| 最终版主题目录 | `主题/dontbesilent/` | 主干节点、DBS 原子补丁、问题库、来源索引和 Canvas |
| 最终版全量索引 | `主题/dontbesilent/全量知识点索引.md` | 38 个主干节点、109 个 DBS 原子补丁、20 个 DBS 问题节点 |
| DBS 线下课补丁索引 | `主题/dontbesilent/DBS线下课补丁索引.md` | DBS 线下课知识点作为补丁并入 don 哥主干的总入口 |
| DBS 原子补丁目录 | `主题/dontbesilent/DBS原子补丁/` | 109 个原子补丁，每篇保留 1-3 段精准原文 |
| 问题库 | `主题/dontbesilent/问题库.md` | don 哥观众问答入口和 DBS 20 个独立问题节点 |
| DBS 问题节点目录 | `主题/dontbesilent/问题/` | 20 个 DBS 独立问题节点，保留问题、回答、行动和原文片段 |
| 来源索引 | `主题/dontbesilent/来源索引.md` | 原始录音、转写、旧图谱和生成脚本位置 |
| 最终版 Canvas | `主题/dontbesilent/dontbesilent.canvas` | Obsidian Canvas 可视化入口 |
| 最终版 manifest | `outputs/dontbesilent_final_kb/final_manifest.json` | 机器可读的数量、补丁分配和生成状态 |
| 最终版生成脚本 | `scripts/build_dontbesilent_final_kb.cjs` | 从 don 哥图谱、DBS 原子节点、DBS 问题节点和交叉索引生成最终版单库 |
| 杭州线下课 PPT 本地副本 | `原始资料/dontbesilent杭州线下课PPT/dontbesilent 4月杭州线下课 PPT_方源.pptx` | 只保存在本地仓库，用于追溯 PPT 课件来源 |
| 杭州线下课 PPT 文字索引 | `原始资料/dontbesilent杭州线下课PPT/课件页码索引.md`、`课件全文.md`、`slides.json` | 从 PPTX 内部文字抽取，不调用 OCR 或外部服务 |
| 杭州线下课 PPT 截图证据 | `附件/dontbesilent杭州线下课PPT/slide-001.png` 到 `slide-393.png` | 393 张 PowerPoint 渲染后的本地 PNG 位图截图，不导出可编辑幻灯片元件、PDF、SVG 或 EMF |
| PPT 文字抽取脚本 | `scripts/extract_dontbesilent_ppt_assets.py` | 复制本地 PPT 并生成课件全文、页码索引和 slides.json |
| PPT 截图导出脚本 | `scripts/export_dontbesilent_ppt_pngs.py` | 通过 Microsoft PowerPoint 渲染导出 PNG 截图，并校验没有可复原版式产物 |

## dontbesilent don哥4.24 来源资料索引

更新时间：2026-04-27

本节记录最终版 `dontbesilent` 的 don 哥来源资料。旧可见图谱已经移出 Obsidian 主目录，不再作为入口；主入口以 `知识库/dontbesilent.md` 为准。

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| don哥4.24 旧项目页归档 | `.trash/2026-04-28_don哥4.24.md` | 旧项目页快照，不作为入口 |
| don哥4.24 旧 Canvas 归档 | `.trash/2026-04-28_don哥4.24.canvas` | 旧 Canvas 快照，不作为入口 |
| don哥4.24 旧主题节点归档 | `.trash/2026-04-28_don哥4.24/` | 旧主题节点快照；最终版节点已复制到 `主题/dontbesilent/` |
| don哥4.24 旧项目页完整备份 | `.trash/2026-04-28_don哥4.24旧项目页.md` | 清理旧入口前备份的完整旧项目页 |
| don哥4.24 知识点原文补强脚本 | `scripts/enrich-don424-original-quotes.cjs` | 为每个主题知识点匹配并写入清理后的讲者原文段落，4.25 上午小年录音单独标注为小年原文 |
| don哥4.24 知识点原文匹配报告 | `outputs/don424_quote_enrichment/quote_matches.md` | 37 个知识点的原文来源、关键词和匹配分数报告 |
| don哥4.24 问答清单归档 | `.trash/2026-04-28_don哥4.24/观众提问与don哥回复清单.md` | 旧观众提问、don哥回复和可执行结论的合并清单；最终入口见 `主题/dontbesilent/问题库.md` |
| 音频来源索引 | `原始资料/don哥4.24/音频转写索引.md` | 15 个音频转写与汇总产物入口 |
| AI 课提示词资料 | `原始资料/don哥4.24/AI课提示词与Skill资料.md` | Prompt、Skill、项目规则和文件结构方法 |
| don哥 Skill prompt 源码 | `skills/` 中的中文命名 skill 目录 | 从 AI 课提示词资料导入的 Codex/Claude skill 源码；每个 prompt 一个 skill，完整原文保存在各自 `references/original-prompt.md` |
| don哥 Skill 导入脚本 | `scripts/import-don-feishu-skills.cjs` | 从 AI 课提示词资料原始 JSON 切片生成中文命名 skill 并维护桥接映射 |
| ElevenLabs 转写权威目录 | `outputs/elevenlabs/transcripts/20260425-course-stt/` | 原始转写、课程笔记、行动清单、结构化总结 |
| 4.26 Agent 工作台音频索引 | `原始资料/don哥4.24/4.26-Agent工作台音频索引.md` | 4.26 新增录音的 Obsidian 来源入口 |
| 4.26 Claude Code 与 Agent 深度解析音频索引 | `原始资料/don哥4.24/4.26-ClaudeCode与Agent深度解析音频索引.md` | 4.26 新增 Agent 原理、终端权限、循环机制和人机分工音频来源入口 |
| 线上录播课 14 节索引 | `原始资料/don哥4.24/线上录播课14节索引.md` | dontbesilent 线上录播课作为 don哥4.24 AI/Agent 分支的来源入口 |
| 4.26 Agent 课 ElevenLabs 权威目录 | `outputs/elevenlabs/transcripts/20260426-ai-agent-course/` | 新增录音的切片转写、完整转写、课程笔记、问答清单和行动清单 |
| 4.26 Claude Code 与 Agent 深度解析 ElevenLabs 权威目录 | `outputs/elevenlabs/transcripts/20260426-claude-code-agent-deep-dive/` | 新增录音的切片转写、完整转写、课程笔记、问答清单、行动清单和结构化总结 |

## dbs线下课4.24-4.26 ElevenLabs 转写索引

更新时间：2026-04-28

本节记录桌面 `dbs终极录音整理/` 中 3 段完整录音通过 ElevenLabs `scribe_v2` 转写后的权威位置。该组资料当前已经作为补丁并入最终版 `dontbesilent`，旧 DBS 可见图谱已经移出 Obsidian 主目录，只作为归档快照。

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 旧项目状态页归档 | `.trash/2026-04-28_dbs线下课4.24-4.26入库项目.md` | 旧项目页快照，不作为入口 |
| 旧稳定知识库导航归档 | `.trash/2026-04-28_dbs线下课4.24-4.26.md` | 旧 DBS 入口快照，不作为入口 |
| 旧主题知识库归档 | `.trash/2026-04-28_dbs线下课4.24-4.26/` | 旧 DBS 原子节点、问题节点、行动清单、交叉索引和图谱快照 |
| 原始转写来源索引 | `原始资料/dbs线下课4.24-4.26/音频转写索引.md` | 原始 MP3 路径、逐日转写和处理说明 |
| ElevenLabs 转写权威目录 | `outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/` | 75 个切片 JSON、完整合并转写、逐日转写、可读稿和状态页 |
| 转写 manifest | `outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/manifest.json` | 机器可读的输入、切片、转写 ID、文本量和状态 |
| 完整合并转写 | `outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/FULL_TRANSCRIPT.txt` | 三天全文合并纯文本 |
| 带时间戳可读转写 | `outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/READABLE_TRANSCRIPT.md` | 三天带时间戳和切片内说话人标签的可读稿 |
| 课程笔记 | `outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/COURSE_NOTES.md` | 当前转写统计、产物入口、使用规则和深整理入口 |
| 知识网络关系数据 | `outputs/dbs_offline_course_knowledge_network/knowledge_graph.json` | 机器可读的分区、原子知识点、问题节点、交叉索引和关系数据 |
| 转写脚本 | `scripts/elevenlabs_audio_course_to_obsidian.py` | 可续跑的长录音切片转写脚本 |
| 原子知识网络生成脚本 | `scripts/build_dbs_offline_course_atomic_network.cjs` | 从原子概念表、问题表和转写目录生成知识点、问题节点、索引、交叉索引、Canvas 和 JSON |
| 旧版首轮知识网络脚本 | `scripts/build_dbs_offline_course_knowledge_network.cjs` | 首轮 30 节点脚本，仅作历史参考；当前知识组织以原子知识网络生成脚本为准 |

## dbs612-614 得到大脑录音笔记知识库索引

更新时间：2026-06-20

本节记录 `得到大脑` 中 `dbs6.12` 到 `dbs6.14` 10 条录音笔记的 ElevenLabs 转写和独立 Obsidian 知识库。该组资料已经先生成独立 vault，并作为查漏补缺层并入最终版 `dontbesilent` 单库。

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 独立 Obsidian vault | `outputs/dbs612-614-obsidian-vault/dbs612-614/` | 可直接用 Obsidian 打开的独立知识库 |
| 独立 vault zip | `outputs/dbs612-614-obsidian-vault/dbs612-614-obsidian-vault.zip` | 可搬运的压缩包，已通过 `unzip -tq` 校验 |
| vault 入口 | `outputs/dbs612-614-obsidian-vault/dbs612-614/入口.md` | 打开独立 vault 后从该页进入 |
| 稳定入口 | `outputs/dbs612-614-obsidian-vault/dbs612-614/知识库/dbs612-614.md` | 课程主线、规模和阅读路径 |
| 主题目录 | `outputs/dbs612-614-obsidian-vault/dbs612-614/主题/dbs612-614/` | 课程结构、知识点、问题库、来源索引和 Canvas |
| 最终库查漏补缺索引 | `主题/dontbesilent/DBS612-614查漏补缺索引.md` | 6.12-6.14 新录音补入 dontbesilent 主干的总入口 |
| 最终库查漏补缺目录 | `主题/dontbesilent/DBS612-614查漏补缺/` | 58 个新录音原子知识点，按主干节点补入 |
| 最终库新增问题节点 | `主题/dontbesilent/问题/DBS612-Q-*.md` | 19 个 6.12-6.14 新录音问题节点 |
| 原子知识点目录 | `outputs/dbs612-614-obsidian-vault/dbs612-614/主题/dbs612-614/知识点/` | 58 个原子知识点，每篇带来源证据和可读转写链接 |
| 问题节点目录 | `outputs/dbs612-614-obsidian-vault/dbs612-614/主题/dbs612-614/问题/` | 19 个问题节点，按问题、回答、行动和关联知识点组织 |
| 得到大脑课程总结 | `outputs/dbs612-614-obsidian-vault/dbs612-614/原始资料/得到大脑课程总结/` | 10 条课程总结的便携 Markdown 版本 |
| ElevenLabs 转写权威目录 | `outputs/elevenlabs/transcripts/dbs612-614-20260620/` | 主库内的原始转写产物目录 |
| vault 内转写副本 | `outputs/dbs612-614-obsidian-vault/dbs612-614/outputs/elevenlabs/transcripts/dbs612-614-20260620/` | 独立 vault 内的可读稿、分段稿、全文和便携 manifest |
| 知识网络关系数据 | `outputs/dbs612-614-obsidian-vault/knowledge_graph.json` | 机器可读的课程、分区、知识点和问题节点关系数据 |
| 生成脚本 | `scripts/build_dbs612_614_obsidian_vault.cjs` | 从得到大脑 SQLite 与 ElevenLabs 转写目录生成独立 vault |
| 并入最终库脚本 | `scripts/integrate_dbs612_614_into_dontbesilent.cjs` | 将独立 vault 的原子知识点和问题节点作为查漏补缺层补入 `主题/dontbesilent/` |
| 4.24 参考脚本 | `scripts/build_dbs_offline_course_atomic_network.cjs`、`scripts/export_dontbesilent_obsidian_vault.cjs` | 本次结构参考来源，不应直接重跑到 6.12 资料上 |

## 徐开源小宇宙独立知识库索引

更新时间：2026-10-31

本节记录小宇宙播客 `dontbesilent 聊赚钱` 的公开 RSS 抽取、音频下载、ElevenLabs `scribe_v2` 说话人分离转写和独立 Obsidian 知识库。该知识库是单独 vault，不并入最终版 `dontbesilent` 主库。

2026-10-31 通过公开 RSS 核对 75 个 episode ID；原有 72 集均保留，新增 3 集音频已下载并完成 ElevenLabs `scribe_v2` 说话人分离转写。增量批次和旧基线备份见 `outputs/xukaiyuan-xiaoyuzhou/rss-update-20261031-Vm9JEx/`。

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 独立 Obsidian vault | `outputs/徐开源小宇宙/` | 可直接用 Obsidian 打开的独立知识库 |
| vault 入口 | `outputs/徐开源小宇宙/入口.md` | 打开独立 vault 后从该页进入 |
| 稳定入口 | `outputs/徐开源小宇宙/知识库/徐开源小宇宙.md` | 节目范围、阅读路径和转写说明 |
| 单集索引 | `outputs/徐开源小宇宙/主题/徐开源小宇宙/单集索引.md` | 75 集播客单集的标题、日期、时长和转写状态；新增编号 73–75，原 1–72 保持不变 |
| 转写状态 | `outputs/徐开源小宇宙/主题/徐开源小宇宙/转写状态.md` | 75 集均完成 ElevenLabs 转写；记录每集切片和输出目录 |
| 播客单集目录 | `outputs/徐开源小宇宙/播客单集/` | 每集一篇 Markdown，带 RSS 元信息和转写链接 |
| RSS manifest | `outputs/xukaiyuan-xiaoyuzhou/source/podcast_manifest.json` | 2026-10-31 已更新为 75 集公开 RSS 元数据；本次 3 集增量、RSS 快照和旧基线备份见 `outputs/xukaiyuan-xiaoyuzhou/rss-update-20261031-Vm9JEx/` |
| 音频缓存 | `outputs/xukaiyuan-xiaoyuzhou/audio/` | 2026-10-31 的 73–75 集在此提供旧流程兼容路径，并链接到增量归档 `outputs/xukaiyuan-xiaoyuzhou/rss-update-20261031-Vm9JEx/xiaoyuzhou/`；不复制进独立 vault |
| ElevenLabs 转写权威目录 | `outputs/elevenlabs/transcripts/xukaiyuan-xiaoyuzhou-20260620/` | 主库内的原始转写产物目录 |
| vault 内 ElevenLabs 转写副本 | `outputs/徐开源小宇宙/outputs/elevenlabs/transcripts/xukaiyuan-xiaoyuzhou-20260620/` | 独立 vault 内的可读稿、分段稿、全文和 manifest 副本 |
| 生成脚本 | `scripts/xukaiyuan_xiaoyuzhou_to_obsidian.py` | RSS 抽取、音频下载、ElevenLabs 转写和 ElevenLabs-only vault 生成脚本 |
| 转写底层脚本 | `scripts/elevenlabs_audio_course_to_obsidian.py` | 可续跑的长录音切片转写脚本 |

## 徐开源小宇宙内容结构化系统索引

更新时间：2026-06-28

本节记录基于《徐开源小宇宙》72 集 ElevenLabs 转写建立的 `dbs-content-system` 样本工程。它不是原始转写 vault，也不宣称 72 集全量语义结构化完成；当前目标是保留 72 集原始副本、跑通来源登记、校正单元、主题地图、装配稿、关系和去重索引，让后续写稿与选题能持续调用素材。

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 内容结构化系统根目录 | `outputs/徐开源小宇宙内容结构化系统/` | `dbs-content-system` 工程，可作为 Obsidian 子 vault 或生成产物目录浏览 |
| Obsidian 可见系统目录 | `主题/徐开源小宇宙/内容结构化系统/` | 指向 `outputs/徐开源小宇宙内容结构化系统/` 的符号链接，用于绕过主库对 `outputs/` 的隐藏配置 |
| 工程入口 | `outputs/徐开源小宇宙内容结构化系统/README.md` | 当前系统说明和脚本入口 |
| 当前状态 | `outputs/徐开源小宇宙内容结构化系统/03-处理状态/处理状态总览.md` | 当前范围、已完成、未完成和下一步 |
| 字段与关系审计 | `outputs/徐开源小宇宙内容结构化系统/03-处理状态/字段与关系审计.md` | 1713 个内容单元字段、关系类型、关系目标和来源 ID 校验结果 |
| 72 集素材调用索引 | `outputs/徐开源小宇宙内容结构化系统/00-规则与索引/72集素材调用索引.md` | 按主题和集数调用 72 集原始转写 |
| 72 集素材总表 | `outputs/徐开源小宇宙内容结构化系统/03-处理状态/72集素材总表.csv` | 每集来源 ID、标题、时长、字符数、主题和路径 |
| 来源注册表 | `outputs/徐开源小宇宙内容结构化系统/03-处理状态/来源注册表.csv` | 72 个 `SRC-POD-###` 来源 ID，与播客集数一一对应 |
| 原始转写副本 | `outputs/徐开源小宇宙内容结构化系统/01-原始素材区/完整副本/小宇宙转写/` | 从 ElevenLabs `days/` 复制的 72 个 `READABLE_TRANSCRIPT.md`，不含音频和 chunk JSON |
| 内容单元库 | `outputs/徐开源小宇宙内容结构化系统/02-内容单元库/` | 当前 1713 个校正样本单元，覆盖 `QST / CON / OPI / CAS / SOL` |
| 主题地图 | `outputs/徐开源小宇宙内容结构化系统/05-主题地图/` | 当前 167 张主题地图，最新主题补强为 `SRC-POD-062` 的 `成长型人设与执行阻力产品错配`；全量主题以该目录和 `05-主题地图/徐开源小宇宙72集素材主题地图.md` 为准 |
| 选题装配 | `outputs/徐开源小宇宙内容结构化系统/06-选题装配/` | 当前 174 份装配稿，最新新增 `2026-06-28_粉丝喜欢你不代表想做你的生意_装配稿.md`；全量装配稿以该目录为准 |
| 关系与去重索引 | `outputs/徐开源小宇宙内容结构化系统/03-处理状态/关系总览.md`、`outputs/徐开源小宇宙内容结构化系统/03-处理状态/去重与冲突总览.md` | 关系目标缺失数和去重候选状态；当前去重候选 4725 条 |

## AI 工具课 14 节 ElevenLabs 转写 PDF 索引

更新时间：2026-04-26

本节记录桌面 14 节 AI 工具课视频通过 ElevenLabs `scribe_v2` 转写并生成截图 PDF 的权威位置。

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 可见课程入口 | `课程PDF/AI工具课14节/索引.md` | Obsidian 中打开此页查看 14 个 PDF 链接 |
| don哥4.24 来源索引 | `原始资料/don哥4.24/线上录播课14节索引.md` | 把 14 节线上录播课映射到 don哥4.24 主题图谱 |
| 转写 PDF 权威目录 | `outputs/elevenlabs/video-course-pdf-20260426/pdfs/` | 每节课一个 PDF，截图和分段转写交错排版 |
| 原始转写 JSON | `outputs/elevenlabs/video-course-pdf-20260426/transcripts/*.json` | ElevenLabs 原始响应，含词级时间戳 |
| 纯文本转写 | `outputs/elevenlabs/video-course-pdf-20260426/transcripts/*.txt` | 每节课完整转写文本 |
| 分段 Markdown | `outputs/elevenlabs/video-course-pdf-20260426/transcripts/*.segmented.md` | 按 PDF 分段切开的转写文本 |
| 处理状态 | `outputs/elevenlabs/video-course-pdf-20260426/STATUS.md` | 人可读总览，记录 14 个 PDF 均已完成 |
| 机器状态表 | `outputs/elevenlabs/video-course-pdf-20260426/conversion_status.csv` | 供脚本读取的页数、分段数和路径状态 |
| 批处理脚本 | `scripts/elevenlabs_video_to_pdf.py` | 可续跑的抽音频、ElevenLabs 转写、PDF 生成脚本 |

## AI 生视频学习资料索引

更新时间：2026-04-30

本节记录“AI 生视频”学习主题的权威入口。主题页以系统理解、实战工作流、本地课程 / 转写和联网核验的工具格局为主；抖音账号抓取结果和 `MyElc` 系统课都是来源之一，不是唯一入口。

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 独立 Obsidian 知识库 | `outputs/ai做视频/` | 可直接用 Obsidian 打开的《ai做视频》vault，整合核心知识、工作流、提示词、工具模型、前沿知识点、案例拆解、来源和练习 |
| 主题入口 | `主题/AI生视频.md` | AI 生视频原理、工具格局、提示词控制、工作流、诊断和学习路线 |
| 剧情短视频课程转写 | `outputs/elevenlabs/video-course-pdf-20260426/transcripts/05-第五节：AI 剧情短视频制作.segmented.md` | 本地 AI 工具课第 5 节，包含剧情短视频从脚本到剪辑的流程 |
| 数字人课程转写 | `outputs/elevenlabs/video-course-pdf-20260426/transcripts/10-第十节：数字人.segmented.md` | 本地 AI 工具课第 10 节，包含数字人、视频替换、配音和翻译链路 |
| 抖音作品整合 | `outputs/douyin-video-pipeline/dashi-ai-video-79099027493-20260430/AI视频作品整合.md` | 抖音号 `79099027493` 的 9 条 AI 视频强相关作品转写和方法库 |
| 抖音批处理索引 | `outputs/douyin-video-pipeline/dashi-ai-video-79099027493-20260430/batch-index.md` | 每条公开视频的抓取状态、转写和总结入口 |
| 抖音候选清单 | `outputs/douyin-video-pipeline/dashi-ai-video-79099027493-20260430/candidate-list.json` | 已清理排除项后的强相关候选列表 |
| MyElc 同合集索引 | `outputs/douyin-video-pipeline/myelc-same-collection-20260429/batch-index.md` | 其中 5 条 AI 视频系统课纳入主知识体系，偏 Agent / AI Coding 的条目不纳入 AI 生视频主线 |
| 前沿论文索引 | `outputs/ai-video-papers-20260430/paper-index.md` | 2026-04-30 抓取筛选的 AI 生视频硬核技术论文，已补入 Anuttacon / LPM 1.0 |
| 前沿论文综述 | `outputs/ai-video-papers-20260430/frontier-review.md` | 按基础大模型、文生视频、图生视频、音画同步、视频编辑、长视频和数字人分类的阅读综述 |
| 前沿论文元数据 | `outputs/ai-video-papers-20260430/papers.json` | 机器可读论文元数据、摘要、主题标签和 arXiv 链接 |
| 前沿论文 PDF | `outputs/ai-video-papers-20260430/pdfs/` | 已完整下载的论文 PDF；未完整下载的条目保留 arXiv PDF 链接 |
| 前沿论文 PDF 文本片段 | `outputs/ai-video-papers-20260430/pdf-text-snippets/` | 每篇 PDF 前 8 页抽取文本，用于《ai做视频》论文原子知识网络的关键词匹配 |
| 《ai做视频》前沿知识点 | `outputs/ai做视频/05-前沿知识点/知识点/` | 从后台技术资料消化出的 37 个可直接阅读的概念节点，不在正文标注论文 |
| 《ai做视频》前沿知识索引 | `outputs/ai做视频/05-前沿知识点/知识点索引.md` | 前沿知识点的 Obsidian 入口 |
| 《ai做视频》前沿知识 Canvas | `outputs/ai做视频/05-前沿知识点/知识网络.canvas` | 前沿知识点的 Obsidian Canvas |
| 《ai做视频》后台技术关系 | `outputs/ai做视频/07-来源与排除/论文来源/论文概念关系.json` | 机器可读的后台技术来源、知识点和关系边；不作为主阅读入口 |
| 非论文线索记录 | `outputs/ai-video-papers-20260430/non-paper-watchlist.md` | LiblibAI / LibTV / Star-3 Alpha 等产品线索，不进入硬核论文清单，除非后续出现公开论文或技术报告 |
| 《ai做视频》生成脚本 | `scripts/build_ai_video_obsidian_vault.py` | 从现有主题页、抖音 / MyElc 摘要、论文元数据和来源索引生成独立 Obsidian vault |
| 《ai做视频》前沿知识网络脚本 | `scripts/build_ai_video_paper_atomic_network.py` | 抽取 PDF 文本片段，生成前沿知识点、后台关系 JSON 和 Canvas；主知识点页不显示论文标注 |
| 前沿论文抓取脚本 | `scripts/crawl_ai_video_papers.py` | 可续跑的 arXiv 公开 API 抓取、筛选、索引生成和 PDF 下载脚本 |

## 罗耀 S89 版式设计原理 ElevenLabs 转写 PDF 索引

更新时间：2026-04-27

本节记录百度网盘 `S89 罗耀2025「系列课」版式设计原理 #系列1（已完结）` 的 45 个视频，通过 ElevenLabs `scribe_v2` 转写并生成截图 PDF 的权威位置。

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| Obsidian 可见入口 | `课程PDF/罗耀S89版式设计原理/索引.md` | 人类阅读入口，含完整版 PDF、单节 PDF 和转写文本链接 |
| 转写 PDF 权威目录 | `outputs/elevenlabs/luoyao-s89-video-pdf-20260427/` | 45 个单节 PDF、合并完整版 PDF、转写文本和处理状态 |
| 完整版 PDF | `outputs/elevenlabs/luoyao-s89-video-pdf-20260427/罗耀S89版式设计原理-完整版.pdf` | 由 45 个单节 PDF 按课程顺序合并 |
| 单节 PDF | `outputs/elevenlabs/luoyao-s89-video-pdf-20260427/pdfs/*.pdf` | 每节课一个 PDF，截图和分段转写交错排版 |
| 原始 ElevenLabs 转写 JSON | `outputs/elevenlabs/luoyao-s89-video-pdf-20260427/transcripts/*.json` | ElevenLabs 原始响应，含词级时间戳 |
| 纯文本和分段转写 | `outputs/elevenlabs/luoyao-s89-video-pdf-20260427/transcripts/*.txt`、`*.segmented.md` | 可读文本和按 PDF 分段的 Markdown |
| 处理状态 | `outputs/elevenlabs/luoyao-s89-video-pdf-20260427/STATUS.md` | 人可读总览，记录 45 个视频均已完成 |
| 机器 manifest | `outputs/elevenlabs/luoyao-s89-video-pdf-20260427/manifest.json` | 供脚本读取的每节课状态、页数和路径 |
| 输入视频清单 | `outputs/elevenlabs/luoyao-s89-video-pdf-20260427/input_videos.txt` | 本地缓存视频路径列表 |
| 输入视频缓存 | `outputs/baidu-netdisk-cache/luoyao-s89/` | 从百度网盘只读下载的 45 个 mp4 缓存 |
| 批处理脚本 | `scripts/elevenlabs_video_to_pdf.py` | 抽音频、ElevenLabs 转写、截图、单节 PDF 生成 |

## 罗耀 S89 版式设计原理知识网络索引

更新时间：2026-04-27

本节记录罗耀 S89 版式设计原理 45 节转写整理后的 Obsidian 知识网络。该网络与“自由的晶体”共同构成 PPT / 版式表达图谱；为避免 Obsidian 全局图谱串线，不与 don 哥 4.24 图谱建立双链。

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 知识网络主题入口 | `主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.md` | 打开本页查看 6 个分区、总主线和与自由的晶体的连接 |
| 全量知识点索引 | `主题/罗耀S89版式设计原理/全量知识点索引.md` | 57 个原子知识点总目录，后续整理以此为准 |
| Canvas 图谱 | `主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.canvas` | Obsidian Canvas 可视化关系图 |
| 分区页 | `主题/罗耀S89版式设计原理/*.md` | 学习路径、信息传达、空间平衡、对比强调、形式材质、故事色彩 6 个分区 |
| 原子知识点目录 | `主题/罗耀S89版式设计原理/知识点/` | 57 个互相双链的原子知识点 |
| 来源索引 | `原始资料/罗耀S89/转写来源索引.md` | 45 个视频 PDF、转写和分段 Markdown 的可追溯入口 |
| 知识网络项目页 | `项目/罗耀S89版式设计原理知识网络.md` | 当前整理状态、入口和下一步 |
| 知识网络关系数据 | `outputs/luoyao_s89_knowledge_network/knowledge_graph.json` | 机器可读的分区、知识点和关系数据 |
| 知识网络生成脚本 | `scripts/build_luoyao_s89_knowledge_network.cjs` | 从概念表和转写目录生成主题页、知识点、Canvas、来源索引和 JSON |
| 案例截图附件 | `附件/罗耀S89案例截图/` | 每个罗耀知识点对应一张从课程 PDF 抽取的代表性画面 |
| 案例截图提取报告 | `outputs/luoyao_s89_knowledge_network/case_screenshots.json` | 记录每个知识点截图来源 PDF、页码和导出状态 |
| 案例截图提取脚本 | `scripts/extract_luoyao_s89_case_screenshots.py` | 按知识点标题、定义和最小要素匹配候选 PDF 页，结合画面有效性和少量人工覆盖导出代表性课程截图 |
| 罗耀与自由的晶体交叉索引 | `主题/自由的晶体/罗耀S89交叉索引.md` | 14 个主题把罗耀视觉机制与自由的晶体商业 PPT 交付方法对齐 |
| 交叉索引关系数据 | `outputs/luoyao_crystal_cross_index/cross_index.json` | 机器可读的交叉索引主题、概念组和使用动作 |
| 交叉索引生成脚本 | `scripts/build_luoyao_crystal_cross_index.cjs` | 从两套知识网络 JSON 生成交叉索引 Markdown 和 JSON |
| 罗耀 Skill 总入口 | `skills/罗耀/` | 版式设计原理工具箱主入口，路由到 `罗耀-*` 子 skill |
| 罗耀 S89 Skill 子工具 | `skills/罗耀-*` | 学习路径、信息传达、空间平衡、对比强调、形式构成、故事色彩 6 个子 skill |
| 罗耀 S89 Skill 生成脚本 | `scripts/build_luoyao_s89_skill_family.cjs` | 从罗耀知识网络关系数据生成总入口和 6 个子 skill，并维护桥接映射 |

---

# 自由的晶体 ElevenLabs 转写 PDF 数据权威索引

更新时间：2026-04-27

本节记录 B 站 UP 主“自由的晶体”投稿合集重新转写 PDF 项目的权威文件位置。新版 PDF 使用 ElevenLabs `scribe_v2` 转写并带标点；旧版未使用 ElevenLabs 的 PDF 已移出当前知识库入口并归档。

## 快速查找表

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| Obsidian 可见入口 | `课程PDF/自由的晶体/索引.md` | 人类阅读入口，含合集 PDF 和单集 PDF 链接 |
| 新版转写 PDF 总入口 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/` | 新版权威产物目录 |
| 新版完成总览 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/STATUS.md` | 人可读总览，记录 15 个合集、101 个视频均已完成 |
| 新版机器状态表 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/conversion_status.csv` | 供脚本读取的总状态表 |
| qwen 视频理解总览 | `outputs/qwen/free-crystal-video-understanding-20260504/课程总览.qwen.md` | 用 `qwen3.6-plus` 对自由的晶体 101 个视频逐条理解后生成的课程总览 |
| qwen 视频索引 | `outputs/qwen/free-crystal-video-understanding-20260504/video-index.qwen.md` | 101 条逐视频结构化索引，便于按分区和标题检索 |
| 新版合集目录 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/<序号-season_id-合集名>/` | 每个合集一个目录 |
| 每个合集的合并完整版 PDF | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/<合集>/*-合集-完整版.pdf` | 每个投稿合集内部所有单集 PDF 的合并版 |
| 每个视频的单独 PDF | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/<合集>/pdfs/*.pdf` | 单集 PDF，文件名前缀包含序号和 BV 号 |
| 原始 ElevenLabs 转写 JSON | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/<合集>/transcripts/*.json` | ElevenLabs 原始响应，含词级时间戳 |
| 纯文本和分段转写 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/<合集>/transcripts/*.txt`、`*.segmented.md` | 可读文本和按 PDF 分段的 Markdown |
| 知识网络项目页 | `项目/自由的晶体知识网络.md` | 当前整理任务状态、入口和下一步 |
| Obsidian 知识网络入口 | `主题/自由的晶体/自由的晶体知识网络.md` | 从 101 个转写中抽出的原子知识点总入口，打开 Local Graph 查看网络 |
| 罗耀与自由的晶体交叉索引 | `主题/自由的晶体/罗耀S89交叉索引.md` | 将自由的晶体商业 PPT 方法与罗耀 S89 版式机制互相对照 |
| Obsidian Canvas 图谱 | `主题/自由的晶体/自由的晶体知识网络.canvas` | 自由的晶体知识网络的 Canvas 视图 |
| 原子知识点目录 | `主题/自由的晶体/知识点/` | 119 个互相双链的原子知识点 |
| 案例截图附件 | `附件/自由的晶体案例截图/` | 每个自由的晶体知识点对应一张从课程 PDF 抽取的代表性画面 |
| 案例截图提取报告 | `outputs/free_crystal_knowledge_network/case_screenshots.json` | 记录每个知识点截图来源 PDF、页码和导出状态 |
| 案例截图提取脚本 | `scripts/extract_free_crystal_case_screenshots.py` | 按知识点标题、定义和最小要素匹配候选 PDF 页，结合画面有效性和少量人工覆盖导出代表性课程截图 |
| 自由的晶体 Skill 总入口 | `skills/自由的晶体/` | PPT 与顾问式表达工具箱主入口，路由到 `晶体-*` 子 skill |
| 自由的晶体 Skill 子工具 | `skills/晶体-*` | 顾问思维、结构化表达、单页版式、图表表达、图示模型、文字配色、工具效率、学习系统 8 个子 skill |
| 自由的晶体 Skill 生成脚本 | `scripts/build_free_crystal_skill_family.cjs` | 从知识网络关系数据生成总入口和 8 个子 skill，并维护桥接映射 |
| 转写来源索引 | `原始资料/自由的晶体/转写来源索引.md` | 101 个视频转写路径索引，支撑知识网络溯源 |
| 图示案例原始资料目录 | `原始资料/自由的晶体/图示案例20241014（分享）/` | 2024-10-14 本地补充案例 deck，保留 `PPTX` 副本、课件全文、页码索引和 `slides.json` |
| 图示案例主题入口 | `主题/自由的晶体/图示结构案例库.md` | 把 9 大图示结构族和常见子类型固定成 Obsidian 可跳转的案例索引 |
| 知识网络生成脚本 | `scripts/build_free_crystal_knowledge_network.cjs` | 生成原子笔记、分区页、来源索引、Canvas 和关系数据 |
| 知识网络关系数据 | `outputs/free_crystal_knowledge_network/knowledge_graph.json` | 机器可读的分区、知识点和关系数据 |
| 输入视频清单 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/inputs/*.txt` | 每个合集的 mp4 输入列表 |
| 输入视频文件 | `outputs/bili_collections/<season_id>-<合集名>/videos/*.mp4`、`outputs/bili_ppt_charts/videos/*.mp4` | PDF 生成输入文件；不是最终阅读产物 |
| 旧版 PDF 归档 | `归档/自由的晶体旧版PDF-20260426/` | 2026-04-26 清理出的旧版 PDF，共 247 个 |
| 批处理脚本 | `scripts/elevenlabs_video_to_pdf.py` | 抽音频、ElevenLabs 转写、截图、单集 PDF 生成 |
| 收尾脚本 | `scripts/finalize_free_crystal_elevenlabs.py` | 合并合集 PDF、生成状态表、重建 Obsidian 索引和硬链接 |

## 自由的晶体新版 PDF 产物

| # | 合集 | 视频数 | 权威目录 | 合并完整版 PDF |
|---:|---|---:|---|---|
| 01 | PPT颜色篇 | 3 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/01-1809784-PPT颜色篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/01-1809784-PPT颜色篇/PPT颜色篇-合集-完整版.pdf` |
| 02 | 100个顾问式思维锦囊 | 20 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/02-1815716-100个顾问式思维锦囊/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/02-1815716-100个顾问式思维锦囊/100个顾问式思维锦囊-合集-完整版.pdf` |
| 03 | 商业PPT制作与演示篇 | 1 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/03-7756351-商业PPT制作与演示篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/03-7756351-商业PPT制作与演示篇/商业PPT制作与演示篇-合集-完整版.pdf` |
| 04 | 行业黑课技术 | 4 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/04-7749661-行业黑课技术/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/04-7749661-行业黑课技术/行业黑课技术-合集-完整版.pdf` |
| 05 | PPT思维篇 | 8 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/05-1809779-PPT思维篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/05-1809779-PPT思维篇/PPT思维篇-合集-完整版.pdf` |
| 06 | think-cell篇 | 10 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/06-1809782-think-cell篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/06-1809782-think-cell篇/think-cell篇-合集-完整版.pdf` |
| 07 | PPT图表篇 | 13 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/07-4177690-PPT图表篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/07-4177690-PPT图表篇/PPT图表篇-合集-完整版.pdf` |
| 08 | PPT图示篇 | 12 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/08-1809786-PPT图示篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/08-1809786-PPT图示篇/PPT图示篇-合集-完整版.pdf` |
| 09 | PPT实战篇 | 13 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/09-1809775-PPT实战篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/09-1809775-PPT实战篇/PPT实战篇-合集-完整版.pdf` |
| 10 | PPT资源 | 1 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/10-4000857-PPT资源/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/10-4000857-PPT资源/PPT资源-合集-完整版.pdf` |
| 11 | PPT版式篇 | 6 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/11-1809788-PPT版式篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/11-1809788-PPT版式篇/PPT版式篇-合集-完整版.pdf` |
| 12 | PPT故事线篇 | 2 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/12-1809790-PPT故事线篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/12-1809790-PPT故事线篇/PPT故事线篇-合集-完整版.pdf` |
| 13 | PPT技巧篇 | 5 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/13-1809783-PPT技巧篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/13-1809783-PPT技巧篇/PPT技巧篇-合集-完整版.pdf` |
| 14 | 你们的充电成果 | 2 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/14-1809791-你们的充电成果/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/14-1809791-你们的充电成果/你们的充电成果-合集-完整版.pdf` |
| 15 | PPT文字篇 | 1 | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/15-1809787-PPT文字篇/` | `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/15-1809787-PPT文字篇/PPT文字篇-合集-完整版.pdf` |

## 目录职责说明

| 目录 | 放什么 | 不放什么 |
|---|---|---|
| `outputs/elevenlabs/free-crystal-video-pdf-20260426/` | 新版自由的晶体 ElevenLabs 转写 PDF、状态表、转写文本、处理日志 | 不放旧版未用 ElevenLabs 的 PDF |
| `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/<合集>/pdfs/` | 该合集每个视频的新版单独 PDF | 不放合并版 PDF、mp4、下载分片 |
| `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/<合集>/transcripts/` | ElevenLabs JSON、纯文本、分段 Markdown | 不手工改原始 JSON |
| `课程PDF/自由的晶体/` | Obsidian 可见索引和指向新版 PDF 的硬链接 | 不维护第二份独立 PDF 副本 |
| `outputs/bili_collections/`、`outputs/bili_ppt_charts/` | B 站合集元数据、输入视频、原始下载材料 | 不再作为自由的晶体 PDF 阅读入口 |
| `归档/自由的晶体旧版PDF-20260426/` | 2026-04-26 清理出的旧版 PDF 归档和 manifest | 不作为当前阅读入口 |

## 数据冲突声明

- 新版自由的晶体 PDF 总状态以 `outputs/elevenlabs/free-crystal-video-pdf-20260426/STATUS.md` 和 `outputs/elevenlabs/free-crystal-video-pdf-20260426/conversion_status.csv` 为准。
- 新版合集 PDF 和单集 PDF 以 `outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/` 为准。
- Obsidian 阅读入口以 `课程PDF/自由的晶体/索引.md` 为准；该目录下 PDF 是指向新版产物的硬链接。
- 旧版未用 ElevenLabs 转写的 PDF 已从 `课程PDF/自由的晶体/`、`outputs/bili_collections/`、`outputs/bili_ppt_charts/` 移入 `归档/自由的晶体旧版PDF-20260426/`。
- 输入视频仍以 `outputs/bili_collections/`、`outputs/bili_ppt_charts/` 中的 `videos/*.mp4` 为准；`raw/`、`raw_safari/`、`safari_playurl/` 只用于复现下载和调试。

## ECharts 官方示例 skill

更新时间：2026-05-08

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| ECharts 普通图表 skill | `skills/echarts-chart/` | 生成二维 ECharts 图表，包含官方示例索引和离线 / 联网检索规则 |
| ECharts GL 三维图表 skill | `skills/echarts-gl-chart/` | 生成 globe、bar3D、surface、scatter3D、map3D 等 WebGL 图表 |
| 官方示例审计与同步脚本 | `tools/echarts-examples/` | 从 `apache/echarts-examples` 锁定 commit 生成 official examples 引用库、索引和冒烟测试 |
| 普通图表示例库 | `skills/echarts-chart/references/official-examples/` | 普通 ECharts 官方示例 source、runtime、manifest、index 和 NOTICE |
| GL 图表示例库 | `skills/echarts-gl-chart/references/official-examples/` | ECharts GL 官方示例 source、runtime、manifest、index 和 NOTICE |
