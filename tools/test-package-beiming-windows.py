#!/usr/bin/env python3
"""Cross-platform structural and runtime tests for the Windows BeiMing package."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


HERE = Path(__file__).resolve().parent
PACKAGER = HERE / "package-beiming-windows.py"
EXPECTED_SKILLS = {
    "beiming-writing",
    "beiming-order-triage",
    "beiming-client-liaison",
    "beiming-source-intake",
    "beiming-outline-planning",
    "beiming-business-plan",
    "beiming-financing-plan",
    "beiming-feasibility-study",
    "beiming-finance-review",
    "beiming-delivery-qa",
}


def fail(message: str) -> None:
    raise AssertionError(message)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_manifest(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        digest, relative = line.split("  ", 1)
        folded = relative.casefold()
        if folded in (item.casefold() for item in result):
            fail(f"manifest duplicate: {relative}")
        result[relative] = digest
    return result


def verify_manifest(root: Path, manifest: Path, excluded: set[str]) -> None:
    expected = read_manifest(manifest)
    actual = {
        path.relative_to(root).as_posix(): sha256(path)
        for path in root.rglob("*")
        if path.is_file() and path.relative_to(root).as_posix() not in excluded
    }
    if expected != actual:
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        changed = sorted(key for key in set(actual) & set(expected) if actual[key] != expected[key])
        fail(f"manifest mismatch missing={missing} extra={extra} changed={changed}")


def bundled_python() -> Path:
    candidate = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
    return candidate if candidate.is_file() else Path(sys.executable)


def run_runtime_tests(skills: Path) -> None:
    python = bundled_python()
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUTF8"] = "1"
    commands = (
        [str(python), str(skills / "beiming-delivery-qa/scripts/test_windows_wps_portability.py"), "-q"],
        [str(python), str(skills / "beiming-finance-review/scripts/validate_feasibility_financial_template.py"), "--self-test"],
        [str(python), str(skills / "beiming-writing/scripts/validate_mode_isolation.py")],
    )
    for command in commands:
        completed = subprocess.run(command, capture_output=True, text=True, env=env, check=False)
        if completed.returncode != 0:
            fail(f"runtime test failed: {' '.join(command)}\n{completed.stdout[-2000:]}\n{completed.stderr[-2000:]}")


def run_powershell_tests(package: Path, pwsh: Path, root: Path) -> None:
    if not pwsh.is_file():
        fail(f"pwsh not found: {pwsh}")
    parse_command = (
        "$failed=0; Get-ChildItem -LiteralPath $env:PS_ROOT -Filter *.ps1 | ForEach-Object {"
        "$t=$null;$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile($_.FullName,[ref]$t,[ref]$e);"
        "if($e.Count){$failed+=$e.Count}};if($failed){exit 1}"
    )
    env = os.environ.copy()
    env["PS_ROOT"] = str(package)
    parsed = subprocess.run([str(pwsh), "-NoLogo", "-NoProfile", "-Command", parse_command], env=env, check=False)
    if parsed.returncode != 0:
        fail("PowerShell parser rejected package scripts")

    user = root / "PowerShell 测试用户"
    documents = user / "我的 文档"
    (user / ".agents/skills/beiming-writing").mkdir(parents=True)
    (user / ".agents/skills/unrelated").mkdir(parents=True)
    (user / ".codex/skills/beiming-order-triage").mkdir(parents=True)
    documents.mkdir(parents=True)
    (user / ".agents/skills/beiming-writing/old.txt").write_text("old", encoding="utf-8")
    (user / ".agents/skills/unrelated/keep.txt").write_text("keep", encoding="utf-8")
    (user / ".codex/skills/beiming-order-triage/old.txt").write_text("legacy", encoding="utf-8")
    test_env = env.copy()
    test_env.update(
        {
            "BEIMING_PACKAGE_TEST_MODE": "1",
            "BEIMING_TEST_USERPROFILE": str(user),
            "BEIMING_TEST_DOCUMENTS": str(documents),
            "USERPROFILE": str(user),
        }
    )

    def run_ps(script: str, *arguments: str, expected: int = 0, extra_env: dict[str, str] | None = None):
        current_env = test_env.copy()
        if extra_env:
            current_env.update(extra_env)
        completed = subprocess.run(
            [str(pwsh), "-NoLogo", "-NoProfile", "-File", str(package / script), *arguments],
            capture_output=True,
            text=True,
            env=current_env,
            check=False,
        )
        if completed.returncode != expected:
            fail(f"PowerShell {script} expected {expected}, got {completed.returncode}\n{completed.stdout}\n{completed.stderr}")
        return completed

    run_ps("install.ps1", "-Quiet")
    run_ps("verify.ps1", "-Quiet")

    fake = root / "PowerShell fake newer package"
    shutil.copytree(package, fake)
    fake_skill = fake / "skills/beiming-writing/SKILL.md"
    fake_skill.write_text(fake_skill.read_text(encoding="utf-8") + "\nFAKE NEW PACKAGE\n", encoding="utf-8")
    fake_info = json.loads((fake / "PACKAGE_INFO.json").read_text(encoding="utf-8"))
    fake_info["package_version"] = "20991231_v1"
    (fake / "PACKAGE_INFO.json").write_text(json.dumps(fake_info, ensure_ascii=False, indent=2), encoding="utf-8")

    def rewrite_manifest(base: Path, output: Path, excluded: set[str]) -> None:
        rows = [
            f"{sha256(path)}  {path.relative_to(base).as_posix()}"
            for path in sorted(base.rglob("*"))
            if path.is_file() and path.relative_to(base).as_posix() not in excluded
        ]
        output.write_text("\n".join(rows) + "\n", encoding="utf-8")

    rewrite_manifest(fake / "skills", fake / "SKILLS_MANIFEST.sha256", set())
    rewrite_manifest(fake, fake / "MANIFEST.sha256", {"MANIFEST.sha256"})
    fake_verify = subprocess.run(
        [str(pwsh), "-NoLogo", "-NoProfile", "-File", str(fake / "verify.ps1"), "-Quiet"],
        capture_output=True,
        text=True,
        env=test_env,
        check=False,
    )
    if fake_verify.returncode == 0 or "当前安装版本不是本包版本" not in (fake_verify.stdout + fake_verify.stderr):
        fail("new package incorrectly verified an older installed version")

    for script in ("install.ps1", "verify.ps1", "rollback.ps1"):
        upgraded = subprocess.run(
            [str(pwsh), "-NoLogo", "-NoProfile", "-File", str(fake / script), "-Quiet"],
            capture_output=True,
            text=True,
            env=test_env,
            check=False,
        )
        if upgraded.returncode != 0:
            fail(f"upgrade lifecycle failed at {script}\n{upgraded.stdout}\n{upgraded.stderr}")
    run_ps("verify.ps1", "-Quiet")

    current = documents / "北冥Skill工作台/current.json"
    backups = documents / "北冥Skill工作台/backups"
    before_state = current.read_bytes()
    before_backups = sorted(path.name for path in backups.iterdir())
    run_ps("install.ps1", "-Quiet")
    if current.read_bytes() != before_state or sorted(path.name for path in backups.iterdir()) != before_backups:
        fail("same-version PowerShell reinstall was not a strict NOOP")
    run_ps("rollback.ps1", "-Quiet")
    if not (user / ".agents/skills/beiming-writing/old.txt").is_file():
        fail("PowerShell rollback did not restore old Agents content")
    if not (user / ".codex/skills/beiming-order-triage/old.txt").is_file():
        fail("PowerShell rollback did not restore old Codex content")
    run_ps("install.ps1", "-Quiet")
    run_ps("uninstall.ps1", "-Quiet")
    if any((user / ".agents/skills" / skill).exists() for skill in EXPECTED_SKILLS):
        fail("PowerShell uninstall left a managed entry")
    if (user / ".agents/skills/unrelated/keep.txt").read_text(encoding="utf-8") != "keep":
        fail("PowerShell flow changed unrelated Skill content")

    failed_user = root / "PowerShell 元数据失败用户"
    failed_documents = failed_user / "文档"
    (failed_user / ".agents/skills/beiming-writing").mkdir(parents=True)
    failed_documents.mkdir(parents=True)
    (failed_user / ".agents/skills/beiming-writing/old.txt").write_text("old", encoding="utf-8")
    failed_env = {
        "BEIMING_TEST_USERPROFILE": str(failed_user),
        "BEIMING_TEST_DOCUMENTS": str(failed_documents),
        "USERPROFILE": str(failed_user),
        "BEIMING_PACKAGE_TEST_FAIL_STATE": "1",
    }
    failed = run_ps("install.ps1", "-Quiet", expected=1, extra_env=failed_env)
    if "INJECTED_TEST_STATE_WRITE_FAILURE" not in (failed.stdout + failed.stderr):
        fail("PowerShell metadata failure injection did not fire")
    if not (failed_user / ".agents/skills/beiming-writing/old.txt").is_file():
        fail("PowerShell metadata failure did not restore old entry")
    if (failed_user / ".agents/skills/beiming-order-triage").exists():
        fail("PowerShell metadata failure left a partial install")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pwsh", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="beiming-windows-test-") as temporary:
        root = Path(temporary)
        output = root / "输出 目录"
        completed = subprocess.run([sys.executable, str(PACKAGER), str(output)], capture_output=True, text=True, check=False)
        if completed.returncode != 0:
            fail(f"packager failed:\n{completed.stdout}\n{completed.stderr}")
        zips = list(output.glob("*.zip"))
        if len(zips) != 1:
            fail(f"expected one zip, got {len(zips)}")
        zip_path = zips[0]
        sidecar = Path(str(zip_path) + ".sha256")
        if not sidecar.is_file() or not sidecar.read_text(encoding="utf-8").startswith(sha256(zip_path)):
            fail("zip sidecar mismatch")

        unpacked = root / "解压 含空格"
        with zipfile.ZipFile(zip_path) as archive:
            archive.extractall(unpacked)
        package_roots = [path for path in unpacked.iterdir() if path.is_dir()]
        if len(package_roots) != 1:
            fail("expected one package root")
        package = package_roots[0]
        verify_manifest(package, package / "MANIFEST.sha256", {"MANIFEST.sha256"})
        verify_manifest(package / "skills", package / "SKILLS_MANIFEST.sha256", set())

        skills = package / "skills"
        actual_skills = {path.name for path in skills.iterdir() if path.is_dir()}
        if actual_skills != EXPECTED_SKILLS:
            fail(f"skill set mismatch: {actual_skills ^ EXPECTED_SKILLS}")
        for skill in EXPECTED_SKILLS:
            if not (skills / skill / "SKILL.md").is_file() or not (skills / skill / "agents/openai.yaml").is_file():
                fail(f"incomplete skill: {skill}")
        forbidden = [path for path in skills.rglob("*") if path.name == ".DS_Store" or path.suffix == ".pyc" or "__pycache__" in path.parts]
        if forbidden:
            fail(f"forbidden cache files: {forbidden[:3]}")

        for path in skills.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in {".md", ".json", ".yaml", ".yml", ".py", ".txt"}:
                continue
            text = path.read_text(encoding="utf-8")
            if "/Users/fangyuan/" in text or "wxid_" in text:
                fail(f"source identity leak: {path.relative_to(package)}")
        markdown = "\n".join(path.read_text(encoding="utf-8") for path in skills.rglob("*.md"))
        if "```bash" in markdown or "python3 " in markdown or " \\\n" in markdown:
            fail("Windows Markdown still contains Unix command syntax")

        portable_release = json.loads((skills / "beiming-client-liaison/references/client-liaison-corpus-release.json").read_text(encoding="utf-8"))
        if portable_release.get("portable_runtime_status") != "PRIVATE_RELEASE_EVIDENCE_NOT_BUNDLED" or portable_release.get("release_eligible") is not False:
            fail("private corpus release evidence was not fail-closed")

        for path in package.glob("*.ps1"):
            if not path.read_bytes().startswith(b"\xef\xbb\xbf"):
                fail(f"PowerShell 5.1 UTF-8 BOM missing: {path.name}")
            text = path.read_text(encoding="utf-8-sig")
            if "#requires -Version 5.1" not in text:
                fail(f"PowerShell 5.1 gate missing: {path.name}")
            if "Remove-Item -Recurse" in text or "rm -rf" in text:
                fail(f"destructive fallback in PowerShell: {path.name}")
        for path in package.glob("*.cmd"):
            data = path.read_bytes()
            if b"\r\n" not in data or b"\n" in data.replace(b"\r\n", b""):
                fail(f"CMD is not CRLF: {path.name}")

        info = json.loads((package / "PACKAGE_INFO.json").read_text(encoding="utf-8"))
        if info.get("platform") != "Windows" or info.get("skill_count") != 10 or info.get("runtime_mode") != "copy":
            fail("package info mismatch")
        if info.get("skill_file_count") != len([path for path in skills.rglob("*") if path.is_file()]):
            fail("package skill file count mismatch")

        run_runtime_tests(skills)
        if args.pwsh:
            run_powershell_tests(package, args.pwsh.expanduser().resolve(), root)
        print(
            "PASS: Windows package is complete, privacy-normalized, UTF-8/CRLF portable, "
            "and its cross-platform Python regressions pass"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
