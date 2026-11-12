from __future__ import annotations

import json
import os
from pathlib import Path
import pwd
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest import mock

from scripts.gorden_incremental.adapters import powerpoint
from scripts.gorden_incremental.adapters import powerpoint_ppam as ppam


CURRENT_FINGERPRINT = "59fa8ed1cb2aac3fef3f9e38b822800c4c4a5210bbbab02fd86cb4e27b2d6e6a"


class PowerPointPPAMStaticTests(unittest.TestCase):
    def _controller_cache_root(self, home: Path) -> Path:
        return home / ppam.VBA_AUDIT_RUNTIME_RELATIVE

    def _write_forged_compile_request(self, home: Path) -> Path:
        session = home / powerpoint.CONTAINER_RELATIVE / ("session-" + "a" * 32)
        session.mkdir(parents=True, mode=0o700)
        forged_authority = ppam._load_approved_vba_audit_authority()
        forged_authority["olevba_version"] = "0.0.0-forged"
        forged_authority["authority_sha256"] = ppam._authority_digest(forged_authority)
        request = {
            "schema_version": ppam.COMPILE_REQUEST_SCHEMA,
            "created_at": "2026-08-27T00:00:00+00:00",
            "scope": "controller_owned_disposable_fixture_only",
            "session_dir": str(session),
            "compiler_presentation_path": str(session / "ppam-compiler.pptm"),
            "source_path": str(session / ppam.VBA_SOURCE_FILE_NAME),
            "source_sha256": ppam.VBA_SOURCE_SHA256,
            "compiled_ppam_path": str(session / ppam.PPAM_FILE_NAME),
            "exported_bas_path": str(session / ("exported-" + ppam.VBA_SOURCE_FILE_NAME)),
            "host_identity": {"host_version": "fixture", "build": "fixture", "capability_fingerprint": "fixture", "ppam_extension_fingerprint": "fixture"},
            "signing_blocked": True,
            "macro_security_change_permitted": False,
            "macro_security_observation_scope": "automation_security_property_only",
            "trust_center_verified": False,
            "macro_security_preferences_before": {},
            "macro_security_preferences_after": {},
            "macro_security_preferences_unchanged": True,
            "vba_audit_tool_authority": forged_authority,
            "customer_documents_permitted": False,
            "production_unlock_permitted": False,
        }
        request["request_sha256"] = ppam._canonical_receipt_digest(request, "request_sha256")
        path = session / "compile-request.json"
        path.write_text(json.dumps(request, sort_keys=True), encoding="utf-8")
        os.chmod(path, 0o600)
        return path

    def test_admission_rejects_forged_valid_receipt_authority_before_host_access(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve() / "controller-home"
            home.mkdir(mode=0o700)
            request = self._write_forged_compile_request(home)
            controller = ppam.PowerPointPPAMController(home=home, process_probe=lambda: False)
            with mock.patch.object(controller.adapter, "doctor", side_effect=AssertionError("host access is forbidden for forged authority")):
                result = controller.admit_compiled_artifact(request)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "vba_audit_authority_not_approved")

    def test_safe_directory_rejects_root_and_ancestor_symlinks_lexically(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            target = root / "target"
            target.mkdir()
            root_link = root / "root-link"
            os.symlink(target, root_link)
            with self.assertRaises(ppam.PPAMFailure) as root_context:
                ppam._safe_existing_directory(root_link)
            self.assertEqual(root_context.exception.code, "unsafe_directory")
            ancestor_link = root / "ancestor-link"
            os.symlink(target, ancestor_link)
            child = target / "child"
            child.mkdir()
            with self.assertRaises(ppam.PPAMFailure) as ancestor_context:
                ppam._safe_existing_directory(ancestor_link / "child")
            self.assertEqual(ancestor_context.exception.code, "unsafe_directory")

    def test_runtime_root_uses_pwd_not_home_and_rejects_non_controller_locations(self) -> None:
        trusted_home = Path(pwd.getpwuid(os.getuid()).pw_dir)
        with tempfile.TemporaryDirectory() as temp, mock.patch.dict(os.environ, {"HOME": str(Path(temp).resolve() / "customer-run-root")}, clear=False):
            self.assertEqual(ppam._trusted_os_home(), trusted_home)
            self.assertEqual(ppam._vba_audit_runtime_root(), self._controller_cache_root(trusted_home))
            with self.assertRaises(ppam.PPAMFailure) as context:
                ppam._validate_vba_audit_runtime_location(Path(temp).resolve() / "customer-run-root")
        self.assertEqual(context.exception.code, "vba_audit_runtime_location_invalid")

    def _prepared_vba_audit_runtime(self, root: Path) -> dict[str, object]:
        """Create a private, controller-layout runtime without invoking a builder/network."""
        packages = root / "packages"
        python = root / "python" / "python3.12"
        packages.mkdir(parents=True, mode=0o700)
        python.parent.mkdir(mode=0o700)
        for project, version in (("oletools", "0.60.2"), ("pcodedmp", "1.2.6"), ("olefile", "0.47")):
            metadata = packages / f"{project}-{version}.dist-info"
            metadata.mkdir(mode=0o700)
            (metadata / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {project}\nVersion: {version}\n", encoding="utf-8")
        shutil.copyfile(ppam.VBA_AUDIT_SEED_PYTHON, python)
        os.chmod(python, 0o700)
        tree = ppam._bounded_dependency_tree_digest(packages)
        authority = {
            "runtime_layout": ppam.VBA_AUDIT_RUNTIME_LAYOUT,
            "package_tree": {key: tree[key] for key in ("algorithm", "file_count", "total_bytes", "sha256")},
            "python_sha256": ppam._sha256(python),
            "python_size": python.stat().st_size,
            "olevba_version": "0.60.2",
            "pcodedmp_version": "1.2.6",
            "olefile_version": "0.47",
            "wrapper_sha256": ppam._sha256_bytes(ppam.VBA_AUDIT_WRAPPER.encode("utf-8")),
            "sandbox_profile_sha256": ppam._sha256_bytes(ppam.VBA_AUDIT_SANDBOX_PROFILE.encode("utf-8")),
        }
        authority["authority_sha256"] = ppam._authority_digest(authority)
        return authority

    def test_reboot_absent_audit_cache_blocks_compile_without_breaking_manifest_inspection(self) -> None:
        authority = ppam._load_approved_vba_audit_authority()
        self.assertNotIn("/private/tmp", json.dumps(authority, sort_keys=True))
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve() / "trusted-home"
            home.mkdir(mode=0o700)
            with mock.patch.object(ppam, "_trusted_os_home", return_value=home):
            # Static identity remains pure inspection; it does not require the
            # reboot-persistent cache to exist or contact PowerPoint.
                self.assertIn("ppam_extension_fingerprint", ppam._ppam_extension_identity({"capability_fingerprint": "fixture"}))
                with self.assertRaises(ppam.PPAMFailure) as context:
                    ppam._verify_vba_audit_runtime(authority)
                controller = ppam.PowerPointPPAMController(process_probe=lambda: False)
                with mock.patch.object(controller, "static_plan", return_value={"status": "ready_for_compile_preparation"}):
                    blocked = controller.prepare_compile_request()
        self.assertEqual(context.exception.code, "vba_audit_runtime_missing")
        self.assertEqual(blocked["status"], "blocked")
        self.assertEqual(blocked["blockers"][0]["code"], "vba_audit_runtime_missing")

    def test_audit_runtime_uses_fixed_controller_cache_not_authority_path_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve() / "trusted-home"
            home.mkdir(mode=0o700)
            root = self._controller_cache_root(home)
            authority = self._prepared_vba_audit_runtime(root)
            with mock.patch.object(ppam, "_trusted_os_home", return_value=home):
                python, packages = ppam._verify_vba_audit_runtime(authority)
            self.assertEqual(python, root / "python" / "python3.12")
            self.assertEqual(packages, root / "packages")
            authority["package_root"] = "/attacker/packages"
            with mock.patch.object(ppam, "_trusted_os_home", return_value=home), self.assertRaises(ppam.PPAMFailure) as context:
                ppam._verify_vba_audit_runtime(authority)
            self.assertEqual(context.exception.code, "vba_audit_authority_invalid")

    def test_prepared_pinned_audit_runtime_verifies_and_tamper_variants_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve() / "trusted-home"
            home.mkdir(mode=0o700)
            root = self._controller_cache_root(home)
            authority = self._prepared_vba_audit_runtime(root)
            with mock.patch.object(ppam, "_trusted_os_home", return_value=home):
                self.assertEqual(
                    ppam._verify_vba_audit_runtime(authority),
                    (root / "python" / "python3.12", root / "packages"),
                )
                (root / "packages" / "unexpected.py").write_text("x = 1\n", encoding="utf-8")
                with self.assertRaises(ppam.PPAMFailure) as tampered:
                    ppam._verify_vba_audit_runtime(authority)
                self.assertEqual(tampered.exception.code, "vba_audit_package_tree_mismatch")
                (root / "packages" / "unexpected.py").unlink()
                os.symlink(root / "packages" / "oletools-0.60.2.dist-info" / "METADATA", root / "packages" / "linked.py")
                with self.assertRaises(ppam.PPAMFailure) as linked:
                    ppam._verify_vba_audit_runtime(authority)
                self.assertEqual(linked.exception.code, "vba_audit_symlink_denied")
                (root / "packages" / "linked.py").unlink()
                (root / "packages" / "module.pyc").write_bytes(b"bytecode")
                with self.assertRaises(ppam.PPAMFailure) as bytecode:
                    ppam._verify_vba_audit_runtime(authority)
                self.assertEqual(bytecode.exception.code, "vba_audit_cache_denied")

    def test_reviewed_source_hash_and_entrypoints_are_exact(self) -> None:
        audit = ppam._audit_vba_source()
        self.assertEqual(audit["sha256"], ppam.VBA_SOURCE_SHA256)
        self.assertEqual(audit["entrypoints"], list(ppam.REQUIRED_ENTRYPOINTS))

    def test_fixed_scripts_have_only_narrow_office_surface(self) -> None:
        combined = "\n".join(
            [
                ppam.PPAM_STATE_SCRIPT,
                ppam.PPAM_REGISTER_SCRIPT,
                ppam.PPAM_DISABLE_SCRIPT,
                ppam.PPAM_RUN_OPERATION_SCRIPT,
            ]
        ).lower()
        for denied in ("do shell script", "curl", "http://", "https://", "quit application"):
            self.assertNotIn(denied, combined)
        self.assertNotRegex(combined, r"(?m)^\s*set automation security")
        self.assertIn("registered of targetaddin as text", ppam.PPAM_STATE_SCRIPT.lower())
        self.assertIn("set registered of registeredaddin to true", ppam.PPAM_REGISTER_SCRIPT.lower())
        self.assertIn("set registered of targetaddin to false", ppam.PPAM_DISABLE_SCRIPT.lower())
        operation = ppam.PPAM_RUN_OPERATION_SCRIPT.lower()
        self.assertIn("invalid_action_id", operation)
        self.assertIn("macroresult as integer as text", operation)
        self.assertNotIn("macroresult as text) is not \"ok\"", operation)
        self.assertEqual(operation.count("run vb macro"), 6)  # five calls plus explanatory comment
        self.assertIn("if (count of presentations) is not 1", operation)

    def test_state_parser_requires_strict_boolean_and_registered_state(self) -> None:
        parsed = ppam._parse_ppam_state(
            "STATE\t16.112.1\t16.112.26081720\tmsoAutomationSecurityByUI\n"
            "ADDIN\t/tmp/test.ppam\tTest\t/tmp\ttrue\tfalse\ttrue\n"
        )
        self.assertEqual(
            ppam._addin_map(parsed)["/tmp/test.ppam"],
            (True, False, True),
        )
        with self.assertRaises(ppam.PPAMFailure):
            ppam._parse_ppam_state(
                "STATE\t16.112.1\t16.112.26081720\tbyUI\n"
                "ADDIN\t/tmp/test.ppam\tTest\t/tmp\tyes\tfalse\ttrue\n"
            )

    def test_macro_name_collision_blocks_other_path(self) -> None:
        state = {
            "addins": [
                {
                    "full_name": "/tmp/other/GordenIncrementalSafeAdapter.ppam",
                    "name": "GordenIncrementalSafeAdapter",
                    "path": "/tmp/other",
                    "loaded": False,
                    "auto_load": False,
                    "registered": False,
                }
            ]
        }
        with self.assertRaises(ppam.PPAMFailure) as context:
            ppam._guard_no_macro_name_conflict(state, Path("/allowed/GordenIncrementalSafeAdapter.ppam"))
        self.assertEqual(context.exception.code, "ppam_macro_name_conflict")

    def test_fixture_bundle_passes_existing_phase0_admission(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "fixtures"
            manifest = ppam.build_fixture_bundle(root)
            self.assertEqual(manifest["status"], "prepared")
            powerpoint._validate_phase0_fixture(root / ppam.PHASE0_PRIMARY_FIXTURE, fixture_kind="primary")
            powerpoint._validate_phase0_fixture(root / ppam.PHASE0_GROUP_FIXTURE, fixture_kind="group")
            _, loaded = ppam._load_fixture_manifest(root)
            self.assertEqual(loaded["suite_id"], manifest["suite_id"])
            with self.assertRaises(ppam.PPAMFailure):
                ppam.build_fixture_bundle(root)

    def test_packaged_fixture_manifest_uses_portable_content_identity_and_rejects_tree_drift(self) -> None:
        """Catch reintroduction of device/inode/mtime/ctime into fixture admission."""
        packaged = Path(__file__).resolve().parents[1] / "assets" / "powerpoint" / "fixtures-16.112.1"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "copied-fixtures"
            shutil.copytree(packaged, root)
            # A byte-for-byte copied fixture bundle has different inode/ctime
            # identity and must still be admitted.
            _, manifest = ppam._load_fixture_manifest(root)
            self.assertEqual(set(manifest["files"]), {
                ppam.PHASE0_PRIMARY_FIXTURE,
                ppam.PHASE0_GROUP_FIXTURE,
                ppam.PHASE0_PICTURE_FIXTURE,
                ppam.PPAM_PICTURE_ASSET,
                ppam.PPAM_BASE_FIXTURE,
                ppam.PPAM_GROUP_FIXTURE,
            })

            cases: list[tuple[str, callable]] = [
                ("byte-change", lambda: (root / ppam.PHASE0_PRIMARY_FIXTURE).write_bytes(b"changed")),
                ("symlink", lambda: ((root / ppam.PHASE0_PRIMARY_FIXTURE).unlink(), os.symlink(root / ppam.PHASE0_GROUP_FIXTURE, root / ppam.PHASE0_PRIMARY_FIXTURE))),
                ("extra-file", lambda: (root / "unexpected.pptx").write_bytes(b"unexpected")),
                ("missing-file", lambda: (root / ppam.PHASE0_PRIMARY_FIXTURE).unlink()),
                ("renamed-file", lambda: (root / ppam.PHASE0_PRIMARY_FIXTURE).rename(root / "renamed.pptx")),
            ]
            for label, mutate in cases:
                case_root = Path(temp).resolve() / label
                shutil.copytree(packaged, case_root)
                original_root = root
                root = case_root
                try:
                    mutate()
                    with self.assertRaises(ppam.PPAMFailure, msg=label):
                        ppam._load_fixture_manifest(root)
                finally:
                    root = original_root

    def _phase0_result_files(self, root: Path, result_dir: Path) -> list[Path]:
        """Hand-authored controller-result fixtures; no production helper builds expectations."""
        manifest = json.loads((root / "fixture-manifest.json").read_text(encoding="utf-8"))
        files = manifest["files"]
        fingerprint = "a" * 64
        primary = {"sha256": files[ppam.PHASE0_PRIMARY_FIXTURE]["sha256"], "size": files[ppam.PHASE0_PRIMARY_FIXTURE]["size"], "mtime_ns": 11, "ctime_ns": 12, "device": 13, "inode": 14}
        group = {"sha256": files[ppam.PHASE0_GROUP_FIXTURE]["sha256"], "size": files[ppam.PHASE0_GROUP_FIXTURE]["size"], "mtime_ns": 21, "ctime_ns": 22, "device": 23, "inode": 24}
        picture = {"sha256": files[ppam.PHASE0_PICTURE_FIXTURE]["sha256"], "size": files[ppam.PHASE0_PICTURE_FIXTURE]["size"], "mtime_ns": 31, "ctime_ns": 32, "device": 33, "inode": 34}
        cleanup = {
            "schema_version": "powerpoint-cleanup.v1", "host": "powerpoint", "status": "closed",
            "cleanup_attempted": True, "close_request_count": 1, "os_release_observed": True,
            "release_attempts": 1, "release_wait_ms": 0, "session_removed": True,
            "staged_path": str(Path.home() / powerpoint.CONTAINER_RELATIVE / ("session-" + "b" * 32) / "fixture.pptx"),
            "host_version": "16.112.1", "capability_fingerprint": fingerprint,
        }
        paths: list[Path] = []
        for stage in powerpoint.PHASE0_STAGES:
            result = {
                "schema_version": "powerpoint-phase0-probe.v1", "host": "powerpoint", "backend_id": powerpoint.BACKEND_ID,
                "status": "evidence_only", "scope": "disposable_fixture_only", "unlocks_capability": False,
                "functional_capability_unlocked": False, "runtime_ready": False, "functional_capabilities_verified": False, "production_ready": False, "host_version": "16.112.1", "build": "16.112.26081720",
                "capability_fingerprint": fingerprint, "fixture_sha256": primary["sha256"], "group_fixture_sha256": group["sha256"],
                "source_identity_before": primary, "source_identity_after": primary,
                "group_source_identity_before": group, "group_source_identity_after": group,
                "stages_requested": [stage], "stages": [{"stage": stage, "status": "observed", "marker": {"start": stage, "pass": stage}, "response_schema_valid": True,
                    "staged_before": primary if stage != "group" else group, "staged_after": primary if stage != "group" else group,
                    "implicit_save_observed": False, "content_or_mtime_save_observed": False, "metadata_only_mutation_observed": False, "cleanup": cleanup}],
            }
            path = result_dir / f"stage-{stage}.json"
            path.write_text(json.dumps(result), encoding="utf-8")
            paths.append(path)
        group_snapshot = {
            "schema_version": "powerpoint-phase0-snapshot-evidence.v1", "host": "powerpoint", "backend_id": powerpoint.BACKEND_ID,
            "status": "evidence_only_passed", "kind": "group", "host_version": "16.112.1", "build": "16.112.26081720", "capability_fingerprint": fingerprint,
            "fixture_identity_before": group, "fixture_identity_after": group, "cleanup": cleanup,
            "snapshot": {"status": "passed", "slides": [{"shapes": [
                {"name": "Gorden_Phase0_Group", "shape_type": 6, "group": {"children_count": 2}},
                {"name": "Gorden_Phase0_GroupChild_A", "group": {"parent": "Gorden_Phase0_Group"}},
                {"name": "Gorden_Phase0_GroupChild_B", "group": {"parent": "Gorden_Phase0_Group"}},
            ]}]},
            "validation": {"kind": "group", "parent": "Gorden_Phase0_Group", "children": ["Gorden_Phase0_GroupChild_A", "Gorden_Phase0_GroupChild_B"], "children_count": 2},
            "unlocks_capability": False, "runtime_ready": False, "functional_capabilities_verified": False, "production_ready": False,
        }
        picture_snapshot = {
            "schema_version": "powerpoint-phase0-snapshot-evidence.v1", "host": "powerpoint", "backend_id": powerpoint.BACKEND_ID,
            "status": "evidence_only_passed", "kind": "picture", "host_version": "16.112.1", "build": "16.112.26081720", "capability_fingerprint": fingerprint,
            "fixture_identity_before": picture, "fixture_identity_after": picture, "cleanup": cleanup,
            "snapshot": {"status": "passed", "slides": [{"shapes": [{"name": "Gorden_Phase0_Picture", "shape_type": 13, "picture": {"crop_fraction": {"left": .1, "top": .2, "right": .15, "bottom": .05}}}]}]},
            "validation": {"kind": "picture", "expected": {"left": .1, "top": .2, "right": .15, "bottom": .05}, "observed": {"left": .1, "top": .2, "right": .15, "bottom": .05}, "absolute_error": {"left": 0, "top": 0, "right": 0, "bottom": 0}, "tolerance": .005},
            "unlocks_capability": False, "runtime_ready": False, "functional_capabilities_verified": False, "production_ready": False,
        }
        for kind, payload in (("group", group_snapshot), ("picture", picture_snapshot)):
            path = result_dir / f"snapshot-{kind}.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            paths.append(path)
        return paths

    def test_phase0_evidence_recorder_rejects_incomplete_or_drifted_controller_results(self) -> None:
        """Catch status-only approval, stale fixtures, missing cleanup, and unsafe evidence drift."""
        packaged = Path(__file__).resolve().parents[1] / "assets" / "powerpoint" / "fixtures-16.112.1"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "fixtures"
            result_dir = Path(temp).resolve() / "results"
            output_dir = Path(temp).resolve() / "assets"
            shutil.copytree(packaged, root)
            result_dir.mkdir()
            output_dir.mkdir()
            paths = self._phase0_result_files(root, result_dir)
            with self.assertRaises(ppam.PPAMFailure):
                ppam.record_phase0_evidence(root, paths[0], output_dir=output_dir)

            variants = {
                "missing-cleanup": (paths[0], {"stages": [{"stage": "open", "status": "observed", "marker": {"start": "open", "pass": "open"}, "response_schema_valid": True, "implicit_save_observed": False, "content_or_mtime_save_observed": False, "metadata_only_mutation_observed": False}]}),
                "implicit-save": (paths[0], {"stages": [{"stage": "open", "status": "observed", "marker": {"start": "open", "pass": "open"}, "response_schema_valid": True, "implicit_save_observed": True, "content_or_mtime_save_observed": True, "metadata_only_mutation_observed": False, "cleanup": {"schema_version": "powerpoint-cleanup.v1", "host": "powerpoint", "status": "closed", "session_removed": True, "capability_fingerprint": "a" * 64, "host_version": "16.112.1"}}]}),
                "mixed-build": (paths[-1], {"build": "16.112.99999999"}),
                "stale-fixture": (paths[0], {"fixture_sha256": "b" * 64}),
                "crop-over-tolerance": (paths[-1], {"snapshot": {"status": "passed", "slides": [{"shapes": [{"name": "Gorden_Phase0_Picture", "shape_type": 13, "picture": {"crop_fraction": {"left": .106, "top": .2, "right": .15, "bottom": .05}}}]}]}}),
                "group-graph-mismatch": (paths[-2], {"snapshot": {"status": "passed", "slides": [{"shapes": [{"name": "Gorden_Phase0_Group", "shape_type": 6, "group": {"children_count": 2}}, {"name": "Gorden_Phase0_GroupChild_A", "group": {"parent": "Gorden_Phase0_Group"}}, {"name": "Gorden_Phase0_GroupChild_B", "group": {"parent": "Wrong"}}]}]}}),
            }
            original = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
            for label, (target, replacement) in variants.items():
                for path, payload in zip(paths, original):
                    path.write_text(json.dumps(payload), encoding="utf-8")
                payload = json.loads(target.read_text(encoding="utf-8"))
                payload.update(replacement)
                target.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ppam.PPAMFailure, msg=label):
                    ppam.record_phase0_evidence(root, paths, output_dir=output_dir)
            for path, payload in zip(paths, original):
                path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(ppam.PPAMFailure):
                ppam.record_phase0_evidence(root, [*paths[2:], paths[0], paths[0]], output_dir=output_dir)
            with self.assertRaises(ppam.PPAMFailure):
                ppam.record_phase0_evidence(root, paths[:-1], output_dir=output_dir)

    def test_phase0_result_run_binds_real_shape_results_and_allows_only_ctime_staging_metadata(self) -> None:
        """Catch arbitrary JSON evidence and over-strict rejection of documented ctime-only staging metadata."""
        packaged = Path(__file__).resolve().parents[1] / "assets" / "powerpoint" / "fixtures-16.112.1"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "fixtures"
            result_root = Path(temp).resolve() / "controller-results"
            scratch = Path(temp).resolve() / "scratch"
            output_dir = Path(temp).resolve() / "assets"
            shutil.copytree(packaged, root)
            scratch.mkdir()
            output_dir.mkdir()
            raw_paths = self._phase0_result_files(root, scratch)
            payloads = [json.loads(path.read_text(encoding="utf-8")) for path in raw_paths]
            writer_capability = object()
            run = ppam._prepare_phase0_result_run(
                root,
                result_root,
                host_identity={"host_version": "16.112.1", "build": "16.112.26081720", "capability_fingerprint": "a" * 64},
            )
            for payload in payloads:
                if payload["schema_version"] == "powerpoint-phase0-probe.v1":
                    detail = payload["stages"][0]
                    detail["staged_after"] = {**detail["staged_before"], "ctime_ns": detail["staged_before"]["ctime_ns"] + 1}
                    detail["metadata_only_mutation_observed"] = True
                    label = f"stage-{payload['stages_requested'][0]}"
                else:
                    payload["staged_identity_before"] = payload["fixture_identity_before"]
                    payload["staged_identity_after"] = {**payload["fixture_identity_before"], "ctime_ns": payload["fixture_identity_before"]["ctime_ns"] + 1}
                    payload["content_or_mtime_save_observed"] = False
                    payload["metadata_only_mutation_observed"] = True
                    label = f"snapshot-{payload['kind']}"
                ppam._write_phase0_result(run["run_dir"], label, payload, capability=writer_capability, expected_capability=writer_capability)
            recorded = ppam.record_phase0_evidence(root, run["run_dir"], output_dir=output_dir)
            self.assertEqual(recorded["status"], "evidence_only_passed")

            def write_complete_run(mutate: callable | None = None) -> str:
                next_run = ppam._prepare_phase0_result_run(
                    root, result_root,
                    host_identity={"host_version": "16.112.1", "build": "16.112.26081720", "capability_fingerprint": "a" * 64},
                )
                for original in payloads:
                    payload = json.loads(json.dumps(original))
                    if mutate is not None and payload["schema_version"] == "powerpoint-phase0-probe.v1" and payload["stages_requested"] == ["open"]:
                        mutate(payload["stages"][0])
                    label = f"stage-{payload['stages_requested'][0]}" if payload["schema_version"] == "powerpoint-phase0-probe.v1" else f"snapshot-{payload['kind']}"
                    ppam._write_phase0_result(next_run["run_dir"], label, payload, capability=writer_capability, expected_capability=writer_capability)
                return next_run["run_dir"]

            for field, bad_value in (("sha256", "b" * 64), ("size", 1), ("mtime_ns", 99), ("device", 99), ("inode", 99)):
                with self.subTest(field=field), self.assertRaises(ppam.PPAMFailure):
                    ppam.record_phase0_evidence(
                        root,
                        write_complete_run(lambda detail, field=field, bad_value=bad_value: detail["staged_after"].__setitem__(field, bad_value)),
                        output_dir=output_dir,
                    )
            with self.assertRaises(ppam.PPAMFailure):
                ppam.record_phase0_evidence(
                    root,
                    write_complete_run(lambda detail: detail.__setitem__("metadata_only_mutation_observed", False)),
                    output_dir=output_dir,
                )
            for field, bad_value in (("cleanup_attempted", False), ("close_request_count", 2), ("os_release_observed", False), ("release_attempts", -1), ("release_wait_ms", -1), ("session_removed", False), ("staged_path", "/tmp/not-a-private-session.pptx")):
                with self.subTest(cleanup_field=field), self.assertRaises(ppam.PPAMFailure):
                    ppam.record_phase0_evidence(
                        root,
                        write_complete_run(lambda detail, field=field, bad_value=bad_value: detail["cleanup"].__setitem__(field, bad_value)),
                        output_dir=output_dir,
                    )

            arbitrary = scratch / "arbitrary-stage.json"
            arbitrary.write_text(json.dumps(payloads[0]), encoding="utf-8")
            with self.assertRaises(ppam.PPAMFailure):
                ppam.record_phase0_evidence(root, arbitrary, output_dir=output_dir)

    def test_phase0_run_preparation_derives_static_identity_inside_controller(self) -> None:
        packaged = Path(__file__).resolve().parents[1] / "assets" / "powerpoint" / "fixtures-16.112.1"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "fixtures"
            shutil.copytree(packaged, root)
            controller = ppam.PowerPointPPAMController(process_probe=lambda: False)
            identity = {"status": "ready", "host_version": "16.112.1", "build": "16.112.26081720", "capability_fingerprint": "a" * 64}
            with mock.patch.object(controller.adapter, "doctor", return_value=identity):
                run = controller.prepare_phase0_result_run(root, Path(temp).resolve() / "runs", expected_capability_fingerprint="a" * 64)
            receipt = json.loads((Path(run["run_dir"]) / "phase0-run-receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["host_identity"], {key: identity[key] for key in ("host_version", "build", "capability_fingerprint")})
            self.assertEqual(len(receipt["challenges"]), len(powerpoint.PHASE0_STAGES) + 2)

    def test_close_not_running_cleanup_allows_only_the_documented_sparse_shape(self) -> None:
        cleanup = {
            "schema_version": "powerpoint-cleanup.v1", "host": "powerpoint", "status": "not_running",
            "staged_path": str(Path.home() / powerpoint.CONTAINER_RELATIVE / ("session-" + "c" * 32) / "fixture.pptx"),
            "cleanup_attempted": False, "session_removed": True,
        }
        ppam._require_cleanup(cleanup, host_version="16.112.1", fingerprint="a" * 64, label="close")
        for key, value in {
            "host_version": "16.112.1", "capability_fingerprint": "a" * 64,
            "close_request_count": 0, "os_release_observed": True,
            "release_attempts": 0, "release_wait_ms": 0, "unexpected": True,
        }.items():
            with self.subTest(key=key):
                malformed = dict(cleanup)
                malformed[key] = value
                with self.assertRaises(ppam.PPAMFailure):
                    ppam._require_cleanup(malformed, host_version="16.112.1", fingerprint="a" * 64, label="close")

    def test_phase0_commands_pin_current_fingerprint_and_are_sequential(self) -> None:
        commands = ppam.phase0_commands(
            "/tmp/controller-fixtures",
            expected_capability_fingerprint=CURRENT_FINGERPRINT,
        )
        self.assertEqual(len(commands), 1 + len(powerpoint.PHASE0_STAGES) + 2)
        self.assertIn("--stage open", commands[1])
        self.assertIn("--stage close", commands[len(powerpoint.PHASE0_STAGES)])
        self.assertTrue(all(CURRENT_FINGERPRINT in command for command in commands))

    def test_compile_cli_has_no_caller_tool_or_optional_action_id_surface(self) -> None:
        cli = (
            Path(__file__).resolve().parents[1]
            / "scripts"
            / "powerpoint_ppam_release.py"
        ).read_text(encoding="utf-8")
        self.assertNotIn('compile_request.add_argument("--olevba"', cli)
        self.assertNotIn('compile_request.add_argument("--pcodedmp"', cli)
        self.assertIn('operation.add_argument("--action-id", required=True)', cli)

    def test_approved_clean_audit_authority_is_hash_pinned(self) -> None:
        authority = ppam._load_approved_vba_audit_authority()
        self.assertEqual(
            authority["package_tree"]["sha256"],
            "d39bb8202f2be07badd7cb7c3630742d996fe78ca424cb25df64c6029729197a",
        )
        self.assertEqual(authority["package_tree"]["file_count"], 396)
        self.assertEqual(authority["python_sha256"], "71720f1fc66989ebd691e81c96111b47ae6ff3f1a478666084d1cacbf0fccbf2")

    def test_mapping_receipts_are_rejected_for_mutations(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            controller = ppam.PowerPointPPAMController(
                home=temp,
                runner=lambda script, args, timeout=30: "",
                process_probe=lambda: False,
            )
            install = controller.install_temporary(
                {},
                action_id="a" * 32,
                user_authorized=True,
                safe_window=True,
            )
            self.assertEqual(install["status"], "blocked")
            self.assertEqual(install["blockers"][0]["code"], "receipt_path_required")
            rollback = controller.disable_and_quarantine(
                {},
                action_id="a" * 32,
                safe_window=True,
            )
            self.assertEqual(rollback["status"], "blocked")
            self.assertEqual(rollback["blockers"][0]["code"], "receipt_path_required")

    def test_compiled_artifact_admission_requires_controller_compile_receipt(self) -> None:
        controller = ppam.PowerPointPPAMController(process_probe=lambda: False)
        result = controller.admit_compiled_artifact("/tmp/compile-request.json")
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "file_unreadable")

    def test_snapshot_delta_validators_cover_crop_group_and_five_ops(self) -> None:
        crop = {
            "status": "passed",
            "slides": [{"shapes": [{"name": "Gorden_Phase0_Picture", "shape_type": 13, "picture": {"crop_fraction": {"left": .1, "top": .2, "right": .15, "bottom": .05}}}]}],
        }
        self.assertEqual(ppam.PowerPointPPAMController._validate_phase0_snapshot("picture", crop)["tolerance"], 0.005)
        group = {
            "status": "passed",
            "slides": [{"shapes": [
                {"name": "Gorden_Phase0_Group", "shape_type": 6, "group": {"children_count": 2}},
                {"name": "Gorden_Phase0_GroupChild_A", "group": {"parent": "Gorden_Phase0_Group"}},
                {"name": "Gorden_Phase0_GroupChild_B", "group": {"parent": "Gorden_Phase0_Group"}},
            ]}],
        }
        self.assertEqual(ppam.PowerPointPPAMController._validate_phase0_snapshot("group", group)["children_count"], 2)

        before = {
            "slides": [{
                "page": 1,
                "width_emu": 100,
                "height_emu": 100,
                "shapes": [{"name": "Gorden_Suite_Group_A", "shape_type": 1}],
            }]
        }
        added = {
            "name": "Gorden_Suite_AddedText",
            "shape_type": 17,
            "geometry": {
                "x_emu": 72 * powerpoint.POINT_TO_EMU,
                "y_emu": 72 * powerpoint.POINT_TO_EMU,
                "width_emu": 240 * powerpoint.POINT_TO_EMU,
                "height_emu": 80 * powerpoint.POINT_TO_EMU,
            },
        }
        after = {
            "slides": [{
                "page": 1,
                "width_emu": 100,
                "height_emu": 100,
                "shapes": [before["slides"][0]["shapes"][0], added],
            }]
        }
        exact = ppam.PowerPointPPAMController._validate_exact_intended_delta(
            "add_textbox",
            before,
            after,
            {"name": "Gorden_Suite_AddedText"},
        )
        self.assertEqual(exact["added"], "Gorden_Suite_AddedText")
        tampered = json.loads(json.dumps(after))
        tampered["slides"][0]["shapes"][0]["shape_type"] = 3
        with self.assertRaises(ppam.PPAMFailure):
            ppam.PowerPointPPAMController._validate_exact_intended_delta(
                "add_textbox",
                before,
                tampered,
                {"name": "Gorden_Suite_AddedText"},
            )

    def test_receipt_digest_and_exact_fields_detect_forgery(self) -> None:
        payload = {"schema_version": "x", "value": 1}
        payload["sha256"] = ppam._canonical_receipt_digest(payload, "sha256")
        self.assertEqual(payload["sha256"], ppam._canonical_receipt_digest(payload, "sha256"))
        payload["value"] = 2
        self.assertNotEqual(payload["sha256"], ppam._canonical_receipt_digest(payload, "sha256"))

    def test_exact_unlink_uses_fd_bound_identity(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp).resolve() / "private"
            parent.mkdir(mode=0o700)
            target = parent / "target.ppam"
            target.write_bytes(b"fixed")
            expected = ppam._fingerprint_dict(target)
            ppam._unlink_exact_identity(target, expected)
            self.assertFalse(target.exists())

    def test_applescript_templates_compile_without_running_powerpoint(self) -> None:
        if not Path("/usr/bin/osacompile").exists():
            self.skipTest("osacompile unavailable")
        with tempfile.TemporaryDirectory() as temp:
            for index, script in enumerate(
                [ppam.PPAM_STATE_SCRIPT, ppam.PPAM_REGISTER_SCRIPT, ppam.PPAM_DISABLE_SCRIPT, ppam.PPAM_RUN_OPERATION_SCRIPT]
            ):
                output = Path(temp) / f"script-{index}.scpt"
                completed = subprocess.run(
                    ["/usr/bin/osacompile", "-e", script, "-o", str(output)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
