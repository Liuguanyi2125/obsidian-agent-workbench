from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .io_utils import CoreError, atomic_write_bytes, json_bytes, state_dir
from .ledger import GATES


MAX_NEXT_ACTION_BYTES = 2048
_READY_HOST_STATUSES = frozenset({"passed", "ready", "available"})


def _approved_host_gate(state: dict[str, Any]) -> tuple[bool, list[str]]:
    approved = state.get("approved_host_capabilities")
    if not isinstance(approved, dict):
        return False, ["host_capability_approval_missing"]
    blockers: list[str] = []
    for host in ("wps", "powerpoint"):
        item = approved.get(host)
        if not isinstance(item, dict):
            blockers.append(f"{host}_capability_approval_missing")
            continue
        digest = item.get("functional_evidence_sha256")
        if item.get("doctor_status") not in _READY_HOST_STATUSES:
            blockers.append(f"{host}_approved_runtime_blocked")
        if item.get("runtime_ready") is not True:
            blockers.append(f"{host}_runtime_not_approved")
        if item.get("functional_capabilities_verified") is not True:
            blockers.append(f"{host}_functional_capabilities_not_approved")
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            blockers.append(f"{host}_functional_evidence_not_approved")
        if not isinstance(item.get("functional_evidence_schema_version"), str) or not item["functional_evidence_schema_version"].strip():
            blockers.append(f"{host}_functional_evidence_schema_not_approved")
        if not isinstance(item.get("functional_evidence_suite_id"), str) or not item["functional_evidence_suite_id"].strip():
            blockers.append(f"{host}_functional_evidence_suite_not_approved")
        if host == "wps":
            if item.get("framing_verified") is not True:
                blockers.append("wps_framing_not_approved")
            if item.get("fixture_run_gate_passed") is not True:
                blockers.append("wps_fixture_run_gate_not_approved")
    return not blockers, blockers


def _first_unpassed(state: dict[str, Any]) -> tuple[str | None, list[int]]:
    for gate in GATES:
        pages: list[int] = []
        for key, page in state.get("pages", {}).items():
            if page.get("gates", {}).get(gate, {}).get("status") != "passed":
                try:
                    pages.append(int(key))
                except ValueError:
                    continue
        if pages:
            return gate, sorted(pages)
    return None, []


def build_next_action(state: dict[str, Any]) -> dict[str, Any]:
    candidate = state.get("current_candidate") or {}
    digest = candidate.get("sha256")
    gate, pages = _first_unpassed(state)
    hosts = state.get("hosts", {})
    host_pending = [host for host in ("wps", "powerpoint") if not (
        hosts.get(host, {}).get("status") == "passed" and hosts.get(host, {}).get("candidate_sha256") == digest
    )]
    native_capture_pending = [
        host for host in ("wps", "powerpoint")
        if not (
            hosts.get(host, {}).get("candidate_sha256") == digest
            and isinstance(hosts.get(host, {}).get("evidence_artifacts"), dict)
            and isinstance(hosts[host]["evidence_artifacts"].get("preview"), dict)
            and isinstance(hosts[host]["evidence_artifacts"].get("summary"), dict)
        )
    ]
    approval_ready, approval_blockers = _approved_host_gate(state)

    base: dict[str, Any] = {
        "schema_version": "gorden.next_action.v1",
        "candidate_sha256": digest,
        "pages": pages,
        "stage": gate,
        "required_inputs": [],
        "blockers": [],
        "preserve": ["source_pptx", "accepted_assets", "version_chain"],
        "forbid": ["overwrite_source", "auto_final_merge"],
    }
    automation = state.get("automation", {})
    if int(automation.get("repeat_blocker_count", 0)) >= 3 or automation.get("oscillation_detected") is True:
        base.update({
            "status": "stopped",
            "action": "manual_review_required",
            "blockers": [
                "repeated_blocker" if int(automation.get("repeat_blocker_count", 0)) >= 3 else "cross_host_oscillation"
            ],
            "required_inputs": ["manual_diagnosis"],
        })
    elif not state.get("pages"):
        base.update({
            "status": "blocked",
            "action": "provide_page_ledger",
            "blockers": ["page_status_evidence_missing"],
            "required_inputs": ["task_ledger/page_status/*.json"],
        })
    elif candidate.get("path") is None:
        base.update({"status": "blocked", "action": "initialize_candidate", "blockers": ["current_candidate_missing"]})
    elif gate and gate not in {"B9", "B9a", "B9b"}:
        base.update({
            "status": "external_action_required",
            "action": "resume_gorden_pipeline",
            "required_inputs": ["changed_page_evidence"],
            "command": f"run Gorden gate {gate} only for listed pages, then update the bound page ledger",
        })
    elif not approval_ready and approval_blockers == ["host_capability_approval_missing"]:
        base.update({
            "status": "action_required",
            "action": "approve_host_capabilities",
            "required_inputs": ["explicit_host_capability_approval"],
            "blockers": approval_blockers,
            "command": "gordenctl doctor --run-root <RUN_ROOT> --approve-current",
        })
    elif not approval_ready:
        base.update({
            "status": "blocked",
            "action": "host_phase0_required",
            "required_inputs": ["fixture_backed_host_functional_evidence"],
            "blockers": approval_blockers,
            "command": "gordenctl doctor --run-root <RUN_ROOT>",
        })
    elif native_capture_pending:
        base.update({
            "status": "action_required",
            "action": "capture_native_evidence",
            "required_inputs": ["current_candidate_same_sha"],
            "blockers": [f"{host}_native_capture_pending" for host in native_capture_pending],
            "command": "gordenctl validate --run-root <RUN_ROOT> --hosts wps,powerpoint",
        })
    elif host_pending or state.get("technical_b9", {}).get("status") != "passed":
        base.update({
            "status": "action_required",
            "action": "validate_dual_host",
            "required_inputs": ["dual_host_b9_manifest_same_sha"],
            "blockers": [f"{host}_validation_pending" for host in host_pending],
            "command": "gordenctl validate --run-root <RUN_ROOT> --hosts wps,powerpoint --b9-evidence <JSON>",
        })
    elif state.get("user_acceptance", {}).get("status") != "accepted":
        base.update({
            "status": "awaiting_user",
            "action": "user_acceptance_required",
            "required_inputs": ["explicit_user_statement"],
            "command": "gordenctl record-user-acceptance --run-root <RUN_ROOT> --candidate-sha256 <SHA256> --evidence <USER_ACCEPTANCE_JSON>",
        })
    else:
        base.update({
            "status": "stopped",
            "action": "acceptance_recorded",
            "blockers": ["final_merge_requires_separate_authorization"],
        })
    return compact_next_action(base)


def compact_next_action(value: dict[str, Any]) -> dict[str, Any]:
    candidate = dict(value)
    if len(json_bytes(candidate, pretty=False)) <= MAX_NEXT_ACTION_BYTES:
        return candidate
    for key, limit in (("pages", 32), ("blockers", 8), ("required_inputs", 8), ("preserve", 4), ("forbid", 4)):
        items = candidate.get(key)
        if isinstance(items, list) and len(items) > limit:
            candidate[key] = items[:limit]
            candidate[f"{key}_truncated"] = True
    if len(json_bytes(candidate, pretty=False)) <= MAX_NEXT_ACTION_BYTES:
        return candidate
    candidate.pop("command", None)
    candidate.pop("preserve", None)
    candidate.pop("required_inputs", None)
    if len(json_bytes(candidate, pretty=False)) <= MAX_NEXT_ACTION_BYTES:
        return candidate
    minimal = {
        "schema_version": "gorden.next_action.v1",
        "status": candidate.get("status", "blocked"),
        "action": candidate.get("action", "inspect_state"),
        "stage": candidate.get("stage"),
        "pages": candidate.get("pages", [])[:8],
        "blockers": ["details_in_state_v1"],
        "forbid": ["overwrite_source", "auto_final_merge"],
    }
    if len(json_bytes(minimal, pretty=False)) > MAX_NEXT_ACTION_BYTES:
        raise CoreError("next_action_compaction_failed", "could not fit next_action in 2048 bytes")
    return minimal


def write_next_action(run_root: Path, value: dict[str, Any]) -> Path:
    compact = compact_next_action(value)
    payload = json_bytes(compact, pretty=False)
    if len(payload) > MAX_NEXT_ACTION_BYTES:
        raise CoreError("next_action_too_large", "next_action exceeds 2048 bytes")
    path = state_dir(run_root, create=True) / "next_action.json"
    atomic_write_bytes(path, payload)
    return path
