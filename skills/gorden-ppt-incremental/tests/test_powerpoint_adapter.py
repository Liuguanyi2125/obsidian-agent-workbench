from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
import zipfile


SKILL_ROOT = Path(__file__).resolve().parents[1]
for import_root in (SKILL_ROOT / "scripts", SKILL_ROOT):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))
MODULE_PATH = SKILL_ROOT / "scripts/gorden_incremental/adapters/powerpoint.py"
SPEC = importlib.util.spec_from_file_location("gorden_powerpoint_adapter", MODULE_PATH)
assert SPEC and SPEC.loader
powerpoint = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = powerpoint
SPEC.loader.exec_module(powerpoint)


TEST_CAPABILITY = "a" * 64
TEST_RUNTIME_BINDING = {
    "backend_id": powerpoint.BACKEND_ID,
    "runtime_ready": True,
    "functional_capabilities_verified": True,
    "functional_evidence_sha256": "b" * 64,
    "functional_evidence_schema_version": "powerpoint-functional-evidence.v1",
    "functional_evidence_suite_id": "mac-arm64-wpp-16.111",
}


def required_sdef_text(
    *,
    omit_property: tuple[str, str] | None = None,
    misplaced_property: tuple[str, str, str] | None = None,
) -> str:
    properties = {
        name: set(values)
        for name, values in powerpoint.REQUIRED_SDEF_PROPERTIES.items()
    }
    if omit_property is not None:
        properties[omit_property[0]].discard(omit_property[1])
    if misplaced_property is not None:
        source_class, property_name, destination_class = misplaced_property
        properties[source_class].discard(property_name)
        properties[destination_class].add(property_name)
    lines = ["<dictionary><suite name=\"PowerPoint\">"]
    class_names = sorted(
        set(properties) | set(powerpoint.REQUIRED_SDEF_ELEMENTS)
    )
    for class_name in class_names:
        lines.append(f'<class name="{class_name}">')
        for property_name in sorted(properties.get(class_name, set())):
            lines.append(f'<property name="{property_name}"/>')
        for element_type in sorted(
            powerpoint.REQUIRED_SDEF_ELEMENTS.get(class_name, set())
        ):
            lines.append(f'<element type="{element_type}"/>')
        lines.append("</class>")
    lines.append("</suite></dictionary>")
    return "".join(lines)


def test_pptx_bytes(slide_xml: str) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".pptx") as handle:
        with zipfile.ZipFile(handle.name, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "[Content_Types].xml",
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
                '</Types>',
            )
            archive.writestr(
                "_rels/.rels",
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
                '</Relationships>',
            )
            archive.writestr(
                "ppt/presentation.xml",
                '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                '<p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>',
            )
            archive.writestr("ppt/slides/slide1.xml", slide_xml)
        handle.seek(0)
        return handle.read()


def phase0_primary_slide_xml() -> str:
    return (
        '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:sp><p:nvSpPr>'
        f'<p:cNvPr id="2" name="{powerpoint.PHASE0_PRIMARY_SHAPE_NAME}"/>'
        '<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr/></p:sp>'
        '</p:spTree></p:cSld></p:sld>'
    )


def phase0_group_slide_xml() -> str:
    child_xml = "".join(
        '<p:sp><p:nvSpPr>'
        f'<p:cNvPr id="{index + 3}" name="{name}"/>'
        '<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr/></p:sp>'
        for index, name in enumerate(sorted(powerpoint.PHASE0_GROUP_CHILD_NAMES))
    )
    return (
        '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:grpSp><p:nvGrpSpPr>'
        f'<p:cNvPr id="2" name="{powerpoint.PHASE0_GROUP_SHAPE_NAME}"/>'
        '<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'
        f'{child_xml}</p:grpSp></p:spTree></p:cSld></p:sld>'
    )


def phase0_response(stage: str, staged: str) -> str:
    responses = {
        "open": "opened",
        "path": f"{staged}\ttrue",
        "slide": "1\t1\t256",
        "page_setup": "960\t960\t540",
        "shape": (
            f"1\t{powerpoint.PHASE0_PRIMARY_SHAPE_NAME}\t17\t10\t20\t300\t60\t0\ttrue\t1"
        ),
        "text": "true\ttrue\tPhase 0\tAptos\t18\tfalse\tfalse",
        "run": "2\tA|Aptos|18|false|false|0,0,0\nB|Aptos|18|false|false|0,0,0",
        "fill": "true\tsolid fill\t255,255,255\t0",
        "line": "0,0,0\t0\t1",
        "group": (
            f"6\t2\t{','.join(sorted(powerpoint.PHASE0_GROUP_CHILD_NAMES))}"
        ),
        "close": "close_requested",
    }
    return f"PHASE0\t{stage}\t{responses[stage]}\n"


def snapshot_text(
    *,
    unsupported_geometry: bool = False,
    unsupported_fill: bool = False,
    unsupported_crop: bool = False,
    shape_type: int = 17,
    shape_name: str = "Gorden_Title",
    text_content: str = "Old title",
    run_text: str | None = None,
    supported_media: bool = False,
    is_child: bool = False,
    group_children_count: str = "not_applicable",
    crop_values: tuple[float, float, float, float] | None = None,
) -> str:
    left = "unsupported" if unsupported_geometry else "10"
    fill_color = "unsupported" if unsupported_fill else "255,255,255"
    crop: str | float = (
        "unsupported"
        if shape_type in {11, 13} and unsupported_crop
        else "0" if shape_type in {11, 13} else "not_applicable"
    )
    crop_edges: tuple[str | float, str | float, str | float, str | float] = (
        crop_values if crop_values is not None else (crop, crop, crop, crop)
    )
    actual_run_text = text_content if run_text is None else run_text
    media_values = (
        ("video", "clip.mp4", "false", "true")
        if shape_type == 16 and supported_media
        else ("unsupported", "unsupported", "unsupported", "unsupported")
    )
    return "\n".join(
        [
            "PRESENTATION\t/staged/deck.pptx\t1\t960\t540",
            "SLIDE\t1\t256\tSlide 1",
            "\t".join(
                [
                    "SHAPE",
                    "1",
                    "1",
                    shape_name,
                    str(shape_type),
                    left,
                    "20",
                    "300",
                    "60",
                    "0",
                    "true",
                    "1",
                    text_content,
                    "Aptos",
                    "24",
                    "true",
                    "false",
                    *(str(value) for value in crop_edges),
                    "true",
                    "solid",
                    fill_color,
                    "0",
                    "0,0,0",
                    "0",
                    "1",
                    "passed",
                    *media_values,
                    "true" if is_child else "false",
                    group_children_count,
                ]
            ),
            f"TEXT_RUN\t1\t1\t1\t{actual_run_text}\tAptos\t24\ttrue\tfalse\t0,0,0",
        ]
    )


class FakeRunner:
    def __init__(
        self,
        *,
        inventory: str = "",
        unsupported_geometry: bool = False,
        unsupported_fill: bool = False,
        unsupported_crop: bool = False,
        shape_type: int = 17,
        render_error: str | None = None,
        supported_media: bool = False,
    ) -> None:
        self.inventory = inventory
        self.unsupported_geometry = unsupported_geometry
        self.unsupported_fill = unsupported_fill
        self.unsupported_crop = unsupported_crop
        self.shape_type = shape_type
        self.render_error = render_error
        self.supported_media = supported_media
        self.group_flattened = False
        self.calls: list[tuple[str, list[str]]] = []

    def run(self, script: str, args: list[str], timeout: int = 120):
        del timeout
        self.calls.append((script, list(args)))
        if "GORDEN_FIXED_TEMPLATE:inventory-v1" in script:
            return {"returncode": 0, "stdout": self.inventory, "stderr": ""}
        if "GORDEN_FIXED_TEMPLATE:snapshot-v1" in script:
            if self.group_flattened:
                return {
                    "returncode": 0,
                    "stdout": snapshot_text(
                        shape_type=1,
                        shape_name="Gorden_GroupChild_A",
                    ),
                    "stderr": "",
                }
            return {
                "returncode": 0,
                "stdout": snapshot_text(
                    unsupported_geometry=self.unsupported_geometry,
                    unsupported_fill=self.unsupported_fill,
                    unsupported_crop=self.unsupported_crop,
                    shape_type=self.shape_type,
                    supported_media=self.supported_media,
                    group_children_count=("1" if self.shape_type == 6 else "not_applicable"),
                ),
                "stderr": "",
            }
        if "GORDEN_FIXED_TEMPLATE:group-flatten-for-snapshot-v1" in script:
            self.group_flattened = True
            return {
                "returncode": 0,
                "stdout": "GROUP_LINK\t1\tGorden_Title\t1\tGorden_GroupChild_A\n",
                "stderr": "",
            }
        if "GORDEN_FIXED_TEMPLATE:apply-existing-shape-op-v1" in script:
            staged = Path(args[0])
            staged.write_bytes(staged.read_bytes() + b"\nmock-powerpoint-save")
            return {"returncode": 0, "stdout": "OK\n", "stderr": ""}
        if "GORDEN_FIXED_TEMPLATE:render-pdf-v1" in script:
            if self.render_error is not None:
                return {
                    "returncode": 1,
                    "stdout": "",
                    "stderr": self.render_error,
                }
            Path(args[1]).write_bytes(b"%PDF-1.7\nmock preview\n")
            return {"returncode": 0, "stdout": "OK\n", "stderr": ""}
        if "GORDEN_FIXED_TEMPLATE:cleanup-staged-presentation-v1" in script:
            return {"returncode": 0, "stdout": "NOT_OPEN\n", "stderr": ""}
        if "GORDEN_FIXED_TEMPLATE:powerpoint-phase0-one-stage-v1" in script:
            return {
                "returncode": 0,
                "stdout": phase0_response(args[1], args[0]),
                "stderr": (
                    f"GORDEN_PHASE0\\tSTART\\t{args[1]}\n"
                    f"GORDEN_PHASE0\\tPASS\\t{args[1]}\n"
                ),
            }
        raise AssertionError("Unknown fixed template")


class DynamicLifecycleRunner(FakeRunner):
    def __init__(
        self,
        *,
        fail_template: str | None = None,
        cleanup_fails: bool = False,
        open_documents: list[str] | None = None,
    ) -> None:
        super().__init__()
        self.fail_template = fail_template
        self.cleanup_fails = cleanup_fails
        self.running = bool(open_documents)
        self.open_documents = list(open_documents or [])
        self.timeout_staged_path: str | None = None
        self.cleanup_saw_existing_file: bool | None = None
        self.timeouts: list[int] = []

    def process_probe(self) -> bool:
        return self.running

    def _inventory_output(self) -> str:
        return "\n".join(f"DOC\t{path}\ttrue" for path in self.open_documents)

    def _leave_staged_open(self, staged_path: str) -> dict:
        self.running = True
        self.timeout_staged_path = staged_path
        if staged_path not in self.open_documents:
            self.open_documents.append(staged_path)
        return {
            "returncode": -9,
            "stdout": "",
            "stderr": "",
            "timed_out": True,
        }

    def run(self, script: str, args: list[str], timeout: int = 120):
        self.calls.append((script, list(args)))
        self.timeouts.append(timeout)
        if "GORDEN_FIXED_TEMPLATE:inventory-v1" in script:
            return {"returncode": 0, "stdout": self._inventory_output(), "stderr": ""}
        if "GORDEN_FIXED_TEMPLATE:snapshot-v1" in script:
            if self.fail_template == "snapshot":
                return self._leave_staged_open(args[0])
            self.running = True
            return {"returncode": 0, "stdout": snapshot_text(), "stderr": ""}
        if "GORDEN_FIXED_TEMPLATE:apply-existing-shape-op-v1" in script:
            if self.fail_template == "apply":
                return self._leave_staged_open(args[0])
            self.running = True
            staged = Path(args[0])
            staged.write_bytes(staged.read_bytes() + b"\nmock-powerpoint-save")
            return {"returncode": 0, "stdout": "OK\n", "stderr": ""}
        if "GORDEN_FIXED_TEMPLATE:render-pdf-v1" in script:
            if self.fail_template == "render":
                return self._leave_staged_open(args[0])
            self.running = True
            Path(args[1]).write_bytes(b"%PDF-1.7\nmock preview\n")
            return {"returncode": 0, "stdout": "OK\n", "stderr": ""}
        if "GORDEN_FIXED_TEMPLATE:cleanup-staged-presentation-v1" in script:
            staged_path = args[0]
            self.cleanup_saw_existing_file = Path(staged_path).exists()
            if self.cleanup_fails:
                return {
                    "returncode": -9,
                    "stdout": "",
                    "stderr": "",
                    "timed_out": True,
                }
            exact_hits = [path for path in self.open_documents if path == staged_path]
            if len(exact_hits) > 1:
                return {
                    "returncode": 1,
                    "stdout": "",
                    "stderr": "cleanup_exact_path_not_unique",
                }
            if exact_hits:
                self.open_documents.remove(staged_path)
                self.running = bool(self.open_documents)
                return {"returncode": 0, "stdout": "CLOSED\n", "stderr": ""}
            return {"returncode": 0, "stdout": "NOT_OPEN\n", "stderr": ""}
        if "GORDEN_FIXED_TEMPLATE:powerpoint-phase0-one-stage-v1" in script:
            staged_path, stage = args
            if self.fail_template == f"phase0:{stage}":
                result = self._leave_staged_open(staged_path)
                result["stderr"] = f"GORDEN_PHASE0\\tSTART\\t{stage}\n"
                return result
            self.running = True
            if staged_path not in self.open_documents:
                self.open_documents.append(staged_path)
            if stage == "close":
                self.open_documents.remove(staged_path)
                self.running = bool(self.open_documents)
            return {
                "returncode": 0,
                "stdout": phase0_response(stage, staged_path),
                "stderr": (
                    f"GORDEN_PHASE0\\tSTART\\t{stage}\n"
                    f"GORDEN_PHASE0\\tPASS\\t{stage}\n"
                ),
            }
        raise AssertionError("Unknown fixed template")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PowerPointAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "deck.pptx"
        self.source.write_bytes(
            test_pptx_bytes(
                '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<p:cSld><p:spTree/></p:cSld></p:sld>'
            )
        )
        self.run_root = self.root / "run"
        self.home = self.root / "home"
        self.app = self.root / "Microsoft PowerPoint.app"
        (self.app / "Contents/MacOS").mkdir(parents=True)
        (self.app / "Contents/Resources").mkdir(parents=True)
        with (self.app / "Contents/Info.plist").open("wb") as handle:
            plistlib.dump(
                {
                    "CFBundleIdentifier": "com.microsoft.Powerpoint",
                    "CFBundleShortVersionString": "16.111.3",
                    "CFBundleVersion": "16.111.26080215",
                },
                handle,
            )
        (self.app / "Contents/MacOS/Microsoft PowerPoint").write_bytes(b"signed-binary")
        (self.app / "Contents/Resources/PowerPoint.sdef").write_text(
            required_sdef_text(),
            encoding="utf-8",
        )
        self.static_calls: list[list[str]] = []

    def tearDown(self) -> None:
        self.temp.cleanup()

    def static_command(self, argv, timeout=10):
        del timeout
        args = [str(item) for item in argv]
        self.static_calls.append(args)
        if args[:2] == ["/usr/bin/lipo", "-archs"]:
            return 0, "x86_64 arm64\n", ""
        if "--verify" in args and "--strict" in args:
            return 0, "", ""
        if "-dv" in args:
            return 0, "", "Identifier=com.microsoft.Powerpoint\nTeamIdentifier=UBF8T346G9\n"
        raise AssertionError(args)

    def adapter(
        self,
        runner: FakeRunner,
        *,
        running: bool = False,
        approved_capability_fingerprint: str | None = None,
        static_command=None,
    ):
        adapter = powerpoint.PowerPointAdapter(
            runner=runner,
            app_path=self.app,
            home=self.home,
            process_probe=lambda: running,
            static_command=static_command or self.static_command,
            approved_capability_fingerprint=approved_capability_fingerprint,
        )
        def production_gate():
            identity = adapter._host_gate()
            identity.update(TEST_RUNTIME_BINDING)
            return identity

        adapter._production_host_gate = production_gate
        return adapter

    def dynamic_adapter(
        self,
        runner: DynamicLifecycleRunner,
        *,
        file_handle_probe=None,
        sleep_fn=None,
    ):
        adapter = powerpoint.PowerPointAdapter(
            runner=runner,
            app_path=self.app,
            home=self.home,
            process_probe=runner.process_probe,
            file_handle_probe=file_handle_probe,
            sleep_fn=sleep_fn,
            static_command=self.static_command,
        )
        def production_gate():
            identity = adapter._host_gate()
            identity.update(TEST_RUNTIME_BINDING)
            return identity

        adapter._production_host_gate = production_gate
        return adapter

    def phase0_fixture(self, *, group: bool = False) -> Path:
        name = (
            powerpoint.PHASE0_GROUP_FIXTURE_NAME
            if group
            else powerpoint.PHASE0_PRIMARY_FIXTURE_NAME
        )
        path = self.root / name
        slide_xml = phase0_group_slide_xml() if group else phase0_primary_slide_xml()
        path.write_bytes(test_pptx_bytes(slide_xml))
        return path

    def assert_test_runtime_binding(self, result: dict) -> None:
        for key, value in TEST_RUNTIME_BINDING.items():
            self.assertEqual(result.get(key), value, (key, result))
        self.assertEqual(result.get("host_version"), "16.111.3")
        self.assertRegex(result.get("capability_fingerprint", ""), r"^[0-9a-f]{64}$")

    def parsed_shape(
        self, *, shape_type: int = 17, supported_media: bool = False
    ) -> dict:
        parsed = powerpoint._parse_snapshot_output(
            snapshot_text(
                shape_type=shape_type,
                supported_media=supported_media,
                group_children_count=("1" if shape_type == 6 else "not_applicable"),
            ),
            pptx_path=self.source,
            pptx_sha256=sha256(self.source),
            host_version="16.111.3",
            capability_fingerprint=TEST_CAPABILITY,
        )
        return parsed["slides"][0]["shapes"][0]

    def patch(
        self,
        op: str = "set_text",
        fields: dict | None = None,
        *,
        shape_type: int = 17,
        supported_media: bool = False,
    ) -> dict:
        shape = self.parsed_shape(
            shape_type=shape_type,
            supported_media=supported_media,
        )
        operation = {
            "op": op,
            "page": 1,
            "target": {
                "name": shape["name"],
                "fingerprint": shape["fingerprint"],
            },
            "expected_before_hash": shape["fingerprint"],
        }
        operation.update({"text": "New title"} if fields is None else fields)
        return {
            "schema_version": "ppt_patch.v1",
            "write_host": "powerpoint",
            "input_pptx": {"path": str(self.source), "sha256": sha256(self.source)},
            "operations": [operation],
        }

    def test_doctor_is_static_and_does_not_call_runner(self) -> None:
        runner = FakeRunner()
        adapter = self.adapter(runner, running=True)
        result = adapter.doctor()
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["backend_id"], powerpoint.BACKEND_ID)
        self.assertIs(result["runtime_ready"], False)
        self.assertIs(result["functional_capabilities_verified"], False)
        self.assertIsNone(result["functional_evidence_sha256"])
        self.assertIsNone(result["functional_evidence_schema_version"])
        self.assertIsNone(result["functional_evidence_suite_id"])
        self.assertEqual(result["probe_kind"], "static")
        self.assertFalse(result["apple_events_sent"])
        self.assertTrue(result["process_running"])
        self.assertTrue(result["codesign_strict_verified"])
        self.assertEqual(result["team_identifier"], "UBF8T346G9")
        self.assertEqual(result["host_version"], "16.111.3")
        self.assertEqual(result["adapter_source_sha256"], sha256(MODULE_PATH))
        self.assertEqual(
            result["parser_compiler_identity"]["id"],
            powerpoint.PARSER_COMPILER_ID,
        )
        self.assertEqual(
            result["parser_compiler_identity"]["adapter_source_sha256"],
            sha256(MODULE_PATH),
        )
        self.assertRegex(result["capability_fingerprint"], r"^[0-9a-f]{64}$")
        self.assertTrue(any("--verify" in call and "--strict" in call for call in self.static_calls))
        self.assertEqual(runner.calls, [])

    def test_doctor_requires_class_scoped_sdef_properties(self) -> None:
        sdef = self.app / "Contents/Resources/PowerPoint.sdef"
        sdef.write_text(
            required_sdef_text(
                misplaced_property=("presentation", "full name", "shape")
            ),
            encoding="utf-8",
        )

        result = self.adapter(FakeRunner()).doctor()

        self.assertEqual(result["status"], "blocked")
        blocker = next(
            item for item in result["blockers"] if item["code"] == "sdef_terms_missing"
        )
        self.assertIn(
            "property:presentation.full name",
            blocker["details"]["terms"],
        )

    def test_production_entrypoints_fail_closed_without_functional_evidence(self) -> None:
        runner = FakeRunner()
        adapter = powerpoint.PowerPointAdapter(
            runner=runner,
            app_path=self.app,
            home=self.home,
            process_probe=lambda: False,
            static_command=self.static_command,
        )

        snapshot = adapter.native_snapshot(self.source, self.run_root)
        applied = adapter.apply_patch(self.source, self.patch(), self.run_root)
        validated = adapter.validate(self.source, self.run_root)

        for result in (snapshot, applied, validated):
            self.assertEqual(result["status"], "blocked", result)
            self.assertEqual(
                result["blockers"][0]["code"],
                "functional_capability_unverified",
                result,
            )
        self.assertEqual(runner.calls, [])

    def test_doctor_fails_closed_on_malformed_sdef(self) -> None:
        (self.app / "Contents/Resources/PowerPoint.sdef").write_text(
            '<dictionary><class name="presentation">',
            encoding="utf-8",
        )

        result = self.adapter(FakeRunner()).doctor()

        self.assertEqual(result["status"], "blocked")
        self.assertIn("sdef_unreadable", [item["code"] for item in result["blockers"]])

    def test_snapshot_template_defers_close_and_guards_slide_name(self) -> None:
        snapshot = powerpoint.SNAPSHOT_SCRIPT
        self.assertNotIn("close targetPresentation", snapshot)
        self.assertNotIn("safeValue(name of s)", snapshot)
        self.assertIn('set slideNameValue to "unsupported"', snapshot)
        self.assertIn("set slideNameValue to name of s", snapshot)
        self.assertIn('if shapeLabel is "shape type auto" then return 1', snapshot)
        self.assertIn("my shapeTypeNumber(shape type of shp)", snapshot)

    def test_capability_fingerprint_binds_parser_compiler_identity(self) -> None:
        adapter = self.adapter(FakeRunner())
        baseline = adapter.doctor()["capability_fingerprint"]
        original = powerpoint._parser_compiler_identity
        altered_identity = dict(original())
        altered_identity["adapter_source_sha256"] = "0" * 64
        try:
            powerpoint._parser_compiler_identity = lambda: dict(altered_identity)
            altered = adapter.doctor()["capability_fingerprint"]
        finally:
            powerpoint._parser_compiler_identity = original
        self.assertNotEqual(altered, baseline)

    def test_mid_operation_functional_evidence_drift_fails_closed(self) -> None:
        adapter = self.adapter(FakeRunner())
        baseline = {
            "capability_fingerprint": "a" * 64,
            "host_version": "16.111.3",
            "runtime_ready": True,
            "functional_capabilities_verified": True,
            "functional_evidence_sha256": "b" * 64,
            "functional_evidence_schema_version": "powerpoint-functional-evidence.v1",
            "functional_evidence_suite_id": "mac-arm64-wpp-16.111",
        }
        current = dict(baseline)
        current["functional_evidence_sha256"] = "c" * 64
        adapter._production_host_gate = lambda: current

        with self.assertRaises(powerpoint.AdapterFailure) as context:
            adapter._assert_host_unchanged(baseline)

        self.assertEqual(
            context.exception.code,
            "host_capability_changed_during_operation",
        )
        self.assertEqual(
            context.exception.details["changed_fields"],
            ["functional_evidence_sha256"],
        )

    def test_running_with_unknown_document_fails_closed(self) -> None:
        runner = FakeRunner(inventory="DOC\t/Users/test/client.pptx\ttrue")
        result = self.adapter(runner, running=True).native_snapshot(
            self.source, self.run_root
        )
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "unknown_presentations_open")
        self.assertEqual(len(runner.calls), 1)
        self.assertIn("inventory-v1", runner.calls[0][0])

    def test_exact_cleanup_closes_only_staged_path_and_ignores_user_docs(self) -> None:
        runner = DynamicLifecycleRunner()
        adapter = self.dynamic_adapter(runner)
        session_dir = (
            adapter.home
            / powerpoint.CONTAINER_RELATIVE
            / f"session-{'a' * 32}"
        )
        session_dir.mkdir(parents=True)
        staged = session_dir / "phase0-fixture.pptx"
        staged.write_bytes(self.source.read_bytes())
        user_document = "/Users/test/client.pptx"
        runner.running = True
        runner.open_documents = [user_document, str(staged)]

        result = adapter.cleanup_staged_presentation(staged)

        self.assertEqual(result["status"], "closed", result)
        self.assertEqual(runner.open_documents, [user_document])
        self.assertEqual(len(runner.calls), 1)
        cleanup_script, cleanup_args = runner.calls[0]
        self.assertIn("cleanup-staged-presentation-v1", cleanup_script)
        self.assertEqual(cleanup_args, [str(staged)])
        self.assertNotIn("inventory-v1", cleanup_script)
        self.assertEqual(
            runner.timeouts[0],
            int(powerpoint.CLEANUP_OSASCRIPT_TIMEOUT_SECONDS),
        )

    def test_cleanup_rejects_non_session_path_without_host_call(self) -> None:
        runner = DynamicLifecycleRunner(open_documents=[str(self.source)])
        result = self.dynamic_adapter(runner).cleanup_staged_presentation(
            self.source
        )
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "unsafe_cleanup_path")
        self.assertEqual(runner.calls, [])

    def test_cleanup_verifies_close_with_fresh_template_invocation(self) -> None:
        class CloseRequestedRunner(DynamicLifecycleRunner):
            def run(self, script: str, args: list[str], timeout: int = 120):
                if "GORDEN_FIXED_TEMPLATE:cleanup-staged-presentation-v1" in script:
                    self.calls.append((script, list(args)))
                    self.timeouts.append(timeout)
                    staged_path = args[0]
                    if staged_path in self.open_documents:
                        return {"returncode": 0, "stdout": "CLOSE_REQUESTED\n", "stderr": ""}
                    return {"returncode": 0, "stdout": "NOT_OPEN\n", "stderr": ""}
                if "GORDEN_FIXED_TEMPLATE:verify-staged-presentation-closed-v1" in script:
                    self.calls.append((script, list(args)))
                    self.timeouts.append(timeout)
                    staged_path = args[0]
                    if staged_path in self.open_documents:
                        self.open_documents.remove(staged_path)
                        self.running = bool(self.open_documents)
                    return {"returncode": 0, "stdout": "NOT_OPEN\n", "stderr": ""}
                return super().run(script, args, timeout)

        runner = CloseRequestedRunner()
        adapter = self.dynamic_adapter(runner)
        adapter_home = adapter.home
        session_dir = (
            adapter_home
            / powerpoint.CONTAINER_RELATIVE
            / f"session-{'b' * 32}"
        )
        session_dir.mkdir(parents=True)
        staged = session_dir / "phase0-fixture.pptx"
        staged.write_bytes(self.source.read_bytes())
        runner.running = True
        runner.open_documents = [str(staged)]

        result = adapter.cleanup_staged_presentation(staged)

        self.assertEqual(result["status"], "closed", result)
        cleanup_calls = [
            call for call in runner.calls
            if "cleanup-staged-presentation-v1" in call[0]
        ]
        verify_calls = [
            call for call in runner.calls
            if "verify-staged-presentation-closed-v1" in call[0]
        ]
        self.assertEqual(len(cleanup_calls), 1)
        self.assertEqual(len(verify_calls), 1)

    def test_cleanup_uses_one_hundred_twenty_second_os_release_budget(self) -> None:
        self.assertEqual(powerpoint.CLEANUP_RELEASE_TIMEOUT_SECONDS, 120.0)
        self.assertEqual(powerpoint.CLEANUP_RELEASE_POLL_SECONDS, 2.0)
        self.assertEqual(powerpoint.CLEANUP_OSASCRIPT_TIMEOUT_SECONDS, 105.0)
        self.assertEqual(powerpoint.PHASE0_STAGE_TIMEOUT_SECONDS, 105.0)

    def test_cleanup_can_pass_when_os_release_occurs_at_last_poll(self) -> None:
        class DelayedReleaseRunner(DynamicLifecycleRunner):
            def run(self, script: str, args: list[str], timeout: int = 120):
                if "GORDEN_FIXED_TEMPLATE:cleanup-staged-presentation-v1" in script:
                    self.calls.append((script, list(args)))
                    self.timeouts.append(timeout)
                    return {"returncode": 0, "stdout": "CLOSE_REQUESTED\n", "stderr": ""}
                if "GORDEN_FIXED_TEMPLATE:verify-staged-presentation-closed-v1" in script:
                    self.calls.append((script, list(args)))
                    self.timeouts.append(timeout)
                    self.open_documents.remove(args[0])
                    self.running = bool(self.open_documents)
                    return {"returncode": 0, "stdout": "NOT_OPEN\n", "stderr": ""}
                return super().run(script, args, timeout)

        staged_probe_count = 0

        def delayed_handle_probe(path: Path) -> bool:
            nonlocal staged_probe_count
            if path.name.startswith("~$"):
                return False
            staged_probe_count += 1
            return staged_probe_count < 45

        runner = DelayedReleaseRunner()
        adapter = self.dynamic_adapter(
            runner,
            file_handle_probe=delayed_handle_probe,
            sleep_fn=lambda _: None,
        )
        session_dir = (
            adapter.home
            / powerpoint.CONTAINER_RELATIVE
            / f"session-{'c' * 32}"
        )
        session_dir.mkdir(parents=True)
        staged = session_dir / "phase0-fixture.pptx"
        staged.write_bytes(self.source.read_bytes())
        runner.running = True
        runner.open_documents = [str(staged)]

        result = adapter.cleanup_staged_presentation(staged)

        self.assertEqual(result["status"], "closed", result)
        self.assertEqual(result["close_request_count"], 1)
        self.assertTrue(result["os_release_observed"])
        self.assertEqual(result["release_attempts"], 45)
        self.assertEqual(
            sum(
                "cleanup-staged-presentation-v1" in script
                for script, _ in runner.calls
            ),
            1,
        )
        self.assertEqual(
            sum(
                "verify-staged-presentation-closed-v1" in script
                for script, _ in runner.calls
            ),
            1,
        )

    def test_phase0_default_order_uses_independent_staging_and_never_unlocks(self) -> None:
        fixture = self.phase0_fixture()
        before_hash = sha256(fixture)
        before_stat = fixture.stat()
        runner = DynamicLifecycleRunner()

        result = self.dynamic_adapter(runner).phase0_probe(fixture)

        self.assertEqual(result["status"], "evidence_only")
        self.assertEqual(result["stages_requested"], list(powerpoint.PHASE0_STAGES))
        self.assertFalse(result["unlocks_capability"])
        self.assertFalse(result["functional_capability_unlocked"])
        self.assertFalse(result["production_ready"])
        self.assertEqual(
            [item["stage"] for item in result["stages"]],
            list(powerpoint.PHASE0_STAGES),
        )
        group = next(item for item in result["stages"] if item["stage"] == "group")
        self.assertEqual(group["status"], "not_run")
        observed = [item for item in result["stages"] if item["status"] == "observed"]
        self.assertTrue(all(item["cleanup"]["session_removed"] for item in observed))
        self.assertTrue(all(item["implicit_save_observed"] is False for item in observed))
        self.assertTrue(all(item["content_or_mtime_save_observed"] is False for item in observed))
        self.assertTrue(all("metadata_only_mutation_observed" in item for item in observed))
        self.assertTrue(all("response" not in item for item in observed))
        phase_calls = [
            args
            for script, args in runner.calls
            if "powerpoint-phase0-one-stage-v1" in script
        ]
        self.assertEqual(len(phase_calls), len(powerpoint.PHASE0_STAGES) - 1)
        staged_paths = [Path(args[0]) for args in phase_calls]
        self.assertEqual(len({path.parent for path in staged_paths}), len(staged_paths))
        self.assertTrue(all(not path.parent.exists() for path in staged_paths))
        self.assertEqual(sha256(fixture), before_hash)
        after_stat = fixture.stat()
        self.assertEqual(
            (
                after_stat.st_dev,
                after_stat.st_ino,
                after_stat.st_size,
                after_stat.st_mtime_ns,
                after_stat.st_ctime_ns,
            ),
            (
                before_stat.st_dev,
                before_stat.st_ino,
                before_stat.st_size,
                before_stat.st_mtime_ns,
                before_stat.st_ctime_ns,
            ),
        )
        self.assertEqual(
            result["source_identity_before"],
            result["source_identity_after"],
        )

    def test_phase0_invalid_stage_fails_before_host_or_staging(self) -> None:
        runner = DynamicLifecycleRunner()
        fixture = self.phase0_fixture()

        result = self.dynamic_adapter(runner).phase0_probe(
            fixture,
            stages=["Open"],
        )

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "invalid_phase0_stage")
        self.assertEqual(runner.calls, [])
        self.assertEqual(self.static_calls, [])
        container = self.home / powerpoint.CONTAINER_RELATIVE
        self.assertFalse(container.exists())

    def test_phase0_group_without_fixture_is_not_run_and_sends_no_apple_event(self) -> None:
        runner = DynamicLifecycleRunner()

        result = self.dynamic_adapter(runner).phase0_probe(
            self.phase0_fixture(),
            stages=["group"],
        )

        self.assertEqual(result["status"], "evidence_only")
        self.assertEqual(
            result["stages"],
            [{"stage": "group", "status": "not_run", "reason": "group_fixture_absent"}],
        )
        self.assertEqual(runner.calls, [])
        self.assertEqual(self.static_calls, [])

    def test_phase0_group_uses_separate_fixed_fixture(self) -> None:
        runner = DynamicLifecycleRunner()
        primary = self.phase0_fixture()
        group = self.phase0_fixture(group=True)

        result = self.dynamic_adapter(runner).phase0_probe(
            primary,
            group_fixture_pptx=group,
            stages=["group"],
        )

        self.assertEqual(result["status"], "evidence_only")
        self.assertEqual(result["stages"][0]["status"], "observed")
        phase_call = next(
            args
            for script, args in runner.calls
            if "powerpoint-phase0-one-stage-v1" in script
        )
        self.assertEqual(phase_call[1], "group")
        self.assertEqual(Path(phase_call[0]).name, powerpoint.PHASE0_GROUP_FIXTURE_NAME)
        self.assertEqual(
            result["group_source_identity_before"],
            result["group_source_identity_after"],
        )

    def test_phase0_timeout_keeps_constant_marker_cleans_up_and_stops(self) -> None:
        runner = DynamicLifecycleRunner(fail_template="phase0:path")

        result = self.dynamic_adapter(runner).phase0_probe(
            self.phase0_fixture(),
            stages=["open", "path", "slide"],
        )

        self.assertEqual(result["status"], "blocked")
        self.assertEqual([item["stage"] for item in result["stages"]], ["open", "path"])
        failed = result["stages"][1]
        self.assertEqual(failed["blockers"][0]["code"], "applescript_timeout")
        self.assertEqual(
            failed["marker"],
            {"stage": "path", "start_seen": True, "pass_seen": False},
        )
        self.assertIsInstance(failed["duration_ms"], int)
        self.assertTrue(failed["cleanup"]["session_removed"])
        phase_stages = [
            args[1]
            for script, args in runner.calls
            if "powerpoint-phase0-one-stage-v1" in script
        ]
        self.assertEqual(phase_stages, ["open", "path"])

    def test_snapshot_timeout_runs_exact_cleanup_before_session_removal(self) -> None:
        runner = DynamicLifecycleRunner(fail_template="snapshot")
        result = self.dynamic_adapter(runner).native_snapshot(
            self.source, self.run_root
        )

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "applescript_timeout")
        self.assertEqual(result["staged_cleanup"]["status"], "closed")
        self.assertTrue(result["staged_cleanup"]["session_removed"])
        self.assertTrue(runner.cleanup_saw_existing_file)
        self.assertIsNotNone(runner.timeout_staged_path)
        timed_out_staged = Path(runner.timeout_staged_path)
        self.assertFalse(timed_out_staged.parent.exists())
        template_order = [
            "snapshot" if "snapshot-v1" in script else "cleanup"
            if "cleanup-staged-presentation-v1" in script else "other"
            for script, _ in runner.calls
        ]
        self.assertLess(template_order.index("snapshot"), template_order.index("cleanup"))

    def test_cleanup_failure_is_blocker_and_retains_session(self) -> None:
        runner = DynamicLifecycleRunner(
            fail_template="snapshot",
            cleanup_fails=True,
        )
        result = self.dynamic_adapter(runner).native_snapshot(
            self.source, self.run_root
        )

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(
            [item["code"] for item in result["blockers"]],
            ["applescript_timeout", "staged_cleanup_failed"],
        )
        retained = Path(result["staged_cleanup"]["session_retained_path"])
        self.assertTrue(retained.is_dir())
        self.assertTrue((retained / self.source.name).is_file())

    def test_apply_timeout_runs_exact_cleanup_before_session_removal(self) -> None:
        runner = DynamicLifecycleRunner(fail_template="apply")
        result = self.dynamic_adapter(runner).apply_patch(
            self.source,
            self.patch(),
            self.run_root,
        )

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "applescript_timeout")
        self.assertEqual(result["staged_cleanup"]["status"], "closed")
        self.assertTrue(result["staged_cleanup"]["session_removed"])
        self.assertTrue(runner.cleanup_saw_existing_file)
        self.assertIsNotNone(runner.timeout_staged_path)
        self.assertFalse(Path(runner.timeout_staged_path).parent.exists())
        self.assertFalse(
            (self.run_root / ".gorden-incremental" / "work" / "powerpoint").exists()
        )

    def test_render_timeout_runs_exact_cleanup_before_session_removal(self) -> None:
        runner = DynamicLifecycleRunner(fail_template="render")
        result = self.dynamic_adapter(runner).validate(
            self.source,
            self.run_root,
        )

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "applescript_timeout")
        cleanup = result["blockers"][0]["details"]["staged_cleanup"]
        self.assertEqual(cleanup["status"], "closed")
        self.assertTrue(cleanup["session_removed"])
        self.assertTrue(runner.cleanup_saw_existing_file)
        self.assertIsNotNone(runner.timeout_staged_path)
        self.assertFalse(Path(runner.timeout_staged_path).parent.exists())
        self.assertFalse(
            (self.run_root / ".gorden-incremental" / "native" / "powerpoint").exists()
        )

    def test_unsaved_document_blocks_even_with_allow_running(self) -> None:
        runner = FakeRunner(inventory="DOC\t\tfalse")
        result = self.adapter(runner, running=True).native_snapshot(
            self.source, self.run_root, allow_running=True
        )
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "unsaved_presentations_open")

    def test_apply_patch_uses_container_copy_and_never_changes_source(self) -> None:
        runner = FakeRunner()
        adapter = self.adapter(runner)
        before_hash = sha256(self.source)
        before_mtime = self.source.stat().st_mtime_ns
        result = adapter.apply_patch(self.source, self.patch(), self.run_root)
        self.assertEqual(result["status"], "applied")
        self.assert_test_runtime_binding(result)
        self.assert_test_runtime_binding(result["snapshot"])
        self.assertEqual(sha256(self.source), before_hash)
        self.assertEqual(self.source.stat().st_mtime_ns, before_mtime)
        output = Path(result["output_path"])
        self.assertTrue(output.is_file())
        self.assertNotEqual(output, self.source)
        self.assertIn(".gorden-incremental/work/powerpoint", str(output))
        self.assertEqual(result["input_sha256"], before_hash)
        self.assertEqual(result["output_sha256"], sha256(output))
        self.assertEqual(result["candidate_sha256"], sha256(output))
        self.assertEqual(result["operation_count"], 1)
        self.assertEqual(result["host_version"], "16.111.3")
        self.assertRegex(result["capability_fingerprint"], r"^[0-9a-f]{64}$")
        self.assertFalse(
            (self.run_root / ".gorden-incremental/candidates").exists(),
            "adapter must leave candidate publication to the controller",
        )
        apply_calls = [call for call in runner.calls if "apply-existing-shape-op" in call[0]]
        self.assertEqual(len(apply_calls), 1)
        staged = Path(apply_calls[0][1][0])
        self.assertIn(
            str(self.home / powerpoint.CONTAINER_RELATIVE),
            str(staged),
        )
        self.assertFalse(staged.exists(), "private staging copy must be removed")

    def test_work_outputs_are_non_overwriting(self) -> None:
        first = self.adapter(FakeRunner()).apply_patch(
            self.source, self.patch(), self.run_root
        )
        second = self.adapter(FakeRunner()).apply_patch(
            self.source, self.patch(), self.run_root
        )
        self.assertEqual(first["status"], "applied")
        self.assertEqual(second["status"], "applied")
        self.assertNotEqual(first["output_path"], second["output_path"])
        self.assertTrue(Path(first["output_path"]).exists())
        self.assertTrue(Path(second["output_path"]).exists())

    def test_work_output_symlink_escape_is_rejected_before_write(self) -> None:
        escape = self.root / "escape"
        escape.mkdir()
        work = self.run_root / ".gorden-incremental" / "work"
        work.mkdir(parents=True)
        (work / "powerpoint").symlink_to(escape, target_is_directory=True)
        result = self.adapter(FakeRunner()).apply_patch(
            self.source, self.patch(), self.run_root
        )
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "unsafe_work_directory")
        self.assertEqual(list(escape.iterdir()), [])

    def test_shared_contract_names_are_mapped_to_fixed_host_ops(self) -> None:
        runner = FakeRunner()
        result = self.adapter(runner).apply_patch(
            self.source,
            self.patch("set_position", {"x_pt": 42, "y_pt": 84}),
            self.run_root,
        )
        self.assertEqual(result["status"], "applied")
        call = next(call for call in runner.calls if "apply-existing-shape-op" in call[0])
        self.assertEqual(call[1][3], "set_geometry")
        self.assertEqual(call[1][4:6], ["42.0", "84.0"])

    def test_shared_fill_color_contract_is_typed(self) -> None:
        runner = FakeRunner()
        result = self.adapter(runner).apply_patch(
            self.source,
            self.patch("set_fill_color", {"fill": "#12A0FF"}),
            self.run_root,
        )
        self.assertEqual(result["status"], "applied")
        call = next(call for call in runner.calls if "apply-existing-shape-op" in call[0])
        self.assertEqual(call[1][3:], ["set_fill_color", "fill", "18", "160", "255"])

    def test_typed_delete_allows_only_matching_safe_shape_kinds(self) -> None:
        for shape_type, target_kind in (
            (17, "text_box"),
            (1, "basic_shape"),
            (11, "picture"),
            (13, "picture"),
        ):
            with self.subTest(shape_type=shape_type, target_kind=target_kind):
                runner = FakeRunner(shape_type=shape_type)
                result = self.adapter(runner).apply_patch(
                    self.source,
                    self.patch(
                        "delete",
                        {"target_kind": target_kind},
                        shape_type=shape_type,
                    ),
                    self.run_root,
                )
                self.assertEqual(result["status"], "applied")
                call = next(
                    call
                    for call in runner.calls
                    if "apply-existing-shape-op" in call[0]
                )
                self.assertEqual(call[1][3], "delete_shape")

    def test_typed_delete_rejects_missing_mismatch_and_complex_shapes(self) -> None:
        missing_runner = FakeRunner()
        missing = self.adapter(missing_runner).apply_patch(
            self.source,
            self.patch("delete", {}),
            self.run_root,
        )
        self.assertEqual(missing["status"], "blocked")
        self.assertEqual(
            missing["blockers"][0]["code"],
            "invalid_delete_target_kind",
        )
        self.assertEqual(missing_runner.calls, [])

        mismatch_runner = FakeRunner(shape_type=17)
        mismatch = self.adapter(mismatch_runner).apply_patch(
            self.source,
            self.patch("delete", {"target_kind": "picture"}, shape_type=17),
            self.run_root,
        )
        self.assertEqual(mismatch["status"], "blocked")
        self.assertEqual(
            mismatch["blockers"][0]["code"],
            "delete_target_kind_mismatch",
        )
        self.assertFalse(
            any("apply-existing-shape-op" in call[0] for call in mismatch_runner.calls)
        )

        for shape_type in (3, 6, 16, 19, 24):
            with self.subTest(denied_shape_type=shape_type):
                supported_media = shape_type == 16
                runner = FakeRunner(
                    shape_type=shape_type,
                    supported_media=supported_media,
                )
                denied = self.adapter(runner).apply_patch(
                    self.source,
                    self.patch(
                        "delete",
                        {"target_kind": "basic_shape"},
                        shape_type=shape_type,
                        supported_media=supported_media,
                    ),
                    self.run_root,
                )
                self.assertEqual(denied["status"], "blocked")
                self.assertEqual(
                    denied["blockers"][0]["code"],
                    "delete_shape_type_denied",
                )
                self.assertFalse(
                    any("apply-existing-shape-op" in call[0] for call in runner.calls)
                )

    def test_complex_operations_report_requires_vba_without_host_call(self) -> None:
        runner = FakeRunner()
        shape = self.parsed_shape()
        patch = self.patch()
        patch["operations"] = [{
            "op": "group",
            "page": 1,
            "targets": [
                {"name": "Gorden_A", "fingerprint": shape["fingerprint"]},
                {"name": "Gorden_B", "fingerprint": shape["fingerprint"]},
            ],
            "name": "Gorden_Group",
            "expected_before_hash": shape["fingerprint"],
        }]
        result = self.adapter(runner).apply_patch(self.source, patch, self.run_root)
        self.assertEqual(result["status"], "requires_vba")
        self.assertFalse(result["ppam_installed"])
        self.assertEqual(result["requires_vba"][0]["op"], "group")
        self.assertEqual(runner.calls, [])

    def test_unknown_operation_and_code_fields_are_rejected(self) -> None:
        runner = FakeRunner()
        malicious = self.patch()
        malicious["operations"][0]["op"] = "run_script"
        malicious["operations"][0]["javascript"] = "do evil()"
        result = self.adapter(runner).apply_patch(
            self.source, malicious, self.run_root
        )
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "operation_not_allowlisted")
        self.assertEqual(runner.calls, [])

    def test_hash_binding_and_shape_binding_fail_closed(self) -> None:
        wrong_input = self.patch()
        wrong_input["input_pptx"]["sha256"] = "0" * 64
        result = self.adapter(FakeRunner()).apply_patch(
            self.source, wrong_input, self.run_root
        )
        self.assertEqual(result["blockers"][0]["code"], "input_hash_mismatch")

        wrong_shape = self.patch()
        wrong_shape["operations"][0]["expected_before_hash"] = "0" * 64
        result = self.adapter(FakeRunner()).apply_patch(
            self.source, wrong_shape, self.run_root
        )
        self.assertEqual(result["blockers"][0]["code"], "expected_before_hash_mismatch")

    def test_patch_write_host_must_be_powerpoint(self) -> None:
        patch = self.patch()
        patch["write_host"] = "wps"
        result = self.adapter(FakeRunner()).apply_patch(
            self.source, patch, self.run_root
        )
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "invalid_write_host")

    def test_snapshot_uses_unified_emu_contract_and_explicit_support(self) -> None:
        from scripts.gorden_incremental.native_compare import validate_native_snapshot

        result = self.adapter(FakeRunner()).native_snapshot(
            self.source, self.run_root
        )
        self.assertEqual(result["schema_version"], "native_snapshot.v1")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["host"], "powerpoint")
        self.assert_test_runtime_binding(result)
        self.assertEqual(result["host_version"], "16.111.3")
        self.assertRegex(result["capability_fingerprint"], r"^[0-9a-f]{64}$")
        slide = result["slides"][0]
        self.assertEqual(slide["page"], 1)
        self.assertEqual(slide["width_emu"], 960 * powerpoint.POINT_TO_EMU)
        self.assertEqual(slide["height_emu"], 540 * powerpoint.POINT_TO_EMU)
        shape = slide["shapes"][0]
        self.assertEqual(shape["shape_type"], 17)
        self.assertEqual(shape["geometry"]["x_emu"], 10 * powerpoint.POINT_TO_EMU)
        self.assertEqual(shape["geometry"]["width_emu"], 300 * powerpoint.POINT_TO_EMU)
        self.assertEqual(shape["fill"]["color_rgb"], [255, 255, 255])
        self.assertEqual(shape["line"]["transparency_percent"], 0)
        self.assertIsInstance(shape["text"]["runs"], list)
        self.assertEqual(shape["host_extensions"]["raw_media"]["file_name"], "unsupported")
        self.assertEqual(shape["media"]["file_name"], "not_applicable")
        self.assertIn(
            "slides[0].shapes[0].host_extensions.raw_media.file_name",
            result["unsupported_fields"],
        )
        validated = validate_native_snapshot(
            result,
            host="powerpoint",
            expected_sha256=sha256(self.source),
            expected_pages=[1],
        )
        self.assertIs(validated, result)

    def test_snapshot_text_fields_do_not_coerce_numeric_strings(self) -> None:
        result = powerpoint._parse_snapshot_output(
            snapshot_text(
                shape_name="2026",
                text_content="3.14",
                run_text="3.14",
            ),
            pptx_path=self.source,
            pptx_sha256=sha256(self.source),
            host_version="16.111.3",
            capability_fingerprint=TEST_CAPABILITY,
        )
        shape = result["slides"][0]["shapes"][0]
        self.assertEqual(shape["name"], "2026")
        self.assertIsInstance(shape["name"], str)
        self.assertEqual(shape["text"]["content"], "3.14")
        self.assertIsInstance(shape["text"]["content"], str)
        self.assertEqual(shape["text"]["runs"][0]["text"], "3.14")
        self.assertIsInstance(shape["text"]["runs"][0]["text"], str)

    def test_snapshot_fixed_template_has_safe_uniform_run_fallback(self) -> None:
        script = powerpoint.SNAPSHOT_SCRIPT
        self.assertIn("set uniformFontColorValue to my rgbValue(font color of f)", script)
        fallback = 'else if (textValue as text) is not "" then'
        self.assertIn(fallback, script)
        fallback_block = script[script.index(fallback):]
        for value_name in (
            "fontNameValue",
            "fontSizeValue",
            "fontBoldValue",
            "fontItalicValue",
            "uniformFontColorValue",
        ):
            self.assertIn(f"my safeValue({value_name})", fallback_block)

        for content in ("Child A", "Child B"):
            parsed = powerpoint._parse_snapshot_output(
                snapshot_text(text_content=content, run_text=content),
                pptx_path=self.source,
                pptx_sha256=sha256(self.source),
                host_version="16.111.3",
                capability_fingerprint=TEST_CAPABILITY,
            )
            self.assertEqual(parsed["status"], "passed")
            self.assertEqual(
                "".join(
                    run["text"]
                    for run in parsed["slides"][0]["shapes"][0]["text"]["runs"]
                ),
                content,
            )

    def test_group_snapshot_merge_sets_stable_parent_and_direct_child_count(self) -> None:
        primary = powerpoint._parse_snapshot_output(
            snapshot_text(
                shape_type=6,
                shape_name="Gorden_Group",
                group_children_count="1",
            ),
            pptx_path=self.source,
            pptx_sha256=sha256(self.source),
            host_version="16.111.3",
            capability_fingerprint=TEST_CAPABILITY,
        )
        flattened = powerpoint._parse_snapshot_output(
            snapshot_text(shape_type=1, shape_name="Gorden_GroupChild_A"),
            pptx_path=self.source,
            pptx_sha256=sha256(self.source),
            host_version="16.111.3",
            capability_fingerprint=TEST_CAPABILITY,
        )

        merged = powerpoint._merge_group_children_snapshot(
            primary,
            flattened,
            [
                {
                    "page": 1,
                    "parent": "Gorden_Group",
                    "children": ["Gorden_GroupChild_A"],
                }
            ],
        )

        self.assertEqual(merged["status"], "passed", merged)
        shapes = merged["slides"][0]["shapes"]
        self.assertEqual([shape["name"] for shape in shapes], ["Gorden_Group", "Gorden_GroupChild_A"])
        self.assertEqual(shapes[0]["group"]["children_count"], 1)
        self.assertEqual(
            shapes[1]["group"],
            {
                "is_child": True,
                "parent": "Gorden_Group",
                "children_count": "not_applicable",
            },
        )
        self.assertEqual(shapes[1]["z_order"], 1)

    def test_group_snapshot_merge_rejects_missing_or_ambiguous_children(self) -> None:
        primary = powerpoint._parse_snapshot_output(
            snapshot_text(
                shape_type=6,
                shape_name="Gorden_Group",
                group_children_count="1",
            ),
            pptx_path=self.source,
            pptx_sha256=sha256(self.source),
            host_version="16.111.3",
            capability_fingerprint=TEST_CAPABILITY,
        )
        flattened = powerpoint._parse_snapshot_output(
            snapshot_text(shape_type=1, shape_name="Gorden_Different"),
            pptx_path=self.source,
            pptx_sha256=sha256(self.source),
            host_version="16.111.3",
            capability_fingerprint=TEST_CAPABILITY,
        )
        with self.assertRaises(powerpoint.AdapterFailure) as context:
            powerpoint._merge_group_children_snapshot(
                primary,
                flattened,
                [{"page": 1, "parent": "Gorden_Group", "children": ["Gorden_Missing"]}],
            )
        self.assertEqual(context.exception.code, "group_child_resolution_failed")

    def test_unsupported_critical_snapshot_never_passes(self) -> None:
        result = self.adapter(FakeRunner(unsupported_geometry=True)).native_snapshot(
            self.source, self.run_root
        )
        self.assertEqual(result["status"], "unsupported")
        self.assertIn("geometry.x_emu", " ".join(result["unsupported_critical"]))

        fill_result = self.adapter(FakeRunner(unsupported_fill=True)).native_snapshot(
            self.source, self.run_root
        )
        self.assertEqual(fill_result["status"], "unsupported")
        self.assertIn("fill.color_rgb", " ".join(fill_result["unsupported_critical"]))

        picture_result = self.adapter(FakeRunner(shape_type=13)).native_snapshot(
            self.source, self.run_root
        )
        self.assertEqual(picture_result["status"], "passed")
        picture_shape = picture_result["slides"][0]["shapes"][0]
        self.assertEqual(
            picture_shape["media"],
            {
                "type": "not_applicable",
                "file_name": "not_applicable",
                "linked": "not_applicable",
                "embedded": "not_applicable",
            },
        )
        self.assertEqual(
            picture_shape["picture"]["crop_fraction"],
            {"left": 0, "top": 0, "right": 0, "bottom": 0},
        )

        unsupported_picture = self.adapter(
            FakeRunner(shape_type=13, unsupported_crop=True)
        ).native_snapshot(self.source, self.run_root)
        self.assertEqual(unsupported_picture["status"], "unsupported")
        self.assertIn(
            "picture.crop_fraction.left",
            " ".join(unsupported_picture["unsupported_critical"]),
        )

        media_result = self.adapter(FakeRunner(shape_type=16)).native_snapshot(
            self.source, self.run_root
        )
        self.assertEqual(media_result["status"], "unsupported")
        self.assertIn("media.file_name", " ".join(media_result["unsupported_critical"]))

    def test_picture_crop_uses_one_scaled_duplicate_coordinate_system(self) -> None:
        script = powerpoint.SNAPSHOT_SCRIPT
        duplicate_at = script.index("set duplicatePicture to duplicate shp")
        height_at = script.index("scale height duplicatePicture", duplicate_at)
        original_height_at = script.index("set originalHeightValue", height_at)
        top_at = script.index("set cropTopPoints", original_height_at)
        width_at = script.index("scale width duplicatePicture", top_at)
        original_width_at = script.index("set originalWidthValue", width_at)
        left_at = script.index("set cropLeftPoints", original_width_at)
        delete_at = script.index("delete duplicatePicture", left_at)
        ordered_offsets = [
            duplicate_at,
            height_at,
            original_height_at,
            top_at,
            width_at,
            original_width_at,
            left_at,
            delete_at,
        ]
        self.assertEqual(ordered_offsets, sorted(ordered_offsets))
        self.assertEqual(len(ordered_offsets), len(set(ordered_offsets)))
        crop_block = script[duplicate_at:delete_at]
        self.assertNotIn("picture format of shp", crop_block)
        self.assertGreaterEqual(crop_block.count("picture format of duplicatePicture"), 2)
        self.assertIn(
            "set fullOriginalWidthValue to originalWidthValue + cropLeftPoints + cropRightPoints",
            crop_block,
        )
        self.assertIn(
            "set fullOriginalHeightValue to originalHeightValue + cropTopPoints + cropBottomPoints",
            crop_block,
        )

        visible_width, left_points, right_points = 600.0, 80.0, 120.0
        visible_height, top_points, bottom_points = 450.0, 120.0, 30.0
        native_fraction = {
            "left": left_points / (visible_width + left_points + right_points),
            "top": top_points / (visible_height + top_points + bottom_points),
            "right": right_points / (visible_width + left_points + right_points),
            "bottom": bottom_points / (visible_height + top_points + bottom_points),
        }
        expected_fraction = {"left": 0.1, "top": 0.2, "right": 0.15, "bottom": 0.05}
        for edge, expected in expected_fraction.items():
            self.assertLessEqual(abs(native_fraction[edge] - expected), 0.005)

        parsed = powerpoint._parse_snapshot_output(
            snapshot_text(
                shape_type=13,
                shape_name="Gorden_Phase0_Picture",
                crop_values=(0.1, 0.2, 0.15, 0.05),
            ),
            pptx_path=self.source,
            pptx_sha256=sha256(self.source),
            host_version="16.111.3",
            capability_fingerprint=TEST_CAPABILITY,
        )
        self.assertEqual(parsed["status"], "passed")
        self.assertEqual(
            parsed["slides"][0]["shapes"][0]["picture"]["crop_fraction"],
            {"left": 0.1, "top": 0.2, "right": 0.15, "bottom": 0.05},
        )

    def test_validate_requires_b9_bound_to_same_hash(self) -> None:
        runner = FakeRunner()
        adapter = self.adapter(runner)
        no_b9 = adapter.validate(self.source, self.run_root)
        self.assertEqual(no_b9["status"], "blocked")
        self.assertEqual(no_b9["blockers"][0]["code"], "b9_evidence_required")
        self.assert_test_runtime_binding(no_b9)
        self.assert_test_runtime_binding(no_b9["snapshot"])
        self.assertTrue(Path(no_b9["preview_path"]).is_file())
        evidence_preview = Path(no_b9["preview_path"])
        render_call = next(
            call for call in runner.calls if "render-pdf-v1" in call[0]
        )
        container_output = Path(render_call[1][1])
        self.assertTrue(
            str(container_output).startswith(
                str(self.home.resolve() / powerpoint.CONTAINER_RELATIVE)
            )
        )
        self.assertFalse(str(container_output).startswith(str(self.run_root)))
        self.assertFalse(container_output.exists(), "container preview must be cleaned")
        self.assertIn(
            ".gorden-incremental/native/powerpoint",
            str(evidence_preview),
        )

        passed = adapter.validate(
            self.source,
            self.run_root,
            b9_evidence={
                "status": "passed",
                "host": "powerpoint",
                "candidate_sha256": sha256(self.source),
                "preview_path": str(evidence_preview),
                "preview_sha256": sha256(evidence_preview),
            },
        )
        self.assertEqual(passed["status"], "passed")
        self.assert_test_runtime_binding(passed)
        self.assert_test_runtime_binding(passed["snapshot"])
        self.assertEqual(passed["pptx_sha256"], sha256(self.source))
        self.assertTrue(Path(passed["preview_path"]).is_file())
        self.assertEqual(Path(passed["preview_path"]), evidence_preview)
        self.assertEqual(passed["preview_sha256"], sha256(Path(passed["preview_path"])))
        self.assertEqual(passed["host_version"], "16.111.3")
        self.assertRegex(passed["capability_fingerprint"], r"^[0-9a-f]{64}$")

        wrong_host = adapter.validate(
            self.source,
            self.run_root,
            b9_evidence={
                "status": "passed",
                "host": "wps",
                "pptx_sha256": sha256(self.source),
                "preview_path": str(evidence_preview),
                "preview_sha256": sha256(evidence_preview),
            },
        )
        self.assertEqual(wrong_host["status"], "blocked")
        self.assertEqual(wrong_host["blockers"][0]["code"], "b9_evidence_host_mismatch")

        mismatch = adapter.validate(
            self.source,
            self.run_root,
            b9_evidence={
                "status": "passed",
                "host": "powerpoint",
                "pptx_sha256": "0" * 64,
                "preview_path": str(evidence_preview),
                "preview_sha256": sha256(evidence_preview),
            },
        )
        self.assertEqual(mismatch["status"], "blocked")
        self.assertEqual(mismatch["blockers"][0]["code"], "b9_evidence_mismatch")

        arbitrary_preview = self.run_root / "arbitrary-preview.pdf"
        arbitrary_preview.write_bytes(b"%PDF-1.7\nnot managed\n")
        arbitrary = adapter.validate(
            self.source,
            self.run_root,
            b9_evidence={
                "status": "passed",
                "host": "powerpoint",
                "candidate_sha256": sha256(self.source),
                "preview_path": str(arbitrary_preview),
                "preview_sha256": sha256(arbitrary_preview),
            },
        )
        self.assertEqual(arbitrary["status"], "blocked")
        self.assertEqual(arbitrary["blockers"][0]["code"], "unsafe_b9_preview")

    def test_preview_publication_rejects_native_directory_symlink(self) -> None:
        escape = self.root / "preview-escape"
        escape.mkdir()
        native = self.run_root / ".gorden-incremental" / "native"
        native.mkdir(parents=True)
        (native / "powerpoint").symlink_to(escape, target_is_directory=True)
        before_hash = sha256(self.source)
        before_mtime = self.source.stat().st_mtime_ns

        result = self.adapter(FakeRunner()).validate(self.source, self.run_root)

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blockers"][0]["code"], "unsafe_native_directory")
        self.assertEqual(list(escape.iterdir()), [])
        self.assertEqual(sha256(self.source), before_hash)
        self.assertEqual(self.source.stat().st_mtime_ns, before_mtime)

    def test_preview_minus_9074_blocks_without_publication(self) -> None:
        runner = FakeRunner(
            render_error="execution error: Microsoft PowerPoint denied access (-9074)"
        )
        before_hash = sha256(self.source)
        before_mtime = self.source.stat().st_mtime_ns

        result = self.adapter(runner).validate(self.source, self.run_root)

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(
            result["blockers"][0]["code"],
            "powerpoint_file_authorization_denied",
        )
        self.assertFalse(
            (self.run_root / ".gorden-incremental" / "native" / "powerpoint").exists()
        )
        self.assertEqual(sha256(self.source), before_hash)
        self.assertEqual(self.source.stat().st_mtime_ns, before_mtime)
        render_call = next(
            call for call in runner.calls if "render-pdf-v1" in call[0]
        )
        self.assertFalse(Path(render_call[1][1]).exists(), "failed container session must be cleaned")

    def test_active_operation_fails_closed_on_codesign_or_fingerprint_gate(self) -> None:
        def bad_codesign(argv, timeout=10):
            result = self.static_command(argv, timeout)
            if "--verify" in argv:
                return 1, "", "invalid signature"
            return result

        runner = FakeRunner()
        rejected = self.adapter(runner, static_command=bad_codesign).native_snapshot(
            self.source, self.run_root
        )
        self.assertEqual(rejected["status"], "blocked")
        self.assertEqual(rejected["blockers"][0]["code"], "host_identity_untrusted")
        self.assertEqual(runner.calls, [])

        actual = self.adapter(FakeRunner()).doctor()["capability_fingerprint"]
        mismatch = self.adapter(
            FakeRunner(),
            approved_capability_fingerprint=("0" * 64 if actual != "0" * 64 else "1" * 64),
        ).native_snapshot(self.source, self.run_root)
        self.assertEqual(mismatch["status"], "blocked")
        self.assertEqual(mismatch["blockers"][0]["code"], "host_identity_untrusted")

    def test_runner_timeout_and_combined_output_limit_fail_closed(self) -> None:
        with self.assertRaises(powerpoint.AdapterFailure) as timeout_context:
            powerpoint._invoke_runner(
                lambda script, args, timeout=120: {
                    "returncode": -9,
                    "stdout": b"",
                    "stderr": b"",
                    "timed_out": True,
                },
                powerpoint.INVENTORY_SCRIPT,
                [],
            )
        self.assertEqual(timeout_context.exception.code, "applescript_timeout")

        with self.assertRaises(powerpoint.AdapterFailure) as output_context:
            powerpoint._invoke_runner(
                lambda script, args, timeout=120: {
                    "returncode": 0,
                    "stdout": b"x" * (powerpoint.MAX_OSASCRIPT_OUTPUT_BYTES + 1),
                    "stderr": b"",
                },
                powerpoint.INVENTORY_SCRIPT,
                [],
            )
        self.assertEqual(output_context.exception.code, "applescript_output_limit")

    def test_fixed_templates_have_no_shell_network_or_quit(self) -> None:
        combined = "\n".join(
            [
                powerpoint.INVENTORY_SCRIPT,
                powerpoint.SNAPSHOT_SCRIPT,
                powerpoint.GROUP_FLATTEN_FOR_SNAPSHOT_SCRIPT,
                powerpoint.APPLY_OPERATION_SCRIPT,
                powerpoint.RENDER_PDF_SCRIPT,
                powerpoint.CLEANUP_STAGED_PRESENTATION_SCRIPT,
                powerpoint.VERIFY_STAGED_PRESENTATION_CLOSED_SCRIPT,
                powerpoint.PHASE0_PROBE_SCRIPT,
            ]
        ).lower()
        self.assertNotIn("do shell script", combined)
        self.assertNotIn("curl", combined)
        self.assertNotIn("http://", combined)
        self.assertNotIn("https://", combined)
        self.assertNotIn("quit application", combined)
        self.assertNotIn("run vb macro", combined)

        cleanup = powerpoint.CLEANUP_STAGED_PRESENTATION_SCRIPT.lower()
        self.assertNotIn("do shell script", cleanup)
        self.assertNotIn("http://", cleanup)
        self.assertNotIn("https://", cleanup)
        self.assertNotIn("quit", cleanup)
        self.assertNotRegex(cleanup, r"(?m)^\s*save\b")
        self.assertNotIn("active presentation", cleanup)
        self.assertNotIn("activepresentation", cleanup)
        self.assertIn("full name of presentation presentationindex", cleanup)
        self.assertIn("set targetpresentation to presentation targetpresentationindex", cleanup)
        self.assertIn("close targetpresentation saving no", cleanup)
        self.assertIn('return "close_requested"', cleanup)
        self.assertNotIn("repeat with attemptindex", cleanup)

        inventory = powerpoint.INVENTORY_SCRIPT.lower()
        self.assertNotIn("repeat with p in presentations", inventory)
        self.assertIn("presentation presentationindex", inventory)

        phase0 = powerpoint.PHASE0_PROBE_SCRIPT.lower()
        self.assertNotIn("active presentation", phase0)
        self.assertNotIn("activepresentation", phase0)
        self.assertNotIn("quit", phase0)
        self.assertNotIn("do shell script", phase0)
        self.assertNotRegex(phase0, r"(?m)^\s*save\b")
        self.assertIn("close targetpresentation saving no", phase0)
        self.assertIn('set resulttext to "close_requested"', phase0)
        self.assertIn("powerpoint-phase0-one-stage-v1", phase0)

    def test_vba_source_has_complete_fixed_entrypoints_and_group_guards(self) -> None:
        source = (
            MODULE_PATH.parent.parent.parent.parent
            / "assets"
            / "powerpoint"
            / "GordenIncrementalSafeAdapter.bas"
        ).read_text(encoding="utf-8")
        lowered = source.lower()
        for entrypoint in (
            "gordenaddtextbox",
            "gordenaddshape",
            "gordenaddpicture",
            "gordengroupshapes",
            "gordenungroup",
        ):
            self.assertIn(f"public function {entrypoint}", lowered)
        self.assertIn("duplicate_group_member_name", lowered)
        self.assertIn("ungroup_target_not_group", lowered)
        self.assertIn("exactnamedshape", lowered)
        self.assertIn("guardprivatesessionpresentationpath expectedfullname", lowered)
        self.assertIn('left$(expectedfullname, 7), "/users/"', lowered)
        self.assertIn("slashposition <> 33", lowered)
        self.assertIn("not islowerhex32(sessionidentifier)", lowered)
        self.assertIn('right$(filenamevalue, 5), ".pptx"', lowered)
        self.assertIn("unsafe_private_asset_path", lowered)
        self.assertIn('case ".png", ".jpg", ".jpeg"', lowered)
        self.assertNotIn(
            'if instr(1, expectedfullname, session_marker, vbbinarycompare) = 0 then',
            lowered,
        )
        self.assertNotRegex(lowered, r"(?m)^\s*(public |private )?sub auto_open\b")
        self.assertNotRegex(lowered, r"(?m)^\s*(public |private )?sub auto_close\b")
        self.assertNotIn("shell(", lowered)
        self.assertNotIn("http://", lowered)
        self.assertNotIn("https://", lowered)


if __name__ == "__main__":
    unittest.main()
