#!/usr/bin/env python3
"""Platform-isolated tests for the Windows WPS export path."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock


HERE = Path(__file__).resolve().parent


def load_module(name: str, filename: str):
    path = HERE / filename
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class WindowsWpsPortabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.exporter = load_module("beiming_wps_export_windows_test", "export_feasibility_wps_pdf.py")
        cls.layout = load_module("beiming_wps_layout_windows_test", "validate_feasibility_word_layout.py")

    def test_windows_identity_uses_documented_prog_id(self) -> None:
        with tempfile.TemporaryDirectory(prefix="beiming-wps-win-") as tmp:
            executable = Path(tmp) / "wps.exe"
            executable.write_bytes(b"wps-test-executable")
            response = json.dumps(
                {
                    "platform": "Windows",
                    "automation_prog_id": "kwps.application",
                    "application_name": "WPS Writer",
                    "version": "12.1",
                    "build": "1",
                    "installation_path": tmp,
                }
            )
            with mock.patch.object(self.exporter, "run_windows_powershell", return_value=response) as runner:
                identity = self.exporter.windows_wps_automation("identity")
            source, env = runner.call_args.args
            self.assertIn('New-Object -ComObject "kwps.application"', source)
            self.assertNotIn("ExportAsFixedFormat", source)
            self.assertEqual(env, {})
            self.assertEqual(identity["executable_path"], str(executable.resolve()))
            self.assertEqual(identity["executable_sha256"], hashlib.sha256(executable.read_bytes()).hexdigest())

    def test_windows_export_uses_pdf_format_17_and_environment_paths(self) -> None:
        response = json.dumps(
            {
                "platform": "Windows",
                "automation_prog_id": "kwps.application",
                "application_name": "WPS Writer",
                "version": "12.1",
                "build": "1",
                "installation_path": "",
            }
        )
        docx = Path("C:/Users/Test User/中文目录/input.docx")
        pdf = Path("C:/Users/Test User/中文目录/output.pdf")
        with mock.patch.object(self.exporter, "run_windows_powershell", return_value=response) as runner:
            self.exporter.windows_wps_automation("export", docx, pdf)
        source, env = runner.call_args.args
        self.assertIn("ExportAsFixedFormat($env:BEIMING_WPS_PDF, 17)", source)
        self.assertEqual(env["BEIMING_WPS_DOCX"], str(docx))
        self.assertEqual(env["BEIMING_WPS_PDF"], str(pdf))

    def test_platform_dispatches_to_windows_identity(self) -> None:
        expected = {"platform": "Windows", "automation_prog_id": "kwps.application"}
        with mock.patch.object(self.exporter.platform, "system", return_value="Windows"), mock.patch.object(
            self.exporter, "windows_wps_automation", return_value=expected
        ) as automation:
            actual = self.exporter.wps_identity()
        self.assertEqual(actual, expected)
        automation.assert_called_once_with("identity")

    def test_windows_selftest_receipt_uses_windows_export_method(self) -> None:
        with tempfile.TemporaryDirectory(prefix="beiming-wps-win-receipt-") as tmp:
            root = Path(tmp)
            docx = root / "candidate.docx"
            pdf = root / "candidate.pdf"
            receipt = root / "receipt.json"
            docx.write_bytes(b"docx")
            pdf.write_bytes(b"pdf")
            with mock.patch.object(self.layout.platform, "system", return_value="Windows"), mock.patch.object(
                self.layout,
                "current_wps_application_identity",
                return_value={"platform": "Windows", "automation_prog_id": "kwps.application"},
            ):
                self.layout.write_selftest_export_receipt(receipt, docx, pdf)
            payload = json.loads(receipt.read_text(encoding="utf-8"))
            self.assertEqual(payload["export_method"], "wps_windows_com_controlled_fresh_working_copy")


if __name__ == "__main__":
    unittest.main()
