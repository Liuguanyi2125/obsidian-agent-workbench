from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from .io_utils import CoreError, ensure_within
from .security import require_sha256


ALLOWED_OPS = {
    "set_text",
    "set_font",
    "set_fill_color",
    "set_position",
    "set_size",
    "set_rotation",
    "set_visibility",
    "set_picture_crop",
    "set_transparency",
    "set_z_order",
    "group",
    "ungroup",
    "add_textbox",
    "add_shape",
    "add_picture",
    "delete",
}
ADD_OPS = {"add_textbox", "add_shape", "add_picture"}
SELECTOR_KEYS = {"ooxml_id", "name", "fingerprint"}
MAX_OPERATIONS = 200
MAX_PATCH_BYTES = 512 * 1024
MAX_TEXT_LENGTH = 100_000
Z_ORDER_VALUES = {"front", "back", "forward", "backward", "front_of_text", "behind_text"}
BASIC_SHAPES = {"rectangle", "rounded_rectangle", "ellipse"}
DELETABLE_TARGET_KINDS = {"text_box", "basic_shape", "picture"}
TOP_LEVEL_KEYS = {"schema_version", "patch_id", "input_sha256", "write_host", "operations"}
OPERATION_KEYS: dict[str, set[str]] = {
    "set_text": {"op", "page", "target", "expected_before_hash", "text"},
    "set_font": {
        "op", "page", "target", "expected_before_hash", "font_family",
        "font_size_pt", "bold", "italic",
    },
    "set_fill_color": {
        "op", "page", "target", "expected_before_hash", "fill", "line", "text_color", "color",
    },
    "set_position": {"op", "page", "target", "expected_before_hash", "x_pt", "y_pt"},
    "set_size": {"op", "page", "target", "expected_before_hash", "w_pt", "h_pt"},
    "set_rotation": {"op", "page", "target", "expected_before_hash", "rotation_deg"},
    "set_visibility": {"op", "page", "target", "expected_before_hash", "visible"},
    "set_picture_crop": {
        "op", "page", "target", "expected_before_hash", "left", "top", "right", "bottom",
    },
    "set_transparency": {"op", "page", "target", "expected_before_hash", "transparency"},
    "set_z_order": {"op", "page", "target", "expected_before_hash", "z_order"},
    "group": {"op", "page", "targets", "expected_before_hash", "name"},
    "ungroup": {"op", "page", "target", "expected_before_hash"},
    "add_textbox": {
        "op", "page", "name", "expected_before_hash", "x_pt", "y_pt", "w_pt", "h_pt", "text", "style",
    },
    "add_shape": {
        "op", "page", "name", "expected_before_hash", "shape_type", "x_pt", "y_pt", "w_pt", "h_pt", "style",
    },
    "add_picture": {
        "op", "page", "name", "expected_before_hash", "asset_path", "x_pt", "y_pt", "w_pt", "h_pt", "crop",
    },
    "delete": {"op", "page", "target", "expected_before_hash", "target_kind"},
}
STYLE_KEYS = {"font_family", "font_size_pt", "bold", "italic", "text_color", "fill", "line", "transparency"}
CROP_KEYS = {"left", "top", "right", "bottom"}
FORBIDDEN_KEYS = {
    "javascript", "js", "vba", "applescript", "shell", "script", "code", "command",
    "save", "saveas", "close", "quit", "network", "url", "output_path", "macro", "activex", "ole",
}
NAME_RE = re.compile(r"^[^\x00-\x1f]{1,128}$")


def _walk_keys(value: Any) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = str(key).lower().replace("-", "").replace("_", "")
            if normalized in {item.replace("_", "") for item in FORBIDDEN_KEYS}:
                raise CoreError("forbidden_patch_field", f"patch field is forbidden: {key}")
            _walk_keys(child)
    elif isinstance(value, list):
        for child in value:
            _walk_keys(child)


def _validate_selector(selector: Any, *, operation_index: int) -> dict[str, Any]:
    if not isinstance(selector, dict):
        raise CoreError("invalid_target", "target must be an object", details={"operation": operation_index})
    present = [key for key in SELECTOR_KEYS if selector.get(key) not in (None, "")]
    if not present:
        raise CoreError("target_selector_required", "target needs ooxml_id, name, or fingerprint", details={"operation": operation_index})
    if "ooxml_id" in selector:
        if isinstance(selector["ooxml_id"], bool) or not isinstance(selector["ooxml_id"], int) or selector["ooxml_id"] < 1:
            raise CoreError("invalid_ooxml_id", "ooxml_id must be a positive integer")
    if "name" in selector and not NAME_RE.fullmatch(str(selector["name"])):
        raise CoreError("invalid_object_name", "object name is invalid or too long")
    if "fingerprint" in selector:
        require_sha256(selector["fingerprint"], field="target.fingerprint")
    unknown = set(selector) - SELECTOR_KEYS
    if unknown:
        raise CoreError("unknown_target_field", "unknown target selector fields", details=sorted(unknown))
    return selector


def _real(value: Any, *, field: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CoreError("invalid_patch_value", f"{field} must be numeric")
    number = float(value)
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise CoreError("invalid_patch_value", f"{field} is outside the allowed range")
    return number


def _rgb(value: Any, *, field: str) -> None:
    if isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        return
    if isinstance(value, dict) and set(value) == {"r", "g", "b"}:
        value = [value["r"], value["g"], value["b"]]
    if (
        isinstance(value, list)
        and len(value) == 3
        and all(isinstance(item, int) and not isinstance(item, bool) and 0 <= item <= 255 for item in value)
    ):
        return
    raise CoreError("invalid_patch_value", f"{field} must be #RRGGBB, [r,g,b], or {{r,g,b}}")


def _geometry(operation: dict[str, Any], *, index: int, required: bool) -> None:
    present = [key for key in ("x_pt", "y_pt", "w_pt", "h_pt") if key in operation]
    if required and len(present) != 4:
        raise CoreError("geometry_required", "add operations require x_pt, y_pt, w_pt, and h_pt", details={"operation": index})
    for key in present:
        minimum = 0.001 if key in {"w_pt", "h_pt"} else -100_000.0
        _real(operation[key], field=f"operations[{index}].{key}", minimum=minimum, maximum=100_000.0)


def _style(value: Any, *, index: int) -> None:
    if value is None:
        return
    if not isinstance(value, dict) or set(value) - STYLE_KEYS:
        raise CoreError("invalid_style", "style contains unsupported fields", details={"operation": index})
    if "font_family" in value and (
        not isinstance(value["font_family"], str)
        or not value["font_family"].strip()
        or "\x00" in value["font_family"]
        or len(value["font_family"]) > 256
    ):
        raise CoreError("invalid_style", "style.font_family is invalid", details={"operation": index})
    if "font_size_pt" in value:
        _real(value["font_size_pt"], field="style.font_size_pt", minimum=0.1, maximum=1000.0)
    for key in ("bold", "italic"):
        if key in value and not isinstance(value[key], bool):
            raise CoreError("invalid_style", f"style.{key} must be boolean", details={"operation": index})
    for key in ("text_color", "fill", "line"):
        if key in value:
            _rgb(value[key], field=f"style.{key}")
    if "transparency" in value:
        _real(value["transparency"], field="style.transparency", minimum=0.0, maximum=100.0)


def _validate_operation_values(operation: dict[str, Any], *, index: int) -> None:
    op = operation["op"]
    if op == "set_text":
        text = operation.get("text")
        if not isinstance(text, str) or "\x00" in text or len(text) > MAX_TEXT_LENGTH:
            raise CoreError("invalid_patch_value", "set_text requires safe text up to 100,000 characters", details={"operation": index})
    elif op == "set_font":
        fields = [key for key in ("font_family", "font_size_pt", "bold", "italic") if key in operation]
        if not fields:
            raise CoreError("patch_value_required", "set_font must change at least one field", details={"operation": index})
        _style({key: operation[key] for key in fields}, index=index)
    elif op == "set_fill_color":
        fields = [key for key in ("fill", "line", "text_color", "color") if key in operation]
        if len(fields) != 1:
            raise CoreError("patch_value_required", "set_fill_color must set exactly one color channel", details={"operation": index})
        _rgb(operation[fields[0]], field=f"operations[{index}].{fields[0]}")
    elif op == "set_position":
        fields = [key for key in ("x_pt", "y_pt") if key in operation]
        if not fields:
            raise CoreError("patch_value_required", "set_position must change x_pt or y_pt", details={"operation": index})
        for key in fields:
            _real(operation[key], field=f"operations[{index}].{key}", minimum=-100_000.0, maximum=100_000.0)
    elif op == "set_size":
        fields = [key for key in ("w_pt", "h_pt") if key in operation]
        if not fields:
            raise CoreError("patch_value_required", "set_size must change w_pt or h_pt", details={"operation": index})
        for key in fields:
            _real(operation[key], field=f"operations[{index}].{key}", minimum=0.001, maximum=100_000.0)
    elif op == "set_rotation":
        _real(operation.get("rotation_deg"), field=f"operations[{index}].rotation_deg", minimum=-36_000.0, maximum=36_000.0)
    elif op == "set_visibility":
        if not isinstance(operation.get("visible"), bool):
            raise CoreError("invalid_patch_value", "set_visibility requires boolean visible", details={"operation": index})
    elif op == "set_picture_crop":
        fields = [key for key in CROP_KEYS if key in operation]
        if not fields:
            raise CoreError("patch_value_required", "set_picture_crop must change at least one edge", details={"operation": index})
        for key in fields:
            _real(operation[key], field=f"operations[{index}].{key}", minimum=-100_000.0, maximum=100_000.0)
    elif op == "set_transparency":
        _real(operation.get("transparency"), field=f"operations[{index}].transparency", minimum=0.0, maximum=100.0)
    elif op == "set_z_order":
        if operation.get("z_order") not in Z_ORDER_VALUES:
            raise CoreError("invalid_patch_value", "set_z_order value is not allowlisted", details={"operation": index})
    elif op == "group":
        name = operation.get("name")
        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            raise CoreError("stable_name_required", "group requires a stable output name", details={"operation": index})
    elif op == "delete":
        if operation.get("target_kind") not in DELETABLE_TARGET_KINDS:
            raise CoreError(
                "invalid_delete_target_kind",
                "delete is limited to text_box, basic_shape, or picture",
                details={"operation": index},
            )
    elif op == "add_textbox":
        _geometry(operation, index=index, required=True)
        text = operation.get("text")
        if not isinstance(text, str) or "\x00" in text or len(text) > MAX_TEXT_LENGTH:
            raise CoreError("invalid_patch_value", "add_textbox requires safe text", details={"operation": index})
        _style(operation.get("style"), index=index)
    elif op == "add_shape":
        _geometry(operation, index=index, required=True)
        if operation.get("shape_type") not in BASIC_SHAPES:
            raise CoreError("invalid_patch_value", "add_shape supports only basic allowlisted shapes", details={"operation": index})
        _style(operation.get("style"), index=index)
    elif op == "add_picture":
        _geometry(operation, index=index, required=True)
        crop = operation.get("crop")
        if crop is not None:
            if not isinstance(crop, dict) or set(crop) - CROP_KEYS:
                raise CoreError("invalid_crop", "add_picture crop contains unsupported fields", details={"operation": index})
            for key, value in crop.items():
                _real(value, field=f"operations[{index}].crop.{key}", minimum=-100_000.0, maximum=100_000.0)


def validate_patch(
    patch: Any,
    *,
    source_sha256: str,
    allowed_asset_roots: list[Path] | tuple[Path, ...],
) -> dict[str, Any]:
    if not isinstance(patch, dict):
        raise CoreError("patch_not_object", "patch root must be a JSON object")
    _walk_keys(patch)
    unknown_top = set(patch) - TOP_LEVEL_KEYS
    if unknown_top:
        raise CoreError("unknown_patch_field", "patch contains unknown top-level fields", details=sorted(unknown_top))
    if patch.get("schema_version") != "ppt_patch.v1":
        raise CoreError("unsupported_patch_schema", "schema_version must be ppt_patch.v1")
    if "patch_id" in patch and (
        not isinstance(patch["patch_id"], str)
        or not NAME_RE.fullmatch(patch["patch_id"])
    ):
        raise CoreError("invalid_patch_id", "patch_id is invalid")
    if "write_host" in patch and patch["write_host"] not in {"wps", "powerpoint"}:
        raise CoreError("invalid_write_host", "write_host must be wps or powerpoint")
    declared_sha = require_sha256(
        patch.get("input_sha256", (patch.get("input_pptx") or {}).get("sha256") if isinstance(patch.get("input_pptx"), dict) else None),
        field="input_sha256",
    )
    if declared_sha != source_sha256:
        raise CoreError("patch_input_hash_mismatch", "patch input SHA-256 does not match source PPTX")
    operations = patch.get("operations")
    if not isinstance(operations, list) or not operations:
        raise CoreError("operations_required", "operations must be a non-empty array")
    if len(operations) > MAX_OPERATIONS:
        raise CoreError("too_many_operations", f"patch exceeds {MAX_OPERATIONS} operation limit")
    if len(json.dumps(patch, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > MAX_PATCH_BYTES:
        raise CoreError("patch_too_large", "patch exceeds 512 KiB encoded bytes")

    for index, operation in enumerate(operations):
        if not isinstance(operation, dict):
            raise CoreError("invalid_operation", "every operation must be an object", details={"operation": index})
        op = operation.get("op")
        if op not in ALLOWED_OPS:
            raise CoreError("operation_not_allowed", f"operation is not allowed: {op}", details={"operation": index})
        unknown_fields = set(operation) - OPERATION_KEYS[op]
        if unknown_fields:
            raise CoreError("unknown_operation_field", "operation contains unknown fields", details={"operation": index, "fields": sorted(unknown_fields)})
        page = operation.get("page")
        if isinstance(page, bool) or not isinstance(page, int) or page < 1:
            raise CoreError("invalid_operation_page", "each operation needs a positive page number", details={"operation": index})
        before = operation.get("expected_before_hash")
        if op in ADD_OPS:
            if before != "absent":
                raise CoreError("expected_absent_required", "add operations require expected_before_hash='absent'", details={"operation": index})
            name = operation.get("name")
            if not isinstance(name, str) or not NAME_RE.fullmatch(name):
                raise CoreError("stable_name_required", "new objects require a stable name", details={"operation": index})
        else:
            require_sha256(before, field=f"operations[{index}].expected_before_hash")
            if op == "group":
                targets = operation.get("targets")
                if not isinstance(targets, list) or len(targets) < 2:
                    raise CoreError("group_targets_required", "group requires at least two targets")
                for target in targets:
                    _validate_selector(target, operation_index=index)
            else:
                _validate_selector(operation.get("target"), operation_index=index)
        _validate_operation_values(operation, index=index)
        if op == "add_picture":
            asset = operation.get("asset_path")
            if not isinstance(asset, str):
                raise CoreError("picture_asset_required", "add_picture requires asset_path")
            asset_raw = Path(asset).expanduser()
            if asset_raw.is_symlink():
                raise CoreError("unsafe_picture_asset", "picture asset must not be a symlink")
            asset_path = asset_raw.resolve(strict=True)
            ensure_within(asset_path, list(allowed_asset_roots), label="picture asset")
            if not asset_path.is_file():
                raise CoreError("unsafe_picture_asset", "picture asset must be a regular non-symlink file")
            if asset_path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
                raise CoreError("picture_asset_type", "only PNG and JPEG picture assets are allowed")
            if asset_path.stat().st_size > 100 * 1024 * 1024:
                raise CoreError("picture_asset_too_large", "picture asset exceeds 100 MiB")
    return patch


def touched_pages(patch: dict[str, Any]) -> list[int]:
    return sorted({int(item["page"]) for item in patch["operations"]})
