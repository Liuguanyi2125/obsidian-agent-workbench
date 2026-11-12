#!/usr/bin/env python3
import tempfile
import unittest
import zipfile
from pathlib import Path

import render_docx_background as render

DOC_XML = (
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
    '<w:p><w:r><w:rPr><w:rFonts w:ascii="仿宋" w:eastAsia="仿宋"/></w:rPr><w:t>可行性研究报告</w:t></w:r></w:p>'
    '<w:p><w:r><w:t>本项目总投资1亿元，建设期2年。</w:t></w:r></w:p>'
    '</w:body></w:document>'
)


def minimal_docx(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml",
                         '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                         '<Default Extension="xml" ContentType="application/xml"/>'
                         '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                         '</Types>')
        archive.writestr("_rels/.rels",
                         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                         '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                         '</Relationships>')
        archive.writestr("word/document.xml", DOC_XML)


class RenderCheckTests(unittest.TestCase):
    def test_fontconfig_asset_exists(self):
        self.assertTrue(render.FONTCONFIG.is_file())
        self.assertIn("<alias><family>仿宋</family>", render.FONTCONFIG.read_text(encoding="utf-8"))

    def test_lost_cjk_is_detected(self):
        # 2026-11-03 本机复现：没指定字体配置时，PDF 抽字全是同一个字。
        check = render.cjk_check("可行性研究报告第一章概述本项目总投资", "可可可可可可可\n可可可 可可\n可可可可可可")
        self.assertEqual(check["status"], "FAIL")
        self.assertEqual(render.cjk_check("可行性研究报告", "")["status"], "FAIL")

    def test_intact_cjk_passes(self):
        text = "可行性研究报告第一章概述本项目总投资"
        self.assertEqual(render.cjk_check(text, text + "\n— 3 —")["status"], "PASS")

    def test_font_substitution(self):
        self.assertEqual(render.font_substitutions({"仿宋"}, {"FangSong", "STSongti-SC-Regular"}), [])
        self.assertEqual(render.font_substitutions({"仿宋"}, {"STSongti-SC-Regular"}), ["仿宋"])
        self.assertEqual(render.font_substitutions({"黑体"}, {"STHeiti-Medium"}), [])

    def test_docx_text_and_fonts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.docx"
            minimal_docx(path)
            text, fonts = render.docx_text_and_fonts(path)
        self.assertIn("可行性研究报告", text)
        self.assertEqual(fonts, {"仿宋"})

    @unittest.skipUnless(render.soffice_path(), "LibreOffice not installed")
    def test_headless_render_keeps_chinese(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.docx"
            minimal_docx(path)
            report = render.render(path, Path(tmp) / "out", page_images=False)
        self.assertIn(report["status"], ("RENDER_PASS", "RENDER_PASS_FONT_SUBSTITUTED"), report)
        self.assertEqual(report["cjk_text_check"]["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
