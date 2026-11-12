#!/usr/bin/env python3
"""Regression tests for the authority-mandated directory exception (user decision 2026-10-17)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_feasibility_authority_directory as authority  # noqa: E402


def run(script: str, *args: str) -> tuple[int, dict]:
    proc = subprocess.run([sys.executable, "-B", str(HERE / script), *args], capture_output=True, text=True)
    return proc.returncode, json.loads(proc.stdout)


class AuthorityDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="beiming-authority-test-"))
        self.docx, self.mapping = authority._fixture(self.tmp)
        self.map_path = self.tmp / "map.json"
        self.map_path.write_text(json.dumps(self.mapping, ensure_ascii=False), "utf-8")

    def test_self_test_passes(self):
        self.assertEqual("PASS", authority.self_test()["self_test"])

    def test_cli_pass(self):
        code, result = run("validate_feasibility_authority_directory.py", str(self.docx), "--map", str(self.map_path))
        self.assertEqual(0, code, result["failures"])

    def test_overview_validator_locates_items_through_map(self):
        code, result = run("validate_feasibility_overview.py", str(self.docx), "--authority-directory-map", str(self.map_path))
        self.assertEqual(0, code, result["failures"])
        self.assertEqual("authority_mandated_directory", result["mode"])
        code, result = run("validate_feasibility_overview.py", str(self.docx))
        self.assertEqual(1, code)
        self.assertEqual("OVERVIEW_HEADING_MISSING", result["reason"])

    def test_teacher_depth_uses_map_instead_of_chapter_numbers(self):
        try:
            import docx  # noqa: F401
        except ImportError:
            self.skipTest("python-docx unavailable")
        code, result = run("validate_feasibility_teacher_depth.py", str(self.docx), "--authority-directory-map", str(self.map_path))
        # The fixture has no appendix index markers, so only those two issues may remain.
        self.assertTrue(all("附件索引" in issue for issue in result["issues"]), result["issues"])
        self.assertEqual("FS_AUTHORITY_DIRECTORY_FIT_PASS", result["authority_directory_result"])
        bad = json.loads(json.dumps(self.mapping))
        bad["authority_directory_basis"]["obtained_via"] = "client_preference"
        self.map_path.write_text(json.dumps(bad, ensure_ascii=False), "utf-8")
        code, result = run("validate_feasibility_teacher_depth.py", str(self.docx), "--authority-directory-map", str(self.map_path))
        self.assertEqual(1, code)
        self.assertTrue(any("authority_basis_not_written_by_authority" in issue for issue in result["issues"]))


    def test_client_specified_structure_passes_overview_with_map(self):
        # User decision 2026-11-03: a confirmed client/teacher-specified outline takes priority over the 13 chapters.
        client = json.loads(json.dumps(self.mapping))
        del client["authority_directory_basis"]
        client["delivery_context"] = "client_review"
        client["client_specified_structure_basis"] = {
            "specifier_role": "teacher", "instruction_quote": "按这份12章大纲写", "source_kind": "teacher_review",
            "source_ref": "2026-11-01 老师审稿意见", "confirmed_at": "2026-11-02", "outline_confirmed": True,
        }
        self.map_path.write_text(json.dumps(client, ensure_ascii=False), "utf-8")
        code, result = run("validate_feasibility_authority_directory.py", str(self.docx), "--map", str(self.map_path))
        self.assertEqual(0, code, result["failures"])
        self.assertEqual("client_or_teacher_specified", result["basis_kind"])
        client["client_specified_structure_basis"]["specifier_role"] = "author"
        self.map_path.write_text(json.dumps(client, ensure_ascii=False), "utf-8")
        code, result = run("validate_feasibility_authority_directory.py", str(self.docx), "--map", str(self.map_path))
        self.assertEqual(1, code)
        self.assertTrue(any(f["kind"] == "client_structure_specifier_invalid" for f in result["failures"]))

if __name__ == "__main__":
    unittest.main()
