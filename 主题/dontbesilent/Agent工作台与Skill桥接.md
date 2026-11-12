---
aliases:
  - dontbesilent-Agent工作台与Skill桥接
tags:
  - 主题
  - dontbesilent
  - 最终版
created: 2026-04-28
---

# Agent工作台与Skill桥接

上级：[[主题/dontbesilent/全量知识点索引|全量知识点索引]]

工作台不是一个软件界面，而是一套文件结构：项目规则、权威索引、Skill 源文件、桥接文件、生成产物和复盘记录共同组成 Agent 的工作环境。

## 项目文件夹就是边界

课程反复强调：先进入项目文件夹，再启动 Agent。

原因很简单：Agent 会读写文件。如果没有边界，它会把文件写到随机目录；如果有明确项目文件夹，它就知道当前任务属于哪个项目。

项目文件夹至少应该承担四件事：

- 保存本项目资料。
- 保存项目级规则。
- 保存长期 Skill 真源。
- 保存生成产物和复盘结果。

更深一层的原因是：上下文工程依赖大量可维护文件。如果文件只能由人手动创建、手动归类、手动更新十几个引用点，知识库很快就会过期。项目文件夹要让 AI 能创建、拆分、重命名、互链和回填，Obsidian 再负责让人看见这些结构。

## 项目级系统提示词

项目级系统提示词和聊天智能体提示词不同。

聊天智能体常写“你是谁”，项目级提示词更应该写：

- 先读哪个索引。
- 文件应该放哪里。
- 哪些文件是权威。
- 怎样处理用户已有修改。
- 怎样调用 Skill。
- 怎样验收输出。
- 哪些事不能擅自做。

它不是角色设定，而是工作协议。

## 为什么不能只按官方 Skill 目录来

官方目录能让工具识别 Skill，但不等于适合作为长期维护位置。

如果你同时使用多个 Agent，会出现：

- Claude Code 运行目录一份 Skill。
- Codex 运行目录一份 Skill。
- 项目文件夹里可能还有一份。
- 三份内容可能互相不一致。
- AI 改了一份，另一份忘记同步。

这就是“运行目录变成真源”的危险。

## 薄桥接结构

课程推荐的结构是：

```text
项目内部：
  skills/某个-skill/SKILL.md     <- 真源

Claude Code 运行目录：
  某个-skill/SKILL.md            <- 薄桥接，只指向真源

Codex 运行目录：
  某个-skill/SKILL.md            <- 薄桥接，只指向真源
```

桥接 Skill 可以只有名称、描述和真实路径。Agent 先通过桥接被唤起，再去读项目里的真源。

这样做的好处：

- 只维护一份长期逻辑。
- 两个 Agent 调用同一套方法。
- 项目结束后可以整体归档。
- 运行目录可以随时重建。

## 工作台迁移真正做什么

工作台迁移不是简单搬家，而是重建环境。

它应该检查：

- 项目里有没有规则文件。
- Claude Code 和 Codex 是否都能读到规则。
- Skill 真源在哪里。
- 运行目录里是否已有旧 Skill。
- 需要创建哪些桥接文件。
- 哪些目录是生成目录，不应该成为真源。

迁移完成后，两个 Agent 看到的是同一个项目，而不是两个互相复制的项目。

## 更新机制的现实问题

自动更新并不总可靠。

一次性安装命令通常只是下载文件，不会自动更新。Marketplace 类机制可能在窗口启动时检查更新，但依赖网络、版本号、重新打开窗口和工具实现。

所以关键 Skill 不应该依赖“它可能会自动更新”。更稳的是：

- 保留项目真源。
- 手动运行同步脚本或迁移 Skill。
- 更新后检查桥接目录。
- 重要改动留版本记录。

## 和 SOURCE_OF_TRUTH 的关系

权威索引解决“资料去哪找”。Skill 解决“任务怎么做”。两者应该配合：

- 项目规则要求 Agent 找资料前先读权威索引。
- Skill 在执行时引用权威索引确认来源。
- 新产物生成后回写权威索引。


## DBS 线下课原文

以下片段来自 DBS 线下课 4.24-4.26 三天完整录音转写，已替代本节点原先引用的 don 哥 4.24 转写原文。这里保留 1-3 段最贴近本节点的完整段落；更多原文见下方 DBS 线下课补丁。

### DBS-ClaudeCode和Codex共用项目真源

补丁页：[[主题/dontbesilent/DBS原子补丁/DBS-ClaudeCode和Codex共用项目真源|DBS-ClaudeCode和Codex共用项目真源]]

> 因为 Codex 那个应该是后面才出来的嘛，对吧？包括谷歌的这个 Gemini 这个东西，它也是这样，对吧？它都在这个，这个命令行里面，然后你说 Gemini 就是 Gemini，你说 Claude 就是 Claude，你说 Claude 就是 Claude Code了，对吧？然后这个 Grok 的那个叫，好像叫 Grok Builder 还是 Grok Something，下周也要发布了，对吧？
>
> 来源：第三天，`outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/days/03-第三天-FULL_TRANSCRIPT.txt`

### DBS-运行目录只放薄桥接

补丁页：[[主题/dontbesilent/DBS原子补丁/DBS-运行目录只放薄桥接|DBS-运行目录只放薄桥接]]

> 真实文件，桥接文件也做完了，你看，对吧？这个，这个 Cloud Code 和 Codex 里面都有，对吧？它总共做了四个，对吧？这个其中，哦四个里面三个是，三个是 skill，对吧？一个 skill 是真的，两个 skill 是桥接的假的，测试文件，对。
>
> 来源：第三天，`outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/days/03-第三天-FULL_TRANSCRIPT.txt`

### DBS-不要复制两份项目资产

补丁页：[[主题/dontbesilent/DBS原子补丁/DBS-不要复制两份项目资产|DBS-不要复制两份项目资产]]

> 啊，对吧，这个，这个就是最真实的情况啊。 好，然后没有了。 好，大家这块还，还有问题吗？这个就是跟你日常那个使用什么写万没，没有直接关系的，它就是一个那个算工程上的基础知识。对，但是你不知道有会出问题。
>
> 来源：第三天，`outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/days/03-第三天-FULL_TRANSCRIPT.txt`


## PPT 课件补充

这些补充来自 dontbesilent 4 月杭州线下课 PPT。PPT 用作模型、公式和页码证据；截图均为本地 PNG 位图，不包含可编辑幻灯片元件。完整页码见 [[原始资料/dontbesilent杭州线下课PPT/课件页码索引|课件页码索引]]。

### PPT 第 350、360 页

补强点：之前 PPT 梳理过的规则应沉淀为方法论文档，再被 Agent 工作台调用。

课件原文摘录：我们之前的 PPT 梳理过的规则；总之，我有一份方法论文档。

截图：[[附件/dontbesilent杭州线下课PPT/slide-350.png]]、[[附件/dontbesilent杭州线下课PPT/slide-360.png]]

### PPT 第 370、374、376、377、389 页

补强点：Skill 需要持续迭代，桥接目录不是长期真源。

课件原文摘录：迭代 Claude Code skills；第 23 页 PPT：有没有发现漏了什么？

截图：[[附件/dontbesilent杭州线下课PPT/slide-370.png]]、[[附件/dontbesilent杭州线下课PPT/slide-374.png]]、[[附件/dontbesilent杭州线下课PPT/slide-376.png]]、[[附件/dontbesilent杭州线下课PPT/slide-377.png]]、[[附件/dontbesilent杭州线下课PPT/slide-389.png]]


## DBS 线下课补丁

这些补丁来自 DBS 线下课 4.24-4.26。它们不替代本节点，而是把本节点拆到更细的操作层；每个补丁页都保留「精准原文」。

| DBS 原子补丁 | 核心判断 | 触发条件 |
|---|---|---|
| [[主题/dontbesilent/DBS原子补丁/DBS-ClaudeCode和Codex共用项目真源]] | Claude Code 和 Codex 应共用同一个项目文件夹和同一套真源文件。 | 需要两个 Agent 协作处理同一项目。 |
| [[主题/dontbesilent/DBS原子补丁/DBS-运行目录只放薄桥接]] | Claude / Codex 运行目录不应维护长期逻辑，只放指向项目真源的薄桥接。 | 跨工具共享 Skill。 |
| [[主题/dontbesilent/DBS原子补丁/DBS-不要复制两份项目资产]] | 复制两份项目会让规则、Skill 和产物逐渐分叉。 | 为了两个工具分别建目录。 |
| [[主题/dontbesilent/DBS原子补丁/DBS-启动目录决定Agent能看见什么]] | 从哪个目录启动 Agent，决定它默认能读写哪些文件。 | 使用 Claude Code 或 Codex 做项目任务。 |
| [[主题/dontbesilent/DBS原子补丁/DBS-找到文件不代表按权威路径找]] | Agent 最后找到文件，不代表它按正确路径工作。 | 它用 find 找到了目标，但没先读索引。 |
| [[主题/dontbesilent/DBS原子补丁/DBS-排版规则也是项目执行约束]] | 中文排版规则不是审美偏好，而是项目里可执行的输出约束。 | 多人或多 Agent 写同一知识库。 |
| [[主题/dontbesilent/DBS原子补丁/DBS-权威索引用来约束找文件]] | SOURCE_OF_TRUTH 的作用是告诉 Agent 哪些文件和产物才是权威。 | 项目文件越来越多。 |
| [[主题/dontbesilent/DBS原子补丁/DBS-规则歧义要用语言哲学消除]] | 规则文档效果差，常常不是规则不够多，而是关键词有歧义。 | Agent 反复误解项目规则。 |
| [[主题/dontbesilent/DBS原子补丁/DBS-项目规则定义做事方式]] | 项目级规则文件不是人格设定，而是规定找资料、写文件和验收的做事方式。 | 建立长期项目工作台。 |






<!-- DBS612-614-SUPPLEMENT:START -->
## DBS612-614 查漏补缺

这批补充来自 6.12-6.14 的新录音，用于补足本节点在反共识、AI 协作、短视频实操或 Agent 工作台上的新细节。

| 查漏补缺节点 | 核心判断 |
|---|---|
| [[主题/dontbesilent/DBS612-614查漏补缺/DBS612-项目级系统提示词定义协作方式]] | 项目级系统提示词不是聊天技巧，而是规定 Agent 如何读取、写入、验证和协作。 |
<!-- DBS612-614-SUPPLEMENT:END -->
