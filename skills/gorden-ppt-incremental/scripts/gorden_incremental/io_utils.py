from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import re
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping


MAX_EVENT_BYTES = 64 * 1024
COMMITTED_EVENT_KEYS = {
    "schema_version",
    "time",
    "event",
    "audit_seq",
    "event_id",
    "committed",
    "payload",
}
EVENT_ID_RE = re.compile(r"^[0-9a-f]{64}$")


class CoreError(RuntimeError):
    def __init__(self, code: str, message: str, *, details: Any = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

    def as_dict(self) -> dict[str, Any]:
        item: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.details is not None:
            item["details"] = self.details
        return item


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def resolve_path(path: str | os.PathLike[str], *, must_exist: bool = True) -> Path:
    candidate = Path(path).expanduser()
    if must_exist:
        return candidate.resolve(strict=True)
    return candidate.resolve(strict=False)


def ensure_within(path: Path, roots: list[Path] | tuple[Path, ...], *, label: str = "path") -> Path:
    resolved = path.expanduser().resolve(strict=False)
    for root in roots:
        root_resolved = root.expanduser().resolve(strict=False)
        if resolved == root_resolved or root_resolved in resolved.parents:
            return resolved
    raise CoreError("path_outside_allowed_roots", f"{label} is outside allowed roots", details=str(resolved))


def _managed_directory_stat(path: Path, *, owner_uid: int, label: str) -> os.stat_result:
    """Return an lstat result after enforcing the managed-directory contract."""
    try:
        result = os.lstat(path)
    except FileNotFoundError as exc:
        raise CoreError(
            "managed_directory_missing",
            f"{label} does not exist",
            details=str(path),
        ) from exc
    if stat.S_ISLNK(result.st_mode):
        raise CoreError(
            "unsafe_managed_symlink",
            f"{label} must not be a symlink",
            details=str(path),
        )
    if not stat.S_ISDIR(result.st_mode):
        raise CoreError(
            "unsafe_managed_type",
            f"{label} must be a directory",
            details=str(path),
        )
    if result.st_uid != owner_uid:
        raise CoreError(
            "unsafe_managed_owner",
            f"{label} is not owned by the expected user",
            details={"path": str(path), "expected_uid": owner_uid, "actual_uid": result.st_uid},
        )
    return result


def _validate_child_component(part: str) -> str:
    if not isinstance(part, str) or not part or part in {".", ".."}:
        raise CoreError("invalid_managed_component", "managed directory component is invalid", details=repr(part))
    if os.path.isabs(part) or os.sep in part or (os.altsep and os.altsep in part):
        raise CoreError(
            "invalid_managed_component",
            "managed directory components must be single relative names",
            details=part,
        )
    return part


def ensure_managed_child_dir(
    parent: Path,
    *parts: str,
    create: bool = True,
    mode: int = 0o700,
    owner_uid: int | None = None,
) -> Path:
    """Safely resolve or create a directory chain below a trusted parent.

    The parent and every child are checked with ``lstat`` for type, ownership,
    and symlink substitution.  Each child is then opened relative to the pinned
    parent file descriptor with ``O_NOFOLLOW`` where supported, closing the
    usual lstat-to-open race for the managed portion of the path.

    ``parts`` deliberately accepts only one path component at a time.  Callers
    cannot smuggle absolute paths, separators, or ``..`` through this helper.
    """
    expected_uid = os.geteuid() if owner_uid is None else owner_uid
    if expected_uid < 0:
        raise CoreError("invalid_managed_owner", "owner_uid must be non-negative")

    lexical_parent = Path(os.path.abspath(os.fspath(Path(parent).expanduser())))
    parent_stat = _managed_directory_stat(
        lexical_parent,
        owner_uid=expected_uid,
        label="managed parent directory",
    )
    open_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        directory_fd = os.open(lexical_parent, open_flags)
    except OSError as exc:
        raise CoreError(
            "unsafe_managed_directory",
            f"cannot securely open managed parent: {exc}",
            details=str(lexical_parent),
        ) from exc
    try:
        opened_stat = os.fstat(directory_fd)
        if (opened_stat.st_dev, opened_stat.st_ino) != (parent_stat.st_dev, parent_stat.st_ino):
            raise CoreError(
                "managed_directory_changed",
                "managed parent changed during validation",
                details=str(lexical_parent),
            )

        current = lexical_parent
        for raw_part in parts:
            part = _validate_child_component(raw_part)
            child = current / part
            try:
                child_stat = os.lstat(part, dir_fd=directory_fd)
            except FileNotFoundError:
                if not create:
                    raise CoreError(
                        "managed_directory_missing",
                        "managed child directory does not exist",
                        details=str(child),
                    )
                try:
                    os.mkdir(part, mode=mode, dir_fd=directory_fd)
                except FileExistsError:
                    # Another process won the creation race; validate its result.
                    pass
                except OSError as exc:
                    raise CoreError(
                        "managed_directory_create_failed",
                        f"cannot create managed child directory: {exc}",
                        details=str(child),
                    ) from exc
                child_stat = os.lstat(part, dir_fd=directory_fd)

            if stat.S_ISLNK(child_stat.st_mode):
                raise CoreError(
                    "unsafe_managed_symlink",
                    "managed child directory must not be a symlink",
                    details=str(child),
                )
            if not stat.S_ISDIR(child_stat.st_mode):
                raise CoreError(
                    "unsafe_managed_type",
                    "managed child path must be a directory",
                    details=str(child),
                )
            if child_stat.st_uid != expected_uid:
                raise CoreError(
                    "unsafe_managed_owner",
                    "managed child directory is not owned by the expected user",
                    details={"path": str(child), "expected_uid": expected_uid, "actual_uid": child_stat.st_uid},
                )

            try:
                child_fd = os.open(part, open_flags, dir_fd=directory_fd)
            except OSError as exc:
                raise CoreError(
                    "unsafe_managed_directory",
                    f"cannot securely open managed child: {exc}",
                    details=str(child),
                ) from exc
            opened_child_stat = os.fstat(child_fd)
            if (opened_child_stat.st_dev, opened_child_stat.st_ino) != (child_stat.st_dev, child_stat.st_ino):
                os.close(child_fd)
                raise CoreError(
                    "managed_directory_changed",
                    "managed child changed during validation",
                    details=str(child),
                )
            os.close(directory_fd)
            directory_fd = child_fd
            current = child
        return current
    finally:
        os.close(directory_fd)


def _safe_write_parent(parent: Path) -> Path:
    """Create a legacy-compatible parent, then enforce the leaf safety contract."""
    lexical = Path(os.path.abspath(os.fspath(parent.expanduser())))
    try:
        os.lstat(lexical)
    except FileNotFoundError:
        # Preserve the atomic-write API for callers that historically supplied
        # a missing parent. Managed controller paths are created through the
        # stricter ensure_managed_child_dir helper before reaching this branch.
        lexical.mkdir(mode=0o700, parents=True, exist_ok=True)
    return ensure_managed_child_dir(lexical, create=False)


def state_dir(run_root: Path, *, create: bool = False) -> Path:
    root = run_root.resolve(strict=True)
    target = root / ".gorden-incremental"
    if create:
        target = ensure_managed_child_dir(root, ".gorden-incremental", create=True)
        for name in ("candidates", "native", "work", "versions"):
            ensure_managed_child_dir(target, name, create=True)
    elif target.is_symlink():
        raise CoreError("unsafe_state_symlink", "state directory must not be a symlink", details=str(target))
    elif target.exists():
        ensure_managed_child_dir(target, create=False)
    return target


def json_bytes(value: Any, *, pretty: bool = True) -> bytes:
    if pretty:
        text = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    else:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    return text.encode("utf-8")


def _strict_json_bytes(value: Any) -> bytes:
    """Return canonical JSON bytes, rejecting non-JSON and non-finite values."""

    try:
        encoded = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        normalized = json.loads(encoded.decode("utf-8"))
    except (TypeError, ValueError, UnicodeError, json.JSONDecodeError) as exc:
        raise CoreError(
            "invalid_committed_event",
            f"committed audit event is not strict JSON: {exc}",
        ) from exc
    if normalized != value:
        raise CoreError(
            "invalid_committed_event",
            "committed audit event changes when normalized as JSON",
        )
    return encoded


def _committed_event_id(value: Mapping[str, Any]) -> str:
    material = dict(value)
    material.pop("event_id", None)
    return hashlib.sha256(_strict_json_bytes(material)).hexdigest()


def validate_committed_event(value: Any) -> dict[str, Any]:
    """Validate an event that has already been committed in authoritative state.

    ``event_id`` is a SHA-256 of every other event field, including
    ``audit_seq``.  This makes a repeated sequence with different content an
    explicit conflict rather than a best-effort append.
    """

    if not isinstance(value, dict) or set(value) != COMMITTED_EVENT_KEYS:
        raise CoreError(
            "invalid_committed_event",
            "committed audit event has missing or unknown fields",
            details={
                "missing": sorted(COMMITTED_EVENT_KEYS - set(value)) if isinstance(value, dict) else sorted(COMMITTED_EVENT_KEYS),
                "unknown": sorted(set(value) - COMMITTED_EVENT_KEYS) if isinstance(value, dict) else [],
            },
        )
    if value.get("schema_version") != "gorden.event.v1" or value.get("committed") is not True:
        raise CoreError(
            "invalid_committed_event",
            "committed audit event has an invalid schema or commit marker",
        )
    audit_seq = value.get("audit_seq")
    if (
        isinstance(audit_seq, bool)
        or not isinstance(audit_seq, int)
        or audit_seq < 1
        or audit_seq > (2**63 - 1)
    ):
        raise CoreError(
            "invalid_committed_event",
            "committed audit event audit_seq must be a positive 63-bit integer",
        )
    event_type = value.get("event")
    if (
        not isinstance(event_type, str)
        or not 1 <= len(event_type) <= 128
        or any(ord(character) < 33 or ord(character) == 127 for character in event_type)
    ):
        raise CoreError(
            "invalid_committed_event",
            "committed audit event type must be a printable 1-128 character token",
        )
    timestamp = value.get("time")
    if not isinstance(timestamp, str) or not timestamp:
        raise CoreError("invalid_committed_event", "committed audit event time is missing")
    try:
        parsed_time = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise CoreError(
            "invalid_committed_event",
            "committed audit event time is not ISO-8601",
        ) from exc
    if parsed_time.tzinfo is None or parsed_time.utcoffset() is None:
        raise CoreError(
            "invalid_committed_event",
            "committed audit event time must include a timezone",
        )
    if not isinstance(value.get("payload"), dict):
        raise CoreError(
            "invalid_committed_event",
            "committed audit event payload must be an object",
        )
    event_id = value.get("event_id")
    if not isinstance(event_id, str) or not EVENT_ID_RE.fullmatch(event_id):
        raise CoreError(
            "invalid_committed_event",
            "committed audit event_id must be a lowercase SHA-256 digest",
        )
    encoded = _strict_json_bytes(value)
    if len(encoded) + 1 > MAX_EVENT_BYTES:
        raise CoreError("event_too_large", "committed audit event exceeds 64 KiB")
    expected_event_id = _committed_event_id(value)
    if event_id != expected_event_id:
        raise CoreError(
            "audit_event_id_mismatch",
            "committed audit event_id does not bind its content",
            details={"expected": expected_event_id, "actual": event_id},
        )
    return dict(value)


def build_committed_event(
    audit_seq: int,
    event_type: str,
    *,
    payload: Mapping[str, Any] | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Build the exact event state.py should store before committing state."""

    raw_payload: Any = {} if payload is None else dict(payload)
    # Round-trip here so callers cannot mutate a nested object after the event
    # ID has been computed, and so tuples/non-string mapping keys are rejected.
    normalized_payload = json.loads(_strict_json_bytes(raw_payload).decode("utf-8"))
    if normalized_payload != raw_payload:
        raise CoreError(
            "invalid_committed_event",
            "committed audit payload changes when normalized as JSON",
        )
    value: dict[str, Any] = {
        "schema_version": "gorden.event.v1",
        "time": timestamp or now_iso(),
        "event": event_type,
        "audit_seq": audit_seq,
        "committed": True,
        "payload": normalized_payload,
    }
    value["event_id"] = _committed_event_id(value)
    return validate_committed_event(value)


def read_json(path: Path, *, max_bytes: int = 16 * 1024 * 1024) -> Any:
    target = Path(os.path.abspath(os.fspath(path.expanduser())))
    try:
        input_stat = os.lstat(target)
    except FileNotFoundError as exc:
        raise CoreError("invalid_json_input", "JSON input does not exist", details=str(target)) from exc
    if stat.S_ISLNK(input_stat.st_mode) or not stat.S_ISREG(input_stat.st_mode):
        raise CoreError("invalid_json_input", "JSON input must be a regular non-symlink file", details=str(target))
    size = input_stat.st_size
    if size > max_bytes:
        raise CoreError("json_too_large", "JSON input exceeds size limit", details={"path": str(target), "bytes": size})
    expected_identity = (
        input_stat.st_dev,
        input_stat.st_ino,
        input_stat.st_size,
        input_stat.st_mtime_ns,
        input_stat.st_ctime_ns,
    )
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd: int | None = None
    try:
        fd = os.open(target, flags)
        opened_stat = os.fstat(fd)
        opened_identity = (
            opened_stat.st_dev,
            opened_stat.st_ino,
            opened_stat.st_size,
            opened_stat.st_mtime_ns,
            opened_stat.st_ctime_ns,
        )
        if opened_identity != expected_identity:
            raise CoreError("json_input_changed", "JSON input changed during validation", details=str(target))
        with os.fdopen(fd, "r", encoding="utf-8", closefd=True) as handle:
            fd = None
            value = json.load(handle)
            final_stat = os.fstat(handle.fileno())
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise CoreError("invalid_json", f"invalid JSON: {exc}", details=str(target)) from exc
    except OSError as exc:
        raise CoreError("json_input_changed", f"JSON input could not be read securely: {exc}", details=str(target)) from exc
    finally:
        if fd is not None:
            os.close(fd)

    final_identity = (
        final_stat.st_dev,
        final_stat.st_ino,
        final_stat.st_size,
        final_stat.st_mtime_ns,
        final_stat.st_ctime_ns,
    )
    try:
        path_stat = os.lstat(target)
    except FileNotFoundError as exc:
        raise CoreError("json_input_changed", "JSON input disappeared during validation", details=str(target)) from exc
    path_identity = (
        path_stat.st_dev,
        path_stat.st_ino,
        path_stat.st_size,
        path_stat.st_mtime_ns,
        path_stat.st_ctime_ns,
    )
    if (
        final_identity != expected_identity
        or path_identity != expected_identity
        or stat.S_ISLNK(path_stat.st_mode)
        or not stat.S_ISREG(path_stat.st_mode)
    ):
        raise CoreError("json_input_changed", "JSON input changed during validation", details=str(target))
    return value


def atomic_write_bytes(path: Path, payload: bytes, *, mode: int = 0o600) -> None:
    target = Path(os.path.abspath(os.fspath(path.expanduser())))
    safe_parent = _safe_write_parent(target.parent)
    try:
        target_stat = os.lstat(target)
    except FileNotFoundError:
        target_stat = None
    if target_stat is not None:
        if stat.S_ISLNK(target_stat.st_mode):
            raise CoreError("unsafe_output_symlink", "refusing to replace symlink", details=str(target))
        if not stat.S_ISREG(target_stat.st_mode):
            raise CoreError("unsafe_output_type", "refusing to replace non-regular output", details=str(target))
        if target_stat.st_uid != os.geteuid():
            raise CoreError(
                "unsafe_output_owner",
                "refusing to replace output owned by another user",
                details=str(target),
            )

    fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=str(safe_parent))
    temp = Path(temp_name)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb", closefd=True) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        dir_fd = os.open(safe_parent, dir_flags)
        try:
            os.replace(temp, target.name, dst_dir_fd=dir_fd)
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    finally:
        if temp.exists():
            temp.unlink()


def atomic_write_json(path: Path, value: Any, *, pretty: bool = True) -> None:
    atomic_write_bytes(path, json_bytes(value, pretty=pretty))


def _write_all(fd: int, payload: bytes) -> None:
    """Write all bytes or raise; zero-progress writes fail closed."""

    view = memoryview(payload)
    offset = 0
    while offset < len(view):
        try:
            written = os.write(fd, view[offset:])
        except OSError as exc:
            raise CoreError("event_append_failed", f"event log append failed: {exc}") from exc
        if not isinstance(written, int) or written <= 0 or written > len(view) - offset:
            raise CoreError("short_event_write", "event log write made invalid or zero progress")
        offset += written


def _validate_open_event_log(target: Path, fd: int, *, prior_stat: os.stat_result | None) -> os.stat_result:
    opened = os.fstat(fd)
    if not stat.S_ISREG(opened.st_mode):
        raise CoreError("unsafe_event_type", "event log must be a regular file", details=str(target))
    if opened.st_uid != os.geteuid():
        raise CoreError("unsafe_event_owner", "event log is owned by another user", details=str(target))
    if prior_stat is not None and (opened.st_dev, opened.st_ino) != (prior_stat.st_dev, prior_stat.st_ino):
        raise CoreError("event_log_changed", "event log changed while it was being opened", details=str(target))
    try:
        path_stat = os.lstat(target)
    except FileNotFoundError as exc:
        raise CoreError("event_log_changed", "event log disappeared while it was being opened", details=str(target)) from exc
    if (
        stat.S_ISLNK(path_stat.st_mode)
        or not stat.S_ISREG(path_stat.st_mode)
        or path_stat.st_uid != os.geteuid()
        or (path_stat.st_dev, path_stat.st_ino) != (opened.st_dev, opened.st_ino)
    ):
        raise CoreError("event_log_changed", "event log path identity is unsafe", details=str(target))
    return opened


def _decode_committed_event_line(line: bytes) -> dict[str, Any]:
    def reject_duplicate_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError(f"duplicate JSON key: {key}")
            value[key] = item
        return value

    def reject_constant(value: str) -> Any:
        raise ValueError(f"non-finite JSON constant: {value}")

    try:
        value = json.loads(
            line.decode("utf-8"),
            object_pairs_hook=reject_duplicate_pairs,
            parse_constant=reject_constant,
        )
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise CoreError("audit_log_corrupt", f"event log trailing record is invalid JSON: {exc}") from exc
    try:
        return validate_committed_event(value)
    except CoreError as exc:
        raise CoreError(
            "audit_log_corrupt",
            "event log trailing record is not a valid committed event",
            details=exc.as_dict(),
        ) from exc


def _scan_event_log_chain(fd: int, *, expected_size: int) -> dict[str, Any] | None:
    """Validate every durable event from sequence 1 through the log tail."""

    duplicate = os.dup(fd)
    try:
        os.lseek(duplicate, 0, os.SEEK_SET)
        expected_seq = 1
        tail: dict[str, Any] | None = None
        bytes_read = 0
        with os.fdopen(duplicate, "rb", closefd=True) as handle:
            duplicate = -1
            while True:
                line = handle.readline(MAX_EVENT_BYTES + 1)
                if not line:
                    break
                bytes_read += len(line)
                if len(line) > MAX_EVENT_BYTES or not line.endswith(b"\n"):
                    raise CoreError(
                        "audit_log_corrupt",
                        "event log contains an incomplete or oversized record",
                        details={"audit_seq": expected_seq},
                    )
                event_value = _decode_committed_event_line(line[:-1])
                if event_value["audit_seq"] != expected_seq:
                    raise CoreError(
                        "audit_sequence_conflict",
                        "event log is not a complete contiguous sequence from audit_seq 1",
                        details={"expected_seq": expected_seq, "actual_seq": event_value["audit_seq"]},
                    )
                tail = event_value
                expected_seq += 1
        if bytes_read != expected_size:
            raise CoreError(
                "event_log_changed",
                "event log size changed while its complete sequence was validated",
                details={"expected_bytes": expected_size, "read_bytes": bytes_read},
            )
        return tail
    finally:
        if duplicate >= 0:
            os.close(duplicate)


def append_event(path: Path, event: dict[str, Any]) -> None:
    """Append one already-committed, strictly validated event.

    New business events must normally flow through state.save_state(), which
    commits the outbox record before calling reconcile_event_log(). This helper
    remains only as a low-level primitive and refuses the former unsequenced
    event shape so it cannot corrupt the derived log.
    """

    committed = validate_committed_event(event)
    target = Path(os.path.abspath(os.fspath(path.expanduser())))
    _safe_write_parent(target.parent)
    try:
        target_stat = os.lstat(target)
    except FileNotFoundError:
        target_stat = None
    if target_stat is not None:
        if stat.S_ISLNK(target_stat.st_mode):
            raise CoreError("unsafe_event_symlink", "event log must not be a symlink", details=str(target))
        if not stat.S_ISREG(target_stat.st_mode):
            raise CoreError("unsafe_event_type", "event log must be a regular file", details=str(target))
        if target_stat.st_uid != os.geteuid():
            raise CoreError("unsafe_event_owner", "event log is owned by another user", details=str(target))
    payload = _strict_json_bytes(committed) + b"\n"
    if len(payload) > MAX_EVENT_BYTES:
        raise CoreError("event_too_large", "event exceeds 64 KiB")
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(target, flags, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        _validate_open_event_log(target, fd, prior_stat=target_stat)
        _write_all(fd, payload)
        os.fsync(fd)
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def reconcile_event_log(path: Path, committed_event: Mapping[str, Any]) -> dict[str, Any]:
    """Idempotently append one state-committed event to an event-log tail.

    The authoritative state must advance at most one sequence beyond the durable
    log. Missing, malformed, out-of-order, or same-sequence/different-ID tails
    fail closed. A partial append is truncated back to the prior fsynced length
    before the error is returned, allowing a later load to retry safely.
    """

    expected = validate_committed_event(dict(committed_event))
    target = Path(os.path.abspath(os.fspath(path.expanduser())))
    safe_parent = _safe_write_parent(target.parent)
    try:
        target_stat = os.lstat(target)
    except FileNotFoundError:
        target_stat = None
    if target_stat is not None:
        if stat.S_ISLNK(target_stat.st_mode):
            raise CoreError("unsafe_event_symlink", "event log must not be a symlink", details=str(target))
        if not stat.S_ISREG(target_stat.st_mode):
            raise CoreError("unsafe_event_type", "event log must be a regular file", details=str(target))
        if target_stat.st_uid != os.geteuid():
            raise CoreError("unsafe_event_owner", "event log is owned by another user", details=str(target))

    flags = os.O_RDWR | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(target, flags, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        opened = _validate_open_event_log(target, fd, prior_stat=target_stat)
        original_size = opened.st_size
        tail = _scan_event_log_chain(fd, expected_size=original_size)
        if tail is None:
            if expected["audit_seq"] != 1:
                raise CoreError(
                    "audit_sequence_gap",
                    "an empty event log can only reconcile audit_seq 1",
                    details={"expected_seq": expected["audit_seq"]},
                )
        else:
            tail_seq = tail["audit_seq"]
            expected_seq = expected["audit_seq"]
            if tail_seq == expected_seq:
                if tail["event_id"] != expected["event_id"] or tail != expected:
                    raise CoreError(
                        "audit_event_conflict",
                        "event log has a different event for the committed audit_seq",
                        details={
                            "audit_seq": expected_seq,
                            "tail_event_id": tail["event_id"],
                            "expected_event_id": expected["event_id"],
                        },
                    )
                return {
                    "status": "already_present",
                    "path": str(target),
                    "audit_seq": expected_seq,
                    "event_id": expected["event_id"],
                }
            if tail_seq + 1 != expected_seq:
                raise CoreError(
                    "audit_sequence_conflict",
                    "event log tail is not the immediate predecessor of committed state",
                    details={"tail_seq": tail_seq, "expected_seq": expected_seq},
                )

        payload = _strict_json_bytes(expected) + b"\n"
        try:
            _write_all(fd, payload)
            os.fsync(fd)
        except (CoreError, OSError) as exc:
            try:
                os.ftruncate(fd, original_size)
                os.fsync(fd)
            except OSError as rollback_exc:
                raise CoreError(
                    "audit_append_rollback_failed",
                    "event append failed and its partial bytes could not be rolled back",
                    details={"append_error": str(exc), "rollback_error": str(rollback_exc)},
                ) from rollback_exc
            raise CoreError(
                "audit_append_failed",
                "committed event could not be durably appended; state must not advance again before reconciliation",
                details=str(exc),
            ) from exc

        final = os.fstat(fd)
        final_tail = _scan_event_log_chain(fd, expected_size=final.st_size)
        if final_tail != expected:
            raise CoreError("audit_append_verification_failed", "event log tail did not verify after append")
        return {
            "status": "appended",
            "path": str(target),
            "audit_seq": expected["audit_seq"],
            "event_id": expected["event_id"],
        }
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def reconcile_committed_event(run_root: Path, committed_event: Mapping[str, Any]) -> dict[str, Any]:
    """Reconcile ``state.last_committed_event`` with RUN_ROOT/events.jsonl."""

    return reconcile_event_log(
        state_dir(run_root, create=True) / "events.jsonl",
        committed_event,
    )


@contextlib.contextmanager
def state_lock(run_root: Path) -> Iterator[None]:
    directory = state_dir(run_root, create=True)
    lock_path = directory / "state.lock"
    try:
        lock_stat = os.lstat(lock_path)
    except FileNotFoundError:
        lock_stat = None
    if lock_stat is not None:
        if stat.S_ISLNK(lock_stat.st_mode):
            raise CoreError("unsafe_lock_symlink", "state lock must not be a symlink")
        if not stat.S_ISREG(lock_stat.st_mode):
            raise CoreError("unsafe_lock_type", "state lock must be a regular file")
        if lock_stat.st_uid != os.geteuid():
            raise CoreError("unsafe_lock_owner", "state lock is owned by another user")
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_path, flags, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)
