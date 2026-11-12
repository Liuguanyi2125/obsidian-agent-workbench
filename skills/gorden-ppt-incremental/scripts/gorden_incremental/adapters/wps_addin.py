"""Temporary, fail-closed WPS JS Add-in fallback for macOS.

This backend is deliberately independent from the WPSCLI backend.  It uses an
offline WPS payload and a fixed file mailbox inside WPS's own container.  It
does not create a HTTP server, a listener, a LaunchAgent, or a generic script or
filesystem API.  Preparing a bundle only writes below ``RUN_ROOT``.  Copying
that bundle into WPS's ``jsaddons`` directory is a separate, action-time gated
operation and is never performed by ``doctor`` or ``prepare_fixture_session``.

The current backend is fixture-only.  A live disposable-fixture suite must
produce backend-specific evidence before a controller may route customer work
to it.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import ctypes
import errno
import hashlib
import hmac
import json
import os
from pathlib import Path
import plistlib
import re
import stat
from typing import Any, Callable, Mapping, Sequence
import uuid
import xml.etree.ElementTree as ET

from . import wps as legacy_wps


BACKEND_ID = "gorden.wps.taskpane-filemailbox.v1"
PROTOCOL_ID = "gorden.wps.addin.filemailbox.v1"
REQUEST_SCHEMA = "gorden.wps.addin.request.v1"
RESULT_SCHEMA = "gorden.wps.addin.result.v1"
SESSION_CONFIG_SCHEMA = "gorden.wps.addin.session-config.v1"
SESSION_RECORD_SCHEMA = "gorden.wps.addin.session-record.v1"
REGISTRATION_PLAN_SCHEMA = "gorden.wps.addin.registration-plan.v1"
REGISTRATION_RECEIPT_SCHEMA = "gorden.wps.addin.registration-receipt.v1"
FUNCTIONAL_EVIDENCE_SCHEMA = "wps_addin_functional_evidence.v1"
FUNCTIONAL_EVIDENCE_SUITE_ID = "gorden-wps-addin-functional-suite.v1"
FUNCTIONAL_RUN_SCHEMA = "wps_addin_functional_run.v1"
MIN_FUNCTIONAL_FIXTURE_SESSIONS = 30

EXPECTED_TEAM_ID = "2G98R5QYU5"
EXPECTED_APP_BUNDLE_ID = "com.kingsoft.wpsoffice.mac.global"
EXPECTED_RUNNER_IDENTIFIER = "cn.wps.framework.kwpsjsrunner"
CONTAINER_BUNDLE_ID_ALLOWLIST = frozenset({EXPECTED_APP_BUNDLE_ID})
DEFAULT_WPS_APP = Path("/Applications/WPS Office.app")
DEFAULT_SESSION_TTL_SECONDS = 300
MAX_SESSION_TTL_SECONDS = 900
MAX_MAILBOX_BYTES = 1024 * 1024
MAX_ASSET_BYTES = 512 * 1024
MAX_FIXTURE_BYTES = 512 * 1024 * 1024
MAX_PUBLISH_XML_BYTES = 256 * 1024
MAX_AUTHADDIN_BYTES = 256 * 1024
MAX_BLOCKHOST_BYTES = 256 * 1024
MAX_PAGES = 500
MAX_FUNCTIONAL_EVIDENCE_BYTES = 4 * 1024 * 1024
FIXTURE_ROOT_NAME = ".gorden-wps-addin-phase0-fixture"
ADDIN_NAME_PREFIX = "gorden-ppt-incremental-temp-"

_MODULE_PATH = Path(__file__).resolve()
_SKILL_ROOT = _MODULE_PATH.parents[3]
_ASSET_ROOT = _SKILL_ROOT / "assets" / "wps" / "addin"
_REQUIRED_ASSETS = frozenset(
    {
        "ribbon.xml",
        "js/main.js",
    }
)
_MAIN_CONFIG_MARKER = "/*__GORDEN_SESSION_CONFIG__*/"
_FORBIDDEN_ASSET_PATTERNS = (
    re.compile(r"\bfetch\s*\(", re.IGNORECASE),
    re.compile(r"\bXMLHttpRequest\b", re.IGNORECASE),
    re.compile(r"\bWebSocket\b", re.IGNORECASE),
    re.compile(r"\bEventSource\b", re.IGNORECASE),
    re.compile(r"\bsendBeacon\b", re.IGNORECASE),
    re.compile(r"\beval\s*\(", re.IGNORECASE),
    re.compile(r"\bnew\s+Function\s*\(", re.IGNORECASE),
    re.compile(r"\bExecFunc\b", re.IGNORECASE),
    re.compile(r"\bclipboard\b", re.IGNORECASE),
    re.compile(r"\bLaunchAgent\b", re.IGNORECASE),
    re.compile(r"\bhttps?://", re.IGNORECASE),
    re.compile(r"Access-Control-Allow-Origin", re.IGNORECASE),
)
_HEX_64 = re.compile(r"^[0-9a-f]{64}$")
_HEX_32 = re.compile(r"^[0-9a-f]{32}$")
_HEX_88 = re.compile(r"^[0-9a-f]{88}$")
_UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_ALLOWED_OPERATIONS = frozenset({"probe", "snapshot", "preview", "apply_patch"})
_FUNCTIONAL_GATES = frozenset({
    "transport_framing",
    "source_immutability",
    "implicit_save_mapping",
    "native_snapshot",
    "preview_export",
    "gui_equivalence",
    "typed_mutations",
    "cleanup",
    "negative_tests",
    "zero_network",
})
_FUNCTIONAL_CAPABILITIES = frozenset({
    "snapshot",
    "preview",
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
})
_PROCESS_PROBE = Callable[[], bool | None]
_RENAME_SWAP = 0x00000002
_RENAME_EXCL = 0x00000004


class WPSAddinFallbackError(RuntimeError):
    """Base error for the temporary Add-in backend."""


class WPSAddinSecurityError(WPSAddinFallbackError):
    """Raised when an input or local state violates the fixed boundary."""


class WPSAddinProtocolError(WPSAddinFallbackError):
    """Raised when a mailbox record does not match the fixed schema."""


class WPSAddinRegistrationPermissionRequired(WPSAddinSecurityError):
    """Raised before any WPS-container write without action-time authority."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_time(value: Any, *, field: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise WPSAddinProtocolError(f"{field} must be a UTC Z timestamp")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise WPSAddinProtocolError(f"{field} is not a valid timestamp") from exc
    return parsed.astimezone(timezone.utc)


def _canonical_json(value: Any) -> bytes:
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise WPSAddinProtocolError("value is not strict canonical JSON") from exc


def _strict_json(data: bytes, *, context: str, limit: int = MAX_MAILBOX_BYTES) -> Any:
    if not data or len(data) > limit:
        raise WPSAddinProtocolError(f"{context} is empty or exceeds the safety limit")

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in items:
            if key in result:
                raise WPSAddinProtocolError(f"{context} contains duplicate key {key!r}")
            result[key] = value
        return result

    def reject_constant(value: str) -> Any:
        raise WPSAddinProtocolError(f"{context} contains non-finite number {value}")

    try:
        return json.loads(
            data.decode("utf-8"),
            object_pairs_hook=pairs,
            parse_constant=reject_constant,
        )
    except WPSAddinProtocolError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WPSAddinProtocolError(f"{context} is not valid UTF-8 JSON") from exc


def _exact_keys(value: Mapping[str, Any], keys: set[str], *, context: str) -> None:
    observed = set(value)
    if observed != keys:
        missing = sorted(keys - observed)
        extra = sorted(observed - keys)
        raise WPSAddinProtocolError(
            f"{context} keys mismatch (missing={missing}, extra={extra})"
        )


def _sha256(path: Path) -> str:
    return legacy_wps._sha256_file(path)


def _within(path: Path, root: Path) -> bool:
    return legacy_wps._within(path, root)


def _fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _stat_identity(info: os.stat_result, data: bytes) -> dict[str, Any]:
    return {
        "device": info.st_dev,
        "inode": info.st_ino,
        "uid": info.st_uid,
        "mode": info.st_mode,
        "size": info.st_size,
        "mtime_ns": info.st_mtime_ns,
        "ctime_ns": info.st_ctime_ns,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def _same_opened_file(left: os.stat_result, right: os.stat_result) -> bool:
    return all(
        getattr(left, field) == getattr(right, field)
        for field in ("st_dev", "st_ino", "st_uid", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
    )


def _directory_identity(info: os.stat_result) -> dict[str, Any]:
    return {
        "device": info.st_dev,
        "inode": info.st_ino,
        "uid": info.st_uid,
        "mode": info.st_mode,
    }


def _assert_locked_root(
    root: Path,
    descriptor: int,
    expected: Mapping[str, Any],
    *,
    context: str,
) -> None:
    """Bind a lock-held descriptor to the still-visible WPS root path."""

    opened = os.fstat(descriptor)
    _assert_directory_info(opened, context=f"{context} locked root", exact_mode=False)
    if _directory_identity(opened) != dict(expected):
        raise WPSAddinSecurityError(f"{context} locked root identity changed")
    try:
        visible = os.lstat(root.expanduser().absolute())
    except OSError as exc:
        raise WPSAddinSecurityError(f"{context} root changed while locked") from exc
    if stat.S_ISLNK(visible.st_mode) or _directory_identity(visible) != dict(expected):
        raise WPSAddinSecurityError(f"{context} root changed while locked")


def _assert_directory_info(
    info: os.stat_result,
    *,
    context: str,
    exact_mode: bool,
) -> None:
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise WPSAddinSecurityError(f"{context} must be an owner directory")
    if exact_mode and stat.S_IMODE(info.st_mode) != 0o700:
        raise WPSAddinSecurityError(f"{context} must have mode 0700")
    if not exact_mode and stat.S_IMODE(info.st_mode) & 0o022:
        raise WPSAddinSecurityError(
            f"{context} must not be group- or world-writable"
        )


def _open_directory_chain(
    root: Path,
    target: Path,
    *,
    context: str,
    exact_mode: bool = True,
    root_exact_mode: bool | None = None,
) -> tuple[int, list[tuple[Path, dict[str, Any], bool]]]:
    """Open target through descriptor-relative, non-following directory steps."""

    nofollow = getattr(os, "O_NOFOLLOW", None)
    odirectory = getattr(os, "O_DIRECTORY", None)
    if nofollow is None or odirectory is None:
        raise WPSAddinSecurityError(
            "O_NOFOLLOW/O_DIRECTORY are unavailable; descriptor-relative access is disabled"
        )
    root_absolute = root.expanduser().absolute()
    target_absolute = target.expanduser().absolute()
    try:
        relative = target_absolute.relative_to(root_absolute)
    except ValueError as exc:
        raise WPSAddinSecurityError(f"{context} escapes its trusted root") from exc
    if any(part in {"", ".", ".."} or "/" in part for part in relative.parts):
        raise WPSAddinSecurityError(f"{context} contains an unsafe directory component")

    root_policy = exact_mode if root_exact_mode is None else root_exact_mode
    chain: list[tuple[Path, dict[str, Any], bool]] = []
    before = os.lstat(root_absolute)
    if stat.S_ISLNK(before.st_mode):
        raise WPSAddinSecurityError(f"{context} root must not be a symlink")
    _assert_directory_info(before, context=f"{context} root", exact_mode=root_policy)
    try:
        descriptor = os.open(root_absolute, os.O_RDONLY | odirectory | nofollow)
    except OSError as exc:
        raise WPSAddinSecurityError(f"{context} root could not be opened safely") from exc
    try:
        opened = os.fstat(descriptor)
        if not _same_opened_file(before, opened):
            raise WPSAddinSecurityError(f"{context} root changed while it was opened")
        chain.append((root_absolute, _directory_identity(opened), root_policy))
        current = root_absolute
        for part in relative.parts:
            candidate = current / part
            try:
                child_before = os.lstat(candidate)
            except OSError as exc:
                raise WPSAddinSecurityError(
                    f"{context} component {part} changed before it was opened"
                ) from exc
            if stat.S_ISLNK(child_before.st_mode):
                raise WPSAddinSecurityError(
                    f"{context} component {part} must not be a symlink"
                )
            try:
                child = os.open(part, os.O_RDONLY | odirectory | nofollow, dir_fd=descriptor)
            except OSError as exc:
                raise WPSAddinSecurityError(
                    f"{context} component {part} could not be opened safely"
                ) from exc
            try:
                child_info = os.fstat(child)
                if not _same_opened_file(child_before, child_info):
                    raise WPSAddinSecurityError(
                        f"{context} component {part} changed while it was opened"
                    )
                _assert_directory_info(
                    child_info,
                    context=f"{context} component {part}",
                    exact_mode=exact_mode,
                )
            except Exception:
                os.close(child)
                raise
            os.close(descriptor)
            descriptor = child
            current = current / part
            chain.append((current, _directory_identity(child_info), exact_mode))
        return descriptor, chain
    except Exception:
        os.close(descriptor)
        raise


def _open_directory_chain_from_locked_root(
    root: Path,
    target: Path,
    *,
    root_descriptor: int,
    root_identity: Mapping[str, Any],
    context: str,
    exact_mode: bool,
) -> tuple[int, list[tuple[Path, dict[str, Any], bool]]]:
    """Traverse private descendants from a lock-held WPS root descriptor."""

    nofollow = getattr(os, "O_NOFOLLOW", None)
    odirectory = getattr(os, "O_DIRECTORY", None)
    if nofollow is None or odirectory is None:
        raise WPSAddinSecurityError("O_NOFOLLOW/O_DIRECTORY are unavailable; descriptor-relative access is disabled")
    root_absolute = root.expanduser().absolute()
    target_absolute = target.expanduser().absolute()
    try:
        relative = target_absolute.relative_to(root_absolute)
    except ValueError as exc:
        raise WPSAddinSecurityError(f"{context} escapes its trusted root") from exc
    _assert_locked_root(root_absolute, root_descriptor, root_identity, context=context)
    descriptor = os.dup(root_descriptor)
    chain: list[tuple[Path, dict[str, Any], bool]] = [
        (root_absolute, dict(root_identity), False)
    ]
    current = root_absolute
    try:
        for part in relative.parts:
            if part in {"", ".", ".."} or "/" in part:
                raise WPSAddinSecurityError(f"{context} contains an unsafe directory component")
            candidate = current / part
            before = os.lstat(candidate)
            if stat.S_ISLNK(before.st_mode):
                raise WPSAddinSecurityError(f"{context} component {part} must not be a symlink")
            try:
                child = os.open(part, os.O_RDONLY | odirectory | nofollow, dir_fd=descriptor)
            except OSError as exc:
                raise WPSAddinSecurityError(f"{context} component {part} could not be opened safely") from exc
            try:
                info = os.fstat(child)
                if not _same_opened_file(before, info):
                    raise WPSAddinSecurityError(f"{context} component {part} changed while it was opened")
                _assert_directory_info(info, context=f"{context} component {part}", exact_mode=exact_mode)
            except Exception:
                os.close(child)
                raise
            os.close(descriptor)
            descriptor = child
            current = candidate
            chain.append((current, _directory_identity(info), exact_mode))
        return descriptor, chain
    except Exception:
        os.close(descriptor)
        raise


def _assert_directory_chain_unchanged(
    chain: Sequence[tuple[Path, Mapping[str, Any], bool]],
    *,
    context: str,
) -> None:
    for path, expected, exact_mode in chain:
        try:
            observed = os.lstat(path)
        except FileNotFoundError as exc:
            raise WPSAddinSecurityError(f"{context} directory chain changed") from exc
        try:
            _assert_directory_info(
                observed,
                context=f"{context} directory chain",
                exact_mode=exact_mode,
            )
        except WPSAddinSecurityError as exc:
            raise WPSAddinSecurityError(f"{context} directory chain changed") from exc
        if _directory_identity(observed) != dict(expected):
            raise WPSAddinSecurityError(f"{context} directory chain changed")


def _bounded_owner_read_at(
    parent_descriptor: int,
    name: str,
    *,
    max_bytes: int,
    context: str,
    allow_absent: bool = False,
) -> tuple[bytes | None, dict[str, Any] | None]:
    if not name or name in {".", ".."} or "/" in name or "\\" in name:
        raise WPSAddinSecurityError(f"{context} has an unsafe file name")
    try:
        before = os.stat(name, dir_fd=parent_descriptor, follow_symlinks=False)
    except FileNotFoundError:
        if allow_absent:
            return None, None
        raise
    if not stat.S_ISREG(before.st_mode):
        raise WPSAddinSecurityError(f"{context} must be a regular non-symlink file")
    if before.st_uid != os.getuid():
        raise WPSAddinSecurityError(f"{context} must be owned by the current user")
    if stat.S_IMODE(before.st_mode) & 0o022:
        raise WPSAddinSecurityError(f"{context} must not be group- or world-writable")
    if before.st_size <= 0 or before.st_size > max_bytes:
        raise WPSAddinSecurityError(f"{context} is empty or exceeds the safety limit")
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise WPSAddinSecurityError("O_NOFOLLOW is unavailable; bounded file reads are disabled")
    try:
        descriptor = os.open(name, os.O_RDONLY | nofollow, dir_fd=parent_descriptor)
    except FileNotFoundError as exc:
        raise WPSAddinSecurityError(f"{context} changed before bounded read") from exc
    try:
        opened_before = os.fstat(descriptor)
        if not _same_opened_file(before, opened_before):
            raise WPSAddinSecurityError(f"{context} changed before bounded read")
        chunks: list[bytes] = []
        remaining = opened_before.st_size
        while remaining:
            chunk = os.read(descriptor, min(64 * 1024, remaining))
            if not chunk:
                raise WPSAddinSecurityError(f"{context} ended before its recorded size")
            chunks.append(chunk)
            remaining -= len(chunk)
        if os.read(descriptor, 1):
            raise WPSAddinSecurityError(f"{context} grew during bounded read")
        opened_after = os.fstat(descriptor)
        if not _same_opened_file(opened_before, opened_after):
            raise WPSAddinSecurityError(f"{context} changed during bounded read")
        data = b"".join(chunks)
    finally:
        os.close(descriptor)
    try:
        after = os.stat(name, dir_fd=parent_descriptor, follow_symlinks=False)
    except FileNotFoundError as exc:
        raise WPSAddinSecurityError(f"{context} changed during bounded read") from exc
    if not _same_opened_file(opened_after, after):
        raise WPSAddinSecurityError(f"{context} changed during bounded read")
    return data, _stat_identity(opened_after, data)


def _bounded_owner_read(
    path: Path,
    *,
    max_bytes: int,
    context: str,
    allow_absent: bool = False,
    root: Path | None = None,
    exact_directory_mode: bool = True,
    root_exact_directory_mode: bool | None = None,
    locked_root_descriptor: int | None = None,
    locked_root_identity: Mapping[str, Any] | None = None,
) -> tuple[bytes | None, dict[str, Any] | None]:
    """Read one owner file via an anchored, descriptor-relative parent."""

    trusted_root = (root or path.parent).expanduser().absolute()
    if locked_root_descriptor is not None:
        if locked_root_identity is None:
            raise WPSAddinSecurityError(f"{context} has an invalid locked-root binding")
        parent_descriptor, chain = _open_directory_chain_from_locked_root(
            trusted_root,
            path.parent,
            root_descriptor=locked_root_descriptor,
            root_identity=locked_root_identity,
            exact_mode=exact_directory_mode,
            context=context,
        )
    else:
        parent_descriptor, chain = _open_directory_chain(
            trusted_root,
            path.parent,
            context=context,
            exact_mode=exact_directory_mode,
            root_exact_mode=root_exact_directory_mode,
        )
    try:
        result = _bounded_owner_read_at(
            parent_descriptor,
            path.name,
            max_bytes=max_bytes,
            context=context,
            allow_absent=allow_absent,
        )
        _assert_directory_chain_unchanged(chain, context=context)
        return result
    finally:
        os.close(parent_descriptor)


def _atomic_write(
    path: Path,
    data: bytes,
    *,
    limit: int,
    expected_before: Mapping[str, Any] | None = None,
    root: Path | None = None,
    exact_directory_mode: bool = True,
    root_exact_directory_mode: bool | None = None,
    locked_root_descriptor: int | None = None,
    locked_root_identity: Mapping[str, Any] | None = None,
    output_mode: int | None = None,
) -> dict[str, Any]:
    if not data or len(data) > limit:
        raise WPSAddinSecurityError("atomic write payload is empty or too large")
    trusted_root = (root or path.parent).expanduser().absolute()
    if locked_root_descriptor is not None:
        if locked_root_identity is None:
            raise WPSAddinSecurityError(f"atomic write {path.name} has an invalid locked-root binding")
        parent_descriptor, chain = _open_directory_chain_from_locked_root(
            trusted_root,
            path.parent,
            root_descriptor=locked_root_descriptor,
            root_identity=locked_root_identity,
            context=f"atomic write {path.name}",
            exact_mode=exact_directory_mode,
        )
    else:
        parent_descriptor, chain = _open_directory_chain(
            trusted_root,
            path.parent,
            context=f"atomic write {path.name}",
            exact_mode=exact_directory_mode,
            root_exact_mode=root_exact_directory_mode,
        )
    temporary_name = f".{path.name}.{uuid.uuid4().hex}.tmp"
    descriptor: int | None = None
    try:
        descriptor = os.open(
            temporary_name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=parent_descriptor,
        )
        view = memoryview(data)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise OSError("short atomic write")
            view = view[written:]
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = None
        _assert_directory_chain_unchanged(chain, context=f"atomic write {path.name}")
        if not exact_directory_mode:
            # publish.xml lives in a WPS-owned 0755 directory.  A path-level
            # check followed by os.replace is not compare-and-swap.  Darwin's
            # renameatx_np lets us atomically swap an existing target, then
            # verify the displaced bytes before committing the swap.
            libc = ctypes.CDLL(None, use_errno=True)
            renameatx = getattr(libc, "renameatx_np", None)
            if renameatx is None:
                raise WPSAddinSecurityError(
                    "renameatx_np is unavailable; publish.xml CAS is disabled"
                )
            renameatx.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
            renameatx.restype = ctypes.c_int

            def rename_with(flags: int) -> None:
                result = renameatx(
                    parent_descriptor,
                    os.fsencode(temporary_name),
                    parent_descriptor,
                    os.fsencode(path.name),
                    flags,
                )
                if result != 0:
                    code = ctypes.get_errno()
                    raise OSError(code, os.strerror(code))

            if expected_before is None:
                try:
                    rename_with(_RENAME_EXCL)
                except OSError as exc:
                    if exc.errno in {errno.EEXIST, errno.ENOTEMPTY}:
                        raise WPSAddinSecurityError(
                            "publish.xml appeared during the registry transaction"
                        ) from exc
                    raise
            else:
                try:
                    rename_with(_RENAME_SWAP)
                except OSError as exc:
                    if exc.errno == errno.ENOENT:
                        raise WPSAddinSecurityError(
                            "publish.xml disappeared during the registry transaction"
                        ) from exc
                    raise
                displaced = _file_identity_at(parent_descriptor, temporary_name)
                comparable_keys = (
                    "device", "inode", "uid", "mode", "size", "mtime_ns", "sha256"
                )
                if displaced is None or any(
                    displaced.get(key) != expected_before.get(key)
                    for key in comparable_keys
                ):
                    rollback = renameatx(
                        parent_descriptor,
                        os.fsencode(temporary_name),
                        parent_descriptor,
                        os.fsencode(path.name),
                        _RENAME_SWAP,
                    )
                    if rollback != 0:
                        code = ctypes.get_errno()
                        raise WPSAddinSecurityError(
                            f"publish.xml CAS mismatch and atomic rollback failed: {os.strerror(code)}"
                        )
                    raise WPSAddinSecurityError(
                        "publish.xml changed during the atomic registry transaction"
                    )
                os.unlink(temporary_name, dir_fd=parent_descriptor)
        else:
            _assert_file_identity_at(
                parent_descriptor,
                path.name,
                dict(expected_before) if isinstance(expected_before, Mapping) else None,
            )
            os.replace(
                temporary_name,
                path.name,
                src_dir_fd=parent_descriptor,
                dst_dir_fd=parent_descriptor,
            )
        if output_mode is not None:
            if not isinstance(output_mode, int) or output_mode < 0 or output_mode > 0o777:
                raise WPSAddinSecurityError("atomic output mode is invalid")
            os.chmod(path.name, output_mode, dir_fd=parent_descriptor, follow_symlinks=False)
        os.fsync(parent_descriptor)
        observed, identity = _bounded_owner_read_at(
            parent_descriptor,
            path.name,
            max_bytes=limit,
            context=f"atomic output {path.name}",
        )
        if observed != data or identity is None:
            raise WPSAddinSecurityError("atomic output changed before post-write verification")
        _assert_directory_chain_unchanged(chain, context=f"atomic write {path.name}")
        return identity
    finally:
        if descriptor is not None:
            os.close(descriptor)
        try:
            os.unlink(temporary_name, dir_fd=parent_descriptor)
        except FileNotFoundError:
            pass
        os.close(parent_descriptor)


def _atomic_json(
    path: Path,
    value: Mapping[str, Any],
    *,
    limit: int = MAX_MAILBOX_BYTES,
    root: Path | None = None,
) -> None:
    _, expected = _bounded_owner_read(
        path,
        root=(root or path.parent),
        max_bytes=limit,
        context=f"existing JSON evidence {path.name}",
        allow_absent=True,
    )
    _atomic_write(
        path,
        _canonical_json(dict(value)) + b"\n",
        limit=limit,
        expected_before=expected,
        root=root,
    )


def _regular_owner_file(path: Path, *, max_bytes: int) -> os.stat_result:
    if path.is_symlink():
        raise WPSAddinSecurityError(f"symlink is forbidden: {path}")
    info = os.lstat(path)
    if not stat.S_ISREG(info.st_mode):
        raise WPSAddinSecurityError(f"regular file required: {path}")
    if info.st_uid != os.getuid():
        raise WPSAddinSecurityError(f"file must be owned by the current user: {path}")
    if info.st_size > max_bytes:
        raise WPSAddinSecurityError(f"file exceeds safety limit: {path}")
    return info


def _private_owner_directory(path: Path, *, exact_mode: bool = True) -> os.stat_result:
    if path.is_symlink():
        raise WPSAddinSecurityError(f"directory symlink is forbidden: {path}")
    info = os.lstat(path)
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise WPSAddinSecurityError(f"private owner directory required: {path}")
    if exact_mode and stat.S_IMODE(info.st_mode) != 0o700:
        raise WPSAddinSecurityError(f"directory must have mode 0700: {path}")
    return info


def _mkdir_private(path: Path) -> None:
    try:
        os.mkdir(path, 0o700)
    except FileExistsError:
        pass
    _private_owner_directory(path)


def _assert_private_chain(
    path: Path,
    root: Path,
    *,
    root_exact_mode: bool = True,
) -> None:
    """Require a trusted root and private controller-owned descendants."""

    descriptor, chain = _open_directory_chain(
        root,
        path,
        context="private directory chain",
        exact_mode=True,
        root_exact_mode=root_exact_mode,
    )
    try:
        _assert_directory_chain_unchanged(chain, context="private directory chain")
    finally:
        os.close(descriptor)


def _read_private_file(
    path: Path,
    *,
    root: Path,
    max_bytes: int,
    context: str,
    root_exact_mode: bool = True,
) -> bytes:
    _assert_private_chain(path.parent, root, root_exact_mode=root_exact_mode)
    data, _ = _bounded_owner_read(
        path,
        root=root,
        max_bytes=max_bytes,
        context=context,
        root_exact_directory_mode=root_exact_mode,
    )
    assert data is not None
    return data


def _safe_asset_manifest(root: Path) -> dict[str, dict[str, Any]]:
    if root.is_symlink() or not root.is_dir():
        raise WPSAddinSecurityError("fixed Add-in asset root is missing or unsafe")
    root_info = os.lstat(root)
    _assert_directory_info(root_info, context="fixed Add-in asset root", exact_mode=False)
    if {entry.name for entry in root.iterdir()} != {"ribbon.xml", "js"}:
        raise WPSAddinSecurityError("Add-in asset root does not match the exact Mac loader layout")
    js_root = root / "js"
    if js_root.is_symlink() or not js_root.is_dir() or {entry.name for entry in js_root.iterdir()} != {"main.js"}:
        raise WPSAddinSecurityError("Add-in js asset root does not contain only main.js")
    _assert_directory_info(
        os.lstat(js_root), context="fixed Add-in js asset root", exact_mode=False
    )
    manifest: dict[str, dict[str, Any]] = {}
    asset_data: dict[str, bytes] = {}
    for relative in sorted(_REQUIRED_ASSETS):
        entry = root / relative
        if entry.is_symlink() or not entry.is_file():
            raise WPSAddinSecurityError(f"Add-in asset is missing or unsafe: {relative}")
        data, _ = _bounded_owner_read(
            entry,
            root=root,
            max_bytes=MAX_ASSET_BYTES,
            context=f"Add-in asset {relative}",
            exact_directory_mode=False,
        )
        assert data is not None
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise WPSAddinSecurityError(f"Add-in asset is not UTF-8: {relative}") from exc
        # The Ribbon namespace is an XML identifier, not a network location.
        scan_text = text.replace(
            "http://schemas.microsoft.com/office/2006/01/customui", ""
        )
        for pattern in _FORBIDDEN_ASSET_PATTERNS:
            if pattern.search(scan_text):
                raise WPSAddinSecurityError(
                    f"Add-in asset contains forbidden capability {pattern.pattern!r}: {relative}"
                )
        asset_data[relative] = data
        manifest[relative] = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}

    namespace = "{http://schemas.microsoft.com/office/2006/01/customui}"
    ribbon = _parse_xml_bytes(asset_data["ribbon.xml"], context="ribbon.xml")
    if ribbon.tag != namespace + "customUI" or ribbon.attrib != {"onLoad": "OnAddInLoad"}:
        raise WPSAddinSecurityError("ribbon.xml customUI callback does not match the fixed allowlist")
    if len(ribbon) != 1 or ribbon[0].tag != namespace + "ribbon" or ribbon[0].attrib != {"startFromScratch": "false"}:
        raise WPSAddinSecurityError("ribbon.xml ribbon element does not match the fixed allowlist")
    ribbon_node = ribbon[0]
    if len(ribbon_node) != 1 or ribbon_node[0].tag != namespace + "tabs" or ribbon_node[0].attrib:
        raise WPSAddinSecurityError("ribbon.xml tabs element does not match the fixed allowlist")
    tabs = ribbon_node[0]
    if len(tabs) != 1 or tabs[0].tag != namespace + "tab" or tabs[0].attrib != {
        "id": "gordenTemporaryFixtureTab", "label": "Gorden Temporary", "getVisible": "GetVisible"
    }:
        raise WPSAddinSecurityError("ribbon.xml tab callbacks do not match the fixed allowlist")
    tab = tabs[0]
    if len(tab) != 1 or tab[0].tag != namespace + "group" or tab[0].attrib != {
        "id": "gordenTemporaryFixtureGroup", "label": "Temporary fixture bridge"
    }:
        raise WPSAddinSecurityError("ribbon.xml group does not match the fixed allowlist")
    group = tab[0]
    if len(group) != 1 or group[0].tag != namespace + "button" or group[0].attrib != {
        "id": "gordenTemporaryFixtureButton", "label": "Unavailable",
        "getVisible": "GetVisible", "onAction": "OnAction",
    } or list(group[0]) or (group[0].text or "").strip():
        raise WPSAddinSecurityError("ribbon.xml button callbacks do not match the fixed allowlist")

    main_source = asset_data["js/main.js"].decode("utf-8")
    if main_source.count(_MAIN_CONFIG_MARKER) != 1:
        raise WPSAddinSecurityError("js/main.js must contain one fixed session-config marker")
    for declaration in (
        "function OnAddInLoad(", "function GetVisible(", "function OnAction("
    ):
        if main_source.count(declaration) != 1:
            raise WPSAddinSecurityError("js/main.js does not define every ribbon callback exactly once")
    return manifest


def audit_addin_source(source: str) -> dict[str, Any]:
    """Statically audit one fixed JavaScript source using the asset policy."""

    if not isinstance(source, str) or not source or len(source.encode("utf-8")) > MAX_ASSET_BYTES:
        raise WPSAddinSecurityError("Add-in source is empty or exceeds the safety limit")
    for pattern in _FORBIDDEN_ASSET_PATTERNS:
        if pattern.search(source):
            raise WPSAddinSecurityError(
                f"Add-in source contains forbidden capability {pattern.pattern!r}"
            )
    return {"sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(), "size": len(source.encode("utf-8"))}


def _parse_xml_bytes(data: bytes, *, context: str) -> ET.Element:
    lowered = data.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        raise WPSAddinSecurityError(f"{context} contains a forbidden declaration")
    try:
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        return ET.fromstring(data.decode("utf-8-sig"), parser=parser)
    except (UnicodeDecodeError, ET.ParseError) as exc:
        raise WPSAddinSecurityError(f"{context} is not bounded UTF-8 XML") from exc


def _parse_bounded_xml(
    path: Path,
    *,
    context: str,
    trusted_root: Path | None = None,
    exact_directory_mode: bool = True,
) -> ET.Element:
    data, _ = _bounded_owner_read(
        path,
        root=trusted_root,
        max_bytes=MAX_PUBLISH_XML_BYTES,
        context=context,
        exact_directory_mode=exact_directory_mode,
    )
    assert data is not None
    return _parse_xml_bytes(data, context=context)


def _parse_publish_bytes(data: bytes) -> ET.Element:
    root = _parse_xml_bytes(data, context="publish.xml")
    if root.tag != "jsplugins" or root.attrib:
        raise WPSAddinSecurityError("publish.xml root must be an attribute-free jsplugins element")
    for child in root:
        if not isinstance(child.tag, str):
            continue
        if child.tag not in {"jsplugin", "jspluginonline"}:
            raise WPSAddinSecurityError("publish.xml contains an unsupported element")
        if list(child) or (child.text or "").strip():
            raise WPSAddinSecurityError("publish.xml plugin entries must be empty elements")
    return root


def _read_publish(
    path: Path,
    *,
    locked_root_descriptor: int | None = None,
    locked_root_identity: Mapping[str, Any] | None = None,
) -> tuple[ET.Element, bool, str | None, bytes | None, dict[str, Any] | None]:
    data, identity = _bounded_owner_read(
        path,
        root=path.parent,
        max_bytes=MAX_PUBLISH_XML_BYTES,
        context="publish.xml",
        allow_absent=True,
        exact_directory_mode=False,
        locked_root_descriptor=locked_root_descriptor,
        locked_root_identity=locked_root_identity,
    )
    if data is None:
        return ET.Element("jsplugins"), False, None, None, None
    root = _parse_publish_bytes(data)
    assert identity is not None
    return root, True, identity["sha256"], data, identity


def _parse_authaddin_bytes(data: bytes) -> dict[str, Any]:
    """Accept only the small, observed WPP trust-store schema.

    This is intentionally narrower than a generic JSON editor: unknown schema
    must fail closed rather than turn a cleanup transaction into a trust-store
    migration.
    """

    value = _strict_json(data, context="authaddin.json", limit=MAX_AUTHADDIN_BYTES)
    if not isinstance(value, dict) or set(value) != {"wpp"}:
        raise WPSAddinSecurityError("authaddin.json has an unsupported schema")
    wpp = value.get("wpp")
    if not isinstance(wpp, dict) or "namelist" not in wpp:
        raise WPSAddinSecurityError("authaddin.json has an unsupported WPP schema")
    namelist = wpp.get("namelist")
    if namelist is None:
        if set(wpp) != {"namelist"}:
            raise WPSAddinSecurityError("authaddin.json has an unsupported WPP schema")
        return value
    if isinstance(namelist, str):
        if not _HEX_32.fullmatch(namelist) or set(wpp) != {"namelist", namelist}:
            raise WPSAddinSecurityError("authaddin.json has an unsupported WPP schema")
        entry = wpp.get(namelist)
        if not isinstance(entry, dict) or set(entry) != {"enable", "isload", "md5", "mode", "name", "path"}:
            raise WPSAddinSecurityError("authaddin.json trust entry has an unsupported schema")
        if not isinstance(entry.get("enable"), bool) or entry.get("isload") is not True:
            raise WPSAddinSecurityError("authaddin.json trust entry flags are unsafe")
        if not isinstance(entry.get("mode"), int) or isinstance(entry.get("mode"), bool) or entry["mode"] != 1:
            raise WPSAddinSecurityError("authaddin.json trust entry mode is unsafe")
        if not isinstance(entry.get("md5"), str) or not _HEX_88.fullmatch(entry["md5"]):
            raise WPSAddinSecurityError("authaddin.json trust entry md5 is unsafe")
        if not isinstance(entry.get("name"), str) or not entry["name"]:
            raise WPSAddinSecurityError("authaddin.json trust entry name is unsafe")
        if not isinstance(entry.get("path"), str) or not entry["path"]:
            raise WPSAddinSecurityError("authaddin.json trust entry path is unsafe")
        return value
    if set(wpp) != {"namelist"}:
        raise WPSAddinSecurityError("authaddin.json has an unsupported WPP schema")
    entries: list[tuple[str | None, Any]]
    if isinstance(namelist, dict):
        entries = list(namelist.items())
    elif isinstance(namelist, list):
        entries = [(None, item) for item in namelist]
    else:
        raise WPSAddinSecurityError("authaddin.json namelist has an unsupported type")
    for key, entry in entries:
        if key is not None and (not isinstance(key, str) or not key):
            raise WPSAddinSecurityError("authaddin.json namelist key is unsafe")
        if not isinstance(entry, dict) or set(entry) != {"name", "path", "enable"}:
            raise WPSAddinSecurityError("authaddin.json trust entry has an unsupported schema")
        if not isinstance(entry.get("name"), str) or not entry["name"]:
            raise WPSAddinSecurityError("authaddin.json trust entry name is unsafe")
        if not isinstance(entry.get("path"), str) or not entry["path"]:
            raise WPSAddinSecurityError("authaddin.json trust entry path is unsafe")
        if not isinstance(entry.get("enable"), bool):
            raise WPSAddinSecurityError("authaddin.json trust entry enable flag is unsafe")
        if key is not None and key != entry["name"]:
            raise WPSAddinSecurityError("authaddin.json trust entry key/name mismatch")
    return value


def _read_authaddin(
    path: Path,
    *,
    locked_root_descriptor: int | None = None,
    locked_root_identity: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any] | None, bool, bytes | None, dict[str, Any] | None]:
    data, identity = _bounded_owner_read(
        path,
        root=path.parent,
        max_bytes=MAX_AUTHADDIN_BYTES,
        context="authaddin.json",
        allow_absent=True,
        exact_directory_mode=False,
        locked_root_descriptor=locked_root_descriptor,
        locked_root_identity=locked_root_identity,
    )
    if data is None:
        return None, False, None, None
    return _parse_authaddin_bytes(data), True, data, identity


def _authaddin_own_entry(
    entry: Any,
    *,
    addin_name: str,
    payload_name: str,
    target_root: Path,
) -> bool:
    if not isinstance(entry, dict):
        return False
    expected_paths = {
        payload_name,
        str(target_root),
        f"file://{target_root}",
    }
    legacy_entry = (
        set(entry) == {"name", "path", "enable"}
        and entry.get("name") == addin_name
        and entry.get("path") in expected_paths
        and entry.get("enable") is False
    )
    observed_entry = (
        set(entry) == {"enable", "isload", "md5", "mode", "name", "path"}
        and entry.get("name") == addin_name
        and entry.get("path") == str(target_root) + "_1.0.0"
        and entry.get("enable") in {False, True}
        and isinstance(entry.get("enable"), bool)
        and entry.get("isload") is True
        and isinstance(entry.get("md5"), str)
        and _HEX_88.fullmatch(entry["md5"]) is not None
        and entry.get("mode") == 1
        and not isinstance(entry.get("mode"), bool)
    )
    return legacy_entry or observed_entry


def _is_exact_own_authaddin_delta(
    before: Mapping[str, Any] | None,
    current: Mapping[str, Any] | None,
    *,
    addin_name: str,
    payload_name: str,
    target_root: Path,
) -> bool:
    """Return true only for one disabled, controller-owned trust addition."""

    if current is None:
        return False
    if before is None:
        before_namelist: Any = None
    else:
        if set(before) != {"wpp"} or not isinstance(before.get("wpp"), Mapping):
            return False
        before_namelist = before["wpp"].get("namelist")
    if set(current) != {"wpp"} or not isinstance(current.get("wpp"), Mapping):
        return False
    current_namelist = current["wpp"].get("namelist")
    if isinstance(current_namelist, str):
        return (
            before_namelist is None
            and _HEX_32.fullmatch(current_namelist) is not None
            and set(current["wpp"]) == {"namelist", current_namelist}
            and _authaddin_own_entry(
                current["wpp"].get(current_namelist),
                addin_name=addin_name,
                payload_name=payload_name,
                target_root=target_root,
            )
        )
    if isinstance(current_namelist, dict):
        if before_namelist is None:
            added = current_namelist
        elif isinstance(before_namelist, dict):
            if any(key not in current_namelist or current_namelist[key] != value for key, value in before_namelist.items()):
                return False
            added = {key: value for key, value in current_namelist.items() if key not in before_namelist}
        else:
            return False
        return len(added) == 1 and next(iter(added)) == addin_name and _authaddin_own_entry(
            next(iter(added.values())), addin_name=addin_name, payload_name=payload_name, target_root=target_root,
        )
    if isinstance(current_namelist, list):
        if before_namelist is None:
            prefix: list[Any] = []
        elif isinstance(before_namelist, list):
            prefix = before_namelist
        else:
            return False
        return (
            len(current_namelist) == len(prefix) + 1
            and current_namelist[:len(prefix)] == prefix
            and _authaddin_own_entry(
                current_namelist[-1], addin_name=addin_name, payload_name=payload_name, target_root=target_root,
            )
        )
    return False


def _parse_publish(path: Path) -> tuple[ET.Element, bool, str | None]:
    root, existed, digest, _, _ = _read_publish(path)
    return root, existed, digest


def _publish_bytes(root: ET.Element) -> bytes:
    ET.indent(root, space="  ")
    body = ET.tostring(root, encoding="utf-8", short_empty_elements=True)
    data = b'<?xml version="1.0" encoding="UTF-8"?>\n' + body + b"\n"
    if len(data) > MAX_PUBLISH_XML_BYTES:
        raise WPSAddinSecurityError("publish.xml output exceeds the safety limit")
    return data


def _file_identity(path: Path) -> dict[str, Any] | None:
    _, identity = _bounded_owner_read(
        path,
        root=path.parent,
        max_bytes=MAX_PUBLISH_XML_BYTES,
        context="publish.xml identity",
        allow_absent=True,
        exact_directory_mode=False,
    )
    return identity


def _file_identity_at(
    parent_descriptor: int,
    name: str,
) -> dict[str, Any] | None:
    _, identity = _bounded_owner_read_at(
        parent_descriptor,
        name,
        max_bytes=MAX_PUBLISH_XML_BYTES,
        context="publish.xml identity",
        allow_absent=True,
    )
    return identity


def _assert_file_identity_at(
    parent_descriptor: int,
    name: str,
    expected: Mapping[str, Any] | None,
) -> None:
    if _file_identity_at(parent_descriptor, name) != (
        dict(expected) if expected is not None else None
    ):
        raise WPSAddinSecurityError("publish.xml changed during the registry transaction")


def _assert_file_identity(path: Path, expected: Mapping[str, Any] | None) -> None:
    if _file_identity(path) != (dict(expected) if expected is not None else None):
        raise WPSAddinSecurityError("publish.xml changed during the registry transaction")


def _unlink_expected_file(
    path: Path,
    *,
    expected: Mapping[str, Any],
    root: Path | None = None,
    exact_directory_mode: bool = False,
    root_exact_directory_mode: bool | None = None,
    locked_root_descriptor: int | None = None,
    locked_root_identity: Mapping[str, Any] | None = None,
) -> None:
    trusted_root = (root or path.parent).expanduser().absolute()
    if locked_root_descriptor is not None:
        if locked_root_identity is None:
            raise WPSAddinSecurityError(f"unlink {path.name} has an invalid locked-root binding")
        parent_descriptor, chain = _open_directory_chain_from_locked_root(
            trusted_root,
            path.parent,
            root_descriptor=locked_root_descriptor,
            root_identity=locked_root_identity,
            context=f"unlink {path.name}",
            exact_mode=exact_directory_mode,
        )
    else:
        parent_descriptor, chain = _open_directory_chain(
            trusted_root,
            path.parent,
            context=f"unlink {path.name}",
            exact_mode=exact_directory_mode,
            root_exact_mode=root_exact_directory_mode,
        )
    try:
        _assert_file_identity_at(parent_descriptor, path.name, expected)
        _assert_directory_chain_unchanged(chain, context=f"unlink {path.name}")
        os.unlink(path.name, dir_fd=parent_descriptor)
        os.fsync(parent_descriptor)
        if _file_identity_at(parent_descriptor, path.name) is not None:
            raise WPSAddinSecurityError(f"{path.name} still exists after bounded unlink")
        _assert_directory_chain_unchanged(chain, context=f"unlink {path.name}")
    finally:
        os.close(parent_descriptor)


def _restore_publish(
    path: Path,
    *,
    before_bytes: bytes | None,
    expected_current: Mapping[str, Any] | None,
    locked_root_descriptor: int | None = None,
    locked_root_identity: Mapping[str, Any] | None = None,
) -> None:
    if locked_root_descriptor is None:
        _assert_file_identity(path, expected_current)
    else:
        if locked_root_identity is None:
            raise WPSAddinSecurityError("publish restore has an invalid locked-root binding")
        _assert_locked_root(path.parent, locked_root_descriptor, locked_root_identity, context="publish restore")
        if _file_identity_at(locked_root_descriptor, path.name) != (
            dict(expected_current) if expected_current is not None else None
        ):
            raise WPSAddinSecurityError("publish.xml changed during the registry transaction")
    if before_bytes is None:
        if expected_current is None:
            raise WPSAddinSecurityError("cannot restore absent publish.xml without current identity")
        _unlink_expected_file(
            path, expected=expected_current, root=path.parent,
            locked_root_descriptor=locked_root_descriptor,
            locked_root_identity=locked_root_identity,
        )
        return
    _atomic_write(
        path,
        before_bytes,
        limit=MAX_PUBLISH_XML_BYTES,
        expected_before=expected_current,
        root=path.parent,
        exact_directory_mode=False,
        locked_root_descriptor=locked_root_descriptor,
        locked_root_identity=locked_root_identity,
    )
    restored, _ = _bounded_owner_read(
        path,
        root=path.parent,
        max_bytes=MAX_PUBLISH_XML_BYTES,
        context="restored publish.xml",
        exact_directory_mode=False,
        locked_root_descriptor=locked_root_descriptor,
        locked_root_identity=locked_root_identity,
    )
    if restored != before_bytes:
        raise WPSAddinSecurityError("failed to restore the original publish.xml bytes")


def _payload_manifest(
    root: Path,
    *,
    trusted_root: Path | None = None,
    trusted_root_exact_mode: bool = True,
) -> dict[str, dict[str, Any]]:
    if root.is_symlink() or not root.is_dir():
        raise WPSAddinSecurityError("payload root is missing or unsafe")
    anchor = trusted_root or root
    anchor_exact_mode = trusted_root_exact_mode if trusted_root is not None else True
    _assert_private_chain(root, anchor, root_exact_mode=anchor_exact_mode)
    result: dict[str, dict[str, Any]] = {}
    for current, directories, files in os.walk(root, followlinks=False):
        current_path = Path(current)
        _assert_private_chain(
            current_path,
            anchor,
            root_exact_mode=anchor_exact_mode,
        )
        for name in directories:
            child = current_path / name
            if child.is_symlink():
                raise WPSAddinSecurityError("payload directory symlink is forbidden")
        for name in files:
            child = current_path / name
            data = _read_private_file(
                child,
                root=anchor,
                max_bytes=MAX_FIXTURE_BYTES,
                context="temporary payload file",
                root_exact_mode=anchor_exact_mode,
            )
            relative = child.relative_to(root).as_posix()
            if relative in result:
                raise WPSAddinSecurityError("duplicate payload path")
            result[relative] = {
                "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data),
            }
    return dict(sorted(result.items()))


def _cleanup_partial_payload(
    root: Path,
    *,
    root_identity: Mapping[str, Any],
    created_files: Sequence[tuple[Path, Mapping[str, Any]]],
    created_directories: Sequence[tuple[Path, Mapping[str, Any]]],
    trusted_root: Path | None = None,
    trusted_root_exact_mode: bool = True,
) -> None:
    """Remove only identities created by the interrupted copy transaction."""

    anchor = trusted_root or root
    anchor_exact_mode = trusted_root_exact_mode if trusted_root is not None else True
    _assert_private_chain(root, anchor, root_exact_mode=anchor_exact_mode)
    current_root = os.lstat(root)
    if _directory_identity(current_root) != dict(root_identity):
        raise WPSAddinSecurityError(
            "partial payload root identity changed; retained for audit"
        )
    for path, expected in reversed(created_files):
        data, observed = _bounded_owner_read(
            path,
            root=anchor,
            max_bytes=MAX_FIXTURE_BYTES,
            context="partial payload cleanup",
            root_exact_directory_mode=anchor_exact_mode,
        )
        assert data is not None and observed is not None
        if any(
            observed.get(key) != expected.get(key)
            for key in ("device", "inode", "uid", "mode", "size", "mtime_ns", "ctime_ns", "sha256")
        ):
            raise WPSAddinSecurityError(
                "partial payload file identity changed; retained for audit"
            )
        path.unlink()
    for path, expected in reversed(created_directories):
        current = os.lstat(path)
        if _directory_identity(current) != dict(expected):
            raise WPSAddinSecurityError(
                "partial payload directory identity changed; retained for audit"
            )
        path.rmdir()
    current_root = os.lstat(root)
    if _directory_identity(current_root) != dict(root_identity):
        raise WPSAddinSecurityError(
            "partial payload root identity changed before removal; retained for audit"
        )
    root.rmdir()


def _copy_payload(
    source: Path,
    destination: Path,
    expected: Mapping[str, Any],
    *,
    destination_trusted_root: Path | None = None,
    destination_trusted_root_exact_mode: bool = True,
) -> None:
    if destination.exists() or destination.is_symlink():
        raise WPSAddinSecurityError("registration payload destination already exists")
    try:
        os.mkdir(destination, 0o700)
    except FileExistsError as exc:
        raise WPSAddinSecurityError(
            "registration payload destination appeared during exclusive creation"
        ) from exc
    root_identity = _directory_identity(os.lstat(destination))
    created_files: list[tuple[Path, Mapping[str, Any]]] = []
    created_directories: list[tuple[Path, Mapping[str, Any]]] = []
    try:
        _assert_private_chain(source, source)
        destination_anchor = destination_trusted_root or destination
        destination_anchor_exact_mode = (
            destination_trusted_root_exact_mode
            if destination_trusted_root is not None
            else True
        )
        _assert_private_chain(
            destination,
            destination_anchor,
            root_exact_mode=destination_anchor_exact_mode,
        )
        for relative, evidence in sorted(expected.items()):
            if not isinstance(relative, str) or relative.startswith("/") or ".." in Path(relative).parts:
                raise WPSAddinSecurityError("payload manifest contains an unsafe path")
            source_file = source / relative
            _assert_private_chain(source_file.parent, source)
            _regular_owner_file(source_file, max_bytes=MAX_FIXTURE_BYTES)
            parent = destination
            for part in Path(relative).parts[:-1]:
                parent = parent / part
                if not parent.exists():
                    os.mkdir(parent, 0o700)
                    created_directories.append(
                        (parent, _directory_identity(os.lstat(parent)))
                    )
                _assert_private_chain(
                    parent,
                    destination_anchor,
                    root_exact_mode=destination_anchor_exact_mode,
                )
            target = destination / relative
            legacy_wps._copy_regular_nofollow(source_file, target, max_bytes=MAX_FIXTURE_BYTES)
            target_data, target_identity = _bounded_owner_read(
                target,
                root=destination_anchor,
                max_bytes=MAX_FIXTURE_BYTES,
                context="registered payload file",
                root_exact_directory_mode=destination_anchor_exact_mode,
            )
            assert target_data is not None and target_identity is not None
            created_files.append((target, target_identity))
            if hashlib.sha256(target_data).hexdigest() != evidence.get("sha256") or len(target_data) != evidence.get("size"):
                raise WPSAddinSecurityError("registered payload does not match its manifest")
    except Exception as exc:
        try:
            _cleanup_partial_payload(
                destination,
                root_identity=root_identity,
                created_files=created_files,
                created_directories=created_directories,
                trusted_root=destination_trusted_root,
                trusted_root_exact_mode=destination_trusted_root_exact_mode,
            )
        except Exception as cleanup_exc:
            raise WPSAddinSecurityError(
                f"payload copy failed and exact cleanup was incomplete: {cleanup_exc}"
            ) from exc
        raise
    if _payload_manifest(
        destination,
        trusted_root=destination_trusted_root,
        trusted_root_exact_mode=destination_trusted_root_exact_mode,
    ) != dict(expected):
        try:
            _cleanup_partial_payload(
                destination,
                root_identity=root_identity,
                created_files=created_files,
                created_directories=created_directories,
                trusted_root=destination_trusted_root,
                trusted_root_exact_mode=destination_trusted_root_exact_mode,
            )
        except Exception as cleanup_exc:
            raise WPSAddinSecurityError(
                f"registered payload manifest mismatch and exact cleanup was incomplete: {cleanup_exc}"
            ) from cleanup_exc
        raise WPSAddinSecurityError("registered payload manifest mismatch")


def _open_private_directory_at(parent_descriptor: int, name: str, *, context: str) -> tuple[int, dict[str, Any]]:
    if not name or name in {".", ".."} or "/" in name or "\\" in name:
        raise WPSAddinSecurityError(f"{context} has an unsafe directory name")
    before = os.stat(name, dir_fd=parent_descriptor, follow_symlinks=False)
    if stat.S_ISLNK(before.st_mode):
        raise WPSAddinSecurityError(f"{context} directory symlink is forbidden")
    descriptor = os.open(name, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0), dir_fd=parent_descriptor)
    try:
        opened = os.fstat(descriptor)
        if not _same_opened_file(before, opened):
            raise WPSAddinSecurityError(f"{context} directory changed while it was opened")
        _assert_directory_info(opened, context=context, exact_mode=True)
        return descriptor, _directory_identity(opened)
    except Exception:
        os.close(descriptor)
        raise


def _scan_private_payload_at(
    descriptor: int,
    *,
    context: str,
    prefix: str = "",
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Enumerate an opened private payload without resolving any path names."""

    files: dict[str, dict[str, Any]] = {}
    directories: dict[str, dict[str, Any]] = {prefix: _directory_identity(os.fstat(descriptor))}
    for name in sorted(os.listdir(descriptor)):
        relative = f"{prefix}/{name}" if prefix else name
        info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
        if stat.S_ISLNK(info.st_mode):
            raise WPSAddinSecurityError(f"{context} contains a symlink")
        if stat.S_ISDIR(info.st_mode):
            child, identity = _open_private_directory_at(descriptor, name, context=context)
            try:
                child_files, child_directories = _scan_private_payload_at(
                    child,
                    context=context,
                    prefix=relative,
                )
                files.update(child_files)
                directories.update(child_directories)
                directories[relative] = identity
            finally:
                os.close(child)
            continue
        data, identity = _bounded_owner_read_at(
            descriptor,
            name,
            max_bytes=MAX_FIXTURE_BYTES,
            context=context,
        )
        assert data is not None and identity is not None
        files[relative] = {"sha256": identity["sha256"], "size": identity["size"], "identity": identity}
    return files, directories


def _copy_payload_at(
    source: Path,
    payload_name: str,
    expected: Mapping[str, Any],
    *,
    root: Path,
    root_descriptor: int,
    root_identity: Mapping[str, Any],
) -> None:
    """Copy one hash-locked payload under the lock-held WPS root descriptor."""

    _assert_locked_root(root, root_descriptor, root_identity, context="payload copy")
    try:
        os.stat(payload_name, dir_fd=root_descriptor, follow_symlinks=False)
    except FileNotFoundError:
        pass
    else:
        raise WPSAddinSecurityError("registration payload destination already exists")
    os.mkdir(payload_name, 0o700, dir_fd=root_descriptor)
    target_descriptor, target_identity = _open_private_directory_at(
        root_descriptor,
        payload_name,
        context="registered payload root",
    )
    created_files: list[tuple[tuple[str, ...], Mapping[str, Any]]] = []
    created_directories: list[tuple[tuple[str, ...], Mapping[str, Any]]] = []
    try:
        _assert_private_chain(source, source)
        for relative, evidence in sorted(expected.items()):
            if not isinstance(relative, str) or relative.startswith("/") or ".." in Path(relative).parts:
                raise WPSAddinSecurityError("payload manifest contains an unsafe path")
            source_file = source / relative
            data = _read_private_file(
                source_file,
                root=source,
                max_bytes=MAX_FIXTURE_BYTES,
                context="prepared payload source",
            )
            if hashlib.sha256(data).hexdigest() != evidence.get("sha256") or len(data) != evidence.get("size"):
                raise WPSAddinSecurityError("prepared payload does not match its manifest")
            parent_descriptor = os.dup(target_descriptor)
            try:
                for part in Path(relative).parts[:-1]:
                    try:
                        os.mkdir(part, 0o700, dir_fd=parent_descriptor)
                        _, directory_identity = _open_private_directory_at(
                            parent_descriptor, part, context="registered payload directory"
                        )
                        created_directories.append((Path(relative).parts[:Path(relative).parts.index(part) + 1], directory_identity))
                    except FileExistsError:
                        pass
                    child, _ = _open_private_directory_at(
                        parent_descriptor,
                        part,
                        context="registered payload directory",
                    )
                    os.close(parent_descriptor)
                    parent_descriptor = child
                leaf = Path(relative).name
                file_descriptor = os.open(
                    leaf,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                    0o600,
                    dir_fd=parent_descriptor,
                )
                try:
                    view = memoryview(data)
                    while view:
                        written = os.write(file_descriptor, view)
                        if written <= 0:
                            raise OSError("short payload write")
                        view = view[written:]
                    os.fsync(file_descriptor)
                finally:
                    os.close(file_descriptor)
                created_files.append((Path(relative).parts, _stat_identity(
                    os.stat(leaf, dir_fd=parent_descriptor, follow_symlinks=False), data
                )))
                copied, copied_identity = _bounded_owner_read_at(
                    parent_descriptor,
                    leaf,
                    max_bytes=MAX_FIXTURE_BYTES,
                    context="registered payload file",
                )
                if copied != data or copied_identity is None:
                    raise WPSAddinSecurityError("registered payload changed before verification")
            finally:
                os.close(parent_descriptor)
        files, _ = _scan_private_payload_at(target_descriptor, context="registered payload")
        observed = {name: {"sha256": item["sha256"], "size": item["size"]} for name, item in files.items()}
        if observed != dict(expected):
            raise WPSAddinSecurityError("registered payload manifest mismatch")
        _assert_locked_root(root, root_descriptor, root_identity, context="payload copy")
    except Exception as exc:
        try:
            def open_parent(parts: tuple[str, ...]) -> int:
                descriptor = os.dup(target_descriptor)
                for part in parts:
                    child, _ = _open_private_directory_at(descriptor, part, context="partial payload cleanup")
                    os.close(descriptor)
                    descriptor = child
                return descriptor

            for parts, expected_identity in sorted(created_files, key=lambda item: len(item[0]), reverse=True):
                parent = open_parent(parts[:-1])
                try:
                    data, observed = _bounded_owner_read_at(
                        parent, parts[-1], max_bytes=MAX_FIXTURE_BYTES,
                        context="partial payload cleanup",
                    )
                    fresh = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
                    if data is None or observed != dict(expected_identity) or any(
                        getattr(fresh, field) != expected_identity[key]
                        for field, key in (
                            ("st_dev", "device"), ("st_ino", "inode"), ("st_uid", "uid"),
                            ("st_mode", "mode"), ("st_size", "size"), ("st_mtime_ns", "mtime_ns"),
                            ("st_ctime_ns", "ctime_ns"),
                        )
                    ):
                        raise WPSAddinSecurityError("partial payload file identity changed; retained for audit")
                    os.unlink(parts[-1], dir_fd=parent)
                finally:
                    os.close(parent)
            for parts, expected_identity in sorted(created_directories, key=lambda item: len(item[0]), reverse=True):
                parent = open_parent(parts[:-1])
                try:
                    current = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
                    opened, opened_identity = _open_private_directory_at(
                        parent, parts[-1], context="partial payload cleanup"
                    )
                    try:
                        fresh = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
                        if (
                            _directory_identity(current) != dict(expected_identity)
                            or opened_identity != dict(expected_identity)
                            or _directory_identity(fresh) != dict(expected_identity)
                        ):
                            raise WPSAddinSecurityError(
                                "partial payload directory identity changed; retained for audit"
                            )
                        os.rmdir(parts[-1], dir_fd=parent)
                    finally:
                        os.close(opened)
                finally:
                    os.close(parent)
            current = os.stat(payload_name, dir_fd=root_descriptor, follow_symlinks=False)
            if _directory_identity(current) != target_identity:
                raise WPSAddinSecurityError("partial payload root identity changed; retained for audit")
            os.close(target_descriptor)
            target_descriptor = -1
            os.rmdir(payload_name, dir_fd=root_descriptor)
        except Exception as cleanup_exc:
            raise WPSAddinSecurityError(f"payload copy failed and exact cleanup was incomplete: {cleanup_exc}") from exc
        raise
    finally:
        if target_descriptor >= 0:
            os.close(target_descriptor)


def _remove_known_payload_at(
    payload_name: str,
    initial: Mapping[str, Any],
    *,
    root: Path,
    root_descriptor: int,
    root_identity: Mapping[str, Any],
) -> None:
    """Remove only a fully scanned, hash-locked payload below the held root FD."""

    _assert_locked_root(root, root_descriptor, root_identity, context="payload cleanup")
    target_descriptor, target_identity = _open_private_directory_at(
        root_descriptor,
        payload_name,
        context="temporary payload root",
    )
    try:
        files, directories = _validate_known_payload_at(
            payload_name,
            initial,
            root_descriptor=root_descriptor,
            context="temporary payload cleanup",
        )

        def remove_directory(descriptor: int, prefix: str) -> None:
            for name in sorted(os.listdir(descriptor)):
                relative = f"{prefix}/{name}" if prefix else name
                info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):
                    child, expected_directory = _open_private_directory_at(
                        descriptor, name, context="temporary payload cleanup"
                    )
                    try:
                        if directories.get(relative) != expected_directory:
                            raise WPSAddinSecurityError("temporary payload directory changed and was retained")
                        remove_directory(child, relative)
                    finally:
                        os.close(child)
                    current = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
                    if _directory_identity(current) != expected_directory:
                        raise WPSAddinSecurityError("temporary payload directory changed and was retained")
                    os.rmdir(name, dir_fd=descriptor)
                    continue
                data, identity = _bounded_owner_read_at(
                    descriptor, name, max_bytes=MAX_FIXTURE_BYTES, context="temporary payload cleanup"
                )
                expected_file = files.get(relative, {}).get("identity")
                if expected_file is None or identity != expected_file:
                    raise WPSAddinSecurityError("temporary payload file changed and was retained")
                fresh = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
                if any(
                    getattr(fresh, field) != expected_file[key]
                    for field, key in (
                        ("st_dev", "device"), ("st_ino", "inode"), ("st_uid", "uid"),
                        ("st_mode", "mode"), ("st_size", "size"),
                        ("st_mtime_ns", "mtime_ns"), ("st_ctime_ns", "ctime_ns"),
                    )
                ):
                    raise WPSAddinSecurityError("temporary payload file changed and was retained")
                os.unlink(name, dir_fd=descriptor)
            if os.listdir(descriptor):
                raise WPSAddinSecurityError("temporary payload cleanup encountered residual files")

        remove_directory(target_descriptor, "")
    finally:
        os.close(target_descriptor)
    current = os.stat(payload_name, dir_fd=root_descriptor, follow_symlinks=False)
    if _directory_identity(current) != target_identity:
        raise WPSAddinSecurityError("temporary payload root changed and was retained")
    _assert_locked_root(root, root_descriptor, root_identity, context="payload cleanup")
    os.rmdir(payload_name, dir_fd=root_descriptor)
    _assert_locked_root(root, root_descriptor, root_identity, context="payload cleanup")


def _validate_known_payload_at(
    payload_name: str,
    initial: Mapping[str, Any],
    *,
    root_descriptor: int,
    context: str,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    descriptor, _ = _open_private_directory_at(root_descriptor, payload_name, context=context)
    try:
        files, directories = _scan_private_payload_at(descriptor, context=context)
    finally:
        os.close(descriptor)
    allowed_runtime = {
        "mailbox/response.v1.json", "mailbox/output.pptx",
        "mailbox/preview.pdf", "mailbox/preview.png",
    }
    unknown = set(files) - set(initial) - allowed_runtime
    if unknown:
        raise WPSAddinSecurityError(f"temporary payload contains unknown files and was retained: {sorted(unknown)}")
    for relative, evidence in initial.items():
        observed = files.get(relative)
        if observed is None:
            raise WPSAddinSecurityError("temporary payload lost an initial file and was retained")
        if relative != "mailbox/fixture.pptx" and (
            observed["sha256"] != evidence.get("sha256") or observed["size"] != evidence.get("size")
        ):
            raise WPSAddinSecurityError(f"temporary payload asset changed and was retained: {relative}")
    return files, directories


def _validate_known_payload(
    root: Path,
    initial: Mapping[str, Any],
    *,
    trusted_root: Path | None = None,
    trusted_root_exact_mode: bool = True,
) -> dict[str, dict[str, Any]]:
    allowed_runtime = {
        "mailbox/response.v1.json",
        "mailbox/output.pptx",
        "mailbox/preview.pdf",
        "mailbox/preview.png",
    }
    observed = _payload_manifest(
        root,
        trusted_root=trusted_root,
        trusted_root_exact_mode=trusted_root_exact_mode,
    )
    unknown = set(observed) - set(initial) - allowed_runtime
    if unknown:
        raise WPSAddinSecurityError(
            f"temporary payload contains unknown files and was retained: {sorted(unknown)}"
        )
    for relative, expected in initial.items():
        path = root / relative
        if not path.exists():
            raise WPSAddinSecurityError("temporary payload lost an initial file and was retained")
        # WPS may save the disposable working fixture; every other prepared
        # asset remains hash-locked through cleanup.
        data = _read_private_file(
            path,
            root=trusted_root or root,
            max_bytes=MAX_FIXTURE_BYTES,
            context="temporary payload validation",
            root_exact_mode=(
                trusted_root_exact_mode if trusted_root is not None else True
            ),
        )
        if relative != "mailbox/fixture.pptx" and hashlib.sha256(data).hexdigest() != expected.get("sha256"):
            raise WPSAddinSecurityError(
                f"temporary payload asset changed and was retained: {relative}"
            )
    return observed


def _remove_known_payload(
    root: Path,
    initial: Mapping[str, Any],
    *,
    trusted_root: Path | None = None,
    trusted_root_exact_mode: bool = True,
) -> None:
    observed = _validate_known_payload(
        root,
        initial,
        trusted_root=trusted_root,
        trusted_root_exact_mode=trusted_root_exact_mode,
    )
    for relative in sorted(observed, key=lambda item: len(Path(item).parts), reverse=True):
        path = root / relative
        if path.is_symlink() or not path.is_file():
            raise WPSAddinSecurityError("temporary payload leaf is unsafe")
        path.unlink()
    for current, directories, files in os.walk(root, topdown=False):
        if files:
            raise WPSAddinSecurityError("temporary payload cleanup encountered residual files")
        for name in directories:
            (Path(current) / name).rmdir()
    root.rmdir()


class WPSAddinFallbackAdapter:
    """Controller-owned offline Add-in fallback, blocked pending live evidence."""

    def __init__(
        self,
        run_root: str | os.PathLike[str],
        *,
        app_bundle: str | os.PathLike[str] = DEFAULT_WPS_APP,
        asset_root: str | os.PathLike[str] = _ASSET_ROOT,
        jsaddons_root: str | os.PathLike[str] | None = None,
        container_bundle_id: str | None = None,
        functional_evidence_path: str | os.PathLike[str] | None = None,
        functional_evidence_sha256: str | None = None,
        _runner: legacy_wps.Runner | None = None,
        _process_probe: _PROCESS_PROBE | None = None,
        _allow_test_jsaddons_root: bool = False,
    ) -> None:
        self._supplied_run_root = Path(run_root).expanduser().absolute()
        self.run_root = self._supplied_run_root.resolve()
        self.app_bundle = Path(app_bundle).expanduser().resolve()
        self.asset_root = Path(asset_root).expanduser().resolve()
        self.launcher = self.app_bundle / "Contents" / "MacOS" / "wpsoffice"
        self.runner_binary = (
            self.app_bundle
            / "Contents/Frameworks/office6/addons/kwpsjsrunner/kwpsjsrunner.framework/Versions/A/kwpsjsrunner"
        )
        self.api_common = self.app_bundle / "Contents/Resources/office6/addons/kwpsapiex/common.js"
        self.api_wpp = self.app_bundle / "Contents/Resources/office6/addons/kwpsapiex/wpp.js"
        self.container_bundle_id = container_bundle_id or EXPECTED_APP_BUNDLE_ID
        self.container_root = (
            Path.home() / "Library" / "Containers" / self.container_bundle_id
        ).absolute()
        self.container_data_root = (self.container_root / "Data").absolute()
        self.container_metadata = (
            self.container_root / ".com.apple.containermanagerd.metadata.plist"
        )
        default_jsaddons = self.container_data_root / ".kingsoft/wps/jsaddons"
        self.jsaddons_root = (
            Path(jsaddons_root).expanduser().absolute()
            if jsaddons_root is not None
            else default_jsaddons
        )
        self.publish_xml = self.jsaddons_root / "publish.xml"
        self.authaddin_json = self.jsaddons_root / "authaddin.json"
        self.blockhost_ini = self.jsaddons_root / "jsaddinblockhost.ini"
        self.functional_evidence_path = (
            Path(functional_evidence_path).expanduser().absolute()
            if functional_evidence_path is not None
            else None
        )
        self.expected_functional_evidence_sha256 = functional_evidence_sha256
        self._runner = _runner or legacy_wps._run_bounded
        self._process_probe_override = _process_probe
        self._allow_test_jsaddons_root = _allow_test_jsaddons_root

    def _load_functional_evidence(
        self,
        *,
        capability_fingerprint: str,
        host_version: str | None,
        asset_manifest: Mapping[str, Any],
        adapter_source_sha256: str | None,
        container_identity: Mapping[str, Any],
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Validate an independent compatibility manifest without installing.

        The manifest proves only that these exact bytes/build passed the full
        disposable suite.  It never makes the uninstalled ephemeral Add-in a
        currently ready runtime.
        """

        path = self.functional_evidence_path
        expected_digest = self.expected_functional_evidence_sha256
        if path is None and expected_digest is None:
            return None, "no WPS Add-in functional-evidence binding is configured"
        if path is None or not isinstance(expected_digest, str) or not _HEX_64.fullmatch(expected_digest):
            return None, "WPS Add-in functional evidence requires an exact path and SHA-256"
        if path.is_symlink() or not path.is_absolute():
            return None, "WPS Add-in functional evidence path is unsafe"
        try:
            data, identity = _bounded_owner_read(
                path,
                root=path.parent,
                max_bytes=MAX_FUNCTIONAL_EVIDENCE_BYTES,
                context="WPS Add-in functional evidence",
                exact_directory_mode=False,
            )
            assert data is not None and identity is not None
            if identity["sha256"] != expected_digest:
                raise WPSAddinSecurityError("functional-evidence SHA-256 mismatch")
            value = _strict_json(
                data,
                context="WPS Add-in functional evidence",
                limit=MAX_FUNCTIONAL_EVIDENCE_BYTES,
            )
            if not isinstance(value, Mapping):
                raise WPSAddinProtocolError("functional evidence must be an object")
            keys = {
                "schema_version", "host", "backend_id", "suite_id", "status",
                "capability_fingerprint", "host_version", "container_identity",
                "adapter_source_sha256", "asset_manifest", "consecutive_sessions",
                "gates", "capabilities", "network_observation", "fixture_sha256s",
                "evidence_artifacts", "created_at",
                "session_records",
            }
            _exact_keys(value, keys, context="WPS Add-in functional evidence")
            if (
                value.get("schema_version") != FUNCTIONAL_EVIDENCE_SCHEMA
                or value.get("host") != "wps"
                or value.get("backend_id") != BACKEND_ID
                or value.get("suite_id") != FUNCTIONAL_EVIDENCE_SUITE_ID
                or value.get("status") != "passed"
                or value.get("capability_fingerprint") != capability_fingerprint
                or value.get("host_version") != host_version
                or value.get("adapter_source_sha256") != adapter_source_sha256
                or value.get("asset_manifest") != dict(asset_manifest)
            ):
                raise WPSAddinProtocolError(
                    "functional evidence does not bind the current Add-in capability"
                )
            expected_container = {
                "bundle_id": self.container_bundle_id,
                "metadata_sha256": container_identity.get("metadata_sha256"),
            }
            if value.get("container_identity") != expected_container:
                raise WPSAddinProtocolError(
                    "functional evidence does not bind the current WPS container identity"
                )
            runs = value.get("consecutive_sessions")
            if isinstance(runs, bool) or not isinstance(runs, int) or runs < MIN_FUNCTIONAL_FIXTURE_SESSIONS:
                raise WPSAddinProtocolError("functional evidence lacks 30 consecutive sessions")
            gates = value.get("gates")
            if not isinstance(gates, Mapping) or set(gates) != _FUNCTIONAL_GATES or any(
                gates.get(name) != "passed" for name in _FUNCTIONAL_GATES
            ):
                raise WPSAddinProtocolError("functional evidence gate coverage is incomplete")
            capabilities = value.get("capabilities")
            if not isinstance(capabilities, Mapping) or set(capabilities) != _FUNCTIONAL_CAPABILITIES or any(
                capabilities.get(name) != "passed" for name in _FUNCTIONAL_CAPABILITIES
            ):
                raise WPSAddinProtocolError("functional evidence capability coverage is incomplete")
            network = value.get("network_observation")
            if not isinstance(network, Mapping) or set(network) != {
                "total_sample_count", "process_identity_sha256s",
                "outbound_socket_tuple_sha256s", "listening_socket_tuple_sha256s",
                "persistent_process_identity_sha256s", "persistent_service_count",
            }:
                raise WPSAddinProtocolError("functional evidence does not prove zero network/persistence")
            total_samples = network.get("total_sample_count")
            process_identities = network.get("process_identity_sha256s")
            if isinstance(total_samples, bool) or not isinstance(total_samples, int) or total_samples < runs:
                raise WPSAddinProtocolError("functional evidence aggregate network samples are incomplete")
            if not isinstance(process_identities, list) or not process_identities or any(
                not isinstance(item, str) or not _HEX_64.fullmatch(item) for item in process_identities
            ):
                raise WPSAddinProtocolError("functional evidence process identities are invalid")
            if any(network.get(name) != [] for name in (
                "outbound_socket_tuple_sha256s", "listening_socket_tuple_sha256s",
                "persistent_process_identity_sha256s",
            )) or network.get("persistent_service_count") != 0:
                raise WPSAddinProtocolError("functional evidence observed forbidden network/persistence")
            fixtures = value.get("fixture_sha256s")
            if not isinstance(fixtures, list) or not fixtures or len(fixtures) > 128 or any(
                not isinstance(item, str) or not _HEX_64.fullmatch(item) for item in fixtures
            ) or len(set(fixtures)) != len(fixtures):
                raise WPSAddinProtocolError("functional evidence fixture hashes are invalid")
            artifacts = value.get("evidence_artifacts")
            if not isinstance(artifacts, list) or not artifacts or len(artifacts) > 256:
                raise WPSAddinProtocolError("functional evidence artifacts are missing or oversized")
            artifact_bindings: dict[str, str] = {}
            for artifact in artifacts:
                if not isinstance(artifact, Mapping):
                    raise WPSAddinProtocolError("functional evidence artifact must be an object")
                _exact_keys(artifact, {"path", "sha256"}, context="functional evidence artifact")
                artifact_path = Path(str(artifact.get("path", ""))).expanduser()
                artifact_sha = artifact.get("sha256")
                if not artifact_path.is_absolute() or artifact_path.is_symlink() or not isinstance(artifact_sha, str) or not _HEX_64.fullmatch(artifact_sha):
                    raise WPSAddinSecurityError("functional evidence artifact binding is unsafe")
                artifact_data, artifact_identity = _bounded_owner_read(
                    artifact_path,
                    root=artifact_path.parent,
                    max_bytes=MAX_FUNCTIONAL_EVIDENCE_BYTES,
                    context="WPS Add-in functional evidence artifact",
                    exact_directory_mode=False,
                )
                assert artifact_data is not None and artifact_identity is not None
                if artifact_identity["sha256"] != artifact_sha:
                    raise WPSAddinSecurityError("functional evidence artifact SHA-256 mismatch")
                canonical_artifact = str(artifact_path.resolve(strict=True))
                if canonical_artifact in artifact_bindings:
                    raise WPSAddinProtocolError("functional evidence repeats an artifact path")
                artifact_bindings[canonical_artifact] = artifact_sha
            session_bindings = value.get("session_records")
            if not isinstance(session_bindings, list) or not 30 <= len(session_bindings) <= 128:
                raise WPSAddinProtocolError("functional evidence requires 30-128 bound session records")
            seen_session_ids: set[str] = set()
            seen_request_ids: set[str] = set()
            seen_action_ids: set[str] = set()
            seen_token_digests: set[str] = set()
            exercised: set[str] = set()
            previous_completed: datetime | None = None
            for expected_sequence, binding in enumerate(session_bindings, start=1):
                if not isinstance(binding, Mapping):
                    raise WPSAddinProtocolError("functional session binding must be an object")
                _exact_keys(binding, {"path", "sha256"}, context="functional session binding")
                record_path = Path(str(binding.get("path", ""))).expanduser()
                record_sha = binding.get("sha256")
                if not record_path.is_absolute() or record_path.is_symlink() or not isinstance(record_sha, str) or not _HEX_64.fullmatch(record_sha):
                    raise WPSAddinSecurityError("functional session binding is unsafe")
                canonical_record = str(record_path.resolve(strict=True))
                if artifact_bindings.get(canonical_record) != record_sha:
                    raise WPSAddinProtocolError("functional session record is not hash-bound as an evidence artifact")
                record_data, record_identity = _bounded_owner_read(
                    record_path,
                    root=record_path.parent,
                    max_bytes=MAX_FUNCTIONAL_EVIDENCE_BYTES,
                    context="WPS Add-in functional session record",
                    exact_directory_mode=False,
                )
                assert record_data is not None and record_identity is not None
                if record_identity["sha256"] != record_sha:
                    raise WPSAddinSecurityError("functional session record SHA-256 mismatch")
                record_value = _strict_json(
                    record_data,
                    context="WPS Add-in functional session record",
                    limit=MAX_FUNCTIONAL_EVIDENCE_BYTES,
                )
                if not isinstance(record_value, Mapping):
                    raise WPSAddinProtocolError("functional session record must be an object")
                record_keys = {
                    "schema_version", "backend_id", "suite_id", "capability_fingerprint",
                    "sequence", "session_id", "request_id", "action_id", "token_sha256",
                    "fixture_sha256", "operation", "capabilities_exercised", "started_at",
                    "completed_at", "status", "lifecycle", "source_unchanged",
                    "implicit_save_classification", "snapshot_contract_passed",
                    "preview_gui_equivalence_passed", "intended_delta_only",
                    "negative_tests_passed", "cleanup_complete", "network_observation",
                }
                _exact_keys(record_value, record_keys, context="functional session record")
                if (
                    record_value.get("schema_version") != FUNCTIONAL_RUN_SCHEMA
                    or record_value.get("backend_id") != BACKEND_ID
                    or record_value.get("suite_id") != FUNCTIONAL_EVIDENCE_SUITE_ID
                    or record_value.get("capability_fingerprint") != capability_fingerprint
                    or record_value.get("sequence") != expected_sequence
                    or record_value.get("fixture_sha256") not in fixtures
                    or record_value.get("operation") not in _ALLOWED_OPERATIONS
                    or record_value.get("status") != "passed"
                    or record_value.get("source_unchanged") is not True
                    or record_value.get("cleanup_complete") is not True
                    or record_value.get("negative_tests_passed") is not True
                ):
                    raise WPSAddinProtocolError("functional session record failed its fixed identity or closure")
                for field, observed, seen in (
                    ("session_id", record_value.get("session_id"), seen_session_ids),
                    ("request_id", record_value.get("request_id"), seen_request_ids),
                    ("action_id", record_value.get("action_id"), seen_action_ids),
                ):
                    if not isinstance(observed, str) or not _UUID.fullmatch(observed) or observed in seen:
                        raise WPSAddinProtocolError(f"functional session {field} is invalid or repeated")
                    seen.add(observed)
                token_digest = record_value.get("token_sha256")
                if not isinstance(token_digest, str) or not _HEX_64.fullmatch(token_digest) or token_digest in seen_token_digests:
                    raise WPSAddinProtocolError("functional session token digest is invalid or repeated")
                seen_token_digests.add(token_digest)
                record_capabilities = record_value.get("capabilities_exercised")
                if not isinstance(record_capabilities, list) or not record_capabilities or any(
                    item not in _FUNCTIONAL_CAPABILITIES for item in record_capabilities
                ) or len(record_capabilities) != len(set(record_capabilities)):
                    raise WPSAddinProtocolError("functional session capability list is invalid")
                exercised.update(record_capabilities)
                lifecycle = record_value.get("lifecycle")
                lifecycle_keys = {
                    "prepared", "registered", "fixture_opened", "response_correlated",
                    "fixture_closed", "unregistered", "cleanup_verified",
                }
                if not isinstance(lifecycle, Mapping) or set(lifecycle) != lifecycle_keys or any(
                    lifecycle.get(name) != "passed" for name in lifecycle_keys
                ):
                    raise WPSAddinProtocolError("functional session lifecycle is incomplete")
                run_network = record_value.get("network_observation")
                run_network_keys = {
                    "sample_count", "process_identity_sha256s",
                    "outbound_socket_tuple_sha256s", "listening_socket_tuple_sha256s",
                    "persistent_process_identity_sha256s", "persistent_service_count",
                }
                if not isinstance(run_network, Mapping) or set(run_network) != run_network_keys:
                    raise WPSAddinProtocolError("functional session network observation is invalid")
                sample_count = run_network.get("sample_count")
                process_ids = run_network.get("process_identity_sha256s")
                if isinstance(sample_count, bool) or not isinstance(sample_count, int) or sample_count < 1:
                    raise WPSAddinProtocolError("functional session lacks bounded network samples")
                if not isinstance(process_ids, list) or not process_ids or any(
                    not isinstance(item, str) or not _HEX_64.fullmatch(item) for item in process_ids
                ):
                    raise WPSAddinProtocolError("functional session process identities are invalid")
                for empty_key in (
                    "outbound_socket_tuple_sha256s", "listening_socket_tuple_sha256s",
                    "persistent_process_identity_sha256s",
                ):
                    if run_network.get(empty_key) != []:
                        raise WPSAddinProtocolError("functional session observed a forbidden socket or persistent process")
                if run_network.get("persistent_service_count") != 0:
                    raise WPSAddinProtocolError("functional session observed a persistent service")
                started = _parse_time(record_value.get("started_at"), field="functional session started_at")
                completed = _parse_time(record_value.get("completed_at"), field="functional session completed_at")
                if completed <= started or (previous_completed is not None and started <= previous_completed):
                    raise WPSAddinProtocolError("functional session sequence is overlapping or non-monotonic")
                previous_completed = completed
                if record_value.get("implicit_save_classification") not in {
                    "no_change", "working_copy_only", "explicit_output_copy_only"
                }:
                    raise WPSAddinProtocolError("functional session implicit-save classification is invalid")
                if "snapshot" in record_capabilities and record_value.get("snapshot_contract_passed") is not True:
                    raise WPSAddinProtocolError("snapshot capability lacks contract evidence")
                if "preview" in record_capabilities and record_value.get("preview_gui_equivalence_passed") is not True:
                    raise WPSAddinProtocolError("preview capability lacks GUI-equivalence evidence")
                if any(item not in {"snapshot", "preview"} for item in record_capabilities) and record_value.get("intended_delta_only") is not True:
                    raise WPSAddinProtocolError("mutation capability lacks intended-delta-only evidence")
            if runs != len(session_bindings):
                raise WPSAddinProtocolError("functional evidence consecutive session count is not derived from its records")
            if exercised != _FUNCTIONAL_CAPABILITIES:
                raise WPSAddinProtocolError("functional session records do not cover every capability")
            _parse_time(value.get("created_at"), field="functional evidence created_at")
            return dict(value), None
        except (OSError, WPSAddinFallbackError) as exc:
            return None, str(exc)

    def _container_identity(self, app_bundle_id: Any) -> dict[str, Any]:
        """Bind the registration root to signed app and container metadata.

        The production path is derived from the signed app bundle identifier;
        it is never selected by probing for a newest or similarly named
        container.  Unit tests may supply an isolated jsaddons root, but that
        override is explicitly marked and cannot be used by registration in a
        production adapter.
        """

        configured = self.container_bundle_id
        result: dict[str, Any] = {
            "configured_bundle_id": configured,
            "app_bundle_id": app_bundle_id,
            "container_root": str(self.container_root),
            "container_data_root": str(self.container_data_root),
            "metadata_path": str(self.container_metadata),
            "metadata_identifier": None,
            "metadata_sha256": None,
            "owner_team_id": None,
            "owner_signing_identifier": None,
            "test_override": self._allow_test_jsaddons_root,
            "status": "blocked",
        }
        if configured not in CONTAINER_BUNDLE_ID_ALLOWLIST:
            result["blocker"] = "configured WPS container bundle id is not allowlisted"
            return result
        if app_bundle_id != configured:
            result["blocker"] = "signed WPS bundle id does not match the configured container"
            return result
        if self._allow_test_jsaddons_root:
            result["status"] = "test_override"
            return result
        try:
            data, identity = _bounded_owner_read(
                self.container_metadata,
                root=self.container_root,
                max_bytes=MAX_MAILBOX_BYTES,
                context="WPS container metadata",
                exact_directory_mode=False,
            )
            assert data is not None and identity is not None
            metadata = plistlib.loads(data)
            if not isinstance(metadata, Mapping):
                raise WPSAddinSecurityError("WPS container metadata is not a dictionary")
            identifier = metadata.get("MCMMetadataIdentifier")
            info = metadata.get("MCMMetadataInfo")
            owners_raw = info.get("Owners") if isinstance(info, Mapping) else None
            owners = json.loads(owners_raw) if isinstance(owners_raw, str) else None
            matching = [
                owner
                for owner in owners
                if isinstance(owner, Mapping)
                and owner.get("teamIdentifier") == EXPECTED_TEAM_ID
                and owner.get("signingIdentifier") == configured
            ] if isinstance(owners, list) else []
            result.update({
                "metadata_identifier": identifier,
                "metadata_sha256": identity["sha256"],
                "owner_team_id": EXPECTED_TEAM_ID if matching else None,
                "owner_signing_identifier": configured if matching else None,
            })
            if identifier != configured or len(matching) != 1:
                raise WPSAddinSecurityError(
                    "WPS container metadata does not bind the signed app identity"
                )
            descriptor, _ = _open_directory_chain(
                self.container_root,
                self.container_data_root,
                context="WPS container data root",
                exact_mode=False,
            )
            os.close(descriptor)
            result["status"] = "passed"
            return result
        except (OSError, ValueError, json.JSONDecodeError, plistlib.InvalidFileException, WPSAddinSecurityError) as exc:
            result["blocker"] = str(exc)
            return result

    def _static_command(self, argv: Sequence[str], timeout_seconds: float = 10.0) -> legacy_wps.RunResult:
        return self._runner(
            argv,
            input_bytes=b"",
            cwd=None,
            timeout_seconds=timeout_seconds,
            output_limit_bytes=128 * 1024,
        )

    def _wps_gui_running(self) -> bool | None:
        if self._process_probe_override is not None:
            return self._process_probe_override()
        try:
            result = self._static_command(("/usr/bin/pgrep", "-x", "wpsoffice"), 2.0)
        except (OSError, WPSAddinFallbackError):
            return None
        if result.timed_out or result.output_limited:
            return None
        if result.returncode == 0:
            return bool(result.stdout.strip())
        if result.returncode == 1:
            return False
        return None

    def _existing_registration(self) -> dict[str, Any]:
        if not self.publish_xml.exists():
            return {"present": False, "count": 0, "status": "absent"}
        try:
            root, _, digest = _parse_publish(self.publish_xml)
            nodes = [
                child
                for child in root
                if isinstance(child.tag, str)
                and child.attrib.get("name", "").startswith(ADDIN_NAME_PREFIX)
            ]
            return {
                "present": bool(nodes),
                "count": len(nodes),
                "status": "present" if nodes else "absent",
                "publish_xml_sha256": digest,
            }
        except WPSAddinSecurityError as exc:
            return {"present": None, "count": None, "status": "unreadable", "error": str(exc)}

    def _existing_authaddin_trust(self) -> dict[str, Any]:
        """Read-only residual scan; never returns trust entry contents."""

        # Match publish.xml's read-only clean-state behavior: an absent leaf
        # does not make doctor traverse a future registration root.  The
        # registration transaction still validates that root under its lock.
        if not self.authaddin_json.exists() and not self.authaddin_json.is_symlink():
            return {"present": False, "count": 0, "status": "absent"}
        try:
            value, existed, _, identity = _read_authaddin(self.authaddin_json)
            if not existed:
                return {"present": False, "count": 0, "status": "absent"}
            assert value is not None and identity is not None
            namelist = value["wpp"]["namelist"]
            if isinstance(namelist, dict):
                entries = list(namelist.values())
            elif isinstance(namelist, list):
                entries = namelist
            elif isinstance(namelist, str):
                entries = [value["wpp"].get(namelist)]
            else:
                entries = []
            count = sum(
                1
                for entry in entries
                if isinstance(entry, Mapping)
                and isinstance(entry.get("name"), str)
                and entry["name"].startswith(ADDIN_NAME_PREFIX)
            )
            return {
                "present": bool(count),
                "count": count,
                "status": "present" if count else "absent",
                "authaddin_sha256": identity["sha256"],
            }
        except (OSError, WPSAddinSecurityError, WPSAddinProtocolError) as exc:
            return {"present": None, "count": None, "status": "unreadable", "error": str(exc)}

    def _existing_blockhost_state(self) -> dict[str, Any]:
        """Report opaque host-owned state without parsing or returning bytes."""

        if not self.blockhost_ini.exists() and not self.blockhost_ini.is_symlink():
            return {"present": False, "status": "absent", "sha256": None, "size": None}
        try:
            data, identity = _bounded_owner_read(
                self.blockhost_ini,
                root=self.jsaddons_root,
                max_bytes=MAX_BLOCKHOST_BYTES,
                context="jsaddinblockhost.ini",
                exact_directory_mode=False,
            )
            assert data is not None and identity is not None
            return {
                "present": True,
                "status": "opaque_present",
                "sha256": identity["sha256"],
                "size": identity["size"],
            }
        except (OSError, WPSAddinSecurityError) as exc:
            return {
                "present": None,
                "status": "unreadable",
                "sha256": None,
                "size": None,
                "error": str(exc),
            }

    def _snapshot_authaddin(
        self,
        session: Path,
        *,
        root_descriptor: int,
        root_identity: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Copy exact pre-launch bytes only into the private controller session."""

        _, existed, data, identity = _read_authaddin(
            self.authaddin_json,
            locked_root_descriptor=root_descriptor,
            locked_root_identity=root_identity,
        )
        snapshot_name: str | None = None
        if existed:
            assert data is not None and identity is not None
            snapshot_name = "authaddin-before.v1.bin"
            _atomic_write(
                session / snapshot_name,
                data,
                limit=MAX_AUTHADDIN_BYTES,
                root=self.run_root,
                output_mode=0o600,
            )
        return {
            "existed": existed,
            "sha256": identity["sha256"] if identity is not None else None,
            "identity": dict(identity) if identity is not None else None,
            "snapshot": snapshot_name,
        }

    def _snapshot_blockhost(
        self,
        session: Path,
        *,
        root_descriptor: int,
        root_identity: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Snapshot exact opaque host bytes and identity under the held root."""

        data, identity = _bounded_owner_read(
            self.blockhost_ini,
            root=self.jsaddons_root,
            max_bytes=MAX_BLOCKHOST_BYTES,
            context="jsaddinblockhost.ini",
            allow_absent=True,
            exact_directory_mode=False,
            locked_root_descriptor=root_descriptor,
            locked_root_identity=root_identity,
        )
        snapshot_name: str | None = None
        if data is not None:
            assert identity is not None
            snapshot_name = "blockhost-before.v1.bin"
            _atomic_write(
                session / snapshot_name,
                data,
                limit=MAX_BLOCKHOST_BYTES,
                root=self.run_root,
                output_mode=0o600,
            )
        return {
            "existed": data is not None,
            "sha256": identity["sha256"] if identity is not None else None,
            "identity": dict(identity) if identity is not None else None,
            "snapshot": snapshot_name,
        }

    def _cleanup_blockhost(
        self,
        session: Path,
        receipt: Mapping[str, Any],
        *,
        root_descriptor: int,
        root_identity: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Restore an absent baseline only by unlinking one CAS-bound opaque file.

        The format is undocumented.  A pre-existing file is therefore accepted
        only if both its bytes and full recorded identity are unchanged.  A
        changed pre-existing file is never interpreted or overwritten.
        """

        before_meta = receipt.get("blockhost_before")
        if not isinstance(before_meta, Mapping) or set(before_meta) != {
            "existed", "sha256", "identity", "snapshot"
        }:
            raise WPSAddinProtocolError("registration receipt blockhost snapshot is invalid")
        existed_before = before_meta.get("existed")
        if not isinstance(existed_before, bool):
            raise WPSAddinProtocolError("registration receipt blockhost existence flag is invalid")
        before_bytes: bytes | None = None
        before_identity: Mapping[str, Any] | None = None
        if existed_before:
            snapshot = before_meta.get("snapshot")
            expected_sha = before_meta.get("sha256")
            before_identity_value = before_meta.get("identity")
            if (
                snapshot != "blockhost-before.v1.bin"
                or not isinstance(expected_sha, str)
                or not _HEX_64.fullmatch(expected_sha)
                or not isinstance(before_identity_value, Mapping)
                or before_identity_value.get("sha256") != expected_sha
            ):
                raise WPSAddinProtocolError("registration receipt blockhost binding is invalid")
            before_bytes = _read_private_file(
                session / snapshot,
                root=self.run_root,
                max_bytes=MAX_BLOCKHOST_BYTES,
                context="blockhost snapshot",
            )
            if hashlib.sha256(before_bytes).hexdigest() != expected_sha:
                raise WPSAddinSecurityError("private blockhost snapshot digest changed")
            before_identity = before_identity_value
        elif any(before_meta.get(key) is not None for key in ("sha256", "identity", "snapshot")):
            raise WPSAddinProtocolError("absent blockhost snapshot has unexpected binding")

        result = {
            "before_sha256": before_meta.get("sha256"),
            "current_sha256": None,
            "final_sha256": None,
            "state": "blocked",
            "blocker": None,
        }
        prior_cleanup_data, _ = _bounded_owner_read(
            session / "cleanup-receipt.v1.json",
            root=self.run_root,
            max_bytes=MAX_MAILBOX_BYTES,
            context="prior cleanup receipt",
            allow_absent=True,
        )
        if prior_cleanup_data is not None:
            prior_cleanup = _strict_json(
                prior_cleanup_data, context="prior cleanup receipt"
            )
            if (
                not isinstance(prior_cleanup, Mapping)
                or prior_cleanup.get("schema_version") != "gorden.wps.addin.cleanup.v1"
                or prior_cleanup.get("session_id") != receipt.get("session_id")
            ):
                raise WPSAddinProtocolError("prior cleanup receipt identity is invalid")
            prior_state = prior_cleanup.get("blockhost_state")
            completed_states = {
                "unchanged", "removed_session_created_file",
                "externally_restored_to_absent",
            }
            if prior_state == "blocked" or prior_state in completed_states:
                try:
                    current_bytes, current_identity = _bounded_owner_read(
                        self.blockhost_ini,
                        root=self.jsaddons_root,
                        max_bytes=MAX_BLOCKHOST_BYTES,
                        context="blocked jsaddinblockhost.ini cleanup retry",
                        allow_absent=True,
                        exact_directory_mode=False,
                        locked_root_descriptor=root_descriptor,
                        locked_root_identity=root_identity,
                    )
                    result["current_sha256"] = (
                        current_identity["sha256"] if current_identity is not None else None
                    )
                    if prior_state in completed_states:
                        if not existed_before and current_bytes is None:
                            result["state"] = prior_state
                            return result
                        if (
                            existed_before
                            and current_bytes == before_bytes
                            and current_identity == dict(before_identity or {})
                        ):
                            result.update({
                                "state": "unchanged",
                                "final_sha256": before_meta.get("sha256"),
                            })
                            return result
                        result["blocker"] = (
                            "opaque blockhost state changed after its cleanup phase completed"
                        )
                        return result
                    if not existed_before and current_bytes is None:
                        result["state"] = "externally_restored_to_absent"
                        return result
                    if (
                        existed_before
                        and current_bytes == before_bytes
                        and current_identity == dict(before_identity or {})
                    ):
                        result.update({
                            "state": "unchanged",
                            "final_sha256": before_meta.get("sha256"),
                        })
                        return result
                    result["blocker"] = (
                        "a prior blockhost CAS failure is unresolved; opaque current state was retained"
                    )
                    return result
                except (OSError, WPSAddinSecurityError) as exc:
                    result["blocker"] = str(exc)
                    return result
        try:
            current_bytes, current_identity = _bounded_owner_read(
                self.blockhost_ini,
                root=self.jsaddons_root,
                max_bytes=MAX_BLOCKHOST_BYTES,
                context="jsaddinblockhost.ini cleanup",
                allow_absent=True,
                exact_directory_mode=False,
                locked_root_descriptor=root_descriptor,
                locked_root_identity=root_identity,
            )
            result["current_sha256"] = (
                current_identity["sha256"] if current_identity is not None else None
            )
            if existed_before:
                if current_bytes != before_bytes or current_identity != dict(before_identity or {}):
                    raise WPSAddinSecurityError(
                        "opaque pre-existing jsaddinblockhost.ini changed; attribution is impossible"
                    )
                result.update({
                    "state": "unchanged",
                    "final_sha256": before_meta.get("sha256"),
                })
                return result
            if current_bytes is None:
                result["state"] = "unchanged"
                return result
            assert current_identity is not None
            _unlink_expected_file(
                self.blockhost_ini,
                expected=current_identity,
                root=self.jsaddons_root,
                locked_root_descriptor=root_descriptor,
                locked_root_identity=root_identity,
            )
            result["state"] = "removed_session_created_file"
            return result
        except (OSError, WPSAddinSecurityError) as exc:
            result["blocker"] = str(exc)
            return result

    def _cleanup_authaddin(
        self,
        session: Path,
        record: Mapping[str, Any],
        receipt: Mapping[str, Any],
        *,
        root_descriptor: int,
        root_identity: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Restore only a single known disabled own-entry delta under CAS."""

        before_meta = receipt.get("authaddin_before")
        if not isinstance(before_meta, Mapping) or set(before_meta) != {"existed", "sha256", "identity", "snapshot"}:
            raise WPSAddinProtocolError("registration receipt authaddin snapshot is invalid")
        existed_before = before_meta.get("existed")
        if not isinstance(existed_before, bool):
            raise WPSAddinProtocolError("registration receipt authaddin existence flag is invalid")
        before_value: dict[str, Any] | None = None
        before_bytes: bytes | None = None
        if existed_before:
            snapshot = before_meta.get("snapshot")
            expected_sha = before_meta.get("sha256")
            if snapshot != "authaddin-before.v1.bin" or not isinstance(expected_sha, str) or not _HEX_64.fullmatch(expected_sha):
                raise WPSAddinProtocolError("registration receipt authaddin binding is invalid")
            before_bytes = _read_private_file(
                session / snapshot,
                root=self.run_root,
                max_bytes=MAX_AUTHADDIN_BYTES,
                context="authaddin snapshot",
            )
            if hashlib.sha256(before_bytes).hexdigest() != expected_sha:
                raise WPSAddinSecurityError("private authaddin snapshot digest changed")
            before_value = _parse_authaddin_bytes(before_bytes)
        elif any(before_meta.get(key) is not None for key in ("sha256", "identity", "snapshot")):
            raise WPSAddinProtocolError("absent authaddin snapshot has unexpected binding")

        current_value, current_exists, current_bytes, current_identity = _read_authaddin(
            self.authaddin_json,
            locked_root_descriptor=root_descriptor,
            locked_root_identity=root_identity,
        )
        result = {
            "before_sha256": before_meta.get("sha256"),
            "current_sha256": current_identity["sha256"] if current_identity is not None else None,
            "restored_sha256": None,
            "state": "blocked",
        }
        if current_bytes == before_bytes:
            result["state"] = "unchanged"
            result["restored_sha256"] = before_meta.get("sha256")
            return result
        if not _is_exact_own_authaddin_delta(
            before_value,
            current_value,
            addin_name=str(record["addin_name"]),
            payload_name=str(record["payload_name"]),
            target_root=self.jsaddons_root / str(record["payload_name"]),
        ):
            raise WPSAddinSecurityError("authaddin trust rollback is blocked by a concurrent, foreign, or unsupported delta")
        if current_identity is None:
            raise WPSAddinSecurityError("authaddin trust rollback has no current identity")
        if before_bytes is None:
            _unlink_expected_file(
                self.authaddin_json,
                expected=current_identity,
                root=self.jsaddons_root,
                locked_root_descriptor=root_descriptor,
                locked_root_identity=root_identity,
            )
            result["state"] = "removed_own_only_file"
            return result
        before_identity = before_meta.get("identity")
        if not isinstance(before_identity, Mapping) or before_identity.get("sha256") != before_meta.get("sha256"):
            raise WPSAddinProtocolError("registration receipt authaddin identity is invalid")
        restored_identity = _atomic_write(
            self.authaddin_json,
            before_bytes,
            limit=MAX_AUTHADDIN_BYTES,
            expected_before=current_identity,
            root=self.jsaddons_root,
            exact_directory_mode=False,
            locked_root_descriptor=root_descriptor,
            locked_root_identity=root_identity,
            output_mode=stat.S_IMODE(int(before_identity["mode"])),
        )
        restored, verified_identity = _bounded_owner_read(
            self.authaddin_json,
            root=self.jsaddons_root,
            max_bytes=MAX_AUTHADDIN_BYTES,
            context="restored authaddin.json",
            exact_directory_mode=False,
            locked_root_descriptor=root_descriptor,
            locked_root_identity=root_identity,
        )
        if restored != before_bytes or verified_identity != restored_identity:
            raise WPSAddinSecurityError("authaddin.json changed before post-restore verification")
        result["state"] = "restored_own_delta"
        result["restored_sha256"] = restored_identity["sha256"]
        return result

    def doctor(self) -> dict[str, Any]:
        """Read-only Add-in identity and clean-state inspection."""

        blockers: list[str] = []
        app_plist: Mapping[str, Any] = {}
        try:
            with (self.app_bundle / "Contents/Info.plist").open("rb") as handle:
                app_plist = plistlib.load(handle)
        except (OSError, plistlib.InvalidFileException) as exc:
            blockers.append(f"cannot read WPS Info.plist: {exc}")
        bundle_id = app_plist.get("CFBundleIdentifier")
        version = app_plist.get("CFBundleShortVersionString")
        if bundle_id != EXPECTED_APP_BUNDLE_ID:
            blockers.append("WPS bundle identifier does not match the allowlist")
        if not isinstance(version, str) or not version:
            blockers.append("WPS version is unavailable")
            version = None
        container_identity = self._container_identity(bundle_id)
        if container_identity.get("status") not in {"passed", "test_override"}:
            blockers.append(
                str(container_identity.get("blocker") or "WPS container identity is not trusted")
            )

        hashes: dict[str, str | None] = {}
        for name, path in {
            "launcher": self.launcher,
            "kwpsjsrunner": self.runner_binary,
            "kwpsapiex_common": self.api_common,
            "kwpsapiex_wpp": self.api_wpp,
        }.items():
            try:
                if path.is_symlink() or not path.is_file():
                    raise WPSAddinSecurityError("missing or symlinked")
                hashes[name] = _sha256(path)
            except (OSError, WPSAddinSecurityError) as exc:
                hashes[name] = None
                blockers.append(f"cannot hash {name}: {exc}")

        signature: dict[str, Any] = {}
        architectures: list[str] = []
        try:
            parent = self._static_command(
                ("/usr/bin/codesign", "--verify", "--deep", "--strict", str(self.app_bundle)),
                20.0,
            )
            runner_verify = self._static_command(
                ("/usr/bin/codesign", "--verify", "--strict", str(self.runner_binary))
            )
            details = self._static_command(
                ("/usr/bin/codesign", "-dv", "--verbose=4", str(self.runner_binary))
            )
            lipo = self._static_command(("/usr/bin/lipo", "-archs", str(self.runner_binary)))
            parent_ok = parent.returncode == 0 and not parent.timed_out and not parent.output_limited
            runner_ok = (
                runner_verify.returncode == 0
                and not runner_verify.timed_out
                and not runner_verify.output_limited
            )
            details_ok = details.returncode == 0 and not details.timed_out and not details.output_limited
            lipo_ok = lipo.returncode == 0 and not lipo.timed_out and not lipo.output_limited
            signature = legacy_wps._parse_codesign_details(
                legacy_wps._bounded_text(details.stderr + details.stdout, 64 * 1024)
            )
            architectures = sorted(set(legacy_wps._bounded_text(lipo.stdout).split())) if lipo_ok else []
            if not parent_ok:
                blockers.append("WPS parent bundle failed deep strict signature verification")
            if not runner_ok:
                blockers.append("kwpsjsrunner failed strict signature verification")
            if not details_ok:
                blockers.append("kwpsjsrunner signing metadata is unavailable")
        except (OSError, legacy_wps.WPSAdapterError) as exc:
            blockers.append(f"cannot verify WPS Add-in runtime identity: {exc}")
        if signature.get("team_id") != EXPECTED_TEAM_ID:
            blockers.append("kwpsjsrunner signing team does not match the allowlist")
        if signature.get("identifier") != EXPECTED_RUNNER_IDENTIFIER:
            blockers.append("kwpsjsrunner identifier does not match the allowlist")
        if not signature.get("cdhash"):
            blockers.append("kwpsjsrunner CDHash is unavailable")
        if "arm64" not in architectures:
            blockers.append("kwpsjsrunner does not advertise arm64")

        try:
            asset_manifest = _safe_asset_manifest(self.asset_root)
        except (OSError, WPSAddinSecurityError) as exc:
            asset_manifest = {}
            blockers.append(str(exc))
        try:
            module_hash = _sha256(_MODULE_PATH)
        except OSError as exc:
            module_hash = None
            blockers.append(f"cannot hash Add-in adapter source: {exc}")

        registration = self._existing_registration()
        authaddin = self._existing_authaddin_trust()
        blockhost = self._existing_blockhost_state()
        if registration.get("present") is True:
            blockers.append("a residual Gorden temporary WPS Add-in registration exists")
        elif registration.get("present") is None:
            blockers.append("WPS Add-in registration state cannot be read safely")
        if authaddin.get("present") is True:
            blockers.append("a residual Gorden temporary WPS Add-in trust entry exists")
        elif authaddin.get("present") is None:
            blockers.append("WPS Add-in trust state cannot be read safely")
        if blockhost.get("present") is True:
            blockers.append(
                "an opaque jsaddinblockhost.ini residual prevents a clean diagnostic start"
            )
        elif blockhost.get("present") is None:
            blockers.append("WPS jsaddinblockhost.ini state cannot be read safely")

        material = {
            "backend_id": BACKEND_ID,
            "protocol_id": PROTOCOL_ID,
            "transport": "offline_payload_file_mailbox",
            "http_listener": False,
            "bundle_id": bundle_id,
            "container_identity": container_identity,
            "version": version,
            "hashes": hashes,
            "kwpsjsrunner_signature": signature,
            "kwpsjsrunner_architectures": architectures,
            "asset_manifest": asset_manifest,
            "adapter_source_sha256": module_hash,
            "registration_mode": "mac_offline_jsplugin_publish_xml",
            "functional_evidence_schema": FUNCTIONAL_EVIDENCE_SCHEMA,
            "functional_evidence_suite_id": FUNCTIONAL_EVIDENCE_SUITE_ID,
        }
        capability_fingerprint = hashlib.sha256(_canonical_json(material)).hexdigest()
        functional_evidence, functional_blocker = self._load_functional_evidence(
            capability_fingerprint=capability_fingerprint,
            host_version=version,
            asset_manifest=asset_manifest,
            adapter_source_sha256=module_hash,
            container_identity=container_identity,
        )
        compatibility_verified = functional_evidence is not None
        static_status = "passed" if not [item for item in blockers if "residual" not in item] else "blocked"
        gui_running = self._wps_gui_running()
        return {
            "schema_version": "wps_addin_doctor.v1",
            "host": "wps",
            "backend_id": BACKEND_ID,
            "protocol_id": PROTOCOL_ID,
            "status": "blocked",
            "static_status": static_status,
            "trusted_static_identity": static_status == "passed",
            "runtime_ready": False,
            "transport_verified": compatibility_verified,
            "framing_verified": compatibility_verified,
            "fixture_run_count": (
                int(functional_evidence["consecutive_sessions"])
                if functional_evidence is not None else 0
            ),
            "fixture_run_gate_passed": compatibility_verified,
            "functional_capabilities_verified": compatibility_verified,
            "functional_evidence_sha256": (
                self.expected_functional_evidence_sha256
                if compatibility_verified else None
            ),
            "functional_evidence_schema_version": (
                FUNCTIONAL_EVIDENCE_SCHEMA if compatibility_verified else None
            ),
            "functional_evidence_suite_id": (
                FUNCTIONAL_EVIDENCE_SUITE_ID if compatibility_verified else None
            ),
            "compatibility_evidence_verified": compatibility_verified,
            "ephemeral_runtime_installed": False,
            "capability_fingerprint": capability_fingerprint,
            "transport": {
                "mode": "offline_payload_file_mailbox",
                "http_server": False,
                "loopback_listener": False,
                "cors": False,
                "random_port": None,
                "session_token_bits": 256,
            },
            "registration": {
                **registration,
                "required_for_live_fixture": True,
                "performed_by_doctor": False,
                "jsaddons_root": str(self.jsaddons_root),
                "publish_xml": str(self.publish_xml),
            },
            "authaddin": authaddin,
            "blockhost": blockhost,
            "container_identity": container_identity,
            "app_bundle": str(self.app_bundle),
            "version": version,
            "asset_manifest": asset_manifest,
            "runtime_identity": {
                "hashes": hashes,
                "kwpsjsrunner_signature": signature,
                "kwpsjsrunner_architectures": architectures,
                "adapter_source_sha256": module_hash,
            },
            "runtime_observation": {"wps_gui_running": gui_running},
            "blockers": blockers
            + ([] if compatibility_verified else [str(functional_blocker)])
            + [
                "ephemeral Add-in is not installed for a bound action-time operation",
                "operation requires action_id, allow_registration=true, safe_window=true, exact registration, execution, and cleanup",
            ],
        }

    def _assert_fixture_root(self) -> None:
        if self._supplied_run_root.is_symlink() or self.run_root.name != FIXTURE_ROOT_NAME:
            raise WPSAddinSecurityError(
                f"fixture preparation requires a real root named exactly {FIXTURE_ROOT_NAME}"
            )
        _private_owner_directory(self.run_root)
        allowed = {"fixtures", ".gorden-incremental"}
        unexpected = {item.name for item in self.run_root.iterdir()} - allowed
        if unexpected:
            raise WPSAddinSecurityError(f"fixture root contains unexpected entries: {sorted(unexpected)}")

    @staticmethod
    def _require_ephemeral_action(action_context: Mapping[str, Any] | None) -> str:
        if not isinstance(action_context, Mapping):
            raise WPSAddinRegistrationPermissionRequired(
                "WPS Add-in operation requires an explicit ephemeral action context"
            )
        _exact_keys(
            action_context,
            {"action_id", "allow_registration", "safe_window"},
            context="WPS Add-in action context",
        )
        action_id = action_context.get("action_id")
        if not isinstance(action_id, str) or not _UUID.fullmatch(action_id):
            raise WPSAddinRegistrationPermissionRequired(
                "WPS Add-in operation action_id must be an exact UUID"
            )
        if action_context.get("allow_registration") is not True or action_context.get("safe_window") is not True:
            raise WPSAddinRegistrationPermissionRequired(
                "WPS Add-in operation requires allow_registration=true and safe_window=true"
            )
        return action_id

    def _assert_compatibility_manifest(self) -> dict[str, Any]:
        doctor = self.doctor()
        if (
            doctor.get("static_status") != "passed"
            or doctor.get("trusted_static_identity") is not True
            or doctor.get("compatibility_evidence_verified") is not True
        ):
            raise WPSAddinSecurityError(
                "WPS Add-in backend lacks a current hash-bound functional compatibility manifest"
            )
        if doctor.get("runtime_ready") is not False or doctor.get("ephemeral_runtime_installed") is not False:
            raise WPSAddinSecurityError(
                "WPS Add-in doctor must remain uninstalled outside an exact operation"
            )
        if doctor.get("runtime_observation", {}).get("wps_gui_running") is not False:
            raise WPSAddinSecurityError(
                "WPS must be confirmed closed before an ephemeral Add-in operation"
            )
        return doctor

    def apply_patch(
        self,
        source_pptx: str | os.PathLike[str],
        patch: Mapping[str, Any],
        *,
        action_context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fail closed until the exact ephemeral operation executor is landed."""

        self._require_ephemeral_action(action_context)
        self._assert_compatibility_manifest()
        source = Path(source_pptx).expanduser()
        if source.is_symlink() or not source.is_file():
            raise WPSAddinSecurityError("WPS Add-in patch source is unsafe")
        source_sha256 = _sha256(source)
        legacy_wps.validate_patch(patch, source_sha256)
        raise WPSAddinSecurityError(
            "WPS Add-in ephemeral register-execute-unregister pipeline is not yet enabled"
        )

    def validate(
        self,
        pptx_path: str | os.PathLike[str],
        *,
        b9_evidence: Mapping[str, Any] | None = None,
        pages: list[int] | None = None,
        action_context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fail closed until one exact ephemeral validation executor exists."""

        del b9_evidence
        self._require_ephemeral_action(action_context)
        self._assert_compatibility_manifest()
        source = Path(pptx_path).expanduser()
        if source.is_symlink() or not source.is_file():
            raise WPSAddinSecurityError("WPS Add-in validation source is unsafe")
        self._normalize_payload("snapshot", {"pages": pages}, _sha256(source))
        raise WPSAddinSecurityError(
            "WPS Add-in ephemeral register-execute-unregister pipeline is not yet enabled"
        )

    def _sessions_root(self) -> Path:
        self._assert_fixture_root()
        current = self.run_root
        for part in (".gorden-incremental", "native", "wps", "addin-staging"):
            current = current / part
            _mkdir_private(current)
        return current

    def _validated_fixture(self, fixture_pptx: str | os.PathLike[str]) -> Path:
        self._assert_fixture_root()
        fixture_dir = self.run_root / "fixtures"
        _private_owner_directory(fixture_dir)
        raw = Path(fixture_pptx).expanduser()
        if raw.is_symlink():
            raise WPSAddinSecurityError("fixture PPTX must not be a symlink")
        path = raw.resolve(strict=True)
        if path.parent != fixture_dir.resolve() or path.suffix.lower() != ".pptx":
            raise WPSAddinSecurityError("fixture PPTX must be a direct child of RUN_ROOT/fixtures")
        info = _regular_owner_file(path, max_bytes=MAX_FIXTURE_BYTES)
        if info.st_size <= 0:
            raise WPSAddinSecurityError("fixture PPTX is empty")
        return path

    @staticmethod
    def _normalize_payload(operation: str, payload: Mapping[str, Any], candidate_sha256: str) -> dict[str, Any]:
        if operation == "probe":
            _exact_keys(payload, {"probe_nonce"}, context="probe payload")
            nonce = payload.get("probe_nonce")
            if not isinstance(nonce, str) or not _HEX_64.fullmatch(nonce):
                raise WPSAddinProtocolError("probe_nonce must be 32 random bytes as lowercase hex")
            return {"probe_nonce": nonce}
        if operation in {"snapshot", "preview"}:
            _exact_keys(payload, {"pages"}, context=f"{operation} payload")
            pages = payload.get("pages")
            if pages is None:
                return {"pages": None}
            if not isinstance(pages, list) or not pages or len(pages) > MAX_PAGES:
                raise WPSAddinProtocolError("pages must be null or a bounded non-empty array")
            normalized: list[int] = []
            for page in pages:
                if isinstance(page, bool) or not isinstance(page, int) or page < 1:
                    raise WPSAddinProtocolError("pages must contain positive integers")
                normalized.append(page)
            if len(set(normalized)) != len(normalized):
                raise WPSAddinProtocolError("pages must not contain duplicates")
            return {"pages": sorted(normalized)}
        if operation == "apply_patch":
            _exact_keys(payload, {"patch"}, context="apply_patch payload")
            patch = payload.get("patch")
            if not isinstance(patch, Mapping):
                raise WPSAddinProtocolError("apply_patch payload.patch must be an object")
            return {"patch": legacy_wps.validate_patch(patch, candidate_sha256)}
        raise WPSAddinProtocolError("unknown Add-in operation")

    def prepare_fixture_session(
        self,
        fixture_pptx: str | os.PathLike[str],
        *,
        operation: str = "probe",
        payload: Mapping[str, Any] | None = None,
        ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS,
        allow_prepare: bool = False,
    ) -> dict[str, Any]:
        """Build a private, unregistered bundle below RUN_ROOT.

        This does not write WPS preferences or its container and does not start
        WPS.  The returned mapping intentionally omits the session token.
        """

        if not allow_prepare:
            raise WPSAddinSecurityError("allow_prepare is false")
        if operation not in _ALLOWED_OPERATIONS:
            raise WPSAddinProtocolError("operation is not in the fixed Add-in allowlist")
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 1 <= ttl_seconds <= MAX_SESSION_TTL_SECONDS:
            raise WPSAddinSecurityError(
                f"ttl_seconds must be an integer in [1, {MAX_SESSION_TTL_SECONDS}]"
            )
        doctor = self.doctor()
        if doctor.get("static_status") != "passed":
            raise WPSAddinSecurityError("WPS Add-in static identity is not trusted")
        if doctor.get("registration", {}).get("present") is not False:
            raise WPSAddinSecurityError("a clean WPS Add-in registration state is required")
        if doctor.get("blockhost", {}).get("present") is not False:
            raise WPSAddinSecurityError("a clean WPS blockhost state is required")
        fixture = self._validated_fixture(fixture_pptx)
        _, source = _bounded_owner_read(
            fixture,
            root=self.run_root,
            max_bytes=MAX_FIXTURE_BYTES,
            context="source fixture before preparation",
        )
        assert source is not None
        candidate_sha256 = source["sha256"]
        normalized_payload = self._normalize_payload(operation, dict(payload or {}), candidate_sha256)

        session_id = str(uuid.uuid4())
        request_id = str(uuid.uuid4())
        action_id = str(uuid.uuid4())
        session_token = os.urandom(32).hex()
        token_sha256 = hashlib.sha256(session_token.encode("ascii")).hexdigest()
        created = _utc_now()
        expires = created + timedelta(seconds=ttl_seconds)
        payload_name = ADDIN_NAME_PREFIX + session_id.replace("-", "")
        addin_name = payload_name
        target_root = self.jsaddons_root / payload_name
        target_mailbox = target_root / "mailbox"

        sessions = self._sessions_root()
        session = sessions / session_id
        os.mkdir(session, 0o700)
        payload_root = session / "payload"
        mailbox = payload_root / "mailbox"
        os.mkdir(payload_root, 0o700)
        os.mkdir(mailbox, 0o700)

        try:
            main_template: bytes | None = None
            for name in sorted(_REQUIRED_ASSETS):
                source_asset, _ = _bounded_owner_read(
                    self.asset_root / name,
                    root=self.asset_root,
                    max_bytes=MAX_ASSET_BYTES,
                    context=f"fixed Add-in asset {name}",
                    exact_directory_mode=False,
                )
                assert source_asset is not None
                expected_asset = doctor.get("asset_manifest", {}).get(name, {})
                if (
                    hashlib.sha256(source_asset).hexdigest() != expected_asset.get("sha256")
                    or len(source_asset) != expected_asset.get("size")
                ):
                    raise WPSAddinSecurityError(
                        f"fixed Add-in asset changed after static approval: {name}"
                    )
                if name == "js/main.js":
                    main_template = source_asset
                    continue
                legacy_wps._copy_regular_nofollow(
                    self.asset_root / name,
                    payload_root / name,
                    max_bytes=MAX_ASSET_BYTES,
                )
                copied_asset = _read_private_file(
                    payload_root / name,
                    root=self.run_root,
                    max_bytes=MAX_ASSET_BYTES,
                    context=f"staged Add-in asset {name}",
                )
                if (
                    hashlib.sha256(copied_asset).hexdigest() != expected_asset.get("sha256")
                    or len(copied_asset) != expected_asset.get("size")
                ):
                    raise WPSAddinSecurityError(
                        f"staged Add-in asset changed after static approval: {name}"
                    )
            staged_fixture = mailbox / "fixture.pptx"
            legacy_wps._copy_regular_nofollow(
                fixture,
                staged_fixture,
                max_bytes=MAX_FIXTURE_BYTES,
            )
            staged_fixture_data = _read_private_file(
                staged_fixture,
                root=self.run_root,
                max_bytes=MAX_FIXTURE_BYTES,
                context="staged fixture",
            )
            if hashlib.sha256(staged_fixture_data).hexdigest() != candidate_sha256:
                raise WPSAddinSecurityError("fixture copy hash mismatch")

            config = {
                "schema_version": SESSION_CONFIG_SCHEMA,
                "backend_id": BACKEND_ID,
                "session_id": session_id,
                "session_token": session_token,
                "expires_at": _iso(expires),
                "payload_root": str(target_root),
                "request_path": str(target_mailbox / "request.v1.json"),
                "response_path": str(target_mailbox / "response.v1.json"),
                "fixture_path": str(target_mailbox / "fixture.pptx"),
                "output_path": str(target_mailbox / "output.pptx"),
                "preview_path": str(target_mailbox / "preview.pdf"),
            }
            config_json = json.dumps(
                json.dumps(config, ensure_ascii=True, separators=(",", ":")),
                ensure_ascii=True,
                separators=(",", ":"),
            )
            config_source = (
                '(function(){"use strict";window.__GORDEN_WPS_ADDIN_SESSION__='
                f"Object.freeze(JSON.parse({config_json}));}}());\n"
            )
            if main_template is None:
                raise WPSAddinSecurityError("fixed js/main.js template is unavailable")
            try:
                main_text = main_template.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise WPSAddinSecurityError("fixed js/main.js is not UTF-8") from exc
            if main_text.count(_MAIN_CONFIG_MARKER) != 1:
                raise WPSAddinSecurityError("fixed js/main.js config marker changed")
            generated_main = main_text.replace(_MAIN_CONFIG_MARKER, config_source)
            if _MAIN_CONFIG_MARKER in generated_main:
                raise WPSAddinSecurityError("generated js/main.js retained its config marker")
            audit_addin_source(generated_main)
            js_root = payload_root / "js"
            _mkdir_private(js_root)
            _atomic_write(
                js_root / "main.js",
                generated_main.encode("utf-8"),
                limit=MAX_ASSET_BYTES,
                root=self.run_root,
            )

            request = {
                "schema_version": REQUEST_SCHEMA,
                "backend_id": BACKEND_ID,
                "session_id": session_id,
                "session_token": session_token,
                "request_id": request_id,
                "expires_at": _iso(expires),
                "operation": operation,
                "candidate_sha256": candidate_sha256,
                "payload": normalized_payload,
            }
            _atomic_json(mailbox / "request.v1.json", request, root=self.run_root)
            manifest = _payload_manifest(payload_root)
            bundle_sha256 = hashlib.sha256(_canonical_json(manifest)).hexdigest()
            record = {
                "schema_version": SESSION_RECORD_SCHEMA,
                "backend_id": BACKEND_ID,
                "protocol_id": PROTOCOL_ID,
                "capability_fingerprint": doctor["capability_fingerprint"],
                "session_id": session_id,
                "request_id": request_id,
                "registration_action_id": action_id,
                "token_sha256": token_sha256,
                "created_at": _iso(created),
                "expires_at": _iso(expires),
                "operation": operation,
                "candidate_sha256": candidate_sha256,
                "source_fixture": str(fixture),
                "source_fingerprint": {
                    "sha256": source["sha256"],
                    "size": source["size"],
                    "mtime_ns": source["mtime_ns"],
                    "inode": source["inode"],
                    "device": source["device"],
                },
                "payload_name": payload_name,
                "addin_name": addin_name,
                "payload_manifest": manifest,
                "payload_bundle_sha256": bundle_sha256,
                "target_root": str(target_root),
            }
            _atomic_json(session / "session-record.v1.json", record, root=self.run_root)
            node = {
                "version": "1.0.0",
                "customDomain": "",
                "url": payload_name,
                "enable": "enable_dev",
                "type": "wpp",
                "install": "null",
                "name": addin_name,
            }
            plan = {
                "schema_version": REGISTRATION_PLAN_SCHEMA,
                "backend_id": BACKEND_ID,
                "session_id": session_id,
                "registration_action_id": action_id,
                "expires_at": _iso(expires),
                "source_payload": str(payload_root),
                "target_payload": str(target_root),
                "publish_xml": str(self.publish_xml),
                "plugin_node": node,
                "payload_bundle_sha256": bundle_sha256,
                "token_sha256": token_sha256,
                "requires_wps_closed": True,
                "requires_action_time_permission": True,
                "starts_wps": False,
                "opens_fixture": False,
                "network_listener": False,
                "persistent_service": False,
            }
            _atomic_json(session / "registration-plan.v1.json", plan, root=self.run_root)
        except Exception as exc:
            # The random session has never been registered and therefore has
            # no WPS load authority.  Do not recursively delete a path that
            # could have been replaced during an interrupted preparation;
            # retain the private staging directory for exact audit/cleanup.
            raise WPSAddinSecurityError(
                f"fixture session preparation failed; unregistered staging was retained at {session}"
            ) from exc
        _, source_after = _bounded_owner_read(
            fixture,
            root=self.run_root,
            max_bytes=MAX_FIXTURE_BYTES,
            context="source fixture after preparation",
        )
        if source_after != source:
            raise WPSAddinSecurityError("source fixture changed during preparation")
        return {
            **plan,
            "session_dir": str(session),
            "request_id": request_id,
            "operation": operation,
            "candidate_sha256": candidate_sha256,
            "session_token": "redacted",
        }

    def _load_record(self, session_dir: str | os.PathLike[str]) -> tuple[Path, dict[str, Any]]:
        session = Path(session_dir).expanduser()
        if session.is_symlink():
            raise WPSAddinSecurityError("session directory must not be a symlink")
        session = session.resolve(strict=True)
        sessions_root = self._sessions_root().resolve()
        if session.parent != sessions_root or not _UUID.fullmatch(session.name):
            raise WPSAddinSecurityError("session path is outside the fixture staging root")
        _assert_private_chain(session, self.run_root)
        path = session / "session-record.v1.json"
        data = _read_private_file(
            path,
            root=self.run_root,
            max_bytes=MAX_MAILBOX_BYTES,
            context="session record",
        )
        value = _strict_json(data, context="session record")
        if not isinstance(value, Mapping):
            raise WPSAddinProtocolError("session record must be an object")
        keys = {
            "schema_version", "backend_id", "protocol_id", "capability_fingerprint",
            "session_id", "request_id", "registration_action_id", "token_sha256",
            "created_at", "expires_at", "operation", "candidate_sha256",
            "source_fixture", "source_fingerprint", "payload_name", "addin_name",
            "payload_manifest", "payload_bundle_sha256", "target_root",
        }
        _exact_keys(value, keys, context="session record")
        record = dict(value)
        if (
            record.get("schema_version") != SESSION_RECORD_SCHEMA
            or record.get("backend_id") != BACKEND_ID
            or record.get("protocol_id") != PROTOCOL_ID
            or record.get("session_id") != session.name
        ):
            raise WPSAddinProtocolError("session record identity mismatch")
        if not _HEX_64.fullmatch(str(record.get("capability_fingerprint", ""))):
            raise WPSAddinProtocolError("session capability fingerprint is invalid")
        if not _HEX_64.fullmatch(str(record.get("token_sha256", ""))):
            raise WPSAddinProtocolError("session token digest is invalid")
        if not _HEX_64.fullmatch(str(record.get("candidate_sha256", ""))):
            raise WPSAddinProtocolError("session candidate hash is invalid")
        if record.get("operation") not in _ALLOWED_OPERATIONS:
            raise WPSAddinProtocolError("session operation is invalid")
        if Path(str(record.get("target_root"))).expanduser().absolute() != self.jsaddons_root / str(record.get("payload_name")):
            raise WPSAddinSecurityError("session target root does not match this adapter")
        return session, record

    def _load_request(self, session: Path, record: Mapping[str, Any]) -> dict[str, Any]:
        request_path = session / "payload/mailbox/request.v1.json"
        data = _read_private_file(
            request_path,
            root=self.run_root,
            max_bytes=MAX_MAILBOX_BYTES,
            context="prepared Add-in request",
        )
        value = _strict_json(data, context="prepared Add-in request")
        if not isinstance(value, Mapping):
            raise WPSAddinProtocolError("prepared request must be an object")
        keys = {
            "schema_version", "backend_id", "session_id", "session_token",
            "request_id", "expires_at", "operation", "candidate_sha256", "payload",
        }
        _exact_keys(value, keys, context="prepared Add-in request")
        request = dict(value)
        if (
            request.get("schema_version") != REQUEST_SCHEMA
            or request.get("backend_id") != BACKEND_ID
            or request.get("session_id") != record.get("session_id")
            or request.get("request_id") != record.get("request_id")
            or request.get("operation") != record.get("operation")
            or request.get("candidate_sha256") != record.get("candidate_sha256")
            or request.get("expires_at") != record.get("expires_at")
        ):
            raise WPSAddinProtocolError("prepared request is not bound to its session record")
        token = request.get("session_token")
        if not isinstance(token, str) or not re.fullmatch(r"[0-9a-f]{64}", token):
            raise WPSAddinProtocolError("prepared request token is invalid")
        if hashlib.sha256(token.encode("ascii")).hexdigest() != record.get("token_sha256"):
            raise WPSAddinProtocolError("prepared request token digest mismatch")
        return request

    def _ensure_registration_root(self) -> None:
        if not self._allow_test_jsaddons_root:
            expected = self.container_data_root / ".kingsoft/wps/jsaddons"
            if self.jsaddons_root != expected:
                raise WPSAddinSecurityError("production jsaddons root does not match the WPS container")
            identity = self._container_identity(EXPECTED_APP_BUNDLE_ID)
            if identity.get("status") != "passed":
                raise WPSAddinSecurityError(
                    str(identity.get("blocker") or "WPS container identity is not trusted")
                )
            # These directories belong to WPS and commonly use mode 0755.
            # Registration must never chmod or create them.  We only accept an
            # existing owner-controlled, non-symlink chain with no group/world
            # write bit; the controller-created payload below it remains 0700.
            descriptor, _ = _open_directory_chain(
                self.container_data_root,
                self.jsaddons_root,
                context="WPS jsaddons registration root",
                exact_mode=False,
            )
            os.close(descriptor)
        else:
            self.jsaddons_root.mkdir(mode=0o700, parents=True, exist_ok=True)
            descriptor, _ = _open_directory_chain(
                self.jsaddons_root,
                self.jsaddons_root,
                context="test WPS jsaddons registration root",
                exact_mode=True,
                root_exact_mode=False,
            )
            os.close(descriptor)

    def _registration_lock(self) -> tuple[int, int, Path, dict[str, Any]]:
        lock = self.jsaddons_root / ".gorden-incremental-registration.lock"
        parent_descriptor, chain = _open_directory_chain(
            self.jsaddons_root,
            self.jsaddons_root,
            context="WPS Add-in registration lock parent",
            exact_mode=True,
            root_exact_mode=False,
        )
        try:
            descriptor = os.open(
                lock.name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                0o600,
                dir_fd=parent_descriptor,
            )
        except FileExistsError as exc:
            os.close(parent_descriptor)
            raise WPSAddinSecurityError("another temporary Add-in registration owns the lock") from exc
        except Exception:
            os.close(parent_descriptor)
            raise
        try:
            os.write(descriptor, f"pid={os.getpid()}\n".encode("ascii"))
            os.fsync(descriptor)
            opened = os.fstat(descriptor)
            current = os.stat(lock.name, dir_fd=parent_descriptor, follow_symlinks=False)
            if not _same_opened_file(opened, current):
                raise WPSAddinSecurityError("registration lock changed during creation")
            _assert_directory_chain_unchanged(chain, context="registration lock creation")
            return descriptor, parent_descriptor, lock, _stat_identity(
                opened,
                f"pid={os.getpid()}\n".encode("ascii"),
            )
        except Exception:
            os.close(descriptor)
            os.close(parent_descriptor)
            raise

    @staticmethod
    def _release_lock(
        descriptor: int,
        parent_descriptor: int,
        path: Path,
        expected: Mapping[str, Any],
    ) -> None:
        try:
            opened = os.fstat(descriptor)
            try:
                current = os.stat(path.name, dir_fd=parent_descriptor, follow_symlinks=False)
            except FileNotFoundError as exc:
                raise WPSAddinSecurityError(
                    "registration lock identity changed; foreign lock was retained"
                ) from exc
            if any(
                getattr(opened, field) != getattr(current, field)
                for field in ("st_dev", "st_ino", "st_uid", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
            ) or any(
                expected.get(key) != observed
                for key, observed in (
                    ("device", current.st_dev),
                    ("inode", current.st_ino),
                    ("uid", current.st_uid),
                    ("mode", current.st_mode),
                    ("size", current.st_size),
                    ("mtime_ns", current.st_mtime_ns),
                    ("ctime_ns", current.st_ctime_ns),
                )
            ):
                raise WPSAddinSecurityError(
                    "registration lock identity changed; foreign lock was retained"
                )
            os.unlink(path.name, dir_fd=parent_descriptor)
            os.fsync(parent_descriptor)
        finally:
            os.close(descriptor)
            os.close(parent_descriptor)

    def register_temporary_session(
        self,
        session_dir: str | os.PathLike[str],
        *,
        allow_registration: bool = False,
        safe_window: bool = False,
        registration_action_id: str | None = None,
    ) -> dict[str, Any]:
        """Copy and register one prepared payload; never starts WPS.

        The real WPS container must not be touched until the user grants
        action-time permission.  Unit tests exercise this method only against a
        private fake ``jsaddons_root``.
        """

        if not allow_registration or not safe_window:
            raise WPSAddinRegistrationPermissionRequired(
                "temporary WPS Add-in registration requires allow_registration and safe_window"
            )
        session, record = self._load_record(session_dir)
        self._load_request(session, record)
        expected_action = record.get("registration_action_id")
        if not isinstance(registration_action_id, str) or not hmac.compare_digest(
            registration_action_id, str(expected_action)
        ):
            raise WPSAddinRegistrationPermissionRequired("registration action ID mismatch")
        if _parse_time(record.get("expires_at"), field="expires_at") <= _utc_now():
            raise WPSAddinSecurityError("prepared Add-in session expired before registration")
        if self._wps_gui_running() is not False:
            raise WPSAddinSecurityError("WPS must be confirmed closed before temporary registration")
        doctor = self.doctor()
        if (
            doctor.get("static_status") != "passed"
            or doctor.get("registration", {}).get("present") is not False
            or doctor.get("authaddin", {}).get("present") is not False
            or doctor.get("blockhost", {}).get("present") is not False
        ):
            raise WPSAddinSecurityError("WPS Add-in static identity or clean-state gate failed")
        if doctor.get("capability_fingerprint") != record.get("capability_fingerprint"):
            raise WPSAddinSecurityError("WPS Add-in capability fingerprint changed after preparation")

        self._ensure_registration_root()
        descriptor, parent_descriptor, lock, lock_identity = self._registration_lock()
        locked_root_identity = _directory_identity(os.fstat(parent_descriptor))
        target = self.jsaddons_root / str(record["payload_name"])
        payload_source = session / "payload"
        copied = False
        registry_written = False
        registry_state_ambiguous = False
        registry_after_identity: Mapping[str, Any] | None = None
        before_bytes: bytes | None = None
        authaddin_before: dict[str, Any] | None = None
        blockhost_before: dict[str, Any] | None = None
        try:
            root, existed_before, before_hash, before_bytes, before_identity = _read_publish(
                self.publish_xml,
                locked_root_descriptor=parent_descriptor,
                locked_root_identity=locked_root_identity,
            )
            authaddin_before = self._snapshot_authaddin(
                session,
                root_descriptor=parent_descriptor,
                root_identity=locked_root_identity,
            )
            blockhost_before = self._snapshot_blockhost(
                session,
                root_descriptor=parent_descriptor,
                root_identity=locked_root_identity,
            )
            if blockhost_before["existed"]:
                raise WPSAddinSecurityError(
                    "jsaddinblockhost.ini appeared after doctor; registration refused on a dirty blockhost baseline"
                )
            conflicts = [
                child
                for child in root
                if isinstance(child.tag, str)
                and (
                    child.attrib.get("name") == record["addin_name"]
                    or child.attrib.get("url") == record["payload_name"]
                )
            ]
            if conflicts:
                raise WPSAddinSecurityError("temporary Add-in registration name or payload conflicts")
            _copy_payload_at(
                payload_source,
                str(record["payload_name"]),
                record["payload_manifest"],
                root=self.jsaddons_root,
                root_descriptor=parent_descriptor,
                root_identity=locked_root_identity,
            )
            copied = True
            try:
                blockhost_after_copy, _ = _bounded_owner_read(
                    self.blockhost_ini,
                    root=self.jsaddons_root,
                    max_bytes=MAX_BLOCKHOST_BYTES,
                    context="jsaddinblockhost.ini pre-publish gate",
                    allow_absent=True,
                    exact_directory_mode=False,
                    locked_root_descriptor=parent_descriptor,
                    locked_root_identity=locked_root_identity,
                )
            except (OSError, WPSAddinSecurityError) as exc:
                raise WPSAddinSecurityError(
                    "jsaddinblockhost.ini changed after snapshot; registration refused on a dirty blockhost baseline"
                ) from exc
            if blockhost_after_copy is not None:
                raise WPSAddinSecurityError(
                    "jsaddinblockhost.ini changed after snapshot; registration refused on a dirty blockhost baseline"
                )
            target_fixture = target / "mailbox/fixture.pptx"
            fixture_data, fixture_before = _bounded_owner_read(
                target_fixture,
                root=self.jsaddons_root,
                max_bytes=MAX_FIXTURE_BYTES,
                context="registered fixture before-state",
                root_exact_directory_mode=False,
                locked_root_descriptor=parent_descriptor,
                locked_root_identity=locked_root_identity,
            )
            assert fixture_data is not None and fixture_before is not None
            node_attributes = {
                "version": "1.0.0",
                "customDomain": "",
                "url": str(record["payload_name"]),
                "enable": "enable_dev",
                "type": "wpp",
                "install": "null",
                "name": str(record["addin_name"]),
            }
            ET.SubElement(root, "jsplugin", node_attributes)
            intended_publish = _publish_bytes(root)
            try:
                registry_after_identity = _atomic_write(
                    self.publish_xml,
                    intended_publish,
                    limit=MAX_PUBLISH_XML_BYTES,
                expected_before=before_identity,
                root=self.jsaddons_root,
                exact_directory_mode=False,
                locked_root_descriptor=parent_descriptor,
                locked_root_identity=locked_root_identity,
                )
                registry_written = True
            except Exception:
                _assert_locked_root(
                    self.jsaddons_root,
                    parent_descriptor,
                    locked_root_identity,
                    context="publish.xml post-write recovery",
                )
                try:
                    current_bytes, current_identity = _bounded_owner_read(
                        self.publish_xml,
                        root=self.jsaddons_root,
                        max_bytes=MAX_PUBLISH_XML_BYTES,
                        context="publish.xml post-write recovery",
                        allow_absent=True,
                        exact_directory_mode=False,
                        locked_root_descriptor=parent_descriptor,
                        locked_root_identity=locked_root_identity,
                    )
                except Exception:
                    registry_state_ambiguous = True
                else:
                    if current_bytes == intended_publish and current_identity is not None:
                        registry_written = True
                        registry_after_identity = current_identity
                    elif current_identity == before_identity:
                        registry_written = False
                    elif current_bytes is not None:
                        try:
                            current_root = _parse_publish_bytes(current_bytes)
                        except WPSAddinSecurityError:
                            registry_state_ambiguous = True
                        else:
                            own_nodes = [
                                child
                                for child in current_root
                                if isinstance(child.tag, str)
                                and (
                                    child.attrib.get("name") == node_attributes["name"]
                                    or child.attrib.get("url") == node_attributes["url"]
                                )
                            ]
                            registry_state_ambiguous = bool(own_nodes)
                    else:
                        registry_state_ambiguous = True
                raise
            blockhost_after_publish, _ = _bounded_owner_read(
                self.blockhost_ini,
                root=self.jsaddons_root,
                max_bytes=MAX_BLOCKHOST_BYTES,
                context="jsaddinblockhost.ini post-publish gate",
                allow_absent=True,
                exact_directory_mode=False,
                locked_root_descriptor=parent_descriptor,
                locked_root_identity=locked_root_identity,
            )
            if blockhost_after_publish is not None:
                raise WPSAddinSecurityError(
                    "jsaddinblockhost.ini changed after snapshot; registration refused on a dirty blockhost baseline"
                )
            receipt = {
                "schema_version": REGISTRATION_RECEIPT_SCHEMA,
                "backend_id": BACKEND_ID,
                "session_id": record["session_id"],
                "registration_action_id": record["registration_action_id"],
                "registered_at": _iso(_utc_now()),
                "expires_at": record["expires_at"],
                "publish_xml_existed_before": existed_before,
                "publish_xml_before_sha256": before_hash,
                "publish_xml_after_sha256": registry_after_identity["sha256"],
                "authaddin_before": authaddin_before,
                "blockhost_before": blockhost_before,
                "plugin_node": node_attributes,
                "target_root": str(target),
                "payload_manifest": record["payload_manifest"],
                "target_fixture_before": {
                    "sha256": fixture_before["sha256"],
                    "size": fixture_before["size"],
                    "mtime_ns": fixture_before["mtime_ns"],
                    "inode": fixture_before["inode"],
                    "device": fixture_before["device"],
                },
                "starts_wps": False,
                "network_listener": False,
                "persistent_service": False,
            }
            _atomic_json(
                session / "registration-receipt.v1.json",
                receipt,
                root=self.run_root,
            )
            return dict(receipt)
        except Exception:
            rollback_error: Exception | None = None
            load_authority_absent = not registry_written and not registry_state_ambiguous
            if registry_state_ambiguous:
                rollback_error = WPSAddinSecurityError(
                    "publish.xml post-write state is ambiguous; payload was retained"
                )
            if registry_written:
                try:
                    _assert_locked_root(
                        self.jsaddons_root,
                        parent_descriptor,
                        locked_root_identity,
                        context="publish.xml rollback",
                    )
                    _restore_publish(
                        self.publish_xml,
                        before_bytes=before_bytes,
                        expected_current=registry_after_identity,
                        locked_root_descriptor=parent_descriptor,
                        locked_root_identity=locked_root_identity,
                    )
                    load_authority_absent = True
                except Exception as exc:
                    rollback_error = exc
                    load_authority_absent = False
            try:
                os.stat(str(record["payload_name"]), dir_fd=parent_descriptor, follow_symlinks=False)
                payload_present = True
            except FileNotFoundError:
                payload_present = False
            if copied and payload_present and load_authority_absent:
                try:
                    _remove_known_payload_at(
                        str(record["payload_name"]),
                        record["payload_manifest"],
                        root=self.jsaddons_root,
                        root_descriptor=parent_descriptor,
                        root_identity=locked_root_identity,
                    )
                except Exception as exc:
                    rollback_error = rollback_error or exc
            if rollback_error is not None:
                raise WPSAddinSecurityError(
                    f"temporary Add-in registration failed and rollback was incomplete: {rollback_error}"
                ) from rollback_error
            raise
        finally:
            self._release_lock(descriptor, parent_descriptor, lock, lock_identity)

    def read_result(self, session_dir: str | os.PathLike[str]) -> dict[str, Any]:
        """Validate one result without promoting it to functional evidence."""

        session, record = self._load_record(session_dir)
        request = self._load_request(session, record)
        if _parse_time(record.get("expires_at"), field="expires_at") <= _utc_now():
            raise WPSAddinProtocolError("Add-in response arrived after the session expired")
        target = Path(str(record["target_root"]))
        _assert_private_chain(
            target / "mailbox",
            self.jsaddons_root,
            root_exact_mode=False,
        )
        response_path = target / "mailbox/response.v1.json"
        response_bytes = _read_private_file(
            response_path,
            root=self.jsaddons_root,
            max_bytes=MAX_MAILBOX_BYTES,
            context="Add-in response",
            root_exact_mode=False,
        )
        value = _strict_json(response_bytes, context="Add-in response")
        if not isinstance(value, Mapping):
            raise WPSAddinProtocolError("Add-in response must be an object")
        keys = {
            "schema_version", "backend_id", "session_id", "session_token",
            "request_id", "operation", "candidate_sha256", "status", "payload", "error",
        }
        _exact_keys(value, keys, context="Add-in response")
        response = dict(value)
        if (
            response.get("schema_version") != RESULT_SCHEMA
            or response.get("backend_id") != BACKEND_ID
            or response.get("session_id") != record.get("session_id")
            or response.get("request_id") != record.get("request_id")
            or response.get("operation") != record.get("operation")
            or response.get("candidate_sha256") != record.get("candidate_sha256")
        ):
            raise WPSAddinProtocolError("Add-in response correlation or candidate binding failed")
        response_token = response.get("session_token")
        request_token = request.get("session_token")
        if not isinstance(response_token, str) or not isinstance(request_token, str) or not hmac.compare_digest(
            response_token, request_token
        ):
            raise WPSAddinProtocolError("Add-in response token mismatch")
        if response.get("status") not in {"passed", "blocked", "error"}:
            raise WPSAddinProtocolError("Add-in response status is invalid")
        if response.get("status") == "passed" and response.get("error") is not None:
            raise WPSAddinProtocolError("passed Add-in response must not contain an error")
        if response.get("status") != "passed" and not isinstance(response.get("error"), Mapping):
            raise WPSAddinProtocolError("non-passed Add-in response requires a typed error")
        if response.get("operation") != "probe" and response.get("status") == "passed":
            raise WPSAddinProtocolError(
                "unverified functional Add-in operation cannot self-promote to passed"
            )
        if response.get("operation") == "probe" and response.get("status") == "passed":
            payload = response.get("payload")
            if not isinstance(payload, Mapping):
                raise WPSAddinProtocolError("probe result payload must be an object")
            _exact_keys(
                payload,
                {"probe_nonce", "host", "application_name", "location_protocol"},
                context="probe result payload",
            )
            if payload.get("probe_nonce") != request.get("payload", {}).get("probe_nonce") or payload.get("host") != "wpp":
                raise WPSAddinProtocolError("probe result nonce or host mismatch")
        elif response.get("operation") == "snapshot":
            payload = response.get("payload")
            if not isinstance(payload, Mapping):
                raise WPSAddinProtocolError("snapshot diagnostic payload must be an object")
            _exact_keys(
                payload,
                {
                    "schema_version", "host", "status", "pptx_sha256", "slides",
                    "critical_unsupported", "diagnostic_methods",
                },
                context="snapshot diagnostic payload",
            )
            if (
                payload.get("schema_version") != "native_snapshot.v1"
                or payload.get("host") != "wps"
                or payload.get("status") != "blocked"
                or payload.get("pptx_sha256") != record.get("candidate_sha256")
                or not isinstance(payload.get("slides"), list)
                or not isinstance(payload.get("critical_unsupported"), list)
                or not isinstance(payload.get("diagnostic_methods"), Mapping)
            ):
                raise WPSAddinProtocolError("snapshot diagnostic payload identity is invalid")
        elif response.get("operation") == "preview":
            payload = response.get("payload")
            if not isinstance(payload, Mapping):
                raise WPSAddinProtocolError("preview diagnostic payload must be an object")
            _exact_keys(
                payload,
                {"diagnostic_only", "intended_preview_path", "methods"},
                context="preview diagnostic payload",
            )
            expected_preview = str(Path(str(record["target_root"])) / "mailbox/preview.pdf")
            if (
                payload.get("diagnostic_only") is not True
                or payload.get("intended_preview_path") != expected_preview
                or not isinstance(payload.get("methods"), Mapping)
            ):
                raise WPSAddinProtocolError("preview diagnostic payload binding is invalid")
        elif response.get("operation") == "apply_patch":
            payload = response.get("payload")
            if not isinstance(payload, Mapping):
                raise WPSAddinProtocolError("mutation diagnostic payload must be an object")
            _exact_keys(
                payload,
                {
                    "diagnostic_only", "requested_operation_count",
                    "requested_operation_names", "intended_output_path", "methods",
                },
                context="mutation diagnostic payload",
            )
            operations = request.get("payload", {}).get("patch", {}).get("operations", [])
            names = [str(item.get("op", "")) for item in operations if isinstance(item, Mapping)]
            expected_output = str(Path(str(record["target_root"])) / "mailbox/output.pptx")
            if (
                payload.get("diagnostic_only") is not True
                or payload.get("requested_operation_count") != len(operations)
                or payload.get("requested_operation_names") != names
                or payload.get("intended_output_path") != expected_output
                or not isinstance(payload.get("methods"), Mapping)
            ):
                raise WPSAddinProtocolError("mutation diagnostic payload binding is invalid")

        source = Path(str(record["source_fixture"]))
        expected_source = record.get("source_fingerprint")
        if not isinstance(expected_source, Mapping):
            raise WPSAddinProtocolError("source fingerprint evidence is invalid")
        _, observed_source = _bounded_owner_read(
            source,
            root=self.run_root,
            max_bytes=MAX_FIXTURE_BYTES,
            context="source fixture closure",
        )
        if observed_source is None or any(
            observed_source.get(key) != expected_source.get(key)
            for key in ("sha256", "size", "mtime_ns", "inode", "device")
        ):
            raise WPSAddinSecurityError("source fixture changed during temporary Add-in session")

        receipt_path = session / "registration-receipt.v1.json"
        receipt_bytes = _read_private_file(
            receipt_path,
            root=self.run_root,
            max_bytes=MAX_MAILBOX_BYTES,
            context="registration receipt",
        )
        receipt_value = _strict_json(receipt_bytes, context="registration receipt")
        if not isinstance(receipt_value, Mapping):
            raise WPSAddinProtocolError("registration receipt must be an object")
        before = receipt_value.get("target_fixture_before")
        if not isinstance(before, Mapping):
            raise WPSAddinProtocolError("registered fixture before-state is missing")
        _, working = _bounded_owner_read(
            target / "mailbox/fixture.pptx",
            root=self.jsaddons_root,
            max_bytes=MAX_FIXTURE_BYTES,
            context="registered fixture closure",
            root_exact_directory_mode=False,
        )
        assert working is not None
        implicit_save = any(
            working.get(key) != before.get(key)
            for key in ("sha256", "size", "mtime_ns")
        )
        redacted = dict(response)
        redacted["session_token"] = "redacted"
        return {
            "schema_version": "wps_addin_adapter_result.v1",
            "host": "wps",
            "backend_id": BACKEND_ID,
            "protocol_id": PROTOCOL_ID,
            "capability_fingerprint": record["capability_fingerprint"],
            "session_id": record["session_id"],
            "request_id": record["request_id"],
            "operation": record["operation"],
            "candidate_sha256": record["candidate_sha256"],
            "status": response["status"],
            "response": redacted,
            "source_fixture_unchanged": True,
            "working_fixture_sha256": working["sha256"],
            "implicit_save_observed": implicit_save,
            "functional_capabilities_verified": False,
            "allowed_for_customer_files": False,
        }

    def unregister_temporary_session(
        self,
        session_dir: str | os.PathLike[str],
        *,
        allow_cleanup: bool = False,
        registration_action_id: str | None = None,
    ) -> dict[str, Any]:
        """Remove exactly this payload and registration while WPS is closed."""

        if not allow_cleanup:
            raise WPSAddinRegistrationPermissionRequired("allow_cleanup is false")
        session, record = self._load_record(session_dir)
        if not isinstance(registration_action_id, str) or not hmac.compare_digest(
            registration_action_id, str(record.get("registration_action_id"))
        ):
            raise WPSAddinRegistrationPermissionRequired("cleanup action ID mismatch")
        if self._wps_gui_running() is not False:
            raise WPSAddinSecurityError("WPS must be confirmed closed before temporary cleanup")
        receipt_path = session / "registration-receipt.v1.json"
        receipt_bytes = _read_private_file(
            receipt_path,
            root=self.run_root,
            max_bytes=MAX_MAILBOX_BYTES,
            context="registration receipt",
        )
        receipt = _strict_json(receipt_bytes, context="registration receipt")
        if not isinstance(receipt, Mapping) or receipt.get("schema_version") != REGISTRATION_RECEIPT_SCHEMA:
            raise WPSAddinProtocolError("registration receipt is invalid")
        target = Path(str(receipt.get("target_root")))
        if target != self.jsaddons_root / str(record.get("payload_name")):
            raise WPSAddinSecurityError("cleanup target does not match the prepared payload")

        self._ensure_registration_root()
        descriptor, parent_descriptor, lock, lock_identity = self._registration_lock()
        locked_root_identity = _directory_identity(os.fstat(parent_descriptor))
        try:
            root, _, _, _, before_identity = _read_publish(
                self.publish_xml,
                locked_root_descriptor=parent_descriptor,
                locked_root_identity=locked_root_identity,
            )
            same_name = [
                child
                for child in root
                if isinstance(child.tag, str)
                and child.attrib.get("name") == record.get("addin_name")
            ]
            expected_node = receipt.get("plugin_node")
            if not isinstance(expected_node, Mapping):
                raise WPSAddinProtocolError("registration receipt plugin node is invalid")
            if len(same_name) > 1 or (
                len(same_name) == 1 and same_name[0].attrib != dict(expected_node)
            ):
                raise WPSAddinSecurityError("temporary Add-in registration changed; cleanup refused")
            if same_name:
                if before_identity is None:
                    raise WPSAddinSecurityError(
                        "temporary Add-in registry disappeared before cleanup"
                    )
                _validate_known_payload_at(
                    str(record["payload_name"]),
                    record["payload_manifest"],
                    root_descriptor=parent_descriptor,
                    context="temporary payload cleanup",
                )
                _assert_locked_root(
                    self.jsaddons_root,
                    parent_descriptor,
                    locked_root_identity,
                    context="temporary payload cleanup",
                )
                root.remove(same_name[0])
                if not list(root) and receipt.get("publish_xml_existed_before") is False:
                    _unlink_expected_file(
                        self.publish_xml,
                        expected=before_identity,
                        root=self.jsaddons_root,
                        locked_root_descriptor=parent_descriptor,
                        locked_root_identity=locked_root_identity,
                    )
                    publish_state = "removed_controller_created_file"
                else:
                    _atomic_write(
                        self.publish_xml,
                        _publish_bytes(root),
                        limit=MAX_PUBLISH_XML_BYTES,
                        expected_before=before_identity,
                        root=self.jsaddons_root,
                        exact_directory_mode=False,
                        locked_root_descriptor=parent_descriptor,
                        locked_root_identity=locked_root_identity,
                    )
                    publish_state = "own_node_removed"
            else:
                # A previous cleanup may have reached the safe state and then
                # failed while recording its receipt.  Node absence proves the
                # payload has no load authority; only the exact known payload
                # may now be resumed or classified as already removed.
                publish_state = "own_node_already_absent"
            authaddin_result: dict[str, Any] = {
                "before_sha256": (
                    receipt.get("authaddin_before", {}).get("sha256")
                    if isinstance(receipt.get("authaddin_before"), Mapping) else None
                ),
                "current_sha256": None,
                "restored_sha256": None,
                "state": "blocked",
            }
            blockhost_result: dict[str, Any] = {
                "before_sha256": (
                    receipt.get("blockhost_before", {}).get("sha256")
                    if isinstance(receipt.get("blockhost_before"), Mapping) else None
                ),
                "current_sha256": None,
                "final_sha256": None,
                "state": "not_attempted",
                "blocker": None,
            }
            try:
                authaddin_result = self._cleanup_authaddin(
                    session,
                    record,
                    receipt,
                    root_descriptor=parent_descriptor,
                    root_identity=locked_root_identity,
                )
            except Exception as exc:
                cleanup = {
                    "schema_version": "gorden.wps.addin.cleanup.v1",
                    "backend_id": BACKEND_ID,
                    "session_id": record["session_id"],
                    "cleaned_at": _iso(_utc_now()),
                    "registration_removed": True,
                    "payload_removed": False,
                    "publish_xml_state": publish_state,
                    "authaddin_state": authaddin_result["state"],
                    "authaddin_before_sha256": authaddin_result["before_sha256"],
                    "authaddin_current_sha256": authaddin_result["current_sha256"],
                    "authaddin_restored_sha256": authaddin_result["restored_sha256"],
                    "blockhost_state": blockhost_result["state"],
                    "blockhost_before_sha256": blockhost_result["before_sha256"],
                    "blockhost_current_sha256": blockhost_result["current_sha256"],
                    "blockhost_final_sha256": blockhost_result["final_sha256"],
                    "wps_started_or_stopped": False,
                    "network_listener": False,
                    "persistent_service": False,
                    "blocker": str(exc),
                }
                _atomic_json(session / "cleanup-receipt.v1.json", cleanup, root=self.run_root)
                raise WPSAddinSecurityError(
                    "temporary Add-in load authority was removed but authaddin trust rollback is blocked"
                ) from exc
            blockhost_result = self._cleanup_blockhost(
                session,
                receipt,
                root_descriptor=parent_descriptor,
                root_identity=locked_root_identity,
            )
            if blockhost_result["state"] == "blocked":
                cleanup = {
                    "schema_version": "gorden.wps.addin.cleanup.v1",
                    "backend_id": BACKEND_ID,
                    "session_id": record["session_id"],
                    "cleaned_at": _iso(_utc_now()),
                    "registration_removed": True,
                    "payload_removed": False,
                    "publish_xml_state": publish_state,
                    "authaddin_state": authaddin_result["state"],
                    "authaddin_before_sha256": authaddin_result["before_sha256"],
                    "authaddin_current_sha256": authaddin_result["current_sha256"],
                    "authaddin_restored_sha256": authaddin_result["restored_sha256"],
                    "blockhost_state": blockhost_result["state"],
                    "blockhost_before_sha256": blockhost_result["before_sha256"],
                    "blockhost_current_sha256": blockhost_result["current_sha256"],
                    "blockhost_final_sha256": blockhost_result["final_sha256"],
                    "wps_started_or_stopped": False,
                    "network_listener": False,
                    "persistent_service": False,
                    "blocker": blockhost_result["blocker"],
                }
                _atomic_json(session / "cleanup-receipt.v1.json", cleanup, root=self.run_root)
                raise WPSAddinSecurityError(
                    "temporary Add-in load authority was removed but blockhost rollback is blocked"
                )
            # Once the registry no longer grants load authority, deleting the
            # exact controller-owned payload is safe.  A deletion error is
            # reported but never restores load authority.
            payload_removed = False
            try:
                os.stat(str(record["payload_name"]), dir_fd=parent_descriptor, follow_symlinks=False)
                payload_exists = True
            except FileNotFoundError:
                payload_exists = False
            try:
                if payload_exists:
                    _remove_known_payload_at(
                        str(record["payload_name"]),
                        record["payload_manifest"],
                        root=self.jsaddons_root,
                        root_descriptor=parent_descriptor,
                        root_identity=locked_root_identity,
                    )
                payload_removed = True
            except Exception as exc:
                cleanup = {
                    "schema_version": "gorden.wps.addin.cleanup.v1",
                    "backend_id": BACKEND_ID,
                    "session_id": record["session_id"],
                    "cleaned_at": _iso(_utc_now()),
                    "registration_removed": True,
                    "payload_removed": payload_removed,
                    "publish_xml_state": publish_state,
                    "authaddin_state": authaddin_result["state"],
                    "authaddin_before_sha256": authaddin_result["before_sha256"],
                    "authaddin_current_sha256": authaddin_result["current_sha256"],
                    "authaddin_restored_sha256": authaddin_result["restored_sha256"],
                    "blockhost_state": blockhost_result["state"],
                    "blockhost_before_sha256": blockhost_result["before_sha256"],
                    "blockhost_current_sha256": blockhost_result["current_sha256"],
                    "blockhost_final_sha256": blockhost_result["final_sha256"],
                    "wps_started_or_stopped": False,
                    "network_listener": False,
                    "persistent_service": False,
                    "blocker": str(exc),
                }
                _atomic_json(
                    session / "cleanup-receipt.v1.json",
                    cleanup,
                    root=self.run_root,
                )
                raise WPSAddinSecurityError(
                    "temporary Add-in load authority was removed but payload cleanup is incomplete"
                ) from exc
            cleanup = {
                "schema_version": "gorden.wps.addin.cleanup.v1",
                "backend_id": BACKEND_ID,
                "session_id": record["session_id"],
                "cleaned_at": _iso(_utc_now()),
                "registration_removed": True,
                "payload_removed": True,
                "publish_xml_state": publish_state,
                "authaddin_state": authaddin_result["state"],
                "authaddin_before_sha256": authaddin_result["before_sha256"],
                "authaddin_current_sha256": authaddin_result["current_sha256"],
                "authaddin_restored_sha256": authaddin_result["restored_sha256"],
                "blockhost_state": blockhost_result["state"],
                "blockhost_before_sha256": blockhost_result["before_sha256"],
                "blockhost_current_sha256": blockhost_result["current_sha256"],
                "blockhost_final_sha256": blockhost_result["final_sha256"],
                "wps_started_or_stopped": False,
                "network_listener": False,
                "persistent_service": False,
                "blocker": None,
            }
            _atomic_json(
                session / "cleanup-receipt.v1.json",
                cleanup,
                root=self.run_root,
            )
            return cleanup
        finally:
            self._release_lock(descriptor, parent_descriptor, lock, lock_identity)


__all__ = [
    "BACKEND_ID",
    "FUNCTIONAL_EVIDENCE_SCHEMA",
    "FUNCTIONAL_EVIDENCE_SUITE_ID",
    "PROTOCOL_ID",
    "REQUEST_SCHEMA",
    "RESULT_SCHEMA",
    "WPSAddinFallbackAdapter",
    "WPSAddinFallbackError",
    "WPSAddinProtocolError",
    "WPSAddinRegistrationPermissionRequired",
    "WPSAddinSecurityError",
]
