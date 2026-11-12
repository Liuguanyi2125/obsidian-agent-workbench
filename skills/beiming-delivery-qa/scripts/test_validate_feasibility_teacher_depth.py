#!/usr/bin/env python3
"""10-19: the depth validator reports which profile produced its section minimums."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


class TeacherDepthProfileSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import docx  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("python-docx unavailable")
        spec = importlib.util.spec_from_file_location("beiming_teacher_depth_tests", HERE / "validate_feasibility_teacher_depth.py")
        cls.depth = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.depth)

    def test_default_json_is_nantong_profile(self):
        profile = self.depth.load_profile(self.depth.DEFAULT_PROFILE_PATH)
        self.assertEqual(profile["profile_source"], "default_nantong_json")
        self.assertEqual(profile["template_profile_id"], "FS_NANTONG_STANDARD_TEMPLATE_20261024_V1")

    def test_missing_json_is_flagged_builtin_fallback(self):
        profile = self.depth.load_profile(Path("/nonexistent/profile.json"))
        self.assertEqual(profile["profile_source"], "builtin_fallback")

    def test_explicit_profile_id_and_counts_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "frozen.json"
            path.write_text(json.dumps({"template_profile_id": "TASK_FROZEN_12_CHAPTER", "min_sections": {"chapter_2": 2}}), "utf-8")
            profile = self.depth.load_profile(path)
        self.assertEqual(profile["profile_source"], "explicit_profile_json")
        self.assertEqual(profile["template_profile_id"], "TASK_FROZEN_12_CHAPTER")
        self.assertEqual(profile["min_sections"], {"2": 2})

    def test_payload_carries_profile_source(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x.docx"
            document = Document()
            document.add_paragraph("第一章 概述")
            document.save(path)
            ok, payload = self.depth.validate(path, "formal_feasibility_full_report", Path(directory) / "missing.json")
        self.assertFalse(ok)
        self.assertEqual(payload["profile_source"], "builtin_fallback")
        self.assertTrue(payload["profile_warnings"])
        self.assertEqual(payload["template_profile_id"], "FS_NANTONG_STANDARD_TEMPLATE_20261024_V1")


if __name__ == "__main__":
    unittest.main()
