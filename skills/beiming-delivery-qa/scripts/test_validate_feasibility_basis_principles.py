#!/usr/bin/env python3
"""07-07: the 编制依据 locator must skip the 目录 and land on the body heading."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("beiming_basis_tests", HERE / "validate_feasibility_basis_principles.py")
basis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(basis)
W = basis.W
STYLES = (f'<w:styles xmlns:w="{W}">'
          '<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:pPr><w:outlineLvl w:val="2"/></w:pPr></w:style>'
          '<w:style w:type="paragraph" w:styleId="TOC3"><w:name w:val="toc 3"/></w:style></w:styles>')


def p(text: str, style: str = "") -> str:
    style_xml = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f'<w:p>{style_xml}<w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


BASIS = [p("（1）《政府投资条例》（国务院令第712号）；"), p("（2）《企业投资项目核准和备案管理条例》（国务院令第673号）；"), p("（3）《产业结构调整指导目录（2024年本）》。")]
PRINCIPLES = [p("1.科学性原则：……"), p("2.合理性原则：……"), p("3.合规性原则：……"), p("4.可持续性原则：……")]


def toc_field(lines: list[str]) -> str:
    first = (f'<w:p><w:pPr><w:pStyle w:val="TOC3"/></w:pPr><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> TOC \\o "1-3" </w:instrText></w:r>'
             f'<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>{lines[0]}</w:t></w:r></w:p>')
    rest = "".join(f'<w:p><w:r><w:t>{line}</w:t></w:r></w:p>' for line in lines[1:])
    return first + rest + '<w:p><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>'


class BasisLocatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def make(self, body: str, styles: str = STYLES) -> Path:
        path = self.root / f"doc{len(list(self.root.iterdir()))}.docx"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", f'<w:document xmlns:w="{W}"><w:body>{body}<w:sectPr/></w:body></w:document>')
            archive.writestr("word/styles.xml", styles)
        return path

    def body(self, toc: str) -> str:
        return (toc + p("1.3 编制依据和原则") + p("1.3.1 编制依据", "Heading3") + "".join(BASIS)
                + p("1.3.2 编制原则", "Heading3") + "".join(PRINCIPLES) + p("1.4 主要结论和建议") + p("结论正文。"))

    def test_toc_field_lines_are_skipped(self):
        toc = toc_field(["1.3.1 编制依据\t3", "1.3.2 编制原则\t4", "1.4 主要结论和建议\t6"])
        result = basis.validate(self.make(self.body(toc)))
        self.assertEqual(result["status"], "PASS", result["failures"])
        self.assertEqual(result["basis_heading_text"], "1.3.1 编制依据")
        self.assertEqual(result["basis_heading_located_by"], "heading_style")
        self.assertEqual(len(result["basis_records"]), 3)
        self.assertNotIn("1.4 主要结论和建议\t6", result["basis_records"])

    def test_static_toc_without_field_or_heading_styles(self):
        # Static 目录 lines ending in page numbers, and no heading styles anywhere.
        toc = p("目录") + p("1.3.1 编制依据3") + p("1.3.2 编制原则4") + p("1.4 主要结论和建议6")
        body = self.body(toc).replace('<w:pPr><w:pStyle w:val="Heading3"/></w:pPr>', "")
        result = basis.validate(self.make(body))
        self.assertEqual(result["status"], "PASS", result["failures"])
        self.assertEqual(result["basis_heading_text"], "1.3.1 编制依据")
        self.assertEqual(result["basis_heading_located_by"], "text_match_outside_toc")

    def test_heading_only_in_toc_fails(self):
        toc = toc_field(["1.3.1 编制依据\t3", "1.3.2 编制原则\t4"])
        body = toc + p("第一章 概述") + "".join(BASIS) + "".join(PRINCIPLES)
        result = basis.validate(self.make(body))
        kinds = {failure["kind"] for failure in result["failures"]}
        self.assertIn("basis_heading_only_in_toc", kinds)
        self.assertEqual(result["status"], "FAIL")

    def test_missing_body_list_still_fails(self):
        toc = toc_field(["1.3.1 编制依据\t3", "1.3.2 编制原则\t4"])
        body = toc + p("1.3.1 编制依据", "Heading3") + p("1.3.2 编制原则", "Heading3") + "".join(PRINCIPLES)
        result = basis.validate(self.make(body))
        self.assertIn("basis_list_too_short", {failure["kind"] for failure in result["failures"]})

    def test_cli_contract_unchanged(self):
        toc = toc_field(["1.3.1 编制依据\t3"])
        path = self.make(self.body(toc))
        proc = subprocess.run([sys.executable, "-B", str(HERE / "validate_feasibility_basis_principles.py"), str(path)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["reason"], "FS_BASIS_PRINCIPLES_FIT_PASS")
        for key in ("basis_records", "principle_records", "expected_principles", "docx_sha256"):
            self.assertIn(key, payload)


if __name__ == "__main__":
    unittest.main()
