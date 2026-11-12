"""Behavioral tests for the portable export's data boundary."""
import importlib.util
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path


MODULE = Path(__file__).with_name("build_data.py")
spec = importlib.util.spec_from_file_location("build_data", MODULE)
build = importlib.util.module_from_spec(spec) if spec else None
if MODULE.exists():
    spec.loader.exec_module(build)


class PortableDataTests(unittest.TestCase):
    def exporter(self):
        self.assertTrue(MODULE.exists(), "The portable data exporter is not implemented yet")
        return build

    def sanitizer(self):
        return self.exporter().Sanitizer(
            "/Users/private/Desktop/ppt/ppt",
            "/Users/private/Documents/project/catalog",
            "/Users/private/Documents/project/elements",
            "/Users/private/Documents/project/tools",
        )

    def test_resource_paths_and_machine_cache_are_portable_without_losing_metadata(self):
        clean = self.sanitizer().clean({
            "source": "/Users/private/Desktop/ppt/ppt/资料/我的 模板.pptx",
            "cache": "/private/tmp/old-cache.json",
            "preview": "previews/decks/id.png",
            "nested": [{"value": 12, "flags": [True, None]}],
        })
        self.assertEqual(clean["source"], "resource://资料/我的 模板.pptx")
        self.assertEqual(clean["cache"], "tool://omitted-cache/old-cache.json")
        self.assertEqual(clean["preview"], "previews/full/decks/id.png")
        self.assertEqual(clean["nested"], [{"value": 12, "flags": [True, None]}])

    def test_serialized_json_remains_valid_after_windows_and_unix_redaction(self):
        source = json.dumps({"a": r"C:\Users\colleague\Desktop\file.pptx",
                             "b": "/Users/private/Desktop/ppt/ppt/图表.pptx"})
        result = self.sanitizer().text(source)
        decoded = json.loads(result)
        self.assertNotIn("colleague", result)
        self.assertNotIn("/Users/", result)
        self.assertTrue(decoded["a"].startswith("resource://"))
        self.assertEqual(decoded["b"], "resource://图表.pptx")

    def test_page_protocol_preserves_entire_text_and_exact_preview(self):
        b = self.exporter()
        long_text = "正文" * 10000
        row = b.page_row({"slide_id": "d-s0002", "deck_id": "d", "source_slide": 2,
                          "title_guess": "标题", "layout_family": "data_chart",
                          "query_tags": ["数据", "图表"], "visible_text": long_text},
                         {"d-s0002": "previews/full/slides/d-s0002.png"})
        self.assertEqual(row, ["d-s0002", "d", 2, "标题", "data_chart", "数据 | 图表",
                               long_text, "previews/full/slides/d-s0002.png"])

    def test_chunking_is_bounded_by_record_count_and_utf8_bytes(self):
        b = self.exporter()
        batches = list(b.iter_chunks([["甲乙丙丁"]] * 11, max_records=3, max_bytes=100))
        self.assertEqual(sum(len(batch) for batch in batches), 11)
        self.assertTrue(all(len(batch) <= 3 for batch in batches))
        self.assertTrue(all(len(b.js_payload("pages", batch)) <= 100 for batch in batches))

    def test_element_protocol_maps_by_relative_path_and_keeps_13_fields(self):
        b = self.exporter()
        row = b.element_row({"element_id": "el-1", "source_relative_path": "图表/表.pptx",
                             "page": 4, "shape_id": 12, "kind": "chart", "name": "图表",
                             "semantic_hint": "收入", "context_text": "全部语境", "tags": "甲 | 乙",
                             "import_status": "supported", "risk": "medium", "is_top_level": 1,
                             "animation": 0}, {"图表/表.pptx": "deck-1"})
        self.assertEqual(row, ["el-1", "deck-1", 4, 12, "chart", "图表", "收入", "全部语境",
                               "甲 | 乙", "supported", "medium", True, False])

    def test_sqlite_sanitation_preserves_rows_schema_and_fts_search(self):
        b = self.exporter()
        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT)")
        db.execute("CREATE TABLE elements (id INTEGER PRIMARY KEY, element_id TEXT, "
                   "source_relative_path TEXT, page INTEGER, shape_id INTEGER, kind TEXT, "
                   "semantic_hint TEXT, context_text TEXT, tags TEXT, name TEXT, page_title TEXT, "
                   "import_status TEXT, risk TEXT, is_top_level INTEGER, animation INTEGER, copy_command TEXT)")
        db.execute("CREATE VIRTUAL TABLE elements_fts USING fts5(semantic_hint,context_text,tags,name,page_title,source_relative_path,content='')")
        db.execute("INSERT INTO elements VALUES(1,'el-1','a.pptx',1,4,'group','example','context','tag',"
                   "'name','title','supported','medium',1,0,'python3 /Users/private/run.py')")
        db.execute("INSERT INTO elements_fts(rowid,semantic_hint,context_text,tags,name,page_title,source_relative_path) "
                   "VALUES(1,'example','context','tag','name','title','a.pptx')")
        db.execute("INSERT INTO metadata VALUES('source_path','/Users/private/Documents/project/elements/elements.jsonl')")
        db.commit()
        b.sanitize_sqlite_connection(db, self.sanitizer())
        self.assertEqual(db.execute("SELECT count(*) FROM elements").fetchone()[0], 1)
        self.assertEqual(db.execute("SELECT rowid FROM elements_fts WHERE elements_fts MATCH 'example'").fetchall(), [(1,)])
        self.assertNotIn("/Users/", db.execute("SELECT copy_command FROM elements").fetchone()[0])
        self.assertEqual(db.execute("SELECT value FROM metadata WHERE key='source_path'").fetchone()[0],
                         "index://ppt-element-catalog/elements.jsonl")
        db.close()

    def test_sqlite_preserves_chinese_bigram_search_when_redacting_paths(self):
        b = self.exporter()
        for context in ("unchanged", "/Users/private/Desktop/ppt/ppt/a.pptx"):
            with self.subTest(context=context):
                db = sqlite3.connect(":memory:")
                db.executescript(
                    "CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);"
                    "CREATE TABLE elements(id INTEGER PRIMARY KEY,semantic_hint TEXT,context_text TEXT,"
                    "tags TEXT,name TEXT,page_title TEXT,source_relative_path TEXT,copy_command TEXT);"
                    "CREATE VIRTUAL TABLE elements_fts USING fts5(semantic_hint,context_text,tags,name,page_title,source_relative_path,content='');")
                db.execute("INSERT INTO elements VALUES(1,'收入增长',?,'','','','a.pptx','/Users/private/tool.py')", (context,))
                db.execute("INSERT INTO elements_fts(rowid,semantic_hint) VALUES(1,'收入增长 收入 入增 增长')")
                db.commit()
                b.sanitize_sqlite_connection(db, self.sanitizer())
                self.assertEqual(db.execute("SELECT rowid FROM elements_fts WHERE elements_fts MATCH '增长'").fetchall(), [(1,)])
                db.close()

    def test_full_export_preserves_duplicates_and_unmanifested_exact_previews(self):
        b = self.exporter()
        with tempfile.TemporaryDirectory(prefix="portable-export-test-") as temp:
            root = Path(temp)
            cat, elem, output = root / "cat", root / "elem", root / "out"
            (cat / "previews/decks").mkdir(parents=True)
            (cat / "previews/slides").mkdir()
            elem.mkdir()
            (cat / "previews/decks/d.png").write_bytes(b"preview-original-bytes")
            (cat / "previews/slides/d-s0001.png").write_bytes(b"exact-preview-bytes")
            deck = {"deck_id": "d", "deck_name": "Deck", "relative_path": "sub/a.pptx",
                    "absolute_path": "/Users/private/ppt/sub/a.pptx", "collection": "sub",
                    "asset_kind": "template_deck", "slide_count": 1,
                    "preview": "previews/decks/d.png", "is_duplicate": False, "sha256": "abc", "size_bytes": 100}
            duplicate = dict(deck, deck_id="d2", relative_path="copy/a.pptx", is_duplicate=True)
            catalog = {"generated_at": "2020-01-01T00:00:00Z", "root": "/Users/private/ppt",
                       "decks": [deck, duplicate], "slides": [
                           {"slide_id": "d-s0001", "deck_id": "d", "source_slide": 1,
                            "title_guess": "One", "visible_text": "all text", "query_tags": ["tag"]},
                           {"slide_id": "d2-s0001", "deck_id": "d2", "source_slide": 1,
                            "title_guess": "One", "visible_text": "all text", "query_tags": ["tag"]}]}
            (cat / "catalog.json").write_text(json.dumps(catalog))
            for name in ["decks.csv", "slides.csv"]:
                (cat / name).write_text('path,text\n"/Users/private/ppt/sub/a.pptx","kept"\n')
            for name in ["inventory-audit.json", "errors.json", "preview-errors.json"]:
                (cat / name).write_text("{}")
            (elem / "summary.json").write_text(json.dumps({"generated_at": "2020-01-02T00:00:00Z", "counts": {"elements": 1, "errors": 0}}))
            (elem / "errors.json").write_text("[]")
            (elem / "state.json").write_text("{}")
            (elem / "decks.jsonl").write_text(json.dumps(deck) + "\n" + json.dumps(duplicate) + "\n")
            (elem / "elements.jsonl").write_text(json.dumps({"element_id": "el-1", "source_path": "/Users/private/ppt/sub/a.pptx"}) + "\n")
            db = sqlite3.connect(elem / "elements.sqlite3")
            db.executescript("CREATE TABLE metadata (key TEXT PRIMARY KEY,value TEXT);"
                             "CREATE TABLE elements (id INTEGER PRIMARY KEY,element_id TEXT,source_relative_path TEXT,page INTEGER,shape_id INTEGER,kind TEXT,semantic_hint TEXT,context_text TEXT,tags TEXT,name TEXT,page_title TEXT,import_status TEXT,risk TEXT,is_top_level INTEGER,animation INTEGER,copy_command TEXT);"
                             "CREATE VIRTUAL TABLE elements_fts USING fts5(semantic_hint,context_text,tags,name,page_title,source_relative_path,content='');"
                             "INSERT INTO elements VALUES(1,'el-1','sub/a.pptx',1,4,'group','hint','context','tag','n','t','supported','medium',1,0,'');"
                             "INSERT INTO metadata VALUES('source_path','/Users/private/ppt');")
            db.commit()
            db.close()
            report = b.export_bundle_data(cat, elem, output)
            self.assertEqual({key: report[key] for key in ["decks", "slides", "elements", "previews", "exactPreviews"]},
                             {"decks": 2, "slides": 2, "elements": 1, "previews": 2, "exactPreviews": 1})
            self.assertEqual((output / "previews/full/decks/d.png").read_bytes(), b"preview-original-bytes")
            self.assertTrue((output / "engineering/elements.jsonl.gz").exists())
            self.assertTrue((output / "engineering/elements.sqlite3").exists())
            self.assertTrue((output / "data/manifest.js").exists())
            self.assertNotIn("/Users/private", (output / "data/decks-000.js").read_text())


if __name__ == "__main__":
    unittest.main()
