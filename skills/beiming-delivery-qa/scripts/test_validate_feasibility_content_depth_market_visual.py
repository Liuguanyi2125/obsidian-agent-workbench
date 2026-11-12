#!/usr/bin/env python3
"""Regression tests for the feasibility content-depth and market-visual gate."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


SCRIPT = Path(__file__).with_name("validate_feasibility_hard_rules.py")
MEASURE_SCRIPT = Path(__file__).with_name("measure_docx_delivery.py")
SPEC = importlib.util.spec_from_file_location("beiming_feasibility_hard_rules_test", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("unable to load feasibility hard-rules validator")
HARD = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = HARD
SPEC.loader.exec_module(HARD)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


FIXTURE_TMP = tempfile.TemporaryDirectory(prefix="beiming-content-market-")
FIXTURE_ROOT = Path(FIXTURE_TMP.name)
DOCX = FIXTURE_ROOT / "candidate.docx"
MEASUREMENT = FIXTURE_ROOT / "body-measurement.json"
VISUAL_MANIFEST = FIXTURE_ROOT / "visual-manifest.json"


def chart_bytes(index: int) -> bytes:
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg'><text>chart {index}</text></svg>"
    ).encode("utf-8")


def make_docx() -> None:
    body = "甲" * 25000
    appendix = "乙" * 1000
    drawings = "".join(
        f"<w:p><w:r><w:drawing><a:blip r:embed='rId{index}'/></w:drawing></w:r>"
        f"<w:r><w:t>chart {index} anchor</w:t></w:r></w:p>"
        for index in range(1, 10)
    )
    document_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
 xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <w:body>
    <w:p><w:r><w:t>封面文字</w:t></w:r></w:p>
    <w:p><w:pPr><w:pStyle w:val="TOC1"/></w:pPr><w:r><w:t>目录</w:t></w:r></w:p>
    <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>第一章 项目概况</w:t></w:r></w:p>
    <w:p><w:r><w:t>{body}</w:t></w:r></w:p>
    {drawings}
    <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>第十三章 附件</w:t></w:r></w:p>
    <w:p><w:r><w:t>{appendix}</w:t></w:r></w:p>
    <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>附表末尾</w:t></w:r></w:p>
    <w:sectPr/>
  </w:body>
</w:document>"""
    relationships_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">""" + "".join(
        f"<Relationship Id='rId{index}' Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/image' Target='media/chart-{index}.svg'/>"
        for index in range(1, 10)
    ) + "</Relationships>"
    with zipfile.ZipFile(DOCX, "w") as archive:
        archive.writestr("word/document.xml", document_xml)
        archive.writestr("word/_rels/document.xml.rels", relationships_xml)
        for index in range(1, 10):
            archive.writestr(f"word/media/chart-{index}.svg", chart_bytes(index))


def make_physical_artifacts() -> None:
    make_docx()
    spec = importlib.util.spec_from_file_location("beiming_measure_fixture", MEASURE_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("unable to load measurement helper")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    measurement = {
        "schema_version": "1.0",
        "measurement_tool_path": str(MEASURE_SCRIPT.resolve()),
        "measurement_tool_sha256": sha256(MEASURE_SCRIPT),
        "docx": str(DOCX.resolve()),
        "docx_sha256": sha256(DOCX),
    }
    measurement.update(module.measure_effective_body(DOCX, "^第一章", "^第十三章"))
    MEASUREMENT.write_text(json.dumps(measurement, ensure_ascii=False, indent=2), "utf-8")
    assets = []
    for index in range(1, 10):
        chart = FIXTURE_ROOT / f"chart-{index}.svg"
        chart.write_bytes(chart_bytes(index))
        assets.append(
            {
                "id": index,
                "path": str(chart.resolve()),
                "sha256": sha256(chart),
                "docx_media_path": f"word/media/chart-{index}.svg",
                "relationship_id": f"rId{index}",
                "caption_or_anchor": f"chart {index} anchor",
            }
        )
    VISUAL_MANIFEST.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "docx_path": str(DOCX.resolve()),
                "docx_sha256": sha256(DOCX),
                "assets": assets,
                "visible_text_sources": [],
            },
            ensure_ascii=False,
            indent=2,
        ),
        "utf-8",
    )


make_physical_artifacts()


def good_payload() -> dict:
    dimensions = [
        "industry_scale",
        "trend",
        "structure",
        "target_region",
        "supply_demand",
        "competition_or_substitute",
        "target_customer",
        "price_or_business_parameter",
        "project_entry_or_scale_basis",
    ]
    claims = []
    charts = []
    links = []
    for index, dimension in enumerate(dimensions, 1):
        claim_id = f"M{index}"
        chart_id = f"C{index}"
        source = "official-statistics" if index <= 5 else "project-research"
        year = "2021-2025" if dimension == "trend" else "2025"
        geography = "national" if index <= 3 else "target-region"
        unit = "亿元" if index <= 2 else "家"
        claims.append(
            {
                "id": claim_id,
                "dimension": dimension,
                "source": source,
                "year": year,
                "geography": geography,
                "unit": unit,
                "chart_id": chart_id,
                "decision_relevant": True,
            }
        )
        charts.append(
            {
                "id": chart_id,
                "asset_id": index,
                "source": source,
                "year": year,
                "geography": geography,
                "unit": unit,
                "data_tie_out": True,
                "supports_claim_ids": [claim_id],
            }
        )
        links.append(
            {
                "market_claim_id": claim_id,
                "project_parameter": f"项目参数{index}",
                "construction_or_operation_decision": f"建设或运营决策{index}",
                "finance_or_output_parameter": f"财务或公共产出参数{index}",
                "calculation_or_rationale": f"数量关系{index}",
            }
        )
    return {
        "fixture_kind": "fs_content_depth_market_visual",
        "document_type": "feasibility_study",
        "decision_mode": "internal_investment_decision",
        "fs_contract_version": "FS_USER_HARD_RULES_20260827_V7",
        "body_scope": "main_body_excluding_appendices",
        "body_measurement_metric": "cjk_characters",
        "body_effective_char_count": 25000,
        "frozen_body_min_chars": 24000,
        "body_threshold_basis": "client_template",
        "body_measurement_path": str(MEASUREMENT.resolve()),
        "body_measurement_sha256": sha256(MEASUREMENT),
        "docx_path": str(DOCX.resolve()),
        "docx_sha256": sha256(DOCX),
        "effective_count_excludes_nonbody": True,
        "chapter_budget_complete": True,
        "underdeveloped_required_chapter_count": 0,
        "padding_or_repetition_count": 0,
        "industry_market_scale_researched": True,
        "industry_market_object_matches_project": True,
        "market_required_dimensions": dimensions.copy(),
        "market_covered_dimensions": dimensions.copy(),
        "core_quantitative_claims": claims,
        "market_charts": charts,
        "market_visual_manifest_path": str(VISUAL_MANIFEST.resolve()),
        "market_visual_manifest_sha256": sha256(VISUAL_MANIFEST),
        "market_to_project_links": links,
        "industry_scale_used_as_project_revenue": False,
    }


class ContentDepthMarketVisualGateTest(unittest.TestCase):
    def assert_gate(self, payload: dict, status: str, reason: str) -> None:
        actual = HARD.assess(payload)
        self.assertEqual((status, reason), (actual["status"], actual["reason"]))

    def test_project_specific_24000_threshold_allows_25000_body(self) -> None:
        self.assert_gate(good_payload(), "PASS", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_PASS")

    def test_body_below_frozen_project_threshold_fails(self) -> None:
        payload = good_payload()
        payload["frozen_body_min_chars"] = 25001
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_DEPTH")

    def test_project_threshold_must_be_frozen_without_universal_default(self) -> None:
        payload = good_payload()
        payload["frozen_body_min_chars"] = 0
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_THRESHOLD_NOT_FROZEN")

    def test_padding_or_repetition_cannot_fill_effective_body_count(self) -> None:
        payload = good_payload()
        payload["padding_or_repetition_count"] = 1
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_EFFECTIVE_BODY_COUNT")

    def test_missing_industry_scale_fails(self) -> None:
        payload = good_payload()
        payload["industry_market_scale_researched"] = False
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_INDUSTRY_SCALE")

    def test_required_dimension_needs_a_real_claim_and_chart(self) -> None:
        payload = good_payload()
        payload["core_quantitative_claims"].pop()
        payload["market_charts"].pop()
        payload["market_to_project_links"].pop()
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_MARKET_COVERAGE")

    def test_single_overview_chart_cannot_leave_core_claim_unmapped(self) -> None:
        payload = good_payload()
        payload["core_quantitative_claims"][-1]["chart_id"] = ""
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_CORE_DATA_CHART_MAPPING")

    def test_claim_and_chart_caliber_must_match(self) -> None:
        payload = good_payload()
        payload["market_charts"][0]["unit"] = "%"
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_CHART_EVIDENCE")

    def test_every_decision_relevant_claim_must_link_to_project(self) -> None:
        payload = good_payload()
        payload["market_to_project_links"].pop()
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_MARKET_PROJECT_LINK")

    def test_industry_scale_cannot_be_used_directly_as_project_revenue(self) -> None:
        payload = good_payload()
        payload["industry_scale_used_as_project_revenue"] = True
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_REVENUE_IDENTITY")

    def test_contract_version_must_match_current_hard_rules(self) -> None:
        payload = good_payload()
        payload["fs_contract_version"] = "FS_USER_HARD_RULES_20260823_V1"
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_CONTRACT_VERSION")

    def test_non_feasibility_identity_cannot_return_not_applicable(self) -> None:
        payload = good_payload()
        payload["document_type"] = "business_plan"
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_IDENTITY")

    def test_body_measurement_must_bind_current_docx_and_artifact_sha(self) -> None:
        payload = good_payload()
        payload["body_measurement_sha256"] = "0" * 64
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING")

    def test_chart_assets_must_bind_real_files_and_hashes(self) -> None:
        payload = good_payload()
        bad_manifest = FIXTURE_ROOT / "bad-visual-manifest.json"
        data = json.loads(VISUAL_MANIFEST.read_text("utf-8"))
        data["assets"][0]["sha256"] = "0" * 64
        bad_manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
        payload["market_visual_manifest_path"] = str(bad_manifest.resolve())
        payload["market_visual_manifest_sha256"] = sha256(bad_manifest)
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_VISUAL_BINDING")

    def test_body_end_heading_is_required_to_exclude_appendices(self) -> None:
        payload = good_payload()
        bad_measurement = FIXTURE_ROOT / "missing-body-end-measurement.json"
        data = json.loads(MEASUREMENT.read_text("utf-8"))
        spec = importlib.util.spec_from_file_location("beiming_measure_test", MEASURE_SCRIPT)
        if spec is None or spec.loader is None:
            raise RuntimeError("unable to load measurement helper")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        data.update(module.measure_effective_body(DOCX, "^第一章", None))
        bad_measurement.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
        payload["body_measurement_path"] = str(bad_measurement.resolve())
        payload["body_measurement_sha256"] = sha256(bad_measurement)
        payload["body_effective_char_count"] = data["body_effective_cjk_characters"]
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING")

    def test_body_end_must_be_first_appendix_heading_not_a_later_heading(self) -> None:
        payload = good_payload()
        bad_measurement = FIXTURE_ROOT / "later-body-end-measurement.json"
        data = json.loads(MEASUREMENT.read_text("utf-8"))
        spec = importlib.util.spec_from_file_location("beiming_measure_later_end_test", MEASURE_SCRIPT)
        if spec is None or spec.loader is None:
            raise RuntimeError("unable to load measurement helper")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        data.update(module.measure_effective_body(DOCX, "^第一章", "^附表末尾$"))
        bad_measurement.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
        payload["body_measurement_path"] = str(bad_measurement.resolve())
        payload["body_measurement_sha256"] = sha256(bad_measurement)
        payload["body_effective_char_count"] = data["body_effective_cjk_characters"]
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_BODY_MEASUREMENT_BINDING")

    def test_chart_must_be_embedded_and_visible_in_current_docx(self) -> None:
        payload = good_payload()
        bad_manifest = FIXTURE_ROOT / "missing-docx-visual-binding.json"
        data = json.loads(VISUAL_MANIFEST.read_text("utf-8"))
        data["assets"][0]["docx_media_path"] = "word/media/not-present.svg"
        bad_manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
        payload["market_visual_manifest_path"] = str(bad_manifest.resolve())
        payload["market_visual_manifest_sha256"] = sha256(bad_manifest)
        self.assert_gate(payload, "FAIL", "FS_CONTENT_DEPTH_MARKET_VISUAL_FIT_FAIL_VISUAL_BINDING")

    def test_release_rejects_child_document_type_not_applicable_bypass(self) -> None:
        gate_payloads = {
            kind: HARD.base_payload(kind)
            for kind in HARD.GATES
            if kind != "fs_positive_argumentation"
        }
        gate_payloads["fs_financial_template"]["document_type"] = "business_plan"
        actual = HARD.release_gate(
            {
                "document_type": "feasibility_study",
                "release_requested": True,
                "gate_payloads": gate_payloads,
            }
        )
        self.assertEqual("FAIL", actual["status"])
        self.assertIn("fs_financial_template", actual["details"]["failures"])


if __name__ == "__main__":
    unittest.main()
