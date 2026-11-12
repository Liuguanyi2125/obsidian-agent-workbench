#!/usr/bin/env python3
"""Regression tests for the local PPT catalog browser generator."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).with_name("build_catalog_browser.py")
SPEC = importlib.util.spec_from_file_location("build_catalog_browser", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class MakeCardsTests(unittest.TestCase):
    def test_card_exposes_custom_open_url_for_stable_deck_id(self) -> None:
        """Removing the custom URL must break the native WPS bridge action."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            cards = MODULE.make_cards(
                [
                    {
                        "deck_id": "deck-0123456789abcdef0123",
                        "deck_name": "桥接测试模板",
                        "absolute_path": str(root / "桥接测试模板.pptx"),
                        "relative_path": "桥接测试模板.pptx",
                        "slide_count": 1,
                    }
                ],
                {},
                root,
                root,
            )

            self.assertEqual(
                cards[0]["openUrl"],
                "ppt-template-library://open/deck-0123456789abcdef0123",
            )

if __name__ == "__main__":
    unittest.main()
