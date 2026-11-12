#!/usr/bin/env python3
"""Fixtures for validate_docx_text_layout (2026-11-03 checklist items 22 and 24)."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("beiming_text_layout_tests", HERE / "validate_docx_text_layout.py")
layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(layout)
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

BASE_STYLES = (
    '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
    '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
    '<w:style w:type="paragraph" w:styleId="TOC1"><w:name w:val="toc 1"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:line="360" w:lineRule="auto"/></w:pPr></w:style>'
)


def p(text: str, style: str = "", ppr: str = "", rpr: str = "") -> str:
    style_xml = f'<w:pStyle w:val="{style}"/>' if style else ""
    return f'<w:p><w:pPr>{style_xml}{ppr}</w:pPr><w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


def cell(inner: str, tcpr: str = "") -> str:
    return f"<w:tc><w:tcPr>{tcpr}</w:tcPr>{inner}</w:tc>"


def table(*cells: str) -> str:
    return "<w:tbl><w:tblPr/><w:tr>" + "".join(cells) + "</w:tr></w:tbl>"


def toc(entries: list[str], instr: str = 'TOC \\o "1-2" \\h \\z \\u') -> str:
    begin = f'<w:p><w:pPr><w:pStyle w:val="TOC1"/></w:pPr><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> {instr} </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'
    if not entries:
        return begin + '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>'
    out = begin + f"<w:r><w:t>{entries[0]}</w:t></w:r></w:p>"
    for entry in entries[1:]:
        out += f'<w:p><w:pPr><w:pStyle w:val="TOC1"/></w:pPr><w:r><w:t>{entry}</w:t></w:r></w:p>'
    return out + '<w:p><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>'


class TextLayoutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def run_doc(self, body: str, styles: str = BASE_STYLES, extra: dict[str, str] | None = None, name: str = "候选.docx", **options):
        path = self.root / name
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", f'<w:document xmlns:w="{W}"><w:body>{body}<w:sectPr/></w:body></w:document>')
            archive.writestr("word/styles.xml", f'<w:styles xmlns:w="{W}">{styles}</w:styles>')
            for part, content in (extra or {}).items():
                archive.writestr(part, content)
        return layout.validate(path, **options)

    def rules(self, report):
        return [item["rule_id"] for item in report["findings"]]

    def test_clean_document_passes(self):
        body = toc(["第一章 概述\t1", "第二章 建设方案\t5"]) + p("第一章 概述", "Heading1") + p("项目位于城区东侧。") + \
            p("图1-1 区位图") + p("图1-2 总平面图") + p("表1-1 主要指标") + p("第二章 建设方案", "Heading1") + p("表2-1 投资估算表")
        report = self.run_doc(body)
        self.assertEqual(report["status"], "PASS", report["findings"])

    # --- item 22: 04-17 and 10-20 ---------------------------------------------------------
    def test_comma_document_number_is_not_commentary(self):
        for text in ("（2）《固定资产贷款管理办法》，国家金融监督管理总局令2024年第1号；",
                     "《中华人民共和国增值税法》，2024年12月25日第十四届全国人民代表大会常务委员会第十三次会议通过；"):
            self.assertFalse(layout.basis_item_commentary(text), text)
        self.assertTrue(layout.basis_item_commentary("《室外排水设计标准》GB 50014—2021，规定排水体制选择、设计流量计算，是本项目管道工程设计的首要依据。"))
        self.assertTrue(layout.basis_item_commentary("《节能法》，2018年修正，对本项目用能设备选型提出了明确要求并要求逐台核算能效等级；"))
        self.assertTrue(layout.basis_item_commentary("《政府投资条例》，国务院令第712号，是本项目审批程序的首要依据；"))

    def test_basis_heading_words_only_count_in_chapter_one(self):
        inline = "节能政策方面，《中华人民共和国节约能源法》和《固定资产投资项目节能审查办法》对项目用能提出要求。"
        body = p("第九章 节能分析", "Heading1") + p("9.1 相关法律法规、规划与产业政策", "Heading2") + p(inline)
        self.assertNotIn("BASIS_ITEMS_INLINE", self.rules(self.run_doc(body)))
        body = p("第一章 概述", "Heading1") + p("1.3 法律法规", "Heading2") + p(inline)
        self.assertIn("BASIS_ITEMS_INLINE", self.rules(self.run_doc(body)))
        body = p("第九章 节能分析", "Heading1") + p("9.1 编制依据", "Heading2") + p(inline)
        self.assertIn("BASIS_ITEMS_INLINE", self.rules(self.run_doc(body)))

    # --- item 24 ----------------------------------------------------------------------------
    def test_white_text_invisible(self):
        white = '<w:color w:val="FFFFFF"/>'
        self.assertIn("TEXT_INVISIBLE", self.rules(self.run_doc(table(cell(p("线路", rpr=white))))))
        self.assertIn("TEXT_INVISIBLE", self.rules(self.run_doc(p("正文白字", rpr=white))))
        same = self.run_doc(table(cell(p("同色", rpr='<w:color w:val="1E5631"/>'), '<w:shd w:val="clear" w:fill="1E5631"/>')))
        self.assertIn("TEXT_INVISIBLE", self.rules(same))
        dark = self.run_doc(table(cell(p("线路", rpr=white), '<w:shd w:val="clear" w:fill="1E5631"/>')))
        self.assertNotIn("TEXT_INVISIBLE", self.rules(dark))
        hidden = self.run_doc(p("隐藏", rpr=white + "<w:vanish/>"))
        self.assertNotIn("TEXT_INVISIBLE", self.rules(hidden))
        styled = BASE_STYLES + '<w:style w:type="paragraph" w:styleId="WhiteHead"><w:name w:val="White Head"/><w:rPr><w:color w:val="FFFFFF"/></w:rPr></w:style>'
        self.assertIn("TEXT_INVISIBLE", self.rules(self.run_doc(table(cell(p("表头", "WhiteHead"))), styles=styled)))

    def test_empty_toc(self):
        self.assertIn("TOC_EMPTY", self.rules(self.run_doc(p("目录") + toc([]) + p("第一章 概述", "Heading1"))))
        self.assertIn("TOC_EMPTY", self.rules(self.run_doc(p("目  录") + p("第一章 概述", "Heading1") + p("正文。"))))
        static = p("目录") + p("第一章 概述\t1") + p("第一章 概述", "Heading1")
        self.assertNotIn("TOC_EMPTY", self.rules(self.run_doc(static)))
        short = toc(["第一章 概述\t1"]) + p("第一章 概述", "Heading1") + p("第二章 方案", "Heading1")
        hit = [f for f in self.run_doc(short)["findings"] if f["rule_id"] == "TOC_EMPTY"]
        self.assertEqual(hit[0]["kind"], "fewer_entries_than_level1_headings")

    def test_toc_hidden_page_numbers(self):
        report = self.run_doc(toc(["第一章 概述"], 'TOC \\o "1-2" \\n "1-2" \\h') + p("第一章 概述", "Heading1"))
        self.assertIn("TOC_PAGE_NUMBER_HIDDEN", self.rules(report))
        report = self.run_doc(toc(["第一章 概述\t1"], 'TOC \\o "1-2" \\h \\z \\u') + p("第一章 概述", "Heading1"))
        self.assertNotIn("TOC_PAGE_NUMBER_HIDDEN", self.rules(report))

    def test_toc_line_spacing(self):
        body = toc(["第一章 概述\t1", "第二章 方案\t3"]) + p("第一章 概述", "Heading1") + p("第二章 方案", "Heading1")
        report = self.run_doc(body)
        self.assertEqual(report["metrics"]["toc_line_spacing"]["1"], [{"line": "360", "lineRule": "auto"}])
        self.assertEqual([], [r for r in self.rules(report) if r.startswith("TOC_LINE")])
        self.assertNotIn("TOC_LINE_SPACING_MISMATCH", self.rules(self.run_doc(body, toc_line_spacing="1.5")))
        self.assertIn("TOC_LINE_SPACING_MISMATCH", self.rules(self.run_doc(body, toc_line_spacing="18pt")))
        drift = body.replace('<w:pStyle w:val="TOC1"/></w:pPr><w:r><w:t>第二章', '<w:pStyle w:val="TOC1"/><w:spacing w:line="360" w:lineRule="exact"/></w:pPr><w:r><w:t>第二章')
        self.assertIn("TOC_LINE_SPACING_INCONSISTENT", self.rules(self.run_doc(drift)))

    def test_duplicate_style_id(self):
        styles = BASE_STYLES + '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:rPr><w:color w:val="2F5496"/></w:rPr></w:style>'
        self.assertIn("DUPLICATE_STYLE_ID", self.rules(self.run_doc(p("正文。"), styles=styles)))
        self.assertNotIn("DUPLICATE_STYLE_ID", self.rules(self.run_doc(p("正文。"))))

    def test_duplicate_heading_numbers(self):
        self.assertIn("DUPLICATE_HEADING_NUMBER", self.rules(self.run_doc(p("五、五、运营保障", "Heading1"))))
        repeated = p("第三章 建设方案", "Heading1") + p("第三章 运营方案", "Heading1")
        self.assertIn("DUPLICATE_HEADING_NUMBER", self.rules(self.run_doc(repeated)))
        dotted = p("第三章 建设方案", "Heading1") + p("3.2 工程方案", "Heading2") + p("3.2 设备方案", "Heading2")
        self.assertIn("DUPLICATE_HEADING_NUMBER", self.rules(self.run_doc(dotted)))
        # （一） repeats legitimately under different chapters.
        ok = p("一、项目概况", "Heading1") + p("（一）基本情况", "Heading2") + p("二、建设方案", "Heading1") + p("（一）基本情况", "Heading2")
        self.assertNotIn("DUPLICATE_HEADING_NUMBER", self.rules(self.run_doc(ok)))
        self.assertNotIn("DUPLICATE_HEADING_NUMBER", self.rules(self.run_doc(p("5 5G基站覆盖率达到98%。"))))
        numbering = (f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="1"><w:lvl w:ilvl="0"><w:numFmt w:val="chineseCounting"/>'
                     '<w:lvlText w:val="%1、"/></w:lvl></w:abstractNum><w:num w:numId="3"><w:abstractNumId w:val="1"/></w:num></w:numbering>')
        auto = p("五、运营保障", "Heading1", ppr='<w:numPr><w:ilvl w:val="0"/><w:numId w:val="3"/></w:numPr>')
        self.assertIn("DUPLICATE_HEADING_NUMBER", self.rules(self.run_doc(auto, extra={"word/numbering.xml": numbering})))
        no_auto = p("五、运营保障", "Heading1", ppr='<w:numPr><w:ilvl w:val="0"/><w:numId w:val="0"/></w:numPr>')
        self.assertNotIn("DUPLICATE_HEADING_NUMBER", self.rules(self.run_doc(no_auto, extra={"word/numbering.xml": numbering})))

    def test_caption_sequence(self):
        swapped = p("第六章 运营方案", "Heading1") + p("图6-2 租赁运输流程图") + p("图6-1 岗位设置图")
        hits = [f for f in self.run_doc(swapped)["findings"] if f["rule_id"] == "CAPTION_SEQUENCE"]
        self.assertTrue(hits)
        self.assertEqual(hits[0]["caption"], "图6-2")
        self.assertIn("CAPTION_SEQUENCE", self.rules(self.run_doc(p("表2-1 投资估算") + p("表2-3 资金筹措"))))
        self.assertIn("CAPTION_SEQUENCE", self.rules(self.run_doc(p("图1 区位图") + p("图1 总平面图"))))
        ok = p("图6-1 岗位设置图") + p("如图6-1所示，岗位按三班配置。") + p("续表6-1") + p("图6-2 流程图") + p("表6-1 定员表") + p("图7-1 进度图")
        self.assertNotIn("CAPTION_SEQUENCE", self.rules(self.run_doc(ok)))

    def test_style_level_colored_border(self):
        styles = BASE_STYLES + ('<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:pPr><w:pBdr>'
                                '<w:bottom w:val="single" w:sz="8" w:color="4F81BD"/></w:pBdr></w:pPr></w:style>')
        self.assertIn("STYLE_BORDER_COLOR", self.rules(self.run_doc(p("补充说明", "Title"), styles=styles)))
        # Unused built-in styles with colored borders are not reported.
        self.assertNotIn("STYLE_BORDER_COLOR", self.rules(self.run_doc(p("补充说明"), styles=styles)))
        black = styles.replace("4F81BD", "000000")
        self.assertNotIn("STYLE_BORDER_COLOR", self.rules(self.run_doc(p("补充说明", "Title"), styles=black)))

    def test_cell_number_unit_split(self):
        split_para = table(cell(p("10.50") + p("㎡")))
        self.assertIn("CELL_NUMBER_UNIT_SPLIT", self.rules(self.run_doc(split_para)))
        split_br = table(cell('<w:p><w:r><w:t>金额（万</w:t><w:br/><w:t>元）</w:t></w:r></w:p>'))
        self.assertIn("CELL_NUMBER_UNIT_SPLIT", self.rules(self.run_doc(split_br)))
        ok = table(cell(p("10.5㎡")), cell(p("金额") + p("（万元）")), cell(p("2025") + p("建设期")))
        self.assertNotIn("CELL_NUMBER_UNIT_SPLIT", self.rules(self.run_doc(ok)))

    def test_cell_wrap_estimate_is_opt_in(self):
        narrow = table(cell(p("143.555万元"), '<w:tcW w:w="700" w:type="dxa"/>'))
        self.assertNotIn("CELL_NUMBER_UNIT_MAY_WRAP", self.rules(self.run_doc(narrow)))
        self.assertIn("CELL_NUMBER_UNIT_MAY_WRAP", self.rules(self.run_doc(narrow, estimate_cell_wrap=True)))
        wide = table(cell(p("143.555万元"), '<w:tcW w:w="2400" w:type="dxa"/>'))
        self.assertNotIn("CELL_NUMBER_UNIT_MAY_WRAP", self.rules(self.run_doc(wide, estimate_cell_wrap=True)))

    def test_duplicated_title_words(self):
        self.assertIn("DUPLICATED_TITLE_WORD", self.rules(self.run_doc(p("某维修改造项目项目建议书"))))
        self.assertIn("DUPLICATED_TITLE_WORD", self.rules(self.run_doc(p("正文。"), name="维修改造项目项目建议书.docx")))
        core = ('<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>研究报告报告</dc:title></cp:coreProperties>')
        self.assertIn("DUPLICATED_TITLE_WORD", self.rules(self.run_doc(p("正文。"), extra={"docProps/core.xml": core})))
        self.assertNotIn("DUPLICATED_TITLE_WORD", self.rules(self.run_doc(p("本项目项目部设在厂区东侧。"))))
        self.assertNotIn("DUPLICATED_TITLE_WORD", self.rules(self.run_doc(p("某维修改造项目建议书"))))

    def test_cli_options(self):
        import json
        import subprocess
        import sys
        path = self.root / "cli.docx"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", f'<w:document xmlns:w="{W}"><w:body>{p("正文。")}<w:sectPr/></w:body></w:document>')
            archive.writestr("word/styles.xml", f'<w:styles xmlns:w="{W}">{BASE_STYLES}</w:styles>')
        proc = subprocess.run([sys.executable, "-B", str(HERE / "validate_docx_text_layout.py"), str(path), "--toc-line-spacing", "1.5", "--estimate-cell-wrap"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["options"], {"toc_line_spacing": "1.5", "estimate_cell_wrap": True})


if __name__ == "__main__":
    unittest.main()
