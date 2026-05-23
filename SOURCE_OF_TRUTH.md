# Agent 工作台真源

这个文件记录 Obsidian + Codex 仓库，以及 Claude Code / Codex 共享 agent 工作台的权威位置。

## 当前决策

当前目录是长期工作区。它可以直接在 Obsidian 中打开，也可以由 Codex 直接操作。

项目 `skills/` 是长期 skill 源码真源。

运行时目录是同步脚本生成出来的运行目录：默认是薄桥接，少数需要导出后自包含的 skill 可以完整复制源目录。

- Claude Code: `~/.claude/skills/`
- Codex: `~/.codex/skills/`

`~/.agents/skills/` 不作为当前 Codex skill 真源或运行目录。2026-04-26 已将旧重复入口备份为 `~/.agents/skills.disabled-20260426-230609/`，保留空目录避免依赖该路径的其他程序直接报错。2026-04-28 发现该目录被重新填入 91 个旧 bridge，导致 Codex slash menu 与 `~/.codex/skills/` 重复显示；已再次备份为 `~/.agents/skills.disabled-20260428-205519/` 并重建空目录。以后如果 `~/.agents/skills/` 再出现 live `SKILL.md`，先视为运行时污染，移动备份，不收编为真源。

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
| 个人微信 MCP 试验环境 | `tools/personal-wechat-mcp/` | 本机个人微信聊天 MCP PoC，注册为 `wechat_personal` 和 `wechat_personal_db`；当前未执行微信重签名或密钥提取 |

## 导入的源集合

初始项目源集合来自 `~/.codex/skills/` 中非系统管理的 Codex skills。

## 建筑施工图审查 skill

更新时间：2026-05-11

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 建筑施工图审查 skill 源码 | `skills/建筑施工图审查/` | 用本地《2020版建筑专业施工图审查要点0111.xls》审查建筑 CAD / DWG / DXF / PDF 图纸 |
| 原始审查要点表 | `skills/建筑施工图审查/assets/source/2020版建筑专业施工图审查要点0111.xls` | 用户提供的 Excel 原件，本 skill 的条款来源 |
| 结构化审查条款 | `skills/建筑施工图审查/references/review-items.csv`、`skills/建筑施工图审查/references/review-items.json` | 合并单元格展开后的 388 条审查项，保留 Excel 原始行号 |
| 条款检索脚本 | `skills/建筑施工图审查/scripts/search_review_items.py` | 按关键词、分类、分项检索审查项，例如 `卫生间 门洞` |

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

## nuwa-skill GitHub 更新源

更新时间：2026-05-22

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/alchaincyf/nuwa-skill` | 女娲 skill，用于调研并蒸馏人物 / 主题的思维方式，生成可运行的人物 perspective skill |
| 本地 nuwa skill 真源 | `skills/huashu-nuwa/` | 从上游根目录收编；上游 `SKILL.md` 的 `name` 为 `huashu-nuwa`，所以本地目录按 frontmatter 命名 |
| 收编版本 | 上游 `main` 提交 `ea4b9abfe0e60e5051ed946c70e51434402d3545` | 2026-05-22 通过 GitHub 克隆收编；上游 `examples/` 内的人物示例 skill 作为源码示例保留，不作为本次独立运行入口 |

## ppt-master GitHub 更新源

更新时间：2026-05-17

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/hugohe3/ppt-master` | AI 驱动的多格式 SVG 内容生成和 PPTX 导出 skill |
| 本地 ppt-master 真源 | `skills/ppt-master/` | 从上游 `skills/ppt-master` 收编，包含 `SKILL.md`、`scripts/`、`references/`、`templates/` 和 `workflows/` |
| 收编版本 | 上游 `main` 提交 `2bb651c8dcd4e721377924ae38a524551651890c` | 2026-05-17 通过 Git sparse checkout 收编子目录；运行时按本工作台 bridge 规范同步到 Claude / Codex |

## dbskill GitHub 更新源

更新时间：2026-05-19

| 要找什么 | 权威位置 | 说明 |
|---|---|---|
| 上游仓库 | `https://github.com/dontbesilent2025/dbskill` | dontbesilent 商业诊断 Agent Skills，当前收编版本为 `VERSION` 2.9.1，上游提交 `c1116c6` |
| 本地 dbskill 真源 | `skills/dbs*` | 从上游 `skills/` 收编并按本工作台 bridge 规范同步到 Claude / Codex |
| 新增目标清晰化 skill | `skills/dbs-goal/` | v2.8.0 新增，用于把模糊目标审计成可检查交付物 |
| 新增好问题生成器 skill | `skills/dbs-good-question/` | v2.9.1 新增，用于把模糊问题改写成 Agent 可推理、可验证的问题说明书 |
| 新增交互式学习 skill | `skills/dbs-learning/` | v2.9.0 新增，用于根据上一篇学习反馈生成下一篇连续学习文章 |
| dbskill 方法论知识包 | `知识库/Skill知识包/` | 上游 skill 引用的深度方法论材料 |
| dbskill 原子库 | `知识库/原子库/` | 上游 4,176 条结构化知识原子，供 RAG 或人工检索 |
| dbskill 高频概念词典 | `知识库/高频概念词典.md` | `dbs-deconstruct` 等 skill 的术语校准资料 |

不归本项目维护：

- `~/.codex/skills/.system`: Codex system skills.
- `~/.codex/skills/codex-primary-runtime`: bundled runtime skills.
- `~/.claude/skills/chart-picker.backup-20260423-032707`: historical backup, not a live skill.

## 维护契约

- 在 `skills/<name>/` 修改源码。
- 在 `tools/skill-bridge-map.md` 中保持稳定命名。
- 用 `node tools/sync-claude-skills.js` 重新生成 Claude 桥接目录。
- 用 `node tools/sync-codex-skills.js` 重新生成 Codex 桥接目录。
- `可编辑PPTX生成` 是可导出自包含 skill，同步时完整复制源目录而不是只写薄 bridge。
- 不要把长期逻辑只放在宿主桥接目录里。

## 迁移状态

- 规则层：`AGENTS.md` 加薄兼容文件 `CLAUDE.md`。
- 执行规则层：`_系统/AI执行规则.md`。
- Skill 源码层：项目 `skills/`。
- 桥接映射：`tools/skill-bridge-map.md`。
- 同步脚本：`tools/sync-claude-skills.js` 和 `tools/sync-codex-skills.js`。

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
