---
aliases:
  - dontbesilent问题-DBS-Q-ClaudeCode和Codex能否共用文件夹
tags:
  - 主题
  - dontbesilent
  - 问题节点
created: 2026-04-28
---

# DBS-Q-ClaudeCode和Codex能否共用文件夹

上级：[[主题/dontbesilent/问题库|问题库]]

来源分区：Agent工作台

## 问题

Claude Code 和 Codex 能不能共用同一个项目文件夹？

## 回答

可以，而且应共用项目真源，避免复制两份资产。

## 可执行结论

运行目录只放桥接，长期逻辑留在项目内。

## 相关节点

- [[主题/dontbesilent/DBS原子补丁/DBS-ClaudeCode和Codex共用项目真源|DBS-ClaudeCode和Codex共用项目真源]]
- [[主题/dontbesilent/DBS原子补丁/DBS-运行目录只放薄桥接|DBS-运行目录只放薄桥接]]

## 精准原文

> 有了，对吧？你不可能非要里面复制粘贴一千次，对吧？这是一个问题。所以呢，我说AI能操控文件，我们就可以让AI来干成这个事，对吧？让AI干成这个事的过程当中呢，我发现用来安装Claude Code的那个tree，它竟然也能干，对吧？那就提出了几个问题，就说为什么，这，这两个之间有什么区别，对吧？然后我们开始讲这个Claude Code，说这个APP版的这个AI产品和这个网页版的AI产品都做不到，核心是因为系统没给它权限，，浏览器没给它权限，以及iOS的安卓系统也没有给它权限，所以你模型再聪明也没有用，最多它跟你说你应该写，比如说你平时那个比如说Claude Code装不上，你是不是问什么豆包或ChatGPT说怎么装，它是不是给你一个命令，然后让你把那个命令粘贴到终端里面自己去执行，对吧？很明显就是因为它没有权限嘛
>
> 来源：第三天，`outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/days/03-第三天-FULL_TRANSCRIPT.txt`

> 对大模型来说，写方案是一个极难的事情，但是写代码简单得多得多。然后，然后最后说，但是，就即便这两个派系，无论是Claude那个派系还是Claude Code的这个派系，其实我觉得都不太适合大家日常工作。我推荐的就是你装一个OpenAI，这个免费的软件，对吧？大概率不需要开会员，然后Windows和Mac都有，然后再装Claude Code，就完事了。好，接下来就开始涉及到一些这个跟自媒体相关的东西。但是我觉得我，我，我的意思是，我只是拿出来提了几个例子，我觉得核心还是要理解这个工具本身。比如说，比如说有人会问，问，问，问一个问题，他说我有一篇一百多篇文章，，我怎么能喂给Claude Code，能不能一次性分析完？好，就算分析完了，分析个什么东西呢？我下次怎么能解决呢？那我们说表面上它是一个关于AI科普的问题，实
>
> 来源：第三天，`outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/days/03-第三天-FULL_TRANSCRIPT.txt`

> 现在我们时间回头到二零二三年，我们知道都没限制了，我们内部工程师发现了我这个 AI 其实可以写这个指令，对吧？那接下来你是不是就考虑把它塞到终端里了，塞到终端里面大概率不就长 Claude Code 这个样子，对吧？因为 Codex 那个应该是后面才出来的嘛，对吧？包括谷歌的这个 Gemini 这个东西，它也是这样，对吧？它都在这个，这个命令行里面，然后你说 Gemini 就是 Gemini，你说 Claude 就是 Claude，你说 Claude 就是 Claude Code了，对吧？然后这个 Grok 的那个叫，好像叫 Grok Builder 还是 Grok Something，下周也要发布了，对吧？这是大家共同的选择。然后我们说这个叫 CLI 体系，CL-LI 叫 command line inter
>
> 来源：第三天，`outputs/elevenlabs/transcripts/dbs-offline-course-20260424-20260426/days/03-第三天-FULL_TRANSCRIPT.txt`
