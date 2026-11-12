#!/usr/bin/env python3
"""Stream-search a ppt-element-catalog ``elements.jsonl`` file.

The reader is deliberately bounded: it keeps only the best ``--limit`` rows
in a min-heap and never materializes the full catalog in memory.

Examples:

    python3 search_ppt_elements.py elements.jsonl 登记 图标 --kind group --top-level
    python3 search_ppt_elements.py elements.jsonl 路径 动画 --animated --risk high --json
    python3 search_ppt_elements.py elements.jsonl --kind picture --import-status supported
"""

from __future__ import annotations

import argparse
import heapq
import json
import re
import shlex
import sys
import unicodedata
from contextlib import nullcontext
from pathlib import Path
from typing import Any, Iterable, Iterator, TextIO


VERSION = "0.1.0"

FIELD_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("semantic_hint", 9.0),
    ("context_text", 6.0),
    ("tags", 7.0),
    ("name", 4.0),
    ("page_title", 4.0),
    ("path", 2.0),
)

HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]+")
TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_.+%/-]*|[\u3400-\u4dbf\u4e00-\u9fff]+")
NON_WORD_RE = re.compile(r"[^a-z0-9\u3400-\u4dbf\u4e00-\u9fff]+")

# These conversational terms add little retrieval precision.  They are
# removed only from generated n-grams; an exact field phrase can still match.
STOP_TERMS = {
    "一个",
    "一些",
    "这个",
    "那个",
    "帮我",
    "给我",
    "想要",
    "需要",
    "可以",
    "适合",
    "用于",
    "查找",
    "寻找",
    "看看",
}


class CliError(RuntimeError):
    """Expected command-line or catalog error."""


def normalized_text(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def compact_text(value: object) -> str:
    return NON_WORD_RE.sub("", normalized_text(value))


def first_text(*values: object) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def string_list(value: object) -> list[str]:
    if isinstance(value, str):
        return [value] if value.strip() else []
    if not isinstance(value, (list, tuple, set)):
        return []
    result: list[str] = []
    for item in value:
        if isinstance(item, str) and item.strip():
            result.append(item.strip())
    return result


def query_terms(query: str) -> tuple[str, dict[str, float]]:
    """Return a compact phrase plus weighted ASCII/CJK terms.

    Chinese input is commonly unsegmented.  The whole run is retained and
    2-character grams are added, so ``登记图标`` can match a field containing
    ``登记 / 注册图标`` without a third-party tokenizer.
    """

    normalized = normalized_text(query)
    phrase = compact_text(normalized)
    terms: dict[str, float] = {}

    def add(term: str, weight: float) -> None:
        term = compact_text(term)
        if not term or term in STOP_TERMS:
            return
        if term.isascii() and len(term) == 1 and not term.isdigit():
            return
        terms[term] = max(terms.get(term, 0.0), weight)

    for token in TOKEN_RE.findall(normalized):
        if HAN_RE.fullmatch(token):
            if len(token) <= 8:
                add(token, min(2.5, 1.0 + len(token) / 4.0))
            if len(token) >= 3:
                for index in range(len(token) - 1):
                    add(token[index : index + 2], 1.0)
            else:
                add(token, 1.5)
        else:
            add(token, min(2.5, 1.0 + len(token) / 8.0))

    return phrase, terms


def nested_dict(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def record_fields(record: dict[str, Any]) -> dict[str, str]:
    source = nested_dict(record.get("source"))
    retrieval = nested_dict(record.get("retrieval"))
    content = nested_dict(record.get("content"))

    semantic_hint = first_text(
        retrieval.get("semantic_hint"),
        retrieval.get("semantic_label"),
        record.get("semantic_hint"),
        record.get("semantic_label"),
    )
    context_text = first_text(
        retrieval.get("context_text"),
        record.get("context_text"),
        retrieval.get("search_text"),
        content.get("plain_text"),
    )

    tags: list[str] = []
    for value in (
        retrieval.get("auto_tags"),
        retrieval.get("manual_tags"),
        retrieval.get("tags"),
        record.get("tags"),
        record.get("query_tags"),
    ):
        tags.extend(string_list(value))

    name = first_text(
        content.get("name"),
        source.get("shape_name"),
        record.get("name"),
        record.get("shape_name"),
    )
    page_title = first_text(
        retrieval.get("page_title"),
        source.get("page_title"),
        source.get("slide_title"),
        record.get("page_title"),
        record.get("title_guess"),
    )
    relative_path = first_text(
        source.get("relative_path"),
        record.get("relative_path"),
        record.get("deck_relative_path"),
    )

    return {
        "semantic_hint": semantic_hint,
        "context_text": context_text,
        "tags": " ".join(dict.fromkeys(tags)),
        "name": name,
        "page_title": page_title,
        "path": relative_path,
    }


def score_record(
    fields: dict[str, str], phrase: str, terms: dict[str, float]
) -> tuple[float, float, list[str], list[str]]:
    """Return raw score, normalized candidate score, fields, and query terms hit."""

    if not phrase and not terms:
        return 0.0, 0.0, [], []

    total_term_weight = sum(terms.values()) or 1.0
    raw_score = 0.0
    matched_fields: list[str] = []
    all_hits: set[str] = set()

    for field_name, field_weight in FIELD_WEIGHTS:
        compact = compact_text(fields.get(field_name, ""))
        if not compact:
            continue
        hits = {term for term in terms if term in compact}
        phrase_hit = bool(phrase and len(phrase) >= 2 and phrase in compact)
        if not hits and not phrase_hit:
            continue
        matched_fields.append(field_name)
        all_hits.update(hits)
        coverage = sum(terms[term] for term in hits) / total_term_weight
        raw_score += field_weight * coverage
        if phrase_hit:
            raw_score += field_weight * 0.5

    overall_coverage = sum(terms[term] for term in all_hits) / total_term_weight
    raw_score += 3.0 * overall_coverage
    maximum = sum(weight for _name, weight in FIELD_WEIGHTS) * 1.5 + 3.0
    candidate_score = min(1.0, raw_score / maximum) if maximum else 0.0
    return raw_score, candidate_score, matched_fields, sorted(all_hits)


def parse_csv_filters(values: list[str] | None) -> set[str]:
    result: set[str] = set()
    for value in values or []:
        for item in value.split(","):
            item = normalized_text(item)
            if item:
                result.add(item)
    return result


def parse_tristate(value: str) -> bool | None:
    normalized = normalized_text(value)
    if normalized in {"true", "1", "yes", "y", "是", "有"}:
        return True
    if normalized in {"false", "0", "no", "n", "否", "无"}:
        return False
    if normalized in {"any", "all", "任意", "全部"}:
        return None
    raise argparse.ArgumentTypeError(
        "expected true/false/any (also accepts yes/no, 1/0, 是/否)"
    )


def positive_integer(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def bool_value(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in {0, 1}:
        return bool(value)
    if isinstance(value, str):
        try:
            return parse_tristate(value)
        except argparse.ArgumentTypeError:
            return None
    return None


def record_is_animated(record: dict[str, Any]) -> bool:
    if normalized_text(record.get("kind")) == "timing":
        return True
    animation = nested_dict(record.get("animation"))
    # ``present_on_slide`` only says the page owns a timing tree; it does not
    # prove this particular visual element is a target.
    if bool_value(animation.get("targeted")) is True:
        return True
    count = animation.get("direct_target_count")
    if isinstance(count, (int, float)) and count > 0:
        return True
    effects = animation.get("effect_summaries")
    return isinstance(effects, list) and bool(effects)


def record_top_level(record: dict[str, Any]) -> bool | None:
    source = nested_dict(record.get("source"))
    return bool_value(source.get("is_top_level", record.get("is_top_level")))


def import_status(record: dict[str, Any]) -> str:
    details = nested_dict(record.get("importability"))
    return normalized_text(details.get("status", record.get("import_status")))


def import_risk(record: dict[str, Any]) -> str:
    details = nested_dict(record.get("importability"))
    return normalized_text(details.get("risk", record.get("import_risk")))


def import_mode(record: dict[str, Any]) -> str:
    details = nested_dict(record.get("importability"))
    return normalized_text(details.get("mode", record.get("import_mode")))


def record_matches_filters(
    record: dict[str, Any],
    *,
    kinds: set[str],
    animated: bool | None,
    statuses: set[str],
    risks: set[str],
    top_level: bool | None,
) -> bool:
    if kinds and normalized_text(record.get("kind")) not in kinds:
        return False
    if animated is not None and record_is_animated(record) is not animated:
        return False
    if statuses and import_status(record) not in statuses:
        return False
    if risks and import_risk(record) not in risks:
        return False
    if top_level is not None and record_top_level(record) is not top_level:
        return False
    return True


def source_number(source: dict[str, Any], record: dict[str, Any]) -> int | None:
    for value in (
        source.get("slide_number"),
        source.get("template_page"),
        source.get("source_slide"),
        record.get("slide_number"),
        record.get("template_page"),
        record.get("source_slide"),
    ):
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, str) and value.isdigit():
            return int(value)
    return None


def source_shape_id(source: dict[str, Any], record: dict[str, Any]) -> int | None:
    for value in (source.get("shape_id"), record.get("shape_id")):
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, str) and value.isdigit():
            return int(value)
    return None


def copy_details(record: dict[str, Any]) -> tuple[bool, str | None, str | None]:
    details = nested_dict(record.get("copy"))
    declared_ready = bool_value(details.get("ready")) is True
    argv = details.get("command_argv")
    display = first_text(details.get("command_display"), record.get("copy_command"))
    command: str | None = None
    ready = bool(
        declared_ready
        and isinstance(argv, list)
        and argv
        and all(isinstance(item, str) for item in argv)
    )
    if ready:
        command = shlex.join(argv)
    elif declared_ready:
        note = "记录标记 ready，但缺少有效 command_argv；已按 fail-closed 禁用"
        if display:
            note += f"（说明：{display}）"
        return False, None, note
    note = None if ready else (display or "当前记录没有安全的可执行复制命令")
    return ready, command, note


def make_result(
    record: dict[str, Any],
    *,
    raw_score: float,
    candidate_score: float,
    matched_fields: list[str],
    matched_terms: list[str],
) -> dict[str, Any]:
    source = nested_dict(record.get("source"))
    fields = record_fields(record)
    retrieval = nested_dict(record.get("retrieval"))
    preview = nested_dict(record.get("preview"))
    copy_ready, copy_command, copy_note = copy_details(record)
    inherited_reason = first_text(
        retrieval.get("selection_reason"), record.get("selection_reason")
    )
    dynamic_reason = (
        "命中字段：" + "、".join(matched_fields)
        if matched_fields
        else "仅按筛选条件入选"
    )
    selection_reason = (
        f"{dynamic_reason}；{inherited_reason}" if inherited_reason else dynamic_reason
    )

    return {
        "candidate_score": round(candidate_score, 6),
        "raw_score": round(raw_score, 6),
        "element_id": first_text(record.get("element_id"), record.get("occurrence_id")),
        "relative_path": fields["path"],
        "page": source_number(source, record),
        "shape_id": source_shape_id(source, record),
        "shape_path": first_text(source.get("shape_path"), record.get("shape_path")),
        "kind": normalized_text(record.get("kind")),
        "name": fields["name"],
        "page_title": fields["page_title"],
        "top_level": record_top_level(record),
        "animated": record_is_animated(record),
        "import_status": import_status(record),
        "import_mode": import_mode(record),
        "risk": import_risk(record),
        "semantic_hint": fields["semantic_hint"],
        "selection_reason": selection_reason,
        "matched_terms": matched_terms,
        "preview_status": normalized_text(preview.get("preview_status")) or "not_rendered",
        "copy_ready": copy_ready,
        "copy_command": copy_command,
        "copy_note": copy_note,
    }


def stream_records(stream: TextIO) -> Iterator[tuple[int, dict[str, Any] | None, str | None]]:
    for line_number, line in enumerate(stream, start=1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            yield line_number, None, f"invalid JSON: {exc.msg} at column {exc.colno}"
            continue
        if not isinstance(value, dict):
            yield line_number, None, "JSONL row is not an object"
            continue
        yield line_number, value, None


def open_catalog(path_value: str):
    if path_value == "-":
        return nullcontext(sys.stdin)
    path = Path(path_value).expanduser().resolve()
    if not path.is_file():
        raise CliError(f"elements.jsonl does not exist or is not a file: {path}")
    return path.open("r", encoding="utf-8")


def search(args: argparse.Namespace) -> dict[str, Any]:
    query = " ".join(args.query).strip()
    phrase, terms = query_terms(query)
    kinds = parse_csv_filters(args.kind)
    statuses = parse_csv_filters(args.import_status)
    risks = parse_csv_filters(args.risk)

    # Heap row: (raw score, negative line number, result).  The line number is
    # unique, so Python never needs to compare result dictionaries.
    best: list[tuple[float, int, dict[str, Any]]] = []
    scanned = 0
    matched = 0
    invalid = 0
    first_errors: list[str] = []

    with open_catalog(args.elements_jsonl) as stream:
        for line_number, record, error in stream_records(stream):
            if error is not None:
                invalid += 1
                if len(first_errors) < 5:
                    first_errors.append(f"line {line_number}: {error}")
                continue
            assert record is not None
            scanned += 1
            if not record_matches_filters(
                record,
                kinds=kinds,
                animated=args.animated,
                statuses=statuses,
                risks=risks,
                top_level=args.top_level,
            ):
                continue

            fields = record_fields(record)
            raw_score, candidate_score, matched_fields, matched_terms = score_record(
                fields, phrase, terms
            )
            # Multi-term searches are an AND query.  Returning an unrelated
            # generic "图标" merely because it matched one half of
            # "登记 图标" is actively misleading in a component library.
            # Generated CJK bigrams are included in ``terms`` as well, so an
            # unsegmented phrase such as "时间轴动画" still has to be covered
            # by the indexed text rather than winning on one common fragment.
            if query and (
                raw_score <= 0
                or (terms and len(matched_terms) != len(terms))
            ):
                continue

            matched += 1
            result = make_result(
                record,
                raw_score=raw_score,
                candidate_score=candidate_score,
                matched_fields=matched_fields,
                matched_terms=matched_terms,
            )
            heap_row = (raw_score, -line_number, result)
            if len(best) < args.limit:
                heapq.heappush(best, heap_row)
            elif heap_row[:2] > best[0][:2]:
                heapq.heapreplace(best, heap_row)

    ordered = [
        row[2]
        for row in sorted(best, key=lambda item: (-item[0], -item[1]))
    ]
    return {
        "schema": "ppt-element-catalog/search-results-v1",
        "query": query,
        "filters": {
            "kind": sorted(kinds),
            "animated": args.animated,
            "import_status": sorted(statuses),
            "risk": sorted(risks),
            "top_level": args.top_level,
        },
        "limit": args.limit,
        "scanned_records": scanned,
        "matched_records": matched,
        "invalid_lines": invalid,
        "errors_sample": first_errors,
        "results": ordered,
    }


def clean_console(value: object) -> str:
    if value is None:
        return "-"
    return " ".join(str(value).replace("\t", " ").split()) or "-"


def print_human(payload: dict[str, Any]) -> None:
    results = payload["results"]
    if not results:
        print(
            "未找到匹配元素。"
            f"（扫描 {payload['scanned_records']} 条，过滤后命中 {payload['matched_records']} 条）"
        )
        return

    for index, result in enumerate(results, start=1):
        print(
            f"[{index:02d}] score={result['candidate_score']:.3f} "
            f"{clean_console(result['element_id'])}"
        )
        print(
            "     "
            f"source={clean_console(result['relative_path'])} | "
            f"page={clean_console(result['page'])} | "
            f"shape_id={clean_console(result['shape_id'])} | "
            f"kind={clean_console(result['kind'])} | "
            f"risk={clean_console(result['risk'])}"
        )
        if result["copy_command"]:
            print(f"     copy={result['copy_command']}")
        else:
            print(f"     copy=- ({clean_console(result['copy_note'])})")

    print(
        f"\n扫描 {payload['scanned_records']} 条；匹配 {payload['matched_records']} 条；"
        f"显示 {len(results)} 条；无效行 {payload['invalid_lines']} 条。"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="流式检索 PPT 元素索引；内存中只保留 --limit 个候选。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  %(prog)s elements.jsonl 登记 图标 --kind group --top-level\n"
            "  %(prog)s elements.jsonl 路径 动画 --animated --risk high --json\n"
            "  %(prog)s - 图表 --kind chart --import-status supported"
        ),
    )
    parser.add_argument("elements_jsonl", help="elements.jsonl 路径；使用 - 从 stdin 读取")
    parser.add_argument("query", nargs="*", help="自然语言查询；省略时仅应用筛选条件")
    parser.add_argument(
        "--kind",
        action="append",
        help="按 kind 筛选；可重复或逗号分隔，如 group,picture",
    )
    parser.add_argument(
        "--animated",
        nargs="?",
        const=True,
        default=None,
        type=parse_tristate,
        metavar="true|false|any",
        help="只看有动画；也可显式传 false 或 any",
    )
    parser.add_argument(
        "--import-status",
        action="append",
        help="按 importability.status 筛选；可重复或逗号分隔",
    )
    parser.add_argument(
        "--risk",
        action="append",
        help="按 risk 筛选；可重复或逗号分隔，如 low,medium",
    )
    parser.add_argument(
        "--top-level",
        nargs="?",
        const=True,
        default=None,
        type=parse_tristate,
        metavar="true|false|any",
        help="只看顶层元素；也可显式传 false 或 any",
    )
    parser.add_argument("--limit", type=positive_integer, default=20, help="返回前 N 条，默认 20")
    parser.add_argument("--json", action="store_true", help="输出结构化 JSON")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = search(args)
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print_human(payload)
        if payload["invalid_lines"]:
            for message in payload["errors_sample"]:
                print(f"warning: {message}", file=sys.stderr)
            if payload["invalid_lines"] > len(payload["errors_sample"]):
                print(
                    "warning: "
                    f"另有 {payload['invalid_lines'] - len(payload['errors_sample'])} 条无效 JSONL 行",
                    file=sys.stderr,
                )
        return 0
    except (CliError, OSError, UnicodeError) as exc:
        parser.exit(2, f"error: {exc}\n")
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
