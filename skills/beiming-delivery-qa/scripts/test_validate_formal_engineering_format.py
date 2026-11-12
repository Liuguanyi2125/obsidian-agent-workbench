#!/usr/bin/env python3
"""Real OOXML fixtures for formal engineering format regression checks."""
from __future__ import annotations
import copy
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("formal_engineering_format", HERE / "validate_formal_engineering_format.py")
assert spec and spec.loader
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)
W = validator.W
NS = validator.NS
Q = validator.q
R = validator.R


def xml(value: str) -> ET.Element:
    return ET.fromstring(value)


def fixture() -> dict[str, ET.Element]:
    fonts = '<w:rFonts w:ascii="仿宋" w:hAnsi="仿宋" w:eastAsia="仿宋" w:cs="仿宋"/>'
    styles = xml(f'''<w:styles xmlns:w="{W}">
      <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:rPr>{fonts}<w:color w:val="000000"/><w:sz w:val="28"/></w:rPr></w:style>
      <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:sz w:val="32"/><w:b/></w:rPr></w:style>
      <w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:sz w:val="30"/><w:b/></w:rPr></w:style>
      <w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:pPr><w:outlineLvl w:val="2"/></w:pPr><w:rPr><w:sz w:val="28"/><w:b/></w:rPr></w:style>
      <w:style w:type="paragraph" w:styleId="TableText"><w:name w:val="table text"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="left"/><w:ind w:left="0" w:right="0" w:firstLine="0" w:hanging="0" w:leftChars="0" w:rightChars="0" w:firstLineChars="0" w:hangingChars="0"/></w:pPr><w:rPr><w:sz w:val="24"/></w:rPr></w:style>
      <w:style w:type="paragraph" w:styleId="toc1"><w:name w:val="toc 1"/><w:basedOn w:val="Normal"/></w:style>
      <w:style w:type="paragraph" w:styleId="Cover"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:rPr><w:sz w:val="48"/></w:rPr></w:style>
      </w:styles>''')
    doc = xml(f'''<w:document xmlns:w="{W}" xmlns:r="{R}"><w:body>
      <w:p><w:pPr><w:pStyle w:val="Cover"/></w:pPr><w:r><w:t>工程质量优化方案</w:t></w:r></w:p>
      <w:p><w:pPr><w:pStyle w:val="toc1"/></w:pPr>
        <w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> TOC \\o "1-3" \\h </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>
        <w:r><w:t>一 研究对象</w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> PAGEREF _A \\h </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>
      </w:p>
      <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>一 研究对象</w:t></w:r></w:p>
      <w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t>（一）项目现状</w:t></w:r></w:p>
      <w:p><w:pPr><w:pStyle w:val="Heading3"/></w:pPr><w:r><w:t>1. 土层质量</w:t></w:r></w:p>
      <w:p><w:r><w:t>项目根区需要进行土层复核。</w:t></w:r></w:p>
      <w:tbl><w:tblPr><w:tblW w:w="9000" w:type="dxa"/></w:tblPr><w:tblGrid><w:gridCol w:w="9000"/></w:tblGrid><w:tr><w:tc><w:tcPr><w:tcW w:w="9000" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/></w:pPr><w:r><w:t>根区整改</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
      <w:sectPr><w:headerReference w:type="default" r:id="rIdH"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1531" w:left="1701" w:right="1417" w:bottom="1417"/></w:sectPr>
      </w:body></w:document>''')
    hdr = xml(f'<w:hdr xmlns:w="{W}"><w:p><w:r><w:rPr><w:sz w:val="20"/></w:rPr><w:t>工程报告</w:t></w:r></w:p></w:hdr>')
    rels = xml('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rIdH" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/></Relationships>')
    return {"word/document.xml": doc, "word/styles.xml": styles, "word/header1.xml": hdr, "word/_rels/document.xml.rels": rels}


def prop(run: ET.Element, name: str, values: dict[str, str]) -> None:
    rp = run.find("w:rPr", NS)
    if rp is None:
        rp = ET.Element(Q("rPr")); run.insert(0, rp)
    el = rp.find("w:" + name, NS)
    if el is None:
        el = ET.SubElement(rp, Q(name))
    for key, value in values.items():
        el.set(Q(key), value)


class FormalEngineeringFormatTests(unittest.TestCase):
    def check(self, parts=None, contract=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.docx"
            with zipfile.ZipFile(path, "w") as z:
                for name, root in (parts or fixture()).items():
                    z.writestr(name, ET.tostring(root, encoding="utf-8", xml_declaration=True))
            return validator.validate_docx(path, task_contract=contract)

    def codes(self, result):
        return {i["code"] for i in result["issues"]}

    def target(self, parts, kind="body"):
        root = parts["word/document.xml"]
        if kind == "table": return root.find(".//w:tbl//w:r", NS)
        if kind == "heading": return root.findall("w:body/w:p", NS)[2].find("w:r", NS)
        if kind == "cover": return root.find("w:body/w:p/w:r", NS)
        return root.findall("w:body/w:p", NS)[5].find("w:r", NS)

    def test_valid_inheritance_short_document_is_only_structure_pass(self):
        result = self.check()
        self.assertEqual(result["status"], "FORMAT_STRUCTURE_PASS", result)
        self.assertFalse(result["release_eligible"])
        self.assertLess(result["metrics"]["text_characters"], 35000)

    def test_song_font_fails(self):
        parts = fixture(); prop(self.target(parts), "rFonts", {"eastAsia": "宋体"})
        self.assertIn("FONT_MAPPING", self.codes(self.check(parts)))

    def test_each_font_mapping_required(self):
        for slot in ("ascii", "hAnsi", "eastAsia", "cs"):
            with self.subTest(slot=slot):
                parts = fixture(); normal = parts["word/styles.xml"].find("w:style/w:rPr/w:rFonts", NS)
                del normal.attrib[Q(slot)]
                self.assertIn("FONT_MAPPING", self.codes(self.check(parts)))

    def test_colored_heading_cover_and_header_fail(self):
        for kind in ("heading", "cover", "header"):
            with self.subTest(kind=kind):
                parts = fixture(); run = parts["word/header1.xml"].find(".//w:r", NS) if kind == "header" else self.target(parts, kind)
                prop(run, "color", {"val": "164A38"})
                self.assertIn("TEXT_COLOR", self.codes(self.check(parts)))

    def test_white_table_text_without_dark_fill_fails(self):
        parts = fixture(); prop(self.target(parts, "table"), "color", {"val": "FFFFFF"})
        self.assertIn("TEXT_COLOR", self.codes(self.check(parts)))

    def shade_first_cell(self, parts, fill):
        tc_pr = parts["word/document.xml"].find(".//w:tbl/w:tr/w:tc/w:tcPr", NS)
        shd = ET.SubElement(tc_pr, "{%s}shd" % NS["w"])
        shd.set("{%s}val" % NS["w"], "clear")
        shd.set("{%s}fill" % NS["w"], fill)

    def test_colorless_edition_rejects_white_header_even_on_dark_fill(self):
        parts = fixture(); self.shade_first_cell(parts, "1E5631")
        prop(self.target(parts, "table"), "color", {"val": "FFFFFF"})
        codes = self.codes(self.check(parts))
        self.assertIn("TEXT_COLOR", codes)
        self.assertIn("FILL_COLOR", codes)

    def test_colorless_edition_rejects_any_cell_fill(self):
        for fill in ("F2F2F2", "404040", "EEF5EF"):
            with self.subTest(fill=fill):
                parts = fixture(); self.shade_first_cell(parts, fill)
                self.assertIn("FILL_COLOR", self.codes(self.check(parts)))

    def test_colorless_edition_allows_no_fill_and_white_fill(self):
        for fill in ("auto", "FFFFFF"):
            with self.subTest(fill=fill):
                parts = fixture(); self.shade_first_cell(parts, fill)
                self.assertNotIn("FILL_COLOR", self.codes(self.check(parts)))

    def test_colorless_edition_rejects_colored_header_rule(self):
        parts = fixture()
        paragraph = parts["word/header1.xml"].find(".//w:p", NS)
        p_pr = paragraph.find("w:pPr", NS)
        if p_pr is None:
            p_pr = ET.Element("{%s}pPr" % NS["w"]); paragraph.insert(0, p_pr)
        bdr = ET.SubElement(p_pr, "{%s}pBdr" % NS["w"])
        bottom = ET.SubElement(bdr, "{%s}bottom" % NS["w"])
        bottom.set("{%s}val" % NS["w"], "single"); bottom.set("{%s}color" % NS["w"], "1F6B4F")
        self.assertIn("BORDER_COLOR", self.codes(self.check(parts)))

    def test_small_table_fonts_fail(self):
        for half_points in ("22", "18"):
            parts = fixture(); prop(self.target(parts, "table"), "sz", {"val": half_points})
            self.assertIn("FONT_SIZE", self.codes(self.check(parts)))

    def test_direct_overrides_inherited_color_and_font(self):
        parts = fixture()
        styles = parts["word/styles.xml"]
        character = ET.SubElement(styles, Q("style"), {Q("type"): "character", Q("styleId"): "BadChar"})
        rp = ET.SubElement(character, Q("rPr"))
        ET.SubElement(rp, Q("color"), {Q("val"): "FF0000"})
        ET.SubElement(rp, Q("rFonts"), {Q("eastAsia"): "宋体"})
        run = self.target(parts)
        prop(run, "rStyle", {"val": "BadChar"})
        self.assertIn("TEXT_COLOR", self.codes(self.check(parts)))
        prop(run, "color", {"val": "000000"}); prop(run, "rFonts", {"eastAsia": "仿宋"})
        self.assertTrue(self.check(parts)["structure_pass"])

    def test_based_on_heading_style_and_direct_size(self):
        parts = fixture(); styles = parts["word/styles.xml"]
        st = ET.SubElement(styles, Q("style"), {Q("type"): "paragraph", Q("styleId"): "CustomHeading"})
        ET.SubElement(st, Q("basedOn"), {Q("val"): "Heading1"})
        parts["word/document.xml"].findall("w:body/w:p", NS)[2].find("w:pPr/w:pStyle", NS).set(Q("val"), "CustomHeading")
        self.assertTrue(self.check(parts)["structure_pass"])
        prop(self.target(parts, "heading"), "sz", {"val": "28"})
        self.assertIn("FONT_SIZE", self.codes(self.check(parts)))

    def test_heading_bold_false_fails(self):
        parts = fixture(); prop(self.target(parts, "heading"), "b", {"val": "0"})
        self.assertIn("HEADING_BOLD", self.codes(self.check(parts)))

    def test_all_indent_forms_fail_then_direct_zero_wins(self):
        for key in ("left", "right", "firstLine", "hanging", "leftChars", "rightChars", "firstLineChars", "hangingChars"):
            with self.subTest(key=key):
                parts = fixture()
                st = parts["word/styles.xml"].find("w:style[@w:styleId='TableText']/w:pPr/w:ind", NS)
                st.set(Q(key), "200")
                self.assertIn("TABLE_TEXT_INDENT", self.codes(self.check(parts)))
                pp = parts["word/document.xml"].find(".//w:tbl//w:p/w:pPr", NS)
                ET.SubElement(pp, Q("ind"), {Q(key): "0"})
                self.assertTrue(self.check(parts)["structure_pass"])

    def test_table_center_fails_and_column_width_allowed(self):
        parts = fixture(); pp = parts["word/document.xml"].find(".//w:tbl//w:p/w:pPr", NS)
        ET.SubElement(pp, Q("jc"), {Q("val"): "center"})
        self.assertIn("TABLE_ALIGNMENT", self.codes(self.check(parts)))
        pp.find("w:jc", NS).set(Q("val"), "left")
        self.assertTrue(self.check(parts)["structure_pass"])

    def test_theme_font_same_layer_fails_direct_override_clears_lower_theme(self):
        parts = fixture(); run = self.target(parts)
        prop(run, "rFonts", {"eastAsia": "仿宋", "eastAsiaTheme": "majorEastAsia"})
        self.assertIn("THEME_FONT_FALLBACK", self.codes(self.check(parts)))
        del run.find("w:rPr/w:rFonts", NS).attrib[Q("eastAsiaTheme")]
        self.assertTrue(self.check(parts)["structure_pass"])
        styles = parts["word/styles.xml"]
        st = ET.SubElement(styles, Q("style"), {Q("type"): "character", Q("styleId"): "ThemeChar"})
        rp = ET.SubElement(st, Q("rPr")); ET.SubElement(rp, Q("rFonts"), {Q("eastAsiaTheme"): "minorEastAsia"})
        prop(run, "rStyle", {"val": "ThemeChar"})
        self.assertTrue(self.check(parts)["structure_pass"])

    def test_theme_or_auto_or_near_black_color_fails(self):
        for values, code in [({"val": "000000", "themeColor": "text1"}, "THEME_COLOR_FALLBACK"), ({"val": "auto"}, "TEXT_COLOR"), ({"val": "111111"}, "TEXT_COLOR")]:
            parts = fixture(); prop(self.target(parts), "color", values)
            self.assertIn(code, self.codes(self.check(parts)))

    def test_fangsong_alias_valid(self):
        parts = fixture(); prop(self.target(parts), "rFonts", {s: "STFangsong" for s in ("ascii", "hAnsi", "eastAsia", "cs")})
        self.assertTrue(self.check(parts)["structure_pass"])

    def test_real_toc_and_pageref_required(self):
        for name, code in [("TOC", "AUTOMATIC_TOC_MISSING"), ("PAGEREF", "TOC_PAGEREF_MISSING")]:
            parts = fixture()
            for instruction in parts["word/document.xml"].iter(Q("instrText")):
                if name in (instruction.text or ""): instruction.text = " REF replacement "
            self.assertIn(code, self.codes(self.check(parts)))

    def test_highlight_comment_and_revision_fail(self):
        parts = fixture(); prop(self.target(parts), "highlight", {"val": "yellow"})
        parts["word/comments.xml"] = xml(f'<w:comments xmlns:w="{W}"><w:comment w:id="0"><w:p><w:r><w:t>批注</w:t></w:r></w:p></w:comment></w:comments>')
        ET.SubElement(parts["word/document.xml"].find("w:body/w:p", NS), Q("ins"))
        codes = self.codes(self.check(parts))
        self.assertTrue({"TEXT_HIGHLIGHT", "COMMENTS_PRESENT", "TRACKED_CHANGE_OR_COMMENT"}.issubset(codes))

    def test_a4_required_but_margins_only_by_task_contract(self):
        self.assertTrue(self.check()["structure_pass"])
        self.assertIn("TASK_MARGIN", self.codes(self.check(contract={"page_geometry": {"margins_mm": {"left": 25}}})))
        parts = fixture(); parts["word/document.xml"].find("w:body/w:sectPr/w:pgSz", NS).set(Q("w"), "12240")
        self.assertIn("PAPER_SIZE", self.codes(self.check(parts)))

    def test_paragraph_mark_rpr_does_not_override_visible_runs(self):
        parts = fixture(); p = parts["word/document.xml"].findall("w:body/w:p", NS)[5]
        pp = ET.Element(Q("pPr")); p.insert(0, pp)
        rp = ET.SubElement(pp, Q("rPr")); ET.SubElement(rp, Q("color"), {Q("val"): "FF0000"})
        self.assertTrue(self.check(parts)["structure_pass"])

    def test_hidden_text_not_counted_as_visible_typography(self):
        parts = fixture(); run = self.target(parts)
        prop(run, "vanish", {}); prop(run, "color", {"val": "FF0000"})
        result = self.check(parts)
        self.assertTrue(result["structure_pass"])
        self.assertEqual(result["metrics"]["hidden_runs_skipped"], 1)

    def test_missing_geometry_and_unbalanced_field_fail(self):
        parts = fixture(); body = parts["word/document.xml"].find("w:body", NS)
        body.remove(body.find("w:sectPr", NS))
        ET.SubElement(self.target(parts), Q("fldChar"), {Q("fldCharType"): "begin"})
        codes = self.codes(self.check(parts))
        self.assertTrue({"PAGE_GEOMETRY_MISSING", "FIELD_STRUCTURE_INVALID"}.issubset(codes))


class MarkedRevisionAndGeometryTests(unittest.TestCase):
    """2026-11-03 checklist items 6, 23 and 25."""
    check = FormalEngineeringFormatTests.check
    codes = FormalEngineeringFormatTests.codes
    target = FormalEngineeringFormatTests.target

    def check_marked(self, parts, color):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.docx"
            with zipfile.ZipFile(path, "w") as z:
                for name, root in parts.items():
                    z.writestr(name, ET.tostring(root, encoding="utf-8", xml_declaration=True))
            return validator.validate_docx(path, marked_revision_color=color)

    def test_registered_red_mark_is_allowed_other_colors_still_fail(self):
        parts = fixture(); prop(self.target(parts), "color", {"val": "FF0000"})
        self.assertIn("TEXT_COLOR", self.codes(self.check(parts)))
        result = self.check_marked(parts, "red")
        self.assertEqual(result["status"], "FORMAT_STRUCTURE_PASS", result["issues"])
        self.assertEqual(result["marked_revision"]["value"], "FF0000")
        parts = fixture(); prop(self.target(parts), "color", {"val": "0000FF"})
        self.assertIn("TEXT_COLOR", self.codes(self.check_marked(parts, "red")))

    def test_registered_red_does_not_allow_highlight_and_vice_versa(self):
        parts = fixture(); prop(self.target(parts), "highlight", {"val": "yellow"})
        self.assertIn("TEXT_HIGHLIGHT", self.codes(self.check_marked(parts, "red")))
        self.assertTrue(self.check_marked(parts, "yellow-highlight")["structure_pass"])
        self.assertIn("TEXT_HIGHLIGHT", self.codes(self.check_marked(parts, "highlight:green")))
        parts = fixture(); prop(self.target(parts), "color", {"val": "FF0000"})
        self.assertIn("TEXT_COLOR", self.codes(self.check_marked(parts, "yellow-highlight")))

    def test_hex_mark_and_task_contract_registration(self):
        parts = fixture(); prop(self.target(parts), "color", {"val": "C00000"})
        self.assertTrue(self.check_marked(parts, "#c00000")["structure_pass"])
        self.assertTrue(self.check(parts, contract={"marked_revision_color": "C00000"})["structure_pass"])
        with self.assertRaises(ValueError):
            validator.parse_marked_revision("000000")
        with self.assertRaises(ValueError):
            validator.parse_marked_revision("purple-ish")

    def test_marked_copy_keeps_tracked_change_rule(self):
        parts = fixture(); prop(self.target(parts), "color", {"val": "FF0000"})
        ET.SubElement(parts["word/document.xml"].find("w:body/w:p", NS), Q("ins"))
        self.assertIn("TRACKED_CHANGE_OR_COMMENT", self.codes(self.check_marked(parts, "red")))

    def test_chapter_mark_ratio_warns_above_forty_percent_without_failing(self):
        parts = fixture(); prop(self.target(parts), "color", {"val": "FF0000"})
        prop(self.target(parts, "table"), "color", {"val": "FF0000"})
        result = self.check_marked(parts, "red")
        self.assertTrue(result["structure_pass"])
        chapter = [c for c in result["marked_revision"]["chapters"] if c["chapter"] == "一 研究对象"][0]
        # Body sentence (13) + table cell (4) out of 37 chapter characters = 46%.
        self.assertGreater(chapter["marked_ratio"], 0.40)
        self.assertTrue(chapter["warn"])
        self.assertEqual(result["warnings"][0]["code"], "MARKED_REVISION_RATIO_HIGH")
        # Add unmarked body text so the same mark falls under 40%.
        body = parts["word/document.xml"].find("w:body", NS)
        para = ET.fromstring(f'<w:p xmlns:w="{W}"><w:r><w:t>{"项目现状资料齐全，土层厚度满足种植要求。" * 3}</w:t></w:r></w:p>')
        body.insert(6, para)
        result = self.check_marked(parts, "red")
        chapter = [c for c in result["marked_revision"]["chapters"] if c["chapter"] == "一 研究对象"][0]
        self.assertLess(chapter["marked_ratio"], 0.40)
        self.assertFalse(chapter["warn"])
        self.assertEqual(result["warnings"], [])

    def test_without_registration_no_marked_block(self):
        result = self.check()
        self.assertIsNone(result["marked_revision"])
        self.assertEqual(result["warnings"], [])

    def test_orient_flag_must_match_physical_size(self):
        parts = fixture(); size = parts["word/document.xml"].find("w:body/w:sectPr/w:pgSz", NS)
        size.set(Q("orient"), "landscape")  # w<h: physically portrait
        self.assertIn("PAGE_ORIENTATION_MISMATCH", self.codes(self.check(parts)))
        size.set(Q("w"), "16838"); size.set(Q("h"), "11906")
        self.assertNotIn("PAGE_ORIENTATION_MISMATCH", self.codes(self.check(parts)))
        size.set(Q("orient"), "portrait")
        self.assertIn("PAGE_ORIENTATION_MISMATCH", self.codes(self.check(parts)))

    def test_out_json_and_legacy_output_alias(self):
        import subprocess, sys, json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.docx"
            with zipfile.ZipFile(path, "w") as z:
                for name, root in fixture().items():
                    z.writestr(name, ET.tostring(root, encoding="utf-8", xml_declaration=True))
            for flag in ("--out-json", "--output"):
                out = Path(directory) / (flag.strip("-") + ".json")
                proc = subprocess.run([sys.executable, "-B", str(HERE / "validate_formal_engineering_format.py"), str(path), flag, str(out)], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertEqual(json.loads(out.read_text("utf-8"))["status"], "FORMAT_STRUCTURE_PASS")


if __name__ == "__main__": unittest.main()
