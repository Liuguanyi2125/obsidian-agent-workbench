"""Fail-closed WPS Presentation adapter for macOS.

The adapter intentionally does not know how to execute caller-provided code.  It
can only select one of the fixed JavaScript templates shipped with this skill,
compile canonical typed JSON into a controller-owned wrapper, and send that
wrapper through WPS's signed ``wpsoffice CLI --stdio`` kexecutor trampoline.
The embedded WPSCLI has ``com.apple.security.inherit`` and therefore must never
be launched directly by this adapter.  Runtime framing remains unverified until
an explicit, fixture-only Phase 0 probe succeeds for the current capability
fingerprint.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import plistlib
import re
import selectors
import signal
import stat
import subprocess
import threading
import time
from typing import Any, Callable, Mapping, Sequence
import uuid
import xml.etree.ElementTree as ET


BACKEND_ID = "gorden.wps.wpscli-kexecutor.v1"
PROTOCOL_ID = "gorden.wps.kexecutor-wpp.jsonl.v2"
EXPECTED_TEAM_ID = "2G98R5QYU5"
EXPECTED_CLI_BUNDLE_ID = "cn.wps.WPSCLI"
EXPECTED_LAUNCHER_BUNDLE_ID = "com.kingsoft.wpsoffice.mac.global"
EXPECTED_CLIWPP_BUNDLE_ID = "cn.wps.framework.cliwpp"
DEFAULT_WPS_APP = Path("/Applications/WPS Office.app")
DEFAULT_OUTPUT_LIMIT_BYTES = 1_048_576
DEFAULT_TIMEOUT_SECONDS = 20.0
MAX_TIMEOUT_SECONDS = 300.0
MAX_KEEXECUTOR_LINE_BYTES = 1_048_576
MAX_KEEXECUTOR_LOG_FRAMES_PER_WAIT = 32
MAX_KEEXECUTOR_LOG_FRAMES_PER_SESSION = 128
MAX_KEEXECUTOR_LOG_MESSAGE_BYTES = 4096
MAX_KEEXECUTOR_LOG_BYTES_PER_SESSION = 64 * 1024
MAX_PLUGIN_CONFIG_BYTES = 128 * 1024
MAX_PATCH_OPERATIONS = 200
MAX_PATCH_BYTES = 512 * 1024
MAX_SOURCE_BYTES = 2 * 1024 * 1024 * 1024
MIN_FIXTURE_RUNS_FOR_RUNTIME = 30
FRAMING_EVIDENCE_SCHEMA = "wps_framing_evidence.v1"
FUNCTIONAL_EVIDENCE_SCHEMA = "wps_functional_evidence.v1"
FUNCTIONAL_EVIDENCE_SUITE_ID = "gorden-wps-functional-suite.v1"
DEEP_CODESIGN_TIMEOUT_SECONDS = 20.0
KEEXECUTOR_PROTOCOL_ID = "wpscli.kexecutor.jsonl.v1"
WRAPPER_ID = "gorden.wps.lexical-fixed-wrapper.v2"
WPS_LAUNCHER_ARGS = ("CLI", "--stdio")
NETWORK_ISOLATION_MODE = "blocked_sandbox_exec_conflicts_with_wps_app_sandbox"
NETWORK_ISOLATION_BLOCKER = (
    "WPS network isolation is unavailable: raw WPSCLI opens network sockets, "
    "while sandbox-exec deny-network crashes WPS App Sandbox initialization"
)
EXPECTED_WPP_PLUGIN_MAPPING = {
    "name": "wppheadlessjscli",
    "pluginName": "wpsjscli",
    "launchDll": "cliwpp.framework/cliwpp",
    "dependPlugins": "kwpsapiex",
    "isOpen": "true",
}

_MODULE_PATH = Path(__file__).resolve()
_SKILL_ROOT = _MODULE_PATH.parents[3]
_TEMPLATE_DIR = _SKILL_ROOT / "assets" / "wps"
_TEMPLATES = {
    "phase0_probe.v1": "phase0_probe.v1.js",
    "snapshot.v1": "snapshot.v1.js",
    "preview.v1": "preview.v1.js",
    "apply_patch.v1": "apply_patch.v1.js",
}

_PATCH_ACTION_KEYS: dict[str, frozenset[str]] = {
    "set_text": frozenset({"op", "page", "target", "expected_before_hash", "text"}),
    "set_font": frozenset(
        {
            "op",
            "page",
            "target",
            "expected_before_hash",
            "font_family",
            "font_size_pt",
            "bold",
            "italic",
        }
    ),
    "set_fill_color": frozenset(
        {"op", "page", "target", "expected_before_hash", "fill", "line", "text_color", "color"}
    ),
    "set_position": frozenset(
        {"op", "page", "target", "expected_before_hash", "x_pt", "y_pt"}
    ),
    "set_size": frozenset(
        {"op", "page", "target", "expected_before_hash", "w_pt", "h_pt"}
    ),
    "set_rotation": frozenset(
        {"op", "page", "target", "expected_before_hash", "rotation_deg"}
    ),
    "set_visibility": frozenset(
        {"op", "page", "target", "expected_before_hash", "visible"}
    ),
    "set_picture_crop": frozenset(
        {"op", "page", "target", "expected_before_hash", "left", "top", "right", "bottom"}
    ),
    "set_transparency": frozenset(
        {"op", "page", "target", "expected_before_hash", "transparency"}
    ),
    "set_z_order": frozenset(
        {"op", "page", "target", "expected_before_hash", "z_order"}
    ),
    "group": frozenset({"op", "page", "targets", "expected_before_hash", "name"}),
    "ungroup": frozenset({"op", "page", "target", "expected_before_hash"}),
    "add_textbox": frozenset(
        {"op", "page", "name", "expected_before_hash", "x_pt", "y_pt", "w_pt", "h_pt", "text", "style"}
    ),
    "add_shape": frozenset(
        {"op", "page", "name", "expected_before_hash", "shape_type", "x_pt", "y_pt", "w_pt", "h_pt", "style"}
    ),
    "add_picture": frozenset(
        {"op", "page", "name", "expected_before_hash", "asset_path", "x_pt", "y_pt", "w_pt", "h_pt", "crop"}
    ),
    "delete": frozenset({"op", "page", "target", "expected_before_hash", "target_kind"}),
}
_ADD_ACTIONS = frozenset({"add_textbox", "add_shape", "add_picture"})
_FORBIDDEN_KEYS = frozenset(
    {
        "javascript",
        "script",
        "source",
        "js",
        "vba",
        "macro",
        "applescript",
        "ooxml",
        "shell",
        "command",
        "url",
        "uri",
        "external_link",
    }
)
_IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".svg", ".webp"})
_PREVIEW_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".pdf"})
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_VENDOR_NESTED_LINK_ERROR = "invalid destination for symbolic link in bundle"


class WPSAdapterError(RuntimeError):
    """Base error for deterministic adapter failures."""


class WPSSecurityError(WPSAdapterError):
    """Raised when a path, patch, or subprocess violates the allowlist."""


class WPSProtocolError(WPSAdapterError):
    """Raised when WPSCLI framing or its typed response is invalid."""


class WPSProtocolNotVerifiedError(WPSProtocolError):
    """Raised when an operation is attempted before Phase 0 verification."""


class WPSSourceMutationError(WPSSecurityError):
    """Raised if the source changes while WPS is operating on its copy."""


@dataclass(frozen=True)
class RunResult:
    argv: tuple[str, ...]
    returncode: int
    stdout: bytes
    stderr: bytes
    timed_out: bool = False
    output_limited: bool = False


@dataclass(frozen=True)
class KexecutorResult:
    argv: tuple[str, ...]
    request_id: str
    stdout: str
    stderr: str
    exit_code: int
    transcript: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class SourceFingerprint:
    sha256: str
    size: int
    mtime_ns: int
    inode: int
    device: int


Runner = Callable[..., RunResult]
KexecutorRunner = Callable[..., KexecutorResult]


def _json_bytes(value: Any) -> bytes:
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise WPSProtocolError("value cannot be encoded as strict canonical JSON") from exc


def _json_line(value: Any) -> bytes:
    encoded = _json_bytes(value)
    if b"\n" in encoded or b"\r" in encoded:
        raise WPSProtocolError("kexecutor JSONL record contains a raw line break")
    if len(encoded) > MAX_KEEXECUTOR_LINE_BYTES:
        raise WPSSecurityError("kexecutor JSONL record exceeds the safety limit")
    return encoded + b"\n"


def _strict_json_loads(text: str, *, context: str) -> Any:
    def object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for key, nested in pairs:
            if key in value:
                raise WPSProtocolError(f"{context} contains a duplicate JSON key")
            value[key] = nested
        return value

    def reject_constant(value: str) -> Any:
        raise WPSProtocolError(f"{context} contains non-finite JSON number {value}")

    try:
        return json.loads(
            text,
            object_pairs_hook=object_pairs,
            parse_constant=reject_constant,
        )
    except WPSProtocolError:
        raise
    except json.JSONDecodeError as exc:
        raise WPSProtocolError(f"{context} is not valid JSON") from exc


def _parse_jsonl_records(data: bytes) -> list[dict[str, Any]]:
    if not data:
        raise WPSProtocolError("kexecutor returned EOF before any JSONL response")
    if len(data) > DEFAULT_OUTPUT_LIMIT_BYTES:
        raise WPSProtocolError("kexecutor JSONL output exceeds the safety limit")
    if not data.endswith(b"\n"):
        raise WPSProtocolError("kexecutor JSONL output ended with an incomplete record")
    records: list[dict[str, Any]] = []
    for raw in data.splitlines():
        if not raw:
            raise WPSProtocolError("kexecutor JSONL output contains an empty line")
        if len(raw) > MAX_KEEXECUTOR_LINE_BYTES:
            raise WPSProtocolError("kexecutor JSONL response line exceeds the safety limit")
        try:
            value = _strict_json_loads(
                raw.decode("utf-8"),
                context="kexecutor JSONL response",
            )
        except UnicodeDecodeError as exc:
            raise WPSProtocolError("kexecutor returned malformed UTF-8 JSONL") from exc
        if not isinstance(value, Mapping):
            raise WPSProtocolError("kexecutor JSONL response must be an object")
        records.append(dict(value))
    return records


def _canonical_typed_input_json(value: Mapping[str, Any]) -> str:
    return _json_bytes(dict(value)).decode("utf-8")


def _build_fixed_wrapper(template: str, typed_input: Mapping[str, Any]) -> str:
    """Compile typed data plus a fixed, hashed template into controller JS."""

    input_json = _canonical_typed_input_json(typed_input)
    input_literal = json.dumps(input_json, ensure_ascii=True, separators=(",", ":"))
    # The caller can choose only a shipped template ID.  This wrapper neither
    # evaluates caller-authored source nor depends on console output.
    return (
        "(function(){\"use strict\";"
        f"var GORDEN_INPUT=JSON.parse({input_literal});"
        f"var __result=({template});"
        "return JSON.stringify(__result);"
        "}())"
    )


def _parse_wpp_plugin_mapping(data: bytes) -> dict[str, str]:
    if not data or len(data) > MAX_PLUGIN_CONFIG_BYTES:
        raise WPSSecurityError("WPS CLI plugin registry is empty or exceeds the safety limit")
    lowered = data.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        raise WPSSecurityError("WPS CLI plugin registry contains a forbidden declaration")
    try:
        root = ET.fromstring(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ET.ParseError) as exc:
        raise WPSSecurityError("WPS CLI plugin registry is not valid bounded XML") from exc
    matches = [
        element
        for element in root.iter("cmd")
        if element.attrib.get("name") == "wppheadlessjscli"
    ]
    if len(matches) != 1:
        raise WPSSecurityError("WPS CLI registry must contain exactly one wppheadlessjscli mapping")
    mapping = {key: matches[0].attrib.get(key, "") for key in EXPECTED_WPP_PLUGIN_MAPPING}
    if mapping != EXPECTED_WPP_PLUGIN_MAPPING:
        raise WPSSecurityError("WPS CLI wppheadlessjscli mapping does not match the allowlist")
    return mapping


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _bounded_text(data: bytes, limit: int = 4096) -> str:
    return data[:limit].decode("utf-8", errors="replace")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _atomic_write_json(path: Path, value: Mapping[str, Any]) -> None:
    """Atomically persist a small owner-only evidence document."""

    encoded = _json_bytes(value) + b"\n"
    if len(encoded) > 128 * 1024:
        raise WPSSecurityError("WPS evidence exceeds the safety limit")
    temporary = path.parent / f".{path.name}.{uuid.uuid4().hex}.tmp"
    descriptor: int | None = None
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        view = memoryview(encoded)
        while view:
            written = os.write(descriptor, view)
            view = view[written:]
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = None
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    finally:
        if descriptor is not None:
            os.close(descriptor)
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    """Terminate only the new process group created for this child."""

    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    except OSError:
        # Cleanup is best-effort and must never replace the protocol/security
        # error that triggered it. The child was created in its own session, so
        # we also never broaden this failure into a PID- or name-based kill.
        return
    try:
        process.wait(timeout=0.5)
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        return
    except OSError:
        return
    try:
        process.wait(timeout=0.5)
    except subprocess.TimeoutExpired:
        # The OS owns final reap semantics; never broaden the kill target.
        pass


def _run_bounded(
    argv: Sequence[str],
    *,
    input_bytes: bytes = b"",
    cwd: Path | None = None,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    output_limit_bytes: int = DEFAULT_OUTPUT_LIMIT_BYTES,
) -> RunResult:
    """Run a fixed argv without a shell and cap combined stdout/stderr."""

    if not argv or not Path(argv[0]).is_absolute():
        raise WPSSecurityError("subprocess executable must be an absolute path")
    if timeout_seconds <= 0 or output_limit_bytes <= 0:
        raise ValueError("timeout and output limit must be positive")

    environment = {
        "HOME": str(Path.home()),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "PATH": "/usr/bin:/bin",
        "TMPDIR": str(cwd) if cwd else "/tmp",
        "http_proxy": "",
        "https_proxy": "",
        "HTTP_PROXY": "",
        "HTTPS_PROXY": "",
        "NO_PROXY": "*",
    }
    process = subprocess.Popen(
        list(argv),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(cwd) if cwd else None,
        env=environment,
        shell=False,
        close_fds=True,
        start_new_session=True,
    )

    stdout_parts: list[bytes] = []
    stderr_parts: list[bytes] = []
    total = 0
    lock = threading.Lock()
    overflow = threading.Event()

    def read_stream(stream: Any, destination: list[bytes]) -> None:
        nonlocal total
        while True:
            chunk = stream.read(16 * 1024)
            if not chunk:
                return
            with lock:
                remaining = output_limit_bytes - total
                if remaining > 0:
                    destination.append(chunk[:remaining])
                    total += min(len(chunk), remaining)
                if len(chunk) > remaining:
                    overflow.set()
                    return

    def write_input() -> None:
        try:
            if process.stdin is not None:
                process.stdin.write(input_bytes)
                process.stdin.flush()
        except (BrokenPipeError, OSError):
            pass
        finally:
            if process.stdin is not None:
                process.stdin.close()

    readers = [
        threading.Thread(target=read_stream, args=(process.stdout, stdout_parts), daemon=True),
        threading.Thread(target=read_stream, args=(process.stderr, stderr_parts), daemon=True),
    ]
    writer = threading.Thread(target=write_input, daemon=True)
    for thread in readers:
        thread.start()
    writer.start()

    deadline = time.monotonic() + timeout_seconds
    timed_out = False
    while process.poll() is None:
        if overflow.is_set():
            _terminate_process_group(process)
            break
        if time.monotonic() >= deadline:
            timed_out = True
            _terminate_process_group(process)
            break
        time.sleep(0.01)

    for thread in readers:
        thread.join(timeout=0.5)
    writer.join(timeout=0.1)
    return RunResult(
        argv=tuple(str(part) for part in argv),
        returncode=process.returncode if process.returncode is not None else -signal.SIGKILL,
        stdout=b"".join(stdout_parts),
        stderr=b"".join(stderr_parts),
        timed_out=timed_out,
        output_limited=overflow.is_set(),
    )


def _run_kexecutor_session(
    argv: Sequence[str],
    *,
    script: str,
    cwd: Path,
    timeout_seconds: float,
    output_limit_bytes: int,
    template_id: str | None = None,
    typed_input: Mapping[str, Any] | None = None,
) -> KexecutorResult:
    """Run one strict init/run/shutdown kexecutor JSONL session."""

    del template_id, typed_input
    if not argv or not Path(argv[0]).is_absolute():
        raise WPSSecurityError("kexecutor executable must be an absolute path")
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, (int, float))
        or not math.isfinite(float(timeout_seconds))
        or not 0 < float(timeout_seconds) <= MAX_TIMEOUT_SECONDS
    ):
        raise ValueError(f"timeout must be finite and within (0, {MAX_TIMEOUT_SECONDS:g}] seconds")
    if not script or output_limit_bytes <= 0:
        raise ValueError("script and output limit must be positive/non-empty")
    if len(script.encode("utf-8")) > MAX_KEEXECUTOR_LINE_BYTES:
        raise WPSSecurityError("fixed WPS wrapper exceeds the kexecutor safety limit")

    environment = {
        "HOME": str(Path.home()),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "PATH": "/usr/bin:/bin",
        "TMPDIR": str(cwd),
        "http_proxy": "",
        "https_proxy": "",
        "HTTP_PROXY": "",
        "HTTPS_PROXY": "",
        "NO_PROXY": "*",
    }
    # The allowlist intentionally excludes _COWORK_IPC_KEY and every other
    # caller-provided variable; encrypted cowork framing must never be guessed.
    environment.pop("_COWORK_IPC_KEY", None)
    process: subprocess.Popen[bytes] | None = None
    selector: selectors.BaseSelector | None = None

    def cleanup_spawned_process() -> None:
        if selector is not None:
            try:
                selector.close()
            except Exception:
                pass
        if process is None:
            return
        try:
            if process.poll() is None:
                _terminate_process_group(process)
        except Exception:
            pass
        for stream in (process.stdin, process.stdout, process.stderr):
            try:
                if stream is not None and not stream.closed:
                    stream.close()
            except Exception:
                pass

    try:
        process = subprocess.Popen(
            list(argv),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(cwd),
            env=environment,
            shell=False,
            close_fds=True,
            start_new_session=True,
            bufsize=0,
        )
        if process.stdin is None or process.stdout is None or process.stderr is None:
            raise WPSProtocolError("kexecutor subprocess pipes were not created")
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ, "stdout")
        selector.register(process.stderr, selectors.EVENT_READ, "stderr")
        os.set_blocking(process.stdin.fileno(), False)
        os.set_blocking(process.stdout.fileno(), False)
        os.set_blocking(process.stderr.fileno(), False)
    except Exception:
        cleanup_spawned_process()
        raise
    assert process.stdin is not None and process.stdout is not None and process.stderr is not None
    assert selector is not None
    stdout_buffer = bytearray()
    stderr_buffer = bytearray()
    total_output = 0
    stdout_eof = False
    stderr_eof = False
    deadline = time.monotonic() + timeout_seconds
    transcript: list[dict[str, Any]] = []
    log_frames_total = 0
    log_bytes_total = 0
    shutdown_sent = False

    def remaining() -> float:
        value = deadline - time.monotonic()
        if value <= 0:
            raise WPSProtocolError("kexecutor session timed out")
        return value

    def consume_read_event(key: selectors.SelectorKey) -> None:
        nonlocal total_output, stdout_eof, stderr_eof
        try:
            chunk = os.read(key.fileobj.fileno(), 16 * 1024)
        except BlockingIOError:
            return
        if not chunk:
            if key.data == "stdout":
                stdout_eof = True
            else:
                stderr_eof = True
            try:
                selector.unregister(key.fileobj)
            except KeyError:
                pass
            return
        total_output += len(chunk)
        if total_output > output_limit_bytes:
            raise WPSProtocolError("kexecutor combined output exceeded the configured limit")
        if key.data == "stdout":
            stdout_buffer.extend(chunk)
            if len(stdout_buffer) > MAX_KEEXECUTOR_LINE_BYTES + 1 and b"\n" not in stdout_buffer:
                raise WPSProtocolError("kexecutor JSONL response line exceeds the safety limit")
        else:
            stderr_buffer.extend(chunk)

    def send_record(value: Mapping[str, Any]) -> None:
        encoded = _json_line(value)
        view = memoryview(encoded)
        offset = 0
        registered = False
        try:
            selector.register(process.stdin, selectors.EVENT_WRITE, "stdin_write")
            registered = True
            while offset < len(view):
                wait_seconds = min(remaining(), 0.25)
                events = selector.select(wait_seconds)
                if not events:
                    if process.poll() is not None:
                        raise WPSProtocolError(
                            "kexecutor closed stdin before the lifecycle completed"
                        )
                    continue
                for key, _ in events:
                    if key.data != "stdin_write":
                        consume_read_event(key)
                        continue
                    try:
                        written = os.write(process.stdin.fileno(), view[offset:])
                    except BlockingIOError:
                        continue
                    except (BrokenPipeError, OSError) as exc:
                        raise WPSProtocolError(
                            "kexecutor closed stdin before the lifecycle completed"
                        ) from exc
                    if written <= 0:
                        raise WPSProtocolError(
                            "kexecutor made no progress while writing a JSONL request"
                        )
                    offset += written
        finally:
            if registered:
                try:
                    selector.unregister(process.stdin)
                except KeyError:
                    pass

    def read_available(wait_seconds: float, *, expecting_response: bool = True) -> None:
        events = selector.select(wait_seconds)
        if not events:
            if expecting_response and process.poll() is not None and not stdout_buffer:
                raise WPSProtocolError("kexecutor exited before the expected JSONL response")
            return
        for key, _ in events:
            consume_read_event(key)

    def read_raw_record() -> dict[str, Any]:
        while True:
            newline = stdout_buffer.find(b"\n")
            if newline >= 0:
                raw = bytes(stdout_buffer[:newline])
                del stdout_buffer[: newline + 1]
                if not raw:
                    raise WPSProtocolError("kexecutor JSONL output contains an empty line")
                if len(raw) > MAX_KEEXECUTOR_LINE_BYTES:
                    raise WPSProtocolError("kexecutor JSONL response line exceeds the safety limit")
                try:
                    value = _strict_json_loads(
                        raw.decode("utf-8"),
                        context="kexecutor JSONL response",
                    )
                except UnicodeDecodeError as exc:
                    raise WPSProtocolError("kexecutor returned malformed UTF-8 JSONL") from exc
                if not isinstance(value, Mapping):
                    raise WPSProtocolError("kexecutor JSONL response must be an object")
                return dict(value)
            if stdout_eof:
                if stdout_buffer:
                    raise WPSProtocolError("kexecutor JSONL output ended with an incomplete record")
                raise WPSProtocolError("kexecutor reached EOF before the expected JSONL response")
            read_available(min(remaining(), 0.25), expecting_response=True)

    def read_record() -> dict[str, Any]:
        """Read one lifecycle record, consuming only bounded typed log frames."""

        nonlocal log_frames_total, log_bytes_total
        logs_this_wait = 0
        while True:
            record = read_raw_record()
            if record.get("type") != "response.log":
                transcript.append(record)
                return record
            if set(record) != {"type", "seq", "level", "message"}:
                raise WPSProtocolError(
                    "kexecutor response.log must contain exactly type, seq, level, and message"
                )
            sequence = record.get("seq")
            level = record.get("level")
            message = record.get("message")
            if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence != 0:
                raise WPSProtocolError("kexecutor response.log seq must be the integer zero")
            if isinstance(level, bool) or not isinstance(level, int) or level not in range(4):
                raise WPSProtocolError("kexecutor response.log level must be an integer from 0 through 3")
            if not isinstance(message, str):
                raise WPSProtocolError("kexecutor response.log message must be a string")
            message_bytes = message.encode("utf-8")
            if len(message_bytes) > MAX_KEEXECUTOR_LOG_MESSAGE_BYTES:
                raise WPSProtocolError("kexecutor response.log message exceeds the safety limit")
            logs_this_wait += 1
            log_frames_total += 1
            log_bytes_total += len(message_bytes)
            if logs_this_wait > MAX_KEEXECUTOR_LOG_FRAMES_PER_WAIT:
                raise WPSProtocolError("kexecutor emitted too many log frames before a response")
            if (
                log_frames_total > MAX_KEEXECUTOR_LOG_FRAMES_PER_SESSION
                or log_bytes_total > MAX_KEEXECUTOR_LOG_BYTES_PER_SESSION
            ):
                raise WPSProtocolError("kexecutor session log output exceeds the safety limit")
            transcript.append(
                {
                    "type": "response.log",
                    "seq": 0,
                    "level": level,
                    "message_length_bytes": len(message_bytes),
                    "message_sha256": hashlib.sha256(message_bytes).hexdigest(),
                }
            )

    def require_keys(
        record: Mapping[str, Any],
        required: set[str],
        allowed: set[str],
        *,
        context: str,
    ) -> None:
        observed = set(record)
        missing = sorted(required - observed)
        unknown = sorted(observed - allowed)
        if missing or unknown:
            raise WPSProtocolError(
                f"kexecutor {context} contains invalid fields: "
                f"missing={missing!r}, unknown={unknown!r}"
            )

    def validate_shutdown(record: Mapping[str, Any]) -> None:
        require_keys(
            record,
            {"type", "seq", "error_code"},
            {"type", "seq", "error_code"},
            context="response.shutdown",
        )
        if (
            record.get("type") != "response.shutdown"
            or record.get("seq") != 3
            or isinstance(record.get("error_code"), bool)
            or not isinstance(record.get("error_code"), int)
            or record.get("error_code") != 0
        ):
            raise WPSProtocolError("kexecutor response.shutdown correlation mismatch")

    request_id = uuid.uuid4().hex
    init = {"type": "request.init", "seq": 1, "config": {}}
    run = {
        "type": "request.run",
        "seq": 2,
        "request_id": request_id,
        "command": "wppheadlessjscli",
        "cwd": str(cwd),
        "timeout": max(1, int(timeout_seconds)),
        "streaming": False,
        "args": {"script": script, "filePath": ""},
    }
    shutdown = {"type": "request.shutdown", "seq": 3}
    try:
        send_record(init)
        init_response = read_record()
        require_keys(
            init_response,
            {"type", "seq", "error_code", "error_message"},
            {"type", "seq", "error_code", "error_message"},
            context="response.init",
        )
        if (
            init_response.get("type") != "response.init"
            or init_response.get("seq") != 1
            or isinstance(init_response.get("error_code"), bool)
            or not isinstance(init_response.get("error_code"), int)
            or not isinstance(init_response.get("error_message"), str)
            or init_response.get("error_code") != 0
            or init_response.get("error_message") != ""
        ):
            raise WPSProtocolError("kexecutor response.init failed validation")

        send_record(run)
        done = read_record()
        require_keys(
            done,
            {"type", "seq", "request_id", "stdout", "stderr", "exit_code"},
            {
                "type",
                "seq",
                "request_id",
                "stdout",
                "stderr",
                "exit_code",
                "termination_reason",
                "timeout_seconds",
            },
            context="response.run.done",
        )
        if (
            done.get("type") != "response.run.done"
            or done.get("seq") != 2
            or done.get("request_id") != request_id
            or not isinstance(done.get("stdout"), str)
            or not isinstance(done.get("stderr"), str)
            or isinstance(done.get("exit_code"), bool)
            or not isinstance(done.get("exit_code"), int)
        ):
            raise WPSProtocolError("kexecutor response.run.done failed validation")
        if "termination_reason" in done and not isinstance(done["termination_reason"], str):
            raise WPSProtocolError("kexecutor termination_reason must be a string")
        if "timeout_seconds" in done and (
            isinstance(done["timeout_seconds"], bool)
            or not isinstance(done["timeout_seconds"], (int, float))
            or not math.isfinite(float(done["timeout_seconds"]))
            or done["timeout_seconds"] < 0
        ):
            raise WPSProtocolError("kexecutor timeout_seconds must be finite and non-negative")

        send_record(shutdown)
        shutdown_sent = True
        shutdown_response = read_record()
        validate_shutdown(shutdown_response)

        process.stdin.close()
        while process.poll() is None or not (stdout_eof and stderr_eof):
            read_available(min(remaining(), 0.25), expecting_response=False)
            if process.poll() is not None and not selector.get_map():
                break
        if stdout_buffer:
            raise WPSProtocolError("kexecutor emitted trailing or incomplete stdout after shutdown")
        if process.returncode != 0:
            raise WPSProtocolError(
                f"kexecutor process exited with {process.returncode}: {_bounded_text(bytes(stderr_buffer))}"
            )
        if stderr_buffer:
            raise WPSProtocolError("kexecutor process emitted stderr on a zero exit")
        return KexecutorResult(
            argv=tuple(str(part) for part in argv),
            request_id=request_id,
            stdout=done["stdout"],
            stderr=done["stderr"],
            exit_code=done["exit_code"],
            transcript=tuple(transcript),
        )
    except Exception:
        if not shutdown_sent and process.poll() is None:
            try:
                send_record(shutdown)
                shutdown_sent = True
                cleanup_response = read_record()
                validate_shutdown(cleanup_response)
            except (OSError, WPSAdapterError):
                pass
        if process.poll() is None:
            _terminate_process_group(process)
        raise
    finally:
        cleanup_spawned_process()


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _read_plist(path: Path) -> Mapping[str, Any]:
    try:
        with path.open("rb") as handle:
            value = plistlib.load(handle)
        return value if isinstance(value, Mapping) else {}
    except (OSError, plistlib.InvalidFileException):
        return {}


def _parse_codesign_details(text: str) -> dict[str, str | list[str]]:
    details: dict[str, str | list[str]] = {"authorities": []}
    for line in text.splitlines():
        if line.startswith("TeamIdentifier="):
            details["team_id"] = line.split("=", 1)[1]
        elif line.startswith("Identifier="):
            details["identifier"] = line.split("=", 1)[1]
        elif line.startswith("CDHash="):
            details["cdhash"] = line.split("=", 1)[1]
        elif line.startswith("Authority="):
            cast = details["authorities"]
            assert isinstance(cast, list)
            cast.append(line.split("=", 1)[1])
    return details


def _source_fingerprint(path: Path) -> SourceFingerprint:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise WPSSecurityError(f"cannot safely open source: {exc}") from exc
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise WPSSecurityError("source must be a regular file")
        if info.st_size > MAX_SOURCE_BYTES:
            raise WPSSecurityError("source exceeds maximum accepted size")
        digest = hashlib.sha256()
        while True:
            chunk = os.read(descriptor, 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
        return SourceFingerprint(
            sha256=digest.hexdigest(),
            size=info.st_size,
            mtime_ns=info.st_mtime_ns,
            inode=info.st_ino,
            device=info.st_dev,
        )
    finally:
        os.close(descriptor)


def _copy_regular_nofollow(source: Path, destination: Path, *, max_bytes: int = MAX_SOURCE_BYTES) -> None:
    """Copy a regular file without following its final path component."""

    source_flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        source_fd = os.open(source, source_flags)
    except OSError as exc:
        raise WPSSecurityError(f"cannot safely open copy source: {exc}") from exc
    destination_fd: int | None = None
    try:
        info = os.fstat(source_fd)
        if not stat.S_ISREG(info.st_mode):
            raise WPSSecurityError("copy source must be a regular file")
        if info.st_size > max_bytes:
            raise WPSSecurityError("copy source exceeds the safety limit")
        destination_fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        while True:
            chunk = os.read(source_fd, 1024 * 1024)
            if not chunk:
                break
            view = memoryview(chunk)
            while view:
                written = os.write(destination_fd, view)
                view = view[written:]
    finally:
        os.close(source_fd)
        if destination_fd is not None:
            os.close(destination_fd)


def _fingerprints_equal(first: SourceFingerprint, second: SourceFingerprint) -> bool:
    return first == second


def _validate_no_forbidden_keys(value: Any, location: str = "patch") -> None:
    if isinstance(value, Mapping):
        for key, nested in value.items():
            normalized = str(key).strip().lower()
            if normalized in _FORBIDDEN_KEYS:
                raise WPSSecurityError(f"forbidden key at {location}: {key}")
            _validate_no_forbidden_keys(nested, f"{location}.{key}")
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            _validate_no_forbidden_keys(nested, f"{location}[{index}]")


def _validate_target(target: Any) -> None:
    if not isinstance(target, Mapping):
        raise WPSSecurityError("target must be an object")
    allowed = {"ooxml_id", "name", "fingerprint"}
    if not target or not set(target).issubset(allowed):
        raise WPSSecurityError("target accepts only ooxml_id, name, and fingerprint")
    if not any(target.get(key) not in (None, "") for key in allowed):
        raise WPSSecurityError("target must contain at least one stable selector")


def validate_patch(patch: Mapping[str, Any], source_sha256: str) -> dict[str, Any]:
    """Validate and deep-copy a typed ``ppt_patch.v1`` document."""

    if not isinstance(patch, Mapping):
        raise WPSSecurityError("patch must be a typed JSON object, not a path or source code")
    _validate_no_forbidden_keys(patch)
    if set(patch) - {"schema_version", "patch_id", "input_sha256", "write_host", "operations"}:
        raise WPSSecurityError("patch contains unknown top-level fields")
    if patch.get("schema_version") != "ppt_patch.v1":
        raise WPSSecurityError("patch schema_version must be ppt_patch.v1")
    if patch.get("input_sha256") != source_sha256:
        raise WPSSecurityError("patch input_sha256 does not match the candidate")
    if "write_host" in patch and patch.get("write_host") != "wps":
        raise WPSSecurityError("WPS adapter requires patch write_host='wps'")
    operations = patch.get("operations")
    if not isinstance(operations, list) or not operations:
        raise WPSSecurityError("patch operations must be a non-empty list")
    if len(operations) > MAX_PATCH_OPERATIONS:
        raise WPSSecurityError("patch has too many operations")

    normalized = copy.deepcopy(dict(patch))
    for index, operation in enumerate(normalized["operations"]):
        if not isinstance(operation, Mapping):
            raise WPSSecurityError(f"operation {index} must be an object")
        action = operation.get("op")
        if action not in _PATCH_ACTION_KEYS:
            raise WPSSecurityError(f"operation {index} has an unsupported action")
        if set(operation) - _PATCH_ACTION_KEYS[action]:
            raise WPSSecurityError(f"operation {index} contains unknown fields")
        page = operation.get("page")
        if isinstance(page, bool) or not isinstance(page, int) or page < 1:
            raise WPSSecurityError(f"operation {index} page must be a positive integer")
        if action == "group":
            targets = operation.get("targets")
            if not isinstance(targets, list) or len(targets) < 2:
                raise WPSSecurityError("group requires at least two targets")
            for target in targets:
                _validate_target(target)
            expected = operation.get("expected_before_hash")
            if not isinstance(expected, str) or not _SHA256_RE.fullmatch(expected):
                raise WPSSecurityError("group requires expected_before_hash")
        elif action in _ADD_ACTIONS:
            if operation.get("expected_before_hash") != "absent":
                raise WPSSecurityError(f"operation {index} requires expected_before_hash='absent'")
            name = operation.get("name")
            if not isinstance(name, str) or not name or len(name) > 128:
                raise WPSSecurityError(f"operation {index} requires a stable name")
        elif action not in _ADD_ACTIONS:
            _validate_target(operation.get("target"))
            expected = operation.get("expected_before_hash")
            if not isinstance(expected, str) or not _SHA256_RE.fullmatch(expected):
                raise WPSSecurityError(f"operation {index} requires expected_before_hash")
            if action == "delete" and operation.get("target_kind") not in {"text_box", "basic_shape", "picture"}:
                raise WPSSecurityError("delete is limited to text_box, basic_shape, or picture")

    encoded = _json_bytes(normalized)
    if len(encoded) > MAX_PATCH_BYTES:
        raise WPSSecurityError("patch exceeds the maximum encoded size")
    return normalized


class WPSAdapter:
    """Secure WPSCLI adapter whose mutation surface is a typed allowlist."""

    def __init__(
        self,
        run_root: str | os.PathLike[str],
        *,
        app_bundle: str | os.PathLike[str] = DEFAULT_WPS_APP,
        output_limit_bytes: int = DEFAULT_OUTPUT_LIMIT_BYTES,
        _runner: Runner | None = None,
        _kexecutor_runner: KexecutorRunner | None = None,
    ) -> None:
        self._supplied_run_root = Path(run_root).expanduser().absolute()
        self.run_root = self._supplied_run_root.resolve()
        self.app_bundle = Path(app_bundle).expanduser().resolve()
        self.launcher_executable = self.app_bundle / "Contents" / "MacOS" / "wpsoffice"
        self.cli_app = self.app_bundle / "Contents" / "SharedSupport" / "wpscli.app"
        self.cli_executable = self.cli_app / "Contents" / "MacOS" / "WPSCLI"
        self.plugin_config = (
            self.app_bundle
            / "Contents/Resources/office6/addons/kcliconfig/cliplugin.plg"
        )
        self.cliwpp_binary = (
            self.app_bundle
            / "Contents/Frameworks/office6/addons/wpsjscli/cliwpp.framework/Versions/A/cliwpp"
        )
        self.output_limit_bytes = output_limit_bytes
        self._runner = _runner or _run_bounded
        self._kexecutor_runner = _kexecutor_runner or _run_kexecutor_session

    def _template_bytes(self, template_id: str) -> bytes:
        filename = _TEMPLATES.get(template_id)
        if filename is None:
            raise WPSSecurityError("unknown WPS template")
        path = (_TEMPLATE_DIR / filename).resolve()
        if not _within(path, _TEMPLATE_DIR.resolve()) or path.is_symlink() or not path.is_file():
            raise WPSSecurityError(f"missing or unsafe fixed template: {template_id}")
        data = path.read_bytes()
        if len(data) > 128 * 1024:
            raise WPSSecurityError("fixed template exceeds safety limit")
        return data

    def _template_hashes(self) -> dict[str, str]:
        return {template_id: hashlib.sha256(self._template_bytes(template_id)).hexdigest() for template_id in _TEMPLATES}

    def _static_command(self, argv: Sequence[str], timeout_seconds: float = 5.0) -> RunResult:
        return self._runner(
            argv,
            input_bytes=b"",
            cwd=None,
            timeout_seconds=timeout_seconds,
            output_limit_bytes=128 * 1024,
        )

    def _wps_gui_running(self) -> bool | None:
        try:
            result = self._static_command(("/usr/bin/pgrep", "-x", "wpsoffice"), timeout_seconds=2.0)
        except (OSError, WPSAdapterError):
            return None
        if result.timed_out or result.output_limited:
            return None
        if result.returncode == 0:
            return bool(result.stdout.strip())
        if result.returncode == 1:
            return False
        return None

    def _network_isolation_status(self) -> dict[str, Any]:
        """Return the current fail-closed per-process network-safety gate.

        The raw vendor trampoline was observed opening sockets. Apple's
        ``sandbox-exec`` can deny those sockets, but nesting that profile around
        this WPS build terminates the parent during its own App Sandbox setup.
        No active call is allowed until a compatible, non-persistent isolation
        mechanism is independently fixture-verified.
        """

        return {
            "verified": False,
            "mode": NETWORK_ISOLATION_MODE,
            "blocker": NETWORK_ISOLATION_BLOCKER,
        }

    def doctor(self) -> dict[str, Any]:
        """Return static signature/version/architecture/hash evidence only.

        This method never starts the WPS launcher or embedded WPSCLI.  The live
        GUI observation is reported separately and is deliberately excluded from
        the capability fingerprint.
        """

        blockers: list[str] = []
        cli_plist = _read_plist(self.cli_app / "Contents" / "Info.plist")
        app_plist = _read_plist(self.app_bundle / "Contents" / "Info.plist")
        cli_exists = self.cli_executable.is_file() and not self.cli_executable.is_symlink()
        launcher_exists = (
            self.launcher_executable.is_file()
            and not self.launcher_executable.is_symlink()
        )
        plugin_config_exists = self.plugin_config.is_file() and not self.plugin_config.is_symlink()
        cliwpp_exists = self.cliwpp_binary.is_file() and not self.cliwpp_binary.is_symlink()
        cli_hash: str | None = None
        launcher_hash: str | None = None
        plugin_config_hash: str | None = None
        plugin_mapping: dict[str, str] = {}
        cliwpp_hash: str | None = None
        if cli_exists:
            try:
                cli_hash = _sha256_file(self.cli_executable)
            except OSError as exc:
                blockers.append(f"cannot hash WPSCLI: {exc}")
        else:
            blockers.append("WPSCLI executable is missing or is a symlink")
        if launcher_exists:
            try:
                launcher_hash = _sha256_file(self.launcher_executable)
            except OSError as exc:
                blockers.append(f"cannot hash WPS launcher: {exc}")
        else:
            blockers.append("WPS launcher executable is missing or is a symlink")
        if plugin_config_exists:
            try:
                plugin_config_hash = _sha256_file(self.plugin_config)
                plugin_mapping = _parse_wpp_plugin_mapping(self.plugin_config.read_bytes())
            except (OSError, WPSAdapterError) as exc:
                blockers.append(f"cannot trust WPS CLI plugin registry: {exc}")
        else:
            blockers.append("WPS CLI plugin registry is missing or is a symlink")
        if cliwpp_exists:
            try:
                cliwpp_hash = _sha256_file(self.cliwpp_binary)
            except OSError as exc:
                blockers.append(f"cannot hash WPS cliwpp binary: {exc}")
        else:
            blockers.append("WPS cliwpp binary is missing or is a symlink")
        verify_ok = False
        signature_details: dict[str, Any] = {}
        launcher_signature_details: dict[str, Any] = {}
        cliwpp_signature_details: dict[str, Any] = {}
        signature_verification: dict[str, Any] = {
            "parent_deep_strict": "blocked",
            "nested_strict": "blocked",
            "launcher_metadata": "blocked",
            "cliwpp_strict": "blocked",
            "cliwpp_metadata": "blocked",
        }
        try:
            parent_verification = self._static_command(
                ("/usr/bin/codesign", "--verify", "--deep", "--strict", str(self.app_bundle)),
                timeout_seconds=DEEP_CODESIGN_TIMEOUT_SECONDS,
            )
            cli_verification = self._static_command(
                ("/usr/bin/codesign", "--verify", "--strict", str(self.cli_app))
            )
            details = self._static_command(
                ("/usr/bin/codesign", "-dv", "--verbose=4", str(self.cli_app))
            )
            launcher_details = self._static_command(
                ("/usr/bin/codesign", "-dv", "--verbose=4", str(self.launcher_executable))
            )
            cliwpp_verification = self._static_command(
                ("/usr/bin/codesign", "--verify", "--strict", str(self.cliwpp_binary))
            )
            cliwpp_details = self._static_command(
                ("/usr/bin/codesign", "-dv", "--verbose=4", str(self.cliwpp_binary))
            )
            parent_ok = (
                parent_verification.returncode == 0
                and not parent_verification.timed_out
                and not parent_verification.output_limited
            )
            nested_ok = (
                cli_verification.returncode == 0
                and not cli_verification.timed_out
                and not cli_verification.output_limited
            )
            nested_diagnostic = _bounded_text(
                cli_verification.stderr + cli_verification.stdout,
                64 * 1024,
            )
            nested_diagnostic_lines = [line.strip() for line in nested_diagnostic.splitlines() if line.strip()]
            nested_vendor_link_only = (
                not nested_ok
                and not cli_verification.timed_out
                and not cli_verification.output_limited
                and len(nested_diagnostic_lines) == 1
                and nested_diagnostic_lines[0].lower().endswith(_VENDOR_NESTED_LINK_ERROR)
            )
            details_ok = details.returncode == 0 and not details.timed_out and not details.output_limited
            launcher_details_ok = (
                launcher_details.returncode == 0
                and not launcher_details.timed_out
                and not launcher_details.output_limited
            )
            cliwpp_ok = (
                cliwpp_verification.returncode == 0
                and not cliwpp_verification.timed_out
                and not cliwpp_verification.output_limited
            )
            cliwpp_details_ok = (
                cliwpp_details.returncode == 0
                and not cliwpp_details.timed_out
                and not cliwpp_details.output_limited
            )
            signature_details = _parse_codesign_details(
                _bounded_text(details.stderr + details.stdout, 64 * 1024)
            )
            launcher_signature_details = _parse_codesign_details(
                _bounded_text(
                    launcher_details.stderr + launcher_details.stdout,
                    64 * 1024,
                )
            )
            cliwpp_signature_details = _parse_codesign_details(
                _bounded_text(cliwpp_details.stderr + cliwpp_details.stdout, 64 * 1024)
            )
            signature_verification = {
                "parent_deep_strict": "passed" if parent_ok else "blocked",
                "nested_strict": (
                    "passed" if nested_ok else "vendor_symlink_diagnostic" if nested_vendor_link_only else "blocked"
                ),
                "launcher_metadata": "passed" if launcher_details_ok else "blocked",
                "cliwpp_strict": "passed" if cliwpp_ok else "blocked",
                "cliwpp_metadata": "passed" if cliwpp_details_ok else "blocked",
            }
            if nested_diagnostic:
                signature_verification["nested_strict_diagnostic"] = nested_diagnostic
            verify_ok = (
                parent_ok
                and details_ok
                and launcher_details_ok
                and cliwpp_ok
                and cliwpp_details_ok
                and (nested_ok or nested_vendor_link_only)
            )
            if not parent_ok:
                blockers.append("WPS parent bundle failed codesign --verify --deep --strict")
            if not nested_ok and not nested_vendor_link_only:
                blockers.append("nested WPSCLI bundle signature verification failed for an unrecognized reason")
            if not details_ok:
                blockers.append("cannot read trusted WPSCLI signing metadata")
            if not launcher_details_ok:
                blockers.append("cannot read trusted WPS launcher signing metadata")
            if not cliwpp_ok:
                blockers.append("WPS cliwpp binary failed codesign --verify --strict")
            if not cliwpp_details_ok:
                blockers.append("cannot read trusted WPS cliwpp signing metadata")
        except (OSError, WPSAdapterError) as exc:
            blockers.append(f"cannot verify WPS launcher/WPSCLI signing chain: {exc}")

        architectures: list[str] = []
        launcher_architectures: list[str] = []
        cliwpp_architectures: list[str] = []
        if cli_exists:
            try:
                lipo = self._static_command(("/usr/bin/lipo", "-archs", str(self.cli_executable)))
                if lipo.returncode == 0 and not lipo.timed_out and not lipo.output_limited:
                    architectures = sorted(set(_bounded_text(lipo.stdout).split()))
                else:
                    blockers.append("cannot inspect WPSCLI architectures")
            except (OSError, WPSAdapterError) as exc:
                blockers.append(f"cannot inspect WPSCLI architectures: {exc}")
        if launcher_exists:
            try:
                launcher_lipo = self._static_command(
                    ("/usr/bin/lipo", "-archs", str(self.launcher_executable))
                )
                if (
                    launcher_lipo.returncode == 0
                    and not launcher_lipo.timed_out
                    and not launcher_lipo.output_limited
                ):
                    launcher_architectures = sorted(
                        set(_bounded_text(launcher_lipo.stdout).split())
                    )
                else:
                    blockers.append("cannot inspect WPS launcher architectures")
            except (OSError, WPSAdapterError) as exc:
                blockers.append(f"cannot inspect WPS launcher architectures: {exc}")
        if cliwpp_exists:
            try:
                cliwpp_lipo = self._static_command(
                    ("/usr/bin/lipo", "-archs", str(self.cliwpp_binary))
                )
                if (
                    cliwpp_lipo.returncode == 0
                    and not cliwpp_lipo.timed_out
                    and not cliwpp_lipo.output_limited
                ):
                    cliwpp_architectures = sorted(
                        set(_bounded_text(cliwpp_lipo.stdout).split())
                    )
                else:
                    blockers.append("cannot inspect WPS cliwpp architectures")
            except (OSError, WPSAdapterError) as exc:
                blockers.append(f"cannot inspect WPS cliwpp architectures: {exc}")
        team_id = signature_details.get("team_id")
        identifier = signature_details.get("identifier")
        plist_identifier = cli_plist.get("CFBundleIdentifier")
        cdhash = signature_details.get("cdhash")
        authorities = signature_details.get("authorities")
        if team_id != EXPECTED_TEAM_ID:
            blockers.append("WPSCLI signing team does not match the allowlist")
        if identifier != EXPECTED_CLI_BUNDLE_ID:
            blockers.append("WPSCLI bundle identifier does not match the allowlist")
        if plist_identifier != EXPECTED_CLI_BUNDLE_ID or plist_identifier != identifier:
            blockers.append("WPSCLI signed identifier and Info.plist identifier do not match")
        if not isinstance(cdhash, str) or not cdhash:
            blockers.append("WPSCLI signing CDHash is unavailable")
        if "arm64" not in architectures:
            blockers.append("WPSCLI does not advertise arm64 support")

        signing_identity = {
            "team_id": team_id,
            "identifier": identifier,
            "plist_identifier": plist_identifier,
            "cdhash": cdhash,
            "authorities": sorted(set(authorities)) if isinstance(authorities, list) else [],
        }

        launcher_team_id = launcher_signature_details.get("team_id")
        launcher_identifier = launcher_signature_details.get("identifier")
        launcher_plist_identifier = app_plist.get("CFBundleIdentifier")
        launcher_cdhash = launcher_signature_details.get("cdhash")
        launcher_authorities = launcher_signature_details.get("authorities")
        if launcher_team_id != EXPECTED_TEAM_ID:
            blockers.append("WPS launcher signing team does not match the allowlist")
        if launcher_identifier != EXPECTED_LAUNCHER_BUNDLE_ID:
            blockers.append("WPS launcher bundle identifier does not match the allowlist")
        if (
            launcher_plist_identifier != EXPECTED_LAUNCHER_BUNDLE_ID
            or launcher_plist_identifier != launcher_identifier
        ):
            blockers.append("WPS launcher signed identifier and parent Info.plist identifier do not match")
        if not isinstance(launcher_cdhash, str) or not launcher_cdhash:
            blockers.append("WPS launcher signing CDHash is unavailable")
        if "arm64" not in launcher_architectures:
            blockers.append("WPS launcher does not advertise arm64 support")

        launcher_signing_identity = {
            "team_id": launcher_team_id,
            "identifier": launcher_identifier,
            "plist_identifier": launcher_plist_identifier,
            "cdhash": launcher_cdhash,
            "authorities": (
                sorted(set(launcher_authorities))
                if isinstance(launcher_authorities, list)
                else []
            ),
        }

        cliwpp_team_id = cliwpp_signature_details.get("team_id")
        cliwpp_identifier = cliwpp_signature_details.get("identifier")
        cliwpp_cdhash = cliwpp_signature_details.get("cdhash")
        cliwpp_authorities = cliwpp_signature_details.get("authorities")
        if cliwpp_team_id != EXPECTED_TEAM_ID:
            blockers.append("WPS cliwpp signing team does not match the allowlist")
        if cliwpp_identifier != EXPECTED_CLIWPP_BUNDLE_ID:
            blockers.append("WPS cliwpp bundle identifier does not match the allowlist")
        if not isinstance(cliwpp_cdhash, str) or not cliwpp_cdhash:
            blockers.append("WPS cliwpp signing CDHash is unavailable")
        if "arm64" not in cliwpp_architectures:
            blockers.append("WPS cliwpp binary does not advertise arm64 support")
        cliwpp_signing_identity = {
            "team_id": cliwpp_team_id,
            "identifier": cliwpp_identifier,
            "cdhash": cliwpp_cdhash,
            "authorities": (
                sorted(set(cliwpp_authorities))
                if isinstance(cliwpp_authorities, list)
                else []
            ),
        }

        version = cli_plist.get("CFBundleShortVersionString") or app_plist.get("CFBundleShortVersionString")
        if not isinstance(version, str) or not version:
            blockers.append("WPS version is unavailable")
            version = None
        try:
            template_hashes = self._template_hashes()
        except (OSError, WPSAdapterError) as exc:
            blockers.append(str(exc))
            template_hashes = {}
        adapter_source_sha256: str | None = None
        adapter_source = Path(__file__)
        try:
            if adapter_source.is_symlink():
                raise WPSSecurityError("WPS adapter source must not be a symlink")
            adapter_source_sha256 = _sha256_file(adapter_source.resolve(strict=True))
        except (OSError, WPSAdapterError) as exc:
            blockers.append(f"cannot hash WPS adapter parser/compiler: {exc}")

        capability_material = {
            "backend_id": BACKEND_ID,
            "protocol": PROTOCOL_ID,
            "cli_sha256": cli_hash,
            "cli_bundle_id": identifier,
            "team_id": team_id,
            "launcher_sha256": launcher_hash,
            "launcher_bundle_id": launcher_identifier,
            "launcher_argv": [str(self.launcher_executable), *WPS_LAUNCHER_ARGS],
            "kexecutor_protocol": KEEXECUTOR_PROTOCOL_ID,
            "wrapper_id": WRAPPER_ID,
            "plugin_config_sha256": plugin_config_hash,
            "plugin_mapping": plugin_mapping,
            "cliwpp_sha256": cliwpp_hash,
            "cliwpp_architectures": cliwpp_architectures,
            "cliwpp_signing_identity": cliwpp_signing_identity,
            "version": version,
            "architectures": architectures,
            "launcher_architectures": launcher_architectures,
            "template_hashes": template_hashes,
            "adapter_source_sha256": adapter_source_sha256,
            "cli_signing_identity": signing_identity,
            "launcher_signing_identity": launcher_signing_identity,
            "parser_compiler_identity": "gorden.wps.typed-parser-compiler.v1",
            "network_isolation": self._network_isolation_status(),
        }
        capability_fingerprint = hashlib.sha256(_json_bytes(capability_material)).hexdigest()
        trusted = not blockers and verify_ok
        framing_evidence = self._load_framing_evidence(capability_fingerprint)
        framing_verified = framing_evidence is not None
        fixture_run_count = int(framing_evidence.get("consecutive_successes", 0)) if framing_evidence else 0
        thirty_run_gate = fixture_run_count >= MIN_FIXTURE_RUNS_FOR_RUNTIME
        # Phase 0 proves transport framing only. There is intentionally no
        # self-service functional unlock until disposable PPTX fixture evidence
        # covers save behaviour, object mappings, rendering, and GUI parity.
        functional_capabilities_verified = False
        network_isolation = self._network_isolation_status()
        network_isolation_verified = network_isolation.get("verified") is True
        runtime_ready = (
            trusted
            and network_isolation_verified
            and framing_verified
            and thirty_run_gate
            and functional_capabilities_verified
        )
        gui_running = self._wps_gui_running()
        return {
            "schema_version": "wps_doctor.v1",
            "host": "wps",
            "backend_id": BACKEND_ID,
            "status": "passed" if runtime_ready else "blocked",
            "static_status": "passed" if trusted else "blocked",
            "trusted_static_identity": trusted,
            "protocol_verified": framing_verified,
            "framing_verified": framing_verified,
            "functional_capabilities_verified": functional_capabilities_verified,
            "functional_evidence_sha256": None,
            "functional_evidence_schema_version": None,
            "functional_evidence_suite_id": None,
            "runtime_ready": runtime_ready,
            "fixture_run_count": fixture_run_count,
            "minimum_fixture_runs": MIN_FIXTURE_RUNS_FOR_RUNTIME,
            "fixture_run_gate_passed": thirty_run_gate,
            "network_isolation_verified": network_isolation_verified,
            "network_isolation_mode": network_isolation.get("mode"),
            "framing_evidence_path": str(self._framing_evidence_path()),
            "capability_fingerprint": capability_fingerprint,
            "app_bundle": str(self.app_bundle),
            "launcher_executable": str(self.launcher_executable),
            "cli_executable": str(self.cli_executable),
            "version": version,
            "architectures": architectures,
            "launcher_architectures": launcher_architectures,
            "launcher_sha256": launcher_hash,
            "cli_sha256": cli_hash,
            "plugin_config": str(self.plugin_config),
            "plugin_config_sha256": plugin_config_hash,
            "plugin_mapping": plugin_mapping,
            "cliwpp_binary": str(self.cliwpp_binary),
            "cliwpp_sha256": cliwpp_hash,
            "cliwpp_architectures": cliwpp_architectures,
            "cliwpp_signature": cliwpp_signing_identity,
            "adapter_source_sha256": adapter_source_sha256,
            "parser_compiler_identity": "gorden.wps.typed-parser-compiler.v1",
            "signature": {**signature_details, "verification": signature_verification},
            "launcher_signature": launcher_signing_identity,
            "invocation": {
                "mode": "vendor_wpsoffice_cli_trampoline",
                "argv": [str(self.launcher_executable), *WPS_LAUNCHER_ARGS],
                "direct_cli_execution": False,
                "network_policy": "blocked_pending_compatible_process_isolation",
                "protocol": KEEXECUTOR_PROTOCOL_ID,
                "wrapper_id": WRAPPER_ID,
                "child_command": "wppheadlessjscli",
                "child_file_path": "",
            },
            "runtime_observation": {
                "wps_gui_running": gui_running,
                "cowork_ipc_key_present_in_parent": "_COWORK_IPC_KEY" in os.environ,
                "cowork_ipc_key_forwarded": False,
            },
            "blockers": blockers
            + ([] if network_isolation_verified else [str(network_isolation.get("blocker") or NETWORK_ISOLATION_BLOCKER)])
            + ([] if framing_verified else ["WPSCLI request/response framing is not verified"])
            + ([] if thirty_run_gate else [f"WPS fixture framing run gate is {fixture_run_count}/{MIN_FIXTURE_RUNS_FOR_RUNTIME}"])
            + (["WPS functional snapshot, preview, mutation, implicit-save, and GUI-equivalence capabilities are not verified"] if not functional_capabilities_verified else []),
        }

    def _secure_native_root(self) -> Path:
        if not self.run_root.exists() or not self.run_root.is_dir():
            raise WPSSecurityError("RUN_ROOT must already exist and be a directory")
        current = self.run_root
        for component in (".gorden-incremental", "native", "wps"):
            current = current / component
            try:
                os.mkdir(current, 0o700)
            except FileExistsError:
                pass
            info = os.lstat(current)
            if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
                raise WPSSecurityError("WPS session path contains a non-directory or symlink")
            if info.st_uid != os.getuid():
                raise WPSSecurityError("WPS session path is not owned by the current user")
        os.chmod(current, 0o700)
        return current

    def _secure_sessions_root(self) -> Path:
        current = self._secure_native_root() / "sessions"
        try:
            os.mkdir(current, 0o700)
        except FileExistsError:
            pass
        info = os.lstat(current)
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise WPSSecurityError("WPS sessions path is not a safe directory")
        if info.st_uid != os.getuid():
            raise WPSSecurityError("WPS sessions path is not owned by the current user")
        os.chmod(current, 0o700)
        return current

    def _framing_evidence_path(self) -> Path:
        return self.run_root / ".gorden-incremental" / "native" / "wps" / "framing-evidence.v1.json"

    def _load_framing_evidence(self, capability_fingerprint: str) -> dict[str, Any] | None:
        current = self.run_root
        for component in (".gorden-incremental", "native", "wps"):
            current = current / component
            try:
                parent_info = os.lstat(current)
            except OSError:
                return None
            if (
                not stat.S_ISDIR(parent_info.st_mode)
                or stat.S_ISLNK(parent_info.st_mode)
                or parent_info.st_uid != os.getuid()
            ):
                return None
        path = self._framing_evidence_path()
        if not path.exists():
            return None
        try:
            info = os.lstat(path)
            if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_uid != os.getuid():
                return None
            if info.st_size > 128 * 1024:
                return None
            value = _strict_json_loads(
                path.read_text(encoding="utf-8"),
                context="WPS framing evidence",
            )
        except (OSError, UnicodeDecodeError, WPSProtocolError):
            return None
        if not isinstance(value, Mapping):
            return None
        if (
            value.get("schema_version") != FRAMING_EVIDENCE_SCHEMA
            or value.get("host") != "wps"
            or value.get("protocol") != PROTOCOL_ID
            or value.get("capability_fingerprint") != capability_fingerprint
            or value.get("status") != "passed"
        ):
            return None
        consecutive = value.get("consecutive_successes")
        if isinstance(consecutive, bool) or not isinstance(consecutive, int) or consecutive < 1:
            return None
        return dict(value)

    def _persist_framing_success(
        self,
        *,
        capability_fingerprint: str,
        nonce: str,
    ) -> dict[str, Any]:
        previous = self._load_framing_evidence(capability_fingerprint)
        consecutive = int(previous.get("consecutive_successes", 0)) + 1 if previous else 1
        total = int(previous.get("successful_probes_total", 0)) + 1 if previous else 1
        evidence = {
            "schema_version": FRAMING_EVIDENCE_SCHEMA,
            "host": "wps",
            "protocol": PROTOCOL_ID,
            "status": "passed",
            "capability_fingerprint": capability_fingerprint,
            "consecutive_successes": consecutive,
            "successful_probes_total": total,
            "last_probe_at": _utc_now(),
            "last_probe_nonce_sha256": hashlib.sha256(nonce.encode("ascii")).hexdigest(),
            "proves": ["request_response_framing", "correlation_echo"],
            "does_not_prove": [
                "implicit_save_behavior",
                "snapshot",
                "preview",
                "apply_patch",
                "gui_equivalence",
            ],
        }
        path = self._secure_native_root() / "framing-evidence.v1.json"
        _atomic_write_json(path, evidence)
        return evidence

    def _persist_framing_failure(
        self,
        *,
        capability_fingerprint: str,
        blocker: str,
    ) -> None:
        evidence = {
            "schema_version": FRAMING_EVIDENCE_SCHEMA,
            "host": "wps",
            "protocol": PROTOCOL_ID,
            "status": "failed",
            "capability_fingerprint": capability_fingerprint,
            "consecutive_successes": 0,
            "successful_probes_total": 0,
            "last_probe_at": _utc_now(),
            "blocker": blocker[:4096],
            "proves": [],
            "does_not_prove": [
                "request_response_framing",
                "implicit_save_behavior",
                "snapshot",
                "preview",
                "apply_patch",
                "gui_equivalence",
            ],
        }
        path = self._secure_native_root() / "framing-evidence.v1.json"
        _atomic_write_json(path, evidence)

    def _new_session(self, purpose: str) -> Path:
        if not re.fullmatch(r"[a-z0-9_-]{1,32}", purpose):
            raise WPSSecurityError("invalid session purpose")
        root = self._secure_sessions_root()
        name = f"{purpose}-{time.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex}"
        session = root / name
        os.mkdir(session, 0o700)
        if stat.S_IMODE(session.stat().st_mode) != 0o700:
            os.chmod(session, 0o700)
        return session

    def _validated_source(self, source_pptx: str | os.PathLike[str]) -> Path:
        source = Path(source_pptx).expanduser()
        if source.is_symlink():
            raise WPSSecurityError("source PPTX must not be a symlink")
        source = source.resolve(strict=True)
        if not _within(source, self.run_root):
            raise WPSSecurityError("source PPTX must be inside RUN_ROOT")
        if source.suffix.lower() != ".pptx":
            raise WPSSecurityError("only .pptx sources are accepted")
        return source

    def _prepare_source(self, source_pptx: str | os.PathLike[str], purpose: str) -> tuple[Path, Path, SourceFingerprint]:
        source = self._validated_source(source_pptx)
        before = _source_fingerprint(source)
        session = self._new_session(purpose)
        staged = session / "input.pptx"
        _copy_regular_nofollow(source, staged)
        staged_fingerprint = _source_fingerprint(staged)
        after_copy = _source_fingerprint(source)
        if not _fingerprints_equal(before, after_copy) or before.sha256 != staged_fingerprint.sha256:
            raise WPSSourceMutationError("source changed while creating the isolated WPS copy")
        return source, staged, before

    @staticmethod
    def _verify_source_unchanged(source: Path, before: SourceFingerprint) -> None:
        after = _source_fingerprint(source)
        if not _fingerprints_equal(before, after):
            raise WPSSourceMutationError("source hash or metadata changed during WPS operation")

    def _assert_runtime_ready(self) -> dict[str, Any]:
        """Refuse functional work until all fixture gates are independently proven."""

        doctor = self.doctor()
        if doctor.get("runtime_observation", {}).get("wps_gui_running") is not False:
            raise WPSProtocolNotVerifiedError(
                "WPS GUI is running or its state is unknown; native automation is blocked"
            )
        if not doctor.get("trusted_static_identity"):
            raise WPSProtocolNotVerifiedError("WPS static identity is not trusted")
        if not doctor.get("network_isolation_verified"):
            raise WPSProtocolNotVerifiedError(NETWORK_ISOLATION_BLOCKER)
        if not doctor.get("framing_verified"):
            raise WPSProtocolNotVerifiedError(
                "WPSCLI framing is not verified for this capability fingerprint; run the explicit fixture-only Phase 0 probe"
            )
        if not doctor.get("fixture_run_gate_passed"):
            raise WPSProtocolNotVerifiedError(
                f"WPS fixture run gate is {doctor.get('fixture_run_count', 0)}/{MIN_FIXTURE_RUNS_FOR_RUNTIME}"
            )
        if not doctor.get("functional_capabilities_verified"):
            raise WPSProtocolNotVerifiedError(
                "WPS functional capabilities remain unverified; framing evidence cannot unlock snapshot, preview, mutation, or validation"
            )
        if doctor.get("status") != "passed" or not doctor.get("runtime_ready"):
            raise WPSProtocolNotVerifiedError("WPS runtime capability gate is blocked")
        self._runtime_evidence_binding(doctor)
        return doctor

    @staticmethod
    def _runtime_evidence_binding(evidence: Mapping[str, Any]) -> dict[str, Any]:
        """Return the exact functional authority carried by one host operation."""

        digest = evidence.get("functional_evidence_sha256")
        if (
            evidence.get("backend_id") != BACKEND_ID
            or evidence.get("runtime_ready") is not True
            or evidence.get("framing_verified") is not True
            or evidence.get("fixture_run_gate_passed") is not True
            or evidence.get("functional_capabilities_verified") is not True
            or not isinstance(digest, str)
            or not _SHA256_RE.fullmatch(digest)
            or evidence.get("functional_evidence_schema_version")
            != FUNCTIONAL_EVIDENCE_SCHEMA
            or evidence.get("functional_evidence_suite_id")
            != FUNCTIONAL_EVIDENCE_SUITE_ID
        ):
            raise WPSProtocolNotVerifiedError(
                "WPS operation lacks an exact backend-specific functional evidence binding"
            )
        return {
            "backend_id": BACKEND_ID,
            "runtime_ready": True,
            "framing_verified": True,
            "fixture_run_gate_passed": True,
            "functional_capabilities_verified": True,
            "functional_evidence_sha256": digest,
            "functional_evidence_schema_version": FUNCTIONAL_EVIDENCE_SCHEMA,
            "functional_evidence_suite_id": FUNCTIONAL_EVIDENCE_SUITE_ID,
        }

    @classmethod
    def _assert_result_runtime_binding(
        cls,
        result: Mapping[str, Any],
        expected: Mapping[str, Any],
    ) -> None:
        expected_binding = cls._runtime_evidence_binding(expected)
        try:
            result_binding = cls._runtime_evidence_binding(result)
        except WPSProtocolNotVerifiedError as exc:
            raise WPSProtocolError(
                "WPS result is missing its native operation evidence binding"
            ) from exc
        if result_binding != expected_binding:
            raise WPSProtocolError(
                "WPS result operation evidence binding differs from its baseline"
            )

    @classmethod
    def _bind_result_runtime(
        cls,
        result: Mapping[str, Any],
        baseline: Mapping[str, Any],
    ) -> dict[str, Any]:
        binding = cls._runtime_evidence_binding(baseline)
        for key, expected in binding.items():
            if key in result and result.get(key) != expected:
                raise WPSProtocolError(
                    f"WPS host result conflicts with operation evidence field {key}"
                )
        bound = {**dict(result), **binding}
        cls._assert_result_runtime_binding(bound, baseline)
        return bound

    def _launcher_argv(self) -> tuple[str, ...]:
        """Return the sole vendor-supported process argv.

        WPSCLI is signed with ``com.apple.security.inherit``.  Calling its
        embedded executable directly from Python is invalid and deliberately has
        no code path here; the signed parent executable establishes the sandbox
        and replaces itself with WPSCLI after the literal ``CLI`` dispatch token.
        """

        if self.launcher_executable.is_symlink() or not self.launcher_executable.is_file():
            raise WPSSecurityError("WPS launcher executable is missing or is a symlink")
        if self.cli_executable.is_symlink() or not self.cli_executable.is_file():
            raise WPSSecurityError("embedded WPSCLI executable is missing or is a symlink")
        return (str(self.launcher_executable), *WPS_LAUNCHER_ARGS)

    def _phase0_fixture_safe(self) -> bool:
        try:
            supplied_info = os.lstat(self._supplied_run_root)
        except OSError:
            return False
        if (
            self.run_root.name != ".gorden-wps-phase0-fixture"
            or self._supplied_run_root.is_symlink()
            or not stat.S_ISDIR(supplied_info.st_mode)
            or supplied_info.st_uid != os.getuid()
            or stat.S_IMODE(supplied_info.st_mode) != 0o700
            or self._supplied_run_root.resolve() != self.run_root
        ):
            return False
        try:
            for current_root, directories, files in os.walk(
                self.run_root,
                topdown=True,
                followlinks=False,
            ):
                root_path = Path(current_root)
                relative_root = root_path.relative_to(self.run_root)
                root_info = os.lstat(root_path)
                if (
                    not stat.S_ISDIR(root_info.st_mode)
                    or stat.S_ISLNK(root_info.st_mode)
                    or root_info.st_uid != os.getuid()
                ):
                    return False
                for name in directories + files:
                    entry = root_path / name
                    info = os.lstat(entry)
                    if stat.S_ISLNK(info.st_mode) or info.st_uid != os.getuid():
                        return False
                relative = relative_root.as_posix()
                if relative == ".":
                    if directories not in ([], [".gorden-incremental"]) or files:
                        return False
                elif relative == ".gorden-incremental":
                    if directories not in ([], ["native"]) or files:
                        return False
                elif relative == ".gorden-incremental/native":
                    if directories not in ([], ["wps"]) or files:
                        return False
                elif relative == ".gorden-incremental/native/wps":
                    if any(name != "sessions" for name in directories):
                        return False
                    if any(name != "framing-evidence.v1.json" for name in files):
                        return False
                    for name in files:
                        info = os.lstat(root_path / name)
                        if not stat.S_ISREG(info.st_mode) or info.st_size > 128 * 1024:
                            return False
                elif relative == ".gorden-incremental/native/wps/sessions":
                    if files:
                        return False
                    if any(
                        re.fullmatch(r"phase0-\d{8}T\d{6}-[0-9a-f]{32}", name) is None
                        for name in directories
                    ):
                        return False
                elif relative_root.parent.as_posix() == ".gorden-incremental/native/wps/sessions":
                    if directories or files:
                        return False
                else:
                    return False
        except (OSError, ValueError):
            return False
        return True

    def _phase0_lock_path(self) -> Path:
        return self.run_root / ".gorden-phase0.lock"

    def _acquire_phase0_lock(self) -> tuple[int, Path]:
        if not self._phase0_fixture_safe():
            raise WPSSecurityError("Phase 0 fixture root is not safe for locking")
        path = self._phase0_lock_path()
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(path, flags, 0o600)
        except FileExistsError as exc:
            raise WPSSecurityError(
                "Phase 0 lock already exists; concurrent or interrupted probe is blocked"
            ) from exc
        try:
            os.fchmod(descriptor, 0o600)
            info = os.fstat(descriptor)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) != 0o600
            ):
                raise WPSSecurityError("Phase 0 lock is not a safe owner-controlled file")
            payload = _json_bytes({"pid": os.getpid(), "created_at": _utc_now()}) + b"\n"
            view = memoryview(payload)
            while view:
                written = os.write(descriptor, view)
                if written <= 0:
                    raise WPSSecurityError("Phase 0 lock write made no progress")
                view = view[written:]
            os.fsync(descriptor)
            return descriptor, path
        except Exception:
            os.close(descriptor)
            try:
                path.unlink()
            except OSError:
                pass
            raise

    @staticmethod
    def _release_phase0_lock(descriptor: int, path: Path) -> None:
        try:
            opened = os.fstat(descriptor)
            current = os.lstat(path)
            if (
                stat.S_ISREG(current.st_mode)
                and current.st_uid == os.getuid()
                and current.st_dev == opened.st_dev
                and current.st_ino == opened.st_ino
            ):
                path.unlink()
        except OSError:
            pass
        finally:
            os.close(descriptor)

    @staticmethod
    def _assert_static_identity_unchanged(
        before: Mapping[str, Any],
        after: Mapping[str, Any],
        *,
        require_runtime_closure: bool = False,
    ) -> None:
        if (
            before.get("trusted_static_identity") is not True
            or after.get("trusted_static_identity") is not True
            or before.get("backend_id") != BACKEND_ID
            or after.get("backend_id") != BACKEND_ID
            or before.get("capability_fingerprint") != after.get("capability_fingerprint")
            or before.get("adapter_source_sha256") != after.get("adapter_source_sha256")
        ):
            raise WPSProtocolError("WPS static capability identity changed during host execution")
        if require_runtime_closure:
            runtime_keys = (
                "backend_id",
                "version",
                "status",
                "runtime_ready",
                "framing_verified",
                "fixture_run_gate_passed",
                "functional_capabilities_verified",
                "functional_evidence_sha256",
                "functional_evidence_schema_version",
                "functional_evidence_suite_id",
            )
            if any(before.get(key) != after.get(key) for key in runtime_keys):
                raise WPSProtocolError(
                    "WPS runtime or functional evidence changed during host execution"
                )
            if (
                before.get("status") != "passed"
                or before.get("runtime_ready") is not True
                or before.get("framing_verified") is not True
                or before.get("fixture_run_gate_passed") is not True
                or before.get("functional_capabilities_verified") is not True
                or not isinstance(before.get("functional_evidence_sha256"), str)
                or not _SHA256_RE.fullmatch(before["functional_evidence_sha256"])
                or before.get("functional_evidence_schema_version") != FUNCTIONAL_EVIDENCE_SCHEMA
                or before.get("functional_evidence_suite_id") != FUNCTIONAL_EVIDENCE_SUITE_ID
            ):
                raise WPSProtocolError("WPS runtime closure baseline is not fully authorized")

    def _execute_template(
        self,
        template_id: str,
        typed_input: Mapping[str, Any],
        *,
        session: Path,
        timeout_seconds: float,
        expected_identity: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        template = self._template_bytes(template_id).decode("utf-8")
        wrapper = _build_fixed_wrapper(template, typed_input)
        if len(wrapper.encode("utf-8")) > MAX_PATCH_BYTES + 256 * 1024:
            raise WPSSecurityError("fixed WPS wrapper exceeds the safety limit")
        if expected_identity is not None:
            immediate = (
                self._assert_runtime_ready()
                if expected_identity.get("runtime_ready") is True
                else self.doctor()
            )
            self._assert_static_identity_unchanged(
                expected_identity,
                immediate,
                require_runtime_closure=expected_identity.get("runtime_ready") is True,
            )
            if immediate.get("runtime_observation", {}).get("wps_gui_running") is not False:
                raise WPSProtocolError(
                    "WPS GUI started immediately before host execution; automation is blocked"
                )
        try:
            result = self._kexecutor_runner(
                self._launcher_argv(),
                script=wrapper,
                cwd=session,
                timeout_seconds=timeout_seconds,
                output_limit_bytes=self.output_limit_bytes,
                template_id=template_id,
                typed_input=typed_input,
            )
        except OSError as exc:
            raise WPSProtocolError(
                f"WPS launcher could not start the inherited WPSCLI chain: {exc}"
            ) from exc
        if result.exit_code != 0:
            raise WPSProtocolError(
                f"WPS wppheadlessjscli exited with {result.exit_code}: "
                f"{result.stderr[:4096]}"
            )
        if result.stderr:
            raise WPSProtocolError("WPS wppheadlessjscli returned stderr on a zero exit")
        raw_result = result.stdout
        if not raw_result or raw_result != raw_result.strip() or "\n" in raw_result or "\r" in raw_result:
            raise WPSProtocolError("WPS fixed wrapper did not return one compact JSON string")
        response = _strict_json_loads(raw_result, context="WPS fixed wrapper result")
        if not isinstance(response, Mapping):
            raise WPSProtocolError("WPS fixed wrapper result must be an object")
        return dict(response)

    def probe_protocol(
        self,
        *,
        allow_execute: bool = False,
        safe_window: bool = False,
        timeout_seconds: float = 5.0,
    ) -> dict[str, Any]:
        """Probe the unknown stdio framing only with explicit fixture consent.

        Both flags are required, static identity must pass, and the WPS GUI must
        be confirmed closed.  Omitting any condition performs no WPSCLI launch.
        """

        doctor = self.doctor()
        blockers: list[str] = []
        if not allow_execute:
            blockers.append("allow_execute is false")
        if not safe_window:
            blockers.append("safe_window is false; use a disposable fixture only")
        if not self._phase0_fixture_safe():
            blockers.append(
                "Phase 0 requires an empty run root named .gorden-wps-phase0-fixture"
            )
        if not doctor["trusted_static_identity"]:
            blockers.extend(doctor["blockers"])
        if not doctor.get("network_isolation_verified"):
            blockers.append(NETWORK_ISOLATION_BLOCKER)
        gui_running = doctor.get("runtime_observation", {}).get("wps_gui_running")
        if gui_running is not False:
            blockers.append("WPS GUI is running or its state is unknown")
        if blockers:
            return {
                "schema_version": "wps_protocol_probe.v1",
                "host": "wps",
                "backend_id": BACKEND_ID,
                "attempted": False,
                "verified": False,
                "framing_verified": bool(doctor.get("framing_verified")),
                "functional_capabilities_verified": False,
                "functional_evidence_sha256": None,
                "functional_evidence_schema_version": None,
                "functional_evidence_suite_id": None,
                "runtime_ready": False,
                "protocol": PROTOCOL_ID,
                "capability_fingerprint": doctor["capability_fingerprint"],
                "framing_evidence_path": str(self._framing_evidence_path()),
                "blockers": list(dict.fromkeys(blockers)),
            }

        try:
            lock_descriptor, lock_path = self._acquire_phase0_lock()
        except (OSError, WPSAdapterError) as exc:
            return {
                "schema_version": "wps_protocol_probe.v1",
                "host": "wps",
                "backend_id": BACKEND_ID,
                "attempted": False,
                "verified": False,
                "framing_verified": bool(doctor.get("framing_verified")),
                "functional_capabilities_verified": False,
                "functional_evidence_sha256": None,
                "functional_evidence_schema_version": None,
                "functional_evidence_suite_id": None,
                "runtime_ready": False,
                "protocol": PROTOCOL_ID,
                "capability_fingerprint": doctor["capability_fingerprint"],
                "framing_evidence_path": str(self._framing_evidence_path()),
                "blockers": [str(exc)],
            }
        try:
            return self._probe_protocol_locked(doctor, timeout_seconds=timeout_seconds)
        finally:
            self._release_phase0_lock(lock_descriptor, lock_path)

    def _probe_protocol_locked(
        self,
        doctor: Mapping[str, Any],
        *,
        timeout_seconds: float,
    ) -> dict[str, Any]:
        session = self._new_session("phase0")
        nonce = uuid.uuid4().hex
        try:
            immediately_before = self.doctor()
            self._assert_static_identity_unchanged(doctor, immediately_before)
            if immediately_before.get("runtime_observation", {}).get("wps_gui_running") is not False:
                raise WPSProtocolError(
                    "WPS GUI started before Phase 0 host execution; framing was not counted"
                )
            result = self._execute_template(
                "phase0_probe.v1",
                {"schema_version": "wps_phase0_input.v1", "probe_nonce": nonce},
                session=session,
                timeout_seconds=timeout_seconds,
                expected_identity=doctor,
            )
            after_doctor = self.doctor()
            self._assert_static_identity_unchanged(doctor, after_doctor)
            if after_doctor.get("runtime_observation", {}).get("wps_gui_running") is not False:
                raise WPSProtocolError(
                    "WPS GUI started during Phase 0 host execution; framing was not counted"
                )
        except (OSError, WPSAdapterError) as exc:
            self._persist_framing_failure(
                capability_fingerprint=doctor["capability_fingerprint"],
                blocker=str(exc),
            )
            return {
                "schema_version": "wps_protocol_probe.v1",
                "host": "wps",
                "backend_id": BACKEND_ID,
                "attempted": True,
                "verified": False,
                "framing_verified": False,
                "functional_capabilities_verified": False,
                "functional_evidence_sha256": None,
                "functional_evidence_schema_version": None,
                "functional_evidence_suite_id": None,
                "runtime_ready": False,
                "protocol": PROTOCOL_ID,
                "capability_fingerprint": doctor["capability_fingerprint"],
                "framing_evidence_path": str(self._framing_evidence_path()),
                "blockers": [str(exc)],
            }
        framing_verified = (
            set(result) == {"schema_version", "probe_nonce", "host"}
            and result.get("schema_version") == "wps_phase0_result.v1"
            and result.get("probe_nonce") == nonce
            and result.get("host") == "wpp"
        )
        evidence: dict[str, Any] | None = None
        if framing_verified:
            try:
                before_persist = self.doctor()
                self._assert_static_identity_unchanged(doctor, before_persist)
                if before_persist.get("runtime_observation", {}).get("wps_gui_running") is not False:
                    raise WPSProtocolError(
                        "WPS GUI is running before Phase 0 evidence publication; framing was not counted"
                    )
                evidence = self._persist_framing_success(
                    capability_fingerprint=doctor["capability_fingerprint"],
                    nonce=nonce,
                )
                blockers = [
                    "Phase 0 proved framing only; functional capabilities remain blocked",
                    f"WPS fixture framing run gate is {evidence['consecutive_successes']}/{MIN_FIXTURE_RUNS_FOR_RUNTIME}",
                ]
            except (OSError, WPSAdapterError) as exc:
                framing_verified = False
                self._persist_framing_failure(
                    capability_fingerprint=doctor["capability_fingerprint"],
                    blocker=str(exc),
                )
                blockers = [str(exc)]
        else:
            blocker = "Phase 0 response did not prove request/response framing and correlation"
            self._persist_framing_failure(
                capability_fingerprint=doctor["capability_fingerprint"],
                blocker=blocker,
            )
            blockers = [blocker]
        return {
            "schema_version": "wps_protocol_probe.v1",
            "host": "wps",
            "backend_id": BACKEND_ID,
            "attempted": True,
            "verified": framing_verified,
            "framing_verified": framing_verified,
            "functional_capabilities_verified": False,
            "functional_evidence_sha256": None,
            "functional_evidence_schema_version": None,
            "functional_evidence_suite_id": None,
            "runtime_ready": False,
            "protocol": PROTOCOL_ID,
            "capability_fingerprint": doctor["capability_fingerprint"],
            "fixture_run_count": evidence.get("consecutive_successes", 0) if evidence else 0,
            "minimum_fixture_runs": MIN_FIXTURE_RUNS_FOR_RUNTIME,
            "framing_evidence_path": str(self._framing_evidence_path()),
            "proves": ["request_response_framing", "correlation_echo"] if framing_verified else [],
            "does_not_prove": [
                "implicit_save_behavior",
                "snapshot",
                "preview",
                "apply_patch",
                "gui_equivalence",
            ],
            "blockers": blockers,
        }

    def _operation(
        self,
        template_id: str,
        source_pptx: str | os.PathLike[str],
        typed_input: Mapping[str, Any],
        *,
        purpose: str,
        timeout_seconds: float | None,
    ) -> tuple[dict[str, Any], Path, SourceFingerprint, dict[str, Any]]:
        doctor = self._assert_runtime_ready()
        runtime_binding = self._runtime_evidence_binding(doctor)
        source, staged, before = self._prepare_source(source_pptx, purpose)
        session = staged.parent
        payload = dict(typed_input)
        payload.update(
            {
                "presentation_path": str(staged),
                "candidate_sha256": before.sha256,
                "host_version": doctor.get("version"),
                "capability_fingerprint": doctor["capability_fingerprint"],
                **runtime_binding,
            }
        )
        try:
            result = self._execute_template(
                template_id,
                payload,
                session=session,
                timeout_seconds=timeout_seconds or DEFAULT_TIMEOUT_SECONDS,
                expected_identity=doctor,
            )
        finally:
            self._verify_source_unchanged(source, before)
            after_doctor = self._assert_runtime_ready()
            self._assert_static_identity_unchanged(
                doctor,
                after_doctor,
                require_runtime_closure=True,
            )
        bound_sha = result.get("pptx_sha256") or result.get("candidate_sha256")
        if bound_sha != before.sha256:
            raise WPSProtocolError("WPS result is not bound to the candidate SHA-256")
        return self._bind_result_runtime(result, doctor), session, before, doctor

    @staticmethod
    def _normalize_pages(pages: Sequence[int] | None) -> list[int] | None:
        if pages is None:
            return None
        normalized = sorted(set(pages))
        if not normalized or any(isinstance(page, bool) or not isinstance(page, int) or page < 1 for page in normalized):
            raise WPSSecurityError("pages must contain positive integers")
        return normalized

    def snapshot(
        self,
        source_pptx: str | os.PathLike[str],
        *,
        pages: Sequence[int] | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        result, session, fingerprint, doctor = self._operation(
            "snapshot.v1",
            source_pptx,
            {"schema_version": "wps_snapshot_input.v1", "pages": self._normalize_pages(pages)},
            purpose="snapshot",
            timeout_seconds=timeout_seconds,
        )
        if result.get("schema_version") != "native_snapshot.v1":
            raise WPSProtocolError("snapshot returned an unsupported schema")
        if result.get("host") != "wps" or result.get("pptx_sha256") != fingerprint.sha256:
            raise WPSProtocolError("snapshot host or PPTX SHA-256 binding is invalid")
        slides = result.get("slides")
        if not isinstance(slides, list):
            raise WPSProtocolError("snapshot slides must be an array")
        for slide in slides:
            if not isinstance(slide, Mapping):
                raise WPSProtocolError("snapshot slide must be an object")
            page = slide.get("page")
            width = slide.get("width_emu")
            height = slide.get("height_emu")
            shapes = slide.get("shapes")
            if (
                isinstance(page, bool)
                or not isinstance(page, int)
                or page < 1
                or isinstance(width, bool)
                or not isinstance(width, int)
                or width < 1
                or isinstance(height, bool)
                or not isinstance(height, int)
                or height < 1
                or not isinstance(shapes, list)
            ):
                raise WPSProtocolError("snapshot slide lacks valid page, EMU dimensions, or shapes")
        runtime_binding = self._runtime_evidence_binding(doctor)
        self._assert_result_runtime_binding(result, doctor)
        normalized_snapshot = dict(result)
        normalized_snapshot.update(
            {
                "host": "wps",
                "pptx_sha256": fingerprint.sha256,
                "host_version": doctor.get("version"),
                "capability_fingerprint": doctor.get("capability_fingerprint"),
                **runtime_binding,
            }
        )
        return {
            "schema_version": "wps_adapter_result.v1",
            "host": "wps",
            "operation": "snapshot",
            "status": result.get("status", "blocked"),
            "candidate_sha256": fingerprint.sha256,
            "pptx_sha256": fingerprint.sha256,
            "host_version": doctor.get("version"),
            "capability_fingerprint": doctor.get("capability_fingerprint"),
            **runtime_binding,
            "session_dir": str(session),
            "snapshot": normalized_snapshot,
            "blockers": list(result.get("blockers") or []),
        }

    def preview(
        self,
        source_pptx: str | os.PathLike[str],
        *,
        pages: Sequence[int] | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        result, session, fingerprint, doctor = self._operation(
            "preview.v1",
            source_pptx,
            {"schema_version": "wps_preview_input.v1", "pages": self._normalize_pages(pages)},
            purpose="preview",
            timeout_seconds=timeout_seconds,
        )
        if result.get("schema_version") != "wps_preview_result.v1":
            raise WPSProtocolError("preview returned an unsupported schema")
        relative = result.get("preview_path")
        preview_path: Path | None = None
        if isinstance(relative, str):
            candidate = session / relative
            if candidate.is_symlink():
                raise WPSSecurityError("preview artifact must not be a symlink")
            candidate = candidate.resolve()
            if (
                not _within(candidate, session)
                or candidate.is_symlink()
                or not candidate.is_file()
                or candidate.suffix.lower() not in _PREVIEW_SUFFIXES
            ):
                raise WPSSecurityError("preview artifact is missing or escaped its session")
            preview_path = candidate
        preview_sha256 = _sha256_file(preview_path) if preview_path else None
        runtime_binding = self._runtime_evidence_binding(doctor)
        self._assert_result_runtime_binding(result, doctor)
        normalized_preview = {
            **dict(result),
            "host": "wps",
            "host_version": doctor.get("version"),
            "capability_fingerprint": doctor.get("capability_fingerprint"),
            **runtime_binding,
        }
        return {
            "schema_version": "wps_adapter_result.v1",
            "host": "wps",
            "operation": "preview",
            "status": result.get("status", "blocked"),
            "candidate_sha256": fingerprint.sha256,
            "pptx_sha256": fingerprint.sha256,
            "host_version": doctor.get("version"),
            "capability_fingerprint": doctor.get("capability_fingerprint"),
            **runtime_binding,
            "session_dir": str(session),
            "preview": normalized_preview,
            "preview_path": str(preview_path) if preview_path else None,
            "preview_sha256": preview_sha256,
            "blockers": list(result.get("blockers") or []),
        }

    def _stage_patch_assets(self, patch: dict[str, Any], session: Path) -> None:
        assets_dir = session / "assets"
        for index, operation in enumerate(patch["operations"]):
            if operation["op"] != "add_picture":
                continue
            raw_path = operation.get("asset_path")
            if not isinstance(raw_path, str):
                raise WPSSecurityError(f"operation {index} asset_path must be a string")
            asset = Path(raw_path).expanduser()
            if asset.is_symlink():
                raise WPSSecurityError("picture asset must not be a symlink")
            asset = asset.resolve(strict=True)
            if not _within(asset, self.run_root):
                raise WPSSecurityError("picture asset must be inside RUN_ROOT")
            if not asset.is_file() or asset.suffix.lower() not in _IMAGE_SUFFIXES:
                raise WPSSecurityError("picture asset type is not allowed")
            assets_dir.mkdir(mode=0o700, exist_ok=True)
            destination = assets_dir / f"{index:04d}{asset.suffix.lower()}"
            _copy_regular_nofollow(asset, destination, max_bytes=100 * 1024 * 1024)
            operation["asset_path"] = str(destination)

    def apply_patch(
        self,
        source_pptx: str | os.PathLike[str],
        patch: Mapping[str, Any],
        *,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        self._assert_runtime_ready()
        source = self._validated_source(source_pptx)
        source_fingerprint = _source_fingerprint(source)
        normalized_patch = validate_patch(patch, source_fingerprint.sha256)
        doctor = self._assert_runtime_ready()
        runtime_binding = self._runtime_evidence_binding(doctor)
        source, staged, before = self._prepare_source(source, "apply")
        session = staged.parent
        self._stage_patch_assets(normalized_patch, session)
        payload = {
            "schema_version": "wps_apply_patch_input.v1",
            "presentation_path": str(staged),
            "output_path": str(session / "output.pptx"),
            "candidate_sha256": before.sha256,
            "capability_fingerprint": doctor["capability_fingerprint"],
            **runtime_binding,
            "patch": normalized_patch,
        }
        try:
            result = self._execute_template(
                "apply_patch.v1",
                payload,
                session=session,
                timeout_seconds=timeout_seconds or DEFAULT_TIMEOUT_SECONDS,
                expected_identity=doctor,
            )
        finally:
            self._verify_source_unchanged(source, before)
            after_doctor = self._assert_runtime_ready()
            self._assert_static_identity_unchanged(
                doctor,
                after_doctor,
                require_runtime_closure=True,
            )
        if result.get("schema_version") != "wps_apply_patch_result.v1":
            raise WPSProtocolError("apply_patch returned an unsupported schema")
        if result.get("candidate_sha256") != before.sha256:
            raise WPSProtocolError("apply_patch result is not bound to the source SHA-256")
        result = self._bind_result_runtime(result, doctor)
        raw_output = result.get("output_path")
        if not isinstance(raw_output, str):
            raise WPSProtocolError("apply_patch did not return an output path")
        output = Path(raw_output)
        if not output.is_absolute():
            output = session / output
        if output.is_symlink():
            raise WPSSecurityError("apply_patch output must not be a symlink")
        output = output.resolve()
        if (
            not _within(output, session)
            or output.is_symlink()
            or not output.is_file()
            or output.suffix.lower() != ".pptx"
        ):
            raise WPSSecurityError("apply_patch output is missing or escaped its session")
        output_fingerprint = _source_fingerprint(output)
        return {
            "schema_version": "wps_adapter_result.v1",
            "host": "wps",
            "operation": "apply_patch",
            "status": result.get("status", "blocked"),
            "candidate_sha256": before.sha256,
            "pptx_sha256": output_fingerprint.sha256,
            "output_sha256": output_fingerprint.sha256,
            "host_version": doctor.get("version"),
            "capability_fingerprint": doctor.get("capability_fingerprint"),
            **runtime_binding,
            "output_path": str(output),
            "session_dir": str(session),
            "applied_operations": result.get("applied_operations", 0),
            "blockers": list(result.get("blockers") or []),
        }

    def validate(
        self,
        source_pptx: str | os.PathLike[str],
        *,
        pages: Sequence[int] | None = None,
        b9_evidence: Mapping[str, Any] | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        """Aggregate native inspection, render evidence, and external WPS B9."""

        try:
            snapshot = self.snapshot(source_pptx, pages=pages, timeout_seconds=timeout_seconds)
            evidence_hash = (
                b9_evidence.get("candidate_sha256") or b9_evidence.get("pptx_sha256")
                if isinstance(b9_evidence, Mapping) else None
            )
            can_reuse_preview = (
                isinstance(b9_evidence, Mapping)
                and b9_evidence.get("host") == "wps"
                and b9_evidence.get("status") == "passed"
                and evidence_hash == snapshot.get("candidate_sha256")
                and isinstance(b9_evidence.get("preview_path"), str)
                and isinstance(b9_evidence.get("preview_sha256"), str)
            )
            if can_reuse_preview:
                preview_value = b9_evidence.get("preview_path")
                preview_sha = b9_evidence.get("preview_sha256")
                assert isinstance(preview_value, str) and isinstance(preview_sha, str)
                preview_raw = Path(preview_value).expanduser()
                if preview_raw.is_symlink():
                    raise WPSSecurityError("B9 preview must not be a symlink")
                preview_path = preview_raw.resolve(strict=True)
                native_root = (self.run_root / ".gorden-incremental" / "native" / "wps").resolve(strict=True)
                if (
                    not _within(preview_path, native_root)
                    or not preview_path.is_file()
                    or preview_path.suffix.lower() not in _PREVIEW_SUFFIXES
                    or _sha256_file(preview_path) != preview_sha
                ):
                    raise WPSSecurityError("B9 preview is not the intact controller-recorded WPS preview")
                preview = {
                    "status": "passed",
                    "candidate_sha256": snapshot["candidate_sha256"],
                    "preview_path": str(preview_path),
                    "preview_sha256": preview_sha,
                    "blockers": [],
                    **self._runtime_evidence_binding(snapshot),
                }
            else:
                preview = self.preview(source_pptx, pages=pages, timeout_seconds=timeout_seconds)
            self._assert_result_runtime_binding(snapshot, snapshot)
            self._assert_result_runtime_binding(preview, snapshot)
            runtime_binding = self._runtime_evidence_binding(snapshot)
        except (OSError, WPSAdapterError) as exc:
            sha256: str | None = None
            try:
                sha256 = _source_fingerprint(self._validated_source(source_pptx)).sha256
            except (OSError, WPSAdapterError):
                pass
            return {
                "schema_version": "native_validation.v1",
                "host": "wps",
                "backend_id": BACKEND_ID,
                "status": "blocked",
                "runtime_ready": False,
                "framing_verified": False,
                "fixture_run_gate_passed": False,
                "functional_capabilities_verified": False,
                "functional_evidence_sha256": None,
                "functional_evidence_schema_version": None,
                "functional_evidence_suite_id": None,
                "candidate_sha256": sha256,
                "pptx_sha256": sha256,
                "snapshot": None,
                "preview_path": None,
                "preview_sha256": None,
                "b9_evidence": None,
                "blockers": [str(exc)],
            }

        blockers = list(snapshot.get("blockers") or []) + list(preview.get("blockers") or [])
        native = snapshot["snapshot"]
        critical_unsupported = (
            native.get("critical_unsupported")
            or native.get("unsupported_fields")
            or []
        )
        if critical_unsupported:
            blockers.append("critical native properties are unsupported")
        hashes_match = snapshot["candidate_sha256"] == preview["candidate_sha256"]
        if not hashes_match:
            blockers.append("snapshot and preview candidate hashes differ")

        normalized_b9: dict[str, Any] | None = None
        if not isinstance(b9_evidence, Mapping):
            blockers.append("host-specific WPS B9 evidence is required")
        else:
            normalized_b9 = dict(b9_evidence)
            evidence_sha = normalized_b9.get("candidate_sha256") or normalized_b9.get("pptx_sha256")
            if normalized_b9.get("host") != "wps":
                blockers.append("B9 evidence host must be wps")
            if normalized_b9.get("status") != "passed":
                blockers.append("B9 evidence status must be passed")
            if evidence_sha != snapshot["candidate_sha256"]:
                blockers.append("B9 evidence is not bound to the candidate SHA-256")
            if (
                normalized_b9.get("candidate_sha256")
                and normalized_b9.get("pptx_sha256")
                and normalized_b9.get("candidate_sha256") != normalized_b9.get("pptx_sha256")
            ):
                blockers.append("B9 evidence contains conflicting candidate hashes")
            claimed_preview_sha = normalized_b9.get("preview_sha256")
            if claimed_preview_sha is not None and claimed_preview_sha != preview.get("preview_sha256"):
                blockers.append("B9 evidence preview SHA-256 does not match the WPS preview")
        passed = (
            snapshot.get("status") == "passed"
            and preview.get("status") == "passed"
            and normalized_b9 is not None
            and normalized_b9.get("host") == "wps"
            and normalized_b9.get("status") == "passed"
            and bool(preview.get("preview_path"))
            and bool(preview.get("preview_sha256"))
            and not critical_unsupported
            and hashes_match
            and not blockers
        )
        return {
            "schema_version": "native_validation.v1",
            "host": "wps",
            "status": "passed" if passed else "blocked",
            "candidate_sha256": snapshot["candidate_sha256"],
            "pptx_sha256": snapshot["candidate_sha256"],
            "host_version": snapshot.get("host_version"),
            "capability_fingerprint": snapshot.get("capability_fingerprint"),
            **runtime_binding,
            "snapshot": native,
            "preview_path": preview.get("preview_path"),
            "preview_sha256": preview.get("preview_sha256"),
            "b9_evidence": normalized_b9,
            "blockers": list(dict.fromkeys(blockers)),
        }


def doctor_wps(
    run_root: str | os.PathLike[str] | None = None,
    *,
    app_bundle: str | os.PathLike[str] = DEFAULT_WPS_APP,
) -> dict[str, Any]:
    """Convenience entry point used by the controller's doctor command."""

    return WPSAdapter(run_root or Path.cwd(), app_bundle=app_bundle).doctor()


__all__ = [
    "BACKEND_ID",
    "DEFAULT_WPS_APP",
    "PROTOCOL_ID",
    "RunResult",
    "WPSAdapter",
    "WPSAdapterError",
    "WPSProtocolError",
    "WPSProtocolNotVerifiedError",
    "WPSSecurityError",
    "WPSSourceMutationError",
    "doctor_wps",
    "validate_patch",
]
