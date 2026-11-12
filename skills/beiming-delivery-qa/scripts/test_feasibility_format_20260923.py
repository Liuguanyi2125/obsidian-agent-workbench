#!/usr/bin/env python3
"""V3 migration tests against physical DOCX fixtures, without running WPS UI."""
from __future__ import annotations
import importlib.util
import contextlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent

def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module

layout = load("fs_layout_v3_tests", "validate_feasibility_word_layout.py")
hard = load("fs_hard_v3_tests", "validate_feasibility_hard_rules.py")
exporter = load("fs_export_v3_tests", "export_feasibility_wps_pdf.py")
V1, V2, V3 = "FS_USER_FORMAT_20260826_V1", "FS_USER_FORMAT_20260904_V2", "FS_USER_FORMAT_20260923_V3"
W = layout.W
NS = layout.NS

def patch(path, change):
    with zipfile.ZipFile(path) as z: entries = {n: z.read(n) for n in z.namelist()}
    change(entries)
    with zipfile.ZipFile(path, "w") as z:
        for n, data in entries.items(): z.writestr(n, data)


class V3MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name)
    def tearDown(self): self.temp.cleanup()

    def make(self, profile=V3, role="regular_body", size=24, header="指标", chapter="第一章 概述"):
        path = self.root / (profile + f"-{size}-{len(list(self.root.iterdir()))}.docx")
        layout.minimal_docx(path, format_profile_id=profile, table_size_half_points=size, table_header_text=header, chapter_title=chapter)
        manifest = path.with_suffix(".json")
        manifest.write_text(json.dumps({"format_profile_id":profile,"candidate_docx_sha256":layout.sha256(path),"feedback_revision":99,"tables":[{"index":1,"role":role,"reason":"实施时序管理表","parent_heading":chapter,"context_anchor":header}]},ensure_ascii=False))
        return path,manifest

    def inspect(self, pair, historical=False):
        return layout.inspect_docx(pair[0],table_role_manifest=pair[1],historical_review=historical)

    def refresh(self, pair):
        data=json.loads(pair[1].read_text());data['candidate_docx_sha256']=layout.sha256(pair[0]);pair[1].write_text(json.dumps(data))

    def test_three_entrypoints_default_v3(self):
        self.assertEqual((layout.FORMAT_PROFILE_ID,hard.FS_FORMAT_PROFILE_ID,exporter.FORMAT_PROFILE_ID),(V3,V3,V3))

    def test_v3_physical_fixture_passes(self):
        result=self.inspect(self.make());self.assertEqual(result['status'],'PASS',result['findings'])

    def test_old_profiles_require_explicit_historical_review(self):
        for profile in [V1,V2]:
            pair=self.make(profile)
            denied=self.inspect(pair);self.assertIn('historical_profile_requires_explicit_review',{x['type'] for x in denied['findings']})
            approved=self.inspect(pair,True);self.assertEqual(approved['status'],'PASS',approved['findings'])

    def test_profile_switches_are_local_and_repeatable(self):
        old=self.make(V2);new=self.make(V3)
        for pair,historical in [(old,True),(new,False),(old,True),(new,False)]:
            self.assertEqual(self.inspect(pair,historical)['status'],'PASS')
        self.assertEqual(layout.FORMAT_PROFILE_ID,V3)
        self.assertEqual(layout.TABLE_PROFILE['header_font_color'],'000000')

    def test_feedback_revision_never_selects_dated_profile(self):
        pair=self.make(V1);manifest=json.loads(pair[1].read_text());manifest['feedback_revision']=999;pair[1].write_text(json.dumps(manifest))
        self.assertEqual(self.inspect(pair,True)['format_profile_id'],V1)
        self.assertEqual(self.inspect(pair,True)['status'],'PASS')

    def test_legacy_narrow_financial_nine_point_still_reviewable(self):
        pair=self.make(V2,'financial_appendix_narrow',18,'财务评价指标','第十三章 附表、附图和附件')
        self.assertEqual(self.inspect(pair,True)['status'],'PASS')
        pair=self.make(V3,'financial_appendix_narrow',18,'财务评价指标','第十三章 附表、附图和附件')
        self.assertEqual(self.inspect(pair)['status'],'FAIL')

    def test_v3_rejects_dense_nine_and_table_white_text(self):
        self.assertEqual(self.inspect(self.make(V3,'dense_body',18,'时间阶段主要任务责任接口'))['status'],'FAIL')
        # Colorless edition: white table text is never valid.
        pair=self.make();patch(pair[0],lambda e:e.update({'word/document.xml':e['word/document.xml'].replace(b'<w:b/><w:color w:val="000000"/>',b'<w:b/><w:color w:val="FFFFFF"/>')}));self.refresh(pair)
        self.assertEqual(self.inspect(pair)['status'],'FAIL')
        self.assertIn('TEXT_COLOR',json.dumps(self.inspect(pair)['findings']))

    def test_v3_rejects_cover_songti_and_missing_fourth_mapping(self):
        pair=self.make()
        def alter(e):
            root=ET.fromstring(e['word/styles.xml']);fonts=root.find("w:style[@w:styleId='CoverProject']/w:rPr/w:rFonts",NS);fonts.set('{'+W+'}eastAsia','宋体');e['word/styles.xml']=ET.tostring(root)
        patch(pair[0],alter);self.refresh(pair);self.assertEqual(self.inspect(pair)['status'],'FAIL')
        pair=self.make()
        def missing(e):
            root=ET.fromstring(e['word/styles.xml'])
            for fonts in root.findall('.//w:rFonts',NS):fonts.attrib.pop('{'+W+'}cs',None)
            e['word/styles.xml']=ET.tostring(root)
        patch(pair[0],missing);self.refresh(pair);self.assertEqual(self.inspect(pair)['status'],'FAIL')

    def test_v3_allows_no_accent_rule_and_no_invented_preparer(self):
        pair=self.make()
        def alter(e):
            root=ET.fromstring(e['word/document.xml']);body=root.find('w:body',NS)
            for p in list(body):
                if p.find('w:pPr/w:pBdr',NS) is not None:body.remove(p)
                elif '建设单位' in ''.join(p.itertext()):body.remove(p)
            e['word/document.xml']=ET.tostring(root)
        patch(pair[0],alter);self.refresh(pair);self.assertEqual(self.inspect(pair)['status'],'PASS')

    def test_export_defaults_and_old_marker_guard_before_ui(self):
        pair=self.make();self.assertEqual(exporter.detect_format_profile_id(pair[0]),V3)
        patch(pair[0],lambda e:e.update({'docProps/core.xml':V2.encode()}))
        self.assertEqual(exporter.detect_format_profile_id(pair[0]),V2)
        with mock.patch.object(exporter,'wps_identity') as ui:
            with self.assertRaisesRegex(RuntimeError,'historical_review'):
                exporter.export(pair[0],self.root/'out.pdf',self.root/'receipt.json',False)
            ui.assert_not_called()

    def test_wps_profile_no_revision_mapping_and_missing_evidence_still_fails(self):
        result=layout.validate_wps_evidence({'format_profile_id':V3,'current_feedback_revision':99},'d'*64)
        self.assertNotIn('WPS_FORMAT_PROFILE_MISMATCH',result['findings'])
        self.assertEqual(result['status'],'FAIL')
        result=layout.validate_wps_evidence({'format_profile_id':V2,'current_feedback_revision':99},'d'*64,historical_review=True)
        self.assertNotIn('WPS_FORMAT_PROFILE_MISMATCH',result['findings'])
        self.assertNotIn('WPS_HISTORICAL_PROFILE_REVIEW_REQUIRED',result['findings'])
        self.assertEqual(result['status'],'FAIL')

    def test_v3_preserves_geometry_and_wps_requirements_without_word_count_floor(self):
        v2,v3=layout.PROFILE_DATA[V2],layout.PROFILE_DATA[V3]
        self.assertEqual(v2['page_geometry'],v3['page_geometry'])
        self.assertEqual(v2['chapter_pagination'],v3['chapter_pagination'])
        self.assertEqual(v2['wps_release'],v3['wps_release'])
        self.assertIsNone(v3['word_count']['universal_minimum'])
        for key in ['regular_body_size_pt','wide_body_size_pt','financial_appendix_wide_size_pt','financial_appendix_narrow_size_pt']:
            self.assertEqual(v3['tables'][key],12)

    def test_hardrules_profile_selection_is_explicit(self):
        payload=hard.base_payload('fs_word_layout_typography')
        payload['feedback_revision']=1000
        self.assertEqual(hard.word_layout_gate(payload)['status'],'PASS')
        payload.update(format_profile_id=V2,dense_body_table_allowed_sizes_pt=[9,12],financial_appendix_wide_table_font_size_pt=8,financial_appendix_narrow_table_font_size_pt=9)
        self.assertEqual(hard.word_layout_gate(payload)['status'],'FAIL')
        payload['historical_artifact_review']=True
        self.assertEqual(hard.word_layout_gate(payload)['status'],'PASS')

    def test_v3_rejects_colored_cover_line(self):
        pair=self.make()
        patch(pair[0],lambda e:e.update({'word/document.xml':e['word/document.xml'].replace(b'w:color="000000"',b'w:color="1F6B4F"',1)}))
        self.refresh(pair)
        self.assertIn('colored_accent_rule',{x['type'] for x in self.inspect(pair)['findings']})

    def colorless_manifest(self, pair, **palette):
        manifest = json.loads(pair[1].read_text())
        base = {"header_fill": "none", "alternate_row_fill": "none", "header_font_color": "000000",
                "border_color": "000000", "source": "colorless_edition", "rationale": "无色排版版"}
        base.update(palette)
        manifest["table_palette"] = base
        pair[1].write_text(json.dumps(manifest, ensure_ascii=False))
        self.refresh(pair)

    def palette_findings(self, **palette):
        pair = self.make()
        self.colorless_manifest(pair, **palette)
        return {x["type"] for x in self.inspect(pair)["findings"]}

    def test_colorless_default_passes(self):
        pair = self.make()
        self.assertEqual(self.inspect(pair)["status"], "PASS", self.inspect(pair)["findings"])
        self.colorless_manifest(pair)
        self.assertEqual(self.inspect(pair)["status"], "PASS", self.inspect(pair)["findings"])

    def test_colored_palette_registration_fails(self):
        self.assertIn("table_palette_not_colorless", self.palette_findings(header_fill="1E5631"))
        self.assertIn("table_palette_not_colorless", self.palette_findings(alternate_row_fill="F2F2F2"))
        self.assertIn("table_palette_header_text_not_black", self.palette_findings(header_font_color="FFFFFF"))

    def test_palette_requires_source_and_rationale(self):
        self.assertIn("table_palette_provenance_missing", self.palette_findings(source=""))

    def recolor(self, header=None, alternate=None, border=None):
        pair = self.make()

        def alter(entries):
            root = ET.fromstring(entries["word/document.xml"])
            table = root.findall(".//w:tbl", NS)[0]
            rows = table.findall("w:tr", NS)
            for fill, row in ((header, rows[0]), (alternate, rows[2])):
                if fill:
                    for cell in row.findall("w:tc", NS):
                        tc_pr = cell.find("w:tcPr", NS)
                        shd = ET.SubElement(tc_pr, "{" + W + "}shd")
                        shd.set("{" + W + "}fill", fill)
            if border:
                for edge in table.findall("w:tblPr/w:tblBorders/*", NS):
                    edge.set("{" + W + "}color", border)
            entries["word/document.xml"] = ET.tostring(root)

        patch(pair[0], alter)
        self.refresh(pair)
        return {x["type"] for x in self.inspect(pair)["findings"]}

    def test_any_table_fill_fails(self):
        self.assertIn("table_header_fill", self.recolor(header="404040"))
        self.assertIn("table_alternate_row_fill", self.recolor(alternate="F2F2F2"))

    def test_colored_table_border_fails(self):
        self.assertIn("table_border_color", self.recolor(border="1F3A5F"))

    def test_historical_cli_audit_pass_never_authorizes_release(self):
        pair=self.make(V2); evidence=self.root/'evidence.json'; evidence.write_text('{}')
        capture=io.StringIO()
        args=['validate_feasibility_word_layout.py','--docx',str(pair[0]),'--table-role-manifest',str(pair[1]),'--wps-evidence',str(evidence),'--historical-review']
        with mock.patch.object(layout.sys,'argv',args), mock.patch.object(layout,'validate_wps_evidence',return_value={'status':'PASS','historical_artifact_review':True}), contextlib.redirect_stdout(capture):
            self.assertEqual(layout.main(),0)
        report=json.loads(capture.getvalue())
        self.assertEqual(report['status'],'PASS')
        self.assertEqual(report['audit_status'],'HISTORICAL_AUDIT_PASS')
        self.assertFalse(report['release_eligible'])
        self.assertFalse(report['docx']['release_eligible'])

    def test_release_gate_rejects_historical_intent_even_before_release_evidence(self):
        result=hard.release_gate({'document_type':'feasibility_study','historical_artifact_review':True})
        self.assertEqual(result['status'],'FAIL')
        self.assertEqual(result['reason'],'FEASIBILITY_HISTORICAL_AUDIT_NOT_RELEASE')
        self.assertFalse(result['release_eligible'])

    def test_physical_report_cannot_disguise_historical_audit_as_release(self):
        pair=self.make(V2);report_path=self.root/'historical-report.json'
        report_path.write_text(json.dumps({'status':'PASS','release_eligible':True,'review_mode':'historical_artifact_audit','docx':{},'wps':{}}))
        result=hard.physical_word_layout_report_gate({'candidate_docx_path':str(pair[0]),'candidate_docx_sha256':layout.sha256(pair[0]),'feasibility_word_layout_report_path':str(report_path),'feasibility_word_layout_report_sha256':layout.sha256(report_path),'feedback_revision':1})
        self.assertEqual(result['reason'],'FS_WORD_LAYOUT_HISTORICAL_AUDIT_NOT_RELEASE')
        self.assertFalse(result['release_eligible'])

    def test_export_preflight_is_not_release_approval(self):
        capture=io.StringIO()
        with mock.patch.object(exporter.sys,'argv',['export_feasibility_wps_pdf.py','--preflight','--historical-review','--format-profile-id',V2]), mock.patch.object(exporter,'wps_identity',return_value={}), mock.patch.object(exporter,'accessibility_preflight',return_value={}), contextlib.redirect_stdout(capture):
            self.assertEqual(exporter.main(),0)
        report=json.loads(capture.getvalue())
        self.assertEqual(report['review_mode'],'historical_artifact_audit')
        self.assertFalse(report['release_eligible'])


if __name__=='__main__':unittest.main()
