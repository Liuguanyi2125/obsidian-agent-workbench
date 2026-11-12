#!/usr/bin/env python3
"""Check that each question in a client message asks for one kind of answer.

minimal-intake 第 9 条（2026-11-03）：一题只要一种答复形式（是/否、一个数字、选一项、发一份文件），
不在同一题里混着要。R23 的 V05 会后确认消息把“核对口述面积（对不对）”和“补二、三期面积（数字）”
放进同一条，独立审查判 FAIL，而当时没有机器检查。本脚本是词面启发式检查：判 FAIL 的条目
要改写或拆开；判 PASS 不代表话术适当，最终仍以业务审查为准。

输入：Markdown/纯文本消息，或电话 packet JSON（只读 first_wechat_reply、post_call.confirmation_message
等交给客户的消息字段；电话卡问题归客户对接契约管，不在本检查范围）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Iterable, Sequence

VALIDATOR_NAME = "validate_message_answer_forms"
VALIDATOR_VERSION = "1.1.0"

# 交给客户的消息字段（packet JSON 内任意层级的同名键）。
PACKET_MESSAGE_KEYS = ("first_wechat_reply", "confirmation_message", "client_message", "wechat_message")

# 四种答复形式。条件式“有的话/如有/没有也没关系”只算一种（发文件），不按是/否计。
FORM_PATTERNS = {
    "value": re.compile(
        r"多少|多大|多长|多高|多久|几(?:个|间|台|套|栋|层|期|年|月|天|人|吨|亩|万|千|百)|哪(?:天|一天|年|月)|什么时候|何时"
        r"|(?:告诉|告知|报|填)(?:我|我们|一下)?[^。；;\n]{0,6}(?:数|面积|金额|规模|产量|数量|价格|单价|时间|日期)"
        r"|(?:各|分别)(?:建|是|有|为)?[^。；;\n]{0,6}(?:多少|几)"
        r"|(?:面积|金额|规模|产量|产能|数量|价格|单价|亩数|投资)[^。；;\n]{0,8}(?:告诉|告知|报给?)(?:我|我们)"
    ),
    "file": re.compile(
        r"(?:发|提供|传|补|给)(?:给?我|给我们|过来|一下|一份|一版)?[^。；;\n]{0,14}"
        r"(?:资料|文件|模板|原件|复印件|扫描件|图纸|照片|截图|报表|条件书|合同|批复|备案|执照|证明|清单|表格?)"
        r"|(?:资料|文件|模板|原件|复印件|扫描件|图纸|照片|截图|报表|条件书|合同|批复|备案|执照|证明|清单)[^。；;\n]{0,12}(?:发给?我|发过来|发我)"
    ),
    "choice": re.compile(r"还是|哪(?:种|一种|个|一个|类|一类|家|一家)|选(?:哪|一)|二选一"),
    "yes_no": re.compile(r"是否|是不是|对不对|对吗|有没有|能不能|能否|可否|行不行|吗[？?]|确认一下[^。；;\n]{0,20}[？?]"),
}
# 只问“什么时候发/这周发还是等通知再发”的，仍是一道关于发文件的题。
SEND_TIMING_VALUE = re.compile(r"什么时候|何时|哪天|哪一天")
SEND_TIMING_CHOICE = re.compile(r"还是[^。；;？?\n]{0,12}发")
# 带数字和单位的陈述（“一期约2万平方米”）在列表消息里是要客户核对的事实，即使没有“请核对”抬头。
NUMERIC_FACT = re.compile(r"\d+(?:\.\d+)?\s*(?:万|千|百)?\s*(?:平方米|平米|亩|吨|元|万元|亿元|间|台|套|栋|层|年|个月|人|公里|千瓦|兆瓦)|约\s*\d")
CONDITIONAL_FILE = re.compile(r"有的话|如有|如果有|没有也没关系|方便的话|来不及也没关系")
# 消息整体是“请逐条核对”时，没有问句的陈述条目本身就是一道是/否题。
CHECKLIST_HEADER = re.compile(r"核对|确认一下|有没有出入|哪(?:一)?条不对|是否准确|对一下|看看对不对")
# 我方计划或承诺（“我们会逐项写进报告”“收到模板后我先对照”）不是要客户核对的事实。
OUR_PLAN = re.compile(r"我们|我这边|我先|我会|我来|收到[^。；;\n]{0,12}后|都会|会逐项|写进报告|编进")
# “请您定一下”“麻烦回我一下”这类短催答句是问题的一部分，不是要核对的事实。
ANSWER_PROMPT = re.compile(r"^[^。；;\n]{0,4}(?:请|麻烦|劳烦|您看|辛苦)[^。；;\n]{0,10}(?:定|确认|回复|回我|告诉我|说一下|看一下)[^。；;\n]{0,4}[。；;！!]?$")
ITEM_START = re.compile(r"^\s*(?:\d+[.、．)）]|[（(]\d+[)）]|[一二三四五六七八九十]+[、.．]|[-*•·])\s*")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def packet_messages(packet: object, path: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(packet, dict):
        for key, value in packet.items():
            child = f"{path}.{key}" if path else key
            if key in PACKET_MESSAGE_KEYS and isinstance(value, str) and value.strip():
                found.append((child, value))
            else:
                found.extend(packet_messages(value, child))
    elif isinstance(packet, list):
        for index, value in enumerate(packet):
            found.extend(packet_messages(value, f"{path}[{index}]"))
    return found


def split_items(message: str) -> tuple[list[tuple[int, str]], bool]:
    """Return (line_no, item_text) pairs and whether the message reads as a numbered/bulleted list."""
    lines = message.splitlines()
    items: list[tuple[int, str]] = []
    listed = False
    for number, line in enumerate(lines, start=1):
        if ITEM_START.match(line):
            listed = True
            items.append((number, ITEM_START.sub("", line, count=1).strip()))
        elif items and listed and line.strip() and not CHECKLIST_HEADER.search(line) and line.startswith((" ", "\t")):
            items[-1] = (items[-1][0], items[-1][1] + line.strip())
    if listed:
        return items, True
    # 非列表消息：一句话算一题（问句，或“用地多少亩、规划条件书一并发我。”这类祈使句）。
    sentence_items: list[tuple[int, str]] = []
    for number, line in enumerate(lines, start=1):
        for sentence in re.findall(r"[^。！!？?\n]+[。！!？?]?", line):
            if sentence.strip():
                sentence_items.append((number, sentence.strip()))
    return sentence_items, False


# 一题里列举的几个小问（“一是…；二是…”“只确认两件事：A，B”）各算一题。
ENUM_SPLIT = re.compile(r"[；;，,：:]?\s*(?=[一二三四五]是)")
ENUMERATION_LEAD = re.compile(r"(?:两|三|四|几)(?:件事|项|个问题|点)[^：:]{0,6}[：:]")
REQUEST_MARKER = re.compile(r"请|麻烦|劳烦|您(?:这边|那边)?(?:方便|帮|发|提供|告诉|定|确认|补)|吗|[？?]")


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[。；;！!？?])", text) if s.strip()]


def clauses(sentence: str) -> list[str]:
    parts = [c for c in re.split(r"(?<=[，,])", sentence) if c.strip()]
    return parts or [sentence]


def unit_forms(unit: str) -> list[str]:
    hit = [name for name, pattern in FORM_PATTERNS.items() if pattern.search(unit)]
    if "file" in hit and CONDITIONAL_FILE.search(unit):
        hit = [name for name in hit if name != "yes_no"]
    if "file" in hit and "value" in hit and not FORM_PATTERNS["value"].search(SEND_TIMING_VALUE.sub("", unit)):
        hit.remove("value")
    if "file" in hit and "choice" in hit and SEND_TIMING_CHOICE.search(unit):
        hit.remove("choice")
    if not hit and unit.rstrip().endswith(("？", "?")):
        hit = ["value"]  # “年产能？”这类开放问句要一个值。
    return hit


def item_forms(text: str, checklist: bool) -> tuple[list[str], list[str]]:
    """Answer forms one item asks for. Works clause by clause so that a fact and an ask in one sentence both count."""
    forms: list[str] = []
    asking: list[str] = []
    statements: list[str] = []
    for sentence in sentences(text):
        # 我方计划或承诺（“会后我把资料发给您”“模板里的每一章我们都会写进报告”）不是问题，也不是要核对的事实。
        if OUR_PLAN.search(sentence) and not REQUEST_MARKER.search(sentence):
            continue
        units = clauses(sentence)
        # 问句的问号落在最后一个分句上，开放问句按整句判。
        if sentence.rstrip().endswith(("？", "?")) and not any(unit_forms(u) for u in units[:-1]):
            units = [sentence]
        sentence_asks = False
        sentence_statements: list[str] = []
        for unit in units:
            if OUR_PLAN.search(unit) and not REQUEST_MARKER.search(unit):
                continue
            hit = unit_forms(unit)
            if hit:
                sentence_asks = True
                asking.append(unit)
                forms.extend(name for name in hit if name not in forms)
            elif not ANSWER_PROMPT.match(unit.strip()) and not CONDITIONAL_FILE.search(unit):
                sentence_statements.append(unit)
        if sentence_asks:
            # 同一句里夹着的陈述分句，只有带数字和单位时才算要核对的事实（“一期2万平方米，二期面积方便时告诉我”）。
            statements.extend(u for u in sentence_statements if NUMERIC_FACT.search(u))
        elif sentence_statements:
            statements.append(sentence)
    # 只问什么时候发、这周发还是等通知再发的，仍是一道发文件的题。
    if "file" in forms and "choice" in forms and SEND_TIMING_CHOICE.search(text):
        forms.remove("choice")
    if "file" in forms and "value" in forms and not FORM_PATTERNS["value"].search(SEND_TIMING_VALUE.sub("", text)):
        forms.remove("value")
    # “有没有备案？有的话发我一份”：条件式跟进算同一道发文件的题。
    if "yes_no" in forms and "file" in forms and CONDITIONAL_FILE.search(text):
        forms.remove("yes_no")
    # 逐条核对的消息里，陈述要客户答“对/不对”；同条再要数字或文件就是混问。
    # 列表消息里带数字和单位的陈述，即使没有“请核对”抬头，也按要核对的事实算。
    facts = statements if checklist else [s for s in statements if NUMERIC_FACT.search(s)]
    if facts and asking and "yes_no" not in forms:
        forms.insert(0, "confirm_statement")
    return forms, statements


def split_enumeration(text: str) -> list[str]:
    lead = ENUMERATION_LEAD.search(text)
    body = text[lead.end():] if lead else text
    parts = [p.strip(" ；;，,") for p in ENUM_SPLIT.split(body) if p and p.strip(" ；;，,")]
    if lead and len(parts) == 1:
        parts = [p.strip() for p in re.split(r"[，,；;]", body) if p.strip()]
    return parts if len(parts) > 1 else [text]


def check_message(message: str, source: str) -> list[dict[str, object]]:
    items, listed = split_items(message)
    checklist = listed and bool(CHECKLIST_HEADER.search(message))
    findings: list[dict[str, object]] = []
    for line, item in items:
        for text in split_enumeration(item):
            forms, _ = item_forms(text, checklist if listed else False)
            if len(forms) <= 1:
                continue
            findings.append({
                "rule_id": "MIXED_ANSWER_FORM",
                "source": source,
                "line": line,
                "item": text,
                "answer_forms": forms,
                "explanation": "一题只要一种答复形式（minimal-intake 第 9 条）；确实混了就拆成单独的条目，属于误报的在内部说明记一句理由。",
            })
    return findings


def load_messages(path: Path) -> tuple[list[tuple[str, str]], bytes]:
    data = path.read_bytes()
    if path.suffix.lower() == ".json":
        return packet_messages(json.loads(data.decode("utf-8"))), data
    return [(str(path), data.decode("utf-8"))], data


def validate(path: Path) -> dict[str, object]:
    messages, data = load_messages(path)
    findings: list[dict[str, object]] = []
    for source, message in messages:
        findings.extend(check_message(message, source))
    status = "FAIL" if findings else ("PASS" if messages else "NOT_APPLICABLE")
    return {
        "validator": {"name": VALIDATOR_NAME, "version": VALIDATOR_VERSION},
        "input": {"path": str(path), "sha256": sha256_bytes(data)},
        "messages_checked": [source for source, _ in messages],
        "status": status,
        "findings": findings,
        "claim_boundary": "词面启发式检查，只拦一题混要多种答复；PASS 不代表话术适当，最终以业务审查为准。",
    }


SELF_TEST_CASES: Sequence[tuple[str, str, str]] = (
    ("r23_v05_mixed", "您好，今天电话里谈到的几件事跟您核对一下，请逐条看看，哪条不对直接指出来：\n"
     "1. 厂房总建筑面积约5万平方米，分三期建设，一期约2万平方米。二期、三期各建多少平方米，麻烦您告诉我一下。\n"
     "2. 园区模板和规划条件书，您本周发给我就可以。\n", "FAIL"),
    ("r24_v05_split", "您好，今天电话里说到的几点我整理了一下，您看有没有出入：\n"
     "1. 厂房总建筑面积约5万平方米，分三期建设，一期2万平方米。\n"
     "2. 园区的可研模板和规划条件书，您这周发给我。\n"
     "3. 模板我们先看一下，再跟您确认目录怎么排。\n", "PASS"),
    ("plan_statement_and_file", "请逐条核对：\n1. 园区的可研模板和规划条件书，您这周发我。收到模板后我先对照一遍，模板要求的章节都会逐项写进报告。\n", "PASS"),
    ("fact_and_file", "请逐条核对：\n1. 用地面积约80亩。请把规划条件书发给我。\n", "FAIL"),
    ("choice_with_prompt", "请逐条核对：\n1. 这次可研是按三期整体来写，还是只写一期？请您定一下。\n", "PASS"),
    ("number_and_file", "1. 年产量大概多少吨？另外请把近三年报表发给我。\n", "FAIL"),
    ("choice_only", "明天的电话只需要定两件事：出菇房按20间还是30间，菌包自己做还是外购。\n", "PASS"),
    ("conditional_file", "如果手上有项目建议书或者前期批复，方便的话电话前发我一份，没有也没关系。\n", "PASS"),
    ("yes_no_and_number", "项目是否已经备案？用地面积是多少亩？\n", "PASS"),
    ("yes_no_with_number_same_question", "项目是否已经备案，用地面积是多少亩？\n", "FAIL"),
)


def run_self_test() -> dict[str, object]:
    results = {}
    failures = []
    for name, text, expected in SELF_TEST_CASES:
        actual = "FAIL" if check_message(text, name) else "PASS"
        results[name] = actual
        if actual != expected:
            failures.append(f"{name}: expected {expected}, got {actual}")
    return {"validator_version": VALIDATOR_VERSION, "self_test": "PASS" if not failures else "FAIL",
            "cases": results, "failures": failures}


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", nargs="?", type=Path, help="消息 Markdown/文本，或电话 packet JSON")
    parser.add_argument("--out-json", type=Path, help="另把 JSON 结果写到这个路径")
    parser.add_argument("--self-test", action="store_true", help="运行内置样例")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.self_test:
        report = run_self_test()
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["self_test"] == "PASS" else 1
    if args.input is None:
        print("error: input is required unless --self-test is used", file=sys.stderr)
        return 2
    report = validate(args.input)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_json:
        args.out_json.write_text(text + "\n", encoding="utf-8")
    print(text)
    for finding in report["findings"]:
        print(f"MIXED_ANSWER_FORM line {finding['line']}: {finding['answer_forms']} {finding['item']}", file=sys.stderr)
    return 1 if report["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
