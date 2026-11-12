#!/usr/bin/env python3
"""Regression tests for the page/character target gate (user feedback 2026-10-18)."""

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import validate_length_target as gate

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def make_docx(path: Path, chapters: list[tuple[str, int]]) -> None:
    body = []
    for title, chars in chapters:
        body.append(f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>{title}</w:t></w:r></w:p>')
        body.append(f"<w:p><w:r><w:t>{'字' * chars}</w:t></w:r></w:p>")
    styles = f'<w:styles xmlns:w="{W}"><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/></w:style></w:styles>'
    with zipfile.ZipFile(path, "w") as package:
        package.writestr("word/document.xml", f'<w:document xmlns:w="{W}"><w:body>{"".join(body)}</w:body></w:document>')
        package.writestr("word/styles.xml", styles)


def make_pdf(path: Path, pages: int) -> None:
    from pypdf import PdfWriter

    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(595, 842)
    with path.open("wb") as handle:
        writer.write(handle)


class LengthTargetTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.spec = {
            "document_type": "project_proposal",
            "fixed_pages": 4,
            "length_target": {"unit": "pages", "target": 30, "source": "client_order"},
            "chapters": [{"chapter": "第一章 总论", "weight": 1}, {"chapter": "第二章 必要性", "weight": 1}],
        }

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_plan_splits_body_budget_and_keeps_total(self) -> None:
        budget = gate.plan(self.spec)
        self.assertEqual("PASS", budget["status"])
        self.assertEqual(13000, budget["body_chars"]["target"])
        self.assertEqual(13000, sum(c["target_chars"] for c in budget["chapters"]))
        self.assertEqual((27.0, 33.0), (budget["target_bounds"]["min"], budget["target_bounds"]["max"]))

    def test_small_targets_keep_two_page_tolerance(self) -> None:
        low, high = gate.bounds({"unit": "pages", "target": 10})
        self.assertEqual((8.0, 12.0), (low, high))

    def test_source_is_required(self) -> None:
        with self.assertRaises(ValueError):
            gate.plan({"length_target": {"unit": "pages", "target": 30}})

    def test_feasibility_page_target_below_35000_is_reported_as_conflict(self) -> None:
        spec = {"document_type": "feasibility_study", "length_target": {"unit": "pages", "target": 30, "source": "client_order"}}
        self.assertEqual("FAIL", gate.plan(spec)["status"])

    def test_check_fails_when_pages_overshoot_and_reports_chars_to_cut(self) -> None:
        budget = gate.plan(self.spec)
        docx, pdf = self.root / "r.docx", self.root / "r.pdf"
        make_docx(docx, [("第一章 总论", 9000), ("第二章 必要性", 9000)])
        make_pdf(pdf, 40)
        report = gate.check(budget, docx, pdf, "wps")
        self.assertEqual("FAIL", report["status"])
        self.assertIn("删减", report["issues"][0])
        self.assertEqual({"OVER"}, {row["state"] for row in report["chapters"]})

    def test_check_fails_when_pages_undershoot(self) -> None:
        budget = gate.plan(self.spec)
        docx, pdf = self.root / "r.docx", self.root / "r.pdf"
        make_docx(docx, [("第一章 总论", 2000), ("第二章 必要性", 2000)])
        make_pdf(pdf, 10)
        report = gate.check(budget, docx, pdf, "wps")
        self.assertEqual("FAIL", report["status"])
        self.assertIn("增加", report["issues"][0])

    def test_check_passes_within_band_but_not_on_libreoffice_pages(self) -> None:
        budget = gate.plan(self.spec)
        docx, pdf = self.root / "r.docx", self.root / "r.pdf"
        make_docx(docx, [("第一章 总论", 6500), ("第二章 必要性", 6500)])
        make_pdf(pdf, 31)
        self.assertEqual("PASS", gate.check(budget, docx, pdf, "wps")["status"])
        self.assertEqual("NOT_VERIFIED", gate.check(budget, docx, pdf, "libreoffice")["status"])

    def test_draft_flags_finished_chapter_over_budget(self) -> None:
        budget = gate.plan(self.spec)
        md = self.root / "d.md"
        md.write_text("# 第一章 总论\n" + "字" * 9000 + "\n", "utf-8")
        report = gate.draft(budget, md)
        self.assertEqual("OFF_TRACK", report["status"])
        self.assertEqual("OVER", report["chapters"][0]["state"])


if __name__ == "__main__":
    unittest.main()
