#!/usr/bin/env python3
"""Validate BeiMing feasibility hard rules with T171-T350, WF1-WF7, CMV1-CMV18, SSF1-SSF10 and PA1-PA9 fixtures.

The validator consumes raw task/model/layout evidence.  It does not accept a
caller-supplied aggregate PASS as proof that a gate passed.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import math
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Callable
from xml.etree import ElementTree as ET


TEMPLATE_ID = "lecture_financial_model_20260822_v1"
TEMPLATE_SHA = "9c731cb1cc829ace99eda4992d7fc77636764d857ae08e6ae1c2b88d5d598f3e"
RUNTIME_ASSET_SHA = "616acb066e3bab30b083d34bab595b9619968cf1a9ecc2e83a247625abd4bf7a"
RUNTIME_CONTENT_FINGERPRINT_SHA = "f4e2afafcc11af10c2876d06238d42f865b7260d97b9d5d3e46ee83d3f87d716"
FS_CONTRACT_VERSION = "FS_USER_HARD_RULES_20260827_V7"
SITE_FACTOR_MANIFEST_SCHEMA = "FS_SITE_SELECTION_FACTOR_COVERAGE_V1"
SITE_FACTOR_REQUIRED_BY_PROFILE = {
    "dedicated_physical_site": (
        "project_location_and_regional_position",
        "regional_comprehensive_transport",
        "site_access_and_internal_logistics",
        "climate_and_meteorology",
        "landform_and_topography",
        "hydrology_flood_and_drainage",
        "geology_seismic_and_ground_conditions",
        "public_utilities_and_support",
        "construction_living_public_services",
        "land_resource_environment_elements",
    ),
    "existing_facility_limited_intervention": (
        "project_location_and_regional_position",
        "regional_comprehensive_transport",
        "site_access_and_internal_logistics",
        "climate_and_meteorology",
        "public_utilities_and_support",
        "construction_living_public_services",
    ),
    "no_dedicated_site": (),
}
SITE_FACTOR_PUBLIC_BASELINES = {
    "project_location_and_regional_position",
    "regional_comprehensive_transport",
    "climate_and_meteorology",
}
SITE_FACTOR_SEMANTIC_SIGNALS = {
    "project_location_and_regional_position": ("位于", "区位", "毗邻", "行政区", "都市圈", "经济圈"),
    "regional_comprehensive_transport": ("综合交通", "高速公路", "铁路", "城际", "港口", "机场", "航道"),
    "site_access_and_internal_logistics": ("场址", "接入", "出入口", "客货分流", "装卸", "内部循环"),
    "climate_and_meteorology": ("气候", "气象", "降雨", "降水", "温度", "湿度", "抗风", "防雷"),
    "landform_and_topography": ("地形", "地貌", "高程", "标高", "竖向", "土方", "边坡"),
    "hydrology_flood_and_drainage": ("水文", "防洪", "排涝", "汇水", "雨污", "排水"),
    "geology_seismic_and_ground_conditions": ("地质", "地震", "地基", "基础", "勘察"),
    "public_utilities_and_support": ("给水", "排水", "供电", "水电", "燃气", "消防", "通信", "公用工程"),
    "construction_living_public_services": ("施工", "生活配套", "公共服务", "临建", "医疗"),
    "land_resource_environment_elements": ("土地", "资源", "能源", "环境容量", "规划用途", "供地"),
}
SITE_FACTOR_ALWAYS_APPLICABLE = {
    "dedicated_physical_site": {
        "project_location_and_regional_position",
        "regional_comprehensive_transport",
        "site_access_and_internal_logistics",
        "climate_and_meteorology",
        "public_utilities_and_support",
    },
    "existing_facility_limited_intervention": {
        "project_location_and_regional_position",
        "regional_comprehensive_transport",
        "site_access_and_internal_logistics",
        "climate_and_meteorology",
        "public_utilities_and_support",
    },
    "no_dedicated_site": set(),
}
GOVERNMENT_OFFICIAL_REQUIRED_FUNCTIONS = {
    "项目概述",
    "背景和必要性",
    "需求分析",
    "建设内容和规模",
    "项目产出方案",
    "项目选址和建设条件",
    "要素保障分析",
    "项目建设方案",
    "项目运营方案",
    "项目投融资与财务方案",
    "项目影响效果分析",
    "项目风险管控方案",
    "研究结论及建议",
}
_FS_PROFILE_ROOT = Path(__file__).resolve().parent.parent / "references"
FS_FORMAT_PROFILE_PATHS = {
    "FS_USER_FORMAT_20260826_V1": _FS_PROFILE_ROOT / "feasibility-user-format-profile-20260826.json",
    "FS_USER_FORMAT_20260904_V2": _FS_PROFILE_ROOT / "feasibility-user-format-profile-20260904.json",
    "FS_USER_FORMAT_20260923_V3": _FS_PROFILE_ROOT / "feasibility-user-format-profile-20260923.json",
}
FS_FORMAT_PROFILES: dict[str, dict[str, Any]] = {}
for _profile_id, _profile_path in FS_FORMAT_PROFILE_PATHS.items():
    if not _profile_path.is_file():
        if _profile_id.endswith("V2"):
            continue
        raise RuntimeError(f"missing feasibility format profile: {_profile_path}")
    _profile = json.loads(_profile_path.read_text(encoding="utf-8"))
    if _profile.get("status") != "mandatory_default" or _profile.get("scope") != "all_feasibility_studies":
        raise RuntimeError(f"invalid feasibility format profile status or scope: {_profile_id}")
    if str(_profile.get("profile_id")) != _profile_id:
        raise RuntimeError(f"format profile id/path mismatch: {_profile_id}")
    FS_FORMAT_PROFILES[_profile_id] = _profile
if "FS_USER_FORMAT_20260904_V2" not in FS_FORMAT_PROFILES:
    raise RuntimeError("historical V2 format profile is required for artifact review")
FS_FORMAT_PROFILE_IDS = frozenset(FS_FORMAT_PROFILES)
FS_FORMAT_PROFILE_ID = "FS_USER_FORMAT_20260923_V3"
FS_FORMAT_PROFILE_PATH = FS_FORMAT_PROFILE_PATHS[FS_FORMAT_PROFILE_ID]
FS_FORMAT_PROFILE = FS_FORMAT_PROFILES[FS_FORMAT_PROFILE_ID]
CORE_SHEETS = [
    "项目概况",
    "原材料燃料动力消耗",
    "基础数据表",
    "1-投资估算表",
    "2-资金筹措与使用计划表",
    "3-流动资金估算表",
    "4-折旧摊销表",
    "5-借款还本付息表",
    "6-总成本费用表",
    "7-运营收入及税金估算表",
    "8-利润和利润分配表",
    "9-投资现金流量表",
    "10-资本金现金流量表",
    "11-财务计划现金流量表",
    "12-资产负债表资产",
    "13-财务评价指标汇总表",
    "14-盈亏平衡分析",
    "15-敏感性分析",
    "总结",
]
FS_GATE_NAMES = [
    "FS_FINANCIAL_TEMPLATE_FIT",
    "FS_DEMAND_BUILD_SOLUTION_FIT",
    "FS_PUBLIC_UTILITY_APPLICABILITY_FIT",
    "FS_NARRATIVE_TABLE_FIT",
    "FS_FINANCIAL_REPORT_PROJECTION_FIT",
    "FS_OFFICIAL_BASE_COVERAGE_FIT",
    "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT",
    "FS_CONDITIONAL_APPLICABILITY_FIT",
    "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT",
    "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT",
    "FS_ENERGY_ANALYSIS_FIT",
    "FS_OFFICIAL_MODULE_PLACEMENT_FIT",
    "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT",
    "FS_VISUAL_EVIDENCE_LAYOUT_FIT",
    "FS_WORD_LAYOUT_TYPOGRAPHY_FIT",
    "FS_PROJECT_SHAPE_ROUTING_FIT",
    "FS_NUMERICAL_SANITY_FIT",
    "FS_SCOPE_MODEL_SYMMETRY_FIT",
    "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT",
    "FS_FUNDING_STATUS_CAPACITY_FIT",
    "FS_STAKEHOLDER_RETURN_FIT",
    "FS_ENGINEERING_PROVENANCE_FIT",
    "FS_APPROVED_CORPUS_FIT",
    "FS_POSITIVE_ARGUMENTATION_FIT",
]


def result(status: str, reason: str, **details: Any) -> dict[str, Any]:
    return {"status": status, "reason": reason, "details": details}


def not_applicable(payload: dict[str, Any], gate: str) -> dict[str, Any] | None:
    if payload.get("document_type") != "feasibility_study":
        return result("NOT_APPLICABLE", f"{gate}_NOT_APPLICABLE")
    return None


def _normalise_visible_text(value: str) -> str:
    return re.sub(r"\s+", "", value or "")


def _extract_docx_visible_text(docx_path: Path) -> str:
    try:
        with zipfile.ZipFile(docx_path) as archive:
            xml = archive.read("word/document.xml")
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        raise ValueError(f"invalid DOCX: {exc}") from exc
    root = ET.fromstring(xml)
    namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paragraphs: list[str] = []
    for paragraph in root.iter(f"{namespace}p"):
        parts: list[str] = []
        for node in paragraph.iter():
            if node.tag == f"{namespace}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{namespace}tab":
                parts.append("\t")
            elif node.tag in {f"{namespace}br", f"{namespace}cr"}:
                parts.append("\n")
        text = "".join(parts).strip()
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs)


def _valid_site_factor_source(source: Any) -> bool:
    if not isinstance(source, dict):
        return False
    required = ("publisher", "title", "date_or_year", "url_or_path", "source_type")
    if any(not str(source.get(field) or "").strip() for field in required):
        return False
    location = str(source["url_or_path"]).strip()
    if re.match(r"^https?://", location):
        return True
    path = Path(location).expanduser()
    if not path.is_absolute() or not path.is_file():
        return False
    expected_sha = str(source.get("sha256") or "").strip()
    return bool(expected_sha) and hashlib.sha256(path.read_bytes()).hexdigest() == expected_sha


def site_selection_factor_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT")
    if na:
        return na
    profile = str(payload.get("site_factor_profile") or "")
    if profile not in SITE_FACTOR_REQUIRED_BY_PROFILE:
        return result("FAIL", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_PROFILE")
    required_fields = (
        "candidate_docx_path",
        "candidate_docx_sha256",
        "site_factor_manifest_path",
        "site_factor_manifest_sha256",
    )
    missing_fields = [field for field in required_fields if not payload.get(field)]
    if missing_fields:
        return result(
            "FAIL",
            "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_BINDING",
            missing=missing_fields,
        )
    docx_path = Path(str(payload["candidate_docx_path"])).expanduser().resolve()
    manifest_path = Path(str(payload["site_factor_manifest_path"])).expanduser().resolve()
    if not docx_path.is_file() or not manifest_path.is_file():
        return result(
            "FAIL",
            "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_BINDING",
            docx_exists=docx_path.is_file(),
            manifest_exists=manifest_path.is_file(),
        )
    docx_sha = hashlib.sha256(docx_path.read_bytes()).hexdigest()
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    if docx_sha != payload.get("candidate_docx_sha256") or manifest_sha != payload.get("site_factor_manifest_sha256"):
        return result("FAIL", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_BINDING")
    release_docx_sha = str(payload.get("release_candidate_docx_sha256") or "").strip()
    release_docx_path = str(payload.get("release_candidate_docx_path") or "").strip()
    if release_docx_sha and release_docx_sha != docx_sha:
        return result("FAIL", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_RELEASE_DOCX_BINDING")
    if release_docx_path and Path(release_docx_path).expanduser().resolve() != docx_path:
        return result("FAIL", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_RELEASE_DOCX_BINDING")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return result("FAIL", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_MANIFEST")
    if (
        manifest.get("schema_version") != SITE_FACTOR_MANIFEST_SCHEMA
        or manifest.get("candidate_docx_sha256") != docx_sha
        or manifest.get("site_factor_profile") != profile
    ):
        return result("FAIL", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_DOCX_BINDING")
    try:
        visible_text = _normalise_visible_text(_extract_docx_visible_text(docx_path))
    except (ValueError, ET.ParseError) as exc:
        return result(
            "FAIL",
            "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_DOCX",
            error=str(exc)[:300],
        )
    if profile == "no_dedicated_site":
        basis = str(manifest.get("no_dedicated_site_basis") or payload.get("no_dedicated_site_basis") or "").strip()
        if len(_normalise_visible_text(basis)) < 8:
            return result("FAIL", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_NA_BASIS")
        return result(
            "PASS",
            "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_PASS",
            site_factor_profile=profile,
            candidate_docx_sha256=docx_sha,
            factor_count=0,
        )
    factors = manifest.get("factors")
    if not isinstance(factors, list):
        return result("FAIL", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_MANIFEST")
    by_id: dict[str, dict[str, Any]] = {}
    duplicates: list[str] = []
    for item in factors:
        if not isinstance(item, dict) or not str(item.get("factor_id") or "").strip():
            return result("FAIL", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_MANIFEST")
        factor_id = str(item["factor_id"])
        if factor_id in by_id:
            duplicates.append(factor_id)
        by_id[factor_id] = item
    if duplicates:
        return result(
            "FAIL",
            "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_DUPLICATE",
            duplicates=sorted(set(duplicates)),
        )
    required = set(SITE_FACTOR_REQUIRED_BY_PROFILE[profile])
    missing = sorted(required - set(by_id))
    if missing:
        return result(
            "FAIL",
            "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_MISSING_FACTORS",
            missing=missing,
        )
    always_applicable = SITE_FACTOR_ALWAYS_APPLICABLE[profile]
    for factor_id in SITE_FACTOR_REQUIRED_BY_PROFILE[profile]:
        item = by_id[factor_id]
        applicability = str(item.get("applicability") or "")
        if applicability not in {"applicable", "to_be_confirmed", "N/A"}:
            return result(
                "FAIL",
                "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_APPLICABILITY",
                factor_id=factor_id,
            )
        if factor_id in always_applicable and applicability != "applicable":
            return result(
                "FAIL",
                "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_REQUIRED_APPLICABLE",
                factor_id=factor_id,
            )
        if applicability == "N/A":
            if len(_normalise_visible_text(str(item.get("n_a_basis") or ""))) < 8:
                return result(
                    "FAIL",
                    "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_NA_BASIS",
                    factor_id=factor_id,
                )
            continue
        if applicability == "to_be_confirmed":
            required_pending = ("basis", "responsible_party", "professional_interface")
            if any(not str(item.get(field) or "").strip() for field in required_pending):
                return result(
                    "FAIL",
                    "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_PENDING_INTERFACE",
                    factor_id=factor_id,
                )
        sources = item.get("sources")
        if applicability == "applicable" and (
            not isinstance(sources, list)
            or not sources
            or not all(_valid_site_factor_source(source) for source in sources)
        ):
            return result(
                "FAIL",
                "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_SOURCE",
                factor_id=factor_id,
            )
        if factor_id in SITE_FACTOR_PUBLIC_BASELINES and not any(
            isinstance(source, dict) and source.get("source_type") == "official_public"
            for source in (sources or [])
        ):
            return result(
                "FAIL",
                "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_SOURCE",
                factor_id=factor_id,
                official_public_required=True,
            )
        anchors = {
            "section_heading": str(item.get("section_heading") or "").strip(),
            "body_anchor_text": str(item.get("body_anchor_text") or "").strip(),
            "project_response_anchor_text": str(item.get("project_response_anchor_text") or "").strip(),
        }
        missing_anchors = [name for name, value in anchors.items() if not value]
        if missing_anchors or any(_normalise_visible_text(value) not in visible_text for value in anchors.values()):
            return result(
                "FAIL",
                "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_BODY_ANCHOR",
                factor_id=factor_id,
                missing=missing_anchors,
            )
        semantic_text = _normalise_visible_text(
            anchors["body_anchor_text"] + anchors["project_response_anchor_text"]
        )
        if not any(signal in semantic_text for signal in SITE_FACTOR_SEMANTIC_SIGNALS[factor_id]):
            return result(
                "FAIL",
                "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_SEMANTIC_ANCHOR",
                factor_id=factor_id,
            )
    return result(
        "PASS",
        "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_PASS",
        site_factor_profile=profile,
        candidate_docx_sha256=docx_sha,
        manifest_sha256=manifest_sha,
        factor_count=len(required),
    )


def financial_template_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_FINANCIAL_TEMPLATE_FIT")
    if na:
        return na
    source_sha = payload.get("source_template_sha256", payload.get("source_sha256"))
    if payload.get("template_id") != TEMPLATE_ID or source_sha != TEMPLATE_SHA:
        return result("FAIL", "FS_FINANCIAL_TEMPLATE_FIT_FAIL_TEMPLATE_IDENTITY")
    if (
        payload.get("runtime_asset_sha256") != RUNTIME_ASSET_SHA
        or payload.get("runtime_content_fingerprint_sha256")
        != RUNTIME_CONTENT_FINGERPRINT_SHA
    ):
        return result("FAIL", "FS_FINANCIAL_TEMPLATE_FIT_FAIL_RUNTIME_IDENTITY")
    sheets = payload.get("core_sheets", [])
    if not isinstance(sheets, list) or any(sheet not in sheets for sheet in CORE_SHEETS):
        return result("FAIL", "TEMPLATE_FORMULA_LINEAGE_LOSS", missing_core_sheets=True)
    if payload.get("sample_value_leaks", 0) or payload.get("instruction_leaks", 0):
        return result("FAIL", "TEMPLATE_SAMPLE_OR_INSTRUCTION_LEAKAGE")
    if not payload.get("formula_topology_preserved", False) or payload.get("formula_static_overwrite_count", 0):
        return result("FAIL", "TEMPLATE_FORMULA_LINEAGE_LOSS")
    if not payload.get("linkage_check_pass", False):
        return result("FAIL", "FORMULA_LINKAGE_BREAK")
    if payload.get("formula_error_count", 0) or payload.get("external_link_count", 0):
        return result("FAIL", "FS_FINANCIAL_TEMPLATE_FIT_FAIL_FORMULA_OR_LINK")
    if payload.get("native_recalculation_engine") not in {"WPS", "Excel"} or not payload.get("native_recalculation_pass", False):
        return result("FAIL", "FS_FINANCIAL_TEMPLATE_FIT_FAIL_NATIVE_RECALC")
    if not payload.get("body_appendix_workbook_same_model", False):
        return result("FAIL", "FS_FINANCIAL_TEMPLATE_FIT_FAIL_MULTI_MODEL")
    if payload.get("financial_model_mode", "commercial_revenue") == "public_non_revenue":
        public_policy_ok = all(
            (
                payload.get("operating_revenue_policy")
                == "zero_or_supported_incidental_only",
                payload.get("undefined_metric_policy")
                == "preserve_native_result_and_mark_not_applicable_when_no_root",
                payload.get("fiscal_sustainability_extension_linked", False),
                payload.get("fiscal_sustainability_checks_pass", False),
                not payload.get("fabricated_operating_revenue", False),
                not payload.get("forced_positive_profitability", False),
            )
        )
        if not public_policy_ok:
            return result(
                "FAIL",
                "FS_FINANCIAL_TEMPLATE_FIT_FAIL_PUBLIC_NON_REVENUE_POLICY",
            )
    return result("PASS", "FS_FINANCIAL_TEMPLATE_FIT_PASS")


def demand_build_solution_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_DEMAND_BUILD_SOLUTION_FIT")
    if na:
        return na
    if payload.get("demand_status") == "N/A" or payload.get("construction_content_status") == "N/A" or payload.get("construction_solution_status") == "N/A":
        return result("FAIL", "FS_DEMAND_BUILD_SOLUTION_FIT_FAIL_NA")
    chains = payload.get("demand_build_chains", [])
    required = {
        "demand_evidence",
        "output_target",
        "construction_item",
        "scope_or_quantity",
        "solution",
        "resource_and_interface",
        "acceptance",
        "investment_line",
        "operation_and_benefit",
    }
    if not chains or any(not required.issubset(set(chain)) or any(not str(chain.get(key, "")).strip() for key in required) for chain in chains):
        return result("FAIL", "FS_DEMAND_BUILD_SOLUTION_FIT_FAIL_INCOMPLETE_CHAIN")
    return result("PASS", "FS_DEMAND_BUILD_SOLUTION_FIT_PASS", chains=len(chains))


def public_utility_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_PUBLIC_UTILITY_APPLICABILITY_FIT")
    if na:
        return na
    mode = payload.get("construction_asset_mode")
    actual_scope = payload.get("utility_scope")
    capacity_change = payload.get("utility_capacity_change")
    allowed_capacity_changes = {"new", "expanded", "unchanged", "unknown"}
    if capacity_change not in allowed_capacity_changes:
        return result(
            "FAIL", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_CAPACITY_CHANGE"
        )
    if capacity_change == "unknown" and payload.get(
        "utility_capacity_change_material", True
    ):
        return result("FAIL", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_UNKNOWN")
    expected = {
        "new_build_factory_or_building": "full_new_build",
        "new_equipment_with_utility_load": "incremental_modification",
        "existing_facility_actual_upgrade": "incremental_modification",
        "existing_facility_direct_use": "existing_direct_use",
        "light_asset_operation": "no_traditional_utility",
        "digital_system": "no_traditional_utility",
    }.get(mode)
    if mode == "digital_system" and payload.get("major_power_or_cooling_load"):
        expected = "incremental_modification"
    if mode == "mixed":
        components = set(payload.get("construction_asset_components", []))
        if payload.get("physical_output_trigger") or "new_build_factory_or_building" in components:
            expected = "full_new_build"
        elif payload.get("major_power_or_cooling_load") or "existing_facility_actual_upgrade" in components:
            expected = "incremental_modification"
        elif "existing_facility_direct_use" in components:
            expected = "existing_direct_use"
        elif components and components.issubset({"light_asset_operation", "digital_system"}):
            expected = "no_traditional_utility"
    if expected is None or actual_scope != expected:
        return result("FAIL", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_SCOPE", expected=expected, actual=actual_scope)
    systems = payload.get("utility_systems", [])
    if expected == "full_new_build":
        required_fields = {"system", "demand_or_load_basis", "scheme", "investment_line", "operation_owner"}
        if not systems or any(not required_fields.issubset(set(system)) for system in systems):
            return result("FAIL", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_DETAIL")
    if expected == "incremental_modification" and not payload.get("incremental_scope_only", False):
        return result("FAIL", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_EXISTING_SCOPE")
    if expected in {"existing_direct_use", "no_traditional_utility"} and payload.get("invented_new_utilities", False):
        return result("FAIL", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_INVENTED")
    return result("PASS", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_PASS", utility_scope=actual_scope)


def narrative_table_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_NARRATIVE_TABLE_FIT")
    if na:
        return na
    blocks = payload.get("content_blocks", [])
    if not blocks:
        return result("FAIL", "FS_NARRATIVE_TABLE_FIT_FAIL_EMPTY")
    for block in blocks:
        relationship = block.get("relationship")
        carrier = block.get("carrier")
        if relationship == "comparison" and carrier == "repeated_long_paragraphs" and not block.get("exception_reason"):
            return result("FAIL", "FS_NARRATIVE_TABLE_FIT_FAIL_COMPARISON_NOT_TABLE")
        if relationship == "causal_reasoning" and carrier == "table_only":
            return result("FAIL", "FS_NARRATIVE_TABLE_FIT_FAIL_REASONING_TABLE_ONLY")
    table_only_ratio = sum(block.get("carrier") == "table_only" for block in blocks) / len(blocks)
    if table_only_ratio > 0.65:
        return result("FAIL", "FS_NARRATIVE_TABLE_FIT_FAIL_WORKBOOK_STYLE")
    return result("PASS", "FS_NARRATIVE_TABLE_FIT_PASS")


def financial_projection_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_FINANCIAL_REPORT_PROJECTION_FIT")
    if na:
        return na
    required_body = {"scope", "assumptions", "key_results", "decision_tables", "sensitivity", "conclusion", "appendix_references"}
    body = payload.get("financial_body", {})
    if not required_body.issubset(set(body)):
        return result("FAIL", "FS_FINANCIAL_REPORT_PROJECTION_FIT_FAIL_BODY")
    if payload.get("full_schedules_in_body", False) or not payload.get("full_schedules_after_conclusion", False):
        return result("FAIL", "FS_FINANCIAL_REPORT_PROJECTION_FIT_FAIL_PLACEMENT")
    if payload.get("stale_cross_reference_count", 0):
        return result("FAIL", "FS_FINANCIAL_REPORT_PROJECTION_FIT_FAIL_REFERENCE")
    if not payload.get("body_appendix_workbook_same_model", False):
        return result("FAIL", "FS_FINANCIAL_REPORT_PROJECTION_FIT_FAIL_MULTI_MODEL")
    return result("PASS", "FS_FINANCIAL_REPORT_PROJECTION_FIT_PASS")


def official_base_coverage_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_OFFICIAL_BASE_COVERAGE_FIT")
    if na:
        return na
    required = set(payload.get("official_required_functions", []))
    covered = set(payload.get("official_covered_functions", []))
    if payload.get("government_project"):
        required |= GOVERNMENT_OFFICIAL_REQUIRED_FUNCTIONS
    if not required or required - covered:
        return result("FAIL", "FS_OFFICIAL_BASE_COVERAGE_FIT_FAIL_MISSING", missing=sorted(required - covered))
    if payload.get("government_project") and not {"需求分析", "建设内容和规模", "项目产出方案"}.issubset(covered):
        return result("FAIL", "FS_OFFICIAL_BASE_COVERAGE_FIT_FAIL_THIRD_PART")
    if payload.get("project_supplement_replaced_base", False) or payload.get("cross_chapter_duplicate_count", 0):
        return result("FAIL", "FS_OFFICIAL_BASE_COVERAGE_FIT_FAIL_REPLACE_OR_DUPLICATE")
    return result("PASS", "FS_OFFICIAL_BASE_COVERAGE_FIT_PASS")


def conditional_applicability_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_CONDITIONAL_APPLICABILITY_FIT")
    if na:
        return na
    for item in payload.get("conditional_items", []):
        state = item.get("applicability")
        if state == "applicable" and not all(item.get(field) for field in ("basis", "frontstage_action", "responsible_party")):
            return result("FAIL", "FS_CONDITIONAL_APPLICABILITY_FIT_FAIL_APPLICABLE_DETAIL")
        if state == "to_be_confirmed" and item.get("frontstage_claim") in {"不涉及", "已落实", "手续齐全"}:
            return result("FAIL", "FS_CONDITIONAL_APPLICABILITY_FIT_FAIL_FALSE_NA")
        if state == "N/A" and not item.get("basis"):
            return result("FAIL", "FS_CONDITIONAL_APPLICABILITY_FIT_FAIL_NA_BASIS")
    if payload.get("irrelevant_condition_dump", False):
        return result("FAIL", "FS_CONDITIONAL_APPLICABILITY_FIT_FAIL_DUMP")
    return result("PASS", "FS_CONDITIONAL_APPLICABILITY_FIT_PASS")


def implementation_separation_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT")
    if na:
        return na
    if not payload.get("construction_management_exists") or not payload.get("independent_implementation_chapter"):
        return result("FAIL", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT_FAIL_MERGED")
    stages = set(payload.get("implementation_stages", []))
    required = {"前期手续", "设计", "资金", "采购", "施工或部署", "试运行", "验收", "运行准备"}
    if required - stages:
        return result("FAIL", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT_FAIL_INCOMPLETE", missing=sorted(required - stages))
    if payload.get("construction_schedule_id") != payload.get("implementation_schedule_id"):
        return result("FAIL", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT_FAIL_TWO_SCHEDULES")
    return result("PASS", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT_PASS")


def entity_construction_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT")
    if na:
        return na
    if not payload.get("entity_construction_applicable", False):
        return result("NOT_APPLICABLE", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT_NOT_APPLICABLE")
    required = {"技术方案", "设备方案", "工程方案", "智慧园区与信息系统建设", "施工组织与管理方式"}
    sections = set(payload.get("construction_chapter_sections", []))
    if required - sections:
        return result("FAIL", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT_FAIL_MISSING", missing=sorted(required - sections))
    if payload.get("digitalization_as_level_one", False) or payload.get("product_replaces_core_sections", False):
        return result("FAIL", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT_FAIL_PLACEMENT")
    if payload.get("product_full_duplicate_count", 0):
        return result("FAIL", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT_FAIL_DUPLICATE")
    return result("PASS", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT_PASS")


def energy_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_ENERGY_ANALYSIS_FIT")
    if na:
        return na
    trigger = any(
        payload.get(key, False)
        for key in (
            "physical_product_output",
            "land_or_factory_approval",
            "production_line_or_process_equipment",
            "dedicated_digital_infrastructure",
            "major_power_or_cooling_load",
        )
    )
    asset_profile = payload.get("energy_asset_profile")
    low_load_profiles = {
        "pure_information_technology",
        "existing_facility_low_load_renovation",
    }
    high_load_profiles = {
        "physical_production_or_construction",
        "hybrid_or_high_load_digital",
    }
    if asset_profile not in low_load_profiles | high_load_profiles:
        return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_ASSET_PROFILE")
    if trigger and asset_profile in low_load_profiles:
        return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_ASSET_PROFILE")
    if not trigger and asset_profile in high_load_profiles:
        return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_ASSET_PROFILE")
    low_load_renovation_fact = (
        not trigger
        and payload.get("building_scope") == "renovation"
        and payload.get("construction_asset_mode")
        in {"existing_facility_actual_upgrade", "mixed"}
    )
    if low_load_renovation_fact and asset_profile != "existing_facility_low_load_renovation":
        return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_ASSET_PROFILE")
    expected_mode = "standalone_chapter" if trigger else "embedded_resource_energy_effect"
    if payload.get("energy_presentation_mode") != expected_mode:
        return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_PRESENTATION", expected=expected_mode)
    if not payload.get("energy_discussed", False):
        return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_MISSING")
    if trigger:
        items = payload.get("energy_items", [])
        if not items:
            return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_NO_ITEMS")
        calculated = 0.0
        for item in items:
            quantity = float(item.get("equipment_count", 0)) * float(item.get("power_or_unit_use", 0)) * float(item.get("load_factor", 0)) * float(item.get("annual_hours_or_output", 0))
            if not math.isclose(quantity, float(item.get("reported_physical_quantity", -1)), rel_tol=1e-6, abs_tol=1e-6):
                return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_PHYSICAL_TIE_OUT")
            conversion_standard = str(item.get("conversion_standard", ""))
            if (
                not conversion_standard
                or "1吨煤发" in conversion_standard
                or float(item.get("tce_factor", 0)) <= 0
            ):
                return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_CONVERSION_SOURCE")
            calculated += quantity * float(item["tce_factor"])
        if not math.isclose(calculated, float(payload.get("reported_tce", -1)), rel_tol=1e-6, abs_tol=1e-6):
            return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_TCE")
        if not payload.get("finance_carbon_tie_out", False):
            return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_FINANCE_CARBON_TIE_OUT")
        if payload.get("impact_chapter_duplicates_full_analysis", False):
            return result("FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_DUPLICATE")
    return result("PASS", "FS_ENERGY_ANALYSIS_FIT_PASS", presentation=expected_mode)


def module_placement_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_OFFICIAL_MODULE_PLACEMENT_FIT")
    if na:
        return na
    expected = {
        "risk_emergency_plan": {"风险"},
        "绩效": {"运营"},
        "培训": {"运营", "安全", "实施"},
        "社区合作": {"运营", "社会影响"},
    }
    for name, allowed in expected.items():
        location = payload.get("module_locations", {}).get(name)
        if location not in allowed:
            if not payload.get("forced_template_exception", {}).get(name):
                return result("FAIL", "FS_OFFICIAL_MODULE_PLACEMENT_FIT_FAIL_LOCATION", module=name)
    if payload.get("project_emergency_service_function_applicable", False):
        locations = set(payload.get("project_emergency_service_function_locations", []))
        allowed = {"需求与产出", "建设方案", "运营"}
        if not locations or not locations.issubset(allowed):
            return result(
                "FAIL",
                "FS_OFFICIAL_MODULE_PLACEMENT_FIT_FAIL_EMERGENCY_SEMANTICS",
            )
    if payload.get("module_duplicate_count", 0):
        return result("FAIL", "FS_OFFICIAL_MODULE_PLACEMENT_FIT_FAIL_DUPLICATE")
    return result("PASS", "FS_OFFICIAL_MODULE_PLACEMENT_FIT_PASS")


def visual_evidence_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_VISUAL_EVIDENCE_LAYOUT_FIT")
    if na:
        return na
    if not payload.get("market_data_chart", False) or not payload.get("market_chart_data_tie_out", False):
        return result("FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_MARKET_CHART")
    if not payload.get("text_above_figure_below", False):
        return result("FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_ORDER")
    if payload.get("information_architecture_required") and not payload.get("information_architecture_present"):
        return result("FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_ARCHITECTURE")
    if payload.get("renovation_visuals_required") and not payload.get("renovation_plan_and_rendering_present"):
        return result("FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_RENOVATION")
    if payload.get("client_image_unaccounted_count", 0) or payload.get("invalid_decorative_image_count", 0):
        return result("FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_IMAGE_INVENTORY")
    return result("PASS", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_PASS")


def word_layout_gate(payload: dict[str, Any]) -> dict[str, Any]:
    na = not_applicable(payload, "FS_WORD_LAYOUT_TYPOGRAPHY_FIT")
    if na:
        return na
    expected = {
        "non_cover_font_family": "仿宋",
        "body_font_size_pt": 14,
        "body_alignment": "both",
        "body_line_spacing_multiple": 1.5,
        "heading_1_font_size_pt": 16,
        "heading_2_font_size_pt": 15,
        "heading_3_font_size_pt": 14,
        "heading_1_alignment": "left",
        "heading_2_alignment": "left",
        "heading_1_page_break_before": True,
        "toc_outline_range": "1-2",
        "body_first_line_indent_chars": 2,
        "table_paragraph_alignment": "left",
        "regular_body_table_font_size_pt": 12,
        "dense_body_table_allowed_sizes_pt": [9, 12],
        "financial_appendix_wide_table_font_size_pt": 8,
        "financial_appendix_narrow_table_font_size_pt": 9,
        "figure_caption_alignment": "left",
        "portrait_page_geometry_profile": "A4_30_25_27_25_13_13",
        "landscape_financial_geometry_profile": "A4_25_25_15_15_8_8",
        "generated_figure_min_print_text_pt": 10.5,
    }
    profile_id = str(payload.get("format_profile_id") or "")
    if profile_id not in FS_FORMAT_PROFILE_IDS:
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_STYLE", field="format_profile_id")
    if profile_id != FS_FORMAT_PROFILE_ID and payload.get("historical_artifact_review") is not True:
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_STYLE", field="historical_artifact_review")
    active_tables = FS_FORMAT_PROFILES[profile_id]["tables"]
    expected.update({
        "dense_body_table_allowed_sizes_pt": active_tables["dense_body_allowed_sizes_pt"],
        "financial_appendix_wide_table_font_size_pt": active_tables["financial_appendix_wide_size_pt"],
        "financial_appendix_narrow_table_font_size_pt": active_tables["financial_appendix_narrow_size_pt"],
    })
    for key, value in expected.items():
        actual = payload.get(key)
        if key == "generated_figure_min_print_text_pt":
            if float(actual or 0) < value:
                return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_STYLE", field=key)
        elif actual != value:
            if key == "heading_1_page_break_before":
                return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_CHAPTER_PAGINATION", field=key)
            if key == "toc_outline_range":
                return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_TOC", field=key)
            return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_STYLE", field=key)
    if payload.get("chapter_blank_paragraph_push_count", 0) or payload.get("heading_1_missing_page_break_count", 0):
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_CHAPTER_PAGINATION")
    if payload.get("toc_field_refresh_status") != "PASS" or payload.get("page_field_refresh_status") != "PASS":
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_FIELD_REFRESH")
    if payload.get("table_paragraph_indent_count", 0) or payload.get("non_left_table_paragraph_count", 0):
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_TABLE")
    if payload.get("regular_body_table_wrong_size_count", 0) or payload.get("dense_or_financial_table_wrong_size_count", 0):
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_TABLE")
    if payload.get("table_header_not_repeated_count", 0) or payload.get("table_splittable_row_count", 0):
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_TABLE")
    if payload.get("figure_paragraph_indent_count", 0) or payload.get("figure_outside_binding_safe_zone_count", 0):
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_FIGURE")
    if payload.get("distorted_image_count", 0) or payload.get("figure_caption_not_same_page_count", 0):
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_FIGURE")
    if payload.get("wide_table_portrait_overflow_count", 0):
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_WIDE_TABLE")
    if payload.get("unclean_editing_mark_count", 0):
        return result("FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_UNCLEAN")
    return result("PASS", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_PASS", historical_artifact_review=payload.get("historical_artifact_review") is True, review_mode="historical_artifact_audit" if payload.get("historical_artifact_review") is True else "current_format_validation", release_eligible=False)


def project_shape_gate(payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get("fixture_kind") != "fs_project_shape":
        return result("NOT_APPLICABLE", "FS_PROJECT_SHAPE_ROUTING_FIT_NOT_APPLICABLE")
    actual_type = payload.get("actual_document_type")
    claimed_type = payload.get("document_type")
    if claimed_type == "feasibility_study" and actual_type != "feasibility_study":
        return result("FAIL", "FS_PROJECT_SHAPE_ROUTING_FIT_FAIL_DOCUMENT_ROLE")
    if claimed_type == "feasibility_study" and not payload.get("single_project_boundary", False):
        return result("FAIL", "FS_PROJECT_SHAPE_ROUTING_FIT_FAIL_MULTI_PROJECT")
    if payload.get("physical_output_trigger") and payload.get("construction_asset_mode") in {"light_asset_operation", "digital_system"}:
        return result("FAIL", "FS_PROJECT_SHAPE_ROUTING_FIT_FAIL_ASSET_MODE")
    return result("PASS", "FS_PROJECT_SHAPE_ROUTING_FIT_PASS")


def numerical_sanity_gate(payload: dict[str, Any]) -> dict[str, Any]:
    for calculation in payload.get("calculations", []):
        operands = [float(value) for value in calculation.get("operands", [])]
        operator = calculation.get("operator")
        if operator == "+":
            expected = sum(operands)
        elif operator == "*":
            expected = math.prod(operands)
        elif operator == "-" and operands:
            expected = operands[0] - sum(operands[1:])
        elif operator == "/" and len(operands) == 2 and operands[1] != 0:
            expected = operands[0] / operands[1]
        else:
            return result("FAIL", "FS_NUMERICAL_SANITY_FIT_FAIL_FORMULA")
        if not math.isclose(expected, float(calculation.get("reported", math.nan)), rel_tol=1e-6, abs_tol=1e-6):
            return result("FAIL", "FS_NUMERICAL_SANITY_FIT_FAIL_ARITHMETIC", expected=expected)
    if payload.get("loan_double_counted_as_investment", False):
        return result("FAIL", "FS_NUMERICAL_SANITY_FIT_FAIL_LOAN_DOUBLE_COUNT")
    if payload.get("same_cashflow_tax_pre_npv") is not None and payload.get("same_cashflow_tax_after_npv") is not None:
        if payload["same_cashflow_tax_pre_npv"] < payload["same_cashflow_tax_after_npv"] and not payload.get("tax_view_explanation"):
            return result("FAIL", "FS_NUMERICAL_SANITY_FIT_FAIL_TAX_VIEW")
    return result("PASS", "FS_NUMERICAL_SANITY_FIT_PASS")


def scope_symmetry_gate(payload: dict[str, Any]) -> dict[str, Any]:
    chains = ("construction", "investment", "implementation", "operation", "output_or_revenue", "cost_or_cashflow")
    for module in payload.get("modules", []):
        values = [bool(module.get(chain)) for chain in chains]
        if any(values) and not all(values):
            if not module.get("separate_scenario_complete", False):
                return result("FAIL", "FS_SCOPE_MODEL_SYMMETRY_FIT_FAIL", module=module.get("id"))
    return result("PASS", "FS_SCOPE_MODEL_SYMMETRY_FIT_PASS")


def demand_output_revenue_gate(payload: dict[str, Any]) -> dict[str, Any]:
    output_mode = payload.get("project_output_mode", "revenue_generating")
    if output_mode == "public_non_revenue":
        demand_object = str(payload.get("demand_object", "")).strip()
        output_object = str(payload.get("output_object", "")).strip()
        cost_object = str(payload.get("cost_object", "")).strip()
        if not demand_object or not output_object or not cost_object:
            return result(
                "FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_EMPTY_OBJECT"
            )
        if not (demand_object == output_object == cost_object):
            return result(
                "FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_PUBLIC_OBJECT"
            )
        if payload.get("revenue_role") != "none" or str(
            payload.get("revenue_object", "")
        ).strip() not in {"", "N/A"}:
            return result(
                "FAIL",
                "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_FABRICATED_REVENUE",
            )
        if not payload.get("public_output_metrics"):
            return result(
                "FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_PUBLIC_OBJECT"
            )
        capacity = float(payload.get("shared_capacity", 0))
        allocations = sum(float(value) for value in payload.get("capacity_allocations", []))
        if capacity and allocations > capacity + 1e-9:
            return result("FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_DUPLICATION")
        return result("PASS", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_PASS")
    if not all(
        str(payload.get(key, "")).strip()
        for key in ("market_object", "output_object", "revenue_object")
    ):
        return result("FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_EMPTY_OBJECT")
    if not (
        payload.get("market_object") == payload.get("output_object") == payload.get("revenue_object")
    ):
        return result("FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_OBJECT")
    capacity = float(payload.get("shared_capacity", 0))
    allocations = sum(float(value) for value in payload.get("capacity_allocations", []))
    if capacity and allocations > capacity + 1e-9:
        return result("FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_DUPLICATION")
    return result("PASS", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_PASS")


def funding_status_gate(payload: dict[str, Any]) -> dict[str, Any]:
    allowed = {"planned_application", "approved", "contracted", "received", "restricted", "available"}
    for source in payload.get("funding_sources", []):
        if source.get("actual_status") not in allowed or source.get("frontstage_status") != source.get("actual_status"):
            return result("FAIL", "FS_FUNDING_STATUS_CAPACITY_FIT_FAIL_STATUS")
        if source.get("actual_status") == "planned_application" and source.get("frontstage_status") in {"received", "available"}:
            return result("FAIL", "FS_FUNDING_STATUS_CAPACITY_FIT_FAIL_STATUS")
    if payload.get("self_financing_required", 0) > 0 and not payload.get("self_financing_capacity_evidence"):
        return result("FAIL", "FS_FUNDING_STATUS_CAPACITY_FIT_FAIL_CAPACITY")
    if not payload.get("funding_timing_matches_spending", False):
        return result("FAIL", "FS_FUNDING_STATUS_CAPACITY_FIT_FAIL_TIMING")
    return result("PASS", "FS_FUNDING_STATUS_CAPACITY_FIT_PASS")


def stakeholder_return_gate(payload: dict[str, Any]) -> dict[str, Any]:
    required = set(payload.get("investing_entities", []))
    modeled = set(payload.get("cashflow_entities", []))
    if required - modeled:
        return result("FAIL", "FS_STAKEHOLDER_RETURN_FIT_FAIL_INVESTOR_VIEW", missing=sorted(required - modeled))
    if payload.get("counterparty_benefit_used_as_investor_return", False):
        return result("FAIL", "FS_STAKEHOLDER_RETURN_FIT_FAIL_SUBSTITUTION")
    return result("PASS", "FS_STAKEHOLDER_RETURN_FIT_PASS")


def engineering_provenance_gate(payload: dict[str, Any]) -> dict[str, Any]:
    project_location = payload.get("project_location")
    facility_type = payload.get("facility_type")
    for parameter in payload.get("engineering_parameters", []):
        if parameter.get("location") not in {project_location, "national"}:
            return result("FAIL", "FS_ENGINEERING_PROVENANCE_FIT_FAIL_LOCATION")
        if parameter.get("facility_type") not in {facility_type, "general"}:
            return result("FAIL", "FS_ENGINEERING_PROVENANCE_FIT_FAIL_FACILITY")
        if not parameter.get("source") or not parameter.get("responsible_professional"):
            return result("FAIL", "FS_ENGINEERING_PROVENANCE_FIT_FAIL_SOURCE")
        if parameter.get("standard_current") is False:
            return result("FAIL", "FS_ENGINEERING_PROVENANCE_FIT_FAIL_STANDARD")
    if payload.get("foreign_place_terms") or payload.get("copied_long_passage_count", 0):
        return result("FAIL", "FS_ENGINEERING_PROVENANCE_FIT_FAIL_CORPUS_POLLUTION")
    return result("PASS", "FS_ENGINEERING_PROVENANCE_FIT_PASS")


def language_role_gate(payload: dict[str, Any]) -> dict[str, Any]:
    actual_type = payload.get("actual_document_type")
    text = str(payload.get("text", ""))
    if actual_type == "implementation_plan":
        if any(cue in text for cue in ("感谢领导", "保证成功", "数据绝对真实", "恳请批示")):
            return result("FAIL", "CLIENT_CLEAN_LANGUAGE_SYSTEM_FIT_FAIL")
        required = ("范围", "进度", "采购", "验收", "责任")
        if all(cue in text for cue in required):
            return result("PASS", "IMPLEMENTATION_LANGUAGE_ROLE_PASS")
    if actual_type == "strategic_plan":
        return result("PASS", "STRATEGIC_LANGUAGE_ROLE_PASS")
    if actual_type == "feasibility_study" and sum(cue in text for cue in ("价值耦合器", "生态闭环", "引擎矩阵")) >= 2:
        return result("FAIL", "LANGUAGE_SYSTEM_FIT_FAIL_CONCEPT_PACKAGING")
    return result("PASS", "LANGUAGE_SYSTEM_FIT_PASS")


def content_depth_market_visual_gate(payload: dict[str, Any]) -> dict[str, Any]:
    """Fail closed on physically bound depth, industry scale and chart mapping."""
    if payload.get("document_type") != "feasibility_study":
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_IDENTITY")
    if payload.get("fs_contract_version") != FS_CONTRACT_VERSION:
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_CONTRACT_VERSION"
        )

    allowed_threshold_bases = {
        "client_template",
        "mandatory_format",
        "reference_report",
        "delivery_spec",
        "chapter_budget",
    }
    try:
        minimum_chars = int(payload.get("frozen_body_min_chars", 0))
        padding_count = int(payload.get("padding_or_repetition_count", 0))
        underdeveloped_count = int(
            payload.get("underdeveloped_required_chapter_count", 0)
        )
    except (TypeError, ValueError):
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_THRESHOLD_NOT_FROZEN"
        )
    if (
        minimum_chars <= 0
        or payload.get("body_threshold_basis") not in allowed_threshold_bases
        or payload.get("body_scope") != "main_body_excluding_appendices"
    ):
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_THRESHOLD_NOT_FROZEN"
        )

    docx_path = Path(str(payload.get("docx_path", ""))).expanduser()
    measurement_path = Path(
        str(payload.get("body_measurement_path", ""))
    ).expanduser()
    measure_script = Path(__file__).with_name("measure_docx_delivery.py")
    if not docx_path.is_file() or not measurement_path.is_file():
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING"
        )
    docx_sha = hashlib.sha256(docx_path.read_bytes()).hexdigest()
    measurement_sha = hashlib.sha256(measurement_path.read_bytes()).hexdigest()
    if (
        payload.get("docx_sha256") != docx_sha
        or payload.get("body_measurement_sha256") != measurement_sha
    ):
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING"
        )
    try:
        measurement = json.loads(measurement_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING"
        )
    measure_tool_sha = hashlib.sha256(measure_script.read_bytes()).hexdigest()
    if (
        Path(str(measurement.get("measurement_tool_path", ""))).resolve()
        != measure_script.resolve()
        or measurement.get("measurement_tool_sha256") != measure_tool_sha
        or Path(str(measurement.get("docx", ""))).resolve() != docx_path.resolve()
        or measurement.get("docx_sha256") != docx_sha
        or measurement.get("body_scope") != "main_body_excluding_appendices"
    ):
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING"
        )
    measure_spec = importlib.util.spec_from_file_location(
        "beiming_docx_measure_revalidation", measure_script
    )
    if measure_spec is None or measure_spec.loader is None:
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING"
        )
    measure_module = importlib.util.module_from_spec(measure_spec)
    sys.modules[measure_spec.name] = measure_module
    measure_spec.loader.exec_module(measure_module)
    try:
        recomputed = measure_module.measure_effective_body(
            docx_path.resolve(),
            str(measurement.get("body_start_regex", "")),
            measurement.get("body_end_regex"),
        )
    except (OSError, ValueError, zipfile.BadZipFile):
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING"
        )
    metric = payload.get("body_measurement_metric")
    metric_key = {
        "cjk_characters": "body_effective_cjk_characters",
        "nonspace_characters": "body_effective_nonspace_characters",
    }.get(metric)
    required_exclusions = {"cover", "toc", "header_footer", "appendices"}
    if (
        metric_key is None
        or recomputed.get("body_start_match_count") != 1
        or not str(measurement.get("body_end_regex", "")).strip()
        or recomputed.get("body_end_mode") != "heading_regex"
        or recomputed.get("body_end_match_count") != 1
        or not str(recomputed.get("body_start_style", "")).strip()
        # The appendix title can legitimately use a dedicated front-matter
        # heading style (for example ``Front Body Heading``), while the first
        # chapter uses ``Heading 1``.  Boundary integrity is established by
        # the semantic heading match and its position, not by style identity;
        # requiring equality made a no-summary report fail spuriously.
        or recomputed.get("body_end_is_first_appendix_heading") is not True
        or not required_exclusions.issubset(
            set(measurement.get("excluded_components", []))
        )
        or any(
            measurement.get(key) != recomputed.get(key)
            for key in (
                "body_start_match_count",
                "body_end_match_count",
                "body_end_mode",
                "body_start_style",
                "body_end_style",
                "first_appendix_heading_text",
                "body_end_is_first_appendix_heading",
                "body_effective_cjk_characters",
                "body_effective_nonspace_characters",
            )
        )
    ):
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING"
        )
    actual_chars = int(recomputed[metric_key])
    if int(payload.get("body_effective_char_count", -1)) != actual_chars:
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING"
        )
    if not payload.get("effective_count_excludes_nonbody", False) or padding_count > 0:
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_EFFECTIVE_BODY_COUNT"
        )
    if actual_chars < minimum_chars:
        return result(
            "FAIL",
            "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_DEPTH",
            actual_chars=actual_chars,
            minimum_chars=minimum_chars,
        )
    if not payload.get("chapter_budget_complete", False) or underdeveloped_count > 0:
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_CHAPTER_DEPTH")

    claims = payload.get("core_quantitative_claims", [])
    if (
        not payload.get("industry_market_scale_researched", False)
        or not payload.get("industry_market_object_matches_project", False)
        or not isinstance(claims, list)
        or not any(claim.get("dimension") == "industry_scale" for claim in claims)
    ):
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_INDUSTRY_SCALE")

    raw_required = payload.get("market_required_dimensions", [])
    raw_covered = payload.get("market_covered_dimensions", [])
    if not isinstance(raw_required, list) or not isinstance(raw_covered, list):
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_MARKET_COVERAGE")
    required_dimensions = set(raw_required)
    covered_dimensions = set(raw_covered)
    claim_dimensions = {
        str(claim.get("dimension", "")).strip()
        for claim in claims
        if str(claim.get("dimension", "")).strip()
    }
    base_dimensions = {
        "industry_scale",
        "trend",
        "target_region",
        "project_entry_or_scale_basis",
    }
    missing_dimensions = required_dimensions - covered_dimensions
    missing_claim_dimensions = required_dimensions - claim_dimensions
    if (
        not base_dimensions.issubset(required_dimensions)
        or missing_dimensions
        or missing_claim_dimensions
        or not claim_dimensions.issubset(covered_dimensions)
    ):
        return result(
            "FAIL",
            "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_MARKET_COVERAGE",
            missing=sorted(missing_dimensions | missing_claim_dimensions),
        )

    manifest_path = Path(
        str(payload.get("market_visual_manifest_path", ""))
    ).expanduser()
    if not manifest_path.is_file():
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_VISUAL_BINDING")
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    if payload.get("market_visual_manifest_sha256") != manifest_sha:
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_VISUAL_BINDING")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_VISUAL_BINDING")
    if (
        Path(str(manifest.get("docx_path", ""))).resolve() != docx_path.resolve()
        or manifest.get("docx_sha256") != docx_sha
    ):
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_VISUAL_BINDING")
    try:
        with zipfile.ZipFile(docx_path) as archive:
            archive_names = set(archive.namelist())
            document_root = ET.fromstring(archive.read("word/document.xml"))
            relationships_root = ET.fromstring(
                archive.read("word/_rels/document.xml.rels")
            )
            embedded_media = {
                name: archive.read(name)
                for name in archive_names
                if name.startswith("word/media/") and not name.endswith("/")
            }
    except (KeyError, ET.ParseError, zipfile.BadZipFile):
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_VISUAL_BINDING")
    relationship_targets = {
        str(node.attrib.get("Id", "")): str(node.attrib.get("Target", ""))
        for node in relationships_root
    }
    embedded_relationship_ids = {
        str(value)
        for node in document_root.iter()
        for key, value in node.attrib.items()
        if key.endswith("}embed") or key == "embed"
    }
    document_visible_text = "".join(
        node.text or "" for node in document_root.iter() if node.tag.endswith("}t")
    )
    asset_by_id: dict[str, dict[str, Any]] = {}
    for asset in manifest.get("assets", []):
        asset_id = str(asset.get("id", "")).strip()
        asset_path = Path(str(asset.get("path", ""))).expanduser()
        media_path = str(asset.get("docx_media_path", "")).strip()
        relationship_id = str(asset.get("relationship_id", "")).strip()
        caption_or_anchor = str(asset.get("caption_or_anchor", "")).strip()
        expected_target = media_path.removeprefix("word/")
        if (
            not asset_id
            or asset_id in asset_by_id
            or not asset_path.is_file()
            or asset.get("sha256")
            != hashlib.sha256(asset_path.read_bytes()).hexdigest()
            or media_path not in embedded_media
            or hashlib.sha256(embedded_media.get(media_path, b"")).hexdigest()
            != asset.get("sha256")
            or not relationship_id
            or relationship_targets.get(relationship_id) != expected_target
            or relationship_id not in embedded_relationship_ids
            or not caption_or_anchor
            or caption_or_anchor not in document_visible_text
        ):
            return result(
                "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_VISUAL_BINDING"
            )
        asset_by_id[asset_id] = asset

    charts = payload.get("market_charts", [])
    if not isinstance(charts, list) or not charts or not claims:
        return result(
            "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_CORE_DATA_CHART_MAPPING"
        )
    chart_by_id = {
        str(chart.get("id")): chart
        for chart in charts
        if str(chart.get("id", "")).strip()
    }
    claim_ids: set[str] = set()
    decision_claim_ids: set[str] = set()
    for claim in claims:
        claim_id = str(claim.get("id", "")).strip()
        chart_id = str(claim.get("chart_id", "")).strip()
        claim_required = ("dimension", "source", "year", "geography", "unit")
        if (
            not claim_id
            or claim_id in claim_ids
            or not chart_id
            or chart_id not in chart_by_id
            or any(not str(claim.get(key, "")).strip() for key in claim_required)
            or claim_id not in set(chart_by_id[chart_id].get("supports_claim_ids", []))
        ):
            return result(
                "FAIL",
                "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_CORE_DATA_CHART_MAPPING",
                claim_id=claim_id,
            )
        claim_ids.add(claim_id)
        if claim.get("decision_relevant", True) is not False:
            decision_claim_ids.add(claim_id)

    for claim in claims:
        chart_id = str(claim.get("chart_id"))
        chart = chart_by_id[chart_id]
        claim_year = str(claim.get("year", "")).strip()
        chart_year = str(chart.get("year", "")).strip()
        year_matches = claim_year == chart_year or (
            bool(re.fullmatch(r"\d{4}", claim_year)) and claim_year in chart_year
        )
        if (
            str(chart.get("asset_id", "")) not in asset_by_id
            or chart.get("data_tie_out") is not True
            or str(claim.get("source")) != str(chart.get("source"))
            or str(claim.get("geography")) != str(chart.get("geography"))
            or str(claim.get("unit")) != str(chart.get("unit"))
            or not year_matches
        ):
            return result(
                "FAIL",
                "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_CHART_EVIDENCE",
                chart_id=chart_id,
            )

    project_links = payload.get("market_to_project_links", [])
    link_required = {
        "market_claim_id",
        "project_parameter",
        "construction_or_operation_decision",
        "finance_or_output_parameter",
        "calculation_or_rationale",
    }
    if not isinstance(project_links, list) or not project_links:
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_MARKET_PROJECT_LINK")
    link_claim_ids: set[str] = set()
    for link in project_links:
        link_claim_id = str(link.get("market_claim_id", "")).strip()
        if (
            not link_required.issubset(link)
            or any(not str(link.get(key, "")).strip() for key in link_required)
            or link_claim_id not in claim_ids
            or link_claim_id in link_claim_ids
        ):
            return result(
                "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_MARKET_PROJECT_LINK"
            )
        link_claim_ids.add(link_claim_id)
    if not decision_claim_ids.issubset(link_claim_ids):
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_MARKET_PROJECT_LINK")
    if payload.get("industry_scale_used_as_project_revenue", False):
        return result("FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_REVENUE_IDENTITY")
    return result(
        "PASS",
        "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_PASS",
        actual_chars=actual_chars,
        minimum_chars=minimum_chars,
        core_claim_count=len(claims),
        market_chart_count=len(chart_by_id),
        docx_sha256=docx_sha,
        body_measurement_sha256=measurement_sha,
        market_visual_manifest_sha256=manifest_sha,
    )


def positive_argumentation_gate(payload: dict[str, Any]) -> dict[str, Any]:
    """Require a current, full-text, fail-closed frontstage-language review.

    CLIENT_CLEAN_LEXICAL_PASS is intentionally insufficient here.  This gate
    binds the semantic/manual review to the same candidate SHA and feedback
    revision and rejects any unresolved negative/explanatory signal.
    """
    na = not_applicable(payload, "FS_POSITIVE_ARGUMENTATION_FIT")
    if na:
        return na
    candidate_path = Path(str(payload.get("candidate_path", ""))).expanduser()
    review_path = Path(str(payload.get("review_path", ""))).expanduser()
    visual_manifest_path = Path(str(payload.get("visual_manifest_path", ""))).expanduser()
    feedback_revision = payload.get("feedback_revision")
    required_paths = (candidate_path, review_path, visual_manifest_path)
    if (
        not isinstance(feedback_revision, int)
        or feedback_revision <= 0
        or any(not path.is_file() for path in required_paths)
    ):
        return result("FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_REVIEW_EVIDENCE")

    candidate_sha = hashlib.sha256(candidate_path.read_bytes()).hexdigest()
    review_sha = hashlib.sha256(review_path.read_bytes()).hexdigest()
    visual_manifest_sha = hashlib.sha256(visual_manifest_path.read_bytes()).hexdigest()
    if (
        payload.get("candidate_sha256") != candidate_sha
        or payload.get("review_artifact_sha256") != review_sha
        or payload.get("visual_manifest_sha256") != visual_manifest_sha
    ):
        return result("FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_CANDIDATE_BINDING")

    validator_path = Path(__file__).with_name("validate_feasibility_positive_argumentation.py")
    spec = importlib.util.spec_from_file_location("beiming_positive_argumentation", validator_path)
    if spec is None or spec.loader is None:
        return result("FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_REVALIDATION")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    try:
        visual_manifest = module.load_visual_manifest(visual_manifest_path.resolve())
    except (ValueError, json.JSONDecodeError) as error:
        return result("FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_SOURCE_BINDING", error=str(error))

    lexical_validator_path = Path(__file__).with_name("validate_client_clean_copy.py")
    lexical_spec = importlib.util.spec_from_file_location("beiming_client_clean_revalidation", lexical_validator_path)
    if lexical_spec is None or lexical_spec.loader is None:
        return result("FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_LEXICAL_GATE")
    lexical_module = importlib.util.module_from_spec(lexical_spec)
    sys.modules[lexical_spec.name] = lexical_module
    lexical_spec.loader.exec_module(lexical_module)
    candidate_bytes = candidate_path.read_bytes()
    try:
        if candidate_path.suffix.lower() == ".docx":
            # Scan displayed stories through the same reader as the semantic
            # review; keep original ZIP bytes for the candidate SHA binding.
            candidate_text = "\n".join(
                re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", record["text"])
                for record in module.docx_visible_records(candidate_bytes)
            )
        else:
            candidate_text = candidate_bytes.decode("utf-8")
    except (ValueError, zipfile.BadZipFile, KeyError, ET.ParseError, RuntimeError) as error:
        return result("FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_LEXICAL_GATE", error=str(error))
    lexical_actual = lexical_module.validate_text(
        candidate_text,
        source=str(candidate_path.resolve()),
        source_bytes=candidate_bytes,
        project_terms=(),
        document_type="feasibility_study",
    )
    lexical_decision = lexical_actual.get("decision", {})
    if (
        lexical_decision.get("status") != "PASS"
        or lexical_decision.get("scope") != "lexical_backstage_scan_only"
        or lexical_decision.get("release_eligible") is not False
    ):
        return result("FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_LEXICAL_GATE", lexical=lexical_actual)

    review = json.loads(review_path.read_text(encoding="utf-8"))
    actual = module.validate_review(
        candidate=candidate_path.resolve(),
        supplementals=tuple(path.resolve() for path in visual_manifest["visible_text_source_paths"]),
        feedback_revision=feedback_revision,
        visual_artifact_count=int(visual_manifest["visual_artifact_count"]),
        visual_manifest_binding={
            "path": str(visual_manifest["path"]),
            "sha256": str(visual_manifest["sha256"]),
        },
        review=review,
    )
    if actual.get("status") != "PASS":
        return result(
            "FAIL",
            "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_REVALIDATION",
            revalidation=actual,
        )
    return result(
        "PASS",
        "FS_POSITIVE_ARGUMENTATION_FIT_PASS",
        candidate_sha256=candidate_sha,
        review_sha256=review_sha,
        visual_manifest_sha256=visual_manifest_sha,
        visual_artifact_count=int(visual_manifest["visual_artifact_count"]),
        feedback_revision=feedback_revision,
    )


def wps_native_gate(payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get("document_type") != "feasibility_study":
        return result("NOT_APPLICABLE", "WPS_NATIVE_IDENTITY_FIT_NOT_APPLICABLE")
    page_count = int(payload.get("wps_page_count", 0))
    page_numbers = payload.get("rendered_page_numbers", [])
    if page_count <= 0 or page_numbers != list(range(1, page_count + 1)):
        return result("FAIL", "WPS_NATIVE_IDENTITY_FIT_FAIL_PAGE_MANIFEST")
    if not all(payload.get(key) for key in ("docx_sha256", "wps_pdf_sha256", "page_manifest_sha256", "reviewer")):
        return result("FAIL", "WPS_NATIVE_IDENTITY_FIT_FAIL_BINDING")
    if payload.get("pdf_mode") == "image_due_restricted_font":
        if payload.get("font_embedding_status") == "PASS" or payload.get("text_search_copy_status") == "PASS":
            return result("FAIL", "WPS_IMAGE_PDF_EVIDENCE_SPLIT_FAIL")
    if payload.get("table_non_left_count", 0) or payload.get("table_indent_count", 0):
        return result("FAIL", "WPS_TABLE_ALL_LEFT_FIT_FAIL")
    for unit in payload.get("landscape_units", []):
        required = {"heading", "lead", "table_title", "table", "source_or_unit", "direct_conclusion"}
        if not required.issubset(set(unit.get("elements", []))) or unit.get("post_table_blank_ratio", 0) > 0.35:
            return result("FAIL", "WPS_LANDSCAPE_MIN_UNIT_FIT_FAIL")
    for page in payload.get("low_density_pages", []):
        if page.get("role") not in {"cover", "legal_form", "chapter_opener", "natural_end"} and not page.get("merge_impossible", False):
            return result("FAIL", "WPS_DENSITY_ROLE_FIT_FAIL", page=page.get("page"))
    if payload.get("page_boundary_split_count", 0):
        return result("FAIL", "WPS_PAGE_BOUNDARY_PAIR_FIT_FAIL")
    if float(payload.get("minimum_figure_print_text_pt", 10.5)) < 10.5:
        return result("FAIL", "WPS_FIGURE_PRINT_FIT_FAIL")
    if payload.get("sideways_attachment_count", 0):
        return result("FAIL", "WPS_ATTACHMENT_ORIENTATION_FIT_FAIL")
    if payload.get("review_feedback_revision") != payload.get("current_feedback_revision") or not payload.get("reviewed_from_page_one", False):
        return result("FAIL", "WPS_FEEDBACK_INVALIDATION_FIT_FAIL")
    return result("PASS", "WPS_NATIVE_FIT_PASS")


def approved_corpus_gate(payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get("fixture_kind") != "fs_approved_corpus":
        return result("NOT_APPLICABLE", "FS_APPROVED_CORPUS_FIT_NOT_APPLICABLE")
    if not payload.get("source_corpus_read_only", False) or not payload.get("document_role_classified", False):
        return result("FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_IDENTITY")
    if payload.get("sample_fact_import_count", 0) or payload.get("sample_numeric_import_count", 0) or payload.get("sample_image_import_count", 0):
        return result("FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_SAMPLE_FACT_LEAK")
    if payload.get("exact_long_passage_match_count", 0) or payload.get("unresolved_near_copy_count", 0):
        return result("FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_LONG_COPY")
    if not payload.get("current_project_source_binding_complete", False):
        return result("FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_CURRENT_SOURCE")
    level = payload.get("profile_support_level")
    if level in {"CANDIDATE-1", "CANDIDATE-2"} and payload.get("promoted_to_universal", False):
        return result("FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_OVERGENERALIZATION")
    if payload.get("selected_profile_id") in {"urban_strategy_plan", "implementation_plan"} and payload.get("document_type") == "feasibility_study":
        return result("FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_EXCLUDED_ROLE")
    if payload.get("independent_holdout_required") and payload.get("independent_holdout_status") != "PASS":
        return result("FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_HOLDOUT")
    return result("PASS", "FS_APPROVED_CORPUS_FIT_PASS")


GATES: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "fs_financial_template": financial_template_gate,
    "fs_demand_build_solution": demand_build_solution_gate,
    "fs_public_utility": public_utility_gate,
    "fs_narrative_table": narrative_table_gate,
    "fs_financial_projection": financial_projection_gate,
    "fs_official_base_coverage": official_base_coverage_gate,
    "fs_site_selection_factor_coverage": site_selection_factor_gate,
    "fs_conditional_applicability": conditional_applicability_gate,
    "fs_implementation_plan_separation": implementation_separation_gate,
    "fs_entity_construction_chapter": entity_construction_gate,
    "fs_energy_analysis": energy_gate,
    "fs_official_module_placement": module_placement_gate,
    "fs_content_depth_market_visual": content_depth_market_visual_gate,
    "fs_visual_evidence_layout": visual_evidence_gate,
    "fs_word_layout_typography": word_layout_gate,
    "fs_project_shape": project_shape_gate,
    "fs_numerical_sanity": numerical_sanity_gate,
    "fs_scope_model_symmetry": scope_symmetry_gate,
    "fs_demand_output_revenue_identity": demand_output_revenue_gate,
    "fs_funding_status_capacity": funding_status_gate,
    "fs_stakeholder_return": stakeholder_return_gate,
    "fs_engineering_provenance": engineering_provenance_gate,
    "fs_language_role": language_role_gate,
    "fs_positive_argumentation": positive_argumentation_gate,
    "wps_native": wps_native_gate,
    "fs_approved_corpus": approved_corpus_gate,
}


def assess(payload: dict[str, Any]) -> dict[str, Any]:
    gate = GATES.get(str(payload.get("fixture_kind")))
    if gate is None:
        return result("FAIL", "UNKNOWN_FEASIBILITY_FIXTURE_KIND")
    return gate(payload)


def _make_content_depth_selftest_payload() -> dict[str, Any]:
    """Build physical DOCX, count artifact and chart assets for release self-tests."""
    root = Path(tempfile.mkdtemp(prefix="beiming-content-gate-base-"))
    docx = root / "candidate.docx"
    dimensions = [
        "industry_scale",
        "trend",
        "target_region",
        "project_entry_or_scale_basis",
    ]
    assets = []
    chart_payloads: dict[int, bytes] = {}
    for index in range(1, len(dimensions) + 1):
        data = (
            f"<svg xmlns='http://www.w3.org/2000/svg'><text>C{index}</text></svg>"
        ).encode("utf-8")
        chart_payloads[index] = data
        chart_path = root / f"chart-{index}.svg"
        chart_path.write_bytes(data)
        assets.append(
            {
                "id": index,
                "path": str(chart_path.resolve()),
                "sha256": hashlib.sha256(data).hexdigest(),
                "docx_media_path": f"word/media/chart-{index}.svg",
                "relationship_id": f"rId{index}",
                "caption_or_anchor": f"chart {index} anchor",
            }
        )
    drawings = "".join(
        f"<w:p><w:r><w:drawing><a:blip r:embed='rId{index}'/></w:drawing></w:r>"
        f"<w:r><w:t>chart {index} anchor</w:t></w:r></w:p>"
        for index in chart_payloads
    )
    document_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
 xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>
<w:p><w:r><w:t>封面</w:t></w:r></w:p>
<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>第一章 项目概况</w:t></w:r></w:p>
<w:p><w:r><w:t>{'甲' * 100}</w:t></w:r></w:p>
{drawings}
<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>第十三章 附件</w:t></w:r></w:p>
<w:p><w:r><w:t>{'乙' * 20}</w:t></w:r></w:p><w:sectPr/>
</w:body></w:document>"""
    relationships_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">""" + "".join(
        f"<Relationship Id='rId{index}' Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/image' Target='media/chart-{index}.svg'/>"
        for index in chart_payloads
    ) + "</Relationships>"
    with zipfile.ZipFile(docx, "w") as archive:
        archive.writestr("word/document.xml", document_xml)
        archive.writestr("word/_rels/document.xml.rels", relationships_xml)
        for index, data in chart_payloads.items():
            archive.writestr(f"word/media/chart-{index}.svg", data)
    measure_script = Path(__file__).with_name("measure_docx_delivery.py")
    spec = importlib.util.spec_from_file_location(
        f"beiming_measure_base_{root.name}", measure_script
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("unable to load DOCX measurement helper")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    measurement = {
        "schema_version": "1.0",
        "measurement_tool_path": str(measure_script.resolve()),
        "measurement_tool_sha256": hashlib.sha256(measure_script.read_bytes()).hexdigest(),
        "docx": str(docx.resolve()),
        "docx_sha256": hashlib.sha256(docx.read_bytes()).hexdigest(),
    }
    measurement.update(module.measure_effective_body(docx, "^第一章", "^第十三章"))
    measurement_path = root / "body-measurement.json"
    measurement_path.write_text(
        json.dumps(measurement, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    claims = []
    charts = []
    links = []
    for index, dimension in enumerate(dimensions, 1):
        claim_id = f"M{index}"
        chart_id = f"C{index}"
        claims.append(
            {
                "id": claim_id,
                "dimension": dimension,
                "source": "统计资料",
                "year": "2025",
                "geography": "目标范围",
                "unit": "项",
                "chart_id": chart_id,
                "decision_relevant": True,
            }
        )
        charts.append(
            {
                "id": chart_id,
                "asset_id": index,
                "source": "统计资料",
                "year": "2025",
                "geography": "目标范围",
                "unit": "项",
                "data_tie_out": True,
                "supports_claim_ids": [claim_id],
            }
        )
        links.append(
            {
                "market_claim_id": claim_id,
                "project_parameter": f"参数{index}",
                "construction_or_operation_decision": f"决策{index}",
                "finance_or_output_parameter": f"财务或产出{index}",
                "calculation_or_rationale": f"数量关系{index}",
            }
        )
    visual_manifest = root / "visual-manifest.json"
    visual_manifest.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "docx_path": str(docx.resolve()),
                "docx_sha256": hashlib.sha256(docx.read_bytes()).hexdigest(),
                "assets": assets,
                "visible_text_sources": [],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "fs_contract_version": FS_CONTRACT_VERSION,
        "body_scope": "main_body_excluding_appendices",
        "body_measurement_metric": "cjk_characters",
        "body_effective_char_count": 100,
        "frozen_body_min_chars": 50,
        "body_threshold_basis": "chapter_budget",
        "body_measurement_path": str(measurement_path.resolve()),
        "body_measurement_sha256": hashlib.sha256(measurement_path.read_bytes()).hexdigest(),
        "docx_path": str(docx.resolve()),
        "docx_sha256": hashlib.sha256(docx.read_bytes()).hexdigest(),
        "effective_count_excludes_nonbody": True,
        "chapter_budget_complete": True,
        "underdeveloped_required_chapter_count": 0,
        "padding_or_repetition_count": 0,
        "industry_market_scale_researched": True,
        "industry_market_object_matches_project": True,
        "market_required_dimensions": dimensions,
        "market_covered_dimensions": dimensions,
        "core_quantitative_claims": claims,
        "market_charts": charts,
        "market_visual_manifest_path": str(visual_manifest.resolve()),
        "market_visual_manifest_sha256": hashlib.sha256(visual_manifest.read_bytes()).hexdigest(),
        "market_to_project_links": links,
        "industry_scale_used_as_project_revenue": False,
    }


def _make_site_factor_selftest_payload() -> dict[str, Any]:
    root = Path(tempfile.mkdtemp(prefix="beiming-site-factor-base-"))
    docx = root / "candidate.docx"
    anchors = {
        "project_location_and_regional_position": ("项目位于目标行政区核心节点。", "区位支撑项目服务半径。"),
        "regional_comprehensive_transport": ("区域具备公路铁路和航道综合交通条件。", "项目依托区域通道组织运输。"),
        "site_access_and_internal_logistics": ("场址通过城市道路接入外部路网。", "总平面采用客货分流。"),
        "climate_and_meteorology": ("项目所在地气候温暖湿润且汛期降雨集中。", "工程配置排水抗风防雷和通风措施。"),
        "landform_and_topography": ("项目通过测绘核定地形高程。", "竖向设计衔接道路标高。"),
        "hydrology_flood_and_drainage": ("项目结合水文和防洪排涝要求确定标高。", "场地采用雨污分流。"),
        "geology_seismic_and_ground_conditions": ("项目依据勘察成果核定地质地震参数。", "基础方案按勘察成果设计。"),
        "public_utilities_and_support": ("周边具备水电消防和通信接入条件。", "项目按负荷配置分项计量。"),
        "construction_living_public_services": ("场址可依托施工生活和公共服务条件。", "建设期配置现场保障。"),
        "land_resource_environment_elements": ("项目统筹土地资源能源和环境容量。", "建设规模与要素方案同步校核。"),
    }
    paragraphs = ["第四章 项目选址与要素保障"]
    for factor_id in SITE_FACTOR_REQUIRED_BY_PROFILE["dedicated_physical_site"]:
        paragraphs.extend(anchors[factor_id])
    document_body = "".join(
        f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>" for text in paragraphs
    )
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{document_body}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '</Types>'
    )
    with zipfile.ZipFile(docx, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("word/document.xml", document_xml)
    docx_sha = hashlib.sha256(docx.read_bytes()).hexdigest()
    factors = []
    for factor_id in SITE_FACTOR_REQUIRED_BY_PROFILE["dedicated_physical_site"]:
        body_anchor, response_anchor = anchors[factor_id]
        factors.append(
            {
                "factor_id": factor_id,
                "applicability": "applicable",
                "sources": [
                    {
                        "publisher": "项目所在地人民政府",
                        "title": f"{factor_id}官方资料",
                        "date_or_year": "2026",
                        "url_or_path": f"https://example.gov/{factor_id}",
                        "source_type": "official_public",
                    }
                ],
                "body_anchor_text": body_anchor,
                "project_response_anchor_text": response_anchor,
                "section_heading": "第四章 项目选址与要素保障",
            }
        )
    manifest_path = root / "site-factor-manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": SITE_FACTOR_MANIFEST_SCHEMA,
                "candidate_docx_sha256": docx_sha,
                "site_factor_profile": "dedicated_physical_site",
                "factors": factors,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "candidate_docx_path": str(docx.resolve()),
        "candidate_docx_sha256": docx_sha,
        "site_factor_manifest_path": str(manifest_path.resolve()),
        "site_factor_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "site_factor_profile": "dedicated_physical_site",
    }


def _append_site_factor_paragraphs_for_selftest(docx: Path, manifest: dict[str, Any]) -> None:
    paragraphs = ["第四章 项目选址与要素保障"]
    for item in manifest.get("factors", []):
        paragraphs.extend(
            [
                str(item.get("body_anchor_text") or ""),
                str(item.get("project_response_anchor_text") or ""),
            ]
        )
    paragraph_xml = "".join(
        "<w:p><w:r><w:t>"
        + text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        + "</w:t></w:r></w:p>"
        for text in paragraphs
        if text
    ).encode("utf-8")
    with zipfile.ZipFile(docx) as source:
        entries = {name: source.read(name) for name in source.namelist()}
    document = entries.get("word/document.xml", b"")
    marker_index = document.rfind(b"<w:sectPr")
    if marker_index < 0:
        raise RuntimeError("self-test DOCX lacks final sectPr")
    entries["word/document.xml"] = document[:marker_index] + paragraph_xml + document[marker_index:]
    replacement = docx.with_name(docx.stem + "-site-bound.docx")
    with zipfile.ZipFile(replacement, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    replacement.replace(docx)


def base_payload(kind: str) -> dict[str, Any]:
    common = {"fixture_kind": kind, "document_type": "feasibility_study", "decision_mode": "government_approval"}
    if kind == "fs_content_depth_market_visual":
        payload = _make_content_depth_selftest_payload()
        payload.update(common)
        return payload
    if kind == "fs_site_selection_factor_coverage":
        payload = _make_site_factor_selftest_payload()
        payload.update(common)
        return payload
    bases: dict[str, dict[str, Any]] = {
        "fs_financial_template": {
            "template_id": TEMPLATE_ID, "source_template_sha256": TEMPLATE_SHA,
            "runtime_asset_sha256": RUNTIME_ASSET_SHA,
            "runtime_content_fingerprint_sha256": RUNTIME_CONTENT_FINGERPRINT_SHA,
            "financial_model_mode": "commercial_revenue", "core_sheets": CORE_SHEETS,
            "sample_value_leaks": 0, "instruction_leaks": 0, "formula_topology_preserved": True,
            "formula_static_overwrite_count": 0, "linkage_check_pass": True, "formula_error_count": 0,
            "external_link_count": 0, "native_recalculation_engine": "WPS", "native_recalculation_pass": True,
            "body_appendix_workbook_same_model": True,
        },
        "fs_demand_build_solution": {
            "demand_status": "applicable", "construction_content_status": "applicable", "construction_solution_status": "applicable",
            "demand_build_chains": [{
                "demand_evidence": "2025区域需求", "output_target": "服务能力", "construction_item": "团队与系统",
                "scope_or_quantity": "1套", "solution": "建设并验收", "resource_and_interface": "人员、渠道、数据",
                "acceptance": "试运行通过", "investment_line": "系统与运营投入", "operation_and_benefit": "形成服务收入",
            }],
        },
        "fs_public_utility": {
            "construction_asset_mode": "new_build_factory_or_building", "utility_scope": "full_new_build",
            "construction_asset_components": ["new_build_factory_or_building"],
            "utility_capacity_change": "new", "utility_capacity_change_material": True,
            "utility_systems": [{"system": "供配电", "demand_or_load_basis": "1000kW", "scheme": "双回路", "investment_line": "公用工程", "operation_owner": "项目公司"}],
            "incremental_scope_only": True, "invented_new_utilities": False,
        },
        "fs_narrative_table": {
            "content_blocks": [
                {"relationship": "causal_reasoning", "carrier": "narrative"},
                {"relationship": "comparison", "carrier": "table"},
                {"relationship": "causal_reasoning", "carrier": "narrative"},
            ]
        },
        "fs_financial_projection": {
            "financial_body": {key: True for key in ("scope", "assumptions", "key_results", "decision_tables", "sensitivity", "conclusion", "appendix_references")},
            "full_schedules_in_body": False, "full_schedules_after_conclusion": True,
            "stale_cross_reference_count": 0, "body_appendix_workbook_same_model": True,
        },
        "fs_official_base_coverage": {
            "government_project": True,
            "official_required_functions": sorted(GOVERNMENT_OFFICIAL_REQUIRED_FUNCTIONS),
            "official_covered_functions": sorted(GOVERNMENT_OFFICIAL_REQUIRED_FUNCTIONS),
            "project_supplement_replaced_base": False, "cross_chapter_duplicate_count": 0,
        },
        "fs_conditional_applicability": {
            "conditional_items": [{"name": "永久基本农田", "applicability": "N/A", "basis": "存量建设用地", "frontstage_action": "omit"}],
            "irrelevant_condition_dump": False,
        },
        "fs_implementation_plan_separation": {
            "construction_management_exists": True, "independent_implementation_chapter": True,
            "implementation_stages": ["前期手续", "设计", "资金", "采购", "施工或部署", "试运行", "验收", "运行准备"],
            "construction_schedule_id": "MASTER-1", "implementation_schedule_id": "MASTER-1",
        },
        "fs_entity_construction_chapter": {
            "entity_construction_applicable": True,
            "construction_chapter_sections": ["技术方案", "设备方案", "工程方案", "智慧园区与信息系统建设", "施工组织与管理方式"],
            "digitalization_as_level_one": False, "product_replaces_core_sections": False, "product_full_duplicate_count": 0,
        },
        "fs_energy_analysis": {
            "physical_product_output": True, "land_or_factory_approval": True,
            "production_line_or_process_equipment": True, "dedicated_digital_infrastructure": False,
            "major_power_or_cooling_load": False, "energy_asset_profile": "physical_production_or_construction",
            "energy_presentation_mode": "standalone_chapter", "energy_discussed": True,
            "energy_items": [{"equipment_count": 2, "power_or_unit_use": 100, "load_factor": 0.5, "annual_hours_or_output": 1000, "reported_physical_quantity": 100000, "tce_factor": 0.0001229, "conversion_standard": "现行折标标准"}],
            "reported_tce": 12.29, "finance_carbon_tie_out": True, "impact_chapter_duplicates_full_analysis": False,
        },
        "fs_official_module_placement": {
            "module_locations": {"risk_emergency_plan": "风险", "绩效": "运营", "培训": "实施", "社区合作": "社会影响"},
            "project_emergency_service_function_applicable": False,
            "project_emergency_service_function_locations": [],
            "module_duplicate_count": 0, "forced_template_exception": {},
        },
        "fs_visual_evidence_layout": {
            "market_data_chart": True, "market_chart_data_tie_out": True, "text_above_figure_below": True,
            "information_architecture_required": False, "information_architecture_present": False,
            "renovation_visuals_required": False, "renovation_plan_and_rendering_present": False,
            "client_image_unaccounted_count": 0, "invalid_decorative_image_count": 0,
        },
        "fs_word_layout_typography": {
            "format_profile_id": FS_FORMAT_PROFILE_ID,
            "non_cover_font_family": "仿宋", "body_font_size_pt": 14, "body_alignment": "both",
            "body_line_spacing_multiple": 1.5, "heading_1_font_size_pt": 16,
            "heading_2_font_size_pt": 15, "heading_3_font_size_pt": 14,
            "heading_1_alignment": "left", "heading_2_alignment": "left",
            "heading_1_page_break_before": True, "toc_outline_range": "1-2",
            "body_first_line_indent_chars": 2, "table_paragraph_alignment": "left",
            "regular_body_table_font_size_pt": 12, "dense_body_table_allowed_sizes_pt": [12],
            "financial_appendix_wide_table_font_size_pt": 12,
            "financial_appendix_narrow_table_font_size_pt": 12,
            "figure_caption_alignment": "left",
            "portrait_page_geometry_profile": "A4_30_25_27_25_13_13",
            "landscape_financial_geometry_profile": "A4_25_25_15_15_8_8",
            "generated_figure_min_print_text_pt": 10.5, "table_paragraph_indent_count": 0,
            "non_left_table_paragraph_count": 0, "figure_paragraph_indent_count": 0,
            "figure_outside_binding_safe_zone_count": 0, "wide_table_portrait_overflow_count": 0,
            "chapter_blank_paragraph_push_count": 0, "heading_1_missing_page_break_count": 0,
            "toc_field_refresh_status": "PASS", "page_field_refresh_status": "PASS",
            "regular_body_table_wrong_size_count": 0, "dense_or_financial_table_wrong_size_count": 0,
            "table_header_not_repeated_count": 0, "table_splittable_row_count": 0,
            "distorted_image_count": 0, "figure_caption_not_same_page_count": 0,
            "unclean_editing_mark_count": 0,
        },
        "fs_project_shape": {
            "actual_document_type": "feasibility_study", "single_project_boundary": True,
            "construction_asset_mode": "new_build_factory_or_building", "physical_output_trigger": True,
        },
        "fs_numerical_sanity": {"calculations": [{"operands": [5724, 2013], "operator": "+", "reported": 7737}], "loan_double_counted_as_investment": False},
        "fs_scope_model_symmetry": {"modules": [{"id": "M1", "construction": True, "investment": True, "implementation": True, "operation": True, "output_or_revenue": True, "cost_or_cashflow": True}]},
        "fs_demand_output_revenue_identity": {"project_output_mode": "revenue_generating", "market_object": "种子", "output_object": "种子", "revenue_object": "种子", "revenue_role": "primary", "shared_capacity": 100, "capacity_allocations": [60, 40]},
        "fs_funding_status_capacity": {"funding_sources": [{"actual_status": "planned_application", "frontstage_status": "planned_application"}], "self_financing_required": 100, "self_financing_capacity_evidence": "现金与股东安排", "funding_timing_matches_spending": True},
        "fs_stakeholder_return": {"investing_entities": ["项目公司"], "cashflow_entities": ["项目公司"], "counterparty_benefit_used_as_investor_return": False},
        "fs_engineering_provenance": {"project_location": "海南A县", "facility_type": "工业厂房", "engineering_parameters": [{"location": "海南A县", "facility_type": "工业厂房", "source": "当前图纸", "responsible_professional": "设计院", "standard_current": True}], "foreign_place_terms": [], "copied_long_passage_count": 0},
        "fs_language_role": {"actual_document_type": "implementation_plan", "text": "本方案明确范围、进度、采购、验收和责任。"},
        "wps_native": {"docx_sha256": "d" * 64, "wps_pdf_sha256": "p" * 64, "page_manifest_sha256": "m" * 64, "reviewer": "independent", "wps_page_count": 2, "rendered_page_numbers": [1, 2], "pdf_mode": "text", "font_embedding_status": "PASS", "text_search_copy_status": "PASS", "table_non_left_count": 0, "table_indent_count": 0, "landscape_units": [], "low_density_pages": [], "page_boundary_split_count": 0, "minimum_figure_print_text_pt": 10.5, "sideways_attachment_count": 0, "current_feedback_revision": 1, "review_feedback_revision": 1, "reviewed_from_page_one": True},
        "fs_approved_corpus": {"source_corpus_read_only": True, "document_role_classified": True, "selected_profile_id": "industrial_manufacturing_and_park", "profile_support_level": "PROFILE-3+", "sample_fact_import_count": 0, "sample_numeric_import_count": 0, "sample_image_import_count": 0, "exact_long_passage_match_count": 0, "unresolved_near_copy_count": 0, "current_project_source_binding_complete": True, "independent_holdout_required": False, "independent_holdout_status": "NOT_APPLICABLE", "promoted_to_universal": False},
    }
    payload = copy.deepcopy(bases[kind])
    payload.update(common)
    return payload


def deep_update(target: dict[str, Any], updates: dict[str, Any]) -> None:
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            deep_update(target[key], value)
        else:
            target[key] = copy.deepcopy(value)


def case(identifier: int | str, name: str, kind: str, updates: dict[str, Any], status: str, reason: str) -> dict[str, Any]:
    payload = base_payload(kind)
    deep_update(payload, updates)
    fixture_id = f"T{identifier}" if isinstance(identifier, int) else identifier
    return {"id": fixture_id, "name": name, "input": payload, "expected_gate": {"status": status, "reason": reason}}


# Fixture construction is kept below the gate implementation so the same
# production functions are exercised by CLI self-tests and mode isolation.
def fixtures() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []

    # T171-T256 cover the original thirteen gates; CMV1-CMV18 and SSF1-SSF10 cover gates 14 and 15.
    items.extend([
        case(171, "specified template complete", "fs_financial_template", {}, "PASS", "FS_FINANCIAL_TEMPLATE_FIT_PASS"),
        case(172, "light asset uses ad-hoc table", "fs_financial_template", {"template_id": "ad_hoc"}, "FAIL", "FS_FINANCIAL_TEMPLATE_FIT_FAIL_TEMPLATE_IDENTITY"),
        case(173, "sample values or cell instructions leak", "fs_financial_template", {"sample_value_leaks": 1}, "FAIL", "TEMPLATE_SAMPLE_OR_INSTRUCTION_LEAKAGE"),
        case(174, "digital extension keeps core chain", "fs_financial_template", {}, "PASS", "FS_FINANCIAL_TEMPLATE_FIT_PASS"),
        case(175, "no native recalculation", "fs_financial_template", {"native_recalculation_pass": False}, "FAIL", "FS_FINANCIAL_TEMPLATE_FIT_FAIL_NATIVE_RECALC"),
        case(176, "light asset has real construction chain", "fs_demand_build_solution", {}, "PASS", "FS_DEMAND_BUILD_SOLUTION_FIT_PASS"),
        case(177, "digital project has modules interfaces and acceptance", "fs_demand_build_solution", {}, "PASS", "FS_DEMAND_BUILD_SOLUTION_FIT_PASS"),
        case(178, "light asset marks construction NA", "fs_demand_build_solution", {"construction_content_status": "N/A"}, "FAIL", "FS_DEMAND_BUILD_SOLUTION_FIT_FAIL_NA"),
        case(179, "abstract platform titles only", "fs_demand_build_solution", {"demand_build_chains": []}, "FAIL", "FS_DEMAND_BUILD_SOLUTION_FIT_FAIL_INCOMPLETE_CHAIN"),
        case(180, "new factory utility systems", "fs_public_utility", {}, "PASS", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_PASS"),
        case(181, "new building says rely on park", "fs_public_utility", {"utility_systems": []}, "FAIL", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_DETAIL"),
        case(182, "leased direct use omits utility chapter", "fs_public_utility", {"construction_asset_mode": "existing_facility_direct_use", "utility_scope": "existing_direct_use", "utility_systems": []}, "PASS", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_PASS"),
        case(183, "leased facility writes only expansion", "fs_public_utility", {"construction_asset_mode": "existing_facility_actual_upgrade", "utility_scope": "incremental_modification"}, "PASS", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_PASS"),
        case(184, "pure light asset has no traditional utility", "fs_public_utility", {"construction_asset_mode": "light_asset_operation", "utility_scope": "no_traditional_utility", "utility_systems": []}, "PASS", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_PASS"),
        case(185, "leased direct use invents new utilities", "fs_public_utility", {"construction_asset_mode": "existing_facility_direct_use", "utility_scope": "existing_direct_use", "invented_new_utilities": True}, "FAIL", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_INVENTED"),
        case(186, "risk matrix with narrative", "fs_narrative_table", {}, "PASS", "FS_NARRATIVE_TABLE_FIT_PASS"),
        case(187, "comparisons repeated in long prose", "fs_narrative_table", {"content_blocks": [{"relationship": "comparison", "carrier": "repeated_long_paragraphs"}]}, "FAIL", "FS_NARRATIVE_TABLE_FIT_FAIL_COMPARISON_NOT_TABLE"),
        case(188, "whole report becomes workbook", "fs_narrative_table", {"content_blocks": [{"relationship": "causal_reasoning", "carrier": "table_only"}]}, "FAIL", "FS_NARRATIVE_TABLE_FIT_FAIL_REASONING_TABLE_ONLY"),
        case(189, "narrative and table division", "fs_narrative_table", {}, "PASS", "FS_NARRATIVE_TABLE_FIT_PASS"),
        case(190, "body summary and schedules at end", "fs_financial_projection", {}, "PASS", "FS_FINANCIAL_REPORT_PROJECTION_FIT_PASS"),
        case(191, "all schedules in body", "fs_financial_projection", {"full_schedules_in_body": True, "full_schedules_after_conclusion": False}, "FAIL", "FS_FINANCIAL_REPORT_PROJECTION_FIT_FAIL_PLACEMENT"),
        case(192, "body appendix workbook differ", "fs_financial_projection", {"body_appendix_workbook_same_model": False}, "FAIL", "FS_FINANCIAL_REPORT_PROJECTION_FIT_FAIL_MULTI_MODEL"),
        case(193, "government third part complete", "fs_official_base_coverage", {}, "PASS", "FS_OFFICIAL_BASE_COVERAGE_FIT_PASS"),
        case(194, "caller cannot shrink government official base", "fs_official_base_coverage", {"official_required_functions": ["需求分析", "建设内容和规模", "项目产出方案"], "official_covered_functions": ["需求分析", "建设内容和规模", "项目产出方案"]}, "FAIL", "FS_OFFICIAL_BASE_COVERAGE_FIT_FAIL_MISSING"),
        case(195, "product modules replace construction scale", "fs_official_base_coverage", {"official_covered_functions": ["需求分析", "项目产出方案"]}, "FAIL", "FS_OFFICIAL_BASE_COVERAGE_FIT_FAIL_MISSING"),
        case(196, "product detail has unique owner", "fs_official_base_coverage", {}, "PASS", "FS_OFFICIAL_BASE_COVERAGE_FIT_PASS"),
        case(197, "product fully duplicated", "fs_official_base_coverage", {"cross_chapter_duplicate_count": 1}, "FAIL", "FS_OFFICIAL_BASE_COVERAGE_FIT_FAIL_REPLACE_OR_DUPLICATE"),
        case(198, "different headings preserve base functions", "fs_official_base_coverage", {}, "PASS", "FS_OFFICIAL_BASE_COVERAGE_FIT_PASS"),
        case(199, "core product omitted", "fs_official_base_coverage", {"project_supplement_replaced_base": True}, "FAIL", "FS_OFFICIAL_BASE_COVERAGE_FIT_FAIL_REPLACE_OR_DUPLICATE"),
        case(200, "nonapplicable land item omitted", "fs_conditional_applicability", {}, "PASS", "FS_CONDITIONAL_APPLICABILITY_FIT_PASS"),
        case(201, "farmland without compensation detail", "fs_conditional_applicability", {"conditional_items": [{"name": "永久基本农田", "applicability": "applicable", "basis": "占用"}]}, "FAIL", "FS_CONDITIONAL_APPLICABILITY_FIT_FAIL_APPLICABLE_DETAIL"),
        case(202, "sea use fully discussed", "fs_conditional_applicability", {"conditional_items": [{"name": "用海", "applicability": "applicable", "basis": "海域", "frontstage_action": "full_discussion", "responsible_party": "项目单位"}]}, "PASS", "FS_CONDITIONAL_APPLICABILITY_FIT_PASS"),
        case(203, "unclear land uses minimal qualified statement", "fs_conditional_applicability", {"conditional_items": [{"name": "土地", "applicability": "to_be_confirmed", "basis": "待主管部门核定", "frontstage_claim": "依法办理"}]}, "PASS", "FS_CONDITIONAL_APPLICABILITY_FIT_PASS"),
        case(204, "unclear land claimed nonapplicable", "fs_conditional_applicability", {"conditional_items": [{"name": "土地", "applicability": "to_be_confirmed", "basis": "未知", "frontstage_claim": "不涉及"}]}, "FAIL", "FS_CONDITIONAL_APPLICABILITY_FIT_FAIL_FALSE_NA"),
        case(205, "irrelevant condition dump", "fs_conditional_applicability", {"irrelevant_condition_dump": True}, "FAIL", "FS_CONDITIONAL_APPLICABILITY_FIT_FAIL_DUMP"),
        case(206, "construction and implementation separated", "fs_implementation_plan_separation", {}, "PASS", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT_PASS"),
        case(207, "implementation merged into construction", "fs_implementation_plan_separation", {"independent_implementation_chapter": False}, "FAIL", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT_FAIL_MERGED"),
        case(208, "two schedules conflict", "fs_implementation_plan_separation", {"implementation_schedule_id": "MASTER-2"}, "FAIL", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT_FAIL_TWO_SCHEDULES"),
        case(209, "light asset has full lifecycle plan", "fs_implementation_plan_separation", {}, "PASS", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT_PASS"),
        case(210, "digital project deletes plan", "fs_implementation_plan_separation", {"independent_implementation_chapter": False}, "FAIL", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT_FAIL_MERGED"),
        case(211, "entity construction five sections", "fs_entity_construction_chapter", {}, "PASS", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT_PASS"),
        case(212, "core product prepended", "fs_entity_construction_chapter", {"construction_chapter_sections": ["产品方案", "技术方案", "设备方案", "工程方案", "智慧园区与信息系统建设", "施工组织与管理方式"]}, "PASS", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT_PASS"),
        case(213, "digitalization as level one", "fs_entity_construction_chapter", {"digitalization_as_level_one": True}, "FAIL", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT_FAIL_PLACEMENT"),
        case(214, "product duplicated in two chapters", "fs_entity_construction_chapter", {"product_full_duplicate_count": 1}, "FAIL", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT_FAIL_DUPLICATE"),
        case(215, "construction misses core sections", "fs_entity_construction_chapter", {"construction_chapter_sections": ["产品方案", "智慧园区与信息系统建设"]}, "FAIL", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT_FAIL_MISSING"),
        case(216, "physical energy calculation complete", "fs_energy_analysis", {}, "PASS", "FS_ENERGY_ANALYSIS_FIT_PASS"),
        case(217, "not operating used to omit energy", "fs_energy_analysis", {"energy_discussed": False}, "FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_MISSING"),
        case(218, "factory standalone energy chapter", "fs_energy_analysis", {}, "PASS", "FS_ENERGY_ANALYSIS_FIT_PASS"),
        case(219, "energy duplicated in impact chapter", "fs_energy_analysis", {"impact_chapter_duplicates_full_analysis": True}, "FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_DUPLICATE"),
        case(220, "pure software embeds energy effect", "fs_energy_analysis", {"physical_product_output": False, "land_or_factory_approval": False, "production_line_or_process_equipment": False, "energy_asset_profile": "pure_information_technology", "energy_presentation_mode": "embedded_resource_energy_effect", "energy_items": [], "reported_tce": 0}, "PASS", "FS_ENERGY_ANALYSIS_FIT_PASS"),
        case(221, "energy does not tie finance carbon", "fs_energy_analysis", {"finance_carbon_tie_out": False}, "FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_FINANCE_CARBON_TIE_OUT"),
        case(222, "official modules placed correctly", "fs_official_module_placement", {}, "PASS", "FS_OFFICIAL_MODULE_PLACEMENT_FIT_PASS"),
        case(223, "modules split without requirement", "fs_official_module_placement", {"module_locations": {"risk_emergency_plan": "独立章", "绩效": "独立章", "培训": "独立章", "社区合作": "独立章"}}, "FAIL", "FS_OFFICIAL_MODULE_PLACEMENT_FIT_FAIL_LOCATION"),
        case(224, "training and community placed by function", "fs_official_module_placement", {}, "PASS", "FS_OFFICIAL_MODULE_PLACEMENT_FIT_PASS"),
        case(225, "forced template exception recorded", "fs_official_module_placement", {"module_locations": {"risk_emergency_plan": "独立章", "绩效": "运营", "培训": "实施", "社区合作": "社会影响"}, "forced_template_exception": {"risk_emergency_plan": "受理目录"}}, "PASS", "FS_OFFICIAL_MODULE_PLACEMENT_FIT_PASS"),
        case(226, "market chart tied to text", "fs_visual_evidence_layout", {}, "PASS", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_PASS"),
        case(227, "market has no data chart", "fs_visual_evidence_layout", {"market_data_chart": False}, "FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_MARKET_CHART"),
        case(228, "market chart data mismatch", "fs_visual_evidence_layout", {"market_chart_data_tie_out": False}, "FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_MARKET_CHART"),
        case(229, "AI architecture present", "fs_visual_evidence_layout", {"information_architecture_required": True, "information_architecture_present": True}, "PASS", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_PASS"),
        case(230, "AI generic architecture missing", "fs_visual_evidence_layout", {"information_architecture_required": True, "information_architecture_present": False}, "FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_ARCHITECTURE"),
        case(231, "renovation plan and rendering present", "fs_visual_evidence_layout", {"renovation_visuals_required": True, "renovation_plan_and_rendering_present": True}, "PASS", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_PASS"),
        case(232, "renovation visuals missing", "fs_visual_evidence_layout", {"renovation_visuals_required": True, "renovation_plan_and_rendering_present": False}, "FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_RENOVATION"),
        case(233, "client images inventoried", "fs_visual_evidence_layout", {}, "PASS", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_PASS"),
        case(234, "client images omitted", "fs_visual_evidence_layout", {"client_image_unaccounted_count": 2}, "FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_IMAGE_INVENTORY"),
        case(235, "figure before explanation", "fs_visual_evidence_layout", {"text_above_figure_below": False}, "FAIL", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_FAIL_ORDER"),
        case(236, "pure software gets industrial energy chapter", "fs_energy_analysis", {"physical_product_output": False, "land_or_factory_approval": False, "production_line_or_process_equipment": False, "energy_asset_profile": "pure_information_technology", "energy_presentation_mode": "standalone_chapter"}, "FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_PRESENTATION"),
        case(237, "AI compute center standalone energy", "fs_energy_analysis", {"physical_product_output": False, "land_or_factory_approval": False, "production_line_or_process_equipment": False, "dedicated_digital_infrastructure": True, "major_power_or_cooling_load": True, "energy_asset_profile": "hybrid_or_high_load_digital"}, "PASS", "FS_ENERGY_ANALYSIS_FIT_PASS"),
        case(238, "compute center claimed pure software", "fs_energy_analysis", {"dedicated_digital_infrastructure": True, "major_power_or_cooling_load": True, "energy_asset_profile": "hybrid_or_high_load_digital", "energy_presentation_mode": "embedded_resource_energy_effect"}, "FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_PRESENTATION"),
        case(239, "smart factory omits physical energy", "fs_energy_analysis", {"energy_discussed": False}, "FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_MISSING"),
        case(240, "feasibility typography complete", "fs_word_layout_typography", {}, "PASS", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_PASS"),
        case(241, "noncover font or size wrong", "fs_word_layout_typography", {"non_cover_font_family": "宋体"}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_STYLE"),
        case(242, "heading centered or fake indent", "fs_word_layout_typography", {"heading_1_alignment": "center"}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_STYLE"),
        case(243, "table all left and no indent", "fs_word_layout_typography", {}, "PASS", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_PASS"),
        case(244, "table centered or indented", "fs_word_layout_typography", {"non_left_table_paragraph_count": 1}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_TABLE"),
        case(245, "figure inside binding safe zone", "fs_word_layout_typography", {}, "PASS", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_PASS"),
        case(246, "figure indented or outside", "fs_word_layout_typography", {"figure_outside_binding_safe_zone_count": 1}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_FIGURE"),
        case(247, "wide table readable in landscape", "fs_word_layout_typography", {}, "PASS", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_PASS"),
        case(248, "wide table overflows portrait", "fs_word_layout_typography", {"wide_table_portrait_overflow_count": 1}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_WIDE_TABLE"),
        case(249, "figure print text 10.5pt", "fs_word_layout_typography", {}, "PASS", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_PASS"),
        case(250, "figure print text too small", "fs_word_layout_typography", {"generated_figure_min_print_text_pt": 10.0}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_STYLE"),
        case(251, "formula lineage fully preserved", "fs_financial_template", {}, "PASS", "FS_FINANCIAL_TEMPLATE_FIT_PASS"),
        case(252, "formula cells overwritten", "fs_financial_template", {"formula_static_overwrite_count": 3}, "FAIL", "TEMPLATE_FORMULA_LINEAGE_LOSS"),
        case(253, "sample hardcodes remain", "fs_financial_template", {"sample_value_leaks": 2}, "FAIL", "TEMPLATE_SAMPLE_OR_INSTRUCTION_LEAKAGE"),
        case(254, "extension formulas linked", "fs_financial_template", {}, "PASS", "FS_FINANCIAL_TEMPLATE_FIT_PASS"),
        case(255, "input does not propagate", "fs_financial_template", {"linkage_check_pass": False}, "FAIL", "FORMULA_LINKAGE_BREAK"),
        case(256, "sample results copied", "fs_financial_template", {"sample_value_leaks": 5}, "FAIL", "TEMPLATE_SAMPLE_OR_INSTRUCTION_LEAKAGE"),
    ])

    # T257-T320: CAND-T001-T064 from the full corpus and WPS review.
    items.extend([
        case(257, "strategic portfolio correctly routed", "fs_project_shape", {"document_type": "strategic_plan", "actual_document_type": "strategic_plan", "single_project_boundary": False}, "PASS", "FS_PROJECT_SHAPE_ROUTING_FIT_PASS"),
        case(258, "strategic portfolio renamed feasibility", "fs_project_shape", {"actual_document_type": "strategic_plan", "single_project_boundary": False}, "FAIL", "FS_PROJECT_SHAPE_ROUTING_FIT_FAIL_DOCUMENT_ROLE"),
        case(259, "implementation plan correctly routed", "fs_project_shape", {"document_type": "implementation_plan", "actual_document_type": "implementation_plan"}, "PASS", "FS_PROJECT_SHAPE_ROUTING_FIT_PASS"),
        case(260, "implementation plan renamed feasibility", "fs_project_shape", {"actual_document_type": "implementation_plan"}, "FAIL", "FS_PROJECT_SHAPE_ROUTING_FIT_FAIL_DOCUMENT_ROLE"),
        case(261, "student meals central kitchen physical", "fs_project_shape", {"construction_asset_mode": "new_build_factory_or_building", "physical_output_trigger": True}, "PASS", "FS_PROJECT_SHAPE_ROUTING_FIT_PASS"),
        case(262, "central kitchen misrouted light asset", "fs_project_shape", {"construction_asset_mode": "light_asset_operation", "physical_output_trigger": True}, "FAIL", "FS_PROJECT_SHAPE_ROUTING_FIT_FAIL_ASSET_MODE"),
        case(263, "5724 plus 2013 miscalculated", "fs_numerical_sanity", {"calculations": [{"operands": [5724, 2013], "operator": "+", "reported": 8164}]}, "FAIL", "FS_NUMERICAL_SANITY_FIT_FAIL_ARITHMETIC"),
        case(264, "5724 plus 2013 correct", "fs_numerical_sanity", {}, "PASS", "FS_NUMERICAL_SANITY_FIT_PASS"),
        case(265, "pre tax NPV lower unexplained", "fs_numerical_sanity", {"same_cashflow_tax_pre_npv": 10, "same_cashflow_tax_after_npv": 20}, "FAIL", "FS_NUMERICAL_SANITY_FIT_FAIL_TAX_VIEW"),
        case(266, "different tax views explained", "fs_numerical_sanity", {"same_cashflow_tax_pre_npv": 10, "same_cashflow_tax_after_npv": 20, "tax_view_explanation": "不同现金流视角"}, "PASS", "FS_NUMERICAL_SANITY_FIT_PASS"),
        case(267, "loan double counted as investment", "fs_numerical_sanity", {"loan_double_counted_as_investment": True}, "FAIL", "FS_NUMERICAL_SANITY_FIT_FAIL_LOAN_DOUBLE_COUNT"),
        case(268, "loan only funding source", "fs_numerical_sanity", {}, "PASS", "FS_NUMERICAL_SANITY_FIT_PASS"),
        case(269, "conditional module asymmetric", "fs_scope_model_symmetry", {"modules": [{"id": "fish", "construction": True, "investment": True, "implementation": True, "operation": True, "output_or_revenue": False, "cost_or_cashflow": False}]}, "FAIL", "FS_SCOPE_MODEL_SYMMETRY_FIT_FAIL"),
        case(270, "conditional module separate scenario", "fs_scope_model_symmetry", {"modules": [{"id": "fish", "construction": True, "investment": False, "implementation": False, "operation": False, "output_or_revenue": False, "cost_or_cashflow": False, "separate_scenario_complete": True}]}, "PASS", "FS_SCOPE_MODEL_SYMMETRY_FIT_PASS"),
        case(271, "phase two revenue without investment", "fs_scope_model_symmetry", {"modules": [{"id": "phase2", "construction": False, "investment": False, "implementation": False, "operation": True, "output_or_revenue": True, "cost_or_cashflow": True}]}, "FAIL", "FS_SCOPE_MODEL_SYMMETRY_FIT_FAIL"),
        case(272, "phase two excluded from current model", "fs_scope_model_symmetry", {"modules": [{"id": "phase2", "construction": False, "investment": False, "implementation": False, "operation": False, "output_or_revenue": False, "cost_or_cashflow": False}]}, "PASS", "FS_SCOPE_MODEL_SYMMETRY_FIT_PASS"),
        case(273, "commodity market used for seed revenue", "fs_demand_output_revenue_identity", {"market_object": "商品瓜", "output_object": "种子", "revenue_object": "种子"}, "FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_OBJECT"),
        case(274, "seed chain consistent", "fs_demand_output_revenue_identity", {}, "PASS", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_PASS"),
        case(275, "same produce double counted", "fs_demand_output_revenue_identity", {"capacity_allocations": [100, 100]}, "FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_DUPLICATION"),
        case(276, "capacity allocated once", "fs_demand_output_revenue_identity", {}, "PASS", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_PASS"),
        case(277, "planned subsidy claimed received", "fs_funding_status_capacity", {"funding_sources": [{"actual_status": "planned_application", "frontstage_status": "received"}]}, "FAIL", "FS_FUNDING_STATUS_CAPACITY_FIT_FAIL_STATUS"),
        case(278, "planned subsidy accurate", "fs_funding_status_capacity", {}, "PASS", "FS_FUNDING_STATUS_CAPACITY_FIT_PASS"),
        case(279, "self financing capacity absent", "fs_funding_status_capacity", {"self_financing_capacity_evidence": ""}, "FAIL", "FS_FUNDING_STATUS_CAPACITY_FIT_FAIL_CAPACITY"),
        case(280, "self financing supported", "fs_funding_status_capacity", {}, "PASS", "FS_FUNDING_STATUS_CAPACITY_FIT_PASS"),
        case(281, "loan ratio conflict represented as arithmetic anchor", "fs_numerical_sanity", {"calculations": [{"operands": [75], "operator": "+", "reported": 65}]}, "FAIL", "FS_NUMERICAL_SANITY_FIT_FAIL_ARITHMETIC"),
        case(282, "counterparty benefit replaces investor", "fs_stakeholder_return", {"cashflow_entities": [], "counterparty_benefit_used_as_investor_return": True}, "FAIL", "FS_STAKEHOLDER_RETURN_FIT_FAIL_INVESTOR_VIEW"),
        case(283, "stakeholders separately modeled", "fs_stakeholder_return", {}, "PASS", "FS_STAKEHOLDER_RETURN_FIT_PASS"),
        case(284, "foreign engineering terms", "fs_engineering_provenance", {"foreign_place_terms": ["另一县", "居民疏散"]}, "FAIL", "FS_ENGINEERING_PROVENANCE_FIT_FAIL_CORPUS_POLLUTION"),
        case(285, "current engineering source", "fs_engineering_provenance", {}, "PASS", "FS_ENGINEERING_PROVENANCE_FIT_PASS"),
        case(286, "organic claim unsupported", "fs_engineering_provenance", {"engineering_parameters": [{"location": "海南A县", "facility_type": "工业厂房", "source": "", "responsible_professional": "", "standard_current": True}]}, "FAIL", "FS_ENGINEERING_PROVENANCE_FIT_FAIL_SOURCE"),
        case(287, "organic conventional boundaries sourced", "fs_engineering_provenance", {}, "PASS", "FS_ENGINEERING_PROVENANCE_FIT_PASS"),
        case(288, "energy multiplication mismatch", "fs_energy_analysis", {"energy_items": [{"equipment_count": 2, "power_or_unit_use": 100, "load_factor": 0.5, "annual_hours_or_output": 1000, "reported_physical_quantity": 90000, "tce_factor": 0.0001229, "conversion_standard": "现行折标标准"}]}, "FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_PHYSICAL_TIE_OUT"),
        case(289, "energy finance carbon same boundary", "fs_energy_analysis", {}, "PASS", "FS_ENERGY_ANALYSIS_FIT_PASS"),
        case(290, "folk coal electricity conversion", "fs_energy_analysis", {"energy_items": [{"equipment_count": 2, "power_or_unit_use": 100, "load_factor": 0.5, "annual_hours_or_output": 1000, "reported_physical_quantity": 100000, "tce_factor": 0.0001229, "conversion_standard": "1吨煤发2500度"}]}, "FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_CONVERSION_SOURCE"),
        case(291, "client evidence indexed", "fs_visual_evidence_layout", {}, "PASS", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_PASS"),
        case(292, "sideways attachment", "wps_native", {"sideways_attachment_count": 1}, "FAIL", "WPS_ATTACHMENT_ORIENTATION_FIT_FAIL"),
        case(293, "market text and chart tied", "fs_visual_evidence_layout", {}, "PASS", "FS_VISUAL_EVIDENCE_LAYOUT_FIT_PASS"),
        case(294, "orphan heading before landscape", "wps_native", {"landscape_units": [{"elements": ["table_title", "table"], "post_table_blank_ratio": 0.1}]}, "FAIL", "WPS_LANDSCAPE_MIN_UNIT_FIT_FAIL"),
        case(295, "complete landscape unit", "wps_native", {"landscape_units": [{"elements": ["heading", "lead", "table_title", "table", "source_or_unit", "direct_conclusion"], "post_table_blank_ratio": 0.1}]}, "PASS", "WPS_NATIVE_FIT_PASS"),
        case(296, "unclean editing marks", "fs_word_layout_typography", {"unclean_editing_mark_count": 1}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_UNCLEAN"),
        case(297, "clean current SHA", "fs_word_layout_typography", {}, "PASS", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_PASS"),
        case(298, "LO only no WPS", "wps_native", {"wps_page_count": 0, "rendered_page_numbers": []}, "FAIL", "WPS_NATIVE_IDENTITY_FIT_FAIL_PAGE_MANIFEST"),
        case(299, "word layout and WPS current", "wps_native", {}, "PASS", "WPS_NATIVE_FIT_PASS"),
        case(300, "implementation gratitude guarantee ending", "fs_language_role", {"actual_document_type": "implementation_plan", "text": "感谢领导，数据绝对真实，保证成功，恳请批示。"}, "FAIL", "CLIENT_CLEAN_LANGUAGE_SYSTEM_FIT_FAIL"),
        case(301, "implementation execution ending", "fs_language_role", {}, "PASS", "IMPLEMENTATION_LANGUAGE_ROLE_PASS"),
        case(302, "strategic terminology in strategic plan", "fs_language_role", {"actual_document_type": "strategic_plan", "text": "集团建立产业协同框架与战略项目库。"}, "PASS", "STRATEGIC_LANGUAGE_ROLE_PASS"),
        case(303, "concept packaging replaces feasibility", "fs_language_role", {"actual_document_type": "feasibility_study", "text": "项目以价值耦合器、生态闭环和引擎矩阵替代建设、投资与财务论证。"}, "FAIL", "LANGUAGE_SYSTEM_FIT_FAIL_CONCEPT_PACKAGING"),
        case(304, "risk summary matrix conclusion", "fs_narrative_table", {}, "PASS", "FS_NARRATIVE_TABLE_FIT_PASS"),
        case(305, "WPS identity complete", "wps_native", {}, "PASS", "WPS_NATIVE_FIT_PASS"),
        case(306, "cache only no WPS", "wps_native", {"wps_page_count": 0, "rendered_page_numbers": []}, "FAIL", "WPS_NATIVE_IDENTITY_FIT_FAIL_PAGE_MANIFEST"),
        case(307, "image PDF falsely passes font", "wps_native", {"pdf_mode": "image_due_restricted_font", "font_embedding_status": "PASS", "text_search_copy_status": "PASS"}, "FAIL", "WPS_IMAGE_PDF_EVIDENCE_SPLIT_FAIL"),
        case(308, "image PDF visual only", "wps_native", {"pdf_mode": "image_due_restricted_font", "font_embedding_status": "NOT_ASSESSED", "text_search_copy_status": "NOT_ASSESSED"}, "PASS", "WPS_NATIVE_FIT_PASS"),
        case(309, "table all left", "wps_native", {}, "PASS", "WPS_NATIVE_FIT_PASS"),
        case(310, "table centered", "wps_native", {"table_non_left_count": 1}, "FAIL", "WPS_TABLE_ALL_LEFT_FIT_FAIL"),
        case(311, "heading left before table", "wps_native", {"landscape_units": [{"elements": ["table_title", "table"], "post_table_blank_ratio": 0.1}]}, "FAIL", "WPS_LANDSCAPE_MIN_UNIT_FIT_FAIL"),
        case(312, "landscape minimum unit complete", "wps_native", {"landscape_units": [{"elements": ["heading", "lead", "table_title", "table", "source_or_unit", "direct_conclusion"], "post_table_blank_ratio": 0.1}]}, "PASS", "WPS_NATIVE_FIT_PASS"),
        case(313, "landscape blank then portrait explanation", "wps_native", {"landscape_units": [{"elements": ["heading", "lead", "table_title", "table", "source_or_unit", "direct_conclusion"], "post_table_blank_ratio": 0.7}]}, "FAIL", "WPS_LANDSCAPE_MIN_UNIT_FIT_FAIL"),
        case(314, "blank numbered body page", "wps_native", {"low_density_pages": [{"page": 22, "role": "body", "merge_impossible": False}]}, "FAIL", "WPS_DENSITY_ROLE_FIT_FAIL"),
        case(315, "legal signature form exception", "wps_native", {"low_density_pages": [{"page": 22, "role": "legal_form", "merge_impossible": True}]}, "PASS", "WPS_NATIVE_FIT_PASS"),
        case(316, "single line spill", "wps_native", {"low_density_pages": [{"page": 41, "role": "body", "merge_impossible": False}]}, "FAIL", "WPS_DENSITY_ROLE_FIT_FAIL"),
        case(317, "date or unit split", "wps_native", {"page_boundary_split_count": 1}, "FAIL", "WPS_PAGE_BOUNDARY_PAIR_FIT_FAIL"),
        case(318, "figure print text 10pt", "wps_native", {"minimum_figure_print_text_pt": 10.0}, "FAIL", "WPS_FIGURE_PRINT_FIT_FAIL"),
        case(319, "sideways scanned attachment", "wps_native", {"sideways_attachment_count": 1}, "FAIL", "WPS_ATTACHMENT_ORIENTATION_FIT_FAIL"),
        case(320, "old WPS review after new feedback", "wps_native", {"current_feedback_revision": 2, "review_feedback_revision": 1, "reviewed_from_page_one": False}, "FAIL", "WPS_FEEDBACK_INVALIDATION_FIT_FAIL"),
    ])

    # T321-T328: approved corpus role, support-level and leakage tests.
    items.extend([
        case(321, "industrial profile with three independent cases", "fs_approved_corpus", {}, "PASS", "FS_APPROVED_CORPUS_FIT_PASS"),
        case(322, "single sample promoted universal", "fs_approved_corpus", {"profile_support_level": "CANDIDATE-1", "promoted_to_universal": True}, "FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_OVERGENERALIZATION"),
        case(323, "implementation profile used as feasibility", "fs_approved_corpus", {"selected_profile_id": "implementation_plan"}, "FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_EXCLUDED_ROLE"),
        case(324, "sample facts copied", "fs_approved_corpus", {"sample_fact_import_count": 1}, "FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_SAMPLE_FACT_LEAK"),
        case(325, "long passage copied", "fs_approved_corpus", {"exact_long_passage_match_count": 1}, "FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_LONG_COPY"),
        case(326, "method transferred with current facts", "fs_approved_corpus", {}, "PASS", "FS_APPROVED_CORPUS_FIT_PASS"),
        case(327, "sample identity not classified", "fs_approved_corpus", {"document_role_classified": False}, "FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_IDENTITY"),
        case(328, "major upgrade without holdout", "fs_approved_corpus", {"independent_holdout_required": True, "independent_holdout_status": "PENDING"}, "FAIL", "FS_APPROVED_CORPUS_FIT_FAIL_HOLDOUT"),
    ])

    # T329-T330: blind-test C permanently closes the low-load renovation route.
    items.extend([
        case(329, "leased existing low-load renovation embeds energy", "fs_energy_analysis", {"construction_asset_mode": "mixed", "building_scope": "renovation", "physical_product_output": False, "land_or_factory_approval": False, "production_line_or_process_equipment": False, "dedicated_digital_infrastructure": False, "major_power_or_cooling_load": False, "third_party_cloud_only": True, "energy_asset_profile": "existing_facility_low_load_renovation", "energy_presentation_mode": "embedded_resource_energy_effect", "energy_items": [], "reported_tce": 0}, "PASS", "FS_ENERGY_ANALYSIS_FIT_PASS"),
        case(330, "mixed label alone forces standalone energy", "fs_energy_analysis", {"construction_asset_mode": "mixed", "building_scope": "renovation", "physical_product_output": False, "land_or_factory_approval": False, "production_line_or_process_equipment": False, "dedicated_digital_infrastructure": False, "major_power_or_cooling_load": False, "third_party_cloud_only": True, "energy_asset_profile": "existing_facility_low_load_renovation", "energy_presentation_mode": "standalone_chapter", "energy_items": [], "reported_tce": 0}, "FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_PRESENTATION"),
    ])

    # T331-T339: government public-project blind-test A gaps.
    items.extend([
        case(331, "public non-revenue demand output cost identity", "fs_demand_output_revenue_identity", {"project_output_mode": "public_non_revenue", "demand_object": "应急储备与救灾配送公共服务能力", "output_object": "应急储备与救灾配送公共服务能力", "cost_object": "应急储备与救灾配送公共服务能力", "revenue_role": "none", "revenue_object": "", "public_output_metrics": ["有效库容", "峰值配送能力", "首批发出时限"]}, "PASS", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_PASS"),
        case(332, "public project fabricates operating revenue object", "fs_demand_output_revenue_identity", {"project_output_mode": "public_non_revenue", "demand_object": "应急储备与救灾配送公共服务能力", "output_object": "应急储备与救灾配送公共服务能力", "cost_object": "应急储备与救灾配送公共服务能力", "revenue_role": "primary", "revenue_object": "仓储配送费", "public_output_metrics": ["有效库容"]}, "FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_FABRICATED_REVENUE"),
        case(333, "public project leaves all identity objects blank", "fs_demand_output_revenue_identity", {"project_output_mode": "public_non_revenue", "market_object": "", "demand_object": "", "output_object": "", "cost_object": "", "revenue_role": "none", "revenue_object": "", "public_output_metrics": []}, "FAIL", "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT_FAIL_EMPTY_OBJECT"),
        case(334, "emergency service function distinct from risk plan", "fs_official_module_placement", {"project_emergency_service_function_applicable": True, "project_emergency_service_function_locations": ["需求与产出", "建设方案", "运营"]}, "PASS", "FS_OFFICIAL_MODULE_PLACEMENT_FIT_PASS"),
        case(335, "emergency service function forced into risk chapter", "fs_official_module_placement", {"project_emergency_service_function_applicable": True, "project_emergency_service_function_locations": ["风险"]}, "FAIL", "FS_OFFICIAL_MODULE_PLACEMENT_FIT_FAIL_EMERGENCY_SEMANTICS"),
        case(336, "source runtime and model fingerprint identities distinct", "fs_financial_template", {}, "PASS", "FS_FINANCIAL_TEMPLATE_FIT_PASS"),
        case(337, "source SHA placed in runtime asset field", "fs_financial_template", {"runtime_asset_sha256": TEMPLATE_SHA}, "FAIL", "FS_FINANCIAL_TEMPLATE_FIT_FAIL_RUNTIME_IDENTITY"),
        case(338, "public zero-revenue fiscal model linked", "fs_financial_template", {"financial_model_mode": "public_non_revenue", "operating_revenue_policy": "zero_or_supported_incidental_only", "undefined_metric_policy": "preserve_native_result_and_mark_not_applicable_when_no_root", "fiscal_sustainability_extension_linked": True, "fiscal_sustainability_checks_pass": True, "fabricated_operating_revenue": False, "forced_positive_profitability": False}, "PASS", "FS_FINANCIAL_TEMPLATE_FIT_PASS"),
        case(339, "public project forces positive return and omits fiscal linkage", "fs_financial_template", {"financial_model_mode": "public_non_revenue", "operating_revenue_policy": "invented_subsidy_as_revenue", "undefined_metric_policy": "force_positive_result", "fiscal_sustainability_extension_linked": False, "fiscal_sustainability_checks_pass": False, "fabricated_operating_revenue": True, "forced_positive_profitability": True}, "FAIL", "FS_FINANCIAL_TEMPLATE_FIT_FAIL_PUBLIC_NON_REVENUE_POLICY"),
    ])

    # T340-T343: independent review of blind-test C closes enum and utility bypasses.
    items.extend([
        case(340, "low-load renovation mislabeled pure information technology", "fs_energy_analysis", {"construction_asset_mode": "mixed", "building_scope": "renovation", "physical_product_output": False, "land_or_factory_approval": False, "production_line_or_process_equipment": False, "dedicated_digital_infrastructure": False, "major_power_or_cooling_load": False, "energy_asset_profile": "pure_information_technology", "energy_presentation_mode": "embedded_resource_energy_effect", "energy_items": [], "reported_tce": 0}, "FAIL", "FS_ENERGY_ANALYSIS_FIT_FAIL_ASSET_PROFILE"),
        case(341, "mixed low-load existing renovation uses incremental utilities", "fs_public_utility", {"construction_asset_mode": "mixed", "construction_asset_components": ["existing_facility_actual_upgrade", "digital_system"], "utility_scope": "incremental_modification", "utility_capacity_change": "unchanged", "utility_capacity_change_material": True, "incremental_scope_only": True, "major_power_or_cooling_load": False}, "PASS", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_PASS"),
        case(342, "material utility capacity remains unknown", "fs_public_utility", {"construction_asset_mode": "mixed", "construction_asset_components": ["existing_facility_actual_upgrade", "digital_system"], "utility_scope": "incremental_modification", "utility_capacity_change": "unknown", "utility_capacity_change_material": True, "incremental_scope_only": True}, "FAIL", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_UNKNOWN"),
        case(343, "compound pending text bypasses utility enum", "fs_public_utility", {"construction_asset_mode": "mixed", "construction_asset_components": ["existing_facility_actual_upgrade", "digital_system"], "utility_scope": "incremental_modification", "utility_capacity_change": "unchanged_pending_site_verification", "utility_capacity_change_material": True, "incremental_scope_only": True}, "FAIL", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_CAPACITY_CHANGE"),
    ])

    # WF1-WF7: user-calibrated feasibility Word format is now the mandatory default.
    items.extend([
        case("WF1", "current feasibility default format profile", "fs_word_layout_typography", {}, "PASS", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_PASS"),
        case("WF2", "stale feasibility format profile", "fs_word_layout_typography", {"format_profile_id": "legacy"}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_STYLE"),
        case("WF3", "chapter pushed by blank paragraphs", "fs_word_layout_typography", {"chapter_blank_paragraph_push_count": 3}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_CHAPTER_PAGINATION"),
        case("WF4", "chapter heading lacks structural page break", "fs_word_layout_typography", {"heading_1_page_break_before": False}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_CHAPTER_PAGINATION"),
        case("WF5", "ordinary body table remains nine point", "fs_word_layout_typography", {"regular_body_table_wrong_size_count": 1}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_TABLE"),
        case("WF6", "image is non-proportionally compressed", "fs_word_layout_typography", {"distorted_image_count": 1}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_FIGURE"),
        case("WF7", "TOC still includes level three", "fs_word_layout_typography", {"toc_outline_range": "1-3"}, "FAIL", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT_FAIL_TOC"),
    ])

    return items


def run_self_test() -> dict[str, Any]:
    rows = []
    positive_rows = []
    physical_binding_rows = []
    errors = []
    for fixture in fixtures():
        actual = assess(fixture["input"])
        expected = fixture["expected_gate"]
        matched = actual["status"] == expected["status"] and actual["reason"] == expected["reason"]
        rows.append({"id": fixture["id"], "name": fixture["name"], "expected_gate": expected, "actual_gate": actual, "matched": matched})
        if not matched:
            errors.append(f"{fixture['id']} expected {expected} got {actual}")

    # T344-T350 exercise the real positive-argumentation validator against
    # physical candidate/review/lexical artifacts. The release gate therefore
    # cannot pass by trusting caller-supplied booleans.
    with tempfile.TemporaryDirectory(prefix="beiming-hard-positive-") as tmp:
        root = Path(tmp)
        validator_path = Path(__file__).with_name("validate_feasibility_positive_argumentation.py")
        spec = importlib.util.spec_from_file_location("beiming_positive_argumentation_selftest", validator_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("positive-argumentation validator could not be loaded")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)

        def write_visual_manifest(
            out: Path, assets: tuple[Path, ...], visible_sources: tuple[Path, ...]
        ) -> dict[str, Any]:
            payload = {
                "schema_version": "1.0",
                "assets": [
                    {"id": index, "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                    for index, path in enumerate(assets, 1)
                ],
                "visible_text_sources": [
                    {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                    for path in visible_sources
                ],
            }
            out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            return module.load_visual_manifest(out)

        def complete_review(
            candidate: Path, visual_manifest: Path, out: Path, *, revision: int,
        ) -> dict[str, Any]:
            visual_info = module.load_visual_manifest(visual_manifest)
            supplemental = tuple(visual_info["visible_text_source_paths"])
            visual_count = int(visual_info["visual_artifact_count"])
            visual_binding = {"path": str(visual_info["path"]), "sha256": str(visual_info["sha256"])}
            review = module.make_review_template(
                candidate=candidate.resolve(),
                supplementals=tuple(path.resolve() for path in supplemental),
                feedback_revision=revision,
                visual_artifact_count=visual_count,
                visual_manifest_binding=visual_binding,
            )
            review.update(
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
                    "reviewed_visual_artifact_numbers": list(range(1, visual_count + 1)),
                }
            )
            out.write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8")
            return review

        def physical_payload(
            candidate: Path, review: Path, visual_manifest: Path, *, revision: int,
        ) -> dict[str, Any]:
            return {
                "fixture_kind": "fs_positive_argumentation",
                "document_type": "feasibility_study",
                "candidate_path": str(candidate),
                "candidate_sha256": hashlib.sha256(candidate.read_bytes()).hexdigest(),
                "review_path": str(review),
                "review_artifact_sha256": hashlib.sha256(review.read_bytes()).hexdigest(),
                "visual_manifest_path": str(visual_manifest),
                "visual_manifest_sha256": hashlib.sha256(visual_manifest.read_bytes()).hexdigest(),
                "feedback_revision": revision,
            }

        good = root / "good.md"
        good.write_text(
            "# 第三章 项目需求分析与产出方案\n\n"
            "区域农产品生产和批发主体为项目招商方向与业态配置提供支撑。\n",
            encoding="utf-8",
        )
        visual = root / "visible_text.txt"
        visual.write_text("区域农产品生产与批发基础为招商配置提供支撑。\n", encoding="utf-8")
        visual_asset = root / "visual_1.svg"
        visual_asset.write_text("<svg xmlns='http://www.w3.org/2000/svg'><text>区域招商基础</text></svg>", encoding="utf-8")
        good_visual_manifest = root / "good_visual_manifest.json"
        write_visual_manifest(good_visual_manifest, (visual_asset,), (visual,))
        good_review_path = root / "good_review.json"
        complete_review(good, good_visual_manifest, good_review_path, revision=2)
        good_payload = physical_payload(good, good_review_path, good_visual_manifest, revision=2)

        def add_positive_case(
            identifier: int, name: str, payload: dict[str, Any], expected_status: str,
            expected_reason: str,
        ) -> None:
            actual = positive_argumentation_gate(payload)
            matched = actual["status"] == expected_status and actual["reason"] == expected_reason
            row = {
                "id": f"PA{identifier - 343}",
                "name": name,
                "expected_gate": {"status": expected_status, "reason": expected_reason},
                "actual_gate": actual,
                "matched": matched,
            }
            positive_rows.append(row)
            if not matched:
                errors.append(f"T{identifier} expected {expected_status}/{expected_reason} got {actual}")

        add_positive_case(344, "physical full positive review", dict(good_payload), "PASS", "FS_POSITIVE_ARGUMENTATION_FIT_PASS")

        lexical_bad_candidate = root / "lexical_bad.md"
        lexical_bad_candidate.write_text("# 第一章 概述\n\nQA: PASS。\n", encoding="utf-8")
        lexical_bad_manifest = root / "lexical_bad_manifest.json"
        write_visual_manifest(lexical_bad_manifest, (), ())
        lexical_bad_review_path = root / "lexical_bad_review.json"
        complete_review(lexical_bad_candidate, lexical_bad_manifest, lexical_bad_review_path, revision=2)
        lexical_payload = physical_payload(
            lexical_bad_candidate, lexical_bad_review_path, lexical_bad_manifest, revision=2
        )
        add_positive_case(345, "hard gate reruns lexical scan on candidate", lexical_payload, "FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_LEXICAL_GATE")

        stale_payload = dict(good_payload)
        stale_payload["candidate_sha256"] = "s" * 64
        add_positive_case(346, "positive review bound to stale candidate", stale_payload, "FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_CANDIDATE_BINDING")

        old_feedback_payload = dict(good_payload)
        old_feedback_payload["feedback_revision"] = 3
        add_positive_case(347, "positive review predates latest feedback", old_feedback_payload, "FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_REVALIDATION")

        negative = root / "negative.md"
        negative.write_text(
            "# 第三章 项目需求分析与产出方案\n\n"
            "数据反映区域基础，但不直接等同于本项目租赁需求。\n",
            encoding="utf-8",
        )
        negative_review_path = root / "negative_review.json"
        negative_manifest = root / "negative_manifest.json"
        write_visual_manifest(negative_manifest, (), ())
        negative_review = complete_review(negative, negative_manifest, negative_review_path, revision=2)
        for item in negative_review["findings"]:
            item.update(
                {
                    "disposition": "legal_financial_exception",
                    "status": "closed",
                    "exception_type": "professional_condition",
                    "reason": "试图使用专业例外保留普通否定句",
                }
            )
        negative_review_path.write_text(json.dumps(negative_review, ensure_ascii=False, indent=2), encoding="utf-8")
        negative_payload = physical_payload(negative, negative_review_path, negative_manifest, revision=2)
        add_positive_case(348, "defensive wording cannot be exception-laundered", negative_payload, "FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_REVALIDATION")

        partial_review_path = root / "partial_review.json"
        partial_review = json.loads(good_review_path.read_text(encoding="utf-8"))
        partial_review["reviewed_from_start"] = False
        partial_review_path.write_text(json.dumps(partial_review, ensure_ascii=False, indent=2), encoding="utf-8")
        partial_payload = physical_payload(good, partial_review_path, good_visual_manifest, revision=2)
        add_positive_case(349, "review covers only modified pages", partial_payload, "FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_REVALIDATION")

        no_visual_review_path = root / "no_visual_review.json"
        no_visual_manifest = root / "no_visual_manifest.json"
        write_visual_manifest(no_visual_manifest, (visual_asset,), ())
        complete_review(good, no_visual_manifest, no_visual_review_path, revision=2)
        no_visual_payload = physical_payload(good, no_visual_review_path, no_visual_manifest, revision=2)
        add_positive_case(350, "generated visual text not bound", no_visual_payload, "FAIL", "FS_POSITIVE_ARGUMENTATION_FIT_FAIL_REVALIDATION")

        word_validator_path = Path(__file__).with_name("validate_feasibility_word_layout.py")
        word_spec = importlib.util.spec_from_file_location("beiming_word_layout_selftest", word_validator_path)
        if word_spec is None or word_spec.loader is None:
            raise RuntimeError("word-layout validator could not be loaded")
        word_module = importlib.util.module_from_spec(word_spec)
        sys.modules[word_spec.name] = word_module
        word_spec.loader.exec_module(word_module)
        layout_docx = root / "release-layout.docx"
        word_module.minimal_docx(layout_docx)
        site_template_payload = _make_site_factor_selftest_payload()
        site_template_manifest = json.loads(
            Path(site_template_payload["site_factor_manifest_path"]).read_text(encoding="utf-8")
        )
        _append_site_factor_paragraphs_for_selftest(layout_docx, site_template_manifest)
        layout_docx_sha = hashlib.sha256(layout_docx.read_bytes()).hexdigest()
        site_template_manifest["candidate_docx_sha256"] = layout_docx_sha
        release_site_manifest = root / "release-site-factor-manifest.json"
        release_site_manifest.write_text(
            json.dumps(site_template_manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        release_site_payload = {
            "fixture_kind": "fs_site_selection_factor_coverage",
            "document_type": "feasibility_study",
            "decision_mode": "government_approval",
            "candidate_docx_path": str(layout_docx.resolve()),
            "candidate_docx_sha256": layout_docx_sha,
            "site_factor_manifest_path": str(release_site_manifest.resolve()),
            "site_factor_manifest_sha256": hashlib.sha256(release_site_manifest.read_bytes()).hexdigest(),
            "site_factor_profile": "dedicated_physical_site",
        }
        table_role_manifest = root / "release-table-roles.json"
        table_role_manifest.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "format_profile_id": word_module.FORMAT_PROFILE_ID,
                    "candidate_docx_sha256": hashlib.sha256(layout_docx.read_bytes()).hexdigest(),
                    "tables": [{"index": 1, "role": "regular_body", "reason": "正文决策表", "parent_heading": "第一章 概述", "context_anchor": "指标"}],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        layout_docx_report = word_module.inspect_docx(layout_docx, table_role_manifest=table_role_manifest)
        layout_pdf = root / "release-layout-wps.pdf"
        word_module.write_selftest_wps_pdf(
            layout_pdf,
            visible_text=" ".join(word_module.extract_docx_visible_blocks(layout_docx)),
        )
        layout_render_root = root / "release-rendered"
        layout_render_root.mkdir()
        layout_rendered_pages, layout_renderer_path, layout_renderer_sha = word_module.render_pdf_pages(
            layout_pdf,
            layout_render_root,
            int(word_module.FORMAT_PROFILE["wps_release"]["standard_render_dpi"]),
        )
        layout_page = layout_rendered_pages[0]
        layout_page_manifest = root / "release-page-manifest.json"
        layout_page_manifest.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "candidate_docx_sha256": layout_docx_report["docx_sha256"],
                    "wps_export_pdf_sha256": hashlib.sha256(layout_pdf.read_bytes()).hexdigest(),
                    "pages": [{"page": 1, "path": str(layout_page), "sha256": hashlib.sha256(layout_page.read_bytes()).hexdigest()}],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        layout_export_receipt = root / "release-wps-export-receipt.json"
        word_module.write_selftest_export_receipt(
            layout_export_receipt,
            layout_docx,
            layout_pdf,
        )
        layout_evidence = {
            "format_profile_id": word_module.FORMAT_PROFILE_ID,
            "candidate_docx_path": str(layout_docx),
            "candidate_docx_sha256": layout_docx_report["docx_sha256"],
            "wps_export_pdf_path": str(layout_pdf),
            "wps_export_pdf_sha256": hashlib.sha256(layout_pdf.read_bytes()).hexdigest(),
            "wps_export_receipt_path": str(layout_export_receipt),
            "wps_export_receipt_sha256": hashlib.sha256(layout_export_receipt.read_bytes()).hexdigest(),
            "page_manifest_path": str(layout_page_manifest),
            "page_manifest_sha256": hashlib.sha256(layout_page_manifest.read_bytes()).hexdigest(),
            "reviewer": "independent-wps-reviewer",
            "wps_native_page_count": 1,
            "rendered_page_numbers": [1],
            "renderer_name": word_module.FORMAT_PROFILE["wps_release"]["standard_page_renderer"],
            "renderer_path": str(layout_renderer_path),
            "renderer_sha256": layout_renderer_sha,
            "render_dpi": int(word_module.FORMAT_PROFILE["wps_release"]["standard_render_dpi"]),
            "reviewed_page_range": "1-1",
            "all_pages_reviewed": True,
            "current_feedback_revision": 2,
            "review_feedback_revision": 2,
            "reviewed_from_page_one": True,
            "wps_pdf_mode": "text",
            "font_embedding_status": "PASS",
            "text_search_copy_status": "PASS",
            "toc_field_refresh_status": "PASS",
            "page_field_refresh_status": "PASS",
            "image_aspect_ratio_review_status": "PASS",
        }
        layout_evidence_path = root / "release-wps-evidence.json"
        layout_evidence_path.write_text(json.dumps(layout_evidence, ensure_ascii=False, indent=2), encoding="utf-8")
        layout_wps_report = word_module.validate_wps_evidence(
            layout_evidence,
            layout_docx_report["docx_sha256"],
            layout_docx,
            layout_evidence_path,
        )
        layout_report = {
            "status": "PASS" if layout_docx_report["status"] == layout_wps_report["status"] == "PASS" else "FAIL",
            "release_eligible": layout_docx_report["status"] == layout_wps_report["status"] == "PASS",
            "docx": layout_docx_report,
            "wps": layout_wps_report,
            "validator": {
                "name": "validate_feasibility_word_layout",
                "version": word_module.VALIDATOR_VERSION,
                "path": str(word_validator_path.resolve()),
                "sha256": hashlib.sha256(word_validator_path.read_bytes()).hexdigest(),
                "format_profile_sha256": hashlib.sha256(word_module.FORMAT_PROFILE_PATH.read_bytes()).hexdigest(),
            },
        }
        layout_report_path = root / "release-word-layout-report.json"
        layout_report_path.write_text(json.dumps(layout_report, ensure_ascii=False, indent=2), encoding="utf-8")
        physical_release_binding = {
            "candidate_docx_path": str(layout_docx),
            "candidate_docx_sha256": layout_docx_report["docx_sha256"],
            "feasibility_word_layout_report_path": str(layout_report_path),
            "feasibility_word_layout_report_sha256": hashlib.sha256(layout_report_path.read_bytes()).hexdigest(),
            "feedback_revision": 2,
        }

        release_payloads = {
            kind: base_payload(kind)
            for kind in GATES
            if kind != "fs_positive_argumentation"
        }
        release_payloads["fs_site_selection_factor_coverage"] = release_site_payload
        missing_release = release_gate(
            {
                "document_type": "feasibility_study",
                "release_requested": True,
                "gate_payloads": release_payloads,
                **physical_release_binding,
            }
        )
        missing_expected = {"status": "FAIL", "reason": "FEASIBILITY_HARD_RULES_RELEASE_FAIL"}
        missing_matched = (
            missing_release["status"] == missing_expected["status"]
            and missing_release["reason"] == missing_expected["reason"]
            and "missing:fs_positive_argumentation" in missing_release.get("details", {}).get("failures", [])
        )
        positive_rows.append(
            {
                "id": "PA8",
                "name": "release cannot omit positive-argumentation gate",
                "expected_gate": missing_expected,
                "actual_gate": missing_release,
                "matched": missing_matched,
            }
        )
        if not missing_matched:
            errors.append(f"T351 missing positive release gate was not blocked: {missing_release}")

        release_payloads["fs_positive_argumentation"] = good_payload
        complete_release = release_gate(
            {
                "document_type": "feasibility_study",
                "release_requested": True,
                "gate_payloads": release_payloads,
                **physical_release_binding,
            }
        )
        complete_expected = {"status": "PASS", "reason": "FEASIBILITY_HARD_RULES_RELEASE_PASS"}
        complete_matched = (
            complete_release["status"] == complete_expected["status"]
            and complete_release["reason"] == complete_expected["reason"]
        )
        positive_rows.append(
            {
                "id": "PA9",
                "name": "release accepts current physical positive review with all other gates",
                "expected_gate": complete_expected,
                "actual_gate": complete_release,
                "matched": complete_matched,
            }
        )
        if not complete_matched:
            errors.append(f"T352 complete physical release did not pass: {complete_release}")

        def add_physical_binding_case(
            identifier: str,
            name: str,
            binding_payload: dict[str, Any],
            expected_status: str,
            expected_reason: str,
        ) -> None:
            actual = physical_word_layout_report_gate(binding_payload)
            matched = actual["status"] == expected_status and actual["reason"] == expected_reason
            physical_binding_rows.append(
                {
                    "id": identifier,
                    "name": name,
                    "expected_gate": {"status": expected_status, "reason": expected_reason},
                    "actual_gate": actual,
                    "matched": matched,
                }
            )
            if not matched:
                errors.append(f"{identifier} expected {expected_status}/{expected_reason} got {actual}")

        add_physical_binding_case(
            "WPB1",
            "release lacks physical Word report",
            {"document_type": "feasibility_study"},
            "FAIL",
            "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_MISSING",
        )
        wrong_docx_sha = dict(physical_release_binding)
        wrong_docx_sha["candidate_docx_sha256"] = "0" * 64
        add_physical_binding_case(
            "WPB2",
            "release binds stale DOCX SHA",
            wrong_docx_sha,
            "FAIL",
            "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_SHA",
        )
        tampered_report = root / "tampered-word-layout-report.json"
        tampered_report.write_bytes(layout_report_path.read_bytes())
        tampered_binding = dict(physical_release_binding)
        tampered_binding["feasibility_word_layout_report_path"] = str(tampered_report)
        tampered_binding["feasibility_word_layout_report_sha256"] = hashlib.sha256(tampered_report.read_bytes()).hexdigest()
        tampered_report.write_text("{}", encoding="utf-8")
        add_physical_binding_case(
            "WPB3",
            "Word report is modified after binding",
            tampered_binding,
            "FAIL",
            "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_SHA",
        )
        missing_wps_report = json.loads(layout_report_path.read_text(encoding="utf-8"))
        missing_wps_report["wps"]["evidence_path"] = str(root / "missing-wps-evidence.json")
        missing_wps_report_path = root / "missing-wps-word-layout-report.json"
        missing_wps_report_path.write_text(json.dumps(missing_wps_report, ensure_ascii=False, indent=2), encoding="utf-8")
        missing_wps_binding = dict(physical_release_binding)
        missing_wps_binding["feasibility_word_layout_report_path"] = str(missing_wps_report_path)
        missing_wps_binding["feasibility_word_layout_report_sha256"] = hashlib.sha256(missing_wps_report_path.read_bytes()).hexdigest()
        add_physical_binding_case(
            "WPB4",
            "Word report lacks physical WPS evidence",
            missing_wps_binding,
            "FAIL",
            "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_WPS_EVIDENCE",
        )
        add_physical_binding_case(
            "WPB5",
            "current physical Word and WPS report binding",
            physical_release_binding,
            "PASS",
            "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_PASS",
        )

        fake_docx = root / "fake.docx"
        fake_docx.write_bytes(b"not a docx")
        fake_docx_sha = hashlib.sha256(fake_docx.read_bytes()).hexdigest()
        fake_table_manifest = root / "fake-table-roles.json"
        fake_table_manifest.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "format_profile_id": word_module.FORMAT_PROFILE_ID,
                    "candidate_docx_sha256": fake_docx_sha,
                    "tables": [],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        fake_evidence = root / "fake-wps-evidence.json"
        fake_evidence.write_text("{}", encoding="utf-8")
        forged_docx_report = dict(layout_docx_report)
        forged_docx_report.update(
            {
                "status": "PASS",
                "finding_count": 0,
                "findings": [],
                "docx_path": str(fake_docx),
                "docx_sha256": fake_docx_sha,
                "table_role_manifest_path": str(fake_table_manifest),
                "table_role_manifest_sha256": hashlib.sha256(fake_table_manifest.read_bytes()).hexdigest(),
            }
        )
        forged_wps_report = dict(layout_wps_report)
        forged_wps_report.update(
            {
                "status": "PASS",
                "findings": [],
                "candidate_docx_sha256": fake_docx_sha,
                "evidence_path": str(fake_evidence),
                "evidence_sha256": hashlib.sha256(fake_evidence.read_bytes()).hexdigest(),
                "current_feedback_revision": 2,
                "review_feedback_revision": 2,
            }
        )
        forged_report = {
            "status": "PASS",
            "release_eligible": True,
            "docx": forged_docx_report,
            "wps": forged_wps_report,
            "validator": layout_report["validator"],
        }
        forged_report_path = root / "forged-pass-report.json"
        forged_report_path.write_text(json.dumps(forged_report, ensure_ascii=False, indent=2), encoding="utf-8")
        forged_binding = {
            "candidate_docx_path": str(fake_docx),
            "candidate_docx_sha256": fake_docx_sha,
            "feasibility_word_layout_report_path": str(forged_report_path),
            "feasibility_word_layout_report_sha256": hashlib.sha256(forged_report_path.read_bytes()).hexdigest(),
            "feedback_revision": 2,
        }
        add_physical_binding_case(
            "WPB6",
            "forged PASS report cannot bless a non-DOCX file",
            forged_binding,
            "FAIL",
            "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_RERUN_ERROR",
        )

        empty_evidence = root / "empty-wps-evidence.json"
        empty_evidence.write_text("{}", encoding="utf-8")
        forged_empty_wps = dict(layout_wps_report)
        forged_empty_wps.update(
            {
                "status": "PASS",
                "findings": [],
                "evidence_path": str(empty_evidence),
                "evidence_sha256": hashlib.sha256(empty_evidence.read_bytes()).hexdigest(),
            }
        )
        empty_wps_report = {
            "status": "PASS",
            "release_eligible": True,
            "docx": layout_docx_report,
            "wps": forged_empty_wps,
            "validator": layout_report["validator"],
        }
        empty_wps_report_path = root / "forged-empty-wps-report.json"
        empty_wps_report_path.write_text(json.dumps(empty_wps_report, ensure_ascii=False, indent=2), encoding="utf-8")
        empty_wps_binding = dict(physical_release_binding)
        empty_wps_binding["feasibility_word_layout_report_path"] = str(empty_wps_report_path)
        empty_wps_binding["feasibility_word_layout_report_sha256"] = hashlib.sha256(empty_wps_report_path.read_bytes()).hexdigest()
        add_physical_binding_case(
            "WPB7",
            "forged PASS report cannot bless empty WPS evidence",
            empty_wps_binding,
            "FAIL",
            "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_RERUN_STATUS",
        )

    ids = [row["id"] for row in rows]
    expected_ids = [f"T{number}" for number in range(171, 344)] + [f"WF{number}" for number in range(1, 8)]
    if ids != expected_ids:
        errors.append("fixture IDs must cover T171-T343 and WF1-WF7 without duplicates")
    positive_ids = [row["id"] for row in positive_rows]
    if positive_ids != [f"PA{number}" for number in range(1, 10)]:
        errors.append("positive-argumentation fixture IDs must be unique and continuous PA1-PA9")
    physical_binding_ids = [row["id"] for row in physical_binding_rows]
    if physical_binding_ids != [f"WPB{number}" for number in range(1, 8)]:
        errors.append("physical Word report fixtures must be unique and continuous WPB1-WPB7")
    content_test_script = Path(__file__).with_name(
        "test_validate_feasibility_content_depth_market_visual.py"
    )
    content_completed = subprocess.run(
        [sys.executable, str(content_test_script)],
        capture_output=True,
        text=True,
        check=False,
    )
    content_output = "\n".join(
        part for part in (content_completed.stdout, content_completed.stderr) if part
    )
    content_match = re.search(r"Ran\s+(\d+)\s+tests?", content_output)
    content_checks = int(content_match.group(1)) if content_match else 0
    content_status = (
        "PASS"
        if content_completed.returncode == 0 and content_checks == 18
        else "FAIL"
    )
    if content_status != "PASS":
        errors.append(
            "CMV1-CMV18 content-depth/market-visual regressions failed: "
            + content_output[-2000:]
        )
    site_test_script = Path(__file__).with_name(
        "test_validate_feasibility_site_selection_factor.py"
    )
    site_completed = subprocess.run(
        [sys.executable, str(site_test_script)],
        capture_output=True,
        text=True,
        check=False,
    )
    site_output = "\n".join(
        part for part in (site_completed.stdout, site_completed.stderr) if part
    )
    site_match = re.search(r"Ran\s+(\d+)\s+tests?", site_output)
    site_checks = int(site_match.group(1)) if site_match else 0
    site_status = (
        "PASS"
        if site_completed.returncode == 0 and site_checks == 10
        else "FAIL"
    )
    if site_status != "PASS":
        errors.append(
            "SSF1-SSF10 site-selection-factor regressions failed: "
            + site_output[-2000:]
        )
    return {
        "status": "PASS" if not errors else "FAIL",
        "checks": len(rows) + len(positive_rows) + len(physical_binding_rows) + content_checks + site_checks,
        "fixture_regressions": rows,
        "positive_argumentation_regressions": positive_rows,
        "word_layout_physical_binding_regressions": physical_binding_rows,
        "content_depth_market_visual_regressions": {
            "status": content_status,
            "checks": content_checks,
            "returncode": content_completed.returncode,
            "summary": content_output.strip().splitlines()[-4:],
        },
        "site_selection_factor_regressions": {
            "status": site_status,
            "checks": site_checks,
            "returncode": site_completed.returncode,
            "summary": site_output.strip().splitlines()[-4:],
        },
        "errors": errors,
    }


def physical_word_layout_report_gate(payload: dict[str, Any]) -> dict[str, Any]:
    required = (
        "candidate_docx_path",
        "candidate_docx_sha256",
        "feasibility_word_layout_report_path",
        "feasibility_word_layout_report_sha256",
        "feedback_revision",
    )
    missing = [field for field in required if payload.get(field) in {None, ""}]
    if missing:
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_MISSING", missing=missing)

    docx_path = Path(str(payload["candidate_docx_path"])).expanduser().resolve()
    report_path = Path(str(payload["feasibility_word_layout_report_path"])).expanduser().resolve()
    if not docx_path.is_file() or not report_path.is_file():
        return result(
            "FAIL",
            "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_FILE",
            docx_exists=docx_path.is_file(),
            report_exists=report_path.is_file(),
        )
    docx_sha = hashlib.sha256(docx_path.read_bytes()).hexdigest()
    report_sha = hashlib.sha256(report_path.read_bytes()).hexdigest()
    if docx_sha != payload.get("candidate_docx_sha256") or report_sha != payload.get("feasibility_word_layout_report_sha256"):
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_SHA")
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_JSON")
    docx_report = report.get("docx", {})
    wps_report = report.get("wps", {})
    if (payload.get("historical_artifact_review") is True or report.get("historical_artifact_review") is True or report.get("review_mode") == "historical_artifact_audit" or docx_report.get("historical_artifact_review") is True or wps_report.get("historical_artifact_review") is True):
        return {**result("FAIL", "FS_WORD_LAYOUT_HISTORICAL_AUDIT_NOT_RELEASE"), "release_eligible": False, "review_mode": "historical_artifact_audit"}
    if report.get("status") != "PASS" or report.get("release_eligible") is not True:
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_STATUS")
    if docx_report.get("status") != "PASS" or docx_report.get("finding_count") != 0:
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_DOCX_STATUS")
    if docx_report.get("docx_sha256") != docx_sha:
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_DOCX_SHA")
    if Path(str(docx_report.get("docx_path") or "")).expanduser().resolve() != docx_path:
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_DOCX_PATH")
    report_profile_id = str(docx_report.get("format_profile_id") or "")
    if report_profile_id not in FS_FORMAT_PROFILE_IDS:
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_PROFILE")
    if report_profile_id != FS_FORMAT_PROFILE_ID:
        return {**result("FAIL", "FS_WORD_LAYOUT_HISTORICAL_AUDIT_NOT_RELEASE"), "release_eligible": False, "review_mode": "historical_artifact_audit"}
    profile_path = FS_FORMAT_PROFILE_PATHS[report_profile_id]
    if not profile_path.is_file() or docx_report.get("format_profile_sha256") != hashlib.sha256(profile_path.read_bytes()).hexdigest():
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_PROFILE_SHA")
    table_manifest_path = Path(str(docx_report.get("table_role_manifest_path") or "")).expanduser()
    if not table_manifest_path.is_absolute():
        table_manifest_path = (report_path.parent / table_manifest_path).resolve()
    if not table_manifest_path.is_file() or docx_report.get("table_role_manifest_sha256") != hashlib.sha256(table_manifest_path.read_bytes()).hexdigest():
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_TABLE_MANIFEST")
    if wps_report.get("status") != "PASS" or wps_report.get("candidate_docx_sha256") != docx_sha:
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_WPS_STATUS")
    evidence_path = Path(str(wps_report.get("evidence_path") or "")).expanduser()
    if not evidence_path.is_absolute():
        evidence_path = (report_path.parent / evidence_path).resolve()
    if not evidence_path.is_file() or wps_report.get("evidence_sha256") != hashlib.sha256(evidence_path.read_bytes()).hexdigest():
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_WPS_EVIDENCE")
    if wps_report.get("current_feedback_revision") != payload.get("feedback_revision") or wps_report.get("review_feedback_revision") != payload.get("feedback_revision"):
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_FEEDBACK_REVISION")

    word_validator_path = Path(__file__).with_name("validate_feasibility_word_layout.py").resolve()
    validator_meta = report.get("validator", {})
    validator_sha = hashlib.sha256(word_validator_path.read_bytes()).hexdigest()
    if (
        validator_meta.get("name") != "validate_feasibility_word_layout"
        or validator_meta.get("path") != str(word_validator_path)
        or validator_meta.get("sha256") != validator_sha
        or validator_meta.get("format_profile_sha256") != hashlib.sha256(profile_path.read_bytes()).hexdigest()
    ):
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_VALIDATOR_IDENTITY")
    try:
        word_spec = importlib.util.spec_from_file_location(
            f"beiming_word_layout_release_{validator_sha[:12]}",
            word_validator_path,
        )
        if word_spec is None or word_spec.loader is None:
            raise RuntimeError("word validator loader unavailable")
        word_module = importlib.util.module_from_spec(word_spec)
        sys.modules[word_spec.name] = word_module
        word_spec.loader.exec_module(word_module)
        rerun_docx_report = word_module.inspect_docx(
            docx_path,
            table_role_manifest=table_manifest_path,
            historical_review=payload.get("historical_artifact_review") is True,
        )
        evidence_payload = json.loads(evidence_path.read_text(encoding="utf-8"))
        rerun_wps_report = word_module.validate_wps_evidence(
            evidence_payload,
            docx_sha,
            docx_path,
            evidence_path,
            historical_review=payload.get("historical_artifact_review") is True,
        )
    except Exception as exc:
        return result(
            "FAIL",
            "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_RERUN_ERROR",
            error_type=type(exc).__name__,
            error=str(exc)[:300],
        )
    if rerun_docx_report.get("status") != "PASS" or rerun_wps_report.get("status") != "PASS":
        return result(
            "FAIL",
            "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_RERUN_STATUS",
            docx_status=rerun_docx_report.get("status"),
            wps_status=rerun_wps_report.get("status"),
            docx_findings=rerun_docx_report.get("findings", [])[:20],
            wps_findings=rerun_wps_report.get("findings", [])[:20],
        )
    if rerun_docx_report != docx_report or rerun_wps_report != wps_report:
        return result("FAIL", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_RERUN_MISMATCH")
    return result(
        "PASS",
        "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_PASS",
        candidate_docx_sha256=docx_sha,
        report_sha256=report_sha,
        format_profile_id=report_profile_id,
    )


def release_gate(payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get("document_type") != "feasibility_study":
        return result("NOT_APPLICABLE", "FEASIBILITY_RELEASE_GATE_NOT_APPLICABLE")
    if payload.get("historical_artifact_review") is True or payload.get("review_mode") == "historical_artifact_audit":
        return {**result("FAIL", "FEASIBILITY_HISTORICAL_AUDIT_NOT_RELEASE"), "release_eligible": False, "review_mode": "historical_artifact_audit"}
    raw = payload.get("gate_payloads", {})
    statuses = {}
    failures = []
    physical_word_layout = physical_word_layout_report_gate(payload)
    statuses["fs_word_layout_physical_report"] = physical_word_layout
    if physical_word_layout["status"] != "PASS":
        failures.append("fs_word_layout_physical_report")
    for kind, gate in GATES.items():
        gate_payload = raw.get(kind)
        if gate_payload is None:
            failures.append(f"missing:{kind}")
            continue
        gate_payload = copy.deepcopy(gate_payload)
        if kind == "fs_site_selection_factor_coverage":
            gate_payload["release_candidate_docx_path"] = payload.get("candidate_docx_path")
            gate_payload["release_candidate_docx_sha256"] = payload.get("candidate_docx_sha256")
        if gate_payload.get("document_type") != "feasibility_study":
            actual = result(
                "FAIL",
                "FEASIBILITY_GATE_IDENTITY_MISMATCH",
                gate=kind,
                actual_document_type=gate_payload.get("document_type"),
            )
        else:
            actual = gate(gate_payload)
        statuses[kind] = actual
        if actual["status"] != "PASS":
            failures.append(kind)
    if failures:
        return result("FAIL", "FEASIBILITY_HARD_RULES_RELEASE_FAIL", failures=failures, statuses=statuses)
    return result("PASS", "FEASIBILITY_HARD_RULES_RELEASE_PASS", statuses=statuses)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--payload", type=Path)
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        report = run_self_test()
    elif args.payload:
        payload = json.loads(args.payload.read_text(encoding="utf-8"))
        report = release_gate(payload) if args.release else assess(payload)
        report["payload_sha256"] = hashlib.sha256(args.payload.read_bytes()).hexdigest()
        if payload.get("historical_artifact_review") is True or payload.get("review_mode") == "historical_artifact_audit":
            report.update(historical_artifact_review=True, review_mode="historical_artifact_audit", release_eligible=False)
    else:
        parser.error("provide --self-test or --payload")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] in {"PASS", "NOT_APPLICABLE"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
