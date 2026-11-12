# 批量回归执行说明

先读并严格遵守同目录下的 RUNNER_BRIEF.md（被测 SKILL.md 为 /Users/fangyuan/Documents/New project/skills/libowen-critical-thinking-perspective/SKILL.md）。

调用方会给你几个 case id。对每个 id：
- 读 evals/results/sweep/cases/<id>/input.md 作为用户输入；
- 当作一次全新对话的第一句独立处理，不参考你对其他 case 的回答；
- 把回答写到 evals/runs/sweep/v81b/<id>.md，末尾附「执行记录」。

以上路径都相对于 Skill 目录。全部写完后，回复一句话。
