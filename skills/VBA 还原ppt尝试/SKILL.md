---
name: VBA 还原ppt尝试
description: >
  Convert an academic slide screenshot, figure plate screenshot, paper figure image,
  PDF page screenshot, or static PPT image into a PowerPoint VBA reconstruction macro.
  Use when the user asks for VBA 还原ppt尝试, Academic Image to VBA, image to VBA, screenshot to VBA,
  PPT screenshot to editable PowerPoint via VBA, academic figure to editable PPT,
  or wants AI to analyze a slide image and generate a `.bas` macro plus image crops
  that rebuild editable PowerPoint text, shapes, simple charts, tables, and picture regions.
---

# VBA 还原ppt尝试

这个 skill 是对视频里 `Academic Image to VBA` 工作流的本地尝试版：把“静态学术 PPT 截图 / 论文图版截图 / PDF 页面截图”转成 **PowerPoint VBA 重建宏**。

核心边界：

- AI 负责看图、OCR、布局理解、对象分类和坐标估计。
- VBA 负责在 PowerPoint 中重建对象，不负责识图。
- 标题、正文、编号、线框、色块、简单图表、简单表格优先做成 PPT 原生可编辑对象。
- 照片、实验结果图、热力图、显微图、复杂曲线图、复杂图版局部优先裁剪成图片，再用 `Shapes.AddPicture` 插入。
- 不把整页截图直接铺满当结果；允许保留整页截图作为 `reference_original`，但不能把它当成最终可编辑交付。

## 什么时候使用

使用本 skill：

- 用户说 `VBA 还原ppt尝试`、`Academic Image to VBA`、`图片转 VBA`、`截图转 VBA`、`PPT 截图转可编辑 PPT`。
- 用户给了一张学术 PPT 截图，希望得到可导入 PowerPoint 的 `.bas` 宏。
- 用户想把论文图版 / 实验结果页 / 图表页重建成“文字和框架可编辑、复杂图像保真”的 PPT。
- 用户明确想复刻视频里的“AI 生成 VBA 重建 PPT”的工作流。

不要使用本 skill：

- 用户最终要的是 `.pptx`，且不关心 VBA 宏。优先用 `可编辑PPTX生成` 或 `bggg-creator-image2ppt`。
- 用户要完整多页 deck 的审美设计。先用 `幻灯片审美导演`。
- 用户要纯图像超分、去水印或图片编辑。不要用 VBA 路线。

## 默认工作流

1. 确认输入是一张图片，或先把 PDF / PPT 页面渲染成图片。
2. 创建输出目录，默认：`outputs/VBA还原ppt尝试/<project>/`。
3. 运行脚本：

   ```bash
   python3 'skills/VBA 还原ppt尝试/scripts/run_pipeline.py' /absolute/path/to/source.png \
     --project <project-name>
   ```

4. 脚本会输出：

   ```text
   outputs/VBA还原ppt尝试/<project>/
   ├── source/
   ├── crops/
   ├── qwen-response.json
   ├── layout.json
   ├── rebuild.bas
   └── reconstruction-report.md
   ```

5. 把 `rebuild.bas` 导入 PowerPoint VBA 编辑器，运行入口宏：

   ```vba
   ReconstructAcademicImageSlide
   ```

6. 在 PowerPoint 中检查：文字是否可选、形状是否可拖动、复杂图片区域是否是独立 Picture 对象。

## 输出原则

### 必须可编辑

- 页面标题、章节号、注释、图例文字、轴标签、表格文字。
- 明确的矩形、线条、箭头、圆形、色块、卡片、边框。
- 简单柱状图、简单流程图、简单矩阵图。

### 可以裁剪成图片

- 真实照片、实验图、显微图、医学影像、热力图、模型输出样例。
- 密集曲线图、复杂散点图、复杂组合图，除非用户明确要求原生重画。
- 不确定文字内容或 OCR 可信度低的局部。

### 必须记录

- `layout.json` 里每个对象的 `editable` 和 `reason`。
- `reconstruction-report.md` 里说明哪些对象是原生可编辑，哪些对象是图片 fallback。
- 如果图像证据不足，不要编造对象；宁可把局部裁剪为图片并标记低置信度。

## 布局 schema

正式 schema 见：

- `references/layout-schema.md`
- `references/reconstruction-rules.md`
- `references/vba-object-model.md`

脚本要求模型输出严格 JSON。若 Qwen 输出被 Markdown fence 包裹，脚本会自动提取 JSON。

## API 与环境变量

默认使用 DashScope OpenAI-compatible 接口：

- model：`qwen3.6-plus`
- endpoint：`https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions`
- key：`DASHSCOPE_API_KEY`

脚本会按顺序读取：

1. `/Users/fangyuan/Documents/New project 5/.env.local`
2. 当前工作台 `.env.local`
3. `~/.env.local`

不要在输出、报告或日志里打印 API key。

## 质量门槛

完成后必须检查：

- `layout.json` 能被 JSON parser 读取。
- `rebuild.bas` 存在且入口宏名为 `ReconstructAcademicImageSlide`。
- `crops/` 中引用的图片文件存在。
- VBA 里没有把整页原图作为唯一对象。
- 文字、形状、图片三类对象至少有其中两类；否则要说明源图不适合此路线。

## 和可编辑 PPTX 工具的关系

本 skill 生成 `.bas`，不是直接生成 `.pptx`。

如果用户后续要求“直接给我 PPTX”，可以把 `layout.json` 作为中间层，转交给 `可编辑PPTX生成` 或 Presentations 路线。但不要把 `.bas` 输出伪装成已经生成的 `.pptx`。
