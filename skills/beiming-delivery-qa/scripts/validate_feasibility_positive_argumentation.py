#!/usr/bin/env python3
"""Fail-closed review gate for feasibility-study frontstage language.

This validator does not pretend that regexes can decide whether a sentence is
professionally appropriate.  It uses deterministic signals to build a review
inventory, then requires a human/independent reviewer to dispose every current
signal against the exact candidate SHA and feedback revision.

A release PASS therefore means:
1. the complete current source was reviewed from the first paragraph;
2. every current negative/explanatory signal was rewritten, centralized in a
   permitted risk/condition location, or approved as a narrow legal/financial
   exception;
3. generated visual text and any supplemental source were also reviewed; and
4. FS_ARGUMENTATION_VOICE_FIT, FS_POSITIVE_ARGUMENTATION_FIT and
   USER_FEEDBACK_REGRESSION_FIT were all explicitly signed PASS.

The upstream lexical result is named CLIENT_CLEAN_LEXICAL_PASS and is never
release-eligible by itself.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import posixpath
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence


VALIDATOR_NAME = "validate_feasibility_positive_argumentation"
VALIDATOR_VERSION = "1.0.1"
REQUIRED_REVIEW_STATUSES = (
    "argumentation_voice_status",
    "positive_argumentation_status",
    "user_feedback_regression_status",
    "visual_text_review_status",
)
ALLOWED_DISPOSITIONS = {
    "centralized_condition",
    "legal_financial_exception",
    "not_frontstage",
}
RULE_ALLOWED_DISPOSITIONS: dict[str, set[str]] = {
    # These are the exact failure class named by the teacher/user. They must
    # disappear from the current frontstage source; no retained exception can
    # wash them into PASS.
    "DIRECT_NON_EQUIVALENCE": set(),
    "AUTHOR_DEFENSIVE_NEGATION": {"centralized_condition"},
    "TEACHER_NAMED_PATTERN": set(),
    "AVOIDANCE_OR_SELF_PROTECTION": {"centralized_condition"},
    "AUTHOR_BASIS_OR_LIMITATION": {"centralized_condition"},
    "PROHIBITIVE_INSTRUCTION": {"centralized_condition", "legal_financial_exception"},
    "MISSING_OR_UNRESOLVED_STATE": {"centralized_condition", "legal_financial_exception"},
    "PENDING_OR_LATER": {"centralized_condition"},
    "EXCLUSION_CHAIN": {"centralized_condition", "legal_financial_exception"},
}
RULE_ALLOWED_EXCEPTION_TYPES: dict[str, set[str]] = {
    "PROHIBITIVE_INSTRUCTION": {"statutory_requirement", "emergency_stop"},
    "MISSING_OR_UNRESOLVED_STATE": {"financial_negative_result", "professional_condition"},
    "EXCLUSION_CHAIN": {"financial_negative_result", "contract_scope"},
}
CENTRALIZED_SECTION_CUES = (
    "第十一章",
    "风险",
    "应急",
    "13.10",
    "下一阶段成果",
    "决策条件",
)
EXCEPTION_TYPES = {
    "statutory_requirement",
    "financial_negative_result",
    "emergency_stop",
    "contract_scope",
    "professional_condition",
}


@dataclass(frozen=True)
class SignalRule:
    rule_id: str
    pattern: re.Pattern[str]
    explanation: str


def rule(rule_id: str, pattern: str, explanation: str) -> SignalRule:
    return SignalRule(rule_id, re.compile(pattern), explanation)


SIGNAL_RULES: tuple[SignalRule, ...] = (
    rule(
        "DIRECT_NON_EQUIVALENCE",
        r"不直接(?:等同|代表|作为|用于|说明)|不等同于|不代表|不等于",
        "Direct non-equivalence language often exposes backstage evidence boundaries.",
    ),
    rule(
        "AUTHOR_DEFENSIVE_NEGATION",
        r"不是|并非|不能替代|不替代|不构成|不作为|不能(?:写成|视为|认定|证明|判断|直接|自动)?",
        "Defensive negation should normally become a direct project action or result.",
    ),
    rule(
        "PROHIBITIVE_INSTRUCTION",
        r"不得|严禁|禁止",
        "Prohibitive instructions require positive implementation wording or a narrow statutory exception.",
    ),
    rule(
        "MISSING_OR_UNRESOLVED_STATE",
        r"尚未|未见|未取得|未提供|未形成|未落实|未明确|未完成|未签订|未知|无法",
        "Missing-input language belongs in a centralized next-stage or risk register, not ordinary prose.",
    ),
    rule(
        "PENDING_OR_LATER",
        r"待(?:补|核实|确认|复核|取得|完善|明确|落实|测算|调查)|仍需|需进一步|待[^。；\n]{0,30}后再|再决定是否",
        "Pending-work explanations should be converted to named implementation actions and outcomes.",
    ),
    rule(
        "AUTHOR_BASIS_OR_LIMITATION",
        r"以[^。；\n]{1,36}为准|仅作|只作|本报告[^。；\n]{0,28}(?:不|未|仅|只)",
        "Author limitation language should be removed or projected once as a decision condition.",
    ),
    rule(
        "EXCLUSION_CHAIN",
        r"不进入|不纳入|不计入|不继承|不采用|不预设|不填列|不自建|不依赖|不提前|不降低|不将|不把|不宜|不应",
        "Exclusion chains should normally be rewritten as a positive scope or operating arrangement.",
    ),
    rule(
        "AVOIDANCE_OR_SELF_PROTECTION",
        r"避免(?:误判|编造|混入|替代|造成|形成|扩大)|为了不编造|为了避免编造",
        "Self-protective wording belongs backstage; frontstage prose should state the chosen action.",
    ),
    rule(
        "TEACHER_NAMED_PATTERN",
        r"最终(?:经营)?结果取决于|能否[^。；\n]{0,24}取决于|并不在同一时点|再决定是否纳入",
        "Teacher-identified explanatory pattern that must be rewritten as direct business or funding logic.",
    ),
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha256(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def normalized_excerpt(text: str, limit: int = 220) -> str:
    value = re.sub(r"\s+", " ", text).strip()
    return value if len(value) <= limit else value[: limit - 1] + "…"


def finding_id(
    *, source_role: str, source_sha256: str, locator: str, section: str,
    rule_id: str, match: str, text: str,
) -> str:
    payload = "\x1f".join(
        (source_role, source_sha256, locator, section, rule_id, match, normalized_excerpt(text, 500))
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]


def scan_lines(
    lines: Iterable[str], *, source_role: str, source_path: Path,
    source_sha256: str, markdown_sections: bool,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    current_section = "front_matter" if markdown_sections else "supplemental_source"
    seen: set[tuple[int, int, int, str]] = set()
    for line_no, raw in enumerate(lines, 1):
        text = raw.rstrip("\n")
        stripped = text.strip()
        if markdown_sections and re.match(r"^#{1,6}\s+", stripped):
            current_section = re.sub(r"^#{1,6}\s+", "", stripped).strip()
        if not stripped:
            continue
        for signal in SIGNAL_RULES:
            for match in signal.pattern.finditer(text):
                key = (line_no, match.start(), match.end(), signal.rule_id)
                if key in seen:
                    continue
                seen.add(key)
                locator = f"line:{line_no}"
                fid = finding_id(
                    source_role=source_role,
                    source_sha256=source_sha256,
                    locator=locator,
                    section=current_section,
                    rule_id=signal.rule_id,
                    match=match.group(0),
                    text=text,
                )
                findings.append(
                    {
                        "finding_id": fid,
                        "source_role": source_role,
                        "source_path": str(source_path),
                        "source_sha256": source_sha256,
                        "locator": locator,
                        "line": line_no,
                        "section": current_section,
                        "rule_id": signal.rule_id,
                        "match": match.group(0),
                        "excerpt": normalized_excerpt(text),
                        "explanation": signal.explanation,
                    }
                )
    findings.sort(key=lambda item: (item["source_role"], item["source_path"], item["line"], item["rule_id"]))
    return findings


def docx_visible_records(data: bytes) -> list[dict[str, Any]]:
    """Read displayed paragraph boundaries from the original DOCX bytes.

    Reuse the formal-copy ZIP/XML walker for tables, controls, text boxes and
    field results. Header/footer parts are read through the same walker. The
    temporary ZIPs are in memory; they are not candidate files or SHA bindings.
    """
    extractor_path = Path(__file__).with_name("validate_formal_engineering_copy.py")
    module_name = "_positive_formal_extract_" + hashlib.sha256(str(extractor_path).encode()).hexdigest()[:12]
    if module_name not in sys.modules:
        spec = importlib.util.spec_from_file_location(module_name, extractor_path)
        if spec is None or spec.loader is None:
            raise ValueError("formal DOCX visible-text extractor is unavailable")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
    extractor = sys.modules[module_name]
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(data)) as original:
        styles_data = original.read("word/styles.xml") if "word/styles.xml" in original.namelist() else None
        styles_root = ET.fromstring(styles_data) if styles_data else None
        styles = {} if styles_root is None else {node.get(w + "styleId", ""): node for node in styles_root.findall(w + "style")}

        def vanish(rpr: ET.Element | None) -> bool | None:
            node = None if rpr is None else rpr.find(w + "vanish")
            if node is None:
                return None
            return node.get(w + "val", "true").lower() not in {"0", "false", "off"}

        default_rpr = None if styles_root is None else styles_root.find(f"{w}docDefaults/{w}rPrDefault/{w}rPr")
        default_hidden = vanish(default_rpr) is True

        def style_hidden(style_id: str, seen: frozenset[str] = frozenset()) -> bool | None:
            if style_id in seen or style_id not in styles:
                return None
            style = styles[style_id]
            value = vanish(style.find(w + "rPr"))
            if value is not None:
                return value
            parent = style.find(w + "basedOn")
            return None if parent is None else style_hidden(parent.get(w + "val", ""), seen | {style_id})

        default_paragraph_style = next((style for style in styles.values()
            if style.get(w + "type") == "paragraph" and style.get(w + "default", "").lower() in {"1", "true", "on"}), None)
        default_paragraph_value = None if default_paragraph_style is None else style_hidden(default_paragraph_style.get(w + "styleId", ""))
        default_paragraph_hidden = default_hidden if default_paragraph_value is None else default_paragraph_value

        def strip_nonvisible(node: ET.Element, paragraph_hidden: bool = default_paragraph_hidden) -> None:
            if node.tag == w + "p":
                pstyle = node.find(f"{w}pPr/{w}pStyle")
                inherited = None if pstyle is None else style_hidden(pstyle.get(w + "val", ""))
                paragraph_hidden = default_paragraph_hidden if inherited is None else inherited
            for child in list(node):
                if child.tag in {w + "del", w + "moveFrom"}:
                    node.remove(child)
                    continue
                if child.tag == w + "r":
                    rpr = child.find(w + "rPr")
                    direct = vanish(rpr)
                    rstyle = None if rpr is None else rpr.find(w + "rStyle")
                    inherited = None if rstyle is None else style_hidden(rstyle.get(w + "val", ""))
                    hidden = direct if direct is not None else inherited if inherited is not None else paragraph_hidden
                    if hidden:
                        node.remove(child)
                        continue
                strip_nonvisible(child, paragraph_hidden)

        main_root = ET.fromstring(original.read("word/document.xml"))
        strip_nonvisible(main_root)
        relationship_root = ET.fromstring(original.read("word/_rels/document.xml.rels")) if "word/_rels/document.xml.rels" in original.namelist() else None
        relationships = {} if relationship_root is None else {node.get("Id", ""): node for node in relationship_root}
        r = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

        def visible_nodes(node: ET.Element):
            # Prior tracked property snapshots do not select displayed stories.
            if node.tag.endswith("Change"):
                return
            yield node
            for child in node:
                yield from visible_nodes(child)

        def local_target(rel: ET.Element, kind: str) -> str:
            if rel.get("TargetMode", "Internal") == "External" or not rel.get("Type", "").endswith("/" + kind):
                raise ValueError("DOCX displayed-story relationship has an invalid type or external target")
            target = rel.get("Target", "")
            target = posixpath.normpath(target.lstrip("/") if target.startswith("/") else "word/" + target)
            if target not in original.namelist():
                raise ValueError("DOCX displayed-story relationship target is missing")
            return target

        story_roots = {"word/document.xml": main_root}
        for node in visible_nodes(main_root):
            if node.tag not in {w + "headerReference", w + "footerReference"}:
                continue
            kind = "header" if node.tag == w + "headerReference" else "footer"
            rel = relationships.get(node.get(r + "id", ""))
            if rel is None:
                raise ValueError("DOCX displayed header/footer reference has no relationship")
            target = local_target(rel, kind)
            if target not in story_roots:
                story_roots[target] = ET.fromstring(original.read(target))
                strip_nonvisible(story_roots[target])

        note_ids = {"footnotes": set(), "endnotes": set()}
        for root in story_roots.values():
            for node in visible_nodes(root):
                for kind, tag in (("footnotes", "footnoteReference"), ("endnotes", "endnoteReference")):
                    if node.tag == w + tag:
                        note_ids[kind].add(str(int(node.get(w + "id", ""))))
        for kind, ids in note_ids.items():
            if not ids:
                continue
            rel = next((node for node in relationships.values() if node.get("Type", "").endswith("/" + kind)), None)
            if rel is None:
                raise ValueError("DOCX displayed note reference has no relationship")
            target = local_target(rel, kind)
            root = ET.fromstring(original.read(target))
            retained_ids = set()
            for note in list(root):
                note_id = str(int(note.get(w + "id", "0")))
                if note.get(w + "type") in {"separator", "continuationSeparator", "continuationNotice"} or note_id not in ids:
                    root.remove(note)
                else:
                    retained_ids.add(note_id)
            if retained_ids != ids:
                raise ValueError("DOCX displayed note reference target is missing or a separator")
            strip_nonvisible(root)
            story_roots[target] = root
        parts = ["word/document.xml"] + sorted(name for name in story_roots if name != "word/document.xml")
        records: list[dict[str, Any]] = []
        for part in parts:
            root = story_roots[part]
            if part == "word/document.xml":
                document = root
            else:
                document = ET.Element(w + "document")
                body = ET.SubElement(document, w + "body")
                body.extend(list(root))
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as visible_package:
                visible_package.writestr("word/document.xml", ET.tostring(document, encoding="utf-8"))
                if styles_data is not None:
                    visible_package.writestr("word/styles.xml", styles_data)
            for record in extractor.extract_docx(buffer.getvalue()):
                record["locator"] = record["locator"].replace("document.xml/", part + "/", 1)
                record["part"] = part
                if part != "word/document.xml":
                    record["section"] = "<" + part.rsplit("/", 1)[-1] + ">"
                records.append(record)
    if not records:
        raise ValueError("DOCX contains no displayed paragraphs")
    return records


def scan_source(path: Path, *, source_role: str) -> list[dict[str, Any]]:
    data = path.read_bytes()
    if path.suffix.lower() == ".docx":
        digest = sha256_bytes(data)
        findings: list[dict[str, Any]] = []
        for index, record in enumerate(docx_visible_records(data), 1):
            # DOCX soft line breaks/tabs can divide CJK words; they must not
            # hide a current signal. Keep paragraph boundaries and original
            # displayed excerpts, and never change the candidate bytes.
            visible = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", record["text"])
            for finding in scan_lines([visible], source_role=source_role, source_path=path,
                                      source_sha256=digest, markdown_sections=False):
                finding.update({"locator": record["locator"], "line": index,
                                "section": record["section"], "paragraph_id": f"p{index:04d}",
                                "paragraph_kind": record["kind"], "docx_part": record["part"],
                                "excerpt": normalized_excerpt(record["text"])})
                finding["finding_id"] = finding_id(
                    source_role=source_role, source_sha256=digest, locator=record["locator"],
                    section=record["section"], rule_id=finding["rule_id"],
                    match=finding["match"], text=visible,
                )
                findings.append(finding)
        return sorted(findings, key=lambda item: (item["source_role"], item["source_path"], item["line"], item["rule_id"]))
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"UTF-8 text required for positive-argumentation review: {path}: {error}") from error
    return scan_lines(
        text.splitlines(),
        source_role=source_role,
        source_path=path,
        source_sha256=sha256_bytes(data),
        markdown_sections=path.suffix.lower() in {".md", ".markdown"},
    )


def source_binding(path: Path, role: str) -> dict[str, str]:
    return {"role": role, "path": str(path), "sha256": file_sha256(path)}


def load_visual_manifest(path: Path) -> dict[str, Any]:
    path = path.expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"visual manifest not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    assets = raw.get("assets")
    visible_sources = raw.get("visible_text_sources")
    if not isinstance(assets, list) or not isinstance(visible_sources, list):
        raise ValueError("visual manifest requires assets and visible_text_sources lists")

    def resolve_entry(entry: dict[str, Any], *, expected_id: int | None = None) -> dict[str, Any]:
        if not isinstance(entry, dict) or not str(entry.get("path", "")).strip():
            raise ValueError("visual manifest entries require a path")
        item_path = Path(str(entry["path"]))
        if not item_path.is_absolute():
            item_path = (path.parent / item_path).resolve()
        else:
            item_path = item_path.expanduser().resolve()
        if not item_path.is_file():
            raise ValueError(f"visual manifest file not found: {item_path}")
        actual_sha = file_sha256(item_path)
        if str(entry.get("sha256", "")) != actual_sha:
            raise ValueError(f"visual manifest SHA mismatch: {item_path}")
        if expected_id is not None and entry.get("id") != expected_id:
            raise ValueError("visual asset ids must be contiguous 1..N")
        return {"id": expected_id, "path": str(item_path), "sha256": actual_sha}

    normalized_assets = [
        resolve_entry(entry, expected_id=index)
        for index, entry in enumerate(assets, 1)
    ]
    normalized_sources = [resolve_entry(entry) for entry in visible_sources]
    source_paths = tuple(Path(item["path"]) for item in normalized_sources)
    return {
        "path": str(path),
        "sha256": file_sha256(path),
        "assets": normalized_assets,
        "visible_text_sources": normalized_sources,
        "visible_text_source_paths": source_paths,
        "visual_artifact_count": len(normalized_assets),
    }


def build_inventory(candidate: Path, supplementals: Sequence[Path]) -> dict[str, Any]:
    bindings = [source_binding(candidate, "candidate")]
    findings = scan_source(candidate, source_role="candidate")
    for path in supplementals:
        bindings.append(source_binding(path, "supplemental"))
        findings.extend(scan_source(path, source_role="supplemental"))
    findings.sort(key=lambda item: (item["source_role"], item["source_path"], item["line"], item["rule_id"]))
    return {"source_bindings": bindings, "findings": findings}


def make_review_template(
    *, candidate: Path, supplementals: Sequence[Path], feedback_revision: int,
    visual_artifact_count: int, visual_manifest_binding: dict[str, str] | None = None,
) -> dict[str, Any]:
    inventory = build_inventory(candidate, supplementals)
    return {
        "schema_version": "1.0",
        "validator": {"name": VALIDATOR_NAME, "version": VALIDATOR_VERSION},
        "document_type": "feasibility_study",
        "feedback_revision": feedback_revision,
        "author_id": "",
        "reviewer_id": "",
        "reviewer": "",
        "reviewer_independence_attested": False,
        "reviewed_full_text": False,
        "reviewed_from_start": False,
        "argumentation_voice_status": "NOT_REVIEWED",
        "positive_argumentation_status": "NOT_REVIEWED",
        "user_feedback_regression_status": "NOT_REVIEWED",
        "visual_text_review_status": "NOT_REVIEWED",
        "visual_artifact_count": visual_artifact_count,
        "reviewed_visual_artifact_numbers": [],
        "visual_manifest_binding": visual_manifest_binding,
        "source_bindings": inventory["source_bindings"],
        "findings": [
            {
                **finding,
                "disposition": "UNREVIEWED",
                "status": "open",
                "exception_type": "",
                "reason": "",
            }
            for finding in inventory["findings"]
        ],
    }


def is_centralized_section(section: str) -> bool:
    return any(cue in section for cue in CENTRALIZED_SECTION_CUES)


def validate_review(
    *, candidate: Path, supplementals: Sequence[Path], feedback_revision: int,
    visual_artifact_count: int, review: dict[str, Any],
    visual_manifest_binding: dict[str, str] | None = None,
) -> dict[str, Any]:
    inventory = build_inventory(candidate, supplementals)
    failures: list[dict[str, Any]] = []

    if review.get("document_type") != "feasibility_study":
        failures.append({"type": "review_document_type", "expected": "feasibility_study"})
    if int(review.get("feedback_revision", -1)) != feedback_revision:
        failures.append(
            {
                "type": "feedback_revision_mismatch",
                "expected": feedback_revision,
                "actual": review.get("feedback_revision"),
            }
        )
    author_id = str(review.get("author_id", "")).strip()
    reviewer_id = str(review.get("reviewer_id", "")).strip()
    if not author_id or not reviewer_id or author_id == reviewer_id:
        failures.append({"type": "independent_reviewer_identity", "author_id": author_id, "reviewer_id": reviewer_id})
    if review.get("reviewer_independence_attested") is not True:
        failures.append({"type": "reviewer_independence_not_attested"})
    if not str(review.get("reviewer", "")).strip():
        failures.append({"type": "reviewer_missing"})
    if review.get("reviewed_full_text") is not True or review.get("reviewed_from_start") is not True:
        failures.append({"type": "full_text_review_missing"})
    for field in REQUIRED_REVIEW_STATUSES:
        if review.get(field) != "PASS":
            failures.append({"type": "required_review_status", "field": field, "actual": review.get(field)})
    if int(review.get("visual_artifact_count", -1)) != visual_artifact_count:
        failures.append(
            {
                "type": "visual_artifact_count_mismatch",
                "expected": visual_artifact_count,
                "actual": review.get("visual_artifact_count"),
            }
        )
    expected_visuals = list(range(1, visual_artifact_count + 1))
    if review.get("reviewed_visual_artifact_numbers") != expected_visuals:
        failures.append(
            {
                "type": "visual_artifacts_not_fully_reviewed",
                "expected": expected_visuals,
                "actual": review.get("reviewed_visual_artifact_numbers"),
            }
        )
    if visual_artifact_count > 0 and not supplementals:
        failures.append({"type": "visual_text_source_binding_missing"})
    if visual_manifest_binding is not None and review.get("visual_manifest_binding") != visual_manifest_binding:
        failures.append(
            {
                "type": "visual_manifest_binding_mismatch",
                "expected": visual_manifest_binding,
                "actual": review.get("visual_manifest_binding"),
            }
        )

    expected_bindings = {
        (item["role"], item["path"]): item["sha256"] for item in inventory["source_bindings"]
    }
    review_bindings = {
        (str(item.get("role")), str(item.get("path"))): str(item.get("sha256"))
        for item in review.get("source_bindings", []) if isinstance(item, dict)
    }
    if expected_bindings != review_bindings:
        failures.append(
            {
                "type": "source_binding_mismatch",
                "expected": expected_bindings,
                "actual": review_bindings,
            }
        )

    review_findings = {
        str(item.get("finding_id")): item
        for item in review.get("findings", []) if isinstance(item, dict) and item.get("finding_id")
    }
    current_ids = {str(item["finding_id"]) for item in inventory["findings"]}
    for finding in inventory["findings"]:
        fid = str(finding["finding_id"])
        disposition = review_findings.get(fid)
        if disposition is None:
            failures.append({"type": "signal_unreviewed", "finding": finding})
            continue
        action = str(disposition.get("disposition", ""))
        status = str(disposition.get("status", ""))
        reason = str(disposition.get("reason", "")).strip()
        permitted = RULE_ALLOWED_DISPOSITIONS.get(str(finding["rule_id"]), set())
        if action not in ALLOWED_DISPOSITIONS or action not in permitted or status != "closed" or len(reason) < 6:
            failures.append(
                {
                    "type": "invalid_disposition",
                    "finding": finding,
                    "disposition": action,
                    "status": status,
                    "reason": reason,
                }
            )
            continue
        if action == "centralized_condition" and not is_centralized_section(str(finding["section"])):
            failures.append({"type": "condition_not_centralized", "finding": finding})
        if action == "not_frontstage" and finding["source_role"] != "supplemental":
            failures.append({"type": "candidate_marked_not_frontstage", "finding": finding})
        if action == "legal_financial_exception":
            exception_type = str(disposition.get("exception_type", ""))
            allowed_exception_types = RULE_ALLOWED_EXCEPTION_TYPES.get(str(finding["rule_id"]), set())
            if exception_type not in EXCEPTION_TYPES or exception_type not in allowed_exception_types:
                failures.append(
                    {
                        "type": "invalid_exception_type",
                        "finding": finding,
                        "exception_type": exception_type,
                    }
                )

    stale_review_ids = sorted(set(review_findings) - current_ids)
    if stale_review_ids:
        failures.append({"type": "stale_review_findings", "finding_ids": stale_review_ids})

    status = "PASS" if not failures else "FAIL"
    return {
        "status": status,
        "schema_version": "1.0",
        "validator": {"name": VALIDATOR_NAME, "version": VALIDATOR_VERSION},
        "decision": {
            "status": status,
            "reason": (
                "FS_POSITIVE_ARGUMENTATION_FIT_PASS"
                if status == "PASS"
                else "FS_POSITIVE_ARGUMENTATION_FIT_FAIL"
            ),
            "release_eligible": status == "PASS",
        },
        "candidate": source_binding(candidate, "candidate"),
        "feedback_revision": feedback_revision,
        "visual_artifact_count": visual_artifact_count,
        "visual_manifest_binding": visual_manifest_binding,
        "supplemental_sources": [source_binding(path, "supplemental") for path in supplementals],
        "signal_count": len(inventory["findings"]),
        "unresolved_count": len(failures),
        "failures": failures,
        "review_summary": {
            "reviewer": review.get("reviewer"),
            "argumentation_voice_status": review.get("argumentation_voice_status"),
            "positive_argumentation_status": review.get("positive_argumentation_status"),
            "user_feedback_regression_status": review.get("user_feedback_regression_status"),
            "visual_text_review_status": review.get("visual_text_review_status"),
        },
        "findings": inventory["findings"],
    }


def self_test() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="beiming-positive-argumentation-") as tmp:
        root = Path(tmp)
        bad = root / "bad.md"
        bad.write_text(
            "# 第三章 项目需求分析与产出方案\n\n"
            "## 3.2 市场需求与区域供给\n\n"
            "数据反映区域农产品供给基础，但不直接等同于本项目租赁需求。\n\n"
            "18元/平方米·月和60%出租率不能写成区域市场均价或已实现出租率。\n",
            encoding="utf-8",
        )
        bad_template = make_review_template(candidate=bad, supplementals=(), feedback_revision=2, visual_artifact_count=0)
        bad_result = validate_review(
            candidate=bad,
            supplementals=(),
            feedback_revision=2,
            visual_artifact_count=0,
            review=bad_template,
        )
        rows.append(
            {
                "id": "PA1",
                "name": "teacher/user named defensive wording is blocked",
                "expected": "FAIL",
                "actual": bad_result["decision"]["status"],
            }
        )

        laundering_review = json.loads(json.dumps(bad_template, ensure_ascii=False))
        laundering_review.update(
            {
                "author_id": "author-agent",
                "reviewer_id": "independent-language-reviewer",
                "reviewer": "independent-language-reviewer",
                "reviewer_independence_attested": True,
                "reviewed_full_text": True,
                "reviewed_from_start": True,
                "argumentation_voice_status": "PASS",
                "positive_argumentation_status": "PASS",
                "user_feedback_regression_status": "PASS",
                "visual_text_review_status": "PASS",
            }
        )
        for item in laundering_review["findings"]:
            item.update(
                {
                    "disposition": "legal_financial_exception",
                    "status": "closed",
                    "exception_type": "professional_condition",
                    "reason": "试图把普通否定句包装成专业例外",
                }
            )
        laundering_result = validate_review(
            candidate=bad,
            supplementals=(),
            feedback_revision=2,
            visual_artifact_count=0,
            review=laundering_review,
        )
        rows.append(
            {
                "id": "PA1B",
                "name": "ordinary defensive wording cannot be laundered as a professional exception",
                "expected": "FAIL",
                "actual": laundering_result["decision"]["status"],
            }
        )

        good = root / "good.md"
        good.write_text(
            "# 第三章 项目需求分析与产出方案\n\n"
            "## 3.2 市场需求与区域供给\n\n"
            "区域农产品生产和批发主体为项目招商方向与业态配置提供支撑。\n\n"
            "财务测算采用18元/平方米·月和60%出租率作为基准经营情景。\n",
            encoding="utf-8",
        )
        good_review = make_review_template(candidate=good, supplementals=(), feedback_revision=2, visual_artifact_count=0)
        good_review.update(
            {
                "author_id": "author-agent",
                "reviewer_id": "independent-language-reviewer",
                "reviewer": "independent-language-reviewer",
                "reviewer_independence_attested": True,
                "reviewed_full_text": True,
                "reviewed_from_start": True,
                "argumentation_voice_status": "PASS",
                "positive_argumentation_status": "PASS",
                "user_feedback_regression_status": "PASS",
                "visual_text_review_status": "PASS",
            }
        )
        good_result = validate_review(
            candidate=good,
            supplementals=(),
            feedback_revision=2,
            visual_artifact_count=0,
            review=good_review,
        )
        rows.append(
            {
                "id": "PA2",
                "name": "direct positive project wording passes after full review",
                "expected": "PASS",
                "actual": good_result["decision"]["status"],
            }
        )

        risk = root / "risk.md"
        risk.write_text(
            "# 第十一章 项目风险管控方案\n\n"
            "## 11.3 风险应急预案\n\n"
            "发生火警时立即停止经营并疏散人员。\n",
            encoding="utf-8",
        )
        risk_review = make_review_template(candidate=risk, supplementals=(), feedback_revision=3, visual_artifact_count=0)
        risk_review.update(
            {
                "author_id": "author-agent",
                "reviewer_id": "independent-language-reviewer",
                "reviewer": "independent-language-reviewer",
                "reviewer_independence_attested": True,
                "reviewed_full_text": True,
                "reviewed_from_start": True,
                "argumentation_voice_status": "PASS",
                "positive_argumentation_status": "PASS",
                "user_feedback_regression_status": "PASS",
                "visual_text_review_status": "PASS",
            }
        )
        for item in risk_review["findings"]:
            item.update(
                {
                    "disposition": "legal_financial_exception",
                    "status": "closed",
                    "exception_type": "emergency_stop",
                    "reason": "风险应急章节中的人身安全停业动作",
                }
            )
        risk_result = validate_review(
            candidate=risk,
            supplementals=(),
            feedback_revision=3,
            visual_artifact_count=0,
            review=risk_review,
        )
        rows.append(
            {
                "id": "PA3",
                "name": "narrow emergency exception passes with explicit disposition",
                "expected": "PASS",
                "actual": risk_result["decision"]["status"],
            }
        )

        stale_review = json.loads(json.dumps(good_review, ensure_ascii=False))
        good.write_text(good.read_text("utf-8") + "\n项目形成新的招商安排。\n", "utf-8")
        stale_result = validate_review(
            candidate=good,
            supplementals=(),
            feedback_revision=2,
            visual_artifact_count=0,
            review=stale_review,
        )
        rows.append(
            {
                "id": "PA4",
                "name": "stale candidate SHA is blocked",
                "expected": "FAIL",
                "actual": stale_result["decision"]["status"],
            }
        )

        visual = root / "visual.md"
        visual.write_text("# 第一章 概述\n\n项目形成清晰的招商与运营安排。\n", "utf-8")
        visual_review = make_review_template(
            candidate=visual,
            supplementals=(),
            feedback_revision=4,
            visual_artifact_count=1,
        )
        visual_review.update(
            {
                "author_id": "author-agent",
                "reviewer_id": "independent-language-reviewer",
                "reviewer": "independent-language-reviewer",
                "reviewer_independence_attested": True,
                "reviewed_full_text": True,
                "reviewed_from_start": True,
                "argumentation_voice_status": "PASS",
                "positive_argumentation_status": "PASS",
                "user_feedback_regression_status": "PASS",
                "visual_text_review_status": "PASS",
                "reviewed_visual_artifact_numbers": [1],
            }
        )
        visual_result = validate_review(
            candidate=visual,
            supplementals=(),
            feedback_revision=4,
            visual_artifact_count=1,
            review=visual_review,
        )
        rows.append(
            {
                "id": "PA5",
                "name": "visual artifacts require a bound visible-text source",
                "expected": "FAIL",
                "actual": visual_result["decision"]["status"],
            }
        )

    failures = [row["id"] for row in rows if row["expected"] != row["actual"]]
    return {"status": "PASS" if not failures else "FAIL", "checks": rows, "failures": failures}


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fail-closed feasibility positive-argumentation review gate."
    )
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--visual-manifest", type=Path)
    parser.add_argument("--feedback-revision", type=int)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--init-review", type=Path)
    parser.add_argument("--json-output", type=Path)
    parser.add_argument("--self-test", action="store_true")
    return parser.parse_args(argv)


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    if args.self_test:
        report = self_test()
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["status"] == "PASS" else 1
    if args.candidate is None or args.feedback_revision is None or args.visual_manifest is None:
        print("error: --candidate, --feedback-revision and --visual-manifest are required", file=sys.stderr)
        return 2
    candidate = args.candidate.expanduser().resolve()
    if not candidate.is_file():
        print(f"error: source file not found: {candidate}", file=sys.stderr)
        return 2
    try:
        visual_manifest = load_visual_manifest(args.visual_manifest)
    except (ValueError, json.JSONDecodeError) as error:
        print(f"error: invalid visual manifest: {error}", file=sys.stderr)
        return 2
    supplementals = visual_manifest["visible_text_source_paths"]
    visual_artifact_count = int(visual_manifest["visual_artifact_count"])
    visual_manifest_binding = {
        "path": str(visual_manifest["path"]),
        "sha256": str(visual_manifest["sha256"]),
    }
    if args.init_review:
        template = make_review_template(
            candidate=candidate,
            supplementals=supplementals,
            feedback_revision=args.feedback_revision,
            visual_artifact_count=visual_artifact_count,
            visual_manifest_binding=visual_manifest_binding,
        )
        write_json(args.init_review.expanduser().resolve(), template)
        report = {
            "status": "FAIL",
            "decision": {
                "status": "FAIL",
                "reason": "FS_POSITIVE_ARGUMENTATION_REVIEW_REQUIRED",
                "release_eligible": False,
            },
            "review_template": str(args.init_review.expanduser().resolve()),
            "signal_count": len(template["findings"]),
        }
    elif args.review:
        review_path = args.review.expanduser().resolve()
        if not review_path.is_file():
            print(f"error: review file not found: {review_path}", file=sys.stderr)
            return 2
        review = json.loads(review_path.read_text(encoding="utf-8"))
        report = validate_review(
            candidate=candidate,
            supplementals=supplementals,
            feedback_revision=args.feedback_revision,
            visual_artifact_count=visual_artifact_count,
            visual_manifest_binding=visual_manifest_binding,
            review=review,
        )
        report["review_path"] = str(review_path)
        report["review_sha256"] = file_sha256(review_path)
    else:
        inventory = build_inventory(candidate, supplementals)
        report = {
            "status": "FAIL",
            "decision": {
                "status": "FAIL",
                "reason": "FS_POSITIVE_ARGUMENTATION_REVIEW_REQUIRED",
                "release_eligible": False,
            },
            "candidate": source_binding(candidate, "candidate"),
            "supplemental_sources": [source_binding(path, "supplemental") for path in supplementals],
            "feedback_revision": args.feedback_revision,
            "visual_artifact_count": visual_artifact_count,
            "visual_manifest_binding": visual_manifest_binding,
            "signal_count": len(inventory["findings"]),
            "findings": inventory["findings"],
        }
    if args.json_output:
        write_json(args.json_output.expanduser().resolve(), report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["decision"]["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
