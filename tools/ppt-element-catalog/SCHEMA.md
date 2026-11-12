# PPT Element Catalog Schema

状态：`v0.1 design contract`

本文件定义 `ppt-element-catalog` 的数据契约。它是在现有 `ppt-template-catalog/v0.3` 页级目录之上的元素级索引，不替代页级目录，也不把“可被检索”误写成“可被安全导入”。

## 1. 目标与边界

元素索引需要同时解决四件事：

1. 精确定位：可以从检索结果回到源 `PPTX`、源页、顶层对象和组合内对象。
2. 快速判断：无需再次打开整份演示文稿，就能看到类型、文字、几何、依赖、动画和当前导入风险。
3. 稳定复用：源文件改名或出现字节级重复副本时，仍能用内容哈希识别同一组件；同一组件的不同出现位置仍保留各自的来源身份。
4. 安全调用：只为已经通过当前 OOXML 导入器静态门禁的对象生成可执行复制命令；未知或不完整依赖一律 fail closed。

边界：

- 原始资源目录只读。索引器不得写入、另存或覆盖 `/Users/fangyuan/Desktop/ppt/ppt/` 中的文件。
- 页级 `catalog.json` 只负责发现和粗筛。元素索引必须重新读取源 `PPTX` 并核对 SHA-256，不能把页级统计当作 OOXML 导入证明。
- 元素索引可以记录不受当前导入器支持的表格、SmartArt、动画等对象，但必须明确标为不可直接导入。
- 预览图只用于检索和人工判断；PowerPoint / WPS 原生验收仍是最终兼容性证明。
- 授权范围、商用许可和字体许可不能从 OOXML 自动推断，应由独立来源元数据或人工确认。

## 2. 与现有工具的兼容关系

只读审计结论：

- `ppt-template-catalog/v0.3` 的 `deck_id` 是 `relative_path.casefold()` 的 SHA-256 前 20 位，`slide_id` 是 `deck_id + source_slide`。它们适合做现有目录的兼容外键，但源文件改名、移动或插页后会改变。
- 页级目录已有完整文件 SHA-256、页码、页部件、文本、页面统计和少量精确页预览；它没有单对象树、组合内对象、关系闭包或逐对象动画映射。
- `ppt-ooxml-importer 0.2.0-poc` 当前能直接导入顶层 `p:sp`、`p:pic`、`p:cxnSp`、`p:grpSp` 和受保护的原生图表 `p:graphicFrame`；嵌套对象必须随顶层组合导入。
- 当前导入器不支持单对象表格、SmartArt、OLE / ActiveX、音视频、超链接、宏、数字签名和未知关系；单对象导入不迁移 `p:timing`。
- `animation_retarget.py` 只接受已经验证的、以形状为目标的窄动画子集。交互触发、媒体、声音、命令、图表 / SmartArt / ink 目标、关系型 timing 节点和未知 timing 元素均拒绝。

因此新索引必须保留现有 `deck_id`、`slide_id`，同时增加不依赖路径的内容身份和严格的导入模式字段。

## 3. 输出布局

```text
<output>/
├── summary.json
├── elements.jsonl
├── errors.jsonl
├── state.json
└── previews/
    ├── elements/<element_id>.png
    └── slides/<slide_id>.png
```

- `elements.jsonl`：公开主索引，一行一个独立 JSON 对象。包含视觉对象记录和页级 timing 资产记录。
- `summary.json`：一次构建的版本、来源、计数、哈希和 fail-closed 摘要。
- `errors.jsonl`：逐 deck / slide / element 错误。一个文件失败不得伪造成功记录。
- `state.json`：增量构建的内部状态和人工标签迁移状态，不是浏览器查询真源。
- `previews/`：派生缓存。首轮全库扫描不要求为所有元素预渲染；可按需生成。

所有公开 JSON 使用 UTF-8、LF；JSONL 每行必须是完整对象，禁止跨行。输出先写临时文件，完成重复 ID、计数和哈希校验后原子替换。

## 4. 记录类型与对象分类

`elements.jsonl` 有两种 `record_type`：

| `record_type` | `kind` | 含义 |
|---|---|---|
| `visual_element` | `shape`、`group`、`picture`、`chart`、`table`、`connector`、`diagram`、`unknown` | `p:cSld/p:spTree` 中的顶层或嵌套对象 |
| `timing_asset` | `timing` | 一页的完整 `p:timing` 树；它可引用多个视觉对象，不能伪装成某一个对象的属性 |

OOXML 类型判定规则：

| OOXML | `kind` | 备注 |
|---|---|---|
| `p:sp` | `shape` | 普通形状、文本框、占位符、自由形状 |
| `p:grpSp` | `group` | 组合；其后代也分别建立嵌套记录 |
| `p:pic` | `picture` | 内嵌或链接图片；外链图片 fail closed |
| `p:cxnSp` | `connector` | 连接线；记录两端连接对象 |
| `p:graphicFrame/a:graphic/a:graphicData[@uri=chart]` | `chart` | 原生 DrawingML 图表 |
| `p:graphicFrame/...[@uri=table]` | `table` | DrawingML 表格 |
| `p:graphicFrame` 含 `dgm:relIds` 或 diagram URI | `diagram` | SmartArt / Diagram |
| 其他 `graphicFrame`、`contentPart`、OLE / control 等 | `unknown` | 可索引，禁止自动导入 |
| 页根直接子节点 `p:timing` | `timing` | 每页最多一个 timing 资产记录 |

### 4.1 顶层与嵌套

- `is_top_level=true`：对象是 `p:spTree` 的直接子节点。
- `is_top_level=false`：对象位于一个或多个 `p:grpSp` 内。
- `shape_path` 使用从 `spTree` 开始的类型与 `cNvPr/@id` 链，不使用名称或 z-order，例如 `grpSp#9392/sp#9395`。
- `top_level_shape_id`、`top_level_shape_path` 始终指向可被当前 `import-shape` 命令选择的最外层对象。
- 嵌套记录用于检索、语义标签和动画目标映射；当前导入器不得按嵌套 `shape_id` 直接复制。只有顶层 owner 通过门禁时，才可提供“复制整个组合”的 fallback。
- 同一页所有 `p:cNvPr/@id` 必须为非负十进制且唯一。重复或非数值 ID 使整页的精确对象定位 fail closed。

## 5. 稳定 ID 与哈希策略

### 5.1 三种身份不能混用

1. **兼容身份**：`deck_id`、`slide_id`。直接复用页级目录，便于现有画廊和页面映射跳转。
2. **出现身份**：`element_id` / `occurrence_id`。表示“这个源文件的这一页对象树中的这个位置”。两个字节相同的副本也有不同出现身份。
3. **内容身份**：`content_id`、`visual_content_id`。用于跨路径去重、改名迁移和组件复用。

禁止仅用 `shape_id` 当全局 ID；它只在单页内有意义。禁止仅用内容哈希当 `element_id`；否则同一组件的不同来源会丢失 provenance。

### 5.2 出现 ID

优先读取 `ppt/presentation.xml` 中的 `p:sldId/@id`。它通常能在页重排后保持稳定，比 1-based 页码更适合增量匹配。

```text
occurrence_key =
  "ppt-element-occurrence/v1\0" +
  deck_id + "\0" +
  presentation_sld_id + "\0" +
  shape_path

element_id = "el-" + SHA256(occurrence_key)[0:32]
occurrence_id = element_id
```

Timing 资产使用固定的 `shape_path="timing"`。如果 `p:sldId/@id` 缺失或非法，可临时使用 `slide_part`，但必须把 `id_quality` 标为 `fallback`；不能宣称跨插页稳定。

32 个十六进制字符提供 128-bit 短 ID。记录中必须同时保留完整 SHA-256；构建时如果相同短 ID 对应不同完整哈希，整次构建失败，不得自动延长其中一个 ID。

当前 `deck_id` 依赖相对路径，所以文件改名会产生新的 `element_id`。这不是内容丢失：`content_id` 负责识别同一组件，`aliases.previous_element_ids` 记录经过唯一匹配确认的旧 ID。若内容匹配不唯一，不自动迁移人工标签。

### 5.3 内容哈希

每个视觉对象至少保存五个哈希：

| 字段 | 内容 | 用途 |
|---|---|---|
| `xml_exact_c14n_sha256` | 原对象子树 C14N | 发现任何 XML 改动 |
| `xml_normalized_c14n_sha256` | 按固定 profile 归一后的对象子树 | 跨 deck 比较同一结构 |
| `dependency_closure_sha256` | 直接关系依赖闭包 manifest | 图片、图表、工作簿等依赖去重 |
| `context_closure_sha256` | 主题、版式、母版等视觉上下文 manifest | 判断源视觉是否可能改变 |
| `component_sha256` | normalized XML + dependency closure | 内容身份真源 |

```text
content_id = "asset-" + component_sha256[0:32]
visual_sha256 = SHA256(component_sha256 + "\0" + context_closure_sha256)
visual_content_id = "visual-" + visual_sha256[0:32]
```

归一化 profile 必须写入 `normalization_profile` 并版本化。`v1` 只允许：

- 按对象子树 preorder 把本子树内 `p:cNvPr/@id` 重编号，并同步重写子树内 `a:stCxn/@id`、`a:endCxn/@id` 和受支持的 `spid` 引用。
- 将 `r:embed`、`r:link`、`r:id` 替换为 `relationship type + target part SHA-256` 的稳定 token。
- 移除明确列入 allowlist、已证明不影响渲染的 creation ID / modification ID；不得删除整个 `extLst` 或未知扩展。
- 保留文字、几何、层级、样式、裁剪、透明度和效果。

归一化遇到子树外连接引用、未解析关系、外链或未知可视扩展时，不生成可信 `component_sha256`；记录 `hash_status="blocked"`，避免错误去重。

Timing 资产保存原始 C14N SHA-256 和 normalized timing SHA-256。归一化只允许重写已经验证的 `p:spTgt/@spid`；未知 timing 结构不得归一化。

## 6. `elements.jsonl` Canonical Schema

下面是视觉对象的完整字段形状。`null` 与空数组含义不同：无法确定用 `null`，已确定不存在用 `[]` 或 `false`。

```json
{
  "schema": "ppt-element-catalog/element-v1",
  "record_type": "visual_element",
  "element_id": "el-0123456789abcdef0123456789abcdef",
  "occurrence_id": "el-0123456789abcdef0123456789abcdef",
  "content_id": "asset-0123456789abcdef0123456789abcdef",
  "visual_content_id": "visual-0123456789abcdef0123456789abcdef",
  "id_quality": "stable",
  "aliases": {
    "previous_element_ids": []
  },
  "source": {
    "catalog_path": "/absolute/path/catalog.json",
    "catalog_schema": "ppt-template-catalog/v0.3",
    "root": "/Users/fangyuan/Desktop/ppt/ppt",
    "deck_id": "deck-...",
    "deck_sha256": "64-hex",
    "relative_path": "collection/file.pptx",
    "absolute_path": "/Users/fangyuan/Desktop/ppt/ppt/collection/file.pptx",
    "slide_id": "deck-...-s0020",
    "slide_number": 20,
    "template_page": 20,
    "presentation_sld_id": "287",
    "presentation_rid": "rId21",
    "slide_part": "ppt/slides/slide20.xml",
    "slide_part_sha256": "64-hex",
    "slide_structure_sha256": "64-hex",
    "slide_render_sha256": "64-hex",
    "shape_id": 9392,
    "shape_name": "组合 17",
    "creation_id": "{GUID-or-null}",
    "shape_path": "grpSp#9392",
    "xpath": "/p:sld/p:cSld/p:spTree/p:grpSp[...]",
    "top_level_shape_id": 9392,
    "top_level_shape_path": "grpSp#9392",
    "is_top_level": true,
    "depth": 0,
    "z_order_zero_based": 6
  },
  "kind": "group",
  "subtype": {
    "ooxml_tag": "p:grpSp",
    "geometry": null,
    "graphic_data_uri": null,
    "placeholder_type": null
  },
  "hierarchy": {
    "parent_element_id": null,
    "ancestor_element_ids": [],
    "child_element_ids": ["el-..."],
    "direct_child_count": 8,
    "descendant_count": 8,
    "descendant_kind_counts": {
      "shape": 1,
      "picture": 7
    }
  },
  "geometry": {
    "local_bbox_emu": {"x": 1, "y": 2901122, "cx": 12191999, "cy": 3947385},
    "slide_bbox_emu": {"x": 1, "y": 2901122, "cx": 12191999, "cy": 3947385},
    "normalized_bbox": {"x": 0.0, "y": 0.423, "w": 1.0, "h": 0.576},
    "transform_to_slide": [1.0, 0.0, 0.0, 1.0, 0.0, 0.0],
    "rotation_deg": 0.0,
    "flip_h": false,
    "flip_v": false,
    "geometry_status": "exact"
  },
  "content": {
    "name": "组合 17",
    "alt_text": "",
    "decorative": false,
    "plain_text": "",
    "text_sample": "",
    "character_count": 0,
    "has_text": false,
    "language_hints": []
  },
  "style": {
    "fill_kinds": ["solidFill"],
    "line_kinds": ["solidFill"],
    "color_tokens": ["accent1", "FFFFFF"],
    "font_families": [],
    "uses_theme_colors": true,
    "uses_theme_fonts": false,
    "uses_placeholder_inheritance": false,
    "uses_table_style": false
  },
  "dependencies": {
    "relationships": [
      {
        "from_part": "ppt/slides/slide20.xml",
        "rid": "rId4",
        "type": "image",
        "target": "../media/image1.png",
        "target_mode": null,
        "external": false,
        "resolved": true,
        "resolved_part": "ppt/media/image1.png",
        "content_type": "image/png",
        "bytes": 29865,
        "part_sha256": "64-hex",
        "supported_by_current_importer": true
      }
    ],
    "closure_parts": [
      {
        "part": "ppt/media/image1.png",
        "content_type": "image/png",
        "bytes": 29865,
        "sha256": "64-hex"
      }
    ],
    "context_parts": [
      {"part": "ppt/theme/theme1.xml", "sha256": "64-hex"}
    ],
    "dependency_closure_sha256": "64-hex",
    "context_closure_sha256": "64-hex",
    "external_count": 0,
    "unresolved_count": 0,
    "unknown_relationship_count": 0
  },
  "type_details": {
    "group_transform": {
      "off": {"x": 1, "y": 2901122},
      "ext": {"cx": 12191999, "cy": 3947385},
      "chOff": {"x": 1, "y": 2901122},
      "chExt": {"cx": 12191999, "cy": 3947385}
    }
  },
  "animation": {
    "present_on_slide": true,
    "targeted": true,
    "direct_target_count": 2,
    "timing_asset_id": "el-...",
    "effect_summaries": [
      {"kind": "animEffect", "transition": "in", "filter": "wipe(left)", "duration_raw": "250"}
    ],
    "retarget_status": "verified_subset",
    "unsupported_reasons": []
  },
  "hashes": {
    "occurrence_key_sha256": "64-hex",
    "xml_exact_c14n_sha256": "64-hex",
    "xml_normalized_c14n_sha256": "64-hex",
    "dependency_closure_sha256": "64-hex",
    "context_closure_sha256": "64-hex",
    "component_sha256": "64-hex",
    "visual_sha256": "64-hex",
    "normalization_profile": "ppt-element-normalization/v1",
    "hash_status": "complete"
  },
  "importability": {
    "status": "supported",
    "mode": "import-shape",
    "scope": "self",
    "risk": "medium",
    "reasons": [],
    "fallbacks": [],
    "current_importer": "ppt-ooxml-importer/0.2.0-poc",
    "static_gate_passed": true,
    "native_verified": false
  },
  "retrieval": {
    "search_text": "登记 注册 用户 图标",
    "context_text": "页标题：用户旅程\n同组文本：登记寄存\n邻近文本：注册 → 领号牌",
    "auto_tags": ["图标", "登记"],
    "manual_tags": [],
    "semantic_hint": "登记 / 注册图标",
    "selection_reason": "同组文本含“登记寄存”，邻近文本含“注册”，对象本身无可见文字",
    "candidate_score": 0.78,
    "semantic_label": "",
    "semantic_confidence": 0.78,
    "semantic_method": "context-heuristic-v1",
    "human_confirmed": false
  },
  "preview": {
    "preview_status": "component_crop",
    "slide_preview": "previews/slides/deck-...-s0020.png",
    "slide_preview_kind": "libreoffice_exact_slide",
    "crop_preview": "previews/elements/el-....png",
    "crop_status": "ready",
    "crop_padding_px": 24,
    "renderer": "LibreOffice",
    "renderer_version": "",
    "dpi": 120,
    "render_fingerprint_sha256": "64-hex"
  },
  "copy": {
    "ready": true,
    "command_argv": [
      "python3",
      "/absolute/path/ppt_ooxml_importer.py",
      "import-shape",
      "--source",
      "/absolute/source.pptx",
      "--slide",
      "20",
      "--shape-id",
      "9392",
      "--target",
      "{target_pptx}",
      "--target-slide",
      "{target_slide}",
      "--output",
      "{output_pptx}"
    ],
    "command_display": "python3 ... import-shape --slide 20 --shape-id 9392 ...",
    "source_sha256_expected": "64-hex"
  },
  "verification": {
    "structural": "pass",
    "powerpoint": "not_run",
    "wps": "not_run",
    "verified_at": null,
    "evidence": []
  },
  "provenance": {
    "indexed_at": "ISO-8601 UTC",
    "parser": "ppt-element-catalog",
    "parser_version": "0.1.0",
    "source_policy": "read_only"
  }
}
```

### 6.1 必填与可空规则

- 所有记录必填：`schema`、`record_type`、`element_id`、`occurrence_id`、`source`、`kind`、`hashes`、`importability`、`preview`、`provenance`。
- `visual_element` 必须有 `source.shape_id`、`shape_path`、`top_level_shape_id`、`is_top_level`、`geometry` 和 `hierarchy`。
- `content_id` 只有 `hash_status=complete` 时才能非空。
- `copy.ready=true` 时必须有数组形式的 `command_argv`、预期源 SHA-256，并且 `importability.status=supported`。
- `command_display` 只供复制查看；执行器必须使用 `command_argv`，不得把未经转义的路径拼进 shell 字符串。
- 对象确实没有关系时，`dependencies.relationships=[]`；因 XML 错误未能解析时必须为 `null` 并标记 blocked，不能伪装成空数组。

## 7. `timing_asset` 记录

Timing 是页级依赖图，而不是某个 shape 的私有字段。每个含直接 `p:timing` 的 slide 额外建立一个记录：

```json
{
  "schema": "ppt-element-catalog/element-v1",
  "record_type": "timing_asset",
  "element_id": "el-...",
  "occurrence_id": "el-...",
  "content_id": "asset-...",
  "visual_content_id": null,
  "id_quality": "stable",
  "aliases": {"previous_element_ids": []},
  "source": {
    "deck_id": "deck-...",
    "deck_sha256": "64-hex",
    "relative_path": "...pptx",
    "absolute_path": "/absolute/source.pptx",
    "slide_id": "deck-...-s0432",
    "slide_number": 432,
    "presentation_sld_id": "2147476044",
    "slide_part": "ppt/slides/slide432.xml",
    "shape_id": null,
    "shape_path": "timing",
    "is_top_level": null,
    "depth": null,
    "z_order_zero_based": null
  },
  "kind": "timing",
  "subtype": {"verified_subset": "shape-set-effect-motion-with-internal-sequence-navigation"},
  "hierarchy": null,
  "geometry": null,
  "content": {"plain_text": "", "text_sample": "", "character_count": 0, "has_text": false},
  "style": null,
  "dependencies": {
    "relationships": [],
    "closure_parts": [],
    "context_parts": [],
    "dependency_closure_sha256": "64-hex",
    "context_closure_sha256": null,
    "external_count": 0,
    "unresolved_count": 0,
    "unknown_relationship_count": 0
  },
  "type_details": {
    "timing_c14n_sha256": "64-hex",
    "timing_normalized_c14n_sha256": "64-hex",
    "tag_counts": {"cTn": 34, "spTgt": 23, "animEffect": 8, "animMotion": 7},
    "cTn_count": 34,
    "spTgt_count": 23,
    "spTgt_unique_ids": [11, 37, 38],
    "target_element_ids": ["el-..."],
    "condition_events": {"onBegin": 1, "onNext": 1, "onPrev": 1},
    "effect_summaries": []
  },
  "animation": {
    "present_on_slide": true,
    "targeted": false,
    "direct_target_count": 23,
    "timing_asset_id": null,
    "effect_summaries": [],
    "retarget_status": "verified_subset",
    "unsupported_reasons": []
  },
  "hashes": {
    "occurrence_key_sha256": "64-hex",
    "xml_exact_c14n_sha256": "64-hex",
    "xml_normalized_c14n_sha256": "64-hex",
    "dependency_closure_sha256": "64-hex",
    "context_closure_sha256": null,
    "component_sha256": "64-hex",
    "visual_sha256": null,
    "normalization_profile": "ppt-timing-normalization/v1",
    "hash_status": "complete"
  },
  "importability": {
    "status": "supported",
    "mode": "retarget-timing",
    "scope": "slide-timing",
    "risk": "high",
    "reasons": ["requires explicit one-to-one target shape mapping"],
    "fallbacks": [{"mode": "import-slide", "requires_safe_slide_closure": true}],
    "current_importer": "animation_retarget.py",
    "static_gate_passed": true,
    "native_verified": false
  },
  "retrieval": {
    "search_text": "入场 擦除 路径 动画",
    "context_text": "页标题与同页可见文本的自动摘录",
    "auto_tags": ["动画", "进入", "路径"],
    "manual_tags": [],
    "semantic_hint": "依次进入 + 路径动画",
    "selection_reason": "timing 含 animEffect 与 animMotion，且目标对象邻近文本包含步骤词",
    "candidate_score": 0.71,
    "semantic_label": "",
    "semantic_confidence": null,
    "semantic_method": "context-heuristic-v1",
    "human_confirmed": false
  },
  "preview": {
    "preview_status": "exact_slide",
    "slide_preview": "previews/slides/deck-...-s0432.png",
    "slide_preview_kind": "libreoffice_exact_slide",
    "crop_preview": null,
    "crop_status": "not_applicable",
    "crop_padding_px": null,
    "renderer": "LibreOffice",
    "renderer_version": "",
    "dpi": 120,
    "render_fingerprint_sha256": "64-hex"
  },
  "copy": {
    "ready": false,
    "command_argv": null,
    "command_display": "需要先生成并验证 shape mapping JSON",
    "source_sha256_expected": "64-hex"
  },
  "verification": {
    "structural": "pass",
    "powerpoint": "not_run",
    "wps": "not_run",
    "verified_at": null,
    "evidence": []
  },
  "provenance": {
    "indexed_at": "ISO-8601 UTC",
    "parser": "ppt-element-catalog",
    "parser_version": "0.1.0",
    "source_policy": "read_only"
  }
}
```

即使 timing 属于当前验证子集，在没有显式 mapping 之前也必须 `copy.ready=false`。整页 timing 原样保留与把 timing 重定向到新对象是两种不同操作，浏览器不得混写。

## 8. 各类型的 `type_details`

公共字段之外，各类型保留以下机器可判定信息：

### 8.1 `shape`

- `geometry_kind`：`prstGeom`、`custGeom`、`freeform`、`line`、`unknown`。
- `preset_geometry`、custom path 数量、adjust value 数量。
- 文本段落数、run 数、placeholder 类型、文字方向、自适应策略。
- fill / line / effect / 3D 的节点计数与主题引用。
- 若是纯文本框，`semantic_role_hint` 可标为 `title`、`body`、`label`，但仅为 heuristic。

### 8.2 `group`

- `group_transform.off/ext/chOff/chExt`。
- 直接子元素数量、后代数量、按 kind 计数。
- `contains_unsupported_descendant`、`contains_external_relationship`。
- 顶层 group 只有在整个子树关系闭包受支持、内部连接引用可闭合时，才可 `import-shape`。

### 8.3 `picture`

- `embed_rid` / `link_rid`、图片部件、MIME、字节数、像素宽高、图片 SHA-256。
- `src_rect` 裁剪、透明度、旋转、flip、duotone / recolor / artistic effect 节点摘要。
- `r:link`、外部 Target、缺少图片部件、图片部件带未知嵌套关系时 fail closed。

### 8.4 `chart`

- `chart_rid`、chart part、chart 类型、系列数、类别数、轴类型。
- chartStyle、chartColorStyle、内嵌 workbook、图片等 closure part 及哈希。
- 只有恰好一个原生 `c:chart` 引用，且 closure 完全属于当前 importer allowlist 时，才可直接导入。
- 外链 workbook、额外未知关系、缺失 part、未知 content type 均 fail closed。

### 8.5 `table`

- 行列数、cell 数、合并区域、每 cell 文本摘要、table style ID、主题依赖。
- 当前 `ppt-ooxml-importer 0.2.0-poc` 不支持表格 `graphicFrame` 的单对象导入；可检索但 `mode=none`，除非未来导入器版本明确增加支持。

### 8.6 `connector`

- connector geometry、起点 / 终点 `id` 与 `idx`、是否已连接、线端样式。
- 连接端引用子树外对象时，单独复制会失去语义；当前导入器会拒绝。只有两端无连接引用，或连接的对象都包含在同一待复制顶层子树内，才可通过静态门禁。

### 8.7 `diagram`

- `dgm:relIds` 的 data / layout / quickStyle / colors 关系、关联 part 和哈希。
- 可提取节点数、层级深度、可见文字作为检索字段。
- 当前 importer 不支持 SmartArt 关系闭包，必须 `status=unsupported`、`mode=none`；不能静默转图片。

### 8.8 `timing`

- C14N / normalized timing 哈希、tag counts、`cTn` ID、`spTgt` ID、触发事件、effect / motion 摘要。
- 每个 `spTgt` 必须解析到同页唯一视觉对象；视觉对象反向记录 `timing_asset_id` 与 effect 摘要。
- 未知 namespace / 元素、关系型属性、交互事件、媒体 / 声音 / command、chart / diagram / ink target、重复 `cTn` ID 或缺失 shape target 时 fail closed。

## 9. 几何与组合变换

几何必须同时记录：

- `local_bbox_emu`：对象在直接父 group 坐标系中的范围。
- `slide_bbox_emu`：组合所有祖先 `off/ext/chOff/chExt`、旋转和 flip 后，在 slide 坐标系中的轴对齐包围盒。
- `transform_to_slide`：2D affine matrix `[a,b,c,d,e,f]`。
- `normalized_bbox`：以 slide 宽高归一化到 `0..1`，供浏览器和检索排序。

若旋转、自定义几何或 Office 扩展无法被当前几何引擎精确解释，可保留轴对齐近似，但必须标 `geometry_status=axis_aligned_approx`；完全无法解析时为 `unknown`，不得生成误导性 crop。负坐标或超出 slide 不等于错误，应原样记录并在 crop 时裁到画布。

## 10. 依赖闭包与导入风险

### 10.1 关系记录

每一个对象子树中的 `r:embed`、`r:link`、`r:id` 都要解析为 `dependencies.relationships`。直接关系和递归 closure 分开保存。闭包 manifest 按以下 key 排序后计算哈希：

```text
from_part \0 relationship_type \0 resolved_part \0 content_type \0 part_sha256
```

主题、版式、母版属于 `context_parts`，不和图片 / 图表等直接 closure 混在一起。这样可以区分：

- 对象数据完整，但复制到目标主题后颜色 / 字体可能变化；
- 对象本身的必需媒体或图表数据不完整。

### 10.2 `importability`

`status` 只允许：

- `supported`：存在当前工具能安全执行的明确模式。
- `unsupported`：已知当前工具不能安全执行。
- `unknown`：解析不完整或出现未识别特性；行为等同 blocked。

`mode` 只允许：

- `import-shape`：复制当前顶层对象。
- `import-top-level-owner`：当前命中项是 nested，对外明确复制其顶层 owner，而不是伪称复制当前对象。
- `import-slide`：只能整页导入；必须警示会连同其他内容、母版、主题和 timing 一起进入目标文件。
- `retarget-timing`：只适用于通过窄 timing 子集门禁且已有显式 mapping 的资产。
- `none`：没有安全自动路径。

`risk` 只允许 `low`、`medium`、`high`、`blocked`：

- 纯自动静态门禁通过但未在 Office 原生打开的候选，最高只能是 `medium`。
- 主题 / 字体依赖、整页导入或 timing retarget 默认至少 `high`。
- 只有固定组件、固定 importer 版本、固定源 SHA，并完成 PowerPoint 与 WPS 原生验收后，才能标 `low`。
- `unsupported` / `unknown` 一律 `blocked`。

## 11. 可自动判定、启发式判定与 fail-closed 边界

### 11.1 可自动判定的结构事实

- ZIP CRC、重复 ZIP entry、Content Types、内部关系是否可解析。
- 源 deck SHA-256、部件 SHA-256、文件大小、mtime。
- deck / slide foreign key、`p:sldId`、page、slide part、shape ID、shape name、shape path、top-level / nested、z-order。
- OOXML kind / subtype、对象树、文字、基础样式引用、几何和可计算的 group transform。
- 图片、图表、表格、diagram 的关系与部件闭包。
- 原始 timing tag、`cTn`、`spTgt`、触发事件和目标对象映射。
- 当前固定版本 importer 的静态 support predicate。
- 精确 hash、重复内容组和路径别名候选。

这些事实仍须保存 parser / profile 版本，不能跨版本盲目复用。

### 11.2 只能作为 heuristic 的字段

- “登记图标”“科技感流程”“适合数据页”等语义标签。
- icon 类别、用途、审美风格、复杂度、推荐场景、主视觉判断。
- 文本角色、内容容量、信息密度和颜色风格。
- 一个元素 crop 是否足以代表完整视觉。

V1 的元素语义不依赖逐个打开页面人工判断，来源严格限定为：

- 当前对象自身的可见文字。
- 当前对象位于 group 时的同组文字。
- 与 `slide_bbox_emu` 距离最近、或与对象明显对齐的邻近文字。
- 页级目录的 `title_guess` 和页面可见文字。
- 文件名、collection 和页级 tags 只能作为弱上下文，不能单独决定元素语义。

这些来源拼成 `retrieval.context_text`；系统据此生成：

- `semantic_hint`：机器建议的用途或含义，例如“登记 / 注册图标”。它不是已确认标签。
- `selection_reason`：面向人的一句检索理由，必须说明命中了哪些同组、邻近或页标题证据。
- `candidate_score`：`0..1` 的检索排序分，只表示本次 query 与候选的相对匹配度；不代表美观度、可导入性、授权或人工认可。未执行 query 时允许为 `null`。
- `semantic_label`：只保留给人工确认后的规范名称；自动流程默认写空字符串。
- `human_confirmed`：自动记录固定为 `false`，只有独立人工标注流程才能改为 `true`。

所有 heuristic 必须带 `confidence`、`method` 和版本；低置信度不能改变 `importability`。浏览器不得把 `semantic_hint` 显示成“人工确认标签”，也不得因为 `candidate_score` 高而绕过静态导入门禁。

### 11.3 必须 fail closed 的情况

- 源文件 SHA-256 缺失、与页级目录不一致，或扫描期间文件发生变化。
- ZIP / XML 损坏、重复 entry、缺失 Content Type、缺失关系目标、孤立 `.rels`。
- 同页 `cNvPr/@id` 重复 / 非数值，或 shape path 不唯一。
- 对象关系为 external，或关系类型 / content type 不在当前 allowlist。
- 嵌套对象被请求为独立导入；只能在顶层 owner 被明确接受时提供 owner fallback。
- connector 引用待复制子树外的对象。
- 表格、SmartArt、OLE、ActiveX、contentPart、媒体、超链接、宏、数字签名或未知 graphicFrame。
- 图表 closure 含外链 workbook、未知关系、缺失 part 或不受支持的对象。
- timing 含未知元素、未知 namespace、关系属性、交互触发、媒体 / 声音 / command、chart / diagram / ink target、重复 timing ID 或未解析 shape target。
- 归一化遇到未知的可视扩展，不能证明其可以安全忽略。
- 短 ID hash prefix 冲突、内容迁移匹配不唯一或人工标签候选有歧义。

Fail closed 的记录可以继续出现在索引中，但必须 `copy.ready=false`，浏览器不得显示可执行按钮。

### 11.4 必须人工或原生 Office 验证的内容

- PowerPoint 与 WPS 中的显示、字体替换、裁剪、取消组合、图表数据编辑和动画窗格。
- 源主题到目标主题的颜色 / 字体变化是否可接受。
- 商用授权、字体许可和素材来源许可。
- 语义标签是否真的符合业务文案，而不是仅仅外形相似。

## 12. 增量构建策略

### 12.1 快速路径

1. 读取页级 `catalog.json` 作为发现清单。
2. 对每个源文件重新取 stat，并核对页级 `deck_sha256`。`size:mtime_ns` 只可做避免重复读盘的预筛，不能替代可信 SHA-256。
3. cache key 必须包含：`schema_version + parser_version + normalization_profile + deck_sha256`。
4. deck SHA、parser 和 profile 全部不变时，复用整 deck 的元素记录和 crop；只刷新路径别名。
5. deck SHA 改变时，用 `p:sldId` 匹配旧页并重算页 fingerprint；不能按旧 1-based 页码直接认定同一页。
6. 页 structure / render fingerprint 都不变时复用元素和 preview；只 structure 不变但 context 变时复用结构解析，重算 `visual_content_id` 并使 preview 失效。
7. 变化页重建对象树，通过 `shape_path` 维持 occurrence ID；shape ID 改变时，只能在 `component_sha256` 唯一匹配的情况下建立 alias。

### 12.2 页与渲染 fingerprint

```text
slide_structure_sha256 = SHA256(
  slide XML C14N + sorted direct dependency manifests
)

slide_render_sha256 = SHA256(
  slide_structure_sha256 + layout/master/theme context manifests
)
```

Preview 的 `render_fingerprint_sha256` 还要加入 renderer 名称、版本、DPI、字体环境摘要和 crop 参数；否则换渲染器后可能错误复用旧图。

### 12.3 人工标签迁移

- 人工标签和 native verification 写入 `state.json`，键为完整 `component_sha256 + visual_sha256 + importer_version`。
- 新 occurrence 与旧记录 hash 完全一致且匹配唯一时，可继承 manual tags。
- PowerPoint / WPS 验收只能继承到完全相同的源 SHA、component / visual hash 和 importer 版本；主题或 importer 变化后自动降回 `not_run`。
- 多个旧候选、hash blocked、短 ID 冲突或仅语义相似时不迁移，写入 `errors.jsonl` 供人工处理。

### 12.4 原子性和删除

- 每次构建输出 `elements.jsonl.tmp`、`summary.json.tmp`，验证后原子 rename。
- 扫描中源文件发生 size / mtime / SHA 变化时，该 deck 本轮失败，不能混入前后两个版本。
- 被移除的 occurrence 不留在公开 `elements.jsonl`；`state.json` 可保存 tombstone 与旧 ID，方便人工标签恢复。
- 一个 deck 失败可以继续扫描其他相互独立的 deck，但 summary 必须列出 failed deck 数量和 fail-closed 原因，不能把部分成功称为完整全库索引。

## 13. `summary.json` Canonical Schema

```json
{
  "schema": "ppt-element-catalog/summary-v1",
  "generated_at": "ISO-8601 UTC",
  "root": "/Users/fangyuan/Desktop/ppt/ppt",
  "source_policy": "read_only",
  "source_catalog": {
    "path": "/absolute/path/catalog.json",
    "schema": "ppt-template-catalog/v0.3",
    "generated_at": "ISO-8601 UTC",
    "sha256": "64-hex"
  },
  "generator": {
    "name": "ppt-element-catalog",
    "version": "0.1.0",
    "parser": "lxml + zipfile",
    "normalization_profile": "ppt-element-normalization/v1",
    "importer_contract": "ppt-ooxml-importer/0.2.0-poc"
  },
  "options": {
    "incremental": true,
    "render_policy": "lazy",
    "preview_dpi": 120,
    "include_nested": true,
    "include_timing_assets": true
  },
  "counts": {
    "decks_discovered": 1218,
    "decks_indexed": 0,
    "decks_reused": 0,
    "decks_failed": 0,
    "slides_indexed": 0,
    "slides_failed": 0,
    "records": 0,
    "visual_elements": 0,
    "timing_assets": 0,
    "top_level_elements": 0,
    "nested_elements": 0,
    "by_kind": {},
    "by_importability_status": {},
    "by_import_mode": {},
    "by_risk": {},
    "with_animation": 0,
    "with_external_relationships": 0,
    "hash_blocked": 0,
    "content_duplicate_groups": 0
  },
  "incremental": {
    "full_reparse_decks": 0,
    "reused_decks": 0,
    "reparsed_slides": 0,
    "reused_slides": 0,
    "aliases_migrated": 0,
    "ambiguous_migrations": 0
  },
  "previews": {
    "by_status": {
      "not_rendered": 0,
      "deck_thumbnail": 0,
      "exact_slide": 0,
      "component_crop": 0
    },
    "errors": 0,
    "not_applicable": 0
  },
  "fail_closed": {
    "count": 0,
    "reason_counts": {},
    "errors_file": "errors.jsonl"
  },
  "outputs": {
    "elements_jsonl": "elements.jsonl",
    "errors_jsonl": "errors.jsonl",
    "state_json": "state.json",
    "previews_dir": "previews"
  },
  "integrity": {
    "status": "pass",
    "elements_jsonl_sha256": "64-hex",
    "errors_jsonl_sha256": "64-hex",
    "duplicate_element_ids": 0,
    "unresolved_parent_ids": 0,
    "unresolved_timing_targets": 0
  }
}
```

## 14. 浏览器与复制命令约束

浏览器最少要显示：

- `source.relative_path`、`slide_number`、`shape_id`、`shape_path`、top-level / nested。
- `kind`、文字摘要、`slide_bbox_emu` / normalized bbox。
- 页预览、元素 crop 和 preview 状态。
- 依赖数量、动画状态、`importability.mode/risk/reasons`。
- PowerPoint / WPS 验证状态。

`preview.preview_status` 只允许：

- `not_rendered`：没有可用的可信预览；可以进入按需渲染队列。
- `deck_thumbnail`：只有现有 deck 缩略图 / montage，不能声称是当前页或当前元素的精确图。
- `exact_slide`：已有当前页的精确渲染，但尚未生成元素 crop。
- `component_crop`：已有由当前页精确渲染按 `slide_bbox_emu` 裁出的元素预览。

状态只能沿可信证据提升；crop 失败时保持 `exact_slide` 或更低级别，并把错误另存，不能仅因为存在一个 PNG 路径就标 `component_crop`。

按钮规则：

- 只有 `copy.ready=true` 才显示“复制命令”。
- `import-top-level-owner` 必须写明会复制整个组合，并显示 owner 的 `shape_id`。
- `import-slide` 必须写明会导入整页、源母版 / 主题和 timing，不能伪装成单组件。
- `retarget-timing` 在 mapping 尚未提供时不生成命令。
- `unsupported`、`unknown`、`blocked` 不允许通过前端参数绕过。
- 执行前重新计算源文件 SHA-256；与 `copy.source_sha256_expected` 不一致时终止。

## 15. 面向大资源库的分层扫描

为了避免再次出现“为找一个图标打开大量模板”的等待，索引构建分三层：

1. **L1 全库结构层**：解析所有 deck / slide / element 的 OOXML、对象树、文本、几何、关系、哈希和 timing 摘要，不渲染 crop。它是日常检索真源。
2. **L2 按需预览层**：对命中候选或常用 top-level 组件生成精确 slide preview 与 crop。render fingerprint 未变即可复用。
3. **L3 验证组件层**：把高频对象导入独立 fixture，经结构检查、PowerPoint 与 WPS 验收后提升为 `risk=low` 的已验证组件。

语义标签也应增量生成：先用文字、文件夹名、对象类型和基础视觉特征做便宜自动标签；只有高价值候选再做图像理解或人工标注。这样元素索引的首要收益来自一次 OOXML 扫描，而不是反复人工点开模板。

## 16. Schema 演进规则

- 新增可选字段可以保留 `element-v1`；改变字段语义、ID 公式、归一化规则或 importability 判定必须升级 schema / profile。
- 浏览器遇到高于自身支持版本的 schema 应停止加载并提示升级，不能忽略未知安全字段后继续提供复制按钮。
- importer 升级不会自动提升旧记录。必须用新 `importer_contract` 重新跑静态门禁；原生验证也按 importer 版本隔离。
- `SCHEMA.md` 是设计契约，实际生成器必须在 `summary.json` 中写出自身精确版本和所用 profile。
