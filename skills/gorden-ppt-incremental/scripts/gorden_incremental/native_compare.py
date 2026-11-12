from __future__ import annotations

import json
import math
import re
from typing import Any, Mapping, Sequence

from .io_utils import CoreError
from .security import require_sha256


GEOMETRY_TOLERANCE_EMU = 6_350  # 0.5 pt
ROTATION_TOLERANCE_DEGREES = 0.01
CROP_TOLERANCE = 0.005  # 0.5 percentage points for normalized crop values

_GEOMETRY_KEYS = ("x_emu", "y_emu", "width_emu", "height_emu")
_REQUIRED_SHAPE_OBJECTS = ("text", "fill", "line", "picture", "media", "group")


def _finite_number(value: Any, *, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CoreError("invalid_native_snapshot", f"{field} must be numeric")
    result = float(value)
    if not math.isfinite(result):
        raise CoreError("invalid_native_snapshot", f"{field} must be finite")
    return result


def _unsupported(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"unsupported", "unknown", "pending"}
    if isinstance(value, Mapping):
        return str(value.get("status", "")).strip().lower() in {"unsupported", "unknown", "pending"}
    return False


def _validate_supported_enum(value: Any, *, field: str) -> None:
    if isinstance(value, bool) or value is None or isinstance(value, (Mapping, list)):
        raise CoreError("invalid_native_snapshot", f"{field} must be a supported scalar enum")
    if isinstance(value, (int, float)):
        _finite_number(value, field=field)
        return
    if isinstance(value, str) and value.strip() and not _unsupported(value):
        return
    raise CoreError("native_snapshot_unsupported", f"{field} is unsupported")


def _reject_unsupported(value: Any, *, field: str) -> None:
    if _unsupported(value):
        raise CoreError("native_snapshot_unsupported", f"{field} is unsupported")
    if isinstance(value, Mapping):
        for key, child in value.items():
            _reject_unsupported(child, field=f"{field}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_unsupported(child, field=f"{field}[{index}]")


def _validate_rgb(value: Any, *, field: str, allow_not_applicable: bool = True) -> None:
    if value == "not_applicable" and allow_not_applicable:
        return
    if isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        return
    if (
        isinstance(value, list)
        and len(value) == 3
        and all(isinstance(channel, int) and not isinstance(channel, bool) and 0 <= channel <= 255 for channel in value)
    ):
        return
    raise CoreError("invalid_native_snapshot", f"{field} must be RGB or not_applicable")


def _validate_shape_objects(shape: Mapping[str, Any], *, field: str) -> None:
    fill = shape["fill"]
    for key in ("visible", "type", "color_rgb", "transparency_percent"):
        if key not in fill or _unsupported(fill[key]):
            raise CoreError("native_snapshot_unsupported", f"{field}.fill.{key} is unsupported")
    if not isinstance(fill["visible"], bool):
        raise CoreError("invalid_native_snapshot", f"{field}.fill.visible must be boolean")
    _validate_supported_enum(fill["type"], field=f"{field}.fill.type")
    _validate_rgb(
        fill["color_rgb"],
        field=f"{field}.fill.color_rgb",
        allow_not_applicable=not fill["visible"],
    )
    transparency = _finite_number(fill["transparency_percent"], field=f"{field}.fill.transparency_percent")
    if not 0 <= transparency <= 100:
        raise CoreError("invalid_native_snapshot", f"{field}.fill.transparency_percent is out of range")

    line = shape["line"]
    for key in ("color_rgb", "transparency_percent", "weight_pt"):
        if key not in line or _unsupported(line[key]):
            raise CoreError("native_snapshot_unsupported", f"{field}.line.{key} is unsupported")
    line_transparency = _finite_number(line["transparency_percent"], field=f"{field}.line.transparency_percent")
    if not 0 <= line_transparency <= 100:
        raise CoreError("invalid_native_snapshot", f"{field}.line.transparency_percent is out of range")
    line_weight = _finite_number(line["weight_pt"], field=f"{field}.line.weight_pt")
    if line_weight < 0:
        raise CoreError("invalid_native_snapshot", f"{field}.line.weight_pt must be non-negative")
    _validate_rgb(
        line["color_rgb"],
        field=f"{field}.line.color_rgb",
        allow_not_applicable=line_weight == 0,
    )

    picture = shape["picture"]
    crop_keys = [key for key in ("crop_points", "crop_fraction") if key in picture]
    if len(crop_keys) != 1:
        raise CoreError("invalid_native_snapshot", f"{field}.picture must contain exactly one crop representation")
    crop_key = crop_keys[0]
    crop = picture[crop_key]
    shape_type = shape["shape_type"]
    is_picture = shape_type in {11, 13}
    if is_picture and crop_key != "crop_fraction":
        raise CoreError(
            "native_snapshot_crop_not_normalized",
            f"{field}.picture must provide crop_fraction to prove the 0.5 percentage-point gate",
        )
    if not is_picture and crop != "not_applicable":
        raise CoreError("invalid_native_snapshot", f"{field}.picture crop must be not_applicable for non-picture shapes")
    if crop != "not_applicable":
        if not isinstance(crop, Mapping) or set(crop) != {"left", "top", "right", "bottom"}:
            raise CoreError("invalid_native_snapshot", f"{field}.picture.{crop_key} must contain four edges")
        for edge, value in crop.items():
            _finite_number(value, field=f"{field}.picture.{crop_key}.{edge}")

    media = shape["media"]
    for key in ("type", "file_name", "linked", "embedded"):
        if key not in media or _unsupported(media[key]):
            raise CoreError("native_snapshot_unsupported", f"{field}.media.{key} is unsupported")
    _validate_supported_enum(media["type"], field=f"{field}.media.type")
    if not isinstance(media["file_name"], str):
        raise CoreError("invalid_native_snapshot", f"{field}.media.file_name must be a string")
    for key in ("linked", "embedded"):
        if not isinstance(media[key], bool) and media[key] != "not_applicable":
            raise CoreError("invalid_native_snapshot", f"{field}.media.{key} must be boolean or not_applicable")
    if media["linked"] is True:
        raise CoreError("native_snapshot_external_media", f"{field}.media cannot remain externally linked")
    if shape_type == 16:
        if media["type"] == "not_applicable" or media["file_name"] == "not_applicable":
            raise CoreError("native_snapshot_unsupported", f"{field}.media is incomplete for a media shape")
    elif any(media[key] != "not_applicable" for key in ("type", "file_name", "linked", "embedded")):
        raise CoreError("invalid_native_snapshot", f"{field}.media must be not_applicable for a non-media shape")

    group = shape["group"]
    for key in ("is_child", "parent", "children_count"):
        if key not in group or _unsupported(group[key]):
            raise CoreError("native_snapshot_unsupported", f"{field}.group.{key} is unsupported")
    if not isinstance(group["is_child"], bool):
        raise CoreError("invalid_native_snapshot", f"{field}.group.is_child must be boolean")
    parent = group["parent"]
    if group["is_child"]:
        if not isinstance(parent, str) or not parent.strip() or parent == "not_applicable":
            raise CoreError("native_snapshot_unsupported", f"{field}.group.parent is missing for a group child")
    elif parent != "not_applicable":
        raise CoreError("invalid_native_snapshot", f"{field}.group.parent must be not_applicable for a top-level shape")
    children_count = group["children_count"]
    if children_count != "not_applicable" and (
        isinstance(children_count, bool) or not isinstance(children_count, int) or children_count < 0
    ):
        raise CoreError("invalid_native_snapshot", f"{field}.group.children_count is invalid")
    if shape_type == 6:
        if isinstance(children_count, bool) or not isinstance(children_count, int):
            raise CoreError("native_snapshot_unsupported", f"{field}.group.children_count is required for a group")
    elif children_count != "not_applicable":
        raise CoreError("invalid_native_snapshot", f"{field}.group.children_count must be not_applicable for a non-group")


def _validate_group_references(shapes: list[Mapping[str, Any]], *, field: str) -> None:
    shape_map = {str(shape["name"]): shape for shape in shapes}
    direct_children: dict[str, int] = {
        name: 0 for name, shape in shape_map.items() if shape.get("shape_type") == 6
    }
    for name, shape in shape_map.items():
        group = shape["group"]
        if not group["is_child"]:
            continue
        parent = group["parent"]
        parent_shape = shape_map.get(parent)
        if parent_shape is None or parent_shape.get("shape_type") != 6:
            raise CoreError(
                "invalid_native_group_parent",
                f"{field}.shape[{name}] references a missing or non-group parent",
            )
        if parent == name:
            raise CoreError("invalid_native_group_cycle", f"{field}.shape[{name}] cannot parent itself")
        direct_children[parent] += 1

        seen = {name}
        cursor = parent
        while True:
            if cursor in seen:
                raise CoreError("invalid_native_group_cycle", f"{field} contains a group-parent cycle")
            seen.add(cursor)
            cursor_shape = shape_map[cursor]
            cursor_group = cursor_shape["group"]
            if not cursor_group["is_child"]:
                break
            next_parent = cursor_group["parent"]
            next_shape = shape_map.get(next_parent)
            if next_shape is None or next_shape.get("shape_type") != 6:
                raise CoreError(
                    "invalid_native_group_parent",
                    f"{field}.shape[{cursor}] references a missing or non-group parent",
                )
            cursor = next_parent

    for group_name, actual_count in direct_children.items():
        declared_count = shape_map[group_name]["group"]["children_count"]
        if declared_count != actual_count:
            raise CoreError(
                "native_group_children_mismatch",
                f"{field}.shape[{group_name}] children_count does not match direct children",
                details={"declared": declared_count, "actual": actual_count},
            )


def _validate_text(text: Mapping[str, Any], *, field: str) -> None:
    content = text.get("content")
    if _unsupported(content) or not isinstance(content, str):
        raise CoreError("native_snapshot_unsupported", f"{field}.content is unsupported or invalid")
    runs = text.get("runs")
    uniform = text.get("uniform_font")
    if content == "not_applicable":
        if runs != "not_applicable" or uniform != "not_applicable":
            raise CoreError("invalid_native_snapshot", f"{field} non-text values must be not_applicable")
        return
    if not isinstance(runs, list):
        raise CoreError("native_snapshot_unsupported", f"{field}.runs must be a supported array")
    if content and not runs:
        raise CoreError("native_snapshot_unsupported", f"{field}.runs cannot be empty when text exists")
    for index, run in enumerate(runs):
        if not isinstance(run, Mapping):
            raise CoreError("invalid_native_snapshot", f"{field}.runs[{index}] must be an object")
        for key in ("text", "font_family", "font_size_pt", "bold", "italic", "color_rgb"):
            if key not in run or _unsupported(run[key]):
                raise CoreError("native_snapshot_unsupported", f"{field}.runs[{index}].{key} is unsupported")
        if not isinstance(run["text"], str) or not isinstance(run["font_family"], str) or not run["font_family"].strip():
            raise CoreError("invalid_native_snapshot", f"{field}.runs[{index}] has invalid text or font family")
        if _finite_number(run["font_size_pt"], field=f"{field}.runs[{index}].font_size_pt") <= 0:
            raise CoreError("invalid_native_snapshot", f"{field}.runs[{index}] has invalid font size")
        if not isinstance(run["bold"], bool) or not isinstance(run["italic"], bool):
            raise CoreError("invalid_native_snapshot", f"{field}.runs[{index}] bold/italic must be boolean")
        _validate_rgb(run["color_rgb"], field=f"{field}.runs[{index}].color_rgb", allow_not_applicable=False)
    if "".join(run["text"] for run in runs) != content:
        raise CoreError("invalid_native_snapshot", f"{field}.runs text does not reconstruct content")
    if uniform != "not_applicable":
        if not isinstance(uniform, Mapping):
            raise CoreError("native_snapshot_unsupported", f"{field}.uniform_font must be supported")
        _reject_unsupported(uniform, field=f"{field}.uniform_font")
        for key in ("family", "size_pt", "bold", "italic"):
            if key not in uniform:
                raise CoreError("native_snapshot_unsupported", f"{field}.uniform_font.{key} is missing")
        if not isinstance(uniform["family"], str) or not uniform["family"].strip():
            raise CoreError("invalid_native_snapshot", f"{field}.uniform_font.family is invalid")
        if _finite_number(uniform["size_pt"], field=f"{field}.uniform_font.size_pt") <= 0:
            raise CoreError("invalid_native_snapshot", f"{field}.uniform_font.size_pt is invalid")
        if not isinstance(uniform["bold"], bool) or not isinstance(uniform["italic"], bool):
            raise CoreError("invalid_native_snapshot", f"{field}.uniform_font bold/italic must be boolean")


def validate_native_snapshot(
    snapshot: Any,
    *,
    host: str,
    expected_sha256: str,
    expected_pages: Sequence[int] | None = None,
) -> dict[str, Any]:
    if not isinstance(snapshot, dict):
        raise CoreError("native_snapshot_missing", f"{host} did not return a native snapshot object")
    if snapshot.get("schema_version") != "native_snapshot.v1":
        raise CoreError("native_snapshot_schema", f"{host} returned an unsupported native snapshot schema")
    if snapshot.get("host") != host:
        raise CoreError("native_snapshot_host", f"{host} snapshot identifies a different host")
    if snapshot.get("status") != "passed":
        raise CoreError("native_snapshot_not_passed", f"{host} native snapshot is not passed")
    if snapshot.get("pptx_sha256") != expected_sha256:
        raise CoreError("native_snapshot_hash", f"{host} snapshot is bound to a different PPTX")
    if not isinstance(snapshot.get("host_version"), str) or not snapshot["host_version"].strip():
        raise CoreError("native_snapshot_host_version", f"{host} snapshot lacks a host version")
    if not isinstance(snapshot.get("backend_id"), str) or not snapshot["backend_id"].strip():
        raise CoreError("native_snapshot_backend", f"{host} snapshot lacks a stable backend id")
    require_sha256(snapshot.get("capability_fingerprint"), field=f"{host}.snapshot.capability_fingerprint")
    if snapshot.get("runtime_ready") is not True or snapshot.get("functional_capabilities_verified") is not True:
        raise CoreError("native_snapshot_runtime_not_ready", f"{host} snapshot lacks a functional runtime attestation")
    require_sha256(
        snapshot.get("functional_evidence_sha256"),
        field=f"{host}.snapshot.functional_evidence_sha256",
    )
    for key in ("functional_evidence_schema_version", "functional_evidence_suite_id"):
        if not isinstance(snapshot.get(key), str) or not snapshot[key].strip():
            raise CoreError("native_snapshot_runtime_binding", f"{host} snapshot lacks {key}")
    if host == "wps" and (
        snapshot.get("framing_verified") is not True
        or snapshot.get("fixture_run_gate_passed") is not True
    ):
        raise CoreError("native_snapshot_runtime_not_ready", "WPS snapshot lacks framing or fixture-run attestation")
    unsupported = snapshot.get("unsupported_critical") or snapshot.get("critical_unsupported") or []
    if unsupported:
        raise CoreError("native_snapshot_unsupported", f"{host} snapshot has critical unsupported fields", details=unsupported)

    slides = snapshot.get("slides")
    if not isinstance(slides, list) or not slides:
        raise CoreError("native_snapshot_slides", f"{host} snapshot must contain at least one slide")
    pages: set[int] = set()
    for slide_index, slide in enumerate(slides):
        if not isinstance(slide, dict):
            raise CoreError("invalid_native_snapshot", f"{host} slide {slide_index} is not an object")
        page = slide.get("page")
        if isinstance(page, bool) or not isinstance(page, int) or page < 1 or page in pages:
            raise CoreError("invalid_native_snapshot", f"{host} slide page is missing, invalid, or duplicated")
        pages.add(page)
        for key in ("width_emu", "height_emu"):
            if _finite_number(slide.get(key), field=f"slide[{page}].{key}") <= 0:
                raise CoreError("invalid_native_snapshot", f"slide[{page}].{key} must be positive")
        shapes = slide.get("shapes")
        if not isinstance(shapes, list):
            raise CoreError("invalid_native_snapshot", f"slide[{page}].shapes must be an array")
        names: set[str] = set()
        for shape_index, shape in enumerate(shapes):
            if not isinstance(shape, dict):
                raise CoreError("invalid_native_snapshot", f"slide[{page}].shape[{shape_index}] is not an object")
            name = shape.get("name")
            if not isinstance(name, str) or not name or name in names:
                raise CoreError("ambiguous_native_object", f"slide[{page}] needs unique non-empty shape names")
            names.add(name)
            prefix = f"{host}.slide[{page}].shape[{name}]"
            if (
                "shape_type" not in shape
                or _unsupported(shape.get("shape_type"))
                or isinstance(shape.get("shape_type"), bool)
                or not isinstance(shape.get("shape_type"), int)
            ):
                raise CoreError("native_snapshot_unsupported", f"{prefix}.shape_type is unsupported")
            geometry = shape.get("geometry")
            if not isinstance(geometry, Mapping):
                raise CoreError("native_snapshot_unsupported", f"{prefix}.geometry is unsupported")
            for key in _GEOMETRY_KEYS:
                number = _finite_number(geometry.get(key), field=f"{prefix}.geometry.{key}")
                if key in {"width_emu", "height_emu"} and number <= 0:
                    raise CoreError("invalid_native_snapshot", f"{prefix}.geometry.{key} must be positive")
            _finite_number(geometry.get("rotation_deg"), field=f"{prefix}.geometry.rotation_deg")
            if not isinstance(shape.get("visible"), bool):
                raise CoreError("native_snapshot_unsupported", f"{prefix}.visible must be supported boolean")
            if isinstance(shape.get("z_order"), bool) or not isinstance(shape.get("z_order"), int):
                raise CoreError("native_snapshot_unsupported", f"{prefix}.z_order must be supported integer")
            fingerprint = shape.get("fingerprint")
            require_sha256(fingerprint, field=f"{prefix}.fingerprint")
            for key in _REQUIRED_SHAPE_OBJECTS:
                if not isinstance(shape.get(key), Mapping):
                    raise CoreError("native_snapshot_unsupported", f"{prefix}.{key} must be a supported object")
            _validate_text(shape["text"], field=f"{prefix}.text")
            for key in ("fill", "line", "picture", "media", "group"):
                _reject_unsupported(shape[key], field=f"{prefix}.{key}")
            _validate_shape_objects(shape, field=prefix)
        _validate_group_references(shapes, field=f"{host}.slide[{page}]")

    if expected_pages is not None:
        normalized_expected = {
            page for page in expected_pages
            if isinstance(page, int) and not isinstance(page, bool) and page > 0
        }
        if len(normalized_expected) != len(expected_pages) or pages != normalized_expected:
            raise CoreError(
                "native_snapshot_page_coverage",
                f"{host} snapshot pages do not exactly cover the requested deck pages",
                details={"expected": sorted(normalized_expected), "actual": sorted(pages)},
            )
    return snapshot


def _slide_map(snapshot: Mapping[str, Any]) -> dict[int, Mapping[str, Any]]:
    return {int(slide["page"]): slide for slide in snapshot["slides"]}


def _shape_map(slide: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {str(shape["name"]): shape for shape in slide["shapes"]}


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _normalized_runs(value: Any) -> list[dict[str, Any]] | str:
    if value == "not_applicable":
        return value
    output: list[dict[str, Any]] = []
    for run in value:
        normalized = {
            key: run[key]
            for key in ("text", "font_family", "font_size_pt", "bold", "italic", "color_rgb")
        }
        style = {key: normalized[key] for key in normalized if key != "text"}
        if output and _canonical({key: output[-1][key] for key in style}) == _canonical(style):
            output[-1]["text"] += normalized["text"]
        else:
            output.append(normalized)
    return output


def _append_exact_mismatch(
    mismatches: list[dict[str, Any]],
    *,
    page: int,
    shape: str,
    field: str,
    wps: Any,
    powerpoint: Any,
) -> None:
    if _canonical(wps) != _canonical(powerpoint):
        mismatches.append({"page": page, "shape": shape, "field": field})


def _compare_crop(
    mismatches: list[dict[str, Any]],
    *,
    page: int,
    shape: str,
    wps_picture: Mapping[str, Any],
    powerpoint_picture: Mapping[str, Any],
    wps_geometry: Mapping[str, Any],
    powerpoint_geometry: Mapping[str, Any],
) -> None:
    key = "crop_fraction" if "crop_fraction" in wps_picture or "crop_fraction" in powerpoint_picture else "crop_points"
    left = wps_picture.get(key)
    right = powerpoint_picture.get(key)
    if left == "not_applicable" or right == "not_applicable":
        _append_exact_mismatch(mismatches, page=page, shape=shape, field=f"picture.{key}", wps=left, powerpoint=right)
        return
    if not isinstance(left, Mapping) or not isinstance(right, Mapping) or set(left) != set(right):
        mismatches.append({"page": page, "shape": shape, "field": f"picture.{key}_keys"})
        return
    for edge in sorted(left):
        w_value = left[edge]
        p_value = right[edge]
        if not all(isinstance(item, (int, float)) and not isinstance(item, bool) for item in (w_value, p_value)):
            _append_exact_mismatch(mismatches, page=page, shape=shape, field=f"picture.{key}.{edge}", wps=w_value, powerpoint=p_value)
            continue
        delta = abs(float(w_value) - float(p_value))
        if key == "crop_fraction":
            tolerance = CROP_TOLERANCE
        else:
            dimension_key = "width_emu" if edge in {"left", "right"} else "height_emu"
            display_points = (
                float(wps_geometry[dimension_key]) + float(powerpoint_geometry[dimension_key])
            ) / (2 * 12_700)
            tolerance = max(0.01, display_points * CROP_TOLERANCE)
        if delta > tolerance:
            mismatches.append({"page": page, "shape": shape, "field": f"picture.{key}.{edge}", "wps": w_value, "powerpoint": p_value})


def compare_native_snapshots(
    wps_snapshot: Mapping[str, Any],
    powerpoint_snapshot: Mapping[str, Any],
    *,
    expected_sha256: str,
    expected_pages: Sequence[int] | None = None,
) -> dict[str, Any]:
    validate_native_snapshot(wps_snapshot, host="wps", expected_sha256=expected_sha256, expected_pages=expected_pages)
    validate_native_snapshot(powerpoint_snapshot, host="powerpoint", expected_sha256=expected_sha256, expected_pages=expected_pages)
    mismatches: list[dict[str, Any]] = []
    wps_slides = _slide_map(wps_snapshot)
    ppt_slides = _slide_map(powerpoint_snapshot)
    if set(wps_slides) != set(ppt_slides):
        mismatches.append({"field": "slides", "wps": sorted(wps_slides), "powerpoint": sorted(ppt_slides)})
    for page in sorted(set(wps_slides) & set(ppt_slides)):
        w_slide = wps_slides[page]
        p_slide = ppt_slides[page]
        for key in ("width_emu", "height_emu"):
            if abs(float(w_slide[key]) - float(p_slide[key])) > GEOMETRY_TOLERANCE_EMU:
                mismatches.append({"page": page, "field": key, "wps": w_slide[key], "powerpoint": p_slide[key]})
        w_shapes = _shape_map(w_slide)
        p_shapes = _shape_map(p_slide)
        if set(w_shapes) != set(p_shapes):
            mismatches.append({
                "page": page,
                "field": "shape_names",
                "wps": sorted(w_shapes),
                "powerpoint": sorted(p_shapes),
            })
        for name in sorted(set(w_shapes) & set(p_shapes)):
            w_shape = w_shapes[name]
            p_shape = p_shapes[name]
            w_geometry = w_shape["geometry"]
            p_geometry = p_shape["geometry"]
            for key in _GEOMETRY_KEYS:
                if abs(float(w_geometry[key]) - float(p_geometry[key])) > GEOMETRY_TOLERANCE_EMU:
                    mismatches.append({"page": page, "shape": name, "field": f"geometry.{key}", "wps": w_geometry[key], "powerpoint": p_geometry[key]})
            if abs(float(w_geometry["rotation_deg"]) - float(p_geometry["rotation_deg"])) > ROTATION_TOLERANCE_DEGREES:
                mismatches.append({"page": page, "shape": name, "field": "geometry.rotation_deg"})
            for key in ("shape_type", "visible", "z_order", "fill", "line", "media", "group"):
                _append_exact_mismatch(mismatches, page=page, shape=name, field=key, wps=w_shape[key], powerpoint=p_shape[key])
            _append_exact_mismatch(
                mismatches,
                page=page,
                shape=name,
                field="text.content",
                wps=w_shape["text"]["content"],
                powerpoint=p_shape["text"]["content"],
            )
            _append_exact_mismatch(
                mismatches,
                page=page,
                shape=name,
                field="text.runs",
                wps=_normalized_runs(w_shape["text"]["runs"]),
                powerpoint=_normalized_runs(p_shape["text"]["runs"]),
            )
            _append_exact_mismatch(
                mismatches,
                page=page,
                shape=name,
                field="text.uniform_font",
                wps=w_shape["text"]["uniform_font"],
                powerpoint=p_shape["text"]["uniform_font"],
            )
            _compare_crop(
                mismatches,
                page=page,
                shape=name,
                wps_picture=w_shape["picture"],
                powerpoint_picture=p_shape["picture"],
                wps_geometry=w_geometry,
                powerpoint_geometry=p_geometry,
            )
    return {
        "schema_version": "gorden.cross_host_compare.v1",
        "status": "passed" if not mismatches else "blocked",
        "candidate_sha256": expected_sha256,
        "geometry_tolerance_emu": GEOMETRY_TOLERANCE_EMU,
        "rotation_tolerance_degrees": ROTATION_TOLERANCE_DEGREES,
        "crop_tolerance": CROP_TOLERANCE,
        "mismatches": mismatches[:200],
        "mismatch_count": len(mismatches),
    }
