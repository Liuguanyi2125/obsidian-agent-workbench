#!/usr/bin/env python3
"""Integration tests for the native PPT catalog source opener."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("open_catalog_source.py")


class OpenCatalogSourceTests(unittest.TestCase):
    def test_resolve_only_maps_deck_id_to_existing_source(self) -> None:
        """Breaking catalog lookup must fail before WPS is invoked."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_root = root / "ppt"
            source_root.mkdir()
            source = source_root / "中文 模板.pptx"
            source.write_bytes(b"pptx fixture")
            catalog = root / "catalog.json"
            catalog.write_text(
                json.dumps(
                    {
                        "decks": [
                            {
                                "deck_id": "deck-0123456789abcdef0123",
                                "absolute_path": str(source),
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--catalog",
                    str(catalog),
                    "--root",
                    str(source_root),
                    "--resolve-only",
                    "ppt-template-library://open/deck-0123456789abcdef0123",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["status"], "resolved")
            self.assertEqual(payload["deck_id"], "deck-0123456789abcdef0123")
            self.assertEqual(payload["path"], str(source.resolve()))

    def test_resolve_only_rejects_source_outside_allowed_root(self) -> None:
        """Removing the root boundary must expose an arbitrary local file."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_root = root / "ppt"
            source_root.mkdir()
            outside_source = root / "outside.pptx"
            outside_source.write_bytes(b"outside fixture")
            catalog = root / "catalog.json"
            catalog.write_text(
                json.dumps(
                    {
                        "decks": [
                            {
                                "deck_id": "deck-fedcba9876543210fedc",
                                "absolute_path": str(outside_source),
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--catalog",
                    str(catalog),
                    "--root",
                    str(source_root),
                    "--resolve-only",
                    "ppt-template-library://open/deck-fedcba9876543210fedc",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 4, result.stdout)
            payload = json.loads(result.stderr)
            self.assertEqual(payload["error"], "source_outside_root")

    def test_resolve_only_rejects_non_presentation_source(self) -> None:
        """Removing the extension allowlist must permit unrelated files."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_root = root / "ppt"
            source_root.mkdir()
            source = source_root / "not-a-presentation.txt"
            source.write_text("fixture", encoding="utf-8")
            catalog = root / "catalog.json"
            catalog.write_text(
                json.dumps(
                    {
                        "decks": [
                            {
                                "deck_id": "deck-aaaaaaaaaaaaaaaaaaaa",
                                "absolute_path": str(source),
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--catalog",
                    str(catalog),
                    "--root",
                    str(source_root),
                    "--resolve-only",
                    "ppt-template-library://open/deck-aaaaaaaaaaaaaaaaaaaa",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 4, result.stdout)
            payload = json.loads(result.stderr)
            self.assertEqual(payload["error"], "unsupported_extension")

    def test_resolve_only_rejects_wrong_url_scheme(self) -> None:
        """Removing protocol validation must let ordinary web URLs reach the bridge."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_root = root / "ppt"
            source_root.mkdir()
            source = source_root / "template.pptx"
            source.write_bytes(b"pptx fixture")
            catalog = root / "catalog.json"
            catalog.write_text(
                json.dumps(
                    {
                        "decks": [
                            {
                                "deck_id": "deck-bbbbbbbbbbbbbbbbbbbb",
                                "absolute_path": str(source),
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--catalog",
                    str(catalog),
                    "--root",
                    str(source_root),
                    "--resolve-only",
                    "https://open/deck-bbbbbbbbbbbbbbbbbbbb",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 2, result.stdout)
            payload = json.loads(result.stderr)
            self.assertEqual(payload["error"], "invalid_url")

    def test_resolve_only_reports_unknown_deck_id(self) -> None:
        """Removing the catalog miss error must leak an unhandled traceback."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_root = root / "ppt"
            source_root.mkdir()
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps({"decks": []}), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--catalog",
                    str(catalog),
                    "--root",
                    str(source_root),
                    "--resolve-only",
                    "ppt-template-library://open/deck-cccccccccccccccccccc",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 3, result.stdout)
            payload = json.loads(result.stderr)
            self.assertEqual(payload["error"], "deck_not_found")


if __name__ == "__main__":
    unittest.main()
