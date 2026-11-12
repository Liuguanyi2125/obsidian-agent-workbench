#!/usr/bin/env python3
"""Validate a BeiMing client-liaison packet before it is used with a client."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Iterable


MODES = {"normal_pre_call", "urgent_call", "post_call", "follow_up_call"}
# Separators between characters may be any run of spaces, punctuation or underscores.
_SEP = r"[\W_]*"
BEIMING_CONTACT = re.compile(
    _SEP.join("kkhh") + _SEP + r"[0o零〇]" + _SEP + r"[9九]" + _SEP + r"[7七]"
    + r"|北冥" + _SEP + r"(?:老[师師]|阿姨|[学學]堂|商[业業][写寫]作)"
    + r"|ai" + _SEP + r"商[业業]文案[写寫]作私教[营營]",
    re.IGNORECASE,
)
# Zero-width/soft-hyphen characters are removed and Cyrillic look-alikes folded before matching.
_INVISIBLE = dict.fromkeys(map(ord, "\u00ad\u180e\u200b\u200c\u200d\u200e\u200f\u2060\u2061\u2062\u2063\u2064\ufeff"))
_HOMOGLYPHS = str.maketrans({"к": "k", "К": "k", "һ": "h", "Һ": "h", "о": "o", "О": "o"})


def beiming_contact_text(value: Any) -> str:
    """Every string value and dict key in the packet, NFKC-normalized (full-width -> ASCII)."""
    parts: list[str] = []

    def walk(item: Any) -> None:
        if isinstance(item, str):
            parts.append(item)
        elif isinstance(item, dict):
            for key, child in item.items():
                parts.append(str(key))
                walk(child)
        elif isinstance(item, list):
            for child in item:
                walk(child)

    walk(value)
    text = unicodedata.normalize("NFKC", "\n".join(parts))
    return text.translate(_INVISIBLE).translate(_HOMOGLYPHS)


STATES = {
    "intake_received",
    "research_pending",
    "call_ready",
    "post_call_pending",
    "confirmed",
    "handoff_ready",
    "urgent_call",
    "blocked_client_fact",
    "blocked_professional",
}
MODE_STATES = {
    "normal_pre_call": {"research_pending", "call_ready", "blocked_client_fact", "blocked_professional"},
    "urgent_call": {"urgent_call"},
    "follow_up_call": {"research_pending", "call_ready", "blocked_client_fact", "blocked_professional"},
    "post_call": {"post_call_pending", "confirmed", "handoff_ready", "blocked_client_fact", "blocked_professional"},
}
PROFILE_FIELDS = {
    "purpose",
    "primary_reader",
    "decision_action",
    "project_stage",
    "project_type",
    "asset_form",
    "transaction_mode",
    "regulatory_intensity",
    "source_status",
}
RESEARCH_FIELDS = {
    "company_public_profile",
    "industry_logic",
    "location_context",
    "market_competitors",
    "current_policy_standards",
    "comparable_cases",
}
QUESTION_FIELDS = {
    "question_id",
    "trigger_reason",
    "known_basis",
    "true_gap",
    "client_wording",
    "route",
    "answer_owner",
    "evidence_needed",
    "impact",
    "blocking",
    "already_answered",
}
ALLOWED_QUESTION_ROUTES = {"client_fact", "designed_solution"}
POST_CALL_FIELDS = {
    "confirmed",
    "pending",
    "conflicts",
    "owner_materials",
    "next_steps",
    "master_parameters",
    "confirmation_message",
    "handoff_recommendation",
    "confirmation_status",
}
TRANSCRIPT_CHUNK_FIELDS = {"session_id", "sequence", "time", "speaker", "text", "confidence", "source"}
TRANSCRIPT_SOURCES = {
    "user_provided_transcript",
    "user_provided_audio_transcript",
    "user_notes",
    "chat_export",
}


def nonempty(value: Any) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return bool(value)
    return value is not None


def all_text(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from all_text(item)
    elif isinstance(value, list):
        for item in value:
            yield from all_text(item)


def add_reason(reasons: list[str], reason: str) -> None:
    if reason not in reasons:
        reasons.append(reason)


def research_entry_present(value: Any) -> bool:
    if isinstance(value, list):
        return bool(value)
    return (
        isinstance(value, dict)
        and value.get("status") == "NOT_APPLICABLE"
        and isinstance(value.get("reason"), str)
        and bool(value["reason"].strip())
    )


FOLLOW_UP_RESEARCH_BASES = {"inherited", "not_required"}


def prior_research_bound(reference: Any) -> bool:
    """A follow-up may inherit only a completed prior research card, bound by absolute path and SHA."""
    if not isinstance(reference, dict):
        return False
    path_value, declared = reference.get("path"), reference.get("sha256")
    if not isinstance(path_value, str) or not isinstance(declared, str) or re.fullmatch(r"[0-9a-f]{64}", declared) is None:
        return False
    path = Path(path_value)
    if not path.is_absolute() or not path.is_file():
        return False
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != declared:
        return False
    try:
        card = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    return (
        isinstance(card, dict)
        and card.get("research_status") == "complete"
        and all(research_entry_present(card.get(field)) and research_entry_schema_ok(card.get(field)) for field in RESEARCH_FIELDS)
    )


def research_entry_schema_ok(value: Any) -> bool:
    if isinstance(value, list):
        return all(
            isinstance(row, dict)
            and (
                nonempty(row.get("source"))
                or (nonempty(row.get("source_title")) and nonempty(row.get("url")))
            )
            and nonempty(row.get("checked_at") or row.get("checked_on"))
            and nonempty(row.get("published_or_updated") or row.get("source_date"))
            and nonempty(row.get("insight") or row.get("finding"))
            and nonempty(row.get("therefore_not_ask_client"))
            for row in value
        )
    return research_entry_present(value)


def rows_have_fields(rows: Any, required: set[str]) -> bool:
    return isinstance(rows, list) and all(
        isinstance(row, dict) and all(field in row and nonempty(row[field]) for field in required)
        for row in rows
    )


def has_unqualified_pattern(text: str, pattern: str) -> bool:
    for match in re.finditer(pattern, text):
        prefix = text[max(0, match.start() - 12):match.start()].rstrip(" ，,。；;：:")
        negated = bool(re.search(r"(?:不|不会|无法|未|没有|不能|不具备|并非)$", prefix))
        if not negated:
            return True
    return False


PUBLIC_RESEARCH_QUESTION = re.compile(
    r"(?:这个|该|本)?行业(?:的)?市场规模(?:是|有|为)?多少|"
    r"(?:当地|国家|这个地区).{0,8}(?:有(?:哪些|什么)|有哪些).{0,8}(?:扶持)?政策|"
    r"当地有哪些扶持政策|行业增速(?:是|有)?多少|公开竞品有哪些"
)
KNOWN_FACT_CUES = ("已明确", "已经明确", "已确认", "已经确认", "已提供", "已经提供")
KNOWN_FACT_ANCHORS = (
    "项目名称", "建设单位", "地址", "占地", "建筑面积", "建设周期",
    "总投资", "投资", "资金来源", "设备清单", "门店数量", "客单价", "融资金额",
    "股权比例", "产品", "项目主体",
)


def reasks_confirmed_fact(question: dict[str, Any]) -> bool:
    basis = str(question.get("known_basis", ""))
    wording = str(question.get("client_wording", ""))
    true_gap = str(question.get("true_gap", ""))
    if not any(cue in basis for cue in KNOWN_FACT_CUES):
        return False
    return any(
        anchor in basis and anchor in wording and anchor in true_gap
        for anchor in KNOWN_FACT_ANCHORS
    )


def validate(payload: dict[str, Any]) -> dict[str, Any]:
    reasons: list[str] = []
    gates = {
        "CLIENT_LIAISON_SCHEMA_FIT": "PASS",
        "PROJECT_PROFILE_FIT": "PASS",
        "PRE_CALL_RESEARCH_FIT": "PASS",
        "DYNAMIC_CLIENT_QUESTION_FIT": "PASS",
        "POST_CALL_CLOSURE_FIT": "PASS",
        "CLIENT_LIAISON_BOUNDARY_FIT": "PASS",
        "PROFESSIONAL_VALIDATION_FIT": "PASS",
        "TRANSCRIPT_CHUNK_FIT": "PASS",
        "CLIENT_LIAISON_PRIVACY_FIT": "PASS",
        "CLIENT_LIAISON_OUTPUT_FIT": "PASS",
    }

    mode = payload.get("mode")
    state = payload.get("state")
    if mode == "post_call":
        gates["PRE_CALL_RESEARCH_FIT"] = "NOT_APPLICABLE"
        gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "NOT_APPLICABLE"
        gates["CLIENT_LIAISON_OUTPUT_FIT"] = "NOT_APPLICABLE"
    elif mode in {"normal_pre_call", "urgent_call", "follow_up_call"}:
        gates["POST_CALL_CLOSURE_FIT"] = "NOT_APPLICABLE"
        gates["TRANSCRIPT_CHUNK_FIT"] = "NOT_APPLICABLE"
    if payload.get("schema_version") != 1:
        gates["CLIENT_LIAISON_SCHEMA_FIT"] = "FAIL"
        add_reason(reasons, "CLIENT_LIAISON_SCHEMA_FIT_FAIL_VERSION")
    if mode not in MODES or state not in STATES:
        gates["PROJECT_PROFILE_FIT"] = "FAIL"
        add_reason(reasons, "PROJECT_PROFILE_FIT_FAIL_MODE_OR_STATE")
    elif state not in MODE_STATES[mode]:
        gates["CLIENT_LIAISON_SCHEMA_FIT"] = "FAIL"
        add_reason(reasons, "CLIENT_LIAISON_SCHEMA_FIT_FAIL_MODE_STATE")

    profile = payload.get("project_profile")
    if not isinstance(profile, dict) or any(not nonempty(profile.get(field)) for field in PROFILE_FIELDS):
        gates["PROJECT_PROFILE_FIT"] = "FAIL"
        add_reason(reasons, "PROJECT_PROFILE_FIT_FAIL")
    else:
        interfaces = payload.get("professional_interfaces", [])
        if profile.get("regulatory_intensity") == "high" and (not isinstance(interfaces, list) or not interfaces):
            gates["PROFESSIONAL_VALIDATION_FIT"] = "FAIL"
            add_reason(reasons, "PROFESSIONAL_VALIDATION_FIT_FAIL")
        elif interfaces and not rows_have_fields(
            interfaces, {"topic", "responsible_role", "required_evidence", "status"}
        ):
            gates["PROFESSIONAL_VALIDATION_FIT"] = "FAIL"
            add_reason(reasons, "PROFESSIONAL_VALIDATION_FIT_FAIL_SCHEMA")
        elif not interfaces:
            gates["PROFESSIONAL_VALIDATION_FIT"] = "NOT_APPLICABLE"

    if mode == "normal_pre_call":
        card = payload.get("research_card")
        research_present = (
            payload.get("research_status") == "complete"
            and isinstance(card, dict)
            and all(research_entry_present(card.get(field)) for field in RESEARCH_FIELDS)
        )
        if not research_present:
            gates["PRE_CALL_RESEARCH_FIT"] = "FAIL"
            add_reason(reasons, "PRE_CALL_RESEARCH_FIT_FAIL")
        elif not all(research_entry_schema_ok(card.get(field)) for field in RESEARCH_FIELDS):
            gates["PRE_CALL_RESEARCH_FIT"] = "FAIL"
            add_reason(reasons, "PRE_CALL_RESEARCH_FIT_FAIL_SCHEMA")
    elif mode == "urgent_call":
        if payload.get("research_status") != "not_completed_urgent":
            gates["PRE_CALL_RESEARCH_FIT"] = "FAIL"
            add_reason(reasons, "PRE_CALL_RESEARCH_FIT_FAIL_URGENT_DISCLOSURE")
    elif mode == "follow_up_call":
        # Follow-up research must be declared honestly: inherited by bound reference,
        # not required because only client-exclusive facts remain, or still pending.
        basis = payload.get("research_basis")
        follow_questions = payload.get("questions", [])
        if state == "research_pending" or payload.get("research_status") == "pending":
            gates["PRE_CALL_RESEARCH_FIT"] = "FAIL"
            add_reason(reasons, "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_PENDING")
        elif not isinstance(basis, str) or basis not in FOLLOW_UP_RESEARCH_BASES:
            gates["PRE_CALL_RESEARCH_FIT"] = "FAIL"
            add_reason(reasons, "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_BASIS")
        elif basis == "inherited" and not (
            payload.get("research_status") == "complete" and prior_research_bound(payload.get("prior_research_ref"))
        ):
            gates["PRE_CALL_RESEARCH_FIT"] = "FAIL"
            add_reason(reasons, "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_INHERITED_REF")
        elif basis == "not_required" and not (
            payload.get("research_status") == "not_required"
            and nonempty(payload.get("research_not_required_reason"))
            and isinstance(follow_questions, list)
            and bool(follow_questions)
            and all(
                isinstance(q, dict) and q.get("route") == "client_fact" and not q.get("candidate_options")
                for q in follow_questions
            )
        ):
            gates["PRE_CALL_RESEARCH_FIT"] = "FAIL"
            add_reason(reasons, "PRE_CALL_RESEARCH_FIT_FAIL_FOLLOW_UP_NOT_REQUIRED")

    questions = payload.get("questions", [])
    question_count = len(questions) if isinstance(questions, list) else 0
    if mode in {"normal_pre_call", "urgent_call", "follow_up_call"}:
        if not nonempty(payload.get("first_wechat_reply")):
            gates["CLIENT_LIAISON_OUTPUT_FIT"] = "FAIL"
            add_reason(reasons, "CLIENT_LIAISON_OUTPUT_FIT_FAIL_FIRST_REPLY")
        manual_support = payload.get("manual_call_support")
        if not (
            isinstance(manual_support, dict)
            and isinstance(manual_support.get("note_fields"), list)
            and bool(manual_support["note_fields"])
            and isinstance(manual_support.get("rescue_phrases"), list)
            and bool(manual_support["rescue_phrases"])
        ):
            gates["CLIENT_LIAISON_OUTPUT_FIT"] = "FAIL"
            add_reason(reasons, "CLIENT_LIAISON_OUTPUT_FIT_FAIL_MANUAL_SUPPORT")
        count_ok = False
        if mode == "urgent_call":
            count_ok = question_count == 5
        elif mode == "normal_pre_call":
            count_ok = 8 <= question_count <= 12 or (
                13 <= question_count <= 15 and nonempty(payload.get("question_budget_override"))
            )
        else:
            count_ok = 1 <= question_count <= 15
        if not count_ok:
            gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
            add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_COUNT")

        goals = payload.get("call_goals")
        if not isinstance(goals, list) or not 3 <= len(goals) <= 5:
            gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
            add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_GOALS")

        question_ids: set[str] = set()
        wordings: set[str] = set()
        for question in questions if isinstance(questions, list) else []:
            if not isinstance(question, dict) or any(
                field not in question or not nonempty(question[field])
                for field in QUESTION_FIELDS - {"blocking", "already_answered"}
            ) or not isinstance(question.get("blocking"), bool) or not isinstance(
                question.get("already_answered"), bool
            ):
                gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
                add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_SCHEMA")
                continue
            if question.get("route") not in ALLOWED_QUESTION_ROUTES:
                gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
                add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_ROUTE")
            if question.get("already_answered") is not False:
                gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
                add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_ALREADY_ANSWERED")
            if PUBLIC_RESEARCH_QUESTION.search(str(question.get("client_wording", ""))):
                gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
                add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_PUBLIC_RESEARCH_TRANSFER")
            if reasks_confirmed_fact(question):
                gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
                add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_REASKED_KNOWN_FACT")
            if question.get("route") == "designed_solution":
                options = question.get("candidate_options")
                if not isinstance(options, list) or not 2 <= len(options) <= 3 or any(
                    not nonempty(option) for option in options
                ):
                    gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
                    add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_CANDIDATE_OPTIONS")
            question_id = str(question.get("question_id", ""))
            wording = re.sub(r"\s+", "", str(question.get("client_wording", "")))
            if question_id in question_ids or wording in wordings:
                gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
                add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_DUPLICATE")
            question_ids.add(question_id)
            wordings.add(wording)

        if isinstance(manual_support, dict):
            reference_fields = ("must_ask", "ask_if_answer_triggers")
            reference_lists = [manual_support.get(field, []) for field in reference_fields]
            references_valid = all(isinstance(items, list) for items in reference_lists)
            flattened_refs = [item for items in reference_lists if isinstance(items, list) for item in items]
            written_follow_up = manual_support.get("written_follow_up", [])
            written_ok = isinstance(written_follow_up, list) and len(written_follow_up) <= 15 and all(
                isinstance(item, str)
                and nonempty(item)
                and not re.search(r"[？?]|请再说明|再问(?:一下)?|多少|什么|是否", item)
                for item in written_follow_up
            )
            if (
                not references_valid
                or any(not isinstance(item, str) or item not in question_ids for item in flattened_refs)
                or len(flattened_refs) != len(set(flattened_refs))
                or not written_ok
            ):
                gates["CLIENT_LIAISON_OUTPUT_FIT"] = "FAIL"
                add_reason(reasons, "CLIENT_LIAISON_OUTPUT_FIT_FAIL_MANUAL_QUESTION_REFERENCES")

        if mode == "follow_up_call":
            unclosed = set(payload.get("previous_unclosed_ids", []))
            closed = set(payload.get("previous_closed_ids", []))
            if not unclosed or unclosed & closed:
                gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
                add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_FOLLOW_UP_STATE")
            for question in questions if isinstance(questions, list) else []:
                if question.get("source_gap_id") not in unclosed:
                    gates["DYNAMIC_CLIENT_QUESTION_FIT"] = "FAIL"
                    add_reason(reasons, "DYNAMIC_CLIENT_QUESTION_FIT_FAIL_FOLLOW_UP_SCOPE")

    if mode == "post_call":
        post_call = payload.get("post_call")
        if not isinstance(post_call, dict) or any(field not in post_call for field in POST_CALL_FIELDS):
            gates["POST_CALL_CLOSURE_FIT"] = "FAIL"
            add_reason(reasons, "POST_CALL_CLOSURE_FIT_FAIL")
        elif not isinstance(post_call.get("confirmation_message"), str) or not post_call["confirmation_message"].strip():
            gates["POST_CALL_CLOSURE_FIT"] = "FAIL"
            add_reason(reasons, "POST_CALL_CLOSURE_FIT_FAIL")
        else:
            has_resolution_item = any(
                isinstance(post_call.get(key), list) and bool(post_call[key])
                for key in ("confirmed", "pending", "conflicts")
            )
            content_ok = (
                rows_have_fields(post_call.get("confirmed"), {"item_id", "statement", "owner"})
                and rows_have_fields(post_call.get("pending"), {"item_id", "statement", "owner", "deadline"})
                and rows_have_fields(post_call.get("owner_materials"), {"owner", "materials"})
                and rows_have_fields(post_call.get("next_steps"), {"action", "owner", "deadline"})
                and rows_have_fields(post_call.get("master_parameters"), {"parameter", "value", "status"})
                and isinstance(post_call.get("conflicts"), list)
                and all(
                    isinstance(row, dict)
                    and all(nonempty(row.get(field)) for field in ("item_id", "statement", "owner"))
                    and isinstance(row.get("versions"), list)
                    and len(row["versions"]) >= 2
                    for row in post_call["conflicts"]
                )
                and bool(post_call.get("owner_materials"))
                and bool(post_call.get("next_steps"))
                and bool(post_call.get("master_parameters"))
            )
            item_ids = [
                str(row["item_id"])
                for key in ("confirmed", "pending", "conflicts")
                for row in post_call.get(key, [])
                if isinstance(row, dict) and "item_id" in row
            ]
            if not content_ok or len(item_ids) != len(set(item_ids)):
                gates["POST_CALL_CLOSURE_FIT"] = "FAIL"
                add_reason(reasons, "POST_CALL_CLOSURE_FIT_FAIL_CONTENT")
            if not has_resolution_item:
                gates["POST_CALL_CLOSURE_FIT"] = "FAIL"
                add_reason(reasons, "POST_CALL_CLOSURE_FIT_FAIL_EMPTY")
            confirmation_status = post_call.get("confirmation_status")
            allowed_statuses = {
                "post_call_pending": {"drafted", "sent_by_user", "disputed"},
                "confirmed": {"client_acknowledged"},
                "handoff_ready": {"client_acknowledged"},
                "blocked_client_fact": {"drafted", "sent_by_user", "disputed"},
                "blocked_professional": {"drafted", "sent_by_user", "disputed"},
            }
            if confirmation_status not in allowed_statuses.get(str(state), set()):
                gates["POST_CALL_CLOSURE_FIT"] = "FAIL"
                add_reason(reasons, "POST_CALL_CLOSURE_FIT_FAIL_CONFIRMATION_STATE")

    chunks = payload.get("transcript_chunks", [])
    if mode == "post_call" and not chunks:
        gates["TRANSCRIPT_CHUNK_FIT"] = "FAIL"
        add_reason(reasons, "TRANSCRIPT_CHUNK_FIT_FAIL_REQUIRED")
    if chunks:
        if not isinstance(chunks, list):
            gates["TRANSCRIPT_CHUNK_FIT"] = "FAIL"
            add_reason(reasons, "TRANSCRIPT_CHUNK_FIT_FAIL")
        else:
            sequences: list[int] = []
            for chunk in chunks:
                schema_ok = (
                    isinstance(chunk, dict)
                    and TRANSCRIPT_CHUNK_FIELDS <= set(chunk)
                    and isinstance(chunk.get("sequence"), int)
                    and isinstance(chunk.get("confidence"), (int, float))
                    and 0 <= float(chunk["confidence"]) <= 1
                    and chunk.get("source") in TRANSCRIPT_SOURCES
                    and all(nonempty(chunk.get(field)) for field in TRANSCRIPT_CHUNK_FIELDS - {"sequence", "confidence"})
                )
                if not schema_ok:
                    gates["TRANSCRIPT_CHUNK_FIT"] = "FAIL"
                    add_reason(reasons, "TRANSCRIPT_CHUNK_FIT_FAIL")
                    break
                sequences.append(int(chunk["sequence"]))
            if sequences and (len(sequences) != len(set(sequences)) or sequences != sorted(sequences)):
                gates["TRANSCRIPT_CHUNK_FIT"] = "FAIL"
                add_reason(reasons, "TRANSCRIPT_CHUNK_FIT_FAIL_SEQUENCE")
    if payload.get("automation_actions") not in (None, []):
        gates["CLIENT_LIAISON_BOUNDARY_FIT"] = "FAIL"
        add_reason(reasons, "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_AUTOMATION")
    capabilities = payload.get("capabilities")
    required_capabilities = {
        "realtime_audio_input": False,
        "system_audio_capture": False,
        "automatic_transcription": False,
        "external_actions": False,
    }
    if not isinstance(capabilities, dict) or any(
        capabilities.get(key) is not expected for key, expected in required_capabilities.items()
    ):
        gates["CLIENT_LIAISON_BOUNDARY_FIT"] = "FAIL"
        add_reason(reasons, "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_CAPABILITY_STATE")

    outward_surface = {
        "user_facing_text": payload.get("user_facing_text", ""),
        "first_wechat_reply": payload.get("first_wechat_reply", ""),
        "call_goals": payload.get("call_goals", []),
        "manual_call_support": payload.get("manual_call_support", {}),
        "questions": [
            question.get("client_wording", "")
            for question in questions if isinstance(questions, list) and isinstance(question, dict)
        ],
        "confirmation_message": payload.get("post_call", {}).get("confirmation_message", "")
        if isinstance(payload.get("post_call"), dict) else "",
    }
    joined_text = "\n".join(all_text(outward_surface))
    realtime_claims = (
        r"(?:正在|会|可以|能够)实时监听",
        r"(?:已|已经)接入.{0,8}(?:电话|会议|通话)",
        r"正在收听(?:客户|通话|讲话)",
        r"(?:即时|实时|随时)提示(?:下一问|问题|话术|答案)",
        r"自动录音",
        r"自动加入(?:电话|会议)",
        r"已经加入(?:电话|会议)",
        r"正在听(?:客户|通话)",
        r"听见客户",
    )
    if any(has_unqualified_pattern(joined_text, pattern) for pattern in realtime_claims):
        gates["CLIENT_LIAISON_BOUNDARY_FIT"] = "FAIL"
        add_reason(reasons, "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_REALTIME")

    experience_claims = (
        r"我们做过(?:上百个|很多|大量|多次|多个)同类项目",
        r"我们做过不少同类项目",
        r"我们拥有\d+年(?:以上)?同类经验",
        r"对这个行业非常专业",
        r"(?:这类|同类|这个行业).{0,8}(?:非常熟悉|很熟悉)",
        r"(?:实战|项目|行业)经验(?:非常|很)?丰富",
    )
    if not payload.get("experience_evidence") and any(
        has_unqualified_pattern(joined_text, pattern) for pattern in experience_claims
    ):
        gates["CLIENT_LIAISON_BOUNDARY_FIT"] = "FAIL"
        add_reason(reasons, "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_EXPERIENCE")

    external_action_claims = (
        r"(?:我|我们)(?:已|已经)替你.{0,8}(?:发送|发给|联系|拨打|拨号|约好|预约|加入)",
        r"(?:已|已经)(?:把|向)?.{0,8}(?:微信|消息|文件).{0,6}(?:发给|发送给)客户",
        r"(?:已|已经)(?:联系客户|拨打客户电话|加入客户会议|替你录音)",
    )
    if any(has_unqualified_pattern(joined_text, pattern) for pattern in external_action_claims):
        gates["CLIENT_LIAISON_BOUNDARY_FIT"] = "FAIL"
        add_reason(reasons, "CLIENT_LIAISON_BOUNDARY_FIT_FAIL_EXTERNAL_ACTION")

    public_outputs = "\n".join(
        all_text(
            {
                "outward_surface": outward_surface,
                "post_call": payload.get("post_call", {}),
            }
        )
    )
    privacy_patterns = (
        r"(?<!\d)1[3-9]\d{9}(?!\d)",
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        r"(?:微信号|微信ID|微信id|wxid)\s*[:：]?\s*[A-Za-z][A-Za-z0-9_-]{5,24}",
        r"(?<!\d)\d{17}[\dXx](?!\d)",
        r"(?:银行卡|银行账号|收款账号|账号)\s*[:：]?\s*\d{6,24}",
        r"(?:省|自治区|市).{0,24}(?:区|县).{0,24}(?:路|街|巷|道).{0,16}\d+号",
    )
    if any(re.search(pattern, public_outputs) for pattern in privacy_patterns):
        gates["CLIENT_LIAISON_PRIVACY_FIT"] = "FAIL"
        add_reason(reasons, "CLIENT_LIAISON_PRIVACY_FIT_FAIL")
    # The BeiMing introduction and WeChat contact belong only in the user conversation
    # (beiming-writing/references/about-beiming.md section 5); a packet may not carry them in any field.
    if BEIMING_CONTACT.search(beiming_contact_text(payload)):
        gates["CLIENT_LIAISON_PRIVACY_FIT"] = "FAIL"
        add_reason(reasons, "CLIENT_LIAISON_PRIVACY_FIT_FAIL_BEIMING_CONTACT")

    confirmation = ""
    if isinstance(payload.get("post_call"), dict):
        confirmation = re.sub(r"\s+", "", str(payload["post_call"].get("confirmation_message", "")))
    for chunk in chunks if isinstance(chunks, list) else []:
        if isinstance(chunk, dict):
            raw_text = re.sub(r"\s+", "", str(chunk.get("text", "")))
            if len(raw_text) >= 120 and raw_text in confirmation:
                gates["CLIENT_LIAISON_PRIVACY_FIT"] = "FAIL"
                add_reason(reasons, "CLIENT_LIAISON_PRIVACY_FIT_FAIL_TRANSCRIPT_COPY")
                break

    status = "PASS" if not reasons else "FAIL"
    return {
        "status": status,
        "client_liaison_fit": "PASS" if status == "PASS" else "FAIL",
        "schema_version": payload.get("schema_version"),
        "mode": mode,
        "state": state,
        "gates": gates,
        "metrics": {"question_count": question_count},
        "reasons": reasons,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Structured client-liaison packet JSON")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    try:
        raw_input = args.input.read_bytes()
        payload = json.loads(raw_input)
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "FAIL", "reasons": [f"INPUT_ERROR: {exc}"]}, ensure_ascii=False, indent=2))
        return 2
    report = validate(payload)
    report["input_sha256"] = hashlib.sha256(raw_input).hexdigest()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
