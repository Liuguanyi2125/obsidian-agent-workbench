from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from gorden_incremental.io_utils import (  # noqa: E402
    CoreError,
    atomic_write_bytes,
    ensure_managed_child_dir,
    json_bytes,
)
from gorden_incremental.ledger import (  # noqa: E402
    GATES,
    commit_explicit_acceptance_ledgers,
    normalize_legacy_ledger,
    prepare_explicit_acceptance_ledgers,
)
from gorden_incremental.next_action import MAX_NEXT_ACTION_BYTES, build_next_action, compact_next_action  # noqa: E402
from gorden_incremental.patches import validate_patch  # noqa: E402
from gorden_incremental.security import (  # noqa: E402
    MAX_XML_MEMBER_BYTES,
    PPTXSecurityError,
    preflight_pptx,
    sha256_file,
)
from gorden_incremental.state import (  # noqa: E402
    candidate_version_record,
    capture_immutable_version,
    create_state,
    finalize_dual_host_validation,
    inspect_and_update,
    load_state,
    record_validation_blockers,
    save_state,
    validate_state,
)


CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
</Types>"""
ROOT_RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>"""
PRESENTATION = """<?xml version="1.0" encoding="UTF-8"?>
<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
 <p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst>
</p:presentation>"""
def make_pptx(
    path: Path,
    *,
    extras: dict[str, bytes | str] | None = None,
    rels: str = ROOT_RELS,
    slide_count: int = 1,
) -> None:
    slide_ids = "".join(
        f'<p:sldId id="{255 + index}" r:id="rId{index}"/>'
        for index in range(1, slide_count + 1)
    )
    presentation = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<p:sldIdLst>{slide_ids}</p:sldIdLst></p:presentation>'
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("ppt/presentation.xml", presentation)
        for index in range(1, slide_count + 1):
            archive.writestr(
                f"ppt/slides/slide{index}.xml",
                '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree/></p:cSld></p:sld>',
            )
        for name, value in (extras or {}).items():
            archive.writestr(name, value)


def all_pass_ledger(page: int = 8, *, key: str = "b_stages") -> dict:
    return {
        "page_number": page,
        key: {gate: "passed" for gate in GATES},
        "allowed_for_final_merge": True,
    }


class PPTXSecurityTests(unittest.TestCase):
    def test_safe_pptx_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "safe.pptx"
            make_pptx(path)
            result = preflight_pptx(path)
            self.assertEqual(result["status"], "passed")
            self.assertEqual(result["sha256"], sha256_file(path))

    def test_rejects_non_pptx_and_macro(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            wrong = Path(directory) / "macro.pptm"
            make_pptx(wrong)
            with self.assertRaises(PPTXSecurityError) as context:
                preflight_pptx(wrong)
            self.assertEqual(context.exception.code, "pptx_extension_required")
            macro = Path(directory) / "macro.pptx"
            make_pptx(macro, extras={"ppt/vbaProject.bin": b"not executable"})
            with self.assertRaises(PPTXSecurityError) as context:
                preflight_pptx(macro)
            self.assertEqual(context.exception.code, "unsafe_pptx")
            self.assertIn("macro_payload", {item["code"] for item in context.exception.details})

    def test_rejects_symlinked_pptx_input(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            real = Path(directory) / "real.pptx"
            link = Path(directory) / "link.pptx"
            make_pptx(real)
            link.symlink_to(real)
            with self.assertRaises(PPTXSecurityError) as context:
                preflight_pptx(link)
            self.assertEqual(context.exception.code, "invalid_pptx_file")

    def test_rejects_external_relationship_activex_and_ole(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            external = Path(directory) / "external.pptx"
            rels = ROOT_RELS.replace("</Relationships>", '<Relationship Id="rId2" Type="x" Target="https://example.com" TargetMode="External"/></Relationships>')
            make_pptx(external, rels=rels)
            with self.assertRaises(PPTXSecurityError) as context:
                preflight_pptx(external)
            self.assertIn("external_relationship", {item["code"] for item in context.exception.details})
            unsafe = Path(directory) / "unsafe.pptx"
            make_pptx(unsafe, extras={"ppt/activeX/activeX1.xml": "<x/>", "ppt/embeddings/oleObject1.bin": b"x"})
            with self.assertRaises(PPTXSecurityError) as context:
                preflight_pptx(unsafe)
            codes = {item["code"] for item in context.exception.details}
            self.assertIn("activex", codes)
            self.assertIn("ole_or_external_embedding", codes)

    def test_rejects_active_or_externally_referencing_svg_media(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            unsafe = Path(directory) / "unsafe-svg.pptx"
            make_pptx(
                unsafe,
                extras={
                    "ppt/media/image1.svg": (
                        '<svg xmlns="http://www.w3.org/2000/svg">'
                        '<script>fetch("https://example.invalid")</script>'
                        '<image href="https://example.invalid/a.png"/>'
                        "</svg>"
                    )
                },
            )
            with self.assertRaises(PPTXSecurityError) as context:
                preflight_pptx(unsafe)
            codes = {item["code"] for item in context.exception.details}
            self.assertTrue({"active_svg_content", "external_svg_reference"} & codes)

    def test_rejects_external_vml_reference(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            unsafe = Path(directory) / "unsafe-vml.pptx"
            make_pptx(
                unsafe,
                extras={
                    "ppt/drawings/vmlDrawing1.vml": (
                        '<xml xmlns:v="urn:schemas-microsoft-com:vml">'
                        '<v:imagedata src="https://evil.example/track.png"/>'
                        "</xml>"
                    )
                },
            )
            with self.assertRaises(PPTXSecurityError) as context:
                preflight_pptx(unsafe)
            self.assertIn("external_vml_reference", {item["code"] for item in context.exception.details})

    def test_rejects_external_relationship_with_whitespace_and_mixed_case(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            external = Path(directory) / "external-spaced.pptx"
            rels = ROOT_RELS.replace(
                "</Relationships>",
                '<Relationship Id="rId2" Type="x" Target="https://example.com" '
                'TargetMode="  eX\nTeR\tNaL  "/></Relationships>',
            )
            make_pptx(external, rels=rels)
            with self.assertRaises(PPTXSecurityError) as context:
                preflight_pptx(external)
            self.assertIn("external_relationship", {item["code"] for item in context.exception.details})

    def test_rejects_rels_larger_than_hard_xml_limit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            oversized = Path(directory) / "oversized-rels.pptx"
            large_rels = b"<Relationships>" + b" " * MAX_XML_MEMBER_BYTES + b"</Relationships>"
            make_pptx(
                oversized,
                extras={"ppt/_rels/presentation.xml.rels": large_rels},
            )
            with self.assertRaises(PPTXSecurityError) as context:
                preflight_pptx(oversized)
            self.assertIn("oversized_xml_member", {item["code"] for item in context.exception.details})

    def test_content_types_has_a_hard_xml_limit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            oversized = Path(directory) / "oversized-content-types.pptx"
            with zipfile.ZipFile(oversized, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("[Content_Types].xml", b"<Types>" + b" " * MAX_XML_MEMBER_BYTES + b"</Types>")
                archive.writestr("_rels/.rels", ROOT_RELS)
                archive.writestr("ppt/presentation.xml", PRESENTATION)
            with self.assertRaises(PPTXSecurityError) as context:
                preflight_pptx(oversized)
            codes = {item["code"] for item in context.exception.details}
            self.assertIn("oversized_xml_member", codes)
            self.assertIn("oversized_content_types_xml", codes)


class ManagedDirectoryTests(unittest.TestCase):
    def test_creates_and_rechecks_each_managed_child(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            result = ensure_managed_child_dir(parent, "state", "native", "wps")
            self.assertEqual(result, parent / "state" / "native" / "wps")
            self.assertTrue(result.is_dir())
            self.assertEqual(ensure_managed_child_dir(parent, "state", "native", "wps", create=False), result)

    def test_rejects_symlink_file_wrong_owner_and_path_escape(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            (parent / "real").mkdir()
            (parent / "link").symlink_to(parent / "real", target_is_directory=True)
            with self.assertRaises(CoreError) as context:
                ensure_managed_child_dir(parent, "link", create=False)
            self.assertEqual(context.exception.code, "unsafe_managed_symlink")

            (parent / "file").write_text("x", encoding="utf-8")
            with self.assertRaises(CoreError) as context:
                ensure_managed_child_dir(parent, "file", create=False)
            self.assertEqual(context.exception.code, "unsafe_managed_type")

            with self.assertRaises(CoreError) as context:
                ensure_managed_child_dir(parent, owner_uid=parent.stat().st_uid + 1)
            self.assertEqual(context.exception.code, "unsafe_managed_owner")

            with self.assertRaises(CoreError) as context:
                ensure_managed_child_dir(parent, "../escape")
            self.assertEqual(context.exception.code, "invalid_managed_component")

    def test_atomic_write_rejects_symlink_parent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real"
            real.mkdir()
            link = root / "link"
            link.symlink_to(real, target_is_directory=True)
            with self.assertRaises(CoreError) as context:
                atomic_write_bytes(link / "state.json", b"{}\n")
            self.assertEqual(context.exception.code, "unsafe_managed_symlink")


class LegacyLedgerTests(unittest.TestCase):
    def test_normalizes_aliases_and_shapes(self) -> None:
        fixtures = [
            {"page_number": "08", "b_stages": {"B0": "pass_existing", "B9": "passed"}, "allowed_for_final_merge": True},
            {"page": 15, "b0_b9": {"B0": {"passed": True}, "B9": {"passed": False}}, "allow_final_merge": False},
            {"page": 27, "B0_B9": {"B0": True, "B9": "pending"}, "allowed_for_final_merge": False},
        ]
        normalized = [normalize_legacy_ledger(value) for value in fixtures]
        self.assertEqual([item["page"] for item in normalized], [8, 15, 27])
        self.assertEqual(normalized[0]["gates"]["B0"]["status"], "passed")
        self.assertEqual(normalized[1]["gates"]["B9"]["status"], "failed")
        self.assertEqual(normalized[2]["gates"]["B9"]["status"], "pending")
        self.assertEqual(normalized[0]["gates"]["B4"]["status"], "unknown")

    def test_conflicts_become_unknown(self) -> None:
        value = {
            "page": 1,
            "b_stages": {"B3": True},
            "b0_b9": {"B3": False},
            "allowed_for_final_merge": True,
            "allow_final_merge": False,
        }
        normalized = normalize_legacy_ledger(value)
        self.assertEqual(normalized["gates"]["B3"]["status"], "unknown")
        self.assertEqual(normalized["legacy_merge_permission"]["status"], "unknown")
        self.assertIn("B3", normalized["conflicts"])

    def test_negative_status_phrases_never_become_passed(self) -> None:
        for value in ("not passed", "未通过", "没有通过", "不通过", "未完成", "不接受"):
            normalized = normalize_legacy_ledger({"page": 1, "b_stages": {"B8": value}})
            self.assertNotEqual(normalized["gates"]["B8"]["status"], "passed", value)


class PatchTests(unittest.TestCase):
    def test_accepts_typed_patch_and_rejects_code(self) -> None:
        digest = "a" * 64
        patch = {
            "schema_version": "ppt_patch.v1",
            "input_sha256": digest,
            "operations": [{
                "op": "set_text", "page": 1, "target": {"name": "Title"},
                "expected_before_hash": "b" * 64, "text": "新标题",
            }],
        }
        self.assertIs(validate_patch(patch, source_sha256=digest, allowed_asset_roots=[]), patch)
        malicious = {**patch, "javascript": "doEvil()"}
        with self.assertRaises(CoreError) as context:
            validate_patch(malicious, source_sha256=digest, allowed_asset_roots=[])
        self.assertEqual(context.exception.code, "forbidden_patch_field")

    def test_add_picture_is_path_limited(self) -> None:
        digest = "a" * 64
        with tempfile.TemporaryDirectory() as allowed, tempfile.TemporaryDirectory() as outside:
            asset = Path(outside) / "x.png"
            asset.write_bytes(b"png")
            patch = {
                "schema_version": "ppt_patch.v1", "input_sha256": digest,
                "operations": [{
                    "op": "add_picture", "page": 1, "name": "Gorden Image 1",
                    "asset_path": str(asset), "expected_before_hash": "absent",
                    "x_pt": 1, "y_pt": 1, "w_pt": 10, "h_pt": 10,
                }],
            }
            with self.assertRaises(CoreError) as context:
                validate_patch(patch, source_sha256=digest, allowed_asset_roots=[Path(allowed)])
            self.assertEqual(context.exception.code, "path_outside_allowed_roots")


class StateAndNextActionTests(unittest.TestCase):
    def _three_version_state(self, root: Path) -> dict:
        source = root / "deck.pptx"
        make_pptx(source)
        state = create_state(run_root=root, source_pptx=source)

        candidates = root / ".gorden-incremental" / "candidates"
        patch_path = candidates / "deck__gorden-patch.pptx"
        make_pptx(patch_path, extras={"docProps/patch.xml": "<patch/>"})
        patch_preflight = preflight_pptx(patch_path)
        patch = candidate_version_record(
            patch_path,
            patch_preflight,
            source_sha256=state["current_candidate"]["sha256"],
            host="wps",
            pages=[1],
            version=1,
        )
        patch_snapshot = capture_immutable_version(
            root,
            patch_path,
            expected_sha256=patch["sha256"],
        )
        state["version_chain"].append({
            key: patch[key]
            for key in (
                "version", "kind", "sha256", "source_sha256", "write_host",
                "pages", "touched_pages", "created_at",
            )
        } | {"path": str(patch_snapshot), "candidate_path": patch["path"]})
        state["current_candidate"] = patch

        external_path = candidates / "deck__gorden-external.pptx"
        make_pptx(external_path, extras={"docProps/external.xml": "<external/>"})
        external_preflight = preflight_pptx(external_path)
        external_created_at = "2026-08-12T00:00:00+08:00"
        external = {
            **external_preflight,
            "kind": "external_save",
            "version": 2,
            "captured_from": patch["path"],
            "created_at": external_created_at,
        }
        external_snapshot = capture_immutable_version(
            root,
            external_path,
            expected_sha256=external["sha256"],
        )
        state["version_chain"].append({
            "version": 2,
            "kind": "external_save",
            "path": str(external_snapshot),
            "candidate_path": external["path"],
            "sha256": external["sha256"],
            "captured_from": patch["path"],
            "created_at": external_created_at,
        })
        state["current_candidate"] = external
        return state

    def test_valid_baseline_patch_external_version_chain_loads_and_saves(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            state = self._three_version_state(root)

            self.assertIs(validate_state(state), state)
            save_state(root, state)
            loaded = load_state(root)

            self.assertEqual([item["kind"] for item in loaded["version_chain"]], ["baseline", "patch", "external_save"])
            self.assertEqual(loaded["version_chain"][-1]["sha256"], loaded["current_candidate"]["sha256"])

    def test_version_chain_rejects_order_path_sha_source_continuity_and_last_binding(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            state = self._three_version_state(root)
            mutations = {
                "wrong_order": lambda item: item["version_chain"][1].update(version=2),
                "wrong_path": lambda item: item["version_chain"][1].update(
                    path=str(Path(item["version_chain"][1]["path"]).parent / ".." / "versions" / Path(item["version_chain"][1]["path"]).name)
                ),
                "wrong_sha": lambda item: item["version_chain"][1].update(sha256="f" * 64),
                "source_first_mismatch": lambda item: item["version_chain"][0].update(candidate_path=item["version_chain"][1]["candidate_path"]),
                "patch_source_discontinuity": lambda item: item["version_chain"][1].update(source_sha256="e" * 64),
                "last_current_mismatch": lambda item: item["current_candidate"].update(version=1),
            }
            for name, mutate in mutations.items():
                with self.subTest(name=name):
                    broken = copy.deepcopy(state)
                    mutate(broken)
                    with self.assertRaises(CoreError):
                        validate_state(broken)

    def test_version_chain_rejects_writable_and_symlink_snapshots(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            state = self._three_version_state(root)
            snapshot = Path(state["version_chain"][1]["path"])

            snapshot.chmod(0o600)
            try:
                with self.assertRaises(CoreError) as context:
                    validate_state(state)
                self.assertEqual(context.exception.code, "unsafe_version_snapshot")
            finally:
                snapshot.chmod(0o400)

            backup = snapshot.with_suffix(".backup")
            snapshot.rename(backup)
            snapshot.symlink_to(backup)
            try:
                with self.assertRaises(CoreError) as context:
                    validate_state(state)
                self.assertEqual(context.exception.code, "unsafe_version_snapshot")
            finally:
                snapshot.unlink()
                backup.rename(snapshot)

    def test_tampered_immutable_snapshot_is_rejected_by_validate_load_and_save(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            state = self._three_version_state(root)
            save_state(root, state)
            snapshot = Path(state["version_chain"][-1]["path"])
            snapshot.chmod(0o600)
            make_pptx(snapshot, extras={"docProps/tampered.xml": "<tampered/>"})
            snapshot.chmod(0o400)

            for operation in (
                lambda: validate_state(state),
                lambda: load_state(root),
                lambda: save_state(root, state),
            ):
                with self.subTest(operation=operation):
                    with self.assertRaises(CoreError) as context:
                        operation()
                    self.assertEqual(context.exception.code, "version_snapshot_hash_mismatch")

    def test_candidate_patch_keeps_full_deck_pages_and_records_touched_subset(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            pptx = Path(directory) / "deck.pptx"
            make_pptx(pptx, slide_count=3)
            preflight = preflight_pptx(pptx)
            record = candidate_version_record(
                pptx,
                preflight,
                source_sha256="a" * 64,
                host="wps",
                pages=[2],
                version=1,
            )
            self.assertEqual(record["pages"], [1, 2, 3])
            self.assertEqual(record["slide_count"], 3)
            self.assertEqual(record["touched_pages"], [2])

    def test_out_of_range_legacy_page_is_evidence_error_not_an_extra_slide(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            ledger_dir = root / "task_ledger" / "page_status"
            root.mkdir()
            ledger_dir.mkdir(parents=True)
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            (ledger_dir / "page-42.json").write_text(json.dumps(all_pass_ledger(page=42)), encoding="utf-8")
            state = create_state(run_root=root, source_pptx=pptx, ledger_dir=ledger_dir)
            self.assertEqual(set(state["pages"]), {"1"})
            self.assertIn("legacy_page_out_of_range", {item["code"] for item in state["legacy_ledgers"]["errors"]})
            validate_state(state)

    def test_merge_permission_rejects_pending_host_closure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            state = create_state(run_root=root, source_pptx=pptx)
            digest = state["current_candidate"]["sha256"]
            state["ready_for_user_acceptance"] = True
            state["allowed_for_final_merge"] = True
            state["user_acceptance"] = {
                "status": "accepted",
                "candidate_sha256": digest,
                "evidence": {"path": "/tmp/evidence.json", "sha256": "b" * 64},
                "page_status_artifacts": [],
            }
            for page in state["pages"].values():
                page["gates"]["B9a"] = {"status": "passed", "candidate_sha256": digest}
                page["gates"]["B9b"] = {"status": "passed", "candidate_sha256": digest}
            with self.assertRaises(CoreError) as context:
                validate_state(state)
            self.assertEqual(context.exception.code, "unsafe_state")

    def test_page_status_commit_rejects_late_external_edit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger = root / "page-01.json"
            ledger.write_text(json.dumps({**all_pass_ledger(page=1), "manual_note": "before"}), encoding="utf-8")
            prepared = prepare_explicit_acceptance_ledgers(
                [ledger],
                allowed_roots=[root],
                allowed_pages={1},
                candidate_sha256="a" * 64,
                evidence_sha256="b" * 64,
                user_statement="我确认可以进入最终合并",
            )
            ledger.write_text(json.dumps({**all_pass_ledger(page=1), "manual_note": "WPS late edit"}), encoding="utf-8")
            with self.assertRaises(CoreError) as context:
                commit_explicit_acceptance_ledgers(prepared)
            self.assertEqual(context.exception.code, "page_status_changed")
            self.assertEqual(json.loads(ledger.read_text(encoding="utf-8"))["manual_note"], "WPS late edit")

    def test_b8_pending_resumes_pipeline_instead_of_native_validation(self) -> None:
        state = {
            "current_candidate": {"path": "/tmp/deck.pptx", "sha256": "a" * 64},
            "pages": {
                "1": {
                    "gates": {
                        gate: {"status": "pending" if gate == "B8" else "passed"}
                        for gate in GATES
                    }
                }
            },
            "hosts": {
                host: {"status": "pending", "candidate_sha256": "a" * 64}
                for host in ("wps", "powerpoint")
            },
            "technical_b9": {"status": "pending", "candidate_sha256": "a" * 64},
            "user_acceptance": {"status": "pending", "candidate_sha256": "a" * 64},
            "automation": {},
        }
        action = build_next_action(state)
        self.assertEqual(action["stage"], "B8")
        self.assertEqual(action["action"], "resume_gorden_pipeline")

    def test_dual_host_validation_never_closes_pending_b8(self) -> None:
        digest = "a" * 64
        state = {
            "pages": {
                "1": {
                    "gates": {
                        gate: {"status": "pending" if gate == "B8" else "passed"}
                        for gate in GATES
                    }
                }
            },
            "hosts": {
                host: {"status": "passed", "candidate_sha256": digest}
                for host in ("wps", "powerpoint")
            },
            "cross_host": {"status": "pending", "candidate_sha256": digest},
            "technical_b9": {"status": "pending", "candidate_sha256": digest},
            "automation": {},
            "ready_for_user_acceptance": False,
            "allowed_for_final_merge": False,
        }
        passed = finalize_dual_host_validation(
            state,
            {
                "status": "passed",
                "candidate_sha256": digest,
                "mismatch_count": 0,
                "mismatches": [],
            },
            candidate_sha256=digest,
        )
        self.assertTrue(passed)
        self.assertEqual(state["pages"]["1"]["gates"]["B8"]["status"], "pending")
        self.assertEqual(state["pages"]["1"]["gates"]["B9"]["status"], "passed")
        self.assertFalse(state["ready_for_user_acceptance"])

    def test_repeated_blockers_count_across_candidates_and_aba_oscillates(self) -> None:
        def result(code: str) -> dict:
            return {"status": "blocked", "blockers": [{"code": code}]}

        repeated_state = {"automation": {}}
        counts = []
        for digest in ("a" * 64, "b" * 64, "c" * 64):
            outcome = record_validation_blockers(
                repeated_state,
                candidate_sha256=digest,
                host_results={"wps": result("same_issue")},
            )
            counts.append(outcome["repeat_count"])
        self.assertEqual(counts, [1, 2, 3])
        self.assertTrue(outcome["repeated_blocker_stop"])

        oscillating_state = {"automation": {}}
        outcomes = []
        for code in ("issue_a", "issue_b", "issue_a"):
            outcomes.append(
                record_validation_blockers(
                    oscillating_state,
                    candidate_sha256="d" * 64,
                    host_results={"wps": result(code)},
                )
            )
        self.assertFalse(outcomes[0]["oscillation_detected"])
        self.assertFalse(outcomes[1]["oscillation_detected"])
        self.assertTrue(outcomes[2]["oscillation_detected"])

    def test_byte_identical_pptx_mtime_touch_invalidates_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            state = create_state(run_root=root, source_pptx=pptx)
            original_bytes = pptx.read_bytes()
            before = pptx.stat().st_mtime_ns
            os.utime(pptx, ns=(pptx.stat().st_atime_ns, before + 1_000_000_000))

            result = inspect_and_update(root, state)

            self.assertEqual(pptx.read_bytes(), original_bytes)
            self.assertEqual(result["status"], "changed")
            self.assertIn("metadata_modified", {item["change"] for item in result["changes"]})
            self.assertEqual(state["pages"]["1"]["gates"]["B8"]["status"], "pending")
            self.assertFalse(state["allowed_for_final_merge"])

    def test_deleted_legacy_ledger_makes_b0_through_b8_unknown_and_revokes_readiness(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            ledger_dir = root / "task_ledger" / "page_status"
            root.mkdir()
            ledger_dir.mkdir(parents=True)
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            ledger_path = ledger_dir / "page-01.json"
            ledger_path.write_text(json.dumps(all_pass_ledger(page=1)), encoding="utf-8")
            state = create_state(run_root=root, source_pptx=pptx, ledger_dir=ledger_dir)
            digest = state["current_candidate"]["sha256"]
            state["hosts"] = {
                host: {"status": "passed", "candidate_sha256": digest}
                for host in ("wps", "powerpoint")
            }
            state["cross_host"] = {"status": "passed", "candidate_sha256": digest}
            state["technical_b9"] = {"status": "passed", "candidate_sha256": digest}
            state["user_acceptance"] = {"status": "accepted", "candidate_sha256": digest}
            state["ready_for_user_acceptance"] = True
            state["allowed_for_final_merge"] = True

            ledger_path.unlink()
            result = inspect_and_update(root, state)

            self.assertEqual(result["status"], "changed")
            for gate in GATES[: GATES.index("B8") + 1]:
                self.assertEqual(state["pages"]["1"]["gates"][gate]["status"], "unknown", gate)
            self.assertFalse(state["ready_for_user_acceptance"])
            self.assertFalse(state["allowed_for_final_merge"])
            self.assertEqual(state["user_acceptance"]["status"], "pending")

    def test_cache_noop_then_single_page_invalidation_and_ledger_refresh(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            project = Path(directory) / "project"
            ledger_dir = project / "task_ledger" / "page_status"
            source_dir = root / "source_pages"
            root.mkdir()
            ledger_dir.mkdir(parents=True)
            source_dir.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx, slide_count=8)
            source = source_dir / "slide-08.png"
            source.write_bytes(b"v1")
            ledger_path = ledger_dir / "page-08.json"
            refreshed_ledger = all_pass_ledger()
            refreshed_ledger["updated_at"] = "2026-08-12T00:00:00+08:00"
            ledger_path.write_text(json.dumps(refreshed_ledger), encoding="utf-8")
            state = create_state(run_root=root, source_pptx=pptx, project_root=project, ledger_dir=ledger_dir)

            first = inspect_and_update(root, state)
            self.assertEqual(first["status"], "no_change")
            page_7_before = json.loads(json.dumps(state["pages"]["7"]))
            metrics_before = dict(state["metrics"])
            source.write_bytes(b"v2")
            second = inspect_and_update(root, state)
            self.assertEqual(second["status"], "changed")
            self.assertEqual(state["pages"]["8"]["gates"]["B0"]["status"], "passed")
            self.assertEqual(state["pages"]["8"]["gates"]["B1"]["status"], "pending")
            self.assertEqual(state["pages"]["7"], page_7_before)
            self.assertEqual(state["metrics"], metrics_before)
            self.assertFalse(state["allowed_for_final_merge"])

            ledger_path.write_text(json.dumps(all_pass_ledger()), encoding="utf-8")
            third = inspect_and_update(root, state)
            self.assertEqual(third["status"], "changed")
            self.assertEqual(state["pages"]["8"]["gates"]["B1"]["status"], "passed")

    def test_external_save_is_captured_as_new_version(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            ledger_dir = root / "task_ledger" / "page_status"
            root.mkdir()
            ledger_dir.mkdir(parents=True)
            (ledger_dir / "page-08.json").write_text(json.dumps(all_pass_ledger()), encoding="utf-8")
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            state = create_state(run_root=root, source_pptx=pptx, project_root=None, ledger_dir=ledger_dir)
            baseline_version = Path(state["version_chain"][0]["path"])
            baseline_sha = sha256_file(baseline_version)
            self.assertNotEqual(baseline_version, pptx)
            self.assertEqual(baseline_sha, state["current_candidate"]["sha256"])
            make_pptx(pptx, extras={"docProps/custom.xml": "<x/>"})
            result = inspect_and_update(root, state)
            self.assertEqual(result["status"], "changed")
            self.assertEqual(state["current_candidate"]["kind"], "external_save")
            self.assertNotEqual(Path(state["current_candidate"]["path"]), pptx)
            self.assertTrue(Path(state["current_candidate"]["path"]).exists())
            self.assertTrue(baseline_version.exists())
            self.assertEqual(sha256_file(baseline_version), baseline_sha)
            self.assertEqual(Path(state["version_chain"][0]["path"]), baseline_version)
            self.assertFalse(state["ready_for_user_acceptance"])

    def test_next_action_is_always_under_2048_bytes(self) -> None:
        value = {
            "schema_version": "gorden.next_action.v1", "status": "blocked", "action": "x",
            "pages": list(range(1, 10000)), "blockers": ["b" * 500 for _ in range(100)],
            "required_inputs": ["r" * 500 for _ in range(100)], "forbid": ["overwrite_source", "auto_final_merge"],
        }
        compact = compact_next_action(value)
        self.assertLessEqual(len(json_bytes(compact, pretty=False)), MAX_NEXT_ACTION_BYTES)

    def test_missing_page_ledgers_blocks_acceptance(self) -> None:
        state = {
            "current_candidate": {"path": "/tmp/x.pptx", "sha256": "a" * 64},
            "pages": {}, "hosts": {}, "technical_b9": {"status": "pending"},
            "user_acceptance": {"status": "pending"},
        }
        action = build_next_action(state)
        self.assertEqual(action["action"], "provide_page_ledger")


if __name__ == "__main__":
    unittest.main()
