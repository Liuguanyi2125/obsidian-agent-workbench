#!/usr/bin/env python3
"""execution_surface=background_only must stop the WPS UI export before anything launches (2026-11-03)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "export_feasibility_wps_pdf.py"


class BackgroundPolicyTest(unittest.TestCase):
    def run_script(self, *args: str, env: dict | None = None) -> tuple[int, dict]:
        proc = subprocess.run([sys.executable, "-B", str(SCRIPT), *args], capture_output=True, text=True,
                              env={**os.environ, **(env or {})})
        return proc.returncode, json.loads(proc.stdout)

    def test_flag_blocks_export(self) -> None:
        code, report = self.run_script("--background-only", "--docx", "x.docx", "--pdf", "x.pdf", "--receipt", "r.json")
        self.assertEqual(3, code)
        self.assertEqual("BLOCKED_BY_USER_BACKGROUND_POLICY", report["status"])
        self.assertFalse(report["release_eligible"])

    def test_environment_variable_blocks_preflight(self) -> None:
        code, report = self.run_script("--preflight", env={"BEIMING_EXECUTION_SURFACE": "background_only"})
        self.assertEqual(3, code)
        self.assertEqual("REVIEW_COPY_NOT_NATIVE_VERIFIED", report["delivery_state"])


if __name__ == "__main__":
    unittest.main()
