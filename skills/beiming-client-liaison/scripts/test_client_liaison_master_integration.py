#!/usr/bin/env python3
"""Integration tests for client-liaison evidence in the shared master gate."""

from __future__ import annotations

import importlib.util
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MODE_VALIDATOR = ROOT / "beiming-writing" / "scripts" / "validate_mode_isolation.py"
SPEC = importlib.util.spec_from_file_location("beiming_mode_isolation", MODE_VALIDATOR)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ClientLiaisonMasterGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory(prefix="liaison-master-gate-")
        self.tmp = Path(self.tempdir.name)
        self.packet_path = Path(__file__).resolve().parent / "fixtures" / "normal_pre_call_valid.json"
        validator = Path(__file__).resolve().parent / "validate_client_liaison.py"
        result = subprocess.run(
            [sys.executable, str(validator), "--input", str(self.packet_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.validator_report = json.loads(result.stdout)
        self.report_path = self.tmp / "validator-report.json"
        self.report_path.write_text(
            json.dumps(self.validator_report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    @staticmethod
    def sha256(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def base_payload(self) -> dict:
        return {
            "document_type": "business_plan",
            "decision_mode": "competition_judging",
            "fixture_kind": "master_regression",
            "master_contract_read": True,
            "project_regression_register_complete": True,
            "full_document_scanned": True,
            "docx_generation_requested": False,
            "release_requested": False,
            "new_user_feedback": False,
            "author_self_check_used_as_independent_review": False,
            "client_liaison_packet_requested": True,
            "client_liaison_validator_report_complete": True,
            "client_liaison_gate_statuses": dict(self.validator_report["gates"]),
            "client_liaison_packet_path": str(self.packet_path),
            "client_liaison_validator_report_path": str(self.report_path),
            "client_liaison_packet_sha256": self.sha256(self.packet_path),
            "client_liaison_report_packet_sha256": self.validator_report["input_sha256"],
            "client_liaison_validator_report_sha256": self.sha256(self.report_path),
            "current_feedback_revision": 3,
            "client_liaison_feedback_revision": 3,
            "client_liaison_report_feedback_revision": 3,
            "client_liaison_automation_actions": [],
        }

    def test_missing_validator_report_fails_master_gate(self) -> None:
        payload = self.base_payload()
        payload["client_liaison_validator_report_complete"] = False
        result = MODULE.master_regression_gate(payload)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(result["details"]["signals"]["client_liaison_validator_report_missing"])

    def test_all_liaison_gates_and_bindings_pass_master_gate(self) -> None:
        result = MODULE.master_regression_gate(self.base_payload())
        self.assertEqual(result["status"], "PASS")

    def test_one_failed_liaison_gate_fails_master_gate(self) -> None:
        payload = self.base_payload()
        payload["client_liaison_gate_statuses"]["PRE_CALL_RESEARCH_FIT"] = "FAIL"
        result = MODULE.master_regression_gate(payload)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("PRE_CALL_RESEARCH_FIT", result["details"]["client_liaison_status_failures"])

    def test_missing_output_gate_fails_master_gate(self) -> None:
        payload = self.base_payload()
        del payload["client_liaison_gate_statuses"]["CLIENT_LIAISON_OUTPUT_FIT"]
        result = MODULE.master_regression_gate(payload)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("CLIENT_LIAISON_OUTPUT_FIT", result["details"]["client_liaison_status_failures"])

    def test_stale_packet_binding_fails_master_gate(self) -> None:
        payload = self.base_payload()
        payload["client_liaison_report_packet_sha256"] = "b" * 64
        result = MODULE.master_regression_gate(payload)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(result["details"]["signals"]["client_liaison_packet_binding_mismatch"])

    def test_external_action_fails_master_gate(self) -> None:
        payload = self.base_payload()
        payload["client_liaison_automation_actions"] = ["send_message_to_client"]
        result = MODULE.master_regression_gate(payload)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(result["details"]["signals"]["client_liaison_external_action_present"])

    def test_missing_packet_path_fails_master_gate(self) -> None:
        payload = self.base_payload()
        payload["client_liaison_packet_path"] = str(self.tmp / "missing-packet.json")
        result = MODULE.master_regression_gate(payload)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(result["details"]["signals"]["client_liaison_packet_path_missing"])

    def test_non_hex_declared_hash_fails_master_gate(self) -> None:
        payload = self.base_payload()
        payload["client_liaison_packet_sha256"] = "z" * 64
        payload["client_liaison_report_packet_sha256"] = "z" * 64
        result = MODULE.master_regression_gate(payload)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(result["details"]["signals"]["client_liaison_packet_hash_mismatch"])

    def test_report_content_bound_to_other_packet_fails_master_gate(self) -> None:
        report = dict(self.validator_report)
        report["input_sha256"] = "b" * 64
        self.report_path.write_text(json.dumps(report), encoding="utf-8")
        payload = self.base_payload()
        payload["client_liaison_validator_report_sha256"] = self.sha256(self.report_path)
        result = MODULE.master_regression_gate(payload)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(result["details"]["signals"]["client_liaison_report_content_mismatch"])

    def test_report_file_hash_mismatch_fails_master_gate(self) -> None:
        payload = self.base_payload()
        payload["client_liaison_validator_report_sha256"] = "b" * 64
        result = MODULE.master_regression_gate(payload)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(result["details"]["signals"]["client_liaison_report_hash_mismatch"])


if __name__ == "__main__":
    unittest.main()
