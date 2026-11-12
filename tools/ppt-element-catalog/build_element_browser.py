#!/usr/bin/env python3
"""Build offline HTML and Markdown views for a PPT element catalog.

Visual thesis: a restrained, dense operations surface with cobalt accents and
clear status hierarchy, not a marketing page or a dashboard-card mosaic.
Content plan: inventory status, sticky retrieval controls, reusable-component
rows, dependency evidence, and copy-safe locator/import commands.
Interaction thesis: instant local filtering, keyboard-first search, progressive
result rendering, and explicit copy feedback.

Inputs
------
* ``elements.jsonl``: one canonical ``ppt-element-catalog/element`` record per
  line (a small set of legacy aliases is also accepted).
* ``summary.json``: extraction summary and aggregate counts.

Outputs
-------
* ``index.html``: self-contained CSS, JavaScript, and normalized catalog data.
* ``元素索引.md``: compact audit and usage view.

The public HTML never embeds source absolute paths.  Commands and locators use
resource-library-relative paths, and unsupported elements never expose an
active import action.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shlex
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Sequence


KIND_LABELS = {
    "chart": "图表",
    "connector": "连接线",
    "diagram": "图示",
    "graphicframe": "图形框架",
    "group": "组合",
    "grpsp": "组合",
    "image": "图片",
    "media": "媒体",
    "ole": "嵌入对象",
    "pic": "图片",
    "picture": "图片",
    "shape": "形状",
    "smartart": "SmartArt",
    "table": "表格",
    "text": "文本叶子",
    "unknown": "未识别",
}

EDITABILITY_LABELS = {
    "native_editable": "原生可编辑",
    "mixed": "混合可编辑",
    "image_based": "图片型",
    "limited": "有限可编辑",
    "unknown": "待检查",
}

ANIMATION_LABELS = {
    "present": "含动画",
    "none": "无动画",
    "unknown": "待检查",
}

IMPORT_STATUS_LABELS = {
    "supported": "支持导入",
    "unsupported": "不支持直接导入",
    "unknown": "导入能力待检查",
}

RISK_LABELS = {
    "low": "低风险",
    "medium": "中风险",
    "high": "高风险",
    "blocked": "已阻断",
    "unknown": "待检查",
}

PREVIEW_STATUS_LABELS = {
    "component_crop": "组件裁图",
    "exact_slide": "精确页预览",
    "deck_thumbnail": "整份文件缩略图（非精确页）",
    "not_rendered": "预览未渲染",
}

ABSOLUTE_USER_PATH = re.compile(r"(?:file://)?/Users/[^/\s\"']+(?:/[^\s\"']*)?")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate an offline browser and Markdown index from PPT element JSONL."
    )
    parser.add_argument("--elements", required=True, type=Path, help="Path to elements.jsonl")
    parser.add_argument("--summary", required=True, type=Path, help="Path to summary.json")
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory that will receive index.html and 元素索引.md",
    )
    parser.add_argument("--html-name", default="index.html", help="HTML output filename")
    parser.add_argument("--markdown-name", default="元素索引.md", help="Markdown output filename")
    parser.add_argument(
        "--max-html-elements",
        type=int,
        default=20000,
        help="Hard cap for records embedded in the self-contained HTML (default: 20000)",
    )
    parser.add_argument(
        "--candidate-score-threshold",
        type=float,
        default=0.5,
        help="Include non-default records at or above this candidate score (default: 0.5)",
    )
    return parser.parse_args()


def as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    if value in (None, ""):
        return []
    return [value]


def first(*values: Any, default: Any = "") -> Any:
    for value in values:
        if value is not None and value != "":
            return value
    return default


def clean_text(value: Any, limit: int = 240) -> str:
    text = re.sub(r"\s+", " ", str("" if value is None else value)).strip()
    if limit and len(text) > limit:
        return text[: max(1, limit - 1)].rstrip() + "…"
    return text


def clean_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return ""
    return clean_text(value, 0)


def bool_or_none(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"true", "yes", "y", "1", "present", "with", "有", "含动画"}:
            return True
        if normalized in {"false", "no", "n", "0", "none", "without", "无", "无动画"}:
            return False
    return None


def atomic_write(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    temporary.write_text(payload, encoding="utf-8")
    os.replace(temporary, path)


def read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise SystemExit(f"Expected a JSON object in {path}")
    return payload


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"Invalid JSONL at {path}:{line_number}: {exc}") from exc
            if not isinstance(record, dict):
                raise SystemExit(f"Expected an object at {path}:{line_number}")
            records.append(record)
    return records


def candidate_roots(summary: dict[str, Any]) -> list[Path]:
    options = as_dict(summary.get("options"))
    source_catalog = as_dict(summary.get("source_catalog"))
    candidates = [
        summary.get("root"),
        summary.get("source_root"),
        options.get("root"),
        options.get("source_root"),
        options.get("library_root"),
        source_catalog.get("root"),
        source_catalog.get("library_root"),
    ]
    roots: list[Path] = []
    for raw in candidates:
        text = str(raw or "").strip()
        if text and Path(text).is_absolute():
            roots.append(Path(text))
    return roots


def source_catalog_dir(summary: dict[str, Any]) -> Path | None:
    raw = str(as_dict(summary.get("source_catalog")).get("path") or "").strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    return path.parent if path.is_absolute() else None


def record_catalog_dir(records: Sequence[dict[str, Any]]) -> Path | None:
    """Recover the page-catalog directory when an older summary omitted it."""
    for record in records:
        source = as_dict(record.get("source"))
        raw = str(
            first(
                source.get("catalog_path"),
                record.get("catalog_path"),
                default="",
            )
            or ""
        ).strip()
        if not raw:
            continue
        path = Path(raw).expanduser()
        if path.is_absolute():
            return path.parent
    return None


def within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def public_preview_path(
    value: Any, catalog_dir: Path | None, output_dir: Path
) -> str:
    """Map a catalog preview to an output-relative, non-secret reference."""
    raw = str(value or "").strip().replace("\\", "/")
    if raw.startswith("file://"):
        raw = raw[7:]
    if not raw or "\x00" in raw:
        return ""
    path = Path(raw).expanduser()
    if catalog_dir is not None:
        root = catalog_dir.resolve()
        target = path.resolve() if path.is_absolute() else (root / path).resolve()
        if not within(target, root):
            return ""
        relative = Path(os.path.relpath(target, output_dir.resolve())).as_posix()
        if "/Users/" in relative or re.search(r"(?:^|/)Users/[^/]+/", relative):
            return ""
        return relative
    if path.is_absolute():
        return ""
    safe_parts = [part for part in PurePosixPath(raw).parts if part not in {"", ".", "..", "/"}]
    return PurePosixPath(*safe_parts).as_posix() if safe_parts else ""


def _relative_after_marker(parts: Sequence[str]) -> tuple[str, ...] | None:
    lowered = [part.casefold() for part in parts]
    markers = [
        ("desktop", "ppt", "ppt"),
        ("ppt", "ppt"),
        ("documents", "new project"),
    ]
    for marker in markers:
        marker_list = list(marker)
        for index in range(len(lowered) - len(marker_list) + 1):
            if lowered[index : index + len(marker_list)] == marker_list:
                tail = tuple(parts[index + len(marker_list) :])
                if tail:
                    return tail
    return None


def public_relative_path(value: Any, roots: Sequence[Path]) -> str:
    """Return a portable path without a username-bearing absolute prefix."""
    raw = str(value or "").strip().replace("\\", "/")
    if raw.startswith("file://"):
        raw = raw[7:]
    if not raw or "\x00" in raw:
        return ""
    path = Path(raw)
    if path.is_absolute():
        for root in roots:
            try:
                relative = path.relative_to(root)
            except ValueError:
                continue
            return PurePosixPath(*relative.parts).as_posix()
        marked = _relative_after_marker(path.parts)
        if marked:
            return PurePosixPath(*marked).as_posix()
        return path.name

    safe_parts = [part for part in PurePosixPath(raw).parts if part not in {"", ".", "..", "/"}]
    return PurePosixPath(*safe_parts).as_posix() if safe_parts else ""


def sanitize_command_token(token: Any, roots: Sequence[Path], position: int) -> str:
    text = str(token or "").strip()
    if not text:
        return ""
    if "=" in text:
        prefix, value = text.split("=", 1)
        if value.startswith(("/", "file://")):
            return f"{prefix}={public_relative_path(value, roots)}"
    if text.startswith(("/", "file://")):
        if position == 0 and Path(text.replace("file://", "")).name.casefold().startswith("python"):
            return "python3"
        return public_relative_path(text, roots)
    # Defense in depth for a display string accidentally passed as one argv item.
    text = ABSOLUTE_USER_PATH.sub(lambda match: public_relative_path(match.group(0), roots), text)
    return text


def sanitize_command(
    argv: Any,
    display: Any,
    roots: Sequence[Path],
) -> tuple[list[str], str]:
    raw_argv = argv if isinstance(argv, list) else []
    if not raw_argv and display:
        try:
            raw_argv = shlex.split(str(display))
        except ValueError:
            raw_argv = []
    safe_argv = [
        sanitized
        for index, token in enumerate(raw_argv)
        if (sanitized := sanitize_command_token(token, roots, index))
    ]
    rendered = shlex.join(safe_argv) if safe_argv else ""
    if "/Users/" in rendered or "file:///Users/" in rendered:
        return [], ""
    return safe_argv, rendered


def number_text(value: Any) -> str:
    if value in (None, ""):
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return clean_scalar(value)
    if number.is_integer():
        return str(int(number))
    return f"{number:.4f}".rstrip("0").rstrip(".")


def bbox_display(geometry: dict[str, Any]) -> str:
    normalized = as_dict(first(geometry.get("normalized_bbox"), geometry.get("bbox_normalized"), default={}))
    if normalized:
        values = [normalized.get(key) for key in ("x", "y", "w", "h")]
        try:
            numbers = [float(value) for value in values]
        except (TypeError, ValueError):
            numbers = []
        if len(numbers) == 4:
            if max(abs(value) for value in numbers) <= 1.5:
                return " · ".join(
                    f"{key} {value * 100:.1f}%" for key, value in zip(("x", "y", "w", "h"), numbers)
                )
            return " · ".join(f"{key} {number_text(value)}" for key, value in zip(("x", "y", "w", "h"), numbers))
    emu = as_dict(first(geometry.get("slide_bbox_emu"), geometry.get("local_bbox_emu"), default={}))
    if emu:
        return " · ".join(
            f"{key} {number_text(emu.get(key))}" for key in ("x", "y", "cx", "cy") if emu.get(key) is not None
        )
    raw = geometry.get("bbox")
    if isinstance(raw, list) and len(raw) >= 4:
        return " · ".join(f"{key} {number_text(value)}" for key, value in zip(("x", "y", "w", "h"), raw[:4]))
    if isinstance(raw, dict):
        return " · ".join(f"{key} {number_text(raw.get(key))}" for key in ("x", "y", "w", "h") if key in raw)
    if any(key in geometry for key in ("x", "y", "cx", "cy")):
        units = clean_scalar(geometry.get("units"))
        rendered = " · ".join(
            f"{key} {number_text(geometry.get(key))}"
            for key in ("x", "y", "cx", "cy")
            if geometry.get(key) is not None
        )
        return f"{rendered}{f' · {units}' if units else ''}"
    return "待提取"


def normalize_kind(record: dict[str, Any], source: dict[str, Any]) -> tuple[str, str, str]:
    raw_kind = clean_scalar(first(record.get("kind"), record.get("element_kind"), record.get("type"), default="unknown"))
    subtype = clean_scalar(first(record.get("subtype"), record.get("shape_kind"), source.get("xml_kind")))
    kind_key = raw_kind.casefold().replace("p:", "").replace("_", "") or "unknown"
    canonical = {
        "grpsp": "group",
        "graphicframe": "graphicframe",
        "cxnsp": "connector",
        "sp": "shape",
    }.get(kind_key, kind_key)
    return canonical, KIND_LABELS.get(canonical, raw_kind or "未识别"), subtype


def derive_editability(record: dict[str, Any], kind: str, subtype: str) -> str:
    explicit = first(record.get("editability"), record.get("editable"), default=None)
    if isinstance(explicit, dict):
        explicit = first(
            explicit.get("classification"),
            explicit.get("status"),
            explicit.get("label"),
            explicit.get("kind"),
            default=None,
        )
    parsed = bool_or_none(explicit)
    if parsed is True:
        return "native_editable"
    if parsed is False:
        return "image_based"
    if isinstance(explicit, str) and explicit.strip():
        value = explicit.casefold().replace("-", "_").replace(" ", "_")
        aliases = {
            "native": "native_editable",
            "editable": "native_editable",
            "mostly_native_editable": "native_editable",
            "mixed_editability": "mixed",
            "image": "image_based",
            "raster": "image_based",
            "mostly_image_based": "image_based",
        }
        return aliases.get(value, value if value in EDITABILITY_LABELS else "unknown")
    combined = f"{kind} {subtype}".casefold()
    if any(token in combined for token in ("pic", "picture", "image", "video", "audio")):
        return "image_based"
    if any(token in combined for token in ("ole", "contentpart")):
        return "limited"
    if kind in {"shape", "group", "graphicframe", "connector", "table", "chart", "diagram", "smartart", "text"}:
        return "native_editable"
    return "unknown"


def normalize_animation(record: dict[str, Any]) -> tuple[str, str]:
    animation = record.get("animation")
    details = as_dict(animation)
    present = bool_or_none(
        first(
            details.get("present"),
            details.get("is_target"),
            record.get("has_animation"),
            animation if not details else None,
            default=None,
        )
    )
    if present is None and (as_list(details.get("effects")) or as_list(details.get("sp_tgt_ids"))):
        present = True
    status = "present" if present is True else "none" if present is False else "unknown"
    notes: list[str] = []
    if bool_or_none(details.get("targeted")) is True:
        notes.append("对象被时间轴直接引用")
    direct = first(details.get("direct_target_count"), details.get("target_count"), default=None)
    if direct not in (None, ""):
        notes.append(f"直接目标 {clean_scalar(direct)}")
    retarget = clean_scalar(details.get("retarget_status"))
    if retarget:
        notes.append(f"重定向 {retarget}")
    unsupported = [clean_text(item, 80) for item in as_list(details.get("unsupported_reasons")) if clean_text(item, 80)]
    notes.extend(unsupported[:3])
    return status, "；".join(notes)


def dependency_view(record: dict[str, Any], roots: Sequence[Path]) -> tuple[str, list[str]]:
    raw_dependencies = first(record.get("dependencies"), record.get("deps"), default={})
    dependencies = as_dict(raw_dependencies)
    if isinstance(raw_dependencies, list):
        relationships = [as_dict(item) for item in raw_dependencies]
    else:
        relationships = [as_dict(item) for item in as_list(dependencies.get("relationships"))]
    closure_parts = [as_dict(item) for item in as_list(dependencies.get("closure_parts"))]
    external_count = first(dependencies.get("external_count"), sum(bool_or_none(item.get("external")) is True for item in relationships), default=0)
    unresolved_count = first(dependencies.get("unresolved_count"), sum(bool_or_none(item.get("resolved")) is False for item in relationships), default=0)
    summary = (
        f"{len(relationships)} rel · {len(closure_parts)} parts · "
        f"external {clean_scalar(external_count)} · unresolved {clean_scalar(unresolved_count)}"
    )
    details: list[str] = []
    for relationship in relationships[:12]:
        target = public_relative_path(relationship.get("target"), roots)
        rel_type = clean_scalar(relationship.get("type")).rsplit("/", 1)[-1]
        flags: list[str] = []
        if bool_or_none(relationship.get("external")) is True:
            flags.append("external")
        if bool_or_none(relationship.get("resolved")) is False:
            flags.append("unresolved")
        detail = " · ".join(part for part in (clean_scalar(relationship.get("rid")), rel_type) if part)
        if target:
            detail += f" → {target}"
        if flags:
            detail += f" ({', '.join(flags)})"
        if detail:
            details.append(detail)
    if len(relationships) > 12:
        details.append(f"另有 {len(relationships) - 12} 条关系未展开")
    for part in closure_parts[:6]:
        part_path = public_relative_path(part.get("part"), roots)
        if part_path:
            details.append(f"closure → {part_path}")
    if len(closure_parts) > 6:
        details.append(f"另有 {len(closure_parts) - 6} 个闭包部件未展开")
    return summary, details


def shell_inspect_command(element_id: str) -> str:
    code = (
        "import json,sys; p,i=sys.argv[1:]; "
        "print(next(line.rstrip() for line in open(p,encoding='utf-8') "
        "if json.loads(line).get('element_id')==i))"
    )
    return shlex.join(["python3", "-c", code, "elements.jsonl", element_id])


def normalize_record(
    record: dict[str, Any],
    roots: Sequence[Path],
    preview_catalog_dir: Path | None,
    output_dir: Path,
) -> dict[str, Any]:
    source = as_dict(record.get("source"))
    text = as_dict(record.get("text"))
    geometry = as_dict(record.get("geometry")) or as_dict(record.get("bbox"))
    hierarchy = as_dict(record.get("hierarchy"))
    importability = as_dict(first(record.get("importability"), record.get("import"), default={}))
    import_risk_info = as_dict(record.get("import_risk"))
    retrieval = as_dict(record.get("retrieval"))
    copy_info = as_dict(record.get("copy"))

    element_id = clean_scalar(first(record.get("element_id"), record.get("asset_id"), record.get("id"), default="未编号"))
    raw_relative = first(
        source.get("relative_path"),
        record.get("source_relative_path"),
        record.get("relative_path"),
        default="",
    )
    raw_absolute = first(
        source.get("absolute_path"),
        record.get("absolute_path"),
        record.get("source_path"),
        record.get("pptx_path"),
        default="",
    )
    source_path = public_relative_path(first(raw_relative, raw_absolute), roots)
    source_deck = clean_scalar(
        first(record.get("source_deck"), record.get("deck_name"), record.get("filename"), default="")
    )
    if not source_deck and source_path:
        source_deck = PurePosixPath(source_path).name
    source_page = clean_scalar(
        first(
            source.get("slide_number"),
            record.get("source_page"),
            record.get("page"),
            record.get("slide_number"),
            record.get("slide"),
            default="",
        )
    )
    shape_id = clean_scalar(
        first(
            source.get("shape_id"),
            record.get("shape_id"),
            record.get("source_shape_id"),
            record.get("spid"),
            default="",
        )
    )
    kind, kind_label, subtype = normalize_kind(record, source)
    editability = derive_editability(record, kind, subtype)
    animation, animation_note = normalize_animation(record)
    dependency_summary, dependency_details = dependency_view(record, roots)

    import_status = clean_scalar(
        first(
            importability.get("status"),
            import_risk_info.get("importability"),
            import_risk_info.get("status"),
            record.get("import_status"),
            default="unknown",
        )
    ).casefold()
    if import_status not in IMPORT_STATUS_LABELS:
        import_status = "unknown"
    import_mode = clean_scalar(
        first(
            importability.get("mode"),
            import_risk_info.get("recommended_mode"),
            record.get("import_mode"),
            default="none",
        )
    )
    import_risk = clean_scalar(
        first(
            importability.get("risk"),
            import_risk_info.get("level"),
            record.get("import_risk") if not import_risk_info else None,
            record.get("risk"),
            default="unknown",
        )
    ).casefold()
    if import_risk not in RISK_LABELS:
        import_risk = "unknown"
    import_reasons = [
        clean_text(item, 120)
        for item in as_list(importability.get("reasons")) + as_list(import_risk_info.get("reasons"))
        if clean_text(item, 120)
    ]

    command_argv = first(
        copy_info.get("command_argv"),
        copy_info.get("import_command_argv"),
        record.get("copy_command_argv"),
        default=[],
    )
    command_display = first(
        copy_info.get("command_display"),
        copy_info.get("import_command_display"),
        record.get("copy_command"),
        default="",
    )
    safe_argv, safe_import_command = sanitize_command(command_argv, command_display, roots)
    can_import = import_status == "supported" and bool(safe_import_command)

    inspect_argv = first(copy_info.get("inspect_command_argv"), record.get("inspect_command_argv"), default=[])
    inspect_display = first(copy_info.get("inspect_command_display"), record.get("inspect_command"), default="")
    _safe_inspect_argv, safe_inspect_command = sanitize_command(inspect_argv, inspect_display, roots)
    if not safe_inspect_command:
        safe_inspect_command = shell_inspect_command(element_id)

    tags = [
        clean_text(item, 48)
        for item in (
            as_list(retrieval.get("auto_tags"))
            + as_list(retrieval.get("manual_tags"))
            + as_list(record.get("tags"))
        )
        if clean_text(item, 48)
    ]
    tags = list(dict.fromkeys(tags))[:16]
    semantic_label = clean_text(
        first(
            retrieval.get("semantic_label"),
            record.get("semantic_label"),
            record.get("name"),
        ),
        100,
    )
    semantic_hint = clean_text(
        first(retrieval.get("semantic_hint"), record.get("semantic_hint")), 100
    )
    selection_reason = clean_text(
        first(retrieval.get("selection_reason"), record.get("selection_reason")), 180
    )
    candidate_score_raw = first(
        retrieval.get("candidate_score"), record.get("candidate_score"), default=None
    )
    try:
        candidate_score = round(float(candidate_score_raw), 4)
    except (TypeError, ValueError):
        candidate_score = None
    human_confirmed = bool_or_none(
        first(retrieval.get("human_confirmed"), record.get("human_confirmed"), default=False)
    ) is True
    text_summary = clean_text(
        first(
            text.get("sample"),
            record.get("text_summary"),
            record.get("context_text"),
            retrieval.get("context_text"),
            text.get("plain"),
            record.get("text"),
        ),
        220,
    )

    is_top_level = bool_or_none(
        first(source.get("is_top_level"), record.get("is_top_level"), record.get("top_level"), default=None)
    )
    depth = first(hierarchy.get("depth"), record.get("depth"), default=0)
    try:
        depth_number = int(depth)
    except (TypeError, ValueError):
        depth_number = 0
    nested_path = as_list(record.get("nested_path"))
    # Every element has a locator path; a top-level element normally has a
    # one-item path such as ``[24]``.  Treating any non-empty locator as nested
    # hid almost the whole reusable library in the default browser view.
    if is_top_level is not None:
        is_nested = not is_top_level
    else:
        is_nested = depth_number > 0 or len(nested_path) > 1
    primitive_tokens = {"primitive", "text", "textleaf", "text_leaf"}
    subtype_key = subtype.casefold().replace("-", "").replace("_", "")
    tag_keys = {tag.casefold().replace("-", "").replace("_", "") for tag in tags}
    is_primitive_text_leaf = (
        kind.casefold().replace("-", "").replace("_", "") in primitive_tokens
        or subtype_key in primitive_tokens
        or bool(primitive_tokens & tag_keys)
    )

    preview_info = as_dict(record.get("preview"))
    raw_crop_preview = preview_info.get("crop_preview")
    raw_page_preview = first(preview_info.get("page_preview"), record.get("preview_path"))
    crop_preview = public_preview_path(
        raw_crop_preview, preview_catalog_dir, output_dir
    )
    page_preview = public_preview_path(
        raw_page_preview, preview_catalog_dir, output_dir
    )
    preview_status = clean_scalar(
        first(preview_info.get("preview_status"), record.get("preview_status"), default="")
    ).casefold()
    if preview_status not in PREVIEW_STATUS_LABELS:
        # A PNG path alone never proves an exact slide or a component crop.
        preview_status = "deck_thumbnail" if (page_preview or crop_preview) else "not_rendered"
    preview_path = crop_preview or page_preview
    locator = {
        "element_id": element_id,
        "source_relative_path": source_path,
        "source_page": source_page,
        "shape_id": shape_id,
    }
    search_text = " ".join(
        filter(
            None,
            [
                element_id,
                clean_scalar(record.get("content_id")),
                source_path,
                source_deck,
                source_page,
                shape_id,
                kind,
                kind_label,
                subtype,
                semantic_label,
                semantic_hint,
                selection_reason,
                clean_text(retrieval.get("context_text"), 0),
                text_summary,
                *tags,
            ],
        )
    )

    normalized = {
        "elementId": element_id,
        "contentId": clean_scalar(record.get("content_id")),
        "sourcePath": source_path,
        "sourceDeck": source_deck,
        "sourcePage": source_page,
        "shapeId": shape_id,
        "shapePath": clean_scalar(
            first(source.get("shape_path"), record.get("nested_path_string"), default="")
        ),
        "topLevelShapeId": clean_scalar(
            first(source.get("top_level_shape_id"), record.get("top_level_shape_id"), default="")
        ),
        "kind": kind,
        "kindLabel": kind_label,
        "subtype": subtype,
        "semanticLabel": semantic_label,
        "semanticHint": semantic_hint,
        "selectionReason": selection_reason,
        "candidateScore": candidate_score,
        "humanConfirmed": human_confirmed,
        "textSummary": text_summary,
        "bbox": bbox_display(geometry),
        "editability": editability,
        "editabilityLabel": EDITABILITY_LABELS.get(editability, editability),
        "animation": animation,
        "animationLabel": ANIMATION_LABELS[animation],
        "animationNote": animation_note,
        "importStatus": import_status,
        "importStatusLabel": IMPORT_STATUS_LABELS[import_status],
        "importMode": import_mode,
        "importRisk": import_risk,
        "importRiskLabel": RISK_LABELS[import_risk],
        "importReasons": import_reasons,
        "dependencySummary": dependency_summary,
        "dependencyDetails": dependency_details,
        "tags": tags,
        "isNested": is_nested,
        "isPrimitiveTextLeaf": is_primitive_text_leaf,
        "isReusableDefault": not is_nested and not is_primitive_text_leaf,
        "canImport": can_import,
        "importCommand": safe_import_command if can_import else "",
        "inspectCommand": safe_inspect_command,
        "locator": json.dumps(locator, ensure_ascii=False, separators=(",", ":")),
        "previewPath": preview_path,
        "previewStatus": preview_status,
        "previewStatusLabel": PREVIEW_STATUS_LABELS[preview_status],
        "previewIsExact": preview_status in {"component_crop", "exact_slide"},
        "searchText": search_text,
    }
    serialized = json.dumps(normalized, ensure_ascii=False)
    if "/Users/" in serialized or "file:///Users/" in serialized:
        raise SystemExit(f"Refusing to publish an absolute user path for element {element_id}")
    if safe_argv and not can_import:
        # Keep unsupported/unknown records inspectable without exposing a
        # misleading active import command.
        normalized["importCommand"] = ""
    return normalized


def safe_json_for_html(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return (
        payload.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def md_cell(value: Any) -> str:
    return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ")


def markdown_table(headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> str:
    lines = [
        "| " + " | ".join(md_cell(item) for item in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend("| " + " | ".join(md_cell(item) for item in row) + " |" for row in rows)
    return "\n".join(lines)


def count_rows(counter: Counter[str], labels: dict[str, str]) -> list[tuple[str, int]]:
    return [
        (labels.get(key, key or "未标注"), value)
        for key, value in sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    ]


def make_markdown(
    normalized: list[dict[str, Any]],
    html_elements: list[dict[str, Any]],
    summary: dict[str, Any],
    generated_at: str,
    candidate_score_threshold: float,
    max_html_elements: int,
) -> str:
    kinds = Counter(item["kind"] for item in normalized)
    editability = Counter(item["editability"] for item in normalized)
    animation = Counter(item["animation"] for item in normalized)
    risks = Counter(item["importRisk"] for item in normalized)
    importability = Counter(item["importStatus"] for item in normalized)
    previews = Counter(item["previewStatus"] for item in normalized)
    source_decks = {item["sourcePath"] for item in normalized if item["sourcePath"]}
    reusable = sum(bool(item["isReusableDefault"]) for item in normalized)
    active_commands = sum(bool(item["canImport"]) for item in normalized)
    summary_counts = as_dict(summary.get("counts"))
    errors = as_dict(summary.get("errors"))
    lines = [
        "# PPT 元素索引",
        "",
        "> 这是可复用组件索引，不是逐个 primitive 的对象转储。`elements.jsonl` 是完整工程真源，`elements.sqlite3` 是日常快速查询层；本页和 `index.html` 可随时重建。",
        "",
        "## 核心统计",
        "",
        markdown_table(
            ["项目", "数量 / 值"],
            [
                ("生成时间", generated_at),
                ("索引元素", len(normalized)),
                ("HTML 实际嵌入", len(html_elements)),
                ("HTML 是否截断", "是" if len(html_elements) < len(normalized) else "否"),
                ("默认可见的顶层可复用组件", reusable),
                ("来源演示文件", len(source_decks) or summary_counts.get("decks", 0)),
                ("带已验证导入命令", active_commands),
                ("nested 元素", sum(bool(item["isNested"]) for item in normalized)),
                ("primitive / text leaf", sum(bool(item["isPrimitiveTextLeaf"]) for item in normalized)),
                ("抽取错误", first(errors.get("count"), summary_counts.get("errors"), default=0)),
                ("fail-closed", errors.get("fail_closed_count", 0)),
            ],
        ),
        "",
        "## 元素类型",
        "",
        markdown_table(["类型", "数量"], count_rows(kinds, KIND_LABELS)),
        "",
        "## 编辑与导入状态",
        "",
        markdown_table(["可编辑性", "数量"], count_rows(editability, EDITABILITY_LABELS)),
        "",
        markdown_table(["导入能力", "数量"], count_rows(importability, IMPORT_STATUS_LABELS)),
        "",
        markdown_table(["导入风险", "数量"], count_rows(risks, RISK_LABELS)),
        "",
        markdown_table(["动画", "数量"], count_rows(animation, ANIMATION_LABELS)),
        "",
        markdown_table(["预览证据", "数量"], count_rows(previews, PREVIEW_STATUS_LABELS)),
        "",
        "## 使用方法",
        "",
        "1. 打开 `index.html`，先用关键词缩小语义范围，再按类型、可编辑性、动画、导入风险筛选。",
        "2. 需要精确定位时，填写来源文件、来源页或 Shape ID；来源页支持 `20`、`1-5`、`3,7,12-18`。",
        "3. 默认隐藏 nested、primitive 和 text leaf；只有排障时再打开对应开关。",
        "4. `复制定位` 只复制资源包相对路径、页码和 Shape ID；`复制导入命令` 仅对 `supported` 且有命令的记录启用。",
        "5. 导入后仍需在 PowerPoint / WPS 中原生检查字体、裁切、图层、关系依赖和动画重定向。",
        "",
        "## HTML 体积策略",
        "",
        f"- 完整机器索引共 {len(normalized)} 条；本次 HTML 嵌入 {len(html_elements)} 条。",
        f"- 默认纳入顶层可复用组件、人工确认项，或 `candidate_score >= {candidate_score_threshold:g}` 的候选，再按优先级截断到最多 {max_html_elements} 条。",
        "- HTML 被截断时，筛选结果只代表已嵌入子集；全量日常检索使用 `elements.sqlite3`，完整工程审计仍以 `elements.jsonl` 为准。",
        "- 如需扩大或收紧范围，可重建时调整 `--max-html-elements` 与 `--candidate-score-threshold`。",
        "",
        "## 重建命令",
        "",
        "```bash",
        "python3 tools/ppt-element-catalog/build_element_browser.py \\",
        "  --elements elements.jsonl \\",
        "  --summary summary.json \\",
        "  --output-dir . \\",
        f"  --max-html-elements {max_html_elements} \\",
        f"  --candidate-score-threshold {candidate_score_threshold:g}",
        "```",
        "",
        "## 边界",
        "",
        "- 编辑能力是基于对象类型与显式标记的检索分类，不替代原生 Office 验收。",
        "- `importability.status != supported` 的组件会明确禁用导入动作；不要绕过这一闸门。",
        "- nested 元素应通过其顶层组合调用，避免破坏层级、关系闭包或动画引用。",
        "- 预览沿用模板 catalog 的相对路径，不复制图片；`deck_thumbnail` 只代表整份文件首屏，不能证明指定页面或组件外观。",
        "- HTML 不包含用户名绝对路径，公开或转发时复制出的始终是资源包相对路径。",
        "",
    ]
    return "\n".join(lines)


HTML_TEMPLATE = r'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>PPT 元素库 · 可复用组件索引</title>
  <style>
    :root {
      --bg:#f5f7fb; --surface:#ffffff; --ink:#121826; --muted:#657084;
      --line:#dfe4ed; --accent:#2457ff; --accent-soft:#eaf0ff; --good:#087a55;
      --warn:#a75a00; --bad:#b42318; --code:#eef1f6; --shadow:0 16px 42px rgba(18,24,38,.08);
    }
    @media (prefers-color-scheme:dark) {
      :root {
        --bg:#0e1117; --surface:#151a22; --ink:#f0f3f8; --muted:#9ba5b4;
        --line:#2a3240; --accent:#86a3ff; --accent-soft:#202b49; --good:#62d6ad;
        --warn:#f4b366; --bad:#ff8d86; --code:#202630; --shadow:0 16px 42px rgba(0,0,0,.24);
      }
    }
    *{box-sizing:border-box}
    [hidden]{display:none!important}
    html{scroll-behavior:smooth}
    body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
    button,input,select{font:inherit}
    .masthead{padding:30px clamp(18px,4vw,58px) 25px;color:#fff;background:#12205a;position:relative;overflow:hidden}
    .masthead::after{content:"";position:absolute;inset:-80% -12% auto auto;width:52vw;aspect-ratio:1;border-radius:50%;background:radial-gradient(circle,rgba(94,137,255,.72),rgba(94,137,255,0) 68%);pointer-events:none}
    .eyebrow{margin:0 0 9px;font-size:12px;letter-spacing:.16em;text-transform:uppercase;opacity:.7}
    h1{position:relative;margin:0 0 8px;font-size:clamp(27px,4vw,43px);line-height:1.1;letter-spacing:-.025em}
    .lede{position:relative;max-width:780px;margin:0;color:rgba(255,255,255,.76)}
    main{padding:20px clamp(14px,4vw,58px) 52px}
    .stats{display:flex;gap:24px;overflow:auto;padding:5px 0 19px;border-bottom:1px solid var(--line)}
    .stat{min-width:112px}.stat strong{display:block;font-size:24px;line-height:1.15}.stat span{color:var(--muted);font-size:12px}
    .toolbar{position:sticky;top:0;z-index:8;margin:0 -10px 14px;padding:14px 10px 12px;background:color-mix(in srgb,var(--bg) 91%,transparent);backdrop-filter:blur(18px);border-bottom:1px solid var(--line)}
    .filters{display:grid;grid-template-columns:minmax(250px,2fr) repeat(4,minmax(125px,1fr));gap:9px}
    .locator-filters{display:grid;grid-template-columns:2fr 100px 130px auto;gap:9px;margin-top:9px}
    input,select{min-width:0;height:40px;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--ink);outline:none}
    input:focus,select:focus{border-color:var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 18%,transparent)}
    .toggles{display:flex;flex-wrap:wrap;gap:16px;margin-top:10px;color:var(--muted);font-size:13px}
    .toggles label{display:flex;align-items:center;gap:7px;cursor:pointer}.toggles input{width:auto;height:auto;accent-color:var(--accent)}
    button{border:1px solid var(--line);border-radius:8px;padding:7px 10px;background:var(--surface);color:var(--ink);cursor:pointer}
    button:hover:not(:disabled){border-color:var(--accent);color:var(--accent)}
    button:disabled{cursor:not-allowed;opacity:.42}
    .scope-note{margin:14px 0 2px;padding:9px 11px;border-left:3px solid var(--warn);background:color-mix(in srgb,var(--warn) 9%,transparent);color:var(--muted);font-size:12px}
    .result-bar{display:flex;justify-content:space-between;gap:16px;align-items:center;margin:15px 1px 10px;color:var(--muted)}
    .hint{font-size:12px}.kbd{display:inline-block;padding:1px 5px;border:1px solid var(--line);border-bottom-width:2px;border-radius:5px;background:var(--surface);font:11px ui-monospace,SFMono-Regular,Menlo,monospace}
    .results{border-top:1px solid var(--line)}
    .element{display:grid;grid-template-columns:minmax(245px,.9fr) minmax(320px,1.3fr) minmax(240px,.85fr);gap:24px;padding:19px 3px;border-bottom:1px solid var(--line)}
    .preview{position:relative;margin:0 0 12px;overflow:hidden;border:1px solid var(--line);border-radius:8px;background:var(--code);aspect-ratio:16/9}.preview img{display:block;width:100%;height:100%;object-fit:contain}.preview figcaption{position:absolute;right:6px;bottom:6px;padding:2px 6px;border-radius:5px;background:rgba(15,23,42,.82);color:#fff;font-size:10px;backdrop-filter:blur(4px)}
    .title-line{display:flex;align-items:flex-start;gap:9px}.kind-mark{flex:0 0 auto;width:9px;height:38px;border-radius:3px;background:var(--accent)}
    .element h2{margin:0;font-size:16px;line-height:1.35}.element-id{display:block;margin-top:3px;color:var(--muted);font:11px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere}
    .chips{display:flex;flex-wrap:wrap;gap:5px;margin-top:10px}.chip{padding:2px 7px;border-radius:999px;background:var(--accent-soft);color:var(--accent);font-size:11px}.chip.good{color:var(--good)}.chip.warn{color:var(--warn)}.chip.bad{color:var(--bad)}
    .source{margin:0 0 8px;font:12px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere}.meta{color:var(--muted);font-size:12px}.copy-path{margin-left:7px;padding:2px 6px;font-size:11px}
    .text-summary{margin:11px 0 0}.text-summary:empty{display:none}
    details{margin-top:10px;color:var(--muted)}summary{cursor:pointer;color:var(--ink)}
    .deps{margin:7px 0 0;padding-left:18px;font:11px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere}
    .action-column{display:flex;flex-direction:column;gap:8px;align-items:stretch}.actions{display:flex;flex-wrap:wrap;gap:7px}.actions button{flex:1 1 105px}
    .command{margin:0;padding:8px;border-radius:7px;background:var(--code);color:var(--muted);font:10px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
    .disabled-note{color:var(--bad);font-size:12px}.empty{padding:55px 20px;border-bottom:1px solid var(--line);color:var(--muted);text-align:center}
    .load{display:block;margin:18px auto 0;min-width:170px}.toast{position:fixed;right:20px;bottom:20px;z-index:20;padding:10px 14px;border-radius:9px;background:#111827;color:#fff;box-shadow:var(--shadow);opacity:0;transform:translateY(8px);pointer-events:none;transition:.18s ease}.toast.show{opacity:1;transform:none}
    footer{margin-top:30px;padding-top:18px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}
    @media(max-width:1060px){.filters{grid-template-columns:2fr repeat(2,1fr)}.element{grid-template-columns:1fr 1.2fr}.action-column{grid-column:1/-1}}
    @media(max-width:720px){.toolbar{position:static}.filters,.locator-filters{grid-template-columns:1fr 1fr}.filters input[type=search],.locator-filters input:first-child{grid-column:1/-1}.element{grid-template-columns:1fr;gap:13px}.action-column{grid-column:auto}.hint{display:none}}
    @media(max-width:450px){.filters,.locator-filters{grid-template-columns:1fr}.filters input[type=search],.locator-filters input:first-child{grid-column:auto}.stats{gap:17px}}
  </style>
</head>
<body>
  <header class="masthead">
    <p class="eyebrow">PPT RESOURCE INTELLIGENCE</p>
    <h1>可复用组件索引</h1>
    <p class="lede">直接检索可调用的图标、组合、图表与结构组件。默认隐藏 primitive、纯文本叶子和 nested 对象，避免把对象树噪声误当成可复用资产。</p>
  </header>
  <main>
    <section class="stats" id="stats" aria-label="索引统计"></section>
    <section class="toolbar" aria-label="元素筛选器">
      <div class="filters">
        <input id="query" type="search" placeholder="搜索语义、文字、标签、Element ID…" autocomplete="off">
        <select id="kind" aria-label="元素类型"></select>
        <select id="editability" aria-label="可编辑性"></select>
        <select id="animation" aria-label="动画状态"></select>
        <select id="risk" aria-label="导入风险"></select>
      </div>
      <div class="locator-filters">
        <input id="deck" type="search" placeholder="来源文件或相对路径" autocomplete="off">
        <input id="page" inputmode="numeric" placeholder="来源页">
        <input id="shape" type="search" placeholder="Shape ID" autocomplete="off">
        <button id="reset" type="button">清除筛选</button>
      </div>
      <div class="toggles">
        <label><input id="nested" type="checkbox">显示 nested 元素</label>
        <label><input id="leaves" type="checkbox">显示 primitive / text leaf</label>
        <label><input id="importable" type="checkbox">只看可直接导入</label>
      </div>
    </section>
    <div class="scope-note" id="scopeNote" hidden></div>
    <div class="result-bar">
      <span id="resultLine" aria-live="polite"></span>
      <span class="hint"><span class="kbd">/</span> 聚焦搜索 · <span class="kbd">Esc</span> 清空关键词</span>
    </div>
    <section class="results" id="results" aria-label="组件结果"></section>
    <div class="empty" id="empty" hidden>没有符合当前条件的可复用组件。</div>
    <button class="load" id="loadMore" type="button" hidden>显示更多</button>
    <footer>导入能力、可编辑性和动画状态是检索闸门，不是最终验收。导入后仍须在 PowerPoint / WPS 中核对字体、裁切、图层、关系闭包与动画引用。</footer>
  </main>
  <div class="toast" id="toast" role="status" aria-live="polite"></div>
  <script id="element-data" type="application/json">__ELEMENT_DATA__</script>
  <script>
    "use strict";
    const payload=JSON.parse(document.getElementById("element-data").textContent);
    const items=payload.elements;
    const $=(id)=>document.getElementById(id);
    const controls={query:$("query"),kind:$("kind"),editability:$("editability"),animation:$("animation"),risk:$("risk"),deck:$("deck"),page:$("page"),shape:$("shape"),nested:$("nested"),leaves:$("leaves"),importable:$("importable")};
    const labels=payload.labels;
    const PAGE_SIZE=120;
    let visibleLimit=PAGE_SIZE;

    function option(select,value,label){const node=document.createElement("option");node.value=value;node.textContent=label;select.appendChild(node)}
    function fill(select,field,allLabel,labelMap){option(select,"",allLabel);const values=[...new Set(items.map((item)=>item[field]).filter(Boolean))];values.sort((a,b)=>(labelMap[a]||a).localeCompare(labelMap[b]||b,"zh-CN"));values.forEach((value)=>option(select,value,labelMap[value]||value))}
    fill(controls.kind,"kind","全部类型",labels.kind);
    fill(controls.editability,"editability","全部可编辑性",labels.editability);
    fill(controls.animation,"animation","全部动画状态",labels.animation);
    fill(controls.risk,"importRisk","全部导入风险",labels.risk);

    const defaultVisible=items.filter((item)=>item.isReusableDefault).length;
    const supported=items.filter((item)=>item.canImport).length;
    const animated=items.filter((item)=>item.animation==="present").length;
    const sourceDecks=new Set(items.map((item)=>item.sourcePath).filter(Boolean)).size;
    [[payload.scope.totalElements,"全量索引"],[items.length,"HTML 已嵌入"],[defaultVisible,"默认可复用"],[sourceDecks,"已嵌入来源"],[supported,"可直接导入"],[animated,"含动画"]].forEach(([value,label])=>{const box=document.createElement("div");box.className="stat";const strong=document.createElement("strong");strong.textContent=Number(value).toLocaleString("zh-CN");const span=document.createElement("span");span.textContent=label;box.append(strong,span);$("stats").appendChild(box)});
    if(payload.scope.truncated){const note=$("scopeNote");note.hidden=false;note.textContent=`为控制离线页面体积，HTML 仅嵌入 ${items.length.toLocaleString("zh-CN")} / ${payload.scope.totalElements.toLocaleString("zh-CN")} 条高优先级候选。当前筛选不代表全量结果；全量请用 elements.sqlite3 快速查询。`}

    function normalize(value){return String(value||"").normalize("NFKC").toLocaleLowerCase("zh-CN")}
    function pageMatches(value,spec){const page=Number(value);if(!spec.trim())return true;if(!Number.isFinite(page))return false;return spec.split(/[，,\s]+/).filter(Boolean).some((token)=>{const match=token.match(/^(\d+)\s*[-–—]\s*(\d+)$/);if(match){const a=Number(match[1]),b=Number(match[2]);return page>=Math.min(a,b)&&page<=Math.max(a,b)}return /^\d+$/.test(token)&&page===Number(token)})}
    function termMatch(haystack,query){const terms=normalize(query).trim().split(/\s+/).filter(Boolean);const normalized=normalize(haystack);return terms.every((term)=>normalized.includes(term))}
    function matches(item){
      if(!controls.nested.checked&&item.isNested)return false;
      if(!controls.leaves.checked&&item.isPrimitiveTextLeaf)return false;
      if(controls.importable.checked&&!item.canImport)return false;
      if(controls.kind.value&&item.kind!==controls.kind.value)return false;
      if(controls.editability.value&&item.editability!==controls.editability.value)return false;
      if(controls.animation.value&&item.animation!==controls.animation.value)return false;
      if(controls.risk.value&&item.importRisk!==controls.risk.value)return false;
      if(!termMatch(item.searchText,controls.query.value))return false;
      if(!termMatch(`${item.sourceDeck} ${item.sourcePath}`,controls.deck.value))return false;
      if(!pageMatches(item.sourcePage,controls.page.value))return false;
      if(controls.shape.value&&!normalize(item.shapeId).includes(normalize(controls.shape.value).trim()))return false;
      return true;
    }
    function chip(text,tone=""){const node=document.createElement("span");node.className=`chip ${tone}`.trim();node.textContent=text;return node}
    function appendText(parent,text,className=""){const node=document.createElement("div");if(className)node.className=className;node.textContent=text;parent.appendChild(node);return node}
    function toast(message){const node=$("toast");node.textContent=message;node.classList.add("show");clearTimeout(toast.timer);toast.timer=setTimeout(()=>node.classList.remove("show"),1400)}
    async function copyText(value,label){if(!value)return;try{await navigator.clipboard.writeText(value)}catch(_error){const area=document.createElement("textarea");area.value=value;area.style.position="fixed";area.style.opacity="0";document.body.appendChild(area);area.select();document.execCommand("copy");area.remove()}toast(label)}
    function actionButton(label,value,disabled=false,title=""){const button=document.createElement("button");button.type="button";button.textContent=label;button.disabled=disabled;button.title=title;if(!disabled)button.addEventListener("click",()=>copyText(value,`${label}已复制`));return button}

    function renderItem(item){
      const row=document.createElement("article");row.className="element";row.id=`element-${item.elementId.replace(/[^\w-]/g,"-")}`;
      const identity=document.createElement("div");if(item.previewPath){const figure=document.createElement("figure");figure.className="preview";const image=document.createElement("img");image.src=item.previewPath;image.alt=`${item.semanticLabel||item.semanticHint||item.kindLabel} · ${item.previewStatusLabel}`;image.loading="lazy";const caption=document.createElement("figcaption");caption.textContent=item.previewStatusLabel;image.addEventListener("error",()=>figure.remove());figure.append(image,caption);identity.appendChild(figure)}const titleLine=document.createElement("div");titleLine.className="title-line";const mark=document.createElement("span");mark.className="kind-mark";const titleBox=document.createElement("div");const heading=document.createElement("h2");heading.textContent=item.semanticLabel||item.semanticHint||item.sourceDeck||item.kindLabel;const id=document.createElement("code");id.className="element-id";id.textContent=item.elementId;titleBox.append(heading,id);titleLine.append(mark,titleBox);identity.appendChild(titleLine);
      const chips=document.createElement("div");chips.className="chips";chips.append(chip(item.kindLabel),chip(item.editabilityLabel,item.editability==="native_editable"?"good":""),chip(item.animationLabel,item.animation==="present"?"warn":""),chip(item.importRiskLabel,["high","blocked"].includes(item.importRisk)?"bad":""));if(item.semanticHint&&!item.humanConfirmed)chips.appendChild(chip("机器提示"));if(item.humanConfirmed)chips.appendChild(chip("人工确认","good"));item.tags.slice(0,4).forEach((tag)=>chips.appendChild(chip(tag)));identity.appendChild(chips);if(item.selectionReason)appendText(identity,item.selectionReason,"meta");

      const evidence=document.createElement("div");const source=document.createElement("p");source.className="source";source.textContent=item.sourcePath||item.sourceDeck||"来源路径待提取";source.appendChild(actionButton("复制路径",item.sourcePath,!item.sourcePath));source.lastChild.className="copy-path";evidence.appendChild(source);
      appendText(evidence,`页 ${item.sourcePage||"?"} · Shape ID ${item.shapeId||"?"} · ${item.bbox}`,"meta");
      if(item.textSummary)appendText(evidence,item.textSummary,"text-summary");
      const details=document.createElement("details");const summary=document.createElement("summary");summary.textContent=`依赖 · ${item.dependencySummary}`;details.appendChild(summary);const list=document.createElement("ul");list.className="deps";(item.dependencyDetails.length?item.dependencyDetails:["未记录额外关系依赖"]).forEach((line)=>{const li=document.createElement("li");li.textContent=line;list.appendChild(li)});details.appendChild(list);evidence.appendChild(details);

      const actionColumn=document.createElement("div");actionColumn.className="action-column";appendText(actionColumn,`${item.importStatusLabel} · ${item.importMode||"none"}`,"meta");if(item.animationNote)appendText(actionColumn,item.animationNote,"meta");
      const actions=document.createElement("div");actions.className="actions";const blockedReason=item.importReasons.join("；")||"该元素尚未通过直接导入闸门";actions.append(actionButton("复制导入命令",item.importCommand,!item.canImport,blockedReason),actionButton("复制检查命令",item.inspectCommand,!item.inspectCommand),actionButton("复制定位",item.locator,false));actionColumn.appendChild(actions);
      if(!item.canImport)appendText(actionColumn,blockedReason,"disabled-note");
      const command=document.createElement("pre");command.className="command";command.textContent=item.canImport?item.importCommand:item.inspectCommand;actionColumn.appendChild(command);
      row.append(identity,evidence,actionColumn);return row;
    }

    function filtered(){return items.filter(matches).sort((a,b)=>{if(a.canImport!==b.canImport)return a.canImport?-1:1;return `${a.sourcePath}\0${a.sourcePage}\0${a.shapeId}`.localeCompare(`${b.sourcePath}\0${b.sourcePage}\0${b.shapeId}`,"zh-CN")})}
    function render(resetLimit=true){if(resetLimit)visibleLimit=PAGE_SIZE;const matchesList=filtered();const shown=matchesList.slice(0,visibleLimit);const root=$("results");root.replaceChildren(...shown.map(renderItem));$("resultLine").textContent=`符合条件 ${matchesList.length.toLocaleString("zh-CN")} 个 · 已显示 ${shown.length.toLocaleString("zh-CN")} 个 · HTML 子集 ${items.length.toLocaleString("zh-CN")} 个 · 全量 ${payload.scope.totalElements.toLocaleString("zh-CN")} 个`;$("empty").hidden=matchesList.length!==0;$("loadMore").hidden=shown.length>=matchesList.length;$("loadMore").dataset.total=String(matchesList.length)}
    Object.values(controls).forEach((control)=>control.addEventListener(control.tagName==="SELECT"||control.type==="checkbox"?"change":"input",()=>render(true)));
    $("reset").addEventListener("click",()=>{Object.values(controls).forEach((control)=>{if(control.type==="checkbox")control.checked=false;else control.value=""});render(true);controls.query.focus()});
    $("loadMore").addEventListener("click",()=>{visibleLimit+=PAGE_SIZE;render(false)});
    document.addEventListener("keydown",(event)=>{if(event.key==="/"&&!/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)){event.preventDefault();controls.query.focus()}if(event.key==="Escape"&&document.activeElement===controls.query){controls.query.value="";render(true)}});
    render(true);
  </script>
</body>
</html>
'''


def select_html_elements(
    normalized: list[dict[str, Any]], max_elements: int, score_threshold: float
) -> list[dict[str, Any]]:
    eligible = [
        item
        for item in normalized
        if item["isReusableDefault"]
        or item["humanConfirmed"]
        or (
            item["candidateScore"] is not None
            and float(item["candidateScore"]) >= score_threshold
        )
    ]

    def rank(item: dict[str, Any]) -> tuple[Any, ...]:
        score = float(item["candidateScore"]) if item["candidateScore"] is not None else -1.0
        return (
            not bool(item["humanConfirmed"]),
            not bool(item["isReusableDefault"]),
            not bool(item["canImport"]),
            -score,
            item["sourcePath"].casefold(),
            item["sourcePage"],
            item["shapeId"],
        )

    eligible.sort(key=rank)
    return eligible[:max_elements]


def build_html(
    html_elements: list[dict[str, Any]],
    total_elements: int,
    summary: dict[str, Any],
    generated_at: str,
    candidate_score_threshold: float,
    max_html_elements: int,
) -> str:
    payload = {
        "schema": "ppt-element-browser/v1",
        "generatedAt": generated_at,
        "summary": {
            "sourceSchema": clean_scalar(summary.get("schema")),
            "errors": as_dict(summary.get("errors")).get("count", 0),
        },
        "scope": {
            "totalElements": total_elements,
            "embeddedElements": len(html_elements),
            "truncated": len(html_elements) < total_elements,
            "candidateScoreThreshold": candidate_score_threshold,
            "maxHtmlElements": max_html_elements,
        },
        "labels": {
            "kind": KIND_LABELS,
            "editability": EDITABILITY_LABELS,
            "animation": ANIMATION_LABELS,
            "risk": RISK_LABELS,
        },
        "elements": html_elements,
    }
    rendered = HTML_TEMPLATE.replace("__ELEMENT_DATA__", safe_json_for_html(payload))
    # Strong publication invariant: no username-bearing absolute path can leak
    # through data, commands, or summary metadata.
    if "/Users/" in rendered or "file:///Users/" in rendered:
        raise SystemExit("Refusing to write HTML containing an absolute /Users path")
    return rendered


def main() -> int:
    args = parse_args()
    elements_path = args.elements.expanduser().resolve()
    summary_path = args.summary.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    if not elements_path.is_file():
        raise SystemExit(f"elements.jsonl not found: {elements_path}")
    if not summary_path.is_file():
        raise SystemExit(f"summary.json not found: {summary_path}")
    if Path(args.html_name).name != args.html_name or Path(args.markdown_name).name != args.markdown_name:
        raise SystemExit("Output names must be plain filenames")
    if args.max_html_elements <= 0:
        raise SystemExit("--max-html-elements must be a positive integer")
    if not 0 <= args.candidate_score_threshold <= 1:
        raise SystemExit("--candidate-score-threshold must be between 0 and 1")

    summary = read_json(summary_path)
    records = read_jsonl(elements_path)
    roots = candidate_roots(summary)
    preview_root = source_catalog_dir(summary) or record_catalog_dir(records)
    normalized = [
        normalize_record(record, roots, preview_root, output_dir) for record in records
    ]
    normalized.sort(
        key=lambda item: (
            not bool(item["isReusableDefault"]),
            item["sourcePath"].casefold(),
            item["sourcePage"],
            item["shapeId"],
        )
    )
    html_elements = select_html_elements(
        normalized, args.max_html_elements, args.candidate_score_threshold
    )
    generated_at = clean_scalar(summary.get("generated_at")) or datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    html_output = build_html(
        html_elements,
        len(normalized),
        summary,
        generated_at,
        args.candidate_score_threshold,
        args.max_html_elements,
    )
    markdown_output = make_markdown(
        normalized,
        html_elements,
        summary,
        generated_at,
        args.candidate_score_threshold,
        args.max_html_elements,
    )

    atomic_write(output_dir / args.html_name, html_output)
    atomic_write(output_dir / args.markdown_name, markdown_output)
    print(
        json.dumps(
            {
                "elements": len(normalized),
                "default_reusable": sum(bool(item["isReusableDefault"]) for item in normalized),
                "active_import_commands": sum(bool(item["canImport"]) for item in normalized),
                "html_embedded": len(html_elements),
                "html_truncated": len(html_elements) < len(normalized),
                "html": str(output_dir / args.html_name),
                "markdown": str(output_dir / args.markdown_name),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
