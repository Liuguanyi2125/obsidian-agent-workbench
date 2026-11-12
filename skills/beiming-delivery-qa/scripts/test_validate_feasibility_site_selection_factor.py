#!/usr/bin/env python3
"""Regression tests for feasibility-study site-selection factor coverage."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


VALIDATOR_PATH = Path(__file__).with_name("validate_feasibility_hard_rules.py")
SPEC = importlib.util.spec_from_file_location("beiming_hard_rules_site_factor_test", VALIDATOR_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load feasibility hard-rules validator")
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


PUBLIC_SOURCES = {
    "project_location_and_regional_position": {
        "publisher": "项目所在地人民政府",
        "title": "行政区概况",
        "date_or_year": "2026",
        "url_or_path": "https://example.gov/location",
        "source_type": "official_public",
    },
    "regional_comprehensive_transport": {
        "publisher": "项目所在地人民政府",
        "title": "政府工作报告",
        "date_or_year": "2026",
        "url_or_path": "https://example.gov/transport",
        "source_type": "official_public",
    },
    "climate_and_meteorology": {
        "publisher": "项目所在地人民政府",
        "title": "气候概况",
        "date_or_year": "2026",
        "url_or_path": "https://example.gov/climate",
        "source_type": "official_public",
    },
}


FACTOR_TEXT = {
    "project_location_and_regional_position": (
        "项目位于清城区南部并衔接广佛都市圈。",
        "该区位支撑农产品集散和城市配送。",
    ),
    "regional_comprehensive_transport": (
        "区域已形成高速公路城际铁路和北江航道综合交通体系。",
        "项目依托区域通道组织跨区域货源集散。",
    ),
    "site_access_and_internal_logistics": (
        "场址通过长埔路接入中心城区道路网络。",
        "总平面采用客货分流和内部循环组织。",
    ),
    "climate_and_meteorology": (
        "项目所在地属亚热带季风性湿润气候且汛期降雨集中。",
        "工程配置有组织排水抗风防雷和通风散热措施。",
    ),
    "landform_and_topography": (
        "项目通过现状测绘核定场地高程和土方平衡。",
        "竖向设计衔接道路标高与排水方向。",
    ),
    "hydrology_flood_and_drainage": (
        "项目结合区域水文和防洪排涝要求确定场地标高。",
        "场地采用雨污分流和分区汇水方案。",
    ),
    "geology_seismic_and_ground_conditions": (
        "项目通过工程勘察核定地质和地震设计参数。",
        "棚体基础方案依据勘察成果进行设计。",
    ),
    "public_utilities_and_support": (
        "周边具备道路给水排水供电消防和通信接入条件。",
        "项目按经营负荷配置分项计量和接入方案。",
    ),
    "construction_living_public_services": (
        "场址可依托中心城区施工组织生活配套和公共服务。",
        "建设期设置施工交通与现场保障方案。",
    ),
    "land_resource_environment_elements": (
        "项目统筹土地资源能源和环境容量条件。",
        "要素保障方案与建设规模同步校核。",
    ),
}

DEDICATED_SITE_FACTORS = tuple(FACTOR_TEXT)


def write_docx(path: Path, paragraphs: list[str]) -> None:
    def escape(text: str) -> str:
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    body = "".join(f"<w:p><w:r><w:t>{escape(text)}</w:t></w:r></w:p>" for text in paragraphs)
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '</Types>'
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("word/document.xml", document)


def factor_record(factor_id: str) -> dict[str, object]:
    body_anchor, response_anchor = FACTOR_TEXT[factor_id]
    source = PUBLIC_SOURCES.get(
        factor_id,
        {
            "publisher": "建设单位或专业责任人",
            "title": f"{factor_id}项目资料",
            "date_or_year": "2026",
            "url_or_path": f"https://example.gov/project/{factor_id}",
            "source_type": "current_project_or_professional",
        },
    )
    return {
        "factor_id": factor_id,
        "applicability": "applicable",
        "sources": [source],
        "body_anchor_text": body_anchor,
        "project_response_anchor_text": response_anchor,
        "section_heading": "第四章 项目选址与要素保障",
    }


class SiteSelectionFactorCoverageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="beiming-site-factor-test-")
        self.root = Path(self.temp.name)
        self.docx = self.root / "candidate.docx"
        paragraphs = [
            "第四章 项目选址与要素保障",
            "4.1 项目选址及候选理由",
            "4.2 自然与施工条件",
            "4.3 交通与物流条件",
            "项目条件总体良好。",
            "项目将采取相应措施。",
        ]
        for factor_id in DEDICATED_SITE_FACTORS:
            paragraphs.extend(FACTOR_TEXT[factor_id])
        write_docx(self.docx, paragraphs)
        self.docx_sha = hashlib.sha256(self.docx.read_bytes()).hexdigest()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def payload(self, factors: list[dict[str, object]]) -> dict[str, object]:
        manifest = self.root / "site-factor-manifest.json"
        manifest.write_text(
            json.dumps(
                {
                    "schema_version": "FS_SITE_SELECTION_FACTOR_COVERAGE_V1",
                    "candidate_docx_sha256": self.docx_sha,
                    "site_factor_profile": "dedicated_physical_site",
                    "factors": factors,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return {
            "fixture_kind": "fs_site_selection_factor_coverage",
            "document_type": "feasibility_study",
            "decision_mode": "government_approval",
            "candidate_docx_path": str(self.docx),
            "candidate_docx_sha256": self.docx_sha,
            "site_factor_manifest_path": str(manifest),
            "site_factor_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
            "site_factor_profile": "dedicated_physical_site",
        }

    def all_factors(self) -> list[dict[str, object]]:
        return [
            factor_record(factor_id)
            for factor_id in DEDICATED_SITE_FACTORS
        ]

    def test_complete_dedicated_site_passes(self) -> None:
        actual = MODULE.assess(self.payload(self.all_factors()))
        self.assertEqual(actual["status"], "PASS")
        self.assertEqual(actual["reason"], "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_PASS")

    def test_headings_do_not_replace_atomic_factor_coverage(self) -> None:
        actual = MODULE.assess(self.payload([]))
        self.assertEqual(actual["status"], "FAIL")
        self.assertEqual(actual["reason"], "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_MISSING_FACTORS")

    def test_missing_geographical_location_fails(self) -> None:
        factors = [row for row in self.all_factors() if row["factor_id"] != "project_location_and_regional_position"]
        actual = MODULE.assess(self.payload(factors))
        self.assertEqual(actual["status"], "FAIL")
        self.assertEqual(actual["reason"], "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_MISSING_FACTORS")

    def test_missing_climate_fails(self) -> None:
        factors = [row for row in self.all_factors() if row["factor_id"] != "climate_and_meteorology"]
        actual = MODULE.assess(self.payload(factors))
        self.assertEqual(actual["status"], "FAIL")
        self.assertEqual(actual["reason"], "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_MISSING_FACTORS")

    def test_missing_regional_transport_fails(self) -> None:
        factors = [row for row in self.all_factors() if row["factor_id"] != "regional_comprehensive_transport"]
        actual = MODULE.assess(self.payload(factors))
        self.assertEqual(actual["status"], "FAIL")
        self.assertEqual(actual["reason"], "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_MISSING_FACTORS")

    def test_manifest_anchor_must_exist_in_current_docx(self) -> None:
        factors = self.all_factors()
        factors[0]["body_anchor_text"] = "这句话并不存在于当前候选稿"
        actual = MODULE.assess(self.payload(factors))
        self.assertEqual(actual["status"], "FAIL")
        self.assertEqual(actual["reason"], "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_BODY_ANCHOR")

    def test_public_baseline_requires_official_source(self) -> None:
        factors = self.all_factors()
        climate = next(row for row in factors if row["factor_id"] == "climate_and_meteorology")
        climate["sources"] = []
        actual = MODULE.assess(self.payload(factors))
        self.assertEqual(actual["status"], "FAIL")
        self.assertEqual(actual["reason"], "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_SOURCE")

    def test_manifest_must_bind_current_docx_sha(self) -> None:
        payload = self.payload(self.all_factors())
        manifest_path = Path(str(payload["site_factor_manifest_path"]))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["candidate_docx_sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        payload["site_factor_manifest_sha256"] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        actual = MODULE.assess(payload)
        self.assertEqual(actual["status"], "FAIL")
        self.assertEqual(actual["reason"], "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_DOCX_BINDING")

    def test_release_candidate_cannot_differ_from_site_factor_docx(self) -> None:
        payload = self.payload(self.all_factors())
        payload["release_candidate_docx_path"] = str(self.root / "different.docx")
        payload["release_candidate_docx_sha256"] = "f" * 64
        actual = MODULE.assess(payload)
        self.assertEqual(actual["status"], "FAIL")
        self.assertEqual(actual["reason"], "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_RELEASE_DOCX_BINDING")

    def test_same_generic_anchor_cannot_bless_all_factors(self) -> None:
        factors = self.all_factors()
        for row in factors:
            row["body_anchor_text"] = "项目条件总体良好。"
            row["project_response_anchor_text"] = "项目将采取相应措施。"
        actual = MODULE.assess(self.payload(factors))
        self.assertEqual(actual["status"], "FAIL")
        self.assertEqual(actual["reason"], "FS_SITE_SELECTION_FACTOR_COVERAGE_FIT_FAIL_SEMANTIC_ANCHOR")


if __name__ == "__main__":
    unittest.main()
