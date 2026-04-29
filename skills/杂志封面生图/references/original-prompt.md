# don哥杂志封面生图

来源：dontbesilent AI 课提示词与 Skill 资料本地真源。

- 原始 JSON：`outputs/elevenlabs/transcripts/20260425-course-stt/source-cache/AI课提示词资料-原文.json`
- 行号范围：781-1119

---

# 杂志封面生图 Skill

**更新日期**：2026-03-15
**版本**：v1.1

当用户需要生成杂志封面风格的图片时，使用本 skill。专门用于生成黑白极简、高对比度的杂志封面设计。

**重要**：
- 一次生成 2 张不同风格的图片（数据可视化 + 抽象线条）
- 用户必须明确选择图片比例
- 用户必须提供文本内容或核心概念

---

## 触发条件

- 用户说「生成杂志封面」
- 用户说「做一个杂志封面」
- 用户说「杂志风格的图片」
- 用户说 `/杂志封面`
- 用户提到「Bloomberg Businessweek 风格」或「纽约时报杂志风格」

---

## API 配置

### API Key 获取

**方式 1：从文件读取（推荐）**
```bash
# 从 API_Keys.md 读取
API_KEY=$(grep -A 6 "## 豆包 AI API" "03-工具与效率/API_Keys.md" | sed -n '2p' | sed 's/.*: //')
```

**方式 2：使用环境变量（备选）**
```bash
# 使用环境变量
API_KEY=$DOUBAO_API_KEY
```

### API 端点

- **Base URL**：`https://ark.cn-beijing.volces.com/api/v3`
- **模型**：`doubao-seedream-4-5-251128`
- **认证方式**：请求头 `Authorization: Bearer $API_KEY`

---

## 工作流程

### 第一步：接收用户需求并强制选择图片比例

**重要**：用户必须明确选择图片比例，否则不能继续生成。

**预设图片比例选项**（4 个）：

| 选项 | 用途 | 比例 | 尺寸（像素） | 说明 |
|------|------|------|-------------|------|
| 1 | 微信公众号首图 | 2.35:1 | 2944 × 1253 | 头条文章封面 |
| 2 | 微信公众号次图 | 1:1 | 2048 × 2048 | 非头条文章封面 |
| 3 | 推特文章封面 | 5:2 | 3040 × 1216 | Twitter/X 文章封面 |
| 4 | 小红书封面 | 3:4 | 1728 × 2304 | 小红书笔记封面 |

**工作流程**：

1. **检查用户是否指定了图片比例**
   - 如果用户说「生成杂志封面」但没有指定比例 → 反问用户选择比例
   - 如果用户说「生成微信公众号首图」→ 自动选择选项 1
   - 如果用户说「生成小红书封面」→ 自动选择选项 4

2. **反问话术**（当用户未指定比例时）：
   ```
   好的，我来帮你生成杂志封面。请先选择图片比例：

   1. 微信公众号首图（2.35:1，2944×1253）
   2. 微信公众号次图（1:1，2048×2048）
   3. 推特文章封面（5:2，3040×1216）
   4. 小红书封面（3:4，1728×2304）

   请回复数字 1-4 选择比例。
   ```

3. **收集文本内容**：
   - 用户必须提供文本内容或核心概念
   - 如果用户没有提供，询问：「请提供你想要表达的核心概念或文本内容」

### 第二步：提取核心概念

**重要**：不要直接渲染完整文字段落，而是提取核心概念和关键词。

**提取原则**：
1. **核心概念**：用一句话概括主题（如「工具陷阱 vs 简单执行」）
2. **关键词**：提取 3-5 个关键词（如「工具、执行、手机、爆火」）
3. **数据对比**：如果有数据，提取对比关系（如「1 vs 100+」）

**示例**：

| 用户输入 | 核心概念 | 关键词 |
|---------|---------|--------|
| 即便是非常有经验的创作者，在工具丰富的时候，也会沉迷在工具上发力……实际上我第一条爆火的短视频，拍摄、剪辑、发布，全用的手机 | 工具陷阱 vs 简单执行 | 工具、执行、手机、爆火、1 vs 100+ |
| 两套写作系统：推文是即兴的，文稿是系统化的 | 即兴 vs 系统 | 推文、文稿、71 vs 1785 |
| 商业模式在短视频中的使用频率是推文的 9.5 倍 | 商业模式的重要性 | 商业模式、9.5×、短视频、推文 |

### 第三步：生成 2 张不同风格的图片

**固定生成 2 个版本**：
1. **版本 1：数据可视化风格**
2. **版本 3：抽象线条风格**

#### 版本 1：数据可视化风格

**Prompt 模板**：
```
Pure black background, bold editorial magazine cover design, pure black and white only, ultra-high contrast, brutalist graphic design, Swiss International Typographic Style. Create a data visualization poster: show two numbers in massive typography - [数字1] (representing simplicity) versus [数字2] (representing tool complexity). Use horizontal bar charts below each number. Left side: single short bar labeled [关键词1]. Right side: many overlapping bars labeled [关键词2/关键词3/关键词4]. Bottom text in Chinese: [核心概念]. Minimal, clean, high impact.
```

**参数替换规则**：
- `[数字1]`：简单的一方（如「1」）
- `[数字2]`：复杂的一方（如「100+」）
- `[关键词1]`：简单的关键词（如「手机」）
- `[关键词2/关键词3/关键词4]`：复杂的关键词（如「电脑/相机/剪映/Agent/大模型」）
- `[核心概念]`：核心概念（如「工具陷阱」）

**示例**（工具陷阱）：
```
Pure black background, bold editorial magazine cover design, pure black and white only, ultra-high contrast, brutalist graphic design, Swiss International Typographic Style. Create a data visualization poster: show two numbers in massive typography - 1 (representing simplicity) versus 100+ (representing tool complexity). Use horizontal bar charts below each number. Left side: single short bar labeled 手机. Right side: many overlapping bars labeled 电脑/相机/剪映/Agent/大模型. Bottom text in Chinese: 工具陷阱. Minimal, clean, high impact.
```

#### 版本 3：抽象线条风格

**Prompt 模板**：
```
Pure black background, editorial magazine cover, pure black and white, ultra-high contrast. Create abstract visual metaphor: top half shows dense overlapping horizontal lines (representing [复杂概念]), bottom half shows single clean horizontal line (representing [简单概念]). Massive Chinese typography overlaid: [关键词1] (top) and [关键词2] (bottom). Inspired by minimalist data visualization, brutalist design, maximum visual impact.
```

**参数替换规则**：
- `[复杂概念]`：复杂的一方（如「tool complexity」）
- `[简单概念]`：简单的一方（如「simplicity」）
- `[关键词1]`：复杂的关键词（如「工具」）
- `[关键词2]`：简单的关键词（如「执行」）

**示例**（工具陷阱）：
```
Pure black background, editorial magazine cover, pure black and white, ultra-high contrast. Create abstract visual metaphor: top half shows dense overlapping horizontal lines (representing tool complexity), bottom half shows single clean horizontal line (representing simplicity). Massive Chinese typography overlaid: 工具 (top) and 执行 (bottom). Inspired by minimalist data visualization, brutalist design, maximum visual impact.
```

### 第四步：调用 API 生成图片

**根据用户选择的比例，使用对应的尺寸参数**：

| 选项 | 用途 | size 参数 |
|------|------|-----------|
| 1 | 微信公众号首图 | `"2944x1253"` |
| 2 | 微信公众号次图 | `"2048x2048"` |
| 3 | 推特文章封面 | `"3040x1216"` |
| 4 | 小红书封面 | `"1728x2304"` |

**调用流程**：
1. 先生成版本 1（数据可视化）
2. 再生成版本 3（抽象线条）
3. 两次调用可以并行执行

**调用示例**（以微信公众号次图为例）：

```bash
# 版本 1：数据可视化
curl -X POST "https://ark.cn-beijing.volces.com/api/v3/images/generations" \
  -H "Authorization: Bearer $DOUBAO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "doubao-seedream-4-5-251128",
    "prompt": "[版本1的完整prompt]",
    "sequential_image_generation": "disabled",
    "response_format": "url",
    "size": "2048x2048",
    "stream": false,
    "watermark": true
  }'

# 版本 3：抽象线条
curl -X POST "https://ark.cn-beijing.volces.com/api/v3/images/generations" \
  -H "Authorization: Bearer $DOUBAO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "doubao-seedream-4-5-251128",
    "prompt": "[版本3的完整prompt]",
    "sequential_image_generation": "disabled",
    "response_format": "url",
    "size": "2048x2048",
    "stream": false,
    "watermark": true
  }'
```

### 第五步：下载并保存图片

**保存根目录**：
```
/Users/dontbesilent/Library/Mobile Documents/com~apple~CloudDocs/claude code/豆包 AI 生图/
```

**目录结构**：按日期创建子文件夹，图片保存到对应日期的子文件夹中：
```
豆包 AI 生图/
├── 2026-02-16/
│   ├── 2026-02-16_工具陷阱_v1数据可视化_微信次图.jpeg
│   └── 2026-02-16_工具陷阱_v3抽象线条_微信次图.jpeg
├── 2026-03-15/
│   ├── 2026-03-15_知识库天花板_v1数据可视化_微信首图.jpeg
│   └── 2026-03-15_知识库天花板_v3抽象线条_微信首图.jpeg
```

**命名规范**：
- 使用日期前缀：`YYYY-MM-DD_`
- 使用简短描述：取核心概念前 10 个字符
- 添加版本标识：`_v1数据可视化` 或 `_v3抽象线条`
- 添加比例标识：
  - 微信公众号首图：`_微信首图`
  - 微信公众号次图：`_微信次图`
  - 推特文章封面：`_推特`
  - 小红书封面：`_小红书`
- 文件格式：`.jpeg`

**下载命令**：
```bash
# 创建日期子文件夹（如果不存在）
mkdir -p "/Users/dontbesilent/Library/Mobile Documents/com~apple~CloudDocs/claude code/豆包 AI 生图/2026-02-16"

# 下载版本 1
curl -o "/Users/dontbesilent/Library/Mobile Documents/com~apple~CloudDocs/claude code/豆包 AI 生图/2026-02-16/2026-02-16_工具陷阱_v1数据可视化_微信次图.jpeg" \
  "[图片URL1]"

# 下载版本 3
curl -o "/Users/dontbesilent/Library/Mobile Documents/com~apple~CloudDocs/claude code/豆包 AI 生图/2026-02-16/2026-02-16_工具陷阱_v3抽象线条_微信次图.jpeg" \
  "[图片URL3]"
```

### 第六步：展示给用户

**重要**：生成完成后只报告文件路径，**不要打开浏览器或预览图片**。

**展示格式**：

```
✅ 杂志封面生成成功！已生成 2 张不同风格的图片。

核心概念：工具陷阱 vs 简单执行
关键词：工具、执行、手机、爆火、1 vs 100+

版本 1（数据可视化）：豆包 AI 生图/2026-02-16/2026-02-16_工具陷阱_v1数据可视化_微信次图.jpeg
版本 3（抽象线条）：豆包 AI 生图/2026-02-16/2026-02-16_工具陷阱_v3抽象线条_微信次图.jpeg

需要重新生成或调整参数吗？
```

---

## 注意事项

### 1. 核心概念提取

**重要**：不要直接渲染完整文字段落，而是提取核心概念。

**提取技巧**：
- 找对比关系（如「工具 vs 执行」、「即兴 vs 系统」）
- 找数据对比（如「1 vs 100+」、「71 vs 1785」）
- 找关键词（如「手机、爆火、工具陷阱」）

### 2. Prompt 优化

**版本 1（数据可视化）适合**：
- 有明确数据对比的内容
- 需要清晰信息传达的场景
- 教育性、说明性内容

**版本 3（抽象线条）适合**：
- 概念化、抽象化的内容
- 需要艺术感和设计感的场景
- 高端杂志封面

### 3. 图片比例选择

**使用建议**：
- **微信公众号首图**：横版，适合文章头图
- **微信公众号次图**：正方形，适合多图排版
- **推特文章封面**：横版，适合 Twitter/X 分享
- **小红书封面**：竖版，适合手机浏览

### 4. 成本控制

**Token 消耗**：
- 2048×2048 = 4,194,304 px ≈ 16,384 tokens
- 2944×1253 = 3,688,832 px ≈ 14,400 tokens
- 3040×1216 = 3,696,640 px ≈ 14,400 tokens
- 1728×2304 = 3,981,312 px ≈ 15,552 tokens

**每次生成成本**：
- 生成 2 张图片 ≈ 30,000-33,000 tokens

### 5. 错误处理

**常见错误**：
- API Key 无效：检查环境变量配置
- Prompt 违规：调整描述，避免敏感内容
- 网络超时：重试或检查网络连接
- 配额不足：检查账户余额

---

## 与其他 skill 的配合

### 配合「全平台标题与封面生成 skill」

- 该 skill 生成封面文案
- 本 skill 根据封面文案生成图片

### 配合「预存小红书笔记 skill」

- 该 skill 生成小红书笔记内容
- 本 skill 生成配图

---

## 更新日志

### v1.1 (2026-03-15)
- 导出路径改为 iCloud 根目录：`/Users/dontbesilent/Library/Mobile Documents/com~apple~CloudDocs/claude code/豆包 AI 生图/`
- 图片按日期归类到子文件夹（如 `2026-03-15/`）

### v1.0 (2026-02-16)
- 初始版本
- 固化 2 个验证有效的 prompt 模板（数据可视化 + 抽象线条）
- 支持 4 种图片比例（微信公众号首图/次图、推特封面、小红书封面）
- 一次生成 2 张不同风格的图片
- 支持自动下载和保存


维特根斯坦
system prompt
