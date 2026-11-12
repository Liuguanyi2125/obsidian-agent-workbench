#!/usr/bin/env python3
"""Client clean-copy lexical rules added 2026-11-03 (checklist items 5, 12 and 22)."""
from __future__ import annotations

import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("beiming_client_clean_tests", HERE / "validate_client_clean_copy.py")
clean = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = clean
spec.loader.exec_module(clean)
SAFE = "# 某产业园配套工程可行性研究报告\n\n项目建设标准厂房和配套道路，形成年产能力。\n"


def report(text: str, document_type: str = "feasibility_study", **kwargs):
    return clean.validate_text(text, source="<test>", source_bytes=text.encode(), project_terms=(), document_type=document_type, **kwargs)


def rule_ids(result) -> set[str]:
    return {m["rule_id"] for check in result["hard_checks"].values() for m in check["matches"]}


class CleanCopyTests(unittest.TestCase):
    def test_existing_self_test_still_passes(self):
        self.assertEqual(clean.run_self_test()["self_test"], "PASS")

    def test_author_process_terms_fail(self):
        cases = {
            "初稿": "下表用于初稿方案比较。",
            "本轮确认": "设备数量按本轮确认结果列示。",
            "原报告": "原报告中的建设规模保持不变。",
            "暂按": "贷款利率暂按4.2%计，待客户确认。",
            "倒推": "单价由目标收益倒推得出。",
            "根据客户": "根据客户资料，年销售额为1200万元。",
            "客户口述": "该数据来自客户口述。",
            "沟通记录": "据沟通记录，设备已订购。",
            "同一工作簿": "上述指标由同一工作簿提取。",
            "上限算例": "以下仅为上限算例。",
        }
        for name, sentence in cases.items():
            with self.subTest(name=name):
                result = report(SAFE + sentence + "\n")
                # 1.13.0: 初稿/本轮/根据客户/客户口述/沟通记录 moved to PROGRESS_TERM_IN_REPORT (still FAIL in reports).
                self.assertTrue({"AUTHOR_PROCESS_TERM", "PROGRESS_TERM_IN_REPORT"} & rule_ids(result), rule_ids(result))
                self.assertEqual(result["decision"]["status"], "FAIL")

    def test_material_requests_fail_in_reports_but_pass_in_client_requests(self):
        # R22 impact audit M1: asking for materials is normal in a liaison message or fillable form.
        for sentence in ("请提供营业执照复印件。", "需客户提供近三年财务报表。", "需提供项目备案文件。",
                         "请您提供营业执照复印件。", "需您方提供近三年报表。"):
            with self.subTest(sentence=sentence):
                in_report = report(SAFE + sentence + "\n")
                self.assertIn("MATERIAL_REQUEST_IN_REPORT", rule_ids(in_report))
                self.assertEqual(in_report["decision"]["status"], "FAIL")
                in_request = report(SAFE + sentence + "\n", document_type="client_request")
                self.assertEqual(in_request["decision"]["status"], "PASS", rule_ids(in_request))
        # Other drafting traces stay blocked in client requests.
        self.assertIn("PROGRESS_TERM_IN_REPORT", rule_ids(report(SAFE + "该数据来自客户口述。\n", document_type="client_request")))
        self.assertIn("AUTHOR_PROCESS_TERM", rule_ids(report(SAFE + "单价由目标收益倒推得出。\n", document_type="client_request")))

    def test_client_message_allows_progress_and_intermediary_wording(self):
        # R24 impact audit M1: WeChat / short messages to the client or an intermediary.
        for sentence in ("这几项待客户确认后我们再开始测算。", "需客户确认二期面积。", "客户提供的资料我们已收到。",
                         "根据客户提供的资料，我们先做一版测算。", "这是客户口述的面积，麻烦帮忙核对。",
                         "我把这次的沟通记录整理好了发您。", "初稿下周五前发您。", "本轮修改已经按您的意见完成。",
                         "请您提供营业执照复印件。"):
            with self.subTest(sentence=sentence):
                in_message = report(SAFE + sentence + "\n", document_type="client_message")
                self.assertEqual(in_message["decision"]["status"], "PASS", rule_ids(in_message))
                self.assertEqual(report(SAFE + sentence + "\n", document_type="feasibility_study")["decision"]["status"], "FAIL")
        # Contact details, backstage drafting traces and hashes stay blocked in messages.
        for sentence in ("加微信 kkhh097 了解北冥老师。", "单价由目标收益倒推得出。", "以下仅为上限算例。",
                         "上述指标由同一工作簿提取。", "客户事实：年销售额1200万元。", "来源：客户测算表。"):
            with self.subTest(blocked=sentence):
                self.assertEqual(report(SAFE + sentence + "\n", document_type="client_message")["decision"]["status"], "FAIL")

    def test_revision_history_leak_fails(self):
        for sentence in ("原设备用能方案继续采用。", "按新总平及本次调整要求布置。", "该方案替代早期的分期建设安排。",
                         "参考案例的单方造价为3200元。", "本表仅保留主要设备。", "原运营用水预算继续沿用。"):
            with self.subTest(sentence=sentence):
                self.assertIn("REVISION_HISTORY_LEAK", rule_ids(report(SAFE + sentence + "\n")))

    def test_business_uses_are_not_process_terms(self):
        boundary = SAFE + (
            "本轮融资金额为3000万元，本轮资金主要用于渠道扩展，本轮交易估值按投前计。\n"
            "规划设计初稿已通过专家评审。\n"
            "施工单位按竣工节点倒推工期，编制进度计划。\n"
            "根据客户需求提供定制化服务。\n"
            "借款人需提供不动产抵押担保。\n"
            "改造后继续采用现有供水管网，仅保留原建筑外立面。\n"
            "运营单位建立客户沟通记录制度。\n"
            "契税暂按4%计，施工及安装调试暂按6个月安排。\n"
            "本项目项目部设在厂区东侧。\n"
            "取值区间为[0,1]，详见《可行性研究报告》。\n"
        )
        result = report(boundary)
        self.assertEqual(result["decision"]["status"], "PASS", rule_ids(result))
        self.assertEqual(report(boundary, "financing_plan")["decision"]["status"], "PASS")

    def test_citation_index_markers(self):
        for sentence in ("区域粮食产量达到120万吨[1]。", "据统计年鉴[2,3]，人口增长。", "数据来源：［4］"):
            with self.subTest(sentence=sentence):
                self.assertIn("CITATION_INDEX_MARKER", rule_ids(report(SAFE + sentence + "\n")))
        self.assertNotIn("CITATION_INDEX_MARKER", rule_ids(report(SAFE + "详见[附件](https://example.com)与[1](https://example.com)。\n")))

    def test_duplicated_title_words(self):
        self.assertIn("DUPLICATED_TITLE_WORD", rule_ids(report("# 某维修改造项目项目建议书\n\n正文。\n", "project_proposal")))
        self.assertIn("DUPLICATED_TITLE_WORD", rule_ids(report(SAFE + "可行性研究报告报告\n")))
        self.assertNotIn("DUPLICATED_TITLE_WORD", rule_ids(report("# 某维修改造项目建议书\n\n本项目项目部已组建。\n", "project_proposal")))

    def test_road_numbers_are_not_gate_ids(self):
        for sentence in ("项目紧邻G312国道。", "距G30连霍高速出口5公里。", "依托G2京沪高速。", "沿G2012线向东。", "G312 与 S203 交汇。"):
            with self.subTest(sentence=sentence):
                self.assertNotIn("INTERNAL_GATE_ID", rule_ids(report(SAFE + sentence + "\n")))
        for sentence in ("G3门未通过。", "G1、G2两道门均已放行。", "本项目处于G2阶段。", "G4"):
            with self.subTest(sentence=sentence):
                self.assertIn("INTERNAL_GATE_ID", rule_ids(report(SAFE + sentence + "\n")))

    def test_markdown_note_column(self):
        table = SAFE + "\n| 项目 | 金额（万元） | 说明 |\n| --- | --- | --- |\n| 设备购置 | 120 | 按本次调整后单价改按 |\n| 安装 | 30 | 按设备费25%计 |\n"
        result = report(table)
        notes = result["hard_checks"]["table_note_column_terms"]
        self.assertTrue(notes["hard_failure"])
        self.assertEqual(notes["note_cells_scanned"], 2)
        self.assertEqual({m["line"] for m in notes["matches"]}, {7})
        ok = SAFE + "\n| 项目 | 说明 |\n| --- | --- |\n| 道路 | 沿用现有道路，路面回填土压实 |\n"
        self.assertEqual(report(ok)["decision"]["status"], "PASS")
        # Outside a 说明/备注 column the note-only words are not hard failures.
        other = SAFE + "\n| 项目 | 内容 |\n| --- | --- |\n| 道路 | 原方案沿线绿化 |\n"
        self.assertFalse(report(other)["hard_checks"]["table_note_column_terms"]["hard_failure"])

    def docx(self, cells: list[tuple[str, str]], header: tuple[str, str] = ("项目", "备注")) -> bytes:
        w = clean.W_NS
        rows = "".join(f"<w:tr><w:tc><w:p><w:r><w:t>{a}</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>{b}</w:t></w:r></w:p></w:tc></w:tr>" for a, b in [header, *cells])
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body><w:p><w:r><w:t>投资估算表</w:t></w:r></w:p><w:tbl>{rows}</w:tbl></w:body></w:document>')
        return buffer.getvalue()

    def test_docx_note_column_location_and_rule(self):
        data = self.docx([("设备", "原方案继续采用"), ("土建", "沿用原测算")])
        lines, locations = clean.docx_lines(data)
        self.assertIn("（表格单元格·备注列）", locations[4])
        self.assertNotIn("备注列", locations[3])
        text = "\n".join(lines) + "\n"
        result = report(text, note_lines=clean.note_lines_from_locations(locations))
        clean.attach_locations(result, locations)
        self.assertIn("REVISION_HISTORY_LEAK", rule_ids(result))
        self.assertIn("TABLE_NOTE_PROCESS_TERM", rule_ids(result))
        note = result["hard_checks"]["table_note_column_terms"]["matches"][0]
        self.assertIn("备注列", note["location"])

    def test_cli_document_types_and_docx(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x.docx"
            path.write_bytes(self.docx([("设备", "按设备清单计列")]))
            for document_type in ("project_proposal", "financing_plan", "implementation_plan"):
                proc = subprocess.run([sys.executable, "-B", str(HERE / "validate_client_clean_copy.py"), str(path), "--document-type", document_type], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)
            path.write_bytes(self.docx([("设备", "沿用原测算")]))
            proc = subprocess.run([sys.executable, "-B", str(HERE / "validate_client_clean_copy.py"), str(path), "--document-type", "project_proposal"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, proc.stderr)
            self.assertIn("table_note_column_terms", proc.stderr)

    def test_xlsx_note_column(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("openpyxl unavailable")
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.title = "投资估算"
        sheet["A1"], sheet["C1"] = "项目", "说明"
        sheet["A2"], sheet["C2"] = "设备", "改按新报价"
        sheet["A3"], sheet["C3"] = "改按", "按清单计列"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x.xlsx"
            workbook.save(path)
            text, data, locations = clean.load_client_text(path)
        result = report(text, note_lines=clean.note_lines_from_locations(locations))
        clean.attach_locations(result, locations)
        matches = result["hard_checks"]["table_note_column_terms"]["matches"]
        self.assertEqual([m["location"] for m in matches], ["投资估算!C2（说明列）"])


if __name__ == "__main__":
    unittest.main()
