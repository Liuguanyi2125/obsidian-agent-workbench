#!/usr/bin/env python3
"""Deterministically scan a client clean copy (Markdown, DOCX or XLSX) for leakage.

DOCX input covers body paragraphs, table cells, headers, footers and notes; XLSX
input covers every text cell and sheet name.  Each match carries a ``location``.

The validator deliberately separates two decisions:

* Hard failures: explicit backstage artifacts or unresolved placeholders that
  must never appear in a client-facing clean copy.
* Style signals: defensive wording, paragraph length/dispersion, sentence
  rhythm, control-language, narrative voice, project specificity and action
  language. These are reported for review but never change this lexical
  PASS/FAIL result by themselves.

IMPORTANT: a PASS from this script is only ``CLIENT_CLEAN_LEXICAL_PASS``.  It
is never a release decision or a claim that the client-facing language passed
ROLE_FIT, FS_ARGUMENTATION_VOICE_FIT or FS_POSITIVE_ARGUMENTATION_FIT.  A
feasibility-study release must additionally pass the fail-closed positive-
argumentation review bound to the same candidate SHA and feedback revision.

Human-readable output is written to stderr.  The complete JSON report is
written to stdout and can optionally be copied to ``--json-output``.  A text
copy of the human-readable conclusion can be written with ``--text-output``.
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import io
import json
import re
import statistics
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Collection, Iterable, Sequence


VALIDATOR_NAME = "validate_client_clean_copy"
VALIDATOR_VERSION = "1.13.1"


@dataclass(frozen=True)
class Rule:
    rule_id: str
    pattern: re.Pattern[str]
    explanation: str
    # Optional context filter: ``keep(text, match)`` returns False to drop a literal match
    # whose surrounding words show an ordinary business meaning (e.g. G312 国道).
    keep: Callable[[str, "re.Match[str]"], bool] | None = None


def compile_rule(rule_id: str, pattern: str, explanation: str,
                 keep: Callable[[str, "re.Match[str]"], bool] | None = None) -> Rule:
    return Rule(rule_id, re.compile(pattern, re.IGNORECASE), explanation, keep)


# 2026-11-03（07-06）：G312、G30 连霍高速等真实道路编号不是内部发布门编号。
ROAD_CONTEXT = re.compile(
    r"国道|高速|省道|县道|公路|快速路|绕城|线|沿|经|途经|连霍|京藏|京沪|京港澳|沈海|京新|沪昆|出口|互通|收费站|枢纽|道路|交通|里程|公里|km"
)
GATE_CONTEXT = re.compile(r"门|gate|阶段|PASS|FAIL|放行|闸", re.IGNORECASE)


def _line_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    left = text.rfind("\n", 0, start) + 1
    right = text.find("\n", end)
    return left, (len(text) if right == -1 else right)


def keep_gate_id(text: str, match: "re.Match[str]") -> bool:
    """Keep a bare G-number only when it reads as a release gate, not a road number."""
    left, right = _line_bounds(text, match.start(), match.end())
    sentence_left = max(left, max(text.rfind(mark, left, match.start()) for mark in "。；！？") + 1)
    sentence_right_candidates = [text.find(mark, match.end(), right) for mark in "。；！？"]
    sentence_right = min([pos for pos in sentence_right_candidates if pos != -1] or [right])
    if GATE_CONTEXT.search(text[sentence_left:sentence_right]):
        return True
    window = text[max(left, match.start() - 8):min(right, match.end() + 8)]
    digits = len(match.group(0)) - 1
    return not ROAD_CONTEXT.search(window) and digits <= 2


NOTE_COLUMN_HEADER = re.compile(r"^\s*(?:说明|备注|备注说明|说明及备注|备注及说明|说明/备注|备注/说明|实现及复核条件|编制说明|取值说明|计算说明)\s*$")


BACKSTAGE_HEADING_TERMS = (
    r"客户购买对象卡|资料角色图|后台主张台账|外部产品身份|"
    r"customer_buying_object|payer|buyer_job|purchased_deliverable|"
    r"external_product_identity|source_role_map|"
    r"frontstage_heading_map|source_native_terminology_register|"
    r"heading_function|section_role|body_anchor"
)
BP_NONPROFESSIONAL_HEADING_TERMS = r"购买对象|交付结构"
SNAKE_KEY = r"(?!(?:" + BACKSTAGE_HEADING_TERMS + r")(?![A-Za-z0-9_]))[a-z][a-z0-9]+(?:_[a-z0-9]+)+(?![A-Za-z0-9_@])"


def heading_term_pattern(terms: str) -> str:
    numbered = (
        r"(?:第[一二三四五六七八九十百0-9]+章|附录[一二三四五六七八九十百0-9]*|"
        r"\d+(?:[.．]\d+)+(?:[、.．]?)|[一二三四五六七八九十百]+[、.．]|"
        r"[（(][一二三四五六七八九十百0-9]+[）)])"
    )
    return (
        rf"(?im)(?:"
        rf"^\s{{0,3}}#{{1,6}}\s+[^\n]*(?:{terms})[^\n]*$|"
        rf"^\s*<h[1-6]\b[^>]*>[^\n]*(?:{terms})[^\n]*</h[1-6]>\s*$|"
        rf"^\s*{numbered}\s*[^\n]*(?:{terms})[^\n]*$|"
        rf"^\s*[^\n]*(?:{terms})[^\n]*\n\s*(?:=+|-+)\s*$"
        rf")"
    )


def visible_label_term_pattern(terms: str) -> str:
    return (
        rf"(?im)(?:"
        rf"^\s*(?:表|图)\s*[附0-9一二三四五六七八九十百-]*[^\n]*(?:{terms})[^\n]*$|"
        rf"^\s*目录\s*[:：]?[^\n]*(?:{terms})[^\n]*$|"
        rf"^\s*[^。；，\n]{{0,80}}(?:{terms})[^。；，\n]{{0,80}}\s*$"
        rf")"
    )


HARD_RULES: dict[str, tuple[Rule, ...]] = {
    "evidence_labels": (
        compile_rule(
            "EVIDENCE_TAG_CORE_SEVEN",
            r"\[(?:事实-已核验|事实-来源自述|可见材料|观察|推断|假设|待补证)\]",
            "Seven internal evidence-status labels are forbidden in client copy.",
        ),
        compile_rule(
            "EVIDENCE_TAG_VARIANT",
            r"\[(?:待确认(?:可公开)?|待核验|待复核|来源自述)(?:[^\]\n]{0,12})?\]",
            "Evidence-status variants are also backstage labels.",
        ),
    ),
    "internal_workflow": (
        compile_rule(
            "WORKFLOW_SOURCE_OR_REVISION",
            r"(?:独立复核|修订候选|使用提示|隔离输入|原审阅意见|审阅意见|前置稿|前置材料|沟通材料|后续电话)",
            "Source-isolation and revision-process language exposes the workbench.",
        ),
        compile_rule(
            "WORKFLOW_DOCUMENT_STATE",
            r"(?:本版|本稿|当前材料|当前输入|现有输入|当前证据|公开版|赛事版本|正式融资版)",
            "Internal document-state language is not project-facing prose.",
        ),
        compile_rule(
            "WORKFLOW_CONTROL_ARTIFACT",
            r"(?:冻结参数|参数冻结|回填证据包|回填正文|证据(?:链|包|索引|编号)|事实层级|版本治理|复算日志|门控日志|放行门|A\s*/\s*B\s*/\s*C\s*门|[ABC]\s*门(?:客户|事实|交付|适配|放行|检查)?)",
            "Evidence ledgers, release gates and document controls belong backstage.",
        ),
        compile_rule(
            "WORKFLOW_UPDATE_THEN_WRITE",
            r"先更新.{0,30}(?:证据|参数|版本).{0,30}再(?:生成|修改|回填)(?:正文|答辩|文稿)",
            "Instructions for regenerating prose expose the authoring workflow.",
        ),
        compile_rule(
            "WORKFLOW_INTERNAL_NOTE_LABEL",
            r"(?:冻结字段|作者批注|勿发客户|评分点对照表|承诺确认清单|招标原文出处|量化假设清单|待投标人确认)",
            "Registration fields and author notes belong in the separate internal note.",
        ),
    ),
    "model_qa_hash": (
        compile_rule(
            "MODEL_OR_PARAMETER_ID",
            r"(?:(?:模型|参数)\s*(?:ID|Id|id|编号|版本)\s*[:：]?\s*[A-Za-z0-9._-]+|(?<![A-Za-z0-9])V\d+(?:\.\d+)?[-_]M\d+(?![A-Za-z0-9]))",
            "Model and parameter identifiers are internal implementation details.",
        ),
        compile_rule(
            "QA_OR_PIPELINE_STATE",
            r"(?<![A-Za-z0-9])(?:QA|PASS|FAIL|CONDITIONAL|content_draft|layout_candidate|final_delivery)(?![A-Za-z0-9])|(?:测试断言|回归测试|章节预算实绩)",
            "QA and pipeline states must remain in the delivery ledger.",
        ),
        compile_rule(
            "HASH_OR_DIGEST",
            r"(?:SHA[- ]?256|SHA256|哈希(?:值)?|(?<![0-9A-Fa-f])[0-9A-Fa-f]{64}(?![0-9A-Fa-f]))",
            "Hashes bind internal QA evidence and do not belong in client prose.",
        ),
        compile_rule(
            "INTERNAL_GATE_ID",
            r"(?<![A-Za-z0-9])G[0-9]+(?![A-Za-z0-9])",
            "Bare G-stage identifiers are treated as internal release-gate IDs (road numbers such as G312 国道 are excluded).",
            keep=keep_gate_id,
        ),
        compile_rule(
            "SNAKE_CASE_FIELD",
            # Case-sensitive lower-case snake_case registration keys in three forms: `key`, key=value,
            # and a line-leading key: value (after an optional list/number marker or ** bold).
            # Formula subscripts (R_e, NO_x), URL/email/path context and the names that keep their
            # dedicated heading-terminology gate (BACKSTAGE_HEADING_TERMS) are excluded.
            r"(?-i:"
            r"(?<![A-Za-z0-9_./?&=@%-])`" + SNAKE_KEY + r"`"
            r"|(?<![A-Za-z0-9_./?&=@%-])" + SNAKE_KEY + r"(?=\s*[=＝]\s*[^\s=])"
            r"|(?m:^)[ \t]*(?:(?:[-*+>]|\d+[.、)）])[ \t]*)?(?:\*\*)?" + SNAKE_KEY + r"(?:\*\*)?(?=[ \t]*[:：])"
            r")",
            "Registration fields written as `delivery_scope`, outline_profile=... or a line-leading outline_source_sha: ... are internal.",
        ),
    ),
    "unresolved_placeholders": (
        compile_rule(
            "EXTERNAL_PENDING_PLACEHOLDER",
            r"(?:\[|【)\s*(?:待补数据|待补证据|待补材料|待核实|待客户确认)(?:\s*(?:[:：\-—–]\s*[^\]】\n]{1,24}|[（(][^）)\]】\n]{1,24}[）)]))?\s*(?:\]|】)",
            "Client-facing pending-data and pending-confirmation labels are delivery blockers.",
        ),
        compile_rule(
            "FIGURE_OR_TABLE_PLACEHOLDER",
            r"\[\[(?:FIGURE|IMAGE|TABLE|CHART|图|表)[^\]\n]*\]\]",
            "Unresolved figure/table placeholders are delivery blockers.",
        ),
        compile_rule(
            "TEMPLATE_BRACE_PLACEHOLDER",
            r"(?:\{\{[^{}\n]+\}\}|\$\{[^{}\n]+\})",
            "Template variables must be resolved before delivery.",
        ),
        compile_rule(
            "EXPLICIT_PENDING_PLACEHOLDER",
            r"(?:<!--[^\n]*(?:TODO|TBD|待补|待填|待插)[^\n]*-->|[【<＜]\s*(?:TODO|TBD|待补|待填|待插|占位)[^>＞】\n]{0,30}[>＞】])",
            "Explicit TODO/pending markers are unresolved placeholders.",
        ),
        compile_rule(
            "EMPTY_MARKDOWN_IMAGE",
            r"!\[[^\]\n]*\]\(\s*\)",
            "Markdown images require a resolved target.",
        ),
    ),
    "author_self_defense": (
        compile_rule(
            "EXPLICIT_AUTHOR_DEFENSE",
            r"(?:我为什么没有|为了不编造|为了避免编造|两段沟通没有冻结|不进入未授权公开版|不计算\s*(?:IRR|NPV|IRR\s*/\s*NPV)\s*的理由|当前材料只能支持|当前输入(?:没有|未提供))",
            "The writer is defending an authoring choice instead of presenting the project.",
        ),
        compile_rule(
            "DOCUMENT_SELF_EXPLANATION",
            r"(?:本文|本版|本稿).{0,18}(?:不|未|没有|只能|因此|据此|采用|沿用|写成|处理)",
            "A client document should not narrate its own reasoning or exclusions.",
        ),
        compile_rule(
            "ANSWER_OR_SCREEN_COACHING",
            r"(?:答辩时可以说明|评委若问|展示材料必须|(?:第一|第二|第三|第四|第五|最后)屏)",
            "Presentation coaching belongs in a separate answer guide.",
        ),
        compile_rule(
            "WHY_NOT_WRITTEN",
            r"(?:为何|为什么)(?:没有|不|未)(?:写|采用|计算|沿用)",
            "Why-the-writer-did-not language is author self-defense.",
        ),
    ),
    "writing_instruction_echo": (
        compile_rule(
            "RULE_ECHO_WRITE_AS",
            r"(?:不|未|没有|避免|切勿|不得|不应|不会|并不|防止|严禁)(?:再|会|能)?(?:把|将)[^。；！？\n]{1,30}?(?:写成|写为|写作|表述为|表述成|描述为|描述成|包装成|包装为|说成|表达为|呈现为|换算成|换算为|折算成|折算为)",
            "A writing rule (do not write X as Y) has been restated in client prose instead of being applied silently.",
        ),
        compile_rule(
            "RULE_ECHO_PREMATURE_COMPLETION",
            r"(?:提前写(?:成|为|入)|写成已(?:经)?(?:完成|实现|落地)|(?:写|表述|描述)得?过(?:满|度))",
            "Completion-state writing rules belong to the backstage claim map, not the report.",
        ),
        compile_rule(
            "RULE_ECHO_FAITHFUL_WRITING",
            r"(?:如实|据实)(?:地)?(?:表述|撰写|书写|写明|写入|呈现)",
            "Statements about how the text was written expose the authoring rule.",
        ),
        compile_rule(
            "RULE_ECHO_WORDING_INSTRUCTION",
            r"(?:措辞|用语|表述|写法)(?:上)?(?:应当?|须|保持|避免|不得|不宜)(?![^。；！？\n]*[吗？?])",
            "Wording instructions are writer guidance, not report content.",
        ),
        compile_rule(
            "RULE_ECHO_SECTION_SELF_SCOPE",
            r"(?:正文|文中|本节|本章|本部分|以下|上文)(?:中)?(?:不|未|只|仅)(?:写|列|展开|呈现)(?![^。；！？\n]*[吗？?])",
            "A section narrating what it does or does not write is author self-explanation.",
        ),
        compile_rule(
            "RULE_ECHO_AUTHOR_DIRECTIVE",
            r"(?:不补造|不得补造|就地注明|(?:独立|单独)(?:的)?(?:[一二三四五六]级)?标题呈现|模板必含部分)",
            "Author directives about how to fill the outline are writer guidance, not client content.",
        ),
    ),
    "frontstage_heading_terminology": (
        compile_rule(
            "BACKSTAGE_HEADING_ARTIFACT_TERM",
            heading_term_pattern(BACKSTAGE_HEADING_TERMS),
            "Backstage workbench fields must never become client-facing headings.",
        ),
        compile_rule(
            "BP_NONPROFESSIONAL_HEADING_TERM",
            heading_term_pattern(BP_NONPROFESSIONAL_HEADING_TERMS),
            "Business-plan buying-object and delivery-structure labels must be translated into professional frontstage headings.",
        ),
        compile_rule(
            "BACKSTAGE_VISIBLE_LABEL_ARTIFACT_TERM",
            visible_label_term_pattern(BACKSTAGE_HEADING_TERMS),
            "Backstage fields must not remain in TOC labels, figure/table captions or standalone labels.",
        ),
        compile_rule(
            "BP_NONPROFESSIONAL_VISIBLE_LABEL_TERM",
            visible_label_term_pattern(BP_NONPROFESSIONAL_HEADING_TERMS),
            "Business-plan TOC labels, captions and standalone labels must use professional frontstage terminology.",
        ),
    ),
    "suite_promotion_leak": (
        compile_rule(
            "BEIMING_TEACHER_OR_CONTACT",
            r"kkhh097|北冥老师|北冥阿姨|北冥学堂|北冥商业写作|AI商业文案写作私教营",
            "The BeiMing teacher introduction and contact belong in the conversation with the skill user, never in client copy.",
        ),
    ),
    # 2026-11-03 修订清单第5项（02-9、03-6、05-03、10-18、11-09、12-D27、21-D02、24-1）：
    # 编写过程词和改稿痕迹进入客户稿。词带边界：本轮融资、按节点倒推工期、根据客户需求、
    # 继续采用现有管网、仅保留原建筑外立面、建立沟通记录制度等业务用法不拦。
    "author_process_terms": (
        compile_rule(
            "AUTHOR_PROCESS_TERM",
            r"原报告|原稿(?!纸)"
            # “暂按X计/暂按6个月安排”是老师认可稿里的正常估算口径（南通BZ1、警务站建议书均有），
            # 只在同句交代待客户确认时拦；单独的“暂按”记入 SOFT_WORKFLOW_TERMS 供人工复核。
            r"|暂按[^。；;\n]{0,20}(?:待(?:客户)?确认|客户(?:确认|提供|口述)|后续(?:确认|补充)|待定|待补)"
            r"|倒推(?!工期|排期|进度|节点|时间|计划)"
            r"|由同一(?:工作簿|模型|表格|底表)(?:提取|生成|导出|计算|取数)"
            r"|下表用于(?:初稿|本轮|对照|修改|核对|比较)"
            r"|上限算例|仅为[^。；;\n]{0,8}算例",
            "Drafting-process words (原报告、暂按、倒推、由同一工作簿提取、上限算例…) expose the authoring workbench.",
        ),
        # 初稿、本轮修改、根据客户资料、客户口述、沟通记录：在报告正文里是工作台痕迹，
        # 但在发给客户或中间人的微信、短消息里是正常的进度说法（R24 影响审计 M1），
        # 所以单列一条，document_type=client_message 时不启用。
        compile_rule(
            "PROGRESS_TERM_IN_REPORT",
            r"(?<!设计)(?<!规划)(?<!施工图)初稿"
            # “本轮”只在紧接改稿动作时拦（本轮修改/本轮确认/本轮稿）；本轮融资、本轮资金、本轮交易等业务用法放行。
            r"|本轮(?:修改|修订|调整|改稿|确认|反馈|意见|补充|更新|编制|核对|复核|稿|版本|定稿|口径)"
            r"|根据客户(?:资料|提供|口述|测算|反馈|意见|介绍|说明|填报|所述)"
            r"|客户口述"
            r"|(?<!建立)(?<!完善)(?<!做好)(?<!留存)(?<!规范)沟通记录(?!制度|台账|管理|系统|档案|归档)",
            "Progress words (初稿、本轮修改、根据客户资料、客户口述、沟通记录) belong in liaison messages, not in a delivered report.",
        ),
        # 索取资料的说法在报告正文里是作者工作台痕迹，但在给客户的补问消息、填写式资料清单里是正常请求
        # （R22 影响审计 M1），所以单列一条，document_type=client_request 时不启用。
        compile_rule(
            "MATERIAL_REQUEST_IN_REPORT",
            r"请(?:您|您方|贵方|贵单位)?(?:补充|另行)?提供"
            r"|需(?:客户|您|您方|贵方|贵单位|甲方|业主|委托方)?(?:补充|另行)?提供[^。；;\n]{0,12}?(?:资料|材料|数据|清单|报表|证明|原件|复印件|扫描件|台账|报价单?|文件)",
            "Requests for client materials belong in the liaison message or fillable form, not in a delivered report.",
        ),
        compile_rule(
            "REVISION_HISTORY_LEAK",
            r"继续采用(?!现有|既有|原有(?:设施|设备|管网|系统|建筑|厂房|道路|工艺|场地))"
            r"|本次调整|替代早期|替代(?:原|上一版|上版)(?:方案|预算|口径|测算|数据|版本)|参考案例"
            r"|(?:本表|下表|上表|表中|此处|本节|本章|正文|清单|附表)[^。；;\n]{0,6}仅保留"
            r"|仅保留[^。；;\n]{0,12}(?:列示|数据|指标|条目|内容|口径|算例)"
            r"|原(?:方案|预算|设备|运营|口径|测算)[^。；;\n]{0,8}(?:继续采用|沿用)"
            r"|按(?:新|本次)[^。；;\n]{0,10}(?:调整|要求|总平)"
            r"|评审意见落实情况",
            "Revision-history wording (继续采用、本次调整、替代早期、参考案例、仅保留…) tells the client how the draft changed instead of stating the project.",
        ),
    ),
    # 11-08：客户稿不用 [1] 式引用序号，来源直接写文件或机构名称。
    "citation_index_markers": (
        compile_rule(
            "CITATION_INDEX_MARKER",
            r"[\[［][1-9]\d{0,2}(?:\s*[,，、\-–~]\s*[1-9]\d{0,2})*[\]］](?!\()",
            "Bracketed citation indexes such as [1] are not used in client copy; name the source instead.",
        ),
    ),
    # 14-03 / 15-03：拼接文种名产生的“项目项目建议书”“报告报告”。
    "duplicated_title_words": (
        compile_rule(
            "DUPLICATED_TITLE_WORD",
            r"(?:项目){2}(?:建议书|可行性研究报告|可行性|计划书|实施方案|申请报告|方案)|(?:报告){2}|(?:建议书){2}|(?:计划书){2}|(?:可行性研究){2}",
            "Duplicated document-type words come from concatenating a project name ending in 项目 with the document type.",
        ),
    ),
    # 2026-10-25 用户反馈：SAV 可研附表备注写“客户测算表：…”、工作簿来源列写“客户事实/设计假设”。
    # 来源归属和口径交代属于说明式后台语言，客户稿（含表格单元格、Excel）一律不得出现。
    "source_attribution_labels": (
        compile_rule(
            "CLIENT_SOURCE_ATTRIBUTION",
            r"(?<![为向给替帮])客户测算|客户(?:事实|口径|自述|原表|原件|测算数)"
            r"|(?:来源|出处|依据)\s*[：:]\s*客户",
            "Attributing figures to the client (客户测算表/客户事实/来源：客户) is backstage sourcing; state the figure itself.",
        ),
        # “客户提供的资料”“待客户确认”在报告里是来源交代，在发给客户或中间人的消息里是正常转述
        # （R24 影响审计 M1、R25 影响审计 L1），所以与上面的来源标签分开，document_type=client_message 时不启用。
        compile_rule(
            "CLIENT_SOURCE_WORDING",
            r"(?<![为向给替帮])客户提供(?=[《“\"，,、。；;：:）)]|$|的?(?:数据|资料|测算|口径|原表|文件|数字))"
            r"|(?:待|经|已|需|由)客户确认|客户确认(?=[，,、。；;）)]|$)",
            "Attributing figures to the client (客户测算表/客户提供/客户确认) is backstage sourcing; state the figure itself.",
        ),
        compile_rule(
            "SOURCE_TIER_OR_MODEL_LABEL",
            r"设计假设|来源层级|来源等级|事实层级|测算表\s*[：:]|模型第\s*\d|模型口径",
            "Source-tier labels and model-internal year mappings belong in the internal register, not in client copy.",
        ),
    ),
}


# 11-09：表格“说明/备注”列是改稿痕迹的高发处，在通用硬规则之外再加一组只对该列生效的词。
TABLE_NOTE_RULES: tuple[Rule, ...] = (
    compile_rule(
        "TABLE_NOTE_PROCESS_TERM",
        r"沿用(?!现有|既有|原有(?:道路|管网|设施|建筑|设备|厂房|场地))|回填(?!土|方|砂|石|压实)|改按|更新为|按新|按本次"
        r"|原(?:方案|预算|测算|口径|数据|报告|稿|版)",
        "A 说明/备注 table cell describes how the figure was revised (沿用、改按、按本次、原方案…) instead of stating it.",
    ),
)

SOFT_WORKFLOW_TERMS: tuple[str, ...] = (
    "证据",
    "模型",
    "版本",
    "冻结",
    "回填",
    "待补",
    "待确认",
    "复核",
    "核验",
    "复算",
    "门控",
    "放行",
    "授权",
    "暂按",
)

DEFENSIVE_TERMS: tuple[str, ...] = (
    "不是",
    "而是",
    "不等于",
    "不代表",
    "不自动",
    "不构成",
    "不能替代",
    "不能",
    "不得",
    "必须",
    "只能支持",
    "才允许",
    "当前无法确定",
    "尚未",
    "未见",
)

ACTION_TERMS: tuple[str, ...] = (
    "将",
    "计划",
    "通过",
    "形成",
    "建立",
    "提升",
    "开发",
    "推进",
    "完成",
    "验证",
    "选择",
    "连接",
    "服务",
    "提供",
    "优化",
    "落地",
    "开展",
    "实施",
    "运营",
    "解决",
    "引入",
    "打造",
    "构建",
)

CONTROL_SEQUENCE_TERMS: tuple[str, ...] = (
    "先",
    "再",
    "若",
    "决定",
)

VOICE_TERMS: tuple[str, ...] = (
    "团队",
    "我们",
    "项目",
    "本项目",
)

FRONT_ROLE_REVIEW_TERMS: tuple[str, ...] = (
    "验证",
    "核验",
    "复核",
    "待确认",
    "不等于",
    "不代表",
    "不构成",
    "避免",
    "达不到",
    "停止投入",
    "暂停",
    "退出条件",
    "门槛",
)

FRONT_ROLE_PROJECT_TERMS: tuple[str, ...] = (
    "项目定位",
    "核心优势",
    "商业模式",
    "商业路径",
    "项目价值",
    "战略愿景",
    "三年目标",
    "发展目标",
    "产品体系",
    "市场机会",
    "增长",
    "品牌",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
DOCX_TEXT_PARTS = re.compile(r"^word/(?:document|header\d*|footer\d*|footnotes|endnotes)\.xml$")


def docx_lines(data: bytes) -> tuple[list[str], list[str]]:
    """Visible paragraph text of a DOCX, one paragraph per line, including table cells,
    headers, footers and notes.  Returns (lines, locations)."""
    lines: list[str] = []
    locations: list[str] = []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        parts = sorted(name for name in archive.namelist() if DOCX_TEXT_PARTS.match(name))
        for part in parts:
            root = ET.fromstring(archive.read(part))
            parents = {child: parent for parent in root.iter() for child in parent}
            note_headers = docx_note_column_paragraphs(root)
            for index, paragraph in enumerate(root.iter(f"{{{W_NS}}}p"), start=1):
                pieces = []
                for node in paragraph.iter():
                    if node.tag == f"{{{W_NS}}}t" and node.text:
                        pieces.append(node.text)
                    elif node.tag in (f"{{{W_NS}}}tab", f"{{{W_NS}}}br"):
                        pieces.append(" ")
                text = "".join(pieces).strip()
                if not text:
                    continue
                ancestor, in_table = parents.get(paragraph), False
                while ancestor is not None:
                    if ancestor.tag == f"{{{W_NS}}}tc":
                        in_table = True
                        break
                    ancestor = parents.get(ancestor)
                lines.append(text)
                if paragraph in note_headers:
                    locations.append(f"{part} 段落{index}（表格单元格·{note_headers[paragraph]}列）")
                else:
                    locations.append(f"{part} 段落{index}{'（表格单元格）' if in_table else ''}")
    return lines, locations


def docx_note_column_paragraphs(root: ET.Element) -> dict[ET.Element, str]:
    """Paragraphs in body rows of a 说明/备注 column, keyed to the column header text."""
    out: dict[ET.Element, str] = {}
    w = f"{{{W_NS}}}"
    for table in root.iter(w + "tbl"):
        rows = table.findall(w + "tr")
        if len(rows) < 2:
            continue

        def cells_with_columns(row: ET.Element) -> list[tuple[int, ET.Element]]:
            column, out_cells = 0, []
            for tc in row.findall(w + "tc"):
                out_cells.append((column, tc))
                span = tc.find(f"{w}tcPr/{w}gridSpan")
                column += int(span.attrib.get(w + "val", "1")) if span is not None else 1
            return out_cells

        headers: dict[int, str] = {}
        for column, tc in cells_with_columns(rows[0]):
            text = "".join(t.text or "" for t in tc.iter(w + "t")).strip()
            if NOTE_COLUMN_HEADER.match(text):
                headers[column] = text
        if not headers:
            continue
        for row in rows[1:]:
            for column, tc in cells_with_columns(row):
                if column in headers:
                    for paragraph in tc.iter(w + "p"):
                        out[paragraph] = headers[column]
    return out


NOTE_LOCATION = re.compile(r"（表格单元格·.+?列）|（.+?列）$")


def note_lines_from_locations(locations: Sequence[str] | None) -> list[int]:
    if not locations:
        return []
    return [index for index, location in enumerate(locations, start=1) if NOTE_LOCATION.search(location)]


def markdown_note_cells(text: str) -> list[tuple[int, int, str]]:
    """(line, column, cell text) for body cells under a 说明/备注 header in Markdown tables."""
    cells: list[tuple[int, int, str]] = []
    lines = text.split("\n")
    index = 0
    while index + 1 < len(lines):
        header, separator = lines[index].strip(), lines[index + 1].strip()
        if header.startswith("|") and re.fullmatch(r"\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?", separator):
            names = [name.strip() for name in header.strip("|").split("|")]
            note_columns = {position for position, name in enumerate(names) if NOTE_COLUMN_HEADER.match(name)}
            row = index + 2
            while row < len(lines) and lines[row].strip().startswith("|"):
                raw = lines[row]
                offset = raw.index("|") + 1
                for position, value in enumerate(raw.strip().strip("|").split("|")):
                    start = raw.find(value, offset) if value else offset
                    if position in note_columns and value.strip():
                        cells.append((row + 1, start + 1, value.strip()))
                    offset = start + len(value) + 1
                row += 1
            index = row
            continue
        index += 1
    return cells


def xlsx_lines(path: Path) -> tuple[list[str], list[str]]:
    """Every text cell of every sheet (formulas excluded), plus sheet names."""
    try:
        import openpyxl
    except ImportError as error:  # pragma: no cover - environment dependent
        raise RuntimeError("scanning .xlsx requires openpyxl") from error
    workbook = openpyxl.load_workbook(path, data_only=False, read_only=True)
    lines: list[str] = []
    locations: list[str] = []
    for sheet in workbook.worksheets:
        lines.append(sheet.title)
        locations.append(f"工作表名 {sheet.title}")
        note_columns: dict[int, str] = {}
        for row in sheet.iter_rows():
            for cell in row:
                value = cell.value
                if isinstance(value, str) and value.strip() and not value.startswith("="):
                    lines.append(value.replace("\n", " ").strip())
                    column = getattr(cell, "column", None)
                    if NOTE_COLUMN_HEADER.match(value):
                        if column is not None:
                            note_columns[column] = value.strip()
                        locations.append(f"{sheet.title}!{cell.coordinate}")
                    elif column in note_columns:
                        locations.append(f"{sheet.title}!{cell.coordinate}（{note_columns[column]}列）")
                    else:
                        locations.append(f"{sheet.title}!{cell.coordinate}")
    workbook.close()
    return lines, locations


def load_client_text(path: Path) -> tuple[str, bytes, list[str] | None]:
    """Markdown is scanned as-is; DOCX/XLSX are flattened to one visible text unit per line
    so table cells and workbook cells get the same hard rules.  Returns (text, bytes, locations)."""
    data = path.read_bytes()
    suffix = path.suffix.lower()
    if suffix == ".docx":
        lines, locations = docx_lines(data)
    elif suffix in (".xlsx", ".xlsm"):
        lines, locations = xlsx_lines(path)
    else:
        return data.decode("utf-8"), data, None
    return "\n".join(lines) + "\n", data, locations


def attach_locations(report: dict[str, object], locations: Sequence[str] | None) -> None:
    if not locations:
        return
    for check in report["hard_checks"].values():  # type: ignore[union-attr]
        for match in check["matches"]:
            line = int(match["line"])
            if 1 <= line <= len(locations):
                match["location"] = locations[line - 1]


def line_starts(text: str) -> list[int]:
    starts = [0]
    starts.extend(match.end() for match in re.finditer(r"\n", text))
    return starts


def line_and_column(starts: Sequence[int], offset: int) -> tuple[int, int]:
    index = bisect.bisect_right(starts, offset) - 1
    return index + 1, offset - starts[index] + 1


def excerpt_for(text: str, start: int, end: int, width: int = 180) -> str:
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    excerpt = re.sub(r"\s+", " ", text[line_start:line_end]).strip()
    if len(excerpt) <= width:
        return excerpt
    match_position = max(0, start - line_start)
    left = max(0, match_position - width // 2)
    right = min(len(excerpt), left + width)
    clipped = excerpt[left:right]
    return ("…" if left else "") + clipped + ("…" if right < len(excerpt) else "")


def scan_rules(text: str, rules: Iterable[Rule]) -> list[dict[str, object]]:
    starts = line_starts(text)
    found: list[dict[str, object]] = []
    seen: set[tuple[int, int, str]] = set()
    for rule in rules:
        for match in rule.pattern.finditer(text):
            key = (match.start(), match.end(), rule.rule_id)
            if key in seen:
                continue
            if rule.keep is not None and not rule.keep(text, match):
                continue
            seen.add(key)
            line, column = line_and_column(starts, match.start())
            found.append(
                {
                    "rule_id": rule.rule_id,
                    "line": line,
                    "column": column,
                    "match": match.group(0),
                    "excerpt": excerpt_for(text, match.start(), match.end()),
                    "explanation": rule.explanation,
                }
            )
    found.sort(key=lambda item: (int(item["line"]), int(item["column"]), str(item["rule_id"])))
    return found


def term_counts(text: str, terms: Sequence[str]) -> Counter[str]:
    return Counter({term: text.count(term) for term in terms if text.count(term)})


def visible_length(text: str) -> int:
    cleaned = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", cleaned)
    cleaned = re.sub(r"[`*_~>#|]", "", cleaned)
    return len(re.sub(r"\s+", "", cleaned))


def markdown_narrative_paragraphs(text: str) -> list[str]:
    paragraphs: list[str] = []
    buffer: list[str] = []
    in_fence = False

    def flush() -> None:
        if not buffer:
            return
        paragraph = " ".join(part.strip() for part in buffer if part.strip()).strip()
        buffer.clear()
        if visible_length(paragraph) >= 20:
            paragraphs.append(paragraph)

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("```"):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not line:
            flush()
            continue
        if (
            re.match(r"^#{1,6}\s+", line)
            or re.match(r"^\|.*\|$", line)
            or re.match(r"^\s*(?:[-*+] |\d+[.)]\s+)", line)
            or line.startswith(">")
            or re.fullmatch(r"[-=_]{3,}", line)
            or re.search(r"\[\[(?:FIGURE|IMAGE|TABLE|CHART)[^\]]*\]\]", line, re.IGNORECASE)
        ):
            flush()
            continue
        buffer.append(line)
    flush()
    return paragraphs


def sentence_count(paragraph: str) -> int:
    """Count prose sentences for an advisory rhythm signal.

    Chinese/English full stops, question marks and exclamation marks delimit
    sentences. Semicolons deliberately remain inside a sentence because they
    are reported as a separate control-rhythm metric.
    """

    pieces = [
        piece
        for piece in re.split(r"[。！？!?]+[”’\"']?", paragraph)
        if visible_length(piece) > 0
    ]
    return len(pieces)


def paragraph_metrics(text: str) -> dict[str, object]:
    paragraphs = markdown_narrative_paragraphs(text)
    lengths = [visible_length(paragraph) for paragraph in paragraphs]
    if not lengths:
        return {
            "definition": "Markdown narrative paragraphs with at least 20 visible non-whitespace characters; headings, tables, lists, blockquotes, fenced code and figure placeholders excluded.",
            "count": 0,
            "median_visible_characters": None,
            "mean_visible_characters": None,
            "p90_visible_characters": None,
            "minimum_visible_characters": None,
            "maximum_visible_characters": None,
            "population_standard_deviation": None,
            "coefficient_of_variation": None,
            "exactly_one_sentence_paragraphs": 0,
            "exactly_one_sentence_share_pct": 0.0,
            "exactly_three_sentence_paragraphs": 0,
            "exactly_three_sentence_share_pct": 0.0,
        }
    sorted_lengths = sorted(lengths)
    p90_index = min(len(sorted_lengths) - 1, max(0, int(0.9 * len(sorted_lengths) + 0.999999) - 1))
    mean_length = float(statistics.fmean(lengths))
    standard_deviation = float(statistics.pstdev(lengths))
    sentence_counts = [sentence_count(paragraph) for paragraph in paragraphs]
    one_sentence = sentence_counts.count(1)
    three_sentences = sentence_counts.count(3)
    return {
        "definition": "Markdown narrative paragraphs with at least 20 visible non-whitespace characters; headings, tables, lists, blockquotes, fenced code and figure placeholders excluded.",
        "count": len(lengths),
        "median_visible_characters": round(float(statistics.median(lengths)), 1),
        "mean_visible_characters": round(mean_length, 1),
        "p90_visible_characters": sorted_lengths[p90_index],
        "minimum_visible_characters": min(lengths),
        "maximum_visible_characters": max(lengths),
        "population_standard_deviation": round(standard_deviation, 3),
        "coefficient_of_variation": round(standard_deviation / mean_length, 3) if mean_length else 0.0,
        "exactly_one_sentence_paragraphs": one_sentence,
        "exactly_one_sentence_share_pct": round(one_sentence * 100 / len(paragraphs), 1),
        "exactly_three_sentence_paragraphs": three_sentences,
        "exactly_three_sentence_share_pct": round(three_sentences * 100 / len(paragraphs), 1),
    }


def extract_auto_project_terms(text: str) -> list[str]:
    terms: list[str] = []
    heading = ""
    for raw_line in text.splitlines()[:80]:
        line = re.sub(r"^#{1,6}\s+", "", raw_line.strip())
        if len(line) >= 4 and ("项目" in line or "计划书" in line or "可行性研究报告" in line):
            heading = re.sub(r"[*_`]", "", line)
            break

    if heading:
        root = heading
        for suffix in (
            "商业计划书",
            "融资计划书",
            "可行性研究报告",
            "项目计划书",
            "计划书",
            "报告",
        ):
            if root.endswith(suffix):
                root = root[: -len(suffix)]
                break
        root = root.strip("“”《》【】　 ·•-—")
        if 2 <= len(root) <= 40:
            terms.append(root)
        if "项目" in root:
            prefix = root.split("项目", 1)[0].strip("·•-— ")
            if 2 <= len(prefix) <= 30:
                terms.append(prefix)
        for part in re.split(r"[·•—|/]+", root):
            part = part.strip()
            if 2 <= len(part) <= 18:
                terms.append(part)

    quoted = re.findall(r"[“《]([^”》\n]{2,18})[”》]", text)
    quoted_counts = Counter(quoted)
    terms.extend(term for term, count in quoted_counts.items() if count >= 2)

    unique: list[str] = []
    for term in terms:
        if term not in unique and not re.fullmatch(r"(?:项目|产品|团队|市场|计划)", term):
            unique.append(term)
    return unique[:12]


def density(count: int, denominator: int) -> float:
    return round(count * 1000 / denominator, 3) if denominator else 0.0


def nonspace_prefix(text: str, ratio: float = 0.15) -> str:
    """Return the shortest raw prefix containing ``ratio`` of visible text."""
    total = len(re.sub(r"\s+", "", text))
    target = max(1, round(total * ratio))
    visible = 0
    for index, character in enumerate(text):
        if not character.isspace():
            visible += 1
        if visible >= target:
            return text[: index + 1]
    return text


def style_metrics(text: str, project_terms: Sequence[str]) -> dict[str, object]:
    nonspace = len(re.sub(r"\s+", "", text))
    defensive = term_counts(text, DEFENSIVE_TERMS)
    actions = term_counts(text, ACTION_TERMS)
    workflow = term_counts(text, SOFT_WORKFLOW_TERMS)
    control_sequence = term_counts(text, CONTROL_SEQUENCE_TERMS)
    voice = term_counts(text, VOICE_TERMS)
    auto_terms = extract_auto_project_terms(text)
    combined_terms: list[str] = []
    for term in [*project_terms, *auto_terms]:
        if term and term not in combined_terms:
            combined_terms.append(term)
    specific = Counter({term: text.count(term) for term in combined_terms if text.count(term)})

    paragraphs = markdown_narrative_paragraphs(text)
    defensive_paragraphs = sum(1 for paragraph in paragraphs if any(term in paragraph for term in DEFENSIVE_TERMS))
    sentence_fragments = [
        fragment.strip()
        for paragraph in paragraphs
        for fragment in re.split(r"[。！？!?]+[”’\"']?", paragraph)
        if visible_length(fragment) > 0
    ]
    project_or_team_sentence_starts = sum(
        1 for fragment in sentence_fragments if re.match(r"^(?:本项目|项目|团队)", fragment)
    )
    chinese_semicolons = text.count("；")
    ascii_semicolons = text.count(";")
    front_basis = "\n".join(paragraphs) or text
    front = nonspace_prefix(front_basis)
    front_review = term_counts(front, FRONT_ROLE_REVIEW_TERMS)
    front_project = term_counts(front, FRONT_ROLE_PROJECT_TERMS)

    return {
        "decision_note": "All style metrics are review signals only and never cause a hard FAIL.",
        "defensive_language": {
            "total_occurrences": sum(defensive.values()),
            "density_per_1000_nonspace_characters": density(sum(defensive.values()), nonspace),
            "narrative_paragraphs_affected": defensive_paragraphs,
            "term_counts": dict(defensive.most_common()),
        },
        "paragraph_length": paragraph_metrics(text),
        "rhythm_and_control": {
            "semicolon_total": chinese_semicolons + ascii_semicolons,
            "chinese_semicolons": chinese_semicolons,
            "ascii_semicolons": ascii_semicolons,
            "control_sequence_total_occurrences": sum(control_sequence.values()),
            "control_sequence_density_per_1000_nonspace_characters": density(
                sum(control_sequence.values()), nonspace
            ),
            "control_sequence_term_counts": dict(control_sequence.most_common()),
            "note": "Semicolons and 先/再/若/决定 are advisory rhythm signals; context and genre determine whether revision is needed.",
        },
        "narrative_voice": {
            "term_counts": dict(voice.most_common()),
            "project_or_team_sentence_starts": project_or_team_sentence_starts,
            "project_or_team_sentence_start_share_pct": round(
                project_or_team_sentence_starts * 100 / len(sentence_fragments), 1
            ) if sentence_fragments else 0.0,
            "sentence_fragments_counted": len(sentence_fragments),
            "note": "团队/我们/项目 counts and sentence starts are prompts for a human voice review, not target quotas.",
        },
        "front_15_role_fit": {
            "definition": "First 15% of non-whitespace characters; advisory only. External competition business plans should establish the project before review/control language.",
            "visible_characters": len(re.sub(r"\s+", "", front)),
            "review_or_control_term_total": sum(front_review.values()),
            "review_or_control_term_counts": dict(front_review.most_common()),
            "project_value_term_total": sum(front_project.values()),
            "project_value_term_counts": dict(front_project.most_common()),
            "note": "Counts do not decide ROLE_FIT. A blind reader must judge the paragraph function and deliverable_mode.",
        },
        "workflow_risk_terms": {
            "total_occurrences": sum(workflow.values()),
            "density_per_1000_nonspace_characters": density(sum(workflow.values()), nonspace),
            "term_counts": dict(workflow.most_common()),
            "note": "These broad words require context review; unlike explicit hard rules, they do not fail the file automatically.",
        },
        "project_specificity": {
            "provided_terms": list(project_terms),
            "auto_detected_terms": auto_terms,
            "total_occurrences": sum(specific.values()),
            "density_per_1000_nonspace_characters": density(sum(specific.values()), nonspace),
            "term_counts": dict(specific.most_common()),
        },
        "action_language": {
            "total_occurrences": sum(actions.values()),
            "density_per_1000_nonspace_characters": density(sum(actions.values()), nonspace),
            "term_counts": dict(actions.most_common()),
        },
    }


# client_message（微信、短消息、会后确认消息，含写给中间人转发的第三人称说法）不启用的规则。
MESSAGE_ALLOWED_RULES = frozenset({"PROGRESS_TERM_IN_REPORT", "CLIENT_SOURCE_WORDING"})


def validate_text(
    text: str,
    *,
    source: str,
    source_bytes: bytes,
    project_terms: Sequence[str],
    document_type: str = "business_plan",
    note_lines: Collection[int] = (),
) -> dict[str, object]:
    hard_checks: dict[str, dict[str, object]] = {}
    failed_categories: list[str] = []
    hard_count = 0
    for category, rules in HARD_RULES.items():
        active_rules = rules
        if category == "frontstage_heading_terminology" and document_type != "business_plan":
            active_rules = tuple(
                rule for rule in rules if not rule.rule_id.startswith("BP_NONPROFESSIONAL_")
            )
        if category == "author_process_terms" and document_type in ("client_request", "client_message"):
            active_rules = tuple(rule for rule in active_rules if rule.rule_id != "MATERIAL_REQUEST_IN_REPORT")
        if document_type == "client_message":
            # 发给客户或中间人的消息可以说“待客户确认”“客户提供的资料已收到”“初稿下周五发您”。
            active_rules = tuple(rule for rule in active_rules if rule.rule_id not in MESSAGE_ALLOWED_RULES)
        matches = scan_rules(text, active_rules)
        hard_failure = bool(matches)
        if hard_failure:
            failed_categories.append(category)
        hard_count += len(matches)
        hard_checks[category] = {
            "hard_failure": hard_failure,
            "match_count": len(matches),
            "unique_line_count": len({int(item["line"]) for item in matches}),
            "matches": matches,
        }

    # 说明/备注列专项：DOCX/XLSX 由调用方给出整行是说明列单元格的行号，Markdown 表格在这里解析。
    note_cells: list[tuple[int, int, str]] = markdown_note_cells(text)
    text_lines = text.split("\n")
    for line_no in sorted(set(note_lines)):
        if 1 <= line_no <= len(text_lines):
            note_cells.append((line_no, 1, text_lines[line_no - 1]))
    note_matches: list[dict[str, object]] = []
    for line_no, column, cell_text in note_cells:
        for rule in TABLE_NOTE_RULES:
            for match in rule.pattern.finditer(cell_text):
                note_matches.append({
                    "rule_id": rule.rule_id, "line": line_no, "column": column + match.start(),
                    "match": match.group(0), "excerpt": cell_text[:180], "explanation": rule.explanation,
                })
    note_matches.sort(key=lambda item: (int(item["line"]), int(item["column"])))
    if note_matches:
        failed_categories.append("table_note_column_terms")
    hard_count += len(note_matches)
    hard_checks["table_note_column_terms"] = {
        "hard_failure": bool(note_matches),
        "match_count": len(note_matches),
        "unique_line_count": len({int(item["line"]) for item in note_matches}),
        "note_cells_scanned": len(note_cells),
        "matches": note_matches,
    }

    status = "FAIL" if failed_categories else "PASS"
    followup_gates = ["ROLE_FIT", "DECISION_FIT", "LANGUAGE_SYSTEM_FIT"]
    if document_type == "feasibility_study":
        followup_gates.extend(
            [
                "FS_ARGUMENTATION_VOICE_FIT",
                "FS_POSITIVE_ARGUMENTATION_FIT",
                "USER_FEEDBACK_REGRESSION_FIT",
            ]
        )
    return {
        "schema_version": "1.1",
        "validator": {"name": VALIDATOR_NAME, "version": VALIDATOR_VERSION},
        "source": {
            "path": source,
            "sha256": sha256_bytes(source_bytes),
            "bytes": len(source_bytes),
            "characters": len(text),
            "non_whitespace_characters": len(re.sub(r"\s+", "", text)),
            "line_count": len(text.splitlines()),
            "document_type": document_type,
        },
        "decision": {
            "status": status,
            "scope": "lexical_backstage_scan_only",
            "release_eligible": False,
            "required_followup_gates": followup_gates,
            "hard_failure_count": hard_count,
            "hard_failure_categories": failed_categories,
            "basis": "Explicit backstage artifacts, nonprofessional frontstage headings and unresolved placeholders are lexical hard failures. Defensive-language and role signals require separate fail-closed review; this result alone is never release-eligible.",
        },
        "hard_checks": hard_checks,
        "style_metrics": style_metrics(text, project_terms),
    }


def human_summary(report: dict[str, object]) -> str:
    decision = report["decision"]
    source = report["source"]
    hard_checks = report["hard_checks"]
    style = report["style_metrics"]
    assert isinstance(decision, dict)
    assert isinstance(source, dict)
    assert isinstance(hard_checks, dict)
    assert isinstance(style, dict)

    lines = [
        f"CLIENT_CLEAN_LEXICAL_{decision['status']}",
        "Scope: lexical backstage scan only; NOT a client-language or release PASS",
        "Release eligibility from this script alone: NOT_ASSESSED",
        f"Required next gates: {', '.join(decision['required_followup_gates'])}",
        f"Source: {source['path']}",
        f"SHA-256: {source['sha256']}",
        f"Hard blockers: {decision['hard_failure_count']} matches across {len(decision['hard_failure_categories'])} categories",
    ]
    for category, raw_check in hard_checks.items():
        assert isinstance(raw_check, dict)
        lines.append(
            f"- {category}: {raw_check['match_count']} matches / {raw_check['unique_line_count']} lines"
            + (" [HARD FAIL]" if raw_check["hard_failure"] else "")
        )
        matches = raw_check.get("matches", [])
        assert isinstance(matches, list)
        for match in matches[:3]:
            assert isinstance(match, dict)
            lines.append(f"  line {match['line']}: {match['match']!r}")

    defensive = style["defensive_language"]
    paragraph = style["paragraph_length"]
    workflow = style["workflow_risk_terms"]
    specificity = style["project_specificity"]
    actions = style["action_language"]
    rhythm = style["rhythm_and_control"]
    voice = style["narrative_voice"]
    front_role = style["front_15_role_fit"]
    for item in (defensive, paragraph, workflow, specificity, actions, rhythm, voice, front_role):
        assert isinstance(item, dict)
    lines.extend(
        [
            "Style signals (advisory; never hard-fail by themselves):",
            f"- defensive terms: {defensive['total_occurrences']} ({defensive['density_per_1000_nonspace_characters']}/1,000 nonspace chars)",
            f"- broad workflow-risk terms: {workflow['total_occurrences']} ({workflow['density_per_1000_nonspace_characters']}/1,000)",
            f"- narrative paragraphs: {paragraph['count']}; median {paragraph['median_visible_characters']}, mean {paragraph['mean_visible_characters']} visible chars; CV {paragraph['coefficient_of_variation']}",
            f"- exactly-three-sentence paragraphs: {paragraph['exactly_three_sentence_paragraphs']} ({paragraph['exactly_three_sentence_share_pct']}%)",
            f"- semicolons: {rhythm['semicolon_total']}; 先/再/若/决定: {rhythm['control_sequence_total_occurrences']} ({rhythm['control_sequence_density_per_1000_nonspace_characters']}/1,000)",
            f"- voice terms (团队/我们/项目/本项目): {voice['term_counts']}; project/team sentence starts: {voice['project_or_team_sentence_starts']} ({voice['project_or_team_sentence_start_share_pct']}%)",
            f"- front 15% ROLE_FIT signals: review/control {front_role['review_or_control_term_total']} {front_role['review_or_control_term_counts']}; project/value {front_role['project_value_term_total']} {front_role['project_value_term_counts']}",
            f"- project-name/specific terms: {specificity['total_occurrences']} ({specificity['density_per_1000_nonspace_characters']}/1,000)",
            f"- action terms: {actions['total_occurrences']} ({actions['density_per_1000_nonspace_characters']}/1,000)",
            "Decision rule: explicit backstage leakage, nonprofessional frontstage headings or unresolved placeholders => lexical FAIL. A lexical PASS remains non-release-eligible until the required role, positive-argumentation and feedback-regression gates pass on the same SHA.",
        ]
    )
    return "\n".join(lines)


def run_self_test() -> dict[str, object]:
    safe = """# 家乡酸枣校园茶饮项目商业计划书

项目将连接家乡原料与校园消费场景，先完成小范围口味测试，再根据复购情况优化产品。
"""
    advisory_only = """# 家乡酸枣校园茶饮项目商业计划书

验证门槛用于检查项目条件，达不到时暂停并复核输入。
""" + (
        "\n团队先看晚间需求；再记录真实选择。"
        "若反馈稳定，我们决定扩大验证。"
        "这不是一次性活动，而是连续的用户验证计划。\n"
    )
    professional_heading_boundary = """# 港口配套工程商业计划书

## 1.2 项目定位

## 1.3 应用对象与应用场景

## 1.4 产品功能与服务内容

## 5.3 交付组织与验收流程

## 6.2 采购主体与合同范围
"""
    unsafe_cases = {
        "evidence_labels": safe + "\n[事实-来源自述] 发起人在外地求学。\n",
        "internal_workflow": safe + "\n当前材料只能支持试卖阶段。\n",
        "model_qa_hash": safe + "\n参数版本：V3-M1；QA: PASS。\n",
        "unresolved_placeholders": safe + "\n[[FIGURE:business-loop]]\n",
        "author_self_defense": safe + "\n为了不编造，本文不写具体团队。\n",
        "frontstage_heading_terminology": safe + "\n## 1.2 项目定位与购买对象\n\n## 1.3 核心方案与交付结构\n",
        "writing_instruction_echo": safe + "\n下季度计划推进客户验证，不把计划内容提前写成已经完成的成果。\n",
        "suite_promotion_leak": safe + "\n如需帮助请加北冥老师微信 kkhh097。\n",
        "source_attribution_labels": safe + "\n座式叉车 30 万美元（客户测算表：12 台 × 2.5 万美元）。\n",
    }
    source_label_cases = {
        "client_provided": "主要数据：客户提供《新仓投资预测》。",
        "pending_client": "贷款利率 6.5%（待客户确认）。",
        "source_colon": "数据来源：客户。",
        "design_assumption": "利率按设计假设 6.5% 计。",
        "source_tier": "来源层级：客户事实",
        "model_year": "模型第 2—11 年对应运营期。",
    }
    source_label_boundary = safe + "\n项目为客户提供入仓、贴标和一件代发服务，客户确认收货后结算；目标客户为跨境电商卖家，向客户提供库存查询。\n"
    rule_echo_cases = {
        "write_as": "试点结果不将阶段目标表述为最终成效。",
        "premature": "客户验证尚在推进，避免提前写成已落地。",
        "faithful": "本季度数据均如实表述，未作调整。",
        "wording": "关于订单的措辞应保持谨慎。",
        "section_scope": "本节不展开技术细节。",
        "convert_as": "没有历史故障率时，不应把可能的运维改善换算成具体节约金额。",
    }
    rule_echo_boundary = safe + "\n我们不把短期补贴当作长期收入，也不把试点订单视为稳定需求。本季度完成两批次试产，下季度将推进客户验证。报告不涉及施工图设计。合同条款的措辞上需要贵方法务确认吗？\n"
    heading_syntax_cases = {
        "setext": safe + "\n项目定位与购买对象\n------------------\n",
        "html": safe + "\n<h2>核心方案与交付结构</h2>\n",
        "plain_numbered": safe + "\n1.5 客户购买对象卡\n",
        "new_backstage_field": safe + "\n2.1 frontstage_heading_map\n",
        "payer_field": safe + "\n2.2 payer\n",
        "buyer_job_field": safe + "\n2.3 buyer_job\n",
        "external_product_identity_field": safe + "\n2.4 external_product_identity\n",
        "short_standalone_label": safe + "\n港筑云枢——项目定位与购买对象专题\n",
        "toc_label": safe + "\n目录：1.2 项目定位与购买对象……5\n",
        "table_caption": safe + "\n表1-2 核心方案与交付结构\n",
    }
    pending_placeholder_cases = {
        "exact_data": "[待补数据]",
        "exact_evidence": "[待补证据]",
        "exact_material": "[待补材料]",
        "exact_verify": "[待核实]",
        "exact_client_confirm": "[待客户确认]",
        "ascii_colon_detail": "[待补数据:价格]",
        "fullwidth_colon_detail": "【待补证据：检测报告】",
        "hyphen_detail": "[待补材料-供应商报价]",
        "em_dash_detail": "【待核实—渠道数量】",
        "parenthetical_detail": "[待客户确认（首店地点）]",
    }

    safe_report = validate_text(safe, source="<self-test-safe>", source_bytes=safe.encode(), project_terms=())
    advisory_report = validate_text(
        advisory_only,
        source="<self-test-advisory>",
        source_bytes=advisory_only.encode(),
        project_terms=(),
    )
    professional_heading_report = validate_text(
        professional_heading_boundary,
        source="<self-test-professional-heading-boundary>",
        source_bytes=professional_heading_boundary.encode(),
        project_terms=(),
    )
    failures: list[str] = []
    if safe_report["decision"]["status"] != "PASS":
        failures.append("safe fixture did not PASS")
    if advisory_report["decision"]["status"] != "PASS":
        failures.append("advisory style terms incorrectly caused a hard FAIL")
    if professional_heading_report["decision"]["status"] != "PASS":
        failures.append("professional frontstage heading boundary did not PASS")
    advisory_style = advisory_report["style_metrics"]
    if advisory_style["paragraph_length"]["exactly_three_sentence_paragraphs"] < 1:
        failures.append("advisory fixture did not report an exactly-three-sentence paragraph")
    if advisory_style["rhythm_and_control"]["semicolon_total"] < 1:
        failures.append("advisory fixture did not report semicolons")
    if advisory_style["rhythm_and_control"]["control_sequence_total_occurrences"] < 4:
        failures.append("advisory fixture did not report 先/再/若/决定")
    advisory_voice = advisory_style["narrative_voice"]["term_counts"]
    if advisory_voice.get("团队", 0) < 1 or advisory_voice.get("我们", 0) < 1:
        failures.append("advisory fixture did not report 团队/我们 voice terms")
    if advisory_style["front_15_role_fit"]["review_or_control_term_total"] < 1:
        failures.append("advisory fixture did not report front-15 ROLE_FIT review/control terms")

    case_results: dict[str, str] = {}
    for expected_category, sample in unsafe_cases.items():
        report = validate_text(
            sample,
            source=f"<self-test-{expected_category}>",
            source_bytes=sample.encode(),
            project_terms=(),
        )
        status = str(report["decision"]["status"])
        case_results[expected_category] = status
        if status != "FAIL":
            failures.append(f"unsafe fixture {expected_category} did not FAIL")
        failed_categories = report["decision"]["hard_failure_categories"]
        if expected_category not in failed_categories:
            failures.append(f"unsafe fixture {expected_category} did not hit its expected category")

    pending_results: dict[str, str] = {}
    for case_name, placeholder in pending_placeholder_cases.items():
        sample = safe + "\n" + placeholder + "\n"
        report = validate_text(
            sample,
            source=f"<self-test-pending-{case_name}>",
            source_bytes=sample.encode(),
            project_terms=(),
        )
        status = str(report["decision"]["status"])
        pending_results[case_name] = status
        matches = report["hard_checks"]["unresolved_placeholders"]["matches"]
        rule_ids = {str(item["rule_id"]) for item in matches}
        if status != "FAIL":
            failures.append(f"pending placeholder fixture {case_name} did not FAIL")
        if "EXTERNAL_PENDING_PLACEHOLDER" not in rule_ids:
            failures.append(
                f"pending placeholder fixture {case_name} did not hit EXTERNAL_PENDING_PLACEHOLDER"
            )

    rule_echo_results: dict[str, str] = {}
    for case_name, sentence in rule_echo_cases.items():
        sample = safe + "\n" + sentence + "\n"
        report = validate_text(sample, source=f"<self-test-rule-echo-{case_name}>",
                               source_bytes=sample.encode(), project_terms=())
        rule_echo_results[case_name] = str(report["decision"]["status"])
        if "writing_instruction_echo" not in report["decision"]["hard_failure_categories"]:
            failures.append(f"rule-echo fixture {case_name} did not hit writing_instruction_echo")
    boundary_report = validate_text(rule_echo_boundary, source="<self-test-rule-echo-boundary>",
                                    source_bytes=rule_echo_boundary.encode(), project_terms=())
    if boundary_report["decision"]["status"] != "PASS":
        failures.append("business statements without writing verbs must not be treated as rule echoes")
    source_label_results: dict[str, str] = {}
    for case_name, sentence in source_label_cases.items():
        sample = safe + "\n" + sentence + "\n"
        report = validate_text(sample, source=f"<self-test-source-label-{case_name}>",
                               source_bytes=sample.encode(), project_terms=())
        source_label_results[case_name] = str(report["decision"]["status"])
        if "source_attribution_labels" not in report["decision"]["hard_failure_categories"]:
            failures.append(f"source-label fixture {case_name} did not hit source_attribution_labels")
    source_boundary_report = validate_text(source_label_boundary, source="<self-test-source-label-boundary>",
                                           source_bytes=source_label_boundary.encode(), project_terms=())
    if source_boundary_report["decision"]["status"] != "PASS":
        failures.append("business uses of 客户 (为客户提供服务、客户确认收货) must not be source labels")
    # DOCX table cell / XLSX cell extraction: the SAV regression must be caught outside Markdown.
    docx_buffer = io.BytesIO()
    with zipfile.ZipFile(docx_buffer, "w") as archive:
        archive.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{W_NS}"><w:body><w:p><w:r><w:t>项目投资估算表</w:t></w:r></w:p>'
            "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>座式叉车</w:t></w:r></w:p></w:tc>"
            "<w:tc><w:p><w:r><w:t>客户测算表：12 台 × 2.5 万美元</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
            "</w:body></w:document>",
        )
        archive.writestr(
            "word/header1.xml",
            f'<w:hdr xmlns:w="{W_NS}"><w:p><w:r><w:t>某项目可行性研究报告</w:t></w:r></w:p></w:hdr>',
        )
    docx_lines_found, docx_locations = docx_lines(docx_buffer.getvalue())
    docx_text = "\n".join(docx_lines_found) + "\n"
    docx_report = validate_text(docx_text, source="<self-test-docx>", source_bytes=docx_buffer.getvalue(),
                                project_terms=(), document_type="feasibility_study")
    attach_locations(docx_report, docx_locations)
    docx_matches = docx_report["hard_checks"]["source_attribution_labels"]["matches"]
    if not docx_matches or "表格单元格" not in str(docx_matches[0].get("location", "")):
        failures.append("DOCX table-cell source label was not caught with a table-cell location")
    if "某项目可行性研究报告" not in docx_text:
        failures.append("DOCX header text was not extracted")
    xlsx_status = "SKIPPED_NO_OPENPYXL"
    try:
        import openpyxl
        import tempfile
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.title = "基础数据表"
        sheet["B4"], sheet["F4"], sheet["C5"] = "计算期", "设计假设", "=B4"
        with tempfile.TemporaryDirectory() as tmp:
            xlsx_path = Path(tmp) / "fixture.xlsx"
            workbook.save(xlsx_path)
            xlsx_text, xlsx_bytes, xlsx_locations = load_client_text(xlsx_path)
        xlsx_report = validate_text(xlsx_text, source="<self-test-xlsx>", source_bytes=xlsx_bytes,
                                    project_terms=(), document_type="feasibility_study")
        attach_locations(xlsx_report, xlsx_locations)
        xlsx_matches = xlsx_report["hard_checks"]["source_attribution_labels"]["matches"]
        xlsx_status = str(xlsx_report["decision"]["status"])
        if not xlsx_matches or xlsx_matches[0].get("location") != "基础数据表!F4":
            failures.append("XLSX source-tier cell was not caught at 基础数据表!F4")
        if "=B4" in xlsx_text:
            failures.append("XLSX formulas must not be scanned as visible text")
    except ImportError:
        pass
    outline_internal_cases = {
        "internal_workflow": "\n冻结字段：报告按统一章节编写。\n",
        "internal_workflow_bid": "\n附：承诺确认清单（共11条）。\n",
        "model_qa_hash": "\n交付范围 delivery_scope=outline_only。\n",
        "model_qa_hash_colon": "\n- outline_source_sha：0edc5c91\n",
        "model_qa_hash_numbered_colon": "\n1. **outline_profile**：统一章节\n",
        "writing_instruction_echo": "\n1.3.1 编制依据（逐条列文件名称和原件文号；无文号不补造）\n",
    }
    for expected_category, line in outline_internal_cases.items():
        sample = safe + line
        report = validate_text(sample, source=f"<self-test-outline-internal-{expected_category}>",
                               source_bytes=sample.encode(), project_terms=())
        if expected_category.split("_colon")[0].removesuffix("_numbered").removesuffix("_bid") not in report["decision"]["hard_failure_categories"]:
            failures.append(f"outline internal-note fixture {expected_category} did not hit its category")
    outline_boundary = safe + (
        "\n资料来源：https://www.example.gov.cn/policy_2024/notice_01.html?file_id=3 与 data/raw_files/list.csv，"
        "联系邮箱 project_office@example.com。\n"
        "权益资本成本 R_e 与所得税率 T_c 按行业口径取值；NO_x、SO_2 排放执行国家标准。"
        "平台接口 user_id 由客户系统分配；仅在必要时保留备用通道，承诺不编造数据。\n"
        "时间安排：8:30 签到，会议主题：项目推进。\n"
    )
    if validate_text(outline_boundary, source="<self-test-outline-boundary>", source_bytes=outline_boundary.encode(),
                     project_terms=())["decision"]["status"] != "PASS":
        failures.append("underscores inside URLs or file paths must not count as internal field names")
    other_report = validate_text(safe, source="<self-test-other-type>", source_bytes=safe.encode(),
                                 project_terms=(), document_type="other")
    if other_report["decision"]["status"] != "PASS":
        failures.append("document_type=other safe fixture did not PASS")

    heading_syntax_results: dict[str, str] = {}
    for case_name, sample in heading_syntax_cases.items():
        report = validate_text(
            sample,
            source=f"<self-test-heading-{case_name}>",
            source_bytes=sample.encode(),
            project_terms=(),
            document_type="business_plan",
        )
        status = str(report["decision"]["status"])
        heading_syntax_results[case_name] = status
        if status != "FAIL" or "frontstage_heading_terminology" not in report["decision"]["hard_failure_categories"]:
            failures.append(f"heading syntax fixture {case_name} did not hit the frontstage heading gate")

    non_business_sample = "## 购买对象分析\n\n本节分析设备采购中的购买对象与合同边界。\n"
    non_business_report = validate_text(
        non_business_sample,
        source="<self-test-non-business-heading>",
        source_bytes=non_business_sample.encode(),
        project_terms=(),
        document_type="feasibility_study",
    )
    if non_business_report["decision"]["status"] != "PASS":
        failures.append("business-plan-only heading terminology rule leaked into another document type")

    feasibility_named_failure = """# 第三章 项目需求分析与产出方案

## 3.2 市场需求与区域供给

数据反映区域农产品供给基础，但不直接等同于本项目租赁需求。

18元/平方米·月和60%出租率不能写成区域市场均价或已实现出租率。
"""
    feasibility_lexical_report = validate_text(
        feasibility_named_failure,
        source="<self-test-feasibility-positive-required>",
        source_bytes=feasibility_named_failure.encode(),
        project_terms=(),
        document_type="feasibility_study",
    )
    feasibility_decision = feasibility_lexical_report["decision"]
    if feasibility_decision["status"] != "PASS":
        failures.append("positive-argumentation fixture should remain a lexical PASS")
    if feasibility_decision.get("release_eligible") is not False:
        failures.append("lexical PASS incorrectly became release eligible")
    if "FS_POSITIVE_ARGUMENTATION_FIT" not in feasibility_decision.get("required_followup_gates", []):
        failures.append("feasibility lexical PASS did not require FS_POSITIVE_ARGUMENTATION_FIT")

    result = {
        "self_test": "FAIL" if failures else "PASS",
        "validator_version": VALIDATOR_VERSION,
        "safe_fixture": str(safe_report["decision"]["status"]),
        "advisory_only_fixture": str(advisory_report["decision"]["status"]),
        "professional_heading_boundary_fixture": str(professional_heading_report["decision"]["status"]),
        "unsafe_fixtures": case_results,
        "source_label_fixtures": source_label_results,
        "source_label_boundary_fixture": str(source_boundary_report["decision"]["status"]),
        "docx_table_cell_fixture": str(docx_report["decision"]["status"]),
        "xlsx_cell_fixture": xlsx_status,
        "heading_syntax_fixtures": heading_syntax_results,
        "non_business_heading_scope_fixture": str(non_business_report["decision"]["status"]),
        "feasibility_named_failure_lexical_fixture": {
            "lexical_status": str(feasibility_decision["status"]),
            "release_eligible": feasibility_decision.get("release_eligible"),
            "required_followup_gates": feasibility_decision.get("required_followup_gates"),
        },
        "pending_placeholder_fixtures": pending_results,
        "rule_echo_fixtures": rule_echo_results,
        "rule_echo_boundary_fixture": str(boundary_report["decision"]["status"]),
        "other_document_type_fixture": str(other_report["decision"]["status"]),
        "failures": failures,
    }
    if failures:
        raise AssertionError("; ".join(failures))
    return result


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate a client clean copy (Markdown, DOCX or XLSX); text summary goes to stderr and JSON to stdout."
    )
    parser.add_argument(
        "markdown", nargs="?", type=Path,
        help="Markdown, .docx (incl. table cells/headers/footers) or .xlsx (all text cells) to validate",
    )
    parser.add_argument(
        "--project-term",
        action="append",
        default=[],
        help="Project-specific name to count as an advisory metric; repeatable",
    )
    parser.add_argument("--json-output", type=Path, help="Also write the JSON report to this path")
    parser.add_argument("--text-output", type=Path, help="Also write the human-readable summary to this path")
    parser.add_argument(
        "--document-type",
        choices=(
            "business_plan", "financing_plan", "feasibility_study",
            "due_diligence", "implementation_plan", "project_proposal", "client_request", "client_message", "other",
        ),
        help="Required outside --self-test; scopes document-type-specific clean-copy rules. "
             "project_proposal = 项目建议书; 方案类文稿（运营方案、策划方案等）用 implementation_plan. "
             "Use other for reports outside the Beiming document types (e.g. quarterly reports). "
             "client_request = 填写式资料清单等交给客户的文件（允许“请提供/需提供…资料”）; "
             "client_message = 发给客户或中间人的微信、短消息、会后确认消息（另允许“待客户确认”“客户提供的资料”“初稿”“沟通记录”“本轮修改”等进度说法）.",
    )
    parser.add_argument("--self-test", action="store_true", help="Run built-in pass/fail fixtures")
    return parser.parse_args(argv)


def write_optional(path: Path | None, content: str) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    if args.self_test:
        result = run_self_test()
        print("SELF_TEST_OK", file=sys.stderr)
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    if args.markdown is None:
        print("error: markdown path is required unless --self-test is used", file=sys.stderr)
        return 2
    if args.document_type is None:
        print("error: --document-type is required unless --self-test is used", file=sys.stderr)
        return 2
    path = args.markdown.expanduser().resolve()
    if not path.is_file():
        print(f"error: file not found: {path}", file=sys.stderr)
        return 2

    try:
        text, source_bytes, locations = load_client_text(path)
    except UnicodeDecodeError as error:
        print(f"error: Markdown must be UTF-8: {path}: {error}", file=sys.stderr)
        return 2
    except (zipfile.BadZipFile, ET.ParseError, RuntimeError) as error:
        print(f"error: cannot read {path}: {error}", file=sys.stderr)
        return 2

    report = validate_text(
        text,
        source=str(path),
        source_bytes=source_bytes,
        project_terms=tuple(args.project_term),
        document_type=args.document_type,
        note_lines=note_lines_from_locations(locations),
    )
    attach_locations(report, locations)
    summary = human_summary(report)
    json_text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    text_text = summary + "\n"
    write_optional(args.json_output, json_text)
    write_optional(args.text_output, text_text)
    print(summary, file=sys.stderr)
    sys.stdout.write(json_text)
    return 1 if report["decision"]["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
