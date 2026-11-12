#!/usr/bin/env python3
"""Build human-readable Markdown and HTML views for a PPT template catalog.

The catalog JSON remains the machine-readable source of truth.  This script
creates two disposable views next to it by default:

* ``模板资源包索引.md`` -- audit summary, distributions and usage notes.
* ``index.html`` -- a self-contained, searchable deck gallery.

No third-party Python packages are required.  The gallery references cached
deck previews with relative paths and uses DOM ``textContent`` rather than
HTML interpolation for catalog-derived strings.
"""

from __future__ import annotations

import argparse
import html
import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote


FAMILY_LABELS = {
    "about_us": "公司 / 品牌介绍",
    "agenda": "目录 / 议程",
    "ai_industry_report": "科技 / AI 行业页",
    "clients_partners": "客户 / 合作伙伴",
    "closing": "结束页",
    "content_general": "通用内容页",
    "cover": "封面",
    "cover_section": "章节过渡页",
    "data_chart": "数据图表",
    "finance_data": "财务数据",
    "financing_plan": "融资计划",
    "honors": "荣誉 / 资质",
    "human_resources": "人力资源",
    "org_architecture": "组织架构",
    "procurement": "采购 / 供应商",
    "production_operation": "生产 / 运营",
    "project_product_intro": "项目 / 产品介绍",
    "quality_inspection": "质量 / 检验",
    "service_system": "服务体系 / 流程",
    "social_value": "社会价值 / ESG",
    "strategy_report": "战略规划",
    "team_member": "团队成员",
    "timeline_history": "时间线 / 发展历程",
}

ASSET_KIND_LABELS = {
    "animation_library": "动画库",
    "chart_library": "图表库",
    "component_library": "组件库",
    "consulting_template": "咨询公司模板",
    "inspiration_handbook": "灵感手册",
    "layout_library": "版式库",
    "legacy_ppt": "旧版 PPT",
    "logic_diagram_library": "逻辑图示库",
    "report_template": "报告模板",
    "single_layout_template": "单页版式",
    "template_deck": "成套模板",
    "tutorial_or_demo": "教程 / 演示",
}

EDITABILITY_LABELS = {
    "mostly_native_editable": "以原生可编辑对象为主",
    "mixed_editability": "混合可编辑",
    "mostly_image_based": "以图片为主",
    "legacy_unknown": "旧格式，待原生检查",
    "unknown": "待检查",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Markdown and a static HTML browser from catalog.json."
    )
    parser.add_argument("--catalog", required=True, type=Path, help="Path to catalog.json")
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Output directory; defaults to the directory containing catalog.json",
    )
    parser.add_argument(
        "--audit",
        type=Path,
        help="Optional deep inventory JSON used for integrity and exclusion reporting",
    )
    return parser.parse_args()


def as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def atomic_write(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    temporary.write_text(payload, encoding="utf-8")
    os.replace(temporary, path)


def md_cell(value: Any) -> str:
    return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ")


def markdown_table(headers: list[str], rows: Iterable[Iterable[Any]]) -> str:
    rendered = [
        "| " + " | ".join(md_cell(header) for header in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    rendered.extend("| " + " | ".join(md_cell(cell) for cell in row) + " |" for row in rows)
    return "\n".join(rendered)


def counter_rows(counter: Counter[str], label_map: dict[str, str] | None = None) -> list[tuple[str, int]]:
    labels = label_map or {}
    return [
        (labels.get(key, key or "未标注"), count)
        for key, count in sorted(counter.items(), key=lambda item: (-item[1], item[0].casefold()))
    ]


def within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def relative_preview(raw_value: Any, catalog_dir: Path, output_dir: Path) -> str:
    """Return a catalog-local preview as a path relative to the HTML output."""
    raw = str(raw_value or "").strip()
    if not raw or "\x00" in raw:
        return ""
    source = Path(raw).expanduser()
    target = source.resolve() if source.is_absolute() else (catalog_dir / source).resolve()
    catalog_root = catalog_dir.resolve()
    if not within(target, catalog_root):
        return ""
    return Path(os.path.relpath(target, output_dir.resolve())).as_posix()


def catalog_open_url(deck_id: Any) -> str:
    """Return the native bridge URL for a stable catalog deck ID."""
    raw = str(deck_id or "").strip()
    if not raw:
        return ""
    return f"ppt-template-library://open/{quote(raw, safe='')}"


def build_aggregates(
    decks: list[dict[str, Any]], slides: list[dict[str, Any]]
) -> tuple[dict[str, Counter[str]], dict[str, Counter[str]], dict[str, Counter[str]]]:
    deck_counts = {
        "collection": Counter(),
        "asset_kind": Counter(),
        "aspect": Counter(),
    }
    page_counts = {
        "collection": Counter(),
        "asset_kind": Counter(),
        "aspect": Counter(),
        "layout_family": Counter(),
    }
    deck_families: dict[str, Counter[str]] = defaultdict(Counter)
    deck_by_id = {str(deck.get("deck_id", "")): deck for deck in decks}

    for deck in decks:
        deck_counts["collection"][str(deck.get("collection") or "未分组")] += 1
        deck_counts["asset_kind"][str(deck.get("asset_kind") or "unknown")] += 1
        deck_counts["aspect"][str(deck.get("aspect_label") or "未知比例")] += 1

    for slide in slides:
        deck_id = str(slide.get("deck_id", ""))
        deck = deck_by_id.get(deck_id, {})
        collection = str(slide.get("collection") or deck.get("collection") or "未分组")
        asset_kind = str(slide.get("asset_kind") or deck.get("asset_kind") or "unknown")
        aspect = str(deck.get("aspect_label") or "未知比例")
        family = str(slide.get("layout_family") or "unknown")
        page_counts["collection"][collection] += 1
        page_counts["asset_kind"][asset_kind] += 1
        page_counts["aspect"][aspect] += 1
        page_counts["layout_family"][family] += 1
        deck_families[deck_id][family] += 1

    return deck_counts, page_counts, deck_families


def paired_rows(
    deck_counter: Counter[str],
    page_counter: Counter[str],
    label_map: dict[str, str] | None = None,
) -> list[tuple[str, int, int]]:
    labels = label_map or {}
    keys = set(deck_counter) | set(page_counter)
    return [
        (labels.get(key, key or "未标注"), deck_counter.get(key, 0), page_counter.get(key, 0))
        for key in sorted(
            keys,
            key=lambda item: (-(deck_counter.get(item, 0)), item.casefold()),
        )
    ]


def compact_audit(audit: dict[str, Any]) -> dict[str, Any]:
    """Keep the reusable audit summary while dropping per-file bulk details."""
    compact_slides: dict[str, Any] = {}
    for key, value in as_dict(audit.get("slides")).items():
        if isinstance(value, dict):
            compact_slides[key] = {
                field: field_value
                for field, field_value in value.items()
                if field != "exact_histogram"
            }
        else:
            compact_slides[key] = value

    compact_sha: dict[str, Any] = {}
    for key, value in as_dict(audit.get("sha256")).items():
        if isinstance(value, dict):
            if value and all(not isinstance(item, (dict, list)) for item in value.values()):
                compact_sha[key] = {
                    field: field_value
                    for field, field_value in value.items()
                    if field != "duplicate_group_details"
                }
            elif "duplicate_group_details" in value:
                compact_sha[key] = {
                    field: field_value
                    for field, field_value in value.items()
                    if field != "duplicate_group_details"
                    and not isinstance(field_value, (dict, list))
                }
            else:
                compact_sha[f"{key}_count"] = len(value)
        elif isinstance(value, list):
            compact_sha[f"{key}_count"] = len(value)
        elif isinstance(value, (str, int, float, bool)) or value is None:
            compact_sha[key] = value

    return {
        "schema": "ppt-template-inventory-audit-summary/v1",
        "source_schema_version": audit.get("schema_version"),
        "root": audit.get("root"),
        "generated_at_epoch": audit.get("generated_at_epoch"),
        "scope_and_classification": as_dict(audit.get("scope_and_classification")),
        "pptx_zip_integrity": as_dict(audit.get("pptx_zip_integrity")),
        "legacy_ppt_integrity": as_dict(audit.get("legacy_ppt_integrity")),
        "slides": compact_slides,
        "thumbnails": as_dict(audit.get("thumbnails")),
        "sha256": compact_sha,
        "anomalies": as_dict(audit.get("anomalies")),
        "methodology": as_dict(audit.get("methodology")),
    }


def format_bytes(value: Any) -> str:
    try:
        size = float(value)
    except (TypeError, ValueError):
        return ""
    units = ["B", "KB", "MB", "GB", "TB"]
    unit = units[0]
    for unit in units:
        if abs(size) < 1024 or unit == units[-1]:
            break
        size /= 1024
    return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"


def audit_markdown(audit: dict[str, Any]) -> list[str]:
    scope = as_dict(audit.get("scope_and_classification"))
    raw = as_dict(scope.get("filesystem_extension_matches"))
    locks = as_dict(scope.get("excluded_office_lock_files"))
    mislabeled = as_dict(scope.get("excluded_mislabeled_non_presentation_zip"))
    valid = as_dict(scope.get("valid_presentation_catalog"))
    zip_integrity = as_dict(audit.get("pptx_zip_integrity"))
    legacy_integrity = as_dict(audit.get("legacy_ppt_integrity"))
    slide_summary = as_dict(as_dict(audit.get("slides")).get("valid_catalog_all"))
    thumbnail_summary = as_dict(as_dict(audit.get("thumbnails")).get("ooxml_presentations"))
    sha_catalog = as_dict(as_dict(audit.get("sha256")).get("valid_presentation_catalog"))
    excluded = as_list(as_dict(audit.get("anomalies")).get("excluded_files"))

    integrity_rows = [
        ("原始扩展名命中", raw.get("files", 0), format_bytes(raw.get("bytes", 0))),
        ("有效演示目录", valid.get("files", 0), format_bytes(valid.get("bytes", 0))),
        ("排除 Office / WPS 锁文件", locks.get("files", 0), format_bytes(locks.get("bytes", 0))),
        ("排除误标为 .pptx 的非演示 ZIP", mislabeled.get("files", 0), format_bytes(mislabeled.get("bytes", 0))),
        ("OOXML 演示文件", valid.get("ooxml_presentations", 0), ""),
        ("旧版 OLE 演示文件", valid.get("legacy_ole_presentations", 0), ""),
        ("ZIP 可打开 / CRC 完整", zip_integrity.get("zip_openable", 0), zip_integrity.get("full_member_crc_valid", 0)),
        ("OOXML 结构有效 / 无效", zip_integrity.get("ooxml_structure_valid", 0), zip_integrity.get("ooxml_structure_invalid", 0)),
        ("OLE 结构有效", legacy_integrity.get("ole_structure_valid", 0), ""),
        ("有效目录总页数", slide_summary.get("total_slides", 0), ""),
        ("OOXML 内嵌缩略图覆盖", thumbnail_summary.get("present", 0), f"{float(thumbnail_summary.get('coverage_ratio', 0)):.2%}"),
        ("有效目录唯一 SHA-256", sha_catalog.get("unique_sha256", 0), ""),
        ("重复组 / 多余副本", sha_catalog.get("duplicate_groups", 0), sha_catalog.get("duplicate_copies_beyond_first", 0)),
        ("重复副本额外占用", sha_catalog.get("duplicate_bytes_beyond_first", 0), format_bytes(sha_catalog.get("duplicate_bytes_beyond_first", 0))),
    ]
    excluded_rows = [
        (
            as_dict(item).get("classification", ""),
            as_dict(item).get("path", ""),
            as_dict(item).get("reason", ""),
        )
        for item in excluded
    ]
    return [
        "## 深度完整性审计",
        "",
        markdown_table(["审计项", "计数 / 数值", "补充"], integrity_rows),
        "",
        "### 排除文件明细",
        "",
        markdown_table(["分类", "路径", "原因"], excluded_rows),
        "",
        "> 精简审计数据已写入 `inventory-audit-summary.json`；不包含全量 `files` 列表和 SHA-256 重复组路径明细。",
        "",
    ]


def make_markdown(
    catalog: dict[str, Any],
    catalog_path: Path,
    output_dir: Path,
    decks: list[dict[str, Any]],
    slides: list[dict[str, Any]],
    deck_counts: dict[str, Counter[str]],
    page_counts: dict[str, Counter[str]],
    audit: dict[str, Any] | None = None,
    audit_path: Path | None = None,
) -> str:
    summary = as_dict(catalog.get("summary"))
    representatives = sum(not bool(deck.get("is_duplicate")) for deck in decks)
    duplicates = len(decks) - representatives
    previews = sum(bool(deck.get("preview")) for deck in decks)
    legacy = sum(str(deck.get("extension", "")).casefold() == ".ppt" for deck in decks)
    search_script = Path(__file__).resolve().parents[2] / "skills/模板标签化尝试/scripts/search-layout-index.mjs"
    index_script = Path(__file__).resolve().parent / "index_ppt_template_library.py"
    preview_script = Path(__file__).resolve().parent / "render_deck_previews.py"
    exact_preview_script = Path(__file__).resolve().parent / "render_exact_slide_previews.py"
    browser_script = Path(__file__).resolve()

    collection_rows = paired_rows(
        deck_counts["collection"], page_counts["collection"]
    )
    asset_rows = paired_rows(
        deck_counts["asset_kind"], page_counts["asset_kind"], ASSET_KIND_LABELS
    )
    aspect_rows = paired_rows(deck_counts["aspect"], page_counts["aspect"])
    family_rows = counter_rows(page_counts["layout_family"], FAMILY_LABELS)

    lines = [
        "# PPT 模板资源包映射清单",
        "",
        "> `catalog.json` 是机器可读真源；本页和 `index.html` 都可由脚本重新生成。",
        "",
        "## 核心统计",
        "",
        markdown_table(
            ["项目", "数量 / 值"],
            [
                ("扫描根目录", catalog.get("root", "")),
                ("清单生成时间", catalog.get("generated_at", "")),
                ("已索引演示文件", len(decks)),
                ("非重复代表文件", representatives),
                ("重复路径副本", duplicates),
                ("已映射页面", len(slides)),
                ("有预览映射的文件", previews),
                ("旧版 .ppt 文件", legacy),
                ("索引错误", summary.get("error_count", 0)),
                ("目录真源", catalog_path),
            ],
        ),
        "",
    ]
    if audit:
        lines.extend(audit_markdown(audit))
    lines.extend(
        [
        "## 按资源集合统计",
        "",
        markdown_table(["Collection", "文件数", "页数"], collection_rows),
        "",
        "## 按资源类型统计",
        "",
        markdown_table(["资源类型", "文件数", "页数"], asset_rows),
        "",
        "## 按页面版式统计",
        "",
        markdown_table(["版式家族", "页数"], family_rows),
        "",
        "## 按画布比例统计",
        "",
        markdown_table(["画布比例", "文件数", "页数"], aspect_rows),
        "",
        "## 自主调用方式",
        "",
        "先做页面级检索，再返回原始文件路径与真实页码。示例：",
        "",
        "```bash",
        f'node "{search_script}" --library ppt-resource-pack --query "年度总结 三项指标 时间线" --top 12',
        "```",
        "",
        "检索结果中的 `source_pptx` / `absolute_path` 和 `source_slide` / `template_page` "
        "共同定位可调用的原始页面。默认排除重复副本；确有需要时再显式包含。",
        "",
        "需要核对候选具体页时，可按 `slide_id` 生成按需预览：",
        "",
        "```bash",
        f'python3 "{exact_preview_script}" --catalog "{catalog_path}" --slide-id <slide_id>',
        "```",
        "",
        "重新生成清单与浏览页：",
        "",
        "```bash",
        f'python3 "{browser_script}" --catalog "{catalog_path}" --output-dir "{output_dir}"'
        + (f' --audit "{audit_path}"' if audit_path else ""),
        "```",
        "",
        "完整重建流水线的入口：",
        "",
        "```bash",
        f'python3 "{index_script}" --root <模板根目录> --output <索引输出目录> --sha256',
        f'python3 "{preview_script}" --catalog <索引输出目录/catalog.json> --preview-dir <索引输出目录/previews/decks>',
        f'python3 "{exact_preview_script}" --catalog <索引输出目录/catalog.json> --slide-id <slide_id>',
        f'python3 "{browser_script}" --catalog <索引输出目录/catalog.json>',
        "```",
        "",
        "## 使用边界",
        "",
        "- 自动标签和文本提取只用于检索，不等于设计验收；套用前必须打开候选原始页核对内容、构图和适配性。",
        "- Quick Look / 内嵌缩略图主要代表整份文件的首屏，不证明指定页面的动画、裁切、图层、字体和可编辑性。",
        "- 按需具体页预览由 LibreOffice / Poppler 生成，少数大型或复杂文件可能被拒绝，且字体替换不等同于 PowerPoint / WPS 原生效果。",
        "- `.ppt` 旧格式只做低置信度文件级或占位映射，必须在 PowerPoint / WPS 中原生检查。",
        "- 重复路径保留在 `catalog.json` 以便追溯，HTML 默认只展示 SHA-256 非重复代表文件。",
        "- 清单不推断素材版权或商业授权；调用前仍需确认来源、授权范围和客户交付边界。",
        "- 最终成稿需在 PowerPoint / WPS 中逐页检查文字、字体、裁切、图层、动画和编辑能力。",
        "",
        ]
    )
    return "\n".join(lines)


def safe_json_for_html(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return (
        payload.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def make_cards(
    decks: list[dict[str, Any]],
    deck_families: dict[str, Counter[str]],
    catalog_dir: Path,
    output_dir: Path,
) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    for deck in decks:
        deck_id = str(deck.get("deck_id") or "")
        family_counter = deck_families.get(deck_id, Counter())
        family_tags = [
            FAMILY_LABELS.get(family, family)
            for family, _count in sorted(
                family_counter.items(), key=lambda item: (-item[1], item[0])
            )[:4]
        ]
        collection = str(deck.get("collection") or "未分组")
        asset_kind = str(deck.get("asset_kind") or "unknown")
        aspect = str(deck.get("aspect_label") or "未知比例")
        deck_name = str(deck.get("deck_name") or deck.get("filename") or deck_id)
        relative_path = str(deck.get("relative_path") or deck.get("filename") or "")
        absolute_path = str(deck.get("absolute_path") or "")
        cards.append(
            {
                "id": deck_id,
                "name": deck_name,
                "collection": collection,
                "assetKind": asset_kind,
                "assetKindLabel": ASSET_KIND_LABELS.get(asset_kind, asset_kind),
                "aspect": aspect,
                "slideCount": int(deck.get("slide_count") or 0),
                "relativePath": relative_path,
                "absolutePath": absolute_path,
                "openUrl": catalog_open_url(deck_id),
                "preview": relative_preview(deck.get("preview"), catalog_dir, output_dir),
                "previewKind": str(deck.get("preview_kind") or "unavailable"),
                "tags": family_tags,
                "isDuplicate": bool(deck.get("is_duplicate")),
                "duplicateOf": str(deck.get("duplicate_of_deck_id") or ""),
                "theme": str(deck.get("theme_name") or ""),
            }
        )
    return cards


HTML_TEMPLATE = r'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>PPT 模板资源包映射清单</title>
  <style>
    :root {
      --bg: #f4f5f7; --panel: #fff; --ink: #172033; --muted: #667085;
      --line: #e4e7ec; --accent: #315efb; --chip: #eef2ff; --shadow: 0 10px 30px rgba(16,24,40,.08);
    }
    @media (prefers-color-scheme: dark) {
      :root { --bg:#101318; --panel:#181d25; --ink:#f3f5f8; --muted:#a6adbb; --line:#2d3440; --accent:#8aa4ff; --chip:#252d46; --shadow:0 10px 30px rgba(0,0,0,.25); }
    }
    * { box-sizing: border-box; }
    body { margin:0; color:var(--ink); background:var(--bg); font:14px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif; }
    header { padding:34px clamp(18px,4vw,56px) 24px; background:linear-gradient(135deg,#172554,#315efb); color:#fff; }
    header h1 { margin:0 0 8px; font-size:clamp(25px,4vw,40px); letter-spacing:-.02em; }
    header p { margin:0; opacity:.82; }
    main { padding:22px clamp(16px,4vw,56px) 56px; }
    .stats { display:flex; flex-wrap:wrap; gap:10px; margin:0 0 18px; }
    .stat { background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:11px 14px; box-shadow:var(--shadow); }
    .stat strong { display:block; font-size:19px; }
    .stat span { color:var(--muted); font-size:12px; }
    .toolbar { position:sticky; top:0; z-index:5; display:grid; grid-template-columns:minmax(220px,2fr) repeat(3,minmax(130px,1fr)); gap:10px; padding:13px; margin-bottom:12px; background:color-mix(in srgb,var(--bg) 88%,transparent); backdrop-filter:blur(14px); border:1px solid var(--line); border-radius:16px; }
    input,select { width:100%; min-height:42px; border:1px solid var(--line); border-radius:10px; padding:8px 11px; background:var(--panel); color:var(--ink); font:inherit; }
    .switches { grid-column:1/-1; display:flex; flex-wrap:wrap; gap:18px; color:var(--muted); }
    .switches label { display:flex; align-items:center; gap:7px; }
    .switches input { width:auto; min-height:auto; accent-color:var(--accent); }
    .result-line { margin:10px 2px 16px; color:var(--muted); }
    .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(270px,1fr)); gap:16px; }
    .card { display:flex; flex-direction:column; min-width:0; overflow:hidden; border:1px solid var(--line); border-radius:16px; background:var(--panel); box-shadow:var(--shadow); }
    .media { position:relative; aspect-ratio:16/9; display:grid; place-items:center; overflow:hidden; background:linear-gradient(145deg,var(--chip),var(--bg)); }
    .media img { width:100%; height:100%; object-fit:contain; background:#fff; }
    .placeholder { padding:20px; color:var(--muted); text-align:center; }
    .badge { position:absolute; right:9px; bottom:9px; padding:4px 8px; border-radius:999px; color:#fff; background:rgba(16,24,40,.72); font-size:11px; backdrop-filter:blur(5px); }
    .body { display:flex; flex:1; flex-direction:column; gap:10px; padding:14px; }
    .body h2 { margin:0; font-size:16px; line-height:1.4; }
    .meta { display:flex; flex-wrap:wrap; gap:6px; }
    .chip { padding:3px 8px; border-radius:999px; color:var(--accent); background:var(--chip); font-size:11px; }
    .path { overflow-wrap:anywhere; color:var(--muted); font:11px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace; }
    .actions { display:flex; flex-wrap:wrap; gap:8px; margin-top:auto; }
    button,.source-link { display:inline-flex; align-items:center; justify-content:center; border:1px solid var(--line); border-radius:9px; padding:7px 10px; color:var(--ink); background:var(--panel); cursor:pointer; font:inherit; text-decoration:none; }
    button:hover,.source-link:hover { border-color:var(--accent); color:var(--accent); }
    .source-link { color:#fff; border-color:var(--accent); background:var(--accent); }
    .source-link:hover { color:#fff; filter:brightness(1.08); }
    .empty { padding:54px 20px; border:1px dashed var(--line); border-radius:16px; color:var(--muted); text-align:center; }
    footer { margin-top:30px; padding-top:18px; border-top:1px solid var(--line); color:var(--muted); }
    @media (max-width:850px) { .toolbar { grid-template-columns:1fr 1fr; } .toolbar input[type="search"] { grid-column:1/-1; } }
    @media (max-width:520px) { .toolbar { grid-template-columns:1fr; position:static; } .toolbar input[type="search"], .switches { grid-column:1; } }
  </style>
</head>
<body>
  <header>
    <h1>PPT 模板资源包映射清单</h1>
    <p>机器清单生成于 __GENERATED_AT__ · 本页只用于发现候选，最终请在 PowerPoint / WPS 中核对原始页面。</p>
  </header>
  <main>
    <section class="stats" id="stats" aria-label="清单统计"></section>
    <section class="toolbar" aria-label="筛选器">
      <input id="query" type="search" placeholder="搜索文件名、路径、集合或标签…" autocomplete="off">
      <select id="collection" aria-label="按资源集合筛选"></select>
      <select id="assetKind" aria-label="按资源类型筛选"></select>
      <select id="aspect" aria-label="按画布比例筛选"></select>
      <div class="switches">
        <label><input id="duplicates" type="checkbox">包含重复路径副本</label>
        <label><input id="withPreview" type="checkbox">只显示有预览的文件</label>
      </div>
    </section>
    <div class="result-line" id="resultLine" aria-live="polite"></div>
    <section class="grid" id="grid" aria-label="模板文件卡片"></section>
    <div class="empty" id="empty" hidden>没有符合当前条件的模板文件。</div>
    <footer>边界：自动标签、Quick Look 缩略图和可编辑性评分均为检索线索，不是原生验收或版权授权证明。</footer>
  </main>
  <script id="catalog-data" type="application/json">__CATALOG_JSON__</script>
  <script>
    "use strict";
    const payload = JSON.parse(document.getElementById("catalog-data").textContent);
    const decks = payload.decks;
    const $ = (id) => document.getElementById(id);
    const controls = { query:$("query"), collection:$("collection"), assetKind:$("assetKind"), aspect:$("aspect"), duplicates:$("duplicates"), withPreview:$("withPreview") };

    function option(select, value, label) {
      const item = document.createElement("option"); item.value = value; item.textContent = label; select.appendChild(item);
    }
    function fillFilter(select, field, allLabel) {
      option(select, "", allLabel);
      [...new Set(decks.map((d) => d[field]).filter(Boolean))].sort((a,b) => a.localeCompare(b,"zh-CN")).forEach((value) => option(select,value,value));
    }
    fillFilter(controls.collection,"collection","全部资源集合");
    option(controls.assetKind,"","全部资源类型");
    const assetLabels = new Map(decks.map((d) => [d.assetKind,d.assetKindLabel]));
    [...assetLabels].sort((a,b) => a[1].localeCompare(b[1],"zh-CN")).forEach(([value,label]) => option(controls.assetKind,value,label));
    fillFilter(controls.aspect,"aspect","全部画布比例");

    const representativeCount = decks.filter((d) => !d.isDuplicate).length;
    const slideCount = payload.audit.totalSlides ?? decks.reduce((sum,d) => sum + d.slideCount,0);
    const validFiles = payload.audit.validFiles ?? decks.length;
    const previewCount = decks.filter((d) => !d.isDuplicate && d.preview).length;
    [[validFiles,"有效目录文件"],[representativeCount,"非重复代表"],[slideCount,"审计总页数"],[previewCount,"代表文件预览"]].forEach(([value,label]) => {
      const box=document.createElement("div"); box.className="stat";
      const strong=document.createElement("strong"); strong.textContent=Number(value).toLocaleString("zh-CN");
      const span=document.createElement("span"); span.textContent=label; box.append(strong,span); $("stats").appendChild(box);
    });

    function normalize(value) { return String(value || "").normalize("NFKC").toLocaleLowerCase("zh-CN"); }
    function matches(deck) {
      if (!controls.duplicates.checked && deck.isDuplicate) return false;
      if (controls.withPreview.checked && !deck.preview) return false;
      if (controls.collection.value && deck.collection !== controls.collection.value) return false;
      if (controls.assetKind.value && deck.assetKind !== controls.assetKind.value) return false;
      if (controls.aspect.value && deck.aspect !== controls.aspect.value) return false;
      const query=normalize(controls.query.value).trim();
      if (!query) return true;
      const haystack=normalize([deck.name,deck.relativePath,deck.collection,deck.assetKindLabel,deck.aspect,deck.theme,...deck.tags].join(" "));
      return query.split(/\s+/).every((term) => haystack.includes(term));
    }

    function chip(text) { const item=document.createElement("span"); item.className="chip"; item.textContent=text; return item; }
    function copyText(value, button) {
      const done=() => { const old=button.textContent; button.textContent="已复制"; setTimeout(() => button.textContent=old,1200); };
      if (navigator.clipboard && window.isSecureContext) { navigator.clipboard.writeText(value).then(done); return; }
      const area=document.createElement("textarea"); area.value=value; area.style.position="fixed"; area.style.opacity="0"; document.body.appendChild(area); area.select();
      try { document.execCommand("copy"); done(); } finally { area.remove(); }
    }
    function card(deck) {
      const article=document.createElement("article"); article.className="card";
      const media=document.createElement("div"); media.className="media";
      const placeholder=document.createElement("div"); placeholder.className="placeholder"; placeholder.textContent=deck.preview ? "正在载入预览…" : "暂无预览 · 请打开原始文件检查"; media.appendChild(placeholder);
      if (deck.preview) {
        const image=document.createElement("img"); image.loading="lazy"; image.alt=deck.name + " 首屏预览"; image.src=deck.preview;
        image.addEventListener("load",() => placeholder.remove()); image.addEventListener("error",() => image.remove()); media.prepend(image);
      }
      const badge=document.createElement("span"); badge.className="badge"; badge.textContent=deck.slideCount.toLocaleString("zh-CN") + " 页 · " + deck.aspect; media.appendChild(badge);
      const body=document.createElement("div"); body.className="body";
      const title=document.createElement("h2"); title.textContent=deck.name;
      const meta=document.createElement("div"); meta.className="meta"; meta.append(chip(deck.collection),chip(deck.assetKindLabel)); deck.tags.forEach((tag) => meta.append(chip(tag)));
      const path=document.createElement("div"); path.className="path"; path.textContent=deck.relativePath;
      const actions=document.createElement("div"); actions.className="actions";
      if (deck.openUrl) {
        const open=document.createElement("a"); open.className="source-link"; open.textContent="打开源 PPT"; open.href=deck.openUrl; actions.appendChild(open);
      }
      const copy=document.createElement("button"); copy.type="button"; copy.textContent="复制源文件路径"; copy.addEventListener("click",() => copyText(deck.absolutePath,copy)); actions.appendChild(copy);
      body.append(title,meta,path,actions); article.append(media,body); return article;
    }
    function render() {
      const filtered=decks.filter(matches).sort((a,b) => a.collection.localeCompare(b.collection,"zh-CN") || a.name.localeCompare(b.name,"zh-CN"));
      const fragment=document.createDocumentFragment(); filtered.forEach((deck) => fragment.appendChild(card(deck)));
      $("grid").replaceChildren(fragment); $("empty").hidden=filtered.length!==0;
      $("resultLine").textContent=`显示 ${filtered.length.toLocaleString("zh-CN")} / ${decks.length.toLocaleString("zh-CN")} 个文件；默认隐藏重复路径副本。`;
    }
    Object.values(controls).forEach((control) => control.addEventListener(control.type === "search" ? "input" : "change",render));
    render();
  </script>
</body>
</html>
'''


def make_html(
    catalog: dict[str, Any],
    cards: list[dict[str, Any]],
    audit: dict[str, Any] | None = None,
) -> str:
    generated_at = str(catalog.get("generated_at") or "未知时间")
    audit_scope = as_dict(as_dict(audit or {}).get("scope_and_classification"))
    audit_valid = as_dict(audit_scope.get("valid_presentation_catalog"))
    audit_slides = as_dict(as_dict(as_dict(audit or {}).get("slides")).get("valid_catalog_all"))
    payload = {
        "schema": "ppt-template-catalog-browser/v1",
        "generatedAt": generated_at,
        "decks": cards,
        "audit": {
            "validFiles": audit_valid.get("files"),
            "totalSlides": audit_slides.get("total_slides"),
        },
    }
    return (
        HTML_TEMPLATE.replace("__GENERATED_AT__", html.escape(generated_at, quote=True))
        .replace("__CATALOG_JSON__", safe_json_for_html(payload))
    )


def main() -> int:
    args = parse_args()
    catalog_path = args.catalog.expanduser().resolve()
    if not catalog_path.is_file():
        raise SystemExit(f"Catalog not found: {catalog_path}")
    output_dir = (args.output_dir or catalog_path.parent).expanduser().resolve()
    audit_path = args.audit.expanduser().resolve() if args.audit else None
    if audit_path and not audit_path.is_file():
        raise SystemExit(f"Audit not found: {audit_path}")
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    if not isinstance(catalog, dict):
        raise SystemExit("Catalog root must be a JSON object")
    decks = [item for item in as_list(catalog.get("decks")) if isinstance(item, dict)]
    slides = [item for item in as_list(catalog.get("slides")) if isinstance(item, dict)]
    audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path else None
    if audit is not None and not isinstance(audit, dict):
        raise SystemExit("Audit root must be a JSON object")
    deck_counts, page_counts, deck_families = build_aggregates(decks, slides)
    markdown = make_markdown(
        catalog,
        catalog_path,
        output_dir,
        decks,
        slides,
        deck_counts,
        page_counts,
        audit,
        audit_path,
    )
    cards = make_cards(decks, deck_families, catalog_path.parent, output_dir)
    browser = make_html(catalog, cards, audit)
    markdown_path = output_dir / "模板资源包索引.md"
    html_path = output_dir / "index.html"
    atomic_write(markdown_path, markdown)
    atomic_write(html_path, browser)
    audit_summary_path: Path | None = None
    if audit is not None:
        audit_summary_path = output_dir / "inventory-audit-summary.json"
        atomic_write(
            audit_summary_path,
            json.dumps(compact_audit(audit), ensure_ascii=False, indent=2) + "\n",
        )
    print(
        json.dumps(
            {
                "catalog": str(catalog_path),
                "decks": len(decks),
                "slides": len(slides),
                "markdown": str(markdown_path),
                "html": str(html_path),
                "audit_summary": str(audit_summary_path) if audit_summary_path else "",
                "generated_at": datetime.now(timezone.utc).isoformat(),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
