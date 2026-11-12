#!/usr/bin/env python3
"""Build a self-contained, privacy-normalized BeiMing Skill package for Windows."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
SOURCE_SKILLS = REPO_ROOT / "skills"
TEMPLATE_ROOT = HERE / "beiming-windows-package"
PACKAGE_VERSION = "20260907_v7"
PACKAGE_BASENAME = f"北冥Skill_Windows全量迁移包_{PACKAGE_VERSION}"
SKILLS = (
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
)
TEMPLATE_FILES = (
    "common.ps1",
    "install.ps1",
    "verify.ps1",
    "rollback.ps1",
    "uninstall.ps1",
    "check-environment.ps1",
    "install.cmd",
    "verify.cmd",
    "verify-full.cmd",
    "rollback.cmd",
    "uninstall.cmd",
    "安装北冥Skill.cmd",
    "验证北冥Skill.cmd",
    "验证完整运行环境.cmd",
    "回滚上一次安装.cmd",
    "卸载北冥Skill.cmd",
    "使用说明.md",
    "版本清单.md",
    "Windows兼容说明.md",
    "交给Codex安装的提示词.md",
    "PACKAGE_INFO.json",
    "requirements-windows.txt",
)
TEXT_EXTENSIONS = {".md", ".json", ".yaml", ".yml", ".py", ".txt"}
WINDOWS_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def excluded(path: Path) -> bool:
    return path.name == ".DS_Store" or path.suffix.lower() == ".pyc" or "__pycache__" in path.parts or path.name.startswith("._")


def normalize_text(text: str, suffix: str) -> str:
    replacements = (
        ("/Users/fangyuan/Documents/New project/skills/", "~/.agents/skills/"),
        ("/Users/fangyuan/Documents/New project/tools/", "[源工作台工具：Windows运行包不依赖]/"),
        ("/Users/fangyuan/Documents/北冥文案/", "[源电脑外置校准资料：运行包未包含]/"),
        ("/Users/fangyuan/Desktop/", "[源电脑外置资料：运行包未包含]/"),
        ("/Users/fangyuan/Library/Containers/", "[源电脑外置客户资料：运行包未包含]/"),
        ("/Users/fangyuan/", "[源电脑外置路径]/"),
    )
    for source, target in replacements:
        text = text.replace(source, target)
    text = re.sub(r"wxid_[A-Za-z0-9_]+", "[已脱敏微信账号]", text)
    if suffix == ".md":
        text = text.replace("```bash", "```powershell")
        text = text.replace("python3 ", "python ")
        text = re.sub(r" \\\n", " `\n", text)
    return text


def validate_relative_path(relative: str) -> None:
    path = PurePosixPath(relative)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise RuntimeError(f"unsafe package path: {relative}")
    if len(relative) > 180:
        raise RuntimeError(f"package path is too long for portable Windows install: {relative}")
    for part in path.parts:
        if part.endswith((" ", ".")) or re.search(r'[<>:"\\|?*\x00-\x1f]', part):
            raise RuntimeError(f"Windows-incompatible path segment: {relative}")
        stem = part.split(".", 1)[0].casefold()
        if stem in WINDOWS_RESERVED:
            raise RuntimeError(f"Windows reserved path segment: {relative}")


def copy_skill_tree(destination: Path) -> None:
    seen: set[str] = set()
    for skill in SKILLS:
        source_root = SOURCE_SKILLS / skill
        if not (source_root / "SKILL.md").is_file():
            raise RuntimeError(f"missing source skill: {skill}")
        for source in sorted(source_root.rglob("*")):
            if excluded(source):
                continue
            if source.is_symlink():
                raise RuntimeError(f"source skill contains a symlink: {source}")
            if not source.is_file():
                continue
            relative = source.relative_to(SOURCE_SKILLS).as_posix()
            validate_relative_path(relative)
            folded = relative.casefold()
            if folded in seen:
                raise RuntimeError(f"case-insensitive duplicate source path: {relative}")
            seen.add(folded)
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.suffix.lower() in TEXT_EXTENSIONS:
                text = source.read_text(encoding="utf-8", errors="strict")
                target.write_text(normalize_text(text, source.suffix.lower()), encoding="utf-8", newline="\n")
            else:
                shutil.copy2(source, target)

    private_release = destination / "beiming-client-liaison" / "references" / "client-liaison-corpus-release.json"
    private_release.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "release_id": "beiming-client-liaison-20260907-v3",
                "portable_runtime_status": "PRIVATE_RELEASE_EVIDENCE_NOT_BUNDLED",
                "release_eligible": False,
                "reason": "原始电话语料、交叉验证报告和源工作台工具不属于日常运行依赖，未随Windows迁移包扩散。",
                "ordinary_project_validator": "../scripts/validate_client_liaison.py",
                "note": "不得在目标电脑把本占位文件描述为CLIENT_LIAISON_CORPUS_FIT已重新通过。",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
        newline="\n",
    )


def write_template_files(package_root: Path) -> None:
    for name in TEMPLATE_FILES:
        source = TEMPLATE_ROOT / name
        if not source.is_file():
            raise RuntimeError(f"missing Windows package template: {name}")
        target = package_root / name
        text = source.read_text(encoding="utf-8")
        if source.suffix.lower() == ".ps1":
            target.write_text(text.replace("\r\n", "\n"), encoding="utf-8-sig", newline="\r\n")
        elif source.suffix.lower() == ".cmd":
            target.write_text(text.replace("\r\n", "\n"), encoding="utf-8", newline="\r\n")
        else:
            target.write_text(text, encoding="utf-8", newline="\r\n" if source.suffix.lower() == ".md" else "\n")

    maintenance = package_root / "maintenance"
    maintenance.mkdir()
    smoke_source = TEMPLATE_ROOT / "windows-runtime-smoke.py"
    shutil.copy2(smoke_source, maintenance / smoke_source.name)


def manifest_lines(root: Path, exclude: set[str] | None = None) -> list[str]:
    exclude = set() if exclude is None else exclude
    files = []
    seen: set[str] = set()
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(root).as_posix()
        if relative in exclude:
            continue
        validate_relative_path(relative)
        folded = relative.casefold()
        if folded in seen:
            raise RuntimeError(f"case-insensitive duplicate staged path: {relative}")
        seen.add(folded)
        files.append(f"{sha256(path)}  {relative}")
    return files


def tree_digest(root: Path) -> str:
    payload = "\n".join(manifest_lines(root)).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build(output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="beiming-windows-package-") as temporary:
        stage = Path(temporary) / PACKAGE_BASENAME
        skills_destination = stage / "skills"
        skills_destination.mkdir(parents=True)
        copy_skill_tree(skills_destination)
        write_template_files(stage)

        info_path = stage / "PACKAGE_INFO.json"
        info = json.loads(info_path.read_text(encoding="utf-8"))
        if info.get("package_version") != PACKAGE_VERSION or info.get("skill_count") != len(SKILLS):
            raise RuntimeError("PACKAGE_INFO template does not match packager constants")
        info["skill_file_count"] = len([path for path in skills_destination.rglob("*") if path.is_file()])
        info["source_skill_tree_sha256"] = tree_digest(skills_destination)
        info["built_at_utc"] = datetime.now(timezone.utc).isoformat()
        info_path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")

        skills_manifest = stage / "SKILLS_MANIFEST.sha256"
        skills_manifest.write_text("\n".join(manifest_lines(skills_destination)) + "\n", encoding="utf-8", newline="\n")
        full_manifest = stage / "MANIFEST.sha256"
        full_manifest.write_text("\n".join(manifest_lines(stage, {"MANIFEST.sha256"})) + "\n", encoding="utf-8", newline="\n")

        forbidden_patterns = ("/Users/fangyuan/", "wxid_")
        for path in stage.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in TEXT_EXTENSIONS | {".ps1", ".cmd"}:
                continue
            text = path.read_text(encoding="utf-8-sig" if path.suffix.lower() == ".ps1" else "utf-8")
            for pattern in forbidden_patterns:
                if pattern in text:
                    raise RuntimeError(f"portable package still contains {pattern}: {path.relative_to(stage)}")
        if any(excluded(path) for path in stage.rglob("*")):
            raise RuntimeError("portable package contains excluded cache files")

        zip_path = output_dir / f"{PACKAGE_BASENAME}.zip"
        sha_path = output_dir / f"{PACKAGE_BASENAME}.zip.sha256"
        temporary_zip = output_dir / f".{PACKAGE_BASENAME}.{os.getpid()}.tmp"
        if temporary_zip.exists():
            temporary_zip.unlink()
        with zipfile.ZipFile(temporary_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(stage.rglob("*")):
                if not path.is_file():
                    continue
                arcname = f"{PACKAGE_BASENAME}/{path.relative_to(stage).as_posix()}"
                archive.write(path, arcname)
        os.replace(temporary_zip, zip_path)
        sha_path.write_text(f"{sha256(zip_path)}  {zip_path.name}\n", encoding="utf-8", newline="\n")
        return zip_path, sha_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("output_dir", nargs="?", type=Path, default=Path.home() / "Desktop")
    args = parser.parse_args()
    zip_path, sha_path = build(args.output_dir.expanduser().resolve())
    print(zip_path)
    print(sha_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
