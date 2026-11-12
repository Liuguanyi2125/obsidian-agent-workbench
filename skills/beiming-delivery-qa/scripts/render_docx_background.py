#!/usr/bin/env python3
"""Render a DOCX to PDF (and optional page images) with headless LibreOffice, then check the Chinese text survived.

runtime-portability.md“只在后台运行”第 3、4 条：后台渲染用 soffice --headless，渲染前指定中文字体配置，
渲染后先抽文字确认中文没有变成空白或乱码。LibreOffice 无界面时看不到系统中文字体，
中文会渲染成空白，PDF 抽字全是同一个字（2026-11-03 本机复现）。本脚本固定用
beiming-writing/assets/fonts/beiming-fontconfig.conf 和一次性的 LibreOffice 用户目录，不打开任何窗口。

结论：
- RENDER_PASS：PDF 里的中文字符和 DOCX 一致，字体都嵌入了文稿要求的字体。
- RENDER_PASS_FONT_SUBSTITUTED：中文正常，但用了替代字体；交付说明要记 FONT_SUBSTITUTED 并写明替代字体。
- RENDER_FAIL_CJK_LOST：中文丢了或变成同一个字，不得拿这份 PDF 看版面。
- BLOCKED_TOOLING：没装 LibreOffice，或超过时限没出结果。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path
from typing import Sequence
from xml.etree import ElementTree as ET

VALIDATOR_NAME = "render_docx_background"
VALIDATOR_VERSION = "1.0.0"
SKILLS_ROOT = Path(__file__).resolve().parents[2]
FONTCONFIG = SKILLS_ROOT / "beiming-writing/assets/fonts/beiming-fontconfig.conf"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
CJK = re.compile(r"[㐀-䶿一-鿿]")
TIMEOUT_SECONDS = 300  # runtime-portability 第 7 条：后台命令超过 5 分钟记 BLOCKED_TOOLING。
# 文稿字体名 → PDF 里可接受的嵌入字体名（小写、去空格比较）。
FONT_EQUIVALENTS = {
    "仿宋": ("fangsong", "stfangsong"), "仿宋_gb2312": ("fangsong", "stfangsong"), "fangsong": ("fangsong", "stfangsong"),
    "宋体": ("simsun", "songti", "stsong"), "simsun": ("simsun", "songti", "stsong"),
    "黑体": ("simhei", "heiti", "stheiti"), "simhei": ("simhei", "heiti", "stheiti"),
    "楷体": ("kaiti", "stkaiti"),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def soffice_path() -> str | None:
    mac_app = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    return shutil.which("soffice") or shutil.which("libreoffice") or (str(mac_app) if mac_app.exists() else None)


def docx_text_and_fonts(path: Path) -> tuple[str, set[str]]:
    texts: list[str] = []
    fonts: set[str] = set()
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not re.fullmatch(r"word/(?:document|header\d*|footer\d*|footnotes|endnotes)\.xml", name):
                continue
            root = ET.fromstring(archive.read(name))
            texts.extend(node.text or "" for node in root.iter(f"{W}t"))
            for rfonts in root.iter(f"{W}rFonts"):
                east_asia = rfonts.get(f"{W}eastAsia")
                if east_asia:
                    fonts.add(east_asia)
        if "word/styles.xml" in archive.namelist():
            for rfonts in ET.fromstring(archive.read("word/styles.xml")).iter(f"{W}rFonts"):
                if rfonts.get(f"{W}eastAsia"):
                    fonts.add(rfonts.get(f"{W}eastAsia"))
    return "".join(texts), fonts


def pdf_text_and_fonts(path: Path) -> tuple[str, set[str]]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    texts: list[str] = []
    fonts: set[str] = set()
    for page in reader.pages:
        texts.append(page.extract_text() or "")
        resources = page.get("/Resources") or {}
        for font in (resources.get("/Font") or {}).values():
            base = str(font.get_object().get("/BaseFont", ""))
            fonts.add(base.split("+", 1)[-1].lstrip("/"))
    return "\n".join(texts), fonts


def cjk_check(source_text: str, pdf_text: str) -> dict[str, object]:
    source = Counter(CJK.findall(source_text))
    rendered = Counter(CJK.findall(pdf_text))
    distinct_ratio = len(rendered) / len(source) if source else 1.0
    missing = sorted(set(source) - set(rendered))
    top_share = (rendered.most_common(1)[0][1] / sum(rendered.values())) if rendered else 0.0
    ok = not source or (distinct_ratio >= 0.9 and (len(source) < 5 or top_share < 0.5))
    return {
        "source_cjk_chars": sum(source.values()), "source_distinct": len(source),
        "pdf_cjk_chars": sum(rendered.values()), "pdf_distinct": len(rendered),
        "distinct_ratio": round(distinct_ratio, 4), "most_common_char_share": round(top_share, 4),
        "missing_sample": "".join(missing[:30]), "status": "PASS" if ok else "FAIL",
    }


def font_substitutions(requested: set[str], embedded: set[str]) -> list[str]:
    embedded_keys = {re.sub(r"[\s-]", "", name).lower() for name in embedded}
    missing = []
    for font in sorted(requested):
        accepted = FONT_EQUIVALENTS.get(font.lower(), (re.sub(r"\s", "", font).lower(),))
        if not any(key in name for name in embedded_keys for key in accepted):
            missing.append(font)
    return missing


def render(docx: Path, out_dir: Path, page_images: bool) -> dict[str, object]:
    out_dir.mkdir(parents=True, exist_ok=True)
    report: dict[str, object] = {
        "validator": {"name": VALIDATOR_NAME, "version": VALIDATOR_VERSION},
        "input": {"path": str(docx), "sha256": sha256(docx)},
        "fontconfig": {"path": str(FONTCONFIG), "sha256": sha256(FONTCONFIG)},
        "native_wps_verified": False,
    }
    soffice = soffice_path()
    if soffice is None:
        report.update(status="BLOCKED_TOOLING", reason="LibreOffice (soffice) not installed")
        return report
    env = dict(os.environ, FONTCONFIG_FILE=str(FONTCONFIG))
    with tempfile.TemporaryDirectory(prefix="beiming-lo-") as profile:
        command = [soffice, f"-env:UserInstallation={Path(profile).as_uri()}", "--headless", "--norestore",
                   "--convert-to", "pdf", "--outdir", str(out_dir), str(docx)]
        try:
            subprocess.run(command, env=env, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=False)
        except subprocess.TimeoutExpired:
            report.update(status="BLOCKED_TOOLING", reason=f"soffice exceeded {TIMEOUT_SECONDS}s")
            return report
    pdf = out_dir / (docx.stem + ".pdf")
    if not pdf.is_file():
        report.update(status="BLOCKED_TOOLING", reason="soffice produced no PDF")
        return report
    source_text, requested_fonts = docx_text_and_fonts(docx)
    pdf_text, embedded_fonts = pdf_text_and_fonts(pdf)
    check = cjk_check(source_text, pdf_text)
    substituted = font_substitutions(requested_fonts, embedded_fonts)
    report.update(pdf={"path": str(pdf), "sha256": sha256(pdf)}, cjk_text_check=check,
                  requested_east_asian_fonts=sorted(requested_fonts), embedded_fonts=sorted(embedded_fonts),
                  substituted_fonts=substituted)
    if page_images and shutil.which("pdftoppm"):
        subprocess.run(["pdftoppm", "-png", "-r", "80", str(pdf), str(out_dir / docx.stem)],
                       capture_output=True, timeout=TIMEOUT_SECONDS, check=False)
        report["page_images"] = sorted(str(p) for p in out_dir.glob(f"{docx.stem}-*.png"))
    if check["status"] != "PASS":
        report["status"] = "RENDER_FAIL_CJK_LOST"
    elif substituted:
        report["status"] = "RENDER_PASS_FONT_SUBSTITUTED"
    else:
        report["status"] = "RENDER_PASS"
    return report


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("docx", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True, help="PDF 和页图的输出目录")
    parser.add_argument("--page-images", action="store_true", help="另用 pdftoppm 逐页出 PNG")
    parser.add_argument("--out-json", type=Path)
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    report = render(args.docx.resolve(), args.out_dir.resolve(), args.page_images)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_json:
        args.out_json.write_text(text + "\n", encoding="utf-8")
    print(text)
    return {"RENDER_PASS": 0, "RENDER_PASS_FONT_SUBSTITUTED": 0, "RENDER_FAIL_CJK_LOST": 1}.get(str(report["status"]), 3)


if __name__ == "__main__":
    raise SystemExit(main())
