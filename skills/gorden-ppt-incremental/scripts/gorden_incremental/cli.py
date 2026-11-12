from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from .hosts import (
    WPSCLI_BACKEND_ID,
    WPS_ADDIN_BACKEND_ID,
    call_apply_patch,
    call_validate,
    core_doctor,
)
from .io_utils import (
    CoreError,
    atomic_write_bytes,
    atomic_write_json,
    ensure_managed_child_dir,
    ensure_within,
    json_bytes,
    now_iso,
    read_json,
    resolve_path,
    state_dir,
    state_lock,
)
from .ledger import (
    GATES,
    commit_explicit_acceptance_ledgers,
    find_ledger_dir,
    prepare_explicit_acceptance_ledgers,
    prepare_explicit_revocation_ledgers,
    rollback_explicit_acceptance_ledgers,
)
from .native_compare import compare_native_snapshots, validate_native_snapshot
from .next_action import build_next_action, write_next_action
from .patches import touched_pages, validate_patch
from .security import PPTXSecurityError, preflight_pptx, require_sha256, sha256_file
from .state import (
    candidate_version_record,
    capture_immutable_version,
    create_state,
    finalize_dual_host_validation,
    inspect_and_update,
    invalidate_for_patch,
    load_state,
    record_validation_blockers,
    queue_legacy_revocation,
    save_state,
    scan_inputs,
    set_host_validation,
    state_path,
)


EXIT_OK = 0
EXIT_BLOCKED = 3
EXIT_UNSAFE = 4

_READY_HOST_STATUSES = frozenset({"passed", "ready", "available"})
_FUNCTIONAL_BINDING_FIELDS = (
    "backend_id",
    "capability_fingerprint",
    "host_version",
    "runtime_ready",
    "functional_capabilities_verified",
    "functional_evidence_sha256",
    "functional_evidence_schema_version",
    "functional_evidence_suite_id",
)
_WPS_RUNTIME_BINDING_FIELDS = ("framing_verified", "fixture_run_gate_passed")


def _host_backend_configs(state: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    configured = state.get("host_backends") if isinstance(state, dict) else None
    if isinstance(configured, dict) and isinstance(configured.get("wps"), dict):
        return {"wps": dict(configured["wps"])}
    return {
        "wps": {
            "backend_id": WPSCLI_BACKEND_ID,
            "functional_evidence_path": None,
            "functional_evidence_sha256": None,
        }
    }


def _resolved_wps_evidence(path_value: str | None) -> tuple[str | None, str | None]:
    if path_value is None:
        return None, None
    raw = Path(path_value).expanduser()
    if raw.is_symlink():
        raise CoreError("unsafe_wps_evidence", "WPS functional evidence must not be a symlink")
    path = raw.resolve(strict=True)
    info = os.lstat(path)
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid():
        raise CoreError("unsafe_wps_evidence", "WPS functional evidence must be an owner regular file")
    return str(path), sha256_file(path)


def _emit(value: Any, *, stream: Any = sys.stdout) -> None:
    json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
    stream.write("\n")


def _run_root(value: str, *, create_state: bool = False) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise CoreError("invalid_run_root", "RUN_ROOT must not be a symlink", details=str(raw))
    root = raw.resolve(strict=True)
    if not root.is_dir():
        raise CoreError("invalid_run_root", "RUN_ROOT must be an existing non-symlink directory", details=str(root))
    if root in {Path("/"), Path.home().resolve()}:
        raise CoreError("unsafe_run_root", "RUN_ROOT cannot be a filesystem or home-directory root", details=str(root))
    state_dir(root, create=create_state)
    return root


def _allowed_roots(state: dict[str, Any], run_root: Path) -> list[Path]:
    roots = [run_root]
    if state.get("project_root"):
        roots.append(Path(state["project_root"]).resolve(strict=True))
    return roots


def _candidate_pages(state: dict[str, Any]) -> list[int]:
    candidate = state.get("current_candidate") or {}
    pages = candidate.get("pages")
    slide_count = candidate.get("slide_count")
    if (
        isinstance(slide_count, bool)
        or not isinstance(slide_count, int)
        or slide_count < 1
        or pages != list(range(1, slide_count + 1))
    ):
        raise CoreError("candidate_page_range_missing", "current candidate lacks an authoritative PPTX page range")
    return list(pages)


def _cached_visual_reference_bindings(root: Path, state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return visual source artifacts that existed in the controller input cache."""
    project_root = Path(state["project_root"]).resolve(strict=True) if state.get("project_root") else None
    bindings: dict[str, dict[str, Any]] = {}
    for key, item in state.get("file_cache", {}).items():
        if not isinstance(key, str) or not isinstance(item, dict):
            continue
        if item.get("role") not in {"source", "background", "frame"}:
            continue
        if key.startswith("run:"):
            path = root / key[4:]
        elif key.startswith("project:") and project_root is not None:
            path = project_root / key[8:]
        else:
            continue
        if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".pdf"}:
            continue
        digest = item.get("sha256")
        if isinstance(digest, str):
            bindings[str(path.resolve(strict=False))] = {
                "sha256": digest,
                "role": item.get("role"),
                "page": item.get("page"),
            }
    return bindings


def _capability_record(doctor_result: dict[str, Any], *, strict: bool = True) -> dict[str, Any]:
    adapters = doctor_result.get("adapters") if isinstance(doctor_result, dict) else None
    if not isinstance(adapters, dict):
        raise CoreError("invalid_doctor_result", "doctor did not return adapter identities")
    output: dict[str, Any] = {}
    for host in ("wps", "powerpoint"):
        item = adapters.get(host)
        if not isinstance(item, dict):
            if strict:
                raise CoreError("host_capability_missing", f"doctor did not return {host} identity")
            output[host] = {
                "backend_id": None,
                "capability_fingerprint": None,
                "host_version": None,
                "approved_at": None,
                "doctor_status": "unavailable",
                "runtime_ready": False,
                "functional_capabilities_verified": False,
                "functional_evidence_sha256": None,
                "functional_evidence_schema_version": None,
                "functional_evidence_suite_id": None,
                "framing_verified": False if host == "wps" else None,
                "fixture_run_gate_passed": False if host == "wps" else None,
            }
            continue
        if strict and item.get("host") != host:
            raise CoreError(
                "host_identity_mismatch",
                f"doctor adapter key {host} does not match its declared host identity",
            )
        try:
            fingerprint = require_sha256(item.get("capability_fingerprint"), field=f"{host}.capability_fingerprint")
        except CoreError:
            if strict:
                raise
            fingerprint = None
        functional_sha = item.get("functional_evidence_sha256")
        if functional_sha is not None:
            try:
                functional_sha = require_sha256(
                    functional_sha,
                    field=f"{host}.functional_evidence_sha256",
                )
            except CoreError:
                if strict:
                    raise
                functional_sha = None
        functional_schema = item.get("functional_evidence_schema_version")
        if not isinstance(functional_schema, str) or not functional_schema.strip():
            functional_schema = None
        functional_suite = item.get("functional_evidence_suite_id")
        if not isinstance(functional_suite, str) or not functional_suite.strip():
            functional_suite = None
        functional_verified = item.get("functional_capabilities_verified") is True
        runtime_ready = item.get("runtime_ready") is True
        host_version = item.get("host_version") or item.get("version")
        backend_id = item.get("backend_id")
        if not isinstance(backend_id, str) or not backend_id.strip():
            backend_id = None
        if strict and functional_verified and (
            functional_sha is None or functional_schema is None or functional_suite is None
        ):
            raise CoreError(
                "host_functional_evidence_missing",
                f"{host} functional readiness lacks a hash-bound evidence schema and suite id",
            )
        if strict and (functional_verified or runtime_ready) and (
            not isinstance(host_version, str) or not host_version.strip()
        ):
            raise CoreError(
                "host_version_missing",
                f"{host} functional readiness lacks a non-empty Office version",
            )
        if strict and backend_id is None:
            raise CoreError(
                "host_backend_missing",
                f"{host} doctor identity lacks a stable backend id",
            )
        if strict and runtime_ready and not functional_verified:
            raise CoreError(
                "host_runtime_inconsistent",
                f"{host} reports runtime_ready without verified functional capabilities",
            )
        if strict and host == "wps" and runtime_ready and (
            item.get("framing_verified") is not True
            or item.get("fixture_run_gate_passed") is not True
        ):
            raise CoreError(
                "host_runtime_inconsistent",
                "WPS reports runtime_ready without framing and fixture-run gates",
            )
        output[host] = {
            "backend_id": backend_id,
            "capability_fingerprint": fingerprint,
            "host_version": host_version,
            "approved_at": now_iso() if fingerprint else None,
            "doctor_status": item.get("status"),
            "runtime_ready": runtime_ready,
            "functional_capabilities_verified": functional_verified,
            "functional_evidence_sha256": functional_sha,
            "functional_evidence_schema_version": functional_schema,
            "functional_evidence_suite_id": functional_suite,
            "framing_verified": item.get("framing_verified") is True if host == "wps" else None,
            "fixture_run_gate_passed": item.get("fixture_run_gate_passed") is True if host == "wps" else None,
        }
    return output


def _assert_host_runtime_binding(
    host: str,
    *,
    approved: Any,
    current: Any,
    validated: Any | None = None,
) -> None:
    """Require static identity and fixture-backed functional evidence to stay pinned."""

    if not isinstance(approved, dict):
        raise CoreError("host_capability_not_approved", f"{host} has no approved capability record")
    if not isinstance(current, dict):
        raise CoreError("host_capability_missing", f"doctor did not return current {host} identity")
    if current.get("host") != host:
        raise CoreError(
            "host_identity_mismatch",
            f"doctor adapter key {host} does not match its declared host identity",
        )
    expected_backend = approved.get("backend_id")
    actual_backend = current.get("backend_id")
    if not isinstance(expected_backend, str) or not expected_backend.strip():
        raise CoreError(
            "host_runtime_not_approved",
            f"{host} approval does not bind a stable backend id",
        )
    if actual_backend != expected_backend:
        raise CoreError(
            "host_backend_changed",
            f"{host} backend changed after explicit approval",
            details={"expected_backend": expected_backend, "actual_backend": actual_backend},
        )
    expected_fingerprint = approved.get("capability_fingerprint")
    actual_fingerprint = current.get("capability_fingerprint")
    if not expected_fingerprint or actual_fingerprint != expected_fingerprint:
        raise CoreError(
            "host_capability_changed",
            f"{host} application, fixed templates, or adapter capability changed; rerun doctor and explicitly approve it",
            details={"expected": expected_fingerprint, "actual": actual_fingerprint},
        )
    expected_version = approved.get("host_version")
    actual_version = current.get("host_version") or current.get("version")
    if not isinstance(expected_version, str) or not expected_version.strip():
        raise CoreError(
            "host_runtime_not_approved",
            f"{host} approval does not bind a non-empty Office version",
        )
    if not isinstance(actual_version, str) or not actual_version.strip() or actual_version != expected_version:
        raise CoreError(
            "host_capability_changed",
            f"{host} Office version changed after explicit approval",
            details={"expected_version": expected_version, "actual_version": actual_version},
        )
    if approved.get("doctor_status") not in _READY_HOST_STATUSES:
        raise CoreError(
            "host_runtime_not_approved",
            f"{host} was explicitly approved while its runtime was blocked",
        )
    if current.get("status") not in _READY_HOST_STATUSES:
        raise CoreError("host_runtime_not_ready", f"{host} runtime is currently blocked")
    for field in ("runtime_ready", "functional_capabilities_verified"):
        if approved.get(field) is not True:
            raise CoreError(
                "host_runtime_not_approved",
                f"{host} approval does not include {field}=true",
            )
        if current.get(field) is not True:
            raise CoreError(
                "host_runtime_not_ready",
                f"{host} current doctor does not report {field}=true",
            )
    if host == "wps":
        for field in ("framing_verified", "fixture_run_gate_passed"):
            if approved.get(field) is not True:
                raise CoreError(
                    "host_runtime_not_approved",
                    f"WPS approval does not include {field}=true",
                )
            if current.get(field) is not True:
                raise CoreError(
                    "host_runtime_not_ready",
                    f"WPS current doctor does not report {field}=true",
                )
    try:
        expected_evidence_sha = require_sha256(
            approved.get("functional_evidence_sha256"),
            field=f"approved.{host}.functional_evidence_sha256",
        )
        actual_evidence_sha = require_sha256(
            current.get("functional_evidence_sha256"),
            field=f"current.{host}.functional_evidence_sha256",
        )
    except CoreError as exc:
        raise CoreError(
            "host_functional_evidence_missing",
            f"{host} functional readiness is not backed by a SHA-256 evidence manifest",
        ) from exc
    expected_schema = approved.get("functional_evidence_schema_version")
    expected_suite = approved.get("functional_evidence_suite_id")
    actual_schema = current.get("functional_evidence_schema_version")
    actual_suite = current.get("functional_evidence_suite_id")
    if not all(isinstance(value, str) and value.strip() for value in (
        expected_schema, expected_suite, actual_schema, actual_suite,
    )):
        raise CoreError(
            "host_functional_evidence_missing",
            f"{host} functional evidence lacks a non-empty schema version or suite id",
        )
    if (
        actual_evidence_sha != expected_evidence_sha
        or actual_schema != expected_schema
        or actual_suite != expected_suite
    ):
        raise CoreError(
            "host_functional_evidence_changed",
            f"{host} functional evidence changed after explicit approval",
            details={
                "expected_sha256": expected_evidence_sha,
                "actual_sha256": actual_evidence_sha,
                "expected_schema": expected_schema,
                "actual_schema": actual_schema,
                "expected_suite": expected_suite,
                "actual_suite": actual_suite,
            },
        )
    if validated is not None:
        if not isinstance(validated, dict):
            raise CoreError("host_validation_stale", f"{host} validated binding is missing")
        for field in _FUNCTIONAL_BINDING_FIELDS:
            if validated.get(field) != approved.get(field):
                raise CoreError(
                    "host_validation_stale",
                    f"{host} validation is not bound to the currently approved {field}",
                )
        if host == "wps":
            for field in _WPS_RUNTIME_BINDING_FIELDS:
                if validated.get(field) != approved.get(field):
                    raise CoreError(
                        "host_validation_stale",
                        f"WPS validation is not bound to the currently approved {field}",
                    )


def _assert_approved_capabilities(
    root: Path,
    state: dict[str, Any],
    hosts: list[str] | tuple[str, ...],
) -> dict[str, Any]:
    approved = state.get("approved_host_capabilities")
    if not isinstance(approved, dict):
        raise CoreError("host_capability_not_approved", "run doctor --run-root <RUN_ROOT> --approve-current before native host operations")
    current = core_doctor(
        run_root=root,
        host_backends=_host_backend_configs(state),
    )
    adapters = current.get("adapters", {})
    for host in hosts:
        _assert_host_runtime_binding(
            host,
            approved=approved.get(host),
            current=adapters.get(host),
        )
    return current


def _assert_native_operation_binding(
    host: str,
    result: Any,
    *,
    approved: Any,
    require_snapshot_binding: bool = False,
) -> None:
    """Require an adapter to attest the exact runtime used by this operation.

    Doctor state before/after an operation is necessary but not sufficient: the
    adapter result itself must carry the baseline identity captured by that
    operation.  The controller never fills these fields on the adapter's behalf.
    """

    if not isinstance(result, dict):
        raise CoreError("adapter_result_not_object", f"{host} operation result is not an object")
    if not isinstance(approved, dict):
        raise CoreError("host_capability_not_approved", f"{host} has no approved capability record")
    for field in _FUNCTIONAL_BINDING_FIELDS:
        if result.get(field) != approved.get(field):
            raise CoreError(
                "host_operation_binding_mismatch",
                f"{host} operation result is not bound to the approved {field}",
                details={"field": field, "expected": approved.get(field), "actual": result.get(field)},
            )
    if result.get("runtime_ready") is not True or result.get("functional_capabilities_verified") is not True:
        raise CoreError(
            "host_operation_runtime_not_ready",
            f"{host} operation result does not attest a functional runtime",
        )
    if host == "wps":
        for field in _WPS_RUNTIME_BINDING_FIELDS:
            if result.get(field) is not True or result.get(field) != approved.get(field):
                raise CoreError(
                    "host_operation_binding_mismatch",
                    f"WPS operation result is not bound to the approved {field}",
                )
    snapshot = result.get("snapshot")
    if require_snapshot_binding and not isinstance(snapshot, dict):
        raise CoreError("native_snapshot_missing", f"{host} operation lacks a native snapshot")
    if isinstance(snapshot, dict):
        for field in _FUNCTIONAL_BINDING_FIELDS:
            if snapshot.get(field) != result.get(field):
                raise CoreError(
                    "native_snapshot_runtime_binding_mismatch",
                    f"{host} snapshot is not bound to its operation {field}",
                )
        if host == "wps":
            for field in _WPS_RUNTIME_BINDING_FIELDS:
                if snapshot.get(field) != result.get(field):
                    raise CoreError(
                        "native_snapshot_runtime_binding_mismatch",
                        f"WPS snapshot is not bound to its operation {field}",
                    )


def _persist_runtime_closure_failure(
    root: Path,
    state: dict[str, Any],
    exc: Exception,
    *,
    event_type: str,
) -> None:
    """Persist fail-closed host drift before propagating an operation error."""

    code = str(getattr(exc, "code", "host_runtime_closure_failed"))
    message = str(getattr(exc, "message", str(exc)))
    _invalidate_evidence_closure(state, code=code)
    _commit_pending_legacy_revocation(root, state)
    save_state(
        root,
        state,
        event_type=event_type,
        event_payload={"code": code, "message": message},
    )
    write_next_action(root, build_next_action(state))


def command_doctor(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    root = _run_root(args.run_root) if args.run_root else None
    backend_arg = getattr(args, "wps_backend", None)
    evidence_arg = getattr(args, "wps_functional_evidence", None)
    approve_current = getattr(args, "approve_current", False)
    if (backend_arg is not None or evidence_arg is not None) and not approve_current:
        raise CoreError(
            "backend_selection_requires_approval",
            "changing WPS backend/evidence requires --approve-current",
        )
    state_for_backend: dict[str, Any] | None = None
    if root is not None and state_path(root).exists():
        state_for_backend = load_state(root)
    host_backends = _host_backend_configs(state_for_backend)
    if backend_arg is not None:
        backend_id = WPS_ADDIN_BACKEND_ID if backend_arg == "addin" else WPSCLI_BACKEND_ID
        host_backends["wps"] = {
            "backend_id": backend_id,
            "functional_evidence_path": None,
            "functional_evidence_sha256": None,
        }
    if evidence_arg is not None:
        if host_backends["wps"].get("backend_id") != WPS_ADDIN_BACKEND_ID:
            raise CoreError(
                "invalid_wps_evidence_binding",
                "--wps-functional-evidence is valid only for --wps-backend addin",
            )
        evidence_path, evidence_sha = _resolved_wps_evidence(evidence_arg)
        host_backends["wps"]["functional_evidence_path"] = evidence_path
        host_backends["wps"]["functional_evidence_sha256"] = evidence_sha
    result = core_doctor(run_root=root, host_backends=host_backends)
    if approve_current:
        if root is None:
            raise CoreError("run_root_required", "--approve-current requires --run-root")
        with state_lock(root):
            state = load_state(root)
            selection_changed = _host_backend_configs(state) != host_backends
            if selection_changed:
                state["host_backends"] = copy.deepcopy(host_backends)
                _invalidate_evidence_closure(state, code="host_backend_selection_changed")
                _commit_pending_legacy_revocation(root, state)
            _inspect_locked(root, state, current_doctor=result)
            new_approval = _capability_record(result)
            old_approval = state.get("approved_host_capabilities") or {}
            changed_hosts = [
                host for host in ("wps", "powerpoint")
                if any(
                    (old_approval.get(host) or {}).get(field)
                    != (new_approval.get(host) or {}).get(field)
                    for field in (
                        "backend_id", "capability_fingerprint", "host_version", "doctor_status",
                        "runtime_ready", "functional_capabilities_verified",
                        "functional_evidence_sha256", "functional_evidence_schema_version",
                        "functional_evidence_suite_id", "framing_verified",
                        "fixture_run_gate_passed",
                    )
                )
            ]
            if changed_hosts:
                _invalidate_evidence_closure(state, code="host_capability_reapproved")
                _commit_pending_legacy_revocation(root, state)
            state["approved_host_capabilities"] = new_approval
            save_state(
                root,
                state,
                event_type="host_capabilities_approved",
                event_payload={
                    "fingerprints": {host: value["capability_fingerprint"] for host, value in new_approval.items()},
                    "changed_hosts": changed_hosts,
                    "host_backends": host_backends,
                },
            )
        result["approved_for_run_root"] = str(root)
    return (EXIT_OK if result.get("status") == "passed" else EXIT_BLOCKED), result


def command_init(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    root = _run_root(args.run_root, create_state=True)
    source_raw = Path(args.pptx).expanduser()
    if source_raw.is_symlink():
        raise CoreError("invalid_source", "source PPTX must not be a symlink")
    source = source_raw.resolve(strict=True)
    project_raw = Path(args.project_root).expanduser() if args.project_root else None
    if project_raw is not None and project_raw.is_symlink():
        raise CoreError("invalid_project_root", "project root must not be a symlink")
    project_root = project_raw.resolve(strict=True) if project_raw is not None else None
    if project_root is not None and not project_root.is_dir():
        raise CoreError("invalid_project_root", "project root must be an existing directory")
    if project_root in {Path("/"), Path.home().resolve()}:
        raise CoreError("unsafe_project_root", "project root cannot be a filesystem or home-directory root")
    ledger_raw = Path(args.ledger_dir).expanduser() if args.ledger_dir else None
    if ledger_raw is not None and ledger_raw.is_symlink():
        raise CoreError("invalid_ledger_dir", "explicit ledger directory must not be a symlink")
    explicit_ledger = ledger_raw.resolve(strict=True) if ledger_raw is not None else None
    ledger_dir = find_ledger_dir(project_root, root, explicit_ledger)
    wps_backend_arg = getattr(args, "wps_backend", "wpscli")
    wps_backend_id = (
        WPS_ADDIN_BACKEND_ID if wps_backend_arg == "addin" else WPSCLI_BACKEND_ID
    )
    evidence_path, evidence_sha = _resolved_wps_evidence(
        getattr(args, "wps_functional_evidence", None)
    )
    if wps_backend_id != WPS_ADDIN_BACKEND_ID and evidence_path is not None:
        raise CoreError(
            "invalid_wps_evidence_binding",
            "--wps-functional-evidence is valid only for --wps-backend addin",
        )
    with state_lock(root):
        if state_path(root).exists():
            raise CoreError("state_already_initialized", "state.v1.json already exists; refusing to overwrite it")
        validation_hosts = [item.strip().lower() for item in args.validation_hosts.split(",") if item.strip()]
        if set(validation_hosts) != {"wps", "powerpoint"}:
            raise CoreError("dual_validation_hosts_required", "validation hosts must contain both wps and powerpoint")
        state = create_state(
            run_root=root,
            source_pptx=source,
            project_root=project_root,
            ledger_dir=ledger_dir,
            write_host=args.write_host,
            wps_backend_id=wps_backend_id,
            wps_functional_evidence_path=evidence_path,
            wps_functional_evidence_sha256=evidence_sha,
        )
        state["validation_hosts"] = ["wps", "powerpoint"]
        # Initialization is not an approval ceremony.  In particular, a future
        # fully-ready doctor result observed here must never authorize native
        # work before the user explicitly runs ``doctor --approve-current``.
        save_state(
            root,
            state,
            event_type="initialized",
            event_payload={
                "source_sha256": state["source"]["sha256"],
                "host_backends": state["host_backends"],
            },
        )
        action = build_next_action(state)
        action_path = write_next_action(root, action)
    return EXIT_OK, {
        "schema_version": "gorden.command_result.v1",
        "status": "initialized",
        "state_path": str(state_path(root)),
        "next_action_path": str(action_path),
        "source_sha256": state["source"]["sha256"],
        "pages": sorted(int(key) for key in state["pages"] if key.isdigit()),
        "legacy_errors": state["legacy_ledgers"]["errors"],
    }


def _inspect_locked(
    root: Path,
    state: dict[str, Any],
    *,
    current_doctor: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    result = inspect_and_update(root, state)
    evidence_error = _recheck_ready_evidence(root, state, current_doctor=current_doctor)
    if evidence_error is not None:
        result["status"] = "changed"
        result.setdefault("changes", []).append({
            "path_key": "controller:evidence_closure",
            "change": "modified",
            "page": None,
            "role": "qa",
            "code": evidence_error,
        })
    revocation_error = _commit_pending_legacy_revocation(root, state)
    if revocation_error is not None:
        result["status"] = "changed"
        result.setdefault("changes", []).append({
            "path_key": "controller:legacy_merge_revocation",
            "change": "blocked",
            "page": None,
            "role": "ledger",
            "code": revocation_error,
        })
    save_state(root, state, event_type="inspected", event_payload={"status": result["status"], "change_count": len(result["changes"])})
    action = build_next_action(state)
    write_next_action(root, action)
    return result, action


def _commit_pending_legacy_revocation(root: Path, state: dict[str, Any]) -> str | None:
    pending = state.get("pending_legacy_revocation")
    if not isinstance(pending, dict):
        return None
    artifacts = pending.get("artifacts")
    reason = str(pending.get("reason") or "acceptance_invalidated")
    try:
        if not isinstance(artifacts, list):
            raise CoreError("invalid_revocation_artifact", "pending legacy revocation artifacts are invalid")
        prepared = prepare_explicit_revocation_ledgers(
            artifacts,
            allowed_roots=_allowed_roots(state, root),
            reason=reason,
        )
        updates = commit_explicit_acceptance_ledgers(prepared)
    except (CoreError, OSError) as exc:
        code = getattr(exc, "code", "legacy_revocation_failed")
        state["legacy_revocation"] = {
            "status": "blocked",
            "reason": reason,
            "code": code,
            "message": str(exc),
            "updated_at": now_iso(),
        }
        return code
    state.pop("pending_legacy_revocation", None)
    state["legacy_revocation"] = {
        "status": "revoked",
        "reason": reason,
        "updated_at": now_iso(),
        "artifacts": updates,
    }
    return None


def command_inspect(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    root = _run_root(args.run_root)
    with state_lock(root):
        state = load_state(root)
        result, action = _inspect_locked(root, state)
    return EXIT_OK, {"schema_version": "gorden.command_result.v1", **result, "next_action": action}


def command_next(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    root = _run_root(args.run_root)
    with state_lock(root):
        state = load_state(root)
        inspection, action = _inspect_locked(root, state)
        path = state_dir(root, create=False) / "next_action.json"
    return EXIT_OK, {
        "schema_version": "gorden.command_result.v1",
        "status": "ok",
        "path": str(path),
        "inspection": inspection,
        "next_action": action,
    }


def _exclusive_copy(source: Path, destination: Path) -> None:
    parent = destination.parent
    parent_info = os.lstat(parent)
    if stat.S_ISLNK(parent_info.st_mode) or not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_uid != os.geteuid():
        raise CoreError("unsafe_copy_directory", "exclusive-copy destination directory is unsafe", details=str(parent))
    source_info = os.lstat(source)
    if stat.S_ISLNK(source_info.st_mode) or not stat.S_ISREG(source_info.st_mode):
        raise CoreError("unsafe_copy_source", "exclusive-copy source must be a regular non-symlink file", details=str(source))
    dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    directory_fd = os.open(parent, dir_flags)
    source_fd: int | None = None
    destination_fd: int | None = None
    created = False
    try:
        opened_parent = os.fstat(directory_fd)
        if (opened_parent.st_dev, opened_parent.st_ino) != (parent_info.st_dev, parent_info.st_ino):
            raise CoreError("copy_directory_changed", "exclusive-copy destination changed during validation")
        source_fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        opened_source = os.fstat(source_fd)
        if (opened_source.st_dev, opened_source.st_ino) != (source_info.st_dev, source_info.st_ino):
            raise CoreError("copy_source_changed", "exclusive-copy source changed during validation")
        destination_fd = os.open(
            destination.name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=directory_fd,
        )
        created = True
        with os.fdopen(source_fd, "rb", closefd=False) as reader, os.fdopen(destination_fd, "wb", closefd=False) as writer:
            shutil.copyfileobj(reader, writer, length=1024 * 1024)
            writer.flush()
            os.fsync(writer.fileno())
        os.fsync(directory_fd)
    except FileExistsError as exc:
        raise CoreError("candidate_collision", "candidate destination already exists", details=str(destination)) from exc
    except Exception:
        if created:
            try:
                os.unlink(destination.name, dir_fd=directory_fd)
            except OSError:
                pass
        raise
    finally:
        if destination_fd is not None:
            os.close(destination_fd)
        if source_fd is not None:
            os.close(source_fd)
        os.close(directory_fd)


def _candidate_destination(root: Path, state: dict[str, Any], digest: str) -> Path:
    original_stem = Path(state["source"]["path"]).stem
    timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    directory = state_dir(root, create=True) / "candidates"
    base = directory / f"{original_stem}__gorden-{timestamp}-{digest[:8]}.pptx"
    if not base.exists():
        return base
    for index in range(1, 1000):
        candidate = directory / f"{original_stem}__gorden-{timestamp}-{digest[:8]}-{index:02d}.pptx"
        if not candidate.exists():
            return candidate
    raise CoreError("candidate_name_exhausted", "could not allocate a unique candidate filename")


def _adapter_output_roots(root: Path, host: str) -> list[Path]:
    managed = state_dir(root, create=True)
    work = ensure_managed_child_dir(managed, "work", host)
    native = ensure_managed_child_dir(managed, "native", host)
    sessions = ensure_managed_child_dir(native, "sessions")
    return [work, sessions]


def _freeze_json_artifact(
    root: Path,
    *,
    category: str,
    value: dict[str, Any],
) -> tuple[Path, str]:
    """Persist validated JSON as a content-addressed controller artifact."""
    payload = json_bytes(value)
    digest = hashlib.sha256(payload).hexdigest()
    managed = state_dir(root, create=True)
    evidence_root = ensure_managed_child_dir(managed, "evidence")
    category_dir = ensure_managed_child_dir(evidence_root, category)
    destination = category_dir / f"{digest}.json"
    if destination.exists() or destination.is_symlink():
        if destination.is_symlink() or not destination.is_file():
            raise CoreError("unsafe_frozen_evidence", "frozen evidence destination is unsafe")
        if sha256_file(destination, max_bytes=16 * 1024 * 1024) != digest:
            raise CoreError("frozen_evidence_collision", "content-addressed evidence path has different bytes")
    else:
        atomic_write_bytes(destination, payload, mode=0o400)
    os.chmod(destination, 0o400, follow_symlinks=False)
    return destination, digest


def _freeze_bound_json_artifact(
    root: Path,
    *,
    category: str,
    path: Path,
    expected_sha256: str,
    max_bytes: int,
) -> tuple[Path, str]:
    before = sha256_file(path, max_bytes=max_bytes)
    if before != expected_sha256:
        raise CoreError("evidence_artifact_changed", "validated evidence changed before freezing")
    value = read_json(path, max_bytes=max_bytes)
    after = sha256_file(path, max_bytes=max_bytes)
    if after != before or not isinstance(value, dict):
        raise CoreError("evidence_artifact_changed", "validated evidence changed before freezing")
    return _freeze_json_artifact(root, category=category, value=value)


def _register_control_path(
    root: Path,
    state: dict[str, Any],
    path: Path,
    *,
    expected_sha256: str | None = None,
) -> Path:
    root = root.resolve(strict=True)
    raw = path.expanduser()
    if raw.is_symlink():
        raise CoreError("unsafe_control_artifact", "control artifact must be a regular non-symlink file")
    resolved = ensure_within(raw.resolve(strict=True), _allowed_roots(state, root), label="control artifact")
    if not resolved.is_file() or resolved.is_symlink():
        raise CoreError("unsafe_control_artifact", "control artifact must be a regular non-symlink file")
    control_hash = sha256_file(resolved, max_bytes=16 * 1024 * 1024)
    if expected_sha256 is not None and control_hash != expected_sha256:
        raise CoreError(
            "control_artifact_changed",
            "control artifact changed after validation",
            details=str(resolved),
        )
    project_root = Path(state["project_root"]).resolve(strict=True) if state.get("project_root") else None
    if resolved == root or root in resolved.parents:
        key = "run:" + resolved.relative_to(root).as_posix()
    elif project_root is not None and (resolved == project_root or project_root in resolved.parents):
        key = "project:" + resolved.relative_to(project_root).as_posix()
    else:
        key = "external:" + str(resolved)
    cached = state.get("file_cache", {}).get(key)
    protected_roles = {"source", "background", "frame", "asset", "layout", "pptx", "ledger"}
    if isinstance(cached, dict) and cached.get("role") in protected_roles:
        raise CoreError(
            "control_path_conflicts_with_input",
            "control artifact path is already tracked as a design/ledger input; use a separate control file",
            details=str(resolved),
        )
    values = [item for item in state.get("control_paths", []) if isinstance(item, str)]
    if str(resolved) not in values:
        values.append(str(resolved))
    state["control_paths"] = values[-1000:]
    hashes = {
        item_path: item_hash for item_path, item_hash in state.get("control_path_hashes", {}).items()
        if isinstance(item_path, str) and isinstance(item_hash, str) and item_path in state["control_paths"]
    }
    hashes[str(resolved)] = control_hash
    state["control_path_hashes"] = hashes
    state.get("file_cache", {}).pop(key, None)
    return resolved


def _prepare_b9_control_paths(
    root: Path,
    state: dict[str, Any],
    path_value: str | None,
    *,
    required_hosts: list[str],
) -> None:
    if not path_value:
        return
    expected_sha = state.get("current_candidate", {}).get("sha256")
    expected_previews = _first_pass_preview_bindings(root, state, required_hosts)
    evidence = _load_b9_evidence(
        path_value,
        roots=_allowed_roots(state, root),
        expected_sha=expected_sha,
        required_hosts=required_hosts,
        expected_previews=expected_previews,
        allowed_references=_cached_visual_reference_bindings(root, state),
        required_source_pages=_candidate_pages(state),
    )
    manifest_sha = next(iter(evidence.values())).get("manifest_sha256") if evidence else None
    _register_control_path(root, state, Path(path_value), expected_sha256=manifest_sha)
    for host in required_hosts:
        # Only schema-validated JSON control artifacts are excluded from design
        # input scanning. Native previews remain integrity-checked evidence and
        # can never nominate arbitrary source/layout files for exclusion.
        _register_control_path(
            root,
            state,
            Path(evidence[host]["comparison_report_path"]),
            expected_sha256=evidence[host].get("comparison_report_sha256"),
        )


def command_apply_patch(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    root = _run_root(args.run_root)
    with state_lock(root):
        state = load_state(root)
        roots = _allowed_roots(state, root)
        patch_raw = Path(args.patch).expanduser()
        if patch_raw.is_symlink():
            raise CoreError("unsafe_patch_path", "patch JSON must not be a symlink")
        patch_path = ensure_within(patch_raw.resolve(strict=True), roots, label="patch")
        patch_sha_before = sha256_file(patch_path, max_bytes=2 * 1024 * 1024)
        patch = read_json(patch_path, max_bytes=2 * 1024 * 1024)
        patch_sha_after = sha256_file(patch_path, max_bytes=2 * 1024 * 1024)
        if patch_sha_after != patch_sha_before:
            raise CoreError("patch_changed_during_validation", "patch JSON changed during validation")
        pre_source_raw = Path(args.source).expanduser() if args.source else Path(state["current_candidate"]["path"])
        if pre_source_raw.is_symlink():
            raise CoreError("unsafe_patch_source", "patch source must not be a symlink")
        pre_source = pre_source_raw.resolve(strict=True)
        current_source = Path(state["current_candidate"]["path"]).resolve(strict=True)
        if pre_source != current_source:
            raise CoreError(
                "historical_patch_source_denied",
                "apply-patch must target the current candidate; historical versions cannot replace a later WPS baseline",
            )
        pre_source_preflight = preflight_pptx(pre_source)
        validate_patch(patch, source_sha256=pre_source_preflight["sha256"], allowed_asset_roots=roots)
        patch_pages = touched_pages(patch)
        if not set(patch_pages).issubset(set(pre_source_preflight["pages"])):
            raise CoreError("patch_page_out_of_range", "patch targets a page outside the source PPTX")
        _register_control_path(root, state, patch_path, expected_sha256=patch_sha_after)
        inspection, action = _inspect_locked(root, state)
        if inspection.get("status") == "changed":
            raise CoreError(
                "patch_inputs_changed",
                "inputs changed after the patch was authored; review next_action and regenerate the patch",
                details={"inspection": inspection, "next_action": action},
            )
        automation = state.setdefault("automation", {"max_fix_rounds": 3, "fix_rounds": 0})
        if int(automation.get("repeat_blocker_count", 0)) >= 3 or automation.get("oscillation_detected") is True:
            raise CoreError("automatic_repair_stopped", "repeated blockers or cross-host oscillation require manual review")
        if int(automation.get("fix_rounds", 0)) >= int(automation.get("max_fix_rounds", 3)):
            raise CoreError("max_fix_rounds_reached", "three successive repair candidates already exist; manual review is required")
        source_raw = Path(args.source).expanduser() if args.source else Path(state["current_candidate"]["path"])
        if source_raw.is_symlink():
            raise CoreError("unsafe_patch_source", "patch source must not be a symlink")
        source = source_raw.resolve(strict=True)
        current_source = Path(state["current_candidate"]["path"]).resolve(strict=True)
        if source != current_source:
            raise CoreError(
                "historical_patch_source_denied",
                "apply-patch must target the current candidate; historical versions cannot replace a later WPS baseline",
            )
        source_preflight = preflight_pptx(source)
        validate_patch(patch, source_sha256=source_preflight["sha256"], allowed_asset_roots=roots)
        host = args.host or patch.get("write_host") or state.get("write_host", "wps")
        if host not in {"wps", "powerpoint"}:
            raise CoreError("invalid_write_host", "host must be wps or powerpoint")
        if patch.get("write_host") and patch["write_host"] != host:
            raise CoreError("patch_host_mismatch", "--host conflicts with ppt_patch.v1.write_host")
        _assert_approved_capabilities(root, state, [host])
        source_hash_before = source_preflight["sha256"]
        source_stat_before = source.stat()
        source_identity_before = (
            source_stat_before.st_dev,
            source_stat_before.st_ino,
            source_stat_before.st_size,
            source_stat_before.st_mtime_ns,
            source_stat_before.st_ctime_ns,
        )
        apply_kwargs: dict[str, Any] = {}
        wps_backend = _host_backend_configs(state)["wps"]
        if host == "wps" and wps_backend.get("backend_id") != WPSCLI_BACKEND_ID:
            apply_kwargs["backend_config"] = wps_backend
            apply_kwargs["action_context"] = {
                "action_id": getattr(args, "wps_action_id", None),
                "allow_registration": getattr(args, "allow_wps_registration", False),
                "safe_window": getattr(args, "wps_safe_window", False),
            }
        result = call_apply_patch(
            host,
            source_pptx=source,
            patch=patch,
            run_root=root,
            **apply_kwargs,
        )
        source_hash_after = sha256_file(source)
        source_stat_after = source.stat()
        source_identity_after = (
            source_stat_after.st_dev,
            source_stat_after.st_ino,
            source_stat_after.st_size,
            source_stat_after.st_mtime_ns,
            source_stat_after.st_ctime_ns,
        )
        if source_hash_after != source_hash_before or source_identity_after != source_identity_before:
            raise CoreError("source_mutated", "host adapter changed source PPTX bytes or metadata; publication stopped")
        try:
            _assert_approved_capabilities(root, state, [host])
        except CoreError as exc:
            _persist_runtime_closure_failure(
                root,
                state,
                exc,
                event_type="patch_host_runtime_invalidated",
            )
            raise
        if result.get("host") != host:
            raise CoreError("adapter_host_mismatch", "adapter result does not identify the requested host")
        if result.get("status") not in {"passed", "applied"}:
            blocker_state = record_validation_blockers(
                state,
                candidate_sha256=source_hash_before,
                host_results={host: result},
            )
            save_state(root, state, event_type="patch_blocker_recorded", event_payload=blocker_state)
            action = build_next_action(state)
            write_next_action(root, action)
            result = {**result, "blocker_state": blocker_state, "next_action": action}
            return EXIT_BLOCKED, result
        _assert_native_operation_binding(
            host,
            result,
            approved=(state.get("approved_host_capabilities") or {}).get(host),
        )
        claimed_source_sha = result.get("source_sha256_before") or result.get("candidate_sha256")
        if claimed_source_sha != source_hash_before:
            raise CoreError("adapter_source_hash_mismatch", "adapter result is not bound to the patch source SHA-256")
        raw_path_value = result.get("candidate_path") or result.get("output_path")
        if not raw_path_value:
            raise CoreError("adapter_candidate_missing", "adapter passed without returning candidate_path")
        raw_path = Path(raw_path_value).expanduser()
        if raw_path.is_symlink():
            raise CoreError("unsafe_adapter_output", "adapter output must not be a symlink")
        raw_candidate = ensure_within(
            raw_path.resolve(strict=True),
            _adapter_output_roots(root, host),
            label="adapter candidate",
        )
        if not raw_candidate.is_file() or raw_candidate.is_symlink():
            raise CoreError("unsafe_adapter_output", "adapter output must be a regular non-symlink file")
        if raw_candidate == source:
            raise CoreError("adapter_returned_source", "adapter candidate must not be the source file")
        candidate_preflight = preflight_pptx(raw_candidate)
        claimed_output_sha = result.get("output_sha256") or result.get("candidate_sha256") or result.get("pptx_sha256")
        if claimed_output_sha != candidate_preflight["sha256"]:
            raise CoreError("adapter_output_hash_mismatch", "adapter output hash claim does not match the produced PPTX")
        applied_count = result.get("applied_operations", result.get("operations_applied"))
        if isinstance(applied_count, bool) or not isinstance(applied_count, int) or applied_count != len(patch["operations"]):
            raise CoreError("adapter_operation_count_mismatch", "adapter did not confirm every requested patch operation")
        prior_hashes = {
            item.get("sha256") for item in state.get("version_chain", [])
            if isinstance(item, dict) and item.get("sha256")
        }
        if candidate_preflight["sha256"] == source_hash_before:
            raise CoreError("patch_had_no_effect", "adapter output is byte-identical to its source")
        if candidate_preflight["sha256"] in prior_hashes:
            automation["oscillation_detected"] = True
            automation["last_signature"] = candidate_preflight["sha256"]
            save_state(root, state, event_type="repair_oscillation_blocked", event_payload={"candidate_sha256": candidate_preflight["sha256"]})
            raise CoreError("repair_oscillation", "candidate hash repeats an earlier version; automatic repair stopped")
        # A host update or functional-fixture revocation after adapter return
        # must not publish a candidate under the earlier approval.
        try:
            _assert_approved_capabilities(root, state, [host])
        except CoreError as exc:
            _persist_runtime_closure_failure(
                root,
                state,
                exc,
                event_type="patch_host_runtime_invalidated",
            )
            raise
        destination = _candidate_destination(root, state, candidate_preflight["sha256"])
        _exclusive_copy(raw_candidate, destination)
        published = preflight_pptx(destination)
        if published["sha256"] != candidate_preflight["sha256"]:
            raise CoreError("candidate_copy_hash_mismatch", "published candidate hash does not match adapter output")
        pages = patch_pages
        version = len(state.get("version_chain", []))
        candidate = candidate_version_record(destination, published, source_sha256=source_hash_before, host=host, pages=pages, version=version)
        immutable_snapshot = capture_immutable_version(
            root,
            destination,
            expected_sha256=published["sha256"],
        )
        state["version_chain"].append({
            **{
                key: candidate[key]
                for key in (
                    "version", "kind", "sha256", "source_sha256",
                    "write_host", "pages", "touched_pages", "created_at",
                )
            },
            "path": str(immutable_snapshot),
            "candidate_path": candidate["path"],
        })
        automation["fix_rounds"] = int(automation.get("fix_rounds", 0)) + 1
        automation["last_signature"] = published["sha256"]
        automation["oscillation_detected"] = False
        invalidate_for_patch(state, pages, candidate)
        _commit_pending_legacy_revocation(root, state)
        project_root = Path(state["project_root"]).resolve(strict=True) if state.get("project_root") else None
        ledger_dir = Path(state["ledger_dir"]).resolve(strict=True) if state.get("ledger_dir") else None
        state["file_cache"] = scan_inputs(
            run_root=root, project_root=project_root, ledger_dir=ledger_dir,
            previous=state.get("file_cache", {}), current_candidate=destination,
            excluded_paths=[Path(item) for item in state.get("control_paths", []) if isinstance(item, str)],
            excluded_path_hashes=state.get("control_path_hashes", {}),
        )
        save_state(root, state, event_type="patch_applied", event_payload={"host": host, "candidate_sha256": published["sha256"], "pages": pages})
        action = build_next_action(state)
        write_next_action(root, action)
        work_root = ensure_managed_child_dir(state_dir(root, create=True), "work", host)
        if raw_candidate == work_root or work_root in raw_candidate.parents:
            raw_candidate.unlink(missing_ok=True)
    return EXIT_OK, {
        "schema_version": "gorden.command_result.v1", "status": "passed", "host": host,
        "candidate_path": str(destination), "candidate_sha256": published["sha256"], "version": version,
        "next_action": action,
    }


def _load_b9_evidence(
    path_value: str | None,
    *,
    roots: list[Path],
    expected_sha: str,
    required_hosts: list[str],
    expected_previews: dict[str, dict[str, str]] | None = None,
    allowed_references: dict[str, dict[str, Any]] | None = None,
    required_source_pages: list[int] | None = None,
) -> dict[str, dict[str, Any]]:
    if not path_value:
        return {}
    path_raw = Path(path_value).expanduser()
    if path_raw.is_symlink():
        raise CoreError("unsafe_b9_manifest", "B9 manifest must not be a symlink")
    path = ensure_within(path_raw.resolve(strict=True), roots, label="B9 evidence")
    manifest_sha_before = sha256_file(path, max_bytes=4 * 1024 * 1024)
    value = read_json(path, max_bytes=4 * 1024 * 1024)
    manifest_sha_after = sha256_file(path, max_bytes=4 * 1024 * 1024)
    if manifest_sha_after != manifest_sha_before:
        raise CoreError("b9_manifest_changed", "B9 manifest changed during validation")
    if not isinstance(value, dict) or value.get("schema_version") != "gorden.dual_host_b9.v1":
        raise CoreError("invalid_b9_evidence", "B9 evidence must use gorden.dual_host_b9.v1")
    if value.get("candidate_sha256") != expected_sha:
        raise CoreError("b9_evidence_hash_mismatch", "B9 manifest is not bound to the current candidate SHA-256")
    host_values = value.get("hosts")
    if not isinstance(host_values, dict):
        raise CoreError("invalid_b9_evidence", "B9 manifest must contain a hosts object")
    normalized: dict[str, dict[str, Any]] = {}
    if not isinstance(allowed_references, dict) or not allowed_references:
        raise CoreError("b9_reference_cache_missing", "no pre-existing visual source artifacts are available for B9")
    preview_hashes = {
        item.get("sha256")
        for item in (expected_previews or {}).values()
        if isinstance(item, dict) and isinstance(item.get("sha256"), str)
    }
    for host in required_hosts:
        evidence = host_values.get(host)
        if not isinstance(evidence, dict):
            raise CoreError("host_b9_evidence_missing", f"independent B9 evidence is missing for {host}")
        if evidence.get("host") != host or evidence.get("status") != "passed":
            raise CoreError("invalid_host_b9_evidence", f"{host} B9 evidence is not an independent passed record")
        if evidence.get("candidate_sha256") != expected_sha:
            raise CoreError("b9_evidence_hash_mismatch", f"{host} B9 evidence is bound to a different candidate")
        preview_value = evidence.get("preview_path")
        preview_sha = evidence.get("preview_sha256")
        if not isinstance(preview_value, str) or not isinstance(preview_sha, str):
            raise CoreError("invalid_host_b9_evidence", f"{host} B9 evidence must bind a native preview path and SHA-256")
        preview_raw = Path(preview_value).expanduser()
        if preview_raw.is_symlink():
            raise CoreError("unsafe_b9_preview", f"{host} B9 preview must not be a symlink")
        preview = ensure_within(preview_raw.resolve(strict=True), roots, label=f"{host} B9 preview")
        if not preview.is_file() or preview.suffix.lower() not in {".png", ".jpg", ".jpeg", ".pdf"}:
            raise CoreError("invalid_b9_preview", f"{host} B9 preview must be a regular PNG/JPEG/PDF")
        if sha256_file(preview, max_bytes=1024 * 1024 * 1024) != preview_sha:
            raise CoreError("b9_preview_hash_mismatch", f"{host} B9 preview hash does not match the manifest")
        if expected_previews is not None:
            expected_preview = expected_previews.get(host)
            if not isinstance(expected_preview, dict):
                raise CoreError("first_pass_preview_missing", f"{host} has no controller-recorded first-pass preview")
            if str(preview) != expected_preview.get("path") or preview_sha != expected_preview.get("sha256"):
                raise CoreError(
                    "b9_preview_not_controller_bound",
                    f"{host} B9 evidence must use the exact preview recorded by the first native pass",
                )
        report_value = evidence.get("comparison_report_path")
        report_sha = evidence.get("comparison_report_sha256")
        if not isinstance(report_value, str) or not isinstance(report_sha, str):
            raise CoreError("invalid_host_b9_evidence", f"{host} B9 evidence must bind a comparison report")
        report_raw = Path(report_value).expanduser()
        if report_raw.is_symlink():
            raise CoreError("unsafe_b9_report", f"{host} B9 report must not be a symlink")
        report = ensure_within(report_raw.resolve(strict=True), roots, label=f"{host} B9 report")
        if not report.is_file() or report.suffix.lower() != ".json":
            raise CoreError("invalid_b9_report", f"{host} B9 report must be a regular JSON file")
        report_sha_before = sha256_file(report, max_bytes=16 * 1024 * 1024)
        if report_sha_before != report_sha:
            raise CoreError("b9_report_hash_mismatch", f"{host} B9 report hash does not match the manifest")
        report_json = read_json(report, max_bytes=16 * 1024 * 1024)
        report_sha_after = sha256_file(report, max_bytes=16 * 1024 * 1024)
        if report_sha_after != report_sha_before:
            raise CoreError("b9_report_changed", f"{host} B9 report changed during validation")
        if (
            not isinstance(report_json, dict)
            or report_json.get("schema_version") != "gorden.host_b9_report.v1"
            or report_json.get("status") != "passed"
        ):
            raise CoreError("invalid_b9_report", f"{host} B9 comparison report is not passed")
        if report_json.get("host") != host or report_json.get("candidate_sha256") != expected_sha:
            raise CoreError("invalid_b9_report", f"{host} B9 report host or candidate binding is invalid")
        if report_json.get("preview_sha256") != preview_sha:
            raise CoreError("invalid_b9_report", f"{host} B9 report is bound to a different preview")
        reviewer = evidence.get("reviewer")
        if not isinstance(reviewer, dict) or reviewer.get("kind") not in {"gpt_visual", "human_visual", "gorden_visual_qa"}:
            raise CoreError("invalid_b9_reviewer", f"{host} B9 evidence lacks a recognized visual reviewer")
        if not isinstance(reviewer.get("id"), str) or not reviewer["id"].strip():
            raise CoreError("invalid_b9_reviewer", f"{host} B9 reviewer id is required")
        checks = evidence.get("checks")
        required_checks = {"source_to_preview", "text", "crop", "layout"}
        if not isinstance(checks, dict) or any(checks.get(key) != "passed" for key in required_checks):
            raise CoreError("incomplete_b9_checks", f"{host} B9 evidence is missing required passed checks")
        report_checks = report_json.get("checks")
        if (
            not isinstance(report_checks, dict)
            or any(report_checks.get(key) != "passed" for key in required_checks)
            or any(report_checks.get(key) != checks.get(key) for key in required_checks)
        ):
            raise CoreError("incomplete_b9_report_checks", f"{host} B9 report checks must all pass and match the manifest")
        raw_references = report_json.get("reference_artifacts")
        if not isinstance(raw_references, list) or not raw_references:
            raise CoreError("b9_reference_missing", f"{host} B9 report must bind at least one visual reference artifact")
        references: list[dict[str, str]] = []
        source_pages: set[int] = set()
        for index, item in enumerate(raw_references):
            if not isinstance(item, dict) or set(item) != {"path", "sha256"}:
                raise CoreError("invalid_b9_reference", f"{host} B9 reference[{index}] is invalid")
            raw_reference = Path(str(item.get("path", ""))).expanduser()
            if raw_reference.is_symlink():
                raise CoreError("unsafe_b9_reference", f"{host} B9 reference[{index}] must not be a symlink")
            reference = ensure_within(raw_reference.resolve(strict=True), roots, label=f"{host} B9 reference[{index}]")
            if (
                not reference.is_file()
                or reference.is_symlink()
                or reference.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".pdf"}
                or reference == preview
            ):
                raise CoreError("invalid_b9_reference", f"{host} B9 reference[{index}] must be a distinct visual artifact")
            reference_sha = sha256_file(reference, max_bytes=1024 * 1024 * 1024)
            if item.get("sha256") != reference_sha:
                raise CoreError("b9_reference_hash_mismatch", f"{host} B9 reference[{index}] hash is incorrect")
            if reference_sha in preview_hashes:
                raise CoreError("b9_reference_is_preview", f"{host} B9 reference[{index}] duplicates a native preview")
            cached_reference = allowed_references.get(str(reference))
            if not isinstance(cached_reference, dict) or cached_reference.get("sha256") != reference_sha:
                raise CoreError(
                    "b9_reference_not_cached_source",
                    f"{host} B9 reference[{index}] was not a pre-existing cached visual source",
                )
            if cached_reference.get("role") == "source" and isinstance(cached_reference.get("page"), int):
                source_pages.add(cached_reference["page"])
            references.append({"path": str(reference), "sha256": reference_sha})
        expected_source_pages = set(required_source_pages or [])
        if source_pages != expected_source_pages:
            raise CoreError(
                "b9_source_page_coverage",
                f"{host} B9 references must include one pre-existing source page for every candidate page",
                details={"expected": sorted(expected_source_pages), "actual": sorted(source_pages)},
            )
        normalized[host] = {
            **evidence,
            "preview_path": str(preview),
            "comparison_report_path": str(report),
            "reference_artifacts": references,
            "manifest_path": str(path),
            "manifest_sha256": manifest_sha_after,
        }
    reference_sets = {
        host: {item["sha256"] for item in evidence.get("reference_artifacts", [])}
        for host, evidence in normalized.items()
    }
    if len({tuple(sorted(value)) for value in reference_sets.values()}) > 1:
        raise CoreError(
            "b9_reference_set_mismatch",
            "all host B9 reports must compare against the same visual reference artifact set",
        )
    return normalized


def _blocked_host_result(host: str, code: str, message: str, *, original: Any = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "schema_version": "gorden.host_result.v1",
        "host": host,
        "status": "blocked",
        "blockers": [{"code": code, "message": message}],
    }
    if original is not None:
        result["original_status"] = original.get("status") if isinstance(original, dict) else None
    return result


def _strict_host_validation_result(
    host: str,
    result: Any,
    *,
    expected_sha: str,
    roots: list[Path],
    evidence: dict[str, Any] | None,
    expected_pages: list[int] | None,
    expected_binding: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(result, dict):
        return _blocked_host_result(host, "host_result_not_object", "host validation did not return a JSON object")
    if result.get("host") != host:
        return _blocked_host_result(host, "host_identity_mismatch", "host result identifies a different host", original=result)
    if result.get("status") != "passed":
        return result
    try:
        _assert_native_operation_binding(
            host,
            result,
            approved=expected_binding,
            require_snapshot_binding=True,
        )
    except CoreError as exc:
        return _blocked_host_result(host, exc.code, exc.message, original=result)
    claimed_sha = result.get("pptx_sha256") or result.get("candidate_sha256")
    if claimed_sha != expected_sha:
        return _blocked_host_result(host, "host_hash_mismatch", "passed host result must declare the exact candidate SHA-256", original=result)
    if not evidence:
        return _blocked_host_result(host, "host_b9_evidence_missing", "passed host result requires independent host-specific B9 evidence", original=result)
    capability = result.get("capability_fingerprint")
    try:
        require_sha256(capability, field=f"{host}.capability_fingerprint")
    except CoreError:
        return _blocked_host_result(host, "host_capability_missing", "passed host result lacks a capability fingerprint", original=result)
    if not isinstance(result.get("host_version"), str) or not result["host_version"].strip():
        return _blocked_host_result(host, "host_version_missing", "passed host result lacks an Office version", original=result)
    expected_binding = expected_binding or {}
    expected_capability = expected_binding.get("capability_fingerprint")
    expected_host_version = expected_binding.get("host_version")
    if capability != expected_capability:
        return _blocked_host_result(host, "host_capability_unapproved", "host result differs from the approved capability fingerprint", original=result)
    if expected_host_version and result.get("host_version") != expected_host_version:
        return _blocked_host_result(host, "host_version_unapproved", "host result differs from the approved Office version", original=result)
    unsupported = result.get("unsupported_critical") or result.get("critical_unsupported") or []
    if unsupported:
        return _blocked_host_result(host, "critical_native_unsupported", "host reported critical unsupported native properties", original=result)
    snapshot = result.get("snapshot")
    try:
        validate_native_snapshot(
            snapshot,
            host=host,
            expected_sha256=expected_sha,
            expected_pages=expected_pages,
        )
    except CoreError as exc:
        return _blocked_host_result(host, exc.code, exc.message, original=result)
    if snapshot.get("host_version") != result.get("host_version"):
        return _blocked_host_result(host, "host_version_mismatch", "host result and native snapshot report different versions", original=result)
    if snapshot.get("capability_fingerprint") != result.get("capability_fingerprint"):
        return _blocked_host_result(host, "host_capability_mismatch", "host result and native snapshot report different capabilities", original=result)
    preview_value = result.get("preview_path")
    if not isinstance(preview_value, str):
        return _blocked_host_result(host, "host_preview_missing", "passed host result lacks a preview artifact", original=result)
    preview_raw = Path(preview_value).expanduser()
    if preview_raw.is_symlink():
        return _blocked_host_result(host, "unsafe_host_preview", "host preview must not be a symlink", original=result)
    try:
        preview = ensure_within(preview_raw.resolve(strict=True), roots, label=f"{host} preview")
    except (CoreError, OSError) as exc:
        return _blocked_host_result(host, "unsafe_host_preview", str(exc), original=result)
    if not preview.is_file() or preview.is_symlink() or preview.suffix.lower() not in {".png", ".jpg", ".jpeg", ".pdf"}:
        return _blocked_host_result(host, "invalid_host_preview", "host preview must be a regular PNG/JPEG/PDF", original=result)
    preview_sha = sha256_file(preview, max_bytes=1024 * 1024 * 1024)
    if result.get("preview_sha256") != preview_sha:
        return _blocked_host_result(host, "host_preview_hash_mismatch", "host preview hash claim is incorrect", original=result)
    if evidence.get("preview_sha256") != preview_sha:
        return _blocked_host_result(host, "b9_preview_version_mismatch", "B9 evidence was produced from a different host preview", original=result)
    normalized = dict(result)
    normalized["pptx_sha256"] = expected_sha
    normalized["preview_path"] = str(preview)
    normalized["preview_sha256"] = preview_sha
    normalized["b9_evidence"] = evidence
    return normalized


def _write_native_details(path: Path, result: dict[str, Any]) -> Path | None:
    snapshot = result.get("snapshot")
    if not isinstance(snapshot, dict):
        return None
    records: list[dict[str, Any]] = []
    for slide in snapshot.get("slides") or []:
        if not isinstance(slide, dict):
            continue
        records.append({
            "record_type": "slide",
            "page": slide.get("page"),
            "width_emu": slide.get("width_emu"),
            "height_emu": slide.get("height_emu"),
            "shape_count": len(slide.get("shapes") or []),
        })
        for shape in slide.get("shapes") or []:
            if isinstance(shape, dict):
                records.append({"record_type": "shape", "page": slide.get("page"), "shape": shape})
    payload = b"".join(
        (json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        for item in records
    )
    if len(payload) > 64 * 1024 * 1024:
        raise CoreError("native_details_too_large", "native object details exceed 64 MiB")
    atomic_write_bytes(path, payload)
    return path


def _evidence_artifacts(
    *,
    summary: Path,
    details: Path | None,
    result: dict[str, Any],
) -> dict[str, Any]:
    artifacts: dict[str, Any] = {
        "summary": {"path": str(summary), "sha256": sha256_file(summary, max_bytes=8 * 1024 * 1024)},
    }
    if details is not None:
        artifacts["details"] = {"path": str(details), "sha256": sha256_file(details, max_bytes=64 * 1024 * 1024)}
    preview_path = result.get("preview_path")
    preview_sha = result.get("preview_sha256")
    if isinstance(preview_path, str) and isinstance(preview_sha, str):
        artifacts["preview"] = {"path": preview_path, "sha256": preview_sha}
    evidence = result.get("b9_evidence")
    if isinstance(evidence, dict):
        for source_key, target_key in (
            ("manifest_path", "b9_manifest"),
            ("comparison_report_path", "b9_report"),
        ):
            item_path = evidence.get(source_key)
            item_sha = evidence.get("manifest_sha256" if source_key == "manifest_path" else "comparison_report_sha256")
            if isinstance(item_path, str) and isinstance(item_sha, str):
                artifacts[target_key] = {"path": item_path, "sha256": item_sha}
        references = evidence.get("reference_artifacts")
        if isinstance(references, list):
            artifacts["b9_references"] = [
                {"path": item.get("path"), "sha256": item.get("sha256")}
                for item in references
                if isinstance(item, dict)
            ]
    return artifacts


def _validate_locked(root: Path, state: dict[str, Any], hosts: list[str], b9_path: str | None) -> tuple[int, dict[str, Any]]:
    if b9_path and set(hosts) != {"wps", "powerpoint"}:
        raise CoreError("dual_host_b9_required", "B9-bearing validation must validate WPS and PowerPoint together")
    _assert_approved_capabilities(root, state, hosts)
    candidate = Path(state["current_candidate"]["path"]).resolve(strict=True)
    candidate_preflight = preflight_pptx(candidate)
    expected_sha = state["current_candidate"]["sha256"]
    if candidate_preflight["sha256"] != expected_sha:
        raise CoreError("candidate_hash_changed", "current candidate changed; run inspect before validation")
    roots = _allowed_roots(state, root)
    expected_previews = _first_pass_preview_bindings(root, state, hosts) if b9_path else None
    evidence_by_host = _load_b9_evidence(
        b9_path,
        roots=roots,
        expected_sha=expected_sha,
        required_hosts=hosts,
        expected_previews=expected_previews,
        allowed_references=_cached_visual_reference_bindings(root, state),
        required_source_pages=_candidate_pages(state),
    )
    if evidence_by_host:
        first_evidence = next(iter(evidence_by_host.values()))
        frozen_manifest, frozen_manifest_sha = _freeze_bound_json_artifact(
            root,
            category="b9",
            path=Path(first_evidence["manifest_path"]),
            expected_sha256=first_evidence["manifest_sha256"],
            max_bytes=4 * 1024 * 1024,
        )
        for host, host_evidence in evidence_by_host.items():
            frozen_report, frozen_report_sha = _freeze_bound_json_artifact(
                root,
                category="b9",
                path=Path(host_evidence["comparison_report_path"]),
                expected_sha256=host_evidence["comparison_report_sha256"],
                max_bytes=16 * 1024 * 1024,
            )
            host_evidence["manifest_path"] = str(frozen_manifest)
            host_evidence["manifest_sha256"] = frozen_manifest_sha
            host_evidence["comparison_report_path"] = str(frozen_report)
            host_evidence["comparison_report_sha256"] = frozen_report_sha
    results: dict[str, Any] = {}
    overall = EXIT_OK
    pages = _candidate_pages(state)
    managed = state_dir(root, create=True)
    native_root = ensure_managed_child_dir(managed, "native")
    work_root = ensure_managed_child_dir(managed, "work")
    for host in hosts:
        if host not in {"wps", "powerpoint"}:
            raise CoreError("unknown_host", f"unknown host: {host}")
        native_dir = ensure_managed_child_dir(native_root, host)
        work_dir = ensure_managed_child_dir(work_root, host)
        fd, temp_name = tempfile.mkstemp(prefix=f"validate-{expected_sha[:8]}-", suffix=".pptx", dir=str(work_dir))
        os.close(fd)
        validation_copy = Path(temp_name)
        validation_copy.unlink()
        candidate_stat_before_copy = candidate.stat()
        candidate_identity_before_copy = (
            candidate_stat_before_copy.st_dev,
            candidate_stat_before_copy.st_ino,
            candidate_stat_before_copy.st_size,
            candidate_stat_before_copy.st_mtime_ns,
            candidate_stat_before_copy.st_ctime_ns,
        )
        _exclusive_copy(candidate, validation_copy)
        try:
            validation_preflight = preflight_pptx(validation_copy)
            candidate_preflight_after_copy = preflight_pptx(candidate)
            candidate_stat_after_copy = candidate.stat()
            candidate_identity_after_copy = (
                candidate_stat_after_copy.st_dev,
                candidate_stat_after_copy.st_ino,
                candidate_stat_after_copy.st_size,
                candidate_stat_after_copy.st_mtime_ns,
                candidate_stat_after_copy.st_ctime_ns,
            )
            if (
                validation_preflight["sha256"] != expected_sha
                or candidate_preflight_after_copy["sha256"] != expected_sha
                or candidate_identity_after_copy != candidate_identity_before_copy
            ):
                raise CoreError(
                    "candidate_changed_before_validation",
                    "candidate or validation copy changed before the native host could be started",
                )
            validate_kwargs: dict[str, Any] = {}
            wps_backend = _host_backend_configs(state)["wps"]
            if host == "wps" and wps_backend.get("backend_id") != WPSCLI_BACKEND_ID:
                validate_kwargs["backend_config"] = wps_backend
                validate_kwargs["action_context"] = {
                    "action_id": getattr(args, "wps_action_id", None),
                    "allow_registration": getattr(args, "allow_wps_registration", False),
                    "safe_window": getattr(args, "wps_safe_window", False),
                }
            result = call_validate(
                host,
                pptx_path=validation_copy,
                run_root=root,
                b9_evidence=evidence_by_host.get(host),
                pages=pages,
                **validate_kwargs,
            )
            copy_hash_after = sha256_file(validation_copy)
            candidate_hash_after = sha256_file(candidate)
            if candidate_hash_after != expected_sha:
                raise CoreError("candidate_mutated_during_validation", "validation modified the real candidate")
            if copy_hash_after != expected_sha:
                result = {
                    "schema_version": "gorden.host_result.v1", "host": host, "status": "blocked",
                    "blockers": [{"code": "validation_copy_modified", "message": "host implicitly saved or changed the validation copy"}],
                }
            try:
                _assert_approved_capabilities(root, state, [host])
            except CoreError as exc:
                _persist_runtime_closure_failure(
                    root,
                    state,
                    exc,
                    event_type="validation_host_runtime_invalidated",
                )
                raise
            result = _strict_host_validation_result(
                host,
                result,
                expected_sha=expected_sha,
                roots=roots,
                evidence=evidence_by_host.get(host),
                expected_pages=pages,
                expected_binding=(state.get("approved_host_capabilities", {}).get(host) or {}),
            )
            if (
                result.get("status") != "passed"
                and isinstance(result.get("snapshot"), dict)
                and isinstance(result.get("preview_path"), str)
            ):
                try:
                    _assert_native_operation_binding(
                        host,
                        result,
                        approved=(state.get("approved_host_capabilities") or {}).get(host),
                        require_snapshot_binding=True,
                    )
                except CoreError as exc:
                    result = _blocked_host_result(host, exc.code, exc.message, original=result)
            result["validated_candidate_sha256"] = expected_sha
            results[host] = result
            timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f")
            result_path = native_dir / f"{timestamp}-{expected_sha[:8]}.json"
            summary_path = native_dir / "summary.json"
            details_path = native_dir / f"{timestamp}-{expected_sha[:8]}-details.jsonl"
            atomic_write_json(result_path, result)
            atomic_write_json(summary_path, result)
            written_details = _write_native_details(details_path, result)
            set_host_validation(state, host, result, candidate_sha256=expected_sha)
            state["hosts"][host]["evidence_artifacts"] = _evidence_artifacts(
                summary=summary_path,
                details=written_details,
                result=result,
            )
            if result.get("status") != "passed":
                overall = EXIT_BLOCKED
        finally:
            # Work copies are disposable and never contain the sole output.
            if validation_copy.exists():
                validation_copy.unlink()
    comparison: dict[str, Any] = {
        "schema_version": "gorden.cross_host_compare.v1",
        "status": "pending",
        "candidate_sha256": expected_sha,
        "mismatches": [],
        "mismatch_count": None,
    }
    both_recorded = all(
        state.get("hosts", {}).get(name, {}).get("status") == "passed"
        and state.get("hosts", {}).get(name, {}).get("candidate_sha256") == expected_sha
        for name in ("wps", "powerpoint")
    )
    if both_recorded:
        try:
            summaries = {
                name: read_json(ensure_managed_child_dir(native_root, name) / "summary.json", max_bytes=8 * 1024 * 1024)
                for name in ("wps", "powerpoint")
            }
            comparison = compare_native_snapshots(
                summaries["wps"].get("snapshot"),
                summaries["powerpoint"].get("snapshot"),
                expected_sha256=expected_sha,
                expected_pages=pages,
            )
        except (CoreError, OSError) as exc:
            comparison = {
                "schema_version": "gorden.cross_host_compare.v1",
                "status": "blocked",
                "candidate_sha256": expected_sha,
                "mismatches": [{"field": "snapshot_contract", "message": str(exc)}],
                "mismatch_count": 1,
            }
    comparison_dir = ensure_managed_child_dir(native_root, "cross_host")
    comparison_path = comparison_dir / "summary.json"
    atomic_write_json(comparison_path, comparison)
    dual_pass = finalize_dual_host_validation(state, comparison, candidate_sha256=expected_sha)
    state["cross_host"]["evidence_artifacts"] = {
        "summary": {
            "path": str(comparison_path),
            "sha256": sha256_file(comparison_path, max_bytes=8 * 1024 * 1024),
        }
    }
    if not dual_pass:
        overall = EXIT_BLOCKED
        blocker_state = record_validation_blockers(
            state,
            candidate_sha256=expected_sha,
            host_results={
                name: results.get(name) or read_json(ensure_managed_child_dir(native_root, name) / "summary.json")
                for name in ("wps", "powerpoint")
                if (ensure_managed_child_dir(native_root, name) / "summary.json").exists()
            },
            comparison=comparison,
        )
    else:
        blocker_state = {"repeat_count": 0, "repeated_blocker_stop": False, "oscillation_detected": False}
        try:
            # Host execution can take minutes. Re-hash every bound artifact,
            # including the original page references, immediately before the
            # ready flag is persisted so a mid-run source edit cannot create a
            # transient false pass.
            _assert_approved_capabilities(root, state, ["wps", "powerpoint"])
            _verify_ready_artifacts(root, state, digest=expected_sha)
            _assert_approved_capabilities(root, state, ["wps", "powerpoint"])
        except (CoreError, OSError) as exc:
            code = getattr(exc, "code", "evidence_artifact_changed")
            _invalidate_evidence_closure(state, code=code)
            overall = EXIT_BLOCKED
            dual_pass = False
            blocker_state = {
                "repeat_count": 1,
                "repeated_blocker_stop": False,
                "oscillation_detected": False,
                "closure_error": {"code": code, "message": str(exc)},
            }
    _commit_pending_legacy_revocation(root, state)
    save_state(root, state, event_type="dual_host_validation", event_payload={
        "candidate_sha256": expected_sha,
        "hosts": {key: value.get("status") for key, value in results.items()},
        "cross_host": comparison.get("status"),
    })
    action = build_next_action(state)
    write_next_action(root, action)
    return overall, {
        "schema_version": "gorden.command_result.v1",
        "status": "passed" if overall == EXIT_OK else "blocked",
        "candidate_sha256": expected_sha,
        "hosts": results,
        "cross_host": comparison,
        "blocker_state": blocker_state,
        "ready_for_user_acceptance": state["ready_for_user_acceptance"],
        "allowed_for_final_merge": False,
        "next_action": action,
    }


def command_validate(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    root = _run_root(args.run_root)
    hosts = [item.strip().lower() for item in args.hosts.split(",") if item.strip()]
    if not hosts:
        raise CoreError("hosts_required", "--hosts must name at least one host")
    if len(hosts) != 2 or set(hosts) != {"wps", "powerpoint"}:
        raise CoreError("dual_validation_hosts_required", "--hosts must contain exactly wps,powerpoint")
    with state_lock(root):
        state = load_state(root)
        _prepare_b9_control_paths(root, state, args.b9_evidence, required_hosts=hosts)
        inspection, action = _inspect_locked(root, state)
        if inspection.get("status") == "changed":
            return EXIT_BLOCKED, {
                "schema_version": "gorden.command_result.v1",
                "status": "blocked",
                "blockers": [{"code": "inputs_changed", "message": "inputs changed; review next_action before native validation"}],
                "inspection": inspection,
                "next_action": action,
            }
        if args.pptx:
            requested_raw = Path(args.pptx).expanduser()
            if requested_raw.is_symlink():
                raise CoreError("unsafe_validation_candidate", "--pptx must not be a symlink")
            requested = requested_raw.resolve(strict=True)
            if requested != Path(state["current_candidate"]["path"]).resolve(strict=True):
                raise CoreError("validation_candidate_mismatch", "--pptx must be the current candidate recorded in state")
        return _validate_locked(root, state, hosts, args.b9_evidence)


def _verify_artifact(
    item: Any,
    *,
    roots: list[Path],
    label: str,
    max_bytes: int,
) -> Path:
    if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("sha256"), str):
        raise CoreError("acceptance_artifact_missing", f"{label} artifact binding is missing")
    raw = Path(item["path"]).expanduser()
    if raw.is_symlink():
        raise CoreError("acceptance_artifact_unsafe", f"{label} artifact must not be a symlink")
    path = ensure_within(raw.resolve(strict=True), roots, label=label)
    if not path.is_file() or path.is_symlink():
        raise CoreError("acceptance_artifact_missing", f"{label} artifact is not a regular file")
    if sha256_file(path, max_bytes=max_bytes) != item["sha256"]:
        raise CoreError("acceptance_artifact_hash_mismatch", f"{label} artifact changed after validation")
    return path


def _verify_current_candidate_closure(
    root: Path,
    state: dict[str, Any],
    *,
    digest: str,
) -> tuple[int, int, int, int, int]:
    raw = Path(state.get("current_candidate", {}).get("path", "")).expanduser()
    if raw.is_symlink():
        raise CoreError("candidate_changed_during_closure", "current candidate became a symlink")
    candidate = raw.resolve(strict=True)
    preflight = preflight_pptx(candidate)
    if preflight.get("sha256") != digest:
        raise CoreError("candidate_changed_during_closure", "current candidate bytes changed during evidence closure")
    info = os.lstat(candidate)
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise CoreError("candidate_changed_during_closure", "current candidate is no longer a regular file")
    identity = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    project_root = Path(state["project_root"]).resolve(strict=True) if state.get("project_root") else None
    root_resolved = root.resolve(strict=True)
    if candidate == root_resolved or root_resolved in candidate.parents:
        key = "run:" + candidate.relative_to(root_resolved).as_posix()
    elif project_root is not None and (candidate == project_root or project_root in candidate.parents):
        key = "project:" + candidate.relative_to(project_root).as_posix()
    else:
        key = "external:" + str(candidate)
    cached = state.get("file_cache", {}).get(key)
    if not isinstance(cached, dict) or (
        cached.get("sha256") != digest
        or cached.get("device") != info.st_dev
        or cached.get("inode") != info.st_ino
        or cached.get("size") != info.st_size
        or cached.get("mtime_ns") != info.st_mtime_ns
        or cached.get("ctime_ns") != info.st_ctime_ns
    ):
        raise CoreError(
            "candidate_metadata_changed_during_closure",
            "current candidate bytes or metadata no longer match the inspected baseline",
        )
    return identity


def _first_pass_preview_bindings(
    root: Path,
    state: dict[str, Any],
    hosts: list[str],
) -> dict[str, dict[str, str]]:
    """Return previews produced by a prior native-only pass.

    A caller-supplied image/PDF is never accepted as host render evidence. The
    prior pass must have produced a valid full-deck native snapshot and been
    blocked only because independent B9 evidence was not yet supplied.
    """

    digest = state.get("current_candidate", {}).get("sha256")
    roots = _allowed_roots(state, root)
    expected_pages = _candidate_pages(state)
    bindings: dict[str, dict[str, str]] = {}
    for host in hosts:
        host_state = state.get("hosts", {}).get(host, {})
        if host_state.get("candidate_sha256") != digest:
            raise CoreError("first_pass_preview_missing", f"{host} first-pass evidence is stale or missing")
        artifacts = host_state.get("evidence_artifacts")
        if not isinstance(artifacts, dict):
            raise CoreError("first_pass_preview_missing", f"{host} first-pass evidence artifacts are missing")
        summary_path = _verify_artifact(
            artifacts.get("summary"), roots=roots, label=f"{host} first-pass summary", max_bytes=8 * 1024 * 1024,
        )
        preview_path = _verify_artifact(
            artifacts.get("preview"), roots=roots, label=f"{host} first-pass preview", max_bytes=1024 * 1024 * 1024,
        )
        summary = read_json(summary_path, max_bytes=8 * 1024 * 1024)
        if (
            not isinstance(summary, dict)
            or summary.get("host") != host
            or (summary.get("pptx_sha256") or summary.get("candidate_sha256")) != digest
        ):
            raise CoreError("first_pass_summary_invalid", f"{host} first-pass summary has invalid host or candidate binding")
        validate_native_snapshot(
            summary.get("snapshot"),
            host=host,
            expected_sha256=digest,
            expected_pages=expected_pages,
        )
        approved = (state.get("approved_host_capabilities") or {}).get(host) or {}
        try:
            _assert_native_operation_binding(
                host,
                summary,
                approved=approved,
                require_snapshot_binding=True,
            )
        except CoreError as exc:
            raise CoreError(
                "first_pass_runtime_binding_stale",
                f"{host} first-pass snapshot/preview runtime binding is stale or incomplete",
                details={"cause": exc.code},
            ) from exc
        if summary.get("status") != "blocked":
            raise CoreError("first_pass_summary_invalid", f"{host} first pass must stop at the B9 evidence boundary")
        blockers = summary.get("blockers")
        if not isinstance(blockers, list) or not blockers:
            raise CoreError("first_pass_summary_invalid", f"{host} first pass lacks a B9-only blocker")
        blocker_texts = [
            " ".join(
                str(item.get(key, "")) for key in ("code", "message")
            ).lower() if isinstance(item, dict) else str(item).lower()
            for item in blockers
        ]
        if any("b9" not in text or "evidence" not in text for text in blocker_texts):
            raise CoreError("first_pass_has_other_blockers", f"{host} first pass has blockers beyond missing B9 evidence")
        preview_record = artifacts["preview"]
        bindings[host] = {"path": str(preview_path), "sha256": str(preview_record["sha256"])}
    return bindings


def _verify_ready_artifacts(root: Path, state: dict[str, Any], *, digest: str) -> None:
    candidate_identity = _verify_current_candidate_closure(root, state, digest=digest)
    roots = _allowed_roots(state, root)
    expected_pages = _candidate_pages(state)
    for host in ("wps", "powerpoint"):
        host_state = state.get("hosts", {}).get(host, {})
        if host_state.get("status") != "passed" or host_state.get("candidate_sha256") != digest:
            raise CoreError("host_validation_stale", f"{host} validation is not passed for the current candidate")
        artifacts = host_state.get("evidence_artifacts")
        if not isinstance(artifacts, dict):
            raise CoreError("acceptance_artifact_missing", f"{host} evidence artifacts are missing")
        summary_path = _verify_artifact(artifacts.get("summary"), roots=roots, label=f"{host} summary", max_bytes=8 * 1024 * 1024)
        _verify_artifact(artifacts.get("details"), roots=roots, label=f"{host} details", max_bytes=64 * 1024 * 1024)
        _verify_artifact(artifacts.get("preview"), roots=roots, label=f"{host} preview", max_bytes=1024 * 1024 * 1024)
        _verify_artifact(artifacts.get("b9_manifest"), roots=roots, label=f"{host} B9 manifest", max_bytes=4 * 1024 * 1024)
        _verify_artifact(artifacts.get("b9_report"), roots=roots, label=f"{host} B9 report", max_bytes=16 * 1024 * 1024)
        references = artifacts.get("b9_references")
        if not isinstance(references, list) or not references:
            raise CoreError("acceptance_artifact_missing", f"{host} B9 reference artifacts are missing")
        for index, reference in enumerate(references):
            _verify_artifact(
                reference,
                roots=roots,
                label=f"{host} B9 reference[{index}]",
                max_bytes=1024 * 1024 * 1024,
            )
        summary = read_json(summary_path, max_bytes=8 * 1024 * 1024)
        if not isinstance(summary, dict) or summary.get("host") != host or summary.get("status") != "passed":
            raise CoreError("host_summary_invalid", f"{host} summary is not a passed host result")
        if (summary.get("pptx_sha256") or summary.get("candidate_sha256")) != digest:
            raise CoreError("host_summary_hash_mismatch", f"{host} summary is bound to another candidate")
        approved = (state.get("approved_host_capabilities") or {}).get(host) or {}
        recorded = host_state.get("result") or {}
        for field in _FUNCTIONAL_BINDING_FIELDS:
            if summary.get(field) != approved.get(field) or recorded.get(field) != approved.get(field):
                raise CoreError(
                    "host_validation_stale",
                    f"{host} evidence is not bound to the approved {field}",
                )
        if host == "wps":
            for field in _WPS_RUNTIME_BINDING_FIELDS:
                if summary.get(field) != approved.get(field) or recorded.get(field) != approved.get(field):
                    raise CoreError(
                        "host_validation_stale",
                        f"WPS evidence is not bound to the approved {field}",
                    )
        validate_native_snapshot(
            summary.get("snapshot"),
            host=host,
            expected_sha256=digest,
            expected_pages=expected_pages,
        )
    cross_artifacts = state.get("cross_host", {}).get("evidence_artifacts")
    if not isinstance(cross_artifacts, dict):
        raise CoreError("acceptance_artifact_missing", "cross-host comparison evidence is missing")
    cross_path = _verify_artifact(cross_artifacts.get("summary"), roots=roots, label="cross-host summary", max_bytes=8 * 1024 * 1024)
    cross = read_json(cross_path, max_bytes=8 * 1024 * 1024)
    if (
        not isinstance(cross, dict)
        or cross.get("schema_version") != "gorden.cross_host_compare.v1"
        or cross.get("status") != "passed"
        or cross.get("candidate_sha256") != digest
        or cross.get("mismatch_count") != 0
    ):
        raise CoreError("cross_host_evidence_invalid", "cross-host comparison is not a zero-mismatch pass for this candidate")
    if _verify_current_candidate_closure(root, state, digest=digest) != candidate_identity:
        raise CoreError("candidate_changed_during_closure", "current candidate changed while evidence was verified")


def _invalidate_evidence_closure(state: dict[str, Any], *, code: str) -> None:
    queue_legacy_revocation(state, reason=code)
    digest = state.get("current_candidate", {}).get("sha256")
    state["hosts"] = {
        "wps": {"status": "pending", "candidate_sha256": digest},
        "powerpoint": {"status": "pending", "candidate_sha256": digest},
    }
    state["cross_host"] = {"status": "pending", "candidate_sha256": digest}
    state["technical_b9"] = {"status": "pending", "candidate_sha256": digest}
    state["ready_for_user_acceptance"] = False
    state["allowed_for_final_merge"] = False
    state["user_acceptance"] = {
        "status": "pending",
        "candidate_sha256": digest,
        "invalidated_by": code,
    }
    for page in state.get("pages", {}).values():
        for gate in ("B9", "B9a", "B9b"):
            page.setdefault("gates", {})[gate] = {
                "status": "pending",
                "source": "invalidation",
                "reason": code,
            }
    state.setdefault("invalidations", []).append({
        "time": now_iso(),
        "reason": "evidence_artifact_changed",
        "code": code,
        "pages": _candidate_pages(state),
        "changes": [{"path_key": "controller:evidence_closure", "change": "modified", "role": "qa"}],
    })
    state["invalidations"] = state["invalidations"][-100:]


def _recheck_ready_evidence(
    root: Path,
    state: dict[str, Any],
    *,
    current_doctor: dict[str, Any] | None = None,
) -> str | None:
    digest = state.get("current_candidate", {}).get("sha256")
    needs_check = (
        state.get("technical_b9", {}).get("status") == "passed"
        or state.get("ready_for_user_acceptance") is True
        or state.get("user_acceptance", {}).get("status") == "accepted"
        or state.get("allowed_for_final_merge") is True
    )
    if not needs_check:
        return None
    try:
        _verify_ready_artifacts(root, state, digest=digest)
        doctor_result = current_doctor or core_doctor(
            run_root=root,
            host_backends=_host_backend_configs(state),
        )
        current_adapters = doctor_result.get("adapters") if isinstance(doctor_result, dict) else None
        if not isinstance(current_adapters, dict):
            raise CoreError("host_capability_missing", "static doctor did not return current host capabilities")
        approved = state.get("approved_host_capabilities") or {}
        for host in ("wps", "powerpoint"):
            current = current_adapters.get(host) or {}
            validated = state.get("hosts", {}).get(host, {}).get("result")
            _assert_host_runtime_binding(
                host,
                approved=approved.get(host),
                current=current,
                validated=validated,
            )
        acceptance = state.get("user_acceptance", {})
        if acceptance.get("status") == "accepted":
            _verify_artifact(
                acceptance.get("evidence"),
                roots=_allowed_roots(state, root),
                label="user acceptance evidence",
                max_bytes=64 * 1024,
            )
            targets = acceptance.get("page_status_artifacts", [])
            if not isinstance(targets, list):
                raise CoreError("acceptance_artifact_missing", "page-status artifact bindings are invalid")
            for index, target in enumerate(targets):
                _verify_artifact(
                    target,
                    roots=_allowed_roots(state, root),
                    label=f"accepted page-status[{index}]",
                    max_bytes=4 * 1024 * 1024,
                )
    except (CoreError, OSError) as exc:
        code = getattr(exc, "code", "evidence_artifact_unreadable")
        _invalidate_evidence_closure(state, code=code)
        return code
    return None


def _load_user_acceptance_evidence(
    root: Path,
    state: dict[str, Any],
    *,
    path_value: str,
    candidate_sha256: str,
    statement_override: str | None,
) -> tuple[Path, dict[str, Any], str, str]:
    raw = Path(path_value).expanduser()
    if raw.is_symlink():
        raise CoreError("invalid_acceptance_evidence", "acceptance evidence must not be a symlink")
    path = ensure_within(raw.resolve(strict=True), _allowed_roots(state, root), label="acceptance evidence")
    if not path.is_file() or path.is_symlink() or path.suffix.lower() != ".json":
        raise CoreError("invalid_acceptance_evidence", "acceptance evidence must be a regular JSON file")
    evidence_sha_before = sha256_file(path, max_bytes=64 * 1024)
    value = read_json(path, max_bytes=64 * 1024)
    evidence_sha_after = sha256_file(path, max_bytes=64 * 1024)
    if evidence_sha_after != evidence_sha_before:
        raise CoreError("acceptance_evidence_changed", "acceptance evidence changed during validation")
    if not isinstance(value, dict) or value.get("schema_version") != "gorden.user_acceptance.v1":
        raise CoreError("invalid_acceptance_evidence", "acceptance evidence must use gorden.user_acceptance.v1")
    allowed_fields = {
        "schema_version", "candidate_sha256", "accepted", "actor", "recorded_from",
        "source_reference", "user_statement",
    }
    if set(value) - allowed_fields:
        raise CoreError("invalid_acceptance_evidence", "acceptance evidence contains unknown fields")
    if value.get("candidate_sha256") != candidate_sha256 or value.get("accepted") is not True:
        raise CoreError("acceptance_hash_mismatch", "acceptance evidence must explicitly accept the exact candidate SHA-256")
    if value.get("actor") != "user" or value.get("recorded_from") != "direct_user_message":
        raise CoreError("invalid_acceptance_source", "acceptance must be recorded from a direct user message")
    if not isinstance(value.get("source_reference"), str) or not value["source_reference"].strip():
        raise CoreError("invalid_acceptance_source", "acceptance evidence requires a source_reference")
    evidence_statement = str(value.get("user_statement") or "").strip()
    statement = (statement_override or evidence_statement).strip()
    if statement_override and statement != evidence_statement:
        raise CoreError("acceptance_statement_mismatch", "--statement must exactly match the evidence user_statement")
    if not statement or len(statement) > 2000 or any(ord(char) < 32 and char not in "\n\t" for char in statement):
        raise CoreError("invalid_user_statement", "acceptance evidence needs a 1-2000 character user_statement")
    question_markers = ("?", "？", "是否", "能否", "可否", "可以吗", "行吗", "吗")
    negative_markers = (
        "不接受", "不通过", "不能合并", "不要合并", "需要返工", "还有问题", "未验收",
        "不确认", "不同意", "没通过", "未通过", "拒绝", "暂不", "先别合并", "没有确认",
        "并未确认", "尚未确认", "未确认", "不能确认", "无法确认", "尚不能", "还不能",
        "尚未", "还没", "不确定", "暂时", "不允许合并", "不进入最终合并",
        "不可以进入最终合并", "不允许进入最终合并", "不能进入最终合并",
    )
    conditional_markers = (
        "如果", "假如", "要是", "前提是", "通过后", "修改后", "调整后",
        "修完后", "之后再", "再进入最终合并", "可能", "应该", "大概", "建议",
    )
    normalized_statement = "".join(
        char for char in statement
        if not char.isspace() and char not in "，,。.!！；;"
    )
    authorization_markers = (
        "可以进入最终合并", "允许进入最终合并", "同意进入最终合并",
    )
    direct_prefixes = (
        "我确认", "已验收", "验收通过", "我看了没问题", "我同意", "同意",
        "我允许", "允许", "这版", "当前版本", "当前候选",
    )
    direct_authorization = (
        normalized_statement in authorization_markers
        or normalized_statement.startswith(direct_prefixes)
    )
    if (
        any(marker in statement for marker in question_markers)
        or any(marker in statement for marker in negative_markers)
        or any(marker in statement for marker in conditional_markers)
        or not any(marker in normalized_statement for marker in authorization_markers)
        or not direct_authorization
    ):
        raise CoreError(
            "ambiguous_user_acceptance",
            "user_statement must be a direct, non-question authorization to enter final merge",
        )
    return path, value, statement, evidence_sha_after


def command_record_acceptance(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    root = _run_root(args.run_root)
    with state_lock(root):
        state = load_state(root)
        candidate = Path(state["current_candidate"]["path"]).resolve(strict=True)
        digest = sha256_file(candidate)
        if digest != state["current_candidate"]["sha256"] or state.get("technical_b9", {}).get("candidate_sha256") != digest:
            raise CoreError("acceptance_hash_mismatch", "candidate hash no longer matches technical validation")
        if args.candidate_sha256.lower() != digest:
            raise CoreError("acceptance_hash_mismatch", "--candidate-sha256 does not match the current candidate")
        if not state.get("ready_for_user_acceptance"):
            raise CoreError("not_ready_for_user_acceptance", "dual-host validation and all pre-B9 gates have not passed")
        _verify_ready_artifacts(root, state, digest=digest)
        evidence_path, evidence_json, statement, evidence_sha = _load_user_acceptance_evidence(
            root,
            state,
            path_value=args.evidence,
            candidate_sha256=digest,
            statement_override=args.statement,
        )
        # Only a fully validated control document may be excluded from design
        # input scanning; arbitrary project JSON can never poison control_paths.
        _register_control_path(root, state, evidence_path, expected_sha256=evidence_sha)
        inspection, _ = _inspect_locked(root, state)
        if inspection.get("status") == "changed":
            raise CoreError("acceptance_inputs_changed", "inputs or candidate metadata changed; rerun validation before acceptance")
        if not state.get("ready_for_user_acceptance"):
            raise CoreError("not_ready_for_user_acceptance", "dual-host validation and all pre-B9 gates have not passed")
        candidate = Path(state["current_candidate"]["path"]).resolve(strict=True)
        digest_after_inspect = sha256_file(candidate)
        if digest_after_inspect != digest:
            raise CoreError("acceptance_hash_mismatch", "candidate changed during acceptance recording")
        if digest != state["current_candidate"]["sha256"] or state.get("technical_b9", {}).get("candidate_sha256") != digest:
            raise CoreError("acceptance_hash_mismatch", "candidate hash no longer matches technical validation")
        _verify_ready_artifacts(root, state, digest=digest)
        reloaded_path, reloaded_json, reloaded_statement, reloaded_sha = _load_user_acceptance_evidence(
            root,
            state,
            path_value=str(evidence_path),
            candidate_sha256=digest,
            statement_override=statement,
        )
        if (
            reloaded_path != evidence_path
            or reloaded_sha != evidence_sha
            or reloaded_statement != statement
            or reloaded_json != evidence_json
        ):
            raise CoreError("acceptance_evidence_changed", "acceptance evidence changed before commit")
        frozen_evidence_path, frozen_evidence_sha = _freeze_json_artifact(
            root,
            category="acceptance",
            value=evidence_json,
        )
        evidence_path = frozen_evidence_path
        evidence_sha = frozen_evidence_sha
        roots = _allowed_roots(state, root)
        evidence_record = {"path": str(evidence_path), "sha256": evidence_sha, "source_reference": evidence_json["source_reference"]}
        current_doctor = core_doctor(
            run_root=root,
            host_backends=_host_backend_configs(state),
        )
        for host in ("wps", "powerpoint"):
            recorded = state.get("hosts", {}).get(host, {}).get("result", {})
            current_adapter = current_doctor.get("adapters", {}).get(host, {})
            _assert_host_runtime_binding(
                host,
                approved=(state.get("approved_host_capabilities") or {}).get(host),
                current=current_adapter,
                validated=recorded,
            )
        prior_acceptance = copy.deepcopy(state.get("user_acceptance"))
        state["user_acceptance"] = {
            "status": "accepted", "candidate_sha256": digest, "statement": statement,
            "accepted_at": now_iso(), "evidence": evidence_record,
        }
        for page in state.get("pages", {}).values():
            page.setdefault("gates", {})["B9a"] = {"status": "passed", "source": "explicit_user_statement", "candidate_sha256": digest}
            page.setdefault("gates", {})["B9b"] = {"status": "passed", "source": "hash_closure", "candidate_sha256": digest}
        state["allowed_for_final_merge"] = True
        prepared_ledgers = prepare_explicit_acceptance_ledgers(
            [Path(path_value) for path_value in (args.page_status or [])],
            allowed_roots=roots,
            allowed_pages=set(_candidate_pages(state)),
            candidate_sha256=digest,
            evidence_sha256=evidence_sha,
            user_statement=statement,
        )
        try:
            _assert_approved_capabilities(root, state, ["wps", "powerpoint"])
            ledger_updates = commit_explicit_acceptance_ledgers(prepared_ledgers)
            state["user_acceptance"]["page_status_artifacts"] = [
                {
                    "path": item["path"],
                    "page": item["page"],
                    "sha256": sha256_file(Path(item["path"]), max_bytes=4 * 1024 * 1024),
                }
                for item in ledger_updates
            ]
            if sha256_file(Path(state["current_candidate"]["path"])) != digest:
                raise CoreError("acceptance_hash_mismatch", "candidate changed before acceptance commit")
            _verify_ready_artifacts(root, state, digest=digest)
            _verify_artifact(
                evidence_record,
                roots=roots,
                label="frozen user acceptance evidence",
                max_bytes=64 * 1024,
            )
            for index, artifact in enumerate(state["user_acceptance"]["page_status_artifacts"]):
                _verify_artifact(
                    artifact,
                    roots=roots,
                    label=f"accepted page-status[{index}]",
                    max_bytes=4 * 1024 * 1024,
                )
            _assert_approved_capabilities(root, state, ["wps", "powerpoint"])
            save_state(
                root,
                state,
                event_type="user_acceptance_recorded",
                event_payload={
                    "candidate_sha256": digest,
                    "page_status_count": len(ledger_updates),
                },
            )
        except (CoreError, OSError) as exc:
            # A late host/evidence race invalidates both a newly prepared
            # acceptance and any earlier acceptance that was being re-recorded.
            # Restore ledger bytes first, then restore the prior artifact
            # bindings so the common invalidation path can revoke them rather
            # than leaving a previously accepted ledger mergeable.
            rollback_explicit_acceptance_ledgers(prepared_ledgers)
            if isinstance(prior_acceptance, dict):
                state["user_acceptance"] = prior_acceptance
            else:
                state.pop("user_acceptance", None)
            _persist_runtime_closure_failure(
                root,
                state,
                exc,
                event_type="acceptance_runtime_closure_invalidated",
            )
            raise
        action = build_next_action(state)
        write_next_action(root, action)
    return EXIT_OK, {
        "schema_version": "gorden.command_result.v1", "status": "accepted", "candidate_sha256": digest,
        "ready_for_user_acceptance": True, "allowed_for_final_merge": True,
        "updated_page_status": ledger_updates, "next_action": action,
    }


def command_run(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    if args.until != "user-acceptance":
        raise CoreError("unsupported_run_until", "--until currently supports only user-acceptance")
    root = _run_root(args.run_root)
    with state_lock(root):
        state = load_state(root)
        if args.b9_evidence:
            _prepare_b9_control_paths(
                root,
                state,
                args.b9_evidence,
                required_hosts=["wps", "powerpoint"],
            )
        inspection, action = _inspect_locked(root, state)
        if inspection.get("status") == "changed":
            return EXIT_BLOCKED, {
                "schema_version": "gorden.command_result.v1",
                "status": "blocked",
                "inspection": inspection,
                "next_action": action,
                "model_calls": 0,
                "token_usage": {"input": 0, "output": 0},
                "note": "inputs changed; deterministic host work did not start",
            }
        if action.get("action") == "capture_native_evidence" and not args.b9_evidence:
            code, result = _validate_locked(root, state, ["wps", "powerpoint"], None)
            result["inspection"] = inspection
            result["model_calls"] = 0
            result["token_usage"] = {"input": 0, "output": 0}
            return code, result
        if action.get("action") == "validate_dual_host" and args.b9_evidence:
            code, result = _validate_locked(root, state, ["wps", "powerpoint"], args.b9_evidence)
            result["inspection"] = inspection
            result["model_calls"] = 0
            result["token_usage"] = {"input": 0, "output": 0}
            return code, result
        if inspection.get("status") == "no_change" and action.get("action") != "validate_dual_host":
            metrics = state.setdefault("metrics", {"model_calls": 0, "input_tokens": 0, "output_tokens": 0, "noop_runs": 0})
            metrics["noop_runs"] = int(metrics.get("noop_runs", 0)) + 1
            save_state(root, state, event_type="deterministic_noop", event_payload={"next_action": action.get("action")})
            return EXIT_OK, {
                "schema_version": "gorden.command_result.v1",
                "status": "no_op",
                "inspection": inspection,
                "next_action": action,
                "model_calls": 0,
                "token_usage": {"input": 0, "output": 0},
                "note": "inputs are unchanged; no model or native host was called",
            }
        return (EXIT_OK if action.get("status") in {"awaiting_user", "stopped"} else EXIT_BLOCKED), {
            "schema_version": "gorden.command_result.v1",
            "status": action.get("status"),
            "inspection": inspection,
            "next_action": action,
            "model_calls": 0,
            "token_usage": {"input": 0, "output": 0},
            "note": "deterministic run stopped at the next external or native-evidence boundary",
        }


def command_record_model_usage(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    root = _run_root(args.run_root)
    if args.page is not None and args.page < 1:
        raise CoreError("invalid_usage_page", "--page must be a positive integer")
    if args.input_tokens < 0 or args.output_tokens < 0:
        raise CoreError("invalid_token_usage", "token counts must be non-negative")
    stage = str(args.stage).strip()
    if not stage or len(stage) > 64:
        raise CoreError("invalid_usage_stage", "--stage must be 1-64 characters")
    with state_lock(root):
        state = load_state(root)
        _inspect_locked(root, state)
        metrics = state.setdefault("metrics", {})
        metrics["model_calls"] = int(metrics.get("model_calls", 0)) + 1
        metrics["input_tokens"] = int(metrics.get("input_tokens", 0)) + args.input_tokens
        metrics["output_tokens"] = int(metrics.get("output_tokens", 0)) + args.output_tokens
        by_label = metrics.setdefault("by_label", {})
        bucket = by_label.setdefault(args.label, {"model_calls": 0, "input_tokens": 0, "output_tokens": 0})
        bucket["model_calls"] = int(bucket.get("model_calls", 0)) + 1
        bucket["input_tokens"] = int(bucket.get("input_tokens", 0)) + args.input_tokens
        bucket["output_tokens"] = int(bucket.get("output_tokens", 0)) + args.output_tokens
        save_state(
            root,
            state,
            event_type="model_usage_recorded",
            event_payload={
                "label": args.label,
                "stage": stage,
                "page": args.page,
                "input_tokens": args.input_tokens,
                "output_tokens": args.output_tokens,
            },
        )
    return EXIT_OK, {
        "schema_version": "gorden.command_result.v1",
        "status": "recorded",
        "metrics": state["metrics"],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gordenctl", description="Safe incremental controller for editable Gorden PPTX work")
    sub = parser.add_subparsers(dest="command", required=True)

    doctor = sub.add_parser("doctor", help="inspect host applications and adapter capabilities")
    doctor.add_argument("--run-root")
    doctor.add_argument("--approve-current", action="store_true", help="bind current static host fingerprints to an initialized RUN_ROOT")
    doctor.add_argument("--wps-backend", choices=("wpscli", "addin"))
    doctor.add_argument("--wps-functional-evidence")
    doctor.set_defaults(handler=command_doctor)

    init = sub.add_parser("init", help="initialize state without overwriting the source PPTX")
    init.add_argument("--run-root", required=True)
    init.add_argument("--pptx", required=True)
    init.add_argument("--project-root")
    init.add_argument("--ledger-dir")
    init.add_argument("--write-host", "--authoring-host", dest="write_host", choices=("wps", "powerpoint"), default="wps")
    init.add_argument("--validation-hosts", default="wps,powerpoint")
    init.add_argument("--wps-backend", choices=("wpscli", "addin"), default="wpscli")
    init.add_argument("--wps-functional-evidence")
    init.set_defaults(handler=command_init)

    inspect_cmd = sub.add_parser("inspect", help="scan hashes, refresh legacy ledgers, and propagate invalidations")
    inspect_cmd.add_argument("--run-root", required=True)
    inspect_cmd.set_defaults(handler=command_inspect)

    next_cmd = sub.add_parser("next", help="write the compact next_action.json")
    next_cmd.add_argument("--run-root", required=True)
    next_cmd.add_argument("--compact", action="store_true", help="accepted for clarity; output is always compact")
    next_cmd.set_defaults(handler=command_next)

    run = sub.add_parser("run", help="advance deterministic work until the next evidence boundary")
    run.add_argument("--run-root", required=True)
    run.add_argument("--until", default="user-acceptance")
    run.add_argument("--b9-evidence")
    run.set_defaults(handler=command_run)

    usage = sub.add_parser("record-model-usage", help="record external model-token usage for baseline/incremental comparison")
    usage.add_argument("--run-root", required=True)
    usage.add_argument("--label", choices=("baseline", "incremental"), default="incremental")
    usage.add_argument("--stage", required=True)
    usage.add_argument("--page", type=int)
    usage.add_argument("--input-tokens", type=int, required=True)
    usage.add_argument("--output-tokens", type=int, required=True)
    usage.set_defaults(handler=command_record_model_usage)

    apply_patch = sub.add_parser("apply-patch", help="validate and apply a typed ppt_patch.v1 through a native host")
    apply_patch.add_argument("--run-root", required=True)
    apply_patch.add_argument("--patch", required=True)
    apply_patch.add_argument("--source")
    apply_patch.add_argument("--host", choices=("wps", "powerpoint"))
    apply_patch.add_argument("--wps-action-id")
    apply_patch.add_argument("--allow-wps-registration", action="store_true")
    apply_patch.add_argument("--wps-safe-window", action="store_true")
    apply_patch.set_defaults(handler=command_apply_patch)

    validate = sub.add_parser("validate", help="validate the exact current candidate in native hosts")
    validate.add_argument("--run-root", required=True)
    validate.add_argument("--pptx")
    validate.add_argument("--hosts", default="wps,powerpoint")
    validate.add_argument("--b9-evidence")
    validate.add_argument("--wps-action-id")
    validate.add_argument("--allow-wps-registration", action="store_true")
    validate.add_argument("--wps-safe-window", action="store_true")
    validate.set_defaults(handler=command_validate)

    acceptance = sub.add_parser("record-user-acceptance", help="bind explicit user acceptance to the current candidate hash")
    acceptance.add_argument("--run-root", required=True)
    acceptance.add_argument("--statement")
    acceptance.add_argument("--candidate-sha256", required=True)
    acceptance.add_argument("--evidence", required=True)
    acceptance.add_argument("--page-status", action="append", help="explicit legacy page-status JSON to update atomically")
    acceptance.set_defaults(handler=command_record_acceptance)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        code, result = args.handler(args)
        _emit(result)
        return code
    except PPTXSecurityError as exc:
        _emit({"schema_version": "gorden.error.v1", "status": "unsafe", "error": exc.as_dict()})
        return EXIT_UNSAFE
    except CoreError as exc:
        _emit({"schema_version": "gorden.error.v1", "status": "blocked", "error": exc.as_dict()})
        return EXIT_BLOCKED
    except (OSError, ValueError) as exc:
        _emit({"schema_version": "gorden.error.v1", "status": "blocked", "error": {"code": "runtime_error", "message": str(exc)}})
        return EXIT_BLOCKED


if __name__ == "__main__":
    raise SystemExit(main())
