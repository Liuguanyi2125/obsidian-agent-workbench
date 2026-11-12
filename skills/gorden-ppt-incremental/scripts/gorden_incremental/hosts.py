from __future__ import annotations

import importlib
import inspect
import json
import plistlib
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from .io_utils import CoreError


MODULE_NAMES = {
    "wps": ("gorden_incremental.adapters.wps", "scripts.gorden_incremental.adapters.wps"),
    "powerpoint": ("gorden_incremental.adapters.powerpoint", "scripts.gorden_incremental.adapters.powerpoint"),
}
CLASS_NAMES = {"wps": "WPSAdapter", "powerpoint": "PowerPointAdapter"}
WPSCLI_BACKEND_ID = "gorden.wps.wpscli-kexecutor.v1"
WPS_ADDIN_BACKEND_ID = "gorden.wps.taskpane-filemailbox.v1"
WPS_BACKEND_ALIASES = {
    "wpscli": WPSCLI_BACKEND_ID,
    WPSCLI_BACKEND_ID: WPSCLI_BACKEND_ID,
    "addin": WPS_ADDIN_BACKEND_ID,
    WPS_ADDIN_BACKEND_ID: WPS_ADDIN_BACKEND_ID,
}
APP_PATHS = {"wps": Path("/Applications/WPS Office.app"), "powerpoint": Path("/Applications/Microsoft PowerPoint.app")}


def _backend_id(host: str, backend_config: dict[str, Any] | None) -> str | None:
    if host != "wps":
        return None
    configured = (backend_config or {}).get("backend_id", WPSCLI_BACKEND_ID)
    normalized = WPS_BACKEND_ALIASES.get(configured) if isinstance(configured, str) else None
    if normalized is None:
        raise CoreError("unknown_host_backend", "unknown WPS backend", details=configured)
    return normalized


def _import_adapter(host: str, backend_config: dict[str, Any] | None = None):
    if host not in MODULE_NAMES:
        raise CoreError("unknown_host", f"unknown host: {host}")
    backend_id = _backend_id(host, backend_config)
    module_names = MODULE_NAMES[host]
    if host == "wps" and backend_id == WPS_ADDIN_BACKEND_ID:
        module_names = (
            "gorden_incremental.adapters.wps_addin",
            "scripts.gorden_incremental.adapters.wps_addin",
        )
    errors = []
    for name in module_names:
        try:
            return importlib.import_module(name)
        except ImportError as exc:
            errors.append(str(exc))
    raise CoreError("adapter_unavailable", f"{host} adapter is unavailable", details=errors)


def _json_safe(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise CoreError("adapter_result_not_object", "adapter result must be a JSON object")
    try:
        payload = json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise CoreError("adapter_result_not_json", f"adapter returned non-JSON data: {exc}") from exc
    if len(payload.encode("utf-8")) > 8 * 1024 * 1024:
        raise CoreError("adapter_result_too_large", "adapter result exceeds 8 MiB")
    return value


def _supported_call(function: Callable[..., Any], positional: list[Any], keyword: dict[str, Any]) -> Any:
    signature = inspect.signature(function)
    accepts_var_kwargs = any(item.kind == inspect.Parameter.VAR_KEYWORD for item in signature.parameters.values())
    filtered = keyword if accepts_var_kwargs else {key: value for key, value in keyword.items() if key in signature.parameters}
    return function(*positional, **filtered)


def _instance(
    host: str,
    module: Any,
    run_root: Path,
    backend_config: dict[str, Any] | None = None,
) -> Any | None:
    backend_id = _backend_id(host, backend_config)
    class_name = (
        "WPSAddinFallbackAdapter"
        if host == "wps" and backend_id == WPS_ADDIN_BACKEND_ID
        else CLASS_NAMES[host]
    )
    cls = getattr(module, class_name, None)
    if cls is None:
        return None
    if host == "wps" and backend_id == WPS_ADDIN_BACKEND_ID:
        config = backend_config or {}
        return cls(
            run_root,
            functional_evidence_path=config.get("functional_evidence_path"),
            functional_evidence_sha256=config.get("functional_evidence_sha256"),
        )
    signature = inspect.signature(cls)
    params = list(signature.parameters.values())
    if params and params[0].name in {"run_root", "root"}:
        return cls(run_root)
    try:
        return cls(run_root)
    except TypeError:
        return cls()


def call_doctor(
    host: str,
    *,
    run_root: Path | None = None,
    backend_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    try:
        module = _import_adapter(host, backend_config)
        backend_id = _backend_id(host, backend_config)
        if host == "wps" and backend_id == WPS_ADDIN_BACKEND_ID and run_root is None:
            raise CoreError("run_root_required", "WPS Add-in doctor requires an explicit RUN_ROOT")
        if host == "wps" and backend_id == WPS_ADDIN_BACKEND_ID:
            adapter = _instance(host, module, run_root, backend_config)  # type: ignore[arg-type]
            if adapter is not None and callable(getattr(adapter, "doctor", None)):
                return _json_safe(adapter.doctor())
            raise CoreError("doctor_not_implemented", "WPS Add-in backend has no doctor interface")
        for name in (("doctor_wps", "doctor") if host == "wps" else ("doctor",)):
            function = getattr(module, name, None)
            if callable(function):
                positional = [run_root] if run_root is not None and list(inspect.signature(function).parameters) and next(iter(inspect.signature(function).parameters)) in {"run_root", "root"} else []
                return _json_safe(_supported_call(function, positional, {}))
        if run_root is not None:
            adapter = _instance(host, module, run_root, backend_config)
            if adapter is not None and callable(getattr(adapter, "doctor", None)):
                return _json_safe(adapter.doctor())
        return {"schema_version": "gorden.host_doctor.v1", "host": host, "status": "blocked", "blockers": [{"code": "doctor_not_implemented", "message": "adapter has no doctor interface"}]}
    except (CoreError, Exception) as exc:
        return {"schema_version": "gorden.host_doctor.v1", "host": host, "status": "blocked", "blockers": [{"code": getattr(exc, "code", "doctor_exception"), "message": str(exc)}]}


def call_apply_patch(
    host: str,
    *,
    source_pptx: Path,
    patch: dict[str, Any],
    run_root: Path,
    backend_config: dict[str, Any] | None = None,
    action_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    try:
        module = _import_adapter(host, backend_config)
        backend_id = _backend_id(host, backend_config)
        if host == "wps" and backend_id == WPS_ADDIN_BACKEND_ID:
            adapter = _instance(host, module, run_root, backend_config)
            if adapter is not None and callable(getattr(adapter, "apply_patch", None)):
                return _json_safe(_supported_call(
                    adapter.apply_patch,
                    [source_pptx, patch],
                    {"action_context": action_context},
                ))
            raise CoreError("apply_patch_not_implemented", "WPS Add-in backend has no apply_patch interface")
        function = getattr(module, "apply_patch", None)
        if callable(function):
            params = list(inspect.signature(function).parameters)
            positional = [source_pptx, patch]
            if len(params) >= 3 and params[2] in {"run_root", "root"}:
                positional.append(run_root)
            return _json_safe(_supported_call(function, positional, {}))
        adapter = _instance(host, module, run_root, backend_config)
        if adapter is not None and callable(getattr(adapter, "apply_patch", None)):
            return _json_safe(_supported_call(adapter.apply_patch, [source_pptx, patch], {}))
        raise CoreError("apply_patch_not_implemented", f"{host} adapter has no apply_patch interface")
    except Exception as exc:
        return {"schema_version": "gorden.host_result.v1", "host": host, "status": "blocked", "blockers": [{"code": getattr(exc, "code", "adapter_exception"), "message": str(exc)}]}


def call_validate(
    host: str,
    *,
    pptx_path: Path,
    run_root: Path,
    b9_evidence: dict[str, Any] | None = None,
    pages: list[int] | None = None,
    backend_config: dict[str, Any] | None = None,
    action_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    try:
        module = _import_adapter(host, backend_config)
        backend_id = _backend_id(host, backend_config)
        if host == "wps" and backend_id == WPS_ADDIN_BACKEND_ID:
            adapter = _instance(host, module, run_root, backend_config)
            keyword = {
                "b9_evidence": b9_evidence,
                "pages": pages,
                "action_context": action_context,
            }
            if adapter is not None and callable(getattr(adapter, "validate", None)):
                return _json_safe(_supported_call(adapter.validate, [pptx_path], keyword))
            raise CoreError("validate_not_implemented", "WPS Add-in backend has no validate interface")
        function = getattr(module, "validate", None)
        keyword = {"b9_evidence": b9_evidence, "pages": pages}
        if callable(function):
            params = list(inspect.signature(function).parameters)
            positional = [pptx_path]
            if len(params) >= 2 and params[1] in {"run_root", "root"}:
                positional.append(run_root)
            return _json_safe(_supported_call(function, positional, keyword))
        adapter = _instance(host, module, run_root, backend_config)
        if adapter is not None and callable(getattr(adapter, "validate", None)):
            return _json_safe(_supported_call(adapter.validate, [pptx_path], keyword))
        raise CoreError("validate_not_implemented", f"{host} adapter has no validate interface")
    except Exception as exc:
        return {"schema_version": "gorden.host_result.v1", "host": host, "status": "blocked", "blockers": [{"code": getattr(exc, "code", "adapter_exception"), "message": str(exc)}]}


def _app_info(path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {"path": str(path), "installed": path.exists()}
    plist_path = path / "Contents" / "Info.plist"
    if plist_path.exists():
        try:
            with plist_path.open("rb") as handle:
                info = plistlib.load(handle)
            result.update({
                "bundle_id": info.get("CFBundleIdentifier"),
                "version": info.get("CFBundleShortVersionString"),
                "build": info.get("CFBundleVersion"),
            })
        except (OSError, plistlib.InvalidFileException):
            result["plist_status"] = "unreadable"
    if path.exists():
        try:
            completed = subprocess.run(
                ["/usr/bin/codesign", "-dv", "--verbose=4", str(path)],
                check=False, capture_output=True, text=True, timeout=5,
            )
            text = completed.stderr + completed.stdout
            for line in text.splitlines():
                if line.startswith("TeamIdentifier="):
                    result["team_identifier"] = line.split("=", 1)[1]
                elif line.startswith("Identifier="):
                    result["signature_identifier"] = line.split("=", 1)[1]
            result["signature_status"] = "present" if completed.returncode == 0 else "invalid_or_missing"
        except (OSError, subprocess.TimeoutExpired):
            result["signature_status"] = "unavailable"
    return result


def core_doctor(
    *,
    run_root: Path | None = None,
    host_backends: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    import hashlib

    def doctor_for(host: str) -> dict[str, Any]:
        config = (host_backends or {}).get(host)
        if config is None:
            return call_doctor(host, run_root=run_root)
        return call_doctor(host, run_root=run_root, backend_config=config)

    def runtime_ready(host: str, item: Any) -> bool:
        if not isinstance(item, dict) or item.get("status") not in {"passed", "ready", "available"}:
            return False
        digest = item.get("functional_evidence_sha256")
        backend_id = item.get("backend_id")
        schema = item.get("functional_evidence_schema_version")
        suite = item.get("functional_evidence_suite_id")
        if (
            item.get("runtime_ready") is not True
            or item.get("functional_capabilities_verified") is not True
            or not isinstance(backend_id, str)
            or not backend_id.strip()
            or not isinstance(digest, str)
            or re.fullmatch(r"[0-9a-f]{64}", digest) is None
            or not isinstance(schema, str)
            or not schema.strip()
            or not isinstance(suite, str)
            or not suite.strip()
        ):
            return False
        return host != "wps" or (
            item.get("framing_verified") is True
            and item.get("fixture_run_gate_passed") is True
        )

    base = {
        "schema_version": "gorden.doctor.v1",
        "platform": {"system": platform.system(), "release": platform.release(), "machine": platform.machine(), "python": sys.version.split()[0]},
        "apps": {host: _app_info(path) for host, path in APP_PATHS.items()},
        "adapters": {host: doctor_for(host) for host in ("wps", "powerpoint")},
    }
    base["host_runtime_ready"] = {
        host: runtime_ready(host, item)
        for host, item in base["adapters"].items()
    }
    canonical = json.dumps(base, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    base["capability_fingerprint"] = hashlib.sha256(canonical).hexdigest()
    adapters_ready = all(base["host_runtime_ready"].values())
    base["status"] = "passed" if all(item["installed"] for item in base["apps"].values()) and adapters_ready else "blocked"
    return base
