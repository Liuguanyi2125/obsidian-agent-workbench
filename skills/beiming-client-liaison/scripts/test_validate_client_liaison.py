#!/usr/bin/env python3
"""Behavior tests for the client-liaison release validator."""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
VALIDATOR = HERE / "validate_client_liaison.py"
FIXTURES = HERE / "fixtures"


def load_json(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def set_path(payload: dict, path: str, value: object) -> None:
    parts = path.split(".")
    cursor: object = payload
    for part in parts[:-1]:
        if part.isdigit():
            cursor = cursor[int(part)]  # type: ignore[index]
        else:
            cursor = cursor[part]  # type: ignore[index]
    leaf = parts[-1]
    if leaf.isdigit():
        cursor[int(leaf)] = value  # type: ignore[index]
    else:
        cursor[leaf] = value  # type: ignore[index]


def bind_fixture_paths(payload: dict) -> dict:
    """Fixture packets reference sibling files through __FIXTURES_DIR__; production packets use absolute paths."""
    return json.loads(json.dumps(payload, ensure_ascii=False).replace("__FIXTURES_DIR__", FIXTURES.as_posix()))


def materialize_fixture(name: str) -> dict:
    return bind_fixture_paths(_materialize_fixture(name))


def _materialize_fixture(name: str) -> dict:
    spec = load_json(name)
    if "extends" not in spec:
        return spec

    payload = copy.deepcopy(load_json(spec["extends"]))
    for mutation in spec.get("mutations", []):
        operation = mutation["op"]
        if operation == "set":
            set_path(payload, mutation["path"], mutation["value"])
        elif operation == "delete":
            cursor: object = payload
            parts = mutation["path"].split(".")
            for part in parts[:-1]:
                cursor = cursor[int(part)] if part.isdigit() else cursor[part]  # type: ignore[index]
            leaf = parts[-1]
            if leaf.isdigit():
                del cursor[int(leaf)]  # type: ignore[index]
            else:
                del cursor[leaf]  # type: ignore[index]
        elif operation == "expand_questions":
            base_question = copy.deepcopy(payload["questions"][0])
            payload["questions"] = []
            for index in range(mutation["count"]):
                question = copy.deepcopy(base_question)
                question["question_id"] = f"Q{index + 1:02d}"
                question["client_wording"] = f"请确认第{index + 1}项项目内部参数。"
                question["true_gap"] = f"内部参数{index + 1}"
                payload["questions"].append(question)
        elif operation == "expand_manual_prompts":
            payload["manual_call_support"][mutation["field"]] = [
                f"隐藏追问{index + 1}：请再说明一项资料。"
                for index in range(mutation["count"])
            ]
        else:
            raise AssertionError(f"unsupported fixture mutation: {operation}")
    return payload


def validate_payload(payload: dict) -> dict:
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as handle:
        json.dump(payload, handle, ensure_ascii=False)
        input_path = Path(handle.name)
    try:
        result = subprocess.run(
            [sys.executable, str(VALIDATOR), "--input", str(input_path)],
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        input_path.unlink(missing_ok=True)
    return json.loads(result.stdout)


def run_validator(fixture_name: str) -> tuple[subprocess.CompletedProcess[str], dict]:
    payload = materialize_fixture(fixture_name)
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as handle:
        json.dump(payload, handle, ensure_ascii=False)
        input_path = Path(handle.name)
    try:
        result = subprocess.run(
            [sys.executable, str(VALIDATOR), "--input", str(input_path)],
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        input_path.unlink(missing_ok=True)

    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"validator did not return JSON for {fixture_name}: rc={result.returncode}; "
            f"stdout={result.stdout!r}; stderr={result.stderr!r}"
        ) from exc
    return result, report


class ClientLiaisonValidatorTests(unittest.TestCase):
    def assert_passes(self, fixture_name: str) -> dict:
        result, report = run_validator(fixture_name)
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(report["status"], "PASS")
        return report

    def assert_fails(self, fixture_name: str, reason: str) -> dict:
        result, report = run_validator(fixture_name)
        self.assertNotEqual(result.returncode, 0, report)
        self.assertEqual(report["status"], "FAIL")
        self.assertIn(reason, report["reasons"])
        return report

    def test_normal_pre_call_requires_research_and_traceable_questions(self) -> None:
        report = self.assert_passes("normal_pre_call_valid.json")
        self.assertEqual(report["gates"]["PRE_CALL_RESEARCH_FIT"], "PASS")
        self.assertEqual(report["gates"]["DYNAMIC_CLIENT_QUESTION_FIT"], "PASS")
        self.assertEqual(report["gates"]["POST_CALL_CLOSURE_FIT"], "NOT_APPLICABLE")
        self.assertEqual(report["gates"]["TRANSCRIPT_CHUNK_FIT"], "NOT_APPLICABLE")
        self.assertIn("client_liaison_fit", report)
        self.assertEqual(report["client_liaison_fit"], "PASS")

    def test_report_binds_to_input_sha256(self) -> None:
        fixture = FIXTURES / "normal_pre_call_valid.json"
        result = subprocess.run(
            [sys.executable, str(VALIDATOR), "--input", str(fixture)],
            capture_output=True,
            text=True,
            check=False,
        )
        report = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0, report)
        self.assertIn("input_sha256", report)
        self.assertEqual(report["input_sha256"], hashlib.sha256(fixture.read_bytes()).hexdigest())

    def test_normal_pre_call_accepts_reasoned_not_applicable_research_item(self) -> None:
        self.assert_passes("normal_pre_call_research_na_valid.json")

    def test_urgent_call_has_exactly_five_safe_questions(self) -> None:
        report = self.assert_passes("urgent_call_valid.json")
        self.assertEqual(report["metrics"]["question_count"], 5)

    def test_honest_realtime_capability_disclaimer_is_allowed(self) -> None:
        self.assert_passes("urgent_call_honest_disclaimer_valid.json")

    def test_follow_up_only_asks_previous_unclosed_items(self) -> None:
        self.assert_passes("follow_up_call_valid.json")

    def test_post_call_closes_confirmed_pending_conflicts_owners_and_next_steps(self) -> None:
        report = self.assert_passes("post_call_valid.json")
        self.assertEqual(report["gates"]["PRE_CALL_RESEARCH_FIT"], "NOT_APPLICABLE")
        self.assertEqual(report["gates"]["DYNAMIC_CLIENT_QUESTION_FIT"], "NOT_APPLICABLE")
        self.assertEqual(report["gates"]["CLIENT_LIAISON_OUTPUT_FIT"], "NOT_APPLICABLE")

    def test_post_call_accepts_user_notes_input(self) -> None:
        self.assert_passes("post_call_notes_valid.json")

    def test_post_call_accepts_chat_export_input(self) -> None:
        self.assert_passes("post_call_chat_valid.json")

    def test_post_call_accepts_transcript_derived_from_user_audio(self) -> None:
        self.assert_passes("post_call_audio_valid.json")

    def test_rejects_fifty_question_dump(self) -> None:
        self.assert_fails("negative_question_dump.json", "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_COUNT")

    def test_rejects_question_already_answered_by_client(self) -> None:
        self.assert_fails("negative_repeats_known.json", "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_ALREADY_ANSWERED")

    def test_rejects_asking_client_for_public_research(self) -> None:
        self.assert_fails("negative_public_research_question.json", "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_ROUTE")

    def test_rejects_unverified_expertise_claim(self) -> None:
        self.assert_fails("negative_fake_expertise.json", "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_EXPERIENCE")

    def test_rejects_realtime_listening_claim(self) -> None:
        self.assert_fails("negative_realtime_claim.json", "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_REALTIME")

    def test_rejects_incomplete_post_call_closure(self) -> None:
        self.assert_fails("negative_post_call_missing_conflicts.json", "POST_CALL_CLOSURE_FIT_FAIL")

    def test_rejects_normal_mode_without_minimum_research(self) -> None:
        self.assert_fails("negative_research_missing.json", "PRE_CALL_RESEARCH_FIT_FAIL")

    def test_rejects_research_item_without_source_date_and_insight(self) -> None:
        self.assert_fails("negative_research_item_schema.json", "PRE_CALL_RESEARCH_FIT_FAIL_SCHEMA")

    def test_rejects_high_regulation_profile_without_professional_interface(self) -> None:
        self.assert_fails("negative_regulated_without_interface.json", "PROFESSIONAL_VALIDATION_FIT_FAIL")

    def test_rejects_malformed_transcript_chunk(self) -> None:
        self.assert_fails("negative_transcript_chunk_schema.json", "TRANSCRIPT_CHUNK_FIT_FAIL")

    def test_rejects_automatic_external_action(self) -> None:
        self.assert_fails("negative_automation_action.json", "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_AUTOMATION")

    def test_follow_up_may_skip_research_only_for_client_facts(self) -> None:
        self.assert_passes("follow_up_call_not_required_valid.json")

    def test_rejects_follow_up_self_reported_complete_without_basis(self) -> None:
        self.assert_fails("negative_follow_up_self_reported_complete.json", "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_BASIS")

    def test_rejects_follow_up_inherited_research_with_wrong_sha(self) -> None:
        self.assert_fails("negative_follow_up_inherited_sha_mismatch.json", "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_INHERITED_REF")

    def test_rejects_follow_up_inherited_research_with_relative_path(self) -> None:
        self.assert_fails("negative_follow_up_inherited_relative_path.json", "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_INHERITED_REF")

    def test_rejects_follow_up_skipping_research_for_designed_solution(self) -> None:
        self.assert_fails("negative_follow_up_not_required_with_designed_solution.json", "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_NOT_REQUIRED")

    def test_follow_up_research_pending_is_legal_but_unready(self) -> None:
        report = self.assert_fails("negative_follow_up_research_pending.json", "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_PENDING")
        self.assertNotIn("CLIENT_LIAISON_SCHEMA_FIT_FAIL_MODE_STATE", report["reasons"])

    def test_rejects_follow_up_inheriting_a_file_that_is_not_a_research_card(self) -> None:
        self.assert_fails("negative_follow_up_inherited_not_research_card.json", "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_INHERITED_REF")

    def test_rejects_follow_up_skipping_research_with_author_options(self) -> None:
        self.assert_fails("negative_follow_up_not_required_with_author_options.json", "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_NOT_REQUIRED")

    def test_rejects_follow_up_basis_of_wrong_type_without_crashing(self) -> None:
        self.assert_fails("negative_follow_up_basis_wrong_type.json", "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_BASIS")

    def test_rejects_follow_up_question_about_closed_item(self) -> None:
        self.assert_fails("negative_follow_up_closed_item.json", "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_FOLLOW_UP_SCOPE")

    def test_rejects_client_contact_details_in_packet(self) -> None:
        self.assert_fails("negative_privacy_contact.json", "CLIENT_LIAISON_PRIVACY_FIT_FAIL")

    def test_rejects_client_contact_details_in_first_reply(self) -> None:
        self.assert_fails("negative_privacy_contact_first_reply.json", "CLIENT_LIAISON_PRIVACY_FIT_FAIL")

    def test_rejects_beiming_contact_in_every_phone_mode(self) -> None:
        for fixture in (
            "negative_beiming_contact_first_reply.json",
            "negative_beiming_contact_spaced_question.json",
            "negative_beiming_contact_confirmation.json",
            "negative_beiming_contact_user_text.json",
        ):
            with self.subTest(fixture=fixture):
                self.assert_fails(fixture, "CLIENT_LIAISON_PRIVACY_FIT_FAIL_BEIMING_CONTACT")

    def test_rejects_disguised_beiming_contact(self) -> None:
        variants = {
            "full_width": "加微信ｋｋｈｈ０９７细聊",
            "traditional": "方法來自北冥老師",
            "underscores": "联系 kk_hh__0-9-7",
            "chinese_digits": "kkhh零九七",
            "letter_o": "KKHHO97",
            "zero_width_name": "北\u200b冥\u200d老师",
            "zero_width_id": "kk\u200bhh\u2060097",
            "cyrillic": "ккһһ097",
            "course": "AI 商業文案寫作私教營",
        }
        for name, text in variants.items():
            with self.subTest(variant=name):
                payload = materialize_fixture("normal_pre_call_valid.json")
                payload["first_wechat_reply"] = payload["first_wechat_reply"] + text
                self.assertIn("CLIENT_LIAISON_PRIVACY_FIT_FAIL_BEIMING_CONTACT", validate_payload(payload)["reasons"])
        payload = materialize_fixture("normal_pre_call_valid.json")
        payload["manual_call_support"]["kkhh097"] = "键名里也不得出现"
        self.assertIn("CLIENT_LIAISON_PRIVACY_FIT_FAIL_BEIMING_CONTACT", validate_payload(payload)["reasons"])

    def test_beiming_workspace_paths_are_not_contact(self) -> None:
        payload = materialize_fixture("normal_pre_call_valid.json")
        payload["first_wechat_reply"] += "（资料见 北冥｜20260926/北冥文案/北冥 Skill）"
        self.assertNotIn("CLIENT_LIAISON_PRIVACY_FIT_FAIL_BEIMING_CONTACT", validate_payload(payload)["reasons"])

    def test_rejects_copying_long_transcript_into_confirmation_message(self) -> None:
        self.assert_fails("negative_long_transcript_copy.json", "CLIENT_LIAISON_PRIVACY_FIT_FAIL_TRANSCRIPT_COPY")

    def test_rejects_unknown_schema_version(self) -> None:
        self.assert_fails("negative_schema_version.json", "CLIENT_LIAISON_SCHEMA_FIT_FAIL_VERSION")

    def test_rejects_mode_state_mismatch(self) -> None:
        self.assert_fails("negative_mode_state.json", "CLIENT_LIAISON_SCHEMA_FIT_FAIL_MODE_STATE")

    def test_rejects_incomplete_professional_interface(self) -> None:
        self.assert_fails("negative_professional_interface_schema.json", "PROFESSIONAL_VALIDATION_FIT_FAIL_SCHEMA")

    def test_rejects_expertise_claim_hidden_in_rescue_phrase(self) -> None:
        self.assert_fails("negative_fake_expertise_rescue.json", "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_EXPERIENCE")

    def test_rejects_expertise_claim_hidden_in_first_reply(self) -> None:
        self.assert_fails("negative_fake_expertise_first_reply.json", "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_EXPERIENCE")

    def test_rejects_post_call_conflict_without_two_versions(self) -> None:
        self.assert_fails("negative_post_call_malformed_conflict.json", "POST_CALL_CLOSURE_FIT_FAIL_CONTENT")

    def test_rejects_pre_call_packet_without_first_wechat_reply(self) -> None:
        self.assert_fails("negative_missing_first_reply.json", "CLIENT_LIAISON_OUTPUT_FIT_FAIL_FIRST_REPLY")

    def test_rejects_pre_call_packet_without_manual_call_support(self) -> None:
        self.assert_fails("negative_missing_manual_support.json", "CLIENT_LIAISON_OUTPUT_FIT_FAIL_MANUAL_SUPPORT")

    def test_rejects_public_research_question_mislabeled_as_client_fact(self) -> None:
        self.assert_fails("negative_public_research_mislabeled.json", "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_PUBLIC_RESEARCH_TRANSFER")

    def test_rejects_rephrased_question_about_confirmed_known_fact(self) -> None:
        self.assert_fails("negative_rephrased_known_fact.json", "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_REASKED_KNOWN_FACT")

    def test_rejects_empty_post_call_closure(self) -> None:
        self.assert_fails("negative_post_call_empty.json", "POST_CALL_CLOSURE_FIT_FAIL_EMPTY")

    def test_rejects_realtime_capability_paraphrase(self) -> None:
        self.assert_fails("negative_realtime_paraphrase.json", "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_REALTIME")

    def test_rejects_experience_paraphrase(self) -> None:
        self.assert_fails("negative_experience_paraphrase.json", "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_EXPERIENCE")

    def test_rejects_hidden_fifty_questions_in_manual_support(self) -> None:
        self.assert_fails("negative_manual_hidden_questions.json", "CLIENT_LIAISON_OUTPUT_FIT_FAIL_MANUAL_QUESTION_REFERENCES")

    def test_rejects_question_missing_blocking_boolean(self) -> None:
        self.assert_fails("negative_question_missing_blocking.json", "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_SCHEMA")

    def test_rejects_claim_that_message_was_already_sent(self) -> None:
        self.assert_fails("negative_external_action_claim.json", "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_EXTERNAL_ACTION")

    def test_rejects_wechat_id_identity_and_detailed_address(self) -> None:
        self.assert_fails("negative_privacy_extended.json", "CLIENT_LIAISON_PRIVACY_FIT_FAIL")

    def test_rejects_post_call_without_user_provided_source(self) -> None:
        self.assert_fails("negative_post_call_no_source.json", "TRANSCRIPT_CHUNK_FIT_FAIL_REQUIRED")

    def test_rejects_designed_solution_without_candidate_options(self) -> None:
        self.assert_fails("negative_designed_solution_no_options.json", "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_CANDIDATE_OPTIONS")

    def test_rejects_missing_v1_capability_state(self) -> None:
        self.assert_fails("negative_missing_capabilities.json", "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_CAPABILITY_STATE")

    def test_rejects_v1_realtime_capability_set_true(self) -> None:
        self.assert_fails("negative_capability_true.json", "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_CAPABILITY_STATE")


if __name__ == "__main__":
    unittest.main()
