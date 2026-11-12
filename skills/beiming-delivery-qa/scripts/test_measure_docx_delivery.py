#!/usr/bin/env python3
"""Appendix-boundary regex for body measurement (2026-11-03, finding 10-21)."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("beiming_measure_20261103", HERE / "measure_docx_delivery.py")
measure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(measure)
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


class AppendixPatternTests(unittest.TestCase):
    def test_numbered_attachment_headings_match(self):
        for text in ("附件一 财务测算附表", "附件1：财务测算附表", "附件1", "附录二", "13 附件一 财务测算附表",
                     "附件", "附录：主要资料来源", "第十三章 附表、附图和附件", "附表、附图与主要资料来源"):
            with self.subTest(text=text):
                self.assertTrue(measure.APPENDIX_HEADING_PATTERN.search(text))

    def test_body_captions_and_prose_do_not_match(self):
        for text in ("附表3-1 投资估算表", "附图2-1 区位图", "附表1 投资估算表", "附件材料清单", "附表末尾",
                     "附件中的营业执照载明注册资本", "附件 x"):
            with self.subTest(text=text):
                self.assertIsNone(measure.APPENDIX_HEADING_PATTERN.search(text))

    def test_measurement_stops_at_numbered_attachment(self):
        document = f"""<w:document xmlns:w="{W}"><w:body>
<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>第一章 概述</w:t></w:r></w:p>
<w:p><w:r><w:t>{"甲" * 30}</w:t></w:r></w:p>
<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>附件一 财务测算附表</w:t></w:r></w:p>
<w:p><w:r><w:t>{"乙" * 50}</w:t></w:r></w:p><w:sectPr/></w:body></w:document>"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x.docx"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml", document)
            result = measure.measure_effective_body(path, "^第一章", "^附件一")
        self.assertEqual(result["first_appendix_heading_text"], "附件一 财务测算附表")
        self.assertTrue(result["body_end_is_first_appendix_heading"])


if __name__ == "__main__":
    unittest.main()
