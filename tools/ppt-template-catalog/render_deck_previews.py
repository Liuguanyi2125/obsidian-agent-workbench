#!/usr/bin/env python3
"""Render one cached deck preview per unique binary and update catalog.json.

Quick Look is used for fast retrieval previews. If it fails for an OOXML deck,
the embedded docProps thumbnail is extracted as a lower-fidelity fallback.
Neither preview kind is native PowerPoint acceptance evidence.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

from index_ppt_template_library import (
    DECK_CSV_FIELDS,
    SLIDE_CSV_FIELDS,
    deck_csv_row,
    render_csv,
    slide_csv_row,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--preview-dir", required=True, type=Path)
    parser.add_argument("--size", type=int, default=1024)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument(
        "--retry-failures",
        action="store_true",
        help="Retry deck IDs recorded in preview-errors.json instead of reusing the failure cache.",
    )
    return parser.parse_args()


def atomic_json(path: Path, payload: dict[str, Any]) -> None:
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def atomic_text(path: Path, payload: str) -> None:
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    temporary.write_text(payload, encoding="utf-8", newline="")
    os.replace(temporary, path)


def quicklook(source: Path, destination: Path, size: int) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="ppt-catalog-ql-") as temporary:
        temporary_dir = Path(temporary)
        try:
            result = subprocess.run(
                ["/usr/bin/qlmanage", "-t", "-s", str(size), "-o", str(temporary_dir), str(source)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=15,
            )
        except subprocess.TimeoutExpired:
            return False, "Quick Look timed out after 15 seconds"
        pngs = sorted(temporary_dir.glob("*.png"))
        if result.returncode == 0 and len(pngs) == 1 and pngs[0].stat().st_size > 0:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(pngs[0]), destination)
            return True, ""
        error = result.stderr.strip() or f"returncode={result.returncode}, png_count={len(pngs)}"
        return False, error


def embedded_thumbnail(source: Path, destination: Path) -> tuple[bool, str]:
    try:
        with zipfile.ZipFile(source) as package:
            members = [name for name in package.namelist() if name.casefold().startswith("docprops/thumbnail.")]
            if not members:
                return False, "no embedded thumbnail"
            data = package.read(members[0])
        if not data:
            return False, "empty embedded thumbnail"
        fallback = destination.with_suffix(Path(members[0]).suffix.casefold() or ".jpeg")
        fallback.parent.mkdir(parents=True, exist_ok=True)
        fallback.write_bytes(data)
        return True, str(fallback)
    except (OSError, zipfile.BadZipFile, KeyError) as error:
        return False, f"{type(error).__name__}: {error}"


def main() -> int:
    args = parse_args()
    catalog_path = args.catalog.expanduser().resolve()
    preview_dir = args.preview_dir.expanduser().resolve()
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    decks = catalog.get("decks", [])
    failure_cache_path = catalog_path.parent / "preview-errors.json"
    previous_failures: dict[str, dict[str, str]] = {}
    if failure_cache_path.is_file() and not args.retry_failures:
        try:
            failure_payload = json.loads(failure_cache_path.read_text(encoding="utf-8"))
            previous_failures = {
                failure["deck_id"]: failure
                for failure in failure_payload.get("failures", [])
                if failure.get("deck_id")
            }
        except (OSError, json.JSONDecodeError, TypeError):
            previous_failures = {}
    if args.limit:
        representatives = [deck for deck in decks if not deck.get("is_duplicate")][: args.limit]
    else:
        representatives = [deck for deck in decks if not deck.get("is_duplicate")]

    result_by_deck: dict[str, dict[str, str]] = {}
    failures: list[dict[str, str]] = []
    for index, deck in enumerate(representatives, start=1):
        deck_id = deck["deck_id"]
        source = Path(deck["absolute_path"])
        destination = preview_dir / f"{deck_id}.png"
        if destination.is_file() and destination.stat().st_size > 0:
            result_by_deck[deck_id] = {
                "preview": str(destination.relative_to(catalog_path.parent)),
                "preview_kind": "quicklook",
            }
            continue
        if deck_id in previous_failures:
            result_by_deck[deck_id] = {"preview": "", "preview_kind": "unavailable"}
            failures.append(previous_failures[deck_id])
            continue
        ok, error = quicklook(source, destination, args.size)
        if ok:
            result_by_deck[deck_id] = {
                "preview": str(destination.relative_to(catalog_path.parent)),
                "preview_kind": "quicklook",
            }
        else:
            fallback_ok, fallback_value = embedded_thumbnail(source, destination)
            if fallback_ok:
                fallback_path = Path(fallback_value)
                result_by_deck[deck_id] = {
                    "preview": str(fallback_path.relative_to(catalog_path.parent)),
                    "preview_kind": "embedded_thumbnail_fallback",
                }
            else:
                result_by_deck[deck_id] = {"preview": "", "preview_kind": "unavailable"}
                failures.append(
                    {
                        "deck_id": deck_id,
                        "source": str(source),
                        "quicklook_error": error,
                        "fallback_error": fallback_value,
                    }
                )
        if index % 100 == 0:
            print(f"PREVIEW {index}/{len(representatives)}", flush=True)

    by_id = {deck["deck_id"]: deck for deck in decks}
    for deck in decks:
        representative_id = deck.get("duplicate_of_deck_id") or deck["deck_id"]
        rendered = result_by_deck.get(representative_id)
        if rendered:
            deck.update(rendered)
            if deck.get("is_duplicate"):
                deck["preview_kind"] = f"duplicate_of_{rendered['preview_kind']}"

    for slide in catalog.get("slides", []):
        deck = by_id.get(slide["deck_id"], {})
        slide["deck_preview"] = deck.get("preview", "")
        slide["preview_kind"] = deck.get("preview_kind", "unavailable")

    kinds = Counter(deck.get("preview_kind", "unavailable") for deck in decks)
    catalog.setdefault("summary", {})["preview_counts"] = dict(sorted(kinds.items()))
    catalog["preview_policy"] = {
        "primary": "macOS Quick Look first-slide thumbnail",
        "fallback": "embedded docProps thumbnail",
        "deduplication": "one preview per SHA-256 representative; duplicate paths reuse it",
        "warning": "Retrieval preview only. Inspect the exact candidate slide in PowerPoint/WPS before use.",
    }
    atomic_json(catalog_path, catalog)
    atomic_text(
        catalog_path.parent / "decks.csv",
        render_csv((deck_csv_row(deck) for deck in decks), DECK_CSV_FIELDS),
    )
    atomic_text(
        catalog_path.parent / "slides.csv",
        render_csv((slide_csv_row(slide) for slide in catalog.get("slides", [])), SLIDE_CSV_FIELDS),
    )
    atomic_json(
        catalog_path.parent / "preview-errors.json",
        {
            "catalog": str(catalog_path),
            "representatives": len(representatives),
            "failures": failures,
            "count": len(failures),
        },
    )
    print(json.dumps({"representatives": len(representatives), "preview_counts": kinds, "failures": len(failures)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
