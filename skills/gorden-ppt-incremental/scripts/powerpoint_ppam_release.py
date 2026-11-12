#!/usr/bin/env python3
"""Fixed CLI for PowerPoint Phase 0 and temporary PPAM evidence.

Commands that contact PowerPoint are explicitly named.  ``static-plan``,
``prepare-fixtures``, ``commands`` and ``prepare-compile`` send no AppleEvents.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

SCRIPT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_ROOT))

from gorden_incremental.adapters.powerpoint_ppam import (  # noqa: E402
    PPAMFailure,
    PowerPointPPAMController,
    build_fixture_bundle,
    phase0_commands,
    prepare_vba_audit_runtime,
    record_phase0_evidence,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="powerpoint_ppam_release")
    sub = parser.add_subparsers(dest="command", required=True)

    static = sub.add_parser("static-plan")
    static.add_argument("--expect-fingerprint")

    fixtures = sub.add_parser("prepare-fixtures")
    fixtures.add_argument("--output", required=True)

    commands = sub.add_parser("commands")
    commands.add_argument("--fixtures", required=True)
    commands.add_argument("--expect-fingerprint", required=True)

    stage = sub.add_parser("phase0-stage")
    stage.add_argument("--fixtures", required=True)
    stage.add_argument("--stage", required=True)
    stage.add_argument("--expect-fingerprint", required=True)
    stage.add_argument("--result-run", required=True)

    snapshot = sub.add_parser("phase0-snapshot")
    snapshot.add_argument("--fixtures", required=True)
    snapshot.add_argument("--kind", choices=("group", "picture"), required=True)
    snapshot.add_argument("--expect-fingerprint", required=True)
    snapshot.add_argument("--result-run", required=True)

    prepare_run = sub.add_parser("prepare-phase0-run")
    prepare_run.add_argument("--fixtures", required=True)
    prepare_run.add_argument("--result-root", required=True)
    prepare_run.add_argument("--expect-fingerprint", required=True)

    evidence = sub.add_parser("record-phase0-evidence")
    evidence.add_argument("--fixtures", required=True)
    evidence.add_argument("--result-run", required=True)

    compile_request = sub.add_parser("prepare-compile")

    sub.add_parser("prepare-audit-runtime")

    admit = sub.add_parser("admit-artifact")
    admit.add_argument("--compile-request", required=True)

    install = sub.add_parser("install")
    install.add_argument("--artifact-receipt", required=True)
    install.add_argument("--action-id", required=True)
    install.add_argument("--authorized", action="store_true")
    install.add_argument("--safe-window", action="store_true")

    operation = sub.add_parser("operation")
    operation.add_argument("--artifact-receipt", required=True)
    operation.add_argument("--fixtures", required=True)
    operation.add_argument("--evidence-root", required=True)
    operation.add_argument("--op", choices=("add_textbox", "add_shape", "add_picture", "group", "ungroup"), required=True)
    operation.add_argument("--action-id", required=True)
    operation.add_argument("--authorized", action="store_true")
    operation.add_argument("--safe-window", action="store_true")

    rollback = sub.add_parser("rollback")
    rollback.add_argument("--install-receipt", required=True)
    rollback.add_argument("--action-id", required=True)
    rollback.add_argument("--safe-window", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    controller = PowerPointPPAMController()
    if args.command == "static-plan":
        result = controller.static_plan()
        if args.expect_fingerprint and result.get("host_identity", {}).get("capability_fingerprint") != args.expect_fingerprint:
            result = {
                "schema_version": "powerpoint-ppam-controller.v1",
                "host": "powerpoint",
                "status": "blocked",
                "blockers": [{"code": "capability_fingerprint_mismatch", "message": "Static PowerPoint fingerprint is not the explicitly expected value."}],
                "runtime_ready": False,
                "functional_capabilities_verified": False,
            }
    elif args.command == "prepare-fixtures":
        result = build_fixture_bundle(args.output)
    elif args.command == "commands":
        result = {
            "status": "prepared",
            "commands": phase0_commands(args.fixtures, expected_capability_fingerprint=args.expect_fingerprint),
        }
    elif args.command == "phase0-stage":
        result = controller.phase0_stage(args.fixtures, stage=args.stage, expected_capability_fingerprint=args.expect_fingerprint, result_run=args.result_run)
    elif args.command == "phase0-snapshot":
        result = controller.phase0_snapshot(args.fixtures, kind=args.kind, expected_capability_fingerprint=args.expect_fingerprint, result_run=args.result_run)
    elif args.command == "prepare-phase0-run":
        try:
            result = controller.prepare_phase0_result_run(args.fixtures, args.result_root, expected_capability_fingerprint=args.expect_fingerprint)
        except PPAMFailure as exc:
            result = {"schema_version": "powerpoint-ppam-controller.v1", "host": "powerpoint", "status": "blocked", "blockers": [{"code": exc.code, "message": str(exc)}], "runtime_ready": False, "functional_capabilities_verified": False}
    elif args.command == "record-phase0-evidence":
        try:
            result = record_phase0_evidence(args.fixtures, args.result_run)
        except PPAMFailure as exc:
            result = {
                "schema_version": "powerpoint-ppam-controller.v1",
                "host": "powerpoint",
                "status": "blocked",
                "blockers": [{"code": exc.code, "message": str(exc)}],
                "runtime_ready": False,
                "functional_capabilities_verified": False,
            }
    elif args.command == "prepare-compile":
        result = controller.prepare_compile_request()
    elif args.command == "prepare-audit-runtime":
        try:
            result = prepare_vba_audit_runtime()
        except PPAMFailure as exc:
            result = {
                "schema_version": "powerpoint-ppam-controller.v1",
                "host": "powerpoint",
                "status": "blocked",
                "blockers": [{"code": getattr(exc, "code", "vba_audit_runtime_prepare_failed"), "message": str(exc)}],
                "runtime_ready": False,
                "functional_capabilities_verified": False,
            }
    elif args.command == "admit-artifact":
        result = controller.admit_compiled_artifact(args.compile_request)
    elif args.command == "install":
        result = controller.install_temporary(
            args.artifact_receipt,
            action_id=args.action_id,
            user_authorized=args.authorized,
            safe_window=args.safe_window,
        )
    elif args.command == "operation":
        result = controller.run_ephemeral_operation(
            args.artifact_receipt,
            args.fixtures,
            args.evidence_root,
            operation=args.op,
            action_id=args.action_id,
            user_authorized=args.authorized,
            safe_window=args.safe_window,
        )
    elif args.command == "rollback":
        result = controller.disable_and_quarantine(
            args.install_receipt,
            action_id=args.action_id,
            safe_window=args.safe_window,
        )
    else:  # pragma: no cover
        raise AssertionError(args.command)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result.get("status") not in {"blocked"} else 3


if __name__ == "__main__":
    raise SystemExit(main())
