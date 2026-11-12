#!/usr/bin/env python3
"""北冥 Skill 组运行环境自检。

在任一 Agent 平台（Claude Code、Codex、WorkBuddy、TRAE、豆包工作等）安装后运行：
    python3 beiming-writing/scripts/check_environment.py
输出 JSON：Python 版本、依赖、系统工具、11 个 Skill 是否并列安装、SKILL.md 中的跨 Skill 路径能否解析，
以及据此可运行/需记 BLOCKED_TOOLING 的校验门。只读，不安装任何东西。
"""
from __future__ import annotations

import importlib.util
import json
import platform
import re
import shutil
import sys
from pathlib import Path

SUITE = (
    "beiming-writing", "beiming-order-triage", "beiming-source-intake", "beiming-client-liaison",
    "beiming-outline-planning", "beiming-business-plan", "beiming-financing-plan", "beiming-feasibility-study",
    "beiming-project-proposal", "beiming-finance-review", "beiming-delivery-qa",
)
PACKAGES = {"openpyxl": "openpyxl", "pypdf": "pypdf", "docx": "python-docx"}
# 每个校验门需要的依赖；缺任何一项时该门只能记 BLOCKED_TOOLING。
GATES = {
    "client_liaison_packet (validate_client_liaison.py)": [],
    "commercial_finance_first (validate_commercial_finance_first.py)": ["openpyxl"],
    "feasibility_finance_first (validate_feasibility_finance_first.py)": ["openpyxl"],
    "feasibility_word_layout (validate_feasibility_word_layout.py)": ["pypdf", "pdftoppm"],
    "master_regression_artifacts (validate_master_regression_artifacts.py)": ["pypdf"],
    "feasibility_teacher_depth (validate_feasibility_teacher_depth.py)": ["docx"],
    "wps_signoff (export_feasibility_wps_pdf.py)": ["wps"],
    # execution_surface=background_only: headless LibreOffice render + pdftoppm, with Chinese fonts present.
    "background_render (soffice --headless)": ["soffice", "pdftoppm", "cjk_fonts", "fontconfig_asset"],
}
# Font families the formal templates use; a background render without them substitutes glyphs (runtime-portability.md).
CJK_FONT_FAMILIES = {
    "fangsong": ("fangsong", "仿宋", "simfang", "stfangsong"),
    "song": ("simsun", "宋体", "songti", "stsong", "nsimsun"),
    "hei": ("simhei", "黑体", "heiti", "stheiti", "pingfang"),
}
FONT_DIRS = ("/Library/Fonts", "/System/Library/Fonts", "/System/Library/Fonts/Supplemental", "~/Library/Fonts",
             "/usr/share/fonts", "/usr/local/share/fonts", "~/.fonts", "~/.local/share/fonts", "C:/Windows/Fonts",
             "/Applications/WPS Office.app/Contents/Resources/office6/fonts")
# ``../beiming-x/...`` (relative to a Skill) and ``beiming-x/...`` (relative to the skills root) both resolve
# against the skills root when the suite is installed as sibling folders.
RELATIVE_REF = re.compile(r"(?<![\w/-])(?:\.\./)?(beiming-[a-z0-9-]+)/([\w./-]+\.(?:md|json|py|xlsx|docx))")


def wps_available() -> bool:
    if platform.system() == "Darwin":
        return Path("/Applications/WPS Office.app").exists()
    return any(shutil.which(name) for name in ("wps", "et", "wpp", "wps.exe"))


def soffice_path() -> str | None:
    found = shutil.which("soffice") or shutil.which("libreoffice")
    mac_app = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    return found or (str(mac_app) if mac_app.exists() else None)


def cjk_fonts() -> dict[str, bool]:
    names: list[str] = []
    for folder in FONT_DIRS:
        root = Path(folder).expanduser()
        if root.is_dir():
            names.extend(p.name.lower() for p in root.rglob("*") if p.suffix.lower() in (".ttf", ".ttc", ".otf"))
    return {family: any(key in name for name in names for key in keys) for family, keys in CJK_FONT_FAMILIES.items()}


def main() -> int:
    skills_root = Path(__file__).resolve().parents[2]
    present = {name: (skills_root / name / "SKILL.md").is_file() for name in SUITE}
    missing_refs = []
    for name in SUITE:
        skill_md = skills_root / name / "SKILL.md"
        if not skill_md.is_file():
            continue
        for target_skill, rel in set(RELATIVE_REF.findall(skill_md.read_text(encoding="utf-8"))):
            if not (skills_root / target_skill / rel).exists():
                missing_refs.append(f"{name} -> {target_skill}/{rel}")
    tools = {module: importlib.util.find_spec(module) is not None for module in PACKAGES}
    tools["pdftoppm"] = shutil.which("pdftoppm") is not None
    tools["wps"] = wps_available()
    tools["soffice"] = soffice_path() is not None
    # 无界面 LibreOffice 看不到系统中文字体，必须带上这份配置（runtime-portability“只在后台运行”第 4 条）。
    tools["fontconfig_asset"] = (skills_root / "beiming-writing/assets/fonts/beiming-fontconfig.conf").is_file()
    fonts = cjk_fonts()
    tools["cjk_fonts"] = all(fonts.values())
    python_ok = sys.version_info >= (3, 10)
    gates = {gate: ("RUNNABLE" if python_ok and all(tools[d] for d in deps) else
                    "BLOCKED_TOOLING: missing " + ", ".join(d for d in deps if not tools[d]) if python_ok else
                    "BLOCKED_TOOLING: Python >= 3.10 required")
             for gate, deps in GATES.items()}
    report = {
        "python": {"version": platform.python_version(), "ok": python_ok, "executable": sys.executable},
        "platform": platform.platform(),
        "skills_root": str(skills_root),
        "suite_installed_as_siblings": all(present.values()),
        "missing_skills": [name for name, ok in present.items() if not ok],
        "unresolved_cross_skill_references": sorted(missing_refs),
        "dependencies": tools,
        "pip_install_hint": "python3 -m pip install -r beiming-writing/requirements.txt",
        "gates": gates,
        "cjk_fonts": fonts,
        "background_render_note": "只后台运行时用 beiming-delivery-qa/scripts/render_docx_background.py 渲染（自动带上 beiming-writing/assets/fonts/beiming-fontconfig.conf）；cjk_fonts 有 false 项时，交付说明记 FONT_SUBSTITUTED。",
        "status": "READY" if python_ok and all(present.values()) and not missing_refs and all(
            tools[d] for d in ("openpyxl", "pypdf", "docx", "pdftoppm")) else "DEGRADED",
        "note": "DEGRADED 时仍可按 SKILL.md 工作，但标为 BLOCKED_TOOLING 的门不得记 PASS；WPS 仅可研正式签发需要。",
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["suite_installed_as_siblings"] and not missing_refs else 1


if __name__ == "__main__":
    raise SystemExit(main())
