#!/usr/bin/env python3
"""Exercise the real Windows WPS COM export path with a tiny Chinese DOCX."""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import tempfile
import zipfile
from pathlib import Path


CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>
"""

ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""

DOCUMENT_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:r><w:t>北冥 Windows WPS 原生导出测试</w:t></w:r></w:p>
    <w:p><w:r><w:t>此文件仅用于验证中文路径、PDF输出和回执绑定。</w:t></w:r></w:p>
    <w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>
  </w:body>
</w:document>
"""


def write_docx(path: Path) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", ROOT_RELS)
        archive.writestr("word/document.xml", DOCUMENT_XML)


def load_exporter(skills_root: Path):
    script = skills_root / "beiming-delivery-qa" / "scripts" / "export_feasibility_wps_pdf.py"
    spec = importlib.util.spec_from_file_location("beiming_windows_runtime_smoke_exporter", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load WPS exporter: {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skills-root", type=Path, required=True)
    args = parser.parse_args()
    if platform.system() != "Windows":
        raise RuntimeError("this smoke test must run on Windows")

    root = Path(tempfile.mkdtemp(prefix="北冥 Windows WPS 测试 "))
    try:
        docx = root / "中文 空格 测试.docx"
        pdf = root / "中文 空格 测试.pdf"
        receipt = root / "中文 空格 测试回执.json"
        write_docx(docx)
        exporter = load_exporter(args.skills_root.resolve())
        payload = exporter.export(docx, pdf, receipt, replace=True)

        import pypdf  # type: ignore

        reader = pypdf.PdfReader(str(pdf), strict=True)
        metadata = reader.metadata or {}
        creator = str(metadata.get("/Creator") or metadata.get("/Producer") or "")
        text = "".join(page.extract_text() or "" for page in reader.pages)
        checks = {
            "platform": payload.get("wps_application", {}).get("platform") == "Windows",
            "method": payload.get("export_method") == "wps_windows_com_controlled_fresh_working_copy",
            "pdf_exists": pdf.is_file() and pdf.stat().st_size > 1000,
            "receipt_exists": receipt.is_file(),
            "pdf_page_count": len(reader.pages) >= 1,
            "wps_creator": "wps" in creator.lower(),
            "chinese_text": "北冥" in text,
        }
        report = {
            "status": "PASS" if all(checks.values()) else "FAIL",
            "checks": checks,
            "creator": creator,
            "page_count": len(reader.pages),
            "receipt": payload,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if report["status"] != "PASS":
            print(f"测试文件保留在：{root}")
            return 1
    except Exception as exc:
        print(json.dumps({"status": "FAIL", "error": str(exc), "artifacts": str(root)}, ensure_ascii=False, indent=2))
        return 1
    shutil.rmtree(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
