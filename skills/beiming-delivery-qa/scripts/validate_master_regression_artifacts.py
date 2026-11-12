#!/usr/bin/env python3
"""Fail-closed BeiMing regression audit for final DOCX/WPS artifacts.

The script finds candidates mechanically. Human exceptions are allowed only when
they are explicit, reasoned, and bound to the current feedback revision.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


# Feedback revision is a project counter, not a date or format version.
# New work always uses V3; V1/V2 are historical audit profiles only.
FEASIBILITY_FORMAT_PROFILE_V1 = "FS_USER_FORMAT_20260826_V1"
FEASIBILITY_FORMAT_PROFILE_V2 = "FS_USER_FORMAT_20260904_V2"
FEASIBILITY_FORMAT_PROFILE_V3 = "FS_USER_FORMAT_20260923_V3"
SUPPORTED_FEASIBILITY_FORMAT_PROFILES = {
    FEASIBILITY_FORMAT_PROFILE_V1,
    FEASIBILITY_FORMAT_PROFILE_V2,
    FEASIBILITY_FORMAT_PROFILE_V3,
}
FORMAL_ENGINEERING_FORMAT_PROFILE = "FORMAL_ENGINEERING_FORMAT_20260923_V1"


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path | None, default: Any) -> Any:
    if path is None:
        return default
    return json.loads(path.read_text("utf-8"))


def normalize(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z\u3400-\u9fff]", "", text)


def bigrams(text: str) -> set[str]:
    value = normalize(text)
    return {value[index:index + 2] for index in range(max(0, len(value) - 1))}


def paragraph_text(node: ET.Element) -> str:
    pieces: list[str] = []
    for child in node.iter():
        if child.tag == W + "t" and child.text:
            pieces.append(child.text)
        elif child.tag == W + "tab":
            pieces.append("\t")
        elif child.tag in {W + "br", W + "cr"}:
            pieces.append("\n")
    return "".join(pieces).strip()


def paragraph_style(node: ET.Element) -> str:
    ppr = node.find(W + "pPr")
    if ppr is None:
        return ""
    style = ppr.find(W + "pStyle")
    return "" if style is None else style.attrib.get(W + "val", "")


def inferred_heading_level(text: str) -> int | None:
    value = text.strip()
    if re.match(r"^(?:第[一二三四五六七八九十百0-9]+章|附录)", value):
        return 1
    decimal = re.match(r"^(\d+(?:[.．]\d+)+)(?=[、.．\s\u3400-\u9fff]|$)", value)
    if decimal:
        return len(re.findall(r"[.．]", decimal.group(1))) + 1
    if re.match(r"^[一二三四五六七八九十百]+[、.]", value):
        return 2
    if re.match(r"^[（(][一二三四五六七八九十百0-9]+[）)]", value):
        return 3
    return None


def canonical_heading_title(text: str) -> str:
    """Remove common Chinese heading numbers before exact terminology checks."""
    value = text.strip().replace("．", ".")
    value = re.sub(r"^(?:第[一二三四五六七八九十百0-9]+章|附录[一二三四五六七八九十百0-9]*)\s*", "", value)
    value = re.sub(
        r"^(?:\d+(?:\.\d+)+|\d+)(?:[、.\s]+|(?=[\u3400-\u9fff]))",
        "",
        value,
    )
    value = re.sub(r"^[一二三四五六七八九十百]+[、.]\s*", "", value)
    value = re.sub(r"^[（(][一二三四五六七八九十百0-9]+[）)]\s*", "", value)
    return value.strip("。．.、 \t")


AUTO_NUMBER_HEADING_SIGNAL = re.compile(
    r"项目定位|应用对象|应用场景|服务对象|目标客户|目标用户|业务场景|"
    r"产品功能|产品说明|产品与服务|服务内容|解决方案|"
    r"核心价值|客户价值|建设目标|项目价值|"
    r"采购主体|采购机制|合同范围|收费模式|商业模式|"
    r"交付组织|交付流程|实施流程|验收流程|验收机制|生产交付|"
    r"购买对象|交付结构|客户购买对象卡|资料角色图|后台主张台账|"
    r"customer_buying_object|payer|buyer_job|purchased_deliverable|"
    r"external_product_identity|source_role_map|frontstage_heading_map",
    re.IGNORECASE,
)


def automatic_number_heading_level(node: ET.Element, text: str) -> int | None:
    num_pr = node.find(f"{W}pPr/{W}numPr")
    if num_pr is None:
        return None
    level_node = num_pr.find(W + "ilvl")
    level_value = None if level_node is None else level_node.attrib.get(W + "val")
    level = int(level_value) + 1 if level_value is not None and level_value.isdigit() else 2
    if AUTO_NUMBER_HEADING_SIGNAL.search(text):
        return level
    if level >= 2 and len(normalize(text)) <= 40 and not re.search(r"[。；：]", text):
        return level
    return None


def iter_paragraph_nodes(
    node: ET.Element, container: str = "body"
) -> Any:
    for child in node:
        if child.tag == W + "p":
            yield child, container
            continue
        next_container = container
        if child.tag in {W + "tbl", W + "tc"}:
            next_container = "table"
        elif child.tag == W + "sdt":
            next_container = "sdt"
        yield from iter_paragraph_nodes(child, next_container)


def extract_docx(docx: Path) -> dict[str, Any]:
    with zipfile.ZipFile(docx) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
        heading_styles: set[str] = set()
        heading_style_levels: dict[str, int] = {}
        toc_styles: set[str] = set()
        if "word/styles.xml" in archive.namelist():
            styles_root = ET.fromstring(archive.read("word/styles.xml"))
            for style_node in styles_root.findall(W + "style"):
                if style_node.attrib.get(W + "type") != "paragraph":
                    continue
                style_id = style_node.attrib.get(W + "styleId", "")
                name_node = style_node.find(W + "name")
                name = "" if name_node is None else name_node.attrib.get(W + "val", "")
                if "toc" in name.lower() or "目录" in name:
                    toc_styles.add(style_id)
                outline = style_node.find(f"{W}pPr/{W}outlineLvl")
                outline_value = None if outline is None else outline.attrib.get(W + "val")
                name_level = re.search(r"(?:heading|标题)\s*([1-9])", name, re.IGNORECASE)
                style_level = (
                    int(outline_value) + 1
                    if outline_value is not None and outline_value.isdigit()
                    else int(name_level.group(1)) if name_level else None
                )
                if "heading" in name.lower() or "标题" in name or (
                    outline_value is not None and outline_value.isdigit() and int(outline_value) <= 8
                ):
                    heading_styles.add(style_id)
                    if style_level is not None:
                        heading_style_levels[style_id] = style_level
        body = root.find(W + "body")
        if body is None:
            raise ValueError("word/document.xml has no body")
        records: list[dict[str, Any]] = []
        heading = "<front-matter>"
        heading_stack: list[tuple[int, str]] = []
        counter = 0
        seen_body_heading = False

        for child, container in iter_paragraph_nodes(body):
            text = paragraph_text(child)
            if not text:
                continue
            style = paragraph_style(child)
            style_lower = style.lower().replace(" ", "")
            is_toc = style in toc_styles or "toc" in style_lower
            direct_outline = child.find(f"{W}pPr/{W}outlineLvl")
            direct_level_value = None if direct_outline is None else direct_outline.attrib.get(W + "val")
            auto_number_level = automatic_number_heading_level(child, text)
            heading_level = None if is_toc else (
                int(direct_level_value) + 1
                if direct_level_value is not None and direct_level_value.isdigit()
                else heading_style_levels.get(style) or inferred_heading_level(text) or auto_number_level
            )
            is_heading = bool(
                container in {"body", "sdt"} and not is_toc and (
                    style in heading_styles
                    or "heading" in style_lower
                    or heading_level is not None
                )
            )
            parent_heading = ""
            if is_heading:
                level = heading_level or 1
                while heading_stack and heading_stack[-1][0] >= level:
                    heading_stack.pop()
                parent_heading = heading_stack[-1][1] if heading_stack else ""
                heading_stack.append((level, text))
                heading = text
                seen_body_heading = True
            counter += 1
            records.append({
                "id": f"P{counter:04d}",
                "text": text,
                "style": style,
                "heading": heading,
                "is_heading": is_heading,
                "heading_level": heading_level,
                "parent_heading": parent_heading,
                "container": container,
                "before_first_heading": not seen_body_heading and not is_heading,
            })

        for part_name in sorted(
            name for name in archive.namelist()
            if re.fullmatch(r"word/(?:header|footer)\d+\.xml", name)
        ):
            part_container = "header" if "/header" in part_name else "footer"
            part_root = ET.fromstring(archive.read(part_name))
            for child, nested_container in iter_paragraph_nodes(part_root, part_container):
                text = paragraph_text(child)
                if not text:
                    continue
                style = paragraph_style(child)
                counter += 1
                records.append({
                    "id": f"P{counter:04d}",
                    "text": text,
                    "style": style,
                    "heading": f"<{part_container}>",
                    "is_heading": False,
                    "heading_level": None,
                    "parent_heading": "",
                    "container": (
                        nested_container if nested_container == "table" else part_container
                    ),
                    "before_first_heading": False,
                })
        tables = len(list(root.iter(W + "tbl")))
        images = len([
            name for name in archive.namelist()
            if name.startswith("word/media/") and not name.endswith("/")
        ])
    return {"records": records, "tables": tables, "images": images}


def infer_artifact_document_type(
    release: dict[str, Any], records: list[dict[str, Any]], candidate_name: str
) -> str | None:
    markers = (
        ("融资计划书", "financing_plan"),
        ("可行性研究报告", "feasibility_study"),
        ("预可行性研究报告", "feasibility_study"),
        ("尽职调查报告", "due_diligence"),
        ("实施方案", "implementation_plan"),
        ("商业计划书", "business_plan"),
        ("项目建议书", "project_proposal"),
    )

    def detected(blob: str) -> set[str]:
        found = {document_type for marker, document_type in markers if marker in blob}
        if not found and engineering_title(blob) and re.search(r"(?:优化|实施|整改|建设|施工|技术)方案", blob):
            found.add("implementation_plan")
        return found

    cover_records = [
        str(record.get("text", "")) for record in records[:12]
        if "title" in str(record.get("style", "")).lower()
    ]
    if not cover_records and records:
        cover_records = [str(records[0].get("text", ""))]
    identity_blob = "\n".join((
        str(release.get("document_title", "")),
        candidate_name,
        *cover_records,
    ))
    identity_types = detected(identity_blob)
    if len(identity_types) == 1:
        return next(iter(identity_types))
    if len(identity_types) > 1:
        return "ambiguous"

    visible = "\n".join(str(record.get("text", "")) for record in records[:40])
    visible_types = detected(visible)
    if len(visible_types) == 1:
        return next(iter(visible_types))
    if len(visible_types) > 1:
        return "ambiguous"
    return "unknown"


def engineering_title(text: str) -> bool:
    """Recognize engineering identity without treating a generic business section as one."""
    if re.search(r"工程|施工|绿化|质量缺陷|技术优化|建筑|基础设施|改扩建|建设项目", text):
        # Content/community engineering is not a construction engineering report.
        if re.search(r"(?:内容|社群|微信|知识库|人才|品牌|渠道)工程", text) and not re.search(r"施工|绿化|质量缺陷|建筑|改扩建", text):
            return False
        return True
    return bool(re.search(r"建设", text) and not re.search(r"微信|社群|内容|账号|团队|体系|知识库|品牌|渠道|制度", text))


def formal_engineering_applicability(
    document_type: str, release: dict[str, Any], records: list[dict[str, Any]]
) -> dict[str, Any]:
    if document_type == "feasibility_study":
        return {"applicable": True, "basis": "feasibility_study"}
    if document_type == "project_proposal":
        # Project proposals use the formal engineering register and layout
        # (beiming-project-proposal SKILL.md, profile 20261003).
        return {"applicable": True, "basis": "project_proposal"}
    if document_type != "implementation_plan":
        return {"applicable": False, "basis": "other_document_type"}
    if release.get("writing_register") == "formal_engineering":
        return {"applicable": True, "basis": "writing_register=formal_engineering"}
    titles = [str(release.get("document_title", ""))]
    for index, record in enumerate(records):
        if index == 0 or "title" in str(record.get("style", "")).lower() or record.get("is_heading"):
            titles.append(str(record.get("text", "")))
    matched = [title for title in titles if engineering_title(title)]
    return {"applicable": bool(matched), "basis": "visible_engineering_title" if matched else "non_engineering_implementation_plan", "matched_titles": matched}


def load_companion(name: str) -> Any:
    """Load this installed suite's actual companion, never an unrelated PYTHONPATH copy."""
    path = Path(__file__).resolve().with_name(name + ".py")
    module_name = "beiming_master_" + name
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load companion validator: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def formal_engineering_findings(
    docx: Path,
    docx_info: dict[str, Any],
    release: dict[str, Any],
    document_type: str,
    review: Any = None,
    *,
    historical_review: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Recheck physical prose and OOXML. External PASS declarations are not inputs."""
    applicability = formal_engineering_applicability(document_type, release, docx_info["records"])
    report: dict[str, Any] = {"applicability": applicability, "historical_artifact_review": historical_review}
    if not applicability["applicable"]:
        return [], report
    findings: list[dict[str, Any]] = []
    current_sha = sha256_file(docx)
    try:
        copy_validator = load_companion("validate_formal_engineering_copy")
        copy_report = copy_validator.validate(docx, review, document_type, historical_review=historical_review)
        report["copy"] = {
            "status": copy_report.get("status"),
            "input_sha256": copy_report.get("input", {}).get("sha256"),
            "signal_count": len(copy_report.get("signals", [])),
            "unclosed_signal_ids": copy_report.get("unclosed_signal_ids", []),
            "review_validation": copy_report.get("review_validation"),
        }
        if copy_report.get("input", {}).get("sha256") != current_sha or copy_report.get("applicable_profile") != "formal_engineering":
            findings.append({"kind": "formal_engineering_copy_binding", "reason": "current_docx_sha_or_profile_mismatch"})
        if copy_report.get("status") != "PASS" or copy_report.get("gate_pass") is not True:
            findings.append({
                "kind": "formal_engineering_copy", "reason": "physical_copy_requires_independent_closure",
                "status": copy_report.get("status"), "unclosed_signal_ids": copy_report.get("unclosed_signal_ids", []),
                "review_errors": copy_report.get("review_validation", {}).get("errors", []),
            })
            unresolved = set(copy_report.get("unclosed_signal_ids", []))
            report["copy"]["unclosed_signals"] = [item for item in copy_report.get("signals", []) if item.get("signal_id") in unresolved]
    except (OSError, ValueError, KeyError, TypeError, ImportError, ET.ParseError, zipfile.BadZipFile) as exc:
        findings.append({"kind": "formal_engineering_copy", "reason": "physical_validator_failed", "error": str(exc)})
    try:
        format_validator = load_companion("validate_formal_engineering_format")
        # User layout instructions are authoritative only when supplied in the current
        # task contract. Font/color/table hard rules stay in the fixed current profile.
        task_contract = release.get("formal_engineering_task_contract")
        if task_contract is not None and not isinstance(task_contract, dict):
            raise ValueError("formal_engineering_task_contract must be an object")
        format_report = format_validator.validate_docx(docx, task_contract=task_contract)
        report["format"] = format_report
        if format_report.get("docx_sha256") != current_sha or format_report.get("profile_id") != FORMAL_ENGINEERING_FORMAT_PROFILE:
            findings.append({"kind": "formal_engineering_format_binding", "reason": "current_docx_sha_or_profile_mismatch"})
        if format_report.get("status") != "FORMAT_STRUCTURE_PASS" or format_report.get("structure_pass") is not True:
            if historical_review:
                # Still inspect and expose V3 differences, but an explicit historical
                # audit evaluates the older FS profile through its existing gates.
                # The final result is permanently ineligible for new-file release.
                report["format"]["enforcement"] = "current_profile_comparison_only_for_historical_artifact"
            else:
                findings.append({"kind": "formal_engineering_format", "reason": "physical_format_not_pass", "issues": format_report.get("issues", [])})
    except (OSError, ValueError, KeyError, TypeError, ImportError, ET.ParseError, zipfile.BadZipFile) as exc:
        findings.append({"kind": "formal_engineering_format", "reason": "physical_validator_failed", "error": str(exc)})
    if sha256_file(docx) != current_sha:
        findings.append({"kind": "formal_engineering_artifact_binding", "reason": "docx_changed_during_validation"})
    return findings, report


def text_layout_findings(docx: Path) -> list[dict[str, Any]]:
    """Markdown residue, inline formula symbols and run-together basis items."""
    try:
        report = load_companion("validate_docx_text_layout").validate(docx)
    except (OSError, ValueError, KeyError, ImportError, ET.ParseError, zipfile.BadZipFile) as exc:
        return [{"kind": "text_layout", "reason": "physical_validator_failed", "error": str(exc)}]
    return [
        {
            "kind": "text_layout",
            "rule_id": item.get("rule_id"),
            "paragraph": item.get("paragraph"),
            "text": item.get("excerpt", ""),
        }
        for item in report.get("findings", [])
    ]


def is_narrative(record: dict[str, Any]) -> bool:
    text = record["text"].strip()
    style = record["style"].lower().replace(" ", "")
    if record.get("container", "body") not in {"body", "sdt"}:
        return False
    if any(token in style for token in ("heading", "toc", "caption")):
        return False
    if len(normalize(text)) < 40:
        return False
    if re.match(r"^(?:表|图)\s*[附0-9一二三四五六七八九十-]+", text):
        return False
    return True


FRONTSTAGE_HEADING_FORBIDDEN = re.compile(
    r"客户购买对象卡|资料角色图|后台主张台账|外部产品身份|"
    r"customer_buying_object|payer|buyer_job|purchased_deliverable|"
    r"external_product_identity|source_role_map|frontstage_heading_map|"
    r"source_native_terminology_register|heading_function|section_role|body_anchor|"
    r"购买对象|交付结构"
, re.IGNORECASE)


def frontstage_heading_terminology_findings(
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Find backstage artifacts and nonprofessional terms in real DOCX headings."""
    findings: list[dict[str, Any]] = []
    for record in records:
        text = str(record.get("text", "")).strip()
        heading = str(record.get("heading", "")).strip()
        if not text or text != heading or heading == "<front-matter>":
            continue
        matched = FRONTSTAGE_HEADING_FORBIDDEN.search(text)
        if not matched:
            continue
        findings.append({
            "kind": "frontstage_heading_terminology",
            "paragraph": record.get("id", "<missing>"),
            "heading": text,
            "matched_term": matched.group(0),
            "reason": "backstage_or_nonprofessional_heading_term",
        })
    return findings


def frontstage_visible_label_terminology_findings(
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Scan TOC entries, captions and short standalone labels outside body prose."""
    findings: list[dict[str, Any]] = []
    for record in records:
        text = str(record.get("text", "")).strip()
        if not text:
            continue
        style = str(record.get("style", "")).lower().replace(" ", "")
        is_heading = bool(record.get("is_heading", False)) or text == str(record.get("heading", "")).strip()
        label_like = bool(
            not is_heading and (
                "toc" in style
                or "caption" in style
                or "题注" in style
                or "图题" in style
                or "表题" in style
                or re.search(r"\t\s*\d+\s*$", text)
                or re.match(r"^(?:表|图)\s*[附0-9一二三四五六七八九十百-]+", text)
                or re.match(r"^目录\s*[:：]", text)
                or re.fullmatch(r"(?:项目定位与购买对象|核心方案与交付结构)", text)
                or (
                    record.get("container") in {"header", "footer", "table", "sdt"}
                    and len(normalize(text)) <= 80
                    and not re.search(r"[。；]", text)
                )
                or (
                    record.get("before_first_heading") is True
                    and len(normalize(text)) <= 80
                    and not re.search(r"[。；]", text)
                )
            )
        )
        if not label_like:
            continue
        matched = FRONTSTAGE_HEADING_FORBIDDEN.search(text)
        if matched:
            findings.append({
                "kind": "frontstage_visible_label_terminology",
                "paragraph": record.get("id", "<missing>"),
                "text": text,
                "style": record.get("style", ""),
                "matched_term": matched.group(0),
                "reason": "backstage_or_nonprofessional_visible_label_term",
            })
    return findings


HEADING_FUNCTION_ROLES: dict[str, set[str]] = {
    "project_background": {"project_overview"},
    "project_status": {"project_overview"},
    "project_positioning": {"project_overview"},
    "application_scope": {"project_overview", "market"},
    "product_function": {"project_overview", "product"},
    "customer_value": {"project_overview", "value"},
    "procurement_contract": {"business_model", "market_entry", "procurement"},
    "delivery_execution": {"implementation", "production_delivery", "operations"},
    "other_professional": {
        "project_overview", "market", "product", "value", "business_model",
        "market_entry", "procurement", "implementation", "production_delivery",
        "operations", "team_governance", "finance_funding", "risk_control",
        "social_value",
    },
}

HEADING_FUNCTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "project_background": re.compile(r"项目背景|建设背景|行业背景|项目缘起"),
    "project_status": re.compile(r"项目进展|项目现状|发展阶段|阶段成果"),
    "project_positioning": re.compile(r"项目定位|项目概述|项目基本情况|项目名称与基本信息"),
    "application_scope": re.compile(r"应用对象|应用场景|服务对象|目标客户|业务场景"),
    "product_function": re.compile(r"产品功能|产品说明|产品与服务|服务内容|解决方案"),
    "customer_value": re.compile(r"核心价值|客户价值|建设目标|项目价值"),
    "procurement_contract": re.compile(r"采购主体|采购机制|合同范围|收费模式|商业模式"),
    "delivery_execution": re.compile(r"交付组织|交付流程|实施流程|验收流程|验收机制|生产交付"),
    "other_professional": re.compile(r".+"),
}

PROFESSIONAL_HEADING_TITLES: dict[str, set[str]] = {
    "project_background": {normalize(value) for value in (
        "项目背景", "建设背景", "行业背景", "项目缘起",
    )},
    "project_status": {normalize(value) for value in (
        "项目进展", "项目现状", "发展阶段", "阶段成果",
    )},
    "project_positioning": {normalize(value) for value in (
        "项目定位", "项目概述", "项目基本情况", "项目名称与基本信息",
    )},
    "application_scope": {normalize(value) for value in (
        "应用对象", "应用场景", "应用对象与应用场景", "服务对象", "目标客户",
        "目标客户与应用场景", "目标用户与应用场景", "服务对象与应用场景", "业务场景",
    )},
    "product_function": {normalize(value) for value in (
        "产品功能", "产品说明", "产品与服务内容", "产品功能与服务内容",
        "服务内容", "解决方案",
    )},
    "customer_value": {normalize(value) for value in (
        "核心价值", "客户价值", "建设目标", "项目价值", "客户价值与建设目标",
    )},
    "procurement_contract": {normalize(value) for value in (
        "采购主体", "采购机制", "合同范围", "收费模式", "商业模式", "采购主体与合同范围",
    )},
    "delivery_execution": {normalize(value) for value in (
        "交付组织", "交付流程", "实施流程", "验收流程", "验收机制", "生产交付",
        "交付组织与验收流程",
    )},
}

SENSITIVE_SUBHEADING_PATTERN = re.compile(
    r"项目定位|应用对象|应用场景|服务对象|目标客户|目标用户|业务场景|"
    r"产品功能|产品说明|产品与服务|服务内容|解决方案|"
    r"核心价值|客户价值|建设目标|项目价值|"
    r"采购主体|采购机制|合同范围|收费模式|商业模式|"
    r"交付组织|交付流程|实施流程|验收流程|验收机制|生产交付"
)

PARENT_ROLE_PATTERNS: dict[str, re.Pattern[str]] = {
    "project_overview": re.compile(r"项目概述|项目概况|项目介绍|项目总览|项目定位|项目与客户价值"),
    "market": re.compile(r"市场|需求|客户分析"),
    "product": re.compile(r"产品|技术|解决方案|创新"),
    "value": re.compile(r"价值|效益|目标"),
    "business_model": re.compile(r"商业模式|盈利模式|市场与商业模式|交易模式"),
    "market_entry": re.compile(r"市场进入|市场拓展|营销|渠道"),
    "procurement": re.compile(r"采购|招投标"),
    "implementation": re.compile(r"实施|落地|建设|推进计划"),
    "production_delivery": re.compile(r"生产|交付|供应链|履约"),
    "operations": re.compile(r"运营|运维|经营"),
    "team_governance": re.compile(r"团队|组织|治理|人才"),
    "finance_funding": re.compile(r"财务|融资|投资|资金"),
    "risk_control": re.compile(r"风险|保障|合规|控制"),
    "social_value": re.compile(r"社会价值|社会效益|综合效益|可持续"),
}

PROJECT_OVERVIEW_OPENING_PATTERNS: dict[str, re.Pattern[str]] = {
    "project_background": re.compile(r"背景|随着|当前|需求|政策|行业"),
    "project_status": re.compile(r"目前|当前|阶段|进展|已完成|正在|计划"),
    "project_positioning": re.compile(r"定位为|本项目(?:是|面向|旨在)|项目(?:是|面向|旨在)|对外产品为|是一项"),
    "application_scope": re.compile(r"面向|服务于|适用于|应用于|应用场景|服务对象|目标客户"),
    "product_function": re.compile(r"提供|主要功能|具备|产品功能|服务内容|由.+构成|解决方案"),
    "customer_value": re.compile(r"解决|提升|降低|实现|客户价值|项目价值|建设目标"),
}

PROCUREMENT_PERSPECTIVE_PATTERN = re.compile(
    r"购买|采购|订购|选购|购置|买单|买入|购入|采买|认购|承购|申购|预购|预订|预定|团购|竞购|赊购|代购|下单|签单|订单|销售|售卖|出售|发售|推销|成交|"
    r"合同|签约|签订|签署|协议|契约|商务条款|商业条款|"
    r"收费|报价|定价|价格|售价|单价|客单价|计价|计费|费用|租金|佣金|"
    r"(?:服务|订阅|许可|授权|使用|会员|平台|年|年度)费|"
    r"付款|付费|付钱|支付|缴费|交费|缴纳|收取|收款|结算|结款|回款|账期|应收|预付款|尾款|分期|"
    r"订阅|续费|租赁|租用|租借|承租|授权许可|有偿|对价|"
    r"交易方式|交易模式|交易结构|购买方|销售方|买方|卖方|付费方|"
    r"招标|投标|中标|开票|发票|验收条款"
)

GENERIC_OPENING_ANCHORS = {
    "客户", "服务", "项目", "问题", "价值", "平台", "方案", "管理", "产品", "系统",
}

OPENING_ANCHOR_CATEGORIES = {
    "project_name", "industry_object", "service_object", "application_scene",
    "business_process", "product_function",
}

GENERIC_MODIFIED_ANCHOR = re.compile(
    r"^(?:(?:智慧|数字|核心|目标|潜在|主要|综合|相关|各类|通用|新型|创新|专业|一体化))*"
    r"(?:客户|用户|服务|项目|问题|价值|平台|方案|管理|产品|系统)$"
)


def valid_opening_semantic_anchors(raw: Any) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        return []
    output: list[dict[str, str]] = []
    seen_values: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        anchor = normalize(str(item.get("value", "")))
        category = str(item.get("category", "")).strip()
        if (
            len(anchor) >= 3
            and category in OPENING_ANCHOR_CATEGORIES
            and anchor not in GENERIC_OPENING_ANCHORS
            and not GENERIC_MODIFIED_ANCHOR.fullmatch(anchor)
            and anchor not in seen_values
        ):
            seen_values.add(anchor)
            output.append({"value": anchor, "category": category})
    return output


def opening_role_profile(opening: str) -> dict[str, Any]:
    project_roles = {
        role: pattern.search(opening)
        for role, pattern in PROJECT_OVERVIEW_OPENING_PATTERNS.items()
    }
    procurement_hits = list(PROCUREMENT_PERSPECTIVE_PATTERN.finditer(opening))
    return {
        "project_roles": project_roles,
        "project_role_category_count": sum(1 for match in project_roles.values() if match),
        "procurement_hits": procurement_hits,
    }


def procurement_perspective_dominates(
    opening: str, expected_function: str, semantic_anchors: Any = None
) -> bool:
    profile = opening_role_profile(opening)
    procurement_hits = profile["procurement_hits"]
    return bool(procurement_hits)


def detected_opening_role(
    opening: str, expected_function: str, semantic_anchors: Any = None
) -> str:
    if procurement_perspective_dominates(opening, expected_function, semantic_anchors):
        return "procurement_contract"
    if expected_function == "project_positioning" and re.search(
        r"项目基本情况|项目概述|项目名称与基本信息", opening
    ):
        return expected_function
    profile = opening_role_profile(opening)
    if profile["project_roles"].get(expected_function) is not None:
        return expected_function
    for role, match in profile["project_roles"].items():
        if match is not None:
            return role
    if expected_function == "procurement_contract" and re.search(
        r"采购|合同|收费|付款|交易", opening
    ):
        return expected_function
    if expected_function == "delivery_execution" and re.search(
        r"交付|实施|验收|节点|责任", opening
    ):
        return expected_function
    return "other_professional" if opening.strip() else "unknown"


def section_openings_by_paragraph_id(records: list[dict[str, Any]]) -> dict[str, str]:
    heading_indices = [
        index for index, record in enumerate(records)
        if str(record.get("text", "")).strip() and (
            bool(record.get("is_heading", False))
            or str(record.get("text", "")).strip() == str(record.get("heading", "")).strip()
        )
    ]
    result: dict[str, str] = {}
    for position, start in enumerate(heading_indices):
        end = heading_indices[position + 1] if position + 1 < len(heading_indices) else len(records)
        opening = next((
            str(records[index].get("text", "")).strip()
            for index in range(start + 1, end)
            if not records[index].get("is_heading", False)
            and records[index].get("container", "body") in {"body", "sdt"}
            and str(records[index].get("text", "")).strip()
        ), "")
        result[str(records[start].get("id", "")).strip()] = opening
    return result


def heading_content_alignment_findings(
    records: list[dict[str, Any]],
    payload: dict[str, Any],
    candidate_sha: str,
    docx_sha: str,
) -> list[dict[str, Any]]:
    """Bind business-plan heading functions and body anchors to the current artifacts."""
    findings: list[dict[str, Any]] = []
    if not isinstance(payload, dict) or not payload:
        return [{"kind": "heading_content_alignment", "reason": "heading_map_missing"}]
    if payload.get("candidate_sha256") != candidate_sha:
        findings.append({
            "kind": "heading_content_alignment",
            "reason": "candidate_sha256_mismatch",
            "declared": payload.get("candidate_sha256"),
            "actual": candidate_sha,
        })
    if payload.get("docx_sha256") != docx_sha:
        findings.append({
            "kind": "heading_content_alignment",
            "reason": "docx_sha256_mismatch",
            "declared": payload.get("docx_sha256"),
            "actual": docx_sha,
        })
    rows = payload.get("frontstage_heading_map")
    if not isinstance(rows, list) or not rows:
        findings.append({"kind": "heading_content_alignment", "reason": "heading_map_missing"})
        return findings

    heading_indices = [
        index for index, record in enumerate(records)
        if str(record.get("text", "")).strip() and (
            bool(record.get("is_heading", False))
            or str(record.get("text", "")).strip() == str(record.get("heading", "")).strip()
        )
    ]
    actual_headings = [str(records[index].get("text", "")).strip() for index in heading_indices]
    canonical_headings = [canonical_heading_title(value) for value in actual_headings]
    normalized_headings = [normalize(value) for value in canonical_headings]
    section_bodies: list[str] = []
    section_openings: list[str] = []
    for position, start in enumerate(heading_indices):
        end = heading_indices[position + 1] if position + 1 < len(heading_indices) else len(records)
        section_records = [
            records[index] for index in range(start + 1, end)
            if not records[index].get("is_heading", False)
            and records[index].get("container", "body") in {"body", "sdt"}
            and str(records[index].get("text", "")).strip()
        ]
        section_bodies.append(normalize("\n".join(
            str(records[index].get("text", "")) for index in range(start + 1, end)
        )))
        section_openings.append(
            str(section_records[0].get("text", "")).strip() if section_records else ""
        )
    mapped_titles = {
        normalize(canonical_heading_title(str(row.get("heading", ""))))
        for row in rows if isinstance(row, dict)
    }
    mapped_instances = {
        (
            normalize(canonical_heading_title(str(row.get("heading", "")))),
            str(row.get("paragraph_id", "")).strip(),
        )
        for row in rows if isinstance(row, dict)
    }
    for position, record_index in enumerate(heading_indices):
        level = records[record_index].get("heading_level") or inferred_heading_level(actual_headings[position])
        canonical = canonical_headings[position]
        normalized_canonical = normalized_headings[position]
        paragraph_id = str(records[record_index].get("id", "")).strip()
        sensitive = bool(SENSITIVE_SUBHEADING_PATTERN.search(canonical))
        requires_mapping = bool(level and 2 <= int(level) <= 3)
        if requires_mapping and (normalized_canonical, paragraph_id) not in mapped_instances:
            reason = (
                "sensitive_heading_unmapped"
                if sensitive and normalized_canonical not in mapped_titles
                else "heading_instance_unmapped"
            )
            findings.append({
                "kind": "heading_content_alignment",
                "reason": reason,
                "paragraph": paragraph_id,
                "heading": actual_headings[position],
                "parent_heading": records[record_index].get("parent_heading", ""),
            })

    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            findings.append({
                "kind": "heading_content_alignment",
                "reason": "invalid_heading_row",
                "row": index,
            })
            continue
        heading = str(row.get("heading", "")).strip()
        paragraph_id = str(row.get("paragraph_id", "")).strip()
        function = str(row.get("heading_function", "")).strip()
        role = str(row.get("section_role", "")).strip()
        declared_parent = str(row.get("parent_heading", "")).strip()
        anchor = str(row.get("body_anchor", "")).strip()
        opening_semantic_anchors = row.get("opening_semantic_anchors", [])
        normalized_heading = normalize(canonical_heading_title(heading))
        matching_heading_positions = [
            position for position, actual in enumerate(normalized_headings)
            if actual and normalized_heading and normalized_heading == actual
            and str(records[heading_indices[position]].get("id", "")).strip() == paragraph_id
        ]
        if not paragraph_id:
            findings.append({
                "kind": "heading_content_alignment",
                "reason": "paragraph_id_missing",
                "row": index,
                "heading": heading,
            })
        elif not matching_heading_positions:
            findings.append({
                "kind": "heading_content_alignment",
                "reason": "heading_instance_missing",
                "row": index,
                "paragraph": paragraph_id,
                "heading": heading,
            })
        allowed_roles = HEADING_FUNCTION_ROLES.get(function)
        function_pattern = HEADING_FUNCTION_PATTERNS.get(function)
        if allowed_roles is None:
            findings.append({
                "kind": "heading_content_alignment",
                "reason": "unknown_heading_function",
                "row": index,
                "heading": heading,
                "heading_function": function,
            })
        elif function_pattern is None or not function_pattern.search(heading):
            findings.append({
                "kind": "heading_content_alignment",
                "reason": "heading_function_mismatch",
                "row": index,
                "heading": heading,
                "heading_function": function,
            })
        elif function == "other_professional":
            if len(str(row.get("professional_title_reason", "")).strip()) < 8:
                findings.append({
                    "kind": "heading_content_alignment",
                    "reason": "other_professional_heading_unjustified",
                    "row": index,
                    "heading": heading,
                })
        elif normalized_heading not in PROFESSIONAL_HEADING_TITLES.get(function, set()):
            findings.append({
                "kind": "heading_content_alignment",
                "reason": "nonprofessional_composite_heading",
                "row": index,
                "heading": heading,
                "heading_function": function,
            })
        elif role not in allowed_roles:
            findings.append({
                "kind": "heading_content_alignment",
                "reason": "section_role_mismatch",
                "row": index,
                "heading": heading,
                "heading_function": function,
                "section_role": role,
                "allowed_roles": sorted(allowed_roles),
            })
        actual_parents = [
            str(records[heading_indices[position]].get("parent_heading", "")).strip()
            for position in matching_heading_positions
        ]
        normalized_declared_parent = normalize(canonical_heading_title(declared_parent))
        normalized_actual_parents = {
            normalize(canonical_heading_title(value)) for value in actual_parents if value
        }
        if not declared_parent or normalized_declared_parent not in normalized_actual_parents:
            findings.append({
                "kind": "heading_content_alignment",
                "reason": "parent_heading_mismatch",
                "row": index,
                "heading": heading,
                "declared_parent": declared_parent,
                "actual_parents": actual_parents,
            })
        parent_role_pattern = PARENT_ROLE_PATTERNS.get(role)
        if actual_parents and (
            parent_role_pattern is None
            or not any(parent_role_pattern.search(canonical_heading_title(value)) for value in actual_parents)
        ):
            findings.append({
                "kind": "heading_content_alignment",
                "reason": "physical_section_role_mismatch",
                "row": index,
                "heading": heading,
                "section_role": role,
                "actual_parents": actual_parents,
            })
        if (
            role == "project_overview"
            and function in PROJECT_OVERVIEW_OPENING_PATTERNS
            and matching_heading_positions
        ):
            for position in matching_heading_positions:
                opening = section_openings[position]
                if procurement_perspective_dominates(
                    opening, function, opening_semantic_anchors
                ):
                    findings.append({
                        "kind": "heading_content_alignment",
                        "reason": "procurement_perspective_in_project_overview",
                        "row": index,
                        "paragraph": paragraph_id,
                        "heading": heading,
                        "opening_excerpt": opening[:180],
                    })
                    break
        normalized_anchor = normalize(anchor)
        if not normalized_anchor or not any(
            normalized_anchor in section_bodies[position]
            for position in matching_heading_positions
        ):
            findings.append({
                "kind": "heading_content_alignment",
                "reason": "body_anchor_missing",
                "row": index,
                "heading": heading,
                "body_anchor": anchor,
            })
    return findings


def terminology_review_findings(
    payload: dict[str, Any],
    candidate_sha: str,
    docx_sha: str,
    feedback_revision: Any,
    records: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    review = payload.get("terminology_review") if isinstance(payload, dict) else None
    if not isinstance(review, dict):
        return [{"kind": "terminology_review_binding", "reason": "terminology_review_missing"}]
    review_artifact_path = Path(str(review.get("review_artifact_path", ""))).expanduser()
    review_artifact_sha = str(review.get("review_artifact_sha256", "")).strip()
    review_artifact_exists = review_artifact_path.is_file()
    review_artifact_sha_matches = bool(
        review_artifact_exists
        and re.fullmatch(r"[0-9a-f]{64}", review_artifact_sha)
        and sha256_file(review_artifact_path) == review_artifact_sha
    )
    review_artifact_data: dict[str, Any] | None = None
    if review_artifact_exists and review_artifact_path.suffix.lower() == ".json":
        try:
            loaded_review_artifact = json.loads(review_artifact_path.read_text("utf-8"))
            if isinstance(loaded_review_artifact, dict):
                review_artifact_data = loaded_review_artifact
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            review_artifact_data = None
    required_heading_instances = {
        (
            str(row.get("paragraph_id", "")).strip(),
            canonical_heading_title(str(row.get("heading", ""))),
            str(row.get("heading_function", "")).strip(),
        )
        for row in payload.get("frontstage_heading_map", [])
        if isinstance(row, dict)
    }
    map_by_instance = {
        (
            str(row.get("paragraph_id", "")).strip(),
            canonical_heading_title(str(row.get("heading", ""))),
        ): {
            "heading_function": str(row.get("heading_function", "")).strip(),
            "opening_semantic_anchors": row.get("opening_semantic_anchors", []),
        }
        for row in payload.get("frontstage_heading_map", [])
        if isinstance(row, dict)
    }
    actual_openings = section_openings_by_paragraph_id(records or [])
    reviewed_heading_instances = set()
    review_instance_issues: list[dict[str, Any]] = []
    if review_artifact_data is not None:
        for row in review_artifact_data.get("reviewed_heading_instances", []):
            if not isinstance(row, dict):
                continue
            paragraph_id = str(row.get("paragraph_id", "")).strip()
            heading = canonical_heading_title(str(row.get("heading", "")))
            key = (paragraph_id, heading)
            map_record = map_by_instance.get(key, {})
            expected_role = str(map_record.get("heading_function", ""))
            semantic_anchors = map_record.get("opening_semantic_anchors", [])
            actual_opening = actual_openings.get(paragraph_id, "")
            review_opening = str(row.get("opening_excerpt", "")).strip()
            opening_matches = bool(
                actual_opening
                and review_opening
                and normalize(actual_opening).startswith(normalize(review_opening))
            )
            computed_role = detected_opening_role(
                actual_opening, expected_role, semantic_anchors
            )
            if expected_role == "other_professional":
                # `detected_opening_role` is intentionally a narrow heuristic
                # for the eight sensitive heading functions.  A legitimate
                # domain heading classified as `other_professional` must not
                # be re-labelled merely because its opening contains a broad
                # word such as “项目”“服务” or “合同”.  The independent reviewer
                # still has to bind the exact heading instance and real opening.
                row_valid = bool(
                    row.get("status") == "PASS"
                    and opening_matches
                    and row.get("expected_role") == expected_role
                    and row.get("detected_role") == expected_role
                )
            else:
                row_valid = bool(
                    row.get("status") == "PASS"
                    and opening_matches
                    and row.get("expected_role") == expected_role
                    and row.get("detected_role") == computed_role
                    and computed_role == expected_role
                )
            if row_valid:
                reviewed_heading_instances.add((paragraph_id, heading, expected_role))
            else:
                review_instance_issues.append({
                    "kind": "terminology_review_binding",
                    "reason": (
                        "terminology_review_opening_mismatch"
                        if not opening_matches
                        else "terminology_review_detected_role_mismatch"
                    ),
                    "paragraph": paragraph_id,
                    "heading": heading,
                    "actual_opening": actual_opening[:180],
                    "review_opening": review_opening[:180],
                    "computed_role": computed_role,
                    "declared_role": row.get("detected_role"),
                    "expected_role": expected_role,
                })
    review_artifact_content_valid = bool(
        review_artifact_data is not None
        and review_artifact_data.get("status") == "PASS"
        and review_artifact_data.get("candidate_sha256") == candidate_sha
        and review_artifact_data.get("docx_sha256") == docx_sha
        and review_artifact_data.get("feedback_revision") == feedback_revision
        and review_artifact_data.get("scope") == "directory_and_section_openings_only"
        and review_artifact_data.get("backstage_materials_withheld") is True
        and review_artifact_data.get("reviewer") == review.get("reviewer")
        and review_artifact_data.get("reviewed_at") == review.get("reviewed_at")
        and required_heading_instances
        and required_heading_instances.issubset(reviewed_heading_instances)
    )
    checks = (
        (review.get("status") == "PASS", "terminology_review_not_pass"),
        (bool(str(review.get("reviewer", "")).strip()), "terminology_reviewer_missing"),
        (bool(str(review.get("reviewed_at", "")).strip()), "terminology_review_time_missing"),
        (
            review.get("scope") == "directory_and_section_openings_only",
            "terminology_review_scope_mismatch",
        ),
        (
            review.get("backstage_materials_withheld") is True,
            "terminology_review_not_blind",
        ),
        (
            review.get("candidate_sha256") == candidate_sha,
            "terminology_review_candidate_sha_mismatch",
        ),
        (
            review.get("docx_sha256") == docx_sha,
            "terminology_review_docx_sha_mismatch",
        ),
        (
            review.get("feedback_revision") == feedback_revision,
            "terminology_review_feedback_revision_mismatch",
        ),
        (review_artifact_exists, "terminology_review_artifact_missing"),
        (review_artifact_sha_matches, "terminology_review_artifact_sha_mismatch"),
        (review_artifact_content_valid, "terminology_review_artifact_invalid"),
        (
            review_artifact_sha not in {candidate_sha, docx_sha},
            "terminology_review_artifact_not_independent",
        ),
    )
    return review_instance_issues + [
        {"kind": "terminology_review_binding", "reason": reason}
        for passed, reason in checks if not passed
    ]


def semantic_duplicates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    narrative = [record for record in records if is_narrative(record)]
    findings: list[dict[str, Any]] = []
    number_pattern = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?%?")
    for left_index, left in enumerate(narrative):
        for right in narrative[left_index + 1:left_index + 5]:
            if left["heading"] != right["heading"]:
                continue
            left_grams, right_grams = bigrams(left["text"]), bigrams(right["text"])
            union = left_grams | right_grams
            similarity = len(left_grams & right_grams) / len(union) if union else 0.0
            left_numbers = set(number_pattern.findall(left["text"]))
            right_numbers = set(number_pattern.findall(right["text"]))
            shared_numbers = left_numbers & right_numbers
            repeated_numeric_group = len(shared_numbers) >= 3 and similarity >= 0.18
            if similarity >= 0.32 or repeated_numeric_group:
                findings.append({
                    "kind": "semantic_duplicate",
                    "left": left["id"],
                    "right": right["id"],
                    "heading": left["heading"],
                    "similarity": round(similarity, 4),
                    "shared_numbers": sorted(shared_numbers),
                    "left_text": left["text"],
                    "right_text": right["text"],
                })
    return findings


META_NAVIGATION = re.compile(
    r"(?:本章|下章|后章|后文|下文|第[一二三四五六七八九十百0-9]+章.{0,12}(?:展开|说明)|"
    r"分别纳入.{0,30}(?:章节|项目概况|产出方案|影响效果)|不另设参数)"
)


def author_navigation(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {"kind": "author_navigation", "paragraph": record["id"], "heading": record["heading"], "text": record["text"]}
        for record in records if is_narrative(record) and META_NAVIGATION.search(record["text"])
    ]


def ownership_findings(records: list[dict[str, Any]], ownership: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for rule in ownership.get("rules", []):
        anchors = [str(value) for value in rule.get("anchors", []) if str(value)]
        forbidden = [str(value) for value in rule.get("forbidden_headings", []) if str(value)]
        allowed = [str(value) for value in rule.get("primary_headings", []) if str(value)]
        for record in records:
            matched = [anchor for anchor in anchors if anchor in record["text"]]
            if not matched:
                continue
            forbidden_hit = any(value in record["heading"] for value in forbidden)
            outside_allowed = bool(allowed) and not any(value in record["heading"] for value in allowed)
            if forbidden_hit or (rule.get("strict_primary", False) and outside_allowed):
                findings.append({
                    "kind": "chapter_ownership",
                    "claim_id": rule.get("claim_id", "<missing>"),
                    "paragraph": record["id"],
                    "heading": record["heading"],
                    "matched_anchors": matched,
                    "text": record["text"],
                })
    return findings


def clean_pdf_lines(text: str, title: str) -> list[str]:
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines() if line.strip()]
    output = []
    for line in lines:
        if title and title in line:
            continue
        if re.fullmatch(r"[—\- ]*\d+[—\- ]*", line):
            continue
        output.append(line)
    return output


def extract_pdf(pdf: Path, title: str) -> list[dict[str, Any]]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise SystemExit("pypdf is required for WPS PDF regression audit") from exc
    reader = PdfReader(str(pdf))
    pages: list[dict[str, Any]] = []
    for number, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        lines = clean_pdf_lines(text, title)
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        pages.append({
            "page": number,
            "text": text,
            "lines": lines,
            "nonspace": len(re.sub(r"\s+", "", "".join(lines))),
            "landscape": width > height,
        })
    return pages


UNIT_PREFIX = re.compile(
    r"^(?:万?元|亿元|万元|吨|平方米|平方公里|厘米|毫米|年|月|日|%|kW|kWh|kg|kgce)(?:[，。；、\s]|$)"
)
ORPHAN_PREFIX = re.compile(r"^(?:的|等职能|等事项|量约|率为|额为|值为)(?:[，。；、\s]|$)")


def boundary_findings(pages: list[dict[str, Any]], protected_terms: list[str]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for index in range(len(pages) - 1):
        left, right = pages[index], pages[index + 1]
        if not left["lines"] or not right["lines"]:
            continue
        tail = left["lines"][-1]
        head = right["lines"][0]
        kinds: list[str] = []
        if re.search(r"\d[\d,.]*$", tail) and UNIT_PREFIX.search(head):
            kinds.append("number_unit_split")
        if ORPHAN_PREFIX.search(head):
            kinds.append("orphan_prefix")
        compact_tail, compact_head = normalize(tail), normalize(head)
        broken_terms = []
        for term in protected_terms:
            compact_term = normalize(term)
            if len(compact_term) < 2:
                continue
            for cut in range(1, len(compact_term)):
                if compact_tail.endswith(compact_term[:cut]) and compact_head.startswith(compact_term[cut:]):
                    broken_terms.append(term)
                    break
        if broken_terms:
            kinds.append("protected_term_split")
        if kinds:
            findings.append({
                "kind": "page_boundary",
                "left_page": left["page"],
                "right_page": right["page"],
                "types": kinds,
                "tail": tail,
                "head": head,
                "broken_terms": broken_terms,
            })
    return findings


def low_density_findings(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    findings = []
    for page in pages:
        if page["page"] == 1:
            continue
        line_count = len(page["lines"])
        if line_count <= 3 or page["nonspace"] < 75:
            findings.append({
                "kind": "low_density",
                "page": page["page"],
                "line_count": line_count,
                "nonspace": page["nonspace"],
                "lines": page["lines"],
            })
    return findings


def allowed_key(finding: dict[str, Any]) -> str:
    kind = finding["kind"]
    if kind == "frontstage_heading_terminology":
        return f"{kind}:{finding['paragraph']}:{finding['matched_term']}"
    if kind == "frontstage_visible_label_terminology":
        return f"{kind}:{finding['paragraph']}:{finding['matched_term']}"
    if kind == "heading_content_alignment":
        return f"{kind}:{finding.get('reason', '<missing>')}:{finding.get('row', 0)}"
    if kind == "semantic_duplicate":
        return f"{kind}:{finding['left']}:{finding['right']}"
    if kind == "author_navigation":
        return f"{kind}:{finding['paragraph']}"
    if kind == "chapter_ownership":
        return f"{kind}:{finding['claim_id']}:{finding['paragraph']}"
    if kind == "page_boundary":
        return f"{kind}:{finding['left_page']}:{finding['right_page']}"
    if kind == "low_density":
        return f"{kind}:{finding['page']}"
    return json.dumps(finding, sort_keys=True, ensure_ascii=False)


def apply_exceptions(findings: list[dict[str, Any]], exceptions: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    approved = {}
    invalid = []
    for item in exceptions.get("exceptions", []):
        key = str(item.get("key", "")).strip()
        reason = str(item.get("reason", "")).strip()
        if not key or len(reason) < 8:
            invalid.append(item)
        else:
            approved[key] = reason
    non_exemptible_kinds = {
        "frontstage_heading_terminology",
        "frontstage_visible_label_terminology",
        "heading_content_alignment",
        "document_type_binding",
        "terminology_review_binding",
    }
    unresolved = [
        finding for finding in findings
        if finding.get("kind") in non_exemptible_kinds
        or str(finding.get("kind", "")).startswith("formal_engineering_")
        # Markdown left in a delivered file is never a client-approved style.
        or (finding.get("kind") == "text_layout" and finding.get("rule_id") in {"MARKDOWN_RESIDUE", "PROMOTION_LEAK"})
        or allowed_key(finding) not in approved
    ]
    return unresolved, invalid


def within(value: int, bounds: Any) -> bool:
    return isinstance(bounds, list) and len(bounds) == 2 and bounds[0] <= value <= bounds[1]


def reference_findings(
    reference: dict[str, Any], pages: list[dict[str, Any]], docx_info: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not reference.get("reference_required", False):
        return [], {}
    metrics: dict[str, Any] = {
        "total_pages": len(pages),
        "table_count": docx_info["tables"],
        "image_count": docx_info["images"],
        "landscape_pages": [page["page"] for page in pages if page["landscape"]],
    }
    toc_start = next((page["page"] for page in pages if any(line == "目录" or line == "目 录" for line in page["lines"])), None)
    body_markers = reference.get("body_start_markers", ["报告摘要", "执行摘要", "第一章"])
    body_start = next((
        page["page"] for page in pages
        if toc_start and page["page"] > toc_start and any(marker in page["text"] for marker in body_markers)
    ), None)
    metrics["toc_pages"] = (body_start - toc_start) if toc_start and body_start else None
    chapter_sequence = reference.get("chapter_sequence", [])
    starts: dict[str, int] = {}
    chapter_search_start = body_start or 1
    for heading in chapter_sequence:
        page_number = next((
            page["page"] for page in pages
            if page["page"] >= chapter_search_start and heading in page["text"]
        ), None)
        if page_number:
            starts[heading] = page_number
    chapter_pages: dict[str, int] = {}
    for index, heading in enumerate(chapter_sequence):
        if heading not in starts:
            continue
        later = [starts[value] for value in chapter_sequence[index + 1:] if value in starts]
        end = min(later) - 1 if later else len(pages)
        chapter_pages[heading] = end - starts[heading] + 1
    metrics["chapter_pages"] = chapter_pages

    findings: list[dict[str, Any]] = []
    checks = {
        "total_pages": reference.get("total_pages_range"),
        "toc_pages": reference.get("toc_pages_range"),
        "table_count": reference.get("table_count_range"),
        "image_count": reference.get("image_count_range"),
    }
    for metric, bounds in checks.items():
        value = metrics.get(metric)
        if bounds is not None and (value is None or not within(value, bounds)):
            findings.append({"kind": "reference_quantitative", "metric": metric, "actual": value, "expected": bounds})
    for heading, bounds in reference.get("chapter_page_ranges", {}).items():
        value = chapter_pages.get(heading)
        if value is None or not within(value, bounds):
            findings.append({"kind": "reference_quantitative", "metric": f"chapter:{heading}", "actual": value, "expected": bounds})
    expected_landscape = reference.get("landscape_pages")
    if expected_landscape is not None and metrics["landscape_pages"] != expected_landscape:
        findings.append({"kind": "reference_quantitative", "metric": "landscape_pages", "actual": metrics["landscape_pages"], "expected": expected_landscape})
    return findings, metrics


WRITEBACK_FIELDS = ("user_quote", "proposed_rule_id", "target_files", "negative_example", "positive_example")


def skill_writeback_findings(release: dict[str, Any], revision: int) -> list[dict[str, Any]]:
    """FEEDBACK_SKILL_WRITEBACK_FIT (MRC §8 item 8): user feedback must leave a write-back candidate list."""
    if revision <= 0:
        return []
    candidates = release.get("skill_writeback_candidates")
    waiver = str(release.get("skill_writeback_not_needed_reason", "")).strip()
    if not candidates:
        if len(waiver) >= 10:
            return []
        return [{"kind": "release_binding", "reason": "FEEDBACK_SKILL_WRITEBACK_FIT_FAIL",
                 "detail": "feedback_revision>0 but no skill_writeback_candidates and no reasoned waiver"}]
    if not isinstance(candidates, list):
        return [{"kind": "release_binding", "reason": "FEEDBACK_SKILL_WRITEBACK_FIT_FAIL", "detail": "candidates must be a list"}]
    incomplete = [
        index for index, item in enumerate(candidates)
        if not isinstance(item, dict) or any(not item.get(field) for field in WRITEBACK_FIELDS)
    ]
    if incomplete:
        return [{"kind": "release_binding", "reason": "FEEDBACK_SKILL_WRITEBACK_FIT_FAIL",
                 "detail": "candidate entries missing fields", "entries": incomplete, "required": list(WRITEBACK_FIELDS)}]
    return []


def release_findings(
    release: dict[str, Any], candidate_sha: str, docx_sha: str, pdf_sha: str | None,
    page_count: int, docx_image_count: int, validator_reports: dict[str, Any], document_type: str,
    *, historical_review: bool = False,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    revision = release.get("current_feedback_revision")
    if not isinstance(revision, int) or revision < 0:
        findings.append({"kind": "release_binding", "reason": "invalid_current_feedback_revision"})
        return findings
    expected = {
        "candidate_sha256": candidate_sha,
        "docx_sha256": docx_sha,
        "wps_pdf_sha256": pdf_sha,
    }
    for field, actual in expected.items():
        if actual is not None and release.get(field) != actual:
            findings.append({"kind": "release_binding", "reason": f"{field}_mismatch", "actual": actual, "declared": release.get(field)})
    for field in ("candidate_feedback_revision", "docx_feedback_revision", "wps_feedback_revision"):
        if release.get(field) != revision:
            findings.append({"kind": "release_binding", "reason": f"{field}_mismatch"})
    if release.get("wps_native_page_count") != page_count:
        findings.append({"kind": "release_binding", "reason": "wps_native_page_count_mismatch"})
    if release.get("rendered_page_numbers") != list(range(1, page_count + 1)):
        findings.append({"kind": "release_binding", "reason": "wps_page_manifest_not_contiguous"})
    if release.get("reviewed_page_range") != f"1-{page_count}" or not release.get("all_pages_reviewed", False):
        findings.append({"kind": "release_binding", "reason": "wps_all_pages_not_reviewed"})
    if not release.get("wps_full_pages_rechecked_from_zero", False):
        findings.append({"kind": "release_binding", "reason": "wps_not_rechecked_from_zero"})
    if release.get("wps_pdf_mode") == "image_due_restricted_font":
        if release.get("font_embedding_status") == "PASS" or release.get("text_search_copy_status") == "PASS":
            findings.append({"kind": "release_binding", "reason": "WPS_IMAGE_PDF_EVIDENCE_SPLIT_FAIL"})
    if release.get("new_feedback_since_prior_release", False):
        if release.get("previous_release_status") != "STALE_BY_NEW_USER_FEEDBACK":
            findings.append({"kind": "release_binding", "reason": "previous_release_not_invalidated"})
        if release.get("unchanged_page_pass_inherited", False):
            findings.append({"kind": "release_binding", "reason": "unchanged_page_pass_inherited"})
    if not historical_review:  # a historical audit inspects an old artifact; it creates no new feedback round
        findings.extend(skill_writeback_findings(release, revision))
    reviews = release.get("reviews", {})
    for name in ("language", "fact_finance", "decision", "wps_visual"):
        review = reviews.get(name, {})
        if review.get("status") != "PASS":
            findings.append({"kind": "release_binding", "reason": f"{name}_not_pass"})
        if review.get("feedback_revision") != revision:
            findings.append({"kind": "release_binding", "reason": f"{name}_feedback_revision_mismatch"})
        if review.get("docx_sha256") != docx_sha:
            findings.append({"kind": "release_binding", "reason": f"{name}_docx_sha_mismatch"})
    if document_type == "feasibility_study":
        for name in ("hard_rules", "positive_argumentation", "word_layout", "corpus_leakage", "financial_template"):
            report = validator_reports.get(name)
            if not isinstance(report, dict) or report.get("status") != "PASS":
                findings.append({"kind": "release_binding", "reason": f"feasibility_{name}_report_not_pass"})
        positive_report = validator_reports.get("positive_argumentation", {})
        positive_candidate_sha = positive_report.get("candidate", {}).get("sha256")
        if positive_candidate_sha and positive_candidate_sha != candidate_sha:
            findings.append({"kind": "release_binding", "reason": "feasibility_positive_argumentation_candidate_sha_mismatch"})
        if positive_report.get("feedback_revision") != revision:
            findings.append({"kind": "release_binding", "reason": "feasibility_positive_argumentation_feedback_revision_mismatch"})
        if positive_report.get("visual_artifact_count") != docx_image_count:
            findings.append(
                {
                    "kind": "release_binding",
                    "reason": "feasibility_positive_argumentation_visual_count_mismatch",
                    "reviewed": positive_report.get("visual_artifact_count"),
                    "docx_media": docx_image_count,
                }
            )
        word_report = validator_reports.get("word_layout", {})
        word_docx_sha = word_report.get("docx", {}).get("docx_sha256")
        if word_docx_sha and word_docx_sha != docx_sha:
            findings.append({"kind": "release_binding", "reason": "feasibility_word_layout_docx_sha_mismatch"})
        is_historical = historical_review or release.get("historical_artifact_review") is True
        if word_report.get("release_eligible") is not True and not is_historical:
            findings.append({"kind": "release_binding", "reason": "feasibility_word_layout_not_release_eligible"})
        word_profile_id = str(word_report.get("docx", {}).get("format_profile_id") or "")
        if word_profile_id not in SUPPORTED_FEASIBILITY_FORMAT_PROFILES:
            findings.append({"kind": "formal_engineering_profile_binding", "reason": "feasibility_word_layout_profile_mismatch"})
        elif not is_historical and word_profile_id != FEASIBILITY_FORMAT_PROFILE_V3:
            findings.append({"kind": "formal_engineering_profile_binding", "reason": "feasibility_word_layout_profile_mismatch", "expected": FEASIBILITY_FORMAT_PROFILE_V3, "actual": word_profile_id})
        if word_report.get("wps", {}).get("status") != "PASS" or not word_report.get("wps", {}).get("evidence_sha256"):
            findings.append({"kind": "release_binding", "reason": "feasibility_word_layout_wps_physical_evidence_missing"})
        if word_report.get("wps", {}).get("wps_export_receipt", {}).get("status") != "PASS":
            findings.append({"kind": "release_binding", "reason": "feasibility_wps_controlled_export_receipt_missing"})
        corpus_report = validator_reports.get("corpus_leakage", {})
        corpus_candidate_sha = corpus_report.get("candidate_sha256")
        if corpus_candidate_sha and corpus_candidate_sha != candidate_sha:
            findings.append({"kind": "release_binding", "reason": "feasibility_corpus_candidate_sha_mismatch"})
    return findings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--docx", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--wps-pdf", type=Path, required=True)
    parser.add_argument("--ownership-json", type=Path, required=True)
    parser.add_argument("--reference-json", type=Path, required=True)
    parser.add_argument("--release-state-json", type=Path, required=True)
    parser.add_argument("--exceptions-json", type=Path, required=True)
    parser.add_argument("--feasibility-hard-rules-json", type=Path)
    parser.add_argument("--feasibility-positive-argumentation-json", type=Path)
    parser.add_argument("--feasibility-word-layout-json", type=Path)
    parser.add_argument("--feasibility-corpus-leakage-json", type=Path)
    parser.add_argument("--feasibility-financial-template-json", type=Path)
    parser.add_argument("--business-plan-heading-map-json", type=Path)
    parser.add_argument("--formal-engineering-review-json", type=Path, help="Independent formal-engineering prose review bound to this physical DOCX SHA")
    parser.add_argument("--historical-review", action="store_true", help="Explicit historical artifact audit; never eligible to release a new file")
    parser.add_argument(
        "--document-type",
        required=True,
        choices=(
            "business_plan", "financing_plan", "feasibility_study",
            "due_diligence", "implementation_plan", "project_proposal",
        ),
    )
    parser.add_argument("--out-json", type=Path)
    args = parser.parse_args()

    for path in (args.docx, args.candidate, args.wps_pdf, args.ownership_json, args.reference_json, args.release_state_json, args.exceptions_json):
        if not path.is_file():
            raise SystemExit(f"missing required audit input: {path}")
    if args.business_plan_heading_map_json and not args.business_plan_heading_map_json.is_file():
        raise SystemExit(f"missing business-plan heading map: {args.business_plan_heading_map_json}")
    if args.feasibility_positive_argumentation_json and not args.feasibility_positive_argumentation_json.is_file():
        raise SystemExit(f"missing feasibility positive-argumentation report: {args.feasibility_positive_argumentation_json}")
    if args.formal_engineering_review_json and not args.formal_engineering_review_json.is_file():
        raise SystemExit(f"missing formal-engineering independent review: {args.formal_engineering_review_json}")

    docx_info = extract_docx(args.docx)
    candidate_sha = sha256_file(args.candidate)
    docx_sha = sha256_file(args.docx)
    ownership = load_json(args.ownership_json, {})
    reference = load_json(args.reference_json, {})
    release = load_json(args.release_state_json, {})
    historical_review = args.historical_review or release.get("historical_artifact_review") is True
    exceptions = load_json(args.exceptions_json, {"exceptions": []})
    title = str(release.get("document_title", "")).strip()
    pages = extract_pdf(args.wps_pdf, title)
    validator_reports = {
        "hard_rules": load_json(args.feasibility_hard_rules_json, None),
        "positive_argumentation": load_json(args.feasibility_positive_argumentation_json, None),
        "word_layout": load_json(args.feasibility_word_layout_json, None),
        "corpus_leakage": load_json(args.feasibility_corpus_leakage_json, None),
        "financial_template": load_json(args.feasibility_financial_template_json, None),
    }

    findings: list[dict[str, Any]] = []
    formal_findings, formal_report = formal_engineering_findings(
        args.docx, docx_info, release, args.document_type,
        load_json(args.formal_engineering_review_json, None),
        historical_review=historical_review,
    )
    findings.extend(formal_findings)
    if release.get("document_type") != args.document_type:
        findings.append({
            "kind": "document_type_binding",
            "reason": "release_document_type_mismatch",
            "declared": release.get("document_type"),
            "cli": args.document_type,
        })
    inferred_document_type = infer_artifact_document_type(
        release, docx_info["records"], args.candidate.name
    )
    if inferred_document_type in {"unknown", "ambiguous"}:
        findings.append({
            "kind": "document_type_binding",
            "reason": (
                "visible_document_type_unresolved"
                if inferred_document_type == "unknown"
                else "visible_document_type_ambiguous"
            ),
            "inferred": inferred_document_type,
            "cli": args.document_type,
        })
    elif inferred_document_type != args.document_type:
        findings.append({
            "kind": "document_type_binding",
            "reason": "visible_document_type_mismatch",
            "inferred": inferred_document_type,
            "cli": args.document_type,
        })
    if args.document_type == "business_plan":
        findings.extend(frontstage_heading_terminology_findings(docx_info["records"]))
        findings.extend(frontstage_visible_label_terminology_findings(docx_info["records"]))
        heading_map_payload = load_json(args.business_plan_heading_map_json, {})
        findings.extend(heading_content_alignment_findings(
            docx_info["records"], heading_map_payload, candidate_sha, docx_sha
        ))
        findings.extend(terminology_review_findings(
            heading_map_payload, candidate_sha, docx_sha,
            release.get("current_feedback_revision"), docx_info["records"],
        ))
    findings.extend(text_layout_findings(args.docx))
    findings.extend(semantic_duplicates(docx_info["records"]))
    findings.extend(author_navigation(docx_info["records"]))
    findings.extend(ownership_findings(docx_info["records"], ownership))
    if release.get("wps_pdf_mode") != "image_due_restricted_font":
        findings.extend(boundary_findings(pages, [str(value) for value in release.get("protected_terms", [])]))
        findings.extend(low_density_findings(pages))
    reference_issues, reference_metrics = reference_findings(reference, pages, docx_info)
    findings.extend(reference_issues)

    pdf_sha = sha256_file(args.wps_pdf)
    findings.extend(release_findings(
        release, candidate_sha, docx_sha, pdf_sha, len(pages), docx_info["images"], validator_reports,
        args.document_type,
        historical_review=historical_review,
    ))

    unresolved, invalid_exceptions = apply_exceptions(findings, exceptions)
    passed = not unresolved and not invalid_exceptions
    result = {
        "status": "PASS" if passed else "FAIL",
        "audit_mode": "historical_artifact_review" if historical_review else "new_artifact_release",
        "historical_artifact_review": historical_review,
        "release_eligible": passed and not historical_review,
        "candidate_sha256": candidate_sha,
        "docx_sha256": docx_sha,
        "wps_pdf_sha256": pdf_sha,
        "feedback_revision": release.get("current_feedback_revision"),
        "page_count": len(pages),
        "reference_metrics": reference_metrics,
        "formal_engineering_validation": formal_report,
        "feasibility_validator_reports": {
            key: None if value is None else value.get("status")
            for key, value in validator_reports.items()
        },
        "finding_count": len(findings),
        "unresolved_count": len(unresolved),
        "invalid_exception_count": len(invalid_exceptions),
        "unresolved": unresolved,
        "invalid_exceptions": invalid_exceptions,
        "note": "PASS requires all mechanical candidates to be resolved by current-revision evidence; the script does not replace independent human reviews.",
    }
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out_json:
        args.out_json.write_text(text + "\n", "utf-8")
    print(text)
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
