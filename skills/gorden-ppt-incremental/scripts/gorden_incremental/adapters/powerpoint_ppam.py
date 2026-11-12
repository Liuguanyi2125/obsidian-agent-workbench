"""Strict, evidence-only PowerPoint PPAM release controller.

This module deliberately separates four boundaries:

* fixture and compile-request preparation (no AppleEvents);
* admission of a manually compiled PPAM by exact path and hash;
* temporary registration plus the five fixed macro operations;
* exact disable/quarantine rollback.

It never changes PowerPoint's automation-security preference and it never
turns an unsigned or merely signature-present artifact into production
authority.  The production adapter continues to return ``requires_vba`` until
a separately reviewed, hash-bound functional manifest is approved.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import plistlib
import pwd
import re
import selectors
import shutil
import stat
import subprocess
import time
from typing import Any, Callable, Mapping, Sequence
import urllib.error
import urllib.request
import uuid
import zipfile

from . import powerpoint


SCHEMA_VERSION = "powerpoint-ppam-controller.v1"
COMPILE_REQUEST_SCHEMA = "powerpoint-ppam-compile-request.v1"
ARTIFACT_RECEIPT_SCHEMA = "powerpoint-ppam-artifact-receipt.v1"
INSTALL_RECEIPT_SCHEMA = "powerpoint-ppam-install-receipt.v1"
SUITE_MANIFEST_SCHEMA = "powerpoint-ppam-five-operation-suite.v1"
ROLLBACK_RECEIPT_SCHEMA = "powerpoint-ppam-rollback-receipt.v1"
PHASE0_FINAL_EVIDENCE_SCHEMA = "powerpoint-phase0-final-evidence.v1"
PHASE0_RESULT_RUN_SCHEMA = "powerpoint-phase0-result-run.v1"
MAX_PHASE0_RESULT_BYTES = 512 * 1024

PPAM_BACKEND_ID = "gorden.powerpoint.applescript-ppam.v1"
PPAM_FILE_NAME = "GordenIncrementalSafeAdapter.ppam"
VBA_SOURCE_FILE_NAME = "GordenIncrementalSafeAdapter.bas"
VBA_SOURCE_SHA256 = "3aecc037c27e9845a1fa94f8f310703d9e59937f6618adcbefcb9c84025ad9f0"
VBA_AUDIT_AUTHORITY_MANIFEST_SHA256 = "9e3f1ba69463dbd87bcc4aa0fa6bede7b22b90b499b498611f0abbb64a1afe2c"
VBA_AUDIT_WHEEL_LOCK_SHA256 = "c9cdf1ded428c241becef15c82b559bacdc83c57a3d10e5383a2b3aa2c06506f"
VBA_AUDIT_RUNTIME_LAYOUT = "gorden-ppam-vba-audit-runtime-v1"
VBA_AUDIT_RUNTIME_RELATIVE = Path("Library/Caches/GordenPPTIncremental") / VBA_AUDIT_RUNTIME_LAYOUT
VBA_AUDIT_SEED_PYTHON_RELATIVE = Path(".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12")
VBA_AUDIT_CACHE_MAX_WHEEL_BYTES = 16 * 1024 * 1024
MAX_PPAM_BYTES = 32 * 1024 * 1024
MAX_PPAM_ZIP_ENTRIES = 4096
MAX_PPAM_UNCOMPRESSED_BYTES = 128 * 1024 * 1024

PPAM_ADDINS_RELATIVE = Path(
    "Library/Group Containers/UBF8T346G9.Office/"
    "User Content.localized/Add-Ins.localized"
)
PPAM_QUARANTINE_RELATIVE = powerpoint.CONTAINER_RELATIVE / "ppam-quarantine"

PHASE0_PRIMARY_FIXTURE = "phase0-powerpoint-fixture.pptx"
PHASE0_GROUP_FIXTURE = "phase0-powerpoint-group-fixture.pptx"
PHASE0_PICTURE_FIXTURE = "phase0-powerpoint-picture-fixture.pptx"
PPAM_BASE_FIXTURE = "ppam-suite-base-fixture.pptx"
PPAM_GROUP_FIXTURE = "ppam-suite-group-fixture.pptx"
PPAM_PICTURE_ASSET = "ppam-suite-asset.png"

REQUIRED_ENTRYPOINTS = (
    "GordenAddTextBox",
    "GordenAddShape",
    "GordenAddPicture",
    "GordenGroupShapes",
    "GordenUngroup",
)
SUITE_OPERATIONS = (
    "add_textbox",
    "add_shape",
    "add_picture",
    "group",
    "ungroup",
)
MACRO_SECURITY_KEYS = (
    "VisualBasicMacroExecutionState",
    "VBAObjectModelIsTrusted",
    "AllowVisualBasicToBindToSystem",
    "DisableVisualBasicExternalDylibs",
    "DisableVisualBasicToBindToPopen",
    "DisableVisualBasicMacScript",
    "VisualBasicEntirelyDisabled",
)

COMPILE_REQUEST_KEYS = frozenset(
    {
        "schema_version",
        "created_at",
        "scope",
        "session_dir",
        "compiler_presentation_path",
        "source_path",
        "source_sha256",
        "compiled_ppam_path",
        "exported_bas_path",
        "host_identity",
        "signing_blocked",
        "macro_security_change_permitted",
        "macro_security_observation_scope",
        "trust_center_verified",
        "macro_security_preferences_before",
        "macro_security_preferences_after",
        "macro_security_preferences_unchanged",
        "vba_audit_tool_authority",
        "customer_documents_permitted",
        "production_unlock_permitted",
        "request_sha256",
    }
)
ARTIFACT_RECEIPT_KEYS = frozenset(
    {
        "schema_version",
        "captured_at",
        "scope",
        "request_sha256",
        "session_dir",
        "artifact_path",
        "artifact",
        "exported_bas_path",
        "exported_bas_sha256",
        "reviewed_source_sha256",
        "entrypoints",
        "host_identity",
        "olevba_evidence",
        "signing_status",
        "signature_verified",
        "production_unlock_permitted",
        "runtime_ready",
        "functional_capabilities_verified",
        "receipt_sha256",
    }
)
INSTALL_RECEIPT_KEYS = frozenset(
    {
        "schema_version",
        "installed_at",
        "scope",
        "action_id",
        "artifact_receipt_path",
        "artifact_receipt_sha256",
        "artifact_sha256",
        "installed_path",
        "installed_identity",
        "host_identity",
        "automation_security_before",
        "automation_security_after",
        "automation_security_unchanged",
        "macro_security_observation_scope",
        "trust_center_verified",
        "macro_security_preferences_before",
        "macro_security_preferences_after",
        "macro_security_preferences_unchanged",
        "addins_parent_identity_before",
        "addins_parent_identity_after",
        "addins_listing_sha256_before",
        "addins_listing_sha256_after",
        "loaded",
        "auto_load",
        "registered",
        "registration_mode",
        "signing_status",
        "signature_verified",
        "production_unlock_permitted",
        "runtime_ready",
        "functional_capabilities_verified",
        "receipt_sha256",
    }
)

_SOURCE_PATH = (
    Path(__file__).resolve().parents[3]
    / "assets"
    / "powerpoint"
    / VBA_SOURCE_FILE_NAME
)
_VBA_AUDIT_AUTHORITY_PATH = _SOURCE_PATH.parent / "phase0-vba-audit-tool-authority.json"
_VBA_AUDIT_WHEEL_LOCK_PATH = _SOURCE_PATH.parent / "phase0-vba-audit-wheel-lock.json"

VBA_AUDIT_SANDBOX_PROFILE = "(version 1)(allow default)(deny network*)"
VBA_AUDIT_WRAPPER = r'''
import contextlib, hashlib, io, json, sys
package_root, target = sys.argv[1], sys.argv[2]
sys.path.insert(0, package_root)
from oletools.olevba import VBA_Parser
stdout_capture = io.StringIO()
stderr_capture = io.StringIO()
parser = None
try:
    with contextlib.redirect_stdout(stdout_capture), contextlib.redirect_stderr(stderr_capture):
        parser = VBA_Parser(target)
        macros = []
        for container, stream_path, vba_filename, vba_code in parser.extract_macros():
            if isinstance(vba_code, bytes):
                vba_code = vba_code.decode("utf-8", errors="strict")
            macros.append({
                "container": container,
                "stream_path": stream_path,
                "vba_filename": vba_filename,
                "code": vba_code,
            })
        stomping = bool(parser.detect_vba_stomping())
        pcode = parser.pcodedmp_output or ""
    diagnostics = (stdout_capture.getvalue() + "\n" + stderr_capture.getvalue()).encode("utf-8")
    print(json.dumps({
        "schema_version": "gorden-vba-audit-wrapper.v1",
        "macros": macros,
        "stomping_detected": stomping,
        "pcode": pcode,
        "diagnostics_sha256": hashlib.sha256(diagnostics).hexdigest(),
        "diagnostics_bytes": len(diagnostics),
    }, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
finally:
    if parser is not None:
        parser.close()
'''.strip()


PPAM_STATE_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:ppam-state-v1
on replaceText(theText, searchString, replacementString)
    set AppleScript's text item delimiters to searchString
    set theItems to every text item of theText
    set AppleScript's text item delimiters to replacementString
    set theText to theItems as text
    set AppleScript's text item delimiters to ""
    return theText
end replaceText

on esc(theValue)
    set s to theValue as text
    set s to my replaceText(s, "\\", "\\\\")
    set s to my replaceText(s, tab, "\\t")
    set s to my replaceText(s, return, "\\r")
    set s to my replaceText(s, linefeed, "\\n")
    return s
end esc

tell application "Microsoft PowerPoint"
    set outputLines to {"STATE" & tab & (Version as text) & tab & (build as text) & tab & (automation security as text)}
    repeat with presentationIndex from 1 to (count of presentations)
        set pFullName to ""
        set pSaved to false
        try
            set pFullName to full name of presentation presentationIndex as text
        end try
        try
            set pSaved to saved of presentation presentationIndex as boolean
        end try
        set end of outputLines to "DOC" & tab & my esc(pFullName) & tab & (pSaved as text)
    end repeat
    repeat with addInIndex from 1 to (count of add ins)
        set targetAddIn to add in addInIndex
        set end of outputLines to "ADDIN" & tab & my esc(full name of targetAddIn as text) & tab & my esc(name of targetAddIn as text) & tab & my esc(path of targetAddIn as text) & tab & (loaded of targetAddIn as text) & tab & (auto load of targetAddIn as text) & tab & (registered of targetAddIn as text)
    end repeat
    set AppleScript's text item delimiters to linefeed
    set outputText to outputLines as text
    set AppleScript's text item delimiters to ""
    return outputText
end tell
'''


PPAM_REGISTER_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:ppam-register-exact-v1
on run argv
    if (count of argv) is not 1 then error "invalid_argument_count" number 17100
    set expectedPath to item 1 of argv as text
    if expectedPath does not end with "/GordenIncrementalSafeAdapter.ppam" then error "invalid_ppam_path" number 17101
    tell application "Microsoft PowerPoint"
        if (count of presentations) is not 0 then error "presentations_open" number 17102
        set hitCount to 0
        repeat with addInIndex from 1 to (count of add ins)
            considering case
                if (full name of add in addInIndex as text) is expectedPath then set hitCount to hitCount + 1
            end considering
        end repeat
        if hitCount is greater than 1 then error "ppam_registration_not_unique" number 17107
        if hitCount is 0 then
            set registeredAddIn to register add in expectedPath
            set registrationResult to "REGISTERED_NEW"
        else
            repeat with addInIndex from 1 to (count of add ins)
                considering case
                    if (full name of add in addInIndex as text) is expectedPath then set registeredAddIn to add in addInIndex
                end considering
            end repeat
            if loaded of registeredAddIn is true or auto load of registeredAddIn is true or registered of registeredAddIn is true then error "existing_ppam_not_disabled" number 17103
            set registrationResult to "LOADED_EXISTING"
        end if
        set auto load of registeredAddIn to false
        set registered of registeredAddIn to true
        set loaded of registeredAddIn to true
        considering case
            if (full name of registeredAddIn as text) is not expectedPath then error "registered_path_mismatch" number 17104
        end considering
        if auto load of registeredAddIn is not false then error "autoload_not_disabled" number 17105
        if registered of registeredAddIn is not true then error "ppam_not_registered" number 17109
        if loaded of registeredAddIn is not true then error "ppam_not_loaded" number 17106
        return registrationResult
    end tell
end run
'''


PPAM_DISABLE_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:ppam-disable-exact-v1
on run argv
    if (count of argv) is not 1 then error "invalid_argument_count" number 17100
    set expectedPath to item 1 of argv as text
    if expectedPath does not end with "/GordenIncrementalSafeAdapter.ppam" then error "invalid_ppam_path" number 17101
    tell application "Microsoft PowerPoint"
        if (count of presentations) is not 0 then error "presentations_open" number 17102
        set hitIndexes to {}
        repeat with addInIndex from 1 to (count of add ins)
            considering case
                if (full name of add in addInIndex as text) is expectedPath then set end of hitIndexes to addInIndex
            end considering
        end repeat
        if (count of hitIndexes) is 0 then return "NOT_REGISTERED"
        if (count of hitIndexes) is not 1 then error "ppam_registration_not_unique" number 17107
        set targetAddIn to add in (item 1 of hitIndexes as integer)
        set auto load of targetAddIn to false
        set loaded of targetAddIn to false
        set registered of targetAddIn to false
        if auto load of targetAddIn is not false then error "autoload_not_disabled" number 17105
        if loaded of targetAddIn is not false then error "ppam_not_disabled" number 17108
        if registered of targetAddIn is not false then error "ppam_not_unregistered" number 17109
        return "DISABLED"
    end tell
end run
'''


PPAM_RUN_OPERATION_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:ppam-five-operation-v1
on isLowerHex32(theValue)
    if (length of theValue) is not 32 then return false
    set allowedCharacters to "0123456789abcdef"
    repeat with characterIndex from 1 to 32
        considering case
            if character characterIndex of theValue is not in allowedCharacters then return false
        end considering
    end repeat
    return true
end isLowerHex32

on findExactPresentationIndex(expectedPath)
    tell application "Microsoft PowerPoint"
        set hitIndexes to {}
        repeat with presentationIndex from 1 to (count of presentations)
            try
                considering case
                    if (full name of presentation presentationIndex as text) is expectedPath then set end of hitIndexes to presentationIndex
                end considering
            end try
        end repeat
        if (count of hitIndexes) is not 1 then error "exact_path_resolution_failed" number 17120
        return item 1 of hitIndexes as integer
    end tell
end findExactPresentationIndex

on run argv
    if (count of argv) < 3 then error "invalid_argument_count" number 17100
    set expectedPath to item 1 of argv as text
    set actionID to item 2 of argv as text
    if not my isLowerHex32(actionID) then error "invalid_action_id" number 17128
    set operationName to item 3 of argv as text
    set targetPresentation to missing value
    tell application "Microsoft PowerPoint"
        if (count of presentations) is not 0 then error "presentations_open" number 17102
        open POSIX file expectedPath
        if (count of presentations) is not 1 then error "presentation_race_detected" number 17129
        set targetPresentationIndex to my findExactPresentationIndex(expectedPath)
        set targetPresentation to presentation targetPresentationIndex
        try
            if (count of presentations) is not 1 then error "presentation_race_detected" number 17129
            if operationName is "add_textbox" then
                if (count of argv) is not 10 then error "invalid_add_textbox_arguments" number 17121
                set macroResult to run VB macro macro name "GordenIncrementalSafeAdapter.ppam!GordenAddTextBox" list of parameters {item 1 of argv, item 4 of argv, item 5 of argv, item 6 of argv, item 7 of argv, item 8 of argv, item 9 of argv, item 10 of argv}
            else if operationName is "add_shape" then
                if (count of argv) is not 10 then error "invalid_add_shape_arguments" number 17122
                set macroResult to run VB macro macro name "GordenIncrementalSafeAdapter.ppam!GordenAddShape" list of parameters {item 1 of argv, item 4 of argv, item 5 of argv, item 6 of argv, item 7 of argv, item 8 of argv, item 9 of argv, item 10 of argv}
            else if operationName is "add_picture" then
                if (count of argv) is not 10 then error "invalid_add_picture_arguments" number 17123
                set macroResult to run VB macro macro name "GordenIncrementalSafeAdapter.ppam!GordenAddPicture" list of parameters {item 1 of argv, item 4 of argv, item 5 of argv, item 6 of argv, item 7 of argv, item 8 of argv, item 9 of argv, item 10 of argv}
            else if operationName is "group" then
                if (count of argv) is not 6 then error "invalid_group_arguments" number 17124
                set macroResult to run VB macro macro name "GordenIncrementalSafeAdapter.ppam!GordenGroupShapes" list of parameters {item 1 of argv, item 4 of argv, item 5 of argv, item 6 of argv}
            else if operationName is "ungroup" then
                if (count of argv) is not 5 then error "invalid_ungroup_arguments" number 17125
                set macroResult to run VB macro macro name "GordenIncrementalSafeAdapter.ppam!GordenUngroup" list of parameters {item 1 of argv, item 4 of argv, item 5 of argv}
            else
                error "operation_not_allowlisted" number 17126
            end if
            -- PowerPoint.sdef declares run VB macro's result as integer even
            -- when the VBA Function returns a String.  Success is therefore
            -- determined only by absence of a host error plus the independent
            -- post-operation native snapshot delta; never by macroResult.
            if (count of presentations) is not 1 then error "presentation_race_detected" number 17129
            considering case
                if (full name of targetPresentation as text) is not expectedPath then error "exact_path_changed" number 17130
            end considering
            save targetPresentation
            close targetPresentation saving yes
            return "OPERATION" & tab & operationName & tab & (macroResult as integer as text)
        on error errText number errNumber
            try
                close targetPresentation saving no
            end try
            error errText number errNumber
        end try
    end tell
end run
'''


class PPAMFailure(RuntimeError):
    def __init__(self, code: str, message: str, **details: Any) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details


def _trusted_os_home() -> Path:
    """Get the current account's OS-record home, never the HOME environment."""
    try:
        record = pwd.getpwuid(os.getuid())
    except KeyError as exc:
        raise PPAMFailure("vba_audit_os_home_unavailable", "Current user has no trusted operating-system home record.") from exc
    home = Path(record.pw_dir)
    if not home.is_absolute() or os.path.normpath(str(home)) != str(home):
        raise PPAMFailure("vba_audit_os_home_invalid", "Current user operating-system home record is unsafe.")
    return home


VBA_AUDIT_SEED_PYTHON = _trusted_os_home() / VBA_AUDIT_SEED_PYTHON_RELATIVE


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256(path: Path) -> str:
    return powerpoint._fingerprint(path).sha256


def _fingerprint_dict(path: Path) -> dict[str, Any]:
    return powerpoint._fingerprint_evidence(powerpoint._fingerprint(path))


def _blocked(exc: PPAMFailure) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "host": "powerpoint",
        "backend_id": PPAM_BACKEND_ID,
        "status": "blocked",
        "blockers": [
            {
                "code": exc.code,
                "message": exc.message,
                **({"details": exc.details} if exc.details else {}),
            }
        ],
        "runtime_ready": False,
        "functional_capabilities_verified": False,
    }


def _regular_file(path: str | os.PathLike[str], *, expected_name: str | None = None) -> Path:
    value = Path(os.path.abspath(os.fspath(Path(path).expanduser())))
    if expected_name is not None and value.name != expected_name:
        raise PPAMFailure("unexpected_file_name", "File name is not allowlisted.", expected=expected_name)
    try:
        info = os.lstat(value)
    except OSError as exc:
        raise PPAMFailure("file_unreadable", "File cannot be inspected.", path=str(value), errno=exc.errno) from exc
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise PPAMFailure("unsafe_file", "File must be a regular non-symlink.", path=str(value))
    return value


def _safe_existing_directory(path: Path, *, require_private_owner: bool = False) -> Path:
    # Do not call realpath before lstat: doing so hides a root or ancestor
    # symlink and can redirect an otherwise trusted lexical path.
    value = Path(os.path.abspath(os.fspath(path.expanduser())))
    current = Path(value.anchor)
    try:
        root_info = os.lstat(current)
    except OSError as exc:
        raise PPAMFailure("directory_unreadable", "Directory root is unavailable.", path=str(current), errno=exc.errno) from exc
    if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
        raise PPAMFailure("unsafe_directory", "Directory root is a symlink or non-directory.", path=str(current))
    for part in value.parts[1:]:
        current = current / part
        try:
            info = os.lstat(current)
        except OSError as exc:
            raise PPAMFailure("directory_unreadable", "Directory component is unavailable.", path=str(current), errno=exc.errno) from exc
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise PPAMFailure("unsafe_directory", "Directory path contains a symlink or non-directory.", path=str(current))
        if require_private_owner and current == value:
            if info.st_uid != os.getuid() or (stat.S_IMODE(info.st_mode) & 0o022):
                raise PPAMFailure(
                    "unsafe_directory_permissions",
                    "Sensitive directory must be owned by the current user and not group/world writable.",
                    path=str(current),
                    uid=info.st_uid,
                    mode=oct(stat.S_IMODE(info.st_mode)),
                )
    return value


def _write_json_exclusive(path: Path, payload: Mapping[str, Any]) -> None:
    encoded = (json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        offset = 0
        while offset < len(encoded):
            offset += os.write(descriptor, encoded[offset:])
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _copy_exclusive(source: Path, destination: Path) -> None:
    expected = powerpoint._fingerprint(source)
    powerpoint._copy_exclusive(source, destination, expected=expected)
    if powerpoint._fingerprint(destination).sha256 != expected.sha256:
        raise PPAMFailure("copy_hash_mismatch", "Exclusive copy failed hash verification.")


def _audit_vba_source(source_path: str | os.PathLike[str] = _SOURCE_PATH) -> dict[str, Any]:
    source = _regular_file(source_path, expected_name=VBA_SOURCE_FILE_NAME)
    digest = _sha256(source)
    if digest != VBA_SOURCE_SHA256:
        raise PPAMFailure(
            "vba_source_hash_mismatch",
            "Reviewed VBA source hash changed.",
            expected=VBA_SOURCE_SHA256,
            observed=digest,
        )
    text = source.read_text(encoding="utf-8")
    public_functions = tuple(
        re.findall(r"(?im)^Public Function\s+([A-Za-z][A-Za-z0-9_]*)\b", text)
    )
    if public_functions != REQUIRED_ENTRYPOINTS:
        raise PPAMFailure(
            "vba_entrypoint_mismatch",
            "VBA source does not expose exactly the reviewed entry points.",
            observed=list(public_functions),
        )
    executable_lines = "\n".join(
        line.split("'", 1)[0] for line in text.splitlines() if line.split("'", 1)[0].strip()
    )
    forbidden = {
        "auto_open": r"(?im)^\s*(?:Public |Private )?Sub\s+Auto_Open\b",
        "auto_close": r"(?im)^\s*(?:Public |Private )?Sub\s+Auto_Close\b",
        "shell": r"(?i)\bShell\s*\(",
        "create_object": r"(?i)\bCreateObject\s*\(",
        "get_object": r"(?i)\bGetObject\s*\(",
        "mac_script": r"(?i)\bMacScript\s*\(",
        "file_open": r"(?im)^\s*Open\s+.+\s+For\s+",
        "file_kill": r"(?im)^\s*Kill\s+",
        "presentation_save": r"(?im)^\s*(?:[A-Za-z0-9_.]+\.)?Save(?:As|CopyAs)?\b",
        "presentation_close": r"(?im)^\s*(?:[A-Za-z0-9_.]+\.)?Close\b",
        "application_quit": r"(?im)^\s*(?:Application\.)?Quit\b",
    }
    hits = sorted(name for name, pattern in forbidden.items() if re.search(pattern, executable_lines))
    if hits:
        raise PPAMFailure("vba_forbidden_surface", "Reviewed VBA source contains a forbidden surface.", hits=hits)
    return {
        "path": str(source),
        "sha256": digest,
        "size": source.stat().st_size,
        "entrypoints": list(public_functions),
        "api_version": "gorden-powerpoint-vba.v1",
    }


def _typed_preference_values(payload: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key in MACRO_SECURITY_KEYS:
        if key not in payload:
            result[key] = {"present": False, "type": None, "value": None}
            continue
        value = payload[key]
        if isinstance(value, bool):
            type_name = "boolean"
        elif isinstance(value, int):
            type_name = "integer"
        elif isinstance(value, str):
            type_name = "string"
        else:
            raise PPAMFailure("macro_security_preference_type_invalid", "A macro-security preference has a non-allowlisted type.", key=key, type=type(value).__name__)
        result[key] = {"present": True, "type": type_name, "value": value}
    return result


def _read_plist_allowlisted(path: Path) -> dict[str, Any]:
    if not path.exists() and not path.is_symlink():
        return {"path": str(path), "present": False, "identity": None, "keys": _typed_preference_values({})}
    source = _regular_file(path)
    try:
        with source.open("rb") as handle:
            payload = plistlib.load(handle)
    except (OSError, plistlib.InvalidFileException) as exc:
        raise PPAMFailure("macro_security_plist_invalid", "Macro-security preference plist could not be parsed.", path=str(path)) from exc
    if not isinstance(payload, Mapping):
        raise PPAMFailure("macro_security_plist_invalid", "Macro-security preference plist root is not a dictionary.", path=str(path))
    return {"path": str(path), "present": True, "identity": _fingerprint_dict(source), "keys": _typed_preference_values(payload)}


def _macro_security_preferences_snapshot(home: Path) -> dict[str, Any]:
    try:
        completed = subprocess.run(
            ["/usr/bin/defaults", "export", "com.microsoft.office", "-"],
            capture_output=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PPAMFailure("macro_security_cfpreferences_unreadable", "The com.microsoft.office CFPreferences domain could not be read.") from exc
    if len(completed.stdout) + len(completed.stderr) > 1024 * 1024:
        raise PPAMFailure("macro_security_cfpreferences_output_limit", "CFPreferences export exceeded the fixed output limit.")
    if completed.returncode == 0:
        try:
            user_payload = plistlib.loads(completed.stdout)
        except plistlib.InvalidFileException as exc:
            raise PPAMFailure("macro_security_cfpreferences_invalid", "CFPreferences export was not a valid plist.") from exc
        if not isinstance(user_payload, Mapping):
            raise PPAMFailure("macro_security_cfpreferences_invalid", "CFPreferences export root is not a dictionary.")
        user_domain = {"present": True, "keys": _typed_preference_values(user_payload)}
    elif completed.returncode == 1:
        user_domain = {"present": False, "keys": _typed_preference_values({})}
    else:
        raise PPAMFailure("macro_security_cfpreferences_unreadable", "CFPreferences export failed.", returncode=completed.returncode)
    managed_paths = (
        home / "Library/Managed Preferences/com.microsoft.office.plist",
        Path("/Library/Managed Preferences/com.microsoft.office.plist"),
        Path("/Library/Managed Preferences") / home.name / "com.microsoft.office.plist",
        Path("/Library/Preferences/com.microsoft.office.plist"),
    )
    managed = [_read_plist_allowlisted(path) for path in managed_paths]
    snapshot = {
        "schema_version": "powerpoint-macro-security-preferences.v1",
        "domain": "com.microsoft.office",
        "allowlisted_keys": list(MACRO_SECURITY_KEYS),
        "user_cfpreferences": user_domain,
        "managed_and_system_plists": managed,
        "write_attempted": False,
    }
    snapshot["snapshot_sha256"] = _sha256_bytes(json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    return snapshot


def _parse_ppam_state(output: str) -> dict[str, Any]:
    header: dict[str, Any] | None = None
    documents: list[dict[str, Any]] = []
    addins: list[dict[str, Any]] = []
    for raw_line in output.splitlines():
        fields = raw_line.split("\t")
        if not fields or fields[0] == "":
            continue
        if fields[0] == "STATE" and len(fields) == 4 and header is None:
            header = {
                "host_version": powerpoint._unescape_field(fields[1]),
                "build": powerpoint._unescape_field(fields[2]),
                "automation_security": powerpoint._unescape_field(fields[3]),
            }
        elif fields[0] == "DOC" and len(fields) == 3:
            if fields[2].lower() not in {"true", "false"}:
                raise PPAMFailure("invalid_ppam_state", "PowerPoint returned a non-boolean document state.")
            documents.append({
                "full_name": powerpoint._unescape_field(fields[1]),
                "saved": fields[2].lower() == "true",
            })
        elif fields[0] == "ADDIN" and len(fields) == 7:
            if any(value.lower() not in {"true", "false"} for value in fields[4:7]):
                raise PPAMFailure("invalid_ppam_state", "PowerPoint returned a non-boolean add-in state.")
            addins.append({
                "full_name": powerpoint._unescape_field(fields[1]),
                "name": powerpoint._unescape_field(fields[2]),
                "path": powerpoint._unescape_field(fields[3]),
                "loaded": fields[4].lower() == "true",
                "auto_load": fields[5].lower() == "true",
                "registered": fields[6].lower() == "true",
            })
        else:
            raise PPAMFailure("invalid_ppam_state", "PowerPoint returned malformed PPAM state.")
    if header is None or not header["host_version"] or not header["build"] or not header["automation_security"]:
        raise PPAMFailure("invalid_ppam_state", "PowerPoint PPAM state header is incomplete.")
    paths = [item["full_name"] for item in addins]
    if len(paths) != len(set(paths)):
        raise PPAMFailure("duplicate_addin_path", "PowerPoint reported duplicate add-in paths.")
    return {**header, "documents": documents, "addins": addins}


def _guard_no_documents(state: Mapping[str, Any]) -> None:
    documents = list(state.get("documents") or [])
    if documents:
        raise PPAMFailure(
            "presentations_open",
            "PPAM operations require zero open presentations before each fixed transaction.",
            document_count=len(documents),
        )


def _addin_map(state: Mapping[str, Any]) -> dict[str, tuple[bool, bool, bool]]:
    return {
        str(item["full_name"]): (
            bool(item["loaded"]),
            bool(item["auto_load"]),
            bool(item["registered"]),
        )
        for item in state.get("addins", [])
    }


def _guard_no_macro_name_conflict(state: Mapping[str, Any], target_path: Path) -> None:
    target_tokens = {PPAM_FILE_NAME.casefold(), Path(PPAM_FILE_NAME).stem.casefold()}
    conflicts: list[dict[str, Any]] = []
    for item in state.get("addins", []):
        full_name = str(item.get("full_name", ""))
        if full_name == str(target_path):
            continue
        tokens = {
            Path(full_name).name.casefold(),
            Path(full_name).stem.casefold(),
            str(item.get("name", "")).casefold(),
            Path(str(item.get("path", ""))).name.casefold(),
        }
        if target_tokens & tokens:
            conflicts.append({"full_name": full_name, "name": item.get("name"), "path": item.get("path")})
    if conflicts:
        raise PPAMFailure(
            "ppam_macro_name_conflict",
            "Another add-in could collide with the fixed qualified VBA macro name.",
            conflicts=conflicts,
        )


def _directory_identity(path: Path) -> dict[str, Any]:
    info = os.lstat(path)
    return {
        "device": info.st_dev,
        "inode": info.st_ino,
        "uid": info.st_uid,
        "gid": info.st_gid,
        "mode": stat.S_IMODE(info.st_mode),
        "size": info.st_size,
        "mtime_ns": info.st_mtime_ns,
        "ctime_ns": info.st_ctime_ns,
    }


def _directory_listing_digest(path: Path, *, exclude_names: frozenset[str] = frozenset()) -> str:
    entries: list[dict[str, Any]] = []
    for entry in sorted(path.iterdir(), key=lambda item: item.name):
        if entry.name in exclude_names:
            continue
        info = os.lstat(entry)
        item = {
            "name": entry.name,
            "device": info.st_dev,
            "inode": info.st_ino,
            "uid": info.st_uid,
            "gid": info.st_gid,
            "file_type": stat.S_IFMT(info.st_mode),
            "mode": stat.S_IMODE(info.st_mode),
            "size": info.st_size,
            "mtime_ns": info.st_mtime_ns,
            "ctime_ns": info.st_ctime_ns,
        }
        if stat.S_ISREG(info.st_mode):
            if info.st_size > MAX_PPAM_BYTES:
                raise PPAMFailure("addin_listing_file_too_large", "An add-in directory file exceeds the bounded hash limit.", path=str(entry))
            item["sha256"] = _sha256(entry)
        entries.append(item)
    return _sha256_bytes(json.dumps(entries, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def _canonical_receipt_digest(payload: Mapping[str, Any], field: str) -> str:
    clean = dict(payload)
    clean.pop(field, None)
    return _sha256_bytes(json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def _private_session_from_path(path: Path, home: Path) -> Path:
    try:
        return powerpoint._validate_cleanup_staged_path(path.parent / "placeholder.pptx", home=home).parent
    except powerpoint.AdapterFailure as exc:
        raise PPAMFailure(exc.code, exc.message, **exc.details) from exc


def _load_private_receipt(
    receipt_path: str | os.PathLike[str],
    *,
    expected_name: str,
    expected_schema: str,
    digest_field: str,
    home: Path,
    exact_keys: frozenset[str],
) -> tuple[Path, dict[str, Any]]:
    if isinstance(receipt_path, Mapping):
        raise PPAMFailure("receipt_path_required", "Mutation receipts must be controller-owned files, not caller-provided mappings.")
    path = _regular_file(receipt_path, expected_name=expected_name)
    info = os.lstat(path)
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
        raise PPAMFailure("receipt_permissions_invalid", "Controller receipt must be current-user mode 0600.")
    session = _private_session_from_path(path, home)
    if path.parent != session:
        raise PPAMFailure("receipt_path_invalid", "Controller receipt must be a direct private-session child.")
    payload = _load_json(path, expected_schema)
    if frozenset(payload) != exact_keys:
        raise PPAMFailure("receipt_fields_invalid", "Controller receipt fields do not exactly match the fixed schema.", unexpected=sorted(set(payload) - set(exact_keys)), missing=sorted(set(exact_keys) - set(payload)))
    observed_digest = payload.get(digest_field)
    if not isinstance(observed_digest, str) or observed_digest != _canonical_receipt_digest(payload, digest_field):
        raise PPAMFailure("receipt_digest_mismatch", "Controller receipt canonical digest is invalid.")
    return path, payload


def _normalize_vba_source(text: str) -> str:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines = [line for line in lines if not re.match(r"(?i)^Attribute\s+VB_", line)]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


def _bounded_dependency_tree_digest(root: Path) -> dict[str, Any]:
    root = _safe_existing_directory(root, require_private_owner=True)
    digest = hashlib.sha256()
    file_count = 0
    total = 0
    for path in [root, *sorted(root.rglob("*"))]:
        relative = path.relative_to(root)
        if relative != Path(".") and ("__pycache__" in relative.parts or path.suffix in {".pyc", ".pyo"}):
            raise PPAMFailure("vba_audit_cache_denied", "Clean VBA audit package root must contain no Python bytecode cache.", path=str(path))
        info = os.lstat(path)
        if stat.S_ISLNK(info.st_mode):
            raise PPAMFailure("vba_audit_symlink_denied", "Clean VBA audit package root must contain no symlinks.", path=str(path))
        if info.st_uid != os.getuid():
            raise PPAMFailure("vba_audit_dependency_owner_invalid", "Clean VBA audit package tree must be owned by the current user.", path=str(path), uid=info.st_uid)
        if stat.S_IMODE(info.st_mode) & 0o022:
            raise PPAMFailure("vba_audit_dependency_permissions_invalid", "Clean VBA audit package tree must not be group/world writable.", path=str(path), mode=oct(stat.S_IMODE(info.st_mode)))
        if stat.S_ISDIR(info.st_mode):
            continue
        if not stat.S_ISREG(info.st_mode):
            raise PPAMFailure("vba_audit_dependency_unsafe", "VBA audit dependency tree contains a non-file entry.", path=str(path))
        data = path.read_bytes()
        file_count += 1
        total += len(data)
        if file_count > 10_000 or total > 64 * 1024 * 1024:
            raise PPAMFailure("vba_audit_dependency_limit", "VBA audit dependency tree exceeds fixed limits.")
        digest.update(relative.as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    if file_count == 0:
        raise PPAMFailure("vba_audit_dependencies_missing", "VBA audit dependency tree could not be pinned.")
    return {
        "algorithm": "relative-path-nul-u64be-length-bytes-v1-exclude-pycache-pyc-pyo",
        "root": str(root),
        "file_count": file_count,
        "total_bytes": total,
        "sha256": digest.hexdigest(),
    }


_VBA_AUDIT_AUTHORITY_KEYS = frozenset(
    {
        "runtime_layout",
        "package_tree",
        "python_sha256",
        "python_size",
        "olevba_version",
        "pcodedmp_version",
        "olefile_version",
        "wrapper_sha256",
        "sandbox_profile_sha256",
        "authority_sha256",
    }
)


def _vba_audit_runtime_root() -> Path:
    """Return the sole durable audit cache location selected by OS identity."""
    return _trusted_os_home() / VBA_AUDIT_RUNTIME_RELATIVE


def _paths_overlap(first: Path, second: Path) -> bool:
    try:
        first.relative_to(second)
        return True
    except ValueError:
        pass
    try:
        second.relative_to(first)
        return True
    except ValueError:
        return False


def _validate_vba_audit_runtime_location(root: Path) -> Path:
    """Reject every cache location except the trusted OS-home controller path."""
    expected = _vba_audit_runtime_root()
    value = Path(os.path.abspath(os.fspath(root)))
    if value != expected:
        raise PPAMFailure("vba_audit_runtime_location_invalid", "VBA audit runtime must use the fixed controller cache location.", path=str(value), expected=str(expected))
    home = _trusted_os_home()
    office_roots = (
        home / powerpoint.CONTAINER_RELATIVE,
        home / PPAM_ADDINS_RELATIVE,
        home / PPAM_QUARANTINE_RELATIVE,
    )
    if any(_paths_overlap(value, office_root) for office_root in office_roots):
        raise PPAMFailure("vba_audit_runtime_location_invalid", "VBA audit runtime may not overlap an Office directory.", path=str(value))
    return value


def _verify_vba_audit_runtime_parent_chain(root: Path) -> None:
    """Require the exact OS-home -> cache chain to be lexical, private, and owned."""
    home = _trusted_os_home()
    _safe_existing_directory(home)
    current = home
    for part in VBA_AUDIT_RUNTIME_RELATIVE.parts:
        current = current / part
        try:
            info = os.lstat(current)
        except OSError as exc:
            raise PPAMFailure("vba_audit_runtime_missing", "Pinned VBA audit runtime cache is incomplete; run prepare-audit-runtime before compile/admission.", path=str(root)) from exc
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise PPAMFailure("vba_audit_runtime_parent_unsafe", "Pinned VBA audit runtime path contains a symlink or non-directory component.", path=str(current))
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o022:
            raise PPAMFailure("vba_audit_runtime_parent_unsafe", "Pinned VBA audit runtime path must be current-user owned and not group/world writable.", path=str(current), uid=info.st_uid, mode=oct(stat.S_IMODE(info.st_mode)))


def _vba_audit_runtime_paths() -> tuple[Path, Path]:
    """Return the only executable/package locations accepted for PPAM audit."""
    root = _validate_vba_audit_runtime_location(_vba_audit_runtime_root())
    return root / "python" / "python3.12", root / "packages"


def _authority_digest(authority: Mapping[str, Any]) -> str:
    payload = dict(authority)
    payload.pop("authority_sha256", None)
    return _sha256_bytes(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def _validate_vba_audit_authority_descriptor(authority: Mapping[str, Any]) -> dict[str, Any]:
    if frozenset(authority) != _VBA_AUDIT_AUTHORITY_KEYS:
        raise PPAMFailure("vba_audit_authority_invalid", "Approved VBA audit authority fields are invalid.")
    package_tree = authority.get("package_tree")
    if not isinstance(package_tree, Mapping) or frozenset(package_tree) != {"algorithm", "file_count", "total_bytes", "sha256"}:
        raise PPAMFailure("vba_audit_authority_invalid", "Approved VBA audit package tree fields are invalid.")
    descriptor = dict(authority)
    if descriptor.get("runtime_layout") != VBA_AUDIT_RUNTIME_LAYOUT:
        raise PPAMFailure("vba_audit_authority_invalid", "Approved VBA audit runtime layout is invalid.")
    if any(re.fullmatch(r"[0-9a-f]{64}", str(descriptor.get(field, ""))) is None for field in ("python_sha256", "wrapper_sha256", "sandbox_profile_sha256", "authority_sha256")):
        raise PPAMFailure("vba_audit_hash_invalid", "VBA audit authority hashes must be lowercase SHA-256 values.")
    if re.fullmatch(r"[0-9a-f]{64}", str(package_tree.get("sha256", ""))) is None:
        raise PPAMFailure("vba_audit_hash_invalid", "VBA audit package-tree hash must be a lowercase SHA-256 value.")
    if not all(isinstance(descriptor.get(field), int) and descriptor[field] >= 0 for field in ("python_size",)) or not all(isinstance(package_tree.get(field), int) and package_tree[field] >= 0 for field in ("file_count", "total_bytes")):
        raise PPAMFailure("vba_audit_authority_invalid", "VBA audit authority sizes/counts are invalid.")
    if package_tree.get("algorithm") != "relative-path-nul-u64be-length-bytes-v1-exclude-pycache-pyc-pyo":
        raise PPAMFailure("vba_audit_authority_invalid", "VBA audit package-tree algorithm is invalid.")
    if descriptor.get("wrapper_sha256") != _sha256_bytes(VBA_AUDIT_WRAPPER.encode("utf-8")) or descriptor.get("sandbox_profile_sha256") != _sha256_bytes(VBA_AUDIT_SANDBOX_PROFILE.encode("utf-8")):
        raise PPAMFailure("vba_audit_authority_drift", "Fixed VBA audit wrapper or sandbox profile changed.")
    if descriptor.get("authority_sha256") != _authority_digest(descriptor):
        raise PPAMFailure("vba_audit_authority_drift", "Approved VBA audit authority digest changed.")
    return descriptor


def _verify_vba_audit_runtime(authority: Mapping[str, Any]) -> tuple[Path, Path]:
    """Verify the code-selected durable runtime; caller data never selects paths."""
    descriptor = _validate_vba_audit_authority_descriptor(authority)
    python, clean_root = _vba_audit_runtime_paths()
    runtime_root = _vba_audit_runtime_root()
    if not runtime_root.exists():
        raise PPAMFailure("vba_audit_runtime_missing", "Pinned VBA audit runtime cache is absent; run prepare-audit-runtime before compile/admission.", path=str(runtime_root))
    try:
        _verify_vba_audit_runtime_parent_chain(runtime_root)
        _safe_existing_directory(runtime_root, require_private_owner=True)
        _safe_existing_directory(python.parent, require_private_owner=True)
        dependency_tree = _bounded_dependency_tree_digest(clean_root)
    except PPAMFailure as exc:
        if exc.code == "directory_unreadable":
            raise PPAMFailure("vba_audit_runtime_missing", "Pinned VBA audit runtime cache is incomplete; run prepare-audit-runtime before compile/admission.", path=str(runtime_root)) from exc
        raise
    expected_tree = descriptor["package_tree"]
    if any(dependency_tree[field] != expected_tree[field] for field in ("algorithm", "file_count", "total_bytes", "sha256")):
        raise PPAMFailure("vba_audit_package_tree_mismatch", "Clean VBA audit package root changed.", observed=dependency_tree)
    executable = _regular_file(python, expected_name="python3.12")
    executable_info = os.lstat(executable)
    if executable_info.st_uid != os.getuid() or stat.S_IMODE(executable_info.st_mode) & 0o022:
        raise PPAMFailure("vba_audit_python_permissions_invalid", "Pinned VBA audit Python must be current-user owned and not group/world writable.", path=str(executable))
    if _sha256(executable) != descriptor["python_sha256"] or executable.stat().st_size != descriptor["python_size"]:
        raise PPAMFailure("vba_audit_python_mismatch", "Pinned isolated Python target bytes changed.")
    for project, version_key in (("oletools", "olevba_version"), ("pcodedmp", "pcodedmp_version"), ("olefile", "olefile_version")):
        matches = sorted(clean_root.glob(f"{project}-*.dist-info/METADATA"))
        if len(matches) != 1:
            raise PPAMFailure("vba_audit_metadata_missing", "Pinned audit package metadata is missing or ambiguous.", project=project)
        text = matches[0].read_text(encoding="utf-8", errors="strict")
        version_match = re.search(r"(?m)^Version:\s*(\S+)\s*$", text)
        if version_match is None or version_match.group(1) != descriptor[version_key]:
            raise PPAMFailure("vba_audit_version_mismatch", "Pinned audit package version changed.", project=project)
    return executable, clean_root


def _load_approved_vba_audit_authority() -> dict[str, Any]:
    path = _regular_file(
        _VBA_AUDIT_AUTHORITY_PATH,
        expected_name="phase0-vba-audit-tool-authority.json",
    )
    if _sha256(path) != VBA_AUDIT_AUTHORITY_MANIFEST_SHA256:
        raise PPAMFailure("vba_audit_authority_manifest_changed", "Controller-approved VBA audit authority manifest bytes changed.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PPAMFailure("vba_audit_authority_invalid", "Approved VBA audit authority is not valid UTF-8 JSON.") from exc
    if set(payload) != {
        "schema_version",
        "scope",
        "approved_at",
        "authority",
        "production_runtime_dependency",
        "production_unlock_permitted",
    } or payload.get("schema_version") != "powerpoint-phase0-vba-audit-tool-authority.v1":
        raise PPAMFailure("vba_audit_authority_invalid", "Approved VBA audit authority schema/fields are invalid.")
    if payload.get("scope") != "one_time_phase0_artifact_admission" or payload.get("production_runtime_dependency") is not False or payload.get("production_unlock_permitted") is not False:
        raise PPAMFailure("vba_audit_authority_invalid", "Approved VBA audit authority scope is invalid.")
    authority = payload.get("authority")
    if not isinstance(authority, Mapping):
        raise PPAMFailure("vba_audit_authority_invalid", "Approved VBA audit authority payload is missing.")
    # Static plan/doctor must stay inspectable after a reboot even before the
    # durable cache has been prepared. Compile/admission calls the runtime
    # verifier explicitly and fails closed there.
    return _validate_vba_audit_authority_descriptor(authority)


def _load_vba_audit_wheel_lock() -> dict[str, Any]:
    path = _regular_file(_VBA_AUDIT_WHEEL_LOCK_PATH, expected_name="phase0-vba-audit-wheel-lock.json")
    if _sha256(path) != VBA_AUDIT_WHEEL_LOCK_SHA256:
        raise PPAMFailure("vba_audit_wheel_lock_changed", "Pinned VBA audit wheel lock bytes changed.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PPAMFailure("vba_audit_wheel_lock_invalid", "Pinned VBA audit wheel lock is not valid UTF-8 JSON.") from exc
    wheels = payload.get("wheels")
    if set(payload) != {"schema_version", "runtime_layout", "wheels"} or payload.get("schema_version") != "powerpoint-phase0-vba-audit-wheel-lock.v1" or payload.get("runtime_layout") != VBA_AUDIT_RUNTIME_LAYOUT or not isinstance(wheels, list) or len(wheels) != 10:
        raise PPAMFailure("vba_audit_wheel_lock_invalid", "Pinned VBA audit wheel lock schema is invalid.")
    filenames: set[str] = set()
    for wheel in wheels:
        if not isinstance(wheel, Mapping) or set(wheel) != {"filename", "sha256", "url"}:
            raise PPAMFailure("vba_audit_wheel_lock_invalid", "Pinned VBA audit wheel fields are invalid.")
        filename, digest, url = wheel["filename"], wheel["sha256"], wheel["url"]
        if not isinstance(filename, str) or Path(filename).name != filename or not filename.endswith(".whl") or filename in filenames or not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None or not isinstance(url, str) or not url.startswith("https://files.pythonhosted.org/") or not url.endswith("/" + filename):
            raise PPAMFailure("vba_audit_wheel_lock_invalid", "Pinned VBA audit wheel entry is unsafe.")
        filenames.add(filename)
    return dict(payload)


def _require_current_vba_audit_authority(embedded: Any) -> dict[str, Any]:
    """Bind every controller receipt to the code-pinned current descriptor."""
    approved = _load_approved_vba_audit_authority()
    if not isinstance(embedded, Mapping) or dict(embedded) != approved:
        raise PPAMFailure(
            "vba_audit_authority_not_approved",
            "Compile/artifact receipt VBA audit authority does not equal the current code-pinned descriptor.",
            expected_authority_sha256=approved["authority_sha256"],
            observed_authority_sha256=embedded.get("authority_sha256") if isinstance(embedded, Mapping) else None,
        )
    return approved


def _download_pinned_wheel(wheel: Mapping[str, Any], destination: Path) -> None:
    request = urllib.request.Request(str(wheel["url"]), headers={"User-Agent": "gorden-ppam-audit-cache/1"})
    digest = hashlib.sha256()
    total = 0
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > VBA_AUDIT_CACHE_MAX_WHEEL_BYTES:
                        raise PPAMFailure("vba_audit_wheel_too_large", "Pinned VBA audit wheel exceeded the fixed size limit.", filename=wheel["filename"])
                    digest.update(chunk)
                    os.write(descriptor, chunk)
        except (OSError, urllib.error.URLError) as exc:
            raise PPAMFailure("vba_audit_wheel_download_failed", "Could not download a pinned official PyPI wheel.", filename=wheel["filename"]) from exc
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    if digest.hexdigest() != wheel["sha256"]:
        raise PPAMFailure("vba_audit_wheel_hash_mismatch", "Downloaded VBA audit wheel hash did not match the pinned lock.", filename=wheel["filename"])


def _extract_pinned_wheel(wheel_path: Path, packages: Path, written: set[str]) -> None:
    try:
        with zipfile.ZipFile(wheel_path) as archive:
            for entry in archive.infolist():
                name = entry.filename
                if name.startswith("/") or "\\" in name or any(part in {"", ".", ".."} for part in name.rstrip("/").split("/")):
                    raise PPAMFailure("vba_audit_wheel_path_invalid", "Pinned VBA audit wheel contains an unsafe member path.", member=name)
                relative = Path(name.rstrip("/"))
                if "__pycache__" in relative.parts or relative.suffix in {".pyc", ".pyo"}:
                    raise PPAMFailure("vba_audit_cache_denied", "Pinned VBA audit wheel contains generated bytecode.", member=name)
                target = packages / relative
                if entry.is_dir():
                    target.mkdir(parents=True, exist_ok=True, mode=0o700)
                    os.chmod(target, 0o700)
                    continue
                mode = entry.external_attr >> 16
                if stat.S_ISLNK(mode):
                    raise PPAMFailure("vba_audit_symlink_denied", "Pinned VBA audit wheel contains a symlink.", member=name)
                if name in written or target.exists():
                    raise PPAMFailure("vba_audit_wheel_duplicate_file", "Pinned VBA audit wheels overlap a package file.", member=name)
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                with archive.open(entry, "r") as source, open(target, "xb") as output:
                    shutil.copyfileobj(source, output, length=65536)
                os.chmod(target, 0o700)
                written.add(name)
    except (OSError, zipfile.BadZipFile) as exc:
        raise PPAMFailure("vba_audit_wheel_invalid", "Pinned VBA audit wheel could not be safely unpacked.", path=str(wheel_path)) from exc


def prepare_vba_audit_runtime() -> dict[str, Any]:
    """Build the sole durable PPAM audit cache from code-pinned official wheels.

    This helper is intentionally the only networked operation. PPAM compilation
    and artifact admission only verify this cache and never download or install.
    """
    authority = _load_approved_vba_audit_authority()
    try:
        return {
            "status": "already_prepared",
            "runtime_root": str(_vba_audit_runtime_root()),
            "python_path": str(_verify_vba_audit_runtime(authority)[0]),
            "package_root": str(_verify_vba_audit_runtime(authority)[1]),
            "runtime_ready": False,
            "functional_capabilities_verified": False,
        }
    except PPAMFailure as exc:
        if exc.code != "vba_audit_runtime_missing":
            raise
    wheel_lock = _load_vba_audit_wheel_lock()
    runtime_root = _validate_vba_audit_runtime_location(_vba_audit_runtime_root())
    if runtime_root.exists():
        raise PPAMFailure("vba_audit_runtime_not_rebuildable", "Pinned VBA audit cache exists but is invalid; preserve it for investigation and rebuild only in a new reviewed release.", path=str(runtime_root))
    runtime_root.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    _safe_existing_directory(runtime_root.parent)
    try:
        os.mkdir(runtime_root, 0o700)
    except FileExistsError as exc:
        raise PPAMFailure("vba_audit_runtime_not_rebuildable", "Pinned VBA audit cache appeared during preparation.", path=str(runtime_root)) from exc
    python, packages = _vba_audit_runtime_paths()
    wheels_root = runtime_root / "wheels"
    packages.mkdir(mode=0o700)
    python.parent.mkdir(mode=0o700)
    wheels_root.mkdir(mode=0o700)
    written: set[str] = set()
    for wheel in wheel_lock["wheels"]:
        wheel_path = wheels_root / wheel["filename"]
        _download_pinned_wheel(wheel, wheel_path)
        _extract_pinned_wheel(wheel_path, packages, written)
    seed = _regular_file(VBA_AUDIT_SEED_PYTHON, expected_name="python3.12")
    if _sha256(seed) != authority["python_sha256"] or seed.stat().st_size != authority["python_size"]:
        raise PPAMFailure("vba_audit_seed_python_mismatch", "Controller seed Python does not match the pinned audit runtime bytes.", path=str(seed))
    _copy_exclusive(seed, python)
    os.chmod(python, 0o700)
    verified_python, verified_packages = _verify_vba_audit_runtime(authority)
    return {
        "status": "prepared",
        "runtime_root": str(runtime_root),
        "python_path": str(verified_python),
        "package_root": str(verified_packages),
        "wheel_count": len(wheel_lock["wheels"]),
        "runtime_ready": False,
        "functional_capabilities_verified": False,
    }


def _ppam_extension_identity(base_host: Mapping[str, Any]) -> dict[str, Any]:
    module_path = Path(__file__).resolve()
    authority = _load_approved_vba_audit_authority()
    components = {
        "backend_id": PPAM_BACKEND_ID,
        "base_capability_fingerprint": base_host.get("capability_fingerprint"),
        "module_sha256": _sha256(module_path),
        "vba_source_sha256": VBA_SOURCE_SHA256,
        "authority_manifest_sha256": VBA_AUDIT_AUTHORITY_MANIFEST_SHA256,
        "authority_sha256": authority["authority_sha256"],
        "fixed_script_sha256": {
            "state": _sha256_bytes(PPAM_STATE_SCRIPT.encode("utf-8")),
            "register": _sha256_bytes(PPAM_REGISTER_SCRIPT.encode("utf-8")),
            "disable": _sha256_bytes(PPAM_DISABLE_SCRIPT.encode("utf-8")),
            "operation": _sha256_bytes(PPAM_RUN_OPERATION_SCRIPT.encode("utf-8")),
        },
    }
    components["ppam_extension_fingerprint"] = _sha256_bytes(
        json.dumps(components, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    return components


def _run_bounded_audit_process(argv: Sequence[str], *, cwd: Path) -> tuple[bytes, bytes]:
    environment = {
        "PATH": "/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
    }
    try:
        process = subprocess.Popen(
            list(argv),
            cwd=str(cwd),
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
    except OSError as exc:
        raise PPAMFailure("vba_audit_process_failed", "Pinned VBA audit process could not start.") from exc
    assert process.stdout is not None and process.stderr is not None
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ, "stdout")
    selector.register(process.stderr, selectors.EVENT_READ, "stderr")
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    deadline = time.monotonic() + 45.0
    try:
        while selector.get_map():
            if time.monotonic() >= deadline:
                powerpoint._terminate_process_group(process)
                raise PPAMFailure("vba_audit_timeout", "Pinned VBA audit process exceeded its fixed timeout.")
            for key, _ in selector.select(timeout=0.25):
                chunk = os.read(key.fileobj.fileno(), 65536)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                buffers[key.data].extend(chunk)
                if len(buffers["stdout"]) + len(buffers["stderr"]) > 4 * 1024 * 1024:
                    powerpoint._terminate_process_group(process)
                    raise PPAMFailure("vba_audit_output_limit", "Pinned VBA audit output exceeded the fixed limit.")
        return_code = process.wait(timeout=max(0.1, deadline - time.monotonic()))
    except PPAMFailure:
        raise
    except (OSError, subprocess.SubprocessError) as exc:
        powerpoint._terminate_process_group(process)
        raise PPAMFailure("vba_audit_process_failed", "Pinned VBA audit process failed.") from exc
    finally:
        selector.close()
    if return_code != 0:
        raise PPAMFailure("vba_audit_process_failed", "Pinned VBA audit process rejected the compiled PPAM.", returncode=return_code, stderr=bytes(buffers["stderr"])[-2000:].decode("utf-8", errors="replace"))
    return bytes(buffers["stdout"]), bytes(buffers["stderr"])


def _olevba_audit(ppam: Path, authority: Mapping[str, Any]) -> dict[str, Any]:
    python, package_root = _verify_vba_audit_runtime(authority)
    authority_before = _verify_vba_audit_runtime(authority)
    command = [
        "/usr/bin/sandbox-exec",
        "-p",
        VBA_AUDIT_SANDBOX_PROFILE,
        str(python),
        "-I",
        "-B",
        "-c",
        VBA_AUDIT_WRAPPER,
        str(package_root),
        str(ppam),
    ]
    stdout, stderr = _run_bounded_audit_process(command, cwd=ppam.parent)
    authority_after = _verify_vba_audit_runtime(authority)
    if authority_before != authority_after:
        raise PPAMFailure("vba_audit_authority_changed_during_run", "Pinned VBA audit package changed during execution.")
    try:
        payload = json.loads(stdout.decode("utf-8", errors="strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PPAMFailure("olevba_output_invalid", "Pinned VBA audit wrapper did not return valid JSON.") from exc
    if not isinstance(payload, Mapping) or payload.get("schema_version") != "gorden-vba-audit-wrapper.v1":
        raise PPAMFailure("olevba_output_invalid", "Pinned VBA audit wrapper schema is invalid.")
    macros = payload.get("macros")
    if not isinstance(macros, list) or len(macros) != 1 or not isinstance(macros[0], Mapping):
        raise PPAMFailure("olevba_component_count_mismatch", "Compiled PPAM must contain exactly one VBA component.", component_count=len(macros) if isinstance(macros, list) else None)
    if payload.get("stomping_detected") is not False:
        raise PPAMFailure("vba_stomping_detected", "Pinned VBA audit detected source/P-code stomping or returned an inconclusive state.")
    macro = macros[0]
    code = macro.get("code")
    if not isinstance(code, str):
        raise PPAMFailure("olevba_source_missing", "Pinned VBA audit did not extract module source.")
    reviewed = _normalize_vba_source(_SOURCE_PATH.read_text(encoding="utf-8"))
    extracted = _normalize_vba_source(code)
    if extracted != reviewed:
        raise PPAMFailure("olevba_source_mismatch", "Compiled PPAM VBA source does not match the reviewed module.", reviewed_normalized_sha256=_sha256_bytes(reviewed.encode("utf-8")), extracted_normalized_sha256=_sha256_bytes(extracted.encode("utf-8")))
    component_name = Path(str(macro.get("vba_filename") or "")).name
    if component_name.lower() not in {VBA_SOURCE_FILE_NAME.lower(), "gordenincrementalsafeadapter.bas"}:
        raise PPAMFailure("olevba_component_name_mismatch", "Compiled PPAM VBA component name is not allowlisted.", component_name=component_name)
    pcode_text = payload.get("pcode")
    if not isinstance(pcode_text, str) or not pcode_text.strip() or "Error:" in pcode_text:
        raise PPAMFailure("pcodedmp_audit_failed", "Pinned VBA audit did not produce a clean P-code disassembly.")
    pcode_procedures = set(re.findall(r"(?im)FuncDefn\s*\([^\r\n]*?\b(?:Sub|Function)\s+([A-Za-z][A-Za-z0-9_]*)\b", pcode_text))
    expected_procedures = set(re.findall(r"(?im)^\s*(?:Public |Private )?(?:Sub|Function)\s+([A-Za-z][A-Za-z0-9_]*)\b", reviewed))
    if pcode_procedures != expected_procedures:
        raise PPAMFailure("pcode_procedure_mismatch", "P-code procedure set differs from the reviewed VBA source.", expected=sorted(expected_procedures), observed=sorted(pcode_procedures))
    return {
        "status": "passed",
        "tool_authority_sha256": authority.get("authority_sha256"),
        "tool_versions": {"oletools": authority.get("olevba_version"), "pcodedmp": authority.get("pcodedmp_version"), "olefile": authority.get("olefile_version")},
        "stdout_sha256": _sha256_bytes(stdout),
        "stderr_sha256": _sha256_bytes(stderr),
        "component_count": 1,
        "component_name": component_name,
        "normalized_source_sha256": _sha256_bytes(extracted.encode("utf-8")),
        "entrypoints": list(REQUIRED_ENTRYPOINTS),
        "pcode_stdout_sha256": _sha256_bytes(pcode_text.encode("utf-8")),
        "pcode_procedures": sorted(pcode_procedures),
        "stomping_detected": False,
        "sandbox_profile_sha256": _sha256_bytes(VBA_AUDIT_SANDBOX_PROFILE.encode("utf-8")),
        "network_policy": "sandbox-exec-deny-network",
    }


def _inspect_ppam_package(path: Path) -> dict[str, Any]:
    if path.stat().st_size <= 0 or path.stat().st_size > MAX_PPAM_BYTES:
        raise PPAMFailure("ppam_size_invalid", "Compiled PPAM size is outside the controller limit.")
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) == 0 or len(infos) > MAX_PPAM_ZIP_ENTRIES:
                raise PPAMFailure("ppam_zip_invalid", "PPAM package entry count is unsafe.")
            names = [item.filename for item in infos]
            if len(names) != len(set(names)):
                raise PPAMFailure("ppam_zip_duplicate", "PPAM package contains duplicate member names.")
            total = sum(item.file_size for item in infos)
            if total > MAX_PPAM_UNCOMPRESSED_BYTES:
                raise PPAMFailure("ppam_zip_bomb", "PPAM package exceeds the uncompressed-size limit.")
            for name in names:
                if name.startswith("/") or "\\" in name or any(part in {"", ".", ".."} for part in name.rstrip("/").split("/")):
                    raise PPAMFailure("ppam_zip_path_invalid", "PPAM package contains an unsafe member path.", member=name)
            lowered = {name.lower() for name in names}
            if "[content_types].xml" not in lowered or "ppt/vbaproject.bin" not in lowered:
                raise PPAMFailure("ppam_vba_project_missing", "PPAM package lacks the required VBA project.")
            denied_fragments = ("/activex/", "/embeddings/", "customui/", "externalLinks/")
            denied = sorted(name for name in names if any(fragment.lower() in name.lower() for fragment in denied_fragments))
            if denied:
                raise PPAMFailure("ppam_active_content_denied", "PPAM package contains non-VBA active content.", members=denied)
            external_relationships: list[str] = []
            for info in infos:
                if not info.filename.lower().endswith(".rels"):
                    continue
                data = archive.read(info)
                if re.search(br"TargetMode\s*=\s*['\"]External['\"]", data, re.I):
                    external_relationships.append(info.filename)
            if external_relationships:
                raise PPAMFailure("ppam_external_relationship", "PPAM package contains external relationships.", members=external_relationships)
            signature_members = sorted(name for name in names if "signature" in name.lower())
            content_types = archive.read(next(name for name in names if name.lower() == "[content_types].xml"))
            if b"powerpoint.addin.macroenabled" not in content_types.lower():
                raise PPAMFailure("ppam_content_type_invalid", "Package is not a macro-enabled PowerPoint add-in.")
    except PPAMFailure:
        raise
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        raise PPAMFailure("ppam_zip_invalid", "Compiled PPAM is not a valid bounded OOXML package.") from exc
    return {
        "sha256": _sha256(path),
        "size": path.stat().st_size,
        "entry_count": len(names),
        "uncompressed_bytes": total,
        "vba_project_sha256": _sha256_bytes(archive_data(path, "ppt/vbaProject.bin")),
        "signature_members": signature_members,
        "signature_status": "present_unverified" if signature_members else "unsigned",
    }


def archive_data(path: Path, member: str) -> bytes:
    with zipfile.ZipFile(path) as archive:
        return archive.read(member)


def _load_json(path_or_payload: str | os.PathLike[str] | Mapping[str, Any], expected_schema: str) -> dict[str, Any]:
    if isinstance(path_or_payload, Mapping):
        payload = dict(path_or_payload)
    else:
        path = _regular_file(path_or_payload)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PPAMFailure("receipt_invalid", "Receipt is not valid UTF-8 JSON.") from exc
    if payload.get("schema_version") != expected_schema:
        raise PPAMFailure("receipt_schema_mismatch", "Receipt schema is not allowlisted.", expected=expected_schema)
    return payload


def _create_mode_0700(path: Path) -> None:
    path.mkdir(parents=False, exist_ok=False, mode=0o700)
    os.chmod(path, 0o700)


def _save_presentation_exclusive(presentation: Any, destination: Path) -> None:
    if destination.exists() or destination.is_symlink():
        raise PPAMFailure("fixture_destination_exists", "Fixture builder never overwrites an existing path.", path=str(destination))
    presentation.save(str(destination))
    if destination.is_symlink() or not destination.is_file():
        raise PPAMFailure("fixture_write_failed", "Fixture was not created as a regular file.")


def _fixture_expected_graph() -> dict[str, Any]:
    """The immutable graph represented by the six controller-owned fixtures."""
    return {
        "phase0_picture_crop_fraction": {"left": 0.10, "top": 0.20, "right": 0.15, "bottom": 0.05},
        "phase0_group": {
            "name": powerpoint.PHASE0_GROUP_SHAPE_NAME,
            "children": sorted(powerpoint.PHASE0_GROUP_CHILD_NAMES),
        },
        "suite": {
            "add_textbox": {"name": "Gorden_Suite_AddedText", "text": "PPAM textbox"},
            "add_shape": {"name": "Gorden_Suite_AddedShape", "shape_type": 1},
            "add_picture": {"name": "Gorden_Suite_AddedPicture", "shape_types": [11, 13]},
            "group": {"name": "Gorden_Suite_CreatedGroup", "children": ["Gorden_Suite_Group_A", "Gorden_Suite_Group_B"]},
            "ungroup": {"absent": "Gorden_Suite_ExistingGroup", "children": ["Gorden_Suite_Ungroup_A", "Gorden_Suite_Ungroup_B"]},
        },
    }


def _fixture_content_identity(path: Path) -> dict[str, Any]:
    fingerprint = powerpoint._fingerprint(path)
    return {"sha256": fingerprint.sha256, "size": fingerprint.size}


def _fixture_suite_id(manifest: Mapping[str, Any]) -> str:
    """Digest only immutable fixture schema, graph, names, and file bytes."""
    payload = {
        "schema_version": manifest.get("schema_version"),
        "scope": manifest.get("scope"),
        "files": manifest.get("files"),
        "expected": manifest.get("expected"),
    }
    return _sha256_bytes(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


_FIXTURE_FILE_NAMES = frozenset(
    {
        PHASE0_PRIMARY_FIXTURE,
        PHASE0_GROUP_FIXTURE,
        PHASE0_PICTURE_FIXTURE,
        PPAM_PICTURE_ASSET,
        PPAM_BASE_FIXTURE,
        PPAM_GROUP_FIXTURE,
    }
)


def build_fixture_bundle(output_dir: str | os.PathLike[str]) -> dict[str, Any]:
    """Build deterministic-content disposable fixtures without contacting Office."""

    try:
        from PIL import Image
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
        from pptx.util import Inches, Pt
    except ImportError as exc:  # pragma: no cover - environment audit surface
        raise PPAMFailure("fixture_dependencies_missing", "python-pptx and Pillow are required for fixture preparation.") from exc

    root = Path(output_dir).expanduser().resolve()
    if root.exists():
        if root.is_symlink() or not root.is_dir() or any(root.iterdir()):
            raise PPAMFailure("fixture_root_not_empty", "Fixture output must be a new or empty non-symlink directory.")
    else:
        root.mkdir(parents=True, mode=0o700)
    os.chmod(root, 0o700)

    asset_path = root / PPAM_PICTURE_ASSET
    image = Image.new("RGB", (800, 600), (34, 102, 153))
    # Four fixed corner blocks make crop/orientation mistakes visually obvious.
    pixels = image.load()
    for y in range(600):
        for x in range(800):
            if x < 80 and y < 80:
                pixels[x, y] = (220, 45, 45)
            elif x >= 680 and y < 120:
                pixels[x, y] = (45, 180, 75)
            elif x < 120 and y >= 480:
                pixels[x, y] = (245, 190, 30)
            elif x >= 640 and y >= 440:
                pixels[x, y] = (145, 75, 200)
    image.save(asset_path, format="PNG", optimize=False)

    primary = Presentation()
    primary.slide_width = Inches(13.333333)
    primary.slide_height = Inches(7.5)
    slide = primary.slides.add_slide(primary.slide_layouts[6])
    card = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1.4))
    card.name = powerpoint.PHASE0_PRIMARY_SHAPE_NAME
    card.text_frame.text = "Gorden Phase 0 16.112.1"
    run = card.text_frame.paragraphs[0].runs[0]
    run.font.name = "Arial"
    run.font.size = Pt(24)
    run.font.bold = True
    run.font.color.rgb = RGBColor(255, 255, 255)
    card.fill.solid()
    card.fill.fore_color.rgb = RGBColor(32, 66, 115)
    card.line.color.rgb = RGBColor(241, 159, 46)
    _save_presentation_exclusive(primary, root / PHASE0_PRIMARY_FIXTURE)

    group_deck = Presentation()
    group_deck.slide_width = Inches(13.333333)
    group_deck.slide_height = Inches(7.5)
    slide = group_deck.slides.add_slide(group_deck.slide_layouts[6])
    group_a = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.RECTANGLE, Inches(1), Inches(1.5), Inches(3), Inches(2))
    group_a.name = "Gorden_Phase0_GroupChild_A"
    group_a.text = "Child A"
    group_b = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.OVAL, Inches(5), Inches(2), Inches(2.5), Inches(2.5))
    group_b.name = "Gorden_Phase0_GroupChild_B"
    group_b.text = "Child B"
    grouped = slide.shapes.add_group_shape([group_a, group_b])
    grouped.name = powerpoint.PHASE0_GROUP_SHAPE_NAME
    _save_presentation_exclusive(group_deck, root / PHASE0_GROUP_FIXTURE)

    picture_deck = Presentation()
    picture_deck.slide_width = Inches(13.333333)
    picture_deck.slide_height = Inches(7.5)
    slide = picture_deck.slides.add_slide(picture_deck.slide_layouts[6])
    picture = slide.shapes.add_picture(str(asset_path), Inches(2), Inches(1.25), width=Inches(8), height=Inches(4.5))
    picture.name = "Gorden_Phase0_Picture"
    picture.crop_left = 0.10
    picture.crop_top = 0.20
    picture.crop_right = 0.15
    picture.crop_bottom = 0.05
    _save_presentation_exclusive(picture_deck, root / PHASE0_PICTURE_FIXTURE)

    suite_base = Presentation()
    suite_base.slide_width = Inches(13.333333)
    suite_base.slide_height = Inches(7.5)
    slide = suite_base.slides.add_slide(suite_base.slide_layouts[6])
    shape_a = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.RECTANGLE, Inches(1), Inches(1), Inches(2), Inches(1.3))
    shape_a.name = "Gorden_Suite_Group_A"
    shape_a.text = "A"
    shape_b = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.OVAL, Inches(4), Inches(1.2), Inches(2), Inches(1.6))
    shape_b.name = "Gorden_Suite_Group_B"
    shape_b.text = "B"
    _save_presentation_exclusive(suite_base, root / PPAM_BASE_FIXTURE)

    suite_group = Presentation()
    suite_group.slide_width = Inches(13.333333)
    suite_group.slide_height = Inches(7.5)
    slide = suite_group.slides.add_slide(suite_group.slide_layouts[6])
    child_a = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.RECTANGLE, Inches(1), Inches(1), Inches(2), Inches(1.3))
    child_a.name = "Gorden_Suite_Ungroup_A"
    child_a.text = "A"
    child_b = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.OVAL, Inches(4), Inches(1.2), Inches(2), Inches(1.6))
    child_b.name = "Gorden_Suite_Ungroup_B"
    existing_group = slide.shapes.add_group_shape([child_a, child_b])
    existing_group.name = "Gorden_Suite_ExistingGroup"
    _save_presentation_exclusive(suite_group, root / PPAM_GROUP_FIXTURE)

    expected = _fixture_expected_graph()
    files = {}
    for path in sorted(root.iterdir(), key=lambda item: item.name):
        if path.is_file() and path.name != "fixture-manifest.json":
            files[path.name] = _fixture_content_identity(path)
    manifest = {
        "schema_version": "powerpoint-release-fixture-bundle.v1",
        "scope": "controller_owned_disposable_fixture_only",
        "files": files,
        "expected": expected,
    }
    manifest["suite_id"] = _fixture_suite_id(manifest)
    manifest_path = root / "fixture-manifest.json"
    _write_json_exclusive(manifest_path, manifest)
    return {**manifest, "status": "prepared", "manifest_path": str(manifest_path)}


def _load_fixture_manifest(fixture_dir: str | os.PathLike[str]) -> tuple[Path, dict[str, Any]]:
    root = _safe_existing_directory(Path(fixture_dir))
    manifest = _load_json(root / "fixture-manifest.json", "powerpoint-release-fixture-bundle.v1")
    if set(manifest) != {"schema_version", "scope", "files", "expected", "suite_id"}:
        raise PPAMFailure("fixture_manifest_invalid", "Fixture manifest fields are not exact.")
    if manifest.get("scope") != "controller_owned_disposable_fixture_only" or manifest.get("expected") != _fixture_expected_graph():
        raise PPAMFailure("fixture_manifest_invalid", "Fixture manifest graph is not the allowlisted disposable suite.")
    files = manifest.get("files")
    if not isinstance(files, dict) or set(files) != _FIXTURE_FILE_NAMES:
        raise PPAMFailure("fixture_manifest_invalid", "Fixture manifest filenames are not the exact allowlist.")
    listing = {item.name for item in root.iterdir()}
    if listing != set(_FIXTURE_FILE_NAMES) | {"fixture-manifest.json"}:
        raise PPAMFailure("fixture_tree_mismatch", "Fixture directory contains a missing, renamed, or extra entry.")
    for name, evidence in files.items():
        path = _regular_file(root / name, expected_name=name)
        if not isinstance(evidence, dict) or set(evidence) != {"sha256", "size"}:
            raise PPAMFailure("fixture_manifest_invalid", "Fixture content identity must contain only SHA-256 and size.", file=name)
        observed = _fixture_content_identity(path)
        if observed != evidence:
            raise PPAMFailure("fixture_identity_mismatch", "Fixture bundle changed after preparation.", file=name)
    if not isinstance(manifest.get("suite_id"), str) or manifest["suite_id"] != _fixture_suite_id(manifest):
        raise PPAMFailure("fixture_suite_id_mismatch", "Fixture suite identifier does not bind the current content manifest.")
    return root, manifest


def _result_file_payload(path: str | os.PathLike[str]) -> tuple[Path, dict[str, Any], str]:
    """Bounded no-follow read of one immutable controller result."""
    result_path = _regular_file(path)
    before = os.lstat(result_path)
    if before.st_uid != os.getuid() or stat.S_IMODE(before.st_mode) != 0o400 or before.st_size > MAX_PHASE0_RESULT_BYTES:
        raise PPAMFailure("phase0_result_permissions_invalid", "Phase 0 result must be a bounded owner mode-0400 file.", path=str(result_path))
    fd: int | None = None
    try:
        fd = os.open(result_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        opened = os.fstat(fd)
        if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns):
            raise PPAMFailure("phase0_result_changed", "Phase 0 result changed while opening.", path=str(result_path))
        data = os.read(fd, MAX_PHASE0_RESULT_BYTES + 1)
        if len(data) != opened.st_size or len(data) > MAX_PHASE0_RESULT_BYTES:
            raise PPAMFailure("phase0_result_changed", "Phase 0 result changed while reading.", path=str(result_path))
        payload = json.loads(data.decode("utf-8"))
        digest = _sha256_bytes(data)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PPAMFailure("phase0_result_invalid", "Phase 0 result is not valid UTF-8 JSON.", path=str(result_path)) from exc
    finally:
        if fd is not None:
            os.close(fd)
    after = os.lstat(result_path)
    if (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) or not isinstance(payload, dict):
        raise PPAMFailure("phase0_result_changed", "Phase 0 result changed while being recorded.", path=str(result_path))
    return result_path, payload, digest


def _require_exact_identity(value: Any, expected: Mapping[str, Any], *, label: str) -> None:
    fields = {"sha256", "size", "mtime_ns", "ctime_ns", "device", "inode"}
    if not isinstance(value, Mapping) or set(value) != fields:
        raise PPAMFailure("phase0_identity_invalid", "Phase 0 result lacks a complete file identity.", label=label)
    if value.get("sha256") != expected["sha256"] or value.get("size") != expected["size"]:
        raise PPAMFailure("phase0_fixture_stale", "Phase 0 result does not bind the current fixture bytes.", label=label)
    if not all(isinstance(value.get(field), int) and not isinstance(value.get(field), bool) and value[field] >= 0 for field in fields - {"sha256"}):
        raise PPAMFailure("phase0_identity_invalid", "Phase 0 result has an invalid runtime file identity.", label=label)
    if not isinstance(value.get("sha256"), str) or re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is None:
        raise PPAMFailure("phase0_identity_invalid", "Phase 0 result has an invalid SHA-256 identity.", label=label)


def _require_unchanged_identity(before: Any, after: Any, expected: Mapping[str, Any], *, label: str) -> None:
    _require_exact_identity(before, expected, label=f"{label}_before")
    _require_exact_identity(after, expected, label=f"{label}_after")
    if dict(before) != dict(after):
        raise PPAMFailure("phase0_source_mutated", "Phase 0 source or staging identity changed in-session.", label=label)


def _require_staged_identity(before: Any, after: Any, expected: Mapping[str, Any], *, metadata_only: Any, content_or_mtime: Any, label: str) -> None:
    """Allow only the adapter's documented ctime-only metadata observation."""
    _require_exact_identity(before, expected, label=f"{label}_before")
    _require_exact_identity(after, expected, label=f"{label}_after")
    content_changed = any(before[field] != after[field] for field in ("sha256", "size", "mtime_ns"))
    object_swapped = any(before[field] != after[field] for field in ("device", "inode"))
    ctime_changed = before["ctime_ns"] != after["ctime_ns"]
    if content_or_mtime is not False or content_changed or object_swapped or metadata_only is not ctime_changed:
        raise PPAMFailure("phase0_staging_mutated", "Phase 0 staging may differ only by a documented ctime change.", label=label)


def _require_cleanup(value: Any, *, host_version: str, fingerprint: str, label: str) -> None:
    if not isinstance(value, Mapping):
        raise PPAMFailure("phase0_cleanup_missing", "Phase 0 result lacks exact-path cleanup evidence.", label=label)
    if value.get("schema_version") != "powerpoint-cleanup.v1" or value.get("host") != "powerpoint" or value.get("session_removed") is not True:
        raise PPAMFailure("phase0_cleanup_invalid", "Phase 0 cleanup did not safely close and remove its private session.", label=label)
    status = value.get("status")
    if status == "not_running" and label == "close":
        sparse_keys = {"schema_version", "host", "status", "staged_path", "cleanup_attempted", "session_removed"}
        if set(value) != sparse_keys or value.get("cleanup_attempted") is not False:
            raise PPAMFailure("phase0_cleanup_invalid", "Close-stage not-running cleanup must use the exact documented sparse shape.", label=label)
    elif status in {"closed", "not_open"}:
        required_count = {0, 1} if status == "closed" else {0}
        if (
            value.get("cleanup_attempted") is not True
            or value.get("close_request_count") not in required_count
            or value.get("os_release_observed") is not True
            or not isinstance(value.get("release_attempts"), int) or isinstance(value.get("release_attempts"), bool) or value["release_attempts"] < 0
            or not isinstance(value.get("release_wait_ms"), int) or isinstance(value.get("release_wait_ms"), bool) or value["release_wait_ms"] < 0
            or value.get("host_version") != host_version
            or value.get("capability_fingerprint") != fingerprint
        ):
            raise PPAMFailure("phase0_cleanup_invalid", "Phase 0 cleanup did not satisfy its exact lifecycle contract.", label=label)
    else:
        raise PPAMFailure("phase0_cleanup_invalid", "Phase 0 cleanup status is not valid for this stage.", label=label)
    try:
        powerpoint._validate_cleanup_staged_path(value.get("staged_path"), home=Path.home())
    except (powerpoint.AdapterFailure, TypeError) as exc:
        raise PPAMFailure("phase0_cleanup_invalid", "Phase 0 cleanup path is not one exact private session path.", label=label) from exc


def _require_evidence_only_flags(value: Mapping[str, Any], *, label: str) -> None:
    for field in ("unlocks_capability", "runtime_ready", "functional_capabilities_verified", "production_ready"):
        if value.get(field) is not False:
            raise PPAMFailure("phase0_evidence_flags_invalid", "Phase 0 evidence must remain evidence-only.", label=label, field=field)


def _result_host_binding(value: Mapping[str, Any], *, label: str) -> tuple[str, str, str]:
    version = value.get("host_version")
    build = value.get("build")
    fingerprint = value.get("capability_fingerprint")
    if (
        not isinstance(version, str) or not version.strip()
        or not isinstance(build, str) or not build.strip()
        or not isinstance(fingerprint, str) or re.fullmatch(r"[0-9a-f]{64}", fingerprint) is None
        or value.get("host") != "powerpoint" or value.get("backend_id") != powerpoint.BACKEND_ID
    ):
        raise PPAMFailure("phase0_host_binding_invalid", "Phase 0 result lacks one exact PowerPoint host/version/build/fingerprint binding.", label=label)
    return version, build, fingerprint


def _validate_phase0_stage_result(value: Mapping[str, Any], *, primary: Mapping[str, Any], group: Mapping[str, Any]) -> tuple[str, tuple[str, str, str]]:
    if (
        value.get("schema_version") != "powerpoint-phase0-probe.v1"
        or value.get("status") != "evidence_only"
        or value.get("scope") != "disposable_fixture_only"
        or value.get("functional_capability_unlocked") is not False
    ):
        raise PPAMFailure("phase0_stage_result_invalid", "Result is not one controller-produced evidence-only Phase 0 stage.")
    binding = _result_host_binding(value, label="stage")
    version, _, fingerprint = binding
    if value.get("fixture_sha256") != primary["sha256"] or value.get("group_fixture_sha256") != group["sha256"]:
        raise PPAMFailure("phase0_fixture_stale", "Phase 0 stage references stale fixture hashes.")
    _require_unchanged_identity(value.get("source_identity_before"), value.get("source_identity_after"), primary, label="primary_source")
    _require_unchanged_identity(value.get("group_source_identity_before"), value.get("group_source_identity_after"), group, label="group_source")
    _require_evidence_only_flags(value, label="stage")
    requested = value.get("stages_requested")
    stages = value.get("stages")
    if not isinstance(requested, list) or len(requested) != 1 or requested[0] not in powerpoint.PHASE0_STAGE_SET or not isinstance(stages, list) or len(stages) != 1:
        raise PPAMFailure("phase0_stage_result_invalid", "Phase 0 stage result must contain one allowlisted stage.")
    stage = requested[0]
    detail = stages[0]
    staged_expected = group if stage == "group" else primary
    if (
        not isinstance(detail, Mapping)
        or detail.get("stage") != stage
        or detail.get("status") != "observed"
        or detail.get("marker") != {"start": stage, "pass": stage}
        or detail.get("response_schema_valid") is not True
        or detail.get("implicit_save_observed") is not False
        or detail.get("content_or_mtime_save_observed") is not False
    ):
        raise PPAMFailure("phase0_stage_result_invalid", "Phase 0 stage did not complete its fixed controller checks.", stage=stage)
    _require_staged_identity(detail.get("staged_before"), detail.get("staged_after"), staged_expected, metadata_only=detail.get("metadata_only_mutation_observed"), content_or_mtime=detail.get("content_or_mtime_save_observed"), label=f"{stage}_staging")
    _require_cleanup(detail.get("cleanup"), host_version=version, fingerprint=fingerprint, label=stage)
    return stage, binding


def _validate_phase0_snapshot_result(value: Mapping[str, Any], *, primary: Mapping[str, Any], group: Mapping[str, Any], picture: Mapping[str, Any]) -> tuple[str, tuple[str, str, str]]:
    kind = value.get("kind")
    if kind not in {"group", "picture"} or value.get("schema_version") != "powerpoint-phase0-snapshot-evidence.v1" or value.get("status") != "evidence_only_passed":
        raise PPAMFailure("phase0_snapshot_result_invalid", "Result is not one controller-produced Phase 0 snapshot.")
    binding = _result_host_binding(value, label=f"snapshot_{kind}")
    version, _, fingerprint = binding
    expected_fixture = group if kind == "group" else picture
    _require_unchanged_identity(value.get("fixture_identity_before"), value.get("fixture_identity_after"), expected_fixture, label=f"{kind}_fixture")
    _require_cleanup(value.get("cleanup"), host_version=version, fingerprint=fingerprint, label=f"snapshot_{kind}")
    _require_evidence_only_flags(value, label=f"snapshot_{kind}")
    _require_staged_identity(value.get("staged_identity_before"), value.get("staged_identity_after"), expected_fixture, metadata_only=value.get("metadata_only_mutation_observed"), content_or_mtime=value.get("content_or_mtime_save_observed"), label=f"snapshot_{kind}_staging")
    snapshot = value.get("snapshot")
    if not isinstance(snapshot, Mapping):
        raise PPAMFailure("phase0_snapshot_result_invalid", "Phase 0 snapshot payload is missing.", kind=kind)
    validation = PowerPointPPAMController._validate_phase0_snapshot(kind, snapshot)
    if value.get("validation") != validation:
        raise PPAMFailure("phase0_snapshot_validation_mismatch", "Phase 0 snapshot validation does not match its native graph or crop evidence.", kind=kind)
    return str(kind), binding


def _phase0_run_digest(value: Mapping[str, Any]) -> str:
    return _canonical_receipt_digest(value, "run_receipt_sha256")


def _phase0_run_root(path: str | os.PathLike[str]) -> Path:
    try:
        candidate = Path(path)
    except TypeError as exc:
        raise PPAMFailure("phase0_run_invalid", "Phase 0 evidence requires one controller-owned result run directory.") from exc
    root = _safe_existing_directory(candidate, require_private_owner=True)
    if not re.fullmatch(r"phase0-run-[0-9a-f]{32}", root.name):
        raise PPAMFailure("phase0_run_invalid", "Phase 0 result run must have a controller-generated random identifier.")
    return root


def _load_phase0_run_receipt(run_dir: str | os.PathLike[str], *, sealed: bool | None = None) -> tuple[Path, dict[str, Any]]:
    root = _phase0_run_root(run_dir)
    receipt_path = _regular_file(root / "phase0-run-receipt.json", expected_name="phase0-run-receipt.json")
    info = os.lstat(receipt_path)
    expected_mode = 0o400 if sealed is True else 0o600 if sealed is False else stat.S_IMODE(info.st_mode)
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != expected_mode or info.st_size > MAX_PHASE0_RESULT_BYTES:
        raise PPAMFailure("phase0_run_receipt_invalid", "Phase 0 run receipt owner, mode, or size is invalid.")
    _, receipt, _ = _result_file_payload(receipt_path) if expected_mode == 0o400 else (receipt_path, None, None)
    if expected_mode == 0o600:
        fd: int | None = None
        try:
            before = os.lstat(receipt_path)
            fd = os.open(receipt_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            opened = os.fstat(fd)
            if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns):
                raise PPAMFailure("phase0_run_receipt_invalid", "Phase 0 run receipt changed while opening.")
            data = os.read(fd, MAX_PHASE0_RESULT_BYTES + 1)
            if len(data) != opened.st_size or len(data) > MAX_PHASE0_RESULT_BYTES:
                raise PPAMFailure("phase0_run_receipt_invalid", "Phase 0 run receipt changed while reading.")
            receipt = json.loads(data.decode("utf-8"))
            after = os.lstat(receipt_path)
            if (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns):
                raise PPAMFailure("phase0_run_receipt_invalid", "Phase 0 run receipt changed while reading.")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PPAMFailure("phase0_run_receipt_invalid", "Phase 0 run receipt is not valid JSON.") from exc
        finally:
            if fd is not None:
                os.close(fd)
    if not isinstance(receipt, dict) or receipt.get("schema_version") != PHASE0_RESULT_RUN_SCHEMA or receipt.get("run_receipt_sha256") != _phase0_run_digest(receipt):
        raise PPAMFailure("phase0_run_receipt_invalid", "Phase 0 run receipt is not hash-bound.")
    if receipt.get("run_id") != root.name.removeprefix("phase0-run-"):
        raise PPAMFailure("phase0_run_receipt_invalid", "Phase 0 run receipt does not bind its directory.")
    return root, receipt


def _prepare_phase0_result_run(
    fixture_dir: str | os.PathLike[str],
    result_root: str | os.PathLike[str],
    *,
    host_identity: Mapping[str, Any],
) -> dict[str, Any]:
    """Create one private controller-owned result run; does not contact Office."""
    _, manifest = _load_fixture_manifest(fixture_dir)
    version = host_identity.get("host_version")
    build = host_identity.get("build")
    fingerprint = host_identity.get("capability_fingerprint")
    if not isinstance(version, str) or not isinstance(build, str) or not isinstance(fingerprint, str) or re.fullmatch(r"[0-9a-f]{64}", fingerprint) is None:
        raise PPAMFailure("phase0_host_binding_invalid", "Phase 0 run requires one exact host version/build/fingerprint.")
    parent = Path(result_root)
    if not parent.exists():
        parent.mkdir(parents=True, mode=0o700)
    parent = _safe_existing_directory(parent, require_private_owner=True)
    run_id = uuid.uuid4().hex
    run_dir = parent / f"phase0-run-{run_id}"
    _create_mode_0700(run_dir)
    receipt = {
        "schema_version": PHASE0_RESULT_RUN_SCHEMA,
        "run_id": run_id,
        "fixture_manifest_schema_version": manifest["schema_version"],
        "fixture_suite_id": manifest["suite_id"],
        "fixture_content": manifest["files"],
        "host_identity": {"host_version": version, "build": build, "capability_fingerprint": fingerprint},
        "expected_labels": [*(f"stage-{stage}" for stage in powerpoint.PHASE0_STAGES), "snapshot-group", "snapshot-picture"],
        "challenges": {label: uuid.uuid4().hex for label in [*(f"stage-{stage}" for stage in powerpoint.PHASE0_STAGES), "snapshot-group", "snapshot-picture"]},
        "results": {},
        "sealed": False,
    }
    receipt["run_receipt_sha256"] = _phase0_run_digest(receipt)
    _write_json_exclusive(run_dir / "phase0-run-receipt.json", receipt)
    return {"run_dir": str(run_dir), "run_id": run_id, "fixture_suite_id": manifest["suite_id"], "run_receipt_sha256": receipt["run_receipt_sha256"]}


def _write_phase0_result(run_dir: str | os.PathLike[str], label: str, result: Mapping[str, Any], *, capability: object, expected_capability: object) -> Path:
    """Write one direct-child immutable controller result and bind it into its run receipt."""
    if capability is not expected_capability:
        raise PPAMFailure("phase0_writer_capability_invalid", "Only the active controller may write a Phase 0 result.")
    root, receipt = _load_phase0_run_receipt(run_dir, sealed=False)
    expected_labels = receipt.get("expected_labels")
    if not isinstance(expected_labels, list) or label not in expected_labels or not re.fullmatch(r"(?:stage-[a-z_]+|snapshot-(?:group|picture))", label):
        raise PPAMFailure("phase0_result_label_invalid", "Phase 0 result label is not allowlisted.")
    results = receipt.get("results")
    if not isinstance(results, dict) or label in results:
        raise PPAMFailure("phase0_result_duplicate", "Phase 0 result label was already recorded.", label=label)
    challenges = receipt.get("challenges")
    challenge = challenges.get(label) if isinstance(challenges, dict) else None
    if not isinstance(challenge, str) or re.fullmatch(r"[0-9a-f]{32}", challenge) is None:
        raise PPAMFailure("phase0_challenge_invalid", "Phase 0 result challenge is missing or invalid.", label=label)
    payload = dict(result)
    identity = receipt["host_identity"]
    for field, expected in identity.items():
        if payload.get(field) != expected:
            raise PPAMFailure("phase0_host_binding_mismatch", "Controller result does not bind the run host identity.", field=field)
    payload.update({
        "controller_result_schema_version": PHASE0_RESULT_RUN_SCHEMA,
        "controller_run_id": receipt["run_id"],
        "fixture_suite_id": receipt["fixture_suite_id"],
        "result_label": label,
        "result_challenge": challenge,
    })
    filename = f"{label}.json"
    destination = root / filename
    _write_json_exclusive(destination, payload)
    os.chmod(destination, 0o400)
    _, _, digest = _result_file_payload(destination)
    results[label] = {"label": label, "filename": filename, "sha256": digest, "challenge": challenge}
    receipt["run_receipt_sha256"] = _phase0_run_digest(receipt)
    encoded = (json.dumps(receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    receipt_path = root / "phase0-run-receipt.json"
    before = os.lstat(receipt_path)
    fd = os.open(receipt_path, os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(fd)
        if (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns):
            raise PPAMFailure("phase0_run_receipt_invalid", "Phase 0 run receipt changed before update.")
        os.ftruncate(fd, 0)
        os.write(fd, encoded)
        os.fsync(fd)
    finally:
        os.close(fd)
    if set(results) == set(expected_labels):
        receipt["sealed"] = True
        receipt["run_receipt_sha256"] = _phase0_run_digest(receipt)
        final_payload = (json.dumps(receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        fd = os.open(receipt_path, os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            os.ftruncate(fd, 0)
            os.write(fd, final_payload)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.chmod(receipt_path, 0o400)
    return destination


def record_phase0_evidence(
    fixture_dir: str | os.PathLike[str],
    result_run: str | os.PathLike[str],
    *,
    output_dir: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """Freeze complete, current, controller-produced Phase 0 evidence only.

    This function deliberately consumes result files rather than status strings.
    Every host call must have supplied its own full source/staging identity,
    cleanup proof, and host binding before a content-addressed evidence file is
    emitted.  It never contacts PowerPoint.
    """
    root, fixture_manifest = _load_fixture_manifest(fixture_dir)
    run_root, run_receipt = _load_phase0_run_receipt(result_run, sealed=True)
    if run_receipt.get("sealed") is not True or run_receipt.get("fixture_manifest_schema_version") != fixture_manifest["schema_version"] or run_receipt.get("fixture_suite_id") != fixture_manifest["suite_id"] or run_receipt.get("fixture_content") != fixture_manifest["files"]:
        raise PPAMFailure("phase0_run_receipt_invalid", "Phase 0 run receipt is not bound to the current fixture suite.")
    expected_labels = [*(f"stage-{stage}" for stage in powerpoint.PHASE0_STAGES), "snapshot-group", "snapshot-picture"]
    registered_results = run_receipt.get("results")
    if not isinstance(registered_results, dict) or set(registered_results) != set(expected_labels):
        raise PPAMFailure("phase0_results_incomplete", "Phase 0 run receipt lacks a complete direct-child result set.")
    primary = fixture_manifest["files"][PHASE0_PRIMARY_FIXTURE]
    group = fixture_manifest["files"][PHASE0_GROUP_FIXTURE]
    picture = fixture_manifest["files"][PHASE0_PICTURE_FIXTURE]
    stage_records: dict[str, dict[str, Any]] = {}
    snapshot_records: dict[str, dict[str, Any]] = {}
    bindings: list[tuple[str, str, str]] = []
    for label in expected_labels:
        entry = registered_results[label]
        challenges = run_receipt.get("challenges")
        expected_challenge = challenges.get(label) if isinstance(challenges, Mapping) else None
        if not isinstance(entry, Mapping) or entry.get("label") != label or entry.get("filename") != f"{label}.json" or not isinstance(entry.get("sha256"), str) or entry.get("challenge") != expected_challenge or not isinstance(expected_challenge, str):
            raise PPAMFailure("phase0_run_receipt_invalid", "Phase 0 run receipt result binding is invalid.", label=label)
        path = _regular_file(run_root / str(entry["filename"]), expected_name=str(entry["filename"]))
        if path.parent != run_root:
            raise PPAMFailure("phase0_result_path_invalid", "Phase 0 result must be a direct child of its controller run.", label=label)
        path, payload, digest = _result_file_payload(path)
        if digest != entry["sha256"] or payload.get("controller_result_schema_version") != PHASE0_RESULT_RUN_SCHEMA or payload.get("controller_run_id") != run_receipt["run_id"] or payload.get("fixture_suite_id") != fixture_manifest["suite_id"] or payload.get("result_label") != label or payload.get("result_challenge") != expected_challenge:
            raise PPAMFailure("phase0_result_provenance_invalid", "Phase 0 result is not receipt-bound controller output.", label=label)
        record = {"result_sha256": digest, "result": payload}
        if payload.get("schema_version") == "powerpoint-phase0-probe.v1":
            stage, binding = _validate_phase0_stage_result(payload, primary=primary, group=group)
            if stage in stage_records:
                raise PPAMFailure("phase0_stage_duplicate", "Phase 0 evidence contains a duplicate base stage.", stage=stage)
            stage_records[stage] = record
        elif payload.get("schema_version") == "powerpoint-phase0-snapshot-evidence.v1":
            kind, binding = _validate_phase0_snapshot_result(payload, primary=primary, group=group, picture=picture)
            if kind in snapshot_records:
                raise PPAMFailure("phase0_snapshot_duplicate", "Phase 0 evidence contains a duplicate snapshot kind.", kind=kind)
            snapshot_records[kind] = record
        else:
            raise PPAMFailure("phase0_result_schema_invalid", "Phase 0 recorder accepts only controller-produced stage or snapshot result schemas.", path=str(path))
        bindings.append(binding)
    if set(stage_records) != set(powerpoint.PHASE0_STAGES) or set(snapshot_records) != {"group", "picture"}:
        raise PPAMFailure("phase0_results_incomplete", "Phase 0 evidence is missing a required stage or snapshot.")
    if len(set(bindings)) != 1:
        raise PPAMFailure("phase0_host_binding_mismatch", "Phase 0 evidence mixes host versions, builds, or capability fingerprints.")
    host_version, build, capability_fingerprint = bindings[0]
    evidence = {
        "schema_version": PHASE0_FINAL_EVIDENCE_SCHEMA,
        "scope": "controller_owned_disposable_fixtures_only",
        "status": "evidence_only_passed",
        "host": "powerpoint",
        "backend_id": powerpoint.BACKEND_ID,
        "host_identity": {"host_version": host_version, "build": build, "capability_fingerprint": capability_fingerprint},
        "fixture_manifest_schema_version": fixture_manifest["schema_version"],
        "fixture_suite_id": fixture_manifest["suite_id"],
        "fixture_content": fixture_manifest["files"],
        "base_stages": {stage: stage_records[stage] for stage in powerpoint.PHASE0_STAGES},
        "snapshots": {kind: snapshot_records[kind] for kind in ("group", "picture")},
        "unlocks_capability": False,
        "runtime_ready": False,
        "functional_capabilities_verified": False,
        "functional_evidence_schema_version": None,
        "functional_evidence_suite_id": None,
        "functional_evidence_sha256": None,
    }
    encoded = (json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    digest = _sha256_bytes(encoded)
    destination_root = _safe_existing_directory(Path(output_dir) if output_dir is not None else _SOURCE_PATH.parent)
    destination = destination_root / f"powerpoint-phase0-evidence-{digest}.json"
    if destination.exists():
        existing = _regular_file(destination, expected_name=destination.name)
        if existing.read_bytes() != encoded:
            raise PPAMFailure("phase0_evidence_collision", "Content-addressed Phase 0 evidence path contains different bytes.", path=str(destination))
    else:
        _write_json_exclusive(destination, evidence)
    os.chmod(destination, 0o400)
    return {
        "schema_version": PHASE0_FINAL_EVIDENCE_SCHEMA,
        "status": "evidence_only_passed",
        "evidence_path": str(destination),
        "evidence_sha256": digest,
        "fixture_suite_id": fixture_manifest["suite_id"],
        "host_version": host_version,
        "build": build,
        "capability_fingerprint": capability_fingerprint,
        "unlocks_capability": False,
        "runtime_ready": False,
        "functional_capabilities_verified": False,
    }


def _load_compile_request_strict(path: str | os.PathLike[str], home: Path) -> tuple[Path, dict[str, Any]]:
    request_path, request = _load_private_receipt(
        path,
        expected_name="compile-request.json",
        expected_schema=COMPILE_REQUEST_SCHEMA,
        digest_field="request_sha256",
        home=home,
        exact_keys=COMPILE_REQUEST_KEYS,
    )
    session = request_path.parent
    if Path(str(request["session_dir"])) != session:
        raise PPAMFailure("compile_session_invalid", "Compile request session path is not exact.")
    source = _regular_file(str(request["source_path"]), expected_name=VBA_SOURCE_FILE_NAME)
    if source.parent != session or _sha256(source) != VBA_SOURCE_SHA256 or request["source_sha256"] != VBA_SOURCE_SHA256:
        raise PPAMFailure("compile_source_copy_invalid", "Compile request source copy is not the reviewed bytes.")
    if Path(str(request["compiled_ppam_path"])).parent != session or Path(str(request["compiled_ppam_path"])).name != PPAM_FILE_NAME:
        raise PPAMFailure("compile_output_path_mismatch", "Compile request PPAM output path is not exact.")
    if Path(str(request["exported_bas_path"])).parent != session or Path(str(request["exported_bas_path"])).name != "exported-" + VBA_SOURCE_FILE_NAME:
        raise PPAMFailure("compile_output_path_mismatch", "Compile request exported source path is not exact.")
    return request_path, request


def _load_artifact_receipt_strict(path: str | os.PathLike[str], home: Path) -> tuple[Path, dict[str, Any]]:
    receipt_path, receipt = _load_private_receipt(
        path,
        expected_name="artifact-receipt.json",
        expected_schema=ARTIFACT_RECEIPT_SCHEMA,
        digest_field="receipt_sha256",
        home=home,
        exact_keys=ARTIFACT_RECEIPT_KEYS,
    )
    session = receipt_path.parent
    if Path(str(receipt["session_dir"])) != session:
        raise PPAMFailure("artifact_session_invalid", "Artifact receipt session path is not exact.")
    request_path, request = _load_compile_request_strict(session / "compile-request.json", home)
    if request_path.parent != session or receipt["request_sha256"] != request["request_sha256"]:
        raise PPAMFailure("compile_request_link_mismatch", "Artifact receipt is not bound to the exact compile request.")
    approved_authority = _require_current_vba_audit_authority(request.get("vba_audit_tool_authority"))
    artifact = _regular_file(str(receipt["artifact_path"]), expected_name=PPAM_FILE_NAME)
    exported = _regular_file(str(receipt["exported_bas_path"]), expected_name="exported-" + VBA_SOURCE_FILE_NAME)
    if artifact.parent != session or exported.parent != session:
        raise PPAMFailure("artifact_path_mismatch", "Artifact receipt paths are not direct private-session children.")
    if _sha256(exported) != VBA_SOURCE_SHA256 or receipt["exported_bas_sha256"] != VBA_SOURCE_SHA256:
        raise PPAMFailure("exported_source_hash_mismatch", "Artifact exported source changed after admission.")
    package = _inspect_ppam_package(artifact)
    if package != receipt["artifact"] or package["sha256"] != receipt["artifact"]["sha256"]:
        raise PPAMFailure("artifact_admission_drift", "Compiled PPAM package evidence changed after admission.")
    olevba_evidence = receipt["olevba_evidence"]
    if not isinstance(olevba_evidence, Mapping) or olevba_evidence.get("status") != "passed":
        raise PPAMFailure("olevba_evidence_missing", "Artifact receipt lacks a passing full VBA source audit.")
    rerun = _olevba_audit(artifact, approved_authority)
    if rerun != dict(olevba_evidence):
        raise PPAMFailure("olevba_evidence_drift", "Full VBA source audit evidence changed before installation.")
    if receipt["entrypoints"] != list(REQUIRED_ENTRYPOINTS) or receipt["reviewed_source_sha256"] != VBA_SOURCE_SHA256:
        raise PPAMFailure("artifact_entrypoint_mismatch", "Artifact receipt entrypoint/source binding is invalid.")
    if receipt["signature_verified"] is not False or receipt["production_unlock_permitted"] is not False:
        raise PPAMFailure("artifact_authority_invalid", "Current evidence-only artifact may not claim signing or production authority.")
    return receipt_path, receipt


def _load_install_receipt_strict(path: str | os.PathLike[str], home: Path) -> tuple[Path, dict[str, Any]]:
    if not isinstance(path, (str, os.PathLike)):
        raise PPAMFailure("receipt_path_required", "Rollback requires the immutable controller install receipt path.")
    raw_path = Path(path).expanduser().resolve()
    match = re.fullmatch(r"install-([0-9a-f]{32})\.json", raw_path.name)
    if match is None:
        raise PPAMFailure("install_receipt_name_invalid", "Install receipt name does not bind an action id.")
    receipt_path, receipt = _load_private_receipt(
        raw_path,
        expected_name=raw_path.name,
        expected_schema=INSTALL_RECEIPT_SCHEMA,
        digest_field="receipt_sha256",
        home=home,
        exact_keys=INSTALL_RECEIPT_KEYS,
    )
    if receipt["action_id"] != match.group(1):
        raise PPAMFailure("action_id_mismatch", "Install receipt filename and payload action ids differ.")
    artifact_path, artifact = _load_artifact_receipt_strict(str(receipt["artifact_receipt_path"]), home)
    if artifact_path.parent != receipt_path.parent or receipt["artifact_receipt_sha256"] != artifact["receipt_sha256"]:
        raise PPAMFailure("artifact_receipt_link_mismatch", "Install receipt is not bound to the exact artifact receipt.")
    if receipt["artifact_sha256"] != artifact["artifact"]["sha256"]:
        raise PPAMFailure("artifact_hash_mismatch", "Install receipt artifact hash is invalid.")
    return receipt_path, receipt


def _wait_exact_file_release(path: Path, *, timeout_seconds: float = 30.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    attempts = 0
    while True:
        attempts += 1
        try:
            held = powerpoint._default_file_handle_probe(path)
        except powerpoint.AdapterFailure as exc:
            raise PPAMFailure(exc.code, exc.message, **exc.details) from exc
        if not held:
            return {"released": True, "attempts": attempts, "wait_ms": int((timeout_seconds - max(0.0, deadline - time.monotonic())) * 1000)}
        if time.monotonic() >= deadline:
            raise PPAMFailure("ppam_file_handle_release_timeout", "Disabled PPAM file handle did not release before the fixed timeout.", path=str(path), attempts=attempts)
        time.sleep(0.5)


def _unlink_exact_identity(path: Path, expected: Mapping[str, Any]) -> None:
    parent = _safe_existing_directory(path.parent, require_private_owner=True)
    descriptor = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    leaf_descriptor: int | None = None
    try:
        before = os.stat(path.name, dir_fd=descriptor, follow_symlinks=False)
        if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode):
            raise PPAMFailure("installed_identity_changed", "Installed PPAM leaf is no longer a regular non-symlink.")
        leaf_descriptor = os.open(
            path.name,
            os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0),
            dir_fd=descriptor,
        )
        opened = os.fstat(leaf_descriptor)
        digest = hashlib.sha256()
        while chunk := os.read(leaf_descriptor, 1024 * 1024):
            digest.update(chunk)
        final = os.fstat(leaf_descriptor)
        observed = {
            "sha256": digest.hexdigest(),
            "size": opened.st_size,
            "mtime_ns": opened.st_mtime_ns,
            "ctime_ns": opened.st_ctime_ns,
            "device": opened.st_dev,
            "inode": opened.st_ino,
        }
        after = os.stat(path.name, dir_fd=descriptor, follow_symlinks=False)
        identity = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        if (
            observed != dict(expected)
            or identity(before) != identity(opened)
            or identity(final) != identity(opened)
            or identity(after) != identity(opened)
            or stat.S_ISLNK(after.st_mode)
            or not stat.S_ISREG(after.st_mode)
        ):
            raise PPAMFailure("installed_identity_changed", "Installed PPAM identity changed before exact unlink.", observed=observed, expected=dict(expected))
        os.unlink(path.name, dir_fd=descriptor)
        os.fsync(descriptor)
    finally:
        if leaf_descriptor is not None:
            os.close(leaf_descriptor)
        os.close(descriptor)


class PowerPointPPAMController:
    """Controller for temporary evidence-only PPAM lifecycle operations."""

    def __init__(
        self,
        *,
        home: str | os.PathLike[str] | None = None,
        runner: powerpoint.Runner | Callable[..., Any] | None = None,
        app_path: str | os.PathLike[str] | None = None,
        process_probe: Callable[[], bool] | None = None,
    ) -> None:
        self.home = Path(home).expanduser().resolve() if home is not None else Path.home().resolve()
        self.runner = runner or powerpoint.OsaScriptRunner()
        self.app_path = Path(app_path).expanduser().resolve() if app_path is not None else powerpoint.DEFAULT_APP_PATH
        self.process_probe = process_probe or powerpoint._default_process_probe
        self.adapter = powerpoint.PowerPointAdapter(
            home=self.home,
            runner=self.runner,
            app_path=self.app_path,
            process_probe=self.process_probe,
        )
        self._phase0_writer_capability = object()

    def prepare_phase0_result_run(
        self,
        fixture_dir: str | os.PathLike[str],
        result_root: str | os.PathLike[str],
        *,
        expected_capability_fingerprint: str,
    ) -> dict[str, Any]:
        host = self.adapter.doctor()
        if host.get("status") != "ready" or host.get("capability_fingerprint") != expected_capability_fingerprint:
            raise PPAMFailure("capability_fingerprint_mismatch", "Current static PowerPoint identity does not match the expected fingerprint.")
        return _prepare_phase0_result_run(fixture_dir, result_root, host_identity=host)

    @property
    def install_directory(self) -> Path:
        return self.home / PPAM_ADDINS_RELATIVE

    @property
    def install_path(self) -> Path:
        return self.install_directory / PPAM_FILE_NAME

    def static_plan(self) -> dict[str, Any]:
        try:
            source = _audit_vba_source()
            host = self.adapter.doctor()
            if host.get("status") != "ready":
                raise PPAMFailure("powerpoint_static_gate_failed", "PowerPoint static host gate is not ready.", host=host)
            code, stdout, _ = powerpoint._command_output(
                ["/usr/bin/security", "find-identity", "-v", "-p", "codesigning"],
                timeout=10,
            )
            identity_count = 0
            if code in {0, 1}:
                match = re.search(r"(\d+) valid identities found", stdout)
                identity_count = int(match.group(1)) if match else 0
            extension = _ppam_extension_identity(host)
            macro_preferences = _macro_security_preferences_snapshot(self.home)
            return {
                "schema_version": SCHEMA_VERSION,
                "host": "powerpoint",
                "backend_id": PPAM_BACKEND_ID,
                "status": "ready_for_compile_preparation",
                "checked_at": _utc_now(),
                "apple_events_sent": False,
                "vba_source": source,
                "host_identity": {
                    "host_version": host["host_version"],
                    "build": host["build"],
                    "capability_fingerprint": host["capability_fingerprint"],
                    "team_identifier": host["team_identifier"],
                    "codesign_strict_verified": host["codesign_strict_verified"],
                    "ppam_extension_fingerprint": extension["ppam_extension_fingerprint"],
                },
                "ppam_extension_identity": extension,
                "macro_security_preferences": macro_preferences,
                "install_path": str(self.install_path),
                "codesigning_identity_count": identity_count,
                "signing_blocked": identity_count == 0,
                "runtime_ready": False,
                "functional_capabilities_verified": False,
                "production_unlock_permitted": False,
            }
        except PPAMFailure as exc:
            return _blocked(exc)

    def prepare_compile_request(
        self,
    ) -> dict[str, Any]:
        plan = self.static_plan()
        if plan.get("status") != "ready_for_compile_preparation":
            return plan
        try:
            audit_authority = _load_approved_vba_audit_authority()
            _verify_vba_audit_runtime(audit_authority)
            container_root = self.home / powerpoint.CONTAINER_RELATIVE
            container_root.mkdir(parents=True, exist_ok=True)
            _safe_existing_directory(container_root)
            session = container_root / f"session-{uuid.uuid4().hex}"
            _create_mode_0700(session)
            source_copy = session / VBA_SOURCE_FILE_NAME
            _copy_exclusive(_SOURCE_PATH, source_copy)
            request = {
                "schema_version": COMPILE_REQUEST_SCHEMA,
                "created_at": _utc_now(),
                "scope": "controller_owned_disposable_fixture_only",
                "session_dir": str(session),
                "compiler_presentation_path": str(session / "ppam-compiler.pptm"),
                "source_path": str(source_copy),
                "source_sha256": VBA_SOURCE_SHA256,
                "compiled_ppam_path": str(session / PPAM_FILE_NAME),
                "exported_bas_path": str(session / ("exported-" + VBA_SOURCE_FILE_NAME)),
                "host_identity": plan["host_identity"],
                "signing_blocked": plan["signing_blocked"],
                "macro_security_change_permitted": False,
                "macro_security_observation_scope": "automation_security_property_only",
                "trust_center_verified": False,
                "macro_security_preferences_before": plan["macro_security_preferences"],
                "macro_security_preferences_after": plan["macro_security_preferences"],
                "macro_security_preferences_unchanged": True,
                "vba_audit_tool_authority": audit_authority,
                "customer_documents_permitted": False,
                "production_unlock_permitted": False,
            }
            request_path = session / "compile-request.json"
            request["request_sha256"] = _sha256_bytes(json.dumps(request, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))
            _write_json_exclusive(request_path, request)
            return {**request, "status": "prepared", "request_path": str(request_path)}
        except (OSError, PPAMFailure) as exc:
            if isinstance(exc, PPAMFailure):
                return _blocked(exc)
            return _blocked(PPAMFailure("compile_request_failed", "Could not prepare the private compile request.", errno=exc.errno))

    def admit_compiled_artifact(
        self,
        compile_request: str | os.PathLike[str],
    ) -> dict[str, Any]:
        try:
            request_path, request = _load_private_receipt(
                compile_request,
                expected_name="compile-request.json",
                expected_schema=COMPILE_REQUEST_SCHEMA,
                digest_field="request_sha256",
                home=self.home,
                exact_keys=COMPILE_REQUEST_KEYS,
            )
            approved_authority = _require_current_vba_audit_authority(request.get("vba_audit_tool_authority"))
            host = self.adapter.doctor()
            expected_host = request.get("host_identity") or {}
            for field in ("host_version", "build", "capability_fingerprint"):
                if host.get(field) != expected_host.get(field):
                    raise PPAMFailure("host_changed_since_compile_request", "PowerPoint changed after compile preparation.", field=field)
            current_extension = _ppam_extension_identity(host)["ppam_extension_fingerprint"]
            if current_extension != expected_host.get("ppam_extension_fingerprint"):
                raise PPAMFailure("ppam_extension_changed_since_compile_request", "PPAM extension fingerprint changed after compile preparation.")
            session = request_path.parent
            expected_root = (self.home / powerpoint.CONTAINER_RELATIVE).resolve()
            if Path(str(request.get("session_dir", ""))) != session or session.parent != expected_root:
                raise PPAMFailure("compile_session_invalid", "Compile session is outside the private controller root.")
            source_copy = _regular_file(str(request.get("source_path", "")), expected_name=VBA_SOURCE_FILE_NAME)
            if source_copy.parent != session or _sha256(source_copy) != VBA_SOURCE_SHA256:
                raise PPAMFailure("compile_source_copy_invalid", "Private compile source copy is not the reviewed bytes.")
            ppam = _regular_file(str(request.get("compiled_ppam_path", "")), expected_name=PPAM_FILE_NAME)
            exported = _regular_file(str(request.get("exported_bas_path", "")), expected_name="exported-" + VBA_SOURCE_FILE_NAME)
            if ppam.parent != session or exported.parent != session:
                raise PPAMFailure("compile_output_path_mismatch", "Compile outputs must be direct children of the exact session.")
            if _sha256(exported) != VBA_SOURCE_SHA256:
                raise PPAMFailure("exported_source_hash_mismatch", "Exported compiled module does not match the reviewed VBA source.")
            package = _inspect_ppam_package(ppam)
            olevba = _olevba_audit(ppam, approved_authority)
            receipt = {
                "schema_version": ARTIFACT_RECEIPT_SCHEMA,
                "captured_at": _utc_now(),
                "scope": "temporary_phase0_only",
                "request_sha256": request.get("request_sha256"),
                "session_dir": str(session),
                "artifact_path": str(ppam),
                "artifact": package,
                "exported_bas_path": str(exported),
                "exported_bas_sha256": VBA_SOURCE_SHA256,
                "reviewed_source_sha256": VBA_SOURCE_SHA256,
                "entrypoints": list(REQUIRED_ENTRYPOINTS),
                "host_identity": expected_host,
                "olevba_evidence": olevba,
                "signing_status": package["signature_status"],
                "signature_verified": False,
                "production_unlock_permitted": False,
                "runtime_ready": False,
                "functional_capabilities_verified": False,
            }
            receipt_path = session / "artifact-receipt.json"
            receipt["receipt_sha256"] = _canonical_receipt_digest(receipt, "receipt_sha256")
            _write_json_exclusive(receipt_path, receipt)
            return {**receipt, "status": "admitted_evidence_only", "receipt_path": str(receipt_path)}
        except (PPAMFailure, powerpoint.AdapterFailure) as exc:
            if isinstance(exc, powerpoint.AdapterFailure):
                return _blocked(PPAMFailure(exc.code, exc.message, **exc.details))
            return _blocked(exc)

    def _state(self) -> dict[str, Any]:
        return _parse_ppam_state(powerpoint._invoke_runner(self.runner, PPAM_STATE_SCRIPT, [], timeout=30))

    def install_temporary(
        self,
        artifact_receipt: str | os.PathLike[str],
        *,
        action_id: str,
        user_authorized: bool,
        safe_window: bool,
    ) -> dict[str, Any]:
        installed = False
        before: dict[str, Any] | None = None
        artifact_receipt_path: Path | None = None
        receipt: dict[str, Any] | None = None
        install_receipt_path: Path | None = None
        macro_preferences_before: dict[str, Any] | None = None
        try:
            if not user_authorized or not safe_window:
                raise PPAMFailure("action_time_authorization_required", "Temporary PPAM installation requires explicit authorization and a safe Office window.")
            if re.fullmatch(r"[0-9a-f]{32}", action_id) is None:
                raise PPAMFailure("invalid_action_id", "Every PPAM lifecycle requires one explicit lowercase-hex action id.")
            artifact_receipt_path, receipt = _load_artifact_receipt_strict(artifact_receipt, self.home)
            artifact = _regular_file(str(receipt.get("artifact_path", "")), expected_name=PPAM_FILE_NAME)
            if _sha256(artifact) != (receipt.get("artifact") or {}).get("sha256"):
                raise PPAMFailure("artifact_hash_mismatch", "Compiled PPAM changed after admission.")
            current_host = self.adapter._host_gate()
            expected_host = receipt.get("host_identity") or {}
            for field in ("host_version", "build", "capability_fingerprint"):
                if current_host.get(field) != expected_host.get(field):
                    raise PPAMFailure("host_changed_since_artifact", "PowerPoint changed after artifact admission.", field=field)
            if _ppam_extension_identity(current_host)["ppam_extension_fingerprint"] != expected_host.get("ppam_extension_fingerprint"):
                raise PPAMFailure("ppam_extension_changed_since_artifact", "PPAM extension fingerprint changed after artifact admission.")
            before = self._state()
            _guard_no_documents(before)
            macro_preferences_before = _macro_security_preferences_snapshot(self.home)
            _guard_no_macro_name_conflict(before, self.install_path)
            install_dir = _safe_existing_directory(self.install_directory, require_private_owner=True)
            if self.install_path.exists() or self.install_path.is_symlink():
                raise PPAMFailure("ppam_destination_exists", "Exact PPAM destination already exists; it will not be overwritten.")
            parent_before = _directory_identity(install_dir)
            listing_before = _directory_listing_digest(install_dir, exclude_names=frozenset({PPAM_FILE_NAME}))
            _copy_exclusive(artifact, self.install_path)
            installed = True
            registration_mode = powerpoint._invoke_runner(
                self.runner,
                PPAM_REGISTER_SCRIPT,
                [str(self.install_path)],
                timeout=30,
            ).strip()
            if registration_mode not in {"REGISTERED_NEW", "LOADED_EXISTING"}:
                raise PPAMFailure("ppam_register_failed", "PowerPoint did not confirm exact PPAM registration.")
            after = self._state()
            _guard_no_documents(after)
            macro_preferences_after = _macro_security_preferences_snapshot(self.home)
            _guard_no_macro_name_conflict(after, self.install_path)
            if after["automation_security"] != before["automation_security"]:
                raise PPAMFailure("macro_security_changed", "PowerPoint automation security changed during PPAM registration.")
            if macro_preferences_after != macro_preferences_before:
                raise PPAMFailure("macro_security_preferences_changed", "Allowlisted com.microsoft.office macro-security preferences changed during PPAM registration.")
            before_addins = _addin_map(before)
            after_addins = _addin_map(after)
            expected_target = (True, False, True)
            if after_addins.get(str(self.install_path)) != expected_target:
                raise PPAMFailure("ppam_registration_state_invalid", "Temporary PPAM is not loaded with auto-load disabled.")
            unrelated_after = dict(after_addins)
            unrelated_after.pop(str(self.install_path), None)
            before_addins.pop(str(self.install_path), None)
            if unrelated_after != before_addins:
                raise PPAMFailure("unrelated_addin_changed", "An unrelated PowerPoint add-in changed during registration.")
            parent_after = _directory_identity(install_dir)
            for stable_field in ("device", "inode", "uid", "gid", "mode"):
                if parent_after[stable_field] != parent_before[stable_field]:
                    raise PPAMFailure("addins_parent_changed", "PowerPoint Add-Ins directory identity changed during registration.", field=stable_field)
            listing_after = _directory_listing_digest(install_dir, exclude_names=frozenset({PPAM_FILE_NAME}))
            if listing_after != listing_before:
                raise PPAMFailure("unrelated_addin_file_changed", "An unrelated file in the PowerPoint Add-Ins directory changed.")
            self.adapter._assert_host_unchanged(current_host)
            if _ppam_extension_identity(current_host)["ppam_extension_fingerprint"] != expected_host.get("ppam_extension_fingerprint"):
                raise PPAMFailure("ppam_extension_changed_during_install", "PPAM extension fingerprint changed during installation.")
            install_receipt = {
                "schema_version": INSTALL_RECEIPT_SCHEMA,
                "installed_at": _utc_now(),
                "scope": "temporary_phase0_only",
                "action_id": action_id,
                "artifact_receipt_path": str(artifact_receipt_path),
                "artifact_receipt_sha256": receipt.get("receipt_sha256"),
                "artifact_sha256": (receipt.get("artifact") or {}).get("sha256"),
                "installed_path": str(self.install_path),
                "installed_identity": _fingerprint_dict(self.install_path),
                "host_identity": expected_host,
                "automation_security_before": before["automation_security"],
                "automation_security_after": after["automation_security"],
                "automation_security_unchanged": after["automation_security"] == before["automation_security"],
                "macro_security_observation_scope": "automation_security_property_only",
                "trust_center_verified": False,
                "macro_security_preferences_before": macro_preferences_before,
                "macro_security_preferences_after": macro_preferences_after,
                "macro_security_preferences_unchanged": True,
                "addins_parent_identity_before": parent_before,
                "addins_parent_identity_after": parent_after,
                "addins_listing_sha256_before": listing_before,
                "addins_listing_sha256_after": listing_after,
                "loaded": True,
                "auto_load": False,
                "registered": True,
                "registration_mode": registration_mode,
                "signing_status": receipt.get("signing_status", "unsigned"),
                "signature_verified": bool(receipt.get("signature_verified", False)),
                "production_unlock_permitted": False,
                "runtime_ready": False,
                "functional_capabilities_verified": False,
            }
            install_receipt["receipt_sha256"] = _canonical_receipt_digest(install_receipt, "receipt_sha256")
            install_receipt_path = artifact_receipt_path.parent / f"install-{action_id}.json"
            _write_json_exclusive(install_receipt_path, install_receipt)
            return {**install_receipt, "status": "installed_evidence_only", "receipt_path": str(install_receipt_path)}
        except (PPAMFailure, powerpoint.AdapterFailure) as exc:
            if isinstance(exc, powerpoint.AdapterFailure):
                failure = PPAMFailure(exc.code, exc.message, **exc.details)
            else:
                failure = exc
            output = _blocked(failure)
            if installed and receipt is not None and artifact_receipt_path is not None and before is not None:
                try:
                    installed_identity = _fingerprint_dict(self.install_path)
                    parent_identity = _directory_identity(self.install_directory)
                    listing_identity = _directory_listing_digest(self.install_directory)
                    provisional = {
                        "schema_version": INSTALL_RECEIPT_SCHEMA,
                        "installed_at": _utc_now(),
                        "scope": "temporary_phase0_only",
                        "action_id": action_id,
                        "artifact_receipt_path": str(artifact_receipt_path),
                        "artifact_receipt_sha256": receipt["receipt_sha256"],
                        "artifact_sha256": receipt["artifact"]["sha256"],
                        "installed_path": str(self.install_path),
                        "installed_identity": installed_identity,
                        "host_identity": receipt["host_identity"],
                        "automation_security_before": before["automation_security"],
                        "automation_security_after": before["automation_security"],
                        "automation_security_unchanged": True,
                        "macro_security_observation_scope": "automation_security_property_only",
                        "trust_center_verified": False,
                        "macro_security_preferences_before": macro_preferences_before,
                        "macro_security_preferences_after": _macro_security_preferences_snapshot(self.home),
                        "macro_security_preferences_unchanged": False,
                        "addins_parent_identity_before": parent_identity,
                        "addins_parent_identity_after": parent_identity,
                        "addins_listing_sha256_before": listing_identity,
                        "addins_listing_sha256_after": listing_identity,
                        "loaded": False,
                        "auto_load": False,
                        "registered": False,
                        "registration_mode": "install_failed_cleanup_required",
                        "signing_status": receipt["signing_status"],
                        "signature_verified": False,
                        "production_unlock_permitted": False,
                        "runtime_ready": False,
                        "functional_capabilities_verified": False,
                    }
                    provisional["receipt_sha256"] = _canonical_receipt_digest(provisional, "receipt_sha256")
                    if install_receipt_path is None:
                        install_receipt_path = artifact_receipt_path.parent / f"install-{action_id}.json"
                        _write_json_exclusive(install_receipt_path, provisional)
                    output["rollback"] = self.disable_and_quarantine(
                        install_receipt_path,
                        action_id=action_id,
                        safe_window=safe_window,
                    )
                except Exception as cleanup_exc:
                    output["rollback"] = _blocked(
                        PPAMFailure(
                            "install_residual_state_unknown",
                            "Structured rollback evidence could not be completed; preserve the exact destination for manual inspection.",
                            installed_path=str(self.install_path),
                            installed_path_exists=self.install_path.exists(),
                            cleanup_error=type(cleanup_exc).__name__,
                        )
                    )
            return output

    def disable_and_quarantine(
        self,
        install_receipt: str | os.PathLike[str],
        *,
        action_id: str,
        safe_window: bool,
    ) -> dict[str, Any]:
        try:
            if not safe_window:
                raise PPAMFailure("safe_window_required", "PPAM rollback requires a safe Office window.")
            _, receipt = _load_install_receipt_strict(install_receipt, self.home)
            if re.fullmatch(r"[0-9a-f]{32}", action_id) is None or receipt.get("action_id") != action_id:
                raise PPAMFailure("action_id_mismatch", "Rollback action id must exactly match the install receipt.")
            expected_path = Path(str(receipt.get("installed_path", "")))
            if expected_path != self.install_path:
                raise PPAMFailure("installed_path_mismatch", "Install receipt does not identify the one allowlisted PPAM path.")
            before = self._state()
            _guard_no_documents(before)
            security_drift_before = before["automation_security"] != receipt.get("automation_security_before")
            macro_preferences_before_rollback = _macro_security_preferences_snapshot(self.home)
            macro_preferences_drift_before = macro_preferences_before_rollback != receipt.get("macro_security_preferences_before")
            installed_identity_before = (
                _fingerprint_dict(_regular_file(self.install_path, expected_name=PPAM_FILE_NAME))
                if self.install_path.exists() and not self.install_path.is_symlink()
                else None
            )
            response = powerpoint._invoke_runner(self.runner, PPAM_DISABLE_SCRIPT, [str(self.install_path)], timeout=30).strip()
            if response not in {"DISABLED", "NOT_REGISTERED"}:
                raise PPAMFailure("ppam_disable_failed", "PowerPoint did not confirm exact PPAM disablement.")
            after_disable = self._state()
            _guard_no_documents(after_disable)
            macro_preferences_after_disable = _macro_security_preferences_snapshot(self.home)
            if after_disable["automation_security"] != before["automation_security"]:
                raise PPAMFailure("macro_security_changed", "PowerPoint automation security changed during rollback.")
            if macro_preferences_after_disable != macro_preferences_before_rollback:
                raise PPAMFailure("macro_security_preferences_changed", "Allowlisted macro-security preferences changed during PPAM disablement.")
            registered = _addin_map(after_disable).get(str(self.install_path))
            if registered is not None and registered != (False, False, False):
                raise PPAMFailure("ppam_still_enabled", "Exact PPAM registration is not fully disabled.")
            quarantine_path: Path | None = None
            if registered is not None:
                installed_identity = (
                    _fingerprint_dict(_regular_file(self.install_path, expected_name=PPAM_FILE_NAME))
                    if self.install_path.exists() and not self.install_path.is_symlink()
                    else None
                )
                if installed_identity is None or installed_identity.get("sha256") != receipt.get("artifact_sha256"):
                    raise PPAMFailure("installed_ppam_hash_mismatch", "Disabled registered PPAM is missing or changed; controller will not move it.")
                raise PPAMFailure(
                    "ppam_manual_unregister_required",
                    "The exact PPAM is disabled but still registered. Keep the hash-locked file in place until manual UI removal is verified.",
                    installed_path=str(self.install_path),
                    installed_identity=installed_identity,
                    loaded=False,
                    auto_load=False,
                    registered=False,
                    manual_ui_remove_required=True,
                    quarantine_deferred=True,
                    automation_security_drift=security_drift_before,
                    macro_security_preferences_drift=macro_preferences_drift_before,
                )
            if self.install_path.exists() or self.install_path.is_symlink():
                installed = _regular_file(self.install_path, expected_name=PPAM_FILE_NAME)
                expected_hash = str(receipt.get("artifact_sha256", ""))
                if installed_identity_before != receipt.get("installed_identity") or _fingerprint_dict(installed) != receipt.get("installed_identity"):
                    raise PPAMFailure("installed_identity_changed", "Disabled installed PPAM identity changed; controller will not move it.", observed=installed_identity_before, expected=receipt.get("installed_identity"))
                release = _wait_exact_file_release(installed)
                quarantine_root = self.home / PPAM_QUARANTINE_RELATIVE
                quarantine_root.mkdir(parents=True, exist_ok=True)
                _safe_existing_directory(quarantine_root, require_private_owner=True)
                quarantine_path = quarantine_root / f"{action_id}-{expected_hash}-{PPAM_FILE_NAME}"
                _copy_exclusive(installed, quarantine_path)
                if _sha256(quarantine_path) != expected_hash:
                    raise PPAMFailure("quarantine_hash_mismatch", "Quarantine copy failed verification.")
                _unlink_exact_identity(installed, receipt["installed_identity"])
            else:
                release = {"released": True, "attempts": 0, "wait_ms": 0}
            final_state = self._state()
            _guard_no_documents(final_state)
            macro_preferences_final = _macro_security_preferences_snapshot(self.home)
            if final_state["automation_security"] != before["automation_security"]:
                raise PPAMFailure("macro_security_changed", "PowerPoint automation security changed after rollback.")
            if macro_preferences_final != macro_preferences_before_rollback:
                raise PPAMFailure("macro_security_preferences_changed", "Allowlisted macro-security preferences changed after rollback.")
            registration = _addin_map(final_state).get(str(self.install_path))
            if registration is not None:
                raise PPAMFailure("ppam_registration_residual", "Exact PPAM registration reappeared after verified removal.")
            if security_drift_before:
                raise PPAMFailure(
                    "macro_security_drift",
                    "Exact PPAM was disabled and quarantined, but the AutomationSecurity baseline had drifted before rollback.",
                    quarantine_path=str(quarantine_path) if quarantine_path else None,
                    file_release=release,
                    expected=receipt.get("automation_security_before"),
                    observed=before["automation_security"],
                )
            if macro_preferences_drift_before:
                raise PPAMFailure(
                    "macro_security_preferences_drift",
                    "Exact PPAM was disabled and quarantined, but the allowlisted macro-security preference baseline had drifted before rollback.",
                    quarantine_path=str(quarantine_path) if quarantine_path else None,
                )
            return {
                "schema_version": ROLLBACK_RECEIPT_SCHEMA,
                "host": "powerpoint",
                "backend_id": PPAM_BACKEND_ID,
                "status": "quarantined_unregistered",
                "action_id": action_id,
                "rolled_back_at": _utc_now(),
                "installed_path": str(self.install_path),
                "installed_path_exists": self.install_path.exists(),
                "quarantine_path": str(quarantine_path) if quarantine_path else None,
                "file_release": release,
                "artifact_sha256": receipt.get("artifact_sha256"),
                "registration_present": registration is not None,
                "registration_loaded": registration[0] if registration else False,
                "registration_auto_load": registration[1] if registration else False,
                "registration_registered": registration[2] if registration else False,
                "automation_security_before": before["automation_security"],
                "automation_security_after": final_state["automation_security"],
                "automation_security_unchanged": final_state["automation_security"] == before["automation_security"],
                "macro_security_observation_scope": "automation_security_property_only",
                "trust_center_verified": False,
                "macro_security_preferences_before": macro_preferences_before_rollback,
                "macro_security_preferences_after": macro_preferences_final,
                "macro_security_preferences_unchanged": True,
                "manual_registration_removal_required": False,
                "runtime_ready": False,
                "functional_capabilities_verified": False,
                "production_unlock_permitted": False,
            }
        except (PPAMFailure, powerpoint.AdapterFailure) as exc:
            if isinstance(exc, powerpoint.AdapterFailure):
                return _blocked(PPAMFailure(exc.code, exc.message, **exc.details))
            return _blocked(exc)

    def phase0_stage(
        self,
        fixture_dir: str | os.PathLike[str],
        *,
        stage: str,
        expected_capability_fingerprint: str,
        result_run: str | os.PathLike[str] | None = None,
    ) -> dict[str, Any]:
        try:
            if stage not in powerpoint.PHASE0_STAGE_SET:
                raise PPAMFailure("invalid_phase0_stage", "Phase 0 stage is not allowlisted.")
            root, manifest = _load_fixture_manifest(fixture_dir)
            host = self.adapter._host_gate()
            if host.get("capability_fingerprint") != expected_capability_fingerprint:
                raise PPAMFailure("capability_fingerprint_mismatch", "Current PowerPoint fingerprint is not the explicitly expected value.")
            result = self.adapter.phase0_probe(
                root / PHASE0_PRIMARY_FIXTURE,
                group_fixture_pptx=root / PHASE0_GROUP_FIXTURE,
                stages=[stage],
            )
            if result.get("capability_fingerprint") not in {None, expected_capability_fingerprint}:
                raise PPAMFailure("capability_fingerprint_changed", "PowerPoint fingerprint changed during the Phase 0 stage.")
            output = {
                **result,
                "backend_id": powerpoint.BACKEND_ID,
                "build": host["build"],
                "expected_capability_fingerprint": expected_capability_fingerprint,
                "unlocks_capability": False,
                "runtime_ready": False,
                "functional_capabilities_verified": False,
                "production_ready": False,
                "fixture_suite_id": manifest["suite_id"],
            }
            if result_run is not None:
                output["controller_result_path"] = str(_write_phase0_result(result_run, f"stage-{stage}", output, capability=self._phase0_writer_capability, expected_capability=self._phase0_writer_capability))
            return output
        except (PPAMFailure, powerpoint.AdapterFailure) as exc:
            if isinstance(exc, powerpoint.AdapterFailure):
                return _blocked(PPAMFailure(exc.code, exc.message, **exc.details))
            return _blocked(exc)

    @staticmethod
    def _snapshot_shapes(snapshot: Mapping[str, Any]) -> list[Mapping[str, Any]]:
        return [shape for slide in snapshot.get("slides", []) for shape in slide.get("shapes", [])]

    @classmethod
    def _validate_phase0_snapshot(cls, kind: str, snapshot: Mapping[str, Any]) -> dict[str, Any]:
        if snapshot.get("status") != "passed":
            raise PPAMFailure("phase0_snapshot_unsupported", "Phase 0 snapshot contains unsupported critical fields.", unsupported=snapshot.get("unsupported_critical", []))
        shapes = cls._snapshot_shapes(snapshot)
        by_name = {str(shape.get("name")): shape for shape in shapes}
        if len(by_name) != len(shapes):
            raise PPAMFailure("phase0_duplicate_shape_name", "Phase 0 snapshot contains duplicate stable names.")
        if kind == "picture":
            picture = by_name.get("Gorden_Phase0_Picture")
            if picture is None or picture.get("shape_type") not in {11, 13}:
                raise PPAMFailure("phase0_picture_missing", "Phase 0 picture fixture did not produce one native picture.")
            observed = ((picture.get("picture") or {}).get("crop_fraction") or {})
            expected = {"left": 0.10, "top": 0.20, "right": 0.15, "bottom": 0.05}
            errors = {edge: abs(float(observed.get(edge, 9)) - value) for edge, value in expected.items()}
            if any(value > 0.005 for value in errors.values()):
                raise PPAMFailure("phase0_crop_mismatch", "PowerPoint normalized crop exceeded the fixed tolerance.", expected=expected, observed=observed, absolute_error=errors)
            return {"kind": kind, "expected": expected, "observed": observed, "absolute_error": errors, "tolerance": 0.005}
        if kind == "group":
            parent_name = powerpoint.PHASE0_GROUP_SHAPE_NAME
            parent = by_name.get(parent_name)
            children = sorted(powerpoint.PHASE0_GROUP_CHILD_NAMES)
            if parent is None or parent.get("shape_type") != 6 or (parent.get("group") or {}).get("children_count") != 2:
                raise PPAMFailure("phase0_group_parent_invalid", "Phase 0 group parent is missing or incomplete.")
            for child_name in children:
                child = by_name.get(child_name)
                if child is None or (child.get("group") or {}).get("parent") != parent_name:
                    raise PPAMFailure("phase0_group_child_invalid", "Phase 0 group child does not bind to the exact parent.", child=child_name)
            return {"kind": kind, "parent": parent_name, "children": children, "children_count": 2}
        raise PPAMFailure("invalid_phase0_snapshot_kind", "Phase 0 snapshot kind is not allowlisted.")

    def phase0_snapshot(
        self,
        fixture_dir: str | os.PathLike[str],
        *,
        kind: str,
        expected_capability_fingerprint: str,
        result_run: str | os.PathLike[str] | None = None,
    ) -> dict[str, Any]:
        session: Path | None = None
        staged: Path | None = None
        cleanup: dict[str, Any] | None = None
        result: dict[str, Any]
        try:
            if kind not in {"group", "picture"}:
                raise PPAMFailure("invalid_phase0_snapshot_kind", "Phase 0 snapshot kind is not allowlisted.")
            root, manifest = _load_fixture_manifest(fixture_dir)
            fixture = root / (PHASE0_GROUP_FIXTURE if kind == "group" else PHASE0_PICTURE_FIXTURE)
            source_before = powerpoint._fingerprint(fixture)
            host = self.adapter._host_gate()
            if host.get("capability_fingerprint") != expected_capability_fingerprint:
                raise PPAMFailure("capability_fingerprint_mismatch", "Current PowerPoint fingerprint is not the explicitly expected value.")
            self.adapter._guard_user_session()
            session, staged = self.adapter._staging_copy(fixture, expected=source_before)
            staged_before = powerpoint._fingerprint(staged)
            snapshot = self.adapter._snapshot_staged(
                staged,
                reported_path=fixture,
                reported_hash=source_before.sha256,
                host_identity=host,
                allow_running=True,
            )
            staged_after = powerpoint._fingerprint(staged)
            content_or_mtime_save_observed = any(
                getattr(staged_before, field) != getattr(staged_after, field)
                for field in ("sha256", "size", "mtime_ns")
            )
            staging_object_swapped = any(
                getattr(staged_before, field) != getattr(staged_after, field)
                for field in ("device", "inode")
            )
            if content_or_mtime_save_observed or staging_object_swapped:
                raise PPAMFailure("phase0_staging_changed", "Phase 0 snapshot staging changed beyond a permitted ctime-only metadata observation.")
            metadata_only_mutation_observed = staged_before.ctime_ns != staged_after.ctime_ns
            validation = self._validate_phase0_snapshot(kind, snapshot)
            source_after = powerpoint._fingerprint(fixture)
            if source_after != source_before:
                raise PPAMFailure("phase0_source_changed", "Phase 0 fixture changed during native snapshot.")
            self.adapter._assert_host_unchanged(host)
            result = {
                "schema_version": "powerpoint-phase0-snapshot-evidence.v1",
                "host": "powerpoint",
                "backend_id": powerpoint.BACKEND_ID,
                "status": "evidence_only_passed",
                "kind": kind,
                "captured_at": _utc_now(),
                "host_version": host["host_version"],
                "build": host["build"],
                "capability_fingerprint": host["capability_fingerprint"],
                "fixture_identity_before": powerpoint._fingerprint_evidence(source_before),
                "fixture_identity_after": powerpoint._fingerprint_evidence(source_after),
                "staged_identity_before": powerpoint._fingerprint_evidence(staged_before),
                "staged_identity_after": powerpoint._fingerprint_evidence(staged_after),
                "content_or_mtime_save_observed": content_or_mtime_save_observed,
                "metadata_only_mutation_observed": metadata_only_mutation_observed,
                "validation": validation,
                "snapshot": snapshot,
                "unlocks_capability": False,
                "runtime_ready": False,
                "functional_capabilities_verified": False,
                "production_ready": False,
                "fixture_suite_id": manifest["suite_id"],
            }
        except (PPAMFailure, powerpoint.AdapterFailure) as exc:
            if isinstance(exc, powerpoint.AdapterFailure):
                result = _blocked(PPAMFailure(exc.code, exc.message, **exc.details))
            else:
                result = _blocked(exc)
        finally:
            cleanup = self.adapter._finalize_staged_session(session, staged)
        attached = powerpoint._attach_staged_cleanup(result, cleanup)
        attached["cleanup"] = cleanup
        attached["runtime_ready"] = False
        attached["functional_capabilities_verified"] = False
        attached["production_ready"] = False
        if result_run is not None and attached.get("status") == "evidence_only_passed":
            attached["controller_result_path"] = str(_write_phase0_result(result_run, f"snapshot-{kind}", attached, capability=self._phase0_writer_capability, expected_capability=self._phase0_writer_capability))
        return attached

    def _capture_evidence_snapshot(
        self,
        source: Path,
        *,
        host_identity: Mapping[str, Any],
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        source_identity = powerpoint._fingerprint(source)
        session: Path | None = None
        staged: Path | None = None
        cleanup: dict[str, Any] | None = None
        try:
            session, staged = self.adapter._staging_copy(source, expected=source_identity)
            snapshot = self.adapter._snapshot_staged(
                staged,
                reported_path=source,
                reported_hash=source_identity.sha256,
                host_identity=host_identity,
                allow_running=True,
            )
            if snapshot.get("status") != "passed":
                raise PPAMFailure("suite_snapshot_unsupported", "Fixture baseline snapshot contains unsupported critical fields.")
        finally:
            cleanup = self.adapter._finalize_staged_session(session, staged)
        if not powerpoint._cleanup_finished_safely(cleanup):
            raise PPAMFailure("suite_baseline_cleanup_failed", "Baseline snapshot private session did not close safely.", cleanup=cleanup)
        if powerpoint._fingerprint(source) != source_identity:
            raise PPAMFailure("suite_source_changed", "Baseline snapshot changed the immutable fixture source.")
        return snapshot, dict(cleanup)

    @staticmethod
    def _suite_spec(operation: str, staged: Path, session: Path, fixture_root: Path) -> tuple[list[str], dict[str, Any]]:
        if operation == "add_textbox":
            return [str(staged), "1", "Gorden_Suite_AddedText", "PPAM textbox", "72", "72", "240", "80"], {"name": "Gorden_Suite_AddedText", "text": "PPAM textbox", "shape_type": 17}
        if operation == "add_shape":
            return [str(staged), "1", "Gorden_Suite_AddedShape", "rounded_rectangle", "90", "180", "220", "100"], {"name": "Gorden_Suite_AddedShape", "shape_type": 1}
        if operation == "add_picture":
            asset = session / PPAM_PICTURE_ASSET
            _copy_exclusive(fixture_root / PPAM_PICTURE_ASSET, asset)
            return [str(staged), "1", "Gorden_Suite_AddedPicture", str(asset), "90", "310", "240", "140"], {"name": "Gorden_Suite_AddedPicture", "shape_types": [11, 13]}
        if operation == "group":
            return [str(staged), "1", "Gorden_Suite_CreatedGroup", "Gorden_Suite_Group_A|Gorden_Suite_Group_B"], {"name": "Gorden_Suite_CreatedGroup", "children": ["Gorden_Suite_Group_A", "Gorden_Suite_Group_B"]}
        if operation == "ungroup":
            return [str(staged), "1", "Gorden_Suite_ExistingGroup"], {"absent": "Gorden_Suite_ExistingGroup", "children": ["Gorden_Suite_Ungroup_A", "Gorden_Suite_Ungroup_B"]}
        raise PPAMFailure("operation_not_allowlisted", "PPAM suite operation is not allowlisted.")

    @classmethod
    def _validate_suite_delta(cls, operation: str, snapshot: Mapping[str, Any], expected: Mapping[str, Any]) -> dict[str, Any]:
        if snapshot.get("status") != "passed":
            raise PPAMFailure("suite_snapshot_unsupported", "PPAM operation snapshot contains unsupported critical fields.", operation=operation)
        shapes = cls._snapshot_shapes(snapshot)
        by_name = {str(shape.get("name")): shape for shape in shapes}
        if len(by_name) != len(shapes):
            raise PPAMFailure("suite_duplicate_shape_name", "PPAM operation snapshot has duplicate stable names.")
        if operation == "ungroup":
            if expected["absent"] in by_name:
                raise PPAMFailure("suite_ungroup_parent_present", "Ungroup left the exact group parent in the snapshot.")
            for child_name in expected["children"]:
                child = by_name.get(child_name)
                if child is None or (child.get("group") or {}).get("parent") != "not_applicable":
                    raise PPAMFailure("suite_ungroup_child_invalid", "Ungroup did not return the exact child to top level.", child=child_name)
            return {"operation": operation, "absent": expected["absent"], "children": list(expected["children"])}
        target = by_name.get(str(expected["name"]))
        if target is None:
            raise PPAMFailure("suite_expected_shape_missing", "PPAM operation did not create the exact expected shape.", operation=operation)
        if operation == "add_textbox":
            if target.get("shape_type") != expected["shape_type"] or ((target.get("text") or {}).get("content")) != expected["text"]:
                raise PPAMFailure("suite_textbox_delta_invalid", "Added textbox native delta is invalid.")
        elif operation == "add_shape":
            if target.get("shape_type") != expected["shape_type"]:
                raise PPAMFailure("suite_shape_delta_invalid", "Added shape native type is invalid.")
        elif operation == "add_picture":
            if target.get("shape_type") not in set(expected["shape_types"]):
                raise PPAMFailure("suite_picture_delta_invalid", "Added picture native type is invalid.")
        elif operation == "group":
            group = target.get("group") or {}
            if target.get("shape_type") != 6 or group.get("children_count") != len(expected["children"]):
                raise PPAMFailure("suite_group_parent_invalid", "Created group parent native graph is invalid.")
            for child_name in expected["children"]:
                child = by_name.get(child_name)
                if child is None or (child.get("group") or {}).get("parent") != expected["name"]:
                    raise PPAMFailure("suite_group_child_invalid", "Created group child native graph is invalid.", child=child_name)
        return {"operation": operation, "name": expected["name"], "shape_type": target.get("shape_type")}

    @staticmethod
    def _shape_without_group_transition(shape: Mapping[str, Any]) -> dict[str, Any]:
        value = json.loads(json.dumps(shape, ensure_ascii=False))
        value.pop("fingerprint", None)
        value.pop("group", None)
        return value

    @classmethod
    def _validate_exact_intended_delta(
        cls,
        operation: str,
        before: Mapping[str, Any],
        after: Mapping[str, Any],
        expected: Mapping[str, Any],
    ) -> dict[str, Any]:
        before_slides = before.get("slides", [])
        after_slides = after.get("slides", [])
        if len(before_slides) != len(after_slides) or len(before_slides) != 1:
            raise PPAMFailure("suite_slide_delta_invalid", "PPAM suite operation changed slide coverage.")
        for field in ("page", "width_emu", "height_emu"):
            if before_slides[0].get(field) != after_slides[0].get(field):
                raise PPAMFailure("suite_slide_delta_invalid", "PPAM suite operation changed slide geometry.", field=field)
        before_shapes = {str(item.get("name")): item for item in before_slides[0].get("shapes", [])}
        after_shapes = {str(item.get("name")): item for item in after_slides[0].get("shapes", [])}
        if len(before_shapes) != len(before_slides[0].get("shapes", [])) or len(after_shapes) != len(after_slides[0].get("shapes", [])):
            raise PPAMFailure("suite_duplicate_shape_name", "PPAM suite snapshots contain duplicate names.")
        if operation in {"add_textbox", "add_shape", "add_picture"}:
            target_name = str(expected["name"])
            if set(after_shapes) != set(before_shapes) | {target_name}:
                raise PPAMFailure("suite_unrequested_shape_delta", "PPAM add operation changed an unrequested shape set.")
            for name, shape in before_shapes.items():
                if after_shapes[name] != shape:
                    raise PPAMFailure("suite_unrequested_object_delta", "PPAM add operation changed an existing object.", shape=name)
            target = after_shapes[target_name]
            geometry = target.get("geometry") or {}
            expected_geometry_points = {
                "add_textbox": (72, 72, 240, 80),
                "add_shape": (90, 180, 220, 100),
                "add_picture": (90, 310, 240, 140),
            }[operation]
            expected_geometry = dict(zip(("x_emu", "y_emu", "width_emu", "height_emu"), (round(value * powerpoint.POINT_TO_EMU) for value in expected_geometry_points)))
            for field, value in expected_geometry.items():
                if geometry.get(field) != value:
                    raise PPAMFailure("suite_geometry_delta_invalid", "Created object geometry does not match the fixed operation.", operation=operation, field=field, expected=value, observed=geometry.get(field))
            if operation == "add_picture":
                picture = target.get("picture") or {}
                media = target.get("media") or {}
                if picture.get("crop_fraction") != {"left": 0, "top": 0, "right": 0, "bottom": 0}:
                    raise PPAMFailure("suite_picture_crop_invalid", "Added picture has an unexpected crop delta.")
                if media.get("linked") is True:
                    raise PPAMFailure("suite_picture_linked", "Added picture must be embedded, not linked.")
            return {
                "operation": operation,
                "added": target_name,
                "unchanged_existing_objects": sorted(before_shapes),
                "expected_geometry": expected_geometry,
            }
        if operation == "group":
            parent_name = str(expected["name"])
            children = set(expected["children"])
            if set(before_shapes) != children or set(after_shapes) != children | {parent_name}:
                raise PPAMFailure("suite_group_shape_set_invalid", "Group operation changed an unexpected object set.")
            for child_name in children:
                if cls._shape_without_group_transition(before_shapes[child_name]) != cls._shape_without_group_transition(after_shapes[child_name]):
                    raise PPAMFailure("suite_unrequested_object_delta", "Grouping changed non-group child properties.", shape=child_name)
            return {"operation": operation, "parent": parent_name, "children": sorted(children), "non_group_properties_unchanged": True}
        if operation == "ungroup":
            parent_name = str(expected["absent"])
            children = set(expected["children"])
            if set(before_shapes) != children | {parent_name} or set(after_shapes) != children:
                raise PPAMFailure("suite_ungroup_shape_set_invalid", "Ungroup operation changed an unexpected object set.")
            for child_name in children:
                if cls._shape_without_group_transition(before_shapes[child_name]) != cls._shape_without_group_transition(after_shapes[child_name]):
                    raise PPAMFailure("suite_unrequested_object_delta", "Ungrouping changed non-group child properties.", shape=child_name)
            return {"operation": operation, "removed_parent": parent_name, "children": sorted(children), "non_group_properties_unchanged": True}
        raise PPAMFailure("operation_not_allowlisted", "PPAM suite operation is not allowlisted.")

    def run_ephemeral_operation(
        self,
        artifact_receipt: str | os.PathLike[str],
        fixture_dir: str | os.PathLike[str],
        evidence_root: str | os.PathLike[str],
        *,
        operation: str,
        action_id: str,
        user_authorized: bool,
        safe_window: bool,
    ) -> dict[str, Any]:
        install: dict[str, Any] | None = None
        rollback: dict[str, Any] | None = None
        session: Path | None = None
        staged: Path | None = None
        cleanup: dict[str, Any] | None = None
        result: dict[str, Any]
        try:
            if operation not in SUITE_OPERATIONS:
                raise PPAMFailure("operation_not_allowlisted", "PPAM suite operation is not allowlisted.")
            if re.fullmatch(r"[0-9a-f]{32}", action_id) is None:
                raise PPAMFailure("invalid_action_id", "Every PPAM operation requires one explicit lowercase-hex action id.")
            fixture_root, fixture_manifest = _load_fixture_manifest(fixture_dir)
            evidence = Path(evidence_root).expanduser().resolve()
            if evidence.name != ".gorden-powerpoint-ppam-phase0-fixture":
                raise PPAMFailure("evidence_root_invalid", "PPAM suite evidence root must use the fixed disposable name.")
            if evidence.exists():
                _safe_existing_directory(evidence, require_private_owner=True)
                if stat.S_IMODE(os.lstat(evidence).st_mode) != 0o700:
                    raise PPAMFailure("evidence_root_permissions_invalid", "PPAM evidence root must remain mode 0700.")
            else:
                evidence.mkdir(parents=True, mode=0o700)
            evidence_parent_identity = _directory_identity(evidence)
            action_root = evidence / f"action-{action_id}"
            _create_mode_0700(action_root)
            install = self.install_temporary(
                artifact_receipt,
                action_id=action_id,
                user_authorized=user_authorized,
                safe_window=safe_window,
            )
            if install.get("status") != "installed_evidence_only":
                raise PPAMFailure("ppam_install_not_ready", "Ephemeral PPAM install did not close its registration gate.", install=install)
            pre_operation_state = self._state()
            _guard_no_documents(pre_operation_state)
            _guard_no_macro_name_conflict(pre_operation_state, self.install_path)
            if _addin_map(pre_operation_state).get(str(self.install_path)) != (True, False, True):
                raise PPAMFailure("ppam_registration_state_invalid", "Exact PPAM registration changed before macro dispatch.")
            fixture_name = PPAM_GROUP_FIXTURE if operation == "ungroup" else PPAM_BASE_FIXTURE
            source = fixture_root / fixture_name
            source_before = powerpoint._fingerprint(source)
            host = self.adapter._host_gate()
            expected_extension = (install.get("host_identity") or {}).get("ppam_extension_fingerprint")
            if _ppam_extension_identity(host)["ppam_extension_fingerprint"] != expected_extension:
                raise PPAMFailure("ppam_extension_changed_before_operation", "PPAM extension fingerprint changed before macro dispatch.")
            before_snapshot, before_snapshot_cleanup = self._capture_evidence_snapshot(
                source,
                host_identity=host,
            )
            session, staged = self.adapter._staging_copy(source, expected=source_before)
            macro_args, expected = self._suite_spec(operation, staged, session, fixture_root)
            dispatch = powerpoint._invoke_runner(
                self.runner,
                PPAM_RUN_OPERATION_SCRIPT,
                [str(staged), action_id, operation, *macro_args[1:]],
                timeout=120,
            )
            dispatch_fields = dispatch.split("\t")
            if len(dispatch_fields) != 3 or dispatch_fields[:2] != ["OPERATION", operation]:
                raise PPAMFailure("ppam_dispatch_response_invalid", "PowerPoint returned an invalid fixed-operation receipt.")
            try:
                macro_integer = int(dispatch_fields[2])
            except ValueError as exc:
                raise PPAMFailure("ppam_macro_result_not_integer", "PowerPoint.sdef macro result was not an integer.") from exc
            staged_after_macro = powerpoint._fingerprint(staged)
            snapshot = self.adapter._snapshot_staged(
                staged,
                reported_path=staged,
                reported_hash=staged_after_macro.sha256,
                host_identity=host,
                allow_running=True,
            )
            delta = self._validate_suite_delta(operation, snapshot, expected)
            exact_delta = self._validate_exact_intended_delta(
                operation,
                before_snapshot,
                snapshot,
                expected,
            )
            preview = self.adapter._render_preview(staged, action_root, allow_running=True)
            preview_identity = _fingerprint_dict(preview)
            source_after = powerpoint._fingerprint(source)
            if source_after != source_before:
                raise PPAMFailure("suite_source_changed", "PPAM suite changed its immutable source fixture.")
            self.adapter._assert_host_unchanged(host)
            if _ppam_extension_identity(host)["ppam_extension_fingerprint"] != expected_extension:
                raise PPAMFailure("ppam_extension_changed_during_operation", "PPAM extension fingerprint changed during macro operation.")
            outputs = action_root / "outputs"
            outputs.mkdir(parents=True, exist_ok=True)
            _safe_existing_directory(outputs)
            output_path = outputs / f"{action_id}-{operation}.pptx"
            _copy_exclusive(staged, output_path)
            evidence_parent_after = _directory_identity(evidence)
            for stable_field in ("device", "inode", "uid", "gid", "mode"):
                if evidence_parent_after[stable_field] != evidence_parent_identity[stable_field]:
                    raise PPAMFailure("evidence_root_identity_changed", "PPAM evidence root identity changed during the action.", field=stable_field)
            result = {
                "schema_version": "powerpoint-ppam-operation-evidence.v1",
                "host": "powerpoint",
                "backend_id": PPAM_BACKEND_ID,
                "status": "operation_evidence_passed",
                "operation": operation,
                "action_id": action_id,
                "captured_at": _utc_now(),
                "host_version": host["host_version"],
                "build": host["build"],
                "capability_fingerprint": host["capability_fingerprint"],
                "fixture_suite_id": fixture_manifest["suite_id"],
                "source_identity_before": powerpoint._fingerprint_evidence(source_before),
                "source_identity_after": powerpoint._fingerprint_evidence(source_after),
                "macro_result_integer": macro_integer,
                "macro_result_interpretation": "diagnostic_only_snapshot_delta_is_authoritative",
                "delta": delta,
                "exact_intended_delta": exact_delta,
                "before_snapshot": before_snapshot,
                "before_snapshot_cleanup": before_snapshot_cleanup,
                "snapshot": snapshot,
                "preview_path": str(preview),
                "preview_identity": preview_identity,
                "output_path": str(output_path),
                "output_identity": _fingerprint_dict(output_path),
                "install": install,
                "evidence_root_identity_before": evidence_parent_identity,
                "evidence_root_identity_after": evidence_parent_after,
                "action_root": str(action_root),
                "process_network_observation": {
                    "status": "unverified",
                    "required_for_functional_manifest": True,
                },
                "runtime_ready": False,
                "functional_capabilities_verified": False,
                "production_unlock_permitted": False,
            }
        except (PPAMFailure, powerpoint.AdapterFailure) as exc:
            if isinstance(exc, powerpoint.AdapterFailure):
                result = _blocked(PPAMFailure(exc.code, exc.message, **exc.details))
            else:
                result = _blocked(exc)
            result["operation"] = operation
            result["action_id"] = action_id
            if install is not None:
                result["install"] = install
        finally:
            cleanup = self.adapter._finalize_staged_session(session, staged)
            if install is not None and install.get("status") == "installed_evidence_only":
                rollback = self.disable_and_quarantine(
                    str(install["receipt_path"]),
                    action_id=action_id,
                    safe_window=safe_window,
                )
        result = powerpoint._attach_staged_cleanup(result, cleanup)
        if rollback is not None:
            result["rollback"] = rollback
            if rollback.get("status") != "quarantined_unregistered":
                result = {
                    **_blocked(PPAMFailure("ephemeral_rollback_incomplete", "PPAM operation evidence cannot pass because exact registration rollback is incomplete.", rollback=rollback)),
                    "operation": operation,
                    "action_id": action_id,
                    "operation_result": result,
                    "rollback": rollback,
                }
        result["runtime_ready"] = False
        result["functional_capabilities_verified"] = False
        result["production_unlock_permitted"] = False
        return result

    def run_five_operation_suite(
        self,
        artifact_receipt: str | os.PathLike[str],
        fixture_dir: str | os.PathLike[str],
        evidence_root: str | os.PathLike[str],
        *,
        action_ids: Mapping[str, str],
        user_authorized: bool,
        safe_window: bool,
    ) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        for operation in SUITE_OPERATIONS:
            action_id = str(action_ids.get(operation, ""))
            evidence = self.run_ephemeral_operation(
                artifact_receipt,
                fixture_dir,
                evidence_root,
                operation=operation,
                action_id=action_id,
                user_authorized=user_authorized,
                safe_window=safe_window,
            )
            results.append(evidence)
            if evidence.get("status") != "operation_evidence_passed":
                break
        _, artifact = _load_artifact_receipt_strict(artifact_receipt, self.home)
        passed = len(results) == len(SUITE_OPERATIONS) and all(item.get("status") == "operation_evidence_passed" for item in results)
        manifest = {
            "schema_version": SUITE_MANIFEST_SCHEMA,
            "host": "powerpoint",
            "backend_id": PPAM_BACKEND_ID,
            "status": "evidence_only_passed" if passed else "blocked",
            "captured_at": _utc_now(),
            "operations_expected": list(SUITE_OPERATIONS),
            "operations": results,
            "artifact_sha256": (artifact.get("artifact") or {}).get("sha256"),
            "reviewed_source_sha256": VBA_SOURCE_SHA256,
            "signing_status": artifact.get("signing_status", "unsigned"),
            "signature_verified": bool(artifact.get("signature_verified", False)),
            "macro_security_observation_scope": "automation_security_property_only",
            "trust_center_verified": False,
            "release_blockers": [
                "ppam_signature_unverified",
                "trust_center_macro_security_unverified",
                "process_network_runtime_observation_unverified",
                "nested_group_and_negative_graph_suite_incomplete",
            ],
            "ephemeral_action_model": True,
            "each_operation_requires_full_registration_rollback": True,
            "runtime_ready": False,
            "functional_capabilities_verified": False,
            "production_unlock_permitted": False,
        }
        manifest["manifest_sha256"] = _sha256_bytes(json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))
        return manifest


def phase0_commands(
    fixture_dir: str | os.PathLike[str],
    *,
    expected_capability_fingerprint: str,
    python: str = "/Users/fangyuan/Documents/New project/.venv-gorden-super-ppt/bin/python",
) -> list[str]:
    """Return fixed, shell-copyable commands without executing PowerPoint."""

    if re.fullmatch(r"[0-9a-f]{64}", expected_capability_fingerprint) is None:
        raise PPAMFailure("invalid_capability_fingerprint", "Expected capability fingerprint must be SHA-256.")
    fixtures = Path(fixture_dir).expanduser().resolve()
    script = Path(__file__).resolve().parents[2] / "powerpoint_ppam_release.py"
    common = f"PYTHONDONTWRITEBYTECODE=1 {json.dumps(python)} {json.dumps(str(script))}"
    commands = [f"{common} static-plan --expect-fingerprint {expected_capability_fingerprint}"]
    for stage in powerpoint.PHASE0_STAGES:
        commands.append(
            f"{common} phase0-stage --fixtures {json.dumps(str(fixtures))} --stage {stage} --expect-fingerprint {expected_capability_fingerprint} --result-run <PHASE0_RESULT_RUN>"
        )
    commands.extend(
        [
            f"{common} phase0-snapshot --fixtures {json.dumps(str(fixtures))} --kind group --expect-fingerprint {expected_capability_fingerprint} --result-run <PHASE0_RESULT_RUN>",
            f"{common} phase0-snapshot --fixtures {json.dumps(str(fixtures))} --kind picture --expect-fingerprint {expected_capability_fingerprint} --result-run <PHASE0_RESULT_RUN>",
        ]
    )
    return commands


__all__ = [
    "ARTIFACT_RECEIPT_SCHEMA",
    "COMPILE_REQUEST_SCHEMA",
    "INSTALL_RECEIPT_SCHEMA",
    "PHASE0_FINAL_EVIDENCE_SCHEMA",
    "PHASE0_RESULT_RUN_SCHEMA",
    "PPAM_BACKEND_ID",
    "PPAM_DISABLE_SCRIPT",
    "PPAM_FILE_NAME",
    "PPAM_REGISTER_SCRIPT",
    "PPAM_RUN_OPERATION_SCRIPT",
    "PPAM_STATE_SCRIPT",
    "PowerPointPPAMController",
    "REQUIRED_ENTRYPOINTS",
    "ROLLBACK_RECEIPT_SCHEMA",
    "SUITE_MANIFEST_SCHEMA",
    "SUITE_OPERATIONS",
    "VBA_SOURCE_SHA256",
    "phase0_commands",
    "record_phase0_evidence",
]
