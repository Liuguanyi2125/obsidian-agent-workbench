# Skill Bridge Map

Project source root: `skills/`

Runtime bridge roots:

- Claude Code: `~/.claude/skills/`
- Codex: 通过 `~/.agents/skills/` 发现项目 skill；`~/.codex/skills/` 只保留系统管理项。
- 通用 Agents: `~/.agents/skills/`，软链到项目真源目录。
- Grok: `~/.grok/skills/`，专用薄 bridge，必须包含 `user_invocable: true`。

The bridge name must match the project directory, the `name` in `SKILL.md` frontmatter, and the generated runtime entry name. The table below lists Claude and shared Agents paths; Codex reuses the Agents path, while Grok is generated one-to-one with the same skill name.

| Skill | Project source | Claude bridge | Agents / Codex shared path | Status |
| --- | --- | --- | --- | --- |
| aihot | `skills/aihot` | `~/.claude/skills/aihot` | `~/.agents/skills/aihot` | active, 数字生命卡兹克官方 AIHOT skill（来源 aihot.news/aihot-skill，2026-10-20 仅同步 Claude） |
| VBA 还原ppt尝试 | `skills/VBA 还原ppt尝试` | `~/.claude/skills/VBA 还原ppt尝试` | `~/.agents/skills/VBA 还原ppt尝试` | active |
| antv-g2-chart | `skills/antv-g2-chart` | `~/.claude/skills/antv-g2-chart` | `~/.agents/skills/antv-g2-chart` | active |
| antv-g6-graph | `skills/antv-g6-graph` | `~/.claude/skills/antv-g6-graph` | `~/.agents/skills/antv-g6-graph` | active |
| antv-s2-expert | `skills/antv-s2-expert` | `~/.claude/skills/antv-s2-expert` | `~/.agents/skills/antv-s2-expert` | active |
| baoyu | `skills/baoyu` | `~/.claude/skills/baoyu` | `~/.agents/skills/baoyu` | active |
| baoyu-article-illustrator | `skills/baoyu-article-illustrator` | `~/.claude/skills/baoyu-article-illustrator` | `~/.agents/skills/baoyu-article-illustrator` | active |
| baoyu-comic | `skills/baoyu-comic` | `~/.claude/skills/baoyu-comic` | `~/.agents/skills/baoyu-comic` | active |
| baoyu-compress-image | `skills/baoyu-compress-image` | `~/.claude/skills/baoyu-compress-image` | `~/.agents/skills/baoyu-compress-image` | active |
| baoyu-cover-image | `skills/baoyu-cover-image` | `~/.claude/skills/baoyu-cover-image` | `~/.agents/skills/baoyu-cover-image` | active |
| baoyu-danger-gemini-web | `skills/baoyu-danger-gemini-web` | `~/.claude/skills/baoyu-danger-gemini-web` | `~/.agents/skills/baoyu-danger-gemini-web` | active |
| baoyu-danger-x-to-markdown | `skills/baoyu-danger-x-to-markdown` | `~/.claude/skills/baoyu-danger-x-to-markdown` | `~/.agents/skills/baoyu-danger-x-to-markdown` | active |
| baoyu-diagram | `skills/baoyu-diagram` | `~/.claude/skills/baoyu-diagram` | `~/.agents/skills/baoyu-diagram` | active |
| baoyu-format-markdown | `skills/baoyu-format-markdown` | `~/.claude/skills/baoyu-format-markdown` | `~/.agents/skills/baoyu-format-markdown` | active |
| baoyu-image-cards | `skills/baoyu-image-cards` | `~/.claude/skills/baoyu-image-cards` | `~/.agents/skills/baoyu-image-cards` | active |
| baoyu-image-gen | `skills/baoyu-image-gen` | `~/.claude/skills/baoyu-image-gen` | `~/.agents/skills/baoyu-image-gen` | active, deprecated upstream |
| baoyu-imagine | `skills/baoyu-imagine` | `~/.claude/skills/baoyu-imagine` | `~/.agents/skills/baoyu-imagine` | active |
| baoyu-infographic | `skills/baoyu-infographic` | `~/.claude/skills/baoyu-infographic` | `~/.agents/skills/baoyu-infographic` | active |
| baoyu-markdown-to-html | `skills/baoyu-markdown-to-html` | `~/.claude/skills/baoyu-markdown-to-html` | `~/.agents/skills/baoyu-markdown-to-html` | active |
| baoyu-post-to-wechat | `skills/baoyu-post-to-wechat` | `~/.claude/skills/baoyu-post-to-wechat` | `~/.agents/skills/baoyu-post-to-wechat` | active |
| baoyu-post-to-weibo | `skills/baoyu-post-to-weibo` | `~/.claude/skills/baoyu-post-to-weibo` | `~/.agents/skills/baoyu-post-to-weibo` | active |
| baoyu-post-to-x | `skills/baoyu-post-to-x` | `~/.claude/skills/baoyu-post-to-x` | `~/.agents/skills/baoyu-post-to-x` | active |
| baoyu-slide-deck | `skills/baoyu-slide-deck` | `~/.claude/skills/baoyu-slide-deck` | `~/.agents/skills/baoyu-slide-deck` | active |
| baoyu-translate | `skills/baoyu-translate` | `~/.claude/skills/baoyu-translate` | `~/.agents/skills/baoyu-translate` | active |
| baoyu-url-to-markdown | `skills/baoyu-url-to-markdown` | `~/.claude/skills/baoyu-url-to-markdown` | `~/.agents/skills/baoyu-url-to-markdown` | active |
| baoyu-wechat-summary | `skills/baoyu-wechat-summary` | `~/.claude/skills/baoyu-wechat-summary` | `~/.agents/skills/baoyu-wechat-summary` | active |
| baoyu-xhs-images | `skills/baoyu-xhs-images` | `~/.claude/skills/baoyu-xhs-images` | `~/.agents/skills/baoyu-xhs-images` | active, deprecated upstream |
| baoyu-youtube-transcript | `skills/baoyu-youtube-transcript` | `~/.claude/skills/baoyu-youtube-transcript` | `~/.agents/skills/baoyu-youtube-transcript` | active |
| bggg-creator-image2ppt | `skills/bggg-creator-image2ppt` | `~/.claude/skills/bggg-creator-image2ppt` | `~/.agents/skills/bggg-creator-image2ppt` | active |
| bggg-creator-image2psd | `skills/bggg-creator-image2psd` | `~/.claude/skills/bggg-creator-image2psd` | `~/.agents/skills/bggg-creator-image2psd` | active |
| bggg-skill-taotie | `skills/bggg-skill-taotie` | `~/.claude/skills/bggg-skill-taotie` | `~/.agents/skills/bggg-skill-taotie` | active |
| 建筑施工图审查 | `skills/建筑施工图审查` | `~/.claude/skills/建筑施工图审查` | `~/.agents/skills/建筑施工图审查` | active |
| bb-browser | `skills/bb-browser` | `~/.claude/skills/bb-browser` | `~/.agents/skills/bb-browser` | active |
| beiming-writing | `skills/beiming-writing` | `~/.claude/skills/beiming-writing` | `~/.agents/skills/beiming-writing` | active, BeiMing router |
| beiming-order-triage | `skills/beiming-order-triage` | `~/.claude/skills/beiming-order-triage` | `~/.agents/skills/beiming-order-triage` | active, BeiMing branch |
| beiming-client-liaison | `skills/beiming-client-liaison` | `~/.claude/skills/beiming-client-liaison` | `~/.agents/skills/beiming-client-liaison` | active, BeiMing branch |
| beiming-source-intake | `skills/beiming-source-intake` | `~/.claude/skills/beiming-source-intake` | `~/.agents/skills/beiming-source-intake` | active, BeiMing branch |
| beiming-outline-planning | `skills/beiming-outline-planning` | `~/.claude/skills/beiming-outline-planning` | `~/.agents/skills/beiming-outline-planning` | active, BeiMing branch |
| beiming-business-plan | `skills/beiming-business-plan` | `~/.claude/skills/beiming-business-plan` | `~/.agents/skills/beiming-business-plan` | active, BeiMing branch |
| beiming-financing-plan | `skills/beiming-financing-plan` | `~/.claude/skills/beiming-financing-plan` | `~/.agents/skills/beiming-financing-plan` | active, BeiMing branch |
| beiming-feasibility-study | `skills/beiming-feasibility-study` | `~/.claude/skills/beiming-feasibility-study` | `~/.agents/skills/beiming-feasibility-study` | active, BeiMing branch |
| beiming-project-proposal | `skills/beiming-project-proposal` | `~/.claude/skills/beiming-project-proposal` | `~/.agents/skills/beiming-project-proposal` | active, BeiMing branch |
| beiming-finance-review | `skills/beiming-finance-review` | `~/.claude/skills/beiming-finance-review` | `~/.agents/skills/beiming-finance-review` | active, BeiMing branch |
| beiming-delivery-qa | `skills/beiming-delivery-qa` | `~/.claude/skills/beiming-delivery-qa` | `~/.agents/skills/beiming-delivery-qa` | active, BeiMing branch |
| book-to-skill | `skills/book-to-skill` | `~/.claude/skills/book-to-skill` | `~/.agents/skills/book-to-skill` | active |
| 李守洲business-cognition-system-builder | `skills/李守洲business-cognition-system-builder` | `~/.claude/skills/李守洲business-cognition-system-builder` | `~/.agents/skills/李守洲business-cognition-system-builder` | active, user-provided local package |
| chart-picker | `skills/chart-picker` | `~/.claude/skills/chart-picker` | `~/.agents/skills/chart-picker` | active |
| chart-visualization | `skills/chart-visualization` | `~/.claude/skills/chart-visualization` | `~/.agents/skills/chart-visualization` | active |
| charting-vega-lite | `skills/charting-vega-lite` | `~/.claude/skills/charting-vega-lite` | `~/.agents/skills/charting-vega-lite` | active |
| chenghai-feiniao-perspective | `skills/chenghai-feiniao-perspective` | `~/.claude/skills/chenghai-feiniao-perspective` | `~/.agents/skills/chenghai-feiniao-perspective` | active |
| Claude Design审美工作流 | `skills/Claude Design审美工作流` | `~/.claude/skills/Claude Design审美工作流` | `~/.agents/skills/Claude Design审美工作流` | active |
| 小木审美 | `skills/小木审美` | `~/.claude/skills/小木审美` | `~/.agents/skills/小木审美` | active |
| dbs3x3内容影响力 | `skills/dbs3x3内容影响力` | `~/.claude/skills/dbs3x3内容影响力` | `~/.agents/skills/dbs3x3内容影响力` | active |
| develop-web-game | `skills/develop-web-game` | `~/.claude/skills/develop-web-game` | `~/.agents/skills/develop-web-game` | active |
| deng-single-soldier-handbook | `skills/deng-single-soldier-handbook` | `~/.claude/skills/deng-single-soldier-handbook` | `~/.agents/skills/deng-single-soldier-handbook` | active |
| drawio-skill | `skills/drawio-skill` | `~/.claude/skills/drawio-skill` | `~/.agents/skills/drawio-skill` | active |
| echarts-chart | `skills/echarts-chart` | `~/.claude/skills/echarts-chart` | `~/.agents/skills/echarts-chart` | active |
| echarts-gl-chart | `skills/echarts-gl-chart` | `~/.claude/skills/echarts-gl-chart` | `~/.agents/skills/echarts-gl-chart` | active |
| elevenlabs-tts | `skills/elevenlabs-tts` | `~/.claude/skills/elevenlabs-tts` | `~/.agents/skills/elevenlabs-tts` | active |
| excalidraw-skill | `skills/excalidraw-skill` | `~/.claude/skills/excalidraw-skill` | `~/.agents/skills/excalidraw-skill` | active |
| fcs-rename | `skills/fcs-rename` | `~/.claude/skills/fcs-rename` | `~/.agents/skills/fcs-rename` | active, adopted installed local source |
| figma | `skills/figma` | `~/.claude/skills/figma` | `~/.agents/skills/figma` | active |
| figma-code-connect-components | `skills/figma-code-connect-components` | `~/.claude/skills/figma-code-connect-components` | `~/.agents/skills/figma-code-connect-components` | active |
| figma-create-design-system-rules | `skills/figma-create-design-system-rules` | `~/.claude/skills/figma-create-design-system-rules` | `~/.agents/skills/figma-create-design-system-rules` | active |
| figma-create-new-file | `skills/figma-create-new-file` | `~/.claude/skills/figma-create-new-file` | `~/.agents/skills/figma-create-new-file` | active |
| figma-generate-design | `skills/figma-generate-design` | `~/.claude/skills/figma-generate-design` | `~/.agents/skills/figma-generate-design` | active |
| figma-generate-library | `skills/figma-generate-library` | `~/.claude/skills/figma-generate-library` | `~/.agents/skills/figma-generate-library` | active |
| figma-implement-design | `skills/figma-implement-design` | `~/.claude/skills/figma-implement-design` | `~/.agents/skills/figma-implement-design` | active |
| figma-use | `skills/figma-use` | `~/.claude/skills/figma-use` | `~/.agents/skills/figma-use` | active |
| frontend-skill | `skills/frontend-skill` | `~/.claude/skills/frontend-skill` | `~/.agents/skills/frontend-skill` | active |
| GordenImage2PPTX | `skills/GordenImage2PPTX` | `~/.claude/skills/GordenImage2PPTX` | `~/.agents/skills/GordenImage2PPTX` | active, GordenSuperPPTSkills bundle |
| GordenImagePPTGen | `skills/GordenImagePPTGen` | `~/.claude/skills/GordenImagePPTGen` | `~/.agents/skills/GordenImagePPTGen` | active, GordenSuperPPTSkills bundle |
| gorden-ppt-skill | `skills/gorden-ppt-skill` | `~/.claude/skills/gorden-ppt-skill` | `~/.agents/skills/gorden-ppt-skill` | active, local wrapper |
| gorden-ppt-incremental | `skills/gorden-ppt-incremental` | `~/.claude/skills/gorden-ppt-incremental` | `~/.agents/skills/gorden-ppt-incremental` | active, hash-based incremental wrapper with dual-host gates |
| GordenSuperPPTSkill | `skills/GordenSuperPPTSkill` | `~/.claude/skills/GordenSuperPPTSkill` | `~/.agents/skills/GordenSuperPPTSkill` | active, orchestrates GordenImagePPTGen + GordenImage2PPTX |
| guizang-ppt-skill | `skills/guizang-ppt-skill` | `~/.claude/skills/guizang-ppt-skill` | `~/.agents/skills/guizang-ppt-skill` | active, AGPL upstream |
| gpt-image | `skills/gpt-image` | `~/.claude/skills/gpt-image` | `~/.agents/skills/gpt-image` | active |
| huashu-nuwa | `skills/huashu-nuwa` | `~/.claude/skills/huashu-nuwa` | `~/.agents/skills/huashu-nuwa` | active |
| icon-retrieval | `skills/icon-retrieval` | `~/.claude/skills/icon-retrieval` | `~/.agents/skills/icon-retrieval` | active |
| img2threejs | `skills/img2threejs` | `~/.claude/skills/img2threejs` | `~/.agents/skills/img2threejs` | active, upstream v2.0.0 at fixed commit |
| 李守洲意识形态市场攻略 | `skills/李守洲意识形态市场攻略` | `~/.claude/skills/李守洲意识形态市场攻略` | `~/.agents/skills/李守洲意识形态市场攻略` | active, user-provided local skill |
| 李守洲意识形态定位分析 | `skills/李守洲意识形态定位分析` | `~/.claude/skills/李守洲意识形态定位分析` | `~/.agents/skills/李守洲意识形态定位分析` | active, user-provided local skill, Chinese name |
| 李守洲ideology-structure-content-strategy | `skills/李守洲ideology-structure-content-strategy` | `~/.claude/skills/李守洲ideology-structure-content-strategy` | `~/.agents/skills/李守洲ideology-structure-content-strategy` | active, user-provided local skill |
| infographic-creator | `skills/infographic-creator` | `~/.claude/skills/infographic-creator` | `~/.agents/skills/infographic-creator` | active |
| kami | `skills/kami` | `~/.claude/skills/kami` | `~/.agents/skills/kami` | active |
| li | `skills/li` | `~/.claude/skills/li` | `~/.agents/skills/li` | active, liskill router, CC BY-NC 4.0 |
| li-conflict-topic | `skills/li-conflict-topic` | `~/.claude/skills/li-conflict-topic` | `~/.agents/skills/li-conflict-topic` | active, liskill bundle |
| li-public-issue-reframing | `skills/li-public-issue-reframing` | `~/.claude/skills/li-public-issue-reframing` | `~/.agents/skills/li-public-issue-reframing` | active, liskill bundle |
| li-short-video-eight-step-review | `skills/li-short-video-eight-step-review` | `~/.claude/skills/li-short-video-eight-step-review` | `~/.agents/skills/li-short-video-eight-step-review` | active, liskill bundle |
| li-stasis | `skills/li-stasis` | `~/.claude/skills/li-stasis` | `~/.agents/skills/li-stasis` | active, liskill bundle |
| libowen-critical-thinking-perspective | `skills/libowen-critical-thinking-perspective` | `~/.claude/skills/libowen-critical-thinking-perspective` | `~/.agents/skills/libowen-critical-thinking-perspective` | active |
| liang-kaopu-perspective | `skills/liang-kaopu-perspective` | `~/.claude/skills/liang-kaopu-perspective` | `~/.agents/skills/liang-kaopu-perspective` | active |
| 商务谈判 | `skills/商务谈判` | `~/.claude/skills/商务谈判` | `~/.agents/skills/商务谈判` | active |
| narrative-text-visualization | `skills/narrative-text-visualization` | `~/.claude/skills/narrative-text-visualization` | `~/.agents/skills/narrative-text-visualization` | active |
| nature-citation | `skills/nature-citation` | `~/.claude/skills/nature-citation` | `~/.agents/skills/nature-citation` | active |
| nature-data | `skills/nature-data` | `~/.claude/skills/nature-data` | `~/.agents/skills/nature-data` | active |
| nature-figure | `skills/nature-figure` | `~/.claude/skills/nature-figure` | `~/.agents/skills/nature-figure` | active |
| nature-paper2ppt | `skills/nature-paper2ppt` | `~/.claude/skills/nature-paper2ppt` | `~/.agents/skills/nature-paper2ppt` | active |
| nature-polishing | `skills/nature-polishing` | `~/.claude/skills/nature-polishing` | `~/.agents/skills/nature-polishing` | active |
| nature-response | `skills/nature-response` | `~/.claude/skills/nature-response` | `~/.agents/skills/nature-response` | active |
| open-design | `skills/open-design` | `~/.claude/skills/open-design` | `~/.agents/skills/open-design` | active |
| open-design-总览 | `skills/open-design-总览` | `~/.claude/skills/open-design-总览` | `~/.agents/skills/open-design-总览` | active |
| open-design-技能体系 | `skills/open-design-技能体系` | `~/.claude/skills/open-design-技能体系` | `~/.agents/skills/open-design-技能体系` | active |
| open-design-排障 | `skills/open-design-排障` | `~/.claude/skills/open-design-排障` | `~/.agents/skills/open-design-排障` | active |
| open-design-生产落地 | `skills/open-design-生产落地` | `~/.claude/skills/open-design-生产落地` | `~/.agents/skills/open-design-生产落地` | active |
| pencil-ui-design-system-echarts | `skills/pencil-ui-design-system-echarts` | `~/.claude/skills/pencil-ui-design-system-echarts` | `~/.agents/skills/pencil-ui-design-system-echarts` | active |
| photo-abstract-editorial | `skills/photo-abstract-editorial` | `~/.claude/skills/photo-abstract-editorial` | `~/.agents/skills/photo-abstract-editorial` | active |
| fantasy-life-force-portrait-photography | `skills/fantasy-life-force-portrait-photography` | `~/.claude/skills/fantasy-life-force-portrait-photography` | `~/.agents/skills/fantasy-life-force-portrait-photography` | active |
| 模板标签化尝试 | `skills/模板标签化尝试` | `~/.claude/skills/模板标签化尝试` | `~/.agents/skills/模板标签化尝试` | active |
| ppt-page-contract | `skills/ppt-page-contract` | `~/.claude/skills/ppt-page-contract` | `~/.agents/skills/ppt-page-contract` | active |
| ppt-master | `skills/ppt-master` | `~/.claude/skills/ppt-master` | `~/.agents/skills/ppt-master` | active |
| remotion-animation | `skills/remotion-animation` | `~/.claude/skills/remotion-animation` | `~/.agents/skills/remotion-animation` | active |
| scholar-paper-scraper | `skills/scholar-paper-scraper` | `~/.claude/skills/scholar-paper-scraper` | `~/.agents/skills/scholar-paper-scraper` | active |
| 自由的晶体 | `skills/自由的晶体` | `~/.claude/skills/自由的晶体` | `~/.agents/skills/自由的晶体` | active |
| 幻灯片审美导演 | `skills/幻灯片审美导演` | `~/.claude/skills/幻灯片审美导演` | `~/.agents/skills/幻灯片审美导演` | active |
| 晶体-顾问思维 | `skills/晶体-顾问思维` | `~/.claude/skills/晶体-顾问思维` | `~/.agents/skills/晶体-顾问思维` | active |
| 晶体-结构化表达 | `skills/晶体-结构化表达` | `~/.claude/skills/晶体-结构化表达` | `~/.agents/skills/晶体-结构化表达` | active |
| 晶体-单页版式 | `skills/晶体-单页版式` | `~/.claude/skills/晶体-单页版式` | `~/.agents/skills/晶体-单页版式` | active |
| 晶体-图表表达 | `skills/晶体-图表表达` | `~/.claude/skills/晶体-图表表达` | `~/.agents/skills/晶体-图表表达` | active |
| 晶体-图示模型 | `skills/晶体-图示模型` | `~/.claude/skills/晶体-图示模型` | `~/.agents/skills/晶体-图示模型` | active |
| 晶体-文字配色 | `skills/晶体-文字配色` | `~/.claude/skills/晶体-文字配色` | `~/.agents/skills/晶体-文字配色` | active |
| 晶体-工具效率 | `skills/晶体-工具效率` | `~/.claude/skills/晶体-工具效率` | `~/.agents/skills/晶体-工具效率` | active |
| 晶体-学习系统 | `skills/晶体-学习系统` | `~/.claude/skills/晶体-学习系统` | `~/.agents/skills/晶体-学习系统` | active |
| 罗耀 | `skills/罗耀` | `~/.claude/skills/罗耀` | `~/.agents/skills/罗耀` | active |
| 罗耀-学习路径 | `skills/罗耀-学习路径` | `~/.claude/skills/罗耀-学习路径` | `~/.agents/skills/罗耀-学习路径` | active |
| 罗耀-信息传达 | `skills/罗耀-信息传达` | `~/.claude/skills/罗耀-信息传达` | `~/.agents/skills/罗耀-信息传达` | active |
| 罗耀-空间平衡 | `skills/罗耀-空间平衡` | `~/.claude/skills/罗耀-空间平衡` | `~/.agents/skills/罗耀-空间平衡` | active |
| 罗耀-对比强调 | `skills/罗耀-对比强调` | `~/.claude/skills/罗耀-对比强调` | `~/.agents/skills/罗耀-对比强调` | active |
| 罗耀-形式构成 | `skills/罗耀-形式构成` | `~/.claude/skills/罗耀-形式构成` | `~/.agents/skills/罗耀-形式构成` | active |
| 罗耀-故事色彩 | `skills/罗耀-故事色彩` | `~/.claude/skills/罗耀-故事色彩` | `~/.agents/skills/罗耀-故事色彩` | active |
| screenshot | `skills/screenshot` | `~/.claude/skills/screenshot` | `~/.agents/skills/screenshot` | active |
| ui-ux-pro-max | `skills/ui-ux-pro-max` | `~/.claude/skills/ui-ux-pro-max` | `~/.agents/skills/ui-ux-pro-max` | active |
| video-to-pdf | `skills/video-to-pdf` | `~/.claude/skills/video-to-pdf` | `~/.agents/skills/video-to-pdf` | active |
| video-shots | `skills/video-shots` | `~/.claude/skills/video-shots` | `~/.agents/skills/video-shots` | active, reelbench-skills bundle |
| video-sync | `skills/video-sync` | `~/.claude/skills/video-sync` | `~/.agents/skills/video-sync` | active, reelbench-skills bundle |
| web-experience-cloner | `skills/web-experience-cloner` | `~/.claude/skills/web-experience-cloner` | `~/.agents/skills/web-experience-cloner` | active, pinned security-hardened copy |
| voxcpm | `skills/voxcpm` | `~/.claude/skills/voxcpm` | `~/.agents/skills/voxcpm` | active, local wrapper |
| wechat-mp-batch-exporter | `skills/wechat-mp-batch-exporter` | `~/.claude/skills/wechat-mp-batch-exporter` | `~/.agents/skills/wechat-mp-batch-exporter` | active, personal non-commercial upstream |
| x-article-draft-uploader | `skills/x-article-draft-uploader` | `~/.claude/skills/x-article-draft-uploader` | `~/.agents/skills/x-article-draft-uploader` | active, upstream directory normalized to frontmatter name |
| xmind-file | `skills/xmind-file` | `~/.claude/skills/xmind-file` | `~/.agents/skills/xmind-file` | active, official Xmind CLI skill |
| yichen-agent-memory | `skills/yichen-agent-memory` | `~/.claude/skills/yichen-agent-memory` | `~/.agents/skills/yichen-agent-memory` | active, yichen-skills bundle |
| yichen-asr | `skills/yichen-asr` | `~/.claude/skills/yichen-asr` | `~/.agents/skills/yichen-asr` | active, yichen-skills bundle router |
| yichen-bookmarks-export | `skills/yichen-bookmarks-export` | `~/.claude/skills/yichen-bookmarks-export` | `~/.agents/skills/yichen-bookmarks-export` | active, yichen-skills bundle |
| yichen-chatgpt-web-research | `skills/yichen-chatgpt-web-research` | `~/.claude/skills/yichen-chatgpt-web-research` | `~/.agents/skills/yichen-chatgpt-web-research` | active, yichen-skills bundle |
| yichen-content-archive | `skills/yichen-content-archive` | `~/.claude/skills/yichen-content-archive` | `~/.agents/skills/yichen-content-archive` | active, yichen-skills bundle |
| yichen-grok-consult | `skills/yichen-grok-consult` | `~/.claude/skills/yichen-grok-consult` | `~/.agents/skills/yichen-grok-consult` | active, Codex plugin 0.1.1 also installed |
| yichen-jianying-editor | `skills/yichen-jianying-editor` | `~/.claude/skills/yichen-jianying-editor` | `~/.agents/skills/yichen-jianying-editor` | active, yichen-skills bundle |
| yichen-mac-wechat-dual-open | `skills/yichen-mac-wechat-dual-open` | `~/.claude/skills/yichen-mac-wechat-dual-open` | `~/.agents/skills/yichen-mac-wechat-dual-open` | active, yichen-skills bundle |
| yichen-social-bookmarks-exporter | `skills/yichen-social-bookmarks-exporter` | `~/.claude/skills/yichen-social-bookmarks-exporter` | `~/.agents/skills/yichen-social-bookmarks-exporter` | active, deprecated compatibility entry |
| yichen-summary | `skills/yichen-summary` | `~/.claude/skills/yichen-summary` | `~/.agents/skills/yichen-summary` | active, yichen-skills bundle |
| yichen-unified-search | `skills/yichen-unified-search` | `~/.claude/skills/yichen-unified-search` | `~/.agents/skills/yichen-unified-search` | active, yichen-skills bundle |
| yichen-video-content | `skills/yichen-video-content` | `~/.claude/skills/yichen-video-content` | `~/.agents/skills/yichen-video-content` | active, yichen-skills bundle |
| yichen-volc-asr | `skills/yichen-volc-asr` | `~/.claude/skills/yichen-volc-asr` | `~/.agents/skills/yichen-volc-asr` | active, security review required before execution |
| yichen-web-research | `skills/yichen-web-research` | `~/.claude/skills/yichen-web-research` | `~/.agents/skills/yichen-web-research` | active, yichen-skills bundle router |
| yichen-wechat-local-vault | `skills/yichen-wechat-local-vault` | `~/.claude/skills/yichen-wechat-local-vault` | `~/.agents/skills/yichen-wechat-local-vault` | active, security review and explicit confirmation required |
| yichen-wechat-mp-batch-exporter | `skills/yichen-wechat-mp-batch-exporter` | `~/.claude/skills/yichen-wechat-mp-batch-exporter` | `~/.agents/skills/yichen-wechat-mp-batch-exporter` | active, canonical successor to legacy unprefixed entry |
| yichen-wechat-windows-reader | `skills/yichen-wechat-windows-reader` | `~/.claude/skills/yichen-wechat-windows-reader` | `~/.agents/skills/yichen-wechat-windows-reader` | active, yichen-skills bundle |
| yichen-wecom-local-vault | `skills/yichen-wecom-local-vault` | `~/.claude/skills/yichen-wecom-local-vault` | `~/.agents/skills/yichen-wecom-local-vault` | active, yichen-skills bundle |
| yichen-wecom-operations | `skills/yichen-wecom-operations` | `~/.claude/skills/yichen-wecom-operations` | `~/.agents/skills/yichen-wecom-operations` | active, yichen-skills bundle |
| yichen-x-slicer | `skills/yichen-x-slicer` | `~/.claude/skills/yichen-x-slicer` | `~/.agents/skills/yichen-x-slicer` | active, yichen-skills bundle |
| 可编辑PPTX生成 | `skills/可编辑PPTX生成` | `~/.claude/skills/可编辑PPTX生成` | `~/.agents/skills/可编辑PPTX生成` | active, portable copy |
| 数据权威索引 | `skills/数据权威索引` | `~/.claude/skills/数据权威索引` | `~/.agents/skills/数据权威索引` | active |
| 少授权模式 | `skills/少授权模式` | `~/.claude/skills/少授权模式` | `~/.agents/skills/少授权模式` | active |
| 进度更新模式 | `skills/进度更新模式` | `~/.claude/skills/进度更新模式` | `~/.agents/skills/进度更新模式` | active |
| 交互式学习系统 | `skills/交互式学习系统` | `~/.claude/skills/交互式学习系统` | `~/.agents/skills/交互式学习系统` | active |
| 会话封存 | `skills/会话封存` | `~/.claude/skills/会话封存` | `~/.agents/skills/会话封存` | active |
| 文件结构化方法论 | `skills/文件结构化方法论` | `~/.claude/skills/文件结构化方法论` | `~/.agents/skills/文件结构化方法论` | active |
| 杂志封面生图 | `skills/杂志封面生图` | `~/.claude/skills/杂志封面生图` | `~/.agents/skills/杂志封面生图` | active |
| 维特根斯坦文风 | `skills/维特根斯坦文风` | `~/.claude/skills/维特根斯坦文风` | `~/.agents/skills/维特根斯坦文风` | active |
| 文风分析 | `skills/文风分析` | `~/.claude/skills/文风分析` | `~/.agents/skills/文风分析` | active |
| 逻辑延续 | `skills/逻辑延续` | `~/.claude/skills/逻辑延续` | `~/.agents/skills/逻辑延续` | active |
| 商业本体论分析 | `skills/商业本体论分析` | `~/.claude/skills/商业本体论分析` | `~/.agents/skills/商业本体论分析` | active |
| 思考架构师 | `skills/思考架构师` | `~/.claude/skills/思考架构师` | `~/.agents/skills/思考架构师` | active |
| 方源梳理 PPT 文案 | `skills/方源梳理 PPT 文案` | `~/.claude/skills/方源梳理 PPT 文案` | `~/.agents/skills/方源梳理 PPT 文案` | active |
| 第一性原理 | `skills/第一性原理` | `~/.claude/skills/第一性原理` | `~/.agents/skills/第一性原理` | active |
| 爆款标题 | `skills/爆款标题` | `~/.claude/skills/爆款标题` | `~/.agents/skills/爆款标题` | active |
| 爆款开头 | `skills/爆款开头` | `~/.claude/skills/爆款开头` | `~/.agents/skills/爆款开头` | active |
| 五步写作法 | `skills/五步写作法` | `~/.claude/skills/五步写作法` | `~/.agents/skills/五步写作法` | active |
| 抄袭分析申诉 | `skills/抄袭分析申诉` | `~/.claude/skills/抄袭分析申诉` | `~/.agents/skills/抄袭分析申诉` | active |
| 公众号商业洞察 | `skills/公众号商业洞察` | `~/.claude/skills/公众号商业洞察` | `~/.agents/skills/公众号商业洞察` | active |
| 小红书敏感词检查 | `skills/小红书敏感词检查` | `~/.claude/skills/小红书敏感词检查` | `~/.agents/skills/小红书敏感词检查` | active |
| 爆款选题卡片 | `skills/爆款选题卡片` | `~/.claude/skills/爆款选题卡片` | `~/.agents/skills/爆款选题卡片` | active |
| 小红书标题重构 | `skills/小红书标题重构` | `~/.claude/skills/小红书标题重构` | `~/.agents/skills/小红书标题重构` | active |
| 观点生成 | `skills/观点生成` | `~/.claude/skills/观点生成` | `~/.agents/skills/观点生成` | active |
| 微信支付元器 | `skills/微信支付元器` | `~/.claude/skills/微信支付元器` | `~/.agents/skills/微信支付元器` | active |
| 微信聊天分析 | `skills/微信聊天分析` | `~/.claude/skills/微信聊天分析` | `~/.agents/skills/微信聊天分析` | active |
| 陈浪浪封面标题 | `skills/陈浪浪封面标题` | `~/.claude/skills/陈浪浪封面标题` | `~/.agents/skills/陈浪浪封面标题` | active |
| 口播逻辑链大纲 | `skills/口播逻辑链大纲` | `~/.claude/skills/口播逻辑链大纲` | `~/.agents/skills/口播逻辑链大纲` | active |
| 无幻觉追问 | `skills/无幻觉追问` | `~/.claude/skills/无幻觉追问` | `~/.agents/skills/无幻觉追问` | active |
| 爆款标题军火库 | `skills/爆款标题军火库` | `~/.claude/skills/爆款标题军火库` | `~/.agents/skills/爆款标题军火库` | active |
| 爆款开头军火库 | `skills/爆款开头军火库` | `~/.claude/skills/爆款开头军火库` | `~/.agents/skills/爆款开头军火库` | active |
| 阳人青文风 | `skills/阳人青文风` | `~/.claude/skills/阳人青文风` | `~/.agents/skills/阳人青文风` | active |
| 芒格认知顾问 | `skills/芒格认知顾问` | `~/.claude/skills/芒格认知顾问` | `~/.agents/skills/芒格认知顾问` | active |
| 不沉默文风 | `skills/不沉默文风` | `~/.claude/skills/不沉默文风` | `~/.agents/skills/不沉默文风` | active |
| 提示词迭代工坊 | `skills/提示词迭代工坊` | `~/.claude/skills/提示词迭代工坊` | `~/.agents/skills/提示词迭代工坊` | active |
| start-doing | `skills/start-doing` | `~/.claude/skills/start-doing` | `~/.agents/skills/start-doing` | active, 「开始做事」事务清单 skill（2026-11-10 新增；清单真源 `事务清单.md`，配置在 `~/.config/start-doing/config.json`） |

| gstack | `skills/gstack` | `~/.claude/skills/gstack` | `~/.agents/skills/gstack` | active, gstack bundle |
| gstack-autoplan | `skills/gstack-autoplan` | `~/.claude/skills/gstack-autoplan` | `~/.agents/skills/gstack-autoplan` | active, gstack bundle |
| gstack-benchmark | `skills/gstack-benchmark` | `~/.claude/skills/gstack-benchmark` | `~/.agents/skills/gstack-benchmark` | active, gstack bundle |
| gstack-benchmark-models | `skills/gstack-benchmark-models` | `~/.claude/skills/gstack-benchmark-models` | `~/.agents/skills/gstack-benchmark-models` | active, gstack bundle |
| gstack-browse | `skills/gstack-browse` | `~/.claude/skills/gstack-browse` | `~/.agents/skills/gstack-browse` | active, gstack bundle |
| gstack-canary | `skills/gstack-canary` | `~/.claude/skills/gstack-canary` | `~/.agents/skills/gstack-canary` | active, gstack bundle |
| gstack-careful | `skills/gstack-careful` | `~/.claude/skills/gstack-careful` | `~/.agents/skills/gstack-careful` | active, gstack bundle |
| gstack-claude | `skills/gstack-claude` | `~/.claude/skills/gstack-claude` | `~/.agents/skills/gstack-claude` | active, gstack bundle |
| gstack-context-restore | `skills/gstack-context-restore` | `~/.claude/skills/gstack-context-restore` | `~/.agents/skills/gstack-context-restore` | active, gstack bundle |
| gstack-context-save | `skills/gstack-context-save` | `~/.claude/skills/gstack-context-save` | `~/.agents/skills/gstack-context-save` | active, gstack bundle |
| gstack-cso | `skills/gstack-cso` | `~/.claude/skills/gstack-cso` | `~/.agents/skills/gstack-cso` | active, gstack bundle |
| gstack-design-consultation | `skills/gstack-design-consultation` | `~/.claude/skills/gstack-design-consultation` | `~/.agents/skills/gstack-design-consultation` | active, gstack bundle |
| gstack-design-html | `skills/gstack-design-html` | `~/.claude/skills/gstack-design-html` | `~/.agents/skills/gstack-design-html` | active, gstack bundle |
| gstack-design-review | `skills/gstack-design-review` | `~/.claude/skills/gstack-design-review` | `~/.agents/skills/gstack-design-review` | active, gstack bundle |
| gstack-design-shotgun | `skills/gstack-design-shotgun` | `~/.claude/skills/gstack-design-shotgun` | `~/.agents/skills/gstack-design-shotgun` | active, gstack bundle |
| gstack-devex-review | `skills/gstack-devex-review` | `~/.claude/skills/gstack-devex-review` | `~/.agents/skills/gstack-devex-review` | active, gstack bundle |
| gstack-document-generate | `skills/gstack-document-generate` | `~/.claude/skills/gstack-document-generate` | `~/.agents/skills/gstack-document-generate` | active, gstack bundle |
| gstack-document-release | `skills/gstack-document-release` | `~/.claude/skills/gstack-document-release` | `~/.agents/skills/gstack-document-release` | active, gstack bundle |
| gstack-freeze | `skills/gstack-freeze` | `~/.claude/skills/gstack-freeze` | `~/.agents/skills/gstack-freeze` | active, gstack bundle |
| gstack-guard | `skills/gstack-guard` | `~/.claude/skills/gstack-guard` | `~/.agents/skills/gstack-guard` | active, gstack bundle |
| gstack-health | `skills/gstack-health` | `~/.claude/skills/gstack-health` | `~/.agents/skills/gstack-health` | active, gstack bundle |
| gstack-investigate | `skills/gstack-investigate` | `~/.claude/skills/gstack-investigate` | `~/.agents/skills/gstack-investigate` | active, gstack bundle |
| gstack-ios-clean | `skills/gstack-ios-clean` | `~/.claude/skills/gstack-ios-clean` | `~/.agents/skills/gstack-ios-clean` | active, gstack bundle |
| gstack-ios-design-review | `skills/gstack-ios-design-review` | `~/.claude/skills/gstack-ios-design-review` | `~/.agents/skills/gstack-ios-design-review` | active, gstack bundle |
| gstack-ios-fix | `skills/gstack-ios-fix` | `~/.claude/skills/gstack-ios-fix` | `~/.agents/skills/gstack-ios-fix` | active, gstack bundle |
| gstack-ios-qa | `skills/gstack-ios-qa` | `~/.claude/skills/gstack-ios-qa` | `~/.agents/skills/gstack-ios-qa` | active, gstack bundle |
| gstack-ios-sync | `skills/gstack-ios-sync` | `~/.claude/skills/gstack-ios-sync` | `~/.agents/skills/gstack-ios-sync` | active, gstack bundle |
| gstack-land-and-deploy | `skills/gstack-land-and-deploy` | `~/.claude/skills/gstack-land-and-deploy` | `~/.agents/skills/gstack-land-and-deploy` | active, gstack bundle |
| gstack-landing-report | `skills/gstack-landing-report` | `~/.claude/skills/gstack-landing-report` | `~/.agents/skills/gstack-landing-report` | active, gstack bundle |
| gstack-learn | `skills/gstack-learn` | `~/.claude/skills/gstack-learn` | `~/.agents/skills/gstack-learn` | active, gstack bundle |
| gstack-make-pdf | `skills/gstack-make-pdf` | `~/.claude/skills/gstack-make-pdf` | `~/.agents/skills/gstack-make-pdf` | active, gstack bundle |
| gstack-office-hours | `skills/gstack-office-hours` | `~/.claude/skills/gstack-office-hours` | `~/.agents/skills/gstack-office-hours` | active, gstack bundle |
| gstack-open-gstack-browser | `skills/gstack-open-gstack-browser` | `~/.claude/skills/gstack-open-gstack-browser` | `~/.agents/skills/gstack-open-gstack-browser` | active, gstack bundle |
| gstack-pair-agent | `skills/gstack-pair-agent` | `~/.claude/skills/gstack-pair-agent` | `~/.agents/skills/gstack-pair-agent` | active, gstack bundle |
| gstack-plan-ceo-review | `skills/gstack-plan-ceo-review` | `~/.claude/skills/gstack-plan-ceo-review` | `~/.agents/skills/gstack-plan-ceo-review` | active, gstack bundle |
| gstack-plan-design-review | `skills/gstack-plan-design-review` | `~/.claude/skills/gstack-plan-design-review` | `~/.agents/skills/gstack-plan-design-review` | active, gstack bundle |
| gstack-plan-devex-review | `skills/gstack-plan-devex-review` | `~/.claude/skills/gstack-plan-devex-review` | `~/.agents/skills/gstack-plan-devex-review` | active, gstack bundle |
| gstack-plan-eng-review | `skills/gstack-plan-eng-review` | `~/.claude/skills/gstack-plan-eng-review` | `~/.agents/skills/gstack-plan-eng-review` | active, gstack bundle |
| gstack-plan-tune | `skills/gstack-plan-tune` | `~/.claude/skills/gstack-plan-tune` | `~/.agents/skills/gstack-plan-tune` | active, gstack bundle |
| gstack-qa | `skills/gstack-qa` | `~/.claude/skills/gstack-qa` | `~/.agents/skills/gstack-qa` | active, gstack bundle |
| gstack-qa-only | `skills/gstack-qa-only` | `~/.claude/skills/gstack-qa-only` | `~/.agents/skills/gstack-qa-only` | active, gstack bundle |
| gstack-retro | `skills/gstack-retro` | `~/.claude/skills/gstack-retro` | `~/.agents/skills/gstack-retro` | active, gstack bundle |
| gstack-review | `skills/gstack-review` | `~/.claude/skills/gstack-review` | `~/.agents/skills/gstack-review` | active, gstack bundle |
| gstack-scrape | `skills/gstack-scrape` | `~/.claude/skills/gstack-scrape` | `~/.agents/skills/gstack-scrape` | active, gstack bundle |
| gstack-setup-browser-cookies | `skills/gstack-setup-browser-cookies` | `~/.claude/skills/gstack-setup-browser-cookies` | `~/.agents/skills/gstack-setup-browser-cookies` | active, gstack bundle |
| gstack-setup-deploy | `skills/gstack-setup-deploy` | `~/.claude/skills/gstack-setup-deploy` | `~/.agents/skills/gstack-setup-deploy` | active, gstack bundle |
| gstack-setup-gbrain | `skills/gstack-setup-gbrain` | `~/.claude/skills/gstack-setup-gbrain` | `~/.agents/skills/gstack-setup-gbrain` | active, gstack bundle |
| gstack-ship | `skills/gstack-ship` | `~/.claude/skills/gstack-ship` | `~/.agents/skills/gstack-ship` | active, gstack bundle |
| gstack-skillify | `skills/gstack-skillify` | `~/.claude/skills/gstack-skillify` | `~/.agents/skills/gstack-skillify` | active, gstack bundle |
| gstack-spec | `skills/gstack-spec` | `~/.claude/skills/gstack-spec` | `~/.agents/skills/gstack-spec` | active, gstack bundle |
| gstack-sync-gbrain | `skills/gstack-sync-gbrain` | `~/.claude/skills/gstack-sync-gbrain` | `~/.agents/skills/gstack-sync-gbrain` | active, gstack bundle |
| gstack-unfreeze | `skills/gstack-unfreeze` | `~/.claude/skills/gstack-unfreeze` | `~/.agents/skills/gstack-unfreeze` | active, gstack bundle |
| gstack-upgrade | `skills/gstack-upgrade` | `~/.claude/skills/gstack-upgrade` | `~/.agents/skills/gstack-upgrade` | active, gstack bundle |

## Excluded Runtime Directories

| Runtime item | Reason |
| --- | --- |
| `~/.codex/skills/.system` | Codex-managed system skills. |
| `~/.codex/skills/codex-primary-runtime` | Bundled runtime skills. |
| `~/.claude/skills/chart-picker.backup-20260423-032707` | Historical backup; moved out of the live skill set by sync. |

官方 dbskill（`dbs`、`dbs-*`）和 qwskill（`qws`、`qws-*`）不在本项目 `skills/` 里维护，分别由 `npx skills add dontbesilent2025/dbskill -g --all` 和 `npx skills add QianWenFlow/qwskill -g` 安装到 `~/.agents/skills/`，同步脚本和校验脚本都会跳过它们。
