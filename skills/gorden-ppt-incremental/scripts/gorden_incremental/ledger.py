from __future__ import annotations

import copy
import hashlib
import os
import re
import stat
from pathlib import Path
from typing import Any

from .io_utils import CoreError, atomic_write_bytes, ensure_within, json_bytes, now_iso, read_json


GATES = ["B0", "B0a", "B1", "B2", "B3", "B4", "B5", "B5a", "B5b", "B6", "B7", "B7a", "B7b", "B8", "B9", "B9a", "B9b"]
STAGE_KEYS = ("b_stages", "b0_b9", "B0_B9", "b_steps")
PAGE_RE = re.compile(r"(?:page|slide)[-_ ]?0*(\d+)|第\s*0*(\d+)\s*页", re.IGNORECASE)


def _regular_file_snapshot(path: Path, *, max_bytes: int) -> tuple[bytes, tuple[int, int, int, int, int]]:
    """Read a non-symlink file while pinning the lstat/open identity."""
    lexical = Path(os.path.abspath(os.fspath(path.expanduser())))
    info = os.lstat(lexical)
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise CoreError("unsafe_page_status", "page-status target must remain a regular non-symlink file")
    if info.st_size > max_bytes:
        raise CoreError("json_too_large", "page-status file exceeds 4 MiB")
    fd = os.open(lexical, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(fd)
        identity = (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns)
        expected = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        if identity != expected:
            raise CoreError("page_status_changed", "page-status target changed while it was being read")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, min(1024 * 1024, max_bytes + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > max_bytes:
                raise CoreError("json_too_large", "page-status file exceeds 4 MiB")
        return b"".join(chunks), identity
    finally:
        os.close(fd)


def normalize_gate_name(value: Any) -> str | None:
    text = str(value).strip().replace("_", "")
    match = re.fullmatch(r"[bB](\d+)([a-zA-Z]?)", text)
    if not match:
        return None
    return f"B{int(match.group(1))}{match.group(2).lower()}"


def _status_from_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "passed" if value else "failed"
    if value is None:
        return "unknown"
    if isinstance(value, (int, float)) and value in (0, 1):
        return "passed" if value else "failed"
    text = str(value).strip().lower()
    if not text:
        return "unknown"
    if any(token in text for token in (
        "not passed", "not pass", "not complete", "incomplete", "not approved",
        "not accepted", "unapproved", "unaccepted", "denied", "fail", "failed",
        "返工", "rework", "reject", "error", "未通过", "没有通过", "不通过",
        "没通过", "未完成", "没有完成", "不接受", "未验收",
    )):
        return "failed"
    if any(token in text for token in ("pending", "待", "未开始", "in_progress", "blocked")):
        return "pending"
    if any(token in text for token in ("pass", "passed", "complete", "approved", "accepted", "通过", "完成")):
        return "passed"
    return "unknown"


def normalize_status(value: Any) -> str:
    if not isinstance(value, dict):
        return _status_from_scalar(value)
    signals: list[str] = []
    for key in ("passed", "pass", "status", "result", "state"):
        if key in value:
            signals.append(_status_from_scalar(value[key]))
    known = {item for item in signals if item != "unknown"}
    if len(known) > 1:
        return "unknown"
    if known:
        return next(iter(known))
    return "unknown"


def _page_from_filename(path: Path) -> int | None:
    match = PAGE_RE.search(path.name)
    if not match:
        return None
    return int(match.group(1) or match.group(2))


def normalize_legacy_ledger(data: dict[str, Any], *, source_path: Path | None = None) -> dict[str, Any]:
    page_value = data.get("page_number", data.get("page"))
    if page_value is None and source_path is not None:
        page_value = _page_from_filename(source_path)
    try:
        page = int(str(page_value).strip())
        if page < 1:
            raise ValueError
    except (TypeError, ValueError):
        raise CoreError("legacy_page_missing", "legacy ledger has no valid page/page_number", details=str(source_path or ""))

    gate_signals: dict[str, list[dict[str, str]]] = {gate: [] for gate in GATES}
    for key in STAGE_KEYS:
        mapping = data.get(key)
        if not isinstance(mapping, dict):
            continue
        for raw_gate, raw_value in mapping.items():
            gate = normalize_gate_name(raw_gate)
            if gate is None:
                continue
            if gate not in gate_signals:
                gate_signals[gate] = []
            gate_signals[gate].append({"source": key, "status": normalize_status(raw_value)})

    # Some ledgers store B9a/B9b outside the stage map.
    for raw_key in ("b9a", "B9a", "b9b", "B9b"):
        if raw_key in data:
            gate = normalize_gate_name(raw_key)
            if gate:
                gate_signals.setdefault(gate, []).append({"source": raw_key, "status": normalize_status(data[raw_key])})

    gates: dict[str, dict[str, Any]] = {}
    conflicts: list[str] = []
    for gate in GATES:
        signals = gate_signals.get(gate, [])
        statuses = {item["status"] for item in signals if item["status"] != "unknown"}
        if not signals:
            status = "unknown"
        elif len(statuses) > 1:
            status = "unknown"
            conflicts.append(gate)
        elif statuses:
            status = next(iter(statuses))
        else:
            status = "unknown"
        gates[gate] = {"status": status, "sources": signals}

    merge_signals: list[dict[str, Any]] = []
    for key in ("allowed_for_final_merge", "allow_final_merge"):
        if key in data:
            value = data[key]
            status = "passed" if value is True else "failed" if value is False else "unknown"
            merge_signals.append({"source": key, "status": status})
    merge_statuses = {item["status"] for item in merge_signals if item["status"] != "unknown"}
    merge_status = next(iter(merge_statuses)) if len(merge_statuses) == 1 else "unknown"
    if len(merge_statuses) > 1:
        conflicts.append("allowed_for_final_merge")

    return {
        "schema_version": "gorden.legacy_page.v1",
        "page": page,
        "source_path": str(source_path.resolve(strict=False)) if source_path else None,
        "gates": gates,
        "legacy_merge_permission": {"status": merge_status, "sources": merge_signals},
        "conflicts": sorted(set(conflicts)),
        "run_root": data.get("run_root"),
        "pptx": data.get("single_page_pptx"),
        "source_image": data.get("source_image"),
    }


def load_legacy_ledgers(directory: Path | None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    pages: dict[str, Any] = {}
    errors: list[dict[str, Any]] = []
    if directory is None:
        return pages, errors
    resolved = directory.resolve(strict=True)
    if not resolved.is_dir():
        raise CoreError("ledger_dir_not_directory", "ledger directory is not a directory", details=str(resolved))
    for path in sorted(resolved.glob("*.json")):
        try:
            data = read_json(path)
            if not isinstance(data, dict):
                raise CoreError("legacy_ledger_not_object", "legacy ledger root must be an object")
            normalized = normalize_legacy_ledger(data, source_path=path)
            key = str(normalized["page"])
            if key in pages:
                errors.append({"code": "duplicate_legacy_page", "page": int(key), "path": str(path)})
                # Conflicting duplicate records are not silently merged.
                pages[key]["duplicate_conflict"] = True
                for gate in pages[key]["gates"].values():
                    gate["status"] = "unknown"
            else:
                pages[key] = normalized
        except (CoreError, OSError) as exc:
            errors.append({"code": getattr(exc, "code", "legacy_read_failed"), "path": str(path), "message": str(exc)})
    return pages, errors


def find_ledger_dir(project_root: Path | None, run_root: Path, explicit: Path | None = None) -> Path | None:
    candidates: list[Path] = []
    if explicit is not None:
        candidates.append(explicit)
    if project_root is not None:
        candidates.append(project_root / "task_ledger" / "page_status")
    candidates.append(run_root / "task_ledger" / "page_status")
    for candidate in candidates:
        if candidate.exists() and candidate.is_dir() and not candidate.is_symlink():
            return candidate.resolve(strict=True)
    if explicit is not None:
        raise CoreError("ledger_dir_missing", "explicit ledger directory does not exist", details=str(explicit))
    return None


def page_from_path(path: str) -> int | None:
    match = PAGE_RE.search(path)
    if not match:
        return None
    return int(match.group(1) or match.group(2))


def prepare_explicit_acceptance_ledgers(
    paths: list[Path],
    *,
    allowed_roots: list[Path],
    allowed_pages: set[int],
    candidate_sha256: str,
    evidence_sha256: str,
    user_statement: str,
) -> list[dict[str, Any]]:
    """Validate every explicit ledger and build all updates before any write.

    Unknown top-level and nested fields are preserved. No directory scan or
    implicit newest-file selection is performed.
    """
    prepared: list[dict[str, Any]] = []
    seen: set[Path] = set()
    seen_pages: set[int] = set()
    recorded_at = now_iso()
    for path in paths:
        raw = path.expanduser()
        if raw.is_symlink():
            raise CoreError("unsafe_ledger_symlink", "explicit page-status file must not be a symlink")
        resolved = ensure_within(raw.resolve(strict=True), allowed_roots, label="page status")
        if resolved in seen:
            raise CoreError("duplicate_page_status", "the same page-status target was specified more than once")
        seen.add(resolved)
        if not resolved.is_file() or resolved.is_symlink() or resolved.suffix.lower() != ".json":
            raise CoreError("invalid_page_status", "explicit page-status target must be a regular JSON file")
        if resolved.stat().st_size > 4 * 1024 * 1024:
            raise CoreError("json_too_large", "page-status file exceeds 4 MiB")
        original_bytes, original_identity = _regular_file_snapshot(resolved, max_bytes=4 * 1024 * 1024)
        data = read_json(resolved, max_bytes=4 * 1024 * 1024)
        if not isinstance(data, dict):
            raise CoreError("legacy_ledger_not_object", "legacy ledger root must be an object")
        normalized = normalize_legacy_ledger(data, source_path=resolved)
        page = normalized["page"]
        if page not in allowed_pages:
            raise CoreError("page_status_out_of_range", "page-status target is outside the authoritative PPTX page range")
        if page in seen_pages:
            raise CoreError("duplicate_page_status_page", "multiple page-status targets identify the same page")
        seen_pages.add(page)
        updated = copy.deepcopy(data)
        existing = updated.get("gorden_incremental")
        merged = dict(existing) if isinstance(existing, dict) else {}
        merged.update({
            "schema_version": "gorden.legacy_acceptance.v1",
            "candidate_sha256": candidate_sha256,
            "user_acceptance": {
                "status": "accepted",
                "candidate_sha256": candidate_sha256,
                "statement": user_statement,
                "evidence_sha256": evidence_sha256,
                "recorded_at": recorded_at,
            },
            "allowed_for_final_merge": True,
        })
        updated["gorden_incremental"] = merged
        updated["B9a"] = {
            "status": "passed",
            "candidate_sha256": candidate_sha256,
            "source": "explicit_user_acceptance",
        }
        updated["B9b"] = {
            "status": "passed",
            "candidate_sha256": candidate_sha256,
            "source": "hash_closure",
        }
        # The controller state is the sole merge authority. Keeping the legacy
        # top-level boolean false prevents a crash between multiple ledger
        # writes and state commit from creating a fail-open partial grant.
        # Exact-hash permission remains available under gorden_incremental for
        # updated consumers that also verify state.v1.json.
        updated["allowed_for_final_merge"] = False
        updated_bytes = json_bytes(updated)
        if len(updated_bytes) > 4 * 1024 * 1024:
            raise CoreError("json_too_large", "updated page-status file would exceed 4 MiB")
        prepared.append({
            "path": resolved,
            "page": normalized["page"],
            "updated_at": recorded_at,
            "data": updated,
            "original_bytes": original_bytes,
            "original_sha256": hashlib.sha256(original_bytes).hexdigest(),
            "original_identity": original_identity,
            "updated_bytes": updated_bytes,
            "updated_sha256": hashlib.sha256(updated_bytes).hexdigest(),
            "committed": False,
        })
    return prepared


def prepare_explicit_revocation_ledgers(
    artifacts: list[dict[str, Any]],
    *,
    allowed_roots: list[Path],
    reason: str,
) -> list[dict[str, Any]]:
    """Prepare CAS-bound revocation of legacy merge permissions.

    Only the exact controller-written bytes recorded at acceptance time may be
    changed. A later manual edit is never overwritten.
    """
    prepared: list[dict[str, Any]] = []
    seen: set[Path] = set()
    recorded_at = now_iso()
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            raise CoreError("invalid_revocation_artifact", "page-status revocation binding is invalid")
        raw_path = artifact.get("path")
        page = artifact.get("page")
        expected_sha = artifact.get("sha256")
        if (
            not isinstance(raw_path, str)
            or isinstance(page, bool)
            or not isinstance(page, int)
            or not isinstance(expected_sha, str)
            or not re.fullmatch(r"[0-9a-f]{64}", expected_sha)
        ):
            raise CoreError("invalid_revocation_artifact", "page-status revocation binding is incomplete")
        raw = Path(raw_path).expanduser()
        if raw.is_symlink():
            raise CoreError("unsafe_ledger_symlink", "page-status revocation target must not be a symlink")
        resolved = ensure_within(raw.resolve(strict=True), allowed_roots, label="page status revocation")
        if resolved in seen:
            raise CoreError("duplicate_page_status", "duplicate page-status revocation target")
        seen.add(resolved)
        original_bytes, original_identity = _regular_file_snapshot(resolved, max_bytes=4 * 1024 * 1024)
        original_sha = hashlib.sha256(original_bytes).hexdigest()
        if original_sha != expected_sha:
            raise CoreError(
                "page_status_changed",
                "accepted page-status changed; refusing to overwrite newer content during revocation",
                details=str(resolved),
            )
        data = read_json(resolved, max_bytes=4 * 1024 * 1024)
        if not isinstance(data, dict):
            raise CoreError("legacy_ledger_not_object", "legacy ledger root must be an object")
        normalized = normalize_legacy_ledger(data, source_path=resolved)
        if normalized["page"] != page:
            raise CoreError("page_status_identity_changed", "page-status page identity changed after acceptance")
        updated = copy.deepcopy(data)
        existing = updated.get("gorden_incremental")
        merged = dict(existing) if isinstance(existing, dict) else {}
        previous_acceptance = merged.get("user_acceptance")
        merged.update({
            "allowed_for_final_merge": False,
            "user_acceptance": {
                "status": "invalidated",
                "reason": reason,
                "invalidated_at": recorded_at,
                "previous": previous_acceptance,
            },
        })
        updated["gorden_incremental"] = merged
        for gate in ("B9a", "B9b"):
            updated[gate] = {
                "status": "pending",
                "source": "gorden_incremental_invalidation",
                "reason": reason,
            }
        updated["allowed_for_final_merge"] = False
        updated_bytes = json_bytes(updated)
        if len(updated_bytes) > 4 * 1024 * 1024:
            raise CoreError("json_too_large", "revoked page-status file would exceed 4 MiB")
        prepared.append({
            "path": resolved,
            "page": page,
            "updated_at": recorded_at,
            "data": updated,
            "original_bytes": original_bytes,
            "original_sha256": original_sha,
            "original_identity": original_identity,
            "updated_bytes": updated_bytes,
            "updated_sha256": hashlib.sha256(updated_bytes).hexdigest(),
            "committed": False,
        })
    return prepared


def rollback_explicit_acceptance_ledgers(prepared: list[dict[str, Any]]) -> None:
    errors: list[str] = []
    for item in prepared:
        if item.get("committed") is not True:
            continue
        try:
            current_bytes, _ = _regular_file_snapshot(item["path"], max_bytes=4 * 1024 * 1024)
            if hashlib.sha256(current_bytes).hexdigest() != item["updated_sha256"]:
                raise CoreError(
                    "ledger_rollback_conflict",
                    "page-status changed after controller commit; refusing to overwrite the newer content",
                )
            atomic_write_bytes(item["path"], item["original_bytes"])
            item["committed"] = False
        except (CoreError, OSError) as exc:
            errors.append(f"{item['path']}: {exc}")
    if errors:
        raise CoreError("ledger_rollback_failed", "could not restore every page-status file", details=errors)


def commit_explicit_acceptance_ledgers(prepared: list[dict[str, Any]]) -> list[dict[str, Any]]:
    written: list[dict[str, Any]] = []
    try:
        for item in prepared:
            current_bytes, current_identity = _regular_file_snapshot(item["path"], max_bytes=4 * 1024 * 1024)
            if (
                current_identity != item["original_identity"]
                or hashlib.sha256(current_bytes).hexdigest() != item["original_sha256"]
            ):
                raise CoreError(
                    "page_status_changed",
                    "page-status changed after preparation; refusing to overwrite the newer content",
                    details=str(item["path"]),
                )
            atomic_write_bytes(item["path"], item["updated_bytes"])
            item["committed"] = True
            written.append(item)
            written_bytes, _ = _regular_file_snapshot(item["path"], max_bytes=4 * 1024 * 1024)
            if hashlib.sha256(written_bytes).hexdigest() != item["updated_sha256"]:
                raise CoreError("page_status_write_mismatch", "page-status write did not produce the prepared bytes")
    except (CoreError, OSError):
        rollback_explicit_acceptance_ledgers(written)
        raise
    return [
        {"path": str(item["path"]), "page": item["page"], "updated_at": item["updated_at"]}
        for item in prepared
    ]


def update_explicit_acceptance_ledger(
    path: Path,
    *,
    allowed_roots: list[Path],
    allowed_pages: set[int],
    candidate_sha256: str,
    evidence_sha256: str,
    user_statement: str,
) -> dict[str, Any]:
    prepared = prepare_explicit_acceptance_ledgers(
        [path],
        allowed_roots=allowed_roots,
        allowed_pages=allowed_pages,
        candidate_sha256=candidate_sha256,
        evidence_sha256=evidence_sha256,
        user_statement=user_statement,
    )
    return commit_explicit_acceptance_ledgers(prepared)[0]
