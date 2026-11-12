# 批量回归执行说明（v9.0）

先读并严格遵守同目录下的 RUNNER_BRIEF.md（被测 SKILL.md 为调用方指定的路径；没指定时为 /Users/fangyuan/Documents/New project/skills/libowen-critical-thinking-perspective/SKILL.md）。

调用方会给你几个「case id → 输出文件名」。对每一项：
- 读 evals/results/sweep/cases/<id>/input.md 作为用户输入（只读 input.md，不读同目录其他文件）；
- 当作一次全新对话的第一句独立处理，不参考你对其他 case 的回答，每个 case 都重新按 Skill 的流程读需要的 reference；
- 把回答写到 evals/runs/sweep/v90/<输出文件名>，末尾附「执行记录」。

以上路径都相对于 Skill 目录。不读 evals/ 下其他文件、~/bili_learn/、references/sources/source-manifest.json，不联网。全部写完后，回复一句话。
