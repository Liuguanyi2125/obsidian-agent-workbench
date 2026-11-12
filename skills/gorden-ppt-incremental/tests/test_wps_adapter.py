from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import stat
import subprocess
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping
import unittest
from unittest import mock
import uuid
import xml.etree.ElementTree as ET


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from gorden_incremental.adapters import wps  # noqa: E402
from gorden_incremental.adapters import wps_addin  # noqa: E402
from gorden_incremental import hosts as host_controller  # noqa: E402


class FakeRunner:
    """No test may launch the real WPS launcher or embedded WPSCLI."""

    def __init__(
        self,
        *,
        gui_running: bool = False,
        protocol_handler=None,
        parent_codesign_returncode: int = 0,
        nested_codesign_returncode: int = 0,
        nested_codesign_stderr: bytes = b"",
        details_returncode: int = 0,
        team_id: str = "2G98R5QYU5",
        identifier: str = "cn.wps.WPSCLI",
        cdhash: str = "0123456789abcdef",
        launcher_details_returncode: int = 0,
        launcher_team_id: str = "2G98R5QYU5",
        launcher_identifier: str = "com.kingsoft.wpsoffice.mac.global",
        launcher_cdhash: str = "fedcba9876543210",
        cliwpp_codesign_returncode: int = 0,
        cliwpp_team_id: str = "2G98R5QYU5",
        cliwpp_identifier: str = "cn.wps.framework.cliwpp",
        cliwpp_cdhash: str = "aabbccddeeff0011",
        launcher_start_error: OSError | None = None,
    ) -> None:
        self.gui_running = gui_running
        self.protocol_handler = protocol_handler
        self.parent_codesign_returncode = parent_codesign_returncode
        self.nested_codesign_returncode = nested_codesign_returncode
        self.nested_codesign_stderr = nested_codesign_stderr
        self.details_returncode = details_returncode
        self.team_id = team_id
        self.identifier = identifier
        self.cdhash = cdhash
        self.launcher_details_returncode = launcher_details_returncode
        self.launcher_team_id = launcher_team_id
        self.launcher_identifier = launcher_identifier
        self.launcher_cdhash = launcher_cdhash
        self.cliwpp_codesign_returncode = cliwpp_codesign_returncode
        self.cliwpp_team_id = cliwpp_team_id
        self.cliwpp_identifier = cliwpp_identifier
        self.cliwpp_cdhash = cliwpp_cdhash
        self.launcher_start_error = launcher_start_error
        self.calls: list[dict[str, Any]] = []

    def __call__(
        self,
        argv,
        *,
        input_bytes=b"",
        cwd=None,
        timeout_seconds=0,
        output_limit_bytes=0,
    ):
        argv = tuple(str(part) for part in argv)
        self.calls.append(
            {
                "argv": argv,
                "input_bytes": input_bytes,
                "cwd": cwd,
                "timeout_seconds": timeout_seconds,
                "output_limit_bytes": output_limit_bytes,
            }
        )
        if argv[0] == "/usr/bin/codesign":
            if "-dv" in argv:
                launcher = Path(argv[-1]).name == "wpsoffice"
                cliwpp = Path(argv[-1]).name == "cliwpp"
                identifier = (
                    self.launcher_identifier
                    if launcher
                    else self.cliwpp_identifier
                    if cliwpp
                    else self.identifier
                )
                team_id = (
                    self.launcher_team_id
                    if launcher
                    else self.cliwpp_team_id
                    if cliwpp
                    else self.team_id
                )
                cdhash = (
                    self.launcher_cdhash
                    if launcher
                    else self.cliwpp_cdhash
                    if cliwpp
                    else self.cdhash
                )
                details = (
                    f"Identifier={identifier}\n"
                    f"TeamIdentifier={team_id}\n"
                    f"CDHash={cdhash}\n"
                    "Authority=Apple Mac OS Application Signing\n"
                )
                return wps.RunResult(
                    argv,
                    self.launcher_details_returncode if launcher else self.details_returncode,
                    b"",
                    details.encode(),
                )
            if "--deep" in argv:
                return wps.RunResult(argv, self.parent_codesign_returncode, b"", b"parent invalid")
            if Path(argv[-1]).name == "cliwpp":
                return wps.RunResult(argv, self.cliwpp_codesign_returncode, b"", b"cliwpp invalid")
            return wps.RunResult(argv, self.nested_codesign_returncode, b"", self.nested_codesign_stderr)
        if argv[0] == "/usr/bin/lipo":
            return wps.RunResult(argv, 0, b"x86_64 arm64\n", b"")
        if argv[0] == "/usr/bin/pgrep":
            return wps.RunResult(argv, 0 if self.gui_running else 1, b"99\n" if self.gui_running else b"", b"")
        raise AssertionError(f"unexpected command: {argv}")

    def run_kexecutor(
        self,
        argv,
        *,
        script,
        cwd,
        timeout_seconds,
        output_limit_bytes,
        template_id,
        typed_input,
    ):
        argv = tuple(str(part) for part in argv)
        self.calls.append(
            {
                "kind": "kexecutor",
                "argv": argv,
                "script": script,
                "cwd": cwd,
                "timeout_seconds": timeout_seconds,
                "output_limit_bytes": output_limit_bytes,
                "template_id": template_id,
                "typed_input": dict(typed_input),
            }
        )
        if Path(argv[0]).name != "wpsoffice" or argv[1:] != wps.WPS_LAUNCHER_ARGS:
            raise AssertionError(f"unexpected WPS launcher invocation: {argv}")
        if self.launcher_start_error is not None:
            raise self.launcher_start_error
        if self.protocol_handler is None:
            raise AssertionError("unexpected WPS launcher invocation")
        request = {"template_id": template_id, "input": dict(typed_input)}
        result = self.protocol_handler(request, Path(cwd))
        return wps.KexecutorResult(
            argv=argv,
            request_id="fixture-request",
            stdout=json.dumps(result, ensure_ascii=False, separators=(",", ":")),
            stderr="",
            exit_code=0,
            transcript=(),
        )


class FakeAddinRunner:
    """Static Add-in identity runner; never starts WPS."""

    def __init__(self, *, gui_running: bool = False) -> None:
        self.gui_running = gui_running
        self.calls: list[tuple[str, ...]] = []

    def __call__(
        self,
        argv,
        *,
        input_bytes=b"",
        cwd=None,
        timeout_seconds=0,
        output_limit_bytes=0,
    ):
        del input_bytes, cwd, timeout_seconds, output_limit_bytes
        argv = tuple(str(part) for part in argv)
        self.calls.append(argv)
        if argv[:3] == ("/usr/bin/pgrep", "-x", "wpsoffice"):
            return wps.RunResult(argv, 0 if self.gui_running else 1, b"77\n" if self.gui_running else b"", b"")
        if argv[0] == "/usr/bin/codesign":
            if "-dv" in argv:
                details = (
                    "Identifier=cn.wps.framework.kwpsjsrunner\n"
                    "TeamIdentifier=2G98R5QYU5\n"
                    "CDHash=1122334455667788\n"
                    "Authority=Apple Mac OS Application Signing\n"
                )
                return wps.RunResult(argv, 0, b"", details.encode("utf-8"))
            return wps.RunResult(argv, 0, b"", b"")
        if argv[0] == "/usr/bin/lipo":
            return wps.RunResult(argv, 0, b"x86_64 arm64\n", b"")
        raise AssertionError(f"unexpected Add-in static command: {argv}")


def make_fake_addin_app(root: Path) -> Path:
    app = root / "WPS Addin Test.app"
    launcher = app / "Contents/MacOS/wpsoffice"
    runner = app / "Contents/Frameworks/office6/addons/kwpsjsrunner/kwpsjsrunner.framework/Versions/A/kwpsjsrunner"
    common = app / "Contents/Resources/office6/addons/kwpsapiex/common.js"
    wpp_api = app / "Contents/Resources/office6/addons/kwpsapiex/wpp.js"
    for path, data in (
        (launcher, b"fake addin launcher"),
        (runner, b"fake signed kwpsjsrunner"),
        (common, b"fixed common declarations"),
        (wpp_api, b"fixed wpp declarations"),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        os.chmod(path, 0o755)
    plist_path = app / "Contents/Info.plist"
    with plist_path.open("wb") as handle:
        plistlib.dump(
            {
                "CFBundleIdentifier": "com.kingsoft.wpsoffice.mac.global",
                "CFBundleShortVersionString": "12.1.addin-test",
            },
            handle,
        )
    return app


def make_fake_app(root: Path) -> tuple[Path, Path]:
    app = root / "WPS Office.app"
    launcher = app / "Contents" / "MacOS" / "wpsoffice"
    launcher.parent.mkdir(parents=True, exist_ok=True)
    launcher.write_bytes(b"fake universal wpsoffice launcher")
    os.chmod(launcher, 0o755)
    cli_app = app / "Contents" / "SharedSupport" / "wpscli.app"
    executable = cli_app / "Contents" / "MacOS" / "WPSCLI"
    executable.parent.mkdir(parents=True, exist_ok=True)
    executable.write_bytes(b"fake universal WPSCLI")
    os.chmod(executable, 0o755)
    plugin = app / "Contents/Resources/office6/addons/kcliconfig/cliplugin.plg"
    plugin.parent.mkdir(parents=True, exist_ok=True)
    plugin.write_text(
        '<?xml version="1.0"?><plugins><cmd name="wppheadlessjscli" '
        'pluginName="wpsjscli" launchDll="cliwpp.framework/cliwpp" '
        'dependPlugins="kwpsapiex" isOpen="true"/></plugins>',
        encoding="utf-8",
    )
    cliwpp = app / "Contents/Frameworks/office6/addons/wpsjscli/cliwpp.framework/Versions/A/cliwpp"
    cliwpp.parent.mkdir(parents=True, exist_ok=True)
    cliwpp.write_bytes(b"fake universal cliwpp")
    os.chmod(cliwpp, 0o755)
    for bundle, bundle_id in ((app, "com.kingsoft.wpsoffice.mac.global"), (cli_app, "cn.wps.WPSCLI")):
        plist_path = bundle / "Contents" / "Info.plist"
        plist_path.parent.mkdir(parents=True, exist_ok=True)
        with plist_path.open("wb") as handle:
            plistlib.dump(
                {"CFBundleIdentifier": bundle_id, "CFBundleShortVersionString": "12.1.test"},
                handle,
            )
    return app, executable


def protocol_calls(runner: FakeRunner) -> list[dict[str, Any]]:
    return [call for call in runner.calls if call.get("kind") == "kexecutor"]


def response(request: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    return result


def phase0_then(handler):
    def dispatch(request: dict[str, Any], cwd: Path):
        if request["template_id"] == "phase0_probe.v1":
            return response(
                request,
                {
                    "schema_version": "wps_phase0_result.v1",
                    "probe_nonce": request["input"]["probe_nonce"],
                    "host": "wpp",
                },
            )
        return handler(request, cwd)

    return dispatch


def arm_fixture_runtime(adapter: wps.WPSAdapter) -> dict[str, Any]:
    """Test-only gate bypass; production code exposes no functional unlock."""

    observed = adapter.doctor()
    trusted = {
        **observed,
        "status": "passed",
        "runtime_ready": True,
        "framing_verified": True,
        "fixture_run_gate_passed": True,
        "functional_capabilities_verified": True,
        "functional_evidence_sha256": "f" * 64,
        "functional_evidence_schema_version": wps.FUNCTIONAL_EVIDENCE_SCHEMA,
        "functional_evidence_suite_id": wps.FUNCTIONAL_EVIDENCE_SUITE_ID,
    }

    def fixture_ready():
        current = adapter.doctor()
        return {
            **current,
            "status": "passed",
            "runtime_ready": True,
            "framing_verified": True,
            "fixture_run_gate_passed": True,
            "functional_capabilities_verified": True,
            "functional_evidence_sha256": "f" * 64,
            "functional_evidence_schema_version": wps.FUNCTIONAL_EVIDENCE_SCHEMA,
            "functional_evidence_suite_id": wps.FUNCTIONAL_EVIDENCE_SUITE_ID,
        }

    adapter._assert_runtime_ready = fixture_ready  # type: ignore[method-assign]
    return trusted


def assert_cli_runtime_binding(
    testcase: unittest.TestCase,
    result: Mapping[str, Any],
    *,
    digest: str = "f" * 64,
) -> None:
    testcase.assertEqual(result.get("backend_id"), wps.BACKEND_ID)
    testcase.assertTrue(result.get("runtime_ready"))
    testcase.assertTrue(result.get("framing_verified"))
    testcase.assertTrue(result.get("fixture_run_gate_passed"))
    testcase.assertTrue(result.get("functional_capabilities_verified"))
    testcase.assertEqual(result.get("functional_evidence_sha256"), digest)
    testcase.assertEqual(
        result.get("functional_evidence_schema_version"),
        wps.FUNCTIONAL_EVIDENCE_SCHEMA,
    )
    testcase.assertEqual(
        result.get("functional_evidence_suite_id"),
        wps.FUNCTIONAL_EVIDENCE_SUITE_ID,
    )


class WPSAddinFallbackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.run_root = self.root / wps_addin.FIXTURE_ROOT_NAME
        self.run_root.mkdir(mode=0o700)
        os.chmod(self.run_root, 0o700)
        self.fixtures = self.run_root / "fixtures"
        self.fixtures.mkdir(mode=0o700)
        os.chmod(self.fixtures, 0o700)
        self.fixture = self.fixtures / "controller-fixture.pptx"
        self.fixture.write_bytes(b"controller-owned disposable pptx fixture")
        os.chmod(self.fixture, 0o600)
        self.app = make_fake_addin_app(self.root)
        self.jsaddons = self.root / "fake-wps-container/jsaddons"
        self.jsaddons.mkdir(mode=0o700, parents=True)
        os.chmod(self.jsaddons, 0o700)
        self.runner = FakeAddinRunner()
        self.adapter = wps_addin.WPSAddinFallbackAdapter(
            self.run_root,
            app_bundle=self.app,
            jsaddons_root=self.jsaddons,
            _runner=self.runner,
            _allow_test_jsaddons_root=True,
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def prepare(self, *, ttl_seconds: int = 300) -> dict[str, Any]:
        return self.adapter.prepare_fixture_session(
            self.fixture,
            operation="probe",
            payload={"probe_nonce": "a" * 64},
            ttl_seconds=ttl_seconds,
            allow_prepare=True,
        )

    @staticmethod
    def record(plan: Mapping[str, Any]) -> dict[str, Any]:
        path = Path(str(plan["session_dir"])) / "session-record.v1.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def seed_unrelated_registration(self) -> tuple[Path, dict[str, str]]:
        payload = self.jsaddons / "unrelated_1.0"
        payload.mkdir(mode=0o700)
        (payload / "keep.txt").write_text("keep", encoding="utf-8")
        attributes = {
            "version": "1.0",
            "customDomain": "",
            "url": "unrelated_1.0",
            "enable": "enable_dev",
            "type": "wpp",
            "install": "null",
            "name": "unrelated",
        }
        root = ET.Element("jsplugins")
        ET.SubElement(root, "jsplugin", attributes)
        self.adapter.publish_xml.write_bytes(wps_addin._publish_bytes(root))
        os.chmod(self.adapter.publish_xml, 0o600)
        return payload, attributes

    def assert_own_authority_absent(
        self,
        plan: Mapping[str, Any],
        unrelated: tuple[Path, Mapping[str, str]],
    ) -> None:
        payload, attributes = unrelated
        root = wps_addin._parse_publish(self.adapter.publish_xml)[0]
        observed = [dict(child.attrib) for child in root if isinstance(child.tag, str)]
        self.assertEqual(observed, [dict(attributes)])
        self.assertNotIn(plan["plugin_node"]["name"], [item.get("name") for item in observed])
        self.assertEqual((payload / "keep.txt").read_text(encoding="utf-8"), "keep")

    def write_probe_response(
        self,
        plan: Mapping[str, Any],
        receipt: Mapping[str, Any],
    ) -> Path:
        session = Path(str(plan["session_dir"]))
        request = json.loads(
            (session / "payload/mailbox/request.v1.json").read_text(encoding="utf-8")
        )
        response = {
            "schema_version": wps_addin.RESULT_SCHEMA,
            "backend_id": wps_addin.BACKEND_ID,
            "session_id": request["session_id"],
            "session_token": request["session_token"],
            "request_id": request["request_id"],
            "operation": "probe",
            "candidate_sha256": request["candidate_sha256"],
            "status": "passed",
            "payload": {
                "probe_nonce": request["payload"]["probe_nonce"],
                "host": "wpp",
                "application_name": "WPS Presentation",
                "location_protocol": "file:",
            },
            "error": None,
        }
        response_path = Path(str(receipt["target_root"])) / "mailbox/response.v1.json"
        response_path.write_text(json.dumps(response), encoding="utf-8")
        os.chmod(response_path, 0o600)
        return response_path

    def functional_evidence(self) -> tuple[Path, str]:
        baseline = self.adapter.doctor()
        evidence_root = self.root / "functional-evidence"
        evidence_root.mkdir(mode=0o700)
        os.chmod(evidence_root, 0o700)
        fixture_sha = hashlib.sha256(b"full functional fixture").hexdigest()
        capabilities = sorted(wps_addin._FUNCTIONAL_CAPABILITIES)
        bindings = []
        artifacts = []
        base_time = datetime(2026, 8, 20, 0, 0, tzinfo=timezone.utc)
        for index in range(30):
            exercised = capabilities if index == 0 else ["snapshot"]
            started = base_time + timedelta(seconds=index * 2)
            completed = started + timedelta(seconds=1)
            record = {
                "schema_version": wps_addin.FUNCTIONAL_RUN_SCHEMA,
                "backend_id": wps_addin.BACKEND_ID,
                "suite_id": wps_addin.FUNCTIONAL_EVIDENCE_SUITE_ID,
                "capability_fingerprint": baseline["capability_fingerprint"],
                "sequence": index + 1,
                "session_id": str(uuid.uuid4()),
                "request_id": str(uuid.uuid4()),
                "action_id": str(uuid.uuid4()),
                "token_sha256": hashlib.sha256(f"token-{index}".encode()).hexdigest(),
                "fixture_sha256": fixture_sha,
                "operation": "apply_patch" if index == 0 else "snapshot",
                "capabilities_exercised": exercised,
                "started_at": wps_addin._iso(started),
                "completed_at": wps_addin._iso(completed),
                "status": "passed",
                "lifecycle": {
                    name: "passed" for name in (
                        "prepared", "registered", "fixture_opened", "response_correlated",
                        "fixture_closed", "unregistered", "cleanup_verified",
                    )
                },
                "source_unchanged": True,
                "implicit_save_classification": "working_copy_only",
                "snapshot_contract_passed": True,
                "preview_gui_equivalence_passed": True,
                "intended_delta_only": True,
                "negative_tests_passed": True,
                "cleanup_complete": True,
                "network_observation": {
                    "sample_count": 1,
                    "process_identity_sha256s": [hashlib.sha256(f"process-{index}".encode()).hexdigest()],
                    "outbound_socket_tuple_sha256s": [],
                    "listening_socket_tuple_sha256s": [],
                    "persistent_process_identity_sha256s": [],
                    "persistent_service_count": 0,
                },
            }
            record_path = evidence_root / f"run-{index + 1:02d}.json"
            record_path.write_text(
                json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n",
                encoding="utf-8",
            )
            digest = hashlib.sha256(record_path.read_bytes()).hexdigest()
            binding = {"path": str(record_path), "sha256": digest}
            bindings.append(binding)
            artifacts.append(dict(binding))
        manifest = {
            "schema_version": wps_addin.FUNCTIONAL_EVIDENCE_SCHEMA,
            "host": "wps",
            "backend_id": wps_addin.BACKEND_ID,
            "suite_id": wps_addin.FUNCTIONAL_EVIDENCE_SUITE_ID,
            "status": "passed",
            "capability_fingerprint": baseline["capability_fingerprint"],
            "host_version": baseline["version"],
            "container_identity": {
                "bundle_id": wps_addin.EXPECTED_APP_BUNDLE_ID,
                "metadata_sha256": None,
            },
            "adapter_source_sha256": baseline["runtime_identity"]["adapter_source_sha256"],
            "asset_manifest": baseline["asset_manifest"],
            "consecutive_sessions": 30,
            "gates": {name: "passed" for name in wps_addin._FUNCTIONAL_GATES},
            "capabilities": {name: "passed" for name in wps_addin._FUNCTIONAL_CAPABILITIES},
            "network_observation": {
                "total_sample_count": 30,
                "process_identity_sha256s": [hashlib.sha256(b"aggregate-process").hexdigest()],
                "outbound_socket_tuple_sha256s": [],
                "listening_socket_tuple_sha256s": [],
                "persistent_process_identity_sha256s": [],
                "persistent_service_count": 0,
            },
            "fixture_sha256s": [fixture_sha],
            "evidence_artifacts": artifacts,
            "session_records": bindings,
            "created_at": "2026-08-20T01:00:00Z",
        }
        manifest_path = evidence_root / "functional-manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        return manifest_path, hashlib.sha256(manifest_path.read_bytes()).hexdigest()

    def test_addin_doctor_is_read_only_independent_and_zero_http(self) -> None:
        result = self.adapter.doctor()
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["static_status"], "passed")
        self.assertEqual(result["backend_id"], wps_addin.BACKEND_ID)
        self.assertEqual(result["protocol_id"], wps_addin.PROTOCOL_ID)
        self.assertFalse(result["runtime_ready"])
        self.assertFalse(result["functional_capabilities_verified"])
        self.assertIsNone(result["functional_evidence_sha256"])
        self.assertEqual(result["transport"]["mode"], "offline_payload_file_mailbox")
        self.assertFalse(result["transport"]["http_server"])
        self.assertFalse(result["transport"]["loopback_listener"])
        self.assertFalse(result["transport"]["cors"])
        self.assertEqual(result["transport"]["session_token_bits"], 256)
        self.assertFalse(self.adapter.publish_xml.exists())
        self.assertEqual(list(self.jsaddons.iterdir()), [])
        commands = {call[0] for call in self.runner.calls}
        self.assertEqual(commands, {"/usr/bin/codesign", "/usr/bin/lipo", "/usr/bin/pgrep"})

    def test_functional_manifest_requires_thirty_bound_lifecycles_and_never_installs(self) -> None:
        manifest_path, manifest_sha = self.functional_evidence()
        adapter = wps_addin.WPSAddinFallbackAdapter(
            self.run_root,
            app_bundle=self.app,
            jsaddons_root=self.jsaddons,
            functional_evidence_path=manifest_path,
            functional_evidence_sha256=manifest_sha,
            _runner=self.runner,
            _allow_test_jsaddons_root=True,
        )
        result = adapter.doctor()
        self.assertTrue(result["compatibility_evidence_verified"])
        self.assertTrue(result["functional_capabilities_verified"])
        self.assertTrue(result["framing_verified"])
        self.assertTrue(result["fixture_run_gate_passed"])
        self.assertEqual(result["fixture_run_count"], 30)
        self.assertFalse(result["runtime_ready"])
        self.assertFalse(result["ephemeral_runtime_installed"])
        self.assertEqual(result["status"], "blocked")
        self.assertFalse(self.adapter.publish_xml.exists())

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        duplicate = json.loads(Path(manifest["session_records"][1]["path"]).read_text(encoding="utf-8"))
        first = json.loads(Path(manifest["session_records"][0]["path"]).read_text(encoding="utf-8"))
        duplicate["token_sha256"] = first["token_sha256"]
        duplicate_path = Path(manifest["session_records"][1]["path"])
        duplicate_path.write_text(json.dumps(duplicate, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
        duplicate_sha = hashlib.sha256(duplicate_path.read_bytes()).hexdigest()
        manifest["session_records"][1]["sha256"] = duplicate_sha
        for artifact in manifest["evidence_artifacts"]:
            if artifact["path"] == str(duplicate_path):
                artifact["sha256"] = duplicate_sha
        manifest_path.write_text(json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
        tampered_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        tampered = wps_addin.WPSAddinFallbackAdapter(
            self.run_root,
            app_bundle=self.app,
            jsaddons_root=self.jsaddons,
            functional_evidence_path=manifest_path,
            functional_evidence_sha256=tampered_sha,
            _runner=self.runner,
            _allow_test_jsaddons_root=True,
        ).doctor()
        self.assertFalse(tampered["compatibility_evidence_verified"])
        self.assertFalse(tampered["functional_capabilities_verified"])
        self.assertIn("token digest is invalid or repeated", " ".join(tampered["blockers"]))

    def test_relaxed_wps_parent_accepts_0755_but_rejects_group_writable(self) -> None:
        parent = self.root / "wps-owned-parent"
        child = parent / "jsaddons"
        child.mkdir(parents=True)
        os.chmod(parent, 0o755)
        os.chmod(child, 0o755)
        descriptor, _ = wps_addin._open_directory_chain(
            parent,
            child,
            context="0755 WPS parent fixture",
            exact_mode=False,
        )
        os.close(descriptor)
        os.chmod(child, 0o775)
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "group- or world-writable"):
            wps_addin._open_directory_chain(
                parent,
                child,
                context="writable WPS parent fixture",
                exact_mode=False,
            )

    def test_publish_restore_succeeds_under_0755_wps_parent(self) -> None:
        parent = self.root / "wps-0755-jsaddons"
        parent.mkdir(mode=0o755)
        os.chmod(parent, 0o755)
        publish = parent / "publish.xml"
        before = b'<?xml version="1.0" encoding="UTF-8"?>\n<jsplugins />\n'
        after = b'<?xml version="1.0" encoding="UTF-8"?>\n<jsplugins><jsplugin name="gorden" /></jsplugins>\n'
        publish.write_bytes(before)
        _, original_identity = wps_addin._bounded_owner_read(
            publish,
            root=parent,
            max_bytes=wps_addin.MAX_PUBLISH_XML_BYTES,
            context="0755 publish before",
            exact_directory_mode=False,
        )
        written = wps_addin._atomic_write(
            publish,
            after,
            limit=wps_addin.MAX_PUBLISH_XML_BYTES,
            expected_before=original_identity,
            root=parent,
            exact_directory_mode=False,
        )
        wps_addin._restore_publish(
            publish,
            before_bytes=before,
            expected_current=written,
        )
        self.assertEqual(publish.read_bytes(), before)

    def test_wps_owned_0755_root_keeps_private_payload_lifecycle(self) -> None:
        """A WPS-owned parent stays 0755 while controller descendants stay private."""

        os.chmod(self.jsaddons, 0o755)
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertEqual(stat.S_IMODE(os.lstat(self.jsaddons).st_mode), 0o755)

        target = Path(receipt["target_root"])
        self.assertEqual(stat.S_IMODE(os.lstat(target).st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(os.lstat(target / "mailbox").st_mode), 0o700)
        request = json.loads(
            (Path(plan["session_dir"]) / "payload/mailbox/request.v1.json").read_text(
                encoding="utf-8"
            )
        )
        response_path = target / "mailbox/response.v1.json"
        response_path.write_text(
            json.dumps(
                {
                    "schema_version": wps_addin.RESULT_SCHEMA,
                    "backend_id": wps_addin.BACKEND_ID,
                    "session_id": request["session_id"],
                    "session_token": request["session_token"],
                    "request_id": request["request_id"],
                    "operation": "probe",
                    "candidate_sha256": request["candidate_sha256"],
                    "status": "passed",
                    "payload": {
                        "probe_nonce": request["payload"]["probe_nonce"],
                        "host": "wpp",
                        "application_name": "WPS Presentation",
                        "location_protocol": "file:",
                    },
                    "error": None,
                }
            ),
            encoding="utf-8",
        )
        os.chmod(response_path, 0o600)
        self.assertEqual(self.adapter.read_result(plan["session_dir"])["status"], "passed")
        cleanup = self.adapter.unregister_temporary_session(
            plan["session_dir"],
            allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertTrue(cleanup["payload_removed"])
        self.assertEqual(stat.S_IMODE(os.lstat(self.jsaddons).st_mode), 0o755)

    def test_wps_owned_root_rejects_writable_or_symlinked_parent(self) -> None:
        for mode in (0o775, 0o777):
            with self.subTest(mode=oct(mode)):
                plan = self.prepare()
                os.chmod(self.jsaddons, mode)
                with self.assertRaisesRegex(
                    wps_addin.WPSAddinSecurityError, "group- or world-writable"
                ):
                    self.adapter.register_temporary_session(
                        plan["session_dir"],
                        allow_registration=True,
                        safe_window=True,
                        registration_action_id=plan["registration_action_id"],
                    )
                self.assertFalse(Path(plan["target_payload"]).exists())
                os.chmod(self.jsaddons, 0o700)

        plan = self.prepare()
        real_root = self.root / "real-jsaddons"
        self.jsaddons.rename(real_root)
        self.jsaddons.symlink_to(real_root, target_is_directory=True)
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "must not be a symlink"):
            self.adapter.register_temporary_session(
                plan["session_dir"],
                allow_registration=True,
                safe_window=True,
                registration_action_id=plan["registration_action_id"],
            )
        self.assertFalse((real_root / Path(plan["target_payload"]).name).exists())

    def test_wps_owned_root_rejects_nonprivate_controller_descendant(self) -> None:
        os.chmod(self.jsaddons, 0o755)
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        target = Path(receipt["target_root"])
        os.chmod(target, 0o755)
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "mode 0700"):
            self.adapter.read_result(plan["session_dir"])

    def test_wps_root_wrong_owner_is_rejected_before_descriptor_access(self) -> None:
        real_lstat = wps_addin.os.lstat
        root = self.jsaddons.absolute()

        def wrong_owner(path, *args, **kwargs):
            observed = real_lstat(path, *args, **kwargs)
            if Path(path).absolute() == root:
                fields = list(observed)
                fields[4] = observed.st_uid + 1
                return os.stat_result(fields)
            return observed

        with mock.patch.object(wps_addin.os, "lstat", side_effect=wrong_owner):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "owner directory"):
                self.adapter._ensure_registration_root()

    def test_registration_root_swap_never_writes_replacement_tree(self) -> None:
        plan = self.prepare()
        original_root = self.root / "locked-original-jsaddons"
        replacement_root = self.jsaddons
        real_atomic_write = wps_addin._atomic_write
        swapped = False

        def swap_before_publish(path, data, **kwargs):
            nonlocal swapped
            if Path(path) == self.adapter.publish_xml and not swapped:
                swapped = True
                replacement_root.rename(original_root)
                replacement_root.mkdir(mode=0o700)
                (replacement_root / "foreign.txt").write_text("foreign", encoding="utf-8")
            return real_atomic_write(path, data, **kwargs)

        with mock.patch.object(wps_addin, "_atomic_write", side_effect=swap_before_publish):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "root changed"):
                self.adapter.register_temporary_session(
                    plan["session_dir"],
                    allow_registration=True,
                    safe_window=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertTrue(swapped)
        self.assertEqual((replacement_root / "foreign.txt").read_text(encoding="utf-8"), "foreign")
        self.assertFalse(self.adapter.publish_xml.exists())
        self.assertFalse((replacement_root / Path(plan["target_payload"]).name).exists())

    def test_cleanup_swap_after_validation_never_writes_replacement_tree(self) -> None:
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        original_root = self.root / "cleanup-locked-original-jsaddons"
        replacement_root = self.jsaddons
        real_scan = wps_addin._scan_private_payload_at
        swapped = False

        def scan_then_swap(descriptor, **kwargs):
            nonlocal swapped
            result = real_scan(descriptor, **kwargs)
            if not swapped:
                replacement_root.rename(original_root)
                replacement_root.mkdir(mode=0o700)
                (replacement_root / "foreign.txt").write_text("foreign", encoding="utf-8")
                swapped = True
            return result

        with mock.patch.object(wps_addin, "_scan_private_payload_at", side_effect=scan_then_swap):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "root changed"):
                self.adapter.unregister_temporary_session(
                    plan["session_dir"],
                    allow_cleanup=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertTrue(swapped)
        self.assertEqual((replacement_root / "foreign.txt").read_text(encoding="utf-8"), "foreign")
        self.assertFalse(self.adapter.publish_xml.exists())
        self.assertFalse((replacement_root / Path(receipt["target_root"]).name).exists())

    def test_payload_copy_mkdir_race_retains_foreign_destination(self) -> None:
        plan = self.prepare()
        source = Path(plan["session_dir"]) / "payload"
        target = Path(plan["target_payload"])
        expected = self.record(plan)["payload_manifest"]
        real_mkdir = os.mkdir

        def racing_mkdir(path, mode=0o777, *, dir_fd=None):
            candidate = Path(path) if dir_fd is None else None
            if candidate == target:
                real_mkdir(path, mode)
                (target / "foreign.txt").write_text("foreign", encoding="utf-8")
                raise FileExistsError("fixture destination race")
            return real_mkdir(path, mode, dir_fd=dir_fd)

        with mock.patch.object(wps_addin.os, "mkdir", side_effect=racing_mkdir):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "appeared during"):
                wps_addin._copy_payload(source, target, expected)
        self.assertEqual((target / "foreign.txt").read_text(encoding="utf-8"), "foreign")

    def test_locked_copy_rolls_back_mid_copy_and_hash_failures(self) -> None:
        plan = self.prepare()
        source = Path(plan["session_dir"]) / "payload"
        expected = self.record(plan)["payload_manifest"]
        lock, root_fd, lock_path, lock_identity = self.adapter._registration_lock()
        root_identity = wps_addin._directory_identity(os.fstat(root_fd))
        target_name = "copy-rollback"
        real_read = wps_addin._bounded_owner_read_at
        calls = 0

        def fail_after_first_copy(descriptor, name, **kwargs):
            nonlocal calls
            result = real_read(descriptor, name, **kwargs)
            if kwargs.get("context") == "registered payload file":
                calls += 1
                if calls == 1:
                    raise OSError("fixture mid-copy failure")
            return result

        try:
            with mock.patch.object(wps_addin, "_bounded_owner_read_at", side_effect=fail_after_first_copy):
                with self.assertRaisesRegex(OSError, "mid-copy failure"):
                    wps_addin._copy_payload_at(
                        source, target_name, expected,
                        root=self.jsaddons, root_descriptor=root_fd, root_identity=root_identity,
                    )
            with self.assertRaises(FileNotFoundError):
                os.stat(target_name, dir_fd=root_fd, follow_symlinks=False)

            bad_expected = dict(expected)
            first = next(iter(sorted(bad_expected)))
            bad_expected[first] = {**bad_expected[first], "sha256": "0" * 64}
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "does not match"):
                wps_addin._copy_payload_at(
                    source, target_name, bad_expected,
                    root=self.jsaddons, root_descriptor=root_fd, root_identity=root_identity,
                )
            with self.assertRaises(FileNotFoundError):
                os.stat(target_name, dir_fd=root_fd, follow_symlinks=False)
        finally:
            self.adapter._release_lock(lock, root_fd, lock_path, lock_identity)

    def test_partial_copy_rollback_intermediate_swap_before_rmdir_retains_foreign_replacement(self) -> None:
        plan = self.prepare()
        source = Path(plan["session_dir"]) / "payload"
        expected = self.record(plan)["payload_manifest"]
        lock, root_fd, lock_path, lock_identity = self.adapter._registration_lock()
        root_identity = wps_addin._directory_identity(os.fstat(root_fd))
        target_name = "copy-rollback-directory-race"
        target = self.jsaddons / target_name
        mailbox = target / "mailbox"
        moved = self.root / "controller-created-mailbox-retained"
        real_read = wps_addin._bounded_owner_read_at
        real_open_directory = wps_addin._open_private_directory_at
        registered_reads = 0
        partial_mailbox_opens = 0
        replacement_identity: tuple[int, int] | None = None

        def fail_after_first_nested_copy(descriptor, name, **kwargs):
            nonlocal registered_reads
            result = real_read(descriptor, name, **kwargs)
            if kwargs.get("context") == "registered payload file":
                registered_reads += 1
                if registered_reads == 3:
                    raise OSError("fixture nested-copy failure")
            return result

        def open_then_replace_intermediate(descriptor, name, **kwargs):
            nonlocal partial_mailbox_opens, replacement_identity
            result = real_open_directory(descriptor, name, **kwargs)
            if name == "mailbox" and kwargs.get("context") == "partial payload cleanup":
                partial_mailbox_opens += 1
                if partial_mailbox_opens == 2:
                    mailbox.rename(moved)
                    mailbox.mkdir(mode=0o700)
                    os.chmod(mailbox, 0o700)
                    replacement = mailbox.lstat()
                    self.assertTrue(stat.S_ISDIR(replacement.st_mode))
                    self.assertFalse(stat.S_ISLNK(replacement.st_mode))
                    self.assertEqual(stat.S_IMODE(replacement.st_mode), 0o700)
                    replacement_identity = (replacement.st_dev, replacement.st_ino)
            return result

        try:
            with mock.patch.object(
                wps_addin, "_bounded_owner_read_at", side_effect=fail_after_first_nested_copy
            ), mock.patch.object(
                wps_addin, "_open_private_directory_at", side_effect=open_then_replace_intermediate
            ):
                with self.assertRaises(Exception) as raised:
                    wps_addin._copy_payload_at(
                        source, target_name, expected,
                        root=self.jsaddons, root_descriptor=root_fd, root_identity=root_identity,
                    )
            self.assertIsInstance(raised.exception, wps_addin.WPSAddinSecurityError)
            self.assertIn("exact cleanup was incomplete", str(raised.exception))
            self.assertIsNotNone(replacement_identity)
            retained = mailbox.lstat()
            self.assertEqual((retained.st_dev, retained.st_ino), replacement_identity)
            self.assertTrue(stat.S_ISDIR(retained.st_mode))
            self.assertFalse(stat.S_ISLNK(retained.st_mode))
            self.assertEqual(stat.S_IMODE(retained.st_mode), 0o700)
        finally:
            self.adapter._release_lock(lock, root_fd, lock_path, lock_identity)

    def test_payload_cleanup_leaf_swap_after_read_retains_foreign_replacement(self) -> None:
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        target = Path(receipt["target_root"])
        leaf = target / "js/main.js"
        moved = target / "js/main-original.js"
        real_read = wps_addin._bounded_owner_read_at
        reads = 0

        def read_then_swap(descriptor, name, **kwargs):
            nonlocal reads
            result = real_read(descriptor, name, **kwargs)
            if name == "main.js" and kwargs.get("context") == "temporary payload cleanup":
                reads += 1
                if reads == 3:
                    leaf.rename(moved)
                    leaf.write_text("foreign", encoding="utf-8")
                    os.chmod(leaf, 0o600)
            return result

        with mock.patch.object(wps_addin, "_bounded_owner_read_at", side_effect=read_then_swap):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "cleanup is incomplete"):
                self.adapter.unregister_temporary_session(
                    plan["session_dir"], allow_cleanup=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertEqual(leaf.read_text(encoding="utf-8"), "foreign")

    def test_restore_failure_retains_registered_payload_and_load_authority(self) -> None:
        original_xml = b'<?xml version="1.0" encoding="UTF-8"?>\n<jsplugins />\n'
        self.adapter.publish_xml.write_bytes(original_xml)
        os.chmod(self.adapter.publish_xml, 0o600)
        plan = self.prepare()
        real_atomic_json = wps_addin._atomic_json

        def fail_receipt(path, value, *, limit=wps_addin.MAX_MAILBOX_BYTES, root=None):
            if Path(path).name == "registration-receipt.v1.json":
                raise OSError("fixture receipt failure")
            return real_atomic_json(path, value, limit=limit, root=root)

        with mock.patch.object(wps_addin, "_atomic_json", side_effect=fail_receipt), mock.patch.object(
            wps_addin,
            "_restore_publish",
            side_effect=OSError("fixture restore failure"),
        ):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "rollback was incomplete"):
                self.adapter.register_temporary_session(
                    plan["session_dir"],
                    allow_registration=True,
                    safe_window=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertTrue(Path(plan["target_payload"]).is_dir())
        names = [
            child.attrib.get("name")
            for child in wps_addin._parse_publish(self.adapter.publish_xml)[0]
        ]
        self.assertIn(plan["plugin_node"]["name"], names)

    def test_registration_lock_identity_swap_never_unlinks_foreign_lock(self) -> None:
        descriptor, parent_descriptor, lock, identity = self.adapter._registration_lock()
        moved = self.jsaddons / "original-lock-retained"
        lock.rename(moved)
        lock.write_text("foreign\n", encoding="utf-8")
        os.chmod(lock, 0o600)
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "foreign lock was retained"):
            self.adapter._release_lock(descriptor, parent_descriptor, lock, identity)
        self.assertEqual(lock.read_text(encoding="utf-8"), "foreign\n")

    def test_hosts_router_never_falls_back_from_approved_addin_to_wpscli(self) -> None:
        calls: list[dict[str, Any]] = []

        class FakeAddin:
            def __init__(self, run_root, **kwargs):
                calls.append({"kind": "init", "run_root": run_root, **kwargs})

            def doctor(self):
                return {"host": "wps", "backend_id": wps_addin.BACKEND_ID, "status": "blocked"}

            def apply_patch(self, source, patch, *, action_context=None):
                calls.append({"kind": "apply", "source": source, "patch": patch, "action_context": action_context})
                return {"host": "wps", "backend_id": wps_addin.BACKEND_ID, "status": "blocked"}

            def validate(self, source, *, b9_evidence=None, pages=None, action_context=None):
                calls.append({
                    "kind": "validate", "source": source, "b9_evidence": b9_evidence,
                    "pages": pages, "action_context": action_context,
                })
                return {"host": "wps", "backend_id": wps_addin.BACKEND_ID, "status": "blocked"}

        def forbidden_cli(*args, **kwargs):
            raise AssertionError("WPSCLI fallback must not be called")

        module = types.SimpleNamespace(
            WPSAddinFallbackAdapter=FakeAddin,
            apply_patch=forbidden_cli,
            doctor_wps=forbidden_cli,
        )
        config = {
            "backend_id": wps_addin.BACKEND_ID,
            "functional_evidence_path": "/fixed/evidence.json",
            "functional_evidence_sha256": "a" * 64,
        }
        with mock.patch.object(host_controller, "_import_adapter", return_value=module):
            doctor = host_controller.call_doctor("wps", run_root=self.run_root, backend_config=config)
            applied = host_controller.call_apply_patch(
                "wps",
                source_pptx=self.fixture,
                patch={"schema_version": "ppt_patch.v1"},
                run_root=self.run_root,
                backend_config=config,
                action_context={
                    "action_id": str(uuid.uuid4()),
                    "allow_registration": True,
                    "safe_window": True,
                },
            )
            validated = host_controller.call_validate(
                "wps",
                pptx_path=self.fixture,
                run_root=self.run_root,
                pages=[1],
                backend_config=config,
                action_context={
                    "action_id": str(uuid.uuid4()),
                    "allow_registration": True,
                    "safe_window": True,
                },
            )
        self.assertEqual(doctor["backend_id"], wps_addin.BACKEND_ID)
        self.assertEqual(applied["backend_id"], wps_addin.BACKEND_ID)
        self.assertEqual(validated["backend_id"], wps_addin.BACKEND_ID)
        self.assertEqual(
            [item["kind"] for item in calls],
            ["init", "init", "apply", "init", "validate"],
        )
        with self.assertRaisesRegex(host_controller.CoreError, "unknown WPS backend"):
            host_controller._backend_id("wps", {"backend_id": "gorden.wps.unknown"})

    def run_fake_main(self, plan: Mapping[str, Any], scenario: str) -> dict[str, Any]:
        session = Path(str(plan["session_dir"]))
        completed = subprocess.run(
            [
                "/usr/bin/env", "node",
                str(SKILL_ROOT / "tests/wps_addin_fake_host.js"),
                str(session / "payload/js/main.js"),
                str(session / "payload/mailbox/request.v1.json"),
                scenario,
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        return json.loads(completed.stdout)

    def test_generated_mac_entry_polls_exact_fixture_and_starts_only_once(self) -> None:
        plan = self.prepare()
        payload = Path(str(plan["session_dir"])) / "payload"
        observed = {
            path.relative_to(payload).as_posix()
            for path in payload.rglob("*")
            if path.is_file() and not path.relative_to(payload).as_posix().startswith("mailbox/")
        }
        self.assertEqual(observed, {"ribbon.xml", "js/main.js"})
        self.assertFalse((payload / "index.html").exists())
        self.assertFalse((payload / "manifest.xml").exists())

        result = self.run_fake_main(plan, "poll_then_ready")
        request = json.loads((payload / "mailbox/request.v1.json").read_text(encoding="utf-8"))
        self.assertIsNone(result["thrown"])
        self.assertEqual(result["writes"], 1)
        self.assertEqual(result["ticks"], 2)
        self.assertEqual(result["task_pane_calls"], 0)
        self.assertEqual(result["forbidden_calls"], 0)
        self.assertEqual(result["legacy_file_calls"], 0)
        self.assertEqual(result["legacy_two_argument_write_calls"], 0)
        self.assertGreaterEqual(result["exists_calls"], 3)
        self.assertGreaterEqual(result["read_calls"], 2)
        self.assertEqual(result["write_calls"], 1)
        self.assertEqual(result["response"]["status"], "passed")
        self.assertEqual(result["response"]["request_id"], request["request_id"])
        self.assertEqual(result["response"]["session_token"], request["session_token"])

    def test_generated_mac_entry_fails_closed_for_negative_host_states(self) -> None:
        for scenario in (
            "bad_correlation", "expired", "unexpected_document",
            "preexisting_response", "missing_apis", "missing_exists",
            "missing_read", "missing_write", "exists_unexpected",
            "read_false", "write_false", "write_unexpected",
            "readback_mismatch",
        ):
            with self.subTest(scenario=scenario):
                plan = self.prepare()
                result = self.run_fake_main(plan, scenario)
                self.assertEqual(result["forbidden_calls"], 0)
                self.assertEqual(result["task_pane_calls"], 0)
                self.assertEqual(result["legacy_file_calls"], 0)
                self.assertEqual(result["legacy_two_argument_write_calls"], 0)
                if scenario == "unexpected_document":
                    self.assertIsNone(result["thrown"])
                    self.assertEqual(result["writes"], 1)
                    self.assertEqual(
                        result["response"]["error"]["code"],
                        "unexpected_user_document_present",
                    )
                elif scenario == "preexisting_response":
                    self.assertIn("response_path_already_exists", result["thrown"])
                    self.assertEqual(result["writes"], 0)
                    self.assertEqual(result["response_text"], "foreign response bytes")
                elif scenario == "readback_mismatch":
                    self.assertIn("readback", result["thrown"])
                    self.assertEqual(result["writes"], 1)
                    self.assertEqual(result["write_calls"], 1)
                else:
                    self.assertIsNotNone(result["thrown"])
                    self.assertEqual(result["writes"], 0)

    def test_prepare_is_private_unregistered_and_token_redacted(self) -> None:
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "allow_prepare"):
            self.adapter.prepare_fixture_session(
                self.fixture,
                operation="probe",
                payload={"probe_nonce": "a" * 64},
            )
        source_before = wps._source_fingerprint(self.fixture)
        plan = self.prepare()
        source_after = wps._source_fingerprint(self.fixture)
        self.assertEqual(source_after, source_before)
        self.assertEqual(plan["session_token"], "redacted")
        self.assertEqual(plan["backend_id"], wps_addin.BACKEND_ID)
        self.assertFalse(plan["network_listener"])
        self.assertFalse(plan["persistent_service"])
        self.assertFalse(plan["starts_wps"])
        self.assertFalse(self.adapter.publish_xml.exists())
        self.assertEqual(list(self.jsaddons.iterdir()), [])

        record = self.record(plan)
        request_path = Path(plan["session_dir"]) / "payload/mailbox/request.v1.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        self.assertRegex(request["session_token"], r"^[0-9a-f]{64}$")
        self.assertEqual(
            hashlib.sha256(request["session_token"].encode("ascii")).hexdigest(),
            record["token_sha256"],
        )
        self.assertNotIn(request["session_token"], json.dumps(plan, sort_keys=True))
        source_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in sorted((Path(plan["session_dir"]) / "payload").rglob("*.js"))
        )
        for forbidden in ("fetch(", "XMLHttpRequest", "WebSocket", "ExecFunc", "LaunchAgent"):
            self.assertNotIn(forbidden, source_text)

    def test_prepare_rejects_customer_roots_paths_and_untyped_operations(self) -> None:
        customer_root = self.root / "customer"
        customer_root.mkdir(mode=0o700)
        customer = customer_root / "customer.pptx"
        customer.write_bytes(b"customer")
        customer_adapter = wps_addin.WPSAddinFallbackAdapter(
            customer_root,
            app_bundle=self.app,
            jsaddons_root=self.jsaddons,
            _runner=self.runner,
            _allow_test_jsaddons_root=True,
        )
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "named exactly"):
            customer_adapter.prepare_fixture_session(
                customer,
                operation="probe",
                payload={"probe_nonce": "a" * 64},
                allow_prepare=True,
            )
        outside = self.root / "outside.pptx"
        outside.write_bytes(b"outside")
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "direct child"):
            self.adapter.prepare_fixture_session(
                outside,
                operation="probe",
                payload={"probe_nonce": "a" * 64},
                allow_prepare=True,
            )
        with self.assertRaisesRegex(wps_addin.WPSAddinProtocolError, "allowlist"):
            self.adapter.prepare_fixture_session(
                self.fixture,
                operation="javascript",
                payload={},
                allow_prepare=True,
            )
        with self.assertRaisesRegex(wps_addin.WPSAddinProtocolError, "keys mismatch"):
            self.adapter.prepare_fixture_session(
                self.fixture,
                operation="probe",
                payload={"probe_nonce": "a" * 64, "script": "ignored"},
                allow_prepare=True,
            )

    def test_load_request_refuses_oversize_leaf_and_intermediate_symlink(self) -> None:
        plan = self.prepare()
        session = Path(plan["session_dir"])
        request = session / "payload/mailbox/request.v1.json"
        request.write_bytes(b"{" + b" " * wps_addin.MAX_MAILBOX_BYTES + b"}")
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "exceeds the safety limit"):
            self.adapter.register_temporary_session(
                session,
                allow_registration=True,
                safe_window=True,
                registration_action_id=plan["registration_action_id"],
            )

        plan = self.prepare()
        session = Path(plan["session_dir"])
        mailbox = session / "payload/mailbox"
        outside = self.root / "outside-mailbox"
        mailbox.rename(outside)
        mailbox.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "symlink"):
            self.adapter.register_temporary_session(
                session,
                allow_registration=True,
                safe_window=True,
                registration_action_id=plan["registration_action_id"],
            )

    def test_read_result_refuses_target_mailbox_intermediate_symlink(self) -> None:
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        target = Path(receipt["target_root"])
        mailbox = target / "mailbox"
        outside = self.root / "outside-target-mailbox"
        mailbox.rename(outside)
        mailbox.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "symlink"):
            self.adapter.read_result(plan["session_dir"])

    def test_source_audit_rejects_network_script_clipboard_and_cors(self) -> None:
        for source in (
            "fetch('/anything')",
            "new XMLHttpRequest()",
            "new WebSocket('ws:' + '/anything')",
            "browser.ExecFunc('anything')",
            "navigator.clipboard.readText()",
            "Access-Control-Allow-Origin: *",
            "new Function('return 1')",
        ):
            with self.subTest(source=source):
                with self.assertRaises(wps_addin.WPSAddinSecurityError):
                    wps_addin.audit_addin_source(source)

    def test_fixed_mac_asset_audit_rejects_extra_missing_remote_and_callback_mismatch(self) -> None:
        source_assets = SKILL_ROOT / "assets/wps/addin"
        for scenario in ("extra", "missing", "remote", "callback", "unsafe_xml"):
            with self.subTest(scenario=scenario):
                root = self.root / f"assets-{scenario}"
                shutil.copytree(source_assets, root)
                if scenario == "extra":
                    (root / "index.html").write_text("foreign", encoding="utf-8")
                elif scenario == "missing":
                    (root / "js/main.js").unlink()
                elif scenario == "remote":
                    main = root / "js/main.js"
                    main.write_text(
                        main.read_text(encoding="utf-8") + "\nfetch('/remote');\n",
                        encoding="utf-8",
                    )
                elif scenario == "callback":
                    ribbon = root / "ribbon.xml"
                    ribbon.write_text(
                        ribbon.read_text(encoding="utf-8").replace(
                            'onLoad="OnAddInLoad"', 'onLoad="ribbon.OnAddinLoad"'
                        ),
                        encoding="utf-8",
                    )
                else:
                    ribbon = root / "ribbon.xml"
                    ribbon.write_text(
                        '<!DOCTYPE x [<!ENTITY y "z">]>\n'
                        + ribbon.read_text(encoding="utf-8"),
                        encoding="utf-8",
                    )
                with self.assertRaises(wps_addin.WPSAddinSecurityError):
                    wps_addin._safe_asset_manifest(root)

    def test_registration_needs_action_time_permission_and_exact_action_id(self) -> None:
        plan = self.prepare()
        with self.assertRaises(wps_addin.WPSAddinRegistrationPermissionRequired):
            self.adapter.register_temporary_session(plan["session_dir"])
        with self.assertRaises(wps_addin.WPSAddinRegistrationPermissionRequired):
            self.adapter.register_temporary_session(
                plan["session_dir"],
                allow_registration=True,
                safe_window=True,
                registration_action_id="wrong",
            )
        self.assertFalse(self.adapter.publish_xml.exists())

    def test_registration_and_cleanup_touch_only_own_node_and_payload(self) -> None:
        existing_payload = self.jsaddons / "existing_1.0"
        existing_payload.mkdir(mode=0o700)
        (existing_payload / "keep.txt").write_text("keep", encoding="utf-8")
        existing_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<jsplugins><jsplugin version="1.0" customDomain="" url="existing_1.0" '
            'enable="enable_dev" type="wpp" install="null" name="existing" /></jsplugins>\n'
        )
        self.adapter.publish_xml.write_text(existing_xml, encoding="utf-8")
        os.chmod(self.adapter.publish_xml, 0o600)
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        target = Path(receipt["target_root"])
        self.assertTrue(target.is_dir())
        self.assertTrue((target / "mailbox/fixture.pptx").is_file())
        root = wps_addin._parse_publish(self.adapter.publish_xml)[0]
        names = [child.attrib.get("name") for child in root]
        self.assertIn("existing", names)
        self.assertIn(plan["plugin_node"]["name"], names)
        self.assertEqual((existing_payload / "keep.txt").read_text(encoding="utf-8"), "keep")
        cleanup = self.adapter.unregister_temporary_session(
            plan["session_dir"],
            allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertTrue(cleanup["registration_removed"])
        self.assertTrue(cleanup["payload_removed"])
        self.assertFalse(target.exists())
        remaining = wps_addin._parse_publish(self.adapter.publish_xml)[0]
        self.assertEqual([child.attrib.get("name") for child in remaining], ["existing"])
        self.assertEqual((existing_payload / "keep.txt").read_text(encoding="utf-8"), "keep")

    def test_blockhost_absent_before_session_created_file_is_removed_by_cas(self) -> None:
        blockhost = self.jsaddons / "jsaddinblockhost.ini"
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        opaque = b"\x00opaque WPS host bytes\xff\n"
        blockhost.write_bytes(opaque)
        os.chmod(blockhost, 0o600)
        cleanup = self.adapter.unregister_temporary_session(
            plan["session_dir"], allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertFalse(blockhost.exists())
        self.assertEqual(cleanup["blockhost_state"], "removed_session_created_file")
        self.assertEqual(cleanup["blockhost_current_sha256"], hashlib.sha256(opaque).hexdigest())
        self.assertIsNone(cleanup["blockhost_before_sha256"])
        stored = json.loads(
            (Path(plan["session_dir"]) / "registration-receipt.v1.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            set(stored["blockhost_before"]),
            {"existed", "sha256", "identity", "snapshot"},
        )
        self.assertFalse(stored["blockhost_before"]["existed"])
        self.assertNotIn("opaque WPS host bytes", json.dumps(stored, sort_keys=True))
        self.assertFalse(Path(receipt["target_root"]).exists())
        later_foreign = b"later unrelated opaque state\n"
        blockhost.write_bytes(later_foreign)
        os.chmod(blockhost, 0o600)
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "blockhost rollback is blocked"):
            self.adapter.unregister_temporary_session(
                plan["session_dir"], allow_cleanup=True,
                registration_action_id=plan["registration_action_id"],
            )
        self.assertEqual(blockhost.read_bytes(), later_foreign)

    def test_blockhost_appearing_after_clean_doctor_refuses_registration_without_authority(self) -> None:
        blockhost = self.jsaddons / "jsaddinblockhost.ini"
        original = b"\x00preexisting opaque host state\xfe\n"
        plan = self.prepare()
        real_doctor = self.adapter.doctor

        def clean_then_appears():
            result = real_doctor()
            self.assertFalse(result["blockhost"]["present"])
            blockhost.write_bytes(original)
            os.chmod(blockhost, 0o640)
            return result

        with mock.patch.object(self.adapter, "doctor", side_effect=clean_then_appears):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "dirty blockhost baseline"):
                self.adapter.register_temporary_session(
                    plan["session_dir"], allow_registration=True, safe_window=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertEqual(blockhost.read_bytes(), original)
        self.assertEqual(stat.S_IMODE(blockhost.stat().st_mode), 0o640)
        snapshot = Path(plan["session_dir"]) / "blockhost-before.v1.bin"
        self.assertEqual(snapshot.read_bytes(), original)
        self.assertFalse((Path(plan["session_dir"]) / "registration-receipt.v1.json").exists())
        self.assertFalse(self.adapter.publish_xml.exists())
        self.assertFalse(Path(plan["target_payload"]).exists())
        self.assertFalse(self.adapter.authaddin_json.exists())

    def test_blockhost_appearing_after_snapshot_before_publish_rolls_back_payload(self) -> None:
        blockhost = self.jsaddons / "jsaddinblockhost.ini"
        opaque = b"concurrent opaque state after snapshot\n"
        plan = self.prepare()
        real_copy = wps_addin._copy_payload_at

        def copy_then_appear(*args, **kwargs):
            result = real_copy(*args, **kwargs)
            blockhost.write_bytes(opaque)
            os.chmod(blockhost, 0o600)
            return result

        with mock.patch.object(wps_addin, "_copy_payload_at", side_effect=copy_then_appear):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "dirty blockhost baseline"):
                self.adapter.register_temporary_session(
                    plan["session_dir"], allow_registration=True, safe_window=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertEqual(blockhost.read_bytes(), opaque)
        self.assertFalse(self.adapter.publish_xml.exists())
        self.assertFalse(Path(plan["target_payload"]).exists())
        self.assertFalse((Path(plan["session_dir"]) / "registration-receipt.v1.json").exists())

    def test_blockhost_symlink_or_oversize_blocks_after_publish_revocation(self) -> None:
        for kind in ("symlink", "oversize"):
            with self.subTest(kind=kind):
                self.tearDown()
                self.setUp()
                blockhost = self.jsaddons / "jsaddinblockhost.ini"
                plan = self.prepare()
                receipt = self.adapter.register_temporary_session(
                    plan["session_dir"], allow_registration=True, safe_window=True,
                    registration_action_id=plan["registration_action_id"],
                )
                if kind == "symlink":
                    outside = self.root / "foreign-blockhost.ini"
                    outside.write_bytes(b"foreign opaque bytes\n")
                    blockhost.symlink_to(outside)
                else:
                    blockhost.write_bytes(b"x" * (wps_addin.MAX_BLOCKHOST_BYTES + 1))
                    os.chmod(blockhost, 0o600)
                with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "blockhost rollback is blocked"):
                    self.adapter.unregister_temporary_session(
                        plan["session_dir"], allow_cleanup=True,
                        registration_action_id=plan["registration_action_id"],
                    )
                self.assertTrue(Path(receipt["target_root"]).exists())
                if self.adapter.publish_xml.exists():
                    self.assertNotIn(
                        plan["plugin_node"]["name"],
                        [child.attrib.get("name") for child in wps_addin._parse_publish(self.adapter.publish_xml)[0]],
                    )
                evidence = json.loads(
                    (Path(plan["session_dir"]) / "cleanup-receipt.v1.json").read_text(encoding="utf-8")
                )
                self.assertEqual(evidence["blockhost_state"], "blocked")
                self.assertNotIn("foreign opaque bytes", json.dumps(evidence, sort_keys=True))

    def test_blockhost_remove_cas_race_retains_foreign_replacement_and_payload(self) -> None:
        blockhost = self.jsaddons / "jsaddinblockhost.ini"
        created = b"session-created opaque state\n"
        foreign = b"foreign replacement after validation\n"
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        blockhost.write_bytes(created)
        os.chmod(blockhost, 0o600)
        real_unlink = wps_addin._unlink_expected_file

        def replace_before_unlink(path, **kwargs):
            if Path(path) == blockhost:
                blockhost.write_bytes(foreign)
                os.chmod(blockhost, 0o600)
            return real_unlink(path, **kwargs)

        with mock.patch.object(wps_addin, "_unlink_expected_file", side_effect=replace_before_unlink):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "blockhost rollback is blocked"):
                self.adapter.unregister_temporary_session(
                    plan["session_dir"], allow_cleanup=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertEqual(blockhost.read_bytes(), foreign)
        self.assertTrue(Path(receipt["target_root"]).exists())
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "blockhost rollback is blocked"):
            self.adapter.unregister_temporary_session(
                plan["session_dir"], allow_cleanup=True,
                registration_action_id=plan["registration_action_id"],
            )
        self.assertEqual(blockhost.read_bytes(), foreign)
        self.assertTrue(Path(receipt["target_root"]).exists())
        blockhost.unlink()
        recovered = self.adapter.unregister_temporary_session(
            plan["session_dir"], allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertEqual(recovered["blockhost_state"], "externally_restored_to_absent")
        self.assertFalse(Path(receipt["target_root"]).exists())

    def test_doctor_reports_opaque_blockhost_residual_as_clean_start_blocker(self) -> None:
        blockhost = self.jsaddons / "jsaddinblockhost.ini"
        blockhost.write_bytes(b"undocumented opaque state\n")
        os.chmod(blockhost, 0o600)
        doctor = self.adapter.doctor()
        self.assertTrue(doctor["blockhost"]["present"])
        self.assertEqual(doctor["blockhost"]["status"], "opaque_present")
        self.assertTrue(any("blockhost" in item for item in doctor["blockers"]))
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "clean.*blockhost"):
            self.prepare()

    def test_authaddin_cancel_delta_restores_exact_original_bytes(self) -> None:
        original = b'{ "wpp": { "namelist": null } }\n'
        self.adapter.authaddin_json.write_bytes(original)
        os.chmod(self.adapter.authaddin_json, 0o640)
        plan = self.prepare()
        record = self.record(plan)
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        current = {
            "wpp": {
                "namelist": {
                    record["addin_name"]: {
                        "name": record["addin_name"],
                        "path": record["payload_name"],
                        "enable": False,
                    }
                }
            }
        }
        self.adapter.authaddin_json.write_text(json.dumps(current), encoding="utf-8")
        os.chmod(self.adapter.authaddin_json, 0o600)
        cleanup = self.adapter.unregister_temporary_session(
            plan["session_dir"], allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertEqual(cleanup["authaddin_state"], "restored_own_delta")
        self.assertEqual(self.adapter.authaddin_json.read_bytes(), original)
        self.assertEqual(stat.S_IMODE(self.adapter.authaddin_json.stat().st_mode), 0o640)
        stored = json.loads((Path(plan["session_dir"]) / "registration-receipt.v1.json").read_text())
        self.assertNotIn("namelist", json.dumps(stored, sort_keys=True))
        self.assertEqual(stored["authaddin_before"]["sha256"], hashlib.sha256(original).hexdigest())

    def test_authaddin_observed_cancel_six_field_delta_restores_exact_original(self) -> None:
        original = b'{ "wpp": { "namelist": null } }\n'
        self.adapter.authaddin_json.write_bytes(original)
        os.chmod(self.adapter.authaddin_json, 0o600)
        plan = self.prepare()
        record = self.record(plan)
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        observed_key = "a" * 32
        observed = {"wpp": {
            observed_key: {
                "enable": False,
                "isload": True,
                "md5": "b" * 88,
                "mode": 1,
                "name": record["addin_name"],
                "path": str(receipt["target_root"]) + "_1.0.0",
            },
            "namelist": observed_key,
        }}
        self.adapter.authaddin_json.write_text(json.dumps(observed), encoding="utf-8")
        os.chmod(self.adapter.authaddin_json, 0o600)
        cleanup = self.adapter.unregister_temporary_session(
            plan["session_dir"], allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertEqual(cleanup["authaddin_state"], "restored_own_delta")
        self.assertEqual(self.adapter.authaddin_json.read_bytes(), original)

    def test_authaddin_modeled_accept_six_field_delta_restores_exact_original(self) -> None:
        """Modeled only: the live accept shape has not yet been observed."""
        original = b'{"wpp":{"namelist":null}}\n'
        self.adapter.authaddin_json.write_bytes(original)
        os.chmod(self.adapter.authaddin_json, 0o600)
        plan = self.prepare()
        record = self.record(plan)
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        observed_key = "c" * 32
        modeled_accept = {"wpp": {
            observed_key: {
                "enable": True,
                "isload": True,
                "md5": "d" * 88,
                "mode": 1,
                "name": record["addin_name"],
                "path": str(receipt["target_root"]) + "_1.0.0",
            },
            "namelist": observed_key,
        }}
        self.adapter.authaddin_json.write_text(json.dumps(modeled_accept), encoding="utf-8")
        os.chmod(self.adapter.authaddin_json, 0o600)
        cleanup = self.adapter.unregister_temporary_session(
            plan["session_dir"], allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertEqual(cleanup["authaddin_state"], "restored_own_delta")
        self.assertEqual(self.adapter.authaddin_json.read_bytes(), original)

    def test_authaddin_observed_shape_rejects_unsafe_schema_and_non_own_delta(self) -> None:
        key = "a" * 32
        entry = {
            "enable": False, "isload": True, "md5": "b" * 88, "mode": 1,
            "name": "gorden-ppt-incremental-temp-own", "path": "/safe/payload_1.0.0",
        }
        def document(trust_key=key, trust_entry=entry):
            return {"wpp": {trust_key: trust_entry, "namelist": trust_key}}

        for label, invalid in (
            ("missing", document(trust_entry={key: value for key, value in entry.items() if key != "md5"})),
            ("extra", document(trust_entry={**entry, "extra": True})),
            ("unsafe-key", document(trust_key="A" * 32)),
            ("unsafe-md5", document(trust_entry={**entry, "md5": "z" * 88})),
            ("non-bool-enable", document(trust_entry={**entry, "enable": 0})),
            ("non-bool-isload", document(trust_entry={**entry, "isload": 1})),
            ("wrong-isload", document(trust_entry={**entry, "isload": False})),
            ("non-int-mode", document(trust_entry={**entry, "mode": True})),
            ("second-entry", {"wpp": {key: entry, "c" * 32: entry, "namelist": key}}),
        ):
            with self.subTest(label=label):
                with self.assertRaises(wps_addin.WPSAddinSecurityError):
                    wps_addin._parse_authaddin_bytes(json.dumps(invalid).encode())

        before = {"wpp": {"namelist": None}}
        for label, mutated in (
            ("wrong-suffix", {**entry, "path": "/safe/payload"}),
            ("wrong-name", {**entry, "name": "foreign"}),
        ):
            with self.subTest(label=label):
                current = document(trust_entry=mutated)
                self.assertFalse(wps_addin._is_exact_own_authaddin_delta(
                    before, current,
                    addin_name="gorden-ppt-incremental-temp-own",
                    payload_name="payload",
                    target_root=Path("/safe/payload"),
                ))

    def test_authaddin_accept_equivalent_list_delta_restores_exact_original(self) -> None:
        original = b'{"wpp":{"namelist":[]}}\n'
        self.adapter.authaddin_json.write_bytes(original)
        os.chmod(self.adapter.authaddin_json, 0o600)
        plan = self.prepare()
        record = self.record(plan)
        self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.adapter.authaddin_json.write_text(json.dumps({"wpp": {"namelist": [{
            "name": record["addin_name"], "path": record["payload_name"], "enable": False,
        }]}}), encoding="utf-8")
        cleanup = self.adapter.unregister_temporary_session(
            plan["session_dir"], allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertEqual(cleanup["authaddin_state"], "restored_own_delta")
        self.assertEqual(self.adapter.authaddin_json.read_bytes(), original)

    def test_authaddin_originally_absent_own_only_file_is_removed(self) -> None:
        plan = self.prepare()
        record = self.record(plan)
        self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.adapter.authaddin_json.write_text(json.dumps({"wpp": {"namelist": {
            record["addin_name"]: {"name": record["addin_name"], "path": record["payload_name"], "enable": False},
        }}}), encoding="utf-8")
        os.chmod(self.adapter.authaddin_json, 0o600)
        cleanup = self.adapter.unregister_temporary_session(
            plan["session_dir"], allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertEqual(cleanup["authaddin_state"], "removed_own_only_file")
        self.assertFalse(self.adapter.authaddin_json.exists())

    def test_authaddin_unrelated_delta_blocks_after_publish_revocation_without_overwrite(self) -> None:
        original = b'{"wpp":{"namelist":null}}\n'
        self.adapter.authaddin_json.write_bytes(original)
        os.chmod(self.adapter.authaddin_json, 0o600)
        plan = self.prepare()
        record = self.record(plan)
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        foreign = b'{"wpp":{"namelist":{"foreign":{"name":"foreign","path":"foreign","enable":false}}}}\n'
        self.adapter.authaddin_json.write_bytes(foreign)
        os.chmod(self.adapter.authaddin_json, 0o600)
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "trust rollback is blocked"):
            self.adapter.unregister_temporary_session(
                plan["session_dir"], allow_cleanup=True,
                registration_action_id=plan["registration_action_id"],
            )
        self.assertEqual(self.adapter.authaddin_json.read_bytes(), foreign)
        self.assertTrue(Path(receipt["target_root"]).exists())
        self.assertNotIn(
            record["addin_name"],
            [child.attrib.get("name") for child in wps_addin._parse_publish(self.adapter.publish_xml)[0]],
        )

    def test_authaddin_existing_entry_modification_blocks_without_overwrite(self) -> None:
        original = b'{"wpp":{"namelist":{"existing":{"name":"existing","path":"existing","enable":true}}}}\n'
        self.adapter.authaddin_json.write_bytes(original)
        os.chmod(self.adapter.authaddin_json, 0o600)
        plan = self.prepare()
        self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        modified = b'{"wpp":{"namelist":{"existing":{"name":"existing","path":"changed","enable":true}}}}\n'
        self.adapter.authaddin_json.write_bytes(modified)
        os.chmod(self.adapter.authaddin_json, 0o600)
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "trust rollback is blocked"):
            self.adapter.unregister_temporary_session(
                plan["session_dir"], allow_cleanup=True,
                registration_action_id=plan["registration_action_id"],
            )
        self.assertEqual(self.adapter.authaddin_json.read_bytes(), modified)

    def test_authaddin_symlink_and_oversize_block_without_payload_deletion(self) -> None:
        for kind in ("symlink", "oversize"):
            with self.subTest(kind=kind):
                self.tearDown()
                self.setUp()
                original = b'{"wpp":{"namelist":null}}\n'
                self.adapter.authaddin_json.write_bytes(original)
                os.chmod(self.adapter.authaddin_json, 0o600)
                plan = self.prepare()
                receipt = self.adapter.register_temporary_session(
                    plan["session_dir"], allow_registration=True, safe_window=True,
                    registration_action_id=plan["registration_action_id"],
                )
                if kind == "symlink":
                    outside = self.root / "outside-authaddin.json"
                    outside.write_bytes(original)
                    self.adapter.authaddin_json.unlink()
                    self.adapter.authaddin_json.symlink_to(outside)
                else:
                    self.adapter.authaddin_json.write_bytes(b"x" * (wps_addin.MAX_AUTHADDIN_BYTES + 1))
                    os.chmod(self.adapter.authaddin_json, 0o600)
                with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "trust rollback is blocked"):
                    self.adapter.unregister_temporary_session(
                        plan["session_dir"], allow_cleanup=True,
                        registration_action_id=plan["registration_action_id"],
                    )
                self.assertTrue(Path(receipt["target_root"]).exists())

    def test_authaddin_post_read_replacement_blocks_cas_restore(self) -> None:
        original = b'{"wpp":{"namelist":null}}\n'
        self.adapter.authaddin_json.write_bytes(original)
        os.chmod(self.adapter.authaddin_json, 0o600)
        plan = self.prepare()
        record = self.record(plan)
        self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        own = json.dumps({"wpp": {"namelist": {
            record["addin_name"]: {"name": record["addin_name"], "path": record["payload_name"], "enable": False},
        }}}).encode()
        self.adapter.authaddin_json.write_bytes(own)
        os.chmod(self.adapter.authaddin_json, 0o600)
        foreign = b'{"wpp":{"namelist":{"foreign":{"name":"foreign","path":"foreign","enable":false}}}}\n'
        real_unlink = wps_addin._atomic_write

        def replace_then_restore(path, data, **kwargs):
            if Path(path) == self.adapter.authaddin_json:
                self.adapter.authaddin_json.write_bytes(foreign)
                os.chmod(self.adapter.authaddin_json, 0o600)
            return real_unlink(path, data, **kwargs)

        with mock.patch.object(wps_addin, "_atomic_write", side_effect=replace_then_restore):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "trust rollback is blocked"):
                self.adapter.unregister_temporary_session(
                    plan["session_dir"], allow_cleanup=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertEqual(self.adapter.authaddin_json.read_bytes(), foreign)

    def test_authaddin_root_swap_blocks_without_touching_replacement(self) -> None:
        plan = self.prepare()
        record = self.record(plan)
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"], allow_registration=True, safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        own = json.dumps({"wpp": {"namelist": {
            record["addin_name"]: {"name": record["addin_name"], "path": record["payload_name"], "enable": False},
        }}}).encode()
        self.adapter.authaddin_json.write_bytes(own)
        os.chmod(self.adapter.authaddin_json, 0o600)
        moved = self.root / "moved-jsaddons"
        foreign = b'{"wpp":{"namelist":{"foreign":{"name":"foreign","path":"foreign","enable":false}}}}\n'
        real_read = wps_addin._read_authaddin

        def read_then_swap(*args, **kwargs):
            result = real_read(*args, **kwargs)
            self.jsaddons.rename(moved)
            self.jsaddons.mkdir(mode=0o700)
            os.chmod(self.jsaddons, 0o700)
            (self.jsaddons / "authaddin.json").write_bytes(foreign)
            os.chmod(self.jsaddons / "authaddin.json", 0o600)
            return result

        with mock.patch.object(wps_addin, "_read_authaddin", side_effect=read_then_swap):
            with self.assertRaises(wps_addin.WPSAddinSecurityError):
                self.adapter.unregister_temporary_session(
                    plan["session_dir"], allow_cleanup=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertEqual((self.jsaddons / "authaddin.json").read_bytes(), foreign)
        self.assertTrue((moved / Path(receipt["target_root"]).name).exists())

    def test_doctor_reports_own_inert_authaddin_residual_as_blocker(self) -> None:
        self.adapter.authaddin_json.write_text(json.dumps({"wpp": {"namelist": {
            "gorden-ppt-incremental-temp-residual": {
                "name": "gorden-ppt-incremental-temp-residual", "path": "residual", "enable": False,
            }
        }}}), encoding="utf-8")
        os.chmod(self.adapter.authaddin_json, 0o600)
        doctor = self.adapter.doctor()
        self.assertTrue(doctor["authaddin"]["present"])
        self.assertTrue(any("trust entry" in item for item in doctor["blockers"]))

    def test_authaddin_registration_failure_before_launch_does_not_change_trust(self) -> None:
        original = b'{"wpp":{"namelist":null}}\n'
        self.adapter.authaddin_json.write_bytes(original)
        os.chmod(self.adapter.authaddin_json, 0o600)
        plan = self.prepare()
        with mock.patch.object(wps_addin, "_copy_payload_at", side_effect=OSError("copy failure")):
            with self.assertRaisesRegex(OSError, "copy failure"):
                self.adapter.register_temporary_session(
                    plan["session_dir"], allow_registration=True, safe_window=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertEqual(self.adapter.authaddin_json.read_bytes(), original)

    def test_registration_receipt_failure_rolls_back_registry_and_payload(self) -> None:
        original_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<jsplugins><jsplugin version="1" customDomain="" url="existing" '
            'enable="enable_dev" type="wpp" install="null" name="existing" /></jsplugins>\n'
        ).encode("utf-8")
        self.adapter.publish_xml.write_bytes(original_xml)
        os.chmod(self.adapter.publish_xml, 0o600)
        plan = self.prepare()
        real_atomic_json = wps_addin._atomic_json

        def fail_receipt(
            path,
            value,
            *,
            limit=wps_addin.MAX_MAILBOX_BYTES,
            root=None,
        ):
            if Path(path).name == "registration-receipt.v1.json":
                raise OSError("fixture receipt write failure")
            return real_atomic_json(path, value, limit=limit, root=root)

        with mock.patch.object(wps_addin, "_atomic_json", side_effect=fail_receipt):
            with self.assertRaisesRegex(OSError, "receipt write failure"):
                self.adapter.register_temporary_session(
                    plan["session_dir"],
                    allow_registration=True,
                    safe_window=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertEqual(self.adapter.publish_xml.read_bytes(), original_xml)
        self.assertFalse(Path(plan["target_payload"]).exists())
        self.assertFalse((self.jsaddons / ".gorden-incremental-registration.lock").exists())

    def test_registry_toctou_blocks_register_without_overwriting_concurrent_change(self) -> None:
        original_xml = b'<?xml version="1.0" encoding="UTF-8"?>\n<jsplugins />\n'
        self.adapter.publish_xml.write_bytes(original_xml)
        os.chmod(self.adapter.publish_xml, 0o600)
        plan = self.prepare()
        concurrent_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<jsplugins><jsplugin version="2" customDomain="" url="concurrent" '
            'enable="enable_dev" type="wpp" install="null" name="concurrent" /></jsplugins>\n'
        ).encode("utf-8")
        real_copy = wps_addin._copy_payload_at

        def copy_then_change(source, payload_name, expected, **kwargs):
            real_copy(source, payload_name, expected, **kwargs)
            self.adapter.publish_xml.write_bytes(concurrent_xml)

        with mock.patch.object(wps_addin, "_copy_payload_at", side_effect=copy_then_change):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "changed during"):
                self.adapter.register_temporary_session(
                    plan["session_dir"],
                    allow_registration=True,
                    safe_window=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertEqual(self.adapter.publish_xml.read_bytes(), concurrent_xml)
        self.assertFalse(Path(plan["target_payload"]).exists())

    def test_publish_xml_symlink_and_oversize_are_rejected_before_registration(self) -> None:
        plan = self.prepare()
        outside = self.root / "outside-publish.xml"
        outside_bytes = b'<?xml version="1.0"?><jsplugins />\n'
        outside.write_bytes(outside_bytes)
        self.adapter.publish_xml.symlink_to(outside)
        with self.assertRaises(wps_addin.WPSAddinSecurityError):
            self.adapter.register_temporary_session(
                plan["session_dir"],
                allow_registration=True,
                safe_window=True,
                registration_action_id=plan["registration_action_id"],
            )
        self.assertEqual(outside.read_bytes(), outside_bytes)
        self.assertFalse(Path(plan["target_payload"]).exists())

        self.adapter.publish_xml.unlink()
        self.adapter.publish_xml.write_bytes(
            b"<jsplugins>" + b" " * wps_addin.MAX_PUBLISH_XML_BYTES + b"</jsplugins>"
        )
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "exceeds the safety limit"):
            wps_addin._read_publish(self.adapter.publish_xml)
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "static identity"):
            self.adapter.register_temporary_session(
                plan["session_dir"],
                allow_registration=True,
                safe_window=True,
                registration_action_id=plan["registration_action_id"],
            )
        self.assertFalse(Path(plan["target_payload"]).exists())

    def test_bounded_read_detects_leaf_swap_after_descriptor_open(self) -> None:
        root = self.root / "bounded-read-root"
        root.mkdir(mode=0o700)
        os.chmod(root, 0o700)
        leaf = root / "publish.xml"
        leaf.write_bytes(b"original")
        original_read = os.read
        swapped = False

        def read_then_swap(descriptor, count):
            nonlocal swapped
            data = original_read(descriptor, count)
            if not swapped and data:
                swapped = True
                leaf.rename(root / "old-publish.xml")
                leaf.write_bytes(b"replacement")
            return data

        with mock.patch.object(wps_addin.os, "read", side_effect=read_then_swap):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "changed during bounded read"):
                wps_addin._bounded_owner_read(
                    leaf,
                    root=root,
                    max_bytes=1024,
                    context="publish.xml race fixture",
                )
        self.assertEqual(leaf.read_bytes(), b"replacement")

    def test_atomic_write_parent_swap_cannot_overwrite_replacement_tree(self) -> None:
        trusted = self.root / "atomic-root"
        parent = trusted / "registry"
        trusted.mkdir(mode=0o700)
        parent.mkdir(mode=0o700)
        os.chmod(trusted, 0o700)
        os.chmod(parent, 0o700)
        target = parent / "publish.xml"
        target.write_bytes(b"before")
        _, expected = wps_addin._bounded_owner_read(
            target,
            root=trusted,
            max_bytes=1024,
            context="atomic before",
        )
        self.assertIsNotNone(expected)
        original_assert = wps_addin._assert_directory_chain_unchanged
        moved = self.root / "atomic-root-moved"
        swapped = False

        def swap_then_assert(chain, *, context):
            nonlocal swapped
            if not swapped:
                swapped = True
                trusted.rename(moved)
                trusted.mkdir(mode=0o700)
                replacement_parent = trusted / "registry"
                replacement_parent.mkdir(mode=0o700)
                os.chmod(trusted, 0o700)
                os.chmod(replacement_parent, 0o700)
                (replacement_parent / "publish.xml").write_bytes(b"victim")
            return original_assert(chain, context=context)

        with mock.patch.object(
            wps_addin,
            "_assert_directory_chain_unchanged",
            side_effect=swap_then_assert,
        ):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "directory chain changed"):
                wps_addin._atomic_write(
                    target,
                    b"after",
                    limit=1024,
                    expected_before=expected,
                    root=trusted,
                )
        self.assertEqual((trusted / "registry/publish.xml").read_bytes(), b"victim")
        self.assertEqual((moved / "registry/publish.xml").read_bytes(), b"before")

    def test_post_replace_fsync_failure_is_detected_and_registry_is_rolled_back(self) -> None:
        original_xml = b'<?xml version="1.0" encoding="UTF-8"?>\n<jsplugins />\n'
        self.adapter.publish_xml.write_bytes(original_xml)
        os.chmod(self.adapter.publish_xml, 0o600)
        plan = self.prepare()
        original_fsync = os.fsync
        failed = False

        def fail_first_directory_fsync(descriptor):
            nonlocal failed
            if not failed and stat.S_ISDIR(os.fstat(descriptor).st_mode):
                failed = True
                raise OSError("fixture directory fsync after replace")
            return original_fsync(descriptor)

        with mock.patch.object(wps_addin.os, "fsync", side_effect=fail_first_directory_fsync):
            with self.assertRaisesRegex(OSError, "directory fsync after replace"):
                self.adapter.register_temporary_session(
                    plan["session_dir"],
                    allow_registration=True,
                    safe_window=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertTrue(failed)
        self.assertEqual(self.adapter.publish_xml.read_bytes(), original_xml)
        self.assertFalse(Path(plan["target_payload"]).exists())

    def test_cleanup_removes_load_authority_before_payload_and_survives_delete_failure(self) -> None:
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        real_remove = wps_addin._remove_known_payload_at

        def refuse_delete(payload_name, initial, **kwargs):
            names = [
                child.attrib.get("name")
                for child in wps_addin._parse_publish(self.adapter.publish_xml)[0]
            ]
            self.assertNotIn(plan["plugin_node"]["name"], names)
            raise OSError("fixture payload delete failure")

        with mock.patch.object(wps_addin, "_remove_known_payload_at", side_effect=refuse_delete):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "authority was removed"):
                self.adapter.unregister_temporary_session(
                    plan["session_dir"],
                    allow_cleanup=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertTrue(Path(receipt["target_root"]).exists())
        if self.adapter.publish_xml.exists():
            self.assertNotIn(
                plan["plugin_node"]["name"],
                [child.attrib.get("name") for child in wps_addin._parse_publish(self.adapter.publish_xml)[0]],
            )
        cleanup_receipt = json.loads(
            (Path(plan["session_dir"]) / "cleanup-receipt.v1.json").read_text(encoding="utf-8")
        )
        self.assertTrue(cleanup_receipt["registration_removed"])
        self.assertFalse(cleanup_receipt["payload_removed"])
        self.assertIn("delete failure", cleanup_receipt["blocker"])
        self.adapter.unregister_temporary_session(
            plan["session_dir"],
            allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )

    def test_cleanup_receipt_failure_can_retry_from_safe_absent_state(self) -> None:
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        real_atomic_json = wps_addin._atomic_json
        failed = False

        def fail_first_cleanup_receipt(path, value, *, limit=wps_addin.MAX_MAILBOX_BYTES, root=None):
            nonlocal failed
            if Path(path).name == "cleanup-receipt.v1.json" and not failed:
                failed = True
                raise OSError("fixture cleanup receipt write failure")
            return real_atomic_json(path, value, limit=limit, root=root)

        with mock.patch.object(wps_addin, "_atomic_json", side_effect=fail_first_cleanup_receipt):
            with self.assertRaisesRegex(OSError, "cleanup receipt write failure"):
                self.adapter.unregister_temporary_session(
                    plan["session_dir"],
                    allow_cleanup=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertTrue(failed)
        self.assertFalse(Path(receipt["target_root"]).exists())
        if self.adapter.publish_xml.exists():
            self.assertNotIn(
                plan["plugin_node"]["name"],
                [child.attrib.get("name") for child in wps_addin._parse_publish(self.adapter.publish_xml)[0]],
            )

        retry = self.adapter.unregister_temporary_session(
            plan["session_dir"],
            allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )
        self.assertTrue(retry["registration_removed"])
        self.assertTrue(retry["payload_removed"])
        self.assertEqual(retry["publish_xml_state"], "own_node_already_absent")

    def test_cleanup_retry_refuses_unknown_inert_residual_without_readding_node(self) -> None:
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        real_remove = wps_addin._remove_known_payload_at

        def fail_delete(payload_name, initial, **kwargs):
            raise OSError("fixture delete interruption")

        with mock.patch.object(wps_addin, "_remove_known_payload_at", side_effect=fail_delete):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "cleanup is incomplete"):
                self.adapter.unregister_temporary_session(
                    plan["session_dir"],
                    allow_cleanup=True,
                    registration_action_id=plan["registration_action_id"],
                )
        target = Path(receipt["target_root"])
        (target / "unknown-after-authority-removal.txt").write_text("retain", encoding="utf-8")
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "cleanup is incomplete"):
            self.adapter.unregister_temporary_session(
                plan["session_dir"],
                allow_cleanup=True,
                registration_action_id=plan["registration_action_id"],
            )
        retry_evidence = json.loads(
            (Path(plan["session_dir"]) / "cleanup-receipt.v1.json").read_text(encoding="utf-8")
        )
        self.assertIn("unknown files", retry_evidence["blocker"])
        self.assertTrue(target.exists())
        if self.adapter.publish_xml.exists():
            self.assertNotIn(
                plan["plugin_node"]["name"],
                [child.attrib.get("name") for child in wps_addin._parse_publish(self.adapter.publish_xml)[0]],
            )
        (target / "unknown-after-authority-removal.txt").unlink()
        self.adapter.unregister_temporary_session(
            plan["session_dir"],
            allow_cleanup=True,
            registration_action_id=plan["registration_action_id"],
        )

    def test_cleanup_registry_toctou_keeps_payload_and_concurrent_registry(self) -> None:
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        concurrent_xml = self.adapter.publish_xml.read_bytes().replace(
            b"</jsplugins>",
            b'  <jsplugin version="2" customDomain="" url="concurrent" enable="enable_dev" type="wpp" install="null" name="concurrent" />\n</jsplugins>',
        )
        real_validate = wps_addin._validate_known_payload_at

        def validate_then_change(payload_name, initial, **kwargs):
            result = real_validate(payload_name, initial, **kwargs)
            self.adapter.publish_xml.write_bytes(concurrent_xml)
            return result

        with mock.patch.object(wps_addin, "_validate_known_payload_at", side_effect=validate_then_change):
            with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "changed during"):
                self.adapter.unregister_temporary_session(
                    plan["session_dir"],
                    allow_cleanup=True,
                    registration_action_id=plan["registration_action_id"],
                )
        self.assertEqual(self.adapter.publish_xml.read_bytes(), concurrent_xml)
        self.assertTrue(Path(receipt["target_root"]).exists())

    def test_registration_refuses_wps_running_expired_or_conflicted(self) -> None:
        plan = self.prepare(ttl_seconds=1)
        self.runner.gui_running = True
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "confirmed closed"):
            self.adapter.register_temporary_session(
                plan["session_dir"],
                allow_registration=True,
                safe_window=True,
                registration_action_id=plan["registration_action_id"],
            )
        self.runner.gui_running = False
        record_path = Path(plan["session_dir"]) / "session-record.v1.json"
        record = json.loads(record_path.read_text(encoding="utf-8"))
        record["expires_at"] = "2000-01-01T00:00:00Z"
        record_path.write_text(json.dumps(record), encoding="utf-8")
        request_path = Path(plan["session_dir"]) / "payload/mailbox/request.v1.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        request["expires_at"] = record["expires_at"]
        request_path.write_text(json.dumps(request), encoding="utf-8")
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "expired"):
            self.adapter.register_temporary_session(
                plan["session_dir"],
                allow_registration=True,
                safe_window=True,
                registration_action_id=plan["registration_action_id"],
            )

    def test_result_requires_exact_token_binding_and_never_unlocks_functional(self) -> None:
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        session = Path(plan["session_dir"])
        request = json.loads((session / "payload/mailbox/request.v1.json").read_text(encoding="utf-8"))
        target = Path(receipt["target_root"])
        response_path = target / "mailbox/response.v1.json"
        response = {
            "schema_version": wps_addin.RESULT_SCHEMA,
            "backend_id": wps_addin.BACKEND_ID,
            "session_id": request["session_id"],
            "session_token": request["session_token"],
            "request_id": request["request_id"],
            "operation": "probe",
            "candidate_sha256": request["candidate_sha256"],
            "status": "passed",
            "payload": {
                "probe_nonce": request["payload"]["probe_nonce"],
                "host": "wpp",
                "application_name": "WPS Presentation",
                "location_protocol": "file:",
            },
            "error": None,
        }
        response_path.write_text(json.dumps(response), encoding="utf-8")
        os.chmod(response_path, 0o600)
        result = self.adapter.read_result(session)
        self.assertEqual(result["status"], "passed")
        self.assertTrue(result["source_fixture_unchanged"])
        self.assertFalse(result["functional_capabilities_verified"])
        self.assertFalse(result["allowed_for_customer_files"])
        self.assertEqual(result["response"]["session_token"], "redacted")

        response["session_token"] = "b" * 64
        response_path.write_text(json.dumps(response), encoding="utf-8")
        with self.assertRaisesRegex(wps_addin.WPSAddinProtocolError, "token mismatch"):
            self.adapter.read_result(session)

    def test_result_refuses_response_after_session_expiration(self) -> None:
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        session = Path(plan["session_dir"])
        request = json.loads((session / "payload/mailbox/request.v1.json").read_text(encoding="utf-8"))
        response = {
            "schema_version": wps_addin.RESULT_SCHEMA,
            "backend_id": wps_addin.BACKEND_ID,
            "session_id": request["session_id"],
            "session_token": request["session_token"],
            "request_id": request["request_id"],
            "operation": "probe",
            "candidate_sha256": request["candidate_sha256"],
            "status": "passed",
            "payload": {
                "probe_nonce": request["payload"]["probe_nonce"],
                "host": "wpp",
                "application_name": "WPS Presentation",
                "location_protocol": "file:",
            },
            "error": None,
        }
        path = Path(receipt["target_root"]) / "mailbox/response.v1.json"
        path.write_text(json.dumps(response), encoding="utf-8")
        record_path = session / "session-record.v1.json"
        record = json.loads(record_path.read_text(encoding="utf-8"))
        record["expires_at"] = "2000-01-01T00:00:00Z"
        record_path.write_text(json.dumps(record), encoding="utf-8")
        request_path = session / "payload/mailbox/request.v1.json"
        request["expires_at"] = record["expires_at"]
        request_path.write_text(json.dumps(request), encoding="utf-8")
        with self.assertRaisesRegex(wps_addin.WPSAddinProtocolError, "expired"):
            self.adapter.read_result(session)

    def test_cleanup_fail_closed_on_unknown_payload_file(self) -> None:
        plan = self.prepare()
        receipt = self.adapter.register_temporary_session(
            plan["session_dir"],
            allow_registration=True,
            safe_window=True,
            registration_action_id=plan["registration_action_id"],
        )
        target = Path(receipt["target_root"])
        (target / "unknown.txt").write_text("unexpected", encoding="utf-8")
        with self.assertRaisesRegex(wps_addin.WPSAddinSecurityError, "unknown files"):
            self.adapter.unregister_temporary_session(
                plan["session_dir"],
                allow_cleanup=True,
                registration_action_id=plan["registration_action_id"],
            )
        self.assertTrue(target.exists())
        self.assertIn(
            plan["plugin_node"]["name"],
            [child.attrib.get("name") for child in wps_addin._parse_publish(self.adapter.publish_xml)[0]],
        )


class WPSAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def adapter(
        self,
        *,
        gui_running=False,
        protocol_handler=None,
        network_isolation_verified=True,
        **runner_options,
    ):
        run_root = self.root / ".gorden-wps-phase0-fixture"
        run_root.mkdir(mode=0o700, exist_ok=True)
        os.chmod(run_root, 0o700)
        app, executable = make_fake_app(self.root)
        runner = FakeRunner(
            gui_running=gui_running,
            protocol_handler=protocol_handler,
            **runner_options,
        )
        adapter = wps.WPSAdapter(
                run_root,
                app_bundle=app,
                _runner=runner,
                _kexecutor_runner=runner.run_kexecutor,
            )
        if network_isolation_verified:
            adapter._network_isolation_status = lambda: {  # type: ignore[method-assign]
                "verified": True,
                "mode": "unit_test_fixture",
                "blocker": None,
            }
        return (
            adapter,
            run_root,
            executable,
            runner,
        )

    def test_doctor_is_static_and_fingerprint_tracks_cli_hash(self) -> None:
        adapter, _, executable, runner = self.adapter()
        first = adapter.doctor()
        self.assertEqual(first["backend_id"], wps.BACKEND_ID)
        self.assertNotEqual(first["backend_id"], wps_addin.BACKEND_ID)
        self.assertEqual(first["status"], "blocked")
        self.assertEqual(first["static_status"], "passed")
        self.assertTrue(first["trusted_static_identity"])
        self.assertFalse(first["protocol_verified"])
        self.assertFalse(first["functional_capabilities_verified"])
        self.assertIsNone(first["functional_evidence_sha256"])
        self.assertIsNone(first["functional_evidence_schema_version"])
        self.assertIsNone(first["functional_evidence_suite_id"])
        self.assertFalse(first["runtime_ready"])
        self.assertEqual(first["architectures"], ["arm64", "x86_64"])
        self.assertEqual(first["launcher_architectures"], ["arm64", "x86_64"])
        self.assertEqual(first["cliwpp_architectures"], ["arm64", "x86_64"])
        self.assertEqual(
            first["plugin_mapping"],
            wps.EXPECTED_WPP_PLUGIN_MAPPING,
        )
        self.assertTrue(first["plugin_config_sha256"])
        self.assertTrue(first["cliwpp_sha256"])
        self.assertEqual(
            first["cliwpp_signature"]["identifier"],
            wps.EXPECTED_CLIWPP_BUNDLE_ID,
        )
        self.assertTrue(first["launcher_sha256"])
        self.assertEqual(
            first["launcher_signature"]["identifier"],
            wps.EXPECTED_LAUNCHER_BUNDLE_ID,
        )
        self.assertEqual(
            first["invocation"]["argv"],
            [str(adapter.launcher_executable), *wps.WPS_LAUNCHER_ARGS],
        )
        self.assertTrue(first["network_isolation_verified"])
        self.assertFalse(first["invocation"]["direct_cli_execution"])
        parent_verifications = [
            call["argv"] for call in runner.calls
            if call["argv"][0] == "/usr/bin/codesign" and "--verify" in call["argv"] and "--deep" in call["argv"]
        ]
        self.assertEqual(len(parent_verifications), 1)
        self.assertIn("--strict", parent_verifications[0])
        parent_call = next(call for call in runner.calls if call["argv"] == parent_verifications[0])
        self.assertEqual(parent_call["timeout_seconds"], wps.DEEP_CODESIGN_TIMEOUT_SECONDS)
        self.assertFalse(protocol_calls(runner))

        executable.write_bytes(b"changed WPSCLI")
        second = adapter.doctor()
        self.assertNotEqual(second["cli_sha256"], first["cli_sha256"])
        self.assertNotEqual(second["capability_fingerprint"], first["capability_fingerprint"])

        launcher_before = second
        adapter.launcher_executable.write_bytes(b"changed wpsoffice launcher")
        launcher_after = adapter.doctor()
        self.assertNotEqual(
            launcher_after["launcher_sha256"],
            launcher_before["launcher_sha256"],
        )
        self.assertNotEqual(
            launcher_after["capability_fingerprint"],
            launcher_before["capability_fingerprint"],
        )

        cliwpp_before = launcher_after
        adapter.cliwpp_binary.write_bytes(b"changed cliwpp")
        cliwpp_after = adapter.doctor()
        self.assertNotEqual(cliwpp_after["cliwpp_sha256"], cliwpp_before["cliwpp_sha256"])
        self.assertNotEqual(
            cliwpp_after["capability_fingerprint"],
            cliwpp_before["capability_fingerprint"],
        )

    def test_doctor_accepts_only_the_known_nested_vendor_symlink_diagnostic(self) -> None:
        adapter, _, _, _ = self.adapter(
            nested_codesign_returncode=1,
            nested_codesign_stderr=b"invalid destination for symbolic link in bundle\n",
        )
        result = adapter.doctor()
        self.assertEqual(result["static_status"], "passed")
        self.assertTrue(result["trusted_static_identity"])
        self.assertEqual(
            result["signature"]["verification"]["nested_strict"],
            "vendor_symlink_diagnostic",
        )

        unknown, _, _, _ = self.adapter(
            nested_codesign_returncode=1,
            nested_codesign_stderr=b"code object is not signed at all\n",
        )
        blocked = unknown.doctor()
        self.assertEqual(blocked["static_status"], "blocked")
        self.assertFalse(blocked["trusted_static_identity"])
        self.assertTrue(any("unrecognized reason" in item for item in blocked["blockers"]))

        mixed, _, _, _ = self.adapter(
            nested_codesign_returncode=1,
            nested_codesign_stderr=(
                b"invalid destination for symbolic link in bundle\n"
                b"code object is not signed at all\n"
            ),
        )
        mixed_result = mixed.doctor()
        self.assertEqual(mixed_result["static_status"], "blocked")
        self.assertFalse(mixed_result["trusted_static_identity"])

    def test_doctor_blocks_parent_metadata_and_cli_hash_anomalies(self) -> None:
        cases = (
            ({"parent_codesign_returncode": 1}, "parent bundle failed"),
            ({"team_id": "WRONGTEAM"}, "signing team"),
            ({"identifier": "example.invalid"}, "bundle identifier"),
            ({"cdhash": ""}, "CDHash"),
        )
        for options, expected_blocker in cases:
            with self.subTest(options=options):
                adapter, _, _, _ = self.adapter(**options)
                result = adapter.doctor()
                self.assertEqual(result["static_status"], "blocked")
                self.assertFalse(result["trusted_static_identity"])
                self.assertTrue(any(expected_blocker in item for item in result["blockers"]))

        adapter, _, executable, _ = self.adapter()
        real_sha256_file = wps._sha256_file

        def fail_cli_hash(path: Path) -> str:
            if path.resolve() == executable.resolve():
                raise OSError("fixture hash failure")
            return real_sha256_file(path)

        with mock.patch.object(wps, "_sha256_file", side_effect=fail_cli_hash):
            unhashable = adapter.doctor()
        self.assertEqual(unhashable["static_status"], "blocked")
        self.assertFalse(unhashable["trusted_static_identity"])
        self.assertTrue(any("cannot hash WPSCLI" in item for item in unhashable["blockers"]))

    def test_doctor_blocks_launcher_identity_hash_and_path_anomalies(self) -> None:
        cases = (
            ({"launcher_details_returncode": 1}, "launcher signing metadata"),
            ({"launcher_team_id": "WRONGTEAM"}, "launcher signing team"),
            ({"launcher_identifier": "example.invalid"}, "launcher bundle identifier"),
            ({"launcher_cdhash": ""}, "launcher signing CDHash"),
        )
        for options, expected_blocker in cases:
            with self.subTest(options=options):
                adapter, _, _, _ = self.adapter(**options)
                result = adapter.doctor()
                self.assertEqual(result["static_status"], "blocked")
                self.assertFalse(result["trusted_static_identity"])
                self.assertTrue(
                    any(expected_blocker in item for item in result["blockers"])
                )

        adapter, _, _, _ = self.adapter()
        launcher = adapter.launcher_executable
        real_sha256_file = wps._sha256_file

        def fail_launcher_hash(path: Path) -> str:
            if path.resolve() == launcher.resolve():
                raise OSError("fixture launcher hash failure")
            return real_sha256_file(path)

        with mock.patch.object(wps, "_sha256_file", side_effect=fail_launcher_hash):
            unhashable = adapter.doctor()
        self.assertEqual(unhashable["static_status"], "blocked")
        self.assertFalse(unhashable["trusted_static_identity"])
        self.assertTrue(
            any("cannot hash WPS launcher" in item for item in unhashable["blockers"])
        )

        missing, _, _, missing_runner = self.adapter(
            protocol_handler=phase0_then(lambda request, cwd: None)
        )
        missing.launcher_executable.unlink()
        blocked = missing.probe_protocol(allow_execute=True, safe_window=True)
        self.assertFalse(blocked["attempted"])
        self.assertTrue(
            any("launcher executable is missing" in item for item in blocked["blockers"])
        )
        self.assertFalse(protocol_calls(missing_runner))

    def test_doctor_binds_plugin_mapping_and_cliwpp_identity(self) -> None:
        adapter, _, _, _ = self.adapter()
        first = adapter.doctor()
        adapter.plugin_config.write_text(
            '<?xml version="1.0"?><plugins><cmd name="wppheadlessjscli" '
            'pluginName="wrong" launchDll="cliwpp.framework/cliwpp" '
            'dependPlugins="kwpsapiex" isOpen="true"/></plugins>',
            encoding="utf-8",
        )
        changed = adapter.doctor()
        self.assertEqual(changed["static_status"], "blocked")
        self.assertNotEqual(
            changed["capability_fingerprint"],
            first["capability_fingerprint"],
        )
        self.assertTrue(
            any("plugin registry" in blocker for blocker in changed["blockers"])
        )

        wrong_identity, _, _, _ = self.adapter(cliwpp_identifier="example.invalid")
        blocked = wrong_identity.doctor()
        self.assertEqual(blocked["static_status"], "blocked")
        self.assertTrue(
            any("cliwpp bundle identifier" in blocker for blocker in blocked["blockers"])
        )

    def test_probe_defaults_to_no_execution(self) -> None:
        adapter, _, _, runner = self.adapter()
        result = adapter.probe_protocol()
        self.assertFalse(result["attempted"])
        self.assertFalse(result["verified"])
        self.assertIn("allow_execute is false", result["blockers"])
        self.assertFalse(protocol_calls(runner))

    def test_probe_refuses_when_real_wps_gui_is_running(self) -> None:
        adapter, _, _, runner = self.adapter(gui_running=True)
        result = adapter.probe_protocol(allow_execute=True, safe_window=True)
        self.assertFalse(result["attempted"])
        self.assertFalse(result["verified"])
        self.assertTrue(any("WPS GUI" in blocker for blocker in result["blockers"]))
        self.assertFalse(protocol_calls(runner))

    def test_probe_refuses_when_network_isolation_is_unavailable(self) -> None:
        adapter, _, _, runner = self.adapter(
            protocol_handler=phase0_then(lambda request, cwd: None),
            network_isolation_verified=False,
        )
        doctor = adapter.doctor()
        self.assertFalse(doctor["network_isolation_verified"])
        self.assertEqual(doctor["network_isolation_mode"], wps.NETWORK_ISOLATION_MODE)
        result = adapter.probe_protocol(allow_execute=True, safe_window=True)
        self.assertFalse(result["attempted"])
        self.assertTrue(any("network isolation" in item for item in result["blockers"]))
        self.assertFalse(protocol_calls(runner))
        with self.assertRaisesRegex(
            wps.WPSProtocolNotVerifiedError,
            "network isolation",
        ):
            adapter._assert_runtime_ready()

    def test_probe_does_not_count_if_gui_starts_during_or_before_persist(self) -> None:
        for flip_after_pgrep in (4, 5):
            with self.subTest(flip_after_pgrep=flip_after_pgrep):
                adapter, _, _, runner = self.adapter(
                    protocol_handler=phase0_then(lambda request, cwd: None)
                )
                pgrep_count = 0
                original = runner.__call__

                def changing_gui(argv, **kwargs):
                    nonlocal pgrep_count
                    if tuple(str(part) for part in argv)[:3] == (
                        "/usr/bin/pgrep", "-x", "wpsoffice"
                    ):
                        pgrep_count += 1
                        runner.gui_running = pgrep_count >= flip_after_pgrep
                    return original(argv, **kwargs)

                adapter._runner = changing_gui
                result = adapter.probe_protocol(allow_execute=True, safe_window=True)
                self.assertFalse(result["verified"])
                self.assertFalse(result["framing_verified"])
                self.assertTrue(any("WPS GUI" in item for item in result["blockers"]))
                evidence = json.loads(Path(result["framing_evidence_path"]).read_text())
                self.assertEqual(evidence["status"], "failed")

    def test_runtime_ready_refuses_gui_running_or_unknown_first(self) -> None:
        adapter, _, _, runner = self.adapter(gui_running=True)
        with self.assertRaisesRegex(wps.WPSProtocolNotVerifiedError, "WPS GUI"):
            adapter._assert_runtime_ready()

        original = runner.__call__

        def unknown_gui(argv, **kwargs):
            if tuple(str(part) for part in argv)[:3] == (
                "/usr/bin/pgrep", "-x", "wpsoffice"
            ):
                return wps.RunResult(tuple(argv), 2, b"", b"fixture pgrep failure")
            return original(argv, **kwargs)

        adapter._runner = unknown_gui
        with self.assertRaisesRegex(wps.WPSProtocolNotVerifiedError, "WPS GUI"):
            adapter._assert_runtime_ready()

    def test_runtime_closure_binds_functional_evidence_and_all_runtime_gates(self) -> None:
        baseline = {
            "trusted_static_identity": True,
            "backend_id": wps.BACKEND_ID,
            "capability_fingerprint": "a" * 64,
            "adapter_source_sha256": "b" * 64,
            "version": "12.1.26050",
            "status": "passed",
            "runtime_ready": True,
            "framing_verified": True,
            "fixture_run_gate_passed": True,
            "functional_capabilities_verified": True,
            "functional_evidence_sha256": "c" * 64,
            "functional_evidence_schema_version": wps.FUNCTIONAL_EVIDENCE_SCHEMA,
            "functional_evidence_suite_id": wps.FUNCTIONAL_EVIDENCE_SUITE_ID,
        }
        wps.WPSAdapter._assert_static_identity_unchanged(
            baseline,
            dict(baseline),
            require_runtime_closure=True,
        )
        for key, replacement in (
            ("version", "12.1.26051"),
            ("status", "blocked"),
            ("runtime_ready", False),
            ("framing_verified", False),
            ("fixture_run_gate_passed", False),
            ("functional_capabilities_verified", False),
            ("functional_evidence_sha256", "d" * 64),
            ("functional_evidence_schema_version", "wrong.v1"),
            ("functional_evidence_suite_id", "wrong-suite"),
        ):
            with self.subTest(key=key):
                changed = {**baseline, key: replacement}
                with self.assertRaisesRegex(
                    wps.WPSProtocolError,
                    "runtime or functional evidence changed",
                ):
                    wps.WPSAdapter._assert_static_identity_unchanged(
                        baseline,
                        changed,
                        require_runtime_closure=True,
                    )
        invalid_baseline = {**baseline, "functional_evidence_sha256": None}
        with self.assertRaisesRegex(wps.WPSProtocolError, "baseline is not fully authorized"):
            wps.WPSAdapter._assert_static_identity_unchanged(
                invalid_baseline,
                dict(invalid_baseline),
                require_runtime_closure=True,
            )
        # Framing-only Phase 0 deliberately retains static-only comparison.
        static_only = {
            "trusted_static_identity": True,
            "backend_id": wps.BACKEND_ID,
            "capability_fingerprint": "a" * 64,
            "adapter_source_sha256": "b" * 64,
            "runtime_ready": False,
            "functional_evidence_sha256": None,
        }
        wps.WPSAdapter._assert_static_identity_unchanged(static_only, dict(static_only))
        with self.assertRaisesRegex(wps.WPSProtocolError, "static capability identity changed"):
            wps.WPSAdapter._assert_static_identity_unchanged(
                baseline,
                {**baseline, "backend_id": "gorden.wps.wrong-backend.v1"},
                require_runtime_closure=True,
            )

    def test_result_binding_is_producer_owned_and_rejects_missing_or_conflicting_fields(self) -> None:
        baseline = {
            "backend_id": wps.BACKEND_ID,
            "runtime_ready": True,
            "framing_verified": True,
            "fixture_run_gate_passed": True,
            "functional_capabilities_verified": True,
            "functional_evidence_sha256": "e" * 64,
            "functional_evidence_schema_version": wps.FUNCTIONAL_EVIDENCE_SCHEMA,
            "functional_evidence_suite_id": wps.FUNCTIONAL_EVIDENCE_SUITE_ID,
        }
        bound = wps.WPSAdapter._bind_result_runtime(
            {"schema_version": "fixture.v1", "status": "passed"},
            baseline,
        )
        assert_cli_runtime_binding(self, bound, digest="e" * 64)
        missing = dict(bound)
        missing.pop("functional_evidence_sha256")
        with self.assertRaisesRegex(wps.WPSProtocolError, "missing its native"):
            wps.WPSAdapter._assert_result_runtime_binding(missing, baseline)
        with self.assertRaisesRegex(wps.WPSProtocolError, "conflicts with operation evidence"):
            wps.WPSAdapter._bind_result_runtime(
                {"backend_id": wps_addin.BACKEND_ID, "status": "passed"},
                baseline,
            )

    def test_probe_refuses_customer_run_root_before_host_execution(self) -> None:
        adapter, run_root, _, runner = self.adapter(
            protocol_handler=phase0_then(lambda request, cwd: None)
        )
        customer_root = self.root / "customer-project"
        customer_root.mkdir()
        (customer_root / "deck.pptx").write_bytes(b"customer")
        (customer_root / "task_ledger").mkdir()
        adapter.run_root = customer_root
        result = adapter.probe_protocol(allow_execute=True, safe_window=True)
        self.assertFalse(result["attempted"])
        self.assertFalse(result["verified"])
        self.assertTrue(
            any(".gorden-wps-phase0-fixture" in blocker for blocker in result["blockers"])
        )
        self.assertFalse(protocol_calls(runner))

        adapter.run_root = run_root
        (run_root / "business.pptx").write_bytes(b"business")
        nonempty = adapter.probe_protocol(allow_execute=True, safe_window=True)
        self.assertFalse(nonempty["attempted"])
        self.assertFalse(protocol_calls(runner))

    def test_probe_requires_private_root_and_exclusive_lock(self) -> None:
        adapter, run_root, _, runner = self.adapter(
            protocol_handler=phase0_then(lambda request, cwd: None)
        )
        os.chmod(run_root, 0o755)
        permissive = adapter.probe_protocol(allow_execute=True, safe_window=True)
        self.assertFalse(permissive["attempted"])
        self.assertFalse(protocol_calls(runner))
        os.chmod(run_root, 0o700)

        descriptor, lock_path = adapter._acquire_phase0_lock()
        try:
            locked = adapter.probe_protocol(allow_execute=True, safe_window=True)
            self.assertFalse(locked["attempted"])
            self.assertFalse(protocol_calls(runner))
        finally:
            adapter._release_phase0_lock(descriptor, lock_path)
        self.assertFalse(lock_path.exists())

        def fail_probe(request: dict[str, Any], cwd: Path):
            raise wps.WPSProtocolError("fixture failure after lock")

        failing, failing_root, _, _ = self.adapter(protocol_handler=fail_probe)
        failed = failing.probe_protocol(allow_execute=True, safe_window=True)
        self.assertTrue(failed["attempted"])
        self.assertFalse((failing_root / ".gorden-phase0.lock").exists())

    def test_probe_refuses_symlink_named_fixture_root(self) -> None:
        customer = self.root / "customer-root"
        customer.mkdir()
        link_parent = self.root / "links"
        link_parent.mkdir()
        link = link_parent / ".gorden-wps-phase0-fixture"
        link.symlink_to(customer, target_is_directory=True)
        app, _ = make_fake_app(self.root / "symlink-app")
        runner = FakeRunner(protocol_handler=phase0_then(lambda request, cwd: None))
        adapter = wps.WPSAdapter(
            link,
            app_bundle=app,
            _runner=runner,
            _kexecutor_runner=runner.run_kexecutor,
        )
        result = adapter.probe_protocol(allow_execute=True, safe_window=True)
        self.assertFalse(result["attempted"])
        self.assertFalse(result["verified"])
        self.assertFalse(protocol_calls(runner))

        real_root = self.root / "managed-link" / ".gorden-wps-phase0-fixture"
        real_root.mkdir(parents=True)
        outside = self.root / "outside-managed"
        outside.mkdir()
        (real_root / ".gorden-incremental").symlink_to(outside, target_is_directory=True)
        safe_runner = FakeRunner(protocol_handler=phase0_then(lambda request, cwd: None))
        managed_link_adapter = wps.WPSAdapter(
            real_root,
            app_bundle=app,
            _runner=safe_runner,
            _kexecutor_runner=safe_runner.run_kexecutor,
        )
        managed_result = managed_link_adapter.probe_protocol(
            allow_execute=True,
            safe_window=True,
        )
        self.assertFalse(managed_result["attempted"])
        self.assertFalse(protocol_calls(safe_runner))

        dirty_root = self.root / "dirty" / ".gorden-wps-phase0-fixture"
        session = (
            dirty_root
            / ".gorden-incremental/native/wps/sessions"
            / "phase0-20260812T120000-0123456789abcdef0123456789abcdef"
        )
        session.mkdir(parents=True)
        (session / "customer.pptx").write_bytes(b"business")
        dirty_runner = FakeRunner(protocol_handler=phase0_then(lambda request, cwd: None))
        dirty_adapter = wps.WPSAdapter(
            dirty_root,
            app_bundle=app,
            _runner=dirty_runner,
            _kexecutor_runner=dirty_runner.run_kexecutor,
        )
        dirty_result = dirty_adapter.probe_protocol(allow_execute=True, safe_window=True)
        self.assertFalse(dirty_result["attempted"])
        self.assertFalse(protocol_calls(dirty_runner))

    def test_explicit_fixture_probe_uses_only_fixed_argv_and_template(self) -> None:
        adapter, _, executable, runner = self.adapter(protocol_handler=phase0_then(lambda request, cwd: None))
        result = adapter.probe_protocol(allow_execute=True, safe_window=True)
        self.assertTrue(result["verified"])
        self.assertTrue(result["framing_verified"])
        self.assertFalse(result["functional_capabilities_verified"])
        self.assertFalse(result["runtime_ready"])
        self.assertEqual(result["fixture_run_count"], 1)
        cli_calls = protocol_calls(runner)
        self.assertEqual(len(cli_calls), 1)
        self.assertEqual(
            cli_calls[0]["argv"],
            (str(adapter.launcher_executable), *wps.WPS_LAUNCHER_ARGS),
        )
        self.assertEqual(wps.WPS_LAUNCHER_ARGS, ("CLI", "--stdio"))
        self.assertNotIn("--plugin", cli_calls[0]["argv"])
        self.assertNotEqual(cli_calls[0]["argv"][0], str(adapter.cli_executable))
        self.assertEqual(cli_calls[0]["template_id"], "phase0_probe.v1")
        self.assertEqual(cli_calls[0]["typed_input"]["schema_version"], "wps_phase0_input.v1")
        wrapper = cli_calls[0]["script"]
        self.assertNotIn("globalThis", wrapper)
        self.assertIn("var GORDEN_INPUT=JSON.parse(", wrapper)
        self.assertIn("JSON.parse", wrapper)
        self.assertIn("JSON.stringify(__result)", wrapper)
        self.assertNotIn("__g.", wrapper)
        self.assertNotIn("delete ", wrapper)
        self.assertNotIn("implicit_save", wrapper)
        self.assertNotIn("capabilities:", wrapper)
        self.assertEqual(stat.S_IMODE(Path(cli_calls[0]["cwd"]).stat().st_mode), 0o700)
        evidence = Path(result["framing_evidence_path"])
        self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o600)
        persisted = json.loads(evidence.read_text())
        self.assertEqual(persisted["capability_fingerprint"], result["capability_fingerprint"])
        self.assertEqual(persisted["proves"], ["request_response_framing", "correlation_echo"])
        executable.write_bytes(b"changed after framing proof")
        changed = adapter.doctor()
        self.assertFalse(changed["framing_verified"])
        self.assertNotEqual(changed["capability_fingerprint"], persisted["capability_fingerprint"])

    def test_probe_rechecks_static_identity_and_requires_exact_result_keys(self) -> None:
        holder: dict[str, wps.WPSAdapter] = {}

        def mutate_identity(request: dict[str, Any], cwd: Path):
            holder["adapter"].cliwpp_binary.write_bytes(b"changed during probe")
            return {
                "schema_version": "wps_phase0_result.v1",
                "probe_nonce": request["input"]["probe_nonce"],
                "host": "wpp",
            }

        adapter, _, _, _ = self.adapter(protocol_handler=mutate_identity)
        holder["adapter"] = adapter
        changed = adapter.probe_protocol(allow_execute=True, safe_window=True)
        self.assertTrue(changed["attempted"])
        self.assertFalse(changed["verified"])
        self.assertTrue(
            any("identity changed" in blocker for blocker in changed["blockers"])
        )
        persisted = json.loads(Path(changed["framing_evidence_path"]).read_text())
        self.assertEqual(persisted["status"], "failed")

        def extra_key(request: dict[str, Any], cwd: Path):
            return {
                "schema_version": "wps_phase0_result.v1",
                "probe_nonce": request["input"]["probe_nonce"],
                "host": "wpp",
                "extra": True,
            }

        exact, _, _, _ = self.adapter(protocol_handler=extra_key)
        rejected = exact.probe_protocol(allow_execute=True, safe_window=True)
        self.assertTrue(rejected["attempted"])
        self.assertFalse(rejected["verified"])

    def test_fixed_wrapper_escapes_typed_input_and_uses_lexical_binding(self) -> None:
        template = '(function(){return {text:GORDEN_INPUT.text};}())'
        wrapper = wps._build_fixed_wrapper(
            template,
            {"text": "line\u2028separator\u2029end", "quote": "'\\\""},
        )
        self.assertIn("JSON.parse", wrapper)
        self.assertIn("\\u2028", wrapper)
        self.assertIn("\\u2029", wrapper)
        self.assertIn("JSON.stringify(__result)", wrapper)
        self.assertIn("var GORDEN_INPUT=JSON.parse(", wrapper)
        self.assertNotIn("globalThis", wrapper)
        self.assertNotIn("finally", wrapper)
        self.assertNotIn("delete ", wrapper)

    def test_strict_json_rejects_duplicate_keys_and_non_finite_numbers(self) -> None:
        for value in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'):
            with self.subTest(value=value):
                with self.assertRaises(wps.WPSProtocolError):
                    wps._strict_json_loads(value, context="fixture")
        for value in ({"x": float("nan")}, {"x": float("inf")}):
            with self.assertRaises(wps.WPSProtocolError):
                wps._json_bytes(value)

    def test_launcher_start_failure_is_distinct_from_cli_protocol_failure(self) -> None:
        adapter, _, _, runner = self.adapter(
            launcher_start_error=PermissionError("fixture launcher denied")
        )
        result = adapter.probe_protocol(allow_execute=True, safe_window=True)
        self.assertTrue(result["attempted"])
        self.assertFalse(result["verified"])
        self.assertEqual(len(protocol_calls(runner)), 1)
        self.assertTrue(
            any(
                "WPS launcher could not start the inherited WPSCLI chain" in blocker
                for blocker in result["blockers"]
            )
        )

    def test_fixed_wrapper_result_requires_compact_single_json_object(self) -> None:
        app, _ = make_fake_app(self.root / "result-app")
        session = self.root / "result-session"
        session.mkdir()

        for raw, stderr, exit_code, expected in (
            ("{}\n", "", 0, "compact JSON"),
            ("{}{}", "", 0, "valid JSON"),
            ("[]", "", 0, "must be an object"),
            ("{}", "diagnostic", 0, "returned stderr"),
            ("{}", "failed", 7, "exited with 7"),
        ):
            with self.subTest(raw=raw, stderr=stderr, exit_code=exit_code):
                def fake_kexecutor(argv, **kwargs):
                    return wps.KexecutorResult(
                        argv=tuple(argv),
                        request_id="fixture",
                        stdout=raw,
                        stderr=stderr,
                        exit_code=exit_code,
                        transcript=(),
                    )

                adapter = wps.WPSAdapter(
                    self.root / ".gorden-wps-phase0-fixture",
                    app_bundle=app,
                    _runner=FakeRunner(),
                    _kexecutor_runner=fake_kexecutor,
                )
                with self.assertRaisesRegex(wps.WPSProtocolError, expected):
                    adapter._execute_template(
                        "phase0_probe.v1",
                        {"schema_version": "wps_phase0_input.v1", "probe_nonce": "x"},
                        session=session,
                        timeout_seconds=1,
                    )

    def test_persisted_framing_and_thirty_runs_never_unlock_functional_work(self) -> None:
        adapter, run_root, _, runner = self.adapter(
            protocol_handler=phase0_then(lambda request, cwd: None)
        )
        for expected in range(1, wps.MIN_FIXTURE_RUNS_FOR_RUNTIME + 1):
            result = adapter.probe_protocol(allow_execute=True, safe_window=True)
            self.assertTrue(result["framing_verified"])
            self.assertEqual(result["fixture_run_count"], expected)

        reloaded = wps.WPSAdapter(run_root, app_bundle=adapter.app_bundle, _runner=runner)
        reloaded._network_isolation_status = lambda: {  # type: ignore[method-assign]
            "verified": True,
            "mode": "unit_test_fixture",
            "blocker": None,
        }
        doctor = reloaded.doctor()
        self.assertTrue(doctor["framing_verified"])
        self.assertTrue(doctor["fixture_run_gate_passed"])
        self.assertFalse(doctor["functional_capabilities_verified"])
        self.assertFalse(doctor["runtime_ready"])
        self.assertEqual(doctor["status"], "blocked")

        source = run_root / "deck.pptx"
        source.write_bytes(b"fixture deck")
        cli_count = len(protocol_calls(runner))
        blocked = reloaded.validate(source)
        self.assertEqual(blocked["status"], "blocked")
        self.assertEqual(blocked["backend_id"], wps.BACKEND_ID)
        self.assertFalse(blocked["runtime_ready"])
        self.assertFalse(blocked["functional_capabilities_verified"])
        self.assertIsNone(blocked["functional_evidence_sha256"])
        self.assertIn("functional capabilities remain unverified", blocked["blockers"][0])
        self.assertEqual(
            cli_count,
            len(protocol_calls(runner)),
        )

    def test_unverified_validate_fails_closed_without_subprocess(self) -> None:
        adapter, run_root, _, runner = self.adapter()
        source = run_root / "deck.pptx"
        source.write_bytes(b"fixture deck")
        before = (source.read_bytes(), source.stat().st_mtime_ns)
        result = adapter.validate(source)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["backend_id"], wps.BACKEND_ID)
        self.assertFalse(result["runtime_ready"])
        self.assertIn("not verified", result["blockers"][0])
        self.assertEqual(before, (source.read_bytes(), source.stat().st_mtime_ns))
        self.assertFalse(protocol_calls(runner))

    def test_typed_patch_rejects_raw_code_unknown_actions_and_wrong_hash(self) -> None:
        source_hash = "a" * 64
        base = {
            "schema_version": "ppt_patch.v1",
            "input_sha256": source_hash,
            "write_host": "wps",
            "operations": [
                {
                    "op": "set_text",
                    "page": 1,
                    "target": {"name": "title"},
                    "expected_before_hash": "b" * 64,
                    "text": "safe",
                }
            ],
        }
        self.assertEqual(wps.validate_patch(base, source_hash)["operations"][0]["op"], "set_text")
        wrong_host = json.loads(json.dumps(base))
        wrong_host["write_host"] = "powerpoint"
        with self.assertRaisesRegex(wps.WPSSecurityError, "write_host='wps'"):
            wps.validate_patch(wrong_host, source_hash)
        malicious = json.loads(json.dumps(base))
        malicious["operations"][0]["javascript"] = "Application.Quit()"
        with self.assertRaisesRegex(wps.WPSSecurityError, "forbidden key"):
            wps.validate_patch(malicious, source_hash)
        unknown = json.loads(json.dumps(base))
        unknown["operations"][0]["op"] = "run_macro"
        with self.assertRaisesRegex(wps.WPSSecurityError, "unsupported action"):
            wps.validate_patch(unknown, source_hash)
        with self.assertRaisesRegex(wps.WPSSecurityError, "does not match"):
            wps.validate_patch(base, "c" * 64)

    def test_snapshot_uses_isolated_copy_and_preserves_source(self) -> None:
        def host(request: dict[str, Any], cwd: Path):
            self.assertEqual(Path(request["input"]["presentation_path"]).parent, cwd)
            return response(
                request,
                {
                    "schema_version": "native_snapshot.v1",
                    "host": "wps",
                    "status": "passed",
                    "pptx_sha256": request["input"]["candidate_sha256"],
                    "slides": [
                        {"page": 1, "width_emu": 12192000, "height_emu": 6858000, "shapes": []}
                    ],
                    "critical_unsupported": [],
                    "blockers": [],
                },
            )

        adapter, run_root, _, _ = self.adapter(protocol_handler=phase0_then(host))
        source = run_root / "deck.pptx"
        source.write_bytes(b"fixture deck")
        before_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        doctor = arm_fixture_runtime(adapter)
        result = adapter.snapshot(source)
        self.assertEqual(result["status"], "passed")
        assert_cli_runtime_binding(self, result)
        assert_cli_runtime_binding(self, result["snapshot"])
        self.assertEqual(result["candidate_sha256"], before_hash)
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), before_hash)
        session = Path(result["session_dir"])
        self.assertEqual(stat.S_IMODE(session.stat().st_mode), 0o700)
        self.assertEqual((session / "input.pptx").read_bytes(), source.read_bytes())
        self.assertEqual(result["snapshot"]["slides"][0]["width_emu"], 12192000)
        self.assertEqual(result["host_version"], doctor["version"])
        self.assertEqual(result["capability_fingerprint"], doctor["capability_fingerprint"])

    def test_apply_patch_stages_assets_and_never_overwrites_source(self) -> None:
        observed: dict[str, Any] = {}

        def host(request: dict[str, Any], cwd: Path):
            self.assertEqual(request["template_id"], "apply_patch.v1")
            observed.update(request["input"])
            staged = Path(request["input"]["presentation_path"])
            output = Path(request["input"]["output_path"])
            shutil.copy2(staged, output)
            return response(
                request,
                {
                    "schema_version": "wps_apply_patch_result.v1",
                    "status": "passed",
                    "candidate_sha256": request["input"]["candidate_sha256"],
                    "output_path": str(output),
                    "applied_operations": 1,
                    "blockers": [],
                },
            )

        adapter, run_root, _, _ = self.adapter(protocol_handler=phase0_then(host))
        source = run_root / "deck.pptx"
        source.write_bytes(b"fixture deck")
        image = run_root / "photo.png"
        image.write_bytes(b"not decoded by adapter")
        source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        patch = {
            "schema_version": "ppt_patch.v1",
            "input_sha256": source_hash,
            "write_host": "wps",
            "operations": [
                {
                    "op": "add_picture",
                    "page": 1,
                    "name": "gorden-photo-1",
                    "expected_before_hash": "absent",
                    "asset_path": str(image),
                    "x_pt": 10,
                    "y_pt": 20,
                    "w_pt": 100,
                    "h_pt": 80,
                }
            ],
        }
        arm_fixture_runtime(adapter)
        result = adapter.apply_patch(source, patch)
        self.assertEqual(result["status"], "passed")
        assert_cli_runtime_binding(self, result)
        self.assertEqual(Path(result["output_path"]).parent, Path(result["session_dir"]))
        self.assertNotEqual(Path(result["output_path"]), source)
        self.assertEqual(source.read_bytes(), b"fixture deck")
        staged_asset = Path(observed["patch"]["operations"][0]["asset_path"])
        self.assertEqual(staged_asset.parent.name, "assets")
        self.assertEqual(staged_asset.read_bytes(), image.read_bytes())

    def test_picture_path_escape_is_rejected_before_host_call(self) -> None:
        adapter, run_root, _, runner = self.adapter()
        source = run_root / "deck.pptx"
        source.write_bytes(b"fixture")
        outside = self.root / "outside.png"
        outside.write_bytes(b"outside")
        source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        patch = {
            "schema_version": "ppt_patch.v1",
            "input_sha256": source_hash,
            "operations": [
                {
                    "op": "add_picture",
                    "page": 1,
                    "name": "photo",
                    "expected_before_hash": "absent",
                    "asset_path": str(outside),
                }
            ],
        }
        normalized = wps.validate_patch(patch, source_hash)
        session = adapter._new_session("test")
        with self.assertRaisesRegex(wps.WPSSecurityError, "inside RUN_ROOT"):
            adapter._stage_patch_assets(normalized, session)
        self.assertFalse(protocol_calls(runner))

    def test_validate_never_passes_critical_unsupported(self) -> None:
        def host(request: dict[str, Any], cwd: Path):
            candidate = request["input"]["candidate_sha256"]
            if request["template_id"] == "snapshot.v1":
                return response(
                    request,
                    {
                        "schema_version": "native_snapshot.v1",
                        "host": "wps",
                        "status": "passed",
                        "pptx_sha256": candidate,
                        "slides": [
                            {"page": 1, "width_emu": 12192000, "height_emu": 6858000, "shapes": []}
                        ],
                        "critical_unsupported": ["picture_crop"],
                        "blockers": [],
                    },
                )
            preview = cwd / "preview.png"
            preview.write_bytes(b"preview")
            return response(
                request,
                {
                    "schema_version": "wps_preview_result.v1",
                    "status": "passed",
                    "candidate_sha256": candidate,
                    "preview_path": preview.name,
                    "blockers": [],
                },
            )

        adapter, run_root, _, _ = self.adapter(protocol_handler=phase0_then(host))
        source = run_root / "deck.pptx"
        source.write_bytes(b"fixture")
        arm_fixture_runtime(adapter)
        result = adapter.validate(
            source,
            b9_evidence={"host": "wps", "status": "passed", "candidate_sha256": hashlib.sha256(source.read_bytes()).hexdigest()},
        )
        self.assertEqual(result["status"], "blocked")
        self.assertIn("critical native properties are unsupported", result["blockers"])

    def test_validate_requires_external_host_specific_b9_and_returns_preview_hash(self) -> None:
        preview_bytes = b"native WPS preview fixture"

        def host(request: dict[str, Any], cwd: Path):
            candidate = request["input"]["candidate_sha256"]
            if request["template_id"] == "snapshot.v1":
                return response(
                    request,
                    {
                        "schema_version": "native_snapshot.v1",
                        "host": "wps",
                        "status": "passed",
                        "pptx_sha256": candidate,
                        "slides": [
                            {"page": 1, "width_emu": 12192000, "height_emu": 6858000, "shapes": []}
                        ],
                        "unsupported_fields": [],
                        "critical_unsupported": [],
                        "blockers": [],
                    },
                )
            preview = cwd / "preview.png"
            preview.write_bytes(preview_bytes)
            return response(
                request,
                {
                    "schema_version": "wps_preview_result.v1",
                    "status": "passed",
                    "candidate_sha256": candidate,
                    "preview_path": preview.name,
                    # A template self-claim is deliberately ignored by validate().
                    "b9": {"status": "passed"},
                    "blockers": [],
                },
            )

        adapter, run_root, _, _ = self.adapter(protocol_handler=phase0_then(host))
        source = run_root / "deck.pptx"
        source.write_bytes(b"fixture")
        candidate_sha = hashlib.sha256(source.read_bytes()).hexdigest()
        arm_fixture_runtime(adapter)

        preview_result = adapter.preview(source)
        self.assertEqual(preview_result["status"], "passed")
        assert_cli_runtime_binding(self, preview_result)
        assert_cli_runtime_binding(self, preview_result["preview"])
        self.assertEqual(
            preview_result["preview"]["host_version"],
            preview_result["host_version"],
        )
        self.assertEqual(
            preview_result["preview"]["capability_fingerprint"],
            preview_result["capability_fingerprint"],
        )

        no_evidence = adapter.validate(source)
        self.assertEqual(no_evidence["status"], "blocked")
        self.assertIn("host-specific WPS B9 evidence is required", no_evidence["blockers"])

        wrong_host = adapter.validate(
            source,
            b9_evidence={"host": "powerpoint", "status": "passed", "candidate_sha256": candidate_sha},
        )
        self.assertEqual(wrong_host["status"], "blocked")
        self.assertIn("B9 evidence host must be wps", wrong_host["blockers"])

        passed = adapter.validate(
            source,
            b9_evidence={"host": "wps", "status": "passed", "candidate_sha256": candidate_sha},
        )
        self.assertEqual(passed["status"], "passed")
        assert_cli_runtime_binding(self, passed)
        self.assertEqual(passed["preview_sha256"], hashlib.sha256(preview_bytes).hexdigest())
        self.assertEqual(passed["b9_evidence"]["host"], "wps")
        self.assertTrue(passed["host_version"])
        self.assertRegex(passed["capability_fingerprint"], r"^[0-9a-f]{64}$")

    def test_bounded_runner_requests_no_shell_and_new_process_group(self) -> None:
        captured: dict[str, Any] = {}

        class ReadPipe:
            def __init__(self, data: bytes) -> None:
                self.data = data

            def read(self, _size: int) -> bytes:
                data, self.data = self.data, b""
                return data

        class WritePipe:
            def write(self, data: bytes) -> int:
                captured["stdin"] = data
                return len(data)

            def flush(self) -> None:
                pass

            def close(self) -> None:
                pass

        class FakePopen:
            pid = 12345
            returncode = 0

            def __init__(self, argv, **kwargs) -> None:
                captured["argv"] = argv
                captured["kwargs"] = kwargs
                self.stdin = WritePipe()
                self.stdout = ReadPipe(b"{}")
                self.stderr = ReadPipe(b"")

            def poll(self):
                return self.returncode

            def wait(self, timeout=None):
                return self.returncode

        with mock.patch.object(wps.subprocess, "Popen", FakePopen):
            result = wps._run_bounded(
                ("/bin/fake", "--fixed"),
                input_bytes=b"typed\n",
                cwd=self.root,
                timeout_seconds=1,
                output_limit_bytes=64,
            )
        self.assertEqual(result.returncode, 0)
        self.assertFalse(captured["kwargs"]["shell"])
        self.assertTrue(captured["kwargs"]["start_new_session"])
        self.assertEqual(captured["argv"], ["/bin/fake", "--fixed"])

    def test_kexecutor_runner_performs_sequential_jsonl_lifecycle_and_clears_cowork_key(self) -> None:
        helper = r'''
import json, os, sys
init = json.loads(sys.stdin.readline())
assert init == {"type":"request.init","seq":1,"config":{}}
print(json.dumps({"type":"response.log","seq":0,"level":1,"message":"fixture init"}, separators=(",", ":")), flush=True)
print(json.dumps({"type":"response.init","seq":1,"error_code":0,"error_message":""}, separators=(",", ":")), flush=True)
run = json.loads(sys.stdin.readline())
assert run["type"] == "request.run" and run["seq"] == 2
assert run["command"] == "wppheadlessjscli" and run["streaming"] is False
assert run["args"]["filePath"] == "" and isinstance(run["args"]["script"], str)
inner = json.dumps({"ipc": os.environ.get("_COWORK_IPC_KEY")}, separators=(",", ":"))
print(json.dumps({"type":"response.log","seq":0,"level":0,"message":"fixture run"}, separators=(",", ":")), flush=True)
print(json.dumps({"type":"response.run.done","seq":2,"request_id":run["request_id"],"stdout":inner,"stderr":"","exit_code":0}, separators=(",", ":")), flush=True)
shutdown = json.loads(sys.stdin.readline())
assert shutdown == {"type":"request.shutdown","seq":3}
print(json.dumps({"type":"response.shutdown","seq":3,"error_code":0}, separators=(",", ":")), flush=True)
'''
        with mock.patch.dict(os.environ, {"_COWORK_IPC_KEY": "must-not-leak"}):
            result = wps._run_kexecutor_session(
                (sys.executable, "-c", helper),
                script="(function(){return '{}';}())",
                cwd=self.root,
                timeout_seconds=3,
                output_limit_bytes=64 * 1024,
            )
        self.assertEqual(json.loads(result.stdout), {"ipc": None})
        self.assertEqual(
            [record["type"] for record in result.transcript],
            [
                "response.log",
                "response.init",
                "response.log",
                "response.run.done",
                "response.shutdown",
            ],
        )
        log_records = [record for record in result.transcript if record["type"] == "response.log"]
        self.assertEqual(log_records[0]["message_length_bytes"], len(b"fixture init"))
        self.assertRegex(log_records[0]["message_sha256"], r"^[0-9a-f]{64}$")
        self.assertNotIn("message", log_records[0])

    def test_kexecutor_log_frames_are_exact_bounded_and_redacted(self) -> None:
        invalid_records = (
            {"type": "response.log", "seq": 0, "level": 1, "message": "x", "extra": True},
            {"type": "response.log", "seq": 1, "level": 1, "message": "x"},
            {"type": "response.log", "seq": 0, "level": "info", "message": "x"},
            {"type": "response.log", "seq": 0, "level": 4, "message": "x"},
            {"type": "response.log", "seq": 0, "level": 1, "message": 7},
            {
                "type": "response.log",
                "seq": 0,
                "level": 1,
                "message": "x" * (wps.MAX_KEEXECUTOR_LOG_MESSAGE_BYTES + 1),
            },
        )
        for record in invalid_records:
            helper = f'''\
import json, sys
json.loads(sys.stdin.readline())
print({json.dumps(json.dumps(record, separators=(",", ":")))}, flush=True)
'''
            with self.subTest(record=record), self.assertRaises(wps.WPSProtocolError):
                wps._run_kexecutor_session(
                    (sys.executable, "-c", helper),
                    script="fixed",
                    cwd=self.root,
                    timeout_seconds=2,
                    output_limit_bytes=128 * 1024,
                )

        helper = f'''\
import json, sys
json.loads(sys.stdin.readline())
record=json.dumps({{"type":"response.log","seq":0,"level":1,"message":"x"}}, separators=(",", ":"))
for _ in range({wps.MAX_KEEXECUTOR_LOG_FRAMES_PER_WAIT + 1}):
    print(record, flush=True)
'''
        with self.assertRaisesRegex(wps.WPSProtocolError, "too many log frames"):
            wps._run_kexecutor_session(
                (sys.executable, "-c", helper),
                script="fixed",
                cwd=self.root,
                timeout_seconds=2,
                output_limit_bytes=128 * 1024,
            )

    def test_kexecutor_runner_rejects_mismatch_eof_trailing_and_timeout(self) -> None:
        cases = {
            "mismatch": r'''
import json, sys
json.loads(sys.stdin.readline())
print('{"type":"response.init","seq":9,"error_code":0,"error_message":""}', flush=True)
''',
            "eof": "import sys; sys.stdin.readline()",
            "unknown_field": r'''
import sys
sys.stdin.readline()
print('{"type":"response.init","seq":1,"error_code":0,"error_message":"","extra":true}', flush=True)
''',
            "init_message": r'''
import sys
sys.stdin.readline()
print('{"type":"response.init","seq":1,"error_code":0,"error_message":"unexpected"}', flush=True)
''',
            "trailing": r'''
import json, sys
json.loads(sys.stdin.readline())
print('{"type":"response.init","seq":1,"error_code":0,"error_message":""}', flush=True)
run=json.loads(sys.stdin.readline())
print(json.dumps({"type":"response.run.done","seq":2,"request_id":run["request_id"],"stdout":"{}","stderr":"","exit_code":0}, separators=(",", ":")), flush=True)
json.loads(sys.stdin.readline())
sys.stdout.write('{"type":"response.shutdown","seq":3,"error_code":0}\n{}\n'); sys.stdout.flush()
''',
            "timeout": "import sys,time; sys.stdin.readline(); time.sleep(2)",
        }
        for name, helper in cases.items():
            with self.subTest(name=name):
                with self.assertRaises(wps.WPSProtocolError):
                    wps._run_kexecutor_session(
                        (sys.executable, "-c", helper),
                        script="(function(){return '{}';}())",
                        cwd=self.root,
                        timeout_seconds=0.3 if name == "timeout" else 2,
                        output_limit_bytes=64 * 1024,
                    )

        oversized = b'{"x":"' + (b"a" * (wps.MAX_KEEXECUTOR_LINE_BYTES + 1)) + b'"}\n'
        with self.assertRaisesRegex(wps.WPSProtocolError, "exceeds"):
            wps._parse_jsonl_records(oversized)

        diagnostic = r'''
import sys
sys.stdin.readline()
print('{"type":"response.init","seq":1,"error_code":0,"unexpected":true}', flush=True)
'''
        with self.assertRaisesRegex(
            wps.WPSProtocolError,
            r"response\.init.*missing=\['error_message'\].*unknown=\['unexpected'\]",
        ):
            wps._run_kexecutor_session(
                (sys.executable, "-c", diagnostic),
                script="fixed",
                cwd=self.root,
                timeout_seconds=2,
                output_limit_bytes=64 * 1024,
            )

    def test_kexecutor_shutdown_requires_exact_three_field_response(self) -> None:
        for shutdown_record in (
            {"type": "response.shutdown", "seq": 3},
            {"type": "response.shutdown", "seq": 3, "error_code": 1},
            {
                "type": "response.shutdown",
                "seq": 3,
                "error_code": 0,
                "error_message": "",
            },
        ):
            helper = f'''\
import json, sys
json.loads(sys.stdin.readline())
print(json.dumps({{"type":"response.init","seq":1,"error_code":0,"error_message":""}}, separators=(",", ":")), flush=True)
run=json.loads(sys.stdin.readline())
print(json.dumps({{"type":"response.run.done","seq":2,"request_id":run["request_id"],"stdout":"{{}}","stderr":"","exit_code":0}}, separators=(",", ":")), flush=True)
json.loads(sys.stdin.readline())
print({json.dumps(json.dumps(shutdown_record, separators=(",", ":")))}, flush=True)
'''
            with self.subTest(shutdown_record=shutdown_record):
                with self.assertRaises(wps.WPSProtocolError):
                    wps._run_kexecutor_session(
                        (sys.executable, "-c", helper),
                        script="fixed",
                        cwd=self.root,
                        timeout_seconds=2,
                        output_limit_bytes=64 * 1024,
                    )

    def test_kexecutor_timeout_validation_precedes_spawn_and_done_timeout_is_finite(self) -> None:
        for invalid in (True, 0, -1, float("nan"), float("inf"), 301):
            with self.subTest(invalid=invalid), mock.patch.object(wps.subprocess, "Popen") as popen:
                with self.assertRaises(ValueError):
                    wps._run_kexecutor_session(
                        (sys.executable, "-c", "pass"),
                        script="fixed",
                        cwd=self.root,
                        timeout_seconds=invalid,
                        output_limit_bytes=1024,
                    )
                popen.assert_not_called()

        for rendered in ("NaN", "Infinity", "-1"):
            helper = f'''\
import json, sys
json.loads(sys.stdin.readline())
print('{{"type":"response.init","seq":1,"error_code":0,"error_message":""}}', flush=True)
run=json.loads(sys.stdin.readline())
print('{{"type":"response.run.done","seq":2,"request_id":"'+run["request_id"]+'","stdout":"{{}}","stderr":"","exit_code":0,"timeout_seconds":{rendered}}}', flush=True)
'''
            with self.subTest(rendered=rendered), self.assertRaises(wps.WPSProtocolError):
                wps._run_kexecutor_session(
                    (sys.executable, "-c", helper),
                    script="fixed",
                    cwd=self.root,
                    timeout_seconds=2,
                    output_limit_bytes=64 * 1024,
                )

    def test_kexecutor_initialization_failure_cleans_spawned_child_and_pipes(self) -> None:
        process = mock.Mock()
        process.stdin = tempfile.TemporaryFile()
        process.stdout = tempfile.TemporaryFile()
        process.stderr = tempfile.TemporaryFile()
        process.poll.return_value = None
        selector = mock.Mock()
        selector.register.side_effect = RuntimeError("fixture selector failure")
        with (
            mock.patch.object(wps.subprocess, "Popen", return_value=process),
            mock.patch.object(wps.selectors, "DefaultSelector", return_value=selector),
            mock.patch.object(wps, "_terminate_process_group") as terminate,
            self.assertRaisesRegex(RuntimeError, "selector failure"),
        ):
            wps._run_kexecutor_session(
                (sys.executable, "-c", "pass"),
                script="fixed",
                cwd=self.root,
                timeout_seconds=2,
                output_limit_bytes=1024,
            )
        selector.close.assert_called_once()
        terminate.assert_called_once_with(process)
        self.assertTrue(process.stdin.closed)
        self.assertTrue(process.stdout.closed)
        self.assertTrue(process.stderr.closed)

    def test_process_group_cleanup_never_masks_the_triggering_error(self) -> None:
        process = mock.Mock()
        process.pid = 12345
        with mock.patch.object(
            wps.os,
            "killpg",
            side_effect=PermissionError("fixture process-group denial"),
        ):
            wps._terminate_process_group(process)
        process.wait.assert_not_called()

    def test_kexecutor_write_all_handles_partial_writes_and_blocked_reader(self) -> None:
        helper = r'''
import json, sys
init=json.loads(sys.stdin.readline())
print('{"type":"response.init","seq":1,"error_code":0,"error_message":""}', flush=True)
run=json.loads(sys.stdin.readline())
print(json.dumps({"type":"response.run.done","seq":2,"request_id":run["request_id"],"stdout":"{}","stderr":"","exit_code":0}, separators=(",", ":")), flush=True)
json.loads(sys.stdin.readline())
print('{"type":"response.shutdown","seq":3,"error_code":0}', flush=True)
'''
        real_write = wps.os.write

        def partial_write(fd, data):
            return real_write(fd, data[:7])

        with mock.patch.object(wps.os, "write", side_effect=partial_write):
            result = wps._run_kexecutor_session(
                (sys.executable, "-c", helper),
                script="x" * (256 * 1024),
                cwd=self.root,
                timeout_seconds=3,
                output_limit_bytes=64 * 1024,
            )
        self.assertEqual(result.stdout, "{}")

        blocked = r'''
import sys, time
sys.stdin.readline()
print('{"type":"response.init","seq":1,"error_code":0,"error_message":""}', flush=True)
time.sleep(2)
'''
        with self.assertRaisesRegex(wps.WPSProtocolError, "timed out"):
            wps._run_kexecutor_session(
                (sys.executable, "-c", blocked),
                script="x" * (256 * 1024),
                cwd=self.root,
                timeout_seconds=0.25,
                output_limit_bytes=64 * 1024,
            )


if __name__ == "__main__":
    unittest.main()
