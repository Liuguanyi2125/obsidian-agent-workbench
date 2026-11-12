# Template Indexing Workflow

当用户给新的 `.pptx`，并要求“把这个模板也打标签 / 做成可检索库”时，用这个流程扩展 `模板标签化尝试`。

## 目标

输出一个符合 `ppt-page-layout-index/v0.2` 的页级索引。每条记录对应一张可用模板页，而不是一个整套模板。

核心字段：

```json
{
  "template_page": 1,
  "source_slide": 5,
  "preview": "all-page-previews/source-slide-005.png",
  "section": "企业介绍封面",
  "layout_family": "cover",
  "layout_type": "企业介绍封面",
  "title_guess": "光穹智能",
  "content_pattern": ["标题", "副标题 / 口号", "主视觉图"],
  "text_capacity": {
    "title": "8-18 字",
    "body": "0-1 句，不建议超过 40 字",
    "blocks": "1 个主视觉"
  },
  "visual_slots": ["大图背景 / 主视觉"],
  "density": "medium",
  "style": ["绿色", "商务", "科技感"],
  "query_tags": ["企业介绍封面", "cover", "公司介绍"],
  "best_for": "公司介绍、项目汇报、专题报告的封面或开场页",
  "bad_for": "长正文、复杂图表、流程拆解、多个并列信息点",
  "risk": "结构特征明显，适合直接进入检索候选。",
  "rewrite_hint": "压成主标题 + 一句定位 + 年份 / 汇报对象。",
  "tag_confidence": "high"
}
```

## 标准步骤

1. 先确认非模板页边界。
   - 版权页、说明页、作者介绍页、使用教程页一般不计入正式模板页。
   - 明确 `template_page` 与 `source_slide` 的换算规则。
2. 渲染全页预览。
   - 优先用 PowerPoint / WPS 导出 PDF，再把 PDF 渲染为 PNG，保证字体、母版、渐变和组合对象更接近实际打开效果。
   - 生成 `all-page-previews/` 和 contact sheets，便于连续区段判断。
3. 读取 PPTX 内部文本和结构统计。
   - 文本：标题猜测、可见文字样本、数字 token。
   - 结构：图片数、shape 数、group 数、chart / table / graphic frame；图表要继续解析 chart OOXML 的类型、每类型系列数、系列名和分类轴标签。
4. 先按 contact sheet 判断连续主题区段。
   - 例如封面、目录、关于我们、项目介绍、数据模型、团队、时间线、结尾。
   - 不要只靠单词关键词硬判。
5. 再给每页补字段。
   - `layout_family`：大类。
   - `layout_type`：人话版式名。
   - `content_pattern`：适合承载的文案结构。
   - `text_capacity`：标题、正文、信息块容量。
   - `best_for` / `bad_for` / `rewrite_hint`：给后续推荐解释用。
6. 抽样验证。
   - 每个 `layout_family` 至少抽 2 页看预览。
   - 搜 3 个真实文案需求，确认候选页不是靠误判关键词挤上来。

## 大型本地资源包

目录级资源包优先使用长期工具生成文件级和页级双层索引：

```bash
python3 /Users/fangyuan/Documents/New\ project/tools/ppt-template-catalog/index_ppt_template_library.py \
  --root /absolute/path/to/template-root \
  --output /absolute/path/to/catalog-output \
  --sha256

python3 /Users/fangyuan/Documents/New\ project/tools/ppt-template-catalog/render_deck_previews.py \
  --catalog /absolute/path/to/catalog-output/catalog.json \
  --preview-dir /absolute/path/to/catalog-output/previews/decks
```

输出包括 `catalog.json`、`decks.csv`、`slides.csv`、`errors.json` 和文件首屏预览。`catalog.json` 是检索真源；CSV 用于人工审计。首次建立后把库登记到 `assets/indexes/library-registry.json`，后续按 size + mtime 增量更新。

大型目录的预览用于检索缩小候选，不替代 PowerPoint/WPS 对具体页的原生查看。旧版 OLE `.ppt` 需要先转存或逐份原生检查。

## 命名建议

索引放在：

```text
skills/模板标签化尝试/assets/indexes/<library-name>.layout-index.json
```

大型预览图和 PDF 放在：

```text
outputs/模板标签化尝试/<library-name>/
```

不要把几百张大图或 PDF 放进 skill 源码，除非用户明确要做自包含离线包。

## 标签质量分级

- `high`：版式结构清楚，字段和预览一致。
- `medium`：结构大体对，但可能需要人工抽查。
- `low`：自动识别不稳定，必须看图后再推荐。

正式交付给客户前，候选页必须人工看预览。
