#!/usr/bin/env python3
"""Behavior tests for the client-liaison corpus release gate."""

from __future__ import annotations

import hashlib
import importlib.util
import csv
import copy
import zipfile
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
VALIDATOR = HERE / "validate_client_liaison_release.py"
BEIMING_BRIDGE_ROWS = [
    [
        "beiming-client-liaison",
        "`skills/beiming-client-liaison`",
        "`~/.claude/skills/beiming-client-liaison`",
        "`~/.agents/skills/beiming-client-liaison`",
        "active",
    ],
    [
        "beiming-writing",
        "`skills/beiming-writing`",
        "`~/.claude/skills/beiming-writing`",
        "`~/.agents/skills/beiming-writing`",
        "active",
    ],
]


class ClientLiaisonReleaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory(prefix="liaison-release-")
        self.root = Path(self.tempdir.name)
        self.archive = self.write_bytes("corpus.zip", b"read-only-corpus")
        self.events = self.write_text("events.csv", "case_id,code\nC1,Q1\n")
        self.expected = self.write_text("expected.csv", "case_id,family\nC1,Q1\n")
        self.folds = self.write_text("folds.csv", "case_id,fold\nC1,fold_1\n")
        self.skill = self.write_text("SKILL.md", "skill body")
        self.agreement = self.write_json(
            "agreement.json",
            {
                "rule_files": {str(self.skill): self.sha(self.skill)},
                "gates": {
                    "route_pass": True,
                    "phone_projection_pass": True,
                    "evidence_obligation_pass": True,
                },
                "agreement": {
                    "unknown_route": {"cohen_kappa": 0.92},
                    "phone_projection": {"cohen_kappa": 1.0},
                    "evidence_obligation": {"cohen_kappa": 0.72},
                },
            },
        )
        self.five_fold = self.write_json(
            "five-fold.json",
            {
                "folds": [
                    {"fold": f"fold_{index}", "key_recall": 0.95, "irrelevant_rate": 0.05, "passed": True}
                    for index in range(1, 6)
                ],
                "overall": {"key_recall": 0.95, "irrelevant_rate": 0.05, "passed": True},
            },
        )
        self.leakage = self.write_json(
            "leakage.json",
            {"status": "PASS", "matches_ge80_non_generic": 0, "phone_pattern": False, "files": {str(self.skill): self.sha(self.skill)}},
        )
        self.blind = self.write_json(
            "blind.json",
            {
                "case_count": 6,
                "current_validator_sha256": "f" * 64,
                "cases": [{"case_id": f"B{index:02d}", "validator_status": "PASS"} for index in range(1, 7)],
            },
        )
        self.manifest_path = self.write_json("manifest.json", self.make_manifest())

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    @staticmethod
    def sha(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def write_text(self, name: str, text: str) -> Path:
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def write_bytes(self, name: str, data: bytes) -> Path:
        path = self.root / name
        path.write_bytes(data)
        return path

    def write_json(self, name: str, payload: dict) -> Path:
        return self.write_text(name, json.dumps(payload, ensure_ascii=False, indent=2))

    def artifact(self, path: Path) -> dict:
        return {"path": str(path), "sha256": self.sha(path)}

    def make_manifest(self) -> dict:
        return {
            "schema_version": 1,
            "release_id": "test-release",
            "source_corpus": {
                **self.artifact(self.archive),
                "direct_transcripts": 63,
                "project_clusters": 45,
                "representative_cases": 12,
                "question_events": 2991,
            },
            "thresholds": {
                "route_kappa_min": 0.8,
                "phone_projection_kappa_min": 0.8,
                "evidence_obligation_kappa_min": 0.7,
                "every_fold_recall_min": 0.9,
                "every_fold_irrelevant_rate_max": 0.1,
                "blind_case_count": 6,
            },
            "frozen_artifacts": {
                "events": self.artifact(self.events),
                "expected_families": self.artifact(self.expected),
                "fold_assignments": self.artifact(self.folds),
            },
            "reports": {
                "agreement": self.artifact(self.agreement),
                "five_fold": self.artifact(self.five_fold),
                "leakage": self.artifact(self.leakage),
                "blind": self.artifact(self.blind),
            },
            "current_validator_sha256": "f" * 64,
            "skill_files": [self.artifact(self.skill)],
            "corpus_rule_files": [self.artifact(self.skill)],
        }

    def run_validator(self) -> tuple[subprocess.CompletedProcess[str], dict]:
        result = subprocess.run(
            [sys.executable, str(VALIDATOR), "--manifest", str(self.manifest_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        try:
            report = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise AssertionError(result.stderr or result.stdout) from exc
        return result, report

    def rewrite_manifest(self, payload: dict) -> None:
        self.manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def bind_scoped_bridge(self) -> Path:
        # Expected cells are a hand-authored fixture, not parsed by the validator.
        rendered = "\n".join("| " + " | ".join(row) + " |" for row in BEIMING_BRIDGE_ROWS)
        bridge = self.write_text(
            "skill-bridge-map.md",
            "# Shared skill index\n\n"
            "| Skill | Source | Claude | Agents | Status |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| dbs | `skills/dbs` | `claude/dbs` | `agents/dbs` | active |\n"
            + rendered + "\n",
        )
        canonical = json.dumps(BEIMING_BRIDGE_ROWS, ensure_ascii=False, separators=(",", ":"))
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        manifest["skill_files"].append({
            "path": str(bridge),
            "scope": "beiming_bridge_rows_v1",
            "sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        })
        self.rewrite_manifest(manifest)
        return bridge

    def assert_release_passes(self) -> None:
        result, report = self.run_validator()
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(report["status"], "PASS")

    def assert_skill_binding_fails(self) -> None:
        result, report = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SKILL_BINDING_FIT_FAIL", report["reasons"])

    def test_unrelated_skill_index_edits_do_not_invalidate_release(self) -> None:
        bridge = self.bind_scoped_bridge()
        original = bridge.read_text(encoding="utf-8")
        self.assert_release_passes()
        variants = {
            "add": original + "| dbs-skill-maker | src | claude | agents | active |\n",
            "edit": original.replace("`skills/dbs`", "`skills/dbs-new`"),
            "remove": "\n".join(line for line in original.splitlines() if not line.startswith("| dbs |")),
            "foreign_namespace": original + "| thirdparty-beiming-helper | src | claude | agents | active |\n",
        }
        for label, text in variants.items():
            with self.subTest(change=label):
                bridge.write_text(text, encoding="utf-8")
                self.assert_release_passes()

    def test_beiming_index_changes_still_invalidate_release(self) -> None:
        bridge = self.bind_scoped_bridge()
        original = bridge.read_text(encoding="utf-8")
        liaison = next(line for line in original.splitlines() if line.startswith("| beiming-client-liaison |"))
        self.assert_release_passes()
        variants = {
            "source": original.replace("`skills/beiming-writing`", "`skills/wrong`"),
            "runtime": original.replace("`~/.agents/skills/beiming-writing`", "`~/.agents/skills/wrong`"),
            "status": original.replace("`~/.agents/skills/beiming-writing` | active", "`~/.agents/skills/beiming-writing` | retired"),
            "remove": original.replace(liaison + "\n", ""),
            "add": original + "| beiming-new | src | claude | agents | active |\n",
            "duplicate": original + liaison + "\n",
            "malformed": original.replace(liaison, "| beiming-client-liaison | missing columns |"),
        }
        for label, text in variants.items():
            with self.subTest(change=label):
                bridge.write_text(text, encoding="utf-8")
                self.assert_skill_binding_fails()

    def test_scoped_bridge_ignores_row_order_and_cell_padding(self) -> None:
        bridge = self.bind_scoped_bridge()
        rows = ["  |  " + "  |  ".join(row) + "  |  " for row in reversed(BEIMING_BRIDGE_ROWS)]
        bridge.write_text("\n".join(rows) + "\n", encoding="utf-8")
        self.assert_release_passes()

    def test_formatted_beiming_names_do_not_bypass_binding(self) -> None:
        bridge = self.bind_scoped_bridge()
        original = bridge.read_text(encoding="utf-8")
        for name in ("`beiming-writing`", "**beiming-writing**", "[beiming-writing](other.md)"):
            with self.subTest(name=name):
                bridge.write_text(original.replace("| beiming-writing |", f"| {name} |"), encoding="utf-8")
                self.assert_skill_binding_fails()

    def test_formatted_beiming_additions_are_not_ignored(self) -> None:
        bridge = self.bind_scoped_bridge()
        original = bridge.read_text(encoding="utf-8")
        for name in ("`beiming-new`", "**beiming-new**", "[beiming-new](other.md)"):
            with self.subTest(name=name):
                bridge.write_text(original + f"| {name} | src | claude | agents | active |\n", encoding="utf-8")
                self.assert_skill_binding_fails()

    def test_unknown_skill_binding_scope_is_rejected(self) -> None:
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        manifest["skill_files"][0]["scope"] = "unknown"
        self.rewrite_manifest(manifest)
        self.assert_skill_binding_fails()

    def test_bridge_scope_cannot_relax_other_skill_file_hashes(self) -> None:
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        manifest["skill_files"][0]["scope"] = "beiming_bridge_rows_v1"
        self.rewrite_manifest(manifest)
        self.assert_skill_binding_fails()

    def test_scoped_bridge_requires_beiming_rows_and_existing_file(self) -> None:
        bridge = self.bind_scoped_bridge()
        self.assert_release_passes()
        for text in ("", "| dbs | src | claude | agents | active |\n"):
            with self.subTest(content=text):
                bridge.write_text(text, encoding="utf-8")
                self.assert_skill_binding_fails()
        bridge.unlink()
        self.assert_skill_binding_fails()

    def test_unscoped_bridge_keeps_whole_file_hash_verification(self) -> None:
        bridge = self.write_text("skill-bridge-map.md", "legacy whole-file binding\n")
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        manifest["skill_files"].append(self.artifact(bridge))
        self.rewrite_manifest(manifest)
        self.assert_release_passes()
        bridge.write_text("changed unrelated row\n", encoding="utf-8")
        self.assert_skill_binding_fails()

    def test_scoped_bridge_does_not_fallback_to_whole_file_hash(self) -> None:
        bridge = self.bind_scoped_bridge()
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        manifest["skill_files"][-1]["sha256"] = self.sha(bridge)
        self.rewrite_manifest(manifest)
        self.assert_skill_binding_fails()

    def test_scoped_bridge_does_not_hide_core_skill_drift(self) -> None:
        self.bind_scoped_bridge()
        self.assert_release_passes()
        self.skill.write_text("changed core skill", encoding="utf-8")
        self.assert_skill_binding_fails()

    def test_complete_bound_release_evidence_passes(self) -> None:
        result, report = self.run_validator()
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(report["status"], "PASS")

    def test_fold_below_recall_threshold_fails(self) -> None:
        payload = json.loads(self.five_fold.read_text(encoding="utf-8"))
        payload["folds"][2]["key_recall"] = 0.89
        self.five_fold.write_text(json.dumps(payload), encoding="utf-8")
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        manifest["reports"]["five_fold"]["sha256"] = self.sha(self.five_fold)
        self.rewrite_manifest(manifest)
        result, report = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("FIVE_FOLD_FIT_FAIL", report["reasons"])

    def test_artifact_hash_drift_fails(self) -> None:
        self.skill.write_text("changed", encoding="utf-8")
        result, report = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SKILL_BINDING_FIT_FAIL", report["reasons"])

    def test_blind_case_count_below_six_fails(self) -> None:
        payload = json.loads(self.blind.read_text(encoding="utf-8"))
        payload["cases"] = payload["cases"][:5]
        payload["case_count"] = 5
        self.blind.write_text(json.dumps(payload), encoding="utf-8")
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        manifest["reports"]["blind"]["sha256"] = self.sha(self.blind)
        self.rewrite_manifest(manifest)
        result, report = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("BLIND_FIT_FAIL", report["reasons"])

    def test_embedded_rule_binding_drift_fails(self) -> None:
        payload = json.loads(self.agreement.read_text(encoding="utf-8"))
        payload["rule_files"][str(self.skill)] = "a" * 64
        self.agreement.write_text(json.dumps(payload), encoding="utf-8")
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        manifest["reports"]["agreement"]["sha256"] = self.sha(self.agreement)
        self.rewrite_manifest(manifest)
        result, report = self.run_validator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("RULE_BINDING_FIT_FAIL", report["reasons"])



class RevalidationV2SyntheticTests(unittest.TestCase):
    """Synthetic byte fixtures only; no private corpus or old evaluator is read.

    Source/member/CSV/review validation executes normally. Fixed historical replay
    execution is replaced by independently authored synthetic expected rows.
    This does not claim a real Skill qualification or a production kernel run.
    """
    sha = staticmethod(ClientLiaisonReleaseTests.sha)
    write_text = ClientLiaisonReleaseTests.write_text
    write_bytes = ClientLiaisonReleaseTests.write_bytes
    write_json = ClientLiaisonReleaseTests.write_json
    artifact = ClientLiaisonReleaseTests.artifact

    def write_csv(self, name, rows):
        path = self.root / name
        with path.open('w', encoding='utf-8-sig', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return path

    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory(prefix='synthetic-liaison-v2-')
        self.root = Path(self.tempdir.name)
        spec = importlib.util.spec_from_file_location('release_v2_synthetic', VALIDATOR)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.rule_paths = []
        for name in sorted(self.module.REQUIRED_RULE_NAMES):
            folder = self.root / 'beiming-client-liaison' if name == 'SKILL.md' else self.root
            folder.mkdir(exist_ok=True)
            text = 'synthetic\n## 启动\nretained telephone core\n' if name == 'SKILL.md' else 'synthetic rule ' + name
            if name == 'validate_client_liaison.py':
                text = "def validate(value):\n    return {'status': 'FAIL' if value.get('state') == 'research_pending' else 'PASS', 'reasons': []}\n"
            path = folder / name
            path.write_text(text)
            self.rule_paths.append(path)
        self.skill = next(p for p in self.rule_paths if p.name == 'SKILL.md')
        self.validator = next(p for p in self.rule_paths if p.name == 'validate_client_liaison.py')
        self.snapshot = self.write_bytes('historical-skill.txt', self.skill.read_bytes())
        old_core = [self.artifact(p) for p in self.rule_paths if p.name in {'SKILL.md', 'client-liaison-contract.md', 'client-liaison-question-profiles.md'}]
        self.original_validator_sha = self.sha(self.validator)
        self.revise_core_before_freeze()
        self.skill.write_text('new synthetic entry\n' + self.skill.read_text())
        self.rules = {str(p): self.sha(p) for p in self.rule_paths}
        self.core = {str(p): self.sha(p) for p in self.rule_paths if p.name in {'SKILL.md', 'client-liaison-contract.md', 'client-liaison-question-profiles.md'}}
        members, source_rows = [], []
        package = self.root / 'recovered-source.zip'
        with zipfile.ZipFile(package, 'w') as archive:
            for i in range(63):
                blob = f'SYNTHETIC INPUT MEMBER {i}'.encode()
                path = self.write_bytes(f'member-{i}.txt', blob)
                digest = self.sha(path)
                archive.write(path, path.name)
                row = {'member_anon': path.name, 'member_sha256': digest, 'project_cluster_id': f'C{i % 45}', 'round': 'R1', 'validity': 'PASS_PRIMARY', 'size_bytes': str(len(blob))}
                source_rows.append(row)
                members.append({**row, 'size_bytes': len(blob), 'member_path': path.name, 'source_local_path': str(path), 'historical_source_manifest_row': i + 2})
        source_manifest = self.write_csv('source.csv', source_rows)
        clusters = self.write_csv('clusters.csv', [{'project_cluster_id': f'C{i}', 'representative_12': 'yes' if i < 12 else 'no'} for i in range(45)])
        events = self.write_csv('events.csv', [{'case_id': f'C{i % 45}', 'question_code': 'Q1'} for i in range(2991)])
        expected = self.write_csv('expected.csv', [{'case_id': f'C{i}', 'question_family': 'Q1'} for i in range(45)])
        folds = self.write_csv('folds.csv', [{'case_id': f'C{i}', 'fold': f'fold_{i // 9 + 1}'} for i in range(45)])
        frozen = {'events': self.artifact(events), 'expected_families': self.artifact(expected), 'fold_assignments': self.artifact(folds)}
        labels = [{'review_id': f'R{i}', **{field: str(i % 2) for field in ['unknown_route', 'phone_projection', 'evidence_obligation']}} for i in range(510)]
        key = self.write_text('key.jsonl', '\n'.join(json.dumps(row) for row in labels))
        coder = self.write_bytes('coder.jsonl', key.read_bytes())
        old_reports = {name: self.artifact(self.write_json('old-' + name + '.json', {'synthetic': True})) for name in ['agreement', 'five_fold', 'leakage', 'blind', 'blind_generation', 'blind_review']}
        agreement = self.write_json('old-agreement.json', {'key_sha256': self.sha(key), 'second_coder_sha256': self.sha(coder)})
        old_reports['agreement'] = self.artifact(agreement)
        old_archive = {'path': str(self.root / 'absent-original-archive.zip'), 'sha256': 'a' * 64}
        old = {'schema_version': 1, 'source_corpus': old_archive, 'reports': old_reports, 'frozen_artifacts': frozen, 'thresholds': self.module.MINIMUM_THRESHOLDS.copy(), 'corpus_rule_files': old_core, 'current_validator_sha256': self.original_validator_sha}
        old_path = self.write_json('historical-manifest.json', old)
        counts = {'direct_transcripts': 63, 'project_clusters': 45, 'representative_cases': 12, 'question_events': 2991}
        source_record = {**self.artifact(package), **counts, 'package_kind': 'recovered_primary63'}
        identity = self.write_json('identity.json', {'new_source_package': self.artifact(package), 'historical_archive': old_archive, 'historical_source_manifest': self.artifact(source_manifest), 'full_historical_archive_equivalent': False, 'release_eligible': False, 'counts_observed': counts, 'members': members})
        initial = self.write_json('input-only-packets.json', {'synthetic': True})
        historical = {'manifest': self.artifact(old_path), 'skill_snapshot': self.artifact(self.snapshot), 'source_manifest': self.artifact(source_manifest), 'clusters': self.artifact(clusters), 'key': self.artifact(key), 'second_coder': self.artifact(coder), 'input_packets': self.artifact(initial), 'reports': old_reports, 'frozen_artifacts': frozen}
        # Unit-only anchors replace private historical bytes; production exposes no bypass.
        self.module.HISTORICAL_MANIFEST_SHA256 = self.sha(old_path)
        self.module.HISTORICAL_AUX_SHA256 = {name: historical[name]['sha256'] for name in self.module.HISTORICAL_AUX_SHA256}
        audit = self.write_json('impact.json', {'author': 'independent-impact', 'independent_authoring': {'author_agent': 'independent-impact', 'current_generation_performed': False}, 'historical_release_manifest': historical['manifest'], 'historical_skill_snapshot': historical['skill_snapshot'], 'source_identity_manifest': self.artifact(identity), 'current_rule_files': [self.artifact(p) for p in self.rule_paths], 'scope_classification': {'historical_phone_semantics_retained': True, 'all_changes_no_impact': False, 'new_routing_and_generation_covered_by_historical_agreement': False, 'new_routing_and_generation_covered_by_historical_five_fold': False}, 'semantic_judgments': [{'scope': 'existing phone candidate routing/filtering', 'historical_evidence_applicable': True, 'judgment': 'synthetic retained core judged unchanged', 'limit': 'synthetic historical scope only'}]})
        replay = self.write_json('replay.json', {'historical_scope_replay': True, 'current_new_independent_coding': False, 'release_eligible': False, 'inputs': [historical['key'], historical['second_coder'], old_reports['agreement']], 'metrics': {field: {'count': 510, 'cohen_kappa': 1.0} for field in ['unknown_route', 'phone_projection', 'evidence_obligation']}})
        self.reconstructed = [{'event_id': f'E{i}'} for i in range(2991)]
        candidates = self.write_csv('current-candidates.csv', self.reconstructed)
        self.fold_results = {'folds': [{'fold': f'fold_{i}', 'key_recall': 1.0, 'irrelevant_rate': 0.0, 'passed': True} for i in range(1, 6)], 'overall': {'passed': True}}
        five = self.write_json('five.json', {**self.fold_results, 'current_rule_files': self.core, 'run_kind': 'current_reconstruction_filter_replay', 'generation_claim': False, 'evaluation_scope': 'candidate question dynamic filtering and routing; not end-to-end question generation', 'source_corpus': self.artifact(package), 'frozen_artifacts': frozen, 'input_packets': historical['input_packets'], 'candidates': self.artifact(candidates), 'kernel_files': []})
        self.leakage_result = {'source_transcripts': 63, 'matches_ge80_non_generic': 0, 'phone_pattern': False, 'status': 'PASS'}
        leakage = self.write_json('leak.json', {**self.leakage_result, 'current_rule_files': self.core, 'run_kind': 'current_primary63_leakage_scan', 'source_corpus': self.artifact(package), 'files': self.core, 'kernel_files': []})
        inputs, cases, reviews, machines = [], [], [], []
        for i in range(9):
            case_id = f'N{i + 1:02d}'
            raw = self.write_text(case_id + '.md', 'SYNTHETIC raw input ' + case_id)
            kind = 'research_pending' if i in {1, 2} else 'short_text' if i in {6, 7} else 'phone_packet'
            candidate = self.write_json(case_id + '.json', {'synthetic': True, 'state': 'research_pending' if kind == 'research_pending' else 'ready', 'ready': kind != 'research_pending'})
            inputs.append({'case_id': case_id, **self.artifact(raw), 'synthetic': True})
            cases.append({'case_id': case_id, 'kind': kind, 'input': self.artifact(raw), 'candidate': self.artifact(candidate)})
            common = {'case_id': case_id, 'kind': kind, 'input_sha256': self.sha(raw), 'candidate_sha256': self.sha(candidate)}
            reviews.append({**common, 'behavior_appropriate': True, 'rationale': 'Synthetic independent behavior judgment'})
            status = 'FAIL' if kind == 'research_pending' else 'PASS'
            machines.append({**common, 'status': 'NOT_APPLICABLE' if kind == 'short_text' else status, 'actual_result': {'status': status, 'reasons': []}, 'reason': 'short text has no phone packet'})
        freeze = self.write_json('freeze.json', {'stage': 'rawinputs_frozen_before_any_candidate_generation', 'case_count': 9, 'frozen_at': '2026-09-27T00:00:00+00:00', 'inputs': inputs, 'current_rule_files': self.rules})
        generation = self.write_json('generation.json', {'current_rule_files': self.rules, 'author': 'empty-history-generator', 'empty_history': True, 'input_freeze': self.artifact(freeze), 'generated_at': '2026-09-27T01:00:00+00:00', 'cases': cases})
        review = self.write_json('review.json', {'current_rule_files': self.rules, 'author': 'independent-business-reader', 'independent': True, 'status': 'PASS', 'reviewed_at': '2026-09-27T02:00:00+00:00', 'generation': self.artifact(generation), 'cases': reviews})
        machine = self.write_json('machine.json', {'current_rule_files': self.rules, 'generation': self.artifact(generation), 'cases': machines})
        self.manifest = {'schema_version': 2, 'qualification_scope': 'skill_only', 'release_eligible': False, 'source_corpus': source_record, 'source_identity': self.artifact(identity), 'historical': historical, 'thresholds': self.module.MINIMUM_THRESHOLDS.copy(), 'current_rule_files': [self.artifact(p) for p in self.rule_paths], 'corpus_rule_files': [self.artifact(p) for p in self.rule_paths if str(p) in self.core], 'current_validator': self.artifact(self.validator), 'skill_files': [self.artifact(p) for p in self.rule_paths], 'evidence': {name: self.artifact(path) for name, path in {'impact_audit': audit, 'agreement_replay': replay, 'five_fold': five, 'leakage': leakage, 'input_freeze': freeze, 'generation': generation, 'business_review': review, 'machine_validation': machine}.items()}}

    def revise_core_before_freeze(self):
        """Schema 2 keeps the qualified telephone core byte-identical."""

    def tearDown(self):
        self.tempdir.cleanup()

    def validate(self, real_kernel=False):
        with patch.object(self.module, 'reconstruct_five_fold', return_value=(self.fold_results, self.reconstructed)), patch.object(self.module, 'recompute_leakage', return_value=self.leakage_result):
            if real_kernel:
                return self.module.validate(self.manifest)
            with patch.object(self.module, 'fixed_kernel', return_value=object()):
                return self.module.validate(self.manifest)

    def mutate_report(self, name, mutate):
        record = self.manifest['evidence'][name]
        path = Path(record['path'])
        value = json.loads(path.read_text())
        mutate(value)
        path.write_text(json.dumps(value))
        record['sha256'] = self.sha(path)

    def assert_gate_fails(self, name, report=None):
        report = report or self.validate()
        self.assertEqual(report['status'], 'FAIL', report)
        self.assertEqual(report['gates'][name], 'FAIL', report)
        self.assertFalse(report['release_eligible'])

    def test_synthetic_bound_scope_accepts_legitimate_pending_and_short_text(self):
        report = self.validate()
        self.assertEqual(report['status'], 'PASS', report)
        self.assertFalse(report['release_eligible'])

    def test_professional_block_is_retained_as_unready_preparation(self):
        from types import SimpleNamespace
        generation = json.loads(Path(self.manifest['evidence']['generation']['path']).read_text())
        candidate = Path(generation['cases'][1]['candidate']['path'])
        payload = json.loads(candidate.read_text())
        payload['state'] = 'blocked_professional'
        candidate.write_text(json.dumps(payload))
        digest = self.sha(candidate)
        self.mutate_report('generation', lambda d: d['cases'][1]['candidate'].update(sha256=digest))
        generation_ref = self.manifest['evidence']['generation'].copy()
        self.mutate_report('business_review', lambda d: (d.update(generation=generation_ref), d['cases'][1].update(candidate_sha256=digest)))
        self.mutate_report('machine_validation', lambda d: (d.update(generation=generation_ref), d['cases'][1].update(candidate_sha256=digest)))
        native_load = self.module.load_module
        def fixture_load(path, name):
            if name == 'liaison_current_packet_validator':
                return SimpleNamespace(validate=lambda value: {'status': 'FAIL' if value.get('state') in {'research_pending','blocked_professional'} else 'PASS', 'reasons': []})
            return native_load(path, name)
        with patch.object(self.module, 'load_module', side_effect=fixture_load):
            self.assertEqual(self.validate()['status'], 'PASS')

    def test_new_zip_cannot_claim_original_archive(self):
        self.manifest['source_corpus']['package_kind'] = 'original_archive'
        self.assert_gate_fails('CORPUS_SOURCE_FIT')

    def test_resealed_zip_member_substitution_fails(self):
        path = Path(self.manifest['source_corpus']['path'])
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('substitute.txt', 'synthetic wrong member')
        self.manifest['source_corpus']['sha256'] = self.sha(path)
        identity_path = Path(self.manifest['source_identity']['path'])
        identity = json.loads(identity_path.read_text())
        identity['new_source_package'] = self.artifact(path)
        identity_path.write_text(json.dumps(identity))
        self.manifest['source_identity']['sha256'] = self.sha(identity_path)
        self.assert_gate_fails('CORPUS_SOURCE_FIT')

    def test_identity_row_swap_fails_even_if_sha_resealed(self):
        path = Path(self.manifest['source_identity']['path'])
        identity = json.loads(path.read_text())
        identity['members'][0]['historical_source_manifest_row'] = 3
        path.write_text(json.dumps(identity))
        self.manifest['source_identity']['sha256'] = self.sha(path)
        self.assert_gate_fails('CORPUS_SOURCE_FIT')

    def test_recovered_zip_and_local_paths_must_align(self):
        path = Path(self.manifest['source_identity']['path'])
        identity = json.loads(path.read_text())
        row = identity['members'][0]
        copy_path = self.write_bytes('wrong-name.txt', Path(row['source_local_path']).read_bytes())
        row['source_local_path'] = str(copy_path)
        path.write_text(json.dumps(identity))
        self.manifest['source_identity']['sha256'] = self.sha(path)
        self.assert_gate_fails('CORPUS_SOURCE_FIT')

    def test_real_csv_counts_are_required(self):
        record = self.manifest['historical']['clusters']
        path = Path(record['path'])
        rows = self.module.csv_rows(path)[:-1]
        self.write_csv(path.name, rows)
        record['sha256'] = self.sha(path)
        self.module.HISTORICAL_AUX_SHA256['clusters'] = self.sha(path)
        self.assert_gate_fails('CORPUS_SOURCE_FIT')

    def test_historical_report_cannot_be_resealed(self):
        record = self.manifest['historical']['reports']['blind']
        path = Path(record['path'])
        path.write_text('{"synthetic": "changed"}')
        record['sha256'] = self.sha(path)
        self.assert_gate_fails('HISTORICAL_EVIDENCE_FIT')

    def test_old_manifest_cannot_be_resealed(self):
        path = Path(self.manifest['historical']['manifest']['path'])
        old = json.loads(path.read_text())
        old['reports']['blind']['sha256'] = 'b' * 64
        path.write_text(json.dumps(old))
        self.manifest['historical']['manifest']['sha256'] = self.sha(path)
        self.assert_gate_fails('HISTORICAL_EVIDENCE_FIT')

    def test_threshold_cannot_be_lowered(self):
        self.manifest['thresholds']['every_fold_recall_min'] = 0.89
        self.assert_gate_fails('HISTORICAL_EVIDENCE_FIT')

    def test_core_change_cannot_be_qualified_by_unchanged_claim(self):
        self.skill.write_text(self.skill.read_text().replace('retained telephone core', 'changed telephone core'))
        self.assert_gate_fails('SEMANTIC_IMPACT_FIT')

    def test_historical_coding_not_current_independent_coding(self):
        self.mutate_report('agreement_replay', lambda d: d.update(current_new_independent_coding=True))
        self.assert_gate_fails('AGREEMENT_FIT')

    def test_five_fold_reconstruction_must_match_candidate_bytes(self):
        self.reconstructed = self.reconstructed[:-1]
        self.assert_gate_fails('FIVE_FOLD_FIT')

    def test_production_rejects_unpinned_synthetic_kernel(self):
        self.assert_gate_fails('FIVE_FOLD_FIT', self.validate(real_kernel=True))

    def test_resealed_kernel_substitution_is_rejected(self):
        kernels = []
        for name in self.module.KERNEL_SHA256:
            path = self.write_text(name, 'raise RuntimeError(\"synthetic kernel must never execute\")')
            kernels.append(self.artifact(path))
        self.mutate_report('five_fold', lambda d: d.update(kernel_files=kernels))
        self.assert_gate_fails('FIVE_FOLD_FIT', self.validate(real_kernel=True))

    def test_leakage_input_source_path_drift(self):
        self.mutate_report('leakage', lambda d: d['source_corpus'].update(path=str(self.root / 'elsewhere.zip')))
        self.assert_gate_fails('LEAKAGE_FIT')

    def test_generation_case_deletion_fails(self):
        self.mutate_report('generation', lambda d: d['cases'].pop())
        self.assert_gate_fails('CURRENT_GENERATION_FIT')

    def test_generation_empty_history_required(self):
        self.mutate_report('generation', lambda d: d.update(empty_history=False))
        self.assert_gate_fails('CURRENT_GENERATION_FIT')

    def test_business_self_review_fails(self):
        self.mutate_report('business_review', lambda d: d.update(author='empty-history-generator'))
        self.assert_gate_fails('CURRENT_BUSINESS_REVIEW_FIT')

    def test_business_must_judge_actual_appropriateness(self):
        self.mutate_report('business_review', lambda d: d['cases'][1].update(behavior_appropriate=False))
        self.assert_gate_fails('CURRENT_BUSINESS_REVIEW_FIT')

    def test_machine_handwritten_pass_is_not_actual_validation(self):
        self.mutate_report('machine_validation', lambda d: d['cases'][1].update(status='PASS'))
        self.assert_gate_fails('CURRENT_MACHINE_FIT')

    def test_short_text_cannot_be_claimed_phone_machine_pass(self):
        self.mutate_report('machine_validation', lambda d: d['cases'][6].update(status='PASS'))
        self.assert_gate_fails('CURRENT_MACHINE_FIT')

    def test_candidate_drift_fails(self):
        generation = json.loads(Path(self.manifest['evidence']['generation']['path']).read_text())
        Path(generation['cases'][0]['candidate']['path']).write_text('{"synthetic": "drift"}')
        self.assert_gate_fails('CURRENT_GENERATION_FIT')

    def test_review_candidate_sha_cannot_drift(self):
        self.mutate_report('business_review', lambda d: d['cases'][0].update(candidate_sha256='b' * 64))
        self.assert_gate_fails('CURRENT_BUSINESS_REVIEW_FIT')

    def test_initial_packet_path_drift(self):
        self.mutate_report('five_fold', lambda d: d['input_packets'].update(path=str(self.root / 'other.jsonl')))
        self.assert_gate_fails('FIVE_FOLD_FIT')


class RevalidationV3RevisionTests(RevalidationV2SyntheticTests):
    """Schema 3: an audited telephone-core revision. Inherited schema 2 tests rerun on top of it."""

    def revise_core_before_freeze(self):
        self.validator_before = self.write_bytes('validator-before.py', self.validator.read_bytes())
        self.validator.write_text(self.validator.read_text() + "# synthetic follow-up research basis revision\n")

    def setUp(self):
        super().setUp()
        self.manifest['schema_version'] = 3
        self.manifest['telephone_core_revision'] = {
            'revision_id': 'REV-SYNTHETIC-1', 'reason': 'synthetic follow-up research basis', 'affected_modes': ['follow_up_call'],
            'changed_files': [{'path': str(self.validator), 'before_snapshot': self.artifact(self.validator_before), 'after_sha256': self.sha(self.validator)}]}
        self.mutate_report('impact_audit', lambda d: (
            d['scope_classification'].update(telephone_core_revised=True),
            d.update(telephone_core_revision_id='REV-SYNTHETIC-1', telephone_core_revision_affected_modes=['follow_up_call']),
            d['semantic_judgments'].append({'scope': 'telephone core revision', 'historical_evidence_applicable': False,
                                            'judgment': 'synthetic revision judged', 'tests_required': ['follow-up case exercised']})))
        self.set_candidate_mode(0, 'follow_up_call')

    def set_candidate_mode(self, index, mode):
        generation = json.loads(Path(self.manifest['evidence']['generation']['path']).read_text())
        candidate = Path(generation['cases'][index]['candidate']['path'])
        payload = json.loads(candidate.read_text())
        payload['mode'] = mode
        candidate.write_text(json.dumps(payload))
        digest = self.sha(candidate)
        self.mutate_report('generation', lambda d: d['cases'][index]['candidate'].update(sha256=digest))
        generation_ref = self.manifest['evidence']['generation'].copy()
        self.mutate_report('business_review', lambda d: (d.update(generation=generation_ref), d['cases'][index].update(candidate_sha256=digest)))
        self.mutate_report('machine_validation', lambda d: (d.update(generation=generation_ref), d['cases'][index].update(candidate_sha256=digest)))

    def test_v3_revision_reports_schema_three(self):
        report = self.validate()
        self.assertEqual(report['status'], 'PASS', report)
        self.assertEqual(report['schema_version'], 3)

    def test_v2_still_rejects_revised_validator(self):
        self.manifest['schema_version'] = 2
        self.assert_gate_fails('SEMANTIC_IMPACT_FIT')

    def test_v3_revision_must_list_changed_file(self):
        self.manifest['telephone_core_revision']['changed_files'] = []
        self.assert_gate_fails('SEMANTIC_IMPACT_FIT')

    def test_v3_before_snapshot_must_be_qualified_bytes(self):
        other = self.write_text('not-the-old-validator.py', 'different bytes')
        self.manifest['telephone_core_revision']['changed_files'][0]['before_snapshot'] = self.artifact(other)
        self.assert_gate_fails('SEMANTIC_IMPACT_FIT')

    def test_v3_cannot_list_unchanged_file_as_revised(self):
        contract = next(p for p in self.rule_paths if p.name == 'client-liaison-contract.md')
        self.manifest['telephone_core_revision']['changed_files'].append({'path': str(contract), 'before_snapshot': self.artifact(contract), 'after_sha256': self.sha(contract)})
        self.assert_gate_fails('SEMANTIC_IMPACT_FIT')

    def test_v3_audit_must_judge_revision(self):
        self.mutate_report('impact_audit', lambda d: d.update(semantic_judgments=[row for row in d['semantic_judgments'] if row['scope'] != 'telephone core revision']))
        self.assert_gate_fails('SEMANTIC_IMPACT_FIT')

    def test_v3_audit_affected_modes_must_match_manifest(self):
        self.mutate_report('impact_audit', lambda d: d.update(telephone_core_revision_affected_modes=['post_call']))
        self.assert_gate_fails('SEMANTIC_IMPACT_FIT')

    def test_v3_pending_case_alone_does_not_exercise_revision(self):
        self.set_candidate_mode(0, None)
        self.set_candidate_mode(1, 'follow_up_call')
        self.assert_gate_fails('CURRENT_GENERATION_FIT')

    def test_v3_report_names_revision_scope(self):
        self.assertIn('REV-SYNTHETIC-1', self.validate()['historical_scope'])

    def test_v3_affected_mode_must_be_exercised(self):
        self.manifest['telephone_core_revision']['affected_modes'] = ['post_call']
        self.assert_gate_fails('CURRENT_GENERATION_FIT')


if __name__ == "__main__":
    unittest.main()
