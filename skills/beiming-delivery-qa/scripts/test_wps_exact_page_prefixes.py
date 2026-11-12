#!/usr/bin/env python3
"""Safety regressions for exact DOCX PAGE prefixes and same-path exports."""

import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ExactPagePrefixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = load("wps_exact_prefix_tests", "validate_feasibility_word_layout.py")
        cls.exporter = load("wps_same_path_tests", "export_feasibility_wps_pdf.py")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="beiming-exact-prefix-")
        self.root = Path(self.temp.name)
        self.docx = self.root / "current.docx"
        ns = self.layout.W
        with zipfile.ZipFile(self.docx, "w") as archive:
            archive.writestr("word/document.xml", f'<w:document xmlns:w="{ns}"><w:body><w:sectPr><w:pgNumType w:start="1"/></w:sectPr></w:body></w:document>')
            archive.writestr("word/header1.xml", f'<w:hdr xmlns:w="{ns}"><w:p><w:r><w:t>本项目 当前报告</w:t></w:r></w:p></w:hdr>')
            archive.writestr("word/footer1.xml", f'<w:ftr xmlns:w="{ns}"><w:p><w:r><w:t>— </w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> PAGE </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>99</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r><w:r><w:t> —</w:t></w:r></w:p></w:ftr>')

    def tearDown(self):
        self.temp.cleanup()

    def extract(self, pages):
        return self.layout.exclude_docx_page_prefixes(pages, self.docx, "fixture-pdf-sha")

    def test_complete_cross_page_paragraph_passes_original_ordered_matcher(self):
        pages = ["完整封面", "本项目 当前报告\n— 1 —\n论证段前半", "本项目 当前报告\n— 2 —\n后半并完整结束"]
        result = self.extract(pages)
        blocks = ["完整封面", "论证段前半后半并完整结束"]
        self.assertEqual(result["status"], "APPLIED")
        self.assertEqual(self.layout.ordered_block_match(blocks, result["normalized_text"])["coverage"], 1.0)
        self.assertEqual(len(result["removed_prefixes"]), 2)
        self.assertEqual(result["candidate_docx_sha256"], self.layout.sha256(self.docx))
        self.assertEqual(json.loads(json.dumps(result)), result)

    def test_missing_real_body_still_fails(self):
        result = self.extract(["本项目当前报告—1—论证段前半", "本项目当前报告—2—删去了真实内容"])
        self.assertLess(self.layout.ordered_block_match(["论证段前半后半并完整结束"], result["normalized_text"])["coverage"], 1.0)

    def test_mid_paragraph_header_wording_is_not_removed(self):
        body = "正文中写本项目当前报告—2—必须原样保留"
        result = self.extract(["本项目当前报告—1—" + body])
        self.assertEqual(result["normalized_text"], body)

    def test_cover_without_page_prefix_is_retained(self):
        cover = "本项目 当前报告\n完整封面与编制单位"
        result = self.extract([cover, "本项目当前报告—1—正文完整"])
        self.assertTrue(result["normalized_text"].startswith(self.layout.normalize_visible_text(cover)))
        self.assertEqual(result["removed_prefixes"][0]["physical_page"], 2)

    def test_page_jump_strips_nothing_and_reports_error(self):
        pages = ["本项目当前报告—1—第一部分", "本项目当前报告—3—第二部分"]
        result = self.extract(pages)
        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["removed_prefixes"], [])
        self.assertIn("WPS_PDF_PAGE_PREFIX_SEQUENCE_INVALID", result["findings"])
        self.assertEqual(result["normalized_text"], self.layout.normalize_visible_text("".join(pages)))

    def test_wrong_docx_header_is_not_removed(self):
        pages = ["其他项目当前报告—1—论证前半", "其他项目当前报告—2—后半"]
        result = self.extract(pages)
        self.assertEqual(result["status"], "NOT_APPLIED")
        self.assertEqual(result["removed_prefixes"], [])
        self.assertLess(self.layout.ordered_block_match(["论证前半后半"], result["normalized_text"])["coverage"], 1.0)

    def test_missing_body_page_prefix_strips_nothing(self):
        result = self.extract(["本项目当前报告—1—甲", "正文页缺页眉但不能隐去", "本项目当前报告—3—乙"])
        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["removed_prefixes"], [])

    def test_read_pdf_keeps_raw_text_and_binds_actual_pdf(self):
        fake_pdf = self.root / "actual.pdf"
        fake_pdf.write_bytes(b"fixture-pdf-identity")
        texts = ["本项目当前报告—1—跨页前半", "本项目当前报告—2—后半"]
        reader = mock.Mock(is_encrypted=False, metadata={"/Creator": "WPS 文字"})
        reader.pages = [mock.Mock(mediabox=mock.Mock(width=595, height=842), extract_text=mock.Mock(return_value=value)) for value in texts]
        with mock.patch.object(self.layout, "load_pypdf", return_value=mock.Mock(PdfReader=mock.Mock(return_value=reader))):
            result = self.layout.read_pdf_release_evidence(fake_pdf, self.docx)
        self.assertEqual(result["text_pages"], texts)
        self.assertEqual(result["raw_text"], "\n".join(texts))
        self.assertEqual(result["page_prefix_exclusion"]["wps_export_pdf_sha256"], self.layout.sha256(fake_pdf))
        self.assertEqual(result["normalized_text"], "跨页前半后半")

    def test_same_path_mac_export_checks_freshness_and_keeps_true_script_identity(self):
        source = self.root / "source.docx"
        source.write_bytes(b"source-docx-bytes")
        output = self.root / "output.pdf"
        receipt = self.root / "receipt.json"
        attempt = "fixed-test-attempt"
        fresh = self.root / "receipt_assets" / attempt / f"wps_export_{attempt}.pdf"

        def locate(filename, started_epoch, expected=None):
            fresh.write_bytes(b"native-wps-pdf" * 150)
            return fresh

        with mock.patch.object(self.exporter.platform, "system", return_value="Darwin"), \
             mock.patch.object(self.exporter.uuid, "uuid4", return_value=attempt), \
             mock.patch.object(self.exporter, "wps_identity", return_value={"platform": "macOS"}), \
             mock.patch.object(self.exporter.subprocess, "run"), \
             mock.patch.object(self.exporter, "wait_for_document"), \
             mock.patch.object(self.exporter, "accessibility_preflight", return_value={"accessibility": "PASS"}), \
             mock.patch.object(self.exporter, "invoke_export_dialog"), \
             mock.patch.object(self.exporter, "start_export"), \
             mock.patch.object(self.exporter, "locate_fresh_unique_pdf", side_effect=locate), \
             mock.patch.object(self.exporter, "wait_for_fresh_pdf") as freshness:
            result = self.exporter.export(source, output, receipt, False, "FS_USER_FORMAT_20260923_V3")
        freshness.assert_called_once()
        self.assertEqual(freshness.call_args.args[0].resolve(), fresh.resolve())
        self.assertEqual(result["script_path"], str((HERE / "export_feasibility_wps_pdf.py").resolve()))
        self.assertEqual(result["script_sha256"], self.exporter.sha256(HERE / "export_feasibility_wps_pdf.py"))
        self.assertEqual(output.read_bytes(), fresh.read_bytes())
        self.assertFalse(result["release_eligible"])


if __name__ == "__main__":
    unittest.main()
