#!/usr/bin/env python3
import json
import tempfile
import unittest
from pathlib import Path

import validate_message_answer_forms as forms


def mixed(text: str) -> bool:
    return bool(forms.check_message(text, "<test>"))


class MessageAnswerFormTests(unittest.TestCase):
    def test_self_test_passes(self):
        self.assertEqual(forms.run_self_test()["self_test"], "PASS")

    def test_r23_v05_confirmation_mixes_confirm_and_number(self):
        text = ("您好，今天电话里谈到的几件事跟您核对一下，请逐条看看，哪条不对直接指出来：\n"
                "1. 厂房总建筑面积约5万平方米，分三期建设，一期约2万平方米。二期、三期各建多少平方米，麻烦您告诉我一下。\n")
        findings = forms.check_message(text, "<test>")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["answer_forms"], ["confirm_statement", "value"])
        self.assertEqual(findings[0]["line"], 2)

    def test_split_items_pass(self):
        self.assertFalse(mixed("请逐条核对：\n1. 一期2万平方米。\n2. 二期、三期各建多少平方米？\n3. 模板您这周发给我。\n"))

    def test_number_and_file_in_one_question_fail(self):
        self.assertTrue(mixed("1. 年产量大概多少吨？另外请把近三年报表发给我。\n"))

    def test_our_plan_is_not_a_fact_to_confirm(self):
        self.assertFalse(mixed("请逐条核对：\n1. 模板您这周发我。收到模板后我先对照一遍，模板要求的章节都会逐项写进报告。\n"))

    def test_conditional_file_request_is_one_form(self):
        self.assertFalse(mixed("如果手上有项目建议书，方便的话电话前发我一份，没有也没关系。\n"))

    def test_two_choices_in_one_sentence_are_one_form(self):
        self.assertFalse(mixed("明天只需要定两件事：出菇房按20间还是30间，菌包自己做还是外购。\n"))

    def test_r24_audit_shapes(self):
        # R25 impact audit M1 probes: misses and false positives of 1.0.0.
        self.assertTrue(mixed("1. 厂房总面积约5万平方米，一期约2万。二期、三期各建多少平方米，麻烦告诉我。\n2. 园区模板您本周发我。\n"))
        self.assertTrue(mixed("请核对：\n1. 一期2万平方米，二期面积方便时告诉我。\n"))
        self.assertTrue(mixed("用地多少亩、规划条件书一并发我。\n"))
        self.assertFalse(mixed("1. 您那边什么时候能把规划条件书发我？\n"))
        self.assertFalse(mixed("1. 可研模板您这周发我，还是等园区通知后再发？\n"))
        self.assertFalse(mixed("1. 项目有没有备案？有的话备案文件发我一份。\n"))

    def test_split_questions_and_our_plan_pass(self):
        # R12 V05: fact, choice and number asked in separate items.
        self.assertFalse(mixed("您好，把今天电话的要点跟您对一下，有不对的地方直接改：\n"
                               "1. 厂房总建筑面积约5万平方米，分三期建设，一期约2万平方米。\n"
                               "2. 这次可研是三期整体一起论证，还是只做一期？\n"
                               "3. 二期、三期大概各多大、计划什么时候建？\n"))
        self.assertFalse(mixed("请核对：\n1. 模板的事：模板里的每一章、每张表我们都会逐项写进报告，并附一张对照表。\n"))
        self.assertFalse(mixed("电话里我先确认几个基本情况，会后我把需要补的资料书面发给您。\n"))
        self.assertFalse(mixed("还有三件事需要您定一下：一是以茶饮料还是茶粉为主；二是新厂年产量做到多大；三是初制厂实际加工量多少。\n"))

    def test_packet_reads_only_client_message_fields(self):
        packet = {
            "first_wechat_reply": "您好，电话马上接。",
            "questions": [{"text": "用地面积是多少亩？请把规划条件书发给我。"}],
            "post_call": {"confirmation_message": "请核对：\n1. 用地面积约80亩。请把规划条件书发给我。\n"},
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "packet.json"
            path.write_text(json.dumps(packet, ensure_ascii=False), encoding="utf-8")
            report = forms.validate(path)
        self.assertEqual(report["messages_checked"], ["first_wechat_reply", "post_call.confirmation_message"])
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual([f["source"] for f in report["findings"]], ["post_call.confirmation_message"])

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.md"
            bad = Path(tmp) / "bad.md"
            good.write_text("园区模板您这周发给我。\n", encoding="utf-8")
            bad.write_text("1. 年产量大概多少吨？另外请把近三年报表发给我。\n", encoding="utf-8")
            self.assertEqual(forms.main([str(good), "--out-json", str(Path(tmp) / "g.json")]), 0)
            self.assertEqual(forms.main([str(bad)]), 1)


if __name__ == "__main__":
    unittest.main()
