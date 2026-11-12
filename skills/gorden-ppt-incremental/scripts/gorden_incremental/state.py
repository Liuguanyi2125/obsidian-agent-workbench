from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .io_utils import (
    CoreError,
    atomic_write_bytes,
    build_committed_event,
    ensure_managed_child_dir,
    json_bytes,
    now_iso,
    read_json,
    reconcile_committed_event,
    state_dir,
    validate_committed_event,
)
from .ledger import GATES, find_ledger_dir, load_legacy_ledgers, page_from_path
from .security import preflight_pptx, sha256_file


STATE_SCHEMA = "gorden.incremental.state.v1"
STATE_FILENAME = "state.v1.json"
SCAN_SUFFIXES = {".json", ".png", ".jpg", ".jpeg", ".webp", ".pptx", ".txt", ".md"}
SKIP_DIRS = {".git", ".gorden-incremental", "node_modules", "__pycache__", ".cache"}
GATE_ORDER = {gate: index for index, gate in enumerate(GATES)}
MAX_VERSION_CHAIN_RECORDS = 10_000
_SNAPSHOT_HASH_CACHE_LIMIT = MAX_VERSION_CHAIN_RECORDS
_SNAPSHOT_HASH_CACHE: OrderedDict[tuple[Any, ...], str] = OrderedDict()


def _exclusive_candidate_copy(source: Path, destination: Path) -> None:
    parent_info = os.lstat(destination.parent)
    source_info = os.lstat(source)
    if (
        stat.S_ISLNK(parent_info.st_mode)
        or not stat.S_ISDIR(parent_info.st_mode)
        or parent_info.st_uid != os.geteuid()
        or stat.S_ISLNK(source_info.st_mode)
        or not stat.S_ISREG(source_info.st_mode)
    ):
        raise CoreError("unsafe_candidate_copy", "candidate capture source or destination directory is unsafe")
    dir_fd = os.open(destination.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    source_fd: int | None = None
    output_fd: int | None = None
    created = False
    try:
        opened_parent = os.fstat(dir_fd)
        if (opened_parent.st_dev, opened_parent.st_ino) != (parent_info.st_dev, parent_info.st_ino):
            raise CoreError("candidate_directory_changed", "candidate directory changed during capture")
        source_fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        opened_source = os.fstat(source_fd)
        if (opened_source.st_dev, opened_source.st_ino) != (source_info.st_dev, source_info.st_ino):
            raise CoreError("candidate_source_changed", "candidate source changed during capture")
        output_fd = os.open(
            destination.name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=dir_fd,
        )
        created = True
        with os.fdopen(source_fd, "rb", closefd=False) as reader, os.fdopen(output_fd, "wb", closefd=False) as writer:
            shutil.copyfileobj(reader, writer, length=1024 * 1024)
            writer.flush()
            os.fsync(writer.fileno())
        os.fsync(dir_fd)
    except Exception:
        if created:
            try:
                os.unlink(destination.name, dir_fd=dir_fd)
            except OSError:
                pass
        raise
    finally:
        if output_fd is not None:
            os.close(output_fd)
        if source_fd is not None:
            os.close(source_fd)
        os.close(dir_fd)


def capture_immutable_version(run_root: Path, source: Path, *, expected_sha256: str) -> Path:
    """Preserve a content-addressed, read-only copy for version-chain recovery."""
    managed = state_dir(run_root, create=True)
    versions = ensure_managed_child_dir(managed, "versions")
    destination = versions / f"{expected_sha256}.pptx"
    created = False
    if destination.exists() or destination.is_symlink():
        info = os.lstat(destination)
        if (
            stat.S_ISLNK(info.st_mode)
            or not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
        ):
            raise CoreError("unsafe_version_snapshot", "immutable version snapshot path is unsafe")
    else:
        _exclusive_candidate_copy(source, destination)
        created = True
    try:
        snapshot = preflight_pptx(destination)
        if snapshot["sha256"] != expected_sha256:
            raise CoreError("version_snapshot_hash_mismatch", "immutable version snapshot hash is incorrect")
        os.chmod(destination, 0o400, follow_symlinks=False)
    except Exception:
        if created:
            try:
                destination.unlink()
            except OSError:
                pass
        raise
    return destination


def state_path(run_root: Path) -> Path:
    return state_dir(run_root, create=False) / STATE_FILENAME


def load_state(run_root: Path) -> dict[str, Any]:
    path = state_path(run_root)
    if not path.exists():
        raise CoreError("state_not_initialized", "run gordenctl init first", details=str(path))
    value = read_json(path)
    validate_state(value, run_root=run_root)
    recorded_root = Path(value.get("run_root", "")).resolve(strict=False)
    if recorded_root != run_root.resolve(strict=True):
        raise CoreError("state_run_root_mismatch", "state run_root does not match requested run root")
    if value["audit_seq"]:
        # events.jsonl is a recoverable projection of the event committed in
        # authoritative state. It must be reconciled before state can advance.
        reconcile_committed_event(run_root, value["last_committed_event"])
    return value


def save_state(
    run_root: Path,
    state: dict[str, Any],
    *,
    event_type: str | None = None,
    event_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    # Never advance past an earlier committed event still absent from the log.
    prior_seq = state.get("audit_seq", 0)
    if prior_seq:
        reconcile_committed_event(run_root, state.get("last_committed_event"))
    # Reject semantic/state corruption before mutating the caller's audit
    # cursor; a failed save must remain safely retryable in memory.
    validate_state(state, run_root=run_root)

    prior_updated_at = state.get("updated_at")
    prior_committed_event = state.get("last_committed_event")
    state["updated_at"] = now_iso()
    committed_event = build_committed_event(
        prior_seq + 1,
        event_type or "state_saved",
        payload=event_payload or {},
    )
    state["audit_seq"] = prior_seq + 1
    state["last_committed_event"] = committed_event
    validate_state(state, run_root=run_root)
    state_payload = json_bytes(state)
    target = state_path(run_root)
    state_commit_warning: dict[str, Any] | None = None
    try:
        atomic_write_bytes(target, state_payload)
    except (CoreError, OSError) as exc:
        # atomic replace precedes the parent-directory fsync. If that fsync
        # reports an error, the new state may already be installed. Inspect the
        # exact bytes and treat an exact match as committed so callers do not
        # roll back related ledgers against an authoritative granted state.
        try:
            installed = json_bytes(read_json(target))
        except (CoreError, OSError):
            installed = None
        if installed != state_payload:
            state["updated_at"] = prior_updated_at
            state["audit_seq"] = prior_seq
            state["last_committed_event"] = prior_committed_event
            raise
        state_commit_warning = exc.as_dict() if isinstance(exc, CoreError) else {
            "code": "state_commit_fsync_uncertain",
            "message": str(exc),
        }
    try:
        reconciliation = reconcile_committed_event(run_root, committed_event)
    except (CoreError, OSError) as exc:
        # The business state is already durably committed. Do not report it as
        # failed and invite an unsafe retry. load_state() must repair this exact
        # event before any later command can advance state.
        result = {
            "status": "committed_audit_pending",
            "audit_seq": committed_event["audit_seq"],
            "event_id": committed_event["event_id"],
            "error": exc.as_dict() if isinstance(exc, CoreError) else {
                "code": "audit_append_failed",
                "message": str(exc),
            },
        }
        if state_commit_warning is not None:
            result["state_commit_warning"] = state_commit_warning
        return result
    result = {
        **reconciliation,
        "status": "committed",
        "audit_log_status": reconciliation.get("status"),
    }
    if state_commit_warning is not None:
        result["state_commit_warning"] = state_commit_warning
    return result


def _key_for_path(path: Path, *, run_root: Path, project_root: Path | None) -> str:
    resolved = path.resolve(strict=False)
    run_root = run_root.resolve(strict=False)
    project_root = project_root.resolve(strict=False) if project_root is not None else None
    if resolved == run_root or run_root in resolved.parents:
        return "run:" + resolved.relative_to(run_root).as_posix()
    if project_root is not None and (resolved == project_root or project_root in resolved.parents):
        return "project:" + resolved.relative_to(project_root).as_posix()
    return "external:" + str(resolved)


def _iter_scan_files(root: Path) -> Iterable[Path]:
    if not root.exists() or root.is_symlink():
        return
    for current, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS and not (Path(current) / name).is_symlink()]
        for name in files:
            path = Path(current) / name
            if path.is_symlink() or not path.is_file() or path.suffix.lower() not in SCAN_SUFFIXES:
                continue
            yield path


def scan_inputs(
    *,
    run_root: Path,
    project_root: Path | None,
    ledger_dir: Path | None,
    previous: dict[str, Any] | None = None,
    current_candidate: Path | None = None,
    excluded_paths: Iterable[Path] | None = None,
    excluded_path_hashes: dict[str, str] | None = None,
) -> dict[str, Any]:
    run_root = run_root.resolve(strict=True)
    project_root = project_root.resolve(strict=True) if project_root is not None else None
    ledger_dir = ledger_dir.resolve(strict=True) if ledger_dir is not None else None
    previous = previous or {}
    # Exclusions are lexical, content-bound control artifacts.  Resolving a
    # stored path on every scan would let a later symlink retarget the
    # exclusion onto a real design input.  A changed, missing, non-regular, or
    # symlinked control file therefore stops being excluded automatically.
    excluded_hashes = excluded_path_hashes or {}
    excluded: set[Path] = set()
    for raw_path in excluded_paths or []:
        lexical = Path(os.path.abspath(os.fspath(raw_path.expanduser())))
        expected_hash = excluded_hashes.get(str(lexical))
        if not isinstance(expected_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
            continue
        try:
            item_stat = os.lstat(lexical)
            if stat.S_ISLNK(item_stat.st_mode) or not stat.S_ISREG(item_stat.st_mode):
                continue
            if sha256_file(lexical, max_bytes=16 * 1024 * 1024) != expected_hash:
                continue
        except (CoreError, OSError):
            continue
        excluded.add(lexical)

    def is_excluded(path: Path) -> bool:
        return Path(os.path.abspath(os.fspath(path.expanduser()))) in excluded

    paths: dict[str, Path] = {}
    for path in _iter_scan_files(run_root):
        if is_excluded(path):
            continue
        paths[_key_for_path(path, run_root=run_root, project_root=project_root)] = path
    if ledger_dir is not None:
        for path in sorted(ledger_dir.glob("*.json")):
            if path.is_file() and not path.is_symlink() and not is_excluded(path):
                paths[_key_for_path(path, run_root=run_root, project_root=project_root)] = path
    if current_candidate is not None and current_candidate.exists() and not current_candidate.is_symlink():
        paths[_key_for_path(current_candidate, run_root=run_root, project_root=project_root)] = current_candidate
    if len(paths) > 20_000:
        raise CoreError("scan_file_limit", "input scan exceeds 20,000 files")

    entries: dict[str, Any] = {}
    for key, path in sorted(paths.items()):
        stat_result = path.stat()
        old = previous.get(key)
        role = classify_role(key)
        high_value_role = role in {"source", "background", "frame", "asset", "layout", "pptx", "qa", "ledger"}
        stat_unchanged = (
            isinstance(old, dict)
            and old.get("size") == stat_result.st_size
            and old.get("mtime_ns") == stat_result.st_mtime_ns
            and old.get("ctime_ns") == stat_result.st_ctime_ns
            and old.get("inode") == stat_result.st_ino
            and old.get("device") == stat_result.st_dev
        )
        if stat_unchanged and not high_value_role:
            digest = old.get("sha256")
        else:
            digest = sha256_file(path, max_bytes=1024 * 1024 * 1024)
        entries[key] = {
            "sha256": digest,
            "size": stat_result.st_size,
            "mtime_ns": stat_result.st_mtime_ns,
            "ctime_ns": stat_result.st_ctime_ns,
            "inode": stat_result.st_ino,
            "device": stat_result.st_dev,
            "page": page_from_path(key),
            "role": role,
        }
    return entries


def compare_cache(previous: dict[str, Any], current: dict[str, Any]) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    for key in sorted(set(previous) | set(current)):
        before = previous.get(key)
        after = current.get(key)
        if before is None:
            kind = "added"
        elif after is None:
            kind = "removed"
        elif before.get("sha256") != after.get("sha256"):
            kind = "modified"
        elif (
            before.get("mtime_ns") != after.get("mtime_ns")
            and (after.get("role") or before.get("role")) == "pptx"
        ):
            # A native host may rewrite/save a package to byte-identical content.
            # Treat the save event itself as evidence invalidation.
            kind = "metadata_modified"
        else:
            continue
        reference = after or before or {}
        changes.append({"path_key": key, "change": kind, "page": reference.get("page"), "role": reference.get("role", classify_role(key))})
    return changes


def classify_role(path_key: str) -> str:
    text = path_key.lower()
    if "task_ledger/page_status" in text or re.search(r"page[-_]?\d+\.json$", text):
        return "ledger"
    if text.endswith(".pptx"):
        return "pptx"
    if "source_pages" in text or re.search(r"(?:slide|page)[-_]?\d+\.(?:png|jpe?g|webp)$", text):
        return "source"
    if "background" in text:
        return "background"
    if "frame" in text:
        return "frame"
    if "manifest" in text or "/icons" in text:
        return "asset"
    if "layout" in text or "placement" in text:
        return "layout"
    if "qa" in text or "preview" in text or "diff" in text:
        return "qa"
    return "input"


def earliest_gate_for_role(role: str) -> str:
    return {
        "source": "B1",
        "background": "B2",
        "frame": "B3",
        "asset": "B4",
        "layout": "B6",
        "pptx": "B8",
        "qa": "B8",
        "ledger": "B0",
        "input": "B1",
    }.get(role, "B1")


def _new_page_state(normalized: dict[str, Any]) -> dict[str, Any]:
    return {
        "page": normalized["page"],
        "legacy_source": normalized.get("source_path"),
        "gates": {gate: {"status": normalized["gates"].get(gate, {}).get("status", "unknown"), "source": "legacy"} for gate in GATES},
        "legacy_merge_permission": normalized.get("legacy_merge_permission", {"status": "unknown"}),
        "conflicts": normalized.get("conflicts", []),
        "changed": False,
    }


def _missing_page_state(page: int) -> dict[str, Any]:
    return {
        "page": page,
        "legacy_source": None,
        "gates": {gate: {"status": "unknown", "source": "missing_legacy"} for gate in GATES},
        "legacy_merge_permission": {"status": "unknown", "sources": []},
        "conflicts": ["page_status_missing"],
        "changed": False,
    }


def _filter_legacy_page_range(
    normalized: dict[str, Any],
    errors: list[dict[str, Any]],
    authoritative_pages: set[int],
) -> dict[str, Any]:
    filtered: dict[str, Any] = {}
    for key, value in normalized.items():
        try:
            page = int(key)
        except (TypeError, ValueError):
            errors.append({"code": "invalid_legacy_page_key", "page": key})
            continue
        if page not in authoritative_pages:
            errors.append({
                "code": "legacy_page_out_of_range",
                "page": page,
                "path": value.get("source_path") if isinstance(value, dict) else None,
            })
            continue
        filtered[str(page)] = value
    return filtered


def refresh_legacy_pages(state: dict[str, Any], ledger_dir: Path | None, *, changed_ledger_pages: set[int] | None = None) -> None:
    changed_ledger_pages = changed_ledger_pages or set()
    normalized, errors = load_legacy_ledgers(ledger_dir)
    authoritative = set(state.get("current_candidate", {}).get("pages") or [])
    normalized = _filter_legacy_page_range(normalized, errors, authoritative)
    old_pages = state.get("pages", {})
    new_pages: dict[str, Any] = {}
    for key, page in normalized.items():
        candidate = _new_page_state(page)
        old = old_pages.get(key)
        if isinstance(old, dict):
            # Controller-owned evidence is never silently replaced by a stale
            # legacy file. Invalidation is preserved only until that exact page
            # ledger changes, so an upstream Gorden stage can explicitly close it.
            for gate, gate_state in old.get("gates", {}).items():
                source = gate_state.get("source")
                preserve = source in {"dual_host_validation", "explicit_user_statement", "hash_closure"}
                preserve = preserve or (
                    source == "invalidation"
                    and old.get("changed")
                    and int(key) not in changed_ledger_pages
                )
                if preserve and gate in candidate["gates"]:
                    candidate["gates"][gate] = gate_state
            candidate["changed"] = bool(old.get("changed"))
        new_pages[key] = candidate
    for key, old in old_pages.items():
        if key not in new_pages:
            try:
                page_number = int(key)
            except (TypeError, ValueError):
                new_pages[key] = old
                continue
            if page_number not in authoritative:
                continue
            if page_number in changed_ledger_pages or old.get("legacy_source"):
                missing = _missing_page_state(page_number)
                # Technical/user gates may remain as historical controller
                # evidence, but a missing legacy ledger must never preserve
                # B0-B8 or readiness/merge permission.
                for gate in ("B9", "B9a", "B9b"):
                    gate_state = old.get("gates", {}).get(gate, {})
                    if gate_state.get("source") in {"dual_host_validation", "explicit_user_statement", "hash_closure"}:
                        missing["gates"][gate] = gate_state
                new_pages[key] = missing
            else:
                new_pages[key] = old
    for page_number in sorted(authoritative):
        new_pages.setdefault(str(page_number), _missing_page_state(page_number))
    state["pages"] = new_pages
    state["legacy_ledgers"]["errors"] = errors


def create_state(
    *,
    run_root: Path,
    source_pptx: Path,
    project_root: Path | None = None,
    ledger_dir: Path | None = None,
    write_host: str = "wps",
    wps_backend_id: str = "gorden.wps.wpscli-kexecutor.v1",
    wps_functional_evidence_path: str | None = None,
    wps_functional_evidence_sha256: str | None = None,
) -> dict[str, Any]:
    if write_host not in {"wps", "powerpoint"}:
        raise CoreError("invalid_write_host", "write_host must be wps or powerpoint")
    if wps_backend_id not in {
        "gorden.wps.wpscli-kexecutor.v1",
        "gorden.wps.taskpane-filemailbox.v1",
    }:
        raise CoreError("invalid_wps_backend", "WPS backend is not allowlisted")
    if wps_backend_id == "gorden.wps.taskpane-filemailbox.v1":
        if (wps_functional_evidence_path is None) != (wps_functional_evidence_sha256 is None):
            raise CoreError(
                "invalid_wps_evidence_binding",
                "WPS Add-in evidence path and SHA-256 must be supplied together",
            )
    elif wps_functional_evidence_path is not None or wps_functional_evidence_sha256 is not None:
        raise CoreError(
            "invalid_wps_evidence_binding",
            "WPSCLI cannot consume WPS Add-in functional evidence",
        )
    preflight = preflight_pptx(source_pptx)
    baseline_snapshot = capture_immutable_version(
        run_root,
        source_pptx,
        expected_sha256=preflight["sha256"],
    )
    normalized, errors = load_legacy_ledgers(ledger_dir)
    normalized = _filter_legacy_page_range(normalized, errors, set(preflight["pages"]))
    pages = {key: _new_page_state(value) for key, value in normalized.items()}
    for page in preflight["pages"]:
        pages.setdefault(str(page), _missing_page_state(page))
    created = now_iso()
    state: dict[str, Any] = {
        "schema_version": STATE_SCHEMA,
        "created_at": created,
        "updated_at": created,
        "audit_seq": 0,
        "last_committed_event": None,
        "project_root": str(project_root) if project_root else None,
        "run_root": str(run_root),
        "ledger_dir": str(ledger_dir) if ledger_dir else None,
        "write_host": write_host,
        "host_backends": {
            "wps": {
                "backend_id": wps_backend_id,
                "functional_evidence_path": wps_functional_evidence_path,
                "functional_evidence_sha256": wps_functional_evidence_sha256,
            }
        },
        "source": preflight,
        "current_candidate": {**preflight, "kind": "baseline", "version": 0},
        "version_chain": [{
            "version": 0,
            "kind": "baseline",
            "path": str(baseline_snapshot),
            "candidate_path": preflight["path"],
            "sha256": preflight["sha256"],
            "created_at": created,
        }],
        "pages": pages,
        "legacy_ledgers": {"errors": errors, "read_only": True},
        "file_cache": {},
        "invalidations": [],
        "control_paths": [],
        "control_path_hashes": {},
        "hosts": {
            "wps": {"status": "pending", "candidate_sha256": None},
            "powerpoint": {"status": "pending", "candidate_sha256": None},
        },
        "cross_host": {"status": "pending", "candidate_sha256": None},
        "technical_b9": {"status": "pending", "candidate_sha256": None},
        "user_acceptance": {"status": "pending", "candidate_sha256": None},
        "ready_for_user_acceptance": False,
        "allowed_for_final_merge": False,
        "automation": {
            "max_fix_rounds": 3,
            "fix_rounds": 0,
            "last_signature": None,
            "oscillation_detected": False,
            "last_blocker_signature": None,
            "repeat_blocker_count": 0,
            "host_issue_history": [],
        },
        "metrics": {
            "model_calls": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "noop_runs": 0,
            "by_label": {
                "baseline": {"model_calls": 0, "input_tokens": 0, "output_tokens": 0},
                "incremental": {"model_calls": 0, "input_tokens": 0, "output_tokens": 0},
            },
        },
    }
    state["file_cache"] = scan_inputs(
        run_root=run_root,
        project_root=project_root,
        ledger_dir=ledger_dir,
        previous={},
        current_candidate=source_pptx,
    )
    return state


def queue_legacy_revocation(state: dict[str, Any], *, reason: str) -> None:
    acceptance = state.get("user_acceptance")
    if not isinstance(acceptance, dict):
        return
    artifacts = acceptance.get("page_status_artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        return
    state["pending_legacy_revocation"] = {
        "reason": reason,
        "queued_at": now_iso(),
        "artifacts": [dict(item) for item in artifacts if isinstance(item, dict)],
    }


def invalidate_state(state: dict[str, Any], changes: list[dict[str, Any]], *, reason: str = "input_changed") -> None:
    if not changes:
        return
    queue_legacy_revocation(state, reason=reason)
    all_pages = sorted(int(key) for key in state.get("pages", {}) if str(key).isdigit())
    affected: dict[int, str] = {}
    for change in changes:
        page = change.get("page")
        pages = [int(page)] if page else all_pages
        gate = earliest_gate_for_role(change.get("role", "input"))
        for item in pages:
            current = affected.get(item)
            if current is None or GATE_ORDER[gate] < GATE_ORDER[current]:
                affected[item] = gate
    for page, earliest in affected.items():
        key = str(page)
        if key not in state["pages"]:
            state["pages"][key] = {
                "page": page,
                "legacy_source": None,
                "gates": {gate: {"status": "unknown", "source": "missing_legacy"} for gate in GATES},
                "legacy_merge_permission": {"status": "unknown"},
                "conflicts": [],
                "changed": True,
            }
        page_state = state["pages"][key]
        page_state["changed"] = True
        for gate in GATES[GATE_ORDER[earliest]:]:
            page_state["gates"][gate] = {"status": "pending", "source": "invalidation", "reason": reason}
    candidate_hash = state.get("current_candidate", {}).get("sha256")
    state["hosts"] = {
        "wps": {"status": "pending", "candidate_sha256": candidate_hash},
        "powerpoint": {"status": "pending", "candidate_sha256": candidate_hash},
    }
    state["cross_host"] = {"status": "pending", "candidate_sha256": candidate_hash}
    state["technical_b9"] = {"status": "pending", "candidate_sha256": candidate_hash}
    state["user_acceptance"] = {"status": "pending", "candidate_sha256": candidate_hash, "invalidated_by": reason}
    state["ready_for_user_acceptance"] = False
    state["allowed_for_final_merge"] = False
    state["invalidations"].append({"time": now_iso(), "reason": reason, "pages": sorted(affected), "changes": changes[:100]})
    state["invalidations"] = state["invalidations"][-100:]
    if reason != "patch_applied":
        automation = state.setdefault("automation", {"max_fix_rounds": 3})
        automation["fix_rounds"] = 0
        automation["last_signature"] = None
        automation["oscillation_detected"] = False
        automation["last_blocker_signature"] = None
        automation["repeat_blocker_count"] = 0
        automation["host_issue_history"] = []


def inspect_and_update(run_root: Path, state: dict[str, Any]) -> dict[str, Any]:
    project_root = Path(state["project_root"]).resolve(strict=True) if state.get("project_root") else None
    ledger_dir = Path(state["ledger_dir"]).resolve(strict=True) if state.get("ledger_dir") else None
    candidate_path = Path(state["current_candidate"]["path"])
    candidate_changed = False
    candidate_missing = not candidate_path.exists()
    if not candidate_missing:
        current_hash = sha256_file(candidate_path)
        candidate_changed = current_hash != state["current_candidate"]["sha256"]
        if candidate_changed:
            # A native Office save invalidates all evidence. Capture the changed
            # bytes as a new immutable candidate so later tool actions never
            # write back to the externally modified file.
            captured_preflight = preflight_pptx(candidate_path)
            timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
            stem = Path(state["source"]["path"]).stem
            directory = state_dir(run_root, create=True) / "candidates"
            destination = directory / f"{stem}__gorden-{timestamp}-{current_hash[:8]}-external.pptx"
            counter = 1
            while destination.exists():
                destination = directory / f"{stem}__gorden-{timestamp}-{current_hash[:8]}-external-{counter:02d}.pptx"
                counter += 1
            _exclusive_candidate_copy(candidate_path, destination)
            if sha256_file(destination) != current_hash:
                raise CoreError("external_save_capture_failed", "captured native save hash mismatch")
            immutable_snapshot = capture_immutable_version(
                run_root,
                destination,
                expected_sha256=current_hash,
            )
            version = len(state.get("version_chain", []))
            captured = {
                **captured_preflight,
                "path": str(destination),
                "kind": "external_save",
                "version": version,
                "captured_from": str(candidate_path),
                "created_at": now_iso(),
            }
            state["current_candidate"] = captured
            state["version_chain"].append({
                "version": version, "kind": "external_save", "path": str(immutable_snapshot),
                "candidate_path": str(destination),
                "sha256": current_hash, "captured_from": str(candidate_path), "created_at": captured["created_at"],
            })
            candidate_path = destination
    for page in state.get("current_candidate", {}).get("pages", []):
        state.setdefault("pages", {}).setdefault(str(page), _missing_page_state(int(page)))
    current = scan_inputs(
        run_root=run_root,
        project_root=project_root,
        ledger_dir=ledger_dir,
        previous=state.get("file_cache", {}),
        current_candidate=candidate_path if candidate_path.exists() else None,
        excluded_paths=[Path(item) for item in state.get("control_paths", []) if isinstance(item, str)],
        excluded_path_hashes=state.get("control_path_hashes", {}),
    )
    changes = compare_cache(state.get("file_cache", {}), current)
    if candidate_missing:
        changes.append({"path_key": "current_candidate", "change": "removed", "page": None, "role": "pptx"})
    elif candidate_changed and not any(item["role"] == "pptx" and item["change"] == "modified" for item in changes):
        changes.append({"path_key": "current_candidate", "change": "modified", "page": None, "role": "pptx"})
    changed_ledger_pages = {
        int(item["page"]) for item in changes
        if item.get("role") == "ledger" and item.get("page") is not None
    }
    refresh_legacy_pages(state, ledger_dir, changed_ledger_pages=changed_ledger_pages)
    invalidating_changes = [item for item in changes if item.get("role") != "ledger"]
    if invalidating_changes:
        invalidate_state(state, invalidating_changes, reason="input_or_candidate_changed")
    else:
        digest = state.get("current_candidate", {}).get("sha256")
        dual_intact = (
            state.get("technical_b9", {}).get("status") == "passed"
            and state.get("technical_b9", {}).get("candidate_sha256") == digest
            and state.get("cross_host", {}).get("status") == "passed"
            and state.get("cross_host", {}).get("candidate_sha256") == digest
            and all(
                state.get("hosts", {}).get(host, {}).get("status") == "passed"
                and state.get("hosts", {}).get(host, {}).get("candidate_sha256") == digest
                for host in ("wps", "powerpoint")
            )
        )
        state["ready_for_user_acceptance"] = bool(dual_intact and all_pre_b9_gates_passed(state))
        if not state["ready_for_user_acceptance"] and state.get("user_acceptance", {}).get("status") == "accepted":
            queue_legacy_revocation(state, reason="ledger_or_gate_changed")
            state["user_acceptance"] = {
                "status": "pending",
                "candidate_sha256": digest,
                "invalidated_by": "ledger_or_gate_changed",
            }
            for page in state.get("pages", {}).values():
                for gate in ("B9a", "B9b"):
                    page.setdefault("gates", {})[gate] = {
                        "status": "pending",
                        "source": "invalidation",
                        "reason": "ledger_or_gate_changed",
                    }
            state["allowed_for_final_merge"] = False
    state["file_cache"] = current
    state["last_inspection"] = {"time": now_iso(), "changed": bool(changes), "changes": changes[:100]}
    return {"status": "changed" if changes else "no_change", "changes": changes}


def invalidate_for_patch(state: dict[str, Any], pages: list[int], candidate: dict[str, Any]) -> None:
    state["current_candidate"] = candidate
    changes = [{"path_key": "patch", "change": "modified", "page": page, "role": "layout"} for page in pages]
    invalidate_state(state, changes, reason="patch_applied")


def all_pre_b9_gates_passed(state: dict[str, Any]) -> bool:
    pages = state.get("pages", {})
    if not pages:
        return False
    for page in pages.values():
        for gate in GATES:
            if gate in {"B9", "B9a", "B9b"}:
                continue
            if page.get("gates", {}).get(gate, {}).get("status") != "passed":
                return False
    return True


def set_host_validation(state: dict[str, Any], host: str, result: dict[str, Any], *, candidate_sha256: str) -> None:
    queue_legacy_revocation(state, reason="native_validation_replaced")
    status = result.get("status", "blocked")
    compact_result = {
        key: result[key]
        for key in (
            "schema_version", "host", "status", "candidate_sha256", "pptx_sha256",
            "preview_path", "preview_sha256", "b9", "b9_evidence", "unsupported_critical",
            "critical_unsupported", "host_version", "capability_fingerprint",
            "backend_id", "runtime_ready", "functional_capabilities_verified",
            "functional_evidence_sha256", "functional_evidence_schema_version",
            "functional_evidence_suite_id", "framing_verified", "fixture_run_gate_passed",
        )
        if key in result
    }
    if result.get("blockers"):
        compact_result["blockers"] = list(result["blockers"])[:20]
    state["hosts"][host] = {
        "status": "passed" if status == "passed" else status,
        "candidate_sha256": candidate_sha256,
        "validated_at": now_iso(),
        "result": compact_result,
    }
    state["technical_b9"] = {"status": "pending", "candidate_sha256": candidate_sha256}
    state["ready_for_user_acceptance"] = False
    state["allowed_for_final_merge"] = False


def finalize_dual_host_validation(
    state: dict[str, Any],
    comparison: dict[str, Any],
    *,
    candidate_sha256: str,
) -> bool:
    both_pass = all(
        state["hosts"].get(name, {}).get("status") == "passed"
        and state["hosts"].get(name, {}).get("candidate_sha256") == candidate_sha256
        for name in ("wps", "powerpoint")
    )
    comparison_pass = (
        comparison.get("status") == "passed"
        and comparison.get("candidate_sha256") == candidate_sha256
    )
    state["cross_host"] = {
        "status": "passed" if both_pass and comparison_pass else "blocked",
        "candidate_sha256": candidate_sha256,
        "compared_at": now_iso(),
        "mismatch_count": comparison.get("mismatch_count"),
        "mismatches": list(comparison.get("mismatches") or [])[:50],
    }
    if both_pass and comparison_pass:
        state["technical_b9"] = {
            "status": "passed",
            "candidate_sha256": candidate_sha256,
            "validated_at": now_iso(),
        }
        for page in state.get("pages", {}).values():
            page.setdefault("gates", {})["B9"] = {
                "status": "passed",
                "source": "dual_host_validation",
                "candidate_sha256": candidate_sha256,
            }
        state["ready_for_user_acceptance"] = all_pre_b9_gates_passed(state)
        automation = state.setdefault("automation", {})
        automation["fix_rounds"] = 0
        automation["last_blocker_signature"] = None
        automation["repeat_blocker_count"] = 0
        automation["host_issue_history"] = []
    else:
        state["technical_b9"] = {"status": "pending", "candidate_sha256": candidate_sha256}
        state["ready_for_user_acceptance"] = False
    state["allowed_for_final_merge"] = False
    return bool(both_pass and comparison_pass)


def record_validation_blockers(
    state: dict[str, Any],
    *,
    candidate_sha256: str,
    host_results: dict[str, Any],
    comparison: dict[str, Any] | None = None,
) -> dict[str, Any]:
    summary = {
        "candidate_sha256": candidate_sha256,
        "hosts": {
            host: {
                "status": result.get("status"),
                "codes": sorted(
                    str(item.get("code") if isinstance(item, dict) else item)
                    for item in (result.get("blockers") or [])
                ),
            }
            for host, result in sorted(host_results.items())
        },
        "cross_host": {
            "status": (comparison or {}).get("status"),
            "fields": sorted(
                str(item.get("field"))
                for item in ((comparison or {}).get("mismatches") or [])
                if isinstance(item, dict)
            ),
        },
    }
    signature_payload = {key: summary[key] for key in ("hosts", "cross_host")}
    signature = hashlib.sha256(
        json.dumps(signature_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    automation = state.setdefault("automation", {})
    previous = automation.get("last_blocker_signature")
    repeat = int(automation.get("repeat_blocker_count", 0)) + 1 if previous == signature else 1
    automation["last_blocker_signature"] = signature
    automation["repeat_blocker_count"] = repeat
    history = list(automation.get("host_issue_history") or [])
    history.append({"time": now_iso(), "signature": signature, "summary": summary})
    automation["host_issue_history"] = history[-6:]
    signatures = [item.get("signature") for item in automation["host_issue_history"]]
    oscillation = len(signatures) >= 3 and signatures[-1] == signatures[-3] != signatures[-2]
    if oscillation:
        automation["oscillation_detected"] = True
    return {
        "signature": signature,
        "repeat_count": repeat,
        "repeated_blocker_stop": repeat >= 3,
        "oscillation_detected": oscillation,
    }


def candidate_version_record(path: Path, preflight: dict[str, Any], *, source_sha256: str, host: str, pages: list[int], version: int) -> dict[str, Any]:
    return {
        **preflight,
        "version": version,
        "kind": "patch",
        "source_sha256": source_sha256,
        "write_host": host,
        # preflight.pages is the authoritative full-deck page range.  The
        # patch subset is useful provenance, but must never replace it.
        "touched_pages": sorted(set(pages)),
        "created_at": now_iso(),
    }


def _snapshot_identity(result: os.stat_result) -> tuple[int, ...]:
    return (
        result.st_dev,
        result.st_ino,
        result.st_size,
        result.st_mtime_ns,
        result.st_ctime_ns,
        result.st_mode,
        result.st_uid,
    )


def _validate_immutable_snapshot(path: Path, *, expected_sha256: str) -> None:
    """Bind one recovery snapshot to its path, metadata, and actual bytes.

    The cache is only a content-hash cache. Every validation still performs
    no-follow lstat/open/fstat/path checks. A cache entry is reusable only when
    device, inode, size, mtime, ctime, mode, owner, and lexical path all match,
    so chmod/write/replace operations force a fresh hash or fail closed.
    """
    try:
        before = os.lstat(path)
    except FileNotFoundError as exc:
        raise CoreError(
            "version_snapshot_missing",
            "immutable version snapshot is missing",
            details=str(path),
        ) from exc
    if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode):
        raise CoreError(
            "unsafe_version_snapshot",
            "immutable version snapshot must be a regular non-symlink file",
            details=str(path),
        )
    if before.st_uid != os.geteuid():
        raise CoreError(
            "unsafe_version_snapshot",
            "immutable version snapshot must be owned by the current user",
            details={"path": str(path), "owner_uid": before.st_uid, "expected_uid": os.geteuid()},
        )
    if stat.S_IMODE(before.st_mode) != 0o400:
        raise CoreError(
            "unsafe_version_snapshot",
            "immutable version snapshot permissions must be exactly mode 0400",
            details={"path": str(path), "mode": oct(stat.S_IMODE(before.st_mode))},
        )

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise CoreError(
            "unsafe_version_snapshot",
            f"cannot securely open immutable version snapshot: {exc}",
            details=str(path),
        ) from exc
    before_identity = _snapshot_identity(before)
    cache_key = (str(path), *before_identity)
    try:
        opened = os.fstat(descriptor)
        if _snapshot_identity(opened) != before_identity:
            raise CoreError(
                "version_snapshot_changed",
                "immutable version snapshot changed before validation",
                details=str(path),
            )
        actual_sha256 = _SNAPSHOT_HASH_CACHE.get(cache_key)
        if actual_sha256 is None:
            digest = hashlib.sha256()
            while chunk := os.read(descriptor, 1024 * 1024):
                digest.update(chunk)
            actual_sha256 = digest.hexdigest()
        final_descriptor = os.fstat(descriptor)
    except OSError as exc:
        raise CoreError(
            "version_snapshot_changed",
            f"immutable version snapshot could not be validated: {exc}",
            details=str(path),
        ) from exc
    finally:
        os.close(descriptor)

    try:
        final_path = os.lstat(path)
    except FileNotFoundError as exc:
        raise CoreError(
            "version_snapshot_changed",
            "immutable version snapshot disappeared during validation",
            details=str(path),
        ) from exc
    if (
        _snapshot_identity(final_descriptor) != before_identity
        or _snapshot_identity(final_path) != before_identity
        or stat.S_ISLNK(final_path.st_mode)
        or not stat.S_ISREG(final_path.st_mode)
    ):
        raise CoreError(
            "version_snapshot_changed",
            "immutable version snapshot changed during validation",
            details=str(path),
        )
    if actual_sha256 != expected_sha256:
        raise CoreError(
            "version_snapshot_hash_mismatch",
            "immutable version snapshot hash does not match its version record",
            details={"path": str(path), "expected": expected_sha256, "actual": actual_sha256},
        )
    _SNAPSHOT_HASH_CACHE[cache_key] = actual_sha256
    _SNAPSHOT_HASH_CACHE.move_to_end(cache_key)
    while len(_SNAPSHOT_HASH_CACHE) > _SNAPSHOT_HASH_CACHE_LIMIT:
        _SNAPSHOT_HASH_CACHE.popitem(last=False)


def _validate_version_chain(
    value: dict[str, Any],
    *,
    requested_run_root: Path | None,
) -> None:
    chain = value.get("version_chain")
    if (
        not isinstance(chain, list)
        or not chain
        or len(chain) > MAX_VERSION_CHAIN_RECORDS
    ):
        raise CoreError(
            "invalid_state",
            f"state.version_chain must contain 1-{MAX_VERSION_CHAIN_RECORDS} records",
        )

    try:
        recorded_root = Path(value["run_root"]).expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise CoreError("invalid_state", "state.run_root cannot be resolved", details=str(value.get("run_root"))) from exc
    if requested_run_root is not None:
        try:
            requested_root = requested_run_root.expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise CoreError("invalid_state", "requested run root cannot be resolved", details=str(requested_run_root)) from exc
        if recorded_root != requested_root:
            raise CoreError("state_run_root_mismatch", "state run_root does not match requested run root")
        recorded_root = requested_root

    managed = state_dir(recorded_root, create=False)
    versions = ensure_managed_child_dir(managed, "versions", create=False)
    previous_sha256: str | None = None
    for index, record in enumerate(chain):
        if not isinstance(record, dict):
            raise CoreError("invalid_version_chain", f"state.version_chain[{index}] must be an object")
        version = record.get("version")
        if isinstance(version, bool) or not isinstance(version, int) or version != index:
            raise CoreError(
                "invalid_version_chain",
                f"state.version_chain[{index}].version must equal its zero-based position",
            )
        kind = record.get("kind")
        if kind not in {"baseline", "patch", "external_save"}:
            raise CoreError("invalid_version_chain", f"state.version_chain[{index}].kind is invalid")
        digest = record.get("sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise CoreError("invalid_version_chain", f"state.version_chain[{index}].sha256 is invalid")
        if not isinstance(record.get("candidate_path"), str) or not record["candidate_path"]:
            raise CoreError("invalid_version_chain", f"state.version_chain[{index}].candidate_path is invalid")
        if not isinstance(record.get("created_at"), str) or not record["created_at"]:
            raise CoreError("invalid_version_chain", f"state.version_chain[{index}].created_at is invalid")

        expected_path = versions / f"{digest}.pptx"
        if record.get("path") != str(expected_path):
            raise CoreError(
                "invalid_version_chain",
                f"state.version_chain[{index}].path must be the exact content-addressed snapshot path",
                details={"expected": str(expected_path), "actual": record.get("path")},
            )
        _validate_immutable_snapshot(expected_path, expected_sha256=digest)

        if index == 0:
            source = value["source"]
            if (
                kind != "baseline"
                or digest != source.get("sha256")
                or record["candidate_path"] != source.get("path")
            ):
                raise CoreError(
                    "invalid_version_chain",
                    "the first version record must exactly bind the source baseline",
                )
        elif kind == "baseline":
            raise CoreError("invalid_version_chain", "baseline is only valid as version zero")

        if kind == "patch":
            source_sha256 = record.get("source_sha256")
            if source_sha256 != previous_sha256:
                raise CoreError(
                    "invalid_version_chain",
                    f"state.version_chain[{index}].source_sha256 must bind the previous version",
                )
            if record.get("write_host") not in {"wps", "powerpoint"}:
                raise CoreError("invalid_version_chain", f"state.version_chain[{index}].write_host is invalid")
        elif kind == "external_save":
            if not isinstance(record.get("captured_from"), str) or not record["captured_from"]:
                raise CoreError("invalid_version_chain", f"state.version_chain[{index}].captured_from is invalid")
        previous_sha256 = digest

    current = value["current_candidate"]
    last = chain[-1]
    if (
        isinstance(current.get("version"), bool)
        or not isinstance(current.get("version"), int)
        or current.get("version") != last["version"]
        or current.get("kind") != last["kind"]
        or current.get("sha256") != last["sha256"]
        or current.get("path") != last["candidate_path"]
    ):
        raise CoreError(
            "invalid_version_chain",
            "the last version record must exactly bind current_candidate",
        )
    for key in ("source_sha256", "write_host", "pages", "touched_pages", "created_at", "captured_from"):
        if key in last and key in current and last.get(key) != current.get(key):
            raise CoreError(
                "invalid_version_chain",
                f"the last version record and current_candidate disagree on {key}",
            )
    required_current_provenance = {
        "patch": ("source_sha256", "write_host", "pages", "touched_pages", "created_at"),
        "external_save": ("captured_from", "created_at"),
    }.get(last["kind"], ())
    if any(key not in current or key not in last for key in required_current_provenance):
        raise CoreError(
            "invalid_version_chain",
            "the last version record and current_candidate have incomplete provenance",
        )


def validate_state(value: Any, *, run_root: Path | None = None) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("schema_version") != STATE_SCHEMA:
        raise CoreError("unsupported_state", "state.v1.json has an unsupported schema")
    required_mappings = ("source", "current_candidate", "pages", "hosts", "technical_b9", "user_acceptance", "automation", "metrics")
    for key in required_mappings:
        if not isinstance(value.get(key), dict):
            raise CoreError("invalid_state", f"state.{key} must be an object")
    if not isinstance(value.get("run_root"), str) or not value["run_root"]:
        raise CoreError("invalid_state", "state.run_root must be a non-empty path")
    host_backends = value.get("host_backends")
    if host_backends is not None:
        if not isinstance(host_backends, dict) or set(host_backends) != {"wps"}:
            raise CoreError("invalid_state", "state.host_backends must contain exactly wps")
        wps_backend = host_backends.get("wps")
        if not isinstance(wps_backend, dict) or set(wps_backend) != {
            "backend_id", "functional_evidence_path", "functional_evidence_sha256"
        }:
            raise CoreError("invalid_state", "state.host_backends.wps is invalid")
        backend_id = wps_backend.get("backend_id")
        evidence_path = wps_backend.get("functional_evidence_path")
        evidence_sha = wps_backend.get("functional_evidence_sha256")
        if backend_id not in {
            "gorden.wps.wpscli-kexecutor.v1",
            "gorden.wps.taskpane-filemailbox.v1",
        }:
            raise CoreError("invalid_state", "state WPS backend is not allowlisted")
        if backend_id == "gorden.wps.wpscli-kexecutor.v1":
            if evidence_path is not None or evidence_sha is not None:
                raise CoreError("invalid_state", "WPSCLI state cannot bind Add-in evidence")
        elif not (
            (evidence_path is None and evidence_sha is None)
            or (
                isinstance(evidence_path, str)
                and Path(evidence_path).is_absolute()
                and isinstance(evidence_sha, str)
                and re.fullmatch(r"[0-9a-f]{64}", evidence_sha)
            )
        ):
            raise CoreError("invalid_state", "WPS Add-in evidence binding is invalid")
    audit_seq = value.get("audit_seq")
    committed_event = value.get("last_committed_event")
    if (
        isinstance(audit_seq, bool)
        or not isinstance(audit_seq, int)
        or audit_seq < 0
        or audit_seq > (2**63 - 1)
    ):
        raise CoreError("invalid_state", "state.audit_seq must be a non-negative 63-bit integer")
    if audit_seq == 0:
        if committed_event is not None:
            raise CoreError("invalid_state", "state.last_committed_event must be null when audit_seq is zero")
    else:
        validated_event = validate_committed_event(committed_event)
        if validated_event["audit_seq"] != audit_seq:
            raise CoreError("invalid_state", "state audit sequence does not match its committed event")
    for key in ("source", "current_candidate"):
        artifact = value[key]
        if not isinstance(artifact.get("path"), str):
            raise CoreError("invalid_state", f"state.{key}.path is required")
        digest = artifact.get("sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise CoreError("invalid_state", f"state.{key}.sha256 is invalid")
        pages = artifact.get("pages")
        slide_count = artifact.get("slide_count")
        if (
            isinstance(slide_count, bool)
            or not isinstance(slide_count, int)
            or slide_count < 1
            or pages != list(range(1, slide_count + 1))
        ):
            raise CoreError("invalid_state", f"state.{key} must bind the authoritative PPTX page range")
    _validate_version_chain(value, requested_run_root=run_root)
    control_paths = value.get("control_paths")
    control_hashes = value.get("control_path_hashes")
    if (
        not isinstance(control_paths, list)
        or any(not isinstance(item, str) or not item for item in control_paths)
        or len(control_paths) != len(set(control_paths))
        or not isinstance(control_hashes, dict)
        or set(control_hashes) != set(control_paths)
        or any(not isinstance(item, str) or not re.fullmatch(r"[0-9a-f]{64}", item) for item in control_hashes.values())
    ):
        raise CoreError("invalid_state", "state control artifact bindings are invalid")
    if set(value["hosts"]) != {"wps", "powerpoint"}:
        raise CoreError("invalid_state", "state.hosts must contain exactly wps and powerpoint")
    for host in ("wps", "powerpoint"):
        if not isinstance(value["hosts"].get(host), dict) or not isinstance(value["hosts"][host].get("status"), str):
            raise CoreError("invalid_state", f"state.hosts.{host} is invalid")
    authoritative_pages = value["current_candidate"]["pages"]
    expected_page_keys = {str(page) for page in authoritative_pages}
    if set(value["pages"]) != expected_page_keys:
        raise CoreError("invalid_state", "state.pages must cover the authoritative PPTX page range exactly")
    for page in authoritative_pages:
        page_state = value["pages"].get(str(page))
        if not isinstance(page_state, dict) or page_state.get("page") != page:
            raise CoreError("invalid_state", f"state.pages.{page} has an invalid page identity")
    for key in ("ready_for_user_acceptance", "allowed_for_final_merge"):
        if not isinstance(value.get(key), bool):
            raise CoreError("invalid_state", f"state.{key} must be boolean")
    if value.get("allowed_for_final_merge") is True:
        digest = value.get("current_candidate", {}).get("sha256")
        acceptance = value.get("user_acceptance", {})
        acceptance_evidence = acceptance.get("evidence")
        page_status_artifacts = acceptance.get("page_status_artifacts", [])
        artifact_pages = [
            item.get("page") for item in page_status_artifacts
            if isinstance(item, dict)
        ] if isinstance(page_status_artifacts, list) else []
        if (
            acceptance.get("status") != "accepted"
            or acceptance.get("candidate_sha256") != digest
            or not isinstance(acceptance_evidence, dict)
            or not isinstance(acceptance_evidence.get("path"), str)
            or not isinstance(acceptance_evidence.get("sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", acceptance_evidence["sha256"])
            or not isinstance(page_status_artifacts, list)
            or len(artifact_pages) != len(page_status_artifacts)
            or len(artifact_pages) != len(set(artifact_pages))
            or any(page not in authoritative_pages for page in artifact_pages)
            or value.get("ready_for_user_acceptance") is not True
            or value.get("technical_b9", {}).get("status") != "passed"
            or value.get("technical_b9", {}).get("candidate_sha256") != digest
            or value.get("cross_host", {}).get("status") != "passed"
            or value.get("cross_host", {}).get("candidate_sha256") != digest
            or any(
                value.get("hosts", {}).get(host, {}).get("status") != "passed"
                or value.get("hosts", {}).get(host, {}).get("candidate_sha256") != digest
                for host in ("wps", "powerpoint")
            )
            or any(
                page.get("gates", {}).get(gate, {}).get("status") != "passed"
                or page.get("gates", {}).get(gate, {}).get("candidate_sha256") != digest
                for page in value.get("pages", {}).values()
                for gate in ("B9", "B9a", "B9b")
            )
            or any(
                page.get("gates", {}).get(gate, {}).get("status") != "passed"
                for page in value.get("pages", {}).values()
                for gate in GATES[: GATES.index("B9") + 1]
            )
        ):
            raise CoreError("unsafe_state", "merge permission requires exact-hash user acceptance and B9a/B9b closure")
    return value
