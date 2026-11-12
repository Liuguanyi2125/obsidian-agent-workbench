# PPT Element Catalog

把现有的页级模板清单继续拆成“可定位、可检索、可导入、可追溯”的 PPT 元素索引。

## 产物分层

- `elements.jsonl`：完整工程真源，保留 OOXML 关系闭包、哈希、动画目标、导入门禁和 provenance。
- `decks.jsonl`：按来源演示文件汇总的解析状态与页级计数。
- `elements.sqlite3`：只保留检索和定位所需字段的快速查询层；中文使用 FTS bigram，并在返回前做严格子串复核。
- `index.html`：离线人工浏览器。为控制浏览器体积，只嵌入 20,000 个高优先级候选；全量检索以 SQLite 为准。
- `.cache/decks/`：逐 deck 增量缓存。源 PPTX 的大小或 mtime 不变时可直接复用。

## 一次完整构建

```bash
PY='/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
TOOL='/Users/fangyuan/Documents/New project/tools/ppt-element-catalog'
CATALOG='/Users/fangyuan/Documents/New project/outputs/模板标签化尝试/ppt-resource-pack/catalog.json'
OUT='/Users/fangyuan/Documents/New project/outputs/模板标签化尝试/ppt-element-catalog'

"$PY" "$TOOL/index_ppt_elements.py" \
  --catalog "$CATALOG" \
  --output-dir "$OUT" \
  --workers 8

"$PY" "$TOOL/build_element_sqlite.py" \
  "$OUT/elements.jsonl" \
  --output "$OUT/elements.sqlite3" \
  --overwrite

"$PY" "$TOOL/build_element_browser.py" \
  --elements "$OUT/elements.jsonl" \
  --summary "$OUT/summary.json" \
  --output-dir "$OUT"
```

抽取器遇到显式 fail-closed 记录时会返回退出码 2，但仍会保留已验证的部分结果和 `errors.json`。自动化调用方必须同时读取 `summary.json`，不能把“有输出文件”当成全量无错。

## 快速查询

```bash
PY='/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
SEARCH='/Users/fangyuan/Documents/New project/tools/ppt-element-catalog/search_ppt_elements_sqlite.py'
DB='/Users/fangyuan/Documents/New project/outputs/模板标签化尝试/ppt-element-catalog/elements.sqlite3'

"$PY" "$SEARCH" "$DB" 目标 结果 图标 \
  --kind group --top-level --import-status supported --limit 10

"$PY" "$SEARCH" "$DB" 循环 箭头 \
  --top-level --limit 10

"$PY" "$SEARCH" "$DB" 时间轴 \
  --animated --top-level --limit 10

"$PY" "$SEARCH" "$DB" 折线 图表 \
  --kind chart --top-level --limit 10
```

多个查询词采用 AND：每一个词都必须在语义提示、上下文、标签、对象名、页标题或相对路径之一出现。查询结果中的 `copy=` 命令可以直接交给 `ppt-ooxml-importer`；`unsupported` 项只提供 inspect 命令，不会静默栅格化。

## 默认收录边界

默认索引顶层 group、picture、chart、table、diagram、connector、自定义几何、nested group、动画直接命中的对象，以及独立 timing asset。普通文本框和 primitive 不逐条写入主索引，只在 `decks.jsonl` 保留计数；需要排障时可用 `--include-primitives` 另建隔离索引。

## 预览与语义边界

- 浏览器目前优先复用页级目录的 deck thumbnail；它会明确标成“整份文件缩略图（非精确页）”。
- `semantic_hint` 来自页标题、对象名、同组或邻近文字，是机器检索提示，不等于人工确认的视觉语义。
- 精确元素裁图应在检索得到少量候选后按需生成；不能把第一屏缩略图当成元素本身的视觉证明。
- `supported` 只代表静态 OOXML 导入门通过。最终页面仍需在 PowerPoint / WPS 验证字体、裁切、图层、图表编辑性和动画重定向。

## 核心脚本

- `index_ppt_elements.py`：只读 OOXML 抽取和增量缓存。
- `build_element_sqlite.py`：流式生成紧凑 SQLite/FTS5 查询库。
- `search_ppt_elements_sqlite.py`：毫秒级 AND 检索。
- `build_element_browser.py`：生成脱敏的离线浏览器。
- `search_ppt_elements.py`：无 SQLite 时的 JSONL 流式后备检索。
- `SCHEMA.md`：字段、稳定 ID、依赖闭包、动画和 fail-closed 规范。

