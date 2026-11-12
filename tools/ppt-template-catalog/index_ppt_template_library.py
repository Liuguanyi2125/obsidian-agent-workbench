#!/usr/bin/env python3
"""Build an incremental, searchable catalog from a directory of OOXML decks.

The implementation deliberately uses only the Python standard library.  It
reads the OOXML package directly instead of importing PowerPoint or
``python-pptx``.  The resulting ``catalog.json`` can also be queried by the
existing ``模板标签化尝试/scripts/search-layout-index.mjs`` script because the
top-level ``slides`` array exposes the expected page-level fields.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import posixpath
import re
import sys
import traceback
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import unquote, urlparse
from xml.etree import ElementTree as ET


SCHEMA = "ppt-template-catalog/v0.3"
PARSER_VERSION = "0.3.0"
SUPPORTED_EXTENSIONS = {".pptx", ".pptm", ".potx", ".potm", ".ppsx", ".ppsm"}
MAX_XML_BYTES = 128 * 1024 * 1024

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "dgm": "http://schemas.openxmlformats.org/drawingml/2006/diagram",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pr": "http://schemas.openxmlformats.org/package/2006/relationships",
}

R_ID = f"{{{NS['r']}}}id"
R_EMBED = f"{{{NS['r']}}}embed"
R_LINK = f"{{{NS['r']}}}link"


FAMILY_META: dict[str, dict[str, Any]] = {
    "cover": {
        "label": "封面",
        "best_for": "演示文稿封面、开场页或主标题页",
        "bad_for": "长正文、复杂图表和多个并列信息点",
        "rewrite_hint": "压成主标题 + 一句定位 + 时间或汇报对象。",
    },
    "agenda": {
        "label": "目录 / 议程",
        "best_for": "目录、议程、章节导航和内容总览",
        "bad_for": "单一观点展开或大段正文",
        "rewrite_hint": "保留 3-7 个短章节名，统一语法结构。",
    },
    "cover_section": {
        "label": "章节过渡页",
        "best_for": "章节分隔、主题切换和篇章过渡",
        "bad_for": "完整论证或复杂信息承载",
        "rewrite_hint": "只放章节号、章节名和一句提示语。",
    },
    "about_us": {
        "label": "公司 / 品牌介绍",
        "best_for": "公司简介、品牌定位、使命愿景和核心能力",
        "bad_for": "纯数据报表或详细执行流程",
        "rewrite_hint": "压成定位句 + 2-4 个核心事实。",
    },
    "project_product_intro": {
        "label": "项目 / 产品介绍",
        "best_for": "项目介绍、产品卖点、功能矩阵和应用场景",
        "bad_for": "财务明细或大段制度文本",
        "rewrite_hint": "按对象、痛点、方案、价值拆成短信息块。",
    },
    "ai_industry_report": {
        "label": "科技 / AI 行业页",
        "best_for": "人工智能、算法、机器人和科技行业介绍",
        "bad_for": "与科技主题无关的生活化内容",
        "rewrite_hint": "突出技术对象、能力边界和业务价值。",
    },
    "data_chart": {
        "label": "数据图表",
        "best_for": "指标、趋势、占比、对比和数据结论",
        "bad_for": "没有数字依据的纯叙事内容",
        "rewrite_hint": "保留一个结论标题、核心图表和必要注释。",
    },
    "finance_data": {
        "label": "财务数据",
        "best_for": "营收、利润、成本、预算和现金流分析",
        "bad_for": "无财务口径的泛化介绍",
        "rewrite_hint": "统一币种、周期和指标口径，先写结论。",
    },
    "strategy_report": {
        "label": "战略规划",
        "best_for": "战略、目标、路径、规划和增长打法",
        "bad_for": "没有层级关系的素材堆叠",
        "rewrite_hint": "压成目标 + 路径 + 关键动作。",
    },
    "timeline_history": {
        "label": "时间线 / 发展历程",
        "best_for": "发展历程、里程碑、阶段计划和路线图",
        "bad_for": "没有时间顺序的并列观点",
        "rewrite_hint": "统一时间粒度，每个节点只留事件与结果。",
    },
    "service_system": {
        "label": "服务体系 / 流程",
        "best_for": "服务流程、交付机制、售后体系和闭环",
        "bad_for": "与流程无关的纯图片展示",
        "rewrite_hint": "按起点、步骤、责任与结果组织。",
    },
    "production_operation": {
        "label": "生产 / 运营",
        "best_for": "生产、运营、制造、产能和供应链内容",
        "bad_for": "纯品牌情绪表达",
        "rewrite_hint": "突出环节、能力、产出和约束。",
    },
    "procurement": {
        "label": "采购 / 供应商",
        "best_for": "采购、招标、供应商和合同管理",
        "bad_for": "无供应链语义的内容",
        "rewrite_hint": "按对象、标准、流程和结果组织。",
    },
    "quality_inspection": {
        "label": "质量 / 检验",
        "best_for": "质量体系、检验标准、认证和品控",
        "bad_for": "无标准或结果的泛化描述",
        "rewrite_hint": "写清标准、动作、证据和结论。",
    },
    "team_member": {
        "label": "团队成员",
        "best_for": "团队、高管、专家和成员介绍",
        "bad_for": "长篇履历或复杂数据关系",
        "rewrite_hint": "每人保留姓名、角色和一条关键资历。",
    },
    "org_architecture": {
        "label": "组织架构",
        "best_for": "组织架构、部门关系和管理体系",
        "bad_for": "没有层级或归属关系的列表",
        "rewrite_hint": "减少层级，统一部门命名和汇报关系。",
    },
    "honors": {
        "label": "荣誉 / 资质",
        "best_for": "荣誉、奖项、证书、资质和专利",
        "bad_for": "需要完整叙事链条的正文",
        "rewrite_hint": "按年份或等级排序，证书名称尽量短。",
    },
    "clients_partners": {
        "label": "客户 / 合作伙伴",
        "best_for": "客户墙、伙伴矩阵、案例和 Logo 展示",
        "bad_for": "长说明文字或详细实施步骤",
        "rewrite_hint": "统一 Logo 尺寸，按类别或重要性分组。",
    },
    "financing_plan": {
        "label": "融资计划",
        "best_for": "融资、估值、资金用途和股权结构",
        "bad_for": "无投资决策信息的品牌介绍",
        "rewrite_hint": "写清金额、用途、周期和里程碑。",
    },
    "social_value": {
        "label": "社会价值 / ESG",
        "best_for": "社会责任、公益、环保和可持续发展",
        "bad_for": "纯销售或财务明细",
        "rewrite_hint": "用行动、覆盖范围和结果证明价值。",
    },
    "human_resources": {
        "label": "人力资源",
        "best_for": "招聘、人才、培训、绩效和员工发展",
        "bad_for": "无人员主题的业务流程",
        "rewrite_hint": "按对象、机制、动作和效果组织。",
    },
    "closing": {
        "label": "结束页",
        "best_for": "致谢、联系方式、Q&A 和演示收尾",
        "bad_for": "承载新的复杂信息",
        "rewrite_hint": "只保留致谢、行动号召或联系方式。",
    },
    "content_general": {
        "label": "通用内容页",
        "best_for": "一般说明、观点阐释和图文组合",
        "bad_for": "依赖专用结构的复杂数据或流程",
        "rewrite_hint": "提炼一个结论标题，再压缩正文层级。",
    },
}


FAMILY_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("closing", ("谢谢", "感谢", "致谢", "thanks", "thank you", "q&a", "questions")),
    ("agenda", ("目录", "议程", "大纲", "contents", "agenda", "章节导航")),
    ("timeline_history", ("时间线", "发展历程", "里程碑", "大事记", "发展阶段", "历史沿革", "路线图")),
    ("org_architecture", ("组织架构", "组织结构", "管理架构", "汇报关系", "部门架构")),
    ("team_member", ("团队", "成员", "高管", "创始人", "专家", "顾问", "核心人才")),
    ("honors", ("荣誉", "奖项", "证书", "资质", "认证", "专利")),
    ("clients_partners", ("合作伙伴", "客户", "客户案例", "合作案例", "logo墙", "伙伴")),
    ("financing_plan", ("融资", "投资", "估值", "资金用途", "股权", "商业计划书")),
    ("social_value", ("社会价值", "社会责任", "公益", "esg", "可持续", "环保")),
    ("human_resources", ("人力资源", "招聘", "人才", "培训", "绩效", "员工")),
    ("quality_inspection", ("质量", "品控", "质检", "检测", "检验", "认证", "iso")),
    ("procurement", ("采购", "供应商", "招采", "招标", "合同", "物料")),
    ("production_operation", ("生产", "运营", "制造", "工厂", "产线", "产能", "供应链")),
    ("service_system", ("服务体系", "服务流程", "交付流程", "售后", "服务能力", "闭环")),
    ("strategy_report", ("战略", "规划", "目标", "策略", "增长路径", "路线图", "关键举措")),
    ("finance_data", ("财务", "营收", "收入", "利润", "现金流", "成本", "预算", "毛利")),
    ("ai_industry_report", ("人工智能", "大模型", "智能制造", "机器人", "算法", "智能化", "ai")),
    ("about_us", ("关于我们", "公司介绍", "企业介绍", "品牌介绍", "公司简介", "使命", "愿景")),
    ("project_product_intro", ("项目介绍", "产品介绍", "方案介绍", "核心功能", "产品矩阵", "应用场景", "解决方案")),
]


DECK_CSV_FIELDS = [
    "deck_id",
    "relative_path",
    "absolute_path",
    "filename",
    "extension",
    "size_bytes",
    "mtime_utc",
    "mtime_ns",
    "sha256",
    "sha256_source",
    "duplicate_group_size",
    "duplicate_of_deck_id",
    "is_duplicate",
    "collection",
    "asset_kind",
    "deck_name",
    "preview",
    "preview_kind",
    "slide_count",
    "width_emu",
    "height_emu",
    "width_inches",
    "height_inches",
    "aspect_ratio",
    "aspect_label",
    "theme_name",
    "major_latin_font",
    "major_east_asian_font",
    "minor_latin_font",
    "minor_east_asian_font",
    "theme_fonts_json",
    "theme_colors_json",
    "source_fingerprint",
    "index_status",
]


SLIDE_CSV_FIELDS = [
    "slide_id",
    "deck_id",
    "deck_relative_path",
    "deck_name",
    "source_pptx",
    "relative_path",
    "collection",
    "asset_kind",
    "preview",
    "preview_kind",
    "template_page",
    "source_slide",
    "slide_part",
    "hidden",
    "title_guess",
    "section",
    "layout_family",
    "layout_type",
    "query_tags_json",
    "density",
    "tag_confidence",
    "visible_text",
    "text_blocks_json",
    "text_count",
    "meaningful_text_count",
    "character_count",
    "number_token_count",
    "year_token_count",
    "shape_count",
    "image_count",
    "chart_count",
    "chart_types_json",
    "chart_series_max",
    "chart_details_json",
    "table_count",
    "group_count",
    "connector_count",
    "graphic_frame_count",
    "diagram_count",
    "object_count",
    "max_image_coverage",
    "editability",
    "editable_score",
    "is_image_only",
    "content_pattern_json",
    "visual_slots_json",
    "best_for",
    "bad_for",
    "rewrite_hint",
    "tag_rationale_json",
]


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Index a directory of OOXML PowerPoint templates without python-pptx."
    )
    parser.add_argument("--root", required=True, type=Path, help="Root directory to scan recursively.")
    parser.add_argument("--output", required=True, type=Path, help="Directory for catalog.json and CSV outputs.")
    parser.add_argument(
        "--sha256",
        action="store_true",
        help="Compute and store each deck's SHA-256 (off by default for faster large-library scans).",
    )
    parser.add_argument(
        "--hash-cache",
        type=Path,
        help=(
            "Optional JSON hash inventory. Supports path-to-SHA dictionaries and records with "
            "path/relative_path + sha256; passing it also enables SHA-256 output."
        ),
    )
    parser.add_argument(
        "--inventory",
        type=Path,
        help=(
            "Optional deep inventory JSON. Excluded locks/non-presentation ZIPs are skipped and "
            "legacy OLE .ppt files receive file-level records with page-count placeholders."
        ),
    )
    parser.add_argument(
        "--no-incremental",
        action="store_true",
        help="Ignore a prior catalog.json and reparse every discovered deck.",
    )
    parser.add_argument("--force", action="store_true", help="Alias for --no-incremental.")
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Only index the first N deterministic paths; intended for smoke tests.",
    )
    args = parser.parse_args(argv)
    if args.limit < 0:
        parser.error("--limit must be zero or a positive integer")
    return args


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def iso_mtime(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def natural_key(value: str) -> list[Any]:
    return [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", value)]


def normalize_relative_path(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def source_collection(relative_path: str) -> str:
    return relative_path.split("/", 1)[0]


def classify_asset_kind(relative_path: str, filename: str, slide_count: int) -> str:
    text = f"{relative_path} {filename}".casefold()
    rules = [
        ("animation_library", ("动画", "轮播", "转场", "开场")),
        ("chart_library", ("数据图表", "图表", "data chart")),
        ("logic_diagram_library", ("逻辑图", "逻辑架构", "流程图", "架构图", "图示案例")),
        ("layout_library", ("版式库", "版式手册", "排版", "layout")),
        ("component_library", ("素材包", "图标", "箭头", "标题栏", "文本框", "背景")),
        ("consulting_template", ("咨询公司", "mck", "mckinsey", "bain", "deloitte", "pwc", "goldman", "accenture")),
        ("report_template", ("工作汇报", "总结汇报", "年度总结", "商业计划", "竞聘", "答辩")),
        ("tutorial_or_demo", ("教程", "demo", "示例", "案例")),
    ]
    for kind, keywords in rules:
        if any(keyword in text for keyword in keywords):
            return kind
    if slide_count >= 80:
        return "inspiration_handbook"
    if slide_count <= 8:
        return "single_layout_template"
    return "template_deck"


def inventory_by_path(inventory_path: Path | None) -> dict[str, dict[str, Any]]:
    if inventory_path is None:
        return {}
    payload = json.loads(inventory_path.expanduser().resolve().read_text(encoding="utf-8"))
    root = str(payload.get("root", "")) if isinstance(payload, dict) else ""
    result: dict[str, dict[str, Any]] = {}
    for item in payload.get("files", []) if isinstance(payload, dict) else []:
        if not isinstance(item, dict):
            continue
        candidates = [item.get("path")]
        relative = item.get("relative_path")
        if isinstance(relative, str) and root:
            candidates.append(os.path.join(root, relative))
        for candidate in candidates:
            if isinstance(candidate, str):
                result[normalize_cache_path(candidate)] = item
    return result


def deck_id_for(relative_path: str) -> str:
    digest = hashlib.sha256(relative_path.casefold().encode("utf-8")).hexdigest()[:20]
    return f"deck-{digest}"


def slide_id_for(deck_id: str, source_slide: int) -> str:
    return f"{deck_id}-s{source_slide:04d}"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def valid_sha256(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{64}", value) is not None


def normalize_cache_path(value: str, root_hint: str = "") -> str:
    if value.startswith("file://"):
        value = unquote(urlparse(value).path)
    value = os.path.expanduser(value)
    if root_hint and not os.path.isabs(value):
        value = os.path.join(root_hint, value)
    return os.path.normcase(os.path.normpath(value))


def load_hash_cache(path: Path | None) -> dict[str, dict[str, Any]]:
    """Load several common audit-inventory shapes into a normalized path map.

    The preferred record is ``{"path": ..., "bytes": ..., "mtime_ns": ...,
    "sha256": ...}``.  Size and mtime, when present, are checked before reuse.
    Simple ``{"/path/file.pptx": "<sha256>"}`` dictionaries and inverse
    ``{"<sha256>": ["/path/a.pptx", ...]}`` groups are accepted as well.
    """

    if path is None:
        return {}
    resolved = path.expanduser().resolve()
    with resolved.open("r", encoding="utf-8") as stream:
        payload = json.load(stream)
    root_hint = payload.get("root", "") if isinstance(payload, dict) else ""
    cache: dict[str, dict[str, Any]] = {}

    def add_record(record_path: Any, sha256: Any, record: dict[str, Any] | None = None) -> None:
        if not isinstance(record_path, str) or not valid_sha256(sha256):
            return
        source = record or {}
        item = {
            "sha256": sha256.casefold(),
            "size_bytes": source.get("size_bytes", source.get("bytes")),
            "mtime_ns": source.get("mtime_ns"),
        }
        cache[normalize_cache_path(record_path, root_hint)] = item

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            sha = node.get("sha256")
            if valid_sha256(sha):
                add_record(node.get("path") or node.get("absolute_path"), sha, node)
                relative = node.get("relative_path")
                if isinstance(relative, str):
                    add_record(relative, sha, node)
            for key, value in node.items():
                if isinstance(key, str) and valid_sha256(value):
                    add_record(key, value)
                elif valid_sha256(key) and isinstance(value, list):
                    for candidate in value:
                        add_record(candidate, key)
                elif isinstance(value, (dict, list)):
                    visit(value)
        elif isinstance(node, list):
            for item in node:
                visit(item)

    # Stage-one audit files can also contain large OOXML inspection trees.  A
    # dedicated ``files`` inventory is sufficient and avoids walking those
    # unrelated diagnostics.  Fall back to the generic walker for other JSON
    # shapes.
    if isinstance(payload, dict) and isinstance(payload.get("files"), list):
        visit(payload["files"])
    else:
        visit(payload)
    return cache


def cached_sha256_for(
    cache: dict[str, dict[str, Any]],
    *,
    path: Path,
    relative_path: str,
    root: Path,
    stat: os.stat_result,
) -> str:
    candidates = {
        normalize_cache_path(str(path.resolve())),
        normalize_cache_path(relative_path, str(root)),
    }
    for candidate in candidates:
        record = cache.get(candidate)
        if not record:
            continue
        size = record.get("size_bytes")
        mtime_ns = record.get("mtime_ns")
        if size is not None and int(size) != stat.st_size:
            continue
        if mtime_ns is not None and int(mtime_ns) != stat.st_mtime_ns:
            continue
        return str(record["sha256"])
    return ""


def discover_decks(
    root: Path,
    limit: int,
    inventory: dict[str, dict[str, Any]] | None = None,
) -> list[Path]:
    decks = [
        path
        for path in root.rglob("*")
        if path.is_file()
        and not path.name.startswith("~$")
        and (path.suffix.casefold() in SUPPORTED_EXTENSIONS or path.suffix.casefold() == ".ppt")
        and (
            not inventory
            or inventory.get(normalize_cache_path(str(path.resolve())), {}).get("catalog_included", True)
        )
    ]
    decks.sort(key=lambda item: natural_key(normalize_relative_path(item, root)))
    return decks[:limit] if limit else decks


def read_xml(package: zipfile.ZipFile, part_name: str) -> ET.Element:
    normalized = part_name.lstrip("/")
    info = package.getinfo(normalized)
    if info.file_size > MAX_XML_BYTES:
        raise ValueError(f"XML part exceeds {MAX_XML_BYTES} bytes: {normalized}")
    return ET.fromstring(package.read(normalized))


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def relationship_part_name(source_part: str) -> str:
    directory, filename = posixpath.split(source_part)
    return posixpath.join(directory, "_rels", f"{filename}.rels")


def resolve_target(source_part: str, target: str) -> str:
    if target.startswith("/"):
        return posixpath.normpath(target.lstrip("/"))
    return posixpath.normpath(posixpath.join(posixpath.dirname(source_part), target))


def load_relationships(package: zipfile.ZipFile, source_part: str) -> dict[str, dict[str, str]]:
    rel_part = relationship_part_name(source_part)
    if rel_part not in package.namelist():
        return {}
    root = read_xml(package, rel_part)
    relationships: dict[str, dict[str, str]] = {}
    for rel in root.findall("pr:Relationship", NS):
        rel_id = rel.get("Id", "")
        target = rel.get("Target", "")
        mode = rel.get("TargetMode", "Internal")
        relationships[rel_id] = {
            "id": rel_id,
            "type": rel.get("Type", ""),
            "target": target if mode == "External" else resolve_target(source_part, target),
            "target_mode": mode,
        }
    return relationships


def normalized_chart_type(element_name: str) -> str:
    """Collapse OOXML chart element names into stable search-facing families."""

    name = element_name.casefold()
    for prefix, normalized in (
        ("line", "line"),
        ("bar", "bar"),
        ("area", "area"),
        ("pie", "pie"),
        ("doughnut", "doughnut"),
        ("scatter", "scatter"),
        ("radar", "radar"),
        ("bubble", "bubble"),
        ("stock", "stock"),
        ("surface", "surface"),
        ("ofpie", "pie"),
    ):
        if name.startswith(prefix):
            return normalized
    return re.sub(r"chart$", "", name) or name


def cached_point_count(series: ET.Element) -> int:
    counts: list[int] = []
    for node in series.findall(".//c:ptCount", NS):
        try:
            counts.append(int(node.get("val", "0")))
        except ValueError:
            continue
    return max(counts, default=0)


def cached_axis_labels(series: ET.Element) -> list[str]:
    """Return cached category/x-axis labels in point-index order when available."""

    best: list[str] = []
    for axis_name in ("cat", "xVal"):
        axis = series.find(f"c:{axis_name}", NS)
        if axis is None:
            continue
        indexed: list[tuple[int, str]] = []
        for point in axis.findall(".//c:pt", NS):
            value_node = point.find("c:v", NS)
            value = clean_text(value_node.text or "") if value_node is not None else ""
            if not value:
                continue
            try:
                index = int(point.get("idx", str(len(indexed))))
            except ValueError:
                index = len(indexed)
            indexed.append((index, value))
        labels = [value for _index, value in sorted(indexed)]
        if len(labels) > len(best):
            best = labels
    return best


def chart_series_name(series: ET.Element) -> str:
    for node in series.findall(".//c:tx//c:v", NS):
        value = clean_text(node.text or "")
        if value:
            return value
    return ""


def extract_chart_details(
    package: zipfile.ZipFile,
    slide_part: str,
    slide_root: ET.Element,
) -> list[dict[str, Any]]:
    """Resolve slide chart relationships and expose type/series/category capacity."""

    relationships = load_relationships(package, slide_part)
    details: list[dict[str, Any]] = []
    seen_targets: set[str] = set()
    for chart_ref in slide_root.findall(".//c:chart", NS):
        rel_id = chart_ref.get(R_ID, "")
        rel = relationships.get(rel_id, {})
        target = str(rel.get("target") or "")
        if (
            not target
            or target in seen_targets
            or rel.get("target_mode") == "External"
            or target not in package.namelist()
        ):
            continue
        seen_targets.add(target)
        chart_root = read_xml(package, target)
        plot_area = chart_root.find(".//c:plotArea", NS)
        type_series_counts: Counter[str] = Counter()
        series_names: list[str] = []
        category_labels: list[str] = []
        category_count = 0
        raw_types: list[str] = []
        if plot_area is not None:
            for child in list(plot_area):
                element_name = local_name(child.tag)
                if not element_name.casefold().endswith("chart"):
                    continue
                chart_type = normalized_chart_type(element_name)
                raw_types.append(element_name)
                series = child.findall("c:ser", NS)
                type_series_counts[chart_type] += len(series)
                for item in series:
                    name = chart_series_name(item)
                    if name and name not in series_names:
                        series_names.append(name)
                    category_count = max(category_count, cached_point_count(item))
                    labels = cached_axis_labels(item)
                    if len(labels) > len(category_labels):
                        category_labels = labels
        details.append(
            {
                "chart_part": target,
                "types": sorted(type_series_counts),
                "raw_types": list(dict.fromkeys(raw_types)),
                "type_series_counts": dict(sorted(type_series_counts.items())),
                "series_count": sum(type_series_counts.values()),
                "category_count": category_count,
                "category_labels": category_labels,
                "series_names": series_names,
            }
        )
    return details


def presentation_metadata(package: zipfile.ZipFile) -> tuple[list[str], int, int]:
    presentation_part = "ppt/presentation.xml"
    if presentation_part not in package.namelist():
        raise ValueError("Missing ppt/presentation.xml")
    root = read_xml(package, presentation_part)
    relationships = load_relationships(package, presentation_part)

    slide_parts: list[str] = []
    for slide_id in root.findall("p:sldIdLst/p:sldId", NS):
        rel_id = slide_id.get(R_ID, "")
        rel = relationships.get(rel_id)
        if rel and rel["target_mode"] != "External" and rel["target"] in package.namelist():
            slide_parts.append(rel["target"])

    if not slide_parts:
        slide_parts = sorted(
            (
                name
                for name in package.namelist()
                if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
            ),
            key=natural_key,
        )

    slide_size = root.find("p:sldSz", NS)
    width = int(slide_size.get("cx", "0")) if slide_size is not None else 0
    height = int(slide_size.get("cy", "0")) if slide_size is not None else 0
    return slide_parts, width, height


def color_value(color_container: ET.Element) -> str:
    for node in color_container.iter():
        name = local_name(node.tag)
        if name == "srgbClr":
            return node.get("val", "").upper()
        if name == "sysClr":
            return (node.get("lastClr") or node.get("val") or "").upper()
        if name == "scrgbClr":
            return ",".join(node.get(key, "") for key in ("r", "g", "b"))
        if name in {"prstClr", "schemeClr"}:
            return node.get("val", "")
    return ""


def font_group(font_scheme: ET.Element | None, group_name: str) -> dict[str, Any]:
    if font_scheme is None:
        return {}
    group = font_scheme.find(f"a:{group_name}", NS)
    if group is None:
        return {}
    result: dict[str, Any] = {}
    for role in ("latin", "ea", "cs"):
        node = group.find(f"a:{role}", NS)
        result[role] = node.get("typeface", "") if node is not None else ""
    supplements = []
    for node in group.findall("a:font", NS):
        supplements.append({"script": node.get("script", ""), "typeface": node.get("typeface", "")})
    result["supplemental"] = supplements
    return result


def extract_themes(package: zipfile.ZipFile) -> list[dict[str, Any]]:
    theme_parts = sorted(
        (name for name in package.namelist() if re.fullmatch(r"ppt/theme/theme\d+\.xml", name)),
        key=natural_key,
    )
    themes: list[dict[str, Any]] = []
    for part_name in theme_parts:
        root = read_xml(package, part_name)
        color_scheme = root.find("a:themeElements/a:clrScheme", NS)
        colors: dict[str, str] = {}
        if color_scheme is not None:
            for child in list(color_scheme):
                colors[local_name(child.tag)] = color_value(child)
        font_scheme = root.find("a:themeElements/a:fontScheme", NS)
        themes.append(
            {
                "part": part_name,
                "name": root.get("name", ""),
                "color_scheme_name": color_scheme.get("name", "") if color_scheme is not None else "",
                "colors": colors,
                "font_scheme_name": font_scheme.get("name", "") if font_scheme is not None else "",
                "fonts": {
                    "major": font_group(font_scheme, "majorFont"),
                    "minor": font_group(font_scheme, "minorFont"),
                },
            }
        )
    return themes


def clean_text(value: str) -> str:
    value = value.replace("\u00a0", " ").replace("\u200b", "")
    return re.sub(r"[ \t\r\f\v]+", " ", value).strip()


def paragraphs_text(element: ET.Element) -> str:
    paragraphs: list[str] = []
    for paragraph in element.findall(".//a:p", NS):
        text = clean_text("".join(node.text or "" for node in paragraph.findall(".//a:t", NS)))
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs)


def shape_geometry(shape: ET.Element) -> tuple[int, int, int, int]:
    transform = shape.find("p:spPr/a:xfrm", NS)
    if transform is None:
        transform = shape.find("p:grpSpPr/a:xfrm", NS)
    if transform is None:
        return 0, 0, 0, 0
    offset = transform.find("a:off", NS)
    extent = transform.find("a:ext", NS)
    x = int(offset.get("x", "0")) if offset is not None else 0
    y = int(offset.get("y", "0")) if offset is not None else 0
    cx = int(extent.get("cx", "0")) if extent is not None else 0
    cy = int(extent.get("cy", "0")) if extent is not None else 0
    return x, y, cx, cy


def max_font_points(element: ET.Element) -> float:
    sizes: list[int] = []
    for node in element.findall(".//*[@sz]"):
        raw = node.get("sz", "")
        if raw.isdigit():
            sizes.append(int(raw))
    return max(sizes, default=0) / 100.0


def extract_text_blocks(slide_root: ET.Element, slide_height: int) -> tuple[list[dict[str, Any]], list[str]]:
    blocks: list[dict[str, Any]] = []
    for order, shape in enumerate(slide_root.findall(".//p:sp", NS), start=1):
        text = paragraphs_text(shape)
        if not text:
            continue
        placeholder = shape.find("p:nvSpPr/p:nvPr/p:ph", NS)
        placeholder_type = placeholder.get("type", "body") if placeholder is not None else ""
        x, y, cx, cy = shape_geometry(shape)
        blocks.append(
            {
                "order": order,
                "text": text,
                "placeholder_type": placeholder_type,
                "x": x,
                "y": y,
                "cx": cx,
                "cy": cy,
                "max_font_pt": round(max_font_points(shape), 2),
                "top_fraction": round(y / slide_height, 4) if slide_height else None,
            }
        )

    texts = [block["text"] for block in blocks]
    for table in slide_root.findall(".//a:tbl", NS):
        for cell in table.findall(".//a:tc", NS):
            text = paragraphs_text(cell)
            if text:
                texts.append(text)
    return blocks, texts


def guess_title(blocks: list[dict[str, Any]], fallback_texts: list[str], slide_height: int) -> str:
    if blocks:
        candidates: list[tuple[float, int, str]] = []
        for block in blocks:
            placeholder_type = block["placeholder_type"]
            if placeholder_type in {"dt", "ftr", "sldNum"}:
                continue
            text = clean_text(block["text"].replace("\n", " "))
            if not text:
                continue
            score = block["max_font_pt"] * 3.0
            if placeholder_type in {"title", "ctrTitle"}:
                score += 1000
            elif placeholder_type == "subTitle":
                score += 180
            if slide_height:
                score += max(0.0, 1.0 - block["y"] / slide_height) * 100
            if len(text) <= 45:
                score += 45
            elif len(text) > 120:
                score -= min(100, len(text) - 120)
            candidates.append((score, -block["order"], text))
        if candidates:
            title = max(candidates)[2]
            return title if len(title) <= 180 else title[:177] + "..."
    for text in fallback_texts:
        compact = clean_text(text.replace("\n", " "))
        if compact:
            return compact if len(compact) <= 180 else compact[:177] + "..."
    return ""


def picture_coverage(slide_root: ET.Element, slide_width: int, slide_height: int) -> float:
    if not slide_width or not slide_height:
        return 0.0
    slide_area = slide_width * slide_height
    maximum = 0.0
    for picture in slide_root.findall(".//p:pic", NS):
        _, _, cx, cy = shape_geometry(picture)
        if cx > 0 and cy > 0:
            maximum = max(maximum, min(1.0, (cx * cy) / slide_area))
    return round(maximum, 4)


def keyword_present(text: str, keyword: str) -> bool:
    token = keyword.casefold()
    if re.fullmatch(r"[a-z0-9][a-z0-9_&.+-]*", token):
        return re.search(rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])", text) is not None
    return token in text


def classify_editability(
    *,
    shape_count: int,
    image_count: int,
    chart_count: int,
    table_count: int,
    group_count: int,
    connector_count: int,
    diagram_count: int,
    character_count: int,
    max_image_coverage: float,
) -> tuple[str, float, bool, str]:
    native_units = shape_count + chart_count + table_count + group_count + connector_count + diagram_count
    is_image_only = image_count > 0 and native_units == 0 and character_count == 0
    if is_image_only:
        return "image_only", 0.0, True, "Only raster/image placements were detected on the slide."
    if native_units == 0 and image_count == 0 and character_count == 0:
        return "empty_or_master_only", 0.0, False, "No slide-level editable or image objects were detected."

    editable_weight = native_units + (1.0 if character_count else 0.0)
    score = editable_weight / max(1.0, editable_weight + image_count)
    if max_image_coverage >= 0.82:
        score -= 0.22
    elif max_image_coverage >= 0.55:
        score -= 0.10
    score = round(max(0.0, min(1.0, score)), 3)

    if score >= 0.85:
        label = "mostly_native_editable"
    elif score >= 0.60:
        label = "mostly_editable"
    elif score >= 0.30:
        label = "mixed_editable"
    else:
        label = "image_dominant"
    note = (
        f"Heuristic score from {native_units} native units, {image_count} image placements, "
        f"and max image coverage {max_image_coverage:.2f}."
    )
    return label, score, False, note


def density_for(character_count: int, object_count: int, text_count: int) -> str:
    score = character_count / 45.0 + object_count * 0.8 + text_count * 0.5
    if score < 7:
        return "low"
    if score >= 22:
        return "high"
    return "medium"


def content_pattern_for(title: str, counts: dict[str, int], text_count: int) -> list[str]:
    pattern: list[str] = []
    if title:
        pattern.append("标题")
    if counts["chart_count"]:
        pattern.extend(["数据图表", "结论 / 注释"])
    elif counts["table_count"]:
        pattern.extend(["表格", "说明 / 结论"])
    elif counts["image_count"] >= 3:
        pattern.extend(["多图", "图注 / 短说明"])
    elif text_count >= 5:
        pattern.append("多块正文")
    elif text_count >= 2:
        pattern.append("正文 / 副标题")
    if counts["group_count"]:
        pattern.append("组合结构")
    return list(dict.fromkeys(pattern or ["通用内容"]))


def visual_slots_for(counts: dict[str, int], max_image_coverage: float) -> list[str]:
    slots: list[str] = []
    if counts["image_count"]:
        slots.append("大图背景 / 主视觉" if max_image_coverage >= 0.55 else "图片")
    if counts["chart_count"]:
        slots.append("图表")
    if counts["table_count"]:
        slots.append("表格")
    if counts["diagram_count"] or counts["group_count"]:
        slots.append("关系图 / 组合图形")
    return slots


def classify_layout(
    *,
    source_slide: int,
    title: str,
    visible_text: str,
    text_count: int,
    character_count: int,
    number_token_count: int,
    year_token_count: int,
    counts: dict[str, int],
    density: str,
    editability: str,
    max_image_coverage: float,
) -> dict[str, Any]:
    normalized = visible_text.casefold()
    scores: defaultdict[str, int] = defaultdict(int)
    matched: defaultdict[str, list[str]] = defaultdict(list)
    for family, keywords in FAMILY_KEYWORDS:
        for keyword in keywords:
            if keyword_present(normalized, keyword):
                scores[family] += 10
                matched[family].append(keyword)

    if counts["chart_count"]:
        scores["data_chart"] += 14
    if counts["table_count"] and number_token_count >= 3:
        scores["data_chart"] += 9
    if number_token_count >= 6:
        scores["data_chart"] += 5
    if year_token_count >= 3:
        scores["timeline_history"] += 14
    if source_slide == 1 and character_count <= 180 and text_count <= 5:
        scores["cover"] += 8
    if source_slide > 1 and character_count <= 90 and text_count <= 3:
        scores["cover_section"] += 5

    if scores:
        priority = {family: len(FAMILY_META) - index for index, family in enumerate(FAMILY_META)}
        family = max(scores, key=lambda item: (scores[item], priority.get(item, 0)))
    else:
        family = "content_general"

    if family == "content_general":
        if counts["image_count"] >= 3:
            layout_type = "多图排版"
        elif max_image_coverage >= 0.65:
            layout_type = "大图背景图文页"
        elif text_count >= 5:
            layout_type = "多块文字内容页"
        elif counts["group_count"] or counts["diagram_count"]:
            layout_type = "关系图 / 组合结构页"
        else:
            layout_type = "通用图文内容页"
    elif family == "data_chart":
        if counts["chart_count"]:
            layout_type = "数据图表页"
        elif counts["table_count"]:
            layout_type = "数据表格页"
        else:
            layout_type = "数据指标页"
    else:
        layout_type = FAMILY_META[family]["label"]

    tags: list[str] = [family, FAMILY_META[family]["label"], density]
    tags.extend(matched.get(family, [])[:6])
    if title:
        tags.append("有标题")
    if counts["chart_count"]:
        tags.append("图表")
    if counts["table_count"]:
        tags.append("表格")
    if counts["image_count"] >= 3:
        tags.append("多图")
    elif counts["image_count"]:
        tags.append("图文")
    if counts["group_count"]:
        tags.append("组合对象")
    if year_token_count >= 3:
        tags.append("年份")
    tags.append(editability)
    tags = list(dict.fromkeys(tag for tag in tags if tag))

    confidence = "high" if matched.get(family) or counts["chart_count"] else "medium"
    if family == "content_general":
        confidence = "low"
    rationale = {
        "family_scores": dict(sorted(scores.items(), key=lambda item: (-item[1], item[0]))),
        "matched_keywords": dict(matched),
        "structural_basis": {
            "source_slide": source_slide,
            "text_count": text_count,
            "character_count": character_count,
            "number_token_count": number_token_count,
            "year_token_count": year_token_count,
            **counts,
        },
        "note": "Automatic tags are a retrieval aid and require preview-based human review before delivery.",
    }
    meta = FAMILY_META[family]
    return {
        "section": layout_type,
        "layout_family": family,
        "layout_type": layout_type,
        "query_tags": tags,
        "tag_confidence": confidence,
        "best_for": meta["best_for"],
        "bad_for": meta["bad_for"],
        "rewrite_hint": meta["rewrite_hint"],
        "tag_rationale": rationale,
    }


def parse_slide(
    package: zipfile.ZipFile,
    *,
    part_name: str,
    deck_id: str,
    deck_relative_path: str,
    source_slide: int,
    slide_width: int,
    slide_height: int,
) -> dict[str, Any]:
    root = read_xml(package, part_name)
    text_blocks, texts = extract_text_blocks(root, slide_height)
    texts = [clean_text(text) for text in texts if clean_text(text)]
    visible_text = "\n".join(texts)
    title = guess_title(text_blocks, texts, slide_height)

    shape_count = len(root.findall(".//p:sp", NS))
    picture_count = len(root.findall(".//p:pic", NS))
    blip_count = len(
        [
            node
            for node in root.findall(".//a:blip", NS)
            if node.get(R_EMBED) or node.get(R_LINK)
        ]
    )
    image_count = max(picture_count, blip_count)
    chart_count = len(root.findall(".//c:chart", NS))
    chart_details = extract_chart_details(package, part_name, root)
    chart_types = sorted(
        {chart_type for detail in chart_details for chart_type in detail.get("types", [])}
    )
    chart_series_max = max(
        (
            int(series_count)
            for detail in chart_details
            for series_count in detail.get("type_series_counts", {}).values()
        ),
        default=0,
    )
    table_count = len(root.findall(".//a:tbl", NS))
    group_count = len(root.findall(".//p:grpSp", NS))
    connector_count = len(root.findall(".//p:cxnSp", NS))
    graphic_frame_count = len(root.findall(".//p:graphicFrame", NS))
    diagram_count = len(root.findall(".//dgm:relIds", NS))
    object_count = (
        shape_count
        + image_count
        + chart_count
        + table_count
        + group_count
        + connector_count
        + diagram_count
    )
    counts = {
        "shape_count": shape_count,
        "image_count": image_count,
        "chart_count": chart_count,
        "table_count": table_count,
        "group_count": group_count,
        "connector_count": connector_count,
        "graphic_frame_count": graphic_frame_count,
        "diagram_count": diagram_count,
        "object_count": object_count,
    }

    character_count = len(re.sub(r"\s+", "", visible_text))
    number_tokens = re.findall(r"(?<![A-Za-z])[-+]?\d+(?:[.,]\d+)?%?", visible_text)
    year_tokens = re.findall(r"(?<!\d)(?:19|20)\d{2}(?!\d)", visible_text)
    max_coverage = picture_coverage(root, slide_width, slide_height)
    editability, editable_score, is_image_only, editability_note = classify_editability(
        shape_count=shape_count,
        image_count=image_count,
        chart_count=chart_count,
        table_count=table_count,
        group_count=group_count,
        connector_count=connector_count,
        diagram_count=diagram_count,
        character_count=character_count,
        max_image_coverage=max_coverage,
    )
    density = density_for(character_count, object_count, len(texts))
    classification = classify_layout(
        source_slide=source_slide,
        title=title,
        visible_text=visible_text,
        text_count=len(texts),
        character_count=character_count,
        number_token_count=len(number_tokens),
        year_token_count=len(year_tokens),
        counts=counts,
        density=density,
        editability=editability,
        max_image_coverage=max_coverage,
    )
    content_pattern = content_pattern_for(title, counts, len(texts))
    visual_slots = visual_slots_for(counts, max_coverage)

    return {
        "slide_id": slide_id_for(deck_id, source_slide),
        "deck_id": deck_id,
        "deck_relative_path": deck_relative_path,
        "template_page": source_slide,
        "source_slide": source_slide,
        "preview": "",
        "slide_part": part_name,
        "hidden": root.get("show") == "0",
        "title_guess": title,
        **classification,
        "content_pattern": content_pattern,
        "text_capacity": {
            "title": "short" if title and len(title) <= 45 else "long" if title else "none",
            "body": "low" if density == "low" else "high" if density == "high" else "medium",
            "blocks": len(texts),
        },
        "visual_slots": visual_slots,
        "density": density,
        "text_blocks": text_blocks,
        "texts": texts,
        "visible_text": visible_text,
        "visible_text_sample": visible_text[:500],
        "stats": {
            "text_count": len(texts),
            "meaningful_text_count": len(texts),
            "character_count": character_count,
            "number_token_count": len(number_tokens),
            "year_token_count": len(year_tokens),
            **counts,
            "chart_types": chart_types,
            "chart_series_max": chart_series_max,
            "max_image_coverage": max_coverage,
        },
        **counts,
        "chart_types": chart_types,
        "chart_series_max": chart_series_max,
        "chart_details": chart_details,
        "max_image_coverage": max_coverage,
        "editability": editability,
        "editable_score": editable_score,
        "is_image_only": is_image_only,
        "editability_note": editability_note,
        "risk": "Automatic structural classification; inspect a rendered preview before selecting this page.",
    }


def aspect_metadata(width: int, height: int) -> tuple[float | None, str]:
    if width <= 0 or height <= 0:
        return None, "unknown"
    ratio = width / height
    known = [
        (16 / 9, "16:9"),
        (4 / 3, "4:3"),
        (16 / 10, "16:10"),
        (3 / 2, "3:2"),
        (1.0, "1:1"),
        (9 / 16, "9:16"),
    ]
    value, label = min(known, key=lambda item: abs(item[0] - ratio))
    if abs(value - ratio) > 0.025:
        label = "landscape" if ratio > 1.05 else "portrait" if ratio < 0.95 else "square"
    return round(ratio, 6), label


def parse_deck(
    path: Path,
    root: Path,
    include_sha256: bool,
    known_sha256: str = "",
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    stat = path.stat()
    relative_path = normalize_relative_path(path, root)
    deck_id = deck_id_for(relative_path)
    with zipfile.ZipFile(path) as package:
        slide_parts, width, height = presentation_metadata(package)
        themes = extract_themes(package)
        slides = [
            parse_slide(
                package,
                part_name=part_name,
                deck_id=deck_id,
                deck_relative_path=relative_path,
                source_slide=index,
                slide_width=width,
                slide_height=height,
            )
            for index, part_name in enumerate(slide_parts, start=1)
        ]

    aspect_ratio, aspect_label = aspect_metadata(width, height)
    primary_theme = themes[0] if themes else {}
    primary_fonts = primary_theme.get("fonts", {})
    collection = source_collection(relative_path)
    deck_name = path.stem
    asset_kind = classify_asset_kind(relative_path, path.name, len(slides))
    for slide in slides:
        slide.update(
            {
                "deck_name": deck_name,
                "source_pptx": str(path.resolve()),
                "relative_path": relative_path,
                "collection": collection,
                "asset_kind": asset_kind,
                "preview": "",
                "preview_kind": "pending",
            }
        )
        slide["query_tags"] = list(
            dict.fromkeys(
                [
                    *slide.get("query_tags", []),
                    collection,
                    asset_kind,
                    *[part for part in re.split(r"[/\\\s_\-—·]+", relative_path) if len(part) >= 2],
                ]
            )
        )
    deck = {
        "deck_id": deck_id,
        "relative_path": relative_path,
        "absolute_path": str(path.resolve()),
        "filename": path.name,
        "deck_name": deck_name,
        "collection": collection,
        "asset_kind": asset_kind,
        "preview": "",
        "preview_kind": "pending",
        "extension": path.suffix.casefold(),
        "size_bytes": stat.st_size,
        "mtime_utc": iso_mtime(stat.st_mtime),
        "mtime_ns": stat.st_mtime_ns,
        "sha256": known_sha256 or (sha256_file(path) if include_sha256 else ""),
        "sha256_source": "hash_cache" if known_sha256 else "computed" if include_sha256 else "not_requested",
        "duplicate_group_size": 1,
        "duplicate_of_deck_id": "",
        "is_duplicate": False,
        "source_fingerprint": f"{stat.st_size}:{stat.st_mtime_ns}",
        "slide_count": len(slides),
        "slide_ids": [slide["slide_id"] for slide in slides],
        "width_emu": width,
        "height_emu": height,
        "width_inches": round(width / 914400, 4) if width else None,
        "height_inches": round(height / 914400, 4) if height else None,
        "aspect_ratio": aspect_ratio,
        "aspect_label": aspect_label,
        "theme_name": primary_theme.get("name", ""),
        "theme_fonts": primary_fonts,
        "theme_colors": primary_theme.get("colors", {}),
        "themes": themes,
        "index_status": "parsed",
    }
    return deck, slides


def legacy_deck_from_inventory(
    path: Path,
    root: Path,
    record: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Represent legacy binary PPT pages without claiming OOXML-level analysis."""

    stat = path.stat()
    relative_path = normalize_relative_path(path, root)
    deck_id = deck_id_for(relative_path)
    slide_count = max(0, int(record.get("slide_count") or 0))
    collection = source_collection(relative_path)
    deck_name = path.stem
    asset_kind = classify_asset_kind(relative_path, path.name, slide_count)
    sha256 = str(record.get("sha256") or "")
    slides: list[dict[str, Any]] = []
    for source_slide in range(1, slide_count + 1):
        slides.append(
            {
                "slide_id": slide_id_for(deck_id, source_slide),
                "deck_id": deck_id,
                "deck_relative_path": relative_path,
                "deck_name": deck_name,
                "source_pptx": str(path.resolve()),
                "relative_path": relative_path,
                "collection": collection,
                "asset_kind": asset_kind,
                "template_page": source_slide,
                "source_slide": source_slide,
                "preview": "",
                "preview_kind": "legacy_pending_native_render",
                "slide_part": "",
                "hidden": False,
                "title_guess": "",
                "section": "旧版 PPT 页面（待原生预览）",
                "layout_family": "content_general",
                "layout_type": "legacy_ppt_unknown",
                "query_tags": ["content_general", "legacy_ppt", collection, asset_kind],
                "tag_confidence": "low",
                "best_for": "在原生 PowerPoint/WPS 预览确认后作为候选模板页使用",
                "bad_for": "未经预览直接自动套用",
                "rewrite_hint": "先转存为 PPTX 或原生渲染，再补齐页级标签。",
                "tag_rationale": {"note": "Legacy OLE .ppt; only file page count is indexed."},
                "content_pattern": ["待原生预览"],
                "text_capacity": {"title": "unknown", "body": "unknown", "blocks": "unknown"},
                "visual_slots": [],
                "density": "unknown",
                "text_blocks": [],
                "texts": [],
                "visible_text": "",
                "visible_text_sample": "",
                "stats": {},
                "shape_count": 0,
                "image_count": 0,
                "chart_count": 0,
                "chart_types": [],
                "chart_series_max": 0,
                "chart_details": [],
                "table_count": 0,
                "group_count": 0,
                "connector_count": 0,
                "graphic_frame_count": 0,
                "diagram_count": 0,
                "object_count": 0,
                "max_image_coverage": 0.0,
                "editability": "unknown_legacy_ppt",
                "editable_score": 0.0,
                "is_image_only": False,
                "editability_note": "Legacy OLE .ppt was not structurally parsed by the OOXML indexer.",
                "risk": "Native PowerPoint/WPS preview is required before selection.",
            }
        )
    deck = {
        "deck_id": deck_id,
        "relative_path": relative_path,
        "absolute_path": str(path.resolve()),
        "filename": path.name,
        "deck_name": deck_name,
        "collection": collection,
        "asset_kind": asset_kind,
        "preview": "",
        "preview_kind": "legacy_pending_native_render",
        "extension": path.suffix.casefold(),
        "size_bytes": stat.st_size,
        "mtime_utc": iso_mtime(stat.st_mtime),
        "mtime_ns": stat.st_mtime_ns,
        "sha256": sha256,
        "sha256_source": "inventory" if sha256 else "not_available",
        "duplicate_group_size": 1,
        "duplicate_of_deck_id": "",
        "is_duplicate": False,
        "source_fingerprint": f"{stat.st_size}:{stat.st_mtime_ns}",
        "slide_count": slide_count,
        "slide_ids": [slide["slide_id"] for slide in slides],
        "width_emu": 0,
        "height_emu": 0,
        "width_inches": None,
        "height_inches": None,
        "aspect_ratio": None,
        "aspect_label": "unknown_legacy",
        "theme_name": "",
        "theme_fonts": {},
        "theme_colors": {},
        "themes": [],
        "index_status": "legacy_file_level",
    }
    return deck, slides


def load_previous_catalog(output: Path) -> dict[str, Any] | None:
    path = output / "catalog.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if data.get("schema") != SCHEMA:
        return None
    if data.get("generator", {}).get("version") != PARSER_VERSION:
        return None
    return data


def atomic_write_text(path: Path, text: str) -> None:
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    temporary.write_text(text, encoding="utf-8", newline="")
    os.replace(temporary, path)


def json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def deck_csv_row(deck: dict[str, Any]) -> dict[str, Any]:
    fonts = deck.get("theme_fonts", {})
    major = fonts.get("major", {})
    minor = fonts.get("minor", {})
    return {
        **{field: deck.get(field, "") for field in DECK_CSV_FIELDS},
        "major_latin_font": major.get("latin", ""),
        "major_east_asian_font": major.get("ea", ""),
        "minor_latin_font": minor.get("latin", ""),
        "minor_east_asian_font": minor.get("ea", ""),
        "theme_fonts_json": json_text(fonts),
        "theme_colors_json": json_text(deck.get("theme_colors", {})),
    }


def slide_csv_row(slide: dict[str, Any]) -> dict[str, Any]:
    stats = slide.get("stats", {})
    return {
        **{field: slide.get(field, "") for field in SLIDE_CSV_FIELDS},
        "query_tags_json": json_text(slide.get("query_tags", [])),
        "chart_types_json": json_text(slide.get("chart_types", [])),
        "chart_series_max": slide.get("chart_series_max", 0),
        "chart_details_json": json_text(slide.get("chart_details", [])),
        "text_blocks_json": json_text(slide.get("text_blocks", [])),
        "text_count": stats.get("text_count", 0),
        "meaningful_text_count": stats.get("meaningful_text_count", 0),
        "character_count": stats.get("character_count", 0),
        "number_token_count": stats.get("number_token_count", 0),
        "year_token_count": stats.get("year_token_count", 0),
        "content_pattern_json": json_text(slide.get("content_pattern", [])),
        "visual_slots_json": json_text(slide.get("visual_slots", [])),
        "tag_rationale_json": json_text(slide.get("tag_rationale", {})),
    }


def render_csv(rows: Iterable[dict[str, Any]], fields: list[str]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return stream.getvalue()


def annotate_duplicates(decks: list[dict[str, Any]], slides: list[dict[str, Any]]) -> None:
    """Mark byte-identical decks without dropping their source-path mappings."""

    groups: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for deck in decks:
        sha256 = deck.get("sha256", "")
        if valid_sha256(sha256):
            groups[sha256].append(deck)
    for members in groups.values():
        members.sort(key=lambda deck: natural_key(deck["relative_path"]))
        representative = members[0]
        for index, deck in enumerate(members):
            deck["duplicate_group_size"] = len(members)
            deck["duplicate_of_deck_id"] = "" if index == 0 else representative["deck_id"]
            deck["is_duplicate"] = index > 0
    deck_meta = {deck["deck_id"]: deck for deck in decks}
    for slide in slides:
        deck = deck_meta.get(slide["deck_id"], {})
        slide["is_duplicate_deck"] = bool(deck.get("is_duplicate"))
        slide["duplicate_of_deck_id"] = deck.get("duplicate_of_deck_id", "")


def write_outputs(
    output: Path,
    *,
    root: Path,
    include_sha256: bool,
    incremental: bool,
    discovered_count: int,
    decks: list[dict[str, Any]],
    slides: list[dict[str, Any]],
    errors: list[dict[str, Any]],
    parsed_count: int,
    reused_count: int,
    hash_cache_path: Path | None,
    inventory_path: Path | None,
    hash_cache_entries: int,
    hash_cache_hits: int,
) -> None:
    generated_at = utc_now()
    family_counts = Counter(slide["layout_family"] for slide in slides)
    collection_counts = Counter(deck.get("collection", "") for deck in decks)
    asset_kind_counts = Counter(deck.get("asset_kind", "") for deck in decks)
    duplicate_decks = sum(bool(deck.get("is_duplicate")) for deck in decks)
    catalog = {
        "schema": SCHEMA,
        "generated_at": generated_at,
        "root": str(root.resolve()),
        "generator": {
            "name": "index_ppt_template_library.py",
            "version": PARSER_VERSION,
            "parser": "Python standard library zipfile + xml.etree.ElementTree",
        },
        "options": {
            "sha256": include_sha256,
            "incremental": incremental,
            "hash_cache": str(hash_cache_path.expanduser().resolve()) if hash_cache_path else "",
            "inventory": str(inventory_path.expanduser().resolve()) if inventory_path else "",
        },
        "summary": {
            "discovered_decks": discovered_count,
            "indexed_decks": len(decks),
            "indexed_slides": len(slides),
            "parsed_decks": parsed_count,
            "reused_decks": reused_count,
            "hash_cache_entries": hash_cache_entries,
            "hash_cache_hits": hash_cache_hits,
            "error_count": len(errors),
            "duplicate_decks": duplicate_decks,
            "layout_family_counts": dict(sorted(family_counts.items())),
            "collection_counts": dict(sorted(collection_counts.items())),
            "asset_kind_counts": dict(sorted(asset_kind_counts.items())),
        },
        "page_numbering_rule": "template_page equals source_slide; both are 1-based within each deck.",
        "decks": decks,
        "slides": slides,
    }
    error_payload = {
        "schema": f"{SCHEMA}/errors",
        "generated_at": generated_at,
        "root": str(root.resolve()),
        "count": len(errors),
        "errors": errors,
    }
    atomic_write_text(output / "catalog.json", json.dumps(catalog, ensure_ascii=False, indent=2) + "\n")
    atomic_write_text(output / "decks.csv", render_csv((deck_csv_row(deck) for deck in decks), DECK_CSV_FIELDS))
    atomic_write_text(output / "slides.csv", render_csv((slide_csv_row(slide) for slide in slides), SLIDE_CSV_FIELDS))
    atomic_write_text(output / "errors.json", json.dumps(error_payload, ensure_ascii=False, indent=2) + "\n")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    root = args.root.expanduser().resolve()
    output = args.output.expanduser().resolve()
    if not root.is_dir():
        raise SystemExit(f"--root is not a directory: {root}")
    output.mkdir(parents=True, exist_ok=True)

    incremental = not (args.no_incremental or args.force)
    include_sha256 = bool(args.sha256 or args.hash_cache)
    try:
        hash_cache = load_hash_cache(args.hash_cache)
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as error:
        raise SystemExit(f"Unable to read --hash-cache {args.hash_cache}: {error}") from error
    try:
        inventory = inventory_by_path(args.inventory)
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as error:
        raise SystemExit(f"Unable to read --inventory {args.inventory}: {error}") from error
    previous = load_previous_catalog(output) if incremental else None
    previous_decks = {
        deck.get("relative_path", ""): deck for deck in (previous or {}).get("decks", [])
    }
    previous_slides_by_deck: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for slide in (previous or {}).get("slides", []):
        previous_slides_by_deck[slide.get("deck_id", "")].append(slide)
    for items in previous_slides_by_deck.values():
        items.sort(key=lambda slide: int(slide.get("source_slide", 0)))

    paths = discover_decks(root, args.limit, inventory)
    decks: list[dict[str, Any]] = []
    slides: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    parsed_count = 0
    reused_count = 0
    hash_cache_hits = 0

    for path in paths:
        relative_path = normalize_relative_path(path, root)
        expected_deck_id = deck_id_for(relative_path)
        try:
            stat = path.stat()
            fingerprint = f"{stat.st_size}:{stat.st_mtime_ns}"
            cached = previous_decks.get(relative_path)
            known_sha256 = cached_sha256_for(
                hash_cache,
                path=path,
                relative_path=relative_path,
                root=root,
                stat=stat,
            )
            cached_or_known_sha = (cached or {}).get("sha256", "") or known_sha256
            can_reuse = bool(
                cached
                and cached.get("deck_id") == expected_deck_id
                and cached.get("source_fingerprint") == fingerprint
                and (not include_sha256 or cached_or_known_sha)
                and len(previous_slides_by_deck.get(expected_deck_id, []))
                == int(cached.get("slide_count", -1))
            )
            if can_reuse:
                deck = dict(cached)
                deck["absolute_path"] = str(path.resolve())
                deck["index_status"] = "reused"
                if include_sha256 and not deck.get("sha256") and known_sha256:
                    deck["sha256"] = known_sha256
                    deck["sha256_source"] = "hash_cache"
                    hash_cache_hits += 1
                deck_slides = [dict(item) for item in previous_slides_by_deck[expected_deck_id]]
                for slide in deck_slides:
                    slide["deck_relative_path"] = relative_path
                reused_count += 1
            else:
                inventory_record = inventory.get(normalize_cache_path(str(path.resolve())), {})
                if inventory_record.get("classification") == "legacy_ppt_ole":
                    deck, deck_slides = legacy_deck_from_inventory(path, root, inventory_record)
                else:
                    deck, deck_slides = parse_deck(path, root, include_sha256, known_sha256)
                if known_sha256:
                    hash_cache_hits += 1
                parsed_count += 1
            decks.append(deck)
            slides.extend(deck_slides)
        except Exception as error:  # Continue cataloging other independent decks.
            errors.append(
                {
                    "deck_id": expected_deck_id,
                    "relative_path": relative_path,
                    "absolute_path": str(path.resolve()),
                    "stage": "parse_deck",
                    "error_type": type(error).__name__,
                    "message": str(error),
                    "traceback": traceback.format_exc(limit=8),
                }
            )

    decks.sort(key=lambda deck: natural_key(deck["relative_path"]))
    slides.sort(key=lambda slide: (natural_key(slide["deck_relative_path"]), slide["source_slide"]))
    annotate_duplicates(decks, slides)
    write_outputs(
        output,
        root=root,
        include_sha256=include_sha256,
        incremental=incremental,
        discovered_count=len(paths),
        decks=decks,
        slides=slides,
        errors=errors,
        parsed_count=parsed_count,
        reused_count=reused_count,
        hash_cache_path=args.hash_cache,
        inventory_path=args.inventory,
        hash_cache_entries=len(hash_cache),
        hash_cache_hits=hash_cache_hits,
    )
    if args.inventory:
        inventory_source = args.inventory.expanduser().resolve()
        atomic_write_text(output / "inventory-audit.json", inventory_source.read_text(encoding="utf-8"))
    print(
        json.dumps(
            {
                "root": str(root),
                "output": str(output),
                "decks": len(decks),
                "slides": len(slides),
                "parsed": parsed_count,
                "reused": reused_count,
                "errors": len(errors),
                "hash_cache_entries": len(hash_cache),
                "hash_cache_hits": hash_cache_hits,
            },
            ensure_ascii=False,
        )
    )
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
