#!/usr/bin/env python3
"""Behavioral tests with actual Markdown/DOCX inputs and CLI output."""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("formal_engineering_validator", HERE / "validate_formal_engineering_copy.py")
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

POSITIVE = """# 一、质量改进方案

建设单位组织施工单位逐地块检查根区土壤、灌溉供水和排水条件。检测结果用于确定换土范围和灌溉调整方案。施工单位提交书面整改方案，经专业审核后实施。

排水不畅地块沿低点增设排水设施。浇灌不均地块调整喷头布置，经检查不合格的苗木重新选配。措施实施后记录苗木长势和积水消退情况。

建议将养护期设为三年，将成活率不低于98%列为养护考核目标。草坪参考价格约为每平方米35元，费用按实际补植面积测算。
"""


class FormalEngineeringCopyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def md(self, text: str, name: str = "input.md") -> Path:
        path = self.root / name
        path.write_text(text, "utf-8")
        return path

    def review(self, report: dict) -> dict:
        review = copy.deepcopy(report["review_template"])
        review["author_id"] = "fixture-author"
        review["reviewer"] = {"id": "independent-language-reviewer", "run_id": "fixture-review-run", "independent": True, "is_author": False}
        anchor = next((p for p in report["paragraphs"] if p["kind"] == "body"), report["paragraphs"][0])
        for key in MODULE.OVERALL_KEYS:
            review["overall"][key] = {
                "status": "PASS",
                "rationale": "已核对当前全文，该项判断与项目事实及实施内容对应，正文保留准确的事实状态和边界。",
                "anchors": [{"paragraph_id": anchor["paragraph_id"], "quote": anchor["text"]}],
                "chapter_judgments": [],
            }
            for chapter in report["chapter_inventory"]:
                content = next(p for p in report["paragraphs"] if p["paragraph_id"] == chapter["content_paragraphs"][0])
                review["overall"][key]["chapter_judgments"].append({
                    "chapter_id": chapter["chapter_id"], "status": "PASS", "topics": ["engineering"],
                    "observation": content["text"], "rationale": "方案把排水问题、处置措施与专业复核联系起来，实施安排保留拟议状态。",
                    "anchors": [{"paragraph_id": content["paragraph_id"], "quote": content["text"]}],
                    "source_state": "proposal", "limitation": "本测试仅核验拟议方案的审阅记录结构，不作为工程事实证据。",
                })
        return review

    def dispositions(self, report: dict, review: dict, exception: str, source: str = "") -> None:
        review["signal_dispositions"] = [{
            "signal_id": s["signal_id"], "action": "retain_exception", "exception_type": exception,
            "anchor": {"paragraph_id": s["paragraph_id"], "quote": s["text"]},
            "rationale": "该表述保留了项目已有技术记录中的准确状态或计量边界，改成肯定结果将改变原意。",
            "observation": s["text"], "source_state": "documented",
            "source_references": [{"source_id": "fictional-test-record", "locator": "fixture paragraph"}],
            "source_reference": source,
        } for s in report["signals"]]

    def test_positive_numeric_floor_target_approximate_price_need_independent_review(self) -> None:
        report = MODULE.validate(self.md(POSITIVE))
        self.assertEqual(report["signals"], [])
        self.assertEqual(report["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertFalse(report["release_eligible"])

    def test_full_current_independent_review_can_pass_language_only(self) -> None:
        path = self.md(POSITIVE)
        report = MODULE.validate(path)
        result = MODULE.validate(path, self.review(report))
        self.assertEqual(result["status"], "PASS")
        self.assertFalse(result["release_eligible"])

    def test_anonymized_previous_real_errors_are_candidates(self) -> None:
        path = self.md("""# 一、问题分析

保留改造前后时间界限。

不能将同一条问题同时计入两期。

据现有材料，未定位为土壤检测结果。

主要原因是：施工环节控制不严。

本章将说明整改方案。

这并非补种问题，而是配置问题。
""")
        report = MODULE.validate(path)
        ids = {s["rule_id"] for s in report["signals"]}
        self.assertTrue({"AUTHOR_PROCESS_EXPLANATION", "AUTHOR_SOURCE_COMMENTARY", "NEGATIVE_OR_PROHIBITIVE_FORM", "INLINE_LABEL_COLON", "AUTHOR_NAVIGATION", "NEGATIVE_CONTRAST"} <= ids)
        self.assertEqual(report["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertTrue(all(s["locator"].startswith("line:") for s in report["signals"]))

    def test_no_blanket_professional_style_exception(self) -> None:
        path = self.md("根据客户提供的资料，原方案中写明所有问题。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "technical_fact")
        for item in review["signal_dispositions"]:
            item["rationale"] = "这是专业文体，可以保留。"
        result = MODULE.validate(path, review)
        self.assertEqual(result["status"], "REVISE")
        self.assertEqual(result["review_validation"]["closed_signal_ids"], [])

    def test_surviving_text_cannot_be_marked_rewritten(self) -> None:
        path = self.md("不能将检查次数作为缺陷数量。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "numerical_boundary")
        review["signal_dispositions"][0]["action"] = "rewritten"
        self.assertEqual(MODULE.validate(path, review)["status"], "REVISE")

    def test_sha_change_rejects_previous_review(self) -> None:
        path = self.md(POSITIVE)
        review = self.review(MODULE.validate(path))
        path.write_text(POSITIVE + "\n建设单位每月检查养护记录。\n", "utf-8")
        result = MODULE.validate(path, review)
        self.assertEqual(result["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertTrue(any("sha256" in e for e in result["review_validation"]["errors"]))

    def test_missing_paragraph_coverage_and_forged_anchor_fail(self) -> None:
        path = self.md(POSITIVE)
        review = self.review(MODULE.validate(path))
        review["scope_paragraphs"].pop()
        review["overall"]["mechanism"]["anchors"][0]["quote"] = "不存在的审批结论"
        result = MODULE.validate(path, review)
        self.assertEqual(result["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertGreaterEqual(len(result["review_validation"]["errors"]), 2)

    def test_author_self_review_is_rejected(self) -> None:
        path = self.md(POSITIVE)
        review = self.review(MODULE.validate(path))
        review["reviewer"]["is_author"] = True
        self.assertEqual(MODULE.validate(path, review)["status"], "NEEDS_INDEPENDENT_REVIEW")

    def test_actual_technical_failure_can_be_reviewed_as_fact(self) -> None:
        path = self.md("现场检查记录表明，排水设备因电机损坏不能启动。施工单位更换电机后进行试运行。")
        report = MODULE.validate(path)
        self.assertEqual(report["status"], "NEEDS_INDEPENDENT_REVIEW")
        review = self.review(report)
        self.dispositions(report, review, "technical_fact")
        self.assertEqual(MODULE.validate(path, review)["status"], "PASS")

    def test_temporal_connector_has_narrow_factual_exception(self) -> None:
        path = self.md("现场运行记录表明，两台排水设备同时启动后供电电压下降。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "technical_fact")
        self.assertEqual(MODULE.validate(path, review)["status"], "PASS")

    def test_different_times_substring_is_not_a_connector_or_an_auto_pass(self) -> None:
        report = MODULE.validate(self.md("堂食、外带和配送可以满足不同时间条件下的用餐需求。"))
        self.assertEqual(report["signals"], [])
        self.assertEqual(report["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertFalse(report["release_eligible"])

    def test_different_times_does_not_hide_a_real_connector_in_the_same_paragraph(self) -> None:
        report = MODULE.validate(self.md("两个工序在不同时间安排，同时统计两组结果。然后汇总。"))
        self.assertEqual([s["match"] for s in report["signals"]], ["同时", "然后"])
        self.assertEqual(report["status"], "NEEDS_INDEPENDENT_REVIEW")

    def test_simultaneous_times_remains_a_review_candidate(self) -> None:
        report = MODULE.validate(self.md("同时间安排两项施工，同时核对供电记录。"))
        self.assertEqual([s["match"] for s in report["signals"]], ["同时", "同时"])

    def test_explicit_spreadsheet_computation_can_be_independently_reviewed(self) -> None:
        for sentence in (
            "电子表同时列示税前、税后及资本金的净现值和静动态回收。",
            "工作簿同时计算项目及资本金现金流，并核对借款本息。",
        ):
            with self.subTest(sentence=sentence):
                path = self.md(sentence)
                report = MODULE.validate(path)
                self.assertEqual(report["status"], "NEEDS_INDEPENDENT_REVIEW")
                self.assertEqual(len(report["signals"]), 1)
                review = self.review(report)
                self.dispositions(report, review, "technical_fact")
                result = MODULE.validate(path, review)
                self.assertEqual(result["status"], "PASS")
                self.assertFalse(result["release_eligible"])

    def test_independent_reviewer_can_request_revision_of_a_bare_spreadsheet_reference(self) -> None:
        path = self.md("项目采用电子表，同时推进方案完善。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "technical_fact")
        review["signal_dispositions"][0].update(action="revise", observation="此句只有表格名称，没有并行计算的对象。", rationale="表格名称没有解释方案完善与计算的关系，需在真实输入中补写。")
        self.assertEqual(MODULE.validate(path, review)["status"], "REVISE")

    def test_independent_judgment_covers_the_actual_sentence_with_the_connector(self) -> None:
        path = self.md("电子表用于预算。同时列示审批安排。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "technical_fact")
        review["signal_dispositions"][0].update(action="revise", observation="审批安排与预算表分属两句，正文没有解释并行关系。", rationale="需改写审批依据及其与预算的对应关系。")
        self.assertEqual(MODULE.validate(path, review)["status"], "REVISE")

    def test_spreadsheet_cue_does_not_waive_promotion_or_author_navigation(self) -> None:
        path = self.md("电子表同时列示现金流，方案必然成功。本章展开实施安排。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "technical_fact")
        self.assertEqual(MODULE.validate(path, review)["status"], "REVISE")

    def test_spreadsheet_computation_still_rejects_an_author_signed_review(self) -> None:
        path = self.md("电子表同时列示税前、税后及资本金现金流。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "technical_fact")
        review["reviewer"]["is_author"] = True
        self.assertEqual(MODULE.validate(path, review)["status"], "REVISE")

    def test_numerical_measurement_boundary_exception(self) -> None:
        path = self.md("成活率统计范围不得包含尚在观察期内的补植苗木，考核目标为98%。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "numerical_boundary")
        self.assertEqual(MODULE.validate(path, review)["status"], "PASS")

    def test_normative_quote_needs_reference_and_quote(self) -> None:
        # Fictional clause, used only as a parser fixture, never as an engineering source.
        path = self.md("> 测试条款原文：“未经检查，不得启动试验设备。”")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "normative_quote", "《测试用虚构规程》第七条")
        self.assertEqual(MODULE.validate(path, review)["status"], "PASS")
        review["signal_dispositions"][0]["source_references"][0]["locator"] = ""
        self.assertEqual(MODULE.validate(path, review)["status"], "REVISE")

    def test_promotion_and_labels_cannot_be_waived(self) -> None:
        path = self.md("核心结论为：技术路线绝对安全，方案必然成功。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "normative_quote", "《测试用虚构规程》第七条")
        self.assertEqual(MODULE.validate(path, review)["status"], "REVISE")

    def test_unrelated_quote_cannot_waive_surrounding_prohibition(self) -> None:
        path = self.md("施工要求为“检验合格”。作者不得增加解释文字。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "normative_quote", "《测试用虚构规程》第七条")
        self.assertEqual(MODULE.validate(path, review)["status"], "REVISE")

    def test_malformed_anchor_is_fail_closed_not_a_crash(self) -> None:
        path = self.md("现场设备不能启动。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "technical_fact")
        review["signal_dispositions"][0]["anchor"] = {"paragraph_id": {}, "quote": 42}
        result = MODULE.validate(path, review)
        self.assertEqual(result["status"], "REVISE")
        self.assertFalse(result["review_validation"]["valid"])

    def test_numbered_heading_and_unqualified_source_name_not_overmatched(self) -> None:
        report = MODULE.validate(self.md("# 一、问题与措施\n\n原方案采用两种植物配置，现状根区排水不畅。方案经专业审核后实施。"))
        self.assertEqual(report["signals"], [])

    def test_markdown_table_and_caption_are_scanned(self) -> None:
        report = MODULE.validate(self.md("| 项目 | 措施 |\n|---|---|\n| 某地块 | 不宜直接补种 |\n\n图1 主要结论：整体效果极为突出"))
        kinds = {s["kind"] for s in report["signals"]}
        self.assertEqual(kinds, {"table_cell", "caption"})

    def test_requirements_and_keypoints_colon_are_general_label_candidates(self) -> None:
        report = MODULE.validate(self.md("本次建议重点落实四项要求：施工单位逐项实施。\n\n现场控制要点如下：完成土层检测后进入补植。"))
        labels = [s for s in report["signals"] if s["rule_id"] == "INLINE_LABEL_COLON"]
        self.assertEqual(len(labels), 2)
        self.assertEqual(report["status"], "NEEDS_INDEPENDENT_REVIEW")

    def test_pure_table_label_and_named_source_note_are_not_narrative_labels(self) -> None:
        report = MODULE.validate(self.md("| 问题： | 措施： |\n|---|---|\n| 根区积水 | 增设排水设施 |\n\n注：统计范围为巡检台账列明的已交付地块，检查日期为8月17日。\n\n原方案中混播草坪参考价格约为每平方米35元，本次调整费用按补植面积测算。"))
        self.assertEqual(report["signals"], [])
        self.assertEqual(report["status"], "NEEDS_INDEPENDENT_REVIEW")
        narrative = MODULE.validate(self.md("| 措施 |\n|---|\n| 主要原因是：施工记录缺失 |"))
        self.assertTrue(any(s["rule_id"] == "INLINE_LABEL_COLON" for s in narrative["signals"]))

    def test_docx_visible_paragraph_table_caption_and_cli(self) -> None:
        path = self.root / "input.docx"
        uri = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        def p(text: str, style: str = "") -> str:
            prop = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
            return f'<w:p>{prop}<w:r><w:t>{escape(text)}</w:t></w:r></w:p>'
        xml = f'<w:document xmlns:w="{uri}"><w:body>{p("一、工程措施", "Heading1")}{p("据现有材料，原方案中的表述需要调整。")}<w:tbl><w:tr><w:tc>{p("不宜直接补种")}</w:tc></w:tr></w:tbl>{p("图1 核心结论：方案绝对安全", "Caption")}</w:body></w:document>'
        styles = f'<w:styles xmlns:w="{uri}"><w:style w:styleId="Heading1"><w:name w:val="heading 1"/></w:style><w:style w:styleId="Caption"><w:name w:val="caption"/></w:style></w:styles>'
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", xml)
            archive.writestr("word/styles.xml", styles)
        out = self.root / "report.json"
        completed = subprocess.run([sys.executable, "-B", str(HERE / "validate_formal_engineering_copy.py"), "--input", str(path), "--out-json", str(out)], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1)
        report = json.loads(completed.stdout)
        self.assertEqual(report, json.loads(out.read_text("utf-8")))
        self.assertEqual(report["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertEqual(len(report["paragraphs"]), 4)
        self.assertEqual({s["kind"] for s in report["signals"]}, {"body", "table_cell", "caption"})

    def test_cli_review_json_success_and_mutated_sha_failure(self) -> None:
        path = self.md(POSITIVE)
        review_path = self.root / "review.json"
        review_path.write_text(json.dumps(self.review(MODULE.validate(path)), ensure_ascii=False), "utf-8")
        command = [sys.executable, "-B", str(HERE / "validate_formal_engineering_copy.py"), "--input", str(path), "--review-json", str(review_path), "--document-type", "implementation_plan"]
        completed = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0)
        self.assertEqual(json.loads(completed.stdout)["status"], "PASS")
        path.write_text(POSITIVE + "\n养护单位每月复查苗木长势。", "utf-8")
        completed = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(json.loads(completed.stdout)["status"], "NEEDS_INDEPENDENT_REVIEW")

    def test_old_five_group_review_is_explicitly_historical_only(self) -> None:
        path = self.md(POSITIVE)
        review = self.review(MODULE.validate(path))
        del review["review_contract"]
        for item in review["overall"].values():
            del item["chapter_judgments"]
        current = MODULE.validate(path, review)
        self.assertEqual(current["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertTrue(any("historical inputs" in e for e in current["review_validation"]["errors"]))
        historical = MODULE.validate(path, review, historical_review=True)
        self.assertEqual(historical["status"], "PASS")
        self.assertTrue(historical["review_validation"]["legacy_review"])
        self.assertFalse(historical["release_eligible"])

    def test_current_contract_author_identity_and_reviewer_run_are_bound(self) -> None:
        path = self.md(POSITIVE)
        base = self.review(MODULE.validate(path))
        for mutate in (
            lambda r: r.update(review_contract="old-version"),
            lambda r: r.update(author_id=r["reviewer"]["id"]),
            lambda r: r["reviewer"].update(run_id=""),
        ):
            review = copy.deepcopy(base)
            mutate(review)
            self.assertEqual(MODULE.validate(path, review)["status"], "NEEDS_INDEPENDENT_REVIEW")

    def test_missing_chapter_is_not_approved_by_five_overall_passes(self) -> None:
        path = self.md(POSITIVE + "\n# 二、投入安排\n\n排水设施投资纳入本次整改预算。\n")
        report = MODULE.validate(path)
        review = self.review(report)
        for item in review["overall"].values():
            item["chapter_judgments"].pop()
        result = MODULE.validate(path, review)
        self.assertEqual(result["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertIn("chapter_judgments must cover every current chapter with content", result["review_validation"]["errors"])

    def test_chapter_anchor_cannot_borrow_another_chapters_sentence(self) -> None:
        path = self.md(POSITIVE + "\n# 二、投入安排\n\n排水设施投资纳入本次整改预算。\n")
        report = MODULE.validate(path)
        review = self.review(report)
        first, second = review["overall"]["mechanism"]["chapter_judgments"]
        second["anchors"] = first["anchors"]
        result = MODULE.validate(path, review)
        self.assertEqual(result["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertTrue(any("claimed chapter's content" in e for e in result["review_validation"]["errors"]))

    def test_source_state_and_reason_presence_are_checked_without_word_count_grading(self) -> None:
        path = self.md(POSITIVE)
        report = MODULE.validate(path)
        review = self.review(report)
        judgment = review["overall"]["mechanism"]["chapter_judgments"][0]
        judgment.update(source_state="documented", source_references=[{"source_id": "现场检测表", "locator": "第 2 项"}], rationale="排水先行。")
        self.assertEqual(MODULE.validate(path, review)["status"], "PASS")
        judgment["source_references"][0]["locator"] = ""
        self.assertEqual(MODULE.validate(path, review)["status"], "NEEDS_INDEPENDENT_REVIEW")
        judgment.update(source_state="unresolved", limitation="接入能力尚待现场复核。", source_references=[])
        self.assertEqual(MODULE.validate(path, review)["status"], "PASS")
        judgment["observation"] = ""
        self.assertEqual(MODULE.validate(path, review)["status"], "NEEDS_INDEPENDENT_REVIEW")

    def test_feasibility_review_covers_real_topics_and_can_record_conditional_findings(self) -> None:
        sections = [
            ("一、概述", "项目拟改造既有厨房，核心容量沿用需求分析的结果。", "overview"),
            ("二、建设必要性", "现有送餐导致午间配送等待，固定供餐场所可缩短交付环节。", "necessity"),
            ("三、建设方案", "高温排水采用耐热管道，管材由设备排水温度决定。", "engineering"),
            ("四、运营方案", "预约订单按餐段排产，厨师工时和配送费用计入相应业务成本。", "operations"),
            ("五、结论", "需求、工程、运营可衔接，项目推进以接入能力和资金落实为条件。", "conclusion"),
        ]
        path = self.md("\n\n".join(f"# {title}\n\n{text}" for title, text, _ in sections))
        report = MODULE.validate(path, document_type="feasibility_study")
        review = self.review(report)
        for item in review["overall"].values():
            for judgment, (_, _, topic) in zip(item["chapter_judgments"], sections):
                judgment["topics"] = [topic]
        self.assertEqual(MODULE.validate(path, review, "feasibility_study")["status"], "PASS")
        for item in review["overall"].values():
            item["chapter_judgments"][-1]["topics"] = ["other"]
        result = MODULE.validate(path, review, "feasibility_study")
        self.assertEqual(result["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertTrue(any("conclusion" in e for e in result["review_validation"]["errors"]))

    def test_heading_level_preserves_chapter_spans_across_subsections(self) -> None:
        path = self.md("# 报告\n\n## 1 建设方案\n\n### 1.1 排水\n\n高温排水采用耐热管道。\n\n## 2 实施安排\n\n施工单位完成接口复核后安装。")
        report = MODULE.validate(path)
        self.assertEqual([c["title"] for c in report["chapter_inventory"]], ["1 建设方案", "2 实施安排"])
        self.assertEqual(MODULE.validate(path, self.review(report))["status"], "PASS")

    def test_wording_candidate_can_be_retained_on_a_specific_independent_judgment(self) -> None:
        path = self.md("历史比选表把旧方案标记为“绝对安全”，当前评价采用实测耐压记录。")
        report = MODULE.validate(path)
        review = self.review(report)
        self.dispositions(report, review, "technical_fact")
        review["signal_dispositions"][0].update(
            action="retain_reasoned", observation="绝对安全是历史比选表的原标签；正文把现行判断依据写为实测耐压。",
            rationale="引用标签说明旧判断的来源，没有宣称现方案绝对安全，保留便于核对判断变化。",
        )
        result = MODULE.validate(path, review)
        self.assertEqual(result["status"], "PASS")
        self.assertFalse(result["release_eligible"])
        review["signal_dispositions"][0]["observation"] = ""
        self.assertEqual(MODULE.validate(path, review)["status"], "REVISE")

    def test_malformed_source_state_fails_without_crashing(self) -> None:
        path = self.md(POSITIVE)
        review = self.review(MODULE.validate(path))
        review["overall"]["mechanism"]["chapter_judgments"][0]["source_state"] = {}
        result = MODULE.validate(path, review)
        self.assertEqual(result["status"], "NEEDS_INDEPENDENT_REVIEW")
        self.assertFalse(result["review_validation"]["valid"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
