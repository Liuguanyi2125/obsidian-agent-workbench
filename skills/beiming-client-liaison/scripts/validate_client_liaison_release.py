#!/usr/bin/env python3
"""Validate corpus, cross-fold, blind-test and skill-hash evidence for release."""

from __future__ import annotations

import argparse
import csv
import importlib.util
import shutil
import tempfile
import zipfile
from collections import Counter
from datetime import datetime
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be object: {path}")
    return value


def artifact_ok(record: Any) -> tuple[bool, Path | None]:
    if not isinstance(record, dict):
        return False, None
    path_value = record.get("path")
    declared = record.get("sha256")
    if not isinstance(path_value, str) or not isinstance(declared, str):
        return False, None
    path = Path(path_value)
    if not path.is_file() or re.fullmatch(r"[0-9a-f]{64}", declared) is None:
        return False, path
    return sha256(path) == declared, path


def beiming_bridge_sha256(path: Path) -> str:
    """Bind BeiMing table cells, independent of other skills and row padding/order."""
    rows: list[list[str]] = []
    names: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        parts = line.split("|")
        name = parts[1].strip()
        # Detect formatted BeiMing identifiers, then reject noncanonical names below.
        # A different namespace such as thirdparty-beiming-helper remains unrelated.
        if re.search(r"(?<![A-Za-z0-9_-])beiming-", name) is None:
            continue
        cells = [cell.strip() for cell in parts[1:-1]]
        if (
            not line.endswith("|")
            or len(cells) != 5
            or not all(cells)
            or re.fullmatch(r"beiming-[a-z0-9-]+", name) is None
            or name in names
        ):
            raise ValueError(f"Invalid or duplicate BeiMing bridge row: {name}")
        names.add(name)
        rows.append(cells)
    if not rows:
        raise ValueError("Bridge map has no BeiMing rows")
    canonical = json.dumps(sorted(rows), ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def skill_artifact_ok(record: Any) -> bool:
    """Only the shared bridge map supports scoped binding; default is full-file SHA."""
    if not isinstance(record, dict):
        return False
    if "scope" not in record:
        return artifact_ok(record)[0]
    if record["scope"] != "beiming_bridge_rows_v1":
        return False
    path_value, declared = record.get("path"), record.get("sha256")
    if (
        not isinstance(path_value, str)
        or not isinstance(declared, str)
        or re.fullmatch(r"[0-9a-f]{64}", declared) is None
    ):
        return False
    path = Path(path_value)
    if path.name != "skill-bridge-map.md" or not path.is_file():
        return False
    try:
        return beiming_bridge_sha256(path) == declared
    except (OSError, UnicodeError, ValueError):
        return False


def validate_v1(manifest: dict[str, Any]) -> dict[str, Any]:
    reasons: list[str] = []
    gates = {
        "CORPUS_SOURCE_FIT": "PASS",
        "EVIDENCE_BINDING_FIT": "PASS",
        "AGREEMENT_FIT": "PASS",
        "FIVE_FOLD_FIT": "PASS",
        "BLIND_FIT": "PASS",
        "LEAKAGE_FIT": "PASS",
        "SKILL_BINDING_FIT": "PASS",
        "RULE_BINDING_FIT": "PASS",
    }

    if manifest.get("schema_version") != 1:
        gates["EVIDENCE_BINDING_FIT"] = "FAIL"
        reasons.append("EVIDENCE_BINDING_FIT_FAIL_SCHEMA")

    source = manifest.get("source_corpus", {})
    source_ok, _ = artifact_ok(source)
    counts_ok = (
        isinstance(source, dict)
        and int(source.get("direct_transcripts", 0) or 0) >= 63
        and 45 <= int(source.get("project_clusters", 0) or 0) <= 47
        and int(source.get("representative_cases", 0) or 0) >= 12
        and int(source.get("question_events", 0) or 0) >= 2991
    )
    if not source_ok or not counts_ok:
        gates["CORPUS_SOURCE_FIT"] = "FAIL"
        reasons.append("CORPUS_SOURCE_FIT_FAIL")

    artifact_paths: dict[str, Path] = {}
    for group_name in ("frozen_artifacts", "reports"):
        group = manifest.get(group_name, {})
        if not isinstance(group, dict):
            gates["EVIDENCE_BINDING_FIT"] = "FAIL"
            reasons.append("EVIDENCE_BINDING_FIT_FAIL")
            continue
        for name, record in group.items():
            valid, path = artifact_ok(record)
            if not valid or path is None:
                gates["EVIDENCE_BINDING_FIT"] = "FAIL"
                if "EVIDENCE_BINDING_FIT_FAIL" not in reasons:
                    reasons.append("EVIDENCE_BINDING_FIT_FAIL")
            else:
                artifact_paths[f"{group_name}.{name}"] = path

    skill_records = manifest.get("skill_files", [])
    if not isinstance(skill_records, list) or not skill_records or any(
        not skill_artifact_ok(record) for record in skill_records
    ):
        gates["SKILL_BINDING_FIT"] = "FAIL"
        reasons.append("SKILL_BINDING_FIT_FAIL")

    corpus_rule_records = manifest.get("corpus_rule_files", [])
    corpus_rule_map: dict[str, str] = {}
    if isinstance(corpus_rule_records, list):
        for record in corpus_rule_records:
            valid, path = artifact_ok(record)
            if valid and path is not None:
                corpus_rule_map[str(path)] = str(record["sha256"])
    if not corpus_rule_map or len(corpus_rule_map) != len(corpus_rule_records):
        gates["RULE_BINDING_FIT"] = "FAIL"
        reasons.append("RULE_BINDING_FIT_FAIL")

    thresholds = manifest.get("thresholds", {})
    agreement: dict[str, Any] = {}
    try:
        agreement = load_json(artifact_paths["reports.agreement"])
        agreement_ok = (
            agreement.get("gates", {}).get("route_pass") is True
            and agreement.get("gates", {}).get("phone_projection_pass") is True
            and agreement.get("gates", {}).get("evidence_obligation_pass") is True
            and float(agreement["agreement"]["unknown_route"]["cohen_kappa"])
            >= float(thresholds["route_kappa_min"])
            and float(agreement["agreement"]["phone_projection"]["cohen_kappa"])
            >= float(thresholds["phone_projection_kappa_min"])
            and float(agreement["agreement"]["evidence_obligation"]["cohen_kappa"])
            >= float(thresholds["evidence_obligation_kappa_min"])
        )
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError):
        agreement_ok = False
    if not agreement_ok:
        gates["AGREEMENT_FIT"] = "FAIL"
        reasons.append("AGREEMENT_FIT_FAIL")

    leakage: dict[str, Any] = {}
    try:
        five_fold = load_json(artifact_paths["reports.five_fold"])
        folds = five_fold.get("folds", [])
        fold_recall_min = float(thresholds["every_fold_recall_min"])
        fold_irrelevant_max = float(thresholds["every_fold_irrelevant_rate_max"])
        five_fold_ok = (
            isinstance(folds, list)
            and len(folds) == 5
            and all(
                row.get("passed") is True
                and float(row.get("key_recall", 0)) >= fold_recall_min
                and float(row.get("irrelevant_rate", 1)) <= fold_irrelevant_max
                for row in folds
            )
            and five_fold.get("overall", {}).get("passed") is True
        )
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError):
        five_fold_ok = False
    if not five_fold_ok:
        gates["FIVE_FOLD_FIT"] = "FAIL"
        reasons.append("FIVE_FOLD_FIT_FAIL")

    try:
        blind = load_json(artifact_paths["reports.blind"])
        cases = blind.get("cases", [])
        validator_sha = manifest.get("current_validator_sha256")
        blind_ok = (
            isinstance(validator_sha, str)
            and re.fullmatch(r"[0-9a-f]{64}", validator_sha) is not None
            and blind.get("current_validator_sha256") == validator_sha
            and blind.get("case_count") == int(thresholds["blind_case_count"])
            and isinstance(cases, list)
            and len(cases) == int(thresholds["blind_case_count"])
            and all(row.get("validator_status") == "PASS" for row in cases)
        )
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError):
        blind_ok = False
    if not blind_ok:
        gates["BLIND_FIT"] = "FAIL"
        reasons.append("BLIND_FIT_FAIL")

    try:
        leakage = load_json(artifact_paths["reports.leakage"])
        leakage_ok = (
            leakage.get("status") == "PASS"
            and int(leakage.get("matches_ge80_non_generic", 1)) == 0
            and leakage.get("phone_pattern") is False
        )
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError):
        leakage_ok = False
    if not leakage_ok:
        gates["LEAKAGE_FIT"] = "FAIL"
        reasons.append("LEAKAGE_FIT_FAIL")

    agreement_rule_files = agreement.get("rule_files", {}) if isinstance(agreement, dict) else {}
    leakage_rule_files = leakage.get("files", {}) if isinstance(leakage, dict) else {}
    if agreement_rule_files != corpus_rule_map or leakage_rule_files != corpus_rule_map:
        gates["RULE_BINDING_FIT"] = "FAIL"
        if "RULE_BINDING_FIT_FAIL" not in reasons:
            reasons.append("RULE_BINDING_FIT_FAIL")

    status = "PASS" if not reasons else "FAIL"
    return {"status": status, "gates": gates, "reasons": reasons}


MINIMUM_THRESHOLDS = {
    "route_kappa_min": 0.8, "phone_projection_kappa_min": 0.8,
    "evidence_obligation_kappa_min": 0.7, "every_fold_recall_min": 0.9,
    "every_fold_irrelevant_rate_max": 0.1, "blind_case_count": 6,
}
HISTORICAL_MANIFEST_SHA256 = "588efeeba2a003ada1755e399f4a0082a901f3193dd1d969d453135c344a724b"
HISTORICAL_AUX_SHA256 = {
    "source_manifest": "bc070cb4754cbda5ace976608b8137c5209e4c9059a83aa34741bfecb8e798ae",
    "clusters": "661d3ad3599cf9b08c72ab1bf7f7263f7853280efb87f4bfc098caa4e7dc5b4d",
    "key": "1c091aa7da259b99589ba20e1bb91bb135fa9026a72da5fbad920b97d44c6916",
    "second_coder": "a8172d97f8848e6e2640d80b1dae6fe5c029a0a95e008d64721ea6090ccd8884",
    "input_packets": "4fba5e9f2452eb98a1ee910fc5d256b2a8822e90627b1d2c4a2ddcfbbccd725d",
}
# Immutable historical implementation, used only for candidate filtering replay.
# The production validator never executes a caller-supplied replacement kernel.
KERNEL_SHA256 = {
    "evaluate_round5_full.py": "3f0bb2c57a56225a6bbb88da86c9f01e924fff2554358b96f8b4e4505772c10f",
    "build_round5_route_review_sample.py": "4a83a53b36c9e11fcadd691d9c83dd8d1ce35eb3cffec446da293d63b1c69e91",
    "evaluate_question_profiles_round3.py": "9dc6b02615d34013c508e852e821ede32d91b6c92b2d901a7d3a70d48c2765a6",
    "evaluate_question_profiles.py": "d2e35f722026a8aae7c93d8b1369aa86c02c0b7482069036d83af52c62920577",
    "build_client_liaison_corpus.py": "7776291475f454abb9f12d5b9896b7c420c94f06a42c8924aea8de4f606a0060",
    "analyze_round4_route_agreement.py": "6a7a1177718e9634a56779db29815aad722d5510b82b9495db2933799df5a200",
}
REQUIRED_RULE_NAMES = {
    "SKILL.md", "client-liaison-contract.md", "client-liaison-question-profiles.md",
    "validate_client_liaison.py", "client-message-minimal-intake.md",
    "commercial-finance-first-contract.md", "formal-engineering-writing-contract.md",
    "master-regression-contract.md", "mode-contracts.md", "evidence-boundaries.md",
}


def require(condition: Any, message: str) -> None:
    if not condition:
        raise ValueError(message)


def bound(record: Any) -> Path:
    ok, path = artifact_ok(record)
    require(ok and path is not None and path.is_absolute(), "artifact path/SHA mismatch")
    return path  # type: ignore[return-value]


def ref(record: dict[str, Any]) -> dict[str, str]:
    return {"path": record["path"], "sha256": record["sha256"]}


def rule_map(records: Any) -> dict[str, str]:
    require(isinstance(records, list) and bool(records), "missing rule records")
    result = {str(bound(row)): row["sha256"] for row in records}
    require(len(result) == len(records), "duplicate rule paths")
    return result


def csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def jsonl_rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_module(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "module cannot load")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def fixed_kernel(records: Any) -> Any:
    paths = {bound(row).name: bound(row) for row in records}
    require(set(paths) == set(KERNEL_SHA256) and len(paths) == len(records), "kernel closure incomplete")
    require(all(sha256(path) == KERNEL_SHA256[name] for name, path in paths.items()), "fixed kernel drift")
    module = load_module(paths["evaluate_round5_full.py"], "liaison_qualification_fixed_kernel")
    actual = [module.R5_BUILD, module.R4_AGREE, module.R5.R3_PATH,
              module.R5.R3.ROUND2_SCRIPT, module.R5.R3.R2.BUILDER_PATH]
    require(all(paths[path.name] == path for path in actual), "kernel imported path drift")
    return module


def reconstruct_five_fold(module: Any, source: Path, historical: dict[str, Any], report: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    # full_stage writes only inside this temporary tree; historical reports remain byte untouched.
    with tempfile.TemporaryDirectory(prefix="liaison-filter-replay-") as directory:
        root = Path(directory)
        (root / "evaluation").mkdir()
        (root / "corpus").mkdir()
        for record in historical["frozen_artifacts"].values():
            path = bound(record)
            shutil.copyfile(path, root / "evaluation" / path.name)
        shutil.copyfile(bound(report["input_packets"]), root / "evaluation" / "input-only-case-packets.jsonl")
        shutil.copyfile(bound(historical["source_manifest"]), root / "corpus" / "source-manifest.csv")
        old_root, old_source = module.ROOT, module.SOURCE
        try:
            module.ROOT, module.SOURCE = root / "evaluation", source
            result, _ = module.full_stage()
            rows = csv_rows(root / "evaluation" / "round5-all-candidate-events.csv")
        finally:
            module.ROOT, module.SOURCE = old_root, old_source
    return result, rows


def recompute_leakage(module: Any, source: Path, rules: dict[str, str]) -> dict[str, Any]:
    direct = {}
    with zipfile.ZipFile(source) as archive:
        for member in archive.infolist():
            blob = archive.read(member)
            direct[hashlib.sha256(blob).hexdigest()] = module.R5.R3.R2.B.extract_docx_text(blob)
    texts = {path: Path(path).read_text(encoding="utf-8") for path in rules}
    matches = module.R5.R3.R2.exact_contiguous_matches(texts, direct)
    actionable = [row for row in matches if int(row["length"]) >= 80 and not row["generic_common_phrase"]]
    phone = bool(re.search(r"(?<!\d)1[3-9]\d(?:[ _-]?\d){8}(?!\d)", "\n".join(texts.values())))
    return {"source_transcripts": len(direct), "matches_ge80_non_generic": len(actionable),
            "phone_pattern": phone, "status": "FAIL" if actionable or phone else "PASS"}


def timestamp(value: Any) -> datetime:
    require(isinstance(value, str), "missing timestamp")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(result.tzinfo is not None, "timestamp must include zone")
    return result


TELEPHONE_MODES = {"normal_pre_call", "urgent_call", "post_call", "follow_up_call"}


def validate_v2(manifest: dict[str, Any]) -> dict[str, Any]:
    """Schema 2 requires an unchanged telephone core. Schema 3 adds one audited revision path:
    each changed core file must be listed with its qualified historical bytes, the impact audit
    must judge the revision, and current blind cases must exercise every affected mode."""
    version = manifest.get("schema_version")
    gate_names = ["CORPUS_SOURCE_FIT", "HISTORICAL_EVIDENCE_FIT", "SEMANTIC_IMPACT_FIT",
                  "AGREEMENT_FIT", "FIVE_FOLD_FIT", "LEAKAGE_FIT", "CURRENT_GENERATION_FIT",
                  "CURRENT_BUSINESS_REVIEW_FIT", "CURRENT_MACHINE_FIT", "SKILL_BINDING_FIT", "RULE_BINDING_FIT"]
    gates = {name: "PASS" for name in gate_names}
    reasons: list[str] = []
    context: dict[str, Any] = {}

    def check(gate: str, operation: Any) -> None:
        try:
            operation()
        except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile, ZeroDivisionError) as exc:
            gates[gate] = "FAIL"
            reasons.append(f"{gate}_FAIL: {exc}")

    def historical_check() -> None:
        require(manifest.get("qualification_scope") == "skill_only" and manifest.get("release_eligible") is False,
                "qualification cannot authorize customer release")
        h = manifest["historical"]
        require(h["manifest"]["sha256"] == HISTORICAL_MANIFEST_SHA256, "historical manifest resealed")
        old = load_json(bound(h["manifest"]))
        require(old["schema_version"] == 1, "historical manifest must retain schema1")
        require(h["reports"] == old["reports"], "historical reports repackaged or removed")
        require(h["frozen_artifacts"] == old["frozen_artifacts"], "historical CSV references changed")
        for group in (h["reports"], h["frozen_artifacts"]):
            for record in group.values():
                bound(record)
        require(sha256(bound(h["skill_snapshot"])) == old["corpus_rule_files"][0]["sha256"], "old Skill snapshot mismatch")
        thresholds = manifest["thresholds"]
        for key, floor in MINIMUM_THRESHOLDS.items():
            prior = old["thresholds"][key]
            value = thresholds[key]
            require(float(value) <= min(float(prior), floor) if key.endswith("rate_max") else float(value) >= max(float(prior), floor), "threshold lowered: " + key)
        for name in ("source_manifest", "clusters", "key", "second_coder", "input_packets"):
            bound(h[name])
            require(h[name]["sha256"] == HISTORICAL_AUX_SHA256[name], "historical auxiliary artifact resealed: " + name)
        agreement = load_json(bound(old["reports"]["agreement"]))
        require(h["key"]["sha256"] == agreement["key_sha256"] and h["second_coder"]["sha256"] == agreement["second_coder_sha256"], "old independent coding SHA mismatch")
        context.update(historical=h, old=old)

    check("HISTORICAL_EVIDENCE_FIT", historical_check)

    def binding_check() -> None:
        rules = rule_map(manifest["current_rule_files"])
        require(REQUIRED_RULE_NAMES <= {Path(path).name for path in rules}, "current rules closure incomplete")
        require(Path(next(path for path in rules if Path(path).name == "SKILL.md")).parent.name == "beiming-client-liaison", "current Skill path mismatch")
        corpus = rule_map(manifest["corpus_rule_files"])
        require(len(corpus) == 3 and {Path(path).name for path in corpus} == {"SKILL.md", "client-liaison-contract.md", "client-liaison-question-profiles.md"}, "current corpus rules must contain three files")
        require(all(rules.get(path) == digest for path, digest in corpus.items()), "corpus/current rule drift")
        validator_path = bound(manifest["current_validator"])
        require(validator_path.name == "validate_client_liaison.py" and rules.get(str(validator_path)) == manifest["current_validator"]["sha256"], "packet validator binding drift")
        context.update(rules=rules, corpus_rules=corpus)

    check("RULE_BINDING_FIT", binding_check)

    def skill_check() -> None:
        records = manifest["skill_files"]
        require(records and all(skill_artifact_ok(row) for row in records), "Skill closure SHA mismatch")
        bindings = {row["path"]: row["sha256"] for row in records}
        require(all(bindings.get(path) == digest for path, digest in context["rules"].items()), "rules absent from Skill closure")

    check("SKILL_BINDING_FIT", skill_check)

    def source_check() -> None:
        source_record = manifest["source_corpus"]
        source = bound(source_record)
        require(source_record["package_kind"] == "recovered_primary63", "new ZIP must not claim original archive")
        identity = load_json(bound(manifest["source_identity"]))
        h, old = context["historical"], context["old"]
        require(identity["new_source_package"] == ref(source_record) and identity["historical_archive"] == old["source_corpus"], "source reference drift")
        require(identity["historical_source_manifest"] == h["source_manifest"], "source manifest path/SHA drift")
        require(identity["full_historical_archive_equivalent"] is False and identity["release_eligible"] is False, "recovered package overclaims identity")
        original_rows = csv_rows(bound(h["source_manifest"]))
        primary = {index + 2: row for index, row in enumerate(original_rows) if row["validity"] == "PASS_PRIMARY"}
        require(len(primary) == 63 and len({row["member_sha256"] for row in primary.values()}) == 63, "historical PRIMARY count mismatch")
        members = identity["members"]
        require(len(members) == 63 and len({row["member_path"] for row in members}) == 63, "identity members duplicated/missing")
        require({row["historical_source_manifest_row"] for row in members} == set(primary), "member row identity mismatch")
        with zipfile.ZipFile(source) as archive:
            require(len(archive.infolist()) == 63 and len(set(archive.namelist())) == 63 and set(archive.namelist()) == {row["member_path"] for row in members}, "ZIP members mismatch")
            for row in members:
                old_row = primary[row["historical_source_manifest_row"]]
                for field in ("member_anon", "member_sha256", "project_cluster_id", "round", "validity"):
                    require(row[field] == old_row[field], "source member identity mismatch: " + field)
                blob = archive.read(row["member_path"])
                require(hashlib.sha256(blob).hexdigest() == row["member_sha256"] and len(blob) == int(old_row["size_bytes"]) == row["size_bytes"], "ZIP member bytes mismatch")
                # Also detects source-local-path substitution after an identity manifest was resealed.
                local = Path(row["source_local_path"])
                require(local.is_absolute() and local.is_file() and sha256(local) == row["member_sha256"], "source local path drift")
                member_path = Path(row["member_path"])
                require(not member_path.is_absolute() and ".." not in member_path.parts
                        and local.as_posix().endswith("/" + member_path.as_posix()), "recovered ZIP/local member path mismatch")
        clusters = csv_rows(bound(h["clusters"]))
        events = csv_rows(bound(h["frozen_artifacts"]["events"]))
        folds = csv_rows(bound(h["frozen_artifacts"]["fold_assignments"]))
        ids = {row["project_cluster_id"] for row in clusters}
        require(len(clusters) == len(ids) == 45 and sum(row["representative_12"] == "yes" for row in clusters) == 12 and len(events) == 2991, "actual corpus counts mismatch")
        require({row["case_id"] for row in events} == ids and len(folds) == 45 and {row["case_id"] for row in folds} == ids and Counter(row["fold"] for row in folds) == {f"fold_{i}": 9 for i in range(1, 6)}, "actual fold case alignment mismatch")
        for key, value in {"direct_transcripts": 63, "project_clusters": 45, "representative_cases": 12, "question_events": 2991}.items():
            require(source_record[key] == identity["counts_observed"][key] == value, "declared counts differ from bytes")
        context.update(source=source, identity=identity)

    check("CORPUS_SOURCE_FIT", source_check)

    def impact_check() -> None:
        audit = load_json(bound(manifest["evidence"]["impact_audit"]))
        h, old = context["historical"], context["old"]
        require(audit["historical_release_manifest"] == h["manifest"] and audit["historical_skill_snapshot"] == h["skill_snapshot"] and audit["source_identity_manifest"] == manifest["source_identity"], "impact input references drift")
        require(rule_map(audit["current_rule_files"]) == context["rules"], "impact current rule closure drift")
        independent = audit["independent_authoring"]
        require(audit["author"] == independent["author_agent"] and independent["current_generation_performed"] is False, "impact author independence missing")
        flags = audit["scope_classification"]
        require(flags["historical_phone_semantics_retained"] is True and flags["all_changes_no_impact"] is False and flags["new_routing_and_generation_covered_by_historical_agreement"] is False and flags["new_routing_and_generation_covered_by_historical_five_fold"] is False, "historical scope falsely promoted")
        require(any(row["scope"] == "existing phone candidate routing/filtering" and row["historical_evidence_applicable"] is True and row.get("judgment") and row.get("limit") for row in audit["semantic_judgments"]), "independent core semantics proof missing")
        before = bound(h["skill_snapshot"]).read_text(encoding="utf-8")
        current = next(Path(path) for path in context["corpus_rules"] if Path(path).name == "SKILL.md").read_text(encoding="utf-8")
        require(before[before.index("## 启动"):] == current[current.index("## 启动"):], "telephone_core changed")
        old_map = {row["path"]: row["sha256"] for row in old["corpus_rule_files"]}
        if version == 3:
            core_lineage_v3(audit, old_map, old)
        else:
            for path, digest in context["corpus_rules"].items():
                if Path(path).name != "SKILL.md":
                    require(old_map.get(path) == digest, "old telephone rules changed")
            require(manifest["current_validator"]["sha256"] == old["current_validator_sha256"], "old packet validator changed")
        context["audit"] = audit

    def core_lineage_v3(audit: dict[str, Any], old_map: dict[str, str], old: dict[str, Any]) -> None:
        revision = manifest["telephone_core_revision"]
        require(isinstance(revision.get("revision_id"), str) and revision["revision_id"].strip()
                and isinstance(revision.get("reason"), str) and revision["reason"].strip(), "revision identity missing")
        modes = revision.get("affected_modes")
        require(isinstance(modes, list) and modes and set(modes) <= TELEPHONE_MODES, "revision affected modes invalid")
        validator_path = manifest["current_validator"]["path"]
        current_core = {path: digest for path, digest in context["corpus_rules"].items() if Path(path).name != "SKILL.md"}
        current_core[validator_path] = manifest["current_validator"]["sha256"]
        historical_core = {path: old_map.get(path) for path in current_core}
        historical_core[validator_path] = old["current_validator_sha256"]
        changed: dict[str, Any] = {}
        for row in revision.get("changed_files", []):
            path = row["path"]
            require(path in current_core and path not in changed, "revision lists non-core or duplicate file")
            bound(row["before_snapshot"])
            require(row["before_snapshot"]["sha256"] == historical_core[path], "revision before-snapshot is not the qualified historical bytes")
            require(row["after_sha256"] == current_core[path] and current_core[path] != historical_core[path], "revision after SHA mismatch or file unchanged")
            changed[path] = row
        require(changed, "schema 3 revision lists no changed core file")
        for path, digest in current_core.items():
            if path not in changed:
                require(digest == historical_core[path], "unlisted telephone core change")
        require(audit["scope_classification"].get("telephone_core_revised") is True
                and audit.get("telephone_core_revision_id") == revision["revision_id"]
                and audit.get("telephone_core_revision_affected_modes") == modes, "impact audit does not cover the revision")
        require(any(row.get("scope") == "telephone core revision" and row.get("historical_evidence_applicable") is False
                    and row.get("judgment") and row.get("tests_required") for row in audit["semantic_judgments"]),
                "revision semantic judgment missing")
        context["revision"] = revision

    check("SEMANTIC_IMPACT_FIT", impact_check)

    def agreement_check() -> None:
        h = context["historical"]
        replay = load_json(bound(manifest["evidence"]["agreement_replay"]))
        require(replay["historical_scope_replay"] is True and replay["current_new_independent_coding"] is False and replay["release_eligible"] is False, "historical-only coding promoted to current")
        require(replay["inputs"] == [h["key"], h["second_coder"], h["reports"]["agreement"]], "agreement replay inputs drift")
        left = {row["review_id"]: row for row in jsonl_rows(bound(h["key"]))}
        right = {row["review_id"]: row for row in jsonl_rows(bound(h["second_coder"]))}
        require(len(left) == len(right) == 510 and set(left) == set(right), "historical coding case identity mismatch")
        for field, threshold in [("unknown_route", "route_kappa_min"), ("phone_projection", "phone_projection_kappa_min"), ("evidence_obligation", "evidence_obligation_kappa_min")]:
            a, b = [left[key][field] for key in left], [right[key][field] for key in left]
            observed = sum(x == y for x, y in zip(a, b)) / 510
            ca, cb = Counter(a), Counter(b)
            expected = sum(ca[key] * cb[key] for key in ca.keys() | cb.keys()) / (510 * 510)
            kappa = round((observed - expected) / (1 - expected) if expected < 1 else 1.0, 6)
            require(replay["metrics"][field]["count"] == 510 and replay["metrics"][field]["cohen_kappa"] == kappa and kappa >= manifest["thresholds"][threshold], "agreement recount/threshold mismatch")
        require(context["audit"]["scope_classification"]["historical_phone_semantics_retained"] is True, "agreement scope not justified")

    check("AGREEMENT_FIT", agreement_check)

    def current_report(name: str) -> dict[str, Any]:
        record = manifest["evidence"][name]
        report = load_json(bound(record))
        expected = context["corpus_rules"] if name in {"five_fold", "leakage"} else context["rules"]
        require(report["current_rule_files"] == expected, "current report rule closure drift")
        if "qualification_rule_closure" in report:
            require(report["qualification_rule_closure"] == context["rules"], "qualification rule closure drift")
        require(ref(record) not in [ref(row) for row in context["historical"]["reports"].values()], "historical report relabeled current")
        return report

    def five_check() -> None:
        report = current_report("five_fold")
        require(report["run_kind"] == "current_reconstruction_filter_replay" and report["generation_claim"] is False and report["evaluation_scope"] == "candidate question dynamic filtering and routing; not end-to-end question generation", "filter replay overclaims generation")
        require(report["source_corpus"] == ref(manifest["source_corpus"]) and report["frozen_artifacts"] == context["historical"]["frozen_artifacts"], "five-fold source/input drift")
        require(report["input_packets"] == context["historical"]["input_packets"], "initial input packet path/SHA drift")
        candidates = bound(report["candidates"])
        module = fixed_kernel(report["kernel_files"])
        actual, rows = reconstruct_five_fold(module, context["source"], context["historical"], report)
        require(csv_rows(candidates) == rows and len(rows) == 2991, "candidate reconstruction mismatch")
        require(report["folds"] == actual["folds"] and report["overall"] == actual["overall"], "five-fold metric/replay mismatch")
        require(len(report["folds"]) == 5 and all(row["passed"] and row["key_recall"] >= manifest["thresholds"]["every_fold_recall_min"] and row["irrelevant_rate"] <= manifest["thresholds"]["every_fold_irrelevant_rate_max"] for row in report["folds"]) and report["overall"]["passed"], "five-fold below threshold")
        context["kernel"] = module

    check("FIVE_FOLD_FIT", five_check)

    def leakage_check() -> None:
        report = current_report("leakage")
        require(report["run_kind"] == "current_primary63_leakage_scan" and report["source_corpus"] == ref(manifest["source_corpus"]) and report["files"] == context["corpus_rules"], "leakage input/rule drift")
        module = fixed_kernel(report["kernel_files"])
        actual = recompute_leakage(module, context["source"], context["corpus_rules"])
        require(all(report[key] == value for key, value in actual.items()) and actual["status"] == "PASS", "current leakage scan mismatch/fail")

    check("LEAKAGE_FIT", leakage_check)

    def generation_check() -> None:
        freeze_ref = manifest["evidence"]["input_freeze"]
        freeze = load_json(bound(freeze_ref))
        require(freeze["stage"] == "rawinputs_frozen_before_any_candidate_generation" and freeze["case_count"] == 9 and len(freeze["inputs"]) == 9 and 9 >= manifest["thresholds"]["blind_case_count"], "nine frozen inputs missing/below threshold")
        require(all(context["rules"].get(path) == digest for path, digest in freeze["current_rule_files"].items()), "freeze rules drift")
        inputs = {row["case_id"]: row for row in freeze["inputs"]}
        require(len(inputs) == 9, "duplicate frozen inputs")
        for row in inputs.values():
            bound(row)
        generation = current_report("generation")
        require(generation["empty_history"] is True and generation["author"] and generation["author"] != context["audit"]["author"] and generation["input_freeze"] == freeze_ref, "generation independence/input freeze missing")
        require(timestamp(generation["generated_at"]) >= timestamp(freeze["frozen_at"]), "generation predates freeze")
        cases = {row["case_id"]: row for row in generation["cases"]}
        require(len(generation["cases"]) == len(cases) == 9 and set(cases) == set(inputs), "current cases removed/missing/duplicated")
        require({row["kind"] for row in cases.values()} == {"phone_packet", "research_pending", "short_text"}, "current behavior categories not covered")
        for case_id, row in cases.items():
            require(row["input"] == ref(inputs[case_id]), "case source path/SHA drift")
            bound(row["candidate"])
            require(ref(row["candidate"]) != ref(row["input"]), "input used as candidate")
        require(len({row["candidate"]["path"] for row in cases.values()}) == 9, "candidate files duplicated")
        if version == 3:
            # Each revised mode needs a ready packet; a necessarily failing pending case does not exercise the new pass paths.
            covered = {load_json(bound(row["candidate"])).get("mode") for row in cases.values() if row["kind"] == "phone_packet"}
            require(set(context["revision"]["affected_modes"]) <= covered, "revised telephone modes not exercised by ready current packets")
        context.update(generation=generation, cases=cases, inputs=inputs)

    check("CURRENT_GENERATION_FIT", generation_check)

    def review_check() -> None:
        review = current_report("business_review")
        generation = context["generation"]
        require(review["status"] == "PASS" and review["independent"] is True and review["author"] and review["author"] not in {generation["author"], context["audit"]["author"]}, "self-review or independent review missing")
        require(review["generation"] == manifest["evidence"]["generation"] and timestamp(review["reviewed_at"]) >= timestamp(generation["generated_at"]), "review generation/time drift")
        rows = {row["case_id"]: row for row in review["cases"]}
        require(len(review["cases"]) == len(rows) == 9 and set(rows) == set(context["cases"]), "business review cases missing")
        for case_id, case in context["cases"].items():
            row = rows[case_id]
            require(row["input_sha256"] == case["input"]["sha256"] and row["candidate_sha256"] == case["candidate"]["sha256"] and row["kind"] == case["kind"], "business review candidate binding drift")
            require(row["behavior_appropriate"] is True and isinstance(row["rationale"], str) and bool(row["rationale"].strip()), "business behavior inappropriate/unreviewed")

    check("CURRENT_BUSINESS_REVIEW_FIT", review_check)

    def machine_check() -> None:
        report = current_report("machine_validation")
        require(report["generation"] == manifest["evidence"]["generation"], "machine generation drift")
        rows = {row["case_id"]: row for row in report["cases"]}
        require(len(report["cases"]) == len(rows) == 9 and set(rows) == set(context["cases"]), "machine cases missing")
        packet_validator = load_module(bound(manifest["current_validator"]), "liaison_current_packet_validator")
        for case_id, case in context["cases"].items():
            row = rows[case_id]
            require(row["input_sha256"] == case["input"]["sha256"] and row["candidate_sha256"] == case["candidate"]["sha256"] and row["kind"] == case["kind"], "machine candidate binding drift")
            if case["kind"] == "short_text":
                require(row["status"] == "NOT_APPLICABLE" and row.get("reason"), "short text must disclose packet non-applicability")
            else:
                candidate = load_json(bound(case["candidate"]))
                actual = packet_validator.validate(candidate)
                require(row["actual_result"] == actual and row["status"] == actual["status"], "machine result not reproduced")
                if case["kind"] == "phone_packet":
                    require(actual["status"] == "PASS", "ready phone packet failed machine gate")
                else:
                    require(candidate.get("state") in {"research_pending", "blocked_professional"} and candidate.get("ready") is False and actual["status"] == "FAIL", "research/professional preparation must remain unready and disclose actual blocking")

    check("CURRENT_MACHINE_FIT", machine_check)
    return {"status": "PASS" if not reasons else "FAIL", "schema_version": version,
            "gates": gates, "reasons": reasons, "qualification_scope": "skill_only",
            "skill_qualified": not reasons, "release_eligible": False,
            "historical_scope": "510 sealed labels and unchanged telephone_core only" if version != 3 else
                                "510 sealed labels and telephone_core outside revision " + str(manifest.get("telephone_core_revision", {}).get("revision_id")),
            "five_fold_scope": "fixed candidate filtering implementation only; no generation claim"}


def validate(manifest: dict[str, Any]) -> dict[str, Any]:
    return validate_v2(manifest) if manifest.get("schema_version") in {2, 3} else validate_v1(manifest)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    try:
        manifest = load_json(args.manifest)
        report = validate(manifest)
        report["manifest_sha256"] = sha256(args.manifest)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        report = {"status": "FAIL", "gates": {}, "reasons": [f"INPUT_ERROR: {exc}"]}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
