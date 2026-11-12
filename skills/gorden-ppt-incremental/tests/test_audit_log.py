from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from gorden_incremental import io_utils  # noqa: E402
from gorden_incremental import state as state_module  # noqa: E402
from gorden_incremental.io_utils import (  # noqa: E402
    CoreError,
    build_committed_event,
    reconcile_committed_event,
    validate_committed_event,
)
from gorden_incremental.state import create_state, load_state, save_state, state_path  # noqa: E402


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


def make_pptx(path: Path) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", ROOT_RELS)
        archive.writestr("ppt/presentation.xml", PRESENTATION)
        archive.writestr(
            "ppt/slides/slide1.xml",
            '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree/></p:cSld></p:sld>',
        )


class CommittedAuditLogTests(unittest.TestCase):
    def test_definite_state_write_failure_restores_in_memory_audit_cursor(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            state = create_state(run_root=root, source_pptx=pptx)
            original_updated = state["updated_at"]

            with mock.patch.object(state_module, "atomic_write_bytes", side_effect=OSError("before replace")):
                with self.assertRaises(OSError):
                    save_state(root, state, event_type="initialized")

            self.assertEqual(state["audit_seq"], 0)
            self.assertIsNone(state["last_committed_event"])
            self.assertEqual(state["updated_at"], original_updated)
            self.assertFalse(state_path(root).exists())

    def test_corrupt_or_missing_middle_record_is_rejected_even_with_valid_tail(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            first = build_committed_event(1, "initialized")
            second = build_committed_event(2, "inspected")
            reconcile_committed_event(root, first)
            reconcile_committed_event(root, second)
            log = root / ".gorden-incremental" / "events.jsonl"
            lines = log.read_bytes().splitlines(keepends=True)

            log.write_bytes(b'{"bad":true}\n' + lines[1])
            with self.assertRaises(CoreError) as corrupt_context:
                reconcile_committed_event(root, second)
            self.assertEqual(corrupt_context.exception.code, "audit_log_corrupt")

            log.write_bytes(lines[1])
            with self.assertRaises(CoreError) as missing_context:
                reconcile_committed_event(root, second)
            self.assertEqual(missing_context.exception.code, "audit_sequence_conflict")

    def test_installed_state_is_not_reported_failed_when_post_replace_fsync_errors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            state = create_state(run_root=root, source_pptx=pptx)
            real_atomic_write = state_module.atomic_write_bytes

            def install_then_report_error(path: Path, payload: bytes) -> None:
                real_atomic_write(path, payload)
                raise OSError("injected directory fsync result")

            with mock.patch.object(state_module, "atomic_write_bytes", side_effect=install_then_report_error):
                result = save_state(root, state, event_type="initialized")

            self.assertEqual(result["status"], "committed")
            self.assertEqual(result["state_commit_warning"]["code"], "state_commit_fsync_uncertain")
            persisted = load_state(root)
            self.assertEqual(persisted["audit_seq"], 1)
            self.assertEqual(persisted["last_committed_event"]["event"], "initialized")

    def test_low_level_append_rejects_legacy_unsequenced_events(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "events.jsonl"
            with self.assertRaises(CoreError) as context:
                io_utils.append_event(log, {
                    "schema_version": "gorden.event.v1",
                    "time": "2026-08-12T12:00:00+08:00",
                    "event": "legacy",
                })
            self.assertEqual(context.exception.code, "invalid_committed_event")
            self.assertFalse(log.exists())

    def test_state_commit_survives_log_failure_and_next_load_repairs_it(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            pptx = root / "deck.pptx"
            make_pptx(pptx)
            state = create_state(run_root=root, source_pptx=pptx)

            with mock.patch.object(
                state_module,
                "reconcile_committed_event",
                side_effect=CoreError("injected_audit_failure", "injected append failure"),
            ):
                result = save_state(
                    root,
                    state,
                    event_type="initialized",
                    event_payload={"source_sha256": state["source"]["sha256"]},
                )

            self.assertEqual(result["status"], "committed_audit_pending")
            persisted = io_utils.read_json(state_path(root))
            self.assertEqual(persisted["audit_seq"], 1)
            self.assertEqual(persisted["last_committed_event"]["event"], "initialized")

            repaired = load_state(root)
            self.assertEqual(repaired["audit_seq"], 1)
            log = root / ".gorden-incremental" / "events.jsonl"
            self.assertEqual(len(log.read_text(encoding="utf-8").splitlines()), 1)

            second = save_state(root, repaired, event_type="inspected", event_payload={"status": "no_change"})
            self.assertEqual(second["status"], "committed")
            self.assertEqual(repaired["audit_seq"], 2)
            self.assertEqual(len(log.read_text(encoding="utf-8").splitlines()), 2)

    def test_missing_log_is_filled_and_event_is_strictly_valid(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            committed = build_committed_event(
                1,
                "initialized",
                payload={"source_sha256": "a" * 64},
                timestamp="2026-08-12T12:00:00+08:00",
            )

            result = reconcile_committed_event(root, committed)

            self.assertEqual(result["status"], "appended")
            log = root / ".gorden-incremental" / "events.jsonl"
            lines = log.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            self.assertEqual(validate_committed_event(json.loads(lines[0])), committed)

    def test_reconcile_is_idempotent_for_same_sequence_and_event_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            committed = build_committed_event(1, "initialized")
            first = reconcile_committed_event(root, committed)
            log = root / ".gorden-incremental" / "events.jsonl"
            bytes_after_first = log.read_bytes()

            second = reconcile_committed_event(root, committed)

            self.assertEqual(first["status"], "appended")
            self.assertEqual(second["status"], "already_present")
            self.assertEqual(log.read_bytes(), bytes_after_first)
            self.assertEqual(len(log.read_text(encoding="utf-8").splitlines()), 1)

    def test_same_sequence_with_different_event_id_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            first = build_committed_event(1, "initialized")
            conflicting = build_committed_event(1, "different_event")
            reconcile_committed_event(root, first)
            log = root / ".gorden-incremental" / "events.jsonl"
            before = log.read_bytes()

            with self.assertRaises(CoreError) as context:
                reconcile_committed_event(root, conflicting)

            self.assertEqual(context.exception.code, "audit_event_conflict")
            self.assertEqual(log.read_bytes(), before)

    def test_sequence_gap_or_invalid_event_id_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            with self.assertRaises(CoreError) as gap_context:
                reconcile_committed_event(root, build_committed_event(2, "skipped"))
            self.assertEqual(gap_context.exception.code, "audit_sequence_gap")

            invalid = build_committed_event(1, "initialized")
            invalid["event_id"] = "f" * 64
            with self.assertRaises(CoreError) as id_context:
                reconcile_committed_event(root, invalid)
            self.assertEqual(id_context.exception.code, "audit_event_id_mismatch")

    def test_short_writes_are_completed_and_fsynced(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            committed = build_committed_event(1, "initialized", payload={"value": "x" * 1024})
            real_write = io_utils.os.write
            real_fsync = io_utils.os.fsync
            write_calls = 0
            fsync_calls = 0

            def short_write(fd: int, payload: bytes | memoryview) -> int:
                nonlocal write_calls
                write_calls += 1
                data = bytes(payload)
                limit = max(1, len(data) // 3) if write_calls == 1 else len(data)
                return real_write(fd, data[:limit])

            def recording_fsync(fd: int) -> None:
                nonlocal fsync_calls
                fsync_calls += 1
                real_fsync(fd)

            with mock.patch.object(io_utils.os, "write", side_effect=short_write), mock.patch.object(
                io_utils.os, "fsync", side_effect=recording_fsync
            ):
                result = reconcile_committed_event(root, committed)

            self.assertEqual(result["status"], "appended")
            self.assertGreaterEqual(write_calls, 2)
            self.assertGreaterEqual(fsync_calls, 1)

    def test_append_failure_rolls_back_partial_record_and_can_retry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            root.mkdir()
            first = build_committed_event(1, "initialized")
            second = build_committed_event(2, "patch_applied", payload={"page": 8})
            reconcile_committed_event(root, first)
            log = root / ".gorden-incremental" / "events.jsonl"
            before = log.read_bytes()
            real_write = io_utils.os.write
            calls = 0

            def partial_then_fail(fd: int, payload: bytes | memoryview) -> int:
                nonlocal calls
                calls += 1
                data = bytes(payload)
                if calls == 1:
                    return real_write(fd, data[: max(1, len(data) // 2)])
                raise OSError("injected append failure")

            with mock.patch.object(io_utils.os, "write", side_effect=partial_then_fail):
                with self.assertRaises(CoreError) as context:
                    reconcile_committed_event(root, second)

            self.assertEqual(context.exception.code, "audit_append_failed")
            self.assertEqual(log.read_bytes(), before)
            self.assertEqual(reconcile_committed_event(root, second)["status"], "appended")


if __name__ == "__main__":
    unittest.main()
