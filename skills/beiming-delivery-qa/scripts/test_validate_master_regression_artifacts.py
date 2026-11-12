#!/usr/bin/env python3
"""Regression tests for final-artifact heading terminology gates."""

import hashlib
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from unittest.mock import patch

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from validate_master_regression_artifacts import (
    apply_exceptions,
    allowed_key,
    automatic_number_heading_level,
    detected_opening_role,
    frontstage_heading_terminology_findings,
    frontstage_visible_label_terminology_findings,
    formal_engineering_applicability,
    formal_engineering_findings,
    extract_docx,
    heading_content_alignment_findings,
    infer_artifact_document_type,
    inferred_heading_level,
    iter_paragraph_nodes,
    paragraph_text,
    release_findings,
    skill_writeback_findings,
    terminology_review_findings,
    valid_opening_semantic_anchors,
)
import validate_master_regression_artifacts as master_validator


class FrontstageHeadingTerminologyTest(unittest.TestCase):
    def test_rejects_backstage_and_nonprofessional_heading_terms(self) -> None:
        records = [
            {
                "id": "P0001",
                "text": "1.2 项目定位与购买对象",
                "style": "Heading2",
                "heading": "1.2 项目定位与购买对象",
            },
            {
                "id": "P0002",
                "text": "1.3 核心方案与交付结构",
                "style": "Heading2",
                "heading": "1.3 核心方案与交付结构",
            },
            {
                "id": "P0003",
                "text": "客户购买对象卡",
                "style": "Heading2",
                "heading": "客户购买对象卡",
            },
        ]

        findings = frontstage_heading_terminology_findings(records)

        self.assertEqual(3, len(findings))
        self.assertEqual(
            {"购买对象", "交付结构", "客户购买对象卡"},
            {finding["matched_term"] for finding in findings},
        )

    def test_accepts_professional_frontstage_headings(self) -> None:
        records = [
            {
                "id": "P0001",
                "text": "1.2 项目定位",
                "style": "Heading2",
                "heading": "1.2 项目定位",
            },
            {
                "id": "P0002",
                "text": "1.3 应用对象与应用场景",
                "style": "Heading2",
                "heading": "1.3 应用对象与应用场景",
            },
            {
                "id": "P0003",
                "text": "1.4 产品功能与服务内容",
                "style": "Heading2",
                "heading": "1.4 产品功能与服务内容",
            },
            {
                "id": "P0004",
                "text": "6.2 交付组织与验收流程",
                "style": "Heading2",
                "heading": "6.2 交付组织与验收流程",
            },
            {
                "id": "P0005",
                "text": "7.1 采购主体与合同范围",
                "style": "Heading2",
                "heading": "7.1 采购主体与合同范围",
            },
        ]

        self.assertEqual([], frontstage_heading_terminology_findings(records))

    def test_rejects_stale_terms_in_toc_and_table_caption(self) -> None:
        records = [
            {
                "id": "P0011",
                "text": "1.2 项目定位与购买对象\t5",
                "style": "TOC2",
                "heading": "<front-matter>",
                "is_heading": False,
            },
            {
                "id": "P0012",
                "text": "表1-2 核心方案与交付结构",
                "style": "Caption",
                "heading": "1.3 产品功能与服务内容",
                "is_heading": False,
            },
            {
                "id": "P0013",
                "text": "本节分析客户购买对象、采购流程与合同边界。",
                "style": "Normal",
                "heading": "6.2 采购机制",
                "is_heading": False,
            },
            {
                "id": "P0014",
                "text": "港筑云枢——项目定位与购买对象专题",
                "style": "Normal",
                "heading": "<front-matter>",
                "is_heading": False,
                "before_first_heading": True,
                "container": "body",
            },
            {
                "id": "P0015",
                "text": "核心方案与交付结构",
                "style": "Header",
                "heading": "<header>",
                "is_heading": False,
                "container": "header",
            },
        ]

        findings = frontstage_visible_label_terminology_findings(records)

        self.assertEqual(4, len(findings))
        self.assertEqual(
            {"购买对象", "交付结构"},
            {finding["matched_term"] for finding in findings},
        )


class HeadingContentAlignmentTest(unittest.TestCase):
    def setUp(self) -> None:
        self.candidate_sha = "a" * 64
        self.docx_sha = "b" * 64
        self.records = [
            {
                "id": "P0000",
                "text": "第一章 项目概述",
                "style": "Heading1",
                "heading": "第一章 项目概述",
                "heading_level": 1,
                "parent_heading": "",
            },
            {
                "id": "P0001",
                "text": "1.2 项目定位",
                "style": "Heading2",
                "heading": "1.2 项目定位",
                "heading_level": 2,
                "parent_heading": "第一章 项目概述",
            },
            {
                "id": "P0002",
                "text": "本项目面向工业园区提供设备预测性维护服务。",
                "style": "Normal",
                "heading": "1.2 项目定位",
            },
            {
                "id": "P0003",
                "text": "第六章 商业模式",
                "style": "Heading1",
                "heading": "第六章 商业模式",
                "heading_level": 1,
                "parent_heading": "",
            },
            {
                "id": "P0004",
                "text": "6.2 采购主体与合同范围",
                "style": "Heading2",
                "heading": "6.2 采购主体与合同范围",
                "heading_level": 2,
                "parent_heading": "第六章 商业模式",
            },
            {
                "id": "P0005",
                "text": "园区运营方按年度服务合同采购。",
                "style": "Normal",
                "heading": "6.2 采购主体与合同范围",
            },
        ]

    def test_accepts_current_heading_map_with_correct_roles_and_anchors(self) -> None:
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "面向工业园区提供设备预测性维护服务",
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        self.assertEqual(
            [],
            heading_content_alignment_findings(
                self.records, payload, self.candidate_sha, self.docx_sha
            ),
        )

    def test_rejects_wrong_role_missing_anchor_and_stale_sha(self) -> None:
        payload = {
            "candidate_sha256": "c" * 64,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "project_overview",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "正文不存在的采购依据",
                }
            ],
        }

        findings = heading_content_alignment_findings(
            self.records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertEqual(
            {
                "candidate_sha256_mismatch",
                "section_role_mismatch",
                "physical_section_role_mismatch",
                "body_anchor_missing",
                "sensitive_heading_unmapped",
            },
            {finding["reason"] for finding in findings},
        )

    def test_rejects_declared_function_lie_and_anchor_from_another_section(self) -> None:
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            self.records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertEqual(
            {
                "body_anchor_missing",
                "heading_function_mismatch",
                "physical_section_role_mismatch",
                "procurement_perspective_in_project_overview",
            },
            {finding["reason"] for finding in findings},
        )

    def test_rejects_partial_map_and_physical_parent_lie(self) -> None:
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "本项目面向工业园区提供设备预测性维护服务",
                }
            ],
        }

        findings = heading_content_alignment_findings(
            self.records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertEqual(
            {"parent_heading_mismatch", "sensitive_heading_unmapped"},
            {finding["reason"] for finding in findings},
        )

    def test_rejects_professional_keyword_plus_synthetic_composite(self) -> None:
        records = [dict(record) for record in self.records]
        records[1]["text"] = "1.2 项目定位与交易宇宙"
        records[1]["heading"] = "1.2 项目定位与交易宇宙"
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位与交易宇宙",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "本项目面向工业园区提供设备预测性维护服务",
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertIn(
            "nonprofessional_composite_heading",
            {finding["reason"] for finding in findings},
        )

    def test_rejects_professional_heading_with_procurement_perspective_opening(self) -> None:
        records = [dict(record) for record in self.records]
        records[2]["text"] = (
            "港口业主购买的是一套投建运服务，采购内容包括工程方案和年度服务，"
            "在合同层面可采购独立模块。"
        )
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "港口业主购买的是一套投建运服务",
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertIn(
            "procurement_perspective_in_project_overview",
            {finding["reason"] for finding in findings},
        )

    def test_rejects_single_procurement_sentence_before_project_definition(self) -> None:
        records = [dict(record) for record in self.records]
        records[2]["text"] = (
            "港口业主购买的是一套投建运服务。本项目面向港口配套工程提供数字化管理。"
        )
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "本项目面向港口配套工程提供数字化管理",
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertIn(
            "procurement_perspective_in_project_overview",
            {finding["reason"] for finding in findings},
        )

    def test_rejects_transaction_synonyms_in_project_overview_opening(self) -> None:
        records = [dict(record) for record in self.records]
        records[2]["text"] = (
            "港口业主可订购整体服务包，项目按年计费并分期支付，双方签约后按模块选购，"
            "服务价格根据模块组合确定。"
        )
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "港口业主可订购整体服务包",
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertIn(
            "procurement_perspective_in_project_overview",
            {finding["reason"] for finding in findings},
        )

    def test_rejects_sales_pricing_and_fee_synonyms_in_project_overview_opening(self) -> None:
        records = [dict(record) for record in self.records]
        records[2]["text"] = (
            "项目面向港口业主销售一体化服务，产品售价按模块确定，双方成交后提供服务，"
            "客户承担年度服务费、许可费和平台使用费。"
        )
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "项目面向港口业主销售一体化服务",
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertIn(
            "procurement_perspective_in_project_overview",
            {finding["reason"] for finding in findings},
        )

    def test_rejects_buy_in_and_payment_synonyms_in_project_overview_opening(self) -> None:
        records = [dict(record) for record in self.records]
        records[2]["text"] = (
            "客户愿意为整体方案买单，港口业主可购入模块化服务，项目按需求采买设备与服务，"
            "客户认购年度服务包并交费。"
        )
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "客户愿意为整体方案买单",
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertIn(
            "procurement_perspective_in_project_overview",
            {finding["reason"] for finding in findings},
        )

    def test_rejects_generic_four_keyword_sentence_before_procurement_dominance(self) -> None:
        records = [dict(record) for record in self.records]
        records[2]["text"] = (
            "本项目面向客户提供服务，解决问题。港口业主购买的是一套投建运服务，"
            "采购内容包括工程方案和年度服务，合同范围覆盖实施与运营。"
        )
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "本项目面向客户提供服务",
                    "opening_semantic_anchors": [
                        {"value": "智慧客户", "category": "service_object"},
                        {"value": "数字服务", "category": "product_function"},
                    ],
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertIn(
            "procurement_perspective_in_project_overview",
            {finding["reason"] for finding in findings},
        )

    def test_accepts_concrete_project_definition_before_procurement_summary(self) -> None:
        records = [dict(record) for record in self.records]
        records[2]["text"] = (
            "港筑云枢定位为面向港口业主的配套工程投建运服务，应用于新建、改扩建和存量运维场景，"
            "提供数字化策划、建造、资产交付和运营支持，目标是缩短交付周期并降低全生命周期成本。"
        )
        records.insert(3, {
            "id": "P0002B",
            "text": "采购内容可按模块组合，合同范围覆盖实施与运营，客户按年度采购运维服务。",
            "style": "Normal",
            "heading": "1.2 项目定位",
            "is_heading": False,
            "container": "body",
        })
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "港筑云枢定位为面向港口业主的配套工程投建运服务",
                    "opening_semantic_anchors": [
                        {"value": "港口业主", "category": "service_object"},
                        {"value": "投建运服务", "category": "product_function"},
                    ],
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertNotIn(
            "procurement_perspective_in_project_overview",
            {finding["reason"] for finding in findings},
        )

    def test_rejects_unmapped_duplicate_title_instance_in_wrong_parent(self) -> None:
        records = [dict(record) for record in self.records]
        records.extend([
            {
                "id": "P0006",
                "text": "1.6 采购主体与合同范围",
                "style": "Heading2",
                "heading": "1.6 采购主体与合同范围",
                "is_heading": True,
                "heading_level": 2,
                "parent_heading": "第一章 项目概述",
            },
            {
                "id": "P0007",
                "text": "该段错误地把采购内容放入项目概述。",
                "style": "Normal",
                "heading": "1.6 采购主体与合同范围",
            },
        ])
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "本项目面向工业园区提供设备预测性维护服务",
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertIn(
            "heading_instance_unmapped",
            {finding["reason"] for finding in findings},
        )

    def test_rejects_unmapped_abstract_heading_in_project_overview(self) -> None:
        records = [dict(record) for record in self.records]
        records.extend([
            {
                "id": "P0008",
                "text": "1.7 价值界面与能力图谱",
                "style": "Heading2",
                "heading": "1.7 价值界面与能力图谱",
                "is_heading": True,
                "heading_level": 2,
                "parent_heading": "第一章 项目概述",
            },
            {
                "id": "P0009",
                "text": "该标题没有说明本节究竟介绍项目、产品还是价值。",
                "style": "Normal",
                "heading": "1.7 价值界面与能力图谱",
            },
        ])
        payload = {
            "candidate_sha256": self.candidate_sha,
            "docx_sha256": self.docx_sha,
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                    "section_role": "project_overview",
                    "parent_heading": "第一章 项目概述",
                    "body_anchor": "本项目面向工业园区提供设备预测性维护服务",
                },
                {
                    "paragraph_id": "P0004",
                    "heading": "采购主体与合同范围",
                    "heading_function": "procurement_contract",
                    "section_role": "business_model",
                    "parent_heading": "第六章 商业模式",
                    "body_anchor": "园区运营方按年度服务合同采购",
                },
            ],
        }

        findings = heading_content_alignment_findings(
            records, payload, self.candidate_sha, self.docx_sha
        )

        self.assertIn(
            "heading_instance_unmapped",
            {finding["reason"] for finding in findings},
        )


class NonExemptibleHeadingGateTest(unittest.TestCase):
    def test_heading_hard_failures_cannot_be_waived_by_generic_reason(self) -> None:
        findings = [
            {
                "kind": "frontstage_heading_terminology",
                "paragraph": "P0001",
                "matched_term": "购买对象",
            },
            {
                "kind": "heading_content_alignment",
                "reason": "parent_heading_mismatch",
                "row": 1,
            },
        ]
        exceptions = {
            "exceptions": [
                {
                    "key": "frontstage_heading_terminology:P0001:购买对象",
                    "reason": "客户要求保留该标题",
                },
                {
                    "key": "heading_content_alignment:parent_heading_mismatch:1",
                    "reason": "客户要求保留该标题",
                },
            ]
        }

        unresolved, invalid = apply_exceptions(findings, exceptions)

        self.assertEqual(findings, unresolved)
        self.assertEqual([], invalid)


class TerminologyReviewBindingTest(unittest.TestCase):
    def test_project_basic_information_table_caption_counts_as_positioning(self) -> None:
        self.assertEqual(
            "project_positioning",
            detected_opening_role(
                "表1-1 项目基本情况", "project_positioning", []
            ),
        )

    def test_other_professional_review_is_not_reclassified_by_keyword_heuristics(self) -> None:
        candidate_sha = "a" * 64
        docx_sha = "b" * 64
        opening = (
            "港口建设正从单一工程数字化向建设、生产、运营和服务协同发展，"
            "连续出台的政策为项目提供稳定环境。"
        )
        review_data = {
            "status": "PASS",
            "reviewer": "independent-language-reviewer",
            "reviewed_at": "2026-08-24T12:00:00+08:00",
            "scope": "directory_and_section_openings_only",
            "backstage_materials_withheld": True,
            "candidate_sha256": candidate_sha,
            "docx_sha256": docx_sha,
            "feedback_revision": 3,
            "reviewed_heading_instances": [
                {
                    "paragraph_id": "P0001",
                    "heading": "政策与产业发展方向",
                    "expected_role": "other_professional",
                    "detected_role": "other_professional",
                    "opening_excerpt": opening,
                    "status": "PASS",
                }
            ],
        }
        records = [
            {
                "id": "P0001",
                "text": "2.1 政策与产业发展方向",
                "heading": "2.1 政策与产业发展方向",
                "is_heading": True,
                "heading_level": 2,
                "container": "body",
            },
            {
                "id": "P0002",
                "text": opening,
                "heading": "2.1 政策与产业发展方向",
                "is_heading": False,
                "container": "body",
            },
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            review_artifact = Path(temp_dir) / "terminology-review.json"
            review_artifact.write_text(
                json.dumps(review_data, ensure_ascii=False), encoding="utf-8"
            )
            payload = {
                "frontstage_heading_map": [
                    {
                        "paragraph_id": "P0001",
                        "heading": "政策与产业发展方向",
                        "heading_function": "other_professional",
                    }
                ],
                "terminology_review": {
                    key: review_data[key]
                    for key in (
                        "status",
                        "reviewer",
                        "reviewed_at",
                        "scope",
                        "backstage_materials_withheld",
                        "candidate_sha256",
                        "docx_sha256",
                        "feedback_revision",
                    )
                },
            }
            payload["terminology_review"].update(
                {
                    "review_artifact_path": str(review_artifact),
                    "review_artifact_sha256": hashlib.sha256(
                        review_artifact.read_bytes()
                    ).hexdigest(),
                }
            )
            self.assertEqual(
                [],
                terminology_review_findings(
                    payload, candidate_sha, docx_sha, 3, records
                ),
            )

    def test_requires_independent_review_bound_to_current_artifacts(self) -> None:
        candidate_sha = "a" * 64
        docx_sha = "b" * 64
        review_artifact = SCRIPT_DIR / "fixtures" / "terminology_review_valid.json"
        review_artifact_sha = hashlib.sha256(review_artifact.read_bytes()).hexdigest()
        reviewed_row = json.loads(review_artifact.read_text("utf-8"))["reviewed_heading_instances"][0]
        self.assertTrue(reviewed_row["opening_excerpt"])
        self.assertEqual(reviewed_row["detected_role"], reviewed_row["expected_role"])
        payload = {
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                }
            ],
            "terminology_review": {
                "status": "PASS",
                "reviewer": "independent-language-reviewer",
                "reviewed_at": "2026-08-24T12:00:00+08:00",
                "scope": "directory_and_section_openings_only",
                "backstage_materials_withheld": True,
                "candidate_sha256": candidate_sha,
                "docx_sha256": docx_sha,
                "feedback_revision": 3,
                "review_artifact_path": str(review_artifact),
                "review_artifact_sha256": review_artifact_sha,
            }
        }
        records = [
            {
                "id": "P0001",
                "text": "1.2 项目定位",
                "heading": "1.2 项目定位",
                "is_heading": True,
                "heading_level": 2,
                "container": "body",
            },
            {
                "id": "P0002",
                "text": "本项目面向工业园区提供设备预测性维护服务。",
                "heading": "1.2 项目定位",
                "is_heading": False,
                "container": "body",
            },
        ]

        self.assertEqual(
            [], terminology_review_findings(payload, candidate_sha, docx_sha, 3, records)
        )
        self.assertEqual(
            "terminology_review_missing",
            terminology_review_findings({}, candidate_sha, docx_sha, 3)[0]["reason"],
        )
        payload["terminology_review"]["review_artifact_sha256"] = "0" * 64
        self.assertIn(
            "terminology_review_artifact_sha_mismatch",
            {
                finding["reason"]
                for finding in terminology_review_findings(
                    payload, candidate_sha, docx_sha, 3, records
                )
            },
        )

    def test_rejects_unrelated_file_even_when_its_sha_is_real(self) -> None:
        unrelated = Path("/etc/hosts")
        unrelated_sha = hashlib.sha256(unrelated.read_bytes()).hexdigest()
        payload = {
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                }
            ],
            "terminology_review": {
                "status": "PASS",
                "reviewer": "claimed-reviewer",
                "reviewed_at": "2026-08-24T12:00:00+08:00",
                "scope": "directory_and_section_openings_only",
                "backstage_materials_withheld": True,
                "candidate_sha256": "a" * 64,
                "docx_sha256": "b" * 64,
                "feedback_revision": 3,
                "review_artifact_path": str(unrelated),
                "review_artifact_sha256": unrelated_sha,
            },
        }
        records = [
            {
                "id": "P0001",
                "text": "1.2 项目定位",
                "heading": "1.2 项目定位",
                "is_heading": True,
                "heading_level": 2,
                "container": "body",
            },
            {
                "id": "P0002",
                "text": "本项目面向工业园区提供设备预测性维护服务。",
                "heading": "1.2 项目定位",
                "is_heading": False,
                "container": "body",
            },
        ]

        self.assertIn(
            "terminology_review_artifact_invalid",
            {
                finding["reason"]
                for finding in terminology_review_findings(
                    payload, "a" * 64, "b" * 64, 3, records
                )
            },
        )

    def test_rejects_review_excerpt_that_is_not_the_real_section_opening(self) -> None:
        review_artifact = SCRIPT_DIR / "fixtures" / "terminology_review_forged_opening.json"
        review_artifact_sha = hashlib.sha256(review_artifact.read_bytes()).hexdigest()
        payload = {
            "frontstage_heading_map": [
                {
                    "paragraph_id": "P0001",
                    "heading": "项目定位",
                    "heading_function": "project_positioning",
                }
            ],
            "terminology_review": {
                "status": "PASS",
                "reviewer": "independent-language-reviewer",
                "reviewed_at": "2026-08-24T12:00:00+08:00",
                "scope": "directory_and_section_openings_only",
                "backstage_materials_withheld": True,
                "candidate_sha256": "a" * 64,
                "docx_sha256": "b" * 64,
                "feedback_revision": 3,
                "review_artifact_path": str(review_artifact),
                "review_artifact_sha256": review_artifact_sha,
            },
        }
        records = [
            {
                "id": "P0001",
                "text": "1.2 项目定位",
                "heading": "1.2 项目定位",
                "is_heading": True,
                "heading_level": 2,
                "container": "body",
            },
            {
                "id": "P0002",
                "text": "港口业主购买的是一套投建运服务。本项目面向港口配套工程提供数字化管理。",
                "heading": "1.2 项目定位",
                "is_heading": False,
                "container": "body",
            },
        ]

        self.assertIn(
            "terminology_review_opening_mismatch",
            {
                finding["reason"]
                for finding in terminology_review_findings(
                    payload, "a" * 64, "b" * 64, 3, records
                )
            },
        )


class ArtifactDocumentTypeTest(unittest.TestCase):
    def test_infers_business_plan_from_visible_title_even_if_release_omits_it(self) -> None:
        records = [
            {
                "id": "P0001",
                "text": "工业设备预测性维护项目商业计划书",
                "style": "Title",
                "heading": "<front-matter>",
            }
        ]

        self.assertEqual(
            "business_plan",
            infer_artifact_document_type({}, records, "候选稿.docx"),
        )

    def test_cover_document_type_has_priority_over_body_section_terms(self) -> None:
        records = [
            {
                "id": "P0001",
                "text": "港口智慧工地项目商业计划书",
                "style": "Title",
                "heading": "<front-matter>",
            },
            {
                "id": "P0002",
                "text": "实施方案",
                "style": "Heading1",
                "heading": "实施方案",
            },
        ]

        self.assertEqual(
            "business_plan",
            infer_artifact_document_type(
                {"document_title": "港口智慧工地项目商业计划书"},
                records,
                "港口智慧工地项目商业计划书.docx",
            ),
        )

    def test_unmarked_document_type_is_unknown_not_silently_skipped(self) -> None:
        records = [{"id": "P0001", "text": "项目材料", "style": "Title"}]
        self.assertEqual(
            "unknown", infer_artifact_document_type({}, records, "候选稿.docx")
        )

    def test_same_anchor_value_cannot_claim_two_categories(self) -> None:
        anchors = valid_opening_semantic_anchors([
            {"value": "港口业主", "category": "service_object"},
            {"value": "港口业主", "category": "industry_object"},
        ])
        self.assertEqual(1, len(anchors))

    def test_plain_numbered_normal_paragraph_is_recognized_as_heading(self) -> None:
        self.assertEqual(2, inferred_heading_level("1.2 项目定位与购买对象"))
        self.assertEqual(2, inferred_heading_level("1.2项目定位与购买对象"))
        self.assertEqual(2, inferred_heading_level("1．2 项目定位与购买对象"))

    def test_normal_style_word_auto_numbering_is_recognized_for_sensitive_label(self) -> None:
        paragraph = ET.fromstring(
            '<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:pPr><w:numPr><w:ilvl w:val="1"/><w:numId w:val="3"/></w:numPr></w:pPr>'
            '<w:r><w:t>项目定位与购买对象</w:t></w:r></w:p>'
        )

        self.assertEqual(
            2,
            automatic_number_heading_level(paragraph, "项目定位与购买对象"),
        )
        abstract_paragraph = ET.fromstring(
            '<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:pPr><w:numPr><w:ilvl w:val="1"/><w:numId w:val="3"/></w:numPr></w:pPr>'
            '<w:r><w:t>价值界面与能力图谱</w:t></w:r></w:p>'
        )
        self.assertEqual(
            2,
            automatic_number_heading_level(abstract_paragraph, "价值界面与能力图谱"),
        )

    def test_nested_sdt_and_table_paragraphs_are_extracted(self) -> None:
        root = ET.fromstring(
            '<w:body xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:sdt><w:sdtContent><w:p><w:r><w:t>目录：项目定位与购买对象</w:t></w:r></w:p></w:sdtContent></w:sdt>'
            '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>表1-2 核心方案与交付结构</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
            '</w:body>'
        )

        extracted = [
            (paragraph_text(node), container)
            for node, container in iter_paragraph_nodes(root)
        ]

        self.assertEqual(
            [
                ("目录：项目定位与购买对象", "sdt"),
                ("表1-2 核心方案与交付结构", "table"),
            ],
            extracted,
        )


class FeasibilityPositiveArtifactBindingTest(unittest.TestCase):
    def release_payload(self, candidate_sha: str, docx_sha: str, pdf_sha: str) -> dict:
        review = {"status": "PASS", "feedback_revision": 2, "docx_sha256": docx_sha}
        return {
            "document_type": "feasibility_study",
            "current_feedback_revision": 2,
            "candidate_sha256": candidate_sha,
            "docx_sha256": docx_sha,
            "wps_pdf_sha256": pdf_sha,
            "candidate_feedback_revision": 2,
            "docx_feedback_revision": 2,
            "wps_feedback_revision": 2,
            "wps_native_page_count": 1,
            "rendered_page_numbers": [1],
            "reviewed_page_range": "1-1",
            "all_pages_reviewed": True,
            "wps_full_pages_rechecked_from_zero": True,
            "reviews": {
                "language": dict(review),
                "fact_finance": dict(review),
                "decision": dict(review),
                "wps_visual": dict(review),
            },
        }

    def validator_reports(self, candidate_sha: str, docx_sha: str, visual_count: int) -> dict:
        return {
            "hard_rules": {"status": "PASS"},
            "positive_argumentation": {
                "status": "PASS",
                "candidate": {"sha256": candidate_sha},
                "feedback_revision": 2,
                "visual_artifact_count": visual_count,
            },
            "word_layout": {
                "status": "PASS",
                "release_eligible": True,
                "docx": {"docx_sha256": docx_sha, "format_profile_id": "FS_USER_FORMAT_20260923_V3"},
                "wps": {"status": "PASS", "evidence_sha256": "e" * 64, "wps_export_receipt": {"status": "PASS"}},
            },
            "corpus_leakage": {"status": "PASS", "candidate_sha256": candidate_sha},
            "financial_template": {"status": "PASS"},
        }

    def test_visual_manifest_underreport_is_blocked_by_final_docx_media_count(self) -> None:
        candidate_sha = "a" * 64
        docx_sha = "b" * 64
        pdf_sha = "c" * 64
        findings = release_findings(
            self.release_payload(candidate_sha, docx_sha, pdf_sha),
            candidate_sha,
            docx_sha,
            pdf_sha,
            1,
            2,
            self.validator_reports(candidate_sha, docx_sha, visual_count=1),
            "feasibility_study",
        )
        self.assertIn(
            "feasibility_positive_argumentation_visual_count_mismatch",
            {finding.get("reason") for finding in findings},
        )

    def test_visual_manifest_count_equal_to_docx_media_passes_binding(self) -> None:
        candidate_sha = "a" * 64
        docx_sha = "b" * 64
        pdf_sha = "c" * 64
        findings = release_findings(
            self.release_payload(candidate_sha, docx_sha, pdf_sha),
            candidate_sha,
            docx_sha,
            pdf_sha,
            1,
            2,
            self.validator_reports(candidate_sha, docx_sha, visual_count=2),
            "feasibility_study",
        )
        self.assertNotIn(
            "feasibility_positive_argumentation_visual_count_mismatch",
            {finding.get("reason") for finding in findings},
        )


class FormalEngineeringMasterIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def docx(self, *, body: str | None = None, color: str | None = None) -> Path:
        from test_validate_formal_engineering_format import fixture, prop, NS
        parts = fixture()
        paragraph = parts["word/document.xml"].findall("w:body/w:p", NS)[5]
        if body is not None:
            paragraph.find("w:r/w:t", NS).text = body
        if color:
            prop(paragraph.find("w:r", NS), "color", {"val": color})
        path = self.root / "工程质量优化方案.docx"
        with zipfile.ZipFile(path, "w") as package:
            for name, root in parts.items():
                package.writestr(name, ET.tostring(root, encoding="utf-8", xml_declaration=True))
        return path

    def current_review(self, path: Path) -> dict:
        # Synthetic interface fixture, not a statement that a real review occurred.
        companion = master_validator.load_companion("validate_formal_engineering_copy")
        report = companion.validate(path)
        review = copy.deepcopy(report["review_template"])
        review["author_id"] = "synthetic-fixture-author"
        review["reviewer"] = {"id": "independent-reviewer", "run_id": "synthetic-review-run", "independent": True, "is_author": False}
        record = next(p for p in report["paragraphs"] if "根区" in p["text"])
        paragraphs = {p["paragraph_id"]: p for p in report["paragraphs"]}
        for key in companion.OVERALL_KEYS:
            judgments = []
            for chapter in report["chapter_inventory"]:
                item = paragraphs[chapter["content_paragraphs"][0]]
                judgments.append({
                    "chapter_id": chapter["chapter_id"], "status": "PASS", "topics": ["engineering"],
                    "observation": item["text"],
                    "rationale": "该合成工程输入提出拟议处置动作并保留专业复核条件，本夹具只验证审阅记录的绑定。",
                    "anchors": [{"paragraph_id": item["paragraph_id"], "quote": item["text"]}],
                    "source_state": "proposal", "limitation": "合成测试未证明工程技术或独立阅读实际成立。",
                })
            review["overall"][key] = {
                "status": "PASS", "rationale": "该项以当前工程输入与拟议实施安排构造合成审阅接口，不用于现实工程批准。",
                "anchors": [{"paragraph_id": record["paragraph_id"], "quote": record["text"]}],
                "chapter_judgments": judgments,
            }
        return review

    def check(self, path: Path, review=None, release=None, historical=False):
        return formal_engineering_findings(
            path, extract_docx(path), release or {"document_title": "工程质量优化方案"},
            "implementation_plan", review, historical_review=historical,
        )

    def test_real_docx_with_zero_hits_still_needs_independent_review(self):
        findings, report = self.check(self.docx())
        self.assertTrue(report["applicability"]["applicable"])
        self.assertEqual(report["copy"]["signal_count"], 0)
        self.assertEqual(report["copy"]["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertIn("formal_engineering_copy", {f["kind"] for f in findings})

    def test_legacy_review_only_passes_explicit_historical_mode(self):
        path = self.docx()
        review = self.current_review(path)
        review.pop("review_contract")
        review.pop("author_id")
        review["reviewer"].pop("run_id")
        for item in review["overall"].values():
            item.pop("chapter_judgments")
        findings, report = self.check(path, review)
        self.assertTrue(findings)
        self.assertNotEqual(report["copy"]["status"], "PASS")
        findings, report = self.check(path, review, historical=True)
        self.assertEqual(findings, [])
        self.assertEqual(report["copy"]["status"], "PASS")
        self.assertTrue(report["copy"]["review_validation"]["legacy_review"])

    def test_valid_real_docx_with_current_independent_review_passes_two_gates(self):
        path = self.docx()
        findings, report = self.check(path, self.current_review(path))
        self.assertEqual(findings, [])
        self.assertEqual(report["copy"]["status"], "PASS")
        self.assertEqual(report["format"]["status"], "FORMAT_STRUCTURE_PASS")

    def test_old_pass_reports_do_not_replace_actual_bad_prose(self):
        path = self.docx(body="根据客户提供的资料，根区问题不能直接认定。")
        release = {"document_title": "工程质量优化方案", "formal_engineering_copy": {"status": "PASS"}, "formal_engineering_format": {"status": "FORMAT_STRUCTURE_PASS"}, "reviews": {"language": {"status": "PASS"}}}
        findings, report = self.check(path, self.current_review(path), release)
        self.assertEqual(report["copy"]["status"], "REVISE")
        self.assertTrue(report["copy"]["unclosed_signal_ids"])
        exceptions = {"exceptions": [{"key": allowed_key(f), "reason": "旧版已经通过完整检查所以本次保留无需修改"} for f in findings]}
        unresolved, _ = apply_exceptions(findings, exceptions)
        self.assertEqual(unresolved, findings)

    def test_colored_docx_cannot_use_old_format_pass_or_exception(self):
        path = self.docx(color="164A38")
        findings, report = self.check(path, self.current_review(path), {"document_title": "工程质量优化方案", "format_report": {"status": "PASS"}})
        self.assertEqual(report["copy"]["status"], "PASS")
        self.assertIn("TEXT_COLOR", {i["code"] for i in report["format"]["issues"]})
        exceptions = {"exceptions": [{"key": allowed_key(f), "reason": "保留原先模板的颜色，原生预览已经看过没有问题"} for f in findings]}
        self.assertTrue(apply_exceptions(findings, exceptions)[0])

    def test_changed_docx_invalidates_review_despite_same_project_identity(self):
        path = self.docx()
        review = self.current_review(path)
        path = self.docx(body="建设单位组织根区土层检查，施工单位按检查结果调整种植土。")
        findings, report = self.check(path, review)
        self.assertEqual(report["copy"]["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertTrue(any("sha256" in error for error in report["copy"]["review_validation"]["errors"]))
        self.assertTrue(findings)

    def test_profile_mismatch_in_review_blocks_good_docx(self):
        path = self.docx()
        review = self.current_review(path)
        review["applicable_profile"] = "business_plan"
        findings, report = self.check(path, review)
        self.assertTrue(findings)
        self.assertEqual(report["copy"]["status"], "NEEDS_INDEPENDENT_REVIEW")

    def test_engineering_routing_and_nonengineering_isolation(self):
        self.assertTrue(formal_engineering_applicability("feasibility_study", {}, [])['applicable'])
        self.assertTrue(formal_engineering_applicability("implementation_plan", {"writing_register": "formal_engineering"}, [])['applicable'])
        self.assertTrue(formal_engineering_applicability("implementation_plan", {}, [{"text": "住宅绿化质量缺陷优化方案", "style": "Title"}])['applicable'])
        self.assertFalse(formal_engineering_applicability("business_plan", {"writing_register": "formal_engineering", "document_title": "建筑工程商业计划书"}, [])['applicable'])
        self.assertFalse(formal_engineering_applicability("implementation_plan", {"document_title": "微信群运营实施方案"}, [{"text": "一、渠道建设", "is_heading": True}])['applicable'])
        self.assertEqual(infer_artifact_document_type({}, [{"text": "住宅绿化质量缺陷研究与优化方案", "style": "Title"}], "候选.docx"), "implementation_plan")

    def test_every_formal_engineering_kind_is_non_exemptible(self):
        findings = [{"kind": kind, "reason": "actual current artifact failed"} for kind in ["formal_engineering_copy", "formal_engineering_format", "formal_engineering_copy_binding", "formal_engineering_format_binding", "formal_engineering_profile_binding", "formal_engineering_artifact_binding"]]
        exceptions = {"exceptions": [{"key": allowed_key(item), "reason": "已经客户认可，所以保留这个问题并给予特殊放行"} for item in findings]}
        self.assertEqual(apply_exceptions(findings, exceptions)[0], findings)

    def test_old_fs_profiles_only_allowed_for_explicit_historical_audit(self):
        base = FeasibilityPositiveArtifactBindingTest()
        for profile in ("FS_USER_FORMAT_20260826_V1", "FS_USER_FORMAT_20260904_V2"):
            with self.subTest(profile=profile):
                release = base.release_payload("a" * 64, "b" * 64, "c" * 64)
                reports = base.validator_reports("a" * 64, "b" * 64, 0)
                reports["word_layout"]["docx"]["format_profile_id"] = profile
                current = release_findings(release, "a" * 64, "b" * 64, "c" * 64, 1, 0, reports, "feasibility_study")
                self.assertTrue(any(f["kind"] == "formal_engineering_profile_binding" for f in current))
                historical = release_findings(release, "a" * 64, "b" * 64, "c" * 64, 1, 0, reports, "feasibility_study", historical_review=True)
                self.assertFalse(any(f["kind"] == "formal_engineering_profile_binding" for f in historical))
                release["historical_artifact_review"] = True
                declared = release_findings(release, "a" * 64, "b" * 64, "c" * 64, 1, 0, reports, "feasibility_study")
                self.assertFalse(any(f["kind"] == "formal_engineering_profile_binding" for f in declared))

    def test_v3_requirement_has_no_project_feedback_revision_date_proxy(self):
        base = FeasibilityPositiveArtifactBindingTest()
        for revision in (0, 3, 4, 19):
            release = base.release_payload("a" * 64, "b" * 64, "c" * 64)
            release["current_feedback_revision"] = revision
            reports = base.validator_reports("a" * 64, "b" * 64, 0)
            findings = release_findings(release, "a" * 64, "b" * 64, "c" * 64, 1, 0, reports, "feasibility_study")
            self.assertFalse(any(f["kind"] == "formal_engineering_profile_binding" for f in findings))

    def test_main_historical_success_is_never_new_file_release(self):
        path = self.docx()
        review = self.current_review(path)
        review_path = self.root / "review.json"
        review_path.write_text(json.dumps(review, ensure_ascii=False), "utf-8")
        candidate = self.root / "工程质量优化方案.md"
        candidate.write_text("# 工程质量优化方案\n\n项目根区需要进行土层复核。", "utf-8")
        pdf = self.root / "render.pdf"
        pdf.write_bytes(b"test PDF transport; extraction mocked in this integration test")
        docx_sha = hashlib.sha256(path.read_bytes()).hexdigest()
        release = FeasibilityPositiveArtifactBindingTest().release_payload(hashlib.sha256(candidate.read_bytes()).hexdigest(), docx_sha, hashlib.sha256(pdf.read_bytes()).hexdigest())
        release.update(document_type="implementation_plan", document_title="工程质量优化方案", historical_artifact_review=True)
        release_path = self.root / "release.json"
        release_path.write_text(json.dumps(release), "utf-8")
        ownership = self.root / "ownership.json"; ownership.write_text("{}", "utf-8")
        reference = self.root / "reference.json"; reference.write_text("{}", "utf-8")
        exceptions = self.root / "exceptions.json"; exceptions.write_text("{}", "utf-8")
        argv = ["validator", "--docx", str(path), "--candidate", str(candidate), "--wps-pdf", str(pdf), "--ownership-json", str(ownership), "--reference-json", str(reference), "--release-state-json", str(release_path), "--exceptions-json", str(exceptions), "--document-type", "implementation_plan", "--formal-engineering-review-json", str(review_path)]
        page = {"page": 1, "text": "工程质量优化方案", "lines": ["工程质量优化方案"], "nonspace": 500, "landscape": False}
        stream = io.StringIO()
        with patch.object(sys, "argv", argv), patch.object(master_validator, "extract_pdf", return_value=[page]), contextlib.redirect_stdout(stream), self.assertRaises(SystemExit) as exited:
            master_validator.main()
        report = json.loads(stream.getvalue())
        self.assertEqual(exited.exception.code, 0, report)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["audit_mode"], "historical_artifact_review")
        self.assertFalse(report["release_eligible"])


class TextLayoutAndProjectProposalTest(unittest.TestCase):
    """2026-10-18 user feedback: ### residue, inline formula symbols, prose basis, proposal routing."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def docx(self, paragraphs: list[tuple[str, str]]) -> Path:
        w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        body = "".join(
            f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>'
            if style else f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"
            for style, text in paragraphs
        )
        styles = (
            f'<w:styles xmlns:w="{w}">'
            '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/></w:style>'
            '<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/></w:style>'
            "</w:styles>"
        )
        path = self.root / "候选项目建议书.docx"
        with zipfile.ZipFile(path, "w") as package:
            package.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>')
            package.writestr("word/styles.xml", styles)
        return path

    def test_project_proposal_is_routed_and_uses_formal_engineering(self) -> None:
        records = [{"text": "红河州弥勒市排水管网建设工程项目建议书", "style": "Title"}]
        self.assertEqual("project_proposal", infer_artifact_document_type({}, records, "候选.docx"))
        self.assertTrue(formal_engineering_applicability("project_proposal", {}, [])["applicable"])

    def test_markdown_residue_and_inline_layout_are_reported(self) -> None:
        path = self.docx([
            ("Heading2", "1.2 编制依据"),
            ("", "政府投资项目管理方面，主要依据《政府投资条例》（国务院令第712号）、《云南省政府投资管理办法》（云政规〔2020〕3号）。"),
            ("Heading2", "3.4 设计流量"),
            ("", "式中：Q 为设计流量，单位为升每秒；ψ 为径流系数。"),
            ("", "资金需求集中。### 4.6.3 指标合理性判断"),
        ])
        rules = {item["rule_id"] for item in master_validator.text_layout_findings(path)}
        self.assertEqual({"BASIS_ITEMS_INLINE", "FORMULA_SYMBOLS_INLINE", "MARKDOWN_RESIDUE"}, rules)

    def test_clean_list_layout_passes(self) -> None:
        path = self.docx([
            ("Heading2", "1.2 编制依据"),
            ("Heading3", "1.2.1 法律法规与政策文件"),
            ("", "（1）《政府投资条例》（中华人民共和国国务院令第712号）；"),
            ("", "（2）《云南省政府投资管理办法》（云政规〔2020〕3号）。"),
            ("Heading2", "3.4 设计流量"),
            ("", "设计流量按推理公式计算："),
            ("", "Q = ψ × q × F"),
            ("", "式中："),
            ("", "Q——设计流量，L/s；"),
            ("", "ψ——径流系数。"),
        ])
        self.assertEqual([], master_validator.text_layout_findings(path))

    def test_markdown_residue_cannot_be_waived(self) -> None:
        finding = {"kind": "text_layout", "rule_id": "MARKDOWN_RESIDUE", "paragraph": "P0005", "text": "### 4.6.3"}
        exceptions = {"exceptions": [{"key": allowed_key(finding), "reason": "客户已经认可当前版面，予以保留"}]}
        self.assertEqual([finding], apply_exceptions([finding], exceptions)[0])


class FeedbackSkillWritebackTest(unittest.TestCase):
    """MRC §8 item 8 (2026-11-03): feedback rounds must leave a Skill write-back candidate list."""

    def test_feedback_without_candidates_fails(self) -> None:
        findings = skill_writeback_findings({}, 2)
        self.assertEqual(["FEEDBACK_SKILL_WRITEBACK_FIT_FAIL"], [f["reason"] for f in findings])

    def test_no_feedback_needs_no_candidates(self) -> None:
        self.assertEqual([], skill_writeback_findings({}, 0))

    def test_complete_candidates_pass(self) -> None:
        item = {"user_quote": "不要占用我的桌面", "proposed_rule_id": "OFF-R27", "target_files": ["runtime-portability.md"],
                "negative_example": "打开 WPS 界面导出", "positive_example": "后台渲染并标审阅稿"}
        self.assertEqual([], skill_writeback_findings({"skill_writeback_candidates": [item]}, 1))
        broken = dict(item, negative_example="")
        self.assertTrue(skill_writeback_findings({"skill_writeback_candidates": [broken]}, 1))

    def test_reasoned_waiver_passes_short_waiver_fails(self) -> None:
        self.assertEqual([], skill_writeback_findings({"skill_writeback_not_needed_reason": "本轮反馈只涉及该客户的项目名称和地址，不需要改共享规则"}, 1))
        self.assertTrue(skill_writeback_findings({"skill_writeback_not_needed_reason": "不需要"}, 1))

if __name__ == "__main__":
    unittest.main()
