#!/usr/bin/python3
"""Resolve a PPT catalog URL and open the matching source deck in WPS."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse


DEFAULT_CATALOG = Path(
    "/Users/fangyuan/Documents/New project/outputs/模板标签化尝试/ppt-resource-pack/catalog.json"
)
DEFAULT_ROOT = Path("/Users/fangyuan/Desktop/ppt/ppt")
WPS_BUNDLE_ID = "com.kingsoft.wpsoffice.mac.global"
PRESENTATION_EXTENSIONS = {
    ".pot",
    ".potm",
    ".potx",
    ".pps",
    ".ppsm",
    ".ppsx",
    ".ppt",
    ".pptm",
    ".pptx",
}


class CatalogOpenError(RuntimeError):
    def __init__(self, code: str, message: str, exit_code: int = 4) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="ppt-template-library URL containing a stable deck ID")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--resolve-only", action="store_true")
    return parser.parse_args()


def deck_id_from_url(value: str) -> str:
    parsed = urlparse(value)
    deck_id = unquote(parsed.path.removeprefix("/"))
    if (
        parsed.scheme.casefold() != "ppt-template-library"
        or parsed.netloc.casefold() != "open"
        or parsed.query
        or parsed.fragment
        or not re.fullmatch(r"deck-[0-9a-f]{20}", deck_id)
    ):
        raise CatalogOpenError(
            "invalid_url",
            "URL must be ppt-template-library://open/deck-<20 lowercase hex characters>",
            exit_code=2,
        )
    return deck_id


def resolve_source(deck_id: str, catalog_path: Path) -> Path:
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    for deck in catalog.get("decks", []):
        if str(deck.get("deck_id") or "") == deck_id:
            return Path(str(deck.get("absolute_path") or "")).expanduser().resolve(strict=True)
    raise CatalogOpenError(
        "deck_not_found",
        f"Deck not found in catalog: {deck_id}",
        exit_code=3,
    )


def require_allowed_root(source: Path, root: Path) -> Path:
    allowed_root = root.expanduser().resolve(strict=True)
    try:
        source.relative_to(allowed_root)
    except ValueError as error:
        raise CatalogOpenError(
            "source_outside_root",
            f"Source is outside the allowed PPT root: {source}",
        ) from error
    return source


def require_presentation(source: Path) -> Path:
    if source.suffix.casefold() not in PRESENTATION_EXTENSIONS:
        raise CatalogOpenError(
            "unsupported_extension",
            f"Source is not a supported presentation: {source}",
        )
    return source


def main() -> int:
    args = parse_args()
    try:
        deck_id = deck_id_from_url(args.url)
        source = resolve_source(deck_id, args.catalog.expanduser().resolve(strict=True))
        source = require_allowed_root(source, args.root)
        source = require_presentation(source)
    except CatalogOpenError as error:
        print(
            json.dumps(
                {"status": "error", "error": error.code, "message": str(error)},
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return error.exit_code
    if args.resolve_only:
        print(
            json.dumps(
                {"status": "resolved", "deck_id": deck_id, "path": str(source)},
                ensure_ascii=False,
            )
        )
        return 0
    subprocess.run(
        ["/usr/bin/open", "-b", WPS_BUNDLE_ID, "--", str(source)],
        check=True,
    )
    print(
        json.dumps(
            {"status": "opened", "deck_id": deck_id, "path": str(source)},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
