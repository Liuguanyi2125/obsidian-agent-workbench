#!/usr/bin/env python3
"""Fast AND-search for the compact PPT element SQLite/FTS catalog."""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Sequence


VERSION = "0.1.0"
HAN_RUN_RE = re.compile(r"^[\u3400-\u4dbf\u4e00-\u9fff]+$")
RUN_RE = re.compile(r"[a-z0-9]+|[\u3400-\u4dbf\u4e00-\u9fff]+")
NON_SEARCH_RE = re.compile(r"[^a-z0-9\u3400-\u4dbf\u4e00-\u9fff]+")
SEARCH_FIELDS = (
    "semantic_hint",
    "context_text",
    "tags",
    "name",
    "page_title",
    "source_relative_path",
)


class SearchError(RuntimeError):
    """Expected query or database error."""


def normalized_text(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def compact_text(value: object) -> str:
    return NON_SEARCH_RE.sub("", normalized_text(value))


def query_keywords(values: Sequence[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        for part in value.split():
            compact = compact_text(part)
            if compact and compact not in seen:
                seen.add(compact)
                result.append(compact)
    return result


def fts_units(keyword: str) -> list[tuple[str, bool]]:
    """Return FTS tokens and whether each token should use prefix matching."""

    units: list[tuple[str, bool]] = []
    for run in RUN_RE.findall(keyword):
        if HAN_RUN_RE.fullmatch(run):
            if len(run) == 1:
                # Single-Han-character searches fall back to indexed SQL
                # filters.  Omitting ubiquitous Han unigrams keeps the FTS
                # database substantially smaller.
                continue
            else:
                units.extend((run[index : index + 2], False) for index in range(len(run) - 1))
        else:
            units.append((run, len(run) >= 2))
    # Preserve order but keep the MATCH expression small.
    return list(dict.fromkeys(units))


def quote_fts(token: str, prefix: bool) -> str:
    escaped = token.replace('"', '""')
    return f'"{escaped}"*' if prefix else f'"{escaped}"'


def fts_expression(keywords: Sequence[str]) -> str:
    groups: list[str] = []
    for keyword in keywords:
        units = fts_units(keyword)
        if not units:
            continue
        terms = [quote_fts(token, prefix) for token, prefix in units]
        groups.append("(" + " AND ".join(terms) + ")")
    return " AND ".join(groups)


def comma_values(values: Sequence[str] | None) -> list[str]:
    result: list[str] = []
    for value in values or []:
        result.extend(item.strip() for item in value.split(",") if item.strip())
    return list(dict.fromkeys(result))


def placeholders(count: int) -> str:
    return ", ".join("?" for _ in range(count))


def exact_keyword_match(row: sqlite3.Row, keywords: Sequence[str]) -> bool:
    if not keywords:
        return True
    fields = [compact_text(row[field]) for field in SEARCH_FIELDS]
    return all(any(keyword in field for field in fields) for keyword in keywords)


def validate_database(connection: sqlite3.Connection) -> None:
    tables = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
        )
    }
    if not {"elements", "elements_fts", "metadata"}.issubset(tables):
        raise SearchError("not a ppt-element-sqlite database")


def search(
    connection: sqlite3.Connection,
    keywords: Sequence[str],
    kinds: Sequence[str],
    import_statuses: Sequence[str],
    risks: Sequence[str],
    top_level: bool | None,
    animated: bool | None,
    source: str,
    page: int | None,
    shape_id: int | None,
    limit: int,
) -> tuple[list[dict[str, Any]], int]:
    select_columns = """
        e.element_id, e.source_relative_path, e.page, e.shape_id, e.kind,
        e.semantic_hint, e.context_text, e.tags, e.name, e.page_title,
        e.import_status, e.risk, e.is_top_level, e.animation,
        e.copy_command
    """
    parameters: list[object] = []
    where: list[str] = []
    indexed_keywords = [keyword for keyword in keywords if fts_units(keyword)]
    slow_keywords = [keyword for keyword in keywords if not fts_units(keyword)]
    expression = fts_expression(indexed_keywords)
    if expression:
        sql = f"""
            SELECT {select_columns},
                   bm25(elements_fts, 9.0, 6.0, 7.0, 4.0, 4.0, 2.0) AS rank
            FROM elements_fts
            JOIN elements AS e ON e.id = elements_fts.rowid
        """
        where.append("elements_fts MATCH ?")
        parameters.append(expression)
    else:
        sql = f"SELECT {select_columns}, 0.0 AS rank FROM elements AS e"

    if kinds:
        where.append(f"e.kind IN ({placeholders(len(kinds))})")
        parameters.extend(kinds)
    if import_statuses:
        where.append(f"e.import_status IN ({placeholders(len(import_statuses))})")
        parameters.extend(import_statuses)
    if risks:
        where.append(f"e.risk IN ({placeholders(len(risks))})")
        parameters.extend(risks)
    for keyword in slow_keywords:
        escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        keyword_clauses = [f"e.{field} LIKE ? ESCAPE '\\'" for field in SEARCH_FIELDS]
        where.append("(" + " OR ".join(keyword_clauses) + ")")
        parameters.extend([f"%{escaped}%"] * len(SEARCH_FIELDS))
    if top_level is not None:
        where.append("e.is_top_level = ?")
        parameters.append(int(top_level))
    if animated is not None:
        where.append("e.animation = ?")
        parameters.append(int(animated))
    if source:
        where.append("e.source_relative_path LIKE ? ESCAPE '\\'")
        escaped_source = source.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        parameters.append(f"%{escaped_source}%")
    if page is not None:
        where.append("e.page = ?")
        parameters.append(page)
    if shape_id is not None:
        where.append("e.shape_id = ?")
        parameters.append(shape_id)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY rank ASC, e.is_top_level DESC, e.element_id ASC"

    # Bigram FTS is already selective.  The wider bound only protects exact
    # substring semantics from rare out-of-order bigram false positives.
    candidate_limit = max(limit * 50, 1000) if keywords else limit
    sql += " LIMIT ?"
    parameters.append(candidate_limit)

    rows_scanned = 0
    results: list[dict[str, Any]] = []
    for row in connection.execute(sql, parameters):
        rows_scanned += 1
        if not exact_keyword_match(row, keywords):
            continue
        item = {key: row[key] for key in row.keys() if key != "rank"}
        item["is_top_level"] = bool(item["is_top_level"])
        item["animation"] = bool(item["animation"])
        item["score"] = round(-float(row["rank"]), 6) if expression else 0.0
        results.append(item)
        if len(results) >= limit:
            break
    return results, rows_scanned


def print_human(
    results: Sequence[dict[str, Any]], elapsed_seconds: float, rows_scanned: int
) -> None:
    print(
        f"命中 {len(results)} 条｜查询 {elapsed_seconds * 1000:.1f} ms｜候选检查 {rows_scanned} 条"
    )
    for index, item in enumerate(results, start=1):
        status = f"{item['import_status']}/{item['risk']}"
        flags = []
        if item["is_top_level"]:
            flags.append("top")
        if item["animation"]:
            flags.append("animated")
        flag_text = f" [{' '.join(flags)}]" if flags else ""
        print(
            f"{index:>2}. {item['semantic_hint'] or item['name'] or item['element_id']}"
            f"  ({item['kind']}; {status}){flag_text}"
        )
        print(
            f"    {item['source_relative_path']}｜P{item['page'] or '?'}"
            f"｜shape {item['shape_id'] if item['shape_id'] is not None else '?'}"
        )
        if item["page_title"]:
            print(f"    页标题：{item['page_title']}")
        if item["copy_command"]:
            print(f"    copy={item['copy_command']}")


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="Search elements.sqlite3 with strict multi-keyword AND semantics."
    )
    result.add_argument("database", type=Path)
    result.add_argument("query", nargs="*", help="keywords; every keyword must match")
    result.add_argument("--kind", action="append", help="repeat or comma-separate")
    result.add_argument(
        "--import-status", action="append", help="repeat or comma-separate"
    )
    result.add_argument("--risk", action="append", help="repeat or comma-separate")
    level = result.add_mutually_exclusive_group()
    level.add_argument("--top-level", action="store_true")
    level.add_argument("--nested", action="store_true")
    motion = result.add_mutually_exclusive_group()
    motion.add_argument("--animated", action="store_true")
    motion.add_argument("--not-animated", action="store_true")
    result.add_argument("--source", default="", help="relative source-path substring")
    result.add_argument("--page", type=int)
    result.add_argument("--shape-id", type=int)
    result.add_argument("--limit", type=int, default=20)
    result.add_argument("--json", action="store_true")
    return result


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.limit < 1 or args.limit > 1000:
        print("error: --limit must be between 1 and 1000", file=sys.stderr)
        return 2
    if not args.database.is_file():
        print(f"error: database does not exist: {args.database}", file=sys.stderr)
        return 2

    keywords = query_keywords(args.query)
    kinds = comma_values(args.kind)
    statuses = comma_values(args.import_status)
    risks = comma_values(args.risk)
    top_level = True if args.top_level else False if args.nested else None
    animated = True if args.animated else False if args.not_animated else None

    uri = f"file:{args.database.resolve()}?mode=ro"
    started = time.perf_counter()
    try:
        connection = sqlite3.connect(uri, uri=True)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only=ON")
        connection.execute("PRAGMA cache_size=-32768")
        validate_database(connection)
        results, rows_scanned = search(
            connection,
            keywords,
            kinds,
            statuses,
            risks,
            top_level,
            animated,
            args.source,
            args.page,
            args.shape_id,
            args.limit,
        )
        connection.close()
    except (SearchError, sqlite3.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    elapsed = time.perf_counter() - started
    if args.json:
        print(
            json.dumps(
                {
                    "query": keywords,
                    "and_semantics": True,
                    "elapsed_ms": round(elapsed * 1000, 3),
                    "candidates_checked": rows_scanned,
                    "count": len(results),
                    "results": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print_human(results, elapsed, rows_scanned)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
