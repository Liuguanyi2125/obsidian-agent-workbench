#!/usr/bin/env python3
"""Run a feasibility Word builder only after the current language gate passes."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_hard_rules() -> Any:
    path = Path(__file__).with_name("validate_feasibility_hard_rules.py")
    spec = importlib.util.spec_from_file_location("beiming_guard_hard_rules", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("unable to load feasibility hard rules")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fail closed before a feasibility DOCX builder command is executed."
    )
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--visual-manifest", type=Path, required=True)
    parser.add_argument("--feedback-revision", type=int, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if args.command and args.command[0] == "--":
        args.command = args.command[1:]
    return args


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    paths = (
        args.candidate,
        args.review,
        args.visual_manifest,
    )
    missing = [str(path) for path in paths if not path.expanduser().is_file()]
    if missing:
        print(json.dumps({"status": "FAIL", "reason": "GUARD_INPUT_MISSING", "paths": missing}, ensure_ascii=False, indent=2))
        return 2
    if not args.command:
        print(json.dumps({"status": "FAIL", "reason": "BUILDER_COMMAND_MISSING"}, ensure_ascii=False, indent=2))
        return 2
    candidate = args.candidate.expanduser().resolve()
    review = args.review.expanduser().resolve()
    visual_manifest = args.visual_manifest.expanduser().resolve()
    payload = {
        "fixture_kind": "fs_positive_argumentation",
        "document_type": "feasibility_study",
        "candidate_path": str(candidate),
        "candidate_sha256": sha256(candidate),
        "review_path": str(review),
        "review_artifact_sha256": sha256(review),
        "visual_manifest_path": str(visual_manifest),
        "visual_manifest_sha256": sha256(visual_manifest),
        "feedback_revision": args.feedback_revision,
    }
    hard = load_hard_rules()
    gate = hard.positive_argumentation_gate(payload)
    if gate.get("status") != "PASS":
        print(
            json.dumps(
                {
                    "status": "FAIL",
                    "reason": "WORD_GENERATION_BLOCKED_BY_POSITIVE_ARGUMENTATION",
                    "gate": gate,
                    "builder_executed": False,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1

    token_payload = {
        "candidate_sha256": payload["candidate_sha256"],
        "review_sha256": payload["review_artifact_sha256"],
        "feedback_revision": args.feedback_revision,
    }
    token = hashlib.sha256(
        json.dumps(token_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    env = dict(os.environ)
    env.update(
        {
            "BEIMING_POSITIVE_ARGUMENTATION_GATE": "PASS",
            "BEIMING_POSITIVE_ARGUMENTATION_TOKEN": token,
            "BEIMING_POSITIVE_ARGUMENTATION_CANDIDATE_SHA256": payload["candidate_sha256"],
            "BEIMING_POSITIVE_ARGUMENTATION_REVIEW_SHA256": payload["review_artifact_sha256"],
            "BEIMING_POSITIVE_ARGUMENTATION_VISUAL_MANIFEST_SHA256": payload["visual_manifest_sha256"],
            "BEIMING_POSITIVE_ARGUMENTATION_FEEDBACK_REVISION": str(args.feedback_revision),
        }
    )
    completed = subprocess.run(args.command, env=env, check=False)
    report = {
        "status": "PASS" if completed.returncode == 0 else "FAIL",
        "reason": "BUILDER_COMPLETED" if completed.returncode == 0 else "BUILDER_FAILED",
        "gate": gate,
        "builder_executed": True,
        "builder_exit_code": completed.returncode,
        "token": token,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
