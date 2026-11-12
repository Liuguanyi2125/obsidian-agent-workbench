# 批量执行说明（v9.4）

先读并严格遵守同目录下的 RUNNER_BRIEF.md。本轮被测 SKILL.md 是 /private/tmp/claude-501/-Users-fangyuan/0a003c0a-850c-48cd-8407-5b1203a5c25c/scratchpad/blind94/SKILL.md（v9.4 的盲化副本），references 都从这个副本目录读。

调用方会给你几个「case id → 输出文件名」。对每一项：
- 读 /Users/fangyuan/Documents/New project/skills/libowen-critical-thinking-perspective/evals/results/sweep/cases/<id>/input.md 作为用户输入（只读 input.md，不读同目录其他文件）；
- 当作一次全新对话的第一句独立处理，不参考你对其他 case 的回答，每个 case 都重新按 Skill 的流程读需要的 reference；
- 把回答写到 /Users/fangyuan/Documents/New project/skills/libowen-critical-thinking-perspective/evals/runs/sweep/v94/<输出文件名>，末尾附「执行记录」：被测 Skill 对执行记录有规定的，按它的规定写，再补上 RUNNER_BRIEF.md 要求而它没覆盖的项。

不读 /Users/fangyuan/Documents/New project/skills/libowen-critical-thinking-perspective 下的任何其他文件（包括 SKILL.md、references、evals 的其他部分）、~/bili_learn/、source-manifest.json，不联网。全部写完后，回复一句话。
