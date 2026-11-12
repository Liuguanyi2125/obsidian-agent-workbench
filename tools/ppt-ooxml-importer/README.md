# PPT OOXML Importer PoC

关系感知的 PPTX 原生资源导入器。目标不是截图复刻，而是把源 PPTX 中的原生对象及其 OOXML 依赖闭包安全地导入另一份 PPTX。

当前版本：`0.2.0-poc`

## 已支持

- 整页跨文件导入：保留源母版、版式、主题、媒体与整页 timing。
- 单个原生形状、连接线、组合对象及组合内图片。
- 原生图表及其 `chart.xml`、`chartStyle`、`chartColorStyle`、内嵌 `.xlsx` 和受支持的图表图片。
- shape ID、relationship ID、部件名和 master/layout 全局 ID 重映射。
- ZIP、relationship、Content Types、MIME、外链、宏和数字签名的 fail-closed 门禁。

## 基本用法

先检查源页与对象：

```bash
python3 ppt_ooxml_importer.py inspect "源文件.pptx" --slide 11
```

导入整页：

```bash
python3 ppt_ooxml_importer.py import-slide \
  --source "源文件.pptx" \
  --slide 432 \
  --target "目标文件.pptx" \
  --output "新文件.pptx"
```

导入单个组合或原生图表：

```bash
python3 ppt_ooxml_importer.py import-shape \
  --source "源文件.pptx" \
  --slide 11 \
  --shape-id 23 \
  --target "目标文件.pptx" \
  --target-slide 3 \
  --output "新文件.pptx"
```

输出文件必须是新路径；工具拒绝覆盖既有文件。

## 当前边界

- 不支持 SmartArt、表格 graphicFrame、OLE/ActiveX、音视频、超链接关系、宏和数字签名。
- 单对象导入不迁移 slide timing；需要动画时优先按整页导入。
- 单对象默认使用目标主题，主题色/字体可能随目标文件变化；整页导入使用源主题。
- 不支持的对象一律报错并不生成输出，不会静默栅格化。

正式生产前仍需在 PowerPoint 与 WPS 中检查选择、取消组合、图表数据编辑、动画窗格和字体替换。
