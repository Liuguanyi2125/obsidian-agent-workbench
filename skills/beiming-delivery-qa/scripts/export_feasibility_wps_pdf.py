#!/usr/bin/env python3
"""Controlled WPS export for a feasibility DOCX with a version-bound receipt.

This script is the only accepted producer of `wps_export_receipt` for the
versioned feasibility format profiles. New work defaults to
``FS_USER_FORMAT_20260923_V3``. Existing V1/V2 artifacts require an explicit
``--historical-review`` together with their profile marker. It opens a fresh
byte-identical working copy in WPS, invokes WPS's native PDF export UI, and
records the exact source/PDF/app/script identities. It never edits the source
DOCX.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import platform
import plistlib
import shutil
import subprocess
import sys
import time
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "FS_WPS_EXPORT_RECEIPT_20260826_V1"
SUPPORTED_FORMAT_PROFILE_IDS = {
    "FS_USER_FORMAT_20260826_V1",
    "FS_USER_FORMAT_20260904_V2",
    "FS_USER_FORMAT_20260923_V3",
}
FORMAT_PROFILE_ID = "FS_USER_FORMAT_20260923_V3"
WPS_APP = Path("/Applications/WPS Office.app")
WPS_EXECUTABLE = WPS_APP / "Contents" / "MacOS" / "wpsoffice"
WPS_INFO = WPS_APP / "Contents" / "Info.plist"
WINDOWS_WPS_PROG_ID = "kwps.application"
WINDOWS_EXPORT_METHOD = "wps_windows_com_controlled_fresh_working_copy"
MACOS_EXPORT_METHOD = "wps_gui_controlled_fresh_working_copy"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def detect_format_profile_id(docx: Path) -> str:
    """Read the profile marker embedded by the DOCX builder.

    This keeps the legacy four-argument ``export(...)`` API working for V1
    callers while making V3 the fallback for documents without a marker.
    """
    try:
        with zipfile.ZipFile(docx) as archive:
            blobs = [
                archive.read(name)
                for name in ("docProps/core.xml", "word/document.xml")
                if name in archive.namelist()
            ]
    except (OSError, KeyError, zipfile.BadZipFile):
        blobs = []
    for profile_id in ("FS_USER_FORMAT_20260923_V3", "FS_USER_FORMAT_20260904_V2", "FS_USER_FORMAT_20260826_V1"):
        marker = profile_id.encode("ascii")
        if any(marker in blob for blob in blobs):
            return profile_id
    return FORMAT_PROFILE_ID


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_osascript(source: str, timeout: int = 30) -> str:
    completed = subprocess.run(
        ["osascript", "-e", source],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip()[-1000:])
    return completed.stdout.strip()


def macos_wps_identity() -> dict[str, Any]:
    if not WPS_EXECUTABLE.is_file() or not WPS_INFO.is_file():
        raise RuntimeError("WPS Office is not installed at the controlled path")
    with WPS_INFO.open("rb") as handle:
        info = plistlib.load(handle)
    return {
        "platform": "macOS",
        "bundle_path": str(WPS_APP),
        "bundle_identifier": info.get("CFBundleIdentifier"),
        "short_version": info.get("CFBundleShortVersionString"),
        "bundle_version": info.get("CFBundleVersion"),
        "executable_path": str(WPS_EXECUTABLE),
        "executable_sha256": sha256(WPS_EXECUTABLE),
    }


def windows_powershell_executable() -> str:
    for name in ("powershell.exe", "powershell", "pwsh.exe", "pwsh"):
        executable = shutil.which(name)
        if executable:
            return executable
    raise RuntimeError("Windows PowerShell 5.1 or PowerShell 7 is required")


def run_windows_powershell(source: str, extra_env: dict[str, str] | None = None, timeout: int = 180) -> str:
    encoded = base64.b64encode(source.encode("utf-16le")).decode("ascii")
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    completed = subprocess.run(
        [windows_powershell_executable(), "-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip()[-2000:])
    return completed.stdout.lstrip("\ufeff").strip()


def windows_wps_automation(operation: str, docx: Path | None = None, pdf: Path | None = None) -> dict[str, Any]:
    if operation not in {"identity", "export"}:
        raise ValueError(f"unsupported WPS operation: {operation}")
    if operation == "export" and (docx is None or pdf is None):
        raise ValueError("DOCX and PDF paths are required for Windows export")
    export_body = ""
    if operation == "export":
        export_body = r'''
  $doc = $wps.Documents.Open($env:BEIMING_WPS_DOCX, $false, $true)
  $doc.ExportAsFixedFormat($env:BEIMING_WPS_PDF, 17)
  $doc.Close(0)
  $doc = $null
'''
    source = rf'''
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$wps = $null
$doc = $null
try {{
  $wps = New-Object -ComObject "{WINDOWS_WPS_PROG_ID}"
  $wps.Visible = $false
{export_body}
  $result = [ordered]@{{
    platform = "Windows"
    automation_prog_id = "{WINDOWS_WPS_PROG_ID}"
    application_name = [string]$wps.Name
    version = [string]$wps.Version
    build = [string]$wps.Build
    installation_path = [string]$wps.Path
  }}
  $result | ConvertTo-Json -Compress
}}
finally {{
  if ($doc -ne $null) {{ try {{ $doc.Close(0) }} catch {{}} }}
  if ($wps -ne $null) {{ try {{ $wps.Quit() }} catch {{}} }}
  if ($doc -ne $null) {{ [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc) }}
  if ($wps -ne $null) {{ [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($wps) }}
  [GC]::Collect()
  [GC]::WaitForPendingFinalizers()
}}
'''
    env: dict[str, str] = {}
    if docx is not None:
        env["BEIMING_WPS_DOCX"] = str(docx)
    if pdf is not None:
        env["BEIMING_WPS_PDF"] = str(pdf)
    raw = run_windows_powershell(source, env)
    try:
        identity = json.loads(raw.splitlines()[-1])
    except (json.JSONDecodeError, IndexError) as exc:
        raise RuntimeError(f"WPS automation returned invalid identity JSON: {raw[-1000:]}") from exc
    install_path = Path(str(identity.get("installation_path", "")))
    executable = next(
        (candidate for name in ("wps.exe", "wpsoffice.exe") for candidate in (install_path / name,) if candidate.is_file()),
        None,
    )
    if executable is None and install_path.is_dir():
        executable = next(
            (candidate for name in ("wps.exe", "wpsoffice.exe") for candidate in install_path.rglob(name)),
            None,
        )
    identity["executable_path"] = str(executable.resolve()) if executable else ""
    identity["executable_sha256"] = sha256(executable) if executable else ""
    return identity


def wps_identity() -> dict[str, Any]:
    system = platform.system()
    if system == "Darwin":
        return macos_wps_identity()
    if system == "Windows":
        return windows_wps_automation("identity")
    raise RuntimeError(f"controlled WPS export is unsupported on {system}")


def accessibility_preflight() -> dict[str, Any]:
    if platform.system() == "Windows":
        identity = windows_wps_automation("identity")
        return {
            "accessibility": "PASS",
            "automation": "PASS",
            "automation_prog_id": identity.get("automation_prog_id"),
            "export_api": "Document.ExportAsFixedFormat",
            "export_format": 17,
        }
    subprocess.run(["open", "-a", str(WPS_APP)], check=True)
    deadline = time.time() + 20
    last_error = ""
    while time.time() < deadline:
        try:
            menus = run_osascript(
                'tell application "System Events" to tell process "WPS Office" '
                'to get name of menu items of menu 1 of menu bar item "文件" of menu bar 1'
            )
            if "输出为PDF" in menus:
                run_osascript(
                    'tell application "System Events" to tell process "WPS Office"\n'
                    'if exists window "输出为PDF" then\n'
                    'click (first button of window "输出为PDF" whose description is "关闭按钮")\n'
                    'end if\n'
                    'end tell'
                )
                return {"accessibility": "PASS", "file_menu_contains_export_pdf": True}
        except Exception as exc:  # pragma: no cover - environment/UI dependent
            last_error = str(exc)
        time.sleep(0.5)
    raise RuntimeError(f"WPS accessibility preflight failed: {last_error}")


def wait_for_document(filename: str, timeout: int = 90) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            windows = run_osascript(
                'tell application "System Events" to tell process "WPS Office" to get name of windows'
            )
            if filename in windows:
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"WPS did not open controlled working copy: {filename}")


def invoke_export_dialog() -> None:
    run_osascript(
        'tell application "System Events" to tell process "WPS Office"\n'
        'set frontmost to true\n'
        'click menu item "输出为PDF..." of menu 1 of menu bar item "文件" of menu bar 1\n'
        'end tell'
    )
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            windows = run_osascript(
                'tell application "System Events" to tell process "WPS Office" to get name of windows'
            )
            if "输出为PDF" in windows:
                time.sleep(2)
                return
        except Exception:
            pass
        time.sleep(0.25)
    raise RuntimeError("WPS PDF export dialog did not appear")


def start_export() -> None:
    geometry = run_osascript(
        'tell application "System Events" to tell process "WPS Office" to tell window "输出为PDF"\n'
        'set p to position\n'
        'set s to size\n'
        'return (item 1 of p as text) & "," & (item 2 of p as text) & "," & (item 1 of s as text) & "," & (item 2 of s as text)\n'
        'end tell'
    )
    x, y, width, height = [int(value) for value in geometry.split(",")]
    output_location = (round(x + width * 0.85), round(y + height * 0.82))
    start_button = (round(x + width * 0.82), round(y + height * 0.94))
    run_osascript(
        'tell application "System Events"\n'
        'tell process "WPS Office" to set frontmost to true\n'
        f'click at {{{output_location[0]},{output_location[1]}}}\n'
        'delay 0.2\n'
        'key code 36\n'
        'delay 0.3\n'
        f'click at {{{start_button[0]},{start_button[1]}}}\n'
        'end tell'
    )


def wait_for_fresh_pdf(path: Path, started_epoch: float, timeout: int = 180) -> None:
    deadline = time.time() + timeout
    stable_size = -1
    stable_rounds = 0
    while time.time() < deadline:
        if path.is_file() and path.stat().st_mtime >= started_epoch - 1:
            size = path.stat().st_size
            if size > 1000 and size == stable_size:
                stable_rounds += 1
                if stable_rounds >= 3:
                    return
            else:
                stable_rounds = 0
                stable_size = size
        time.sleep(0.5)
    raise RuntimeError(f"fresh WPS PDF was not created: {path}")


def locate_fresh_unique_pdf(filename: str, started_epoch: float, timeout: int = 240, expected: Path | None = None) -> Path:
    deadline = time.time() + timeout
    stable: dict[Path, tuple[int, int]] = {}
    home = Path.home().resolve()
    # 优先直接检查受控导出的预期路径（attempt 目录）。工作区为隐藏目录
    # （如 .workbuddy），Spotlight 不收录，mdfind 查不到时必须能用预期路径兜底。
    expected_rounds = 0
    expected_size = -1
    while time.time() < deadline:
        if expected is not None and expected.is_file():
            stat = expected.stat()
            if stat.st_mtime >= started_epoch - 1 and stat.st_size > 1000:
                if stat.st_size == expected_size:
                    expected_rounds += 1
                else:
                    expected_rounds = 0
                    expected_size = stat.st_size
                if expected_rounds >= 3:
                    return expected
        try:
            completed = subprocess.run(
                ["mdfind", "-onlyin", str(home), f"kMDItemFSName == '{filename}'c"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
        except subprocess.TimeoutExpired:
            completed = None
        if completed is not None:
            candidates = [Path(line).resolve() for line in completed.stdout.splitlines() if line.strip()]
            for candidate in candidates:
                try:
                    stat = candidate.stat()
                except OSError:
                    continue
                if not candidate.is_file() or stat.st_mtime < started_epoch - 1 or stat.st_size <= 1000:
                    continue
                previous_size, rounds = stable.get(candidate, (-1, 0))
                rounds = rounds + 1 if previous_size == stat.st_size else 0
                stable[candidate] = (stat.st_size, rounds)
                if rounds >= 3:
                    return candidate
        time.sleep(0.5)
    raise RuntimeError(f"fresh unique WPS PDF was not located: {filename}")


def export(
    docx: Path,
    pdf: Path,
    receipt: Path,
    replace: bool,
    format_profile_id: str | None = None,
    historical_review: bool = False,
) -> dict[str, Any]:
    docx = docx.expanduser().resolve()
    pdf = pdf.expanduser().resolve()
    receipt = receipt.expanduser().resolve()
    if format_profile_id is None:
        format_profile_id = detect_format_profile_id(docx)
    if format_profile_id not in SUPPORTED_FORMAT_PROFILE_IDS:
        raise RuntimeError(f"unsupported feasibility format profile: {format_profile_id}")
    if format_profile_id != FORMAT_PROFILE_ID and not historical_review:
        raise RuntimeError("V1/V2 export requires explicit historical_review=True; new work uses V3")
    if not docx.is_file() or docx.suffix.lower() != ".docx":
        raise RuntimeError("candidate DOCX is missing")
    if pdf.suffix.lower() != ".pdf":
        raise RuntimeError("output must use .pdf")
    if pdf.exists() and not replace:
        raise RuntimeError("output PDF already exists; pass --replace explicitly")
    if receipt.exists() and not replace:
        raise RuntimeError("receipt already exists; pass --replace explicitly")

    source_sha = sha256(docx)
    script_path = Path(__file__).resolve()
    script_sha = sha256(script_path)
    app = wps_identity()

    attempt_id = str(uuid.uuid4())
    evidence_root = receipt.parent / f"{receipt.stem}_assets" / attempt_id
    evidence_root.mkdir(parents=True, exist_ok=False)
    working_copy = evidence_root / f"wps_export_{attempt_id}.docx"
    shutil.copy2(docx, working_copy)
    if sha256(working_copy) != source_sha:
        raise RuntimeError("controlled working copy SHA mismatch")
    fresh_pdf = evidence_root / f"wps_export_{attempt_id}.pdf"

    started_at = now_iso()
    started_epoch = time.time()
    system = platform.system()
    if system == "Darwin":
        subprocess.run(["open", "-a", str(WPS_APP), str(working_copy)], check=True)
        wait_for_document(working_copy.name)
        preflight = accessibility_preflight()
        invoke_export_dialog()
        start_export()
        raw_wps_pdf = locate_fresh_unique_pdf(working_copy.with_suffix(".pdf").name, started_epoch, expected=fresh_pdf)
        wps_output_directory = raw_wps_pdf.parent
        if raw_wps_pdf.resolve() != fresh_pdf.resolve():
            shutil.copy2(raw_wps_pdf, fresh_pdf)
        # WPS may already export into this unique attempt directory.  Keep
        # freshness and byte binding checks even when no copy is necessary.
        wait_for_fresh_pdf(fresh_pdf, started_epoch)
        export_method = MACOS_EXPORT_METHOD
    elif system == "Windows":
        preflight = accessibility_preflight()
        app = windows_wps_automation("export", working_copy, fresh_pdf)
        wait_for_fresh_pdf(fresh_pdf, started_epoch)
        raw_wps_pdf = fresh_pdf
        wps_output_directory = fresh_pdf.parent
        export_method = WINDOWS_EXPORT_METHOD
    else:
        raise RuntimeError(f"controlled WPS export is unsupported on {system}")
    if not fresh_pdf.is_file() or sha256(fresh_pdf) != sha256(raw_wps_pdf):
        raise RuntimeError("WPS export did not create the expected PDF")

    pdf.parent.mkdir(parents=True, exist_ok=True)
    if pdf.exists():
        pdf.unlink()
    shutil.copy2(fresh_pdf, pdf)
    pdf_sha = sha256(pdf)
    finished_at = now_iso()
    receipt_payload = {
        "schema_version": SCHEMA_VERSION,
        "status": "PASS",
        "format_profile_id": format_profile_id,
        "historical_artifact_review": historical_review,
        "review_mode": "historical_artifact_audit" if historical_review else "current_wps_export",
        "release_eligible": False,
        "export_method": export_method,
        "export_attempt_id": attempt_id,
        "source_docx_path": str(docx),
        "source_docx_sha256": source_sha,
        "working_copy_path": str(working_copy),
        "working_copy_sha256": sha256(working_copy),
        "fresh_temp_pdf_path": str(fresh_pdf),
        "wps_raw_output_path": str(raw_wps_pdf),
        "wps_raw_output_sha256": sha256(raw_wps_pdf),
        "wps_output_directory": str(wps_output_directory),
        "output_pdf_path": str(pdf),
        "output_pdf_sha256": pdf_sha,
        "output_preexisted": False,
        "export_started_at": started_at,
        "export_finished_at": finished_at,
        "script_path": str(script_path),
        "script_sha256": script_sha,
        "wps_application": app,
        "accessibility_preflight": preflight,
    }
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(receipt_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return receipt_payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--docx", type=Path)
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--replace", action="store_true")
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument(
        "--format-profile-id",
        choices=sorted(SUPPORTED_FORMAT_PROFILE_IDS),
        default=None,
        help="format profile to bind into the receipt (new work defaults to V3)",
    )
    parser.add_argument("--historical-review", action="store_true", help="Explicit historical V1/V2 export only")
    parser.add_argument(
        "--background-only", action="store_true",
        help="execution_surface=background_only: refuse to drive the WPS UI (also via BEIMING_EXECUTION_SURFACE)",
    )
    args = parser.parse_args()
    if args.background_only or os.environ.get("BEIMING_EXECUTION_SURFACE") == "background_only":
        # runtime-portability.md: the user forbade foreground apps, so the native gate is blocked, not failed.
        report = {
            "status": "BLOCKED_BY_USER_BACKGROUND_POLICY",
            "schema_version": SCHEMA_VERSION,
            "release_eligible": False,
            "delivery_state": "REVIEW_COPY_NOT_NATIVE_VERIFIED",
            "note": "只后台运行：不打开 WPS 界面。交付件标“审阅稿（未经 WPS 原生验收）”；用户同意前台运行后再导出。",
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 3
    if args.preflight:
        report = {
            "status": "PASS",
            "schema_version": SCHEMA_VERSION,
            "format_profile_id": args.format_profile_id or FORMAT_PROFILE_ID,
            "historical_artifact_review": args.historical_review,
            "review_mode": "historical_artifact_audit" if args.historical_review else "export_preflight",
            "release_eligible": False,
            "wps_application": wps_identity(),
            "accessibility_preflight": accessibility_preflight(),
            "script_path": str(Path(__file__).resolve()),
            "script_sha256": sha256(Path(__file__).resolve()),
        }
    elif args.docx and args.pdf and args.receipt:
        report = export(args.docx, args.pdf, args.receipt, args.replace, args.format_profile_id, args.historical_review)
    else:
        parser.error("provide --preflight or --docx --pdf --receipt")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
