from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from argparse import Namespace
from unittest import mock


SKILL_ROOT = Path(__file__).resolve().parents[1]
CLI = SKILL_ROOT / "scripts" / "gordenctl.py"
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from gorden_incremental.cli import (  # noqa: E402
    _assert_host_runtime_binding,
    _assert_native_operation_binding,
    _assert_approved_capabilities,
    _capability_record,
    _load_user_acceptance_evidence,
    _register_control_path,
    command_apply_patch,
    command_init,
    command_inspect,
    command_next,
    command_record_acceptance,
    command_run,
    command_validate,
)
from gorden_incremental.io_utils import CoreError, state_dir  # noqa: E402
from gorden_incremental.ledger import GATES  # noqa: E402
from gorden_incremental.native_compare import validate_native_snapshot  # noqa: E402
from gorden_incremental import hosts as host_controller  # noqa: E402
from gorden_incremental.security import sha256_file  # noqa: E402
from gorden_incremental.state import create_state, inspect_and_update, load_state, save_state  # noqa: E402


def make_pptx(path: Path) -> None:
    content_types = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/></Types>'
    rels = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/></Relationships>'
    presentation = '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>'
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("ppt/presentation.xml", presentation)
        archive.writestr("ppt/slides/slide1.xml", '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree/></p:cSld></p:sld>')


CAPABILITY = "d" * 64
BACKEND = {"wps": "gorden.wpscli.kexecutor-wpp.v1", "powerpoint": "gorden.powerpoint.applescript-ppam.v1"}
FUNCTIONAL_EVIDENCE = {"wps": "e" * 64, "powerpoint": "f" * 64}
FUNCTIONAL_SCHEMA = {
    "wps": "wps_functional_evidence.v1",
    "powerpoint": "powerpoint_functional_evidence.v1",
}
FUNCTIONAL_SUITE = {"wps": "wps-full-fixture-v1", "powerpoint": "powerpoint-full-fixture-v1"}


def fake_doctor() -> dict:
    return {
        "schema_version": "gorden.doctor.v1",
        "status": "passed",
        "adapters": {
            host: {
                "host": host,
                "backend_id": BACKEND[host],
                "status": "ready",
                "host_version": "fixture-1",
                "capability_fingerprint": CAPABILITY,
                "runtime_ready": True,
                "functional_capabilities_verified": True,
                "functional_evidence_sha256": FUNCTIONAL_EVIDENCE[host],
                "functional_evidence_schema_version": FUNCTIONAL_SCHEMA[host],
                "functional_evidence_suite_id": FUNCTIONAL_SUITE[host],
                **({"framing_verified": True, "fixture_run_gate_passed": True} if host == "wps" else {}),
            }
            for host in ("wps", "powerpoint")
        },
    }


def approve_state(state: dict) -> None:
    state["approved_host_capabilities"] = {
        host: {
            "backend_id": BACKEND[host],
            "capability_fingerprint": CAPABILITY,
            "host_version": "fixture-1",
            "approved_at": "2026-08-12T00:00:00+08:00",
            "doctor_status": "ready",
            "runtime_ready": True,
            "functional_capabilities_verified": True,
            "functional_evidence_sha256": FUNCTIONAL_EVIDENCE[host],
            "functional_evidence_schema_version": FUNCTIONAL_SCHEMA[host],
            "functional_evidence_suite_id": FUNCTIONAL_SUITE[host],
            "framing_verified": True if host == "wps" else None,
            "fixture_run_gate_passed": True if host == "wps" else None,
        }
        for host in ("wps", "powerpoint")
    }


def native_snapshot(host: str, digest: str) -> dict:
    return {
        "schema_version": "native_snapshot.v1",
        "host": host,
        "backend_id": BACKEND[host],
        "status": "passed",
        "pptx_sha256": digest,
        "host_version": "fixture-1",
        "capability_fingerprint": CAPABILITY,
        "runtime_ready": True,
        "functional_capabilities_verified": True,
        "functional_evidence_sha256": FUNCTIONAL_EVIDENCE[host],
        "functional_evidence_schema_version": FUNCTIONAL_SCHEMA[host],
        "functional_evidence_suite_id": FUNCTIONAL_SUITE[host],
        **({"framing_verified": True, "fixture_run_gate_passed": True} if host == "wps" else {}),
        "unsupported_critical": [],
        "slides": [{
            "page": 1,
            "width_emu": 12_192_000,
            "height_emu": 6_858_000,
            "shapes": [{
                "name": "Title",
                "shape_type": 1,
                "geometry": {"x_emu": 0, "y_emu": 0, "width_emu": 1_270_000, "height_emu": 635_000, "rotation_deg": 0},
                "visible": True,
                "z_order": 1,
                "text": {
                    "content": "Title",
                    "runs": [{"text": "Title", "font_family": "Aptos", "font_size_pt": 24, "bold": False, "italic": False, "color_rgb": [0, 0, 0]}],
                    "uniform_font": {"family": "Aptos", "size_pt": 24, "bold": False, "italic": False},
                },
                "fill": {"visible": True, "type": 1, "color_rgb": [255, 255, 255], "transparency_percent": 0},
                "line": {"color_rgb": [0, 0, 0], "transparency_percent": 0, "weight_pt": 1},
                "picture": {"crop_points": "not_applicable"},
                "media": {
                    "type": "not_applicable",
                    "file_name": "not_applicable",
                    "linked": "not_applicable",
                    "embedded": "not_applicable",
                },
                "group": {"is_child": False, "parent": "not_applicable", "children_count": "not_applicable"},
                "fingerprint": "f" * 64,
            }],
        }],
    }


class CLITests(unittest.TestCase):
    def test_native_operation_binding_must_be_producer_owned_at_both_levels(self) -> None:
        state: dict = {}
        approve_state(state)
        for host in ("wps", "powerpoint"):
            approved = state["approved_host_capabilities"][host]
            snapshot = native_snapshot(host, "a" * 64)
            result = {
                "host": host,
                "status": "passed",
                "snapshot": snapshot,
                **{
                    field: snapshot[field]
                    for field in (
                        "backend_id", "capability_fingerprint", "host_version",
                        "runtime_ready", "functional_capabilities_verified",
                        "functional_evidence_sha256",
                        "functional_evidence_schema_version",
                        "functional_evidence_suite_id",
                    )
                },
                **({
                    "framing_verified": True,
                    "fixture_run_gate_passed": True,
                } if host == "wps" else {}),
            }
            _assert_native_operation_binding(
                host,
                result,
                approved=approved,
                require_snapshot_binding=True,
            )

            missing_outer = json.loads(json.dumps(result))
            missing_outer.pop("functional_evidence_sha256")
            with self.assertRaises(CoreError) as context:
                _assert_native_operation_binding(
                    host,
                    missing_outer,
                    approved=approved,
                    require_snapshot_binding=True,
                )
            self.assertEqual(context.exception.code, "host_operation_binding_mismatch")

            mismatched_inner = json.loads(json.dumps(result))
            mismatched_inner["snapshot"]["backend_id"] = "wrong-backend"
            with self.assertRaises(CoreError) as context:
                _assert_native_operation_binding(
                    host,
                    mismatched_inner,
                    approved=approved,
                    require_snapshot_binding=True,
                )
            self.assertEqual(
                context.exception.code,
                "native_snapshot_runtime_binding_mismatch",
            )

    def test_control_binding_rejects_design_overlap_and_unmasks_changed_content(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            layout = root / "layout.json"
            layout.write_text('{"layout":"v1"}', encoding="utf-8")
            make_pptx(pptx)
            state = create_state(run_root=root, source_pptx=pptx)
            layout.write_text('{"schema_version":"ppt_patch.v1"}', encoding="utf-8")
            with self.assertRaises(CoreError) as context:
                _register_control_path(root, state, layout)
            self.assertEqual(context.exception.code, "control_path_conflicts_with_input")
            layout.write_text('{"layout":"v1"}', encoding="utf-8")

            control = root / "dual-host-b9.json"
            control.write_text('{"schema_version":"gorden.dual_host_b9.v1"}', encoding="utf-8")
            inspect_and_update(root, state)
            _register_control_path(root, state, control)
            self.assertEqual(inspect_and_update(root, state)["status"], "no_change")
            control.write_text('{"design":"now-production-input"}', encoding="utf-8")
            result = inspect_and_update(root, state)
            self.assertEqual(result["status"], "changed")
            self.assertTrue(any(item["path_key"].endswith("dual-host-b9.json") for item in result["changes"]))

    def test_native_snapshot_rejects_empty_critical_objects_and_inconsistent_runs(self) -> None:
        digest = "a" * 64
        empty_fill = native_snapshot("wps", digest)
        empty_fill["slides"][0]["shapes"][0]["fill"] = {}
        with self.assertRaises(CoreError) as context:
            validate_native_snapshot(empty_fill, host="wps", expected_sha256=digest, expected_pages=[1])
        self.assertIn(context.exception.code, {"native_snapshot_unsupported", "invalid_native_snapshot"})

        inconsistent = native_snapshot("wps", digest)
        inconsistent["slides"][0]["shapes"][0]["text"]["runs"][0]["text"] = "Different"
        with self.assertRaises(CoreError) as context:
            validate_native_snapshot(inconsistent, host="wps", expected_sha256=digest, expected_pages=[1])
        self.assertEqual(context.exception.code, "invalid_native_snapshot")

        boolean_fill_type = native_snapshot("wps", digest)
        boolean_fill_type["slides"][0]["shapes"][0]["fill"]["type"] = True
        with self.assertRaises(CoreError) as context:
            validate_native_snapshot(boolean_fill_type, host="wps", expected_sha256=digest, expected_pages=[1])
        self.assertEqual(context.exception.code, "invalid_native_snapshot")

        missing_group = native_snapshot("wps", digest)
        missing_group["slides"][0]["shapes"][0]["group"] = {
            "is_child": True,
            "parent": "Missing Group",
            "children_count": "not_applicable",
        }
        with self.assertRaises(CoreError) as context:
            validate_native_snapshot(missing_group, host="wps", expected_sha256=digest, expected_pages=[1])
        self.assertEqual(context.exception.code, "invalid_native_group_parent")

    def test_acceptance_rejects_negated_or_questioned_merge_language(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            state = create_state(run_root=root, source_pptx=pptx)
            digest = state["current_candidate"]["sha256"]
            for index, statement in enumerate((
                "我现在不能确认，但可以进入最终合并",
                "这个版本可以进入最终合并吗？",
                "不可以进入最终合并",
                "如果没问题，可以进入最终合并",
                "修改后应该可以进入最终合并",
            )):
                evidence = root / f"acceptance-{index}.json"
                evidence.write_text(json.dumps({
                    "schema_version": "gorden.user_acceptance.v1",
                    "candidate_sha256": digest,
                    "accepted": True,
                    "actor": "user",
                    "recorded_from": "direct_user_message",
                    "source_reference": f"fixture-{index}",
                    "user_statement": statement,
                }), encoding="utf-8")
                with self.assertRaises(CoreError) as context:
                    _load_user_acceptance_evidence(
                        root,
                        state,
                        path_value=str(evidence),
                        candidate_sha256=digest,
                        statement_override=None,
                    )
                self.assertEqual(context.exception.code, "ambiguous_user_acceptance")

    def test_acceptance_allows_each_documented_direct_merge_authorization(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            state = create_state(run_root=root, source_pptx=pptx)
            digest = state["current_candidate"]["sha256"]
            statements = (
                "我确认这一版可以进入最终合并",
                "我允许进入最终合并",
                "我同意进入最终合并",
            )
            for index, statement in enumerate(statements):
                evidence = root / f"positive-acceptance-{index}.json"
                evidence.write_text(json.dumps({
                    "schema_version": "gorden.user_acceptance.v1",
                    "candidate_sha256": digest,
                    "accepted": True,
                    "actor": "user",
                    "recorded_from": "direct_user_message",
                    "source_reference": f"positive-fixture-{index}",
                    "user_statement": statement,
                }), encoding="utf-8")
                _, _, loaded_statement, _ = _load_user_acceptance_evidence(
                    root,
                    state,
                    path_value=str(evidence),
                    candidate_sha256=digest,
                    statement_override=None,
                )
                self.assertEqual(loaded_statement, statement)

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, check=False)

    def test_init_next_and_reinit_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            ledger = root / "task_ledger" / "page_status"
            root.mkdir()
            ledger.mkdir(parents=True)
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            stages = {f"B{index}": "passed" for index in range(10)}
            (ledger / "page-01.json").write_text(json.dumps({"page": 1, "b0_b9": stages}), encoding="utf-8")
            first = self.run_cli(
                "init", "--run-root", str(root), "--pptx", str(pptx), "--ledger-dir", str(ledger),
                "--authoring-host", "wps", "--validation-hosts", "wps,powerpoint",
            )
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            result = json.loads(first.stdout)
            self.assertEqual(result["status"], "initialized")
            next_path = root / ".gorden-incremental" / "next_action.json"
            self.assertTrue(next_path.exists())
            self.assertLessEqual(next_path.stat().st_size, 2048)
            second = self.run_cli("next", "--run-root", str(root), "--compact")
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            again = self.run_cli("init", "--run-root", str(root), "--pptx", str(pptx))
            self.assertEqual(again.returncode, 3)
            self.assertEqual(json.loads(again.stdout)["error"]["code"], "state_already_initialized")

    def test_init_never_implicitly_approves_a_ready_host_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            ledger = root / "task_ledger" / "page_status"
            ledger.mkdir(parents=True)
            (ledger / "page-01.json").write_text(json.dumps({
                "page": 1,
                "b_stages": {gate: "passed" for gate in GATES},
            }), encoding="utf-8")
            args = Namespace(
                run_root=str(root),
                pptx=str(pptx),
                project_root=None,
                ledger_dir=str(ledger),
                write_host="wps",
                validation_hosts="wps,powerpoint",
            )
            with mock.patch("gorden_incremental.cli.core_doctor", return_value=fake_doctor()) as doctor:
                code, _ = command_init(args)
            self.assertEqual(code, 0)
            doctor.assert_not_called()
            state = load_state(root)
            self.assertNotIn("approved_host_capabilities", state)
            next_action = json.loads(
                (state_dir(root) / "next_action.json").read_text(encoding="utf-8")
            )
            self.assertEqual(next_action["action"], "approve_host_capabilities")
            with self.assertRaises(CoreError) as context:
                _assert_approved_capabilities(root, state, ["wps"])
            self.assertEqual(context.exception.code, "host_capability_not_approved")

    def test_core_doctor_requires_fixture_backed_runtime_readiness(self) -> None:
        ready = fake_doctor()["adapters"]
        static_only = json.loads(json.dumps(ready))
        static_only["powerpoint"].update({
            "runtime_ready": False,
            "functional_capabilities_verified": False,
            "functional_evidence_sha256": None,
            "functional_evidence_schema_version": None,
            "functional_evidence_suite_id": None,
        })

        with mock.patch.object(
            host_controller,
            "_app_info",
            side_effect=lambda path: {"path": str(path), "installed": True},
        ), mock.patch.object(
            host_controller,
            "call_doctor",
            side_effect=lambda host, run_root=None: static_only[host],
        ):
            blocked = host_controller.core_doctor()
        self.assertEqual(blocked["status"], "blocked")
        self.assertEqual(
            blocked["host_runtime_ready"],
            {"wps": True, "powerpoint": False},
        )

        with mock.patch.object(
            host_controller,
            "_app_info",
            side_effect=lambda path: {"path": str(path), "installed": True},
        ), mock.patch.object(
            host_controller,
            "call_doctor",
            side_effect=lambda host, run_root=None: ready[host],
        ):
            passed = host_controller.core_doctor()
        self.assertEqual(passed["status"], "passed")
        self.assertTrue(all(passed["host_runtime_ready"].values()))

    def test_runtime_binding_requires_declared_host_and_office_version(self) -> None:
        malformed = fake_doctor()
        malformed["adapters"]["powerpoint"]["host_version"] = None
        with self.assertRaises(CoreError) as context:
            _capability_record(malformed)
        self.assertEqual(context.exception.code, "host_version_missing")

        state: dict = {}
        approve_state(state)
        current = fake_doctor()["adapters"]["wps"]
        current["host"] = "powerpoint"
        with self.assertRaises(CoreError) as context:
            _assert_host_runtime_binding(
                "wps",
                approved=state["approved_host_capabilities"]["wps"],
                current=current,
            )
        self.assertEqual(context.exception.code, "host_identity_mismatch")

    def test_init_rejects_macro_enabled_extension(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            pptm = root / "deck.pptm"
            make_pptx(pptm)
            result = self.run_cli("init", "--run-root", str(root), "--pptx", str(pptm))
            self.assertEqual(result.returncode, 4)
            self.assertEqual(json.loads(result.stdout)["status"], "unsafe")

    def test_apply_patch_accepts_adapter_output_path_and_versions_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "run"
            ledger = root / "task_ledger" / "page_status"
            root.mkdir()
            ledger.mkdir(parents=True)
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            (ledger / "page-01.json").write_text(json.dumps({"page": 1, "b_stages": {gate: "passed" for gate in GATES}}), encoding="utf-8")
            state_dir(root, create=True)
            state = create_state(run_root=root, source_pptx=pptx, ledger_dir=ledger)
            approve_state(state)
            save_state(root, state)
            digest = sha256_file(pptx)
            patch_path = root / "ppt_patch.v1.json"
            patch_path.write_text(json.dumps({
                "schema_version": "ppt_patch.v1", "input_sha256": digest,
                "operations": [{"op": "set_text", "page": 1, "target": {"name": "Title"}, "expected_before_hash": "b" * 64, "text": "新标题"}],
            }), encoding="utf-8")

            def fake_apply(host: str, *, source_pptx: Path, patch: dict, run_root: Path) -> dict:
                output = run_root / ".gorden-incremental" / "work" / host / "adapter-output.pptx"
                output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with zipfile.ZipFile(source_pptx, "r") as source_zip, zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as output_zip:
                    for item in source_zip.infolist():
                        output_zip.writestr(item, source_zip.read(item.filename))
                    output_zip.writestr("docProps/custom.xml", "<changed/>")
                return {
                    "schema_version": "fake.v1", "host": host, "status": "applied",
                    "backend_id": BACKEND[host],
                    "host_version": "fixture-1", "capability_fingerprint": CAPABILITY,
                    "runtime_ready": True, "functional_capabilities_verified": True,
                    "functional_evidence_sha256": FUNCTIONAL_EVIDENCE[host],
                    "functional_evidence_schema_version": FUNCTIONAL_SCHEMA[host],
                    "functional_evidence_suite_id": FUNCTIONAL_SUITE[host],
                    **({"framing_verified": True, "fixture_run_gate_passed": True} if host == "wps" else {}),
                    "source_sha256_before": sha256_file(source_pptx),
                    "output_path": str(output), "output_sha256": sha256_file(output),
                    "applied_operations": len(patch["operations"]),
                }

            args = Namespace(run_root=str(root), patch=str(patch_path), source=None, host="wps")
            with mock.patch("gorden_incremental.cli.call_apply_patch", side_effect=fake_apply), mock.patch(
                "gorden_incremental.cli.core_doctor", return_value=fake_doctor(),
            ) as doctor_mock:
                code, result = command_apply_patch(args)
            self.assertEqual(doctor_mock.call_count, 3)
            self.assertEqual(code, 0)
            self.assertEqual(result["status"], "passed")
            self.assertTrue(Path(result["candidate_path"]).exists())
            self.assertNotEqual(Path(result["candidate_path"]), pptx)
            self.assertEqual(sha256_file(pptx), digest)
            updated = load_state(root)
            self.assertEqual(len(updated["version_chain"]), 2)
            self.assertIn("/.gorden-incremental/versions/", updated["version_chain"][1]["path"])
            self.assertEqual(updated["version_chain"][1]["candidate_path"], result["candidate_path"])
            self.assertEqual(sha256_file(Path(updated["version_chain"][1]["path"])), result["candidate_sha256"])
            self.assertEqual(updated["pages"]["1"]["gates"]["B6"]["status"], "pending")
            self.assertEqual(updated["automation"]["fix_rounds"], 1)
            with self.assertRaises(CoreError) as context:
                command_apply_patch(Namespace(
                    run_root=str(root),
                    patch=str(patch_path),
                    source=updated["version_chain"][0]["path"],
                    host="wps",
                ))
            self.assertEqual(context.exception.code, "historical_patch_source_denied")

    def test_blocked_patch_persists_host_drift_and_revokes_merge_closure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            state_dir(root, create=True)
            state = create_state(run_root=root, source_pptx=pptx)
            approve_state(state)
            digest = sha256_file(pptx)
            acceptance = root / "accepted.json"
            acceptance.write_text("{}", encoding="utf-8")
            for page in state["pages"].values():
                for gate in GATES:
                    page["gates"][gate] = {
                        "status": "passed",
                        "candidate_sha256": digest,
                    }
            state["hosts"] = {
                host: {"status": "passed", "candidate_sha256": digest}
                for host in ("wps", "powerpoint")
            }
            state["cross_host"] = {"status": "passed", "candidate_sha256": digest}
            state["technical_b9"] = {"status": "passed", "candidate_sha256": digest}
            state["ready_for_user_acceptance"] = True
            state["user_acceptance"] = {
                "status": "accepted",
                "candidate_sha256": digest,
                "evidence": {
                    "path": str(acceptance),
                    "sha256": sha256_file(acceptance),
                },
                "page_status_artifacts": [],
            }
            state["allowed_for_final_merge"] = True
            save_state(root, state)

            patch_path = root / "ppt_patch.v1.json"
            patch_path.write_text(json.dumps({
                "schema_version": "ppt_patch.v1",
                "input_sha256": digest,
                "operations": [{
                    "op": "set_text", "page": 1,
                    "target": {"name": "Title"},
                    "expected_before_hash": "b" * 64,
                    "text": "blocked",
                }],
            }), encoding="utf-8")
            changed_doctor = fake_doctor()
            changed_doctor["adapters"]["wps"]["functional_evidence_sha256"] = "a" * 64
            blocked_result = {
                "schema_version": "native_apply.v1",
                "host": "wps",
                "status": "blocked",
                "blockers": [{"code": "fixture_block", "message": "blocked"}],
            }
            args = Namespace(
                run_root=str(root), patch=str(patch_path), source=None, host="wps",
            )
            with mock.patch(
                "gorden_incremental.cli._inspect_locked",
                return_value=({"status": "no_change", "changes": []}, {}),
            ), mock.patch(
                "gorden_incremental.cli.call_apply_patch",
                return_value=blocked_result,
            ), mock.patch(
                "gorden_incremental.cli.core_doctor",
                side_effect=[fake_doctor(), changed_doctor],
            ):
                with self.assertRaises(CoreError) as context:
                    command_apply_patch(args)
            self.assertEqual(context.exception.code, "host_functional_evidence_changed")
            persisted = load_state(root)
            self.assertFalse(persisted["allowed_for_final_merge"])
            self.assertFalse(persisted["ready_for_user_acceptance"])
            self.assertEqual(persisted["technical_b9"]["status"], "pending")
            self.assertEqual(persisted["user_acceptance"]["status"], "pending")
            self.assertEqual(
                persisted["user_acceptance"]["invalidated_by"],
                "host_functional_evidence_changed",
            )

    def test_fix_round_limit_blocks_patch_but_not_inspection(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            state_dir(root, create=True)
            state = create_state(run_root=root, source_pptx=pptx)
            state["automation"]["fix_rounds"] = 3
            save_state(root, state)

            inspect_code, inspect_result = command_inspect(Namespace(run_root=str(root)))
            self.assertEqual(inspect_code, 0)
            self.assertIn(inspect_result["status"], {"changed", "no_change"})

            patch_path = root / "ppt_patch.v1.json"
            patch_path.write_text(json.dumps({
                "schema_version": "ppt_patch.v1",
                "input_sha256": sha256_file(pptx),
                "operations": [{
                    "op": "set_text", "page": 1, "target": {"name": "Title"},
                    "expected_before_hash": "b" * 64, "text": "blocked",
                }],
            }), encoding="utf-8")
            with self.assertRaises(CoreError) as context:
                command_apply_patch(Namespace(run_root=str(root), patch=str(patch_path), source=None, host="wps"))
            self.assertEqual(context.exception.code, "max_fix_rounds_reached")

    def test_dual_host_validation_and_explicit_acceptance_enable_permission_without_merging(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "run"
            ledger = root / "task_ledger" / "page_status"
            root.mkdir()
            ledger.mkdir(parents=True)
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            reference = root / "source_pages" / "page-01.png"
            reference.parent.mkdir()
            reference.write_bytes(b"fixture-visual-reference")
            (ledger / "page-01.json").write_text(json.dumps({"page": 1, "b_stages": {gate: "passed" for gate in GATES}}), encoding="utf-8")
            invalid_second = root / "invalid-page-status.json"
            invalid_second.write_text("[]", encoding="utf-8")
            state_dir(root, create=True)
            state = create_state(run_root=root, source_pptx=pptx, ledger_dir=ledger)
            approve_state(state)
            save_state(root, state)
            digest = sha256_file(pptx)

            preview_paths = {}
            native_fixture = state_dir(root, create=True) / "native" / "fixture"
            native_fixture.mkdir(parents=True, exist_ok=True)
            for host in ("wps", "powerpoint"):
                preview = native_fixture / f"{host}-preview.pdf"
                preview.write_bytes(f"{host}-preview".encode())
                preview_paths[host] = preview

            def fake_validate(host: str, *, pptx_path: Path, run_root: Path, b9_evidence: dict | None, pages: list[int]) -> dict:
                self.assertEqual(pages, [1])
                return {
                    "schema_version": "native_validation.v1", "host": host,
                    "backend_id": BACKEND[host],
                    "status": "passed" if b9_evidence else "blocked",
                    "pptx_sha256": sha256_file(pptx_path),
                    "host_version": "fixture-1", "capability_fingerprint": CAPABILITY,
                    "runtime_ready": True, "functional_capabilities_verified": True,
                    "functional_evidence_sha256": FUNCTIONAL_EVIDENCE[host],
                    "functional_evidence_schema_version": FUNCTIONAL_SCHEMA[host],
                    "functional_evidence_suite_id": FUNCTIONAL_SUITE[host],
                    **({"framing_verified": True, "fixture_run_gate_passed": True} if host == "wps" else {}),
                    "preview_path": str(preview_paths[host]),
                    "preview_sha256": sha256_file(preview_paths[host]),
                    "snapshot": native_snapshot(host, digest),
                    "b9_evidence": b9_evidence,
                    "blockers": [] if b9_evidence else [{"code": "b9_evidence_required", "message": "B9 evidence is required"}],
                }

            first_args = Namespace(run_root=str(root), pptx=None, hosts="wps,powerpoint", b9_evidence=None)
            with mock.patch("gorden_incremental.cli.call_validate", side_effect=fake_validate), mock.patch("gorden_incremental.cli.core_doctor", return_value=fake_doctor()):
                first_code, first_result = command_validate(first_args)
            self.assertEqual(first_code, 3)
            self.assertFalse(first_result["ready_for_user_acceptance"])

            evidence_dir = state_dir(root, create=True) / "evidence"
            evidence_dir.mkdir(mode=0o700, exist_ok=True)
            reference_record = {"path": str(reference), "sha256": sha256_file(reference)}
            host_evidence = {}
            for host in ("wps", "powerpoint"):
                preview = preview_paths[host]
                preview_sha = sha256_file(preview)
                report = evidence_dir / f"{host}-b9-report.json"
                report.write_text(json.dumps({
                    "schema_version": "gorden.host_b9_report.v1",
                    "host": host,
                    "status": "passed",
                    "candidate_sha256": digest,
                    "preview_sha256": preview_sha,
                    "checks": {"source_to_preview": "passed", "text": "passed", "crop": "passed", "layout": "passed"},
                    "reference_artifacts": [reference_record],
                }), encoding="utf-8")
                host_evidence[host] = {
                    "host": host,
                    "status": "passed",
                    "candidate_sha256": digest,
                    "preview_path": str(preview),
                    "preview_sha256": preview_sha,
                    "comparison_report_path": str(report),
                    "comparison_report_sha256": sha256_file(report),
                    "reviewer": {"kind": "gorden_visual_qa", "id": f"fixture-{host}"},
                    "checks": {"source_to_preview": "passed", "text": "passed", "crop": "passed", "layout": "passed"},
                }
            b9 = evidence_dir / "dual-host-b9.json"
            b9.write_text(json.dumps({
                "schema_version": "gorden.dual_host_b9.v1",
                "candidate_sha256": digest,
                "hosts": host_evidence,
            }), encoding="utf-8")

            wrong_preview = evidence_dir / "caller-supplied-wps-preview.pdf"
            wrong_preview.write_bytes(b"not-the-controller-preview")
            wrong_preview_sha = sha256_file(wrong_preview)
            wrong_report = evidence_dir / "wrong-wps-b9-report.json"
            wrong_report.write_text(json.dumps({
                "schema_version": "gorden.host_b9_report.v1",
                "host": "wps",
                "status": "passed",
                "candidate_sha256": digest,
                "preview_sha256": wrong_preview_sha,
            }), encoding="utf-8")
            wrong_hosts = json.loads(json.dumps(host_evidence))
            wrong_hosts["wps"].update({
                "preview_path": str(wrong_preview),
                "preview_sha256": wrong_preview_sha,
                "comparison_report_path": str(wrong_report),
                "comparison_report_sha256": sha256_file(wrong_report),
            })
            wrong_b9 = evidence_dir / "wrong-dual-host-b9.json"
            wrong_b9.write_text(json.dumps({
                "schema_version": "gorden.dual_host_b9.v1",
                "candidate_sha256": digest,
                "hosts": wrong_hosts,
            }), encoding="utf-8")
            with self.assertRaises(CoreError) as context:
                command_validate(Namespace(
                    run_root=str(root), pptx=None, hosts="wps,powerpoint", b9_evidence=str(wrong_b9),
                ))
            self.assertEqual(context.exception.code, "b9_preview_not_controller_bound")

            args = Namespace(run_root=str(root), pptx=None, hosts="wps,powerpoint", b9_evidence=str(b9))
            with mock.patch("gorden_incremental.cli.call_validate", side_effect=fake_validate), mock.patch(
                "gorden_incremental.cli.core_doctor", return_value=fake_doctor(),
            ) as closure_doctor:
                code, result = command_validate(args)
            self.assertGreaterEqual(closure_doctor.call_count, 3)
            self.assertEqual(code, 0)
            self.assertTrue(result["ready_for_user_acceptance"])
            self.assertFalse(result["allowed_for_final_merge"])

            native_call = mock.Mock(side_effect=AssertionError("unchanged ready run must not call a host"))
            with mock.patch("gorden_incremental.cli.call_validate", native_call), mock.patch(
                "gorden_incremental.cli.core_doctor", return_value=fake_doctor(),
            ):
                noop_code, noop = command_run(Namespace(
                    run_root=str(root), until="user-acceptance", b9_evidence=None,
                ))
            self.assertEqual(noop_code, 0)
            self.assertEqual(noop["status"], "no_op")
            self.assertEqual(noop["model_calls"], 0)
            self.assertEqual(noop["token_usage"], {"input": 0, "output": 0})
            native_call.assert_not_called()
            self.assertEqual(load_state(root)["metrics"]["noop_runs"], 1)

            evidence = root / "acceptance.json"
            evidence.write_text(json.dumps({
                "schema_version": "gorden.user_acceptance.v1",
                "candidate_sha256": digest,
                "accepted": True,
                "actor": "user",
                "recorded_from": "direct_user_message",
                "source_reference": "fixture-user-message-1",
                "user_statement": "我确认这一版可以进入最终合并",
            }), encoding="utf-8")
            acceptance_args = Namespace(
                run_root=str(root), candidate_sha256=digest, evidence=str(evidence),
                statement=None, page_status=[str(ledger / "page-01.json")],
            )
            first_ledger_before = (ledger / "page-01.json").read_bytes()
            invalid_args = Namespace(
                run_root=str(root), candidate_sha256=digest, evidence=str(evidence),
                statement=None,
                page_status=[str(ledger / "page-01.json"), str(invalid_second)],
            )
            with mock.patch("gorden_incremental.cli.core_doctor", return_value=fake_doctor()):
                with self.assertRaises(CoreError) as context:
                    command_record_acceptance(invalid_args)
            self.assertEqual(context.exception.code, "legacy_ledger_not_object")
            self.assertEqual((ledger / "page-01.json").read_bytes(), first_ledger_before)

            with mock.patch("gorden_incremental.cli.core_doctor", return_value=fake_doctor()):
                accepted_code, payload = command_record_acceptance(acceptance_args)
            self.assertEqual(accepted_code, 0)
            self.assertEqual(payload["status"], "accepted")
            self.assertTrue(payload["allowed_for_final_merge"])
            final_state = load_state(root)
            self.assertEqual(final_state["user_acceptance"]["candidate_sha256"], digest)
            self.assertTrue(final_state["allowed_for_final_merge"])
            updated_legacy = json.loads((ledger / "page-01.json").read_text())
            self.assertFalse(updated_legacy["allowed_for_final_merge"])
            self.assertTrue(updated_legacy["gorden_incremental"]["allowed_for_final_merge"])

            accepted_state = load_state(root)
            accepted_ledger_bytes = (ledger / "page-01.json").read_bytes()
            late_changed_doctor = fake_doctor()
            late_changed_doctor["adapters"]["powerpoint"]["functional_evidence_sha256"] = "b" * 64
            with mock.patch(
                "gorden_incremental.cli._inspect_locked",
                return_value=({"status": "no_change", "changes": []}, {}),
            ), mock.patch(
                "gorden_incremental.cli.core_doctor",
                side_effect=[fake_doctor(), fake_doctor(), late_changed_doctor],
            ):
                with self.assertRaises(CoreError) as context:
                    command_record_acceptance(acceptance_args)
            self.assertEqual(context.exception.code, "host_functional_evidence_changed")
            after_late_race = load_state(root)
            self.assertFalse(after_late_race["allowed_for_final_merge"])
            self.assertEqual(after_late_race["technical_b9"]["status"], "pending")
            self.assertEqual(after_late_race["user_acceptance"]["status"], "pending")
            late_revoked_legacy = json.loads((ledger / "page-01.json").read_text())
            self.assertFalse(late_revoked_legacy["allowed_for_final_merge"])
            self.assertEqual(late_revoked_legacy["B9a"]["status"], "pending")
            self.assertEqual(late_revoked_legacy["B9b"]["status"], "pending")

            # Continue the artifact-tamper regression from the previously
            # accepted semantic state without rewinding its audit chain.
            (ledger / "page-01.json").write_bytes(accepted_ledger_bytes)
            accepted_state["audit_seq"] = after_late_race["audit_seq"]
            accepted_state["last_committed_event"] = after_late_race["last_committed_event"]
            save_state(root, accepted_state)
            original_evidence = evidence.read_bytes()
            evidence.write_text('{"tampered":true}', encoding="utf-8")
            with mock.patch("gorden_incremental.cli.core_doctor", return_value=fake_doctor()):
                next_code, _ = command_next(Namespace(run_root=str(root)))
            self.assertEqual(next_code, 0)
            after_next = load_state(root)
            self.assertFalse(after_next["allowed_for_final_merge"])
            self.assertEqual(after_next["user_acceptance"]["status"], "pending")
            self.assertEqual(after_next["pages"]["1"]["gates"]["B9a"]["status"], "pending")
            revoked_legacy = json.loads((ledger / "page-01.json").read_text())
            self.assertFalse(revoked_legacy["allowed_for_final_merge"])
            self.assertEqual(revoked_legacy["B9a"]["status"], "pending")
            self.assertEqual(revoked_legacy["B9b"]["status"], "pending")

            evidence.write_bytes(original_evidence)
            (ledger / "page-01.json").write_bytes(accepted_ledger_bytes)
            # Restore the earlier semantic fixture without rolling back the
            # monotonic audit chain produced by command_next.
            accepted_state["audit_seq"] = after_next["audit_seq"]
            accepted_state["last_committed_event"] = after_next["last_committed_event"]
            save_state(root, accepted_state)
            changed_doctor = fake_doctor()
            changed_doctor["adapters"]["wps"]["functional_evidence_sha256"] = "a" * 64
            with mock.patch("gorden_incremental.cli.core_doctor", return_value=changed_doctor):
                inspect_code, inspected = command_inspect(Namespace(run_root=str(root)))
            self.assertEqual(inspect_code, 0)
            self.assertEqual(inspected["status"], "changed")
            self.assertEqual(
                inspected["changes"][-1]["code"],
                "host_functional_evidence_changed",
            )
            after_inspect = load_state(root)
            self.assertFalse(after_inspect["allowed_for_final_merge"])
            self.assertEqual(after_inspect["user_acceptance"]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
