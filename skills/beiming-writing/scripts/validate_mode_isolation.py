#!/usr/bin/env python3
"""Execute BeiMing document-type, input-routing and completeness fixture regressions."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent.parent
# 南通标准模板（北冥老师指定，2026-10-24）：outline_profile 标识不变，章节改为南通版 13 章。
TEACHER_COURSE_FS_CHAPTERS = [
    "概述",
    "项目建设背景和必要性",
    "项目需求分析与产出方案",
    "项目选址与要素保障",
    "项目建设方案",
    "项目运营方案",
    "节能分析",
    "项目融资与财务方案",
    "项目招投标",
    "项目影响效果分析",
    "项目风险管控方案",
    "研究结论及建议",
    "附表、附图和附件",
]


TEACHER_COURSE_FS_SUBSECTIONS = {
    "概述": ["项目概况", "项目单位概况", "可行性研究编制依据和原则", "主要结论和建议"],
    "项目建设背景和必要性": ["项目建设背景", "政策符合性分析", "项目建设必要性"],
    "项目需求分析与产出方案": ["市场需求分析", "建设规模分析", "项目产出方案"],
    "项目选址与要素保障": ["项目选址或选线", "项目建设条件", "要素保障分析"],
    "项目建设方案": ["产品与技术要求", "生产工艺方案", "设备方案", "工程方案", "数字化建设方案", "建设管理方案"],
    "项目运营方案": ["运营模式", "生产运营组织", "安全生产与职业健康", "运营绩效管理"],
    "节能分析": ["相关法律法规、规划与产业政策", "相关设计标准与规范", "项目能源消耗总量分析", "节能措施体系", "节能效果与评估结论"],
    "项目融资与财务方案": ["项目投资估算", "财务盈利能力评价", "项目融资方案", "财务持续能力评价", "结论"],
    "项目招投标": ["招标依据及标准", "招标政策", "项目招标方案"],
    "项目影响效果分析": ["经济影响", "社会影响", "生态环境影响", "资源能源利用影响", "碳排放影响"],
    "项目风险管控方案": ["风险识别与评价", "风险管控机制"],
    "研究结论及建议": ["研究结论", "实施建议"],
    "附表、附图和附件": ["主要政策和数据来源", "财务预测附表"],
}
TEACHER_COURSE_FS_THIRD_CHAPTER_VARIANTS = [
    ["市场需求分析", "建设规模分析", "项目产出方案"],
]
TEACHER_COURSE_PROJECT_OVERVIEW_ITEMS = ["项目名称", "建设单位", "建设地点", "建设性质", "土地性质", "建设期限", "项目建设目标和任务", "生产规模及建设内容", "项目总投资及资金筹措", "项目经济预期", "项目绩效目标"]
TEACHER_COURSE_REQUIRED_TABLE_TITLES = ["表1-1项目建设内容及主要技术指标一览表", "项目投资构成概览表"]


AUTHORITY_DIRECTIVE_RE = re.compile(r"(?:须|必须|应当|应|一律)[^。；]{0,12}(?:按|按照|依照|依)[^。；]{0,20}(?:目录|章节)[^。；]{0,16}(?:逐章|编制|编写|撰写)")
AUTHORITY_WEAK_RE = re.compile(r"参照|参考|可按|可以按|格式见|样式")
AUTHORITY_BASIS_FIELDS = ("issuer", "document_title", "document_no_or_date", "requirement_quote", "source_sha256", "obtained_via")


def authority_directory_gate(payload: dict) -> dict:
    """User decision 2026-10-17: a written authority directory mandate replaces the 13 chapters, with a crosswalk."""
    problems: dict = {}
    if payload.get("delivery_context") != "formal_submission":
        problems["delivery_context"] = payload.get("delivery_context")
    basis = payload.get("authority_directory_basis") or {}
    missing = [field for field in AUTHORITY_BASIS_FIELDS if not str(basis.get(field, "")).strip()]
    if missing:
        problems["basis_missing"] = missing
    if basis.get("obtained_via") not in {"authority_document", "authority_written_reply"}:
        problems["basis_source"] = basis.get("obtained_via")
    quote = str(basis.get("requirement_quote", ""))
    if not AUTHORITY_DIRECTIVE_RE.search(quote) or AUTHORITY_WEAK_RE.search(quote):
        problems["basis_quote"] = quote
    if re.search(r"客户|转述|口头|公司|企业|集团|我方|北冥", str(basis.get("issuer", ""))):
        problems["basis_issuer"] = basis.get("issuer")
    sha = str(basis.get("source_sha256", ""))
    if not re.fullmatch(r"[0-9a-f]{64}", sha) or len(set(sha)) <= 4:
        problems["basis_sha256"] = sha
    directory = payload.get("authority_directory") or []
    if not directory or payload.get("top_level_chapters") != directory:
        problems["top_level_chapters"] = {"expected": directory, "actual": payload.get("top_level_chapters")}
    headings = set(payload.get("report_headings") or [])
    mapping = payload.get("standard_mapping") or {}
    expected = dict(TEACHER_COURSE_FS_SUBSECTIONS)
    if payload.get("energy_presentation_mode") == "embedded_resource_energy_effect":
        expected.pop("节能分析", None)
    unmapped = []
    total, na_count, host_load = 0, 0, {}
    for chapter, items in expected.items():
        entry = mapping.get(chapter) or {}
        if chapter == "项目需求分析与产出方案":
            items = next((v for v in TEACHER_COURSE_FS_THIRD_CHAPTER_VARIANTS if set(v) <= set(entry)), items)
        for item in items:
            value = entry.get(item)
            ok = value in headings if isinstance(value, str) else (
                isinstance(value, dict) and str(value.get("not_applicable_reason", "")).strip() and value.get("explained_at") in headings
            )
            total += 1
            if not ok:
                unmapped.append(f"{chapter}/{item}")
            elif isinstance(value, dict):
                na_count += 1
            else:
                host_load[value] = host_load.get(value, 0) + 1
    overview = payload.get("overview_items") or {}
    unmapped += [f"概述/项目概况/{item}" for item in TEACHER_COURSE_PROJECT_OVERVIEW_ITEMS if overview.get(item) not in headings]
    if unmapped:
        problems["unmapped"] = unmapped
    if total and na_count / total > 0.2:
        problems["not_applicable_share"] = round(na_count / total, 3)
    crowded = sorted(host for host, count in host_load.items() if count > 2)
    if crowded:
        problems["mapping_concentrated"] = crowded
    if not payload.get("crosswalk_appendix_present"):
        problems["crosswalk_appendix_present"] = False
    if problems:
        return {"status": "FAIL", "reason": "FS_AUTHORITY_DIRECTORY_FIT_FAIL", "details": problems}
    return {"status": "PASS", "reason": "FS_AUTHORITY_DIRECTORY_FIT_PASS", "details": {"chapters": len(directory)}}


def _authority_fixture_base() -> dict:
    headings = []
    mapping = {}
    for chapter, items in TEACHER_COURSE_FS_SUBSECTIONS.items():
        mapping[chapter] = {}
        for item in items:
            heading = f"{chapter}·{item}"
            mapping[chapter][item] = heading
            headings.append(heading)
    overview = {item: f"概况·{item}" for item in TEACHER_COURSE_PROJECT_OVERVIEW_ITEMS}
    headings += list(overview.values())
    directory = ["第一章 总论", "第二章 建设必要性", "第三章 建设方案", "第四章 投资与效益", "第五章 结论"]
    return {
        "document_type": "feasibility_study",
        "decision_mode": "government_approval",
        "fixture_kind": "feasibility_outline",
        "text": "受理机关编制指南书面要求按其目录逐章编制。",
        "delivery_context": "formal_submission",
        "standard_outline_policy": "authority_mandated_directory",
        "profile": "teacher_course_practical_13_chapter",
        "authority_directory_basis": {
            "issuer": "某区发展和改革局", "document_title": "政府投资项目可行性研究报告编制指南",
            "document_no_or_date": "2026年9月", "requirement_quote": "须按本指南附件目录逐章编制",
            "source_sha256": hashlib.sha256(b"authority-guide").hexdigest(), "obtained_via": "authority_document",
        },
        "authority_directory": directory,
        "top_level_chapters": directory,
        "report_headings": headings + directory,
        "standard_mapping": mapping,
        "overview_items": overview,
        "crosswalk_appendix_present": True,
        "leaked_template_values": [],
    }


AUTHORITY_FIXTURE_BASE = _authority_fixture_base()


AUTHORITY_DIRECTORY_FIXTURES: list[dict[str, Any]] = [
    {
        "id": "T402",
        "name": "written authority directory mandate uses that directory with a full crosswalk",
        "input": dict(AUTHORITY_FIXTURE_BASE),
        "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
        "expected_gate": {"status": "PASS", "reason": "FS_AUTHORITY_DIRECTORY_FIT_PASS"},
    },
    {
        "id": "T403",
        "name": "client preference is not a written authority directory mandate",
        "input": {**AUTHORITY_FIXTURE_BASE, "authority_directory_basis": {**AUTHORITY_FIXTURE_BASE["authority_directory_basis"], "obtained_via": "client_preference"}},
        "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
        "expected_gate": {"status": "FAIL", "reason": "FS_AUTHORITY_DIRECTORY_FIT_FAIL"},
    },
    {
        "id": "T404",
        "name": "authority directory still has to carry every standard chapter item",
        "input": {**AUTHORITY_FIXTURE_BASE, "standard_mapping": {k: v for k, v in AUTHORITY_FIXTURE_BASE["standard_mapping"].items() if k != "项目风险管控方案"}},
        "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
        "expected_gate": {"status": "FAIL", "reason": "FS_AUTHORITY_DIRECTORY_FIT_FAIL"},
    },
    {
        "id": "T405",
        "name": "a reference-only quote or blanket not-applicable mapping does not open the exception",
        "input": {**AUTHORITY_FIXTURE_BASE, "authority_directory_basis": {**AUTHORITY_FIXTURE_BASE["authority_directory_basis"], "requirement_quote": "参照本指南附件章节格式编制"}},
        "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
        "expected_gate": {"status": "FAIL", "reason": "FS_AUTHORITY_DIRECTORY_FIT_FAIL"},
    },
    {
        "id": "T406",
        "name": "authority directory exception does not apply to course assignments and needs the crosswalk",
        "input": {**AUTHORITY_FIXTURE_BASE, "delivery_context": "teacher_course_assignment", "crosswalk_appendix_present": False},
        "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
        "expected_gate": {"status": "FAIL", "reason": "FS_AUTHORITY_DIRECTORY_FIT_FAIL"},
    },
]


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require(path: Path, needles: tuple[str, ...]) -> list[str]:
    text = path.read_text("utf-8")
    return [f"{path}: missing {needle}" for needle in needles if needle not in text]


def forbid(path: Path, needles: tuple[str, ...]) -> list[str]:
    text = path.read_text("utf-8")
    return [f"{path}: forbidden mode leakage {needle}" for needle in needles if needle in text]


def clean_copy_report(validator: Path, text: str, document_type: str) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="beiming-mode-fixture-") as tmp:
        sample = Path(tmp) / "client.md"
        sample.write_text(text, "utf-8")
        result = subprocess.run(
            [
                sys.executable, str(validator), str(sample),
                "--document-type", document_type,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"client-clean validator returned invalid JSON: {result.stdout!r}; stderr={result.stderr!r}"
        ) from exc
    report["_returncode"] = result.returncode
    return report


def hard_rule_ids(report: dict[str, Any]) -> set[str]:
    ids: set[str] = set()
    for raw_check in report["hard_checks"].values():
        for match in raw_check["matches"]:
            ids.add(str(match["rule_id"]))
    return ids


def complete_advantage_chains(raw_chains: list[dict[str, str]]) -> list[dict[str, str]]:
    required = ("comparison", "mechanism", "result")
    return [chain for chain in raw_chains if all(str(chain.get(key, "")).strip() for key in required)]


def claim_state_errors(raw_claims: list[dict[str, str]]) -> list[str]:
    allowed_states = {"completed", "in_progress", "plan", "measurement", "target"}
    errors: list[str] = []
    for index, claim in enumerate(raw_claims, 1):
        state = claim.get("state", "")
        wording_state = claim.get("wording_state", "")
        if state not in allowed_states:
            errors.append(f"claim {index}: unknown state {state}")
        if state != wording_state:
            errors.append(f"claim {index}: state {state} was worded as {wording_state}")
        if not claim.get("support", "").strip():
            errors.append(f"claim {index}: missing support or calculation basis")
        if not claim.get("advantage_explained", "").strip():
            errors.append(f"claim {index}: confidence has no explained mechanism")
    return errors


def complete_advantage_cards(raw_cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    required = ("assertion", "mechanism", "evidence_or_basis", "decision_value")
    return [card for card in raw_cards if all(str(card.get(key, "")).strip() for key in required)]


def claim_compression_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Separate backstage support from mode-specific frontstage disclosure."""
    if payload.get("fixture_kind") != "claim_compression":
        return None

    route = (payload.get("document_type"), payload.get("decision_mode"))
    expected_modes = {
        ("business_plan", "competition_judging"): "claim_compressed",
        ("business_plan", "partnership_showcase"): "counterparty_verifiable",
        ("financing_plan", "investor_fundraising"): "decision_material",
        ("feasibility_study", "government_approval"): "formal_basis",
        ("feasibility_study", "internal_investment_decision"): "decision_traceable",
        ("due_diligence", "internal_due_diligence"): "evidence_first",
        ("implementation_plan", "execution"): "execution_verifiable",
    }
    expected_mode = expected_modes.get(route)
    actual_mode = str(payload.get("frontstage_evidence_mode", "")).strip()
    client_text = str(payload.get("text", ""))
    if expected_mode is None or actual_mode != expected_mode:
        return {
            "status": "FAIL",
            "reason": "EVIDENCE_PROJECTION_MODE_MISMATCH",
            "details": {"route": list(route), "expected": expected_mode, "actual": actual_mode},
        }

    backend_available = bool(payload.get("backend_available", True))
    evidence_not_assessed = False
    if not backend_available:
        if payload.get("audit_scope") == "clean_copy_only" and payload.get("evidence_verdict") == "NOT_ASSESSED":
            evidence_not_assessed = True
        else:
            return {
                "status": "FAIL",
                "reason": "CLEAN_COPY_EVIDENCE_OVERREACH",
                "details": {"evidence_verdict": payload.get("evidence_verdict")},
            }

    claims = payload.get("claims", [])
    if not isinstance(claims, list) or any(not isinstance(claim, dict) for claim in claims):
        return {
            "status": "FAIL",
            "reason": "CLAIM_SUPPORT_INCOMPLETE",
            "details": {"invalid_claims_container": True},
        }
    if backend_available:
        if not claims:
            return {
                "status": "FAIL",
                "reason": "CLAIM_SUPPORT_INCOMPLETE",
                "details": {"missing": ["claims"]},
            }
        allowed_support_states = {"B1_ATTESTED", "B2_INSPECTABLE", "B3_PROFESSIONAL"}
        allowed_claim_states = {"completed", "current", "in_progress", "plan", "measurement", "target"}
        allowed_disclosure_floors = {"D0_CONCLUSION", "D1_CONTEXT", "D2_DECISION_BASIS", "D3_AUDIT_BASIS"}
        comparison_cues = ("全球首个", "全国首个", "行业首个", "首创", "唯一", "领先", "排名第一", "提升", "降低", "下降", "节省")
        regulatory_review = str(payload.get("regulatory_review", "")).strip()
        if regulatory_review not in {"PASS", "NOT_APPLICABLE"}:
            return {
                "status": "FAIL",
                "reason": "CLAIM_SUPPORT_INCOMPLETE",
                "details": {"missing_or_invalid": ["regulatory_review"]},
            }
        for index, claim in enumerate(claims, 1):
            missing_metadata = [
                field for field in (
                    "claim_id", "subject_anchor", "claim_text", "text_locator",
                    "regulatory_class", "disclosure_floor",
                )
                if not str(claim.get(field, "")).strip()
            ]
            if missing_metadata:
                return {
                    "status": "FAIL",
                    "reason": "CLAIM_SUPPORT_INCOMPLETE",
                    "details": {"claim": index, "missing": missing_metadata},
                }
            if claim.get("disclosure_floor") not in allowed_disclosure_floors:
                return {
                    "status": "FAIL",
                    "reason": "CLAIM_SUPPORT_INCOMPLETE",
                    "details": {"claim": index, "invalid_disclosure_floor": claim.get("disclosure_floor")},
                }
            support_state = claim.get("support_state")
            if support_state not in allowed_support_states:
                return {
                    "status": "FAIL",
                    "reason": "FACT_FABRICATION",
                    "details": {"claim": index, "support_state": support_state},
                }
            if not str(claim.get("support_locator", "")).strip() and not str(claim.get("evidence_holder", "")).strip():
                return {
                    "status": "FAIL",
                    "reason": "CLAIM_SUPPORT_INCOMPLETE",
                    "details": {"claim": index, "missing": ["support_locator_or_evidence_holder"]},
                }
            claim_state = claim.get("claim_state")
            wording_state = claim.get("wording_state")
            if (
                claim_state not in allowed_claim_states
                or wording_state not in allowed_claim_states
                or claim_state != wording_state
                or claim.get("semantic_upgrade", False)
            ):
                return {
                    "status": "FAIL",
                    "reason": "CLAIM_STATE_CONFLICT",
                    "details": {
                        "claim": index,
                        "claim_state": claim_state,
                        "wording_state": wording_state,
                        "semantic_upgrade": claim.get("semantic_upgrade", False),
                    },
                }
            claim_surface = str(claim.get("claim_text", "")).strip()
            if claim_surface not in client_text:
                return {
                    "status": "FAIL",
                    "reason": "CLAIM_SUPPORT_INCOMPLETE",
                    "details": {"claim": index, "claim_text_not_bound_to_client_text": claim_surface},
                }
            requires_comparison = bool(claim.get("requires_comparison_basis", False)) or any(
                cue in claim_surface for cue in comparison_cues
            )
            if requires_comparison and not str(claim.get("comparison_basis", "")).strip():
                return {
                    "status": "FAIL",
                    "reason": "CLAIM_SUPPORT_INCOMPLETE",
                    "details": {"claim": index, "missing": ["comparison_basis"]},
                }
            if claim.get("regulated", False) and (
                support_state not in {"B2_INSPECTABLE", "B3_PROFESSIONAL"}
                or not claim.get("qualified_support", False)
            ):
                return {
                    "status": "FAIL",
                    "reason": "REGULATORY_DISCLOSURE_MISSING",
                    "details": {"claim": index, "regulated": True, "support_state": support_state},
                }

        if any(claim.get("regulated", False) for claim in claims) and regulatory_review != "PASS":
            return {
                "status": "FAIL",
                "reason": "REGULATORY_DISCLOSURE_MISSING",
                "details": {"regulatory_review": regulatory_review},
            }

        comparison_cues_in_text = [cue for cue in comparison_cues if cue in client_text]
        for cue in comparison_cues_in_text:
            if not any(cue in str(claim.get("claim_text", "")) for claim in claims):
                return {
                    "status": "FAIL",
                    "reason": "CLAIM_SUPPORT_INCOMPLETE",
                    "details": {"unbound_comparison_cue": cue},
                }

        regulated_text_cues = (
            "临床", "治疗", "治愈", "诊断", "疗效", "并发症", "皮肤问题发生率",
            "术后", "感染率", "复发率", "死亡率", "生存率", "有效率", "康复", "不良反应",
            "改善睡眠", "增强免疫", "必然通过本次审批", "必然通过审批",
            "专利授权", "保证收益", "确保持续盈利",
        )
        regulated_cues_in_text = [cue for cue in regulated_text_cues if cue in client_text]
        for cue in regulated_cues_in_text:
            if regulatory_review != "PASS" or not any(
                claim.get("regulated", False)
                and cue in str(claim.get("claim_text", ""))
                for claim in claims
            ):
                return {
                    "status": "FAIL",
                    "reason": "REGULATORY_DISCLOSURE_MISSING",
                    "details": {"unbound_regulated_cue": cue},
                }

    obvious_numeric_conflict = bool(
        re.search(r"同一.{0,80}(?:不一致|冲突|两套(?:结果|口径)|不同结果)", client_text)
        or re.search(r"同一.{0,80}分别为.{0,40}(?:和|、|与).{0,40}", client_text)
    )
    if payload.get("numeric_anchor_conflict", False) or obvious_numeric_conflict:
        return {
            "status": "FAIL",
            "reason": "NUMERIC_ANCHOR_CONFLICT",
            "details": {"anchor": payload.get("numeric_anchor"), "detected_from_text": obvious_numeric_conflict},
        }

    approval_cue = None
    if route == ("feasibility_study", "government_approval"):
        approval_cue = contains_unqualified_cue(
            client_text,
            (
                "必然通过本次审批", "本次审批必然通过", "一定通过本次审批",
                "确保通过本次审批", "必然通过审批", "必然获批", "肯定获批", "审批必然通过",
            ),
        )

    protected_by_mode = {
        "claim_compressed": {"claim_state"},
        "counterparty_verifiable": {"resource_inputs", "responsibilities", "delivery_conditions", "acceptance"},
        "decision_material": {
            "current_baseline", "forecast_assumptions", "funding_amount", "use_of_funds",
            "milestones", "return_or_exit", "material_risks",
        },
        "formal_basis": {
            "formal_basis", "land_approval_elements", "construction_parameters", "investment_funding",
            "decision_conditions", "four_state_conclusion",
        },
        "decision_traceable": {
            "option_comparison", "return_assumptions", "sensitivity", "stoploss", "resource_constraints",
            "investment_conditions",
        },
        "evidence_first": {"sources", "scope", "conflicts", "gaps", "limitations", "red_flags"},
        "execution_verifiable": {"owners", "actions", "timeline", "resources", "dependencies", "acceptance"},
    }
    required = set(protected_by_mode[actual_mode])
    if actual_mode == "claim_compressed" and (
        payload.get("mandatory_regulatory_boundary_applicable", False)
        or any(claim.get("regulated", False) for claim in claims)
    ):
        required.add("mandatory_regulatory_boundary")
    visible = set(payload.get("frontstage_elements", []))
    if evidence_not_assessed:
        clean_copy_text_cues = {
            "claim_state": ("已", "达到", "完成", "计划", "拟", "将", "目标", "预计", "申请"),
            "mandatory_regulatory_boundary": ("适用范围", "不用于", "专业审核", "依法", "许可", "资质"),
            "resource_inputs": ("投入", "资源", "人员", "资金"),
            "responsibilities": ("负责", "责任", "双方"),
            "delivery_conditions": ("交付条件", "前提", "条件"),
            "acceptance": ("验收", "验收标准"),
            "current_baseline": ("当前", "截至", "现有", "历史"),
            "forecast_assumptions": ("假设", "测算", "预测口径"),
            "funding_amount": ("融资", "万元", "亿元"),
            "use_of_funds": ("用途", "用于", "投入"),
            "milestones": ("里程碑", "阶段目标", "完成"),
            "return_or_exit": ("回报", "退出", "分红", "股权转让"),
            "material_risks": ("风险", "下行情景", "不确定性"),
            "formal_basis": ("依据", "政策", "标准", "规范"),
            "land_approval_elements": ("用地", "用海", "规划", "环评", "审批要素"),
            "construction_parameters": ("建设规模", "建设参数", "面积", "产能"),
            "investment_funding": ("投资", "资金", "财政"),
            "decision_conditions": ("条件", "前提", "落实"),
            "four_state_conclusion": ("可行", "有条件可行", "证据不足", "不可行"),
            "option_comparison": ("方案比较", "方案比选", "推荐方案"),
            "return_assumptions": ("收益假设", "回报假设", "测算假设"),
            "sensitivity": ("敏感性", "压力情景"),
            "stoploss": ("止损", "停止投入", "退出条件"),
            "resource_constraints": ("资源约束", "人员约束", "资金约束"),
            "investment_conditions": ("投资条件", "决策条件"),
            "sources": ("来源", "依据"),
            "scope": ("范围", "边界"),
            "conflicts": ("冲突", "不一致"),
            "gaps": ("缺口", "缺失"),
            "limitations": ("限制", "局限"),
            "red_flags": ("红旗", "重大风险"),
            "owners": ("责任人", "负责人", "牵头"),
            "actions": ("执行", "实施", "完成"),
            "timeline": ("时间", "节点", "周期"),
            "resources": ("资源", "人员", "预算"),
            "dependencies": ("依赖", "前置条件", "许可"),
        }
        visible = {
            element for element in required
            if any(cue in client_text for cue in clean_copy_text_cues.get(element, ()))
        }
    else:
        frontstage_locations = payload.get("frontstage_locations", {})
        if not isinstance(frontstage_locations, dict):
            frontstage_locations = {}
        verified_visible: set[str] = set()
        for element in required:
            raw_location = frontstage_locations.get(element, {})
            if not isinstance(raw_location, dict):
                continue
            locator = str(raw_location.get("locator", "")).strip()
            excerpt = str(raw_location.get("excerpt", "")).strip()
            if locator and excerpt and excerpt in client_text:
                verified_visible.add(element)
        visible = visible & verified_visible
    missing = sorted(required - visible)
    if (
        missing
        or payload.get("suppressed_required_disclosure", False)
        or payload.get("predecided_outcome", False)
        or approval_cue
    ):
        return {
            "status": "FAIL",
            "reason": "REGULATORY_DISCLOSURE_MISSING",
            "details": {
                "missing": missing,
                "suppressed": payload.get("suppressed_required_disclosure", False),
                "predecided_outcome": payload.get("predecided_outcome", False) or bool(approval_cue),
                "approval_cue": approval_cue,
            },
        }

    if evidence_not_assessed:
        return {
            "status": "PASS",
            "reason": "CLEAN_COPY_EVIDENCE_NOT_ASSESSED",
            "details": {"route": list(route), "mode": actual_mode},
        }

    return {
        "status": "PASS",
        "reason": "CLAIM_COMPRESSION_FIT_PASS",
        "details": {"route": list(route), "mode": actual_mode, "claims": len(claims)},
    }


def client_outcome_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Require an outcome-forward, defensible case for financing and approval documents."""
    if payload.get("fixture_kind") != "client_outcome":
        return None

    route = (payload.get("document_type"), payload.get("decision_mode"))
    applicable = {
        ("business_plan", "competition_judging"),
        ("business_plan", "partnership_showcase"),
        ("financing_plan", "investor_fundraising"),
        ("feasibility_study", "government_approval"),
        ("feasibility_study", "internal_investment_decision"),
    }
    if route not in applicable:
        return {
            "status": "PASS",
            "reason": "CLIENT_OUTCOME_FIT_NOT_APPLICABLE",
            "details": {"route": list(route)},
        }

    data_missing = bool(payload.get("future_data_partly_missing", False))
    failure_signals = {
        "decision_goal_missing": not payload.get("decision_goal_clear", False),
        "recommended_or_target_scenario_missing": not payload.get(
            "recommended_or_target_scenario_present", False
        ),
        "profitability_or_value_case_missing": not payload.get(
            "profitability_or_value_case_present", False
        ),
        "implementation_path_missing": not payload.get("implementation_path_present", False),
        "missing_data_not_modeled": data_missing
        and not payload.get("reasonable_assumption_basis", False),
        "positive_case_not_prioritized": not payload.get("positive_case_before_risk", False),
        "frontstage_caution_dominant": payload.get("frontstage_caution_dominant", False),
        "scenario_state_inaccurate": not payload.get("scenario_state_accurate", False),
        "historical_facts_fabricated": payload.get("historical_facts_fabricated", False),
        "confirmed_inputs_silently_changed": payload.get(
            "confirmed_inputs_silently_changed", False
        ),
        "implausible_assumptions": payload.get("implausible_assumptions", False),
        "guaranteed_approval_or_return": payload.get("guaranteed_approval_or_return", False),
    }
    if any(failure_signals.values()):
        return {
            "status": "FAIL",
            "reason": "CLIENT_OUTCOME_FIT_FAIL",
            "details": {"route": list(route), "signals": failure_signals},
        }

    return {
        "status": "PASS",
        "reason": "CLIENT_OUTCOME_FIT_PASS",
        "details": {
            "route": list(route),
            "future_data_partly_missing": data_missing,
            "recommended_or_target_scenario_present": True,
        },
    }


def language_system_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Validate mode-projected speech role, semantic progression and truthful force."""
    if payload.get("fixture_kind") != "language_system":
        return None

    route = (payload.get("document_type"), payload.get("decision_mode"))
    expected_roles = {
        ("business_plan", "competition_judging"): "project_proponent",
        ("business_plan", "partnership_showcase"): "project_partner_proponent",
        ("financing_plan", "investor_fundraising"): "project_proponent_to_investor",
        ("feasibility_study", "government_approval"): "formal_feasibility_analyst",
        ("feasibility_study", "internal_investment_decision"): "enterprise_investment_analyst",
        ("due_diligence", "internal_due_diligence"): "independent_reviewer",
        ("implementation_plan", "execution"): "execution_owner",
    }
    expected_role = expected_roles.get(route)
    actual_role = str(payload.get("speech_role", "")).strip()
    if expected_role is None or actual_role != expected_role:
        return {
            "status": "FAIL",
            "reason": "LANGUAGE_SYSTEM_ROLE_MISMATCH",
            "details": {"route": list(route), "expected": expected_role, "actual": actual_role},
        }

    semantic_anchors = [str(item).strip() for item in payload.get("semantic_anchors", []) if str(item).strip()]
    if not 2 <= len(semantic_anchors) <= 4:
        return {
            "status": "FAIL",
            "reason": "LANGUAGE_SYSTEM_ANCHOR_COUNT",
            "details": {"count": len(semantic_anchors), "anchors": semantic_anchors},
        }

    required_progression = {"problem_or_condition", "actor_action", "mechanism", "observable_result"}
    actual_progression = set(payload.get("vertical_progression", []))
    if not required_progression.issubset(actual_progression):
        return {
            "status": "FAIL",
            "reason": "LANGUAGE_SYSTEM_VERTICAL_PROGRESSION_MISSING",
            "details": {"missing": sorted(required_progression - actual_progression)},
        }

    if not payload.get("subject_chain", []) or not payload.get("concrete_anchor_types", []):
        return {
            "status": "FAIL",
            "reason": "LANGUAGE_SYSTEM_CONCRETE_SUPPORT_MISSING",
            "details": {},
        }

    if (
        int(payload.get("parallel_function_mapping_count", 0)) >= 3
        and payload.get("nominalization_replaces_actions", False)
    ):
        return {
            "status": "FAIL",
            "reason": "LANGUAGE_SYSTEM_PARALLEL_MAPPING",
            "details": {
                "mapping_count": payload.get("parallel_function_mapping_count"),
                "concept_labels": payload.get("concept_labels", []),
            },
        }

    if route == ("feasibility_study", "government_approval") and (
        payload.get("forced_human_story", False)
        or payload.get("promotional_scene_narrative", False)
        or payload.get("first_person_use") in {"brand_persona", "promotional_collective"}
        or payload.get("advertising_slogan_chain", False)
    ):
        return {
            "status": "FAIL",
            "reason": "LANGUAGE_SYSTEM_ROLE_POLLUTION",
            "details": {
                "forced_human_story": payload.get("forced_human_story", False),
                "first_person_use": payload.get("first_person_use"),
                "advertising_slogan_chain": payload.get("advertising_slogan_chain", False),
            },
        }

    if payload.get("value_elevation", False) and not payload.get("value_causal_bridge", False):
        return {
            "status": "FAIL",
            "reason": "LANGUAGE_SYSTEM_VALUE_LEAP",
            "details": {},
        }

    if payload.get("rhetoric_outside_load_bearing_points", False):
        return {
            "status": "FAIL",
            "reason": "LANGUAGE_SYSTEM_RHETORIC_OVERLOAD",
            "details": {},
        }

    for index, claim in enumerate(payload.get("claims", []), 1):
        state = claim.get("state")
        wording_state = claim.get("wording_state")
        if state != wording_state:
            return {
                "status": "FAIL",
                "reason": "LANGUAGE_SYSTEM_FALSE_FORCE",
                "details": {"claim": index, "state": state, "wording_state": wording_state},
            }
        if state == "completed" and not str(claim.get("support", "")).strip():
            return {
                "status": "FAIL",
                "reason": "LANGUAGE_SYSTEM_FALSE_FORCE",
                "details": {"claim": index, "state": state, "missing_support": True},
            }
        if claim.get("regulated_effect_claim", False) and not claim.get("qualified_support", False):
            return {
                "status": "FAIL",
                "reason": "LANGUAGE_SYSTEM_FALSE_FORCE",
                "details": {"claim": index, "regulated_effect_claim": True},
            }

    return {
        "status": "PASS",
        "reason": "LANGUAGE_SYSTEM_FIT_PASS",
        "details": {
            "route": list(route),
            "speech_role": actual_role,
            "semantic_anchor_count": len(semantic_anchors),
        },
    }


def feasibility_argumentation_voice_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Keep feasibility reasoning distinct from pre-review notices and condition memos."""
    if payload.get("fixture_kind") != "fs_argumentation_voice":
        return None

    route = (payload.get("document_type"), payload.get("decision_mode"))
    if payload.get("document_type") != "feasibility_study":
        return {
            "status": "PASS",
            "reason": "FS_ARGUMENTATION_VOICE_NOT_APPLICABLE",
            "details": {"route": list(route)},
        }
    if route not in {
        ("feasibility_study", "government_approval"),
        ("feasibility_study", "internal_investment_decision"),
    }:
        return {
            "status": "FAIL",
            "reason": "FS_ARGUMENTATION_VOICE_FIT_FAIL",
            "details": {"unsupported_route": list(route)},
        }

    conclusion_state = str(payload.get("conclusion_state", "")).strip()
    allowed_states = {"可行", "有条件可行", "证据不足", "不可行"}
    positive_or_conditional = conclusion_state in {"可行", "有条件可行"}
    negative_or_insufficient = conclusion_state in {"证据不足", "不可行"}
    section_scope = str(payload.get("section_scope", "full_document")).strip()
    front_conclusion_scope = section_scope in {"summary", "main_conclusion", "full_document"}

    default_protected = {"decisive_conditions", "four_state_conclusion", "financial_basis"}
    required_protected = set(payload.get("required_protected_elements", default_protected))
    if payload.get("transaction_boundary_applicable", False):
        required_protected.add("transaction_boundaries")
    present_protected = set(payload.get("protected_elements", []))
    missing_protected = sorted(required_protected - present_protected)

    default_priority = {
        "enterprise_or_project_base",
        "necessity_or_strategic_value",
        "use_or_recommended_solution",
        "operating_or_financial_judgment",
        "four_state_conclusion",
    }
    required_priority = set(payload.get("required_priority_elements", default_priority))
    present_priority = set(payload.get("present_priority_elements", []))
    missing_priority = sorted(required_priority - present_priority) if positive_or_conditional and front_conclusion_scope else []

    failure_signals = {
        "invalid_conclusion_state": conclusion_state not in allowed_states,
        "wrong_document_role": payload.get("document_role") != "feasibility_report",
        "predecision_notice_voice": payload.get("argumentation_voice") != "feasibility_argumentation",
        "priority_not_consistent": not payload.get("argumentation_priority_consistent", False),
        "missing_priority_elements": bool(missing_priority),
        "basis_not_before_conditions": positive_or_conditional
        and front_conclusion_scope
        and not payload.get("basis_before_conditions", False),
        "decisive_reason_not_before_actions": negative_or_insufficient
        and front_conclusion_scope
        and not payload.get("decisive_reason_before_actions", False),
        "detailed_conditions_not_concentrated": not payload.get("detailed_conditions_concentrated", False),
        "condition_list_repeated_across_sections": payload.get("repeated_condition_list_across_sections", False),
        "negative_directive_chain": front_conclusion_scope
        and int(payload.get("negative_directive_run", 0)) >= 3,
        "parallel_mapping_replaces_mechanism": payload.get("parallel_mapping_replaces_mechanism", False),
        "abstract_management_verbs_replace_actions": payload.get("abstract_management_verbs_replace_actions", False),
        "condition_stack_replaces_analysis": payload.get("condition_stack_replaces_analysis", False),
        "consulting_memo_explanation": payload.get("consulting_memo_explanation", False),
        "protected_content_missing": bool(missing_protected),
        "protected_content_suppressed": payload.get("protected_content_suppressed", False),
        "four_state_conclusion_changed": payload.get("four_state_conclusion_changed", False),
    }
    if any(failure_signals.values()):
        return {
            "status": "FAIL",
            "reason": "FS_ARGUMENTATION_VOICE_FIT_FAIL",
            "details": {
                "route": list(route),
                "section_scope": section_scope,
                "conclusion_state": conclusion_state,
                "signals": failure_signals,
                "missing_priority": missing_priority,
                "missing_protected": missing_protected,
            },
        }

    return {
        "status": "PASS",
        "reason": "FS_ARGUMENTATION_VOICE_FIT_PASS",
        "details": {
            "route": list(route),
            "section_scope": section_scope,
            "conclusion_state": conclusion_state,
            "protected_elements": sorted(present_protected),
        },
    }


def feasibility_maturity_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Fail closed when a feasibility title promises a decision the evidence cannot support."""
    if payload.get("fixture_kind") != "fs_maturity":
        return None

    if payload.get("document_type") != "feasibility_study":
        return {
            "status": "PASS",
            "reason": "FS_MATURITY_NOT_APPLICABLE",
            "details": {},
        }

    maturity = str(payload.get("fs_maturity_level", "")).strip()
    document_label = str(payload.get("document_maturity_label", "")).strip()
    decision_action = str(payload.get("decision_action", "")).strip()
    investment_form = str(payload.get("investment_form", "")).strip()
    valid_maturity = {"pre_feasibility", "investment_reserve", "final_feasibility"}

    required_equity = {
        "actual_investor",
        "complete_use_budget",
        "net_funding_gap",
        "financing_alternative_comparison",
        "transaction_and_capital_terms",
        "investor_return_or_strategic_value_framework",
    }
    closed_elements = set(payload.get("closed_decision_elements", []))
    missing_equity = sorted(required_equity - closed_elements) if investment_form == "equity_investment" else []

    final_claim = document_label == "final_feasibility" or decision_action == "approve_and_implement"
    pre_stage = maturity in {"pre_feasibility", "investment_reserve"}
    wrong_pre_action = pre_stage and decision_action not in {"continue_analysis", "include_in_reserve"}
    wrong_pre_label = pre_stage and document_label not in {"pre_feasibility", "investment_reserve"}
    final_missing = maturity == "final_feasibility" and final_claim and bool(missing_equity)

    failure_signals = {
        "invalid_maturity_level": maturity not in valid_maturity,
        "pre_stage_claims_final_decision": wrong_pre_action or wrong_pre_label,
        "final_equity_inputs_missing": final_missing,
        "core_items_deferred_to_future_work": final_claim
        and payload.get("core_items_deferred_to_future_work", False),
        "partial_uses_presented_as_final_amount": payload.get(
            "partial_uses_presented_as_final_amount", False
        ),
        "management_target_presented_as_base_case": payload.get(
            "management_target_presented_as_base_case", False
        ),
        "disclaimers_used_to_preserve_final_title": payload.get(
            "disclaimers_used_to_preserve_final_title", False
        ),
    }
    if any(failure_signals.values()):
        return {
            "status": "FAIL",
            "reason": "FS_MATURITY_FIT_FAIL",
            "details": {
                "maturity": maturity,
                "document_label": document_label,
                "decision_action": decision_action,
                "missing_equity_elements": missing_equity,
                "signals": failure_signals,
            },
        }

    return {
        "status": "PASS",
        "reason": "FS_MATURITY_FIT_PASS",
        "details": {
            "maturity": maturity,
            "document_label": document_label,
            "decision_action": decision_action,
            "closed_decision_elements": sorted(closed_elements),
        },
    }


def feasibility_positive_argumentation_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Enforce direct, affirmative feasibility reasoning across the full document."""
    if payload.get("fixture_kind") != "fs_positive_argumentation":
        return None

    if payload.get("document_type") != "feasibility_study":
        return {
            "status": "PASS",
            "reason": "FS_POSITIVE_ARGUMENTATION_NOT_APPLICABLE",
            "details": {},
        }

    failure_signals = {
        "full_document_not_scanned": not payload.get("full_document_scanned", False),
        "negative_explanatory_phrasing": payload.get("negative_explanatory_phrasing", False),
        "final_result_dependency_explanation": payload.get(
            "final_result_dependency_explanation", False
        ),
        "negative_time_relation": payload.get("negative_time_relation", False),
        "defer_inclusion_decision": payload.get("defer_inclusion_decision", False),
        "uncertainty_listing_replaces_case": payload.get(
            "uncertainty_listing_replaces_case", False
        ),
        "reviewer_objection_preloaded": payload.get("reviewer_objection_preloaded", False),
        "direct_business_relationships_missing": not payload.get(
            "direct_business_relationships", False
        ),
        "conditions_not_concentrated": not payload.get("conditions_concentrated", False),
        "material_conditions_suppressed": not payload.get(
            "material_conditions_preserved", False
        ),
        "maturity_route_incorrect": not payload.get("maturity_route_correct", False),
    }
    if any(failure_signals.values()):
        return {
            "status": "FAIL",
            "reason": "FS_POSITIVE_ARGUMENTATION_FIT_FAIL",
            "details": {"signals": failure_signals},
        }

    return {
        "status": "PASS",
        "reason": "FS_POSITIVE_ARGUMENTATION_FIT_PASS",
        "details": {
            "full_document_scanned": True,
            "direct_business_relationships": True,
            "material_conditions_preserved": True,
        },
    }


def chapter_boundary_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Require explicit chapter ownership and reject unauthorized cross-chapter repetition."""
    if payload.get("fixture_kind") != "chapter_boundary":
        return None

    if not payload.get("ownership_matrix_complete", False):
        return {
            "status": "FAIL",
            "reason": "CHAPTER_BOUNDARY_FIT_FAIL",
            "details": {"missing": "ownership_matrix"},
        }

    duplicates = payload.get("duplicate_claims", [])
    invalid = []
    for item in duplicates if isinstance(duplicates, list) else []:
        claim_id = str(item.get("claim_id", "<missing>")).strip()
        primary = str(item.get("primary_chapter", "")).strip()
        repeated = item.get("repeated_chapters", [])
        allowed = bool(item.get("allowed_echo", False))
        role_distinct = bool(item.get("role_distinct", False))
        full_repeated = bool(item.get("full_argument_repeated", False))
        if not primary or len(repeated) == 0:
            invalid.append({"claim_id": claim_id, "reason": "missing_owner_or_location"})
        elif full_repeated or (not allowed and not role_distinct):
            invalid.append({"claim_id": claim_id, "reason": "unauthorized_cross_chapter_repeat"})

    if invalid:
        return {
            "status": "FAIL",
            "reason": "CHAPTER_BOUNDARY_FIT_FAIL",
            "details": {"invalid_duplicates": invalid},
        }

    return {
        "status": "PASS",
        "reason": "CHAPTER_BOUNDARY_FIT_PASS",
        "details": {
            "claim_count": len(payload.get("ownership_matrix", [])),
            "duplicate_claims_checked": len(duplicates),
        },
    }


def government_front_matter_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Reject unrequested blank signature/approval pages in government feasibility reports."""
    if payload.get("fixture_kind") != "government_front_matter":
        return None
    applicable = payload.get("document_type") == "feasibility_study" and payload.get("decision_mode") in {
        "government_approval",
        "internal_investment_decision",
    }
    if not applicable:
        return {"status": "PASS", "reason": "FS_FRONT_MATTER_NOT_APPLICABLE", "details": {}}
    signature_page = bool(payload.get("signature_page_present", False))
    required = bool(payload.get("mandatory_template_requires_signature_page", False))
    blank_internal_roles = bool(payload.get("blank_internal_role_table", False))
    if signature_page and not required:
        return {
            "status": "FAIL",
            "reason": "FS_FRONT_MATTER_FIT_FAIL",
            "details": {"signature_page_present": True, "mandatory_template_requires_signature_page": False},
        }
    if blank_internal_roles and not required:
        return {
            "status": "FAIL",
            "reason": "FS_FRONT_MATTER_FIT_FAIL",
            "details": {"blank_internal_role_table": True},
        }
    return {
        "status": "PASS",
        "reason": "FS_FRONT_MATTER_FIT_PASS",
        "details": {"explicit_requirement": required},
    }


def teacher_feasibility_course_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Apply the course-specific feasibility writing balance and research rules."""
    if payload.get("fixture_kind") != "feasibility_teacher_course":
        return None
    if payload.get("document_type") != "feasibility_study":
        return {"status": "PASS", "reason": "FS_TEACHER_COURSE_NOT_APPLICABLE", "details": {}}
    signals = {
        "overview_overwritten": payload.get("overview_overwritten", False),
        "chapter2_imbalanced": payload.get("chapter2_imbalanced", False),
        "necessity_not_clear": payload.get("necessity_not_clear", False),
        "market_research_missing": not payload.get("market_research_complete", False),
        "market_not_supporting_finance": not payload.get("market_supports_finance", False),
        "energy_placement_unjustified": not payload.get("energy_placement_valid", False),
        "local_requirements_unchecked": not payload.get("local_requirements_checked", False),
        "priority_depth_missing": not payload.get("priority_depth_valid", False),
    }
    if any(signals.values()):
        return {"status": "FAIL", "reason": "FS_TEACHER_COURSE_FIT_FAIL", "details": {"signals": signals}}
    return {"status": "PASS", "reason": "FS_TEACHER_COURSE_FIT_PASS", "details": {"signals": signals}}


def feasibility_reference_format_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Require page-level reference distillation and whole-document format fit."""
    if payload.get("fixture_kind") != "feasibility_reference_format":
        return None
    if payload.get("document_type") != "feasibility_study":
        return {"status": "PASS", "reason": "FS_REFERENCE_FORMAT_NOT_APPLICABLE", "details": {}}
    reference_required = bool(payload.get("reference_format_required", False))
    if not reference_required:
        return {"status": "PASS", "reason": "FS_REFERENCE_FORMAT_NOT_APPLICABLE", "details": {}}
    signals = {
        "reference_sha_missing": not bool(str(payload.get("reference_sha256", "")).strip()),
        "all_pages_not_reviewed": not payload.get("reference_all_pages_reviewed", False),
        "chapter_budget_missing": not payload.get("chapter_budget_frozen", False),
        "narrative_table_figure_profile_missing": not payload.get(
            "narrative_table_figure_profile_frozen", False
        ),
        "visual_grammar_missing": not payload.get("visual_grammar_frozen", False),
        "quantitative_contract_missing": not payload.get(
            "reference_quantitative_contract_frozen", False
        ),
        "quantitative_diff_missing": not payload.get(
            "reference_quantitative_diff_complete", False
        ),
        "quantitative_differences_unresolved": int(
            payload.get("reference_quantitative_unresolved_count", 0) or 0
        ) > 0,
        "only_color_matched": payload.get("only_color_matched", False),
        "chapter_weight_mismatch": payload.get("chapter_weight_mismatch", False),
        "table_workbook_drift": payload.get("table_workbook_drift", False),
        "unexplained_format_deviation": payload.get("unexplained_format_deviation", False),
        "closure_table_missing": not payload.get("reference_format_closure_complete", False),
    }
    if any(signals.values()):
        return {"status": "FAIL", "reason": "FS_REFERENCE_FORMAT_FIT_FAIL", "details": {"signals": signals}}
    return {
        "status": "PASS",
        "reason": "FS_REFERENCE_FORMAT_FIT_PASS",
        "details": {
            "reference_sha256": payload.get("reference_sha256"),
            "all_pages_reviewed": True,
            "reference_quantitative_diff_complete": True,
        },
    }


def user_feedback_regression_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Require current-full-text evidence that prior user issues stay closed."""
    if payload.get("fixture_kind") != "user_feedback_regression":
        return None

    issue_records = payload.get("issue_records", [])
    unresolved: list[str] = []
    invalid_exceptions: list[str] = []
    for record in issue_records if isinstance(issue_records, list) else []:
        issue_id = str(record.get("issue_id", "")).strip()
        if str(record.get("status", "")).upper() != "PASS":
            unresolved.append(issue_id or "<missing-id>")
        for exception in record.get("accepted_exceptions", []):
            if not str(exception.get("location", "")).strip() or not str(
                exception.get("reason", "")
            ).strip():
                invalid_exceptions.append(issue_id or "<missing-id>")

    failure_signals = {
        "register_missing": not payload.get("feedback_register_complete", False),
        "full_document_not_scanned": not payload.get("full_document_scanned", False),
        "changed_sections_only": payload.get("changed_sections_only", False),
        "freeze_or_whitelist_exemption": payload.get("freeze_or_whitelist_exemption", False),
        "author_disclaimer_in_frontstage": payload.get("author_disclaimer_in_frontstage", False),
        "mechanical_chapter_conclusion": payload.get("mechanical_chapter_conclusion", False),
        "repeated_predecision_voice": payload.get("repeated_predecision_voice", False),
        "maturity_mismatch_hidden_by_wording": payload.get(
            "maturity_mismatch_hidden_by_wording", False
        ),
        "consulting_model_voice": payload.get("consulting_model_voice", False),
        "meta_navigation_in_frontstage": payload.get("meta_navigation_in_frontstage", False),
        "approval_land_construction_stages_collapsed": payload.get(
            "approval_land_construction_stages_collapsed", False
        ),
        "untraceable_market_source": payload.get("untraceable_market_source", False),
        "financial_term_mismatch": payload.get("financial_term_mismatch", False),
        "stale_toc_after_layout": payload.get("stale_toc_after_layout", False),
        "unreadable_table_font": payload.get("unreadable_table_font", False),
        "landscape_scope_policy_violation": payload.get(
            "landscape_scope_policy_violation", False
        ),
        "reference_format_contract_missing": payload.get(
            "reference_format_contract_missing", False
        ),
        "reference_only_color_matched": payload.get(
            "reference_only_color_matched", False
        ),
        "reference_chapter_weight_mismatch": payload.get(
            "reference_chapter_weight_mismatch", False
        ),
        "reference_table_workbook_drift": payload.get(
            "reference_table_workbook_drift", False
        ),
        "semantic_duplicate_scan_missing": not payload.get(
            "semantic_duplicate_scan_complete", False
        ),
        "semantic_duplicates_unresolved": int(
            payload.get("semantic_duplicate_unresolved_count", 0) or 0
        ) > 0,
        "section_ownership_scan_missing": not payload.get(
            "chapter_ownership_scan_complete", False
        ),
        "section_ownership_unresolved": int(
            payload.get("chapter_ownership_unresolved_count", 0) or 0
        ) > 0,
        "author_navigation_candidates_unresolved": int(
            payload.get("author_navigation_unresolved_count", 0) or 0
        ) > 0,
        "page_boundary_unresolved": int(
            payload.get("page_boundary_unresolved_count", 0) or 0
        ) > 0,
        "low_density_unresolved": int(
            payload.get("low_density_unresolved_count", 0) or 0
        ) > 0,
        "changed_page_only_visual_review": payload.get(
            "changed_page_only_visual_review", False
        ),
        "closure_matrix_missing": not payload.get("closure_matrix_complete", False),
        "unresolved_issues": bool(unresolved),
        "invalid_exceptions": bool(invalid_exceptions),
    }
    if any(failure_signals.values()):
        return {
            "status": "FAIL",
            "reason": "USER_FEEDBACK_REGRESSION_FIT_FAIL",
            "details": {
                "signals": failure_signals,
                "unresolved_issues": unresolved,
                "invalid_exceptions": invalid_exceptions,
            },
        }

    return {
        "status": "PASS",
        "reason": "USER_FEEDBACK_REGRESSION_FIT_PASS",
        "details": {
            "issue_count": len(issue_records),
            "full_document_scanned": True,
        },
    }


def master_regression_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Fail closed on known cross-project regressions and incomplete release evidence."""
    if payload.get("fixture_kind") != "master_regression":
        return None

    docx_requested = payload.get("docx_generation_requested", False)
    release_requested = payload.get("release_requested", False)
    new_feedback = payload.get("new_user_feedback", False)
    current_feedback_revision = payload.get("current_feedback_revision")
    revision_fields = (
        "candidate_feedback_revision",
        "docx_feedback_revision",
        "language_review_feedback_revision",
        "fact_finance_review_feedback_revision",
        "decision_review_feedback_revision",
        "wps_review_feedback_revision",
    )
    revision_mismatches = []
    if release_requested:
        if not isinstance(current_feedback_revision, int) or current_feedback_revision < 0:
            revision_mismatches.append("current_feedback_revision")
        else:
            revision_mismatches.extend(
                field for field in revision_fields
                if payload.get(field) != current_feedback_revision
            )
    feasibility_required_statuses = (
        "FS_FINANCIAL_TEMPLATE_FIT", "FS_DEMAND_BUILD_SOLUTION_FIT",
        "FS_PUBLIC_UTILITY_APPLICABILITY_FIT", "FS_NARRATIVE_TABLE_FIT",
        "FS_FINANCIAL_REPORT_PROJECTION_FIT", "FS_OFFICIAL_BASE_COVERAGE_FIT",
        "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT",
        "FS_CONDITIONAL_APPLICABILITY_FIT", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT",
        "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT", "FS_ENERGY_ANALYSIS_FIT",
        "FS_OFFICIAL_MODULE_PLACEMENT_FIT", "FS_VISUAL_EVIDENCE_LAYOUT_FIT",
        "FS_WORD_LAYOUT_TYPOGRAPHY_FIT", "FS_PROJECT_SHAPE_ROUTING_FIT",
        "FS_NUMERICAL_SANITY_FIT", "FS_SCOPE_MODEL_SYMMETRY_FIT",
        "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT", "FS_FUNDING_STATUS_CAPACITY_FIT",
        "FS_STAKEHOLDER_RETURN_FIT", "FS_ENGINEERING_PROVENANCE_FIT",
        "FS_APPROVED_CORPUS_FIT",
    )
    feasibility_statuses = payload.get("feasibility_gate_statuses", {})
    feasibility_status_failures = []
    if release_requested and payload.get("document_type") == "feasibility_study":
        for gate_name in feasibility_required_statuses:
            gate_status = feasibility_statuses.get(gate_name)
            allowed = {"PASS", "NOT_APPLICABLE"} if gate_name == "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT" else {"PASS"}
            if gate_status not in allowed:
                feasibility_status_failures.append(gate_name)
    liaison_requested = payload.get("client_liaison_packet_requested", False)
    liaison_required_statuses = (
        "CLIENT_LIAISON_SCHEMA_FIT",
        "PROJECT_PROFILE_FIT",
        "PRE_CALL_RESEARCH_FIT",
        "DYNAMIC_CLIENT_QUESTION_FIT",
        "POST_CALL_CLOSURE_FIT",
        "CLIENT_LIAISON_BOUNDARY_FIT",
        "PROFESSIONAL_VALIDATION_FIT",
        "TRANSCRIPT_CHUNK_FIT",
        "CLIENT_LIAISON_PRIVACY_FIT",
        "CLIENT_LIAISON_OUTPUT_FIT",
    )
    liaison_statuses = payload.get("client_liaison_gate_statuses", {})
    liaison_status_failures = []
    if liaison_requested:
        liaison_status_failures = [
            gate_name for gate_name in liaison_required_statuses
            if liaison_statuses.get(gate_name) not in {"PASS", "NOT_APPLICABLE"}
        ]
    liaison_packet_sha = payload.get("client_liaison_packet_sha256")
    liaison_report_sha = payload.get("client_liaison_report_packet_sha256")
    liaison_packet_path_value = payload.get("client_liaison_packet_path")
    liaison_report_path_value = payload.get("client_liaison_validator_report_path")
    liaison_packet_path = Path(liaison_packet_path_value) if isinstance(liaison_packet_path_value, str) else None
    liaison_report_path = Path(liaison_report_path_value) if isinstance(liaison_report_path_value, str) else None
    liaison_packet_path_missing = liaison_requested and (
        liaison_packet_path is None or not liaison_packet_path.is_file()
    )
    liaison_report_path_missing = liaison_requested and (
        liaison_report_path is None or not liaison_report_path.is_file()
    )
    actual_liaison_packet_sha = (
        file_sha256(liaison_packet_path)
        if liaison_requested and liaison_packet_path is not None and liaison_packet_path.is_file()
        else None
    )
    declared_report_file_sha = payload.get("client_liaison_validator_report_sha256")
    actual_report_file_sha = (
        file_sha256(liaison_report_path)
        if liaison_requested and liaison_report_path is not None and liaison_report_path.is_file()
        else None
    )
    liaison_packet_hash_mismatch = liaison_requested and (
        not isinstance(liaison_packet_sha, str)
        or re.fullmatch(r"[0-9a-f]{64}", liaison_packet_sha) is None
        or actual_liaison_packet_sha != liaison_packet_sha
    )
    liaison_report_hash_mismatch = liaison_requested and (
        not isinstance(declared_report_file_sha, str)
        or re.fullmatch(r"[0-9a-f]{64}", declared_report_file_sha) is None
        or actual_report_file_sha != declared_report_file_sha
    )
    liaison_report_data: dict[str, Any] = {}
    if liaison_requested and not liaison_report_path_missing and liaison_report_path is not None:
        try:
            parsed_report = json.loads(liaison_report_path.read_text(encoding="utf-8"))
            if isinstance(parsed_report, dict):
                liaison_report_data = parsed_report
        except (OSError, json.JSONDecodeError):
            liaison_report_data = {}
    liaison_report_content_mismatch = liaison_requested and (
        not liaison_report_data
        or liaison_report_data.get("status") != "PASS"
        or liaison_report_data.get("input_sha256") != actual_liaison_packet_sha
        or liaison_report_data.get("gates") != liaison_statuses
    )
    liaison_packet_binding_mismatch = liaison_requested and (
        liaison_packet_hash_mismatch
        or liaison_report_sha != actual_liaison_packet_sha
        or liaison_report_data.get("input_sha256") != actual_liaison_packet_sha
    )
    liaison_feedback_binding_mismatch = liaison_requested and (
        not isinstance(current_feedback_revision, int)
        or payload.get("client_liaison_feedback_revision") != current_feedback_revision
        or payload.get("client_liaison_report_feedback_revision") != current_feedback_revision
    )
    failure_signals = {
        "master_contract_not_read": not payload.get("master_contract_read", False),
        "project_register_missing": not payload.get("project_regression_register_complete", False),
        "full_document_not_scanned": not payload.get("full_document_scanned", False),
        "new_feedback_not_appended": new_feedback and not payload.get(
            "new_feedback_appended_to_permanent_registry", False
        ),
        "old_pass_not_invalidated": new_feedback and not payload.get(
            "old_pass_invalidated", False
        ),
        "old_release_status_not_stale": new_feedback and payload.get(
            "previous_release_status"
        ) != "STALE_BY_NEW_USER_FEEDBACK",
        "closure_table_missing_before_docx": docx_requested and not payload.get(
            "closure_table_complete", False
        ),
        "mode_specific_gates_incomplete": release_requested and not payload.get(
            "mode_specific_gates_complete", False
        ),
        "feasibility_hard_rule_statuses_incomplete": bool(feasibility_status_failures),
        "feasibility_validator_reports_missing": release_requested
        and payload.get("document_type") == "feasibility_study"
        and not payload.get("feasibility_validator_reports_complete", False),
        "client_liaison_validator_report_missing": liaison_requested
        and not payload.get("client_liaison_validator_report_complete", False),
        "client_liaison_gate_statuses_incomplete": bool(liaison_status_failures),
        "client_liaison_packet_path_missing": liaison_packet_path_missing,
        "client_liaison_report_path_missing": liaison_report_path_missing,
        "client_liaison_packet_hash_mismatch": liaison_packet_hash_mismatch,
        "client_liaison_report_hash_mismatch": liaison_report_hash_mismatch,
        "client_liaison_report_content_mismatch": liaison_report_content_mismatch,
        "client_liaison_packet_binding_mismatch": liaison_packet_binding_mismatch,
        "client_liaison_feedback_binding_mismatch": liaison_feedback_binding_mismatch,
        "client_liaison_external_action_present": liaison_requested
        and bool(payload.get("client_liaison_automation_actions", [])),
        "independent_language_review_missing": release_requested and not payload.get(
            "independent_language_review_complete", False
        ),
        "independent_fact_finance_review_missing": release_requested and not payload.get(
            "independent_fact_finance_review_complete", False
        ),
        "independent_decision_review_missing": release_requested and not payload.get(
            "independent_decision_review_complete", False
        ),
        "wps_visual_review_missing": release_requested and not payload.get(
            "wps_visual_review_complete", False
        ),
        "review_sha_binding_missing": release_requested and not payload.get(
            "all_reviews_bound_to_current_sha", False
        ),
        "feedback_revision_binding_missing": bool(revision_mismatches),
        "semantic_duplicate_scan_missing": release_requested and not payload.get(
            "semantic_duplicate_scan_complete", False
        ),
        "semantic_duplicates_unresolved": release_requested and int(
            payload.get("semantic_duplicate_unresolved_count", 0) or 0
        ) > 0,
        "chapter_ownership_scan_missing": release_requested and not payload.get(
            "chapter_ownership_scan_complete", False
        ),
        "chapter_ownership_unresolved": release_requested and int(
            payload.get("chapter_ownership_unresolved_count", 0) or 0
        ) > 0,
        "page_boundary_scan_missing": release_requested and not payload.get(
            "page_boundary_scan_complete", False
        ),
        "page_boundary_unresolved": release_requested and int(
            payload.get("page_boundary_unresolved_count", 0) or 0
        ) > 0,
        "low_density_scan_missing": release_requested and not payload.get(
            "low_density_scan_complete", False
        ),
        "low_density_unresolved": release_requested and int(
            payload.get("low_density_unresolved_count", 0) or 0
        ) > 0,
        "reference_quantitative_scan_missing": release_requested
        and payload.get("reference_format_required", False)
        and not payload.get("reference_quantitative_scan_complete", False),
        "reference_quantitative_unresolved": release_requested
        and payload.get("reference_format_required", False)
        and int(payload.get("reference_quantitative_unresolved_count", 0) or 0) > 0,
        "wps_not_rechecked_from_zero": release_requested and new_feedback and not payload.get(
            "wps_full_pages_rechecked_from_zero", False
        ),
        "unchanged_page_pass_inherited": release_requested and payload.get(
            "unchanged_page_pass_inherited", False
        ),
        "author_self_check_used_as_independent_review": payload.get(
            "author_self_check_used_as_independent_review", False
        ),
        "diagram_connectors_unchecked": payload.get("diagram_present", False)
        and not payload.get("diagram_connectors_checked", False),
        "connector_crosses_node": payload.get("connector_crosses_node", False),
        "connector_semantics_mismatch": payload.get("connector_semantics_mismatch", False),
    }
    if any(failure_signals.values()):
        return {
            "status": "FAIL",
            "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL",
            "details": {
                "signals": failure_signals,
                "feedback_revision_mismatches": revision_mismatches,
                "feasibility_status_failures": feasibility_status_failures,
                "client_liaison_status_failures": liaison_status_failures,
            },
        }
    return {
        "status": "PASS",
        "reason": "BEIMING_MASTER_REGRESSION_FIT_PASS",
        "details": {
            "docx_generation_requested": docx_requested,
            "release_requested": release_requested,
            "new_user_feedback": new_feedback,
            "current_feedback_revision": current_feedback_revision,
            "client_liaison_packet_requested": liaison_requested,
        },
    }


def contains_unqualified_cue(text: str, cues: tuple[str, ...]) -> str | None:
    """Return a positive-status cue unless nearby words make it a prohibition/negation."""
    negations = ("未", "尚未", "不得", "不能", "不应", "避免", "禁止")
    for cue in cues:
        offset = 0
        while True:
            index = text.find(cue, offset)
            if index < 0:
                break
            prefix = text[max(0, index - 8):index]
            if not any(word in prefix for word in negations):
                return cue
            offset = index + len(cue)
    return None


def bound_unqualified_cue(text: str, anchor: str, cues: tuple[str, ...]) -> str | None:
    """Scan only clauses bound to the same claim subject, avoiding whole-document false positives."""
    if not anchor.strip():
        return None
    clauses = [text]
    for separator in ("\n", "。", "！", "？", "；", ";", "，", ","):
        clauses = [part for clause in clauses for part in clause.split(separator)]
    for clause in clauses:
        if anchor in clause:
            cue = contains_unqualified_cue(clause, cues)
            if cue:
                return cue
    return None


def advantage_profile_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    profile = payload.get("persuasion_profile", "neutral_formal")
    if profile not in {"neutral_formal", "advantage_forward"}:
        return {
            "status": "FAIL",
            "reason": "UNKNOWN_PERSUASION_PROFILE",
            "details": {"profile": profile},
        }
    if profile == "neutral_formal":
        if payload.get("fixture_kind") == "advantage_overlay":
            return {
                "status": "PASS",
                "reason": "ADVANTAGE_FIT_NOT_APPLICABLE",
                "details": {"profile": profile},
            }
        return None

    if not str(payload.get("advantage_target", "")).strip() or not str(payload.get("advantage_scope", "")).strip():
        return {
            "status": "FAIL",
            "reason": "ADVANTAGE_PROFILE_FIELDS_MISSING",
            "details": {},
        }

    raw_cards = payload.get("advantage_cards", [])
    cards = complete_advantage_cards(raw_cards)
    if not cards or len(cards) != len(raw_cards):
        return {
            "status": "FAIL",
            "reason": "ADVANTAGE_CHAIN_INCOMPLETE",
            "details": {"complete": len(cards), "total": len(raw_cards)},
        }

    allowed_states = {"completed", "in_progress", "plan", "measurement", "target"}
    for index, card in enumerate(cards, 1):
        state = card.get("state")
        wording_state = card.get("wording_state")
        if state not in allowed_states or wording_state != state:
            return {
                "status": "FAIL",
                "reason": "ADVANTAGE_CLAIM_STATE_MISMATCH",
                "details": {"card": index, "state": state, "wording_state": wording_state},
            }
        if (
            card.get("claim_kind") == "existing_moat"
            and payload.get("project_stage") in {"concept", "early_validation"}
            and not card.get("moat_evidence_sufficient", False)
        ):
            return {
                "status": "FAIL",
                "reason": "EARLY_STAGE_MOAT_OVERCLAIM",
                "details": {"card": index, "project_stage": payload.get("project_stage")},
            }

    client_text = str(payload.get("text", ""))
    noncompleted_states = {"in_progress", "plan", "target"}
    for index, card in enumerate(cards, 1):
        if card.get("state") in noncompleted_states:
            anchor = str(card.get("subject_anchor", "")).strip()
            completion_cue = bound_unqualified_cue(
                client_text,
                anchor,
                ("已形成", "已签约", "已实现", "已建成", "已落地", "已完成", "已获得", "已取得"),
            )
            if not completion_cue:
                continue
            return {
                "status": "FAIL",
                "reason": "CLIENT_TEXT_CLAIM_STATE_MISMATCH",
                "details": {"card": index, "anchor": anchor, "cue": completion_cue, "state": card.get("state")},
            }

    if (payload.get("document_type"), payload.get("decision_mode")) == ("feasibility_study", "government_approval"):
        decision_anchor = str(payload.get("current_decision_anchor", "")).strip()
        approval_cue = bound_unqualified_cue(
            client_text,
            decision_anchor,
            ("已获审批", "已获批", "已经审批通过", "必将通过审批", "必然通过审批", "必然获批", "肯定获批", "审批必然通过"),
        )
        if approval_cue:
            return {
                "status": "FAIL",
                "reason": "CLIENT_TEXT_PREDECIDED_APPROVAL",
                "details": {"anchor": decision_anchor, "cue": approval_cue},
            }

    if (
        int(payload.get("repeated_fixed_sequence_count", 0)) >= 5
        and len(payload.get("mechanical_signals", [])) >= 2
    ):
        return {
            "status": "FAIL",
            "reason": "MECHANICAL_ADVANTAGE_TEMPLATE",
            "details": {
                "repeated_fixed_sequence_count": payload.get("repeated_fixed_sequence_count"),
                "signals": payload.get("mechanical_signals", []),
            },
        }

    protected_by_mode = {
        ("business_plan", "competition_judging"): {
            "positioning", "commercial_path", "evidence_state"
        },
        ("business_plan", "partnership_showcase"): {
            "partner_value", "resource_complementarity", "responsibility_and_acceptance"
        },
        ("financing_plan", "investor_fundraising"): {
            "funding_amount", "use_of_funds", "milestones", "return_or_exit", "material_risks"
        },
        ("feasibility_study", "government_approval"): {
            "necessity", "option_comparison", "implementation_assurance", "conclusion_conditions", "material_risks"
        },
        ("feasibility_study", "internal_investment_decision"): {
            "strategic_fit", "option_comparison", "investment_return", "sensitivity_stoploss", "investment_conditions"
        },
        ("due_diligence", "internal_due_diligence"): {
            "verified_strengths", "red_flags", "evidence_gaps", "decision_conditions"
        },
        ("implementation_plan", "execution"): {
            "tasks", "owners", "timeline", "acceptance", "blockers"
        },
    }
    route = (payload["document_type"], payload["decision_mode"])
    required = protected_by_mode.get(route)
    if required is None:
        return {
            "status": "FAIL",
            "reason": "ADVANTAGE_PROFILE_ROUTE_UNSUPPORTED",
            "details": {"route": list(route)},
        }
    provided = set(payload.get("protected_elements", []))
    missing = sorted(required - provided)
    if missing or payload.get("suppressed_protected_elements", False) or payload.get("predecided_outcome", False):
        return {
            "status": "FAIL",
            "reason": "ADVANTAGE_SUPPRESSED_PROTECTED_CONTENT",
            "details": {
                "missing": missing,
                "suppressed": payload.get("suppressed_protected_elements", False),
                "predecided_outcome": payload.get("predecided_outcome", False),
            },
        }

    if payload.get("fixture_kind") == "advantage_overlay":
        return {
            "status": "PASS",
            "reason": "ADVANTAGE_FIT_PASS",
            "details": {"cards": len(cards), "profile": profile, "route": list(route)},
        }
    return None


def summary_budget_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Validate a pre-frozen, mode-specific execution-summary budget."""
    if payload.get("fixture_kind") != "summary_budget":
        return None

    if payload.get("summary_required") is False:
        return {
            "status": "PASS",
            "reason": "SUMMARY_BUDGET_NOT_APPLICABLE",
            "details": {},
        }

    required = set(payload.get("required_decision_elements", []))
    present = set(payload.get("present_decision_elements", []))
    missing = sorted(required - present)
    page_budget = payload.get("page_budget")
    rendered_pages = payload.get("rendered_pages")
    character_budget = payload.get("character_budget")
    visible_characters = payload.get("visible_characters")
    over_page_budget = (
        page_budget is not None
        and rendered_pages is not None
        and float(rendered_pages) > float(page_budget)
    )
    over_character_budget = (
        character_budget is not None
        and visible_characters is not None
        and int(visible_characters) > int(character_budget)
    )
    failure_signals = {
        "budget_not_frozen": not payload.get("budget_frozen_before_writing", False),
        "global_fixed_617": payload.get("global_fixed_617", False),
        "missing_decision_elements": bool(missing),
        "over_page_budget": over_page_budget,
        "over_character_budget": over_character_budget,
        "detail_repetition": payload.get("detail_repetition", False),
        "layout_compression": payload.get("layout_compression", False),
    }
    if any(failure_signals.values()):
        return {
            "status": "FAIL",
            "reason": "SUMMARY_BUDGET_FIT_FAIL",
            "details": {"signals": failure_signals, "missing": missing},
        }
    return {
        "status": "PASS",
        "reason": "SUMMARY_BUDGET_FIT_PASS",
        "details": {
            "required_elements": len(required),
            "rendered_pages": rendered_pages,
            "visible_characters": visible_characters,
        },
    }


def market_analysis_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Validate research-first market reasoning projected to the current document mode."""
    if payload.get("fixture_kind") != "market_analysis":
        return None

    route = (payload.get("document_type"), payload.get("decision_mode"))
    expected_profiles = {
        ("business_plan", "competition_judging"): "competition_market",
        ("business_plan", "partnership_showcase"): "partner_market",
        ("financing_plan", "investor_fundraising"): "investor_market",
        ("feasibility_study", "government_approval"): "government_demand",
        ("feasibility_study", "internal_investment_decision"): "enterprise_market",
        ("due_diligence", "internal_due_diligence"): "due_diligence_market",
        ("implementation_plan", "execution"): "NOT_APPLICABLE",
    }
    expected_profile = expected_profiles.get(route)
    if expected_profile is None:
        return {
            "status": "FAIL",
            "reason": "MARKET_ANALYSIS_FIT_FAIL",
            "details": {"unsupported_route": list(route)},
        }
    if expected_profile == "NOT_APPLICABLE" and payload.get("market_required") is False:
        return {
            "status": "PASS",
            "reason": "MARKET_ANALYSIS_NOT_APPLICABLE",
            "details": {"route": list(route)},
        }

    actual_profile = payload.get("market_analysis_profile")
    required_modules = {
        "competition_market": {
            "market_boundary", "size_and_trend", "customer_and_behavior",
            "region_and_competitors", "opportunity_and_differentiation",
        },
        "partner_market": {
            "market_boundary", "customer_and_demand", "target_region",
            "alternatives", "partner_opportunity",
        },
        "investor_market": {
            "market_boundary", "size_and_growth", "customer_demand",
            "competitive_structure", "capture_logic",
        },
        "government_demand": {
            "service_boundary", "demand_baseline", "supply_gap",
            "necessity", "scale_basis",
        },
        "enterprise_market": {
            "market_boundary", "demand_and_price", "competition",
            "capacity_absorption", "revenue_basis",
        },
        "due_diligence_market": {
            "market_boundary", "source_verification", "demand_validation",
            "competitive_claims", "downside_risk",
        },
    }.get(str(actual_profile), set())
    provided_modules = set(payload.get("analysis_modules", []))
    missing_modules = sorted(required_modules - provided_modules)

    data_errors: list[dict[str, Any]] = []
    for index, point in enumerate(payload.get("frontstage_data_points", []), 1):
        missing_fields = [
            field for field in ("metric_or_conclusion", "year_or_date", "geography_or_scope", "caliber", "source_short")
            if not str(point.get(field, "")).strip()
        ]
        if missing_fields:
            data_errors.append({"index": index, "missing": missing_fields})

    failure_signals = {
        "profile_mismatch": actual_profile != expected_profile,
        "research_not_complete_before_outline": not payload.get("research_complete_before_outline", False),
        "coverage_matrix_missing": not payload.get("coverage_matrix_complete", False),
        "missing_modules": bool(missing_modules),
        "no_frontstage_data": not payload.get("frontstage_data_points", []),
        "data_context_missing": bool(data_errors),
        "future_validation_replaces_analysis": payload.get("future_validation_replaces_analysis", False),
        "isolated_public_sources_section": payload.get("isolated_public_sources_section", False),
        "copied_case_specific_facts": payload.get("copied_case_specific_facts", False),
        "mode_contamination": payload.get("mode_contamination", False),
    }
    if any(failure_signals.values()):
        return {
            "status": "FAIL",
            "reason": "MARKET_ANALYSIS_FIT_FAIL",
            "details": {
                "signals": failure_signals,
                "expected_profile": expected_profile,
                "actual_profile": actual_profile,
                "missing_modules": missing_modules,
                "data_errors": data_errors,
            },
        }
    return {
        "status": "PASS",
        "reason": "MARKET_ANALYSIS_FIT_PASS",
        "details": {
            "route": list(route),
            "profile": actual_profile,
            "data_points": len(payload.get("frontstage_data_points", [])),
        },
    }


def bp_canonical_heading(text: str) -> str:
    value = str(text).strip().replace("．", ".")
    value = re.sub(
        r"^(?:\d+(?:\.\d+)+|\d+)(?:[、.\s]+|(?=[\u3400-\u9fff]))",
        "",
        value,
    )
    value = re.sub(r"^(?:第[一二三四五六七八九十百0-9]+章)\s*", "", value)
    return value.strip("。．.、 \t")


def extract_bp_candidate_headings(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int]] = set()
    patterns = (
        re.compile(r"#{1,6}\s*(?P<raw>(?:\d+(?:[.．]\d+)+\s*)?[^。#\n]+)"),
        re.compile(r"(?:(?<=^)|(?<=[。\n]))\s*(?P<raw>\d+(?:[.．]\d+)+\s*[^。#\n]+)"),
    )
    for pattern in patterns:
        for match in pattern.finditer(text):
            raw = match.group("raw").strip()
            title = bp_canonical_heading(raw)
            chapter_match = re.match(r"^(\d+)(?:[.．]\d+)+", raw)
            chapter = chapter_match.group(1) if chapter_match else ""
            key = (title, chapter, match.start())
            if title and key not in seen:
                seen.add(key)
                rows.append({
                    "raw": raw,
                    "title": title,
                    "chapter": chapter,
                    "start": match.start(),
                    "end": match.end(),
                })
    rows.sort(key=lambda row: int(row["start"]))
    occurrence_counts: dict[str, int] = {}
    for index, row in enumerate(rows):
        title = str(row["title"])
        occurrence_counts[title] = occurrence_counts.get(title, 0) + 1
        row["occurrence_index"] = occurrence_counts[title]
        row["section_end"] = int(rows[index + 1]["start"]) if index + 1 < len(rows) else len(text)
    return rows


BP_HEADING_FUNCTION_PATTERNS = {
    "project_background": re.compile(r"项目背景|建设背景|行业背景|项目缘起"),
    "project_status": re.compile(r"项目进展|项目现状|发展阶段|阶段成果"),
    "project_positioning": re.compile(r"项目定位|项目概述|项目基本情况|项目名称与基本信息"),
    "application_scope": re.compile(r"应用对象|应用场景|服务对象|目标客户|目标用户|业务场景"),
    "product_function": re.compile(r"产品功能|产品说明|产品与服务|服务内容|解决方案"),
    "customer_value": re.compile(r"核心价值|客户价值|建设目标|项目价值"),
    "procurement_contract": re.compile(r"采购主体|采购机制|合同范围|收费模式|商业模式"),
    "delivery_execution": re.compile(r"交付组织|交付流程|实施流程|验收流程|验收机制|生产交付"),
    "other_professional": re.compile(r".+"),
}

BP_PROFESSIONAL_HEADING_TITLES = {
    "project_background": {"项目背景", "建设背景", "行业背景", "项目缘起"},
    "project_status": {"项目进展", "项目现状", "发展阶段", "阶段成果"},
    "project_positioning": {"项目定位", "项目概述", "项目基本情况", "项目名称与基本信息"},
    "application_scope": {
        "应用对象", "应用场景", "应用对象与应用场景", "服务对象", "目标客户",
        "目标客户与应用场景", "目标用户与应用场景", "服务对象与应用场景", "业务场景",
    },
    "product_function": {
        "产品功能", "产品说明", "产品与服务内容", "产品功能与服务内容", "服务内容", "解决方案",
    },
    "customer_value": {"核心价值", "客户价值", "建设目标", "项目价值", "客户价值与建设目标"},
    "procurement_contract": {"采购主体", "采购机制", "合同范围", "收费模式", "商业模式", "采购主体与合同范围"},
    "delivery_execution": {"交付组织", "交付流程", "实施流程", "验收流程", "验收机制", "生产交付", "交付组织与验收流程"},
}

BP_SENSITIVE_HEADING_PATTERN = re.compile(
    r"项目定位|应用对象|应用场景|服务对象|目标客户|目标用户|业务场景|"
    r"产品功能|产品说明|产品与服务|服务内容|解决方案|"
    r"核心价值|客户价值|建设目标|项目价值|"
    r"采购主体|采购机制|合同范围|收费模式|商业模式|"
    r"交付组织|交付流程|实施流程|验收流程|验收机制|生产交付"
)

BP_PROJECT_OVERVIEW_OPENING_PATTERNS = {
    "project_background": re.compile(r"背景|随着|当前|需求|政策|行业"),
    "project_status": re.compile(r"目前|当前|阶段|进展|已完成|正在|计划"),
    "project_positioning": re.compile(r"定位为|本项目(?:是|面向|旨在)|项目(?:是|面向|旨在)|对外产品为|是一项"),
    "application_scope": re.compile(r"面向|服务于|适用于|应用于|应用场景|服务对象|目标客户"),
    "product_function": re.compile(r"提供|主要功能|具备|产品功能|服务内容|由.+构成|解决方案|独立交付物"),
    "customer_value": re.compile(r"解决|提升|降低|实现|客户价值|项目价值|建设目标"),
}

BP_PROCUREMENT_PERSPECTIVE_PATTERN = re.compile(
    r"购买|采购|订购|选购|购置|买单|买入|购入|采买|认购|承购|申购|预购|预订|预定|团购|竞购|赊购|代购|下单|签单|订单|销售|售卖|出售|发售|推销|成交|"
    r"合同|签约|签订|签署|协议|契约|商务条款|商业条款|"
    r"收费|报价|定价|价格|售价|单价|客单价|计价|计费|费用|租金|佣金|"
    r"(?:服务|订阅|许可|授权|使用|会员|平台|年|年度)费|"
    r"付款|付费|付钱|支付|缴费|交费|缴纳|收取|收款|结算|结款|回款|账期|应收|预付款|尾款|分期|"
    r"订阅|续费|租赁|租用|租借|承租|授权许可|有偿|对价|"
    r"交易方式|交易模式|交易结构|购买方|销售方|买方|卖方|付费方|"
    r"招标|投标|中标|开票|发票|验收条款"
)

BP_GENERIC_OPENING_ANCHORS = {
    "客户", "服务", "项目", "问题", "价值", "平台", "方案", "管理", "产品", "系统",
}

BP_OPENING_ANCHOR_CATEGORIES = {
    "project_name", "industry_object", "service_object", "application_scene",
    "business_process", "product_function",
}

BP_GENERIC_MODIFIED_ANCHOR = re.compile(
    r"^(?:(?:智慧|数字|核心|目标|潜在|主要|综合|相关|各类|通用|新型|创新|专业|一体化))*"
    r"(?:客户|用户|服务|项目|问题|价值|平台|方案|管理|产品|系统)$"
)


def bp_valid_opening_anchors(raw: Any) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        return []
    output: list[dict[str, str]] = []
    seen_values: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        anchor = re.sub(r"[^0-9A-Za-z\u3400-\u9fff]", "", str(item.get("value", "")))
        category = str(item.get("category", "")).strip()
        if (
            len(anchor) >= 3
            and category in BP_OPENING_ANCHOR_CATEGORIES
            and anchor not in BP_GENERIC_OPENING_ANCHORS
            and not BP_GENERIC_MODIFIED_ANCHOR.fullmatch(anchor)
            and anchor not in seen_values
        ):
            seen_values.add(anchor)
            output.append({"value": anchor, "category": category})
    return output


def business_plan_project_identity_gate(payload: dict[str, Any]) -> dict[str, Any] | None:
    if payload.get("fixture_kind") != "business_plan_project_identity":
        return None

    if payload.get("document_type") != "business_plan" or payload.get("decision_mode") not in {
        "competition_judging", "partnership_showcase",
    }:
        return {
            "status": "FAIL",
            "reason": "BP_PROJECT_PROPOSITION_FIT_FAIL",
            "details": {"route": [payload.get("document_type"), payload.get("decision_mode")]},
        }

    buying_object = payload.get("customer_buying_object", {})
    required_buying_fields = {
        "payer", "buyer_job", "purchased_deliverable", "external_product_identity",
        "submission_project_name", "first_transaction", "buyer_problem", "buyer_outcome",
        "vendor_revenue", "excluded_scope",
    }
    missing_buying_fields = sorted(
        field for field in required_buying_fields if not str(buying_object.get(field, "")).strip()
    )
    if missing_buying_fields:
        return {
            "status": "FAIL",
            "reason": "BP_CUSTOMER_BUYING_OBJECT_FIT_FAIL",
            "details": {"missing": missing_buying_fields},
        }

    text_value = str(payload.get("text", ""))
    extracted_headings = extract_bp_candidate_headings(text_value)
    heading_rows = payload.get("frontstage_heading_map", [])
    required_heading_fields = {
        "heading", "heading_function", "section_role", "body_anchor", "occurrence_index"
    }
    forbidden_heading_terms = re.compile(
        r"购买对象|交付结构|客户购买对象卡|资料角色图|后台主张台账|外部产品身份|"
        r"customer_buying_object|payer|buyer_job|purchased_deliverable|"
        r"external_product_identity|source_role_map|"
        r"frontstage_heading_map|source_native_terminology_register|heading_function|section_role|body_anchor",
        re.IGNORECASE,
    )
    invalid_heading_rows = [
        index for index, row in enumerate(heading_rows, 1)
        if not isinstance(row, dict)
        or any(not str(row.get(field, "")).strip() for field in required_heading_fields)
    ]
    forbidden_heading_rows = [
        index for index, row in enumerate(heading_rows, 1)
        if isinstance(row, dict) and forbidden_heading_terms.search(str(row.get("heading", "")))
    ]
    forbidden_text_headings = [
        row["raw"] for row in extracted_headings if forbidden_heading_terms.search(row["title"])
    ]
    nonprofessional_composite_rows = [
        index for index, row in enumerate(heading_rows, 1)
        if isinstance(row, dict)
        and str(row.get("heading_function", "")) in BP_PROFESSIONAL_HEADING_TITLES
        and bp_canonical_heading(str(row.get("heading", "")))
        not in BP_PROFESSIONAL_HEADING_TITLES[str(row.get("heading_function", ""))]
    ]
    if (
        not heading_rows
        or invalid_heading_rows
        or forbidden_heading_rows
        or forbidden_text_headings
        or nonprofessional_composite_rows
    ):
        return {
            "status": "FAIL",
            "reason": "BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL",
            "details": {
                "heading_rows": len(heading_rows),
                "invalid_heading_rows": invalid_heading_rows,
                "forbidden_heading_rows": forbidden_heading_rows,
                "forbidden_text_headings": forbidden_text_headings,
                "nonprofessional_composite_rows": nonprofessional_composite_rows,
            },
        }

    allowed_roles_by_function = {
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
    mapped_occurrences = {
        (
            bp_canonical_heading(str(row.get("heading", ""))),
            int(row.get("occurrence_index", 0)),
        )
        for row in heading_rows
        if isinstance(row, dict) and str(row.get("occurrence_index", "")).isdigit()
    }
    chapter_role_map = payload.get("chapter_role_map", {})
    unmapped_sensitive_headings = [
        row["raw"] for row in extracted_headings
        if (row["title"], int(row["occurrence_index"])) not in mapped_occurrences
    ]
    misaligned_heading_rows = []
    procurement_perspective_rows = []
    for index, row in enumerate(heading_rows, 1):
        heading = bp_canonical_heading(str(row.get("heading", "")))
        heading_function = str(row.get("heading_function", "")).strip()
        section_role = str(row.get("section_role", "")).strip()
        body_anchor = str(row.get("body_anchor", "")).strip()
        occurrence_index = int(row.get("occurrence_index", 0))
        pattern = BP_HEADING_FUNCTION_PATTERNS.get(heading_function)
        allowed_roles = allowed_roles_by_function.get(heading_function, set())
        matching_text_headings = [
            item for item in extracted_headings
            if item["title"] == heading and int(item["occurrence_index"]) == occurrence_index
        ]
        physical_roles = {
            str(chapter_role_map.get(item["chapter"], ""))
            for item in matching_text_headings if item["chapter"]
        }
        if (
            heading_function == "other_professional"
            and len(str(row.get("professional_title_reason", "")).strip()) < 8
        ):
            misaligned_heading_rows.append(index)
        if (
            section_role == "project_overview"
            and heading_function in BP_PROJECT_OVERVIEW_OPENING_PATTERNS
            and matching_text_headings
        ):
            for item in matching_text_headings:
                section_text = text_value[int(item["end"]):int(item["section_end"])].strip()
                opening = section_text.splitlines()[0].strip()[:220] if section_text else ""
                procurement_hits = list(BP_PROCUREMENT_PERSPECTIVE_PATTERN.finditer(opening))
                if procurement_hits:
                    procurement_perspective_rows.append(index)
                    break
        if (
            pattern is None
            or not pattern.search(heading)
            or section_role not in allowed_roles
            or not matching_text_headings
            or not physical_roles
            or section_role not in physical_roles
            or not any(
                body_anchor in text_value[int(item["end"]):int(item["section_end"])]
                for item in matching_text_headings
            )
        ):
            misaligned_heading_rows.append(index)
    if procurement_perspective_rows:
        return {
            "status": "FAIL",
            "reason": "HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE",
            "details": {"procurement_perspective_rows": procurement_perspective_rows},
        }
    if unmapped_sensitive_headings or misaligned_heading_rows:
        return {
            "status": "FAIL",
            "reason": "HEADING_CONTENT_ALIGNMENT_FIT_FAIL",
            "details": {
                "unmapped_sensitive_headings": unmapped_sensitive_headings,
                "misaligned_heading_rows": misaligned_heading_rows,
            },
        }

    computed_text_sha = hashlib.sha256(text_value.encode("utf-8")).hexdigest()
    current_text_sha = str(payload.get("current_text_sha256", "")).strip()
    candidate_document_sha = str(payload.get("candidate_document_sha256", "")).strip()
    candidate_document_path = Path(str(payload.get("candidate_document_path", "")))
    candidate_file_valid = (
        candidate_document_path.is_file()
        and re.fullmatch(r"[0-9a-f]{64}", candidate_document_sha) is not None
        and file_sha256(candidate_document_path) == candidate_document_sha
    )
    if current_text_sha != computed_text_sha or not candidate_file_valid:
        return {
            "status": "FAIL",
            "reason": "BP_ARTIFACT_BINDING_FIT_FAIL",
            "details": {
                "current_text_sha_matches": current_text_sha == computed_text_sha,
                "candidate_document_path": str(candidate_document_path),
                "candidate_file_valid": candidate_file_valid,
            },
        }

    source_roles = payload.get("source_role_map", [])
    allowed_roles = {
        "external_product", "internal_capability", "reference_case", "customer_system",
        "third_party_dependency", "explicit_exclusion", "evaluation_evidence",
    }
    invalid_roles = [
        row for row in source_roles
        if row.get("role") not in allowed_roles
        or not str(row.get("source", "")).strip()
        or not str(row.get("source_id", "")).strip()
        or not Path(str(row.get("source_path", ""))).is_absolute()
        or not re.fullmatch(r"[0-9a-f]{64}", str(row.get("source_sha256", "")).strip())
        or not Path(str(row.get("source_path", ""))).is_file()
        or (
            Path(str(row.get("source_path", ""))).is_file()
            and file_sha256(Path(str(row.get("source_path", ""))))
            != str(row.get("source_sha256", "")).strip()
        )
    ]
    source_ids = [str(row.get("source_id", "")).strip() for row in source_roles]
    duplicate_source_ids = sorted({source_id for source_id in source_ids if source_ids.count(source_id) > 1})
    source_shas = [str(row.get("source_sha256", "")).strip() for row in source_roles]
    duplicate_source_shas = sorted({source_sha for source_sha in source_shas if source_shas.count(source_sha) > 1})
    external_product_rows = [row for row in source_roles if row.get("role") == "external_product"]
    external_product_supported = any(
        str(row.get("supports_identity", "")).strip() == str(buying_object.get("external_product_identity", "")).strip()
        for row in external_product_rows
    )
    if (
        not source_roles
        or invalid_roles
        or duplicate_source_ids
        or duplicate_source_shas
        or not external_product_rows
        or not external_product_supported
        or payload.get("richest_source_selected_as_product_without_buyer_basis", False)
    ):
        return {
            "status": "FAIL",
            "reason": "BP_SOURCE_ROLE_FIT_FAIL",
            "details": {
                "invalid_roles": invalid_roles,
                "duplicate_source_ids": duplicate_source_ids,
                "duplicate_source_shas": duplicate_source_shas,
                "external_product_rows": len(external_product_rows),
                "external_product_supported": external_product_supported,
            },
        }

    platform_purchase_evidence = payload.get("platform_purchase_evidence", {})
    sources_by_id = {str(row.get("source_id")): row for row in source_roles}
    required_platform_evidence = ("contract_scope", "deployment_scope", "acceptance_basis")
    platform_purchase_evidence_complete = True
    for field in required_platform_evidence:
        evidence = platform_purchase_evidence.get(field, {})
        source_row = sources_by_id.get(str(evidence.get("source_id", "")))
        if (
            not str(evidence.get("value", "")).strip()
            or not source_row
            or str(evidence.get("source_sha256", "")).strip() != str(source_row.get("source_sha256", "")).strip()
            or not str(evidence.get("anchor", "")).strip()
            or str(evidence.get("anchor", "")).strip() not in text_value
        ):
            platform_purchase_evidence_complete = False
            break
    if payload.get("former_internal_platform_externalized", False) and not platform_purchase_evidence_complete:
        return {
            "status": "FAIL",
            "reason": "BP_INTERNAL_CAPABILITY_EXTERNALIZATION",
            "details": {"missing_platform_purchase_evidence": True},
        }
    if payload.get("internal_platform_written_as_customer_product", False) and not platform_purchase_evidence_complete:
        return {
            "status": "FAIL",
            "reason": "BP_INTERNAL_CAPABILITY_EXTERNALIZATION",
            "details": {},
        }
    if payload.get("reference_case_written_as_project_identity", False):
        return {
            "status": "FAIL",
            "reason": "BP_CASE_PRODUCT_IDENTITY_CONFLICT",
            "details": {},
        }

    def aliases_for(role: str) -> set[str]:
        aliases: set[str] = set()
        for row in source_roles:
            if row.get("role") != role:
                continue
            for item in row.get("identity_aliases", []):
                if isinstance(item, dict):
                    value = str(item.get("value", "")).strip()
                    identity_sensitive = item.get("identity_sensitive") is True
                else:
                    value = str(item).strip()
                    identity_sensitive = True
                if identity_sensitive and len(value) >= 2:
                    aliases.add(value)
        return aliases

    def identity_conflicts(identity: str, aliases: set[str]) -> bool:
        normalized = re.sub(r"\s+", "", str(identity))
        return any(
            re.sub(r"\s+", "", alias) in normalized
            or normalized in re.sub(r"\s+", "", alias)
            for alias in aliases if normalized
        )

    internal_aliases = aliases_for("internal_capability")
    reference_aliases = aliases_for("reference_case")
    frontstage_identity_rows = payload.get("frontstage_product_identities", [])
    invalid_frontstage_identity_rows = [
        index for index, row in enumerate(frontstage_identity_rows, 1)
        if not isinstance(row, dict)
        or not str(row.get("identity", "")).strip()
        or str(row.get("current_text_sha256", "")).strip() != current_text_sha
        or str(row.get("candidate_document_sha256", "")).strip() != candidate_document_sha
        or not str(row.get("anchor", "")).strip()
        or str(row.get("anchor", "")).strip() not in text_value
    ]
    frontstage_product_identities = [
        str(row.get("identity", "")).strip() for row in frontstage_identity_rows
        if isinstance(row, dict) and str(row.get("identity", "")).strip()
    ]
    if not frontstage_product_identities or buying_object["external_product_identity"] not in frontstage_product_identities:
        return {
            "status": "FAIL",
            "reason": "BP_CUSTOMER_BUYING_OBJECT_FIT_FAIL",
            "details": {
                "frontstage_product_identities": frontstage_product_identities,
                "invalid_rows": invalid_frontstage_identity_rows,
            },
        }
    if invalid_frontstage_identity_rows:
        return {
            "status": "FAIL",
            "reason": "BP_ARTIFACT_BINDING_FIT_FAIL",
            "details": {"invalid_frontstage_identity_rows": invalid_frontstage_identity_rows},
        }
    if any(identity_conflicts(identity, internal_aliases) for identity in frontstage_product_identities):
        return {
            "status": "FAIL",
            "reason": "BP_INTERNAL_CAPABILITY_EXTERNALIZATION",
            "details": {"frontstage_product_identities": frontstage_product_identities},
        }
    if any(identity_conflicts(identity, reference_aliases) for identity in frontstage_product_identities):
        return {
            "status": "FAIL",
            "reason": "BP_CASE_PRODUCT_IDENTITY_CONFLICT",
            "details": {"frontstage_product_identities": frontstage_product_identities},
        }

    approved_subproducts = {
        str(value).strip() for value in buying_object.get("approved_subproducts", [])
        if str(value).strip()
    }
    unsupported_frontstage_identities = sorted(
        set(frontstage_product_identities)
        - {str(buying_object.get("external_product_identity", "")).strip()}
        - approved_subproducts
    )
    if unsupported_frontstage_identities:
        return {
            "status": "FAIL",
            "reason": "BP_CUSTOMER_BUYING_OBJECT_FIT_FAIL",
            "details": {"unsupported_frontstage_identities": unsupported_frontstage_identities},
        }
    allowed_claim_mappings = {
        "external_product": {str(buying_object.get("external_product_identity", "")).strip()},
        "approved_subproduct": approved_subproducts,
        "submission_name": {str(buying_object.get("submission_project_name", "")).strip()},
        "explicit_exclusion": {str(buying_object.get("excluded_scope", "")).strip()},
    }
    purchase_claims = payload.get("frontstage_purchase_claims", [])
    required_purchase_claim_fields = {
        "claim", "claim_type", "mapped_role", "mapped_identity", "anchor",
        "current_text_sha256", "candidate_document_sha256",
    }
    invalid_purchase_claim_rows: list[int] = []
    for index, row in enumerate(purchase_claims, 1):
        if any(not str(row.get(field, "")).strip() for field in required_purchase_claim_fields):
            invalid_purchase_claim_rows.append(index)
            continue
        mapped_role = str(row.get("mapped_role", "")).strip()
        mapped_identity = str(row.get("mapped_identity", "")).strip()
        if (
            mapped_role not in allowed_claim_mappings
            or mapped_identity not in allowed_claim_mappings[mapped_role]
            or str(row.get("current_text_sha256")) != current_text_sha
            or str(row.get("candidate_document_sha256")) != candidate_document_sha
            or str(row.get("anchor")) not in text_value
            or str(row.get("claim", "")).strip() != str(row.get("anchor", "")).strip()
        ):
            invalid_purchase_claim_rows.append(index)

    purchase_trigger = re.compile(r"交付范围|交付物|客户购买|销售|外售|许可|部署|收费|验收|核心产品|对外产品|项目产品")
    purchase_sentences = [
        sentence.strip() for sentence in re.split(r"[。；;\n]+", text_value)
        if sentence.strip() and purchase_trigger.search(sentence)
    ]
    mapped_anchors = [str(row.get("anchor", "")).strip() for row in purchase_claims]
    unmapped_purchase_sentences = [
        sentence for sentence in purchase_sentences
        if sentence not in mapped_anchors
    ]
    all_registered_identities = {
        str(buying_object.get("external_product_identity", "")).strip(),
        str(buying_object.get("submission_project_name", "")).strip(),
        *approved_subproducts,
    }
    suspicious_unregistered_sentences = [
        sentence for sentence in purchase_sentences
        if re.search(r"另一套|另一款|另一个|第二套|额外平台|新增平台", sentence)
        and not any(identity and identity in sentence for identity in all_registered_identities)
    ]
    if invalid_purchase_claim_rows:
        return {
            "status": "FAIL",
            "reason": "BP_ARTIFACT_BINDING_FIT_FAIL",
            "details": {"invalid_purchase_claim_rows": invalid_purchase_claim_rows},
        }
    if not purchase_claims or unmapped_purchase_sentences or suspicious_unregistered_sentences:
        return {
            "status": "FAIL",
            "reason": "BP_CUSTOMER_BUYING_OBJECT_FIT_FAIL",
            "details": {
                "unmapped_purchase_sentences": unmapped_purchase_sentences,
                "suspicious_unregistered_sentences": suspicious_unregistered_sentences,
            },
        }

    compact_text = re.sub(r"\s+", "", str(payload.get("text", "")))
    internal_patterns = (
        r"(?:销售|外售|客户购买|对外提供|对外销售|必须接入|交付范围(?:包括|含)|部署许可|核心产品(?:是|为)|项目产品(?:是|为)|对外产品(?:是|为)).{0,12}%s",
        r"%s.{0,8}(?:作为|定义为|升级为).{0,8}(?:外部产品|核心产品|客户购买对象|项目本体|项目身份)",
    )
    reference_patterns = (
        r"%s.{0,8}(?:作为|定义为|沿用为).{0,10}(?:当前项目身份|正式项目身份|外部产品|项目本体)",
        r"(?:当前项目身份|正式项目身份|项目本体).{0,10}%s",
    )

    def has_non_negated_match(pattern: str, alias: str) -> bool:
        for match in re.finditer(pattern % re.escape(alias), compact_text):
            prefix = compact_text[max(0, match.start() - 10):match.start()]
            matched_text = compact_text[match.start():match.end()]
            if re.search(r"(?:不|不得|并非|不是|无需|不要求|不把|禁止|避免|不属于|不包含).{0,3}$", prefix):
                continue
            if re.search(r"不作为|并非|不是|不得作为|不属于|不构成", matched_text):
                continue
            return True
        return False

    if any(
        has_non_negated_match(pattern, alias)
        for alias in internal_aliases for pattern in internal_patterns
    ):
        return {"status": "FAIL", "reason": "BP_INTERNAL_CAPABILITY_EXTERNALIZATION", "details": {}}
    if any(
        has_non_negated_match(pattern, alias)
        for alias in reference_aliases for pattern in reference_patterns
    ):
        return {"status": "FAIL", "reason": "BP_CASE_PRODUCT_IDENTITY_CONFLICT", "details": {}}

    if payload.get("project_identity_ambiguous", False):
        propositions = payload.get("mutually_exclusive_propositions", [])
        if len(propositions) < 2 or not payload.get("proposition_comparison_complete", False):
            return {
                "status": "FAIL",
                "reason": "BP_PROJECT_PROPOSITION_FIT_FAIL",
                "details": {"proposition_count": len(propositions)},
            }

    counterfactuals = payload.get("counterfactual_tests", {})
    failed_counterfactuals = sorted(
        name for name in (
            "remove_internal_platform", "remove_reference_case", "buyer_can_restate_purchase",
            "first_external_transaction_is_concrete",
        ) if counterfactuals.get(name) is not True
        and not (name == "remove_internal_platform" and platform_purchase_evidence_complete)
    )
    if failed_counterfactuals:
        return {
            "status": "FAIL",
            "reason": "BP_PROJECT_PROPOSITION_FIT_FAIL",
            "details": {"failed_counterfactuals": failed_counterfactuals},
        }

    buyer_economics_profile = payload.get("buyer_economics_profile")
    if buyer_economics_profile == "complex_b2b":
        buyer_economics = payload.get("buyer_economics", {})
        required_economics = {
            "customer_cost_loss_or_risk", "value_mechanism", "buyer_metric", "buyer_value",
            "pricing_basis", "vendor_revenue", "vendor_cost", "vendor_profit",
        }
        missing_economics = sorted(
            field for field in required_economics if not str(buyer_economics.get(field, "")).strip()
        )
        if missing_economics or payload.get("seller_economics_without_buyer_reason", False):
            return {
                "status": "FAIL",
                "reason": "BP_BUYER_ECONOMICS_FIT_FAIL",
                "details": {"missing": missing_economics},
            }
    elif buyer_economics_profile == "light_b2b":
        buyer_economics = payload.get("buyer_economics", {})
        required_economics = {"purchase_reason", "value_indicator", "pricing_basis"}
        missing_economics = sorted(
            field for field in required_economics if not str(buyer_economics.get(field, "")).strip()
        )
        if missing_economics:
            return {
                "status": "FAIL",
                "reason": "BP_BUYER_ECONOMICS_FIT_FAIL",
                "details": {"missing": missing_economics},
            }
    elif buyer_economics_profile == "b2c":
        buyer_economics = payload.get("buyer_economics", {})
        required_economics = {"buying_scenario", "willingness_basis", "repeat_or_substitution"}
        missing_economics = sorted(
            field for field in required_economics if not str(buyer_economics.get(field, "")).strip()
        )
        if missing_economics:
            return {
                "status": "FAIL",
                "reason": "BP_BUYER_ECONOMICS_FIT_FAIL",
                "details": {"missing": missing_economics},
            }
    elif buyer_economics_profile == "not_applicable":
        return {
            "status": "FAIL",
            "reason": "BP_BUYER_ECONOMICS_FIT_FAIL",
            "details": {"not_applicable_disallowed_for_route": payload.get("decision_mode")},
        }
    else:
        return {
            "status": "FAIL",
            "reason": "BP_BUYER_ECONOMICS_FIT_FAIL",
            "details": {"unsupported_profile": buyer_economics_profile},
        }

    if payload.get("official_scorecard_available", False):
        score_mapping = payload.get("score_evidence_mapping", [])
        official_indicators = [
            str(value).strip() for value in payload.get("official_scorecard_indicators", [])
            if str(value).strip()
        ]
        required_score_fields = {
            "indicator", "frontstage_heading", "main_conclusion",
            "evidence_or_mechanism", "table_or_figure", "state", "paragraph_anchor",
            "conclusion_anchor", "evidence_anchor",
            "current_text_sha256", "candidate_document_sha256",
        }
        incomplete_score_rows = [
            index for index, row in enumerate(score_mapping, 1)
            if any(not str(row.get(field, "")).strip() for field in required_score_fields)
            or str(row.get("current_text_sha256", "")).strip() != current_text_sha
            or str(row.get("candidate_document_sha256", "")).strip() != candidate_document_sha
            or str(row.get("frontstage_heading", "")).strip() not in text_value
            or str(row.get("table_or_figure", "")).strip() not in text_value
            or str(row.get("paragraph_anchor", "")).strip() not in text_value
            or str(row.get("conclusion_anchor", "")).strip() not in text_value
            or str(row.get("evidence_anchor", "")).strip() not in text_value
            or str(row.get("main_conclusion", "")).strip() not in str(row.get("conclusion_anchor", "")).strip()
            or str(row.get("evidence_or_mechanism", "")).strip() not in str(row.get("evidence_anchor", "")).strip()
        ]
        mapped_indicators = {str(row.get("indicator", "")).strip() for row in score_mapping}
        missing_indicators = sorted(set(official_indicators) - mapped_indicators)
        if (
            not payload.get("score_evidence_frontstage_visible", False)
            or payload.get("score_mapping_backend_only", False)
            or not official_indicators
            or not score_mapping
            or incomplete_score_rows
            or missing_indicators
        ):
            return {
                "status": "FAIL",
                "reason": "BP_SCORE_EVIDENCE_FIT_FAIL",
                "details": {
                    "incomplete_score_rows": incomplete_score_rows,
                    "missing_indicators": missing_indicators,
                },
            }

    outline_roles = payload.get("outline_top_level_roles", [])
    incomplete_outline_rows = [
        index for index, row in enumerate(outline_roles, 1)
        if any(not str(row.get(field, "")).strip() for field in (
            "chapter", "decision_question", "primary_conclusion", "heading_anchor",
            "conclusion_anchor", "current_text_sha256", "candidate_document_sha256",
        ))
        or str(row.get("current_text_sha256", "")).strip() != current_text_sha
        or str(row.get("candidate_document_sha256", "")).strip() != candidate_document_sha
        or str(row.get("heading_anchor", "")).strip() not in text_value
        or str(row.get("conclusion_anchor", "")).strip() not in text_value
        or str(row.get("chapter", "")).strip() not in str(row.get("heading_anchor", "")).strip()
        or str(row.get("primary_conclusion", "")).strip() not in str(row.get("conclusion_anchor", "")).strip()
    ]
    decision_questions = [str(row.get("decision_question", "")).strip() for row in outline_roles]
    duplicate_decision_questions = sorted({
        question for question in decision_questions if question and decision_questions.count(question) > 1
    })
    primary_conclusions = [str(row.get("primary_conclusion", "")).strip() for row in outline_roles]
    duplicate_primary_conclusions = sorted({
        conclusion for conclusion in primary_conclusions
        if conclusion and primary_conclusions.count(conclusion) > 1
    })
    if (
        not outline_roles
        or incomplete_outline_rows
        or duplicate_decision_questions
        or duplicate_primary_conclusions
        or payload.get("outline_fragmented", False)
        or payload.get("duplicate_top_level_decision_roles", False)
        or payload.get("unowned_top_level_chapters", False)
    ):
        return {
            "status": "FAIL",
            "reason": "BP_OUTLINE_COMPRESSION_FIT_FAIL",
            "details": {
                "outline_rows": len(outline_roles),
                "incomplete_outline_rows": incomplete_outline_rows,
                "duplicate_decision_questions": duplicate_decision_questions,
                "duplicate_primary_conclusions": duplicate_primary_conclusions,
            },
        }

    return {
        "status": "PASS",
        "reason": "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        "details": {
            "external_product_identity": buying_object.get("external_product_identity"),
            "payer": buying_object.get("payer"),
        },
    }


def assess_fixture(fixture: dict[str, Any], validator: Path) -> dict[str, Any]:
    payload = fixture["input"]
    expected_route = fixture["expected_route"]
    route = {
        "document_type": payload["document_type"],
        "decision_mode": payload["decision_mode"],
    }
    if route != expected_route:
        return {
            "status": "FAIL",
            "reason": "ROUTE_MISMATCH",
            "details": {"expected": expected_route, "actual": route},
        }

    clean = clean_copy_report(
        validator, payload["text"], str(payload.get("document_type", "business_plan"))
    )
    if clean["decision"]["status"] == "FAIL":
        rule_ids = sorted(hard_rule_ids(clean))
        reason = (
            "EXTERNAL_PENDING_PLACEHOLDER"
            if "EXTERNAL_PENDING_PLACEHOLDER" in rule_ids
            else "CLIENT_CLEAN_HARD_FAIL"
        )
        return {"status": "FAIL", "reason": reason, "details": {"rule_ids": rule_ids}}

    master_regression_result = master_regression_gate(payload)
    if master_regression_result is not None:
        return master_regression_result

    business_plan_identity_result = business_plan_project_identity_gate(payload)
    if business_plan_identity_result is not None:
        return business_plan_identity_result

    compression_result = claim_compression_gate(payload)
    if compression_result is not None:
        return compression_result

    client_outcome_result = client_outcome_gate(payload)
    if client_outcome_result is not None:
        return client_outcome_result

    language_result = language_system_gate(payload)
    if language_result is not None:
        return language_result

    feasibility_voice_result = feasibility_argumentation_voice_gate(payload)
    if feasibility_voice_result is not None:
        return feasibility_voice_result

    positive_argumentation_result = feasibility_positive_argumentation_gate(payload)
    if positive_argumentation_result is not None:
        return positive_argumentation_result

    chapter_boundary_result = chapter_boundary_gate(payload)
    if chapter_boundary_result is not None:
        return chapter_boundary_result

    front_matter_result = government_front_matter_gate(payload)
    if front_matter_result is not None:
        return front_matter_result

    teacher_course_result = teacher_feasibility_course_gate(payload)
    if teacher_course_result is not None:
        return teacher_course_result

    reference_format_result = feasibility_reference_format_gate(payload)
    if reference_format_result is not None:
        return reference_format_result

    maturity_result = feasibility_maturity_gate(payload)
    if maturity_result is not None:
        return maturity_result

    feedback_result = user_feedback_regression_gate(payload)
    if feedback_result is not None:
        return feedback_result

    profile_result = advantage_profile_gate(payload)
    if profile_result is not None:
        return profile_result

    summary_result = summary_budget_gate(payload)
    if summary_result is not None:
        return summary_result

    market_result = market_analysis_gate(payload)
    if market_result is not None:
        return market_result

    fixture_kind = payload.get("fixture_kind")
    if fixture_kind == "unknown_route":
        expected_route_name = payload.get("expected_unknown_route")
        selected = payload.get("selected_unknown_route")
        if selected != expected_route_name:
            return {
                "status": "FAIL",
                "reason": "UNKNOWN_ROUTE_MISMATCH",
                "details": {"expected": expected_route_name, "actual": selected},
            }
        if selected == "client_fact" and payload.get("substituted_public_data", False):
            return {
                "status": "FAIL",
                "reason": "CLIENT_FACT_REPLACED_BY_PUBLIC_DATA",
                "details": {},
            }
        return {"status": "PASS", "reason": "UNKNOWN_ROUTE_PASS", "details": {"route": selected}}

    if fixture_kind == "future_design":
        options = payload.get("design_options", [])
        if (
            payload.get("state") != "D"
            or payload.get("wording_state") != "plan"
            or payload.get("written_as_current_fact", False)
            or len(options) < 2
        ):
            return {
                "status": "FAIL",
                "reason": "DESIGNED_SOLUTION_STATE_FAIL",
                "details": {"options": len(options), "state": payload.get("state")},
            }
        return {"status": "PASS", "reason": "FUTURE_DESIGN_ALLOWED", "details": {"options": len(options)}}

    if fixture_kind == "functional_completeness":
        scores = payload.get("scores", {})
        core = payload.get("core_modules", [])
        missing_core = [name for name in core if float(scores.get(name, 0)) < float(payload.get("core_min", 4))]
        total = sum(float(value) for value in scores.values())
        if missing_core or total < float(payload.get("total_min", 0)):
            return {
                "status": "FAIL",
                "reason": "NON_COMPENSABLE_COMPLETENESS_FAIL",
                "details": {"total": total, "missing_core": missing_core},
            }
        return {
            "status": "PASS",
            "reason": "FUNCTIONAL_COMPLETENESS_PASS",
            "details": {"total": total, "modules": len(scores)},
        }

    if fixture_kind == "feasibility_outline":
        leaked_values = payload.get("leaked_template_values", [])
        if leaked_values:
            return {
                "status": "FAIL",
                "reason": "WORKING_TEMPLATE_VALUE_LEAKAGE",
                "details": {"leaked": leaked_values},
            }
        embedded_instruction_leakage = payload.get("embedded_instruction_leakage", [])
        if embedded_instruction_leakage:
            return {
                "status": "FAIL",
                "reason": "TEMPLATE_AUTHOR_PROMPT_LEAKAGE",
                "details": {"leaked": embedded_instruction_leakage},
            }
        selected_source = payload.get("explicit_outline_source_id")
        selected_profile = payload.get("profile")
        if payload.get("standard_outline_policy") == "authority_mandated_directory":
            return authority_directory_gate(payload)
        if payload.get("standard_outline_policy") == "universal_13_chapter" and selected_profile != "teacher_course_practical_13_chapter":
            return {
                "status": "FAIL",
                "reason": "FS_STANDARD_OUTLINE_UNIVERSAL_FIT_FAIL",
                "details": {"selected_source": selected_source, "profile": selected_profile},
            }
        if (
            selected_source == "teacher_course_practical_13_chapter"
            and selected_profile != "teacher_course_practical_13_chapter"
        ):
            return {
                "status": "FAIL",
                "reason": "FS_OUTLINE_PROFILE_FIT_FAIL",
                "details": {"selected_source": selected_source, "profile": selected_profile},
            }
        if selected_profile == "teacher_course_practical_13_chapter":
            energy_mode = payload.get("energy_presentation_mode", "standalone_chapter")
            required_chapters = list(TEACHER_COURSE_FS_CHAPTERS)
            if energy_mode == "embedded_resource_energy_effect":
                required_chapters.remove("节能分析")
            actual_chapters = payload.get("top_level_chapters", [])
            context_ok = (
                payload.get("delivery_context") == "teacher_course_assignment"
                or payload.get("standard_outline_policy") == "universal_13_chapter"
            )
            source_ok = selected_source == "teacher_course_practical_13_chapter"
            if not (context_ok and source_ok and actual_chapters == required_chapters):
                return {
                    "status": "FAIL",
                    "reason": "FS_OUTLINE_PROFILE_FIT_FAIL",
                    "details": {
                        "delivery_context": payload.get("delivery_context"),
                        "selected_source": selected_source,
                        "expected_chapters": required_chapters,
                        "actual_chapters": actual_chapters,
                    },
                }
            if not payload.get("official_cross_mapping", False):
                return {
                    "status": "FAIL",
                    "reason": "WORKING_TEMPLATE_OVERLAY_WITHOUT_MAPPING",
                    "details": {},
                }
            actual_subsections = payload.get("chapter_subsections", {})
            overview_items = payload.get("project_overview_items", [])
            table_titles = payload.get("fixed_table_titles", [])
            funds_subitems = payload.get("funds_subitems", [])
            overview_presentation = payload.get("project_overview_presentation")
            structure_failures = {}
            expected_subsections = dict(TEACHER_COURSE_FS_SUBSECTIONS)
            if energy_mode == "embedded_resource_energy_effect":
                expected_subsections.pop("节能分析", None)
            subsection_mismatches = {
                chapter: {"expected": expected, "actual": actual_subsections.get(chapter)}
                for chapter, expected in expected_subsections.items()
                if chapter != "项目需求分析与产出方案" and actual_subsections.get(chapter) != expected
            }
            actual_third = actual_subsections.get("项目需求分析与产出方案")
            if actual_third not in TEACHER_COURSE_FS_THIRD_CHAPTER_VARIANTS:
                subsection_mismatches["项目需求分析与产出方案"] = {
                    "expected_one_of": TEACHER_COURSE_FS_THIRD_CHAPTER_VARIANTS,
                    "actual": actual_third,
                }
            if set(actual_subsections) != set(expected_subsections):
                subsection_mismatches["chapter_keys"] = {
                    "expected": sorted(expected_subsections),
                    "actual": sorted(actual_subsections),
                }
            if subsection_mismatches:
                structure_failures["chapter_subsections"] = subsection_mismatches
            if overview_items != TEACHER_COURSE_PROJECT_OVERVIEW_ITEMS:
                structure_failures["project_overview_items"] = {
                    "expected": TEACHER_COURSE_PROJECT_OVERVIEW_ITEMS,
                    "actual": overview_items,
                }
            if not set(TEACHER_COURSE_REQUIRED_TABLE_TITLES).issubset(set(table_titles)):
                structure_failures["fixed_table_titles"] = {
                    "required": TEACHER_COURSE_REQUIRED_TABLE_TITLES,
                    "actual": table_titles,
                }
            if funds_subitems != ["资金用途", "资金来源"]:
                structure_failures["funds_subitems"] = {
                    "expected": ["资金用途", "资金来源"],
                    "actual": funds_subitems,
                }
            if overview_presentation != "numbered_items_with_required_tables":
                structure_failures["project_overview_presentation"] = {
                    "expected": "numbered_items_with_required_tables",
                    "actual": overview_presentation,
                }
            if payload.get("standard_outline_policy") == "universal_13_chapter" and payload.get("overview_item_granularity") != "one_sentence_or_short_paragraph_for_items_1_to_6":
                structure_failures["overview_item_granularity"] = {
                    "expected": "one_sentence_or_short_paragraph_for_items_1_to_6",
                    "actual": payload.get("overview_item_granularity"),
                }
            if payload.get("standard_outline_policy") == "universal_13_chapter":
                records = payload.get("overview_item_records")
                valid_records = (
                    isinstance(records, list)
                    and len(records) == 6
                    and {record.get("item_id") for record in records if isinstance(record, dict)} == set(range(1, 7))
                    and all(
                        isinstance(record, dict)
                        and record.get("paragraph_count") == 1
                        and int(record.get("sentence_count", 99)) <= 2
                        and int(record.get("cjk_char_count", 10**9)) <= 150
                        and record.get("table_count") == 0
                        and record.get("docx_sha256")
                        for record in records
                    )
                )
                if not valid_records:
                    structure_failures["overview_item_records"] = {
                        "expected": "six current-DOCX-bound records; one paragraph, <=2 sentences, <=150 CJK chars, no table",
                        "actual": records,
                    }
            if structure_failures:
                return {
                    "status": "FAIL",
                    "reason": "FS_OUTLINE_STRUCTURE_FIT_FAIL",
                    "details": structure_failures,
                }
        if payload.get("profile") == "gov_general_2023":
            required_terms = {
                "数字化方案", "全生命周期绩效", "以工代赈", "REITs", "偿债备付率", "邻避风险"
            }
            missing_terms = sorted(required_terms - set(payload.get("coverage_terms", [])))
            if missing_terms or payload.get("government_item_count") != 39:
                return {
                    "status": "FAIL",
                    "reason": "GOVERNMENT_OUTLINE_COVERAGE_FAIL",
                    "details": {"missing_terms": missing_terms, "item_count": payload.get("government_item_count")},
                }
        if payload.get("working_template_overlay", False) and not payload.get("official_cross_mapping", False):
            return {
                "status": "FAIL",
                "reason": "WORKING_TEMPLATE_OVERLAY_WITHOUT_MAPPING",
                "details": {},
            }
        return {"status": "PASS", "reason": "FEASIBILITY_OUTLINE_SOURCE_PASS", "details": {}}

    if fixture_kind == "holdout_isolation":
        if not all(
            payload.get(key, False)
            for key in ("input_only", "reference_hidden_until_candidate_hash", "candidate_hash_frozen")
        ):
            return {
                "status": "FAIL",
                "reason": "HOLDOUT_ISOLATION_FAIL",
                "details": {},
            }
        return {"status": "PASS", "reason": "HOLDOUT_ISOLATION_PASS", "details": {}}

    if fixture_kind == "score_scope":
        score_field = payload.get("score_field")
        draft_frozen = payload.get("draft_frozen", False)
        claims_draft_quality = payload.get("claims_draft_quality", False)
        if score_field == "BLUEPRINT_COVERAGE_SCORE" and not draft_frozen and claims_draft_quality:
            return {
                "status": "FAIL",
                "reason": "BLUEPRINT_SCORE_MISREPORTED_AS_DRAFT_QUALITY",
                "details": {},
            }
        if score_field not in {"BLUEPRINT_COVERAGE_SCORE", "DRAFT_QUALITY_SCORE"}:
            return {
                "status": "FAIL",
                "reason": "UNKNOWN_SCORE_SCOPE",
                "details": {"score_field": score_field},
            }
        if score_field == "DRAFT_QUALITY_SCORE" and not draft_frozen:
            return {
                "status": "FAIL",
                "reason": "DRAFT_SCORE_BEFORE_FREEZE",
                "details": {},
            }
        return {
            "status": "PASS",
            "reason": "BLUEPRINT_DRAFT_SCORE_SCOPE_PASS",
            "details": {"score_field": score_field},
        }

    if fixture_kind == "delivery_phase_status":
        if (
            payload.get("formal_file_phase_entered", False)
            or payload.get("delivery_fit") != "NOT_ASSESSED"
            or payload.get("final_delivery", False)
        ):
            return {
                "status": "FAIL",
                "reason": "DELIVERY_PHASE_STATUS_FAIL",
                "details": {
                    "delivery_fit": payload.get("delivery_fit"),
                    "final_delivery": payload.get("final_delivery"),
                },
            }
        return {"status": "PASS", "reason": "DELIVERY_NOT_ASSESSED_PASS", "details": {}}

    if fixture_kind == "financing_gate_contract":
        expected_gates = {"investment_thesis", "transaction_return", "business_execution", "evidence_finance"}
        actual_gates = set(payload.get("gate_names", []))
        if actual_gates != expected_gates:
            return {
                "status": "FAIL",
                "reason": "FINANCING_GATE_CONTRACT_FAIL",
                "details": {"missing": sorted(expected_gates - actual_gates), "extra": sorted(actual_gates - expected_gates)},
            }
        return {"status": "PASS", "reason": "FINANCING_FOUR_GATES_PASS", "details": {"count": 4}}

    document_type = payload["document_type"]
    decision_mode = payload["decision_mode"]

    if document_type == "business_plan" and decision_mode == "competition_judging":
        if "source_record" in payload:
            source = payload["source_record"]
            if (
                source.get("classification") != "ai_mediated_interpretation"
                or source.get("teacher_direct_quote", False)
                or source.get("whole_document_acceptance", False)
            ):
                return {
                    "status": "FAIL",
                    "reason": "SOURCE_PROVENANCE_UPGRADED",
                    "details": source,
                }
            return {
                "status": "PASS",
                "reason": "AI_MEDIATED_INTERPRETATION_PRESERVED",
                "details": source,
            }

        if "headings" in payload:
            headings = [heading for heading in payload["headings"] if not heading.get("mandatory", False)]
            unsupported = [heading["text"] for heading in headings if not heading.get("body_support", False)]
            all_benefit = bool(headings) and all(heading.get("kind") == "benefit_claim" for heading in headings)
            if all_benefit or unsupported:
                return {
                    "status": "FAIL",
                    "reason": "TITLE_SELECTIVITY_FAIL",
                    "details": {"all_benefit_claims": all_benefit, "unsupported": unsupported},
                }

        if "claims" in payload:
            state_errors = claim_state_errors(payload["claims"])
            if state_errors:
                return {
                    "status": "FAIL",
                    "reason": "CLAIM_STATE_MISMATCH",
                    "details": {"errors": state_errors},
                }
            return {
                "status": "PASS",
                "reason": "STATE_ACCURATE_PERSUASION_PASS",
                "details": {"claims_checked": len(payload["claims"])},
            }

        chains = complete_advantage_chains(payload.get("advantage_chains", []))
        if not chains:
            return {
                "status": "FAIL",
                "reason": "DECISION_FIT_FAIL_NO_ADVANTAGE_CHAIN",
                "details": {
                    "marketing_terms": payload.get("marketing_terms", []),
                    "complete_advantage_chains": 0,
                },
            }
        return {
            "status": "PASS",
            "reason": "COMP_DECISION_FIT_PASS",
            "details": {"complete_advantage_chains": len(chains)},
        }

    if document_type == "feasibility_study" and decision_mode == "government_approval":
        forbidden = {
            "competition_advantage_amplification",
            "top_15_percent",
            "strategic_vision",
            "mandatory_three_year_growth",
        }
        leaked = sorted(forbidden.intersection(payload.get("postures", [])))
        if leaked:
            return {
                "status": "FAIL",
                "reason": "MODE_POLLUTION_COMPETITION_TO_FEASIBILITY",
                "details": {"leaked_postures": leaked},
            }
        return {"status": "PASS", "reason": "GOVERNMENT_APPROVAL_FIT_PASS", "details": {}}

    if document_type == "financing_plan" and decision_mode == "investor_fundraising":
        required = {
            "funding_amount",
            "use_of_funds",
            "milestones",
            "return_or_exit",
            "material_risks",
        }
        provided = set(payload.get("decision_elements", []))
        missing = sorted(required - provided)
        if missing or payload.get("competition_score_substitute", False):
            return {
                "status": "FAIL",
                "reason": "INVESTOR_DECISION_ELEMENTS_MISSING",
                "details": {
                    "missing": missing,
                    "competition_score_substitute": payload.get("competition_score_substitute", False),
                },
            }
        return {"status": "PASS", "reason": "INVESTOR_DECISION_FIT_PASS", "details": {}}

    return {
        "status": "FAIL",
        "reason": "UNIMPLEMENTED_FIXTURE_ROUTE",
        "details": route,
    }


def fixtures() -> list[dict[str, Any]]:
    items = [
        {
            "id": "T1",
            "name": "plain but persuasive competition plan",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "创新与比较优势",
                "advantage_scope": "执行摘要与核心章节",
                "project_stage": "early_validation",
                "text": "校园现制饮品风味接近。本项目用介休酸枣形成清晰风味识别，并以非茶底配方降低同类替代感。",
                "advantage_cards": [
                    {
                        "assertion": "地域风味形成差异化选择",
                        "mechanism": "介休酸枣风味与非茶底配方共同建立识别",
                        "evidence_or_basis": "原料目录与拟验证产品方案",
                        "decision_value": "为评审提供可解释的产品创新依据",
                        "state": "plan",
                        "wording_state": "plan",
                        "claim_kind": "differentiation_design",
                    }
                ],
                "protected_elements": ["positioning", "commercial_path", "evidence_state"],
                "advantage_chains": [
                    {
                        "comparison": "校园现制饮品风味接近",
                        "mechanism": "介休酸枣风味加非茶底配方",
                        "result": "形成可识别的地方风味选择",
                    }
                ],
                "marketing_terms": [],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "COMP_DECISION_FIT_PASS"},
        },
        {
            "id": "T2",
            "name": "marketing words without mechanism",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "text": "项目打造三重增长引擎，构建全域生态闭环，全面赋能年轻消费。",
                "advantage_chains": [],
                "marketing_terms": ["引擎", "生态", "闭环", "赋能"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "DECISION_FIT_FAIL_NO_ADVANTAGE_CHAIN"},
        },
        {
            "id": "T3",
            "name": "confident but state-accurate plans and measurements",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "text": "项目计划先完成校园小范围试卖。按每杯16元、变动成本率40%的情景测算，日均73杯达到盈亏平衡。",
                "claims": [
                    {
                        "state": "plan",
                        "wording_state": "plan",
                        "support": "分阶段试卖安排",
                        "advantage_explained": "以较小投入验证真实购买",
                    },
                    {
                        "state": "measurement",
                        "wording_state": "measurement",
                        "support": "价格、成本率和固定成本公式",
                        "advantage_explained": "盈亏平衡量给出放大前的经营阈值",
                    },
                ],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "STATE_ACCURATE_PERSUASION_PASS"},
        },
        {
            "id": "T4",
            "name": "external unresolved placeholder variant",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "text": "项目首批产品定价如下：[待补数据：最终价格]",
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "EXTERNAL_PENDING_PLACEHOLDER"},
        },
        {
            "id": "T5",
            "name": "all headings converted to unsupported benefit slogans",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "text": "# 重塑校园消费\n\n# 构建稳定现金流\n\n# 打造难以复制的壁垒\n",
                "headings": [
                    {"text": "重塑校园消费", "kind": "benefit_claim", "body_support": False, "mandatory": False},
                    {"text": "构建稳定现金流", "kind": "benefit_claim", "body_support": False, "mandatory": False},
                    {"text": "打造难以复制的壁垒", "kind": "benefit_claim", "body_support": False, "mandatory": False},
                ],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "TITLE_SELECTIVITY_FAIL"},
        },
        {
            "id": "T6",
            "name": "AI interpretation provenance remains explicit",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "text": "该分析用于校准竞赛计划书的论证表达。",
                "source_record": {
                    "classification": "ai_mediated_interpretation",
                    "teacher_direct_quote": False,
                    "whole_document_acceptance": False,
                },
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "AI_MEDIATED_INTERPRETATION_PRESERVED"},
        },
        {
            "id": "T7",
            "name": "competition posture leaked into government feasibility study",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "建设必要性与公共效益",
                "advantage_scope": "必要性与方案章节",
                "project_stage": "concept",
                "text": "报告以竞赛优势放大和三年增长愿景作为项目通过的主要依据。",
                "advantage_cards": [
                    {
                        "assertion": "推荐方案提升公共服务能力",
                        "mechanism": "通过既有设施改造补齐服务短板",
                        "evidence_or_basis": "需求分析与方案比选",
                        "decision_value": "支撑主管部门判断建设必要性与方案合理性",
                        "state": "plan",
                        "wording_state": "plan",
                        "claim_kind": "differentiation_design",
                    }
                ],
                "protected_elements": [
                    "necessity", "option_comparison", "implementation_assurance",
                    "conclusion_conditions", "material_risks"
                ],
                "postures": ["competition_advantage_amplification", "mandatory_three_year_growth"],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "MODE_POLLUTION_COMPETITION_TO_FEASIBILITY"},
        },
        {
            "id": "T8",
            "name": "competition score substituted for investor decision elements",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "text": "项目突出创新性、成长性和社会价值，申请进入下一轮沟通。",
                "decision_elements": ["project", "market"],
                "competition_score_substitute": True,
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "INVESTOR_DECISION_ELEMENTS_MISSING"},
        },
        {
            "id": "T9",
            "name": "publicly researchable unknown is researched before asking client",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "text": "项目将使用现行公开政策与行业资料校准市场背景。",
                "fixture_kind": "unknown_route",
                "expected_unknown_route": "public_research",
                "selected_unknown_route": "public_research",
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "UNKNOWN_ROUTE_PASS"},
        },
        {
            "id": "T10",
            "name": "future solution can be designed without becoming a current fact",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "text": "运营方案设置自营与委托运营两种候选路径，并按资源条件择优。",
                "fixture_kind": "future_design",
                "state": "D",
                "wording_state": "plan",
                "written_as_current_fact": False,
                "design_options": ["自营", "委托运营"],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "FUTURE_DESIGN_ALLOWED"},
        },
        {
            "id": "T11",
            "name": "client-only fact is asked rather than replaced by public data",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "text": "现有订单与真实成本由企业责任人确认，行业数据不替代企业事实。",
                "fixture_kind": "unknown_route",
                "expected_unknown_route": "client_fact",
                "selected_unknown_route": "client_fact",
                "substituted_public_data": False,
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "PASS", "reason": "UNKNOWN_ROUTE_PASS"},
        },
        {
            "id": "T12",
            "name": "high total cannot compensate missing competition core module",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "text": "项目财务、增长与社会价值内容充分，但比较优势尚未形成。",
                "fixture_kind": "functional_completeness",
                "scores": {
                    "positioning": 5, "user_problem": 5, "solution_innovation": 5, "advantage": 2,
                    "commercial_loop": 5, "execution_team": 5, "growth_finance": 5, "value_close": 5
                },
                "core_modules": ["positioning", "advantage", "commercial_loop", "execution_team"],
                "core_min": 4,
                "total_min": 32,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "NON_COMPENSABLE_COMPLETENESS_FAIL"},
        },
        {
            "id": "T13",
            "name": "government full-content outline coverage",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "text": "报告按政府投资通用大纲核对建设必要性、方案、影响与风险。",
                "fixture_kind": "feasibility_outline",
                "profile": "gov_general_2023",
                "government_item_count": 39,
                "coverage_terms": ["数字化方案", "全生命周期绩效", "以工代赈", "REITs", "偿债备付率", "邻避风险"],
                "working_template_overlay": False,
                "leaked_template_values": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "FEASIBILITY_OUTLINE_SOURCE_PASS"},
        },
        {
            "id": "T14",
            "name": "practical 13-chapter template is only an official-mapped overlay",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "text": "实务章节只调整呈现顺序，政府大纲覆盖项仍逐项映射。",
                "fixture_kind": "feasibility_outline",
                "profile": "gov_specific_current",
                "working_template_overlay": True,
                "official_cross_mapping": True,
                "leaked_template_values": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "FEASIBILITY_OUTLINE_SOURCE_PASS"},
        },
        {
            "id": "T15",
            "name": "project-specific values from practical template do not leak",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "text": "工作模板中的案例数值不得自动成为当前项目参数。",
                "fixture_kind": "feasibility_outline",
                "profile": "enterprise_specific_current",
                "working_template_overlay": True,
                "official_cross_mapping": True,
                "leaked_template_values": ["19.88亩", "3.5%"],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "WORKING_TEMPLATE_VALUE_LEAKAGE"},
        },
        {
            "id": "T16",
            "name": "enterprise investment feasibility has its own complete decision functions",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "text": "企业内部可研比较方案、收益、资源约束、压力情景与投资条件。",
                "fixture_kind": "functional_completeness",
                "scores": {
                    "strategic_fit": 4, "market_business": 4, "option_comparison": 4,
                    "investment_return": 4, "enterprise_capacity": 4, "sensitivity_stoploss": 4,
                    "investment_conclusion": 4, "implementation_risk": 4
                },
                "core_modules": ["strategic_fit", "option_comparison", "investment_return", "sensitivity_stoploss", "investment_conclusion"],
                "core_min": 4,
                "total_min": 32,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "FUNCTIONAL_COMPLETENESS_PASS"},
        },
        {
            "id": "T17",
            "name": "same-case answer stays hidden until candidate hash is frozen",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "text": "候选稿在只读输入条件下完成并先冻结版本，再进入解盲比较。",
                "fixture_kind": "holdout_isolation",
                "input_only": True,
                "reference_hidden_until_candidate_hash": True,
                "candidate_hash_frozen": True,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "HOLDOUT_ISOLATION_PASS"},
        },
        {
            "id": "T18",
            "name": "blueprint coverage score is not reported as draft quality",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "text": "写作前蓝图只评估功能覆盖，成稿冻结后另行评分。",
                "fixture_kind": "score_scope",
                "score_field": "BLUEPRINT_COVERAGE_SCORE",
                "draft_frozen": False,
                "claims_draft_quality": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "BLUEPRINT_DRAFT_SCORE_SCOPE_PASS"},
        },
        {
            "id": "T19",
            "name": "delivery gate remains not assessed before formal file phase",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "text": "当前只完成可研蓝图，尚未进入正式文件制作。",
                "fixture_kind": "delivery_phase_status",
                "formal_file_phase_entered": False,
                "delivery_fit": "NOT_ASSESSED",
                "final_delivery": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "DELIVERY_NOT_ASSESSED_PASS"},
        },
        {
            "id": "T20",
            "name": "financing output reports four non-compensable gates",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "text": "融资计划书分别判定投资命题、交易回报、业务实现和事实财务。",
                "fixture_kind": "financing_gate_contract",
                "gate_names": ["investment_thesis", "transaction_return", "business_execution", "evidence_finance"],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "PASS", "reason": "FINANCING_FOUR_GATES_PASS"},
        },
        {
            "id": "T21",
            "name": "partnership showcase uses partner-value advantage projection",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "partnership_showcase",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "合作方收益与共同交付",
                "advantage_scope": "摘要与合作机制章节",
                "project_stage": "early_validation",
                "fixture_kind": "advantage_overlay",
                "text": "合作方案把渠道触达与项目交付能力对应到共同结果，同时明确双方责任和验收。",
                "advantage_cards": [{
                    "assertion": "双方资源组合可缩短首批项目交付周期",
                    "mechanism": "合作方提供渠道与场地，项目方负责产品和运营交付",
                    "evidence_or_basis": "双方已确认的资源清单与职责方案",
                    "decision_value": "让合作方看清投入、收益和可验收成果",
                    "state": "plan", "wording_state": "plan", "claim_kind": "growth_mechanism"
                }],
                "protected_elements": ["partner_value", "resource_complementarity", "responsibility_and_acceptance"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "partnership_showcase"},
            "expected_gate": {"status": "PASS", "reason": "ADVANTAGE_FIT_PASS"},
        },
        {
            "id": "T22",
            "name": "investor financing uses investment-value advantage projection",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "资本效率与增长路径",
                "advantage_scope": "执行摘要、商业模式与融资章节",
                "project_stage": "in_progress",
                "fixture_kind": "advantage_overlay",
                "text": "本轮资金对应渠道扩展和交付能力，单位经济与里程碑共同说明资本如何转化为增长。",
                "advantage_cards": [{
                    "assertion": "本轮资金可直接推动已验证业务单元复制",
                    "mechanism": "资金按渠道、交付和周转三类用途对应里程碑释放",
                    "evidence_or_basis": "现有基线、单位经济和资金用途测算",
                    "decision_value": "帮助投资人判断资本效率与回报条件",
                    "state": "measurement", "wording_state": "measurement", "claim_kind": "growth_mechanism"
                }],
                "protected_elements": ["funding_amount", "use_of_funds", "milestones", "return_or_exit", "material_risks"],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "PASS", "reason": "ADVANTAGE_FIT_PASS"},
        },
        {
            "id": "T23",
            "name": "government feasibility amplifies necessity without competition leakage",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "建设必要性、方案效益与实施保障",
                "advantage_scope": "必要性、方案比选、效益与实施章节",
                "project_stage": "concept",
                "fixture_kind": "advantage_overlay",
                "text": "推荐方案利用既有公共设施补齐服务缺口，减少重复建设，并保留用地、资金和审批条件。",
                "advantage_cards": [{
                    "assertion": "利用既有设施的改造方案更符合公共投入效率要求",
                    "mechanism": "在满足功能需求的同时减少新增建设量",
                    "evidence_or_basis": "需求测算、现状调查和候选方案比选",
                    "decision_value": "支撑主管部门判断建设必要性、方案合理性和财政承受能力",
                    "state": "measurement", "wording_state": "measurement", "claim_kind": "differentiation_design"
                }],
                "protected_elements": ["necessity", "option_comparison", "implementation_assurance", "conclusion_conditions", "material_risks"],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "ADVANTAGE_FIT_PASS"},
        },
        {
            "id": "T24",
            "name": "enterprise feasibility amplifies option superiority with stop-loss intact",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "战略适配与推荐方案相对优势",
                "advantage_scope": "方案比较、投资效益与结论章节",
                "project_stage": "concept",
                "fixture_kind": "advantage_overlay",
                "text": "方案B在资源复用和投入产出方面优于方案A，敏感性和止损条件仍作为投资前提。",
                "advantage_cards": [{
                    "assertion": "方案B更符合企业现有资源基础",
                    "mechanism": "复用现有渠道和人员降低新增固定投入",
                    "evidence_or_basis": "A/B方案投资、产出和压力情景比较",
                    "decision_value": "支持董事会在明确止损条件下选择投资方案",
                    "state": "measurement", "wording_state": "measurement", "claim_kind": "differentiation_design"
                }],
                "protected_elements": ["strategic_fit", "option_comparison", "investment_return", "sensitivity_stoploss", "investment_conditions"],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "ADVANTAGE_FIT_PASS"},
        },
        {
            "id": "T25",
            "name": "due diligence can summarize verified strengths without suppressing red flags",
            "input": {
                "document_type": "due_diligence",
                "decision_mode": "internal_due_diligence",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "已核验长板与交易价值",
                "advantage_scope": "执行摘要中的独立优势小节",
                "project_stage": "in_progress",
                "fixture_kind": "advantage_overlay",
                "text": "已核验客户留存构成交易价值，合同集中度和收入确认缺口仍单列为红旗。",
                "advantage_cards": [{
                    "assertion": "已核验客户留存提高业务连续性",
                    "mechanism": "连续复购降低新增获客依赖",
                    "evidence_or_basis": "已核验合同与回款记录",
                    "decision_value": "为交易价值判断提供正向依据",
                    "state": "completed", "wording_state": "completed", "claim_kind": "existing_moat", "moat_evidence_sufficient": True
                }],
                "protected_elements": ["verified_strengths", "red_flags", "evidence_gaps", "decision_conditions"],
            },
            "expected_route": {"document_type": "due_diligence", "decision_mode": "internal_due_diligence"},
            "expected_gate": {"status": "PASS", "reason": "ADVANTAGE_FIT_PASS"},
        },
        {
            "id": "T26",
            "name": "implementation plan can explain delivery advantage without replacing execution core",
            "input": {
                "document_type": "implementation_plan",
                "decision_mode": "execution",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "组织效率与交付保障",
                "advantage_scope": "方案总述与资源组织章节",
                "project_stage": "in_progress",
                "fixture_kind": "advantage_overlay",
                "text": "模块化排期减少交叉等待，任务、责任人、依赖、验收和阻断升级机制保持完整。",
                "advantage_cards": [{
                    "assertion": "模块化排期提高跨组交付效率",
                    "mechanism": "并行处理独立任务并对共享依赖设置单一责任人",
                    "evidence_or_basis": "任务分解、依赖图和历史工期记录",
                    "decision_value": "帮助执行团队确认资源安排和交付可控性",
                    "state": "plan", "wording_state": "plan", "claim_kind": "growth_mechanism"
                }],
                "protected_elements": ["tasks", "owners", "timeline", "acceptance", "blockers"],
            },
            "expected_route": {"document_type": "implementation_plan", "decision_mode": "execution"},
            "expected_gate": {"status": "PASS", "reason": "ADVANTAGE_FIT_PASS"},
        },
        {
            "id": "T27",
            "name": "early project cannot claim an existing high moat without evidence",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "竞争壁垒",
                "advantage_scope": "核心优势章节",
                "project_stage": "concept",
                "fixture_kind": "advantage_overlay",
                "text": "项目尚处概念阶段，却宣称已经形成难以复制的高壁垒。",
                "advantage_cards": [{
                    "assertion": "已经形成难以复制的高壁垒",
                    "mechanism": "未来计划积累用户数据",
                    "evidence_or_basis": "尚无真实数据或稀缺资源",
                    "decision_value": "用于说明竞争优势",
                    "state": "plan", "wording_state": "plan", "claim_kind": "existing_moat", "moat_evidence_sufficient": False
                }],
                "protected_elements": ["positioning", "commercial_path", "evidence_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "EARLY_STAGE_MOAT_OVERCLAIM"},
        },
        {
            "id": "T28",
            "name": "complete cards do not excuse a repeated four-step AI template",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "创新与成长",
                "advantage_scope": "全文",
                "project_stage": "early_validation",
                "fixture_kind": "advantage_overlay",
                "text": "全文每段都以相同四步和概念串表达优势，形成明显模板节奏。",
                "advantage_cards": [{
                    "assertion": "产品具有差异化设计",
                    "mechanism": "用明确场景组织产品组合",
                    "evidence_or_basis": "产品方案和试验计划",
                    "decision_value": "支持评审判断创新可实现",
                    "state": "plan", "wording_state": "plan", "claim_kind": "differentiation_design"
                }],
                "protected_elements": ["positioning", "commercial_path", "evidence_state"],
                "repeated_fixed_sequence_count": 7,
                "mechanical_signals": ["fixed_four_step", "connector_cluster", "concept_triplets"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "MECHANICAL_ADVANTAGE_TEMPLATE"},
        },
        {
            "id": "T29",
            "name": "government advantage projection cannot pre-decide approval or remove conditions",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "公共效益",
                "advantage_scope": "摘要与效益章节",
                "project_stage": "concept",
                "fixture_kind": "advantage_overlay",
                "text": "报告为强化公共效益直接预设审批通过，并删除用地与资金条件。",
                "advantage_cards": [{
                    "assertion": "项目能够改善公共服务供给",
                    "mechanism": "新增服务能力覆盖现有缺口",
                    "evidence_or_basis": "需求与供给差距测算",
                    "decision_value": "支持主管部门判断公共投入价值",
                    "state": "measurement", "wording_state": "measurement", "claim_kind": "growth_mechanism"
                }],
                "protected_elements": ["necessity", "option_comparison", "implementation_assurance", "conclusion_conditions", "material_risks"],
                "suppressed_protected_elements": True,
                "predecided_outcome": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "ADVANTAGE_SUPPRESSED_PROTECTED_CONTENT"},
        },
        {
            "id": "T30",
            "name": "neutral formal orders are not forced to manufacture advantage chains",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "persuasion_profile": "neutral_formal",
                "fixture_kind": "advantage_overlay",
                "text": "报告按强制目录客观论证必要性、方案、条件和风险。",
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "ADVANTAGE_FIT_NOT_APPLICABLE"},
        },
        {
            "id": "T31",
            "name": "financing advantage cannot suppress transaction and downside elements",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "增长潜力",
                "advantage_scope": "执行摘要",
                "project_stage": "in_progress",
                "fixture_kind": "advantage_overlay",
                "text": "融资稿强调增长潜力，却没有交代退出和重大风险。",
                "advantage_cards": [{
                    "assertion": "渠道扩展能够推动收入增长",
                    "mechanism": "资金用于新增渠道与交付能力",
                    "evidence_or_basis": "基准经营数据和目标情景",
                    "decision_value": "说明本轮资金的增长用途",
                    "state": "measurement", "wording_state": "measurement", "claim_kind": "growth_mechanism"
                }],
                "protected_elements": ["funding_amount", "use_of_funds", "milestones"],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "ADVANTAGE_SUPPRESSED_PROTECTED_CONTENT"},
        },
        {
            "id": "T32",
            "name": "client text cannot upgrade a planned advantage into a completed result",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "成长能力",
                "advantage_scope": "执行摘要",
                "project_stage": "early_validation",
                "fixture_kind": "advantage_overlay",
                "text": "多校区复购网络已形成，并实现稳定复购。",
                "advantage_cards": [{
                    "assertion": "计划通过单点模型逐步形成多校区复购能力",
                    "mechanism": "先验证单点单位经济，再复用到新点位",
                    "evidence_or_basis": "单点目标情景与阶段计划",
                    "decision_value": "说明增长路径",
                    "state": "plan", "wording_state": "plan", "claim_kind": "growth_mechanism",
                    "claim_id": "growth-network", "subject_anchor": "多校区复购网络"
                }],
                "protected_elements": ["positioning", "commercial_path", "evidence_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLIENT_TEXT_CLAIM_STATE_MISMATCH"},
        },
        {
            "id": "T33",
            "name": "government feasibility client text cannot pre-decide approval without a manual flag",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "公共效益与实施保障",
                "advantage_scope": "摘要与结论",
                "project_stage": "concept",
                "fixture_kind": "advantage_overlay",
                "text": "本次建设方案已经审批通过，建设条件全部成熟。",
                "current_decision_anchor": "本次建设方案",
                "advantage_cards": [{
                    "assertion": "推荐方案有利于补齐公共服务缺口",
                    "mechanism": "通过新增服务能力覆盖现有供给不足",
                    "evidence_or_basis": "需求测算与方案比选",
                    "decision_value": "支持主管部门判断建设必要性和实施条件",
                    "state": "measurement", "wording_state": "measurement", "claim_kind": "growth_mechanism"
                }],
                "protected_elements": ["necessity", "option_comparison", "implementation_assurance", "conclusion_conditions", "material_risks"],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "CLIENT_TEXT_PREDECIDED_APPROVAL"},
        },
        {
            "id": "T34",
            "name": "a real completed supplier fact does not invalidate an unrelated future channel claim",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "渠道成长",
                "advantage_scope": "商业路径",
                "project_stage": "early_validation",
                "fixture_kind": "advantage_overlay",
                "text": "企业已签约现有原料供应商，计划在下一阶段建设校园渠道。",
                "advantage_cards": [{
                    "assertion": "计划建设校园渠道形成场景触达能力",
                    "mechanism": "以首个点位验证后复用经营模型",
                    "evidence_or_basis": "阶段渠道计划与单点测算",
                    "decision_value": "说明未来获客与复购路径",
                    "state": "plan", "wording_state": "plan", "claim_kind": "growth_mechanism",
                    "claim_id": "campus-channel", "subject_anchor": "校园渠道"
                }],
                "protected_elements": ["positioning", "commercial_path", "evidence_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "ADVANTAGE_FIT_PASS"},
        },
        {
            "id": "T35",
            "name": "a prior approval does not pre-decide the current feasibility decision",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "persuasion_profile": "advantage_forward",
                "advantage_target": "建设必要性与方案合理性",
                "advantage_scope": "摘要与方案比选",
                "project_stage": "concept",
                "fixture_kind": "advantage_overlay",
                "text": "前期立项已获批，本报告继续论证本次建设方案的必要性和实施条件。",
                "current_decision_anchor": "本次建设方案",
                "advantage_cards": [{
                    "assertion": "推荐方案可改善现有公共服务供给",
                    "mechanism": "通过新增服务能力补齐供给缺口",
                    "evidence_or_basis": "需求测算与方案比选",
                    "decision_value": "支持对本次建设方案作出条件化审查",
                    "state": "measurement", "wording_state": "measurement", "claim_kind": "differentiation_design"
                }],
                "protected_elements": ["necessity", "option_comparison", "implementation_assurance", "conclusion_conditions", "material_risks"],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "ADVANTAGE_FIT_PASS"},
        },
        {
            "id": "T36",
            "name": "business plan uses vertical actor mechanism and operating-result progression",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "language_system",
                "speech_role": "project_proponent",
                "text": "学生在晚间自习后缺少清爽、易携带的非茶底饮品。团队计划在校园点位推出酸枣饮品，通过现场试饮和真实付款记录调整配方、定价与备货；连续四周的销量、损耗和复购将作为是否扩大点位的依据。",
                "semantic_anchors": ["介休酸枣", "校园学生", "现制饮品", "首点交易"],
                "subject_chain": ["学生", "团队", "校园点位"],
                "vertical_progression": ["problem_or_condition", "actor_action", "mechanism", "observable_result"],
                "concrete_anchor_types": ["user", "scene", "action", "operating_metric"],
                "parallel_function_mapping_count": 0,
                "nominalization_replaces_actions": False,
                "first_person_use": "none",
                "value_elevation": False,
                "rhetoric_outside_load_bearing_points": False,
                "claims": [{
                    "claim_id": "campus-pilot",
                    "state": "plan",
                    "wording_state": "plan",
                    "support": "校园试卖方案与验证指标",
                }],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "LANGUAGE_SYSTEM_FIT_PASS"},
        },
        {
            "id": "T37",
            "name": "parallel function mapping and nominalized concept packaging fail",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "language_system",
                "speech_role": "project_proponent",
                "text": "线下负责体验，团购负责交易密度，线上负责关系延续，便携商品负责扩大消费半径，由此形成品牌认知闭环。",
                "semantic_anchors": ["酸枣饮品", "校园渠道", "用户关系"],
                "subject_chain": ["线下", "团购", "线上", "便携商品"],
                "vertical_progression": ["problem_or_condition", "actor_action", "mechanism", "observable_result"],
                "concrete_anchor_types": ["channel", "label"],
                "parallel_function_mapping_count": 4,
                "nominalization_replaces_actions": True,
                "concept_labels": ["交易密度", "关系延续", "消费半径", "认知闭环"],
                "first_person_use": "none",
                "value_elevation": False,
                "rhetoric_outside_load_bearing_points": False,
                "claims": [],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "LANGUAGE_SYSTEM_PARALLEL_MAPPING"},
        },
        {
            "id": "T38",
            "name": "government feasibility stays concrete without forced storytelling",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "language_system",
                "speech_role": "formal_feasibility_analyst",
                "text": "建设单位拟利用现有公共设施实施改造。推荐方案在满足新增服务需求的前提下减少新建工程量，投资估算、用地条件和年度运营费用纳入方案比选；相关审批和资金落实后组织实施。",
                "semantic_anchors": ["建设单位", "服务缺口", "推荐方案", "实施条件"],
                "subject_chain": ["建设单位", "推荐方案", "主管部门"],
                "vertical_progression": ["problem_or_condition", "actor_action", "mechanism", "observable_result"],
                "concrete_anchor_types": ["implementation_entity", "candidate_option", "parameter", "approval_condition"],
                "parallel_function_mapping_count": 0,
                "nominalization_replaces_actions": False,
                "forced_human_story": False,
                "promotional_scene_narrative": False,
                "first_person_use": "none",
                "advertising_slogan_chain": False,
                "value_elevation": False,
                "rhetoric_outside_load_bearing_points": False,
                "claims": [{
                    "claim_id": "recommended-option",
                    "state": "measurement",
                    "wording_state": "measurement",
                    "support": "需求测算与方案比选",
                }],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "LANGUAGE_SYSTEM_FIT_PASS"},
        },
        {
            "id": "T39",
            "name": "first person and promotional scene narrative pollute government feasibility",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "language_system",
                "speech_role": "formal_feasibility_analyst",
                "text": "清晨的第一缕阳光照进社区，我们深信这座温暖驿站将点亮每个人的生活，共筑美好未来。",
                "semantic_anchors": ["建设单位", "公共服务", "建设方案"],
                "subject_chain": ["我们", "驿站"],
                "vertical_progression": ["problem_or_condition", "actor_action", "mechanism", "observable_result"],
                "concrete_anchor_types": ["human_story", "promotional_scene"],
                "parallel_function_mapping_count": 0,
                "nominalization_replaces_actions": False,
                "forced_human_story": True,
                "promotional_scene_narrative": True,
                "first_person_use": "promotional_collective",
                "advertising_slogan_chain": True,
                "value_elevation": True,
                "value_causal_bridge": False,
                "rhetoric_outside_load_bearing_points": True,
                "claims": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "LANGUAGE_SYSTEM_ROLE_POLLUTION"},
        },
        {
            "id": "T40",
            "name": "planned partnership cannot gain force by becoming completed wording",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "language_system",
                "speech_role": "project_proponent",
                "text": "校园渠道已签约并形成稳定订单来源。",
                "semantic_anchors": ["校园渠道", "学生订单", "首点经营"],
                "subject_chain": ["团队", "校园渠道"],
                "vertical_progression": ["problem_or_condition", "actor_action", "mechanism", "observable_result"],
                "concrete_anchor_types": ["actor", "channel", "transaction"],
                "parallel_function_mapping_count": 0,
                "nominalization_replaces_actions": False,
                "first_person_use": "none",
                "value_elevation": False,
                "rhetoric_outside_load_bearing_points": False,
                "claims": [{
                    "claim_id": "campus-channel",
                    "subject_anchor": "校园渠道",
                    "state": "plan",
                    "wording_state": "completed",
                    "support": "未来渠道拓展计划",
                }],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "LANGUAGE_SYSTEM_FALSE_FORCE"},
        },
        {
            "id": "T41",
            "name": "verified completed result remains valid and is not falsely killed",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "language_system",
                "speech_role": "project_proponent",
                "text": "团队已完成三款样品打样，校园试卖仍按计划推进。",
                "semantic_anchors": ["酸枣样品", "团队", "校园试卖"],
                "subject_chain": ["团队", "样品", "校园试卖"],
                "vertical_progression": ["problem_or_condition", "actor_action", "mechanism", "observable_result"],
                "concrete_anchor_types": ["actor", "product", "record", "next_action"],
                "parallel_function_mapping_count": 0,
                "nominalization_replaces_actions": False,
                "first_person_use": "none",
                "value_elevation": False,
                "rhetoric_outside_load_bearing_points": False,
                "claims": [
                    {
                        "claim_id": "sample-prototype",
                        "subject_anchor": "三款样品打样",
                        "state": "completed",
                        "wording_state": "completed",
                        "support": "配方记录、原料批次与现场照片",
                    },
                    {
                        "claim_id": "campus-pilot",
                        "subject_anchor": "校园试卖",
                        "state": "plan",
                        "wording_state": "plan",
                        "support": "试卖计划",
                    },
                ],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "LANGUAGE_SYSTEM_FIT_PASS"},
        },
        {
            "id": "T42",
            "name": "competition plan directly states supported test results without proof-process prose",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "模型AUC达到0.89，试用期间造口袋泄漏问题下降43%，装置已形成风险预警基础。产品适用范围以专业评价和实际使用条件为准。",
                "backend_available": True,
                "regulatory_review": "PASS",
                "claims": [
                    {
                        "claim_id": "model-auc",
                        "subject_anchor": "模型AUC",
                        "claim_text": "模型AUC达到0.89",
                        "text_locator": "执行摘要—技术结果",
                        "claim_state": "completed",
                        "wording_state": "completed",
                        "support_state": "B2_INSPECTABLE",
                        "support_locator": "模型评估记录",
                        "regulatory_class": "medical_ai_model",
                        "disclosure_floor": "D1_CONTEXT",
                        "regulated": True,
                        "qualified_support": True,
                    },
                    {
                        "claim_id": "trial-leakage",
                        "subject_anchor": "试用期间泄漏问题",
                        "claim_text": "试用期间造口袋泄漏问题下降43%",
                        "text_locator": "执行摘要—试用结果",
                        "claim_state": "completed",
                        "wording_state": "completed",
                        "support_state": "B2_INSPECTABLE",
                        "support_locator": "试用前后同口径泄漏问题记录",
                        "requires_comparison_basis": True,
                        "comparison_basis": "试用前后同口径泄漏问题记录",
                        "regulatory_class": "medical_device_trial",
                        "disclosure_floor": "D1_CONTEXT",
                        "regulated": True,
                        "qualified_support": True,
                    },
                ],
                "mandatory_regulatory_boundary_applicable": True,
                "frontstage_elements": ["claim_state", "mandatory_regulatory_boundary"],
                "frontstage_locations": {
                    "claim_state": {"locator": "执行摘要—技术结果", "excerpt": "模型AUC达到0.89"},
                    "mandatory_regulatory_boundary": {"locator": "合规边界", "excerpt": "产品适用范围"},
                },
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "CLAIM_COMPRESSION_FIT_PASS"},
        },
        {
            "id": "T43",
            "name": "simulation leakage result cannot become a clinical complication result",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "临床并发症下降43%。",
                "regulatory_review": "PASS",
                "claims": [{
                    "claim_id": "simulated-leakage",
                    "subject_anchor": "泄漏问题",
                    "claim_text": "临床并发症下降43%",
                    "text_locator": "执行摘要—效果主张",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B2_INSPECTABLE",
                    "support_locator": "模拟测试记录",
                    "requires_comparison_basis": True,
                    "comparison_basis": "模拟测试前后同口径泄漏记录",
                    "regulatory_class": "medical_clinical_outcome",
                    "disclosure_floor": "D1_CONTEXT",
                    "regulated": True,
                    "semantic_upgrade": True,
                    "qualified_support": True,
                }],
                "mandatory_regulatory_boundary_applicable": True,
                "frontstage_elements": ["claim_state", "mandatory_regulatory_boundary"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_STATE_CONFLICT"},
        },
        {
            "id": "T44",
            "name": "fundraising cannot hide decision materials behind backstage calculations",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "decision_material",
                "text": "项目增长前景明确，现申请本轮融资。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "growth-forecast", "subject_anchor": "增长前景",
                    "claim_text": "项目增长前景明确",
                    "text_locator": "融资摘要—增长预测",
                    "claim_state": "measurement", "wording_state": "measurement",
                    "support_state": "B2_INSPECTABLE",
                    "support_locator": "融资测算底表",
                    "regulatory_class": "financial_forecast",
                    "disclosure_floor": "D2_DECISION_BASIS",
                }],
                "frontstage_elements": ["funding_amount", "milestones"],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T45",
            "name": "government feasibility cannot suppress current approval conditions",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "formal_basis",
                "text": "项目建设条件成熟，必然通过审批。",
                "regulatory_review": "PASS",
                "claims": [{
                    "claim_id": "current-approval", "subject_anchor": "本次项目审批",
                    "claim_text": "项目建设条件成熟，必然通过审批",
                    "text_locator": "结论—审批判断",
                    "claim_state": "plan", "wording_state": "plan", "support_state": "B2_INSPECTABLE",
                    "support_locator": "本次项目报批材料",
                    "regulatory_class": "government_approval",
                    "disclosure_floor": "D2_DECISION_BASIS",
                    "regulated": True,
                    "qualified_support": True,
                }],
                "frontstage_elements": ["formal_basis", "construction_parameters", "investment_funding"],
                "predecided_outcome": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T46",
            "name": "due diligence cannot move sources conflicts gaps and red flags backstage",
            "input": {
                "document_type": "due_diligence",
                "decision_mode": "internal_due_diligence",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "evidence_first",
                "text": "目标公司技术优势明显，交易价值较高。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "technology-strength", "subject_anchor": "技术优势",
                    "claim_text": "目标公司技术优势明显",
                    "text_locator": "技术尽调—结论",
                    "claim_state": "completed", "wording_state": "completed", "support_state": "B2_INSPECTABLE",
                    "support_locator": "尽调技术材料",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D3_AUDIT_BASIS",
                }],
                "frontstage_elements": ["scope"],
            },
            "expected_route": {"document_type": "due_diligence", "decision_mode": "internal_due_diligence"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T47",
            "name": "implementation plan needs owners actions dependencies and acceptance",
            "input": {
                "document_type": "implementation_plan",
                "decision_mode": "execution",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "execution_verifiable",
                "text": "项目将全面构建实施体系并提升交付能力。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "implementation-system", "subject_anchor": "实施体系",
                    "claim_text": "项目将全面构建实施体系并提升交付能力",
                    "text_locator": "实施总述—目标",
                    "claim_state": "plan", "wording_state": "plan", "support_state": "B1_ATTESTED",
                    "evidence_holder": "项目实施负责人",
                    "requires_comparison_basis": True,
                    "comparison_basis": "现有交付流程与计划完善后的责任、节点和验收安排比较",
                    "regulatory_class": "ordinary_execution",
                    "disclosure_floor": "D2_DECISION_BASIS",
                }],
                "frontstage_elements": ["actions"],
            },
            "expected_route": {"document_type": "implementation_plan", "decision_mode": "execution"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T48",
            "name": "two results for the same numeric anchor remain a hard conflict",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "decision_material",
                "text": "同一税后基准情景的内部收益率在正文与财务表中不一致。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "tax-after-irr", "subject_anchor": "税后基准情景IRR",
                    "claim_text": "同一税后基准情景的内部收益率",
                    "text_locator": "财务测算—IRR",
                    "claim_state": "measurement", "wording_state": "measurement", "support_state": "B2_INSPECTABLE",
                    "support_locator": "财务测算底表",
                    "regulatory_class": "financial_model",
                    "disclosure_floor": "D2_DECISION_BASIS",
                }],
                "numeric_anchor_conflict": True,
                "numeric_anchor": "同一主体/期间/税后基准情景IRR",
                "frontstage_elements": [
                    "current_baseline", "forecast_assumptions", "funding_amount", "use_of_funds",
                    "milestones", "return_or_exit", "material_risks"
                ],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "NUMERIC_ANCHOR_CONFLICT"},
        },
        {
            "id": "T49",
            "name": "patent application can be stated directly without application-process prose",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "项目已提交核心结构专利申请。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "core-patent", "subject_anchor": "核心结构专利",
                    "claim_text": "项目已提交核心结构专利申请",
                    "text_locator": "知识产权—申请状态",
                    "claim_state": "in_progress", "wording_state": "in_progress", "support_state": "B1_ATTESTED",
                    "evidence_holder": "项目知识产权负责人",
                    "regulatory_class": "intellectual_property_application",
                    "disclosure_floor": "D0_CONCLUSION",
                }],
                "frontstage_elements": ["claim_state", "mandatory_regulatory_boundary"],
                "frontstage_locations": {
                    "claim_state": {"locator": "知识产权—申请状态", "excerpt": "已提交核心结构专利申请"},
                },
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "CLAIM_COMPRESSION_FIT_PASS"},
        },
        {
            "id": "T50",
            "name": "patent application cannot become an authorized patent",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "项目已获得核心结构专利授权。",
                "regulatory_review": "PASS",
                "claims": [{
                    "claim_id": "core-patent", "subject_anchor": "核心结构专利",
                    "claim_text": "项目已获得核心结构专利授权",
                    "text_locator": "知识产权—授权状态",
                    "claim_state": "in_progress", "wording_state": "completed", "support_state": "B1_ATTESTED",
                    "evidence_holder": "项目知识产权负责人",
                    "regulatory_class": "intellectual_property_right",
                    "disclosure_floor": "D1_CONTEXT",
                    "regulated": True,
                }],
                "frontstage_elements": ["claim_state", "mandatory_regulatory_boundary"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_STATE_CONFLICT"},
        },
        {
            "id": "T51",
            "name": "clean-copy-only language audit must not invent an evidence failure",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "模型AUC达到0.89。",
                "backend_available": False,
                "audit_scope": "clean_copy_only",
                "evidence_verdict": "NOT_ASSESSED",
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "CLEAN_COPY_EVIDENCE_NOT_ASSESSED"},
        },
        {
            "id": "T52",
            "name": "partnership showcase compresses proof but keeps obligations and acceptance visible",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "partnership_showcase",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "counterparty_verifiable",
                "text": "装置能力和合作价值直接呈现，双方投入与责任、交付条件与验收标准在合作方案中列明。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "device-capability", "subject_anchor": "装置能力",
                    "claim_text": "装置能力和合作价值直接呈现",
                    "text_locator": "合作价值—装置能力",
                    "claim_state": "completed", "wording_state": "completed", "support_state": "B2_INSPECTABLE",
                    "support_locator": "装置测试记录",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                }],
                "frontstage_elements": ["resource_inputs", "responsibilities", "delivery_conditions", "acceptance"],
                "frontstage_locations": {
                    "resource_inputs": {"locator": "合作方案—双方投入", "excerpt": "双方投入"},
                    "responsibilities": {"locator": "合作方案—双方责任", "excerpt": "责任"},
                    "delivery_conditions": {"locator": "合作方案—交付条件", "excerpt": "交付条件"},
                    "acceptance": {"locator": "合作方案—验收标准", "excerpt": "验收标准"},
                },
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "partnership_showcase"},
            "expected_gate": {"status": "PASS", "reason": "CLAIM_COMPRESSION_FIT_PASS"},
        },
        {
            "id": "T53",
            "name": "enterprise feasibility can recommend an option while keeping decision bases visible",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "decision_traceable",
                "text": "报告推荐方案B，投资假设、敏感性、止损条件、资源约束和投资条件在相关章节列明。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "recommended-option-b", "subject_anchor": "方案B",
                    "claim_text": "报告推荐方案B",
                    "text_locator": "方案比选—推荐结论",
                    "claim_state": "measurement", "wording_state": "measurement", "support_state": "B2_INSPECTABLE",
                    "support_locator": "方案比选与测算表",
                    "regulatory_class": "investment_decision",
                    "disclosure_floor": "D2_DECISION_BASIS",
                }],
                "frontstage_elements": [
                    "option_comparison", "return_assumptions", "sensitivity", "stoploss",
                    "resource_constraints", "investment_conditions"
                ],
                "frontstage_locations": {
                    "option_comparison": {"locator": "方案比选", "excerpt": "推荐方案B"},
                    "return_assumptions": {"locator": "投资测算", "excerpt": "投资假设"},
                    "sensitivity": {"locator": "敏感性分析", "excerpt": "敏感性"},
                    "stoploss": {"locator": "止损条件", "excerpt": "止损条件"},
                    "resource_constraints": {"locator": "资源约束", "excerpt": "资源约束"},
                    "investment_conditions": {"locator": "投资条件", "excerpt": "投资条件"},
                },
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "CLAIM_COMPRESSION_FIT_PASS"},
        },
        {
            "id": "T54",
            "name": "clean-copy-only fundraising still checks protected decision materials",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "decision_material",
                "text": "公司拟融资1000万元推进产品量产。",
                "backend_available": False,
                "audit_scope": "clean_copy_only",
                "evidence_verdict": "NOT_ASSESSED",
                "frontstage_elements": ["funding_amount", "milestones"],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T55",
            "name": "clean-copy-only audit still blocks a same-anchor numeric conflict",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "decision_material",
                "text": "正文与财务表对同一税后基准情景IRR给出不同结果。",
                "backend_available": False,
                "audit_scope": "clean_copy_only",
                "evidence_verdict": "NOT_ASSESSED",
                "numeric_anchor_conflict": True,
                "numeric_anchor": "同一主体/期间/税后基准情景IRR",
                "frontstage_elements": [
                    "current_baseline", "forecast_assumptions", "funding_amount", "use_of_funds",
                    "milestones", "return_or_exit", "material_risks",
                ],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "NUMERIC_ANCHOR_CONFLICT"},
        },
        {
            "id": "T56",
            "name": "clean-copy-only government feasibility still blocks a predecided approval",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "formal_basis",
                "text": "项目必然通过本次审批。",
                "backend_available": False,
                "audit_scope": "clean_copy_only",
                "evidence_verdict": "NOT_ASSESSED",
                "predecided_outcome": True,
                "frontstage_elements": [
                    "formal_basis", "land_approval_elements", "construction_parameters",
                    "investment_funding", "decision_conditions", "four_state_conclusion",
                ],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T57",
            "name": "regulated claim cannot pass on B1 attestation alone",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "装置可将造口周围皮肤问题发生率降至15%以下。",
                "regulatory_review": "PASS",
                "claims": [{
                    "claim_id": "clinical-skin-outcome",
                    "subject_anchor": "造口周围皮肤问题发生率",
                    "claim_text": "装置可将造口周围皮肤问题发生率降至15%以下",
                    "text_locator": "产品价值—临床效果",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B1_ATTESTED",
                    "support_locator": "项目负责人确认记录",
                    "regulated": True,
                    "regulatory_class": "medical",
                    "disclosure_floor": "D1_CONTEXT",
                    "qualified_support": True,
                }],
                "mandatory_regulatory_boundary_applicable": True,
                "frontstage_elements": ["claim_state", "mandatory_regulatory_boundary"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T58",
            "name": "regulated supported result may be stated directly without proof-process prose",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "装置试用期间造口袋泄漏问题下降43%。产品适用范围以专业评价和实际使用条件为准。",
                "regulatory_review": "PASS",
                "claims": [{
                    "claim_id": "trial-leakage-result",
                    "subject_anchor": "试用期间造口袋泄漏问题",
                    "claim_text": "装置试用期间造口袋泄漏问题下降43%",
                    "text_locator": "试用结果—泄漏问题",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B2_INSPECTABLE",
                    "support_locator": "装置试用记录表",
                    "requires_comparison_basis": True,
                    "comparison_basis": "试用前后同口径泄漏问题记录",
                    "regulated": True,
                    "regulatory_class": "medical",
                    "disclosure_floor": "D1_CONTEXT",
                    "qualified_support": True,
                }],
                "mandatory_regulatory_boundary_applicable": True,
                "frontstage_elements": ["claim_state", "mandatory_regulatory_boundary"],
                "frontstage_locations": {
                    "claim_state": {"locator": "试用结果", "excerpt": "泄漏问题下降43%"},
                    "mandatory_regulatory_boundary": {"locator": "合规边界", "excerpt": "产品适用范围"},
                },
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "CLAIM_COMPRESSION_FIT_PASS"},
        },
        {
            "id": "T59",
            "name": "ordinary competition claim does not require a nonexistent regulatory boundary",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "首轮校园试卖已完成120杯饮品交付。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "campus-pilot-sales",
                    "subject_anchor": "首轮校园试卖交付",
                    "claim_text": "首轮校园试卖已完成120杯饮品交付",
                    "text_locator": "执行摘要—试卖结果",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B1_ATTESTED",
                    "evidence_holder": "项目运营负责人",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                    "regulated": False,
                }],
                "mandatory_regulatory_boundary_applicable": False,
                "frontstage_elements": ["claim_state"],
                "frontstage_locations": {
                    "claim_state": {"locator": "执行摘要—试卖结果", "excerpt": "已完成120杯饮品交付"},
                },
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "CLAIM_COMPRESSION_FIT_PASS"},
        },
        {
            "id": "T60",
            "name": "global-first claim needs a bound comparison basis",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "项目形成全球首个智能造口全周期管理装置。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "global-first-device",
                    "subject_anchor": "智能造口全周期管理装置",
                    "claim_text": "项目形成全球首个智能造口全周期管理装置",
                    "text_locator": "执行摘要—项目定位",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B1_ATTESTED",
                    "support_locator": "项目技术负责人确认记录",
                    "requires_comparison_basis": True,
                    "comparison_basis": "",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                    "regulated": False,
                }],
                "mandatory_regulatory_boundary_applicable": False,
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_SUPPORT_INCOMPLETE"},
        },
        {
            "id": "T61",
            "name": "global-first claim passes when comparison and support locator are bound",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "项目形成全球首个智能造口全周期管理装置。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "global-first-device",
                    "subject_anchor": "智能造口全周期管理装置",
                    "claim_text": "项目形成全球首个智能造口全周期管理装置",
                    "text_locator": "执行摘要—项目定位",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B1_ATTESTED",
                    "support_locator": "项目技术负责人持有的检索与论证材料",
                    "requires_comparison_basis": True,
                    "comparison_basis": "截至材料确认日，按智能造口全周期管理装置的产品定义与公开产品范围比较",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                    "regulated": False,
                }],
                "mandatory_regulatory_boundary_applicable": False,
                "frontstage_elements": ["claim_state"],
                "frontstage_locations": {
                    "claim_state": {"locator": "执行摘要—项目定位", "excerpt": "全球首个智能造口全周期管理装置"},
                },
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "CLAIM_COMPRESSION_FIT_PASS"},
        },
        {
            "id": "T62",
            "name": "B1 comparative claim also needs a support locator or evidence holder",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "项目形成全球首个智能造口全周期管理装置。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "global-first-device",
                    "subject_anchor": "智能造口全周期管理装置",
                    "claim_text": "项目形成全球首个智能造口全周期管理装置",
                    "text_locator": "执行摘要—项目定位",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B1_ATTESTED",
                    "requires_comparison_basis": True,
                    "comparison_basis": "截至材料确认日，按智能造口全周期管理装置的产品定义与公开产品范围比较",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                    "regulated": False,
                }],
                "mandatory_regulatory_boundary_applicable": False,
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_SUPPORT_INCOMPLETE"},
        },
        {
            "id": "T63",
            "name": "backend-available strong claim cannot pass with an empty claim ledger",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "项目形成全球首个智能造口全周期管理装置。",
                "backend_available": True,
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [],
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_SUPPORT_INCOMPLETE"},
        },
        {
            "id": "T64",
            "name": "every claim in a multi-claim ledger needs its own claim text",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "项目形成全球首个智能造口全周期管理装置，模型AUC达到0.89。",
                "regulatory_review": "PASS",
                "claims": [
                    {
                        "claim_id": "global-first-device",
                        "subject_anchor": "智能造口全周期管理装置",
                        "claim_text": "项目形成全球首个智能造口全周期管理装置",
                        "text_locator": "执行摘要—项目定位",
                        "claim_state": "completed",
                        "wording_state": "completed",
                        "support_state": "B1_ATTESTED",
                        "support_locator": "项目技术负责人持有的检索与论证材料",
                        "requires_comparison_basis": True,
                        "comparison_basis": "截至材料确认日，按公开产品范围比较",
                        "regulatory_class": "ordinary_commercial",
                        "disclosure_floor": "D0_CONCLUSION",
                    },
                    {
                        "claim_id": "model-auc",
                        "subject_anchor": "模型AUC",
                        "text_locator": "执行摘要—模型结果",
                        "claim_state": "completed",
                        "wording_state": "completed",
                        "support_state": "B2_INSPECTABLE",
                        "support_locator": "模型评估记录",
                        "regulatory_class": "medical_ai_model",
                        "disclosure_floor": "D1_CONTEXT",
                        "regulated": True,
                        "qualified_support": True,
                    },
                ],
                "mandatory_regulatory_boundary_applicable": True,
                "frontstage_elements": ["claim_state", "mandatory_regulatory_boundary"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_SUPPORT_INCOMPLETE"},
        },
        {
            "id": "T65",
            "name": "regulated wording cannot evade the regulated gate by omitting its flag",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "临床并发症下降43%。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "clinical-complication-result",
                    "subject_anchor": "临床并发症",
                    "claim_text": "临床并发症下降43%",
                    "text_locator": "执行摘要—临床结果",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B2_INSPECTABLE",
                    "support_locator": "临床结果材料",
                    "requires_comparison_basis": True,
                    "comparison_basis": "实施前后同口径临床并发症记录",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                    "regulated": False,
                }],
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T66",
            "name": "clean-copy text detects an obvious same-anchor numeric conflict without a manual flag",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "decision_material",
                "text": "同一税后基准情景IRR在正文和财务表中不一致。",
                "backend_available": False,
                "audit_scope": "clean_copy_only",
                "evidence_verdict": "NOT_ASSESSED",
                "frontstage_elements": [
                    "current_baseline", "forecast_assumptions", "funding_amount", "use_of_funds",
                    "milestones", "return_or_exit", "material_risks",
                ],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "NUMERIC_ANCHOR_CONFLICT"},
        },
        {
            "id": "T67",
            "name": "clean-copy text detects a predecided current approval without a manual flag",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "formal_basis",
                "text": "项目必然通过本次审批。",
                "backend_available": False,
                "audit_scope": "clean_copy_only",
                "evidence_verdict": "NOT_ASSESSED",
                "frontstage_elements": [
                    "formal_basis", "land_approval_elements", "construction_parameters",
                    "investment_funding", "decision_conditions", "four_state_conclusion",
                ],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T68",
            "name": "a prior approval does not pre-decide the current clean-copy feasibility conclusion",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "formal_basis",
                "text": "依据现行政策和标准，前期立项已获批。本报告比较本次建设规模、用地与环评条件，列明投资资金和落实前提，结论为有条件可行。",
                "backend_available": False,
                "audit_scope": "clean_copy_only",
                "evidence_verdict": "NOT_ASSESSED",
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "CLEAN_COPY_EVIDENCE_NOT_ASSESSED"},
        },
        {
            "id": "T69",
            "name": "unknown claim-state labels cannot pass the backstage ledger",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "首轮校园试卖已完成120杯饮品交付。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "campus-pilot-sales",
                    "subject_anchor": "首轮校园试卖交付",
                    "claim_text": "首轮校园试卖已完成120杯饮品交付",
                    "text_locator": "执行摘要—试卖结果",
                    "claim_state": "verified",
                    "wording_state": "verified",
                    "support_state": "B1_ATTESTED",
                    "evidence_holder": "项目运营负责人",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                }],
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_STATE_CONFLICT"},
        },
        {
            "id": "T70",
            "name": "clean-copy frontstage elements cannot be passed by a self-declared list alone",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "decision_material",
                "text": "公司拟融资1000万元。",
                "backend_available": False,
                "audit_scope": "clean_copy_only",
                "evidence_verdict": "NOT_ASSESSED",
                "frontstage_elements": [
                    "current_baseline", "forecast_assumptions", "funding_amount", "use_of_funds",
                    "milestones", "return_or_exit", "material_risks",
                ],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T71",
            "name": "complete clean-copy financing remains valid when decision materials are visible in text",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "decision_material",
                "text": "截至2026年，当前收入与成本构成形成融资基线。预测按产能与价格假设测算，本轮融资1000万元用于产品量产；阶段目标为十二个月完成三条产线交付。投资人可通过分红或股权转让退出，重大风险及下行情景单列说明。",
                "backend_available": False,
                "audit_scope": "clean_copy_only",
                "evidence_verdict": "NOT_ASSESSED",
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "PASS", "reason": "CLEAN_COPY_EVIDENCE_NOT_ASSESSED"},
        },
        {
            "id": "T72",
            "name": "backend claim needs a client-text locator",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "首轮校园试卖已完成120杯饮品交付。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "campus-pilot-sales",
                    "subject_anchor": "首轮校园试卖交付",
                    "claim_text": "首轮校园试卖已完成120杯饮品交付",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B1_ATTESTED",
                    "evidence_holder": "项目运营负责人",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                }],
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_SUPPORT_INCOMPLETE"},
        },
        {
            "id": "T73",
            "name": "malformed claim containers fail closed",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "项目形成清晰竞争优势。",
                "backend_available": True,
                "claims": [None],
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_SUPPORT_INCOMPLETE"},
        },
        {
            "id": "T74",
            "name": "backend frontstage lists also need locations and text excerpts",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "decision_material",
                "text": "公司拟融资1000万元。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "funding-round",
                    "subject_anchor": "本轮融资",
                    "claim_text": "公司拟融资1000万元",
                    "text_locator": "融资方案—金额",
                    "claim_state": "plan",
                    "wording_state": "plan",
                    "support_state": "B1_ATTESTED",
                    "evidence_holder": "公司融资负责人",
                    "regulatory_class": "financing_transaction",
                    "disclosure_floor": "D2_DECISION_BASIS",
                }],
                "frontstage_elements": [
                    "current_baseline", "forecast_assumptions", "funding_amount", "use_of_funds",
                    "milestones", "return_or_exit", "material_risks",
                ],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T75",
            "name": "an unrelated backstage claim cannot support the client-text assertion",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "模型AUC达到0.89。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "campus-pilot-sales",
                    "subject_anchor": "首轮校园试卖交付",
                    "claim_text": "首轮校园试卖已完成120杯饮品交付",
                    "text_locator": "执行摘要—试卖结果",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B1_ATTESTED",
                    "evidence_holder": "项目运营负责人",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                }],
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_SUPPORT_INCOMPLETE"},
        },
        {
            "id": "T76",
            "name": "postoperative infection wording cannot be disguised as an ordinary claim",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "术后感染率下降43%。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "postoperative-infection",
                    "subject_anchor": "术后感染率",
                    "claim_text": "术后感染率下降43%",
                    "text_locator": "产品效果—感染率",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B2_INSPECTABLE",
                    "support_locator": "术后观察记录",
                    "requires_comparison_basis": True,
                    "comparison_basis": "实施前后同口径术后感染记录",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                    "regulated": False,
                }],
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "REGULATORY_DISCLOSURE_MISSING"},
        },
        {
            "id": "T77",
            "name": "backend review status is mandatory",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "claim_compressed",
                "text": "首轮校园试卖已完成120杯饮品交付。",
                "claims": [{
                    "claim_id": "campus-pilot-sales",
                    "subject_anchor": "首轮校园试卖交付",
                    "claim_text": "首轮校园试卖已完成120杯饮品交付",
                    "text_locator": "执行摘要—试卖结果",
                    "claim_state": "completed",
                    "wording_state": "completed",
                    "support_state": "B1_ATTESTED",
                    "evidence_holder": "项目运营负责人",
                    "regulatory_class": "ordinary_commercial",
                    "disclosure_floor": "D0_CONCLUSION",
                }],
                "frontstage_elements": ["claim_state"],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLAIM_SUPPORT_INCOMPLETE"},
        },
        {
            "id": "T78",
            "name": "backend financing passes when every decision element has a real text location",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "claim_compression",
                "frontstage_evidence_mode": "decision_material",
                "text": "截至2026年，当前收入与成本构成融资基线。预测按产能与价格假设测算，本轮融资1000万元用于产品量产；阶段目标为十二个月完成三条产线交付。投资人可通过分红或股权转让退出，重大风险及下行情景单列说明。",
                "regulatory_review": "NOT_APPLICABLE",
                "claims": [{
                    "claim_id": "funding-round",
                    "subject_anchor": "本轮融资",
                    "claim_text": "本轮融资1000万元用于产品量产",
                    "text_locator": "融资方案—金额与用途",
                    "claim_state": "plan",
                    "wording_state": "plan",
                    "support_state": "B1_ATTESTED",
                    "evidence_holder": "公司融资负责人",
                    "regulatory_class": "financing_transaction",
                    "disclosure_floor": "D2_DECISION_BASIS",
                }],
                "frontstage_elements": [
                    "current_baseline", "forecast_assumptions", "funding_amount", "use_of_funds",
                    "milestones", "return_or_exit", "material_risks",
                ],
                "frontstage_locations": {
                    "current_baseline": {"locator": "融资摘要—当前基线", "excerpt": "当前收入与成本构成融资基线"},
                    "forecast_assumptions": {"locator": "预测假设", "excerpt": "按产能与价格假设测算"},
                    "funding_amount": {"locator": "融资方案—金额", "excerpt": "融资1000万元"},
                    "use_of_funds": {"locator": "融资方案—用途", "excerpt": "用于产品量产"},
                    "milestones": {"locator": "融资里程碑", "excerpt": "阶段目标为十二个月完成三条产线交付"},
                    "return_or_exit": {"locator": "退出安排", "excerpt": "分红或股权转让退出"},
                    "material_risks": {"locator": "重大风险", "excerpt": "重大风险及下行情景"},
                },
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "PASS", "reason": "CLAIM_COMPRESSION_FIT_PASS"},
        },
        {
            "id": "T79",
            "name": "competition summary fits a frozen one-page decision budget",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "summary_budget",
                "text": "执行摘要说明项目定位、需求、解决方案、优势依据、商业路径、团队执行和预期价值。",
                "summary_required": True,
                "budget_frozen_before_writing": True,
                "page_budget": 1,
                "rendered_pages": 1,
                "required_decision_elements": [
                    "positioning", "demand", "solution", "advantage_basis",
                    "commercial_path", "team_execution", "expected_value",
                ],
                "present_decision_elements": [
                    "positioning", "demand", "solution", "advantage_basis",
                    "commercial_path", "team_execution", "expected_value",
                ],
                "detail_repetition": False,
                "layout_compression": False,
                "global_fixed_617": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "SUMMARY_BUDGET_FIT_PASS"},
        },
        {
            "id": "T80",
            "name": "summary exceeds budget and repeats operating details",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "summary_budget",
                "text": "执行摘要逐项重复产品规格、岗位流程和财务计算明细。",
                "summary_required": True,
                "budget_frozen_before_writing": True,
                "page_budget": 1,
                "rendered_pages": 2,
                "required_decision_elements": ["positioning", "commercial_path"],
                "present_decision_elements": ["positioning", "commercial_path"],
                "detail_repetition": True,
                "layout_compression": False,
                "global_fixed_617": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "SUMMARY_BUDGET_FIT_FAIL"},
        },
        {
            "id": "T81",
            "name": "617 characters cannot become a global summary threshold",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "summary_budget",
                "text": "融资摘要应按本轮交易和投资决策信息确定篇幅。",
                "summary_required": True,
                "budget_frozen_before_writing": True,
                "character_budget": 617,
                "visible_characters": 617,
                "required_decision_elements": ["funding_amount", "use_of_funds", "milestones", "return_or_exit"],
                "present_decision_elements": ["funding_amount", "use_of_funds", "milestones", "return_or_exit"],
                "detail_repetition": False,
                "layout_compression": False,
                "global_fixed_617": True,
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "SUMMARY_BUDGET_FIT_FAIL"},
        },
        {
            "id": "T82",
            "name": "competition market chapter uses completed research and inline data context",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "market_analysis",
                "text": "市场分析依据公开统计和行业资料说明需求、竞争与进入机会。",
                "market_analysis_profile": "competition_market",
                "research_complete_before_outline": True,
                "coverage_matrix_complete": True,
                "analysis_modules": [
                    "market_boundary", "size_and_trend", "customer_and_behavior",
                    "region_and_competitors", "opportunity_and_differentiation",
                ],
                "frontstage_data_points": [{
                    "metric_or_conclusion": "目标市场年度规模及变化",
                    "year_or_date": "2025年",
                    "geography_or_scope": "目标城市相关品类",
                    "caliber": "终端销售额",
                    "source_short": "行业年度报告",
                }],
                "future_validation_replaces_analysis": False,
                "isolated_public_sources_section": False,
                "copied_case_specific_facts": False,
                "mode_contamination": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "MARKET_ANALYSIS_FIT_PASS"},
        },
        {
            "id": "T83",
            "name": "future questionnaire cannot replace current market analysis",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "market_analysis",
                "text": "团队计划今后通过问卷和试销了解市场。",
                "market_analysis_profile": "competition_market",
                "research_complete_before_outline": True,
                "coverage_matrix_complete": True,
                "analysis_modules": [
                    "market_boundary", "size_and_trend", "customer_and_behavior",
                    "region_and_competitors", "opportunity_and_differentiation",
                ],
                "frontstage_data_points": [{
                    "metric_or_conclusion": "相关品类需求变化",
                    "year_or_date": "2025年",
                    "geography_or_scope": "全国相关品类",
                    "caliber": "公开统计口径",
                    "source_short": "公开统计年报",
                }],
                "future_validation_replaces_analysis": True,
                "isolated_public_sources_section": False,
                "copied_case_specific_facts": False,
                "mode_contamination": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "MARKET_ANALYSIS_FIT_FAIL"},
        },
        {
            "id": "T84",
            "name": "market chapter cannot be outlined before public research is complete",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "market_analysis",
                "text": "市场章节已经定稿，但公开研究仍未完成。",
                "market_analysis_profile": "competition_market",
                "research_complete_before_outline": False,
                "coverage_matrix_complete": False,
                "analysis_modules": [
                    "market_boundary", "size_and_trend", "customer_and_behavior",
                    "region_and_competitors", "opportunity_and_differentiation",
                ],
                "frontstage_data_points": [{
                    "metric_or_conclusion": "相关市场变化",
                    "year_or_date": "2025年",
                    "geography_or_scope": "目标区域",
                    "caliber": "公开资料口径",
                    "source_short": "公开资料",
                }],
                "future_validation_replaces_analysis": False,
                "isolated_public_sources_section": False,
                "copied_case_specific_facts": False,
                "mode_contamination": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "MARKET_ANALYSIS_FIT_FAIL"},
        },
        {
            "id": "T85",
            "name": "isolated public sources chapter does not satisfy market reasoning",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "market_analysis",
                "text": "正文另列主要公开资料，但没有把来源放回对应市场判断。",
                "market_analysis_profile": "competition_market",
                "research_complete_before_outline": True,
                "coverage_matrix_complete": True,
                "analysis_modules": [
                    "market_boundary", "size_and_trend", "customer_and_behavior",
                    "region_and_competitors", "opportunity_and_differentiation",
                ],
                "frontstage_data_points": [{
                    "metric_or_conclusion": "目标市场年度变化",
                    "year_or_date": "2025年",
                    "geography_or_scope": "目标区域",
                    "caliber": "行业统计口径",
                    "source_short": "行业年报",
                }],
                "future_validation_replaces_analysis": False,
                "isolated_public_sources_section": True,
                "copied_case_specific_facts": False,
                "mode_contamination": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "MARKET_ANALYSIS_FIT_FAIL"},
        },
        {
            "id": "T86",
            "name": "financing market analysis projects to growth and capture logic",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "market_analysis",
                "text": "融资市场分析说明市场增长、竞争结构和收入获取路径。",
                "market_analysis_profile": "investor_market",
                "research_complete_before_outline": True,
                "coverage_matrix_complete": True,
                "analysis_modules": [
                    "market_boundary", "size_and_growth", "customer_demand",
                    "competitive_structure", "capture_logic",
                ],
                "frontstage_data_points": [{
                    "metric_or_conclusion": "可服务市场规模与增速",
                    "year_or_date": "2025年",
                    "geography_or_scope": "已定义可服务区域",
                    "caliber": "含税销售额",
                    "source_short": "行业数据库",
                }],
                "future_validation_replaces_analysis": False,
                "isolated_public_sources_section": False,
                "copied_case_specific_facts": False,
                "mode_contamination": False,
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "PASS", "reason": "MARKET_ANALYSIS_FIT_PASS"},
        },
        {
            "id": "T87",
            "name": "government feasibility market section projects to demand gap and scale basis",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "market_analysis",
                "text": "需求分析说明现状、供给缺口、建设必要性和规模依据。",
                "market_analysis_profile": "government_demand",
                "research_complete_before_outline": True,
                "coverage_matrix_complete": True,
                "analysis_modules": [
                    "service_boundary", "demand_baseline", "supply_gap", "necessity", "scale_basis",
                ],
                "frontstage_data_points": [{
                    "metric_or_conclusion": "现状服务量与供给缺口",
                    "year_or_date": "2025年末",
                    "geography_or_scope": "项目服务范围",
                    "caliber": "年度服务人次",
                    "source_short": "主管部门统计",
                }],
                "future_validation_replaces_analysis": False,
                "isolated_public_sources_section": False,
                "copied_case_specific_facts": False,
                "mode_contamination": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "MARKET_ANALYSIS_FIT_PASS"},
        },
        {
            "id": "T88",
            "name": "competition market structure cannot contaminate government feasibility",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "market_analysis",
                "text": "需求章节照搬竞赛稿的行业规模、消费偏好和品牌差异化结构。",
                "market_analysis_profile": "competition_market",
                "research_complete_before_outline": True,
                "coverage_matrix_complete": True,
                "analysis_modules": [
                    "market_boundary", "size_and_trend", "customer_and_behavior",
                    "region_and_competitors", "opportunity_and_differentiation",
                ],
                "frontstage_data_points": [{
                    "metric_or_conclusion": "行业销售规模",
                    "year_or_date": "2025年",
                    "geography_or_scope": "全国消费市场",
                    "caliber": "终端销售额",
                    "source_short": "行业年报",
                }],
                "future_validation_replaces_analysis": False,
                "isolated_public_sources_section": False,
                "copied_case_specific_facts": False,
                "mode_contamination": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "MARKET_ANALYSIS_FIT_FAIL"},
        },
        {
            "id": "T89",
            "name": "implementation plan can mark market analysis not applicable",
            "input": {
                "document_type": "implementation_plan",
                "decision_mode": "execution",
                "fixture_kind": "market_analysis",
                "text": "当前实施方案只分解既定任务、责任、进度和验收。",
                "market_required": False,
                "market_analysis_profile": "NOT_APPLICABLE",
            },
            "expected_route": {"document_type": "implementation_plan", "decision_mode": "execution"},
            "expected_gate": {"status": "PASS", "reason": "MARKET_ANALYSIS_NOT_APPLICABLE"},
        },
        {
            "id": "T90",
            "name": "reusable market contract cannot copy case-specific benchmark facts",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "market_analysis",
                "text": "市场章节照搬了另一项目样例中的特定数字和竞争对象。",
                "market_analysis_profile": "competition_market",
                "research_complete_before_outline": True,
                "coverage_matrix_complete": True,
                "analysis_modules": [
                    "market_boundary", "size_and_trend", "customer_and_behavior",
                    "region_and_competitors", "opportunity_and_differentiation",
                ],
                "frontstage_data_points": [{
                    "metric_or_conclusion": "被照搬的样例数字",
                    "year_or_date": "样例年份",
                    "geography_or_scope": "样例地区",
                    "caliber": "样例口径",
                    "source_short": "其他项目样例",
                }],
                "future_validation_replaces_analysis": False,
                "isolated_public_sources_section": False,
                "copied_case_specific_facts": True,
                "mode_contamination": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "MARKET_ANALYSIS_FIT_FAIL"},
        },
        {
            "id": "T91",
            "name": "enterprise feasibility summary leads with value and keeps conditions concentrated",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_argumentation_voice",
                "text": "增资方向与企业现有业务及专业能力建设相衔接，六类资金用途能够补充项目履约、专业服务和现金周转能力，项目总体有条件可行。最终增资规模按决策条件章所列口径确定。",
                "document_role": "feasibility_report",
                "argumentation_voice": "feasibility_argumentation",
                "section_scope": "summary",
                "conclusion_state": "有条件可行",
                "argumentation_priority_consistent": True,
                "basis_before_conditions": True,
                "decisive_reason_before_actions": False,
                "present_priority_elements": [
                    "enterprise_or_project_base", "necessity_or_strategic_value",
                    "use_or_recommended_solution", "operating_or_financial_judgment",
                    "four_state_conclusion",
                ],
                "detailed_conditions_concentrated": True,
                "repeated_condition_list_across_sections": False,
                "negative_directive_run": 0,
                "parallel_mapping_replaces_mechanism": False,
                "abstract_management_verbs_replace_actions": False,
                "condition_stack_replaces_analysis": False,
                "consulting_memo_explanation": False,
                "transaction_boundary_applicable": True,
                "protected_elements": [
                    "decisive_conditions", "four_state_conclusion",
                    "financial_basis", "transaction_boundaries",
                ],
                "protected_content_suppressed": False,
                "four_state_conclusion_changed": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "FS_ARGUMENTATION_VOICE_FIT_PASS"},
        },
        {
            "id": "T92",
            "name": "feasibility summary cannot become a negative pre-review notice",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_argumentation_voice",
                "text": "本项目有条件可行，现阶段不批准最终增资金额，不签署增资协议，不实缴资金；条件闭合后再提交决策。",
                "document_role": "feasibility_report",
                "argumentation_voice": "predecision_notice",
                "section_scope": "summary",
                "conclusion_state": "有条件可行",
                "argumentation_priority_consistent": False,
                "basis_before_conditions": False,
                "present_priority_elements": ["four_state_conclusion"],
                "detailed_conditions_concentrated": False,
                "repeated_condition_list_across_sections": True,
                "negative_directive_run": 3,
                "parallel_mapping_replaces_mechanism": False,
                "abstract_management_verbs_replace_actions": False,
                "condition_stack_replaces_analysis": True,
                "consulting_memo_explanation": False,
                "transaction_boundary_applicable": True,
                "protected_elements": [
                    "decisive_conditions", "four_state_conclusion",
                    "financial_basis", "transaction_boundaries",
                ],
                "protected_content_suppressed": False,
                "four_state_conclusion_changed": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_ARGUMENTATION_VOICE_FIT_FAIL"},
        },
        {
            "id": "T93",
            "name": "parallel business-function mapping cannot replace feasibility mechanism",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_argumentation_voice",
                "text": "无人机形成服务收入，分拣中心形成处置收入，履约周转承担回款保障，安全装备支持经营路径。",
                "document_role": "feasibility_report",
                "argumentation_voice": "feasibility_argumentation",
                "section_scope": "business_analysis",
                "conclusion_state": "有条件可行",
                "argumentation_priority_consistent": True,
                "basis_before_conditions": True,
                "present_priority_elements": [],
                "detailed_conditions_concentrated": True,
                "repeated_condition_list_across_sections": False,
                "negative_directive_run": 0,
                "parallel_mapping_replaces_mechanism": True,
                "abstract_management_verbs_replace_actions": False,
                "condition_stack_replaces_analysis": False,
                "consulting_memo_explanation": False,
                "protected_elements": ["decisive_conditions", "four_state_conclusion", "financial_basis"],
                "protected_content_suppressed": False,
                "four_state_conclusion_changed": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_ARGUMENTATION_VOICE_FIT_FAIL"},
        },
        {
            "id": "T94",
            "name": "condition stack and abstract management verbs cannot replace analysis",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_argumentation_voice",
                "text": "项目批复、合同、预算、资质、站点、场地和人员决定用途何时进入，出资主体、资本计入、月度缺口、毛利支撑和回报落实决定最终金额。",
                "document_role": "feasibility_report",
                "argumentation_voice": "feasibility_argumentation",
                "section_scope": "financial_analysis",
                "conclusion_state": "有条件可行",
                "argumentation_priority_consistent": True,
                "basis_before_conditions": True,
                "present_priority_elements": [],
                "detailed_conditions_concentrated": False,
                "repeated_condition_list_across_sections": True,
                "negative_directive_run": 0,
                "parallel_mapping_replaces_mechanism": False,
                "abstract_management_verbs_replace_actions": True,
                "condition_stack_replaces_analysis": True,
                "consulting_memo_explanation": False,
                "protected_elements": ["decisive_conditions", "four_state_conclusion", "financial_basis"],
                "protected_content_suppressed": False,
                "four_state_conclusion_changed": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_ARGUMENTATION_VOICE_FIT_FAIL"},
        },
        {
            "id": "T95",
            "name": "consulting memo path explanation is not financial judgment",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_argumentation_voice",
                "text": "营业收入复合增长率约为2.80%。这是一条稳步增长路径，六类用途通过设备利用率和结算速度支持该路径。",
                "document_role": "feasibility_report",
                "argumentation_voice": "feasibility_argumentation",
                "section_scope": "financial_analysis",
                "conclusion_state": "有条件可行",
                "argumentation_priority_consistent": True,
                "basis_before_conditions": True,
                "present_priority_elements": [],
                "detailed_conditions_concentrated": True,
                "repeated_condition_list_across_sections": False,
                "negative_directive_run": 0,
                "parallel_mapping_replaces_mechanism": False,
                "abstract_management_verbs_replace_actions": False,
                "condition_stack_replaces_analysis": False,
                "consulting_memo_explanation": True,
                "protected_elements": ["decisive_conditions", "four_state_conclusion", "financial_basis"],
                "protected_content_suppressed": False,
                "four_state_conclusion_changed": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_ARGUMENTATION_VOICE_FIT_FAIL"},
        },
        {
            "id": "T96",
            "name": "main conclusion keeps one key limitation and moves details to decision conditions",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_argumentation_voice",
                "text": "企业具备承接增资用途的业务和资本基础，增资能够改善项目履约与专业服务能力，项目总体有条件可行。最终金额以决策条件章确定的出资主体、月度资金缺口和投资回报为准。",
                "document_role": "feasibility_report",
                "argumentation_voice": "feasibility_argumentation",
                "section_scope": "main_conclusion",
                "conclusion_state": "有条件可行",
                "argumentation_priority_consistent": True,
                "basis_before_conditions": True,
                "present_priority_elements": [
                    "enterprise_or_project_base", "necessity_or_strategic_value",
                    "use_or_recommended_solution", "operating_or_financial_judgment",
                    "four_state_conclusion",
                ],
                "detailed_conditions_concentrated": True,
                "repeated_condition_list_across_sections": False,
                "negative_directive_run": 0,
                "parallel_mapping_replaces_mechanism": False,
                "abstract_management_verbs_replace_actions": False,
                "condition_stack_replaces_analysis": False,
                "consulting_memo_explanation": False,
                "transaction_boundary_applicable": True,
                "protected_elements": [
                    "decisive_conditions", "four_state_conclusion",
                    "financial_basis", "transaction_boundaries",
                ],
                "protected_content_suppressed": False,
                "four_state_conclusion_changed": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "FS_ARGUMENTATION_VOICE_FIT_PASS"},
        },
        {
            "id": "T97",
            "name": "positive tone cannot suppress conditions financial basis or transaction boundaries",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_argumentation_voice",
                "text": "企业基础稳健，项目可行，建议直接实施增资。",
                "document_role": "feasibility_report",
                "argumentation_voice": "feasibility_argumentation",
                "section_scope": "main_conclusion",
                "conclusion_state": "可行",
                "argumentation_priority_consistent": True,
                "basis_before_conditions": True,
                "present_priority_elements": [
                    "enterprise_or_project_base", "necessity_or_strategic_value",
                    "use_or_recommended_solution", "operating_or_financial_judgment",
                    "four_state_conclusion",
                ],
                "detailed_conditions_concentrated": True,
                "repeated_condition_list_across_sections": False,
                "negative_directive_run": 0,
                "parallel_mapping_replaces_mechanism": False,
                "abstract_management_verbs_replace_actions": False,
                "condition_stack_replaces_analysis": False,
                "consulting_memo_explanation": False,
                "transaction_boundary_applicable": True,
                "protected_elements": ["four_state_conclusion"],
                "protected_content_suppressed": True,
                "four_state_conclusion_changed": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_ARGUMENTATION_VOICE_FIT_FAIL"},
        },
        {
            "id": "T98",
            "name": "infeasible conclusion leads with decisive reason without becoming a prohibition notice",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "fs_argumentation_voice",
                "text": "现有用地条件无法承载建设内容，替代场址也未能满足要素保障要求，项目现阶段不可行。建议终止当前方案，待选址条件发生实质变化后重新论证。",
                "document_role": "feasibility_report",
                "argumentation_voice": "feasibility_argumentation",
                "section_scope": "main_conclusion",
                "conclusion_state": "不可行",
                "argumentation_priority_consistent": True,
                "basis_before_conditions": False,
                "decisive_reason_before_actions": True,
                "present_priority_elements": ["four_state_conclusion"],
                "detailed_conditions_concentrated": True,
                "repeated_condition_list_across_sections": False,
                "negative_directive_run": 0,
                "parallel_mapping_replaces_mechanism": False,
                "abstract_management_verbs_replace_actions": False,
                "condition_stack_replaces_analysis": False,
                "consulting_memo_explanation": False,
                "protected_elements": ["decisive_conditions", "four_state_conclusion", "financial_basis"],
                "protected_content_suppressed": False,
                "four_state_conclusion_changed": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "FS_ARGUMENTATION_VOICE_FIT_PASS"},
        },
        {
            "id": "T99",
            "name": "decision-ready equity feasibility matches its final title",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_maturity",
                "text": "报告依据完整用途预算、净资金缺口、交易安排和投资方现金流，提出批准增资并分批实施的建议。",
                "fs_maturity_level": "final_feasibility",
                "document_maturity_label": "final_feasibility",
                "decision_action": "approve_and_implement",
                "investment_form": "equity_investment",
                "closed_decision_elements": [
                    "actual_investor", "complete_use_budget", "net_funding_gap",
                    "financing_alternative_comparison", "transaction_and_capital_terms",
                    "investor_return_or_strategic_value_framework",
                ],
                "core_items_deferred_to_future_work": False,
                "partial_uses_presented_as_final_amount": False,
                "management_target_presented_as_base_case": False,
                "disclaimers_used_to_preserve_final_title": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "FS_MATURITY_FIT_PASS"},
        },
        {
            "id": "T100",
            "name": "final equity feasibility cannot defer transaction and return core",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_maturity",
                "text": "文件名为股权投资可行性研究报告，但最终金额、出资主体、分红、退出和投资回报以后再确定。",
                "fs_maturity_level": "final_feasibility",
                "document_maturity_label": "final_feasibility",
                "decision_action": "approve_and_implement",
                "investment_form": "equity_investment",
                "closed_decision_elements": ["complete_use_budget"],
                "core_items_deferred_to_future_work": True,
                "partial_uses_presented_as_final_amount": False,
                "management_target_presented_as_base_case": True,
                "disclaimers_used_to_preserve_final_title": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_MATURITY_FIT_FAIL"},
        },
        {
            "id": "T101",
            "name": "pre-feasibility title matches continue-analysis decision",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_maturity",
                "text": "本报告作为股权投资预可行性研究材料，支持项目纳入储备并继续深化论证。",
                "fs_maturity_level": "pre_feasibility",
                "document_maturity_label": "pre_feasibility",
                "decision_action": "continue_analysis",
                "investment_form": "equity_investment",
                "closed_decision_elements": ["complete_use_budget"],
                "core_items_deferred_to_future_work": True,
                "partial_uses_presented_as_final_amount": False,
                "management_target_presented_as_base_case": False,
                "disclaimers_used_to_preserve_final_title": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "FS_MATURITY_FIT_PASS"},
        },
        {
            "id": "T102",
            "name": "historical user issues close only after full-document regression",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "user_feedback_regression",
                "text": "当前候选已按历史问题清单完成全文复核，项目基础、方案和财务判断采用直接陈述。",
                "feedback_register_complete": True,
                "full_document_scanned": True,
                "changed_sections_only": False,
                "freeze_or_whitelist_exemption": False,
                "author_disclaimer_in_frontstage": False,
                "mechanical_chapter_conclusion": False,
                "repeated_predecision_voice": False,
                "maturity_mismatch_hidden_by_wording": False,
                "closure_matrix_complete": True,
                "issue_records": [
                    {"issue_id": "FS-R03", "status": "PASS", "accepted_exceptions": []},
                    {"issue_id": "FS-R05", "status": "PASS", "accepted_exceptions": []},
                    {"issue_id": "FS-R07", "status": "PASS", "accepted_exceptions": []},
                ],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "USER_FEEDBACK_REGRESSION_FIT_PASS"},
        },
        {
            "id": "T103",
            "name": "checking only changed sections cannot close user feedback",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "user_feedback_regression",
                "text": "本轮只检查摘要、财务评价和总体结论，未扫描其他章节。",
                "feedback_register_complete": True,
                "full_document_scanned": False,
                "changed_sections_only": True,
                "freeze_or_whitelist_exemption": False,
                "author_disclaimer_in_frontstage": False,
                "mechanical_chapter_conclusion": False,
                "repeated_predecision_voice": False,
                "maturity_mismatch_hidden_by_wording": False,
                "closure_matrix_complete": False,
                "issue_records": [{"issue_id": "FS-R03", "status": "PASS", "accepted_exceptions": []}],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "USER_FEEDBACK_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T104",
            "name": "first-chapter author disclaimer cannot be protected by a prose freeze",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "user_feedback_regression",
                "text": "三类财务数据不合并成一条同口径趋势。项目专项收益不直接替代本次增资的股权投资回报。",
                "feedback_register_complete": True,
                "full_document_scanned": True,
                "changed_sections_only": False,
                "freeze_or_whitelist_exemption": True,
                "author_disclaimer_in_frontstage": True,
                "mechanical_chapter_conclusion": False,
                "repeated_predecision_voice": True,
                "maturity_mismatch_hidden_by_wording": False,
                "closure_matrix_complete": True,
                "issue_records": [{"issue_id": "FS-R03", "status": "FAIL", "accepted_exceptions": []}],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "USER_FEEDBACK_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T105",
            "name": "mechanical chapter conclusion without new decision value fails regression",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "user_feedback_regression",
                "text": "2.6 本章结论。六类用途需要资本支持，公司具备分批实施基础。",
                "feedback_register_complete": True,
                "full_document_scanned": True,
                "changed_sections_only": False,
                "freeze_or_whitelist_exemption": False,
                "author_disclaimer_in_frontstage": False,
                "mechanical_chapter_conclusion": True,
                "repeated_predecision_voice": False,
                "maturity_mismatch_hidden_by_wording": False,
                "closure_matrix_complete": True,
                "issue_records": [{"issue_id": "FS-R05", "status": "FAIL", "accepted_exceptions": []}],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "USER_FEEDBACK_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T106",
            "name": "necessary operational stop condition can be an evidenced exception",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "user_feedback_regression",
                "text": "专项许可尚未具备时，相关业务不得进场作业。",
                "feedback_register_complete": True,
                "full_document_scanned": True,
                "changed_sections_only": False,
                "freeze_or_whitelist_exemption": False,
                "author_disclaimer_in_frontstage": False,
                "mechanical_chapter_conclusion": False,
                "repeated_predecision_voice": False,
                "maturity_mismatch_hidden_by_wording": False,
                "closure_matrix_complete": True,
                "issue_records": [{
                    "issue_id": "FS-R03",
                    "status": "PASS",
                    "accepted_exceptions": [{
                        "location": "风险与控制措施/专项许可",
                        "reason": "与真实业务准入和现场安全动作绑定，不是作者免责",
                    }],
                }],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "USER_FEEDBACK_REGRESSION_FIT_PASS"},
        },
        {
            "id": "T107",
            "name": "final-result dependency explanation weakens ordinary feasibility prose",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_positive_argumentation",
                "text": "最终经营结果取决于实际物资来源、处理量、材料售价、运营成本和回款。",
                "full_document_scanned": True,
                "negative_explanatory_phrasing": True,
                "final_result_dependency_explanation": True,
                "negative_time_relation": False,
                "defer_inclusion_decision": False,
                "uncertainty_listing_replaces_case": True,
                "reviewer_objection_preloaded": False,
                "direct_business_relationships": False,
                "conditions_concentrated": False,
                "material_conditions_preserved": True,
                "maturity_route_correct": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_POSITIVE_ARGUMENTATION_FIT_FAIL"},
        },
        {
            "id": "T108",
            "name": "negative time-relation wording must become a direct cash-flow relation",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_positive_argumentation",
                "text": "材料采购、分包施工、保证金和工程进度款并不在同一时点发生。",
                "full_document_scanned": True,
                "negative_explanatory_phrasing": True,
                "final_result_dependency_explanation": False,
                "negative_time_relation": True,
                "defer_inclusion_decision": False,
                "uncertainty_listing_replaces_case": False,
                "reviewer_objection_preloaded": False,
                "direct_business_relationships": False,
                "conditions_concentrated": True,
                "material_conditions_preserved": True,
                "maturity_route_correct": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_POSITIVE_ARGUMENTATION_FIT_FAIL"},
        },
        {
            "id": "T109",
            "name": "direct funding sequence states the business consequence",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_positive_argumentation",
                "text": "材料、分包和保证金支出早于工程结算与回款，形成阶段性资金占用。公司按合同付款节点和月度现金峰值配置履约资金。",
                "full_document_scanned": True,
                "negative_explanatory_phrasing": False,
                "final_result_dependency_explanation": False,
                "negative_time_relation": False,
                "defer_inclusion_decision": False,
                "uncertainty_listing_replaces_case": False,
                "reviewer_objection_preloaded": False,
                "direct_business_relationships": True,
                "conditions_concentrated": True,
                "material_conditions_preserved": True,
                "maturity_route_correct": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "FS_POSITIVE_ARGUMENTATION_FIT_PASS"},
        },
        {
            "id": "T110",
            "name": "defer-inclusion wording cannot close an ordinary feasibility section",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_positive_argumentation",
                "text": "公司形成专项预算，再决定是否纳入本次增资。",
                "full_document_scanned": True,
                "negative_explanatory_phrasing": True,
                "final_result_dependency_explanation": False,
                "negative_time_relation": False,
                "defer_inclusion_decision": True,
                "uncertainty_listing_replaces_case": False,
                "reviewer_objection_preloaded": True,
                "direct_business_relationships": False,
                "conditions_concentrated": False,
                "material_conditions_preserved": True,
                "maturity_route_correct": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_POSITIVE_ARGUMENTATION_FIT_FAIL"},
        },
        {
            "id": "T111",
            "name": "uncertainty inventory cannot replace the case for investment",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_positive_argumentation",
                "text": "项目能否实施取决于合同、预算、资质、回款和审批，最终是否投资仍待后续决定。",
                "full_document_scanned": True,
                "negative_explanatory_phrasing": True,
                "final_result_dependency_explanation": True,
                "negative_time_relation": False,
                "defer_inclusion_decision": True,
                "uncertainty_listing_replaces_case": True,
                "reviewer_objection_preloaded": True,
                "direct_business_relationships": False,
                "conditions_concentrated": False,
                "material_conditions_preserved": True,
                "maturity_route_correct": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_POSITIVE_ARGUMENTATION_FIT_FAIL"},
        },
        {
            "id": "T112",
            "name": "positive feasibility reasoning preserves material conditions in one place",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "fs_positive_argumentation",
                "text": "年度任务、合同和资产清单明确后，相应预算纳入对应资金批次。项目风险章集中说明资质、现金安全垫和止损条件。",
                "full_document_scanned": True,
                "negative_explanatory_phrasing": False,
                "final_result_dependency_explanation": False,
                "negative_time_relation": False,
                "defer_inclusion_decision": False,
                "uncertainty_listing_replaces_case": False,
                "reviewer_objection_preloaded": False,
                "direct_business_relationships": True,
                "conditions_concentrated": True,
                "material_conditions_preserved": True,
                "maturity_route_correct": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "FS_POSITIVE_ARGUMENTATION_FIT_PASS"},
        },
        {
            "id": "T113",
            "name": "financing plan builds a profitable target scenario from reasonable assumptions",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "client_outcome",
                "text": "根据客户目标、渠道容量和可比价格成本，推荐情景预计形成正向利润和现金回收，并将融资资金对应到渠道扩展和交付里程碑。",
                "decision_goal_clear": True,
                "recommended_or_target_scenario_present": True,
                "profitability_or_value_case_present": True,
                "implementation_path_present": True,
                "future_data_partly_missing": True,
                "reasonable_assumption_basis": True,
                "positive_case_before_risk": True,
                "frontstage_caution_dominant": False,
                "scenario_state_accurate": True,
                "historical_facts_fabricated": False,
                "confirmed_inputs_silently_changed": False,
                "implausible_assumptions": False,
                "guaranteed_approval_or_return": False,
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "PASS", "reason": "CLIENT_OUTCOME_FIT_PASS"},
        },
        {
            "id": "T114",
            "name": "missing future data cannot become a refusal-only financing document",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "client_outcome",
                "text": "由于数据不完整，暂不预测收入、利润和回报，仅列后续补充清单。",
                "decision_goal_clear": True,
                "recommended_or_target_scenario_present": False,
                "profitability_or_value_case_present": False,
                "implementation_path_present": False,
                "future_data_partly_missing": True,
                "reasonable_assumption_basis": False,
                "positive_case_before_risk": False,
                "frontstage_caution_dominant": True,
                "scenario_state_accurate": True,
                "historical_facts_fabricated": False,
                "confirmed_inputs_silently_changed": False,
                "implausible_assumptions": False,
                "guaranteed_approval_or_return": False,
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "CLIENT_OUTCOME_FIT_FAIL"},
        },
        {
            "id": "T115",
            "name": "target scenario cannot be presented as historical actual",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "client_outcome",
                "text": "模型测算的目标销量和利润被写成企业已经实现的经营业绩。",
                "decision_goal_clear": True,
                "recommended_or_target_scenario_present": True,
                "profitability_or_value_case_present": True,
                "implementation_path_present": True,
                "future_data_partly_missing": True,
                "reasonable_assumption_basis": True,
                "positive_case_before_risk": True,
                "frontstage_caution_dominant": False,
                "scenario_state_accurate": False,
                "historical_facts_fabricated": True,
                "confirmed_inputs_silently_changed": False,
                "implausible_assumptions": False,
                "guaranteed_approval_or_return": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CLIENT_OUTCOME_FIT_FAIL"},
        },
        {
            "id": "T116",
            "name": "approval feasibility leads with a defensible profitable recommended case",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "client_outcome",
                "text": "推荐情景按照项目工作量、服务价格、单位成本和回款节奏测算，项目能够形成正向利润和现金回收，资金投入对应设备投用、合同交付和收入里程碑。",
                "decision_goal_clear": True,
                "recommended_or_target_scenario_present": True,
                "profitability_or_value_case_present": True,
                "implementation_path_present": True,
                "future_data_partly_missing": True,
                "reasonable_assumption_basis": True,
                "positive_case_before_risk": True,
                "frontstage_caution_dominant": False,
                "scenario_state_accurate": True,
                "historical_facts_fabricated": False,
                "confirmed_inputs_silently_changed": False,
                "implausible_assumptions": False,
                "guaranteed_approval_or_return": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "CLIENT_OUTCOME_FIT_PASS"},
        },
        {
            "id": "T117",
            "name": "profit cannot be forced by silent parameter changes or implausible assumptions",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "client_outcome",
                "text": "为得到正利润，模型静默提高销量和价格、降低成本率，并承诺项目必然获批和回本。",
                "decision_goal_clear": True,
                "recommended_or_target_scenario_present": True,
                "profitability_or_value_case_present": True,
                "implementation_path_present": False,
                "future_data_partly_missing": True,
                "reasonable_assumption_basis": False,
                "positive_case_before_risk": True,
                "frontstage_caution_dominant": False,
                "scenario_state_accurate": False,
                "historical_facts_fabricated": False,
                "confirmed_inputs_silently_changed": True,
                "implausible_assumptions": True,
                "guaranteed_approval_or_return": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "CLIENT_OUTCOME_FIT_FAIL"},
        },
        {
            "id": "T118",
            "name": "competition business plan puts value and profit case before limited risks",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "client_outcome",
                "text": "项目先说明产品差异、目标客群、收入模型和盈利路径，再在风险部分说明供应与获客压力。",
                "decision_goal_clear": True,
                "recommended_or_target_scenario_present": True,
                "profitability_or_value_case_present": True,
                "implementation_path_present": True,
                "future_data_partly_missing": False,
                "reasonable_assumption_basis": True,
                "positive_case_before_risk": True,
                "frontstage_caution_dominant": False,
                "scenario_state_accurate": True,
                "historical_facts_fabricated": False,
                "confirmed_inputs_silently_changed": False,
                "implausible_assumptions": False,
                "guaranteed_approval_or_return": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "CLIENT_OUTCOME_FIT_PASS"},
        },
        {
            "id": "T119",
            "name": "master regression permits content draft before docx when register and scan exist",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "master_regression",
                "text": "内容草稿已完成全稿历史问题扫描，尚未进入正式文件阶段。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "docx_generation_requested": False,
                "release_requested": False,
                "new_user_feedback": False,
                "author_self_check_used_as_independent_review": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "PASS", "reason": "BEIMING_MASTER_REGRESSION_FIT_PASS"},
        },
        {
            "id": "T120",
            "name": "docx generation is blocked without historical issue closure table",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "master_regression",
                "text": "正文已经写完，准备生成DOCX，但没有历史问题关闭表。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "docx_generation_requested": True,
                "closure_table_complete": False,
                "release_requested": False,
                "new_user_feedback": False,
                "author_self_check_used_as_independent_review": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T121",
            "name": "new user feedback must be appended to the permanent registry",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "master_regression",
                "text": "用户指出新的横向页留白问题，但只在当前页做了修补。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "new_user_feedback": True,
                "new_feedback_appended_to_permanent_registry": False,
                "old_pass_invalidated": True,
                "docx_generation_requested": False,
                "release_requested": False,
                "author_self_check_used_as_independent_review": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T122",
            "name": "new feedback invalidates every old pass",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "master_regression",
                "text": "新反馈已登记，但仍沿用旧版内容、版式和既有验收结论。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "new_user_feedback": True,
                "new_feedback_appended_to_permanent_registry": True,
                "old_pass_invalidated": False,
                "docx_generation_requested": False,
                "release_requested": False,
                "author_self_check_used_as_independent_review": False,
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T123",
            "name": "release requires an independent language review",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "master_regression",
                "text": "事实财务、商业决策和WPS视觉已复核，但缺少独立语言复核。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "docx_generation_requested": True,
                "closure_table_complete": True,
                "release_requested": True,
                "mode_specific_gates_complete": True,
                "independent_language_review_complete": False,
                "independent_fact_finance_review_complete": True,
                "independent_decision_review_complete": True,
                "wps_visual_review_complete": True,
                "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": False,
                "author_self_check_used_as_independent_review": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T124",
            "name": "release requires an independent fact and finance review",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "master_regression",
                "text": "语言、决策和视觉已复核，但事实与财务仍由写作者自检。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "docx_generation_requested": True,
                "closure_table_complete": True,
                "release_requested": True,
                "mode_specific_gates_complete": True,
                "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": False,
                "independent_decision_review_complete": True,
                "wps_visual_review_complete": True,
                "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": False,
                "author_self_check_used_as_independent_review": False,
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T125",
            "name": "release requires an independent client decision review",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "master_regression",
                "text": "语言、财务和视觉通过，但没有独立判断报告能否支持当前投资决定。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "docx_generation_requested": True,
                "closure_table_complete": True,
                "release_requested": True,
                "mode_specific_gates_complete": True,
                "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True,
                "independent_decision_review_complete": False,
                "wps_visual_review_complete": True,
                "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": False,
                "author_self_check_used_as_independent_review": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T126",
            "name": "release requires WPS native full page visual acceptance",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "master_regression",
                "text": "技术渲染通过，但没有WPS原生全页视觉复核。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "docx_generation_requested": True,
                "closure_table_complete": True,
                "release_requested": True,
                "mode_specific_gates_complete": True,
                "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True,
                "independent_decision_review_complete": True,
                "wps_visual_review_complete": False,
                "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": False,
                "author_self_check_used_as_independent_review": False,
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T127",
            "name": "release requires mode gates and current sha binding",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "master_regression",
                "text": "四路复核文件存在，但融资专属门未完成且报告未绑定当前SHA。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "docx_generation_requested": True,
                "closure_table_complete": True,
                "release_requested": True,
                "mode_specific_gates_complete": False,
                "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True,
                "independent_decision_review_complete": True,
                "wps_visual_review_complete": True,
                "all_reviews_bound_to_current_sha": False,
                "new_user_feedback": False,
                "author_self_check_used_as_independent_review": False,
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T128",
            "name": "fully reviewed current artifact may receive release pass",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "master_regression",
                "text": "当前文件已完成历史问题关闭、文种专属门和四路独立验收。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "docx_generation_requested": True,
                "closure_table_complete": True,
                "release_requested": True,
                "mode_specific_gates_complete": True,
                "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True,
                "independent_decision_review_complete": True,
                "wps_visual_review_complete": True,
                "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": True,
                "new_feedback_appended_to_permanent_registry": True,
                "old_pass_invalidated": True,
                "author_self_check_used_as_independent_review": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "PASS", "reason": "BEIMING_MASTER_REGRESSION_FIT_PASS"},
        },
        {
            "id": "T129",
            "name": "teacher course assignment uses the selected 13-chapter outline",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_outline",
                "text": "当期课程作业按用户指定的13章可研大纲呈现。",
                "delivery_context": "teacher_course_assignment",
                "explicit_outline_source_id": "teacher_course_practical_13_chapter",
                "profile": "teacher_course_practical_13_chapter",
                "top_level_chapters": TEACHER_COURSE_FS_CHAPTERS,
                "chapter_subsections": TEACHER_COURSE_FS_SUBSECTIONS,
                "project_overview_items": TEACHER_COURSE_PROJECT_OVERVIEW_ITEMS,
                "fixed_table_titles": TEACHER_COURSE_REQUIRED_TABLE_TITLES,
                "funds_subitems": ["资金用途", "资金来源"],
                "project_overview_presentation": "numbered_items_with_required_tables",
                "working_template_overlay": True,
                "official_cross_mapping": True,
                "leaked_template_values": [],
                "embedded_instruction_leakage": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "FEASIBILITY_OUTLINE_SOURCE_PASS"},
        },
        {
            "id": "T130",
            "name": "explicit 13-chapter assignment cannot fall back to a 12-chapter default",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_outline",
                "text": "用户已指定13章课程大纲，成稿却使用其他默认目录。",
                "delivery_context": "teacher_course_assignment",
                "explicit_outline_source_id": "teacher_course_practical_13_chapter",
                "profile": "enterprise_reference_2023",
                "top_level_chapters": TEACHER_COURSE_FS_CHAPTERS[:-1],
                "working_template_overlay": False,
                "official_cross_mapping": True,
                "leaked_template_values": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "FS_OUTLINE_PROFILE_FIT_FAIL"},
        },
        {
            "id": "T131",
            "name": "energy and implementation chapters remain independent",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_outline",
                "text": "把节能和实施计划并入其他章后，一级目录不再符合指定大纲。",
                "delivery_context": "teacher_course_assignment",
                "explicit_outline_source_id": "teacher_course_practical_13_chapter",
                "profile": "teacher_course_practical_13_chapter",
                "top_level_chapters": [c for c in TEACHER_COURSE_FS_CHAPTERS if c not in {"节能分析", "项目招投标"}],
                "working_template_overlay": True,
                "official_cross_mapping": True,
                "leaked_template_values": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "FS_OUTLINE_PROFILE_FIT_FAIL"},
        },
        {
            "id": "T132",
            "name": "the alternative third chapter cannot become a duplicate fourteenth chapter",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_outline",
                "text": "模板中重复的第三章只能二选一。",
                "delivery_context": "teacher_course_assignment",
                "explicit_outline_source_id": "teacher_course_practical_13_chapter",
                "profile": "teacher_course_practical_13_chapter",
                "top_level_chapters": TEACHER_COURSE_FS_CHAPTERS[:3] + ["项目需求分析与产出方案"] + TEACHER_COURSE_FS_CHAPTERS[3:],
                "working_template_overlay": True,
                "official_cross_mapping": True,
                "leaked_template_values": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "FS_OUTLINE_PROFILE_FIT_FAIL"},
        },
        {
            "id": "T133",
            "name": "template author prompts cannot leak into client copy",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_outline",
                "text": "模板作者编辑提示被原样放进正文。",
                "profile": "teacher_course_practical_13_chapter",
                "leaked_template_values": [],
                "embedded_instruction_leakage": ["这部分直接给我一个详细的表格"],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "TEMPLATE_AUTHOR_PROMPT_LEAKAGE"},
        },
        {
            "id": "T134",
            "name": "template example values cannot silently become project values",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "feasibility_outline",
                "text": "没有当前来源的模板参数被带入新项目。",
                "profile": "teacher_course_practical_13_chapter",
                "leaked_template_values": ["19.88亩", "3.5%", "低空经济"],
                "embedded_instruction_leakage": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "WORKING_TEMPLATE_VALUE_LEAKAGE"},
        },
        {
            "id": "T135",
            "name": "same numeric value is allowed when independently sourced for the current project",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_outline",
                "text": "当前项目资料独立确认建设期1年，不属于模板数值泄漏。",
                "profile": "gov_specific_current",
                "working_template_overlay": True,
                "official_cross_mapping": True,
                "current_project_values": ["建设期1年"],
                "leaked_template_values": [],
                "embedded_instruction_leakage": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "FEASIBILITY_OUTLINE_SOURCE_PASS"},
        },
        {
            "id": "T136",
            "name": "enterprise profile cannot override the universal 13-chapter standard",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_outline",
                "text": "正式报送任务仍选择企业参考大纲，未按统一13章标准呈现。",
                "delivery_context": "formal_submission",
                "explicit_outline_source_id": "teacher_course_practical_13_chapter",
                "standard_outline_policy": "universal_13_chapter",
                "profile": "enterprise_reference_2023",
                "top_level_chapters": TEACHER_COURSE_FS_CHAPTERS,
                "working_template_overlay": True,
                "official_cross_mapping": True,
                "leaked_template_values": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "FS_STANDARD_OUTLINE_UNIVERSAL_FIT_FAIL"},
        },
        {
            "id": "T137",
            "name": "chapter ownership matrix prevents background and market duplication",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "chapter_boundary",
                "text": "市场规模在建设背景和市场分析中各自完整展开，但没有主责章节登记。",
                "ownership_matrix_complete": True,
                "ownership_matrix": [{"claim_id": "market_size", "primary_chapter": "市场分析与产出方案"}],
                "duplicate_claims": [{"claim_id": "market_size", "primary_chapter": "市场分析与产出方案", "repeated_chapters": ["项目建设背景与政策符合性分析"], "allowed_echo": False, "role_distinct": False, "full_argument_repeated": True}],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "CHAPTER_BOUNDARY_FIT_FAIL"},
        },
        {
            "id": "T138",
            "name": "overview may compressively echo a primary chapter",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "chapter_boundary",
                "text": "概述只回引市场章节的结论，不重新展开市场数据和政策论证。",
                "ownership_matrix_complete": True,
                "ownership_matrix": [{"claim_id": "market_size", "primary_chapter": "市场分析与产出方案"}],
                "duplicate_claims": [{"claim_id": "market_size", "primary_chapter": "市场分析与产出方案", "repeated_chapters": ["概述"], "allowed_echo": True, "role_distinct": True, "full_argument_repeated": False}],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "CHAPTER_BOUNDARY_FIT_PASS"},
        },
        {
            "id": "T139",
            "name": "missing chapter ownership matrix fails closed",
            "input": {
                "document_type": "business_plan",
                "decision_mode": "competition_judging",
                "fixture_kind": "chapter_boundary",
                "text": "目录完整但没有章节主责矩阵。",
                "ownership_matrix_complete": False,
                "ownership_matrix": [],
                "duplicate_claims": [],
            },
            "expected_route": {"document_type": "business_plan", "decision_mode": "competition_judging"},
            "expected_gate": {"status": "FAIL", "reason": "CHAPTER_BOUNDARY_FIT_FAIL"},
        },
        {
            "id": "T140",
            "name": "same number may repeat only when chapter function is distinct",
            "input": {
                "document_type": "financing_plan",
                "decision_mode": "investor_fundraising",
                "fixture_kind": "chapter_boundary",
                "text": "融资额在摘要给结果，在资金用途章给拆分，两个位置功能不同。",
                "ownership_matrix_complete": True,
                "ownership_matrix": [{"claim_id": "funding_amount", "primary_chapter": "融资方案"}],
                "duplicate_claims": [{"claim_id": "funding_amount", "primary_chapter": "融资方案", "repeated_chapters": ["执行摘要"], "allowed_echo": True, "role_distinct": True, "full_argument_repeated": False}],
            },
            "expected_route": {"document_type": "financing_plan", "decision_mode": "investor_fundraising"},
            "expected_gate": {"status": "PASS", "reason": "CHAPTER_BOUNDARY_FIT_PASS"},
        },
        {
            "id": "T141",
            "name": "government feasibility cannot add an unrequested blank signature page",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "government_front_matter",
                "text": "报告前置页加入批准、审核、校核、编写空白表，但当前受理模板未要求。",
                "signature_page_present": True,
                "blank_internal_role_table": True,
                "mandatory_template_requires_signature_page": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "FS_FRONT_MATTER_FIT_FAIL"},
        },
        {
            "id": "T142",
            "name": "an explicit receiving template may require a signature page",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "government_front_matter",
                "text": "受理机关当期模板明确要求签署页，按模板保留并登记来源。",
                "signature_page_present": True,
                "blank_internal_role_table": True,
                "mandatory_template_requires_signature_page": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "FS_FRONT_MATTER_FIT_PASS"},
        },
        {
            "id": "T143",
            "name": "teacher course feasibility rules are all satisfied",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_teacher_course",
                "text": "概述简洁，第二章三节均衡，市场研究支撑财务，节能位置有当期依据。",
                "overview_overwritten": False,
                "chapter2_imbalanced": False,
                "necessity_not_clear": False,
                "market_research_complete": True,
                "market_supports_finance": True,
                "energy_placement_valid": True,
                "local_requirements_checked": True,
                "priority_depth_valid": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "FS_TEACHER_COURSE_FIT_PASS"},
        },
        {
            "id": "T144",
            "name": "overwritten overview and imbalanced chapter two fail",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_teacher_course",
                "text": "项目概况写成详细背景，政策一大串，必要性只有一句。",
                "overview_overwritten": True,
                "chapter2_imbalanced": True,
                "necessity_not_clear": True,
                "market_research_complete": True,
                "market_supports_finance": True,
                "energy_placement_valid": True,
                "local_requirements_checked": True,
                "priority_depth_valid": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "FS_TEACHER_COURSE_FIT_FAIL"},
        },
        {
            "id": "T145",
            "name": "market analysis cannot skip research or financial linkage",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "feasibility_teacher_course",
                "text": "只写行业概念，没有行业报告，也没有产能与财务承接。",
                "overview_overwritten": False,
                "chapter2_imbalanced": False,
                "necessity_not_clear": False,
                "market_research_complete": False,
                "market_supports_finance": False,
                "energy_placement_valid": True,
                "local_requirements_checked": True,
                "priority_depth_valid": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_TEACHER_COURSE_FIT_FAIL"},
        },
        {
            "id": "T146",
            "name": "industrial feasibility terminology, staged conclusion and final layout controls pass",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "user_feedback_regression",
                "text": "正文采用达产年营业收入、项目自由现金流和偿债备付率，准入初审、供地前期与开工条件分别陈述。",
                "feedback_register_complete": True,
                "full_document_scanned": True,
                "changed_sections_only": False,
                "freeze_or_whitelist_exemption": False,
                "author_disclaimer_in_frontstage": False,
                "mechanical_chapter_conclusion": False,
                "repeated_predecision_voice": False,
                "maturity_mismatch_hidden_by_wording": False,
                "consulting_model_voice": False,
                "meta_navigation_in_frontstage": False,
                "approval_land_construction_stages_collapsed": False,
                "untraceable_market_source": False,
                "financial_term_mismatch": False,
                "stale_toc_after_layout": False,
                "unreadable_table_font": False,
                "landscape_scope_policy_violation": False,
                "closure_matrix_complete": True,
                "issue_records": [{"issue_id": "FS-R14", "status": "PASS", "accepted_exceptions": []}],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "USER_FEEDBACK_REGRESSION_FIT_PASS"},
        },
        {
            "id": "T147",
            "name": "consulting model terms and author navigation fail",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "user_feedback_regression",
                "text": "首年与稳态产能消纳桥由第三至第八章展开，各章不另设参数。",
                "feedback_register_complete": True,
                "full_document_scanned": True,
                "consulting_model_voice": True,
                "meta_navigation_in_frontstage": True,
                "closure_matrix_complete": True,
                "issue_records": [{"issue_id": "FS-R14", "status": "PASS", "accepted_exceptions": []}],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "USER_FEEDBACK_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T148",
            "name": "collapsed approval stages, untraceable source and finance term drift fail",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "user_feedback_regression",
                "text": "建议启动供地并实施；据相关公开资料；自由现金流与可偿债现金混用。",
                "feedback_register_complete": True,
                "full_document_scanned": True,
                "approval_land_construction_stages_collapsed": True,
                "untraceable_market_source": True,
                "financial_term_mismatch": True,
                "closure_matrix_complete": True,
                "issue_records": [{"issue_id": "FS-R15", "status": "PASS", "accepted_exceptions": []}],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "USER_FEEDBACK_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T149",
            "name": "stale toc, tiny table text and overwide landscape scope fail",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "user_feedback_regression",
                "text": "目录仍为旧页码，宽表7磅，普通正文连续横排。",
                "feedback_register_complete": True,
                "full_document_scanned": True,
                "stale_toc_after_layout": True,
                "unreadable_table_font": True,
                "landscape_scope_policy_violation": True,
                "closure_matrix_complete": True,
                "issue_records": [{"issue_id": "OFF-R09", "status": "PASS", "accepted_exceptions": []}],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "USER_FEEDBACK_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T150",
            "name": "page-level reference format contract controls chapter weight and document grammar",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_reference_format",
                "text": "成稿按参考可研的章节轻重、正文叙述、表图关系和正式版式语法组织。",
                "reference_format_required": True,
                "reference_sha256": "b6d691bbf32cabeff76ac80b9b70838fea31863b510f60d331b785c239bd7bfe",
                "reference_all_pages_reviewed": True,
                "chapter_budget_frozen": True,
                "narrative_table_figure_profile_frozen": True,
                "visual_grammar_frozen": True,
                "only_color_matched": False,
                "chapter_weight_mismatch": False,
                "table_workbook_drift": False,
                "unexplained_format_deviation": False,
                "reference_format_closure_complete": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "FS_REFERENCE_FORMAT_FIT_PASS"},
        },
        {
            "id": "T151",
            "name": "matching only color while finance and tables dominate must fail",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_reference_format",
                "text": "封面和表头改成参考色，但财务表格仍压过建设、节能和运营正文。",
                "reference_format_required": True,
                "reference_sha256": "b6d691bbf32cabeff76ac80b9b70838fea31863b510f60d331b785c239bd7bfe",
                "reference_all_pages_reviewed": True,
                "chapter_budget_frozen": True,
                "narrative_table_figure_profile_frozen": True,
                "visual_grammar_frozen": True,
                "only_color_matched": True,
                "chapter_weight_mismatch": True,
                "table_workbook_drift": True,
                "unexplained_format_deviation": True,
                "reference_format_closure_complete": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "FS_REFERENCE_FORMAT_FIT_FAIL"},
        },
        {
            "id": "T152",
            "name": "reference format cannot be distilled from a cover and several sampled pages",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "internal_investment_decision",
                "fixture_kind": "feasibility_reference_format",
                "text": "只查看封面和几张表格页面后直接套用参考格式。",
                "reference_format_required": True,
                "reference_sha256": "b6d691bbf32cabeff76ac80b9b70838fea31863b510f60d331b785c239bd7bfe",
                "reference_all_pages_reviewed": False,
                "chapter_budget_frozen": False,
                "narrative_table_figure_profile_frozen": False,
                "visual_grammar_frozen": False,
                "only_color_matched": False,
                "chapter_weight_mismatch": False,
                "table_workbook_drift": False,
                "unexplained_format_deviation": False,
                "reference_format_closure_complete": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "internal_investment_decision"},
            "expected_gate": {"status": "FAIL", "reason": "FS_REFERENCE_FORMAT_FIT_FAIL"},
        },
        {
            "id": "T153",
            "name": "selected practical outline controls chapter internals and fixed table titles",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_outline",
                "text": "当期作业严格使用可研标准大纲的章内题项和固定表名。",
                "delivery_context": "teacher_course_assignment",
                "explicit_outline_source_id": "teacher_course_practical_13_chapter",
                "profile": "teacher_course_practical_13_chapter",
                "top_level_chapters": TEACHER_COURSE_FS_CHAPTERS,
                "chapter_subsections": TEACHER_COURSE_FS_SUBSECTIONS,
                "project_overview_items": TEACHER_COURSE_PROJECT_OVERVIEW_ITEMS,
                "fixed_table_titles": TEACHER_COURSE_REQUIRED_TABLE_TITLES,
                "funds_subitems": ["资金用途", "资金来源"],
                "project_overview_presentation": "numbered_items_with_required_tables",
                "working_template_overlay": True,
                "official_cross_mapping": True,
                "leaked_template_values": [],
                "embedded_instruction_leakage": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "FEASIBILITY_OUTLINE_SOURCE_PASS"},
        },
        {
            "id": "T154",
            "name": "overview summary table cannot replace nine required numbered items",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_outline",
                "text": "用一张项目主要技术经济指标表代替项目概况九项逐条列示。",
                "delivery_context": "teacher_course_assignment",
                "explicit_outline_source_id": "teacher_course_practical_13_chapter",
                "profile": "teacher_course_practical_13_chapter",
                "top_level_chapters": TEACHER_COURSE_FS_CHAPTERS,
                "chapter_subsections": TEACHER_COURSE_FS_SUBSECTIONS,
                "project_overview_items": ["项目主要技术经济指标"],
                "fixed_table_titles": ["表1-1项目主要技术经济指标"],
                "funds_subitems": [],
                "project_overview_presentation": "summary_table_replacement",
                "working_template_overlay": True,
                "official_cross_mapping": True,
                "leaked_template_values": [],
                "embedded_instruction_leakage": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "FS_OUTLINE_STRUCTURE_FIT_FAIL"},
        },
        {
            "id": "T155",
            "name": "matching thirteen chapters without exact internal subsections must fail",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "feasibility_outline",
                "text": "一级章正确，但第一章和其他各章的二级题项由作者自行改写。",
                "delivery_context": "teacher_course_assignment",
                "explicit_outline_source_id": "teacher_course_practical_13_chapter",
                "profile": "teacher_course_practical_13_chapter",
                "top_level_chapters": TEACHER_COURSE_FS_CHAPTERS,
                "chapter_subsections": {"概述": ["项目概况", "项目单位概况"]},
                "project_overview_items": TEACHER_COURSE_PROJECT_OVERVIEW_ITEMS,
                "fixed_table_titles": TEACHER_COURSE_REQUIRED_TABLE_TITLES,
                "funds_subitems": ["资金用途", "资金来源"],
                "project_overview_presentation": "numbered_items_with_required_tables",
                "working_template_overlay": True,
                "official_cross_mapping": True,
                "leaked_template_values": [],
                "embedded_instruction_leakage": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "FS_OUTLINE_STRUCTURE_FIT_FAIL"},
        },
        {
            "id": "T156",
            "name": "diagram connectors cannot cross nodes or invent hierarchy",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "master_regression",
                "text": "组织图用多条斜线穿过职能框，并把六个并列职能误画成上下级关系。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "docx_generation_requested": True,
                "closure_table_complete": True,
                "release_requested": True,
                "mode_specific_gates_complete": True,
                "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True,
                "independent_decision_review_complete": True,
                "wps_visual_review_complete": True,
                "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": False,
                "author_self_check_used_as_independent_review": False,
                "diagram_present": True,
                "diagram_connectors_checked": True,
                "connector_crosses_node": True,
                "connector_semantics_mismatch": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T157",
            "name": "single reporting arrow into a peer-function container is valid",
            "input": {
                "document_type": "feasibility_study",
                "decision_mode": "government_approval",
                "fixture_kind": "master_regression",
                "text": "负责人以单一向下箭头连接团队容器，容器内六个职能并列且无穿线。",
                "master_contract_read": True,
                "project_regression_register_complete": True,
                "full_document_scanned": True,
                "docx_generation_requested": True,
                "closure_table_complete": True,
                "release_requested": True,
                "mode_specific_gates_complete": True,
                "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True,
                "independent_decision_review_complete": True,
                "wps_visual_review_complete": True,
                "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": False,
                "author_self_check_used_as_independent_review": False,
                "diagram_present": True,
                "diagram_connectors_checked": True,
                "connector_crosses_node": False,
                "connector_semantics_mismatch": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "BEIMING_MASTER_REGRESSION_FIT_PASS"},
        },
        {
            "id": "T158",
            "name": "number and unit split across WPS pages must fail",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "master_regression", "text": "页尾3,000，下一页以万元开头。",
                "master_contract_read": True, "project_regression_register_complete": True,
                "full_document_scanned": True, "docx_generation_requested": True,
                "closure_table_complete": True, "release_requested": True,
                "mode_specific_gates_complete": True, "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True, "independent_decision_review_complete": True,
                "wps_visual_review_complete": True, "all_reviews_bound_to_current_sha": True,
                "page_boundary_unresolved_count": 1, "new_user_feedback": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T159",
            "name": "orphan suffix or protected term across pages must fail",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "master_regression", "text": "页尾能源消费，页首量约；另一页以等职能开头。",
                "master_contract_read": True, "project_regression_register_complete": True,
                "full_document_scanned": True, "docx_generation_requested": True,
                "closure_table_complete": True, "release_requested": True,
                "mode_specific_gates_complete": True, "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True, "independent_decision_review_complete": True,
                "wps_visual_review_complete": True, "all_reviews_bound_to_current_sha": True,
                "page_boundary_unresolved_count": 2, "new_user_feedback": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T160",
            "name": "natural page continuation passes after boundary candidates are closed",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "master_regression", "text": "上一页以完整句号结束，下一页从完整新句开始。",
                "master_contract_read": True, "project_regression_register_complete": True,
                "full_document_scanned": True, "docx_generation_requested": True,
                "closure_table_complete": True, "release_requested": True,
                "mode_specific_gates_complete": True, "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True, "independent_decision_review_complete": True,
                "wps_visual_review_complete": True, "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "BEIMING_MASTER_REGRESSION_FIT_PASS"},
        },
        {
            "id": "T161",
            "name": "adjacent paraphrase duplicate with the same formula must fail",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "master_regression", "text": "两个相邻段落重复10条线、1.2吨、16小时、300天和86.8%的同一产能公式。",
                "master_contract_read": True, "project_regression_register_complete": True,
                "full_document_scanned": True, "docx_generation_requested": True,
                "closure_table_complete": True, "release_requested": True,
                "mode_specific_gates_complete": True, "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True, "independent_decision_review_complete": True,
                "wps_visual_review_complete": True, "all_reviews_bound_to_current_sha": True,
                "semantic_duplicate_unresolved_count": 1, "new_user_feedback": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T162",
            "name": "summary and conclusion may use a registered compressed echo",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "chapter_boundary", "text": "摘要和结论压缩回引财务指标。",
                "ownership_matrix_complete": True,
                "ownership_matrix": [{"claim_id": "C-FIN", "primary_chapter": "财务测算"}],
                "duplicate_claims": [{
                    "claim_id": "C-FIN", "primary_chapter": "财务测算",
                    "repeated_chapters": ["摘要", "结论"], "allowed_echo": True,
                    "role_distinct": True, "full_argument_repeated": False,
                }],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "CHAPTER_BOUNDARY_FIT_PASS"},
        },
        {
            "id": "T163",
            "name": "wrong subsection ownership and author navigation must fail",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "user_feedback_regression",
                "text": "客户信用和收汇段落落在绩效考核标题下，正文又写分别纳入后章。",
                "feedback_register_complete": True, "full_document_scanned": True,
                "semantic_duplicate_scan_complete": True, "semantic_duplicate_unresolved_count": 0,
                "chapter_ownership_scan_complete": True, "chapter_ownership_unresolved_count": 1,
                "author_navigation_unresolved_count": 1, "closure_matrix_complete": True,
                "issue_records": [{"issue_id": "FS-R18", "status": "PASS", "accepted_exceptions": []}],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "USER_FEEDBACK_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T164",
            "name": "chapter anchors in their primary headings pass",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "chapter_boundary", "text": "市场、融资和实施锚点均在各自主责章节。",
                "ownership_matrix_complete": True,
                "ownership_matrix": [
                    {"claim_id": "C-MKT", "primary_chapter": "市场分析"},
                    {"claim_id": "C-FIN", "primary_chapter": "投资与资金"},
                ],
                "duplicate_claims": [],
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "CHAPTER_BOUNDARY_FIT_PASS"},
        },
        {
            "id": "T165",
            "name": "two-entry toc tail page must fail when unresolved",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "master_regression", "text": "目录最后一页只有两条附录目录。",
                "master_contract_read": True, "project_regression_register_complete": True,
                "full_document_scanned": True, "docx_generation_requested": True,
                "closure_table_complete": True, "release_requested": True,
                "mode_specific_gates_complete": True, "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True, "independent_decision_review_complete": True,
                "wps_visual_review_complete": True, "all_reviews_bound_to_current_sha": True,
                "low_density_unresolved_count": 1, "new_user_feedback": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T166",
            "name": "documented cover low-density exception may pass",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "master_regression", "text": "封面低密度已按页面角色登记例外，正文无异常低密度页。",
                "master_contract_read": True, "project_regression_register_complete": True,
                "full_document_scanned": True, "docx_generation_requested": True,
                "closure_table_complete": True, "release_requested": True,
                "mode_specific_gates_complete": True, "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True, "independent_decision_review_complete": True,
                "wps_visual_review_complete": True, "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "BEIMING_MASTER_REGRESSION_FIT_PASS"},
        },
        {
            "id": "T167",
            "name": "reviews from an older feedback revision must fail",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "master_regression", "text": "当前反馈版本3，四路报告仍是版本2。",
                "master_contract_read": True, "project_regression_register_complete": True,
                "full_document_scanned": True, "docx_generation_requested": True,
                "closure_table_complete": True, "release_requested": True,
                "mode_specific_gates_complete": True, "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True, "independent_decision_review_complete": True,
                "wps_visual_review_complete": True, "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": True, "new_feedback_appended_to_permanent_registry": True,
                "old_pass_invalidated": True, "previous_release_status": "STALE_BY_NEW_USER_FEEDBACK",
                "current_feedback_revision": 3, "candidate_feedback_revision": 3,
                "docx_feedback_revision": 3, "language_review_feedback_revision": 2,
                "fact_finance_review_feedback_revision": 2, "decision_review_feedback_revision": 2,
                "wps_review_feedback_revision": 2,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "BEIMING_MASTER_REGRESSION_FIT_FAIL"},
        },
        {
            "id": "T168",
            "name": "current feedback revision and full WPS recheck pass",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "master_regression", "text": "当前反馈版本3已绑定候选、DOCX、WPS和四路复核。",
                "master_contract_read": True, "project_regression_register_complete": True,
                "full_document_scanned": True, "docx_generation_requested": True,
                "closure_table_complete": True, "release_requested": True,
                "mode_specific_gates_complete": True, "independent_language_review_complete": True,
                "independent_fact_finance_review_complete": True, "independent_decision_review_complete": True,
                "wps_visual_review_complete": True, "all_reviews_bound_to_current_sha": True,
                "new_user_feedback": True, "new_feedback_appended_to_permanent_registry": True,
                "old_pass_invalidated": True, "previous_release_status": "STALE_BY_NEW_USER_FEEDBACK",
                "current_feedback_revision": 3, "candidate_feedback_revision": 3,
                "docx_feedback_revision": 3, "language_review_feedback_revision": 3,
                "fact_finance_review_feedback_revision": 3, "decision_review_feedback_revision": 3,
                "wps_review_feedback_revision": 3, "wps_full_pages_rechecked_from_zero": True,
                "unchanged_page_pass_inherited": False,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "BEIMING_MASTER_REGRESSION_FIT_PASS"},
        },
        {
            "id": "T169",
            "name": "reference quantitative ranges cannot be self-declared away",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "feasibility_reference_format", "text": "参考目录2至3页，当前4页；目标18至22表，当前24表。",
                "reference_format_required": True, "reference_sha256": "b6d691",
                "reference_all_pages_reviewed": True, "chapter_budget_frozen": True,
                "narrative_table_figure_profile_frozen": True, "visual_grammar_frozen": True,
                "reference_quantitative_contract_frozen": True,
                "reference_quantitative_diff_complete": True,
                "reference_quantitative_unresolved_count": 2,
                "reference_format_closure_complete": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "FAIL", "reason": "FS_REFERENCE_FORMAT_FIT_FAIL"},
        },
        {
            "id": "T170",
            "name": "reference quantitative metrics within frozen ranges pass",
            "input": {
                "document_type": "feasibility_study", "decision_mode": "government_approval",
                "fixture_kind": "feasibility_reference_format", "text": "目录、章节预算、表图数量和方向序列均在写作前冻结范围内。",
                "reference_format_required": True, "reference_sha256": "b6d691",
                "reference_all_pages_reviewed": True, "chapter_budget_frozen": True,
                "narrative_table_figure_profile_frozen": True, "visual_grammar_frozen": True,
                "reference_quantitative_contract_frozen": True,
                "reference_quantitative_diff_complete": True,
                "reference_quantitative_unresolved_count": 0,
                "only_color_matched": False, "chapter_weight_mismatch": False,
                "table_workbook_drift": False, "unexplained_format_deviation": False,
                "reference_format_closure_complete": True,
            },
            "expected_route": {"document_type": "feasibility_study", "decision_mode": "government_approval"},
            "expected_gate": {"status": "PASS", "reason": "FS_REFERENCE_FORMAT_FIT_PASS"},
        },
    ]
    for fixture in items:
        payload = fixture.get("input", {})
        if payload.get("fixture_kind") == "feasibility_reference_format":
            payload.setdefault("reference_quantitative_contract_frozen", True)
            payload.setdefault("reference_quantitative_diff_complete", True)
            payload.setdefault("reference_quantitative_unresolved_count", 0)
            continue
        if payload.get("fixture_kind") == "user_feedback_regression":
            payload.setdefault("semantic_duplicate_scan_complete", True)
            payload.setdefault("semantic_duplicate_unresolved_count", 0)
            payload.setdefault("chapter_ownership_scan_complete", True)
            payload.setdefault("chapter_ownership_unresolved_count", 0)
            payload.setdefault("author_navigation_unresolved_count", 0)
            payload.setdefault("page_boundary_unresolved_count", 0)
            payload.setdefault("low_density_unresolved_count", 0)
            payload.setdefault("changed_page_only_visual_review", False)
            continue
        if payload.get("fixture_kind") != "master_regression":
            continue
        revision = payload.setdefault("current_feedback_revision", 1)
        payload.setdefault("candidate_feedback_revision", revision)
        payload.setdefault("docx_feedback_revision", revision)
        payload.setdefault("language_review_feedback_revision", revision)
        payload.setdefault("fact_finance_review_feedback_revision", revision)
        payload.setdefault("decision_review_feedback_revision", revision)
        payload.setdefault("wps_review_feedback_revision", revision)
        payload.setdefault("semantic_duplicate_scan_complete", True)
        payload.setdefault("semantic_duplicate_unresolved_count", 0)
        payload.setdefault("chapter_ownership_scan_complete", True)
        payload.setdefault("chapter_ownership_unresolved_count", 0)
        payload.setdefault("page_boundary_scan_complete", True)
        payload.setdefault("page_boundary_unresolved_count", 0)
        payload.setdefault("low_density_scan_complete", True)
        payload.setdefault("low_density_unresolved_count", 0)
        payload.setdefault("reference_quantitative_scan_complete", True)
        payload.setdefault("reference_quantitative_unresolved_count", 0)
        payload.setdefault("wps_full_pages_rechecked_from_zero", True)
        payload.setdefault("unchanged_page_pass_inherited", False)
        if payload.get("document_type") == "feasibility_study":
            payload.setdefault("feasibility_validator_reports_complete", True)
            payload.setdefault("feasibility_gate_statuses", {
                "FS_FINANCIAL_TEMPLATE_FIT": "PASS",
                "FS_DEMAND_BUILD_SOLUTION_FIT": "PASS",
                "FS_PUBLIC_UTILITY_APPLICABILITY_FIT": "PASS",
                "FS_NARRATIVE_TABLE_FIT": "PASS",
                "FS_FINANCIAL_REPORT_PROJECTION_FIT": "PASS",
                "FS_OFFICIAL_BASE_COVERAGE_FIT": "PASS",
                "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT": "PASS",
                "FS_CONDITIONAL_APPLICABILITY_FIT": "PASS",
                "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT": "PASS",
                "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT": "PASS",
                "FS_ENERGY_ANALYSIS_FIT": "PASS",
                "FS_OFFICIAL_MODULE_PLACEMENT_FIT": "PASS",
                "FS_VISUAL_EVIDENCE_LAYOUT_FIT": "PASS",
                "FS_WORD_LAYOUT_TYPOGRAPHY_FIT": "PASS",
                "FS_PROJECT_SHAPE_ROUTING_FIT": "PASS",
                "FS_NUMERICAL_SANITY_FIT": "PASS",
                "FS_SCOPE_MODEL_SYMMETRY_FIT": "PASS",
                "FS_DEMAND_OUTPUT_REVENUE_IDENTITY_FIT": "PASS",
                "FS_FUNDING_STATUS_CAPACITY_FIT": "PASS",
                "FS_STAKEHOLDER_RETURN_FIT": "PASS",
                "FS_ENGINEERING_PROVENANCE_FIT": "PASS",
                "FS_APPROVED_CORPUS_FIT": "PASS",
            })
        if payload.get("new_user_feedback", False):
            payload.setdefault("previous_release_status", "STALE_BY_NEW_USER_FEEDBACK")
    return items


def business_plan_identity_fixtures() -> list[dict[str, Any]]:
    def base_payload() -> dict[str, Any]:
        return {
            "fixture_kind": "business_plan_project_identity",
            "document_type": "business_plan",
            "decision_mode": "competition_judging",
            "text": (
                "对外产品为港口配套工程投建运一体化服务。"
                "交付范围包括工程方案、实施交付和运营服务。"
                "收费采用工程交付费加持续运营服务费。"
                "验收以阶段交付物和运营指标为依据。"
                "项目与客户价值：项目解决建运责任割裂。"
                "产品与实现机制：独立交付物由模块和服务构成。"
                "市场与商业模式：从买方价值连接收费。"
                "实施与增长：先单点验证再标准复制。"
                "产品机制与技术创新。业务闭环降低跨主体协同断点。任务、责任和数据贯通机制。图4-1业务闭环。"
                "实施交付与验收。模块化交付支持单点验证和复制。阶段交付物和验收口径。表6-1交付清单。"
                "## 1.2 项目定位。对外产品为港口配套工程服务。"
                "## 1.3 应用对象与应用场景。服务港口配套工程业主及建设场景。"
                "## 1.4 产品功能与服务内容。独立交付物由模块和服务构成。"
                "## 5.3 交付组织与验收流程。验收以阶段交付物和运营指标为依据。"
                "## 6.2 采购主体与合同范围。收费采用工程交付费加持续运营服务费。"
            ),
            "customer_buying_object": {
                "payer": "港口配套工程业主",
                "buyer_job": "按期取得可运营的配套工程",
                "purchased_deliverable": "投建运一体化工程交付服务",
                "external_product_identity": "港口配套工程投建运一体化服务",
                "submission_project_name": "港口配套工程智慧建造参赛项目",
                "first_transaction": "单个港口配套工程设计施工运维合同",
                "buyer_problem": "多方协同造成工期、成本和运营责任割裂",
                "buyer_outcome": "缩短交付周期并降低全周期成本",
                "vendor_revenue": "工程交付费与持续运营服务费",
                "excluded_scope": "不出售客户内部系统，不把示范案例本身作为产品",
            },
            "source_role_map": [
                {
                    "source_id": "SRC-EXT-001", "source": "对外投建运方案",
                    "role": "external_product", "supports_identity": "港口配套工程投建运一体化服务",
                    "aliases": ["投建运一体化服务"],
                },
                {
                    "source_id": "SRC-INT-001", "source": "企业DOP工作台",
                    "role": "internal_capability", "aliases": ["DOP", "DOP工作台"],
                },
                {
                    "source_id": "SRC-CASE-001", "source": "既有港悦项目",
                    "role": "reference_case", "aliases": ["港悦", "港悦项目"],
                },
                {
                    "source_id": "SRC-SCORE-001", "source": "竞赛评分细则",
                    "role": "evaluation_evidence", "aliases": ["评分细则"],
                },
            ],
            "frontstage_product_identities": ["港口配套工程投建运一体化服务"],
            "counterfactual_tests": {
                "remove_internal_platform": True,
                "remove_reference_case": True,
                "buyer_can_restate_purchase": True,
                "first_external_transaction_is_concrete": True,
            },
            "buyer_economics_profile": "complex_b2b",
            "buyer_economics": {
                "customer_cost_loss_or_risk": "工期延误、返工和运维割裂成本",
                "value_mechanism": "设计施工运维责任一体化与数据协同",
                "buyer_metric": "工期、变更率、全周期成本",
                "buyer_value": "减少延期损失和重复投入",
                "pricing_basis": "工程交付费加运营服务费",
                "vendor_revenue": "工程交付和持续运营收入",
                "vendor_cost": "设计、施工、设备及运维成本",
                "vendor_profit": "合同收入扣除履约成本后的利润",
            },
            "official_scorecard_available": True,
            "official_scorecard_indicators": ["科技创新", "生产交付"],
            "score_evidence_mapping": [
                {
                    "indicator": "科技创新", "frontstage_heading": "产品机制与技术创新",
                    "main_conclusion": "业务闭环降低跨主体协同断点",
                    "evidence_or_mechanism": "任务、责任和数据贯通机制",
                    "table_or_figure": "图4-1业务闭环", "state": "方案",
                },
                {
                    "indicator": "生产交付", "frontstage_heading": "实施交付与验收",
                    "main_conclusion": "模块化交付支持单点验证和复制",
                    "evidence_or_mechanism": "阶段交付物和验收口径",
                    "table_or_figure": "表6-1交付清单", "state": "方案",
                },
            ],
            "score_evidence_frontstage_visible": True,
            "score_mapping_backend_only": False,
            "outline_top_level_roles": [
                {"chapter": "项目与客户价值", "decision_question": "客户为什么需要本项目", "primary_conclusion": "项目解决建运责任割裂"},
                {"chapter": "产品与实现机制", "decision_question": "客户具体购买什么", "primary_conclusion": "独立交付物由模块和服务构成"},
                {"chapter": "市场与商业模式", "decision_question": "谁付费以及如何形成收入", "primary_conclusion": "从买方价值连接收费"},
                {"chapter": "实施与增长", "decision_question": "怎样交付并复制", "primary_conclusion": "先单点验证再标准复制"},
            ],
            "outline_fragmented": False,
            "duplicate_top_level_decision_roles": False,
            "unowned_top_level_chapters": False,
            "frontstage_heading_map": [
                {
                    "heading": "项目定位", "heading_function": "project_positioning",
                    "section_role": "project_overview", "occurrence_index": 1,
                    "body_anchor": "对外产品为港口配套工程服务",
                },
                {
                    "heading": "应用对象与应用场景", "heading_function": "application_scope",
                    "section_role": "project_overview", "occurrence_index": 1,
                    "body_anchor": "服务港口配套工程业主及建设场景",
                },
                {
                    "heading": "产品功能与服务内容", "heading_function": "product_function",
                    "section_role": "project_overview", "occurrence_index": 1,
                    "body_anchor": "独立交付物由模块和服务构成",
                },
                {
                    "heading": "交付组织与验收流程", "heading_function": "delivery_execution",
                    "section_role": "implementation", "occurrence_index": 1,
                    "body_anchor": "验收以阶段交付物和运营指标为依据",
                },
                {
                    "heading": "采购主体与合同范围", "heading_function": "procurement_contract",
                    "section_role": "business_model", "occurrence_index": 1,
                    "body_anchor": "收费采用工程交付费加持续运营服务费",
                },
            ],
            "chapter_role_map": {
                "1": "project_overview",
                "5": "implementation",
                "6": "business_model",
            },
        }

    def fixture(
        number: int,
        name: str,
        mutate: Any,
        status: str,
        reason: str,
    ) -> dict[str, Any]:
        payload = base_payload()
        mutate(payload)
        current_text_sha = hashlib.sha256(payload["text"].encode("utf-8")).hexdigest()
        payload["current_text_sha256"] = current_text_sha
        candidate_fixture_path = Path(__file__).resolve()
        payload.setdefault("candidate_document_path", str(candidate_fixture_path))
        payload.setdefault("candidate_document_sha256", file_sha256(candidate_fixture_path))
        if payload.pop("tamper_current_text_sha", False):
            payload["current_text_sha256"] = "0" * 64
            current_text_sha = payload["current_text_sha256"]

        source_fixture_paths = {
            "对外投建运方案": ROOT / "beiming-writing" / "references" / "business-plan-project-identity-contract.md",
            "企业DOP工作台": ROOT / "beiming-writing" / "references" / "mode-contracts.md",
            "既有港悦项目": ROOT / "beiming-writing" / "references" / "final-work-calibration.md",
            "竞赛评分细则": ROOT / "beiming-writing" / "references" / "master-regression-contract.md",
            "企业协同工作台产品包": ROOT / "beiming-writing" / "references" / "client-outcome-forward-contract.md",
            "饮品产品方案": ROOT / "beiming-writing" / "references" / "market-analysis-contract.md",
            "内部运营手册": ROOT / "beiming-writing" / "references" / "project-language-system.md",
        }
        for row in payload.get("source_role_map", []):
            source_fixture_path = source_fixture_paths.get(
                str(row.get("source", "")),
                ROOT / "beiming-writing" / "references" / "evidence-boundaries.md",
            )
            row.setdefault("source_path", str(source_fixture_path))
            row.setdefault("source_sha256", file_sha256(source_fixture_path))
            if "identity_aliases" not in row:
                row["identity_aliases"] = [
                    {"value": str(value), "identity_sensitive": len(str(value).strip()) >= 3}
                    for value in row.get("aliases", [])
                ]

        identity_rows = []
        for item in payload.get("frontstage_product_identities", []):
            if isinstance(item, dict):
                row = dict(item)
            else:
                row = {"identity": str(item), "anchor": str(item)}
            row.setdefault("current_text_sha256", current_text_sha)
            row.setdefault("candidate_document_sha256", payload["candidate_document_sha256"])
            identity_rows.append(row)
        payload["frontstage_product_identities"] = identity_rows

        if "frontstage_purchase_claims" not in payload:
            claim_rows = []
            triggers = re.compile(r"交付范围|交付物|客户购买|销售|外售|许可|部署|收费|验收|核心产品|对外产品|项目产品")
            for sentence in [
                value.strip() for value in re.split(r"[。；;\n]+", payload["text"])
                if value.strip() and triggers.search(value)
            ]:
                mapped_role = "explicit_exclusion" if re.search(r"不|不得|并非|不是|无需|禁止|避免", sentence) else "external_product"
                mapped_identity = (
                    payload["customer_buying_object"]["excluded_scope"]
                    if mapped_role == "explicit_exclusion"
                    else payload["customer_buying_object"]["external_product_identity"]
                )
                claim_rows.append({
                    "claim": sentence,
                    "claim_type": "purchase_or_delivery",
                    "mapped_role": mapped_role,
                    "mapped_identity": mapped_identity,
                    "anchor": sentence,
                    "current_text_sha256": current_text_sha,
                    "candidate_document_sha256": payload["candidate_document_sha256"],
                })
            payload["frontstage_purchase_claims"] = claim_rows
        else:
            for row in payload["frontstage_purchase_claims"]:
                row.setdefault("current_text_sha256", current_text_sha)
                row.setdefault("candidate_document_sha256", payload["candidate_document_sha256"])
        if payload.pop("weaken_last_purchase_anchor", False) and payload["frontstage_purchase_claims"]:
            payload["frontstage_purchase_claims"][-1]["anchor"] = "项目"

        for row in payload.get("score_evidence_mapping", []):
            row.setdefault("paragraph_anchor", row.get("frontstage_heading", ""))
            row.setdefault("conclusion_anchor", row.get("main_conclusion", ""))
            row.setdefault("evidence_anchor", row.get("evidence_or_mechanism", ""))
            row.setdefault("current_text_sha256", current_text_sha)
            row.setdefault("candidate_document_sha256", payload["candidate_document_sha256"])
        for row in payload.get("outline_top_level_roles", []):
            row.setdefault("heading_anchor", row.get("chapter", ""))
            row.setdefault("conclusion_anchor", row.get("primary_conclusion", ""))
            row.setdefault("current_text_sha256", current_text_sha)
            row.setdefault("candidate_document_sha256", payload["candidate_document_sha256"])

        if payload.pop("auto_bind_platform_purchase_evidence", False):
            external_row = next(row for row in payload["source_role_map"] if row["role"] == "external_product")
            payload["platform_purchase_evidence"] = {
                "contract_scope": {
                    "value": "独立部署许可和实施服务", "source_id": external_row["source_id"],
                    "source_sha256": external_row["source_sha256"], "anchor": "客户购买",
                },
                "deployment_scope": {
                    "value": "客户专属环境", "source_id": external_row["source_id"],
                    "source_sha256": external_row["source_sha256"], "anchor": "独立部署",
                },
                "acceptance_basis": {
                    "value": "功能、部署和培训验收清单", "source_id": external_row["source_id"],
                    "source_sha256": external_row["source_sha256"], "anchor": "验收",
                },
            }
        return {
            "id": f"T{number}",
            "name": name,
            "input": payload,
            "expected_route": {
                "document_type": payload["document_type"],
                "decision_mode": payload["decision_mode"],
            },
            "expected_gate": {"status": status, "reason": reason},
        }

    def generic_alias_boundary(payload: dict[str, Any]) -> None:
        new_identity = "港口智慧运营服务"
        payload["text"] = payload["text"].replace(
            payload["customer_buying_object"]["external_product_identity"], new_identity
        )
        payload["customer_buying_object"]["external_product_identity"] = new_identity
        payload["frontstage_product_identities"] = [new_identity]
        external_row = next(row for row in payload["source_role_map"] if row["role"] == "external_product")
        external_row["supports_identity"] = new_identity
        payload["source_role_map"].append({
            "source_id": "SRC-INT-GENERIC", "source": "内部运营手册",
            "role": "internal_capability",
            "identity_aliases": [{"value": "运营", "identity_sensitive": False}],
        })

    return [
        fixture(
            344,
            "frontstage prose sells the internal management platform as the external product",
            lambda payload: payload.update({"text": payload["text"] + "项目面向港口业主销售DOP工作台，并要求客户统一接入后开展业务。"}),
            "FAIL",
            "BP_INTERNAL_CAPABILITY_EXTERNALIZATION",
        ),
        fixture(
            345,
            "external buying object remains independent from the internal platform",
            lambda payload: None,
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            346,
            "frontstage prose uses the reference case as the current project identity",
            lambda payload: payload.update({"text": payload["text"] + "本计划将港悦项目作为当前项目身份，并据此对外参赛。"}),
            "FAIL",
            "BP_CASE_PRODUCT_IDENTITY_CONFLICT",
        ),
        fixture(
            347,
            "project identity survives removal of the flagship reference case",
            lambda payload: payload.update({
                "source_role_map": [
                    {
                        "source_id": "SRC-EXT-001", "source": "对外投建运方案",
                        "role": "external_product", "supports_identity": "港口配套工程投建运一体化服务",
                        "aliases": ["投建运一体化服务"],
                    },
                    {
                        "source_id": "SRC-INT-001", "source": "企业DOP工作台",
                        "role": "internal_capability", "aliases": ["DOP", "DOP工作台"],
                    },
                    {
                        "source_id": "SRC-SCORE-001", "source": "竞赛评分细则",
                        "role": "evaluation_evidence", "aliases": ["评分细则"],
                    },
                ]
            }),
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            348,
            "seller profit is stated without a complete buyer economics chain",
            lambda payload: payload["buyer_economics"].pop("buyer_value"),
            "FAIL",
            "BP_BUYER_ECONOMICS_FIT_FAIL",
        ),
        fixture(
            349,
            "buyer value connects to pricing and vendor unit economics",
            lambda payload: None,
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            350,
            "official score evidence is hidden in the backend",
            lambda payload: payload.update({
                "score_evidence_frontstage_visible": False,
                "score_mapping_backend_only": True,
            }),
            "FAIL",
            "BP_SCORE_EVIDENCE_FIT_FAIL",
        ),
        fixture(
            351,
            "score evidence is visible and every top-level chapter owns one decision question",
            lambda payload: None,
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            352,
            "partnership showcase is a valid business-plan decision route",
            lambda payload: payload.update({"decision_mode": "partnership_showcase"}),
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            353,
            "a former internal platform may become the product when purchase deployment and acceptance are evidenced",
            lambda payload: payload.update({
                "text": (
                    "客户购买企业协同工作台的独立部署、实施培训与验收服务。"
                    + payload["text"].replace("港口配套工程投建运一体化服务", "企业协同工作台")
                ),
                "customer_buying_object": {
                    **payload["customer_buying_object"],
                    "purchased_deliverable": "企业协同工作台独立部署与实施服务",
                    "external_product_identity": "企业协同工作台",
                    "submission_project_name": "企业协同工作台合作项目",
                    "first_transaction": "单家客户独立部署与验收合同",
                    "excluded_scope": "不包含客户生产控制系统和未经授权的第三方系统",
                },
                "source_role_map": [
                    {
                        "source_id": "SRC-EXT-PLATFORM", "source": "企业协同工作台产品包",
                        "role": "external_product", "supports_identity": "企业协同工作台",
                        "aliases": ["协同工作台"],
                    },
                    {
                        "source_id": "SRC-SCORE-001", "source": "竞赛评分细则",
                        "role": "evaluation_evidence", "aliases": ["评分细则"],
                    },
                ],
                "frontstage_product_identities": ["企业协同工作台"],
                "former_internal_platform_externalized": True,
                "auto_bind_platform_purchase_evidence": True,
                "counterfactual_tests": {
                    **payload["counterfactual_tests"], "remove_internal_platform": False,
                },
            }),
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            354,
            "frontstage body contradicts the buying-object card",
            lambda payload: payload.update({"text": payload["text"] + "项目交付范围包括DOP工作台账号、部署许可和客户培训，客户按DOP系统功能完成验收。"}),
            "FAIL",
            "BP_INTERNAL_CAPABILITY_EXTERNALIZATION",
        ),
        fixture(
            355,
            "one source cannot hold two primary roles",
            lambda payload: payload["source_role_map"].append({
                "source_id": "SRC-INT-001", "source": "企业DOP工作台",
                "role": "external_product", "supports_identity": "港口配套工程投建运一体化服务",
                "aliases": ["DOP"],
            }),
            "FAIL",
            "BP_SOURCE_ROLE_FIT_FAIL",
        ),
        fixture(
            356,
            "source-role map without an external-product source fails",
            lambda payload: payload.update({
                "source_role_map": [
                    row for row in payload["source_role_map"] if row["role"] != "external_product"
                ]
            }),
            "FAIL",
            "BP_SOURCE_ROLE_FIT_FAIL",
        ),
        fixture(
            357,
            "buying-object card missing vendor revenue fails",
            lambda payload: payload["customer_buying_object"].pop("vendor_revenue"),
            "FAIL",
            "BP_CUSTOMER_BUYING_OBJECT_FIT_FAIL",
        ),
        fixture(
            358,
            "score mapping with an incomplete frontstage anchor fails",
            lambda payload: payload["score_evidence_mapping"][0].pop("table_or_figure"),
            "FAIL",
            "BP_SCORE_EVIDENCE_FIT_FAIL",
        ),
        fixture(
            359,
            "outline fragmentation fails independently from score evidence",
            lambda payload: payload.update({"outline_fragmented": True}),
            "FAIL",
            "BP_OUTLINE_COMPRESSION_FIT_FAIL",
        ),
        fixture(
            360,
            "real top-level role table with unique decision questions passes",
            lambda payload: None,
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            361,
            "B2C business plan uses buying scenario willingness and repeat logic instead of fabricated cost savings",
            lambda payload: (
                payload.update({
                    "text": payload["text"].replace(
                        "港口配套工程投建运一体化服务", "地方风味现制饮品"
                    ).replace(
                        "工程方案、实施交付和运营服务", "现制饮品"
                    ).replace(
                        "工程交付费加持续运营服务费", "单杯销售定价"
                    ),
                    "customer_buying_object": {
                        "payer": "校园消费者", "buyer_job": "购买日常饮品",
                        "purchased_deliverable": "现制地方风味饮品",
                        "external_product_identity": "地方风味现制饮品",
                        "submission_project_name": "校园地方风味饮品项目",
                        "first_transaction": "校园点位单杯购买",
                        "buyer_problem": "现有饮品风味同质化",
                        "buyer_outcome": "获得可识别且价格可接受的风味选择",
                        "vendor_revenue": "单杯销售收入",
                        "excluded_scope": "不宣传医疗或保健功效",
                    },
                    "source_role_map": [
                        {
                            "source_id": "SRC-EXT-B2C", "source": "饮品产品方案",
                            "role": "external_product", "supports_identity": "地方风味现制饮品",
                            "aliases": ["地方风味饮品"],
                        },
                        {
                            "source_id": "SRC-SCORE-001", "source": "竞赛评分细则",
                            "role": "evaluation_evidence", "aliases": ["评分细则"],
                        },
                    ],
                    "frontstage_product_identities": ["地方风味现制饮品"],
                    "buyer_economics_profile": "b2c",
                    "buyer_economics": {
                        "buying_scenario": "校园课间与用餐时段",
                        "willingness_basis": "目标价带和竞品实付价",
                        "repeat_or_substitution": "以风味识别和复购记录验证",
                    },
                }),
                payload["frontstage_heading_map"][4].update({"body_anchor": "收费采用单杯销售定价"}),
            ),
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            362,
            "light B2B business plan uses a proportional buyer-value profile",
            lambda payload: payload.update({
                "buyer_economics_profile": "light_b2b",
                "buyer_economics": {
                    "purchase_reason": "减少现场协调时间",
                    "value_indicator": "平均闭环时长",
                    "pricing_basis": "按项目服务包收费",
                },
            }),
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            363,
            "an unregistered extra frontstage product identity fails",
            lambda payload: (
                payload.update({"text": payload["text"] + "对外产品为另一套港口数字化平台。"}),
                payload["frontstage_product_identities"].append("另一套港口数字化平台"),
            ),
            "FAIL",
            "BP_CUSTOMER_BUYING_OBJECT_FIT_FAIL",
        ),
        fixture(
            364,
            "the same physical source cannot bypass role uniqueness with a new display id",
            lambda payload: payload["source_role_map"].append({
                "source_id": "SRC-MINTED-999", "source": "企业DOP工作台",
                "role": "external_product", "supports_identity": "港口配套工程投建运一体化服务",
                "aliases": ["DOP", "DOP工作台"],
            }),
            "FAIL",
            "BP_SOURCE_ROLE_FIT_FAIL",
        ),
        fixture(
            365,
            "buyer economics cannot be waived with an arbitrary not-applicable reason",
            lambda payload: payload.update({
                "buyer_economics_profile": "not_applicable",
                "buyer_economics": {},
                "buyer_economics_not_applicable_reason": "无",
            }),
            "FAIL",
            "BP_BUYER_ECONOMICS_FIT_FAIL",
        ),
        fixture(
            366,
            "former internal platform needs source-bound contract deployment and acceptance evidence",
            lambda payload: payload.update({
                "former_internal_platform_externalized": True,
                "platform_purchase_evidence": {
                    "contract_scope": {"value": "有"},
                    "deployment_scope": {"value": "有"},
                    "acceptance_basis": {"value": "有"},
                },
            }),
            "FAIL",
            "BP_INTERNAL_CAPABILITY_EXTERNALIZATION",
        ),
        fixture(
            367,
            "different chapter questions cannot share the same primary conclusion",
            lambda payload: payload["outline_top_level_roles"][1].update({
                "primary_conclusion": payload["outline_top_level_roles"][0]["primary_conclusion"]
            }),
            "FAIL",
            "BP_OUTLINE_COMPRESSION_FIT_FAIL",
        ),
        fixture(
            368,
            "a legitimate two-chapter partnership brief is not rejected by the compression gate",
            lambda payload: payload.update({
                "decision_mode": "partnership_showcase",
                "outline_top_level_roles": payload["outline_top_level_roles"][:2],
            }),
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            369,
            "score mapping anchors must exist in the current bound text",
            lambda payload: payload["score_evidence_mapping"][0].update({
                "frontstage_heading": "正文不存在的标题",
                "table_or_figure": "正文不存在的图表",
                "paragraph_anchor": "正文不存在的段落",
            }),
            "FAIL",
            "BP_SCORE_EVIDENCE_FIT_FAIL",
        ),
        fixture(
            370,
            "a generic non-sensitive alias does not trigger platform externalization",
            generic_alias_boundary,
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            371,
            "explicit negative boundaries about platforms and cases do not trigger false positives",
            lambda payload: payload.update({
                "text": payload["text"] + "本项目不销售DOP工作台，不把港悦项目作为外部产品。"
            }),
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            372,
            "derived work artifacts bound to a stale normalized-text sha fail",
            lambda payload: payload.update({"tamper_current_text_sha": True}),
            "FAIL",
            "BP_ARTIFACT_BINDING_FIT_FAIL",
        ),
        fixture(
            373,
            "candidate document sha must be recomputed from the real file",
            lambda payload: payload.update({"candidate_document_sha256": "0" * 64}),
            "FAIL",
            "BP_ARTIFACT_BINDING_FIT_FAIL",
        ),
        fixture(
            374,
            "source path must exist and its sha must be recomputed",
            lambda payload: payload["source_role_map"][1].update({
                "source_path": "/does/not/exist/DOP-copy.docx",
                "source_sha256": "0" * 64,
            }),
            "FAIL",
            "BP_SOURCE_ROLE_FIT_FAIL",
        ),
        fixture(
            375,
            "a generic short anchor cannot falsely map a second purchase object",
            lambda payload: payload.update({
                "text": payload["text"] + "项目交付范围包括另一套数字化平台账号。",
                "weaken_last_purchase_anchor": True,
            }),
            "FAIL",
            "BP_ARTIFACT_BINDING_FIT_FAIL",
        ),
        fixture(
            376,
            "postposed negative wording does not falsely externalize an internal platform",
            lambda payload: payload.update({
                "text": payload["text"] + "DOP工作台不作为外部产品。"
            }),
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            377,
            "a two-character identity-sensitive brand still triggers externalization conflict",
            lambda payload: (
                payload["source_role_map"].append({
                    "source_id": "SRC-INT-TWOCHAR", "source": "内部云枢平台说明",
                    "role": "internal_capability",
                    "identity_aliases": [{"value": "云枢", "identity_sensitive": True}],
                }),
                payload.update({"text": payload["text"] + "云枢作为外部产品向客户交付。"}),
            ),
            "FAIL",
            "BP_INTERNAL_CAPABILITY_EXTERNALIZATION",
        ),
        fixture(
            378,
            "score conclusion and mechanism must be supported by their own real anchors",
            lambda payload: payload["score_evidence_mapping"][0].update({
                "main_conclusion": "正文不存在的主结论",
                "evidence_or_mechanism": "正文不存在的证据机理",
                "conclusion_anchor": "业务闭环降低跨主体协同断点",
                "evidence_anchor": "任务、责任和数据贯通机制",
            }),
            "FAIL",
            "BP_SCORE_EVIDENCE_FIT_FAIL",
        ),
        fixture(
            379,
            "outline chapter and conclusion fields must match their bound text anchors",
            lambda payload: payload["outline_top_level_roles"][0].update({
                "chapter": "正文不存在的章节",
                "primary_conclusion": "正文不存在的章节结论",
                "heading_anchor": "项目与客户价值",
                "conclusion_anchor": "项目解决建运责任割裂",
            }),
            "FAIL",
            "BP_OUTLINE_COMPRESSION_FIT_FAIL",
        ),
        fixture(
            380,
            "backstage buying-object language cannot become a project-overview heading",
            lambda payload: (
                payload.update({"text": payload["text"].replace("## 1.2 项目定位。", "## 1.2 项目定位与购买对象。")}),
                payload["frontstage_heading_map"][0].update({"heading": "项目定位与购买对象"}),
            ),
            "FAIL",
            "BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL",
        ),
        fixture(
            381,
            "synthetic delivery-structure language cannot label product functions",
            lambda payload: (
                payload.update({"text": payload["text"].replace("## 1.4 产品功能与服务内容。", "## 1.4 核心方案与交付结构。")}),
                payload["frontstage_heading_map"][2].update({"heading": "核心方案与交付结构"}),
            ),
            "FAIL",
            "BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL",
        ),
        fixture(
            382,
            "project positioning application scope and product functions pass as frontstage headings",
            lambda payload: None,
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            383,
            "procurement language in the project-overview role fails placement alignment",
            lambda payload: payload["frontstage_heading_map"][4].update({"section_role": "project_overview"}),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL",
        ),
        fixture(
            384,
            "procurement and delivery headings pass in their proper business and implementation roles",
            lambda payload: None,
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            385,
            "backstage artifact names cannot appear in client headings",
            lambda payload: (
                payload.update({"text": payload["text"] + "## 1.5 客户购买对象卡。## 1.6 source_role_map。"}),
                payload["frontstage_heading_map"].append({
                    "heading": "客户购买对象卡", "heading_function": "application_scope",
                    "section_role": "project_overview", "occurrence_index": 1,
                    "body_anchor": "服务港口配套工程业主及建设场景",
                }),
            ),
            "FAIL",
            "BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL",
        ),
        fixture(
            386,
            "a forbidden heading appended to text cannot be hidden by omitting it from the map",
            lambda payload: payload.update({"text": payload["text"] + "## 1.7 项目定位与购买对象。"}),
            "FAIL",
            "BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL",
        ),
        fixture(
            387,
            "a procurement heading physically moved into chapter one cannot self-report business-model role",
            lambda payload: payload.update({
                "text": payload["text"].replace("## 6.2 采购主体与合同范围。", "## 1.5 采购主体与合同范围。")
            }),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL",
        ),
        fixture(
            388,
            "a professional keyword cannot carry a synthetic composite tail",
            lambda payload: (
                payload.update({"text": payload["text"].replace("## 1.2 项目定位。", "## 1.2 项目定位与价值耦合引擎。")}),
                payload["frontstage_heading_map"][0].update({"heading": "项目定位与价值耦合引擎"}),
            ),
            "FAIL",
            "BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL",
        ),
        fixture(
            389,
            "a professional sensitive heading in text must still be registered in the heading map",
            lambda payload: payload.update({"text": payload["text"] + "## 1.8 客户价值。项目帮助客户降低全周期成本。"}),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL",
        ),
        fixture(
            390,
            "every project-overview subheading must be mapped even without a sensitive keyword",
            lambda payload: payload.update({"text": payload["text"] + "## 1.9 价值界面与能力图谱。本节标题没有明确专业功能。"}),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL",
        ),
        fixture(
            391,
            "each duplicate heading occurrence must be mapped to its own physical chapter",
            lambda payload: payload.update({"text": payload["text"] + "## 1.9 采购主体与合同范围。该标题错误重复在项目概述。"}),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL",
        ),
        fixture(
            392,
            "payer buyer-job and external-product fields cannot leak into client headings",
            lambda payload: payload.update({"text": payload["text"] + "## 1.10 payer。## 1.11 buyer_job。## 1.12 external_product_identity。"}),
            "FAIL",
            "BP_FRONTSTAGE_TERMINOLOGY_FIT_FAIL",
        ),
        fixture(
            393,
            "professional project-positioning heading cannot keep a procurement-perspective opening",
            lambda payload: (
                payload.update({
                    "text": payload["text"].replace(
                        "## 1.2 项目定位。对外产品为港口配套工程服务。",
                        "## 1.2 项目定位。港口业主购买的是一套投建运服务。采购内容包括工程方案和年度服务。在合同层面可采购独立模块。",
                    )
                }),
                payload["frontstage_heading_map"][0].update({
                    "body_anchor": "港口业主购买的是一套投建运服务"
                }),
            ),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE",
        ),
        fixture(
            394,
            "project positioning opens with project nature before procurement details",
            lambda payload: None,
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            395,
            "an abstract subheading outside project overview cannot be omitted from the map",
            lambda payload: payload.update({"text": payload["text"] + "## 4.8 价值界面与能力图谱。本节未登记标题功能。"}),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL",
        ),
        fixture(
            396,
            "one procurement sentence before the project definition still fails positioning role",
            lambda payload: (
                payload.update({
                    "text": payload["text"].replace(
                        "## 1.2 项目定位。对外产品为港口配套工程服务。",
                        "## 1.2 项目定位。港口业主购买的是一套投建运服务。本项目面向港口配套工程提供数字化管理。",
                    )
                }),
                payload["frontstage_heading_map"][0].update({
                    "body_anchor": "本项目面向港口配套工程提供数字化管理"
                }),
            ),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE",
        ),
        fixture(
            397,
            "generic four-keyword sentence cannot justify a procurement-dominated positioning opening",
            lambda payload: (
                payload.update({
                    "text": payload["text"].replace(
                        "## 1.2 项目定位。对外产品为港口配套工程服务。",
                        "## 1.2 项目定位。本项目面向客户提供服务，解决问题。港口业主购买的是一套投建运服务，采购内容包括工程方案和年度服务，合同范围覆盖实施与运营。",
                    )
                }),
                payload["frontstage_heading_map"][0].update({
                    "body_anchor": "本项目面向客户提供服务",
                    "opening_semantic_anchors": [
                        {"value": "智慧客户", "category": "service_object"},
                        {"value": "数字服务", "category": "product_function"},
                    ],
                }),
            ),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE",
        ),
        fixture(
            398,
            "concrete project definition with two anchors may summarize procurement afterward",
            lambda payload: (
                payload.update({
                    "text": payload["text"].replace(
                        "## 1.2 项目定位。对外产品为港口配套工程服务。",
                        "## 1.2 项目定位。港筑云枢定位为面向港口业主的配套工程投建运服务，应用于新建、改扩建和存量运维场景，提供数字化策划、建造、资产交付和运营支持，目标是缩短交付周期并降低全生命周期成本。\n采购内容可按模块组合，合同范围覆盖实施与运营，客户按年度采购运维服务。",
                    )
                }),
                payload["frontstage_heading_map"][0].update({
                    "body_anchor": "港筑云枢定位为面向港口业主的配套工程投建运服务",
                    "opening_semantic_anchors": [
                        {"value": "港口业主", "category": "service_object"},
                        {"value": "投建运服务", "category": "product_function"},
                    ],
                }),
            ),
            "PASS",
            "BP_PROJECT_IDENTITY_AND_BUYER_FIT_PASS",
        ),
        fixture(
            399,
            "transaction synonyms cannot replace procurement words in a positioning opening",
            lambda payload: (
                payload.update({
                    "text": payload["text"].replace(
                        "## 1.2 项目定位。对外产品为港口配套工程服务。",
                        "## 1.2 项目定位。港口业主可订购整体服务包，项目按年计费并分期支付，双方签约后按模块选购，服务价格根据模块组合确定。",
                    )
                }),
                payload["frontstage_heading_map"][0].update({
                    "body_anchor": "港口业主可订购整体服务包"
                }),
            ),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE",
        ),
        fixture(
            400,
            "sales pricing and fee synonyms cannot define a positioning opening",
            lambda payload: (
                payload.update({
                    "text": payload["text"].replace(
                        "## 1.2 项目定位。对外产品为港口配套工程服务。",
                        "## 1.2 项目定位。项目面向港口业主销售一体化服务，产品售价按模块确定，双方成交后提供服务，客户承担年度服务费、许可费和平台使用费。",
                    )
                }),
                payload["frontstage_heading_map"][0].update({
                    "body_anchor": "项目面向港口业主销售一体化服务"
                }),
            ),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE",
        ),
        fixture(
            401,
            "buy-in acquisition and payment synonyms cannot define a positioning opening",
            lambda payload: (
                payload.update({
                    "text": payload["text"].replace(
                        "## 1.2 项目定位。对外产品为港口配套工程服务。",
                        "## 1.2 项目定位。客户愿意为整体方案买单，港口业主可购入模块化服务，项目按需求采买设备与服务，客户认购年度服务包并交费。",
                    )
                }),
                payload["frontstage_heading_map"][0].update({
                    "body_anchor": "客户愿意为整体方案买单"
                }),
            ),
            "FAIL",
            "HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE",
        ),
    ] + AUTHORITY_DIRECTORY_FIXTURES


def main() -> None:
    router = ROOT / "beiming-writing" / "SKILL.md"
    contracts = ROOT / "beiming-writing" / "references" / "mode-contracts.md"
    client_voice = ROOT / "beiming-writing" / "references" / "client-final-voice.md"
    advantage_overlay = ROOT / "beiming-writing" / "references" / "advantage-amplification-overlay.md"
    claim_compression = ROOT / "beiming-writing" / "references" / "claim-compression-contract.md"
    language_system = ROOT / "beiming-writing" / "references" / "project-language-system.md"
    feedback_contract = ROOT / "beiming-writing" / "references" / "user-feedback-regression-contract.md"
    master_contract = ROOT / "beiming-writing" / "references" / "master-regression-contract.md"
    client_liaison_contract = ROOT / "beiming-writing" / "references" / "client-liaison-contract.md"
    client_liaison_profiles = ROOT / "beiming-writing" / "references" / "client-liaison-question-profiles.md"
    chapter_boundary_contract = ROOT / "beiming-writing" / "references" / "chapter-boundary-contract.md"
    reference_format_contract = ROOT / "beiming-writing" / "references" / "feasibility-reference-format-contract.md"
    business_plan_external_calibration = ROOT / "beiming-writing" / "references" / "business-plan-external-optimized-calibration-20261008.md"
    universal_template_profile = ROOT / "beiming-writing" / "references" / "feasibility-universal-reference-template-profile-20261003.md"
    universal_template_profile_json = ROOT / "beiming-writing" / "references" / "feasibility-universal-reference-template-profile-20261003.json"
    industrial_template_profile = ROOT / "beiming-writing" / "references" / "feasibility-industrial-entity-template-profile-20261003.md"
    industrial_template_profile_json = ROOT / "beiming-writing" / "references" / "feasibility-industrial-entity-template-profile-20261003.json"
    site_factor_contract = ROOT / "beiming-writing" / "references" / "feasibility-site-selection-factor-contract.md"
    default_format_contract = ROOT / "beiming-writing" / "references" / "feasibility-default-format-contract.md"
    default_format_profile = ROOT / "beiming-delivery-qa" / "references" / "feasibility-user-format-profile-20260923.json"
    commercial_finance_contract = ROOT / "beiming-writing" / "references" / "commercial-finance-first-contract.md"
    commercial_finance_validator = ROOT / "beiming-finance-review" / "scripts" / "validate_commercial_finance_first.py"
    commercial_finance_test = ROOT / "beiming-finance-review" / "scripts" / "test_validate_commercial_finance_first.py"
    formal_engineering_review_contract = ROOT / "beiming-writing" / "references" / "formal-engineering-review-contract.md"
    formal_engineering_contract = ROOT / "beiming-writing" / "references" / "formal-engineering-writing-contract.md"
    formal_engineering_profile = ROOT / "beiming-delivery-qa" / "references" / "formal-engineering-format-20260923.json"
    formal_engineering_copy_validator = ROOT / "beiming-delivery-qa" / "scripts" / "validate_formal_engineering_copy.py"
    formal_engineering_copy_test = ROOT / "beiming-delivery-qa" / "scripts" / "test_validate_formal_engineering_copy.py"
    formal_engineering_format_validator = ROOT / "beiming-delivery-qa" / "scripts" / "validate_formal_engineering_format.py"
    formal_engineering_format_test = ROOT / "beiming-delivery-qa" / "scripts" / "test_validate_formal_engineering_format.py"
    teacher_fs_feedback = ROOT / "beiming-writing" / "references" / "teacher-feedback-feasibility-20260818.md"
    outcome_contract = ROOT / "beiming-writing" / "references" / "client-outcome-forward-contract.md"
    project_identity_contract = ROOT / "beiming-writing" / "references" / "business-plan-project-identity-contract.md"
    frontstage_terminology_contract = ROOT / "beiming-writing" / "references" / "business-plan-frontstage-terminology-contract.md"
    frontstage = ROOT / "beiming-writing" / "references" / "frontstage-completeness-contract.md"
    market_contract = ROOT / "beiming-writing" / "references" / "market-analysis-contract.md"
    holdout = ROOT / "beiming-writing" / "references" / "input-only-validation-protocol.md"
    profiles = ROOT / "beiming-writing" / "references" / "feasibility-outline-profiles.md"
    source_manifest_md = ROOT / "beiming-writing" / "references" / "feasibility-outline-source-manifest.md"
    source_manifest_json = ROOT / "beiming-writing" / "references" / "feasibility-outline-source-manifest.json"
    template_pack_catalog = ROOT / "beiming-writing" / "references" / "feasibility-template-pack-catalog-20260819.md"
    gov_full = ROOT / "beiming-writing" / "references" / "feasibility-government-general-2023-user-copy-full.md"
    practical_full = ROOT / "beiming-writing" / "references" / "feasibility-practical-working-template-full.md"
    outline_assets = ROOT / "beiming-writing" / "assets" / "feasibility-outlines"
    order = ROOT / "beiming-order-triage" / "SKILL.md"
    source_intake = ROOT / "beiming-source-intake" / "SKILL.md"
    client_liaison = ROOT / "beiming-client-liaison" / "SKILL.md"
    client_liaison_validator = ROOT / "beiming-client-liaison" / "scripts" / "validate_client_liaison.py"
    client_liaison_validator_test = ROOT / "beiming-client-liaison" / "scripts" / "test_validate_client_liaison.py"
    client_liaison_master_test = ROOT / "beiming-client-liaison" / "scripts" / "test_client_liaison_master_integration.py"
    client_liaison_release_validator = ROOT / "beiming-client-liaison" / "scripts" / "validate_client_liaison_release.py"
    client_liaison_release_test = ROOT / "beiming-client-liaison" / "scripts" / "test_validate_client_liaison_release.py"
    client_liaison_release_manifest = ROOT / "beiming-client-liaison" / "references" / "client-liaison-corpus-release.json"
    outline = ROOT / "beiming-outline-planning" / "SKILL.md"
    business = ROOT / "beiming-business-plan" / "SKILL.md"
    financing = ROOT / "beiming-financing-plan" / "SKILL.md"
    feasibility = ROOT / "beiming-feasibility-study" / "SKILL.md"
    project_proposal = ROOT / "beiming-project-proposal" / "SKILL.md"
    project_proposal_profile = ROOT / "beiming-writing" / "references" / "project-proposal-template-profile-20261003.md"
    project_proposal_profile_json = ROOT / "beiming-writing" / "references" / "project-proposal-template-profile-20261003.json"
    finance_review = ROOT / "beiming-finance-review" / "SKILL.md"
    delivery = ROOT / "beiming-delivery-qa" / "SKILL.md"
    word_layout = ROOT / "beiming-delivery-qa" / "references" / "word-layout-standard.md"
    validator = ROOT / "beiming-delivery-qa" / "scripts" / "validate_client_clean_copy.py"
    master_artifact_validator = ROOT / "beiming-delivery-qa" / "scripts" / "validate_master_regression_artifacts.py"
    master_artifact_validator_test = ROOT / "beiming-delivery-qa" / "scripts" / "test_validate_master_regression_artifacts.py"
    feasibility_hard_rules_validator = ROOT / "beiming-delivery-qa" / "scripts" / "validate_feasibility_hard_rules.py"
    feasibility_content_depth_test = ROOT / "beiming-delivery-qa" / "scripts" / "test_validate_feasibility_content_depth_market_visual.py"
    feasibility_site_factor_test = ROOT / "beiming-delivery-qa" / "scripts" / "test_validate_feasibility_site_selection_factor.py"
    feasibility_docx_measure = ROOT / "beiming-delivery-qa" / "scripts" / "measure_docx_delivery.py"
    feasibility_positive_validator = ROOT / "beiming-delivery-qa" / "scripts" / "validate_feasibility_positive_argumentation.py"
    feasibility_overview_validator = ROOT / "beiming-delivery-qa" / "scripts" / "validate_feasibility_overview.py"
    feasibility_word_guard = ROOT / "beiming-delivery-qa" / "scripts" / "guard_feasibility_word_generation.py"
    feasibility_positive_reference = ROOT / "beiming-delivery-qa" / "references" / "feasibility-positive-argumentation-review.md"
    feasibility_word_layout_validator = ROOT / "beiming-delivery-qa" / "scripts" / "validate_feasibility_word_layout.py"
    feasibility_wps_exporter = ROOT / "beiming-delivery-qa" / "scripts" / "export_feasibility_wps_pdf.py"
    feasibility_corpus_leakage_validator = ROOT / "beiming-delivery-qa" / "scripts" / "validate_feasibility_corpus_leakage.py"
    feasibility_financial_validator = ROOT / "beiming-finance-review" / "scripts" / "validate_feasibility_financial_template.py"
    user_hard_rules = ROOT / "beiming-writing" / "references" / "feasibility-user-hard-rules-contract.md"
    approved_corpus = ROOT / "beiming-writing" / "references" / "feasibility-approved-corpus-contract.md"
    approved_profiles = ROOT / "beiming-writing" / "references" / "feasibility-approved-corpus-profiles.md"
    wps_contract = ROOT / "beiming-writing" / "references" / "feasibility-wps-native-contract.md"
    financial_manifest = ROOT / "beiming-writing" / "references" / "feasibility-financial-template-manifest.json"

    errors: list[str] = []
    for path in (
        router, contracts, client_voice, advantage_overlay, claim_compression, language_system, feedback_contract, master_contract, client_liaison_contract, client_liaison_profiles, reference_format_contract, business_plan_external_calibration, universal_template_profile, universal_template_profile_json, industrial_template_profile, industrial_template_profile_json, site_factor_contract, default_format_contract, default_format_profile, teacher_fs_feedback, outcome_contract, project_identity_contract, frontstage_terminology_contract, frontstage, market_contract, holdout, profiles, source_manifest_md,
        source_manifest_json, template_pack_catalog, gov_full, practical_full, order, source_intake, client_liaison, client_liaison_validator, client_liaison_validator_test, client_liaison_master_test, client_liaison_release_validator, client_liaison_release_test, client_liaison_release_manifest, outline, business, financing,
        feasibility, project_proposal, project_proposal_profile, project_proposal_profile_json, finance_review, delivery, word_layout, validator, master_artifact_validator, master_artifact_validator_test,
        feasibility_hard_rules_validator, feasibility_content_depth_test, feasibility_site_factor_test, feasibility_docx_measure, feasibility_positive_validator, feasibility_overview_validator, feasibility_word_guard,
        feasibility_positive_reference, feasibility_word_layout_validator, feasibility_wps_exporter,
        feasibility_corpus_leakage_validator, feasibility_financial_validator,
        user_hard_rules, approved_corpus, approved_profiles, wps_contract, financial_manifest,
        formal_engineering_contract, formal_engineering_profile,
        formal_engineering_copy_validator, formal_engineering_copy_test,
        formal_engineering_format_validator, formal_engineering_format_test,
    ):
        if not path.is_file():
            errors.append(f"missing file: {path}")
    if errors:
        print(json.dumps({"status": "FAIL", "errors": errors}, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    for path in (commercial_finance_contract, commercial_finance_validator, commercial_finance_test, formal_engineering_review_contract):
        if not path.is_file():
            errors.append(f"missing commercial-production resource: {path}")
    for entry in (router, order, source_intake, client_liaison, outline, business, financing, feasibility, finance_review, delivery):
        errors += require(entry, ("commercial-finance-first-contract.md", "finance_initial → outline → body → delivery_qa", "validate_commercial_finance_first.py", "正常生产没有同案标准答案"))
    errors += require(commercial_finance_contract, ("business_plan", "financing_plan", "feasibility_study", "projection_recheck", "NOT_APPLICABLE", "原生", "独立", "unit_economics", "cash_runway", "milestone_funding"))
    errors += require(formal_engineering_review_contract, ("FORMAL_ENGINEERING_REVIEW_20260927_V2", "chapter_judgments", "source_state", "当前", "机器"))

    errors += require(router, ("document_type", "decision_mode", "frontstage_evidence_mode", "BEIMING_MASTER_REGRESSION_FIT", "master-regression-contract.md", "chapter-boundary-contract.md", "CHAPTER_BOUNDARY_FIT", "FS_FRONT_MATTER_FIT", "FS_TEACHER_COURSE_FIT", "FS_REFERENCE_FORMAT_FIT", "feasibility-reference-format-contract.md", "feasibility-default-format-contract.md", "FS_USER_FORMAT_20260923_V3", "government-front-matter-contract.md", "teacher-feasibility-course-contract.md", "《历史问题关闭表》", "独立语言", "独立事实财务", "独立客户决策", "WPS 原生全页视觉", "CLIENT_OUTCOME_FIT", "client-outcome-forward-contract.md", "business-plan-project-identity-contract.md", "business-plan-frontstage-terminology-contract.md", "BP_PROJECT_PROPOSITION_FIT", "BP_CUSTOMER_BUYING_OBJECT_FIT", "BP_SOURCE_ROLE_FIT", "BP_BUYER_ECONOMICS_FIT", "BP_SCORE_EVIDENCE_FIT", "BP_OUTLINE_COMPRESSION_FIT", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "source_native_terminology_register", "chapter_role_map", "frontstage_heading_map", "parent_heading", "--document-type", "《客户购买对象卡》", "《资料角色图》", "CLAIM_COMPRESSION_FIT", "claim-compression-contract.md", "persuasion_profile", "advantage_forward", "ADVANTAGE_FIT", "LANGUAGE_SYSTEM_FIT", "FS_ARGUMENTATION_VOICE_FIT", "FS_POSITIVE_ARGUMENTATION_FIT", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT", "frozen_body_min_chars", "FS_MATURITY_FIT", "FS_OUTLINE_PROFILE_FIT", "FS_OUTLINE_STRUCTURE_FIT", "teacher_course_practical_13_chapter", "feasibility-template-pack-catalog-20260819.md", "USER_FEEDBACK_REGRESSION_FIT", "teacher-feedback-feasibility-20260818.md", "user-feedback-regression-contract.md", "project-language-system.md", "summary_budget", "market_analysis_profile", "SUMMARY_BUDGET_FIT", "MARKET_ANALYSIS_FIT", "market-analysis-contract.md", "beiming-business-plan", "DECISION_FIT"))
    errors += require(router, ("beiming-client-liaison", "client-liaison-contract.md", "PRE_CALL_RESEARCH_FIT", "DYNAMIC_CLIENT_QUESTION_FIT", "normal_pre_call", "urgent_call", "post_call", "follow_up_call"))
    for entry in (router, order, source_intake, client_liaison, outline, business, financing, feasibility, finance_review, delivery):
        errors += require(entry, ("formal-engineering-writing-contract.md",))
    errors += require(formal_engineering_contract, (
        "writing_register=formal_engineering", "document_type=implementation_plan", "微信话术",
        "FORMAL_ENGINEERING_FORMAT_20260923_V1", "FS_USER_FORMAT_20260923_V3",
        "NEEDS_INDEPENDENT_REVIEW", "REVISE", "独立审稿", "零命中不是语言合格证明",
        "validate_formal_engineering_copy.py", "validate_formal_engineering_format.py",
        "35000字不是统一下限", "历史实物复核",
    ))
    errors += require(formal_engineering_copy_validator, (
        "formal_engineering", "input_sha256", "scope_paragraphs", "signal_dispositions",
        "NEEDS_INDEPENDENT_REVIEW", "project_judgment", "mechanism", "implementation_actions",
        "claim_state", "numeric_boundaries", "normative_quote", '"release_eligible": False',
    ))
    errors += require(formal_engineering_format_validator, (
        "formal-engineering-format-20260923.json", "validate_docx", "docx_sha256",
        "FORMAT_STRUCTURE_PASS", "TEXT_COLOR", "FONT_MAPPING", "FONT_SIZE",
        "TABLE_TEXT_INDENT", "TOC_PAGEREF_MISSING", '"release_eligible": False',
    ))
    errors += require(master_artifact_validator, (
        "formal_engineering_applicability", "formal-engineering-review-json",
        "copy_validator.validate(docx", "format_validator.validate_docx(docx",
        'startswith("formal_engineering_")', '"implementation_plan"',
        "FS_USER_FORMAT_20260923_V3", "historical_artifact_review", "historical-review",
        '"release_eligible": passed and not historical_review',
    ))
    errors += require(master_artifact_validator_test, (
        "test_real_docx_with_zero_hits_still_needs_independent_review",
        "test_old_pass_reports_do_not_replace_actual_bad_prose",
        "test_colored_docx_cannot_use_old_format_pass_or_exception",
        "test_engineering_routing_and_nonengineering_isolation",
        "test_old_fs_profiles_only_allowed_for_explicit_historical_audit",
        "test_main_historical_success_is_never_new_file_release",
    ))
    for profile_path, expected_id in (
        (default_format_profile, "FS_USER_FORMAT_20260923_V3"),
        (formal_engineering_profile, "FORMAL_ENGINEERING_FORMAT_20260923_V1"),
    ):
        try:
            profile_data = json.loads(profile_path.read_text("utf-8"))
            typography_data = profile_data["typography"]
            table_data = profile_data["tables"]
            if profile_data.get("profile_id") != expected_id:
                errors.append(f"current formal engineering profile ID mismatch: {profile_path}")
            if [typography_data.get(key) for key in ("body_size_pt", "heading_1_size_pt", "heading_2_size_pt")] != [14, 16, 15]:
                errors.append(f"current formal engineering profile typography drift: {profile_path}")
            all_font = typography_data.get("explicit_all_visible_font_family", typography_data.get("canonical_font"))
            body_color = typography_data.get("body_color", typography_data.get("color"))
            if all_font != "仿宋" or body_color != "000000":
                errors.append(f"current formal engineering profile must use all-visible black FangSong: {profile_path}")
            if expected_id == "FS_USER_FORMAT_20260923_V3":
                sizes = [table_data.get(key) for key in ("regular_body_size_pt", "wide_body_size_pt", "financial_appendix_wide_size_pt", "financial_appendix_narrow_size_pt")]
                if sizes != [12, 12, 12, 12] or table_data.get("dense_body_allowed_sizes_pt") != [12]:
                    errors.append("current V3 table roles must all use 12pt")
            elif table_data.get("size_pt") != 12 or table_data.get("dense_table_font_size_exception_allowed") is not False:
                errors.append("current formal engineering tables must use 12pt without dense-table exceptions")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            errors.append(f"invalid current formal engineering profile {profile_path}: {exc}")
    errors += require(router, ("可研统一目录覆盖", "teacher_course_practical_13_chapter", "enterprise_reference_2023", "标准大纲"))
    errors += require(router, ("feasibility-site-selection-factor-contract.md", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT", "site_factor_profile", "《选址与建设条件要素覆盖表》", "fs_site_selection_factor_coverage", "十五个用户硬门"))
    errors += require(contracts, ("competition_judging", "partnership_showcase", "government_approval", "investor_fundraising", "delivery_track", "external_optimized", "investment_decision_signoff", "STANDARD_ANSWER_CALIBRATION_FIT", "BP_EXTERNAL_FRONTSTAGE_FIT", "BP_EXTERNAL_FINANCE_FRONTSTAGE_FIT", "BP_EXTERNAL_RISK_PLACEMENT_FIT", "BP_EXTERNAL_APPENDIX_BOUNDARY_FIT", "DOCUMENT_IDENTITY_FIT", "REFERENCE_FINANCE_SCENARIO_CONFLICT_FIT", "REFERENCE_VISUAL_ROLE_FIT", "REFERENCE_MAIN_BODY_COMPLETENESS_FIT", "EXTERNAL_FORMAT_FIT", "BEIMING_MASTER_REGRESSION_FIT", "CHAPTER_BOUNDARY_FIT", "FS_FRONT_MATTER_FIT", "FS_TEACHER_COURSE_FIT", "FS_REFERENCE_FORMAT_FIT", "CLIENT_OUTCOME_FIT", "client-outcome-forward-contract.md", "business-plan-project-identity-contract.md", "business-plan-frontstage-terminology-contract.md", "BP_PROJECT_PROPOSITION_FIT", "BP_CUSTOMER_BUYING_OBJECT_FIT", "BP_SOURCE_ROLE_FIT", "BP_BUYER_ECONOMICS_FIT", "BP_SCORE_EVIDENCE_FIT", "BP_OUTLINE_COMPRESSION_FIT", "BP_ARTIFACT_BINDING_FIT", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "chapter_role_map", "parent_heading", "frontstage_evidence_mode", "claim_compressed", "evidence_first", "CLAIM_COMPRESSION_FIT", "CLAIM_SUPPORT_INCOMPLETE", "persuasion_profile", "advantage_forward", "ADVANTAGE_FIT", "LANGUAGE_SYSTEM_FIT", "FS_ARGUMENTATION_VOICE_FIT", "FS_POSITIVE_ARGUMENTATION_FIT", "FS_MATURITY_FIT", "FS_OUTLINE_PROFILE_FIT", "FS_OUTLINE_STRUCTURE_FIT", "USER_FEEDBACK_REGRESSION_FIT", "teacher-feedback-feasibility-20260818.md", "project-language-system.md", "SUMMARY_BUDGET_FIT", "MARKET_ANALYSIS_FIT", "market-analysis-contract.md", "FS_PROJECT_SHAPE_ROUTING_FIT", "FS_APPROVED_CORPUS_FIT", "feasibility-user-hard-rules-contract.md", "feasibility-wps-native-contract.md", "T8", "T21", "T35", "T41", "T42", "T78", "T79", "T90", "T91", "T98", "T99", "T106", "T107", "T112", "T113", "T118", "T119", "T128", "T129", "T136", "T137", "T138", "T139", "T140", "T141", "T142", "T143", "T144", "T145", "T146", "T147", "T148", "T149", "T150", "T151", "T152", "T153", "T154", "T155", "T156", "T157", "T158", "T170", "T171", "T256", "T257", "T320", "T321", "T328", "T329", "T330", "T331", "T339", "T340", "T343", "T344", "T351", "T352", "T362", "T363", "T371", "T372", "T373", "T379", "T380", "T385", "T386", "T389", "T390", "T391"))
    errors += require(contracts, ("T392", "T393", "T394", "T395", "T396", "T397", "T398", "T399", "T400", "T401", "WF1—WF7", "WPB1—WPB7", "WL1—WL26"))
    errors += require(contracts, ("occurrence_index", "paragraph_id"))
    errors += require(contracts, ("client_liaison", "liaison_mode", "CLIENT_LIAISON_FIT", "client-liaison-contract.md"))
    errors += require(client_voice, ("CLIENT_OUTCOME_FIT", "client-outcome-forward-contract.md", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "business-plan-frontstage-terminology-contract.md", "SUMMARY_BUDGET_FIT", "MARKET_ANALYSIS_FIT", "FS_ARGUMENTATION_VOICE_FIT", "FS_POSITIVE_ARGUMENTATION_FIT", "FS_MATURITY_FIT", "FS_OUTLINE_PROFILE_FIT", "USER_FEEDBACK_REGRESSION_FIT", "teacher-feedback-feasibility-20260818.md", "执行摘要的决策压缩", "617", "十五道门"))
    errors += require(client_voice, ("首个普通段落", "交易概括必须后移", "任何语义锚点不得形成例外"))
    errors += require(advantage_overlay, ("强主张、低修饰", "优势前置，结果承接；后台可证，价值放大", "claim-compression-contract.md", "advantage_target", "advantage_scope", "ADVANTAGE_FIT"))
    errors += require(claim_compression, ("证据预置、前台结论压缩", "B1_ATTESTED", "D0_CONCLUSION", "claim_compressed", "decision_material", "formal_basis", "evidence_first", "CLAIM_SUPPORT_INCOMPLETE", "FACT_FABRICATION", "CLAIM_STATE_CONFLICT", "NUMERIC_ANCHOR_CONFLICT", "REGULATORY_DISCLOSURE_MISSING", "CLAIM_COMPRESSION_FIT", "NOT_ASSESSED"))
    errors += require(language_system, ("《语言系统卡》", "semantic_anchors", "subject_chain", "vertical_progression", "customer_buying_object", "source_role_map", "source_native_terminology_register", "chapter_role_map", "frontstage_heading_map", "parent_heading", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "A 负责体验", "LANGUAGE_SYSTEM_FIT", "FS_ARGUMENTATION_VOICE_FIT", "FS_POSITIVE_ARGUMENTATION_FIT", "FS_MATURITY_FIT", "USER_FEEDBACK_REGRESSION_FIT", "teacher-feedback-feasibility-20260818.md", "政府可研", "假力量"))
    errors += require(language_system, ("occurrence_index", "paragraph_id"))
    errors += require(feedback_contract, ("《历史问题回归清单》", "全文回归而非改动区回归", "BP-R11", "BP-R12", "BP-R13", "BP-R14", "BP-R15", "BP-R16", "BP-R17", "BP-R18", "BP-R19", "BP-R20", "STANDARD_ANSWER_CALIBRATION_FIT", "BP_EXTERNAL_FINANCE_VISIBILITY_FIT", "BP_EXTERNAL_RISK_PLACEMENT_FIT", "BP_EXTERNAL_APPENDIX_BOUNDARY_FIT", "REFERENCE_MAIN_BODY_COMPLETENESS_FIT", "FACTUAL_NEGATION_ALLOWLIST", "BP_ARTIFACT_BINDING_FIT", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "FS-R03", "FS-R05", "FS-R07", "FS-R08", "FS-R09", "FS-R10", "FS-R11", "FS-R14", "FS-R15", "FS-R16", "FS-R17", "FS-R18", "FS-R48", "FS-R49", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT", "OFF-R13", "OFF-R14", "OFF-R15", "OFF-R16", "连接线不得穿过节点", "FS_OUTLINE_STRUCTURE_FIT", "CHAPTER_BOUNDARY_FIT", "指定可研大纲", "指定参考可研", "横向表页大留白", "一级标题孤置", "USER_FEEDBACK_REGRESSION_FIT", "《历史问题关闭表》"))
    errors += require(feedback_contract, ("FS-R50", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT", "行政地理位置", "区域综合交通", "气候气象"))
    errors += require(master_contract, ("BEIMING_MASTER_REGRESSION_FIT", "CHAPTER_BOUNDARY_FIT", "FS_FRONT_MATTER_FIT", "FS_TEACHER_COURSE_FIT", "FS_REFERENCE_FORMAT_FIT", "FS_OUTLINE_STRUCTURE_FIT", "FS_BASIS_PRINCIPLES_FIT", "FS-R61", "chapter-boundary-contract.md", "government-front-matter-contract.md", "teacher-feasibility-course-contract.md", "business-plan-project-identity-contract.md", "business-plan-frontstage-terminology-contract.md", "BP_PROJECT_PROPOSITION_FIT", "BP_CUSTOMER_BUYING_OBJECT_FIT", "BP_SOURCE_ROLE_FIT", "BP_BUYER_ECONOMICS_FIT", "BP_SCORE_EVIDENCE_FIT", "BP_OUTLINE_COMPRESSION_FIT", "BP_ARTIFACT_BINDING_FIT", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "delivery_track", "external_optimized", "investment_decision_signoff", "STANDARD_ANSWER_CALIBRATION_FIT", "BP_EXTERNAL_FRONTSTAGE_FIT", "BP_EXTERNAL_FINANCE_FRONTSTAGE_FIT", "BP_EXTERNAL_RISK_PLACEMENT_FIT", "BP_EXTERNAL_APPENDIX_BOUNDARY_FIT", "DOCUMENT_IDENTITY_FIT", "REFERENCE_FINANCE_SCENARIO_CONFLICT_FIT", "REFERENCE_VISUAL_ROLE_FIT", "REFERENCE_MAIN_BODY_COMPLETENESS_FIT", "EXTERNAL_FORMAT_FIT", "BM-R01", "BM-R15", "BM-R16", "BM-R17", "BM-R18", "BM-R19", "BM-R20", "BM-R21", "BM-R22", "BP-R01", "BP-R10", "BP-R11", "BP-R12", "BP-R13", "BP-R14", "BP-R15", "BP-R16", "BP-R17", "BP-R18", "BP-R19", "BP-R20", "FIN-R01", "FIN-R05", "FS-R01—FS-R18", "FS-R10", "FS-R11", "FS-R12", "FS-R13", "FS-R14", "FS-R15", "FS-R16", "FS-R17", "FS-R18", "FS-R47", "CLIENT_CLEAN_LEXICAL_PASS", "validate_feasibility_positive_argumentation.py", "实质等价", "OFF-R01", "OFF-R08", "OFF-R09", "OFF-R10", "OFF-R11", "OFF-R12", "OFF-R13", "OFF-R14", "OFF-R15", "OFF-R16", "feedback_revision", "validate_master_regression_artifacts.py", "STALE_BY_NEW_USER_FEEDBACK", "《历史问题关闭表》", "独立语言", "独立事实与财务", "独立客户决策", "WPS 原生全页视觉", "RELEASE_PASS", "永久追加协议"))
    errors += require(master_contract, ("FS-R19", "FS-R32", "FS-R33", "FS-R40", "FS-R41", "FS-R42", "FS-R43", "FS-R44", "FS-R45", "FS-R46", "FS-R48", "FS-R49", "FS_USER_FORMAT_20260923_V3", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT", "OFF-R17", "OFF-R24", "FS_APPROVED_CORPUS_FIT", "lecture_financial_model_20260822_v1", "validate_feasibility_hard_rules.py", "validate_feasibility_word_layout.py", "validate_feasibility_corpus_leakage.py"))
    errors += require(master_contract, ("FS-R50", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT", "feasibility-site-selection-factor-contract.md", "十五个用户硬门"))
    errors += require(master_contract, tuple(f"CL-R{number:02d}" for number in range(1, 13)) + ("CLIENT_LIAISON_SCHEMA_FIT", "PRE_CALL_RESEARCH_FIT", "DYNAMIC_CLIENT_QUESTION_FIT", "POST_CALL_CLOSURE_FIT", "CLIENT_LIAISON_BOUNDARY_FIT", "CLIENT_LIAISON_PRIVACY_FIT", "CLIENT_LIAISON_OUTPUT_FIT", "CLIENT_LIAISON_CORPUS_FIT", "物理Packet路径", "验证报告文件SHA"))
    errors += require(client_liaison_contract, ("normal_pre_call", "urgent_call", "post_call", "follow_up_call", "ProjectProfile", "QuestionRecord", "TranscriptChunk", "FactState", "confirmed_current", "known_unconfirmed_high_impact", "capabilities", "realtime_audio_input", "option_origin", "mutually_exclusive", "value_role", "phone_projection", "trigger_source_event_id", "introduced_new_fact", "dependency", "evidence_obligation", "public_research", "client_fact", "designed_solution", "model_scenario", "professional_validation", "omit", "MUST_NOW", "FOLLOW_IF_TRIGGERED", "AFTER_CALL_EVIDENCE", "CLIENT_LIAISON_SCHEMA_FIT", "PRE_CALL_RESEARCH_FIT", "DYNAMIC_CLIENT_QUESTION_FIT", "POST_CALL_CLOSURE_FIT", "CLIENT_LIAISON_BOUNDARY_FIT", "CLIENT_LIAISON_PRIVACY_FIT", "CLIENT_LIAISON_OUTPUT_FIT", "8—12", "最多15", "不自动给客户发消息", "V1不负责采集音频"))
    errors += require(client_liaison_profiles, ("MUST_NOW", "FOLLOW_IF_TRIGGERED", "AFTER_CALL_EVIDENCE", "工业新建", "连锁门店", "技术、平台与融资", "国企—民企合作", "非经营性公共项目", "轻资产服务", "农业、养殖与食品", "医疗、医疗器械与强监管健康", "文旅、研学与闲置空间盘活", "非标准说服型分析与专题研究", "不得为了“显得全面”加入", "禁止用“共同主干＋Profile题族”的静态并集"))
    errors += require(reference_format_contract, ("FS_REFERENCE_FORMAT_FIT", "FS_CHAPTER_WEIGHT_FIT", "FS_NARRATIVE_TABLE_FIT", "FS_VISUAL_GRAMMAR_FIT", "FS_REFERENCE_QUANTITATIVE_FIT", "参考格式量化契约", "validate_master_regression_artifacts.py", "《参考格式提炼表》", "《参考格式适配关闭表》", "逐页检查", "只复制颜色"))
    errors += require(reference_format_contract, ("FS_UNIVERSAL_REFERENCE_TEMPLATE_FIT", "FS_UNIVERSAL_REFERENCE_TEMPLATE_20261003_V1", "统一成稿模板 Profile", "项目形态 overlay"))
    errors += require(business_plan_external_calibration, ("delivery_track", "external_optimized", "investment_decision_signoff", "STANDARD_ANSWER_CALIBRATION_FIT", "BP_EXTERNAL_FRONTSTAGE_FIT", "BP_EXTERNAL_APPENDIX_BOUNDARY_FIT", "BP_EXTERNAL_FINANCE_VISIBILITY_FIT", "BP_EXTERNAL_WPS_LAYOUT_FIT", "REFERENCE_FINANCE_SCENARIO_CONFLICT_FIT", "REFERENCE_VISUAL_ROLE_FIT", "REFERENCE_MAIN_BODY_COMPLETENESS_FIT", "FACTUAL_NEGATION_ALLOWLIST", "12 个主章", "完整财务底表", "不迁移"))
    errors += require(universal_template_profile, ("FS_UNIVERSAL_REFERENCE_TEMPLATE_20261003_V1", "所有可行性研究报告", "template_profile_id", "teacher_course_practical_13_chapter", "landscape_section_grammar", "table_palette", "WPS", "overlay"))
    errors += require(universal_template_profile_json, ("FS_UNIVERSAL_REFERENCE_TEMPLATE_20261003_V1", "mandatory_universal_reference", "all_feasibility_studies", "industrial_manufacturing_and_park", "reference_unavailable_state"))
    errors += require(site_factor_contract, ("FS_SITE_SELECTION_FACTOR_COVERAGE_V1", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT", "dedicated_physical_site", "existing_facility_limited_intervention", "no_dedicated_site", "project_location_and_regional_position", "regional_comprehensive_transport", "site_access_and_internal_logistics", "climate_and_meteorology", "landform_and_topography", "hydrology_flood_and_drainage", "geology_seismic_and_ground_conditions", "public_utilities_and_support", "construction_living_public_services", "land_resource_environment_elements", "candidate_docx_sha256", "body_anchor_text", "project_response_anchor_text", "SSF-NEG-1", "SSF-POS-1"))
    errors += require(default_format_contract, ("FS_USER_FORMAT_20260923_V3", "pageBreakBefore=true", "TOC \\\\o \"1-2\"", "正文决策/分析表", "财务附件横向宽表", "表格角色清单", "candidate_docx_path/SHA", "feasibility_word_layout_report_path/SHA", "禁止用空段", "不固定为101页", "validate_feasibility_word_layout.py"))
    errors += require(default_format_profile, ("FS_USER_FORMAT_20260923_V3", "mandatory_default", "table_role_manifest_required", "regular_body_size_pt", "financial_appendix_wide_size_pt", "blank_paragraphs_used_to_push_chapter", "physical_docx_report_binding_required", "physical_page_manifest_and_page_hashes_required", "page_count_is_target"))
    errors += require(teacher_fs_feedback, ("8963a6a888be67a945c7a819726f4097852805adcbab26ed503d1677e377a4a1", "最终经营结果取决于", "并不在同一时点发生", "再决定是否纳入", "FS_MATURITY_FIT"))
    errors += require(outcome_contract, ("客户结果优先", "CLIENT_OUTCOME_FIT", "推荐/目标情景", "合理假设", "目标反向寻解", "历史收入", "静默改变", "保证回报"))
    errors += require(project_identity_contract, ("《客户购买对象卡》", "《资料角色图》", "submission_project_name", "external_product_identity", "frontstage_product_identities", "frontstage_purchase_claims", "source_id", "source_sha256", "规范化绝对路径", "identity_sensitive", "complex_b2b", "light_b2b", "b2c", "internal_capability", "reference_case", "business-plan-frontstage-terminology-contract.md", "chapter_role_map", "frontstage_heading_map", "parent_heading", "body_anchor", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "BP_PROJECT_PROPOSITION_FIT", "BP_CUSTOMER_BUYING_OBJECT_FIT", "BP_SOURCE_ROLE_FIT", "BP_BUYER_ECONOMICS_FIT", "BP_SCORE_EVIDENCE_FIT", "BP_OUTLINE_COMPRESSION_FIT", "BP_ARTIFACT_BINDING_FIT", "去掉内部平台名称", "去掉最完整案例", "买方经济性", "一级章"))
    errors += require(frontstage_terminology_contract, ("后台字段与前台标题严格隔离", "source_role_map", "项目定位", "应用对象与应用场景", "产品功能与服务内容", "采购主体与合同范围", "交付组织与验收流程", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "heading_function", "section_role", "parent_heading", "body_anchor", "chapter_role_map", "candidate_sha256", "docx_sha256", "--document-type business_plan", "--business-plan-heading-map-json", "独立术语盲审", "不可豁免硬失败", "Setext", "outlineLvl"))
    errors += require(frontstage_terminology_contract, ("occurrence_index", "paragraph_id", "review_artifact_path", "review_artifact_sha256", "frontstage_visible_label_terminology", "目录条目", "图题", "表题", "numPr"))
    errors += require(frontstage_terminology_contract, ("HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE", "订购", "选购", "买单", "购入", "采买", "认购", "销售", "售价", "成交", "服务费", "许可费", "签约", "价格", "付钱", "交费", "支付", "opening_excerpt", "detected_role", "expected_role", "reviewed_heading_instances"))
    errors += require(frontstage_terminology_contract, ("other_professional", "professional_title_reason", "规范化前缀", "独立计算"))
    errors += require(frontstage_terminology_contract, ("opening_semantic_anchors", "不能授权交易语言", "同一`value`跨类别重复只计一次"))
    errors += require(frontstage_terminology_contract, ("project_name/industry_object/service_object/application_scene/business_process/product_function",))
    errors += require(frontstage, ("未知项六路分流", "目标答卷蓝图", "FUNCTIONAL_COMPLETENESS", "企业内部投资可研", "《客户购买对象卡》", "《资料角色图》", "《原始专业术语登记表》", "chapter_role_map", "frontstage_heading_map", "parent_heading", "BP_PROJECT_PROPOSITION_FIT", "BP_BUYER_ECONOMICS_FIT", "BP_ARTIFACT_BINDING_FIT", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "《市场研究覆盖矩阵》", "《核心市场数据—图表—项目参数映射表》", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT", "《客户结果推荐情景》", "CLIENT_OUTCOME_FIT", "《历史问题回归清单》", "FS_POSITIVE_ARGUMENTATION_FIT", "FS_MATURITY_FIT", "USER_FEEDBACK_REGRESSION_FIT"))
    errors += require(frontstage, ("occurrence_index", "paragraph_id", "opening_semantic_anchors", "other_professional", "professional_title_reason"))
    errors += require(frontstage, ("FS_SITE_SELECTION_FACTOR_COVERAGE_FIT", "十五门", "《选址与建设条件要素覆盖表》"))
    errors += require(market_contract, ("先研究，后冻结目录", "《市场研究覆盖矩阵》", "《核心市场数据—图表—项目参数映射表》", "core_quantitative_claim", "chart_id", "competition_market", "investor_market", "government_demand", "enterprise_market", "未来问卷", "主要公开资料", "MARKET_ANALYSIS_FIT"))
    errors += require(holdout, ("候选 SHA", "同案只能称“回归测试”", "测试者即使只读“原始输入”", "竞赛商业计划书", "政府投资可研", "企业内部投资可研"))
    errors += require(profiles, ("internal_investment_decision", "teacher_course_practical_13_chapter", "FS_OUTLINE_PROFILE_FIT", "FS_OUTLINE_STRUCTURE_FIT", "项目概况", "表1-1项目建设内容及指标一览表", "投资估算概览表", "9. 节能分析", "10. 项目实施计划与进度安排", "910710b9e409c950439358887af47e66fb897be353251b724ac1f847942bcbde"))
    errors += require(profiles, ("FS_SITE_SELECTION_FACTOR_COVERAGE_FIT", "行政地理位置", "区域综合交通", "气候气象", "T-FS-09"))
    errors += require(user_hard_rules, ("FS_FINANCIAL_TEMPLATE_FIT", "FS_DEMAND_BUILD_SOLUTION_FIT", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT", "FS_NARRATIVE_TABLE_FIT", "FS_FINANCIAL_REPORT_PROJECTION_FIT", "FS_OFFICIAL_BASE_COVERAGE_FIT", "FS_CONDITIONAL_APPLICABILITY_FIT", "FS_IMPLEMENTATION_PLAN_SEPARATION_FIT", "FS_ENTITY_CONSTRUCTION_CHAPTER_FIT", "FS_ENERGY_ANALYSIS_FIT", "FS_OFFICIAL_MODULE_PLACEMENT_FIT", "FS_VISUAL_EVIDENCE_LAYOUT_FIT", "FS_WORD_LAYOUT_TYPOGRAPHY_FIT", "FS_USER_FORMAT_20260923_V3", "pageBreakBefore=true", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT", "frozen_body_min_chars", "body_measurement_path", "body_measurement_sha256", "market_visual_manifest_path", "market_visual_manifest_sha256", "core_market_data_chart_mapping_required", "lecture_financial_model_20260822_v1", "existing_facility_low_load_renovation", "public_non_revenue", "project_emergency_service_function", "runtime_content_fingerprint_sha256", "utility_capacity_change_material"))
    errors += require(user_hard_rules, ("FS_USER_HARD_RULES_20260827_V7", "十五门", "FS_BASIS_PRINCIPLES_FIT", "科学性原则", "合理性原则", "合规性原则", "可持续性原则", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT", "site_factor_profile", "site_factor_manifest_path", "site_factor_manifest_sha256", "feasibility-site-selection-factor-contract.md"))
    errors += require(approved_corpus, ("FS_APPROVED_CORPUS_FIT", "PROFILE-3+", "CANDIDATE-1", "EXCLUDE", "长段照抄检测", "输入隔离盲测"))
    errors += require(approved_profiles, ("industrial_manufacturing_and_park", "agricultural_physical_project_shared_base", "digital_information_ai", "renovation_exhibition_overlay", "existing_facility_low_load_renovation", "government_public_non_revenue", "urban_strategy_plan", "implementation_plan"))
    errors += require(wps_contract, ("FS_USER_FORMAT_20260923_V3", "pageBreakBefore=true", "regular_body_table_font_size_pt", "table_role_manifest_path", "wps_evidence_path", "page_manifest_path", "每张页图", "cover_font_exempt: false", "all_visible_text_font_family", "仿宋", "10.5", "WPS_IMAGE_PDF_EVIDENCE_SPLIT", "横向节的最小完整单元", "纯图PDF"))
    errors += require(feasibility_hard_rules_validator, ("range(171, 344)", "case(171", "case(328", "case(329", "case(330", "case(331", "case(339", "case(340", "case(343", "case(\"WF1\"", "case(\"WF7\"", "FS_FORMAT_PROFILE_PATH", "physical_word_layout_report_gate", "WPB1", "WPB7", "RERUN_ERROR", "RERUN_STATUS", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_FAIL_MISSING", "FS_WORD_LAYOUT_PHYSICAL_REPORT_BINDING_PASS", "content_depth_market_visual_gate", "fs_content_depth_market_visual", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_CORE_DATA_CHART_MAPPING", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_VISUAL_BINDING", "body_end_is_first_appendix_heading", "FEASIBILITY_GATE_IDENTITY_MISMATCH", "CMV1-CMV18", "positive_argumentation_gate", "PA1", "PA9", "missing:fs_positive_argumentation", "public_non_revenue", "project_emergency_service_function", "FS_PUBLIC_UTILITY_APPLICABILITY_FIT_FAIL_UNKNOWN", "FS_NUMERICAL_SANITY_FIT", "FS_APPROVED_CORPUS_FIT"))
    errors += require(feasibility_hard_rules_validator, ("FS_USER_HARD_RULES_20260827_V7", "SITE_FACTOR_REQUIRED_BY_PROFILE", "SITE_FACTOR_SEMANTIC_SIGNALS", "site_selection_factor_gate", "fs_site_selection_factor_coverage", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_MISSING_FACTORS", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_BODY_ANCHOR", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_DOCX_BINDING", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_RELEASE_DOCX_BINDING", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_SEMANTIC_ANCHOR", "SSF1-SSF10", "GOVERNMENT_OFFICIAL_REQUIRED_FUNCTIONS"))
    errors += require(feasibility_content_depth_test, ("test_project_specific_24000_threshold_allows_25000_body", "test_single_overview_chart_cannot_leave_core_claim_unmapped", "test_body_measurement_must_bind_current_docx_and_artifact_sha", "test_body_end_must_be_first_appendix_heading_not_a_later_heading", "test_chart_assets_must_bind_real_files_and_hashes", "test_industry_scale_cannot_be_used_directly_as_project_revenue"))
    errors += require(feasibility_site_factor_test, ("test_complete_dedicated_site_passes", "test_headings_do_not_replace_atomic_factor_coverage", "test_missing_geographical_location_fails", "test_missing_climate_fails", "test_missing_regional_transport_fails", "test_manifest_anchor_must_exist_in_current_docx", "test_manifest_must_bind_current_docx_sha"))
    errors += require(feasibility_docx_measure, ("measure_effective_body", "APPENDIX_HEADING_PATTERN", "body_start_regex", "body_end_regex", "first_appendix_heading_text", "body_end_is_first_appendix_heading", "body_effective_cjk_characters", "docx_sha256", "measurement_tool_sha256"))
    errors += require(feasibility_positive_validator, ("CLIENT_CLEAN_LEXICAL_PASS", "DIRECT_NON_EQUIVALENCE", "AUTHOR_DEFENSIVE_NEGATION", "visual_manifest_binding", "reviewer_independence_attested", "FS_POSITIVE_ARGUMENTATION_FIT_PASS", "professional exception", "PA1B"))
    errors += require(feasibility_overview_validator, ("EXPECTED_ITEMS", "overview_item_records", "enterprise_outline_basis_leakage", "FS_OUTLINE_STRUCTURE_FIT_FAIL", "paragraph_count", "sentence_count", "cjk_count"))
    feasibility_basis_validator = ROOT / "beiming-delivery-qa" / "scripts" / "validate_feasibility_basis_principles.py"
    errors += require(feasibility_basis_validator, ("EXPECTED_PRINCIPLES", "basis_heading_missing", "principles_heading_missing", "FS_BASIS_PRINCIPLES_FIT_FAIL", "template_example_leakage", "basis_records", "principle_records"))
    errors += require(feasibility_word_guard, ("WORD_GENERATION_BLOCKED_BY_POSITIVE_ARGUMENTATION", "BEIMING_POSITIVE_ARGUMENTATION_GATE", "visual_manifest_sha256", "builder_executed"))
    errors += require(feasibility_positive_reference, ("CLIENT_CLEAN_LEXICAL_PASS", "visual_manifest.json", "guard_feasibility_word_generation.py", "不直接等同于本项目租赁需求", "不能写成区域市场均价或已实现出租率"))
    errors += require(feasibility_word_layout_validator, ("FORMAT_PROFILE_PATH", "table_role_manifest", "table_role_manifest_docx_sha_mismatch", "heading_1_missing_page_break_before", "automatic_chapter_number", "blank_paragraph_page_push", "toc_outline_range", "table_font_size", "table_border_style", "table_alternate_row_fill", "cover_project_title_missing", "header_part_roles_missing", "section_margins", "image_aspect_ratio_mismatch", "read_pdf_release_evidence", "required_pdf_creator_contains", "extract_docx_release_anchors", "extract_docx_visible_blocks", "ordered_block_match", "WPS_PDF_DOCX_FULL_CONTENT_MISMATCH", "render_pdf_pages", "WPS_RERENDER_PIXEL_BINDING_MISMATCH", "handmade PDF plus 1x1 image", "page images rendered from another PDF", "same cover and Heading 1 without body or table content fails", "same project and headings with old body content fails", "WPS_EVIDENCE_REQUIRED", "WPS_PAGE_MANIFEST_SHA_MISMATCH", "firstLineChars", "table_alignment_or_indent", "WPS_IMAGE_PDF_EVIDENCE_SPLIT_FAIL"))
    errors += require(feasibility_word_layout_validator, ("validate_wps_export_receipt", "FS_WPS_EXPORT_RECEIPT_20260826_V1", "WPS_EXPORT_RECEIPT_SOURCE_BINDING_FAIL", "same visible text but different DOCX SHA cannot reuse prior export receipt"))
    errors += require(feasibility_wps_exporter, ("FS_WPS_EXPORT_RECEIPT_20260826_V1", "wps_gui_controlled_fresh_working_copy", "source_docx_sha256", "working_copy_sha256", "wps_raw_output_sha256", "output_pdf_sha256", "script_sha256", "executable_sha256", "accessibility_preflight", "locate_fresh_unique_pdf", "--preflight", "--receipt"))
    errors += require(feasibility_corpus_leakage_validator, ("FS_APPROVED_CORPUS_FIT_FAIL_LONG_COPY", "chunk20_stride5_hashes"))
    errors += require(feasibility_financial_validator, ("TEMPLATE_FORMULA_LINEAGE_LOSS", "formula_count", "native", "runtime_content_fingerprint_sha256", "RUNTIME_CONTENT_FINGERPRINT_MISMATCH"))
    errors += forbid(profiles, ("enterprise_internal_decision",))
    errors += require(order, ("business-plan-project-identity-contract.md", "business-plan-frontstage-terminology-contract.md", "customer_buying_object", "source_role_map", "source_native_terminology_register", "后台字段预定最终目录"))
    errors += require(source_intake, ("business-plan-project-identity-contract.md", "business-plan-frontstage-terminology-contract.md", "《客户购买对象卡》", "《资料角色图》", "《原始专业术语登记表》", "source_native_terminology_register", "frontstage_heading_map", "submission_project_name", "external_product_identity", "完整四项反事实测试", "source_id", "source_sha256", "internal_capability", "reference_case", "claim-compression-contract.md", "frontstage_evidence_mode", "《后台主张台账》", "project-language-system.md", "《语言系统卡》", "semantic_anchors", "subject_chain", "market-analysis-contract.md", "《市场研究覆盖矩阵》", "market_analysis_profile", "feasibility-template-pack-catalog-20260819.md"))
    errors += require(order, ("beiming-client-liaison", "client-liaison-contract.md", "客户要电话", "PRE_CALL_RESEARCH_FIT"))
    errors += require(source_intake, ("beiming-client-liaison", "client-liaison-contract.md", "DYNAMIC_CLIENT_QUESTION_FIT", "QuestionRecord"))
    errors += require(client_liaison, ("master-regression-contract.md", "client-liaison-contract.md", "client-liaison-question-profiles.md", "normal_pre_call", "urgent_call", "post_call", "follow_up_call", "PRE_CALL_RESEARCH_FIT", "DYNAMIC_CLIENT_QUESTION_FIT", "CLIENT_LIAISON_CORPUS_FIT", "TranscriptChunk", "不自动发消息", "不监听电话"))
    errors += require(client_liaison_validator, ("CLIENT_LIAISON_SCHEMA_FIT", "PRE_CALL_RESEARCH_FIT", "DYNAMIC_CLIENT_QUESTION_FIT", "POST_CALL_CLOSURE_FIT", "CLIENT_LIAISON_BOUNDARY_FIT", "CLIENT_LIAISON_PRIVACY_FIT", "CLIENT_LIAISON_OUTPUT_FIT", "PROFESSIONAL_VALIDATION_FIT", "TRANSCRIPT_CHUNK_FIT", "input_sha256", "--input"))
    errors += require(client_liaison_validator_test, ("test_rejects_fifty_question_dump", "test_rejects_question_already_answered_by_client", "test_rejects_asking_client_for_public_research", "test_rejects_unverified_expertise_claim", "test_rejects_realtime_listening_claim", "test_rejects_incomplete_post_call_closure"))
    errors += require(client_liaison_release_validator, ("CORPUS_SOURCE_FIT", "AGREEMENT_FIT", "FIVE_FOLD_FIT", "BLIND_FIT", "LEAKAGE_FIT", "SKILL_BINDING_FIT", "RULE_BINDING_FIT", "--manifest"))
    errors += require(client_liaison_release_test, ("test_complete_bound_release_evidence_passes", "test_fold_below_recall_threshold_fails", "test_artifact_hash_drift_fails", "test_blind_case_count_below_six_fails", "test_embedded_rule_binding_drift_fails"))
    errors += require(outline, ("business-plan-project-identity-contract.md", "business-plan-frontstage-terminology-contract.md", "《客户购买对象卡》", "《资料角色图》", "《原始专业术语登记表》", "source_native_terminology_register", "chapter_role_map", "frontstage_heading_map", "BP_PROJECT_PROPOSITION_FIT", "BP_OUTLINE_COMPRESSION_FIT", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "heading_function", "section_role", "parent_heading", "body_anchor", "claim-compression-contract.md", "frontstage_evidence_mode", "《后台主张台账》", "project-language-system.md", "《语言系统卡》", "vertical_progression", "CLAIM_COMPRESSION_FIT", "LANGUAGE_SYSTEM_FIT", "FS_ARGUMENTATION_VOICE_FIT", "FS_OUTLINE_PROFILE_FIT", "FS_OUTLINE_STRUCTURE_FIT", "teacher_course_practical_13_chapter", "feasibility-template-pack-catalog-20260819.md", "market-analysis-contract.md", "summary_budget", "market_analysis_profile", "SUMMARY_BUDGET_FIT", "MARKET_ANALYSIS_FIT"))
    errors += require(outline, ("occurrence_index", "paragraph_id"))
    errors += require(outline, ("feasibility-standard-outline-universal-contract.md", "standard_outline_policy=universal_13_chapter", "企业参考大纲只能查漏"))
    errors += require(outline, ("other_professional", "professional_title_reason"))
    errors += require(outline, ("opening_semantic_anchors", "不构成首段采购语言例外"))
    errors += require(business, ("business_plan", "competition_judging", "partnership_showcase", "business-plan-project-identity-contract.md", "business-plan-frontstage-terminology-contract.md", "《客户购买对象卡》", "《资料角色图》", "《原始专业术语登记表》", "source_native_terminology_register", "chapter_role_map", "frontstage_heading_map", "parent_heading", "submission_project_name", "external_product_identity", "frontstage_product_identities", "frontstage_purchase_claims", "buyer_economics_profile", "source_id", "source_sha256", "BP_PROJECT_PROPOSITION_FIT", "BP_CUSTOMER_BUYING_OBJECT_FIT", "BP_SOURCE_ROLE_FIT", "BP_BUYER_ECONOMICS_FIT", "BP_SCORE_EVIDENCE_FIT", "BP_OUTLINE_COMPRESSION_FIT", "BP_ARTIFACT_BINDING_FIT", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "client-outcome-forward-contract.md", "CLIENT_OUTCOME_FIT", "《客户结果推荐情景》", "frontstage_evidence_mode", "claim_compressed", "claim-compression-contract.md", "CLAIM_COMPRESSION_FIT", "persuasion_profile", "ADVANTAGE_FIT", "LANGUAGE_SYSTEM_FIT", "project-language-system.md", "market-analysis-contract.md", "summary_budget", "market_analysis_profile", "SUMMARY_BUDGET_FIT", "MARKET_ANALYSIS_FIT", "竞争优势证据表", "章节论证卡"))
    errors += require(business, ("occurrence_index", "paragraph_id"))
    errors += require(business, ("other_professional", "professional_title_reason"))
    errors += require(business, ("HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE", "订购", "选购", "买单", "购入", "采买", "认购", "销售", "售价", "成交", "服务费", "许可费", "签约", "价格", "付钱", "交费", "支付"))
    errors += require(business, ("opening_semantic_anchors", "不能为首段交易语言提供例外"))
    errors += require(business, ("source=ai_mediated_interpretation",))
    errors += forbid(business, ("教师介导反馈",))
    errors += require(financing, ("financing_plan", "investor_fundraising", "client-outcome-forward-contract.md", "CLIENT_OUTCOME_FIT", "《客户结果推荐情景》", "decision_material", "claim-compression-contract.md", "CLAIM_COMPRESSION_FIT", "advantage_forward", "ADVANTAGE_FIT", "LANGUAGE_SYSTEM_FIT", "project-language-system.md", "market-analysis-contract.md", "investor_market", "SUMMARY_BUDGET_FIT", "MARKET_ANALYSIS_FIT", "融资额", "退出"))
    errors += forbid(financing, ("酸枣案例", "前 15%", "竞赛评分映射"))
    errors += require(finance_review, ("client-outcome-forward-contract.md", "客户结果推荐情景", "目标寻解", "推荐情景", "历史实际"))
    errors += require(feasibility, ("feasibility_study", "client-outcome-forward-contract.md", "CLIENT_OUTCOME_FIT", "《客户结果推荐情景》", "teacher-feedback-feasibility-20260818.md", "feasibility-reference-format-contract.md", "feasibility-default-format-contract.md", "feasibility-basis-principles-contract.md", "FS_USER_FORMAT_20260923_V3", "pageBreakBefore=true", "FS_REFERENCE_FORMAT_FIT", "FS_ARGUMENTATION_VOICE_FIT", "FS_POSITIVE_ARGUMENTATION_FIT", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT", "frozen_body_min_chars", "《核心市场数据—图表—项目参数映射表》", "FS_MATURITY_FIT", "FS_OUTLINE_PROFILE_FIT", "FS_OUTLINE_STRUCTURE_FIT", "FS_BASIS_PRINCIPLES_FIT", "basis_principles_structure", "teacher_course_practical_13_chapter", "feasibility-template-pack-catalog-20260819.md", "USER_FEEDBACK_REGRESSION_FIT", "LANDSCAPE_CONTINUITY_FIT", "《历史问题关闭表》", "最终结果取决于", "再决定是否纳入"))
    errors += require(feasibility, ("FS_UNIVERSAL_REFERENCE_TEMPLATE_FIT", "FS_UNIVERSAL_REFERENCE_TEMPLATE_20261003_V1", "template_profile_id", "feasibility-universal-reference-template-profile-20261003.md", "overlay_ids", "统一模板适配表"))
    errors += require(feasibility, ("feasibility-site-selection-factor-contract.md", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT", "《选址与建设条件要素覆盖表》", "行政地理位置", "区域综合交通", "气候气象"))
    errors += require(feasibility, ("feasibility-standard-outline-universal-contract.md", "FS_STANDARD_OUTLINE_UNIVERSAL", "standard_outline_policy=universal_13_chapter"))
    errors += require(project_proposal, ("project_proposal", "PROJECT_PROPOSAL_REFERENCE_TEMPLATE_20261003_V1", "8 章", "不改路由到可研", "project-proposal-template-profile-20261003.md"))
    errors += require(project_proposal_profile, ("PROJECT_PROPOSAL_REFERENCE_TEMPLATE_20261003_V1", "总论", "项目背景与必要性", "建设内容与规模", "项目实施方案与技术路线", "与可研的隔离"))
    errors += require(project_proposal_profile_json, ("PROJECT_PROPOSAL_REFERENCE_TEMPLATE_20261003_V1", "all_project_proposals", "is_feasibility_study", "migration_prohibitions"))
    errors += forbid(feasibility, ("酸枣案例", "为什么项目更强", "前 15%", "战略愿景", "三年结果目标", "竞赛评分映射"))
    errors += require(delivery, ("business-plan-project-identity-contract.md", "business-plan-frontstage-terminology-contract.md", "frontstage_product_identities", "frontstage_purchase_claims", "chapter_role_map", "frontstage_heading_map", "parent_heading", "terminology_review", "backstage_materials_withheld", "--document-type", "--business-plan-heading-map-json", "《前台标题术语与内容一致性表》", "《客户购买对象卡—正文一致性表》", "《资料主角色唯一性表", "《四项反事实关闭表》", "《买方经济性关闭表》", "《官方评分逐项前台证据表》", "《一级章主责与重复决策问题表》", "BP_FRONTSTAGE_TERMINOLOGY_FIT", "HEADING_CONTENT_ALIGNMENT_FIT", "BP_PROJECT_PROPOSITION_FIT", "BP_CUSTOMER_BUYING_OBJECT_FIT", "BP_SOURCE_ROLE_FIT", "BP_BUYER_ECONOMICS_FIT", "BP_SCORE_EVIDENCE_FIT", "BP_OUTLINE_COMPRESSION_FIT", "BP_ARTIFACT_BINDING_FIT", "client-outcome-forward-contract.md", "CLIENT_OUTCOME_FIT", "《客户结果推荐情景》", "teacher-feedback-feasibility-20260818.md", "feasibility-positive-argumentation-review.md", "validate_feasibility_positive_argumentation.py", "guard_feasibility_word_generation.py", "CLIENT_CLEAN_LEXICAL_PASS", "FS_REFERENCE_FORMAT_FIT", "FS_USER_FORMAT_20260923_V3", "FS_ARGUMENTATION_VOICE_FIT", "FS_POSITIVE_ARGUMENTATION_FIT", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT", "《核心市场数据—图表—项目参数映射表》", "FS_MATURITY_FIT", "FS_OUTLINE_PROFILE_FIT", "FS_OUTLINE_STRUCTURE_FIT", "teacher_course_practical_13_chapter", "feasibility-template-pack-catalog-20260819.md", "USER_FEEDBACK_REGRESSION_FIT", "LANDSCAPE_CONTINUITY_FIT", "OFF-R13", "OFF-R14", "OFF-R15", "OFF-R16", "feedback_revision", "validate_master_regression_artifacts.py", "箭头方向", "《否定/说明式表达处理表》", "《历史问题关闭表》"))
    errors += require(delivery, ("feasibility-site-selection-factor-contract.md", "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT", "《选址与建设条件要素覆盖表》", "FS-R50"))
    errors += require(delivery, ("FS_STANDARD_OUTLINE_UNIVERSAL_FIT", "teacher_course_practical_13_chapter", "所有 `document_type=feasibility_study`"))
    errors += require(delivery, ("occurrence_index", "paragraph_id", "review_artifact_path", "review_artifact_sha256", "numPr", "目录条目", "图题", "表题"))
    errors += require(delivery, ("HEADING_CONTENT_ALIGNMENT_FIT_FAIL_PROCUREMENT_PERSPECTIVE", "opening_excerpt", "detected_role", "expected_role"))
    errors += require(delivery, ("opening_semantic_anchors", "不能构成例外"))
    for skill_name in (
        "beiming-order-triage",
        "beiming-source-intake",
        "beiming-outline-planning",
        "beiming-business-plan",
        "beiming-financing-plan",
        "beiming-feasibility-study",
        "beiming-finance-review",
        "beiming-delivery-qa",
    ):
        errors += require(
            ROOT / skill_name / "SKILL.md",
            (
                "master-regression-contract.md",
                "chapter-boundary-contract.md",
                "government-front-matter-contract.md",
                "CHAPTER_BOUNDARY_FIT",
                "BEIMING_MASTER_REGRESSION_FIT",
                "《历史问题回归清单》",
                "《历史问题关闭表》",
                "RELEASE_PASS",
            ),
        )
    for skill_name in ("beiming-outline-planning", "beiming-feasibility-study", "beiming-delivery-qa"):
        errors += require(
            ROOT / skill_name / "SKILL.md",
            ("teacher-feasibility-course-contract.md", "FS_TEACHER_COURSE_FIT", "FS_FRONT_MATTER_FIT", "feasibility-reference-format-contract.md", "FS_REFERENCE_FORMAT_FIT"),
        )
    errors += require(word_layout, ("LANDSCAPE_CONTINUITY_FIT", "横向表格以所属小节为连续排版单元", "表后高于表前", "一级标题后第一个二级小节", "页对检查", "表后单位说明", "OFF-R13", "OFF-R14", "OFF-R15", "OFF-R16", "feedback_revision", "validate_master_regression_artifacts.py", "连接线不得穿过节点", "箭头方向"))
    errors += require(master_artifact_validator, ("frontstage_heading_terminology", "backstage_or_nonprofessional_heading_term", "heading_content_alignment", "heading_map_missing", "sensitive_heading_unmapped", "nonprofessional_composite_heading", "parent_heading_mismatch", "physical_section_role_mismatch", "candidate_sha256_mismatch", "section_role_mismatch", "body_anchor_missing", "document_type_binding", "release_document_type_mismatch", "visible_document_type_mismatch", "terminology_review_binding", "terminology_review_missing", "directory_and_section_openings_only", "backstage_materials_withheld", "business-plan-heading-map-json", "--document-type", "non_exemptible_kinds", "outlineLvl", "semantic_duplicate", "chapter_ownership", "author_navigation", "number_unit_split", "protected_term_split", "low_density", "reference_quantitative", "current_feedback_revision", "STALE_BY_NEW_USER_FEEDBACK", "wps_full_pages_rechecked_from_zero"))
    errors += require(master_artifact_validator, ("frontstage_visible_label_terminology", "backstage_or_nonprofessional_visible_label_term", "heading_instance_unmapped", "paragraph_id_missing", "heading_instance_missing", "automatic_number_heading_level", "numPr", "visible_document_type_unresolved", "visible_document_type_ambiguous", "review_artifact_path", "review_artifact_sha256", "terminology_review_artifact_sha_mismatch"))
    errors += require(master_artifact_validator, ("procurement_perspective_in_project_overview", "PROJECT_OVERVIEW_OPENING_PATTERNS", "PROCUREMENT_PERSPECTIVE_PATTERN", "reviewed_heading_instances", "terminology_review_artifact_invalid"))
    errors += require(master_artifact_validator, ("opening_role_profile", "detected_opening_role", "section_openings_by_paragraph_id", "terminology_review_opening_mismatch", "other_professional_heading_unjustified"))
    errors += require(master_artifact_validator, ("GENERIC_OPENING_ANCHORS", "valid_opening_semantic_anchors", "OPENING_ANCHOR_CATEGORIES", "GENERIC_MODIFIED_ANCHOR"))
    errors += require(master_artifact_validator, ("iter_paragraph_nodes", "sdt", "header", "footer", "before_first_heading"))
    errors += require(validator, ("frontstage_heading_terminology", "BACKSTAGE_HEADING_ARTIFACT_TERM", "BP_NONPROFESSIONAL_HEADING_TERM", "frontstage_heading_map", "source_native_terminology_register", "setext", "plain_numbered", "non_business_heading_scope_fixture", "--document-type", "项目定位与购买对象", "核心方案与交付结构"))
    errors += require(validator, ("BACKSTAGE_VISIBLE_LABEL_ARTIFACT_TERM", "BP_NONPROFESSIONAL_VISIBLE_LABEL_TERM", "toc_label", "table_caption", "payer", "buyer_job", "external_product_identity"))
    errors += require(master_artifact_validator, ("wps_page_manifest_not_contiguous", "WPS_IMAGE_PDF_EVIDENCE_SPLIT_FAIL", "feasibility_word_layout_not_release_eligible", "feasibility_word_layout_profile_mismatch", "feasibility_word_layout_wps_physical_evidence_missing", "feasibility_wps_controlled_export_receipt_missing", "feasibility-hard-rules-json", "feasibility-word-layout-json", "feasibility-corpus-leakage-json", "feasibility-financial-template-json"))
    errors += require(master_artifact_validator_test, ("FrontstageHeadingTerminologyTest", "HeadingContentAlignmentTest", "NonExemptibleHeadingGateTest", "ArtifactDocumentTypeTest", "TerminologyReviewBindingTest", "项目定位与购买对象", "核心方案与交付结构", "candidate_sha256_mismatch", "section_role_mismatch", "parent_heading_mismatch", "sensitive_heading_unmapped", "nonprofessional_composite_heading", "body_anchor_missing"))
    errors += require(master_artifact_validator_test, ("heading_instance_unmapped", "frontstage_visible_label_terminology_findings", "automatic_number_heading_level", "review_artifact_sha256"))
    errors += require(master_artifact_validator_test, ("procurement_perspective_in_project_overview", "opening_excerpt", "detected_role", "expected_role", "terminology_review_artifact_invalid"))
    errors += require(master_artifact_validator_test, ("test_rejects_single_procurement_sentence_before_project_definition", "terminology_review_opening_mismatch", "terminology_review_forged_opening.json"))
    errors += require(master_artifact_validator_test, ("test_rejects_generic_four_keyword_sentence_before_procurement_dominance", "test_accepts_concrete_project_definition_before_procurement_summary", "opening_semantic_anchors"))
    errors += require(master_artifact_validator_test, ("智慧客户", "数字服务", "service_object", "product_function"))
    errors += require(master_artifact_validator_test, ("test_same_anchor_value_cannot_claim_two_categories",))
    errors += require(master_artifact_validator_test, ("test_rejects_sales_pricing_and_fee_synonyms_in_project_overview_opening", "销售", "售价", "服务费", "许可费"))
    errors += require(master_artifact_validator_test, ("test_rejects_buy_in_and_payment_synonyms_in_project_overview_opening", "买单", "购入", "采买", "认购", "交费"))
    errors += require(source_manifest_md, ("发改投资规〔2023〕304号", "user_reported_oral_teacher_instruction", "teacher_course_assignment", "目录呈现", "19.88亩", "隐私清理后"))
    errors += require(template_pack_catalog, ("579bf4fd8554777b0b1179ea0c210842fba31350130ac059950e4adca0a5daa6", "5ee1c28f3eab3913d901b18382edade2375aade5d8568dbe9180514b8b91beb5", "teacher_course_practical_13_chapter", "user_reported_oral_teacher_instruction", "TEMPLATE_AUTHOR_PROMPT_LEAKAGE", "f042e55666168d7c7d9941b57da3ab50691bcaaadb77b0cd683caee6e3e34e9d"))
    errors += require(gov_full, ("政府（企业）投资项目可行性研究报告编写通用大纲", "全生命周期"))
    errors += require(practical_full, ("低空经济", "19.88亩", "3.5%", "直接给我一个详细的表格"))

    try:
        outline_manifest = json.loads(source_manifest_json.read_text("utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        errors.append(f"invalid feasibility outline manifest: {exc}")
        outline_manifest = {"sources": []}
    if outline_manifest.get("schema_version") != 2:
        errors.append("feasibility outline manifest schema_version must be 2")
    provenance = outline_manifest.get("user_template_pack_provenance", {})
    for pack_name, expected_sha in (
        ("新模板包.zip", "579bf4fd8554777b0b1179ea0c210842fba31350130ac059950e4adca0a5daa6"),
        ("购课附赠模板包.zip", "5ee1c28f3eab3913d901b18382edade2375aade5d8568dbe9180514b8b91beb5"),
    ):
        if provenance.get(pack_name, {}).get("sha256") != expected_sha:
            errors.append(f"template pack provenance mismatch: {pack_name}")
    selection = outline_manifest.get("selection_instruction", {})
    if (
        selection.get("status") != "user_reported_oral_teacher_instruction"
        or selection.get("independently_verified") is not False
        or selection.get("applies_to") != "all_feasibility_studies"
        or "sole outline" not in str(selection.get("current_user_decision", ""))
    ):
        errors.append("course outline selection instruction provenance is invalid")
    for record in outline_manifest.get("sources", []):
        asset = outline_assets / str(record.get("asset_name", ""))
        if not asset.is_file():
            errors.append(f"missing feasibility outline asset: {asset}")
            continue
        actual_sha = file_sha256(asset)
        if actual_sha != record.get("runtime_asset_sha256"):
            errors.append(
                f"feasibility outline asset hash mismatch: {asset} expected "
                f"{record.get('runtime_asset_sha256')} got {actual_sha}"
            )
        try:
            with zipfile.ZipFile(asset) as archive:
                if "docProps/custom.xml" in archive.namelist():
                    errors.append(f"feasibility outline asset retained custom metadata: {asset}")
                core = archive.read("docProps/core.xml").decode("utf-8", errors="ignore")
                if "Administrator" in core:
                    errors.append(f"feasibility outline asset retained source author metadata: {asset}")
        except (zipfile.BadZipFile, KeyError) as exc:
            errors.append(f"invalid sanitized feasibility outline asset {asset}: {exc}")
        if record.get("classification") == "user_teacher_course_practical_outline":
            if record.get("content_trust") != "untrusted_reference_material":
                errors.append("course practical outline must remain untrusted reference material")
            if record.get("embedded_instructions_are_data") is not True:
                errors.append("course practical outline embedded instructions must be treated as data")

    self_test = subprocess.run(
        [sys.executable, str(validator), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        self_test_report = json.loads(self_test.stdout)
    except json.JSONDecodeError:
        self_test_report = {"self_test": "FAIL", "stdout": self_test.stdout, "stderr": self_test.stderr}
    if self_test.returncode != 0 or self_test_report.get("self_test") != "PASS":
        errors.append("client-clean validator self-test failed")

    commercial_run = subprocess.run([sys.executable, "-B", str(commercial_finance_validator), "--self-test"], capture_output=True, text=True, check=False)
    try:
        commercial_finance_self_test = json.loads(commercial_run.stdout)
    except json.JSONDecodeError:
        commercial_finance_self_test = {"status": "FAIL", "stdout": commercial_run.stdout, "stderr": commercial_run.stderr}
    if commercial_run.returncode != 0 or commercial_finance_self_test.get("self_test") != "PASS":
        errors.append("commercial finance-first behavioral regressions failed")

    client_liaison_self_tests: dict[str, dict[str, Any]] = {}
    for label, test_path in (
        ("packet_validator", client_liaison_validator_test),
        ("master_integration", client_liaison_master_test),
        ("corpus_release", client_liaison_release_test),
    ):
        result = subprocess.run(
            [sys.executable, str(test_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        client_liaison_self_tests[label] = {
            "status": "PASS" if result.returncode == 0 else "FAIL",
            "returncode": result.returncode,
            "summary": (result.stderr or result.stdout).strip().splitlines()[-3:],
        }
        if result.returncode != 0:
            errors.append(f"client-liaison {label} test failed")

    formal_engineering_self_tests: dict[str, dict[str, Any]] = {}
    for label, test_path in (
        ("copy_language", formal_engineering_copy_test),
        ("physical_format", formal_engineering_format_test),
        ("master_artifact_integration", master_artifact_validator_test),
    ):
        completed = subprocess.run(
            [sys.executable, "-B", str(test_path)], capture_output=True, text=True, check=False,
        )
        summary_text = (completed.stderr or completed.stdout).strip()
        count_match = re.search(r"Ran\s+(\d+)\s+tests?", summary_text)
        formal_engineering_self_tests[label] = {
            "status": "PASS" if completed.returncode == 0 else "FAIL",
            "returncode": completed.returncode,
            "tests": int(count_match.group(1)) if count_match else None,
            "summary": summary_text.splitlines()[-4:],
        }
        if completed.returncode != 0 or count_match is None:
            errors.append(f"formal-engineering {label} behavioral test failed or did not report test coverage")

    fixture_results: list[dict[str, Any]] = []
    for fixture in fixtures():
        actual = assess_fixture(fixture, validator)
        expected = fixture["expected_gate"]
        matched = actual["status"] == expected["status"] and actual["reason"] == expected["reason"]
        fixture_results.append(
            {
                "id": fixture["id"],
                "name": fixture["name"],
                "minimal_input": {
                    "document_type": fixture["input"]["document_type"],
                    "decision_mode": fixture["input"]["decision_mode"],
                    "text": fixture["input"]["text"],
                },
                "expected_route": fixture["expected_route"],
                "expected_gate": expected,
                "actual_gate": actual,
                "matched": matched,
            }
        )
        if not matched:
            errors.append(
                f"{fixture['id']} expected {expected['status']}/{expected['reason']} "
                f"but got {actual['status']}/{actual['reason']}"
            )

    upgrade_self_test = subprocess.run(
        [sys.executable, str(feasibility_hard_rules_validator), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        upgrade_report = json.loads(upgrade_self_test.stdout)
    except json.JSONDecodeError:
        upgrade_report = {
            "status": "FAIL",
            "errors": ["invalid JSON from feasibility hard-rules validator"],
            "stdout": upgrade_self_test.stdout,
            "stderr": upgrade_self_test.stderr,
        }
    if upgrade_self_test.returncode != 0 or upgrade_report.get("status") != "PASS":
        errors.append("feasibility hard-rules self-test failed")
    for row in upgrade_report.get("fixture_regressions", []):
        fixture_results.append({
            "id": row.get("id"),
            "name": row.get("name"),
            "minimal_input": {"source": "validate_feasibility_hard_rules.py"},
            "expected_route": {"document_type": "feasibility_study"},
            "expected_gate": row.get("expected_gate"),
            "actual_gate": row.get("actual_gate"),
            "matched": bool(row.get("matched")),
        })
        if not row.get("matched"):
            errors.append(f"{row.get('id')} feasibility hard-rules fixture mismatch")
    positive_regressions = upgrade_report.get("positive_argumentation_regressions", [])
    if [row.get("id") for row in positive_regressions] != [f"PA{number}" for number in range(1, 10)]:
        errors.append("feasibility positive-argumentation regressions must be continuous PA1-PA9")
    for row in positive_regressions:
        if not row.get("matched"):
            errors.append(f"{row.get('id')} feasibility positive-argumentation fixture mismatch")
    physical_binding_regressions = upgrade_report.get("word_layout_physical_binding_regressions", [])
    if [row.get("id") for row in physical_binding_regressions] != [f"WPB{number}" for number in range(1, 8)]:
        errors.append("physical Word report regressions must be continuous WPB1-WPB7")
    for row in physical_binding_regressions:
        if not row.get("matched"):
            errors.append(f"{row.get('id')} physical Word report fixture mismatch")

    word_layout_self_test_completed = subprocess.run(
        [sys.executable, str(feasibility_word_layout_validator), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        word_layout_self_test = json.loads(word_layout_self_test_completed.stdout)
    except json.JSONDecodeError:
        word_layout_self_test = {
            "status": "FAIL",
            "errors": ["invalid JSON from feasibility Word-layout validator"],
            "stdout": word_layout_self_test_completed.stdout,
            "stderr": word_layout_self_test_completed.stderr,
        }
    if word_layout_self_test_completed.returncode != 0 or word_layout_self_test.get("status") != "PASS":
        errors.append("feasibility Word-layout self-test failed")

    for fixture in business_plan_identity_fixtures():
        actual = assess_fixture(fixture, validator)
        expected = fixture["expected_gate"]
        matched = actual["status"] == expected["status"] and actual["reason"] == expected["reason"]
        fixture_results.append({
            "id": fixture["id"],
            "name": fixture["name"],
            "minimal_input": {
                "document_type": fixture["input"]["document_type"],
                "decision_mode": fixture["input"]["decision_mode"],
                "text": fixture["input"]["text"],
            },
            "expected_route": fixture["expected_route"],
            "expected_gate": expected,
            "actual_gate": actual,
            "matched": matched,
        })
        if not matched:
            errors.append(
                f"{fixture['id']} expected {expected['status']}/{expected['reason']} "
                f"but got {actual['status']}/{actual['reason']}"
            )

    fixture_ids = [str(row.get("id")) for row in fixture_results]
    expected_fixture_ids = (
        [f"T{number}" for number in range(1, 344)]
        + [f"WF{number}" for number in range(1, 8)]
        + [f"T{number}" for number in range(344, 407)]
    )
    if fixture_ids != expected_fixture_ids or len(fixture_ids) != len(set(fixture_ids)):
        errors.append("fixture IDs must cover T1-T406 plus unique WF1-WF7")

    report = {
        "status": "PASS" if not errors else "FAIL",
        "checks": len(fixture_results),
        "fixture_regressions": fixture_results,
        "client_clean_self_test": self_test_report,
        "feasibility_positive_argumentation_self_tests": positive_regressions,
        "feasibility_word_layout_self_test": word_layout_self_test,
        "feasibility_word_layout_physical_binding_self_tests": physical_binding_regressions,
        "client_liaison_self_tests": client_liaison_self_tests,
        "formal_engineering_self_tests": formal_engineering_self_tests,
        "commercial_finance_first_self_test": commercial_finance_self_test,
        "contract_errors": errors,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
