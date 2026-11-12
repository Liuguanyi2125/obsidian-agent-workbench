#!/usr/bin/env python3
"""2026-11-03 checklist: figure-caption alignment registration (05-06) and orient/size binding (04-22)."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("fs_layout_20261103_tests", HERE / "validate_feasibility_word_layout.py")
layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(layout)
V3 = "FS_USER_FORMAT_20260923_V3"

CAPTION_STYLE = (
    '<w:style w:type="paragraph" w:styleId="FigureCaption"><w:name w:val="Figure Caption"/><w:basedOn w:val="Normal"/>'
    '<w:pPr><w:jc w:val="{jc}"/><w:ind w:firstLineChars="0"/></w:pPr><w:rPr><w:color w:val="000000"/><w:sz w:val="28"/></w:rPr></w:style>'
)


def patch(path: Path, change) -> None:
    with zipfile.ZipFile(path) as z:
        entries = {n: z.read(n) for n in z.namelist()}
    change(entries)
    with zipfile.ZipFile(path, "w") as z:
        for n, data in entries.items():
            z.writestr(n, data)


class Layout20261103Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def make(self, caption_jcs=None, page_size=None, manifest_extra=None):
        path = self.root / f"fixture-{len(list(self.root.iterdir()))}.docx"
        layout.minimal_docx(path, format_profile_id=V3)

        def alter(entries):
            if caption_jcs is not None:
                styles = entries["word/styles.xml"].decode("utf-8")
                styles = styles.replace("</w:styles>", CAPTION_STYLE.format(jc="left") + "</w:styles>")
                entries["word/styles.xml"] = styles.encode("utf-8")
                document = entries["word/document.xml"].decode("utf-8")
                captions = "".join(
                    f'<w:p><w:pPr><w:pStyle w:val="FigureCaption"/><w:jc w:val="{jc}"/></w:pPr><w:r><w:t>图1-{i} 示例图</w:t></w:r></w:p>'
                    for i, jc in enumerate(caption_jcs, 1)
                )
                marker = "<w:tbl>"
                document = document.replace(marker, captions + marker, 1)
                entries["word/document.xml"] = document.encode("utf-8")
            if page_size is not None:
                document = entries["word/document.xml"].decode("utf-8")
                document = document.replace('<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1531" w:right="1417" w:bottom="1417" w:left="1701" w:header="737" w:footer="737" w:gutter="0"/><w:pgNumType', page_size + '<w:pgMar w:top="1531" w:right="1417" w:bottom="1417" w:left="1701" w:header="737" w:footer="737" w:gutter="0"/><w:pgNumType', 1)
                entries["word/document.xml"] = document.encode("utf-8")

        patch(path, alter)
        manifest = path.with_suffix(".json")
        payload = {"format_profile_id": V3, "candidate_docx_sha256": layout.sha256(path), "feedback_revision": 99,
                   "tables": [{"index": 1, "role": "regular_body", "reason": "实施时序管理表", "parent_heading": "第一章 概述", "context_anchor": "指标"}]}
        payload.update(manifest_extra or {})
        manifest.write_text(json.dumps(payload, ensure_ascii=False), "utf-8")
        return path, manifest

    def types(self, result):
        return {item["type"] for item in result["findings"]}

    def test_default_left_caption_passes_and_center_fails(self):
        path, manifest = self.make(["left", "left"])
        result = layout.inspect_docx(path, table_role_manifest=manifest)
        self.assertEqual(result["status"], "PASS", result["findings"])
        self.assertEqual(result["metrics"]["figure_caption_alignment"], {"expected": "left", "origin": "profile_default"})
        path, manifest = self.make(["center"])
        self.assertIn("figure_caption_alignment", self.types(layout.inspect_docx(path, table_role_manifest=manifest)))

    def test_registered_center_accepts_center_and_rejects_left(self):
        path, manifest = self.make(["center", "center"])
        result = layout.inspect_docx(path, table_role_manifest=manifest, figure_caption_alignment="center")
        self.assertEqual(result["status"], "PASS", result["findings"])
        path, manifest = self.make(["center", "left"])  # mixed: the whole report must be uniform
        result = layout.inspect_docx(path, table_role_manifest=manifest, figure_caption_alignment="center")
        hits = [f for f in result["findings"] if f["type"] == "figure_caption_alignment"]
        self.assertEqual(len(hits), 1)
        self.assertEqual((hits[0]["expected"], hits[0]["actual"]), ("center", "left"))

    def test_manifest_registration_requires_source(self):
        path, manifest = self.make(["center"], manifest_extra={"figure_caption_alignment": "center", "figure_caption_alignment_source": "客户2026-11-01原话：图题居中"})
        result = layout.inspect_docx(path, table_role_manifest=manifest)
        self.assertEqual(result["status"], "PASS", result["findings"])
        self.assertEqual(result["metrics"]["figure_caption_alignment"]["origin"], "table_role_manifest")
        path, manifest = self.make(["center"], manifest_extra={"figure_caption_alignment": "center"})
        self.assertIn("figure_caption_alignment_source_missing", self.types(layout.inspect_docx(path, table_role_manifest=manifest)))

    def test_invalid_alignment_is_reported(self):
        path, manifest = self.make(["left"], manifest_extra={"figure_caption_alignment": "right", "figure_caption_alignment_source": "x"})
        self.assertIn("figure_caption_alignment_invalid", self.types(layout.inspect_docx(path, table_role_manifest=manifest)))

    def test_landscape_flag_on_portrait_geometry_fails(self):
        path, manifest = self.make(page_size='<w:pgSz w:w="11906" w:h="16838" w:orient="landscape"/>')
        self.assertIn("section_orientation_geometry_mismatch", self.types(layout.inspect_docx(path, table_role_manifest=manifest)))
        path, manifest = self.make(page_size='<w:pgSz w:w="11906" w:h="16838" w:orient="portrait"/>')
        self.assertNotIn("section_orientation_geometry_mismatch", self.types(layout.inspect_docx(path, table_role_manifest=manifest)))

    def test_section_landscape_follows_physical_size(self):
        # A manifest that claims landscape for a table on a portrait-sized page flagged orient=landscape
        # must now fail the physical orientation binding.
        extra = {"tables": [{"index": 1, "role": "regular_body", "reason": "实施时序管理表", "parent_heading": "第一章 概述", "context_anchor": "指标", "landscape": True}]}
        path, manifest = self.make(page_size='<w:pgSz w:w="11906" w:h="16838" w:orient="landscape"/>', manifest_extra=extra)
        self.assertIn("table_section_orientation_mismatch", self.types(layout.inspect_docx(path, table_role_manifest=manifest)))


if __name__ == "__main__":
    unittest.main()
