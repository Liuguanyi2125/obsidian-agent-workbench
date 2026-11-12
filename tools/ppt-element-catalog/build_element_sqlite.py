#!/usr/bin/env python3
"""Build a compact SQLite/FTS5 query database from ``elements.jsonl``.

The source JSONL is read once, line by line.  Only retrieval and copy fields are
kept; the large OOXML/dependency payload remains in the canonical JSONL file.
The database is first written to a sibling temporary file and atomically moved
into place only after all rows, indexes, and FTS checks have succeeded.

Example:

    python3 build_element_sqlite.py \
      /path/to/elements.jsonl \
      --output /path/to/elements.sqlite3 --overwrite
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence


VERSION = "0.1.0"
SCHEMA_VERSION = "ppt-element-sqlite/v1"
HAN_RUN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]+")
ASCII_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_.+%/-]*")


class BuildError(RuntimeError):
    """Expected input, schema, or build error."""


def normalized_text(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def first_text(*values: object) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def nested_dict(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def bool_int(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(bool(value))
    if isinstance(value, str):
        return int(value.strip().casefold() in {"1", "true", "yes", "y"})
    return 0


def integer_or_none(value: object) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def tags_text(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    if not isinstance(value, (list, tuple, set)):
        return ""
    result: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            continue
        item = item.strip()
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return " | ".join(result)


def fts_tokens(value: object) -> str:
    """Return compact Unicode search tokens, including CJK uni/bi-grams.

    SQLite's default ``unicode61`` tokenizer treats a whole uninterrupted Han
    run as one token.  Adding de-duplicated Han bigrams makes short Chinese
    keywords searchable without a third-party tokenizer.  Exact
    substring checking is still performed by the search client.
    """

    text = normalized_text(value)
    if not text:
        return ""
    tokens: list[str] = []
    seen: set[str] = set()

    def add(token: str) -> None:
        if token and token not in seen:
            seen.add(token)
            tokens.append(token)

    for token in ASCII_TOKEN_RE.findall(text):
        add(token)
    for run in HAN_RUN_RE.findall(text):
        if len(run) <= 12:
            add(run)
        for index in range(len(run) - 1):
            add(run[index : index + 2])
    return " ".join(tokens)


def flattened_record(record: dict[str, Any]) -> tuple[object, ...]:
    source = nested_dict(record.get("source"))
    content = nested_dict(record.get("content"))
    retrieval = nested_dict(record.get("retrieval"))
    importability = nested_dict(record.get("importability"))
    if not importability:
        importability = nested_dict(record.get("import_risk"))
    animation = nested_dict(record.get("animation"))
    copy = nested_dict(record.get("copy"))

    element_id = first_text(record.get("element_id"), record.get("occurrence_id"))
    if not element_id:
        raise BuildError("record has no element_id")

    relative_path = first_text(
        record.get("source_relative_path"),
        source.get("relative_path"),
        record.get("deck_relative_path"),
    )
    page = integer_or_none(
        record.get("page")
        if record.get("page") is not None
        else record.get("source_page", source.get("slide_number"))
    )
    shape_id = integer_or_none(
        record.get("shape_id")
        if record.get("shape_id") is not None
        else source.get("shape_id")
    )
    semantic_hint = first_text(
        record.get("semantic_hint"),
        retrieval.get("semantic_hint"),
        retrieval.get("semantic_label"),
    )
    context_text = first_text(
        record.get("context_text"),
        retrieval.get("context_text"),
        content.get("plain_text"),
    )
    tag_value = record.get("tags")
    if tag_value is None:
        tag_value = retrieval.get("auto_tags", retrieval.get("tags"))
    tags = tags_text(tag_value)
    name = first_text(record.get("name"), content.get("name"), source.get("shape_name"))
    page_title = first_text(
        record.get("page_title"),
        record.get("slide_title"),
        retrieval.get("page_title"),
        source.get("page_title"),
        source.get("slide_title"),
    )
    import_status = first_text(
        record.get("import_status"),
        importability.get("status"),
        importability.get("importability"),
    )
    risk = first_text(
        record.get("risk"), importability.get("risk"), importability.get("level")
    )
    is_top_level = bool_int(
        record.get("is_top_level")
        if record.get("is_top_level") is not None
        else record.get("top_level", source.get("is_top_level"))
    )
    animated_value = record.get("animated")
    if animated_value is None:
        animated_value = bool(
            animation.get("targeted")
            or animation.get("is_target")
            or animation.get("direct_target_count")
            or animation.get("target_count")
            or animation.get("effect_summaries")
            or animation.get("effects")
        )
    animated = bool_int(animated_value)
    copy_command = first_text(
        record.get("copy_command"),
        copy.get("command_display"),
        copy.get("import_command_display"),
    )

    return (
        element_id,
        relative_path,
        page,
        shape_id,
        first_text(record.get("kind")),
        semantic_hint,
        context_text,
        tags,
        name,
        page_title,
        import_status,
        risk,
        is_top_level,
        animated,
        copy_command,
    )


def create_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        ) WITHOUT ROWID;

        CREATE TABLE elements (
            id INTEGER PRIMARY KEY,
            element_id TEXT NOT NULL,
            source_relative_path TEXT NOT NULL DEFAULT '',
            page INTEGER,
            shape_id INTEGER,
            kind TEXT NOT NULL DEFAULT '',
            semantic_hint TEXT NOT NULL DEFAULT '',
            context_text TEXT NOT NULL DEFAULT '',
            tags TEXT NOT NULL DEFAULT '',
            name TEXT NOT NULL DEFAULT '',
            page_title TEXT NOT NULL DEFAULT '',
            import_status TEXT NOT NULL DEFAULT '',
            risk TEXT NOT NULL DEFAULT '',
            is_top_level INTEGER NOT NULL CHECK (is_top_level IN (0, 1)),
            animation INTEGER NOT NULL CHECK (animation IN (0, 1)),
            copy_command TEXT NOT NULL DEFAULT ''
        );

        CREATE VIRTUAL TABLE elements_fts USING fts5(
            semantic_hint,
            context_text,
            tags,
            name,
            page_title,
            source_relative_path,
            content='',
            tokenize='unicode61 remove_diacritics 2'
        );
        """
    )


ELEMENT_INSERT = """
    INSERT INTO elements (
        id, element_id, source_relative_path, page, shape_id, kind,
        semantic_hint, context_text, tags, name, page_title,
        import_status, risk, is_top_level, animation, copy_command
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

FTS_INSERT = """
    INSERT INTO elements_fts (
        rowid, semantic_hint, context_text, tags, name, page_title,
        source_relative_path
    ) VALUES (?, ?, ?, ?, ?, ?, ?)
"""


def insert_batch(
    connection: sqlite3.Connection,
    element_rows: Sequence[tuple[object, ...]],
    fts_rows: Sequence[tuple[object, ...]],
) -> None:
    connection.execute("BEGIN")
    try:
        connection.executemany(ELEMENT_INSERT, element_rows)
        connection.executemany(FTS_INSERT, fts_rows)
    except Exception:
        connection.rollback()
        raise
    connection.commit()


def source_rows(
    source_path: Path, limit: int | None
) -> Iterator[tuple[int, tuple[object, ...]]]:
    with source_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if limit is not None and line_number > limit:
                break
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise BuildError(f"invalid JSON at line {line_number}: {exc}") from exc
            if not isinstance(record, dict):
                raise BuildError(f"line {line_number} is not a JSON object")
            try:
                yield line_number, flattened_record(record)
            except BuildError as exc:
                raise BuildError(f"line {line_number}: {exc}") from exc


def finish_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE UNIQUE INDEX elements_element_id_uq ON elements(element_id);
        CREATE INDEX elements_kind_idx ON elements(kind);
        CREATE INDEX elements_import_status_idx ON elements(import_status);
        CREATE INDEX elements_risk_idx ON elements(risk);
        CREATE INDEX elements_top_animation_idx ON elements(is_top_level, animation);
        CREATE INDEX elements_source_page_idx
            ON elements(source_relative_path, page, shape_id);
        """
    )
    connection.execute("INSERT INTO elements_fts(elements_fts) VALUES('optimize')")
    connection.execute("INSERT INTO elements_fts(elements_fts) VALUES('integrity-check')")
    connection.execute("ANALYZE")
    connection.execute("PRAGMA optimize")
    connection.commit()


def metadata_rows(
    source_path: Path,
    source_stat: os.stat_result,
    row_count: int,
    elapsed_seconds: float,
) -> list[tuple[str, str]]:
    return [
        ("schema", SCHEMA_VERSION),
        ("builder_version", VERSION),
        ("built_at", datetime.now(timezone.utc).isoformat()),
        ("source_name", source_path.name),
        ("source_path", str(source_path.resolve())),
        ("source_size_bytes", str(source_stat.st_size)),
        ("source_mtime_ns", str(source_stat.st_mtime_ns)),
        ("row_count", str(row_count)),
        ("build_seconds", f"{elapsed_seconds:.6f}"),
        ("query_semantics", "all keywords required; exact substring postfilter"),
    ]


def build_database(
    source_path: Path,
    output_path: Path,
    batch_size: int,
    limit: int | None,
    overwrite: bool,
    quiet: bool,
) -> dict[str, object]:
    if not source_path.is_file():
        raise BuildError(f"source JSONL does not exist: {source_path}")
    if output_path.exists() and not overwrite:
        raise BuildError(f"output already exists (use --overwrite): {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(f".{output_path.name}.building-{os.getpid()}")
    if temporary_path.exists():
        temporary_path.unlink()

    source_stat_before = source_path.stat()
    started = time.perf_counter()
    connection = sqlite3.connect(temporary_path)
    try:
        connection.executescript(
            """
            PRAGMA page_size=32768;
            PRAGMA journal_mode=OFF;
            PRAGMA synchronous=OFF;
            PRAGMA temp_store=MEMORY;
            PRAGMA cache_size=-131072;
            PRAGMA locking_mode=EXCLUSIVE;
            """
        )
        create_schema(connection)

        element_batch: list[tuple[object, ...]] = []
        fts_batch: list[tuple[object, ...]] = []
        row_count = 0
        for line_number, flattened in source_rows(source_path, limit):
            row_count += 1
            row_id = row_count
            element_batch.append((row_id, *flattened))
            (
                _element_id,
                relative_path,
                _page,
                _shape_id,
                _kind,
                semantic_hint,
                context_text,
                tags,
                name,
                page_title,
                _import_status,
                _risk,
                _is_top_level,
                _animated,
                _copy_command,
            ) = flattened
            fts_batch.append(
                (
                    row_id,
                    fts_tokens(semantic_hint),
                    fts_tokens(context_text),
                    fts_tokens(tags),
                    fts_tokens(name),
                    fts_tokens(page_title),
                    fts_tokens(relative_path),
                )
            )
            if len(element_batch) >= batch_size:
                insert_batch(connection, element_batch, fts_batch)
                element_batch.clear()
                fts_batch.clear()
                if not quiet and row_count % (batch_size * 10) == 0:
                    elapsed = max(time.perf_counter() - started, 0.001)
                    print(
                        f"indexed {row_count:,} rows ({row_count / elapsed:,.0f}/s)",
                        file=sys.stderr,
                    )
        if element_batch:
            insert_batch(connection, element_batch, fts_batch)

        if row_count == 0:
            raise BuildError("source JSONL contains no records")
        finish_schema(connection)

        source_stat_after = source_path.stat()
        if (
            source_stat_before.st_size != source_stat_after.st_size
            or source_stat_before.st_mtime_ns != source_stat_after.st_mtime_ns
        ):
            raise BuildError("source JSONL changed during build; output was not replaced")

        elapsed = time.perf_counter() - started
        connection.executemany(
            "INSERT INTO metadata(key, value) VALUES(?, ?)",
            metadata_rows(source_path, source_stat_before, row_count, elapsed),
        )
        connection.commit()
        actual_rows = connection.execute("SELECT count(*) FROM elements").fetchone()[0]
        fts_rows = connection.execute(
            "SELECT count(*) FROM elements_fts_docsize"
        ).fetchone()[0]
        if actual_rows != row_count or fts_rows != row_count:
            raise BuildError(
                f"row-count mismatch: expected={row_count}, elements={actual_rows}, fts={fts_rows}"
            )
        connection.execute("PRAGMA journal_mode=DELETE")
        # FTS optimize rewrites segments and leaves free pages.  A final VACUUM
        # usually saves hundreds of MB on the full catalog and is worth the
        # one-time build cost.
        connection.execute("VACUUM")
        elapsed = time.perf_counter() - started
        connection.execute(
            "UPDATE metadata SET value=? WHERE key='build_seconds'",
            (f"{elapsed:.6f}",),
        )
        connection.commit()
        connection.close()
        os.replace(temporary_path, output_path)
        output_size = output_path.stat().st_size
        return {
            "schema": SCHEMA_VERSION,
            "source": str(source_path.resolve()),
            "output": str(output_path.resolve()),
            "rows": row_count,
            "source_bytes": source_stat_before.st_size,
            "output_bytes": output_size,
            "compression_ratio": round(output_size / source_stat_before.st_size, 6),
            "elapsed_seconds": round(elapsed, 3),
            "rows_per_second": round(row_count / max(elapsed, 0.001), 1),
        }
    except Exception:
        try:
            connection.close()
        finally:
            if temporary_path.exists():
                temporary_path.unlink()
        raise


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="Stream elements.jsonl into a compact SQLite/FTS5 database."
    )
    result.add_argument("elements_jsonl", type=Path, help="canonical elements.jsonl")
    result.add_argument(
        "--output",
        type=Path,
        help="output database (default: elements.sqlite3 beside the JSONL)",
    )
    result.add_argument("--batch-size", type=int, default=2000)
    result.add_argument("--limit", type=int, help="build only the first N lines (smoke tests)")
    result.add_argument("--overwrite", action="store_true")
    result.add_argument("--quiet", action="store_true")
    return result


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.batch_size < 1:
        print("error: --batch-size must be positive", file=sys.stderr)
        return 2
    if args.limit is not None and args.limit < 1:
        print("error: --limit must be positive", file=sys.stderr)
        return 2
    output_path = args.output or args.elements_jsonl.with_name("elements.sqlite3")
    try:
        summary = build_database(
            args.elements_jsonl,
            output_path,
            args.batch_size,
            args.limit,
            args.overwrite,
            args.quiet,
        )
    except (BuildError, OSError, sqlite3.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
