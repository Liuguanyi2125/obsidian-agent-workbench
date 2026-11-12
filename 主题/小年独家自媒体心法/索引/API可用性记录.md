# Qwen 3.7 Plus API 可用性记录

最近生成时间：2026-06-22T06:55:58.867Z

## 当前结论

- 当前目标还没有完成时，原因是仍有课时缺 Qwen 3.7 Plus 视频理解。
- 当前视频理解模型：qwen3.7-plus
- 本机 `Shandianshuo` 配置中存在 qwen provider，但 qwen `api_key` 没有可用候选值。

## 最近检测记录

- 2026-06-22T06:11:42.145Z｜/Users/fangyuan/Documents/New project 5/.env.local｜qwen3.6-plus-2026-04-02｜不可用：AllocationQuota.FreeTierOnly
- 2026-06-22T06:11:41.678Z｜/Users/fangyuan/Documents/New project 5/.env.local.bak-20260528-165447｜qwen3.6-plus-2026-04-02｜不可用：AllocationQuota.FreeTierOnly
- 2026-06-22T06:11:42.145Z｜/Users/fangyuan/Documents/New project 5/.env.local｜qwen3.6-plus-2026-04-02｜不可用：AllocationQuota.FreeTierOnly

## 恢复后动作

运行：

```bash
cd /Users/fangyuan/Documents/北冥文案
QWEN36_MODEL=qwen3.7-plus DASHSCOPE_ENV=/Users/fangyuan/Documents/New\ project\ 5/.env.local node outputs/xiaonian-selfmedia-course/tools/06_resume_qwen36_and_build.cjs
```
