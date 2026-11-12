#!/usr/bin/env python3
"""Export an existing PPT catalog without reading or modifying PPT originals."""
import argparse
import collections
import gzip
import hashlib
import json
import re
import shutil
import sqlite3
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote


VERSION = "2026.08.28-portable.1"
TYPE_LABELS = {
    "animation_library": "动画库", "chart_library": "图表库",
    "component_library": "组件素材库", "consulting_template": "咨询模板",
    "inspiration_handbook": "灵感手册", "layout_library": "版式库",
    "logic_diagram_library": "逻辑图示库", "report_template": "汇报模板",
    "single_layout_template": "单页版式", "template_deck": "整套模板",
    "tutorial_or_demo": "教程与示例",
}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
LOCAL_MARKERS = ("/Users/", "/home/", "/private/tmp/", "/var/folders/", "/private/var/folders/")


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class Sanitizer:
    """Preserve information structure while removing machine-specific roots."""

    def __init__(self, resource_root, catalog_dir, element_dir, tools_dir=""):
        pairs = [
            (str(resource_root).rstrip("/"), "resource://"),
            (str(catalog_dir).rstrip("/"), "index://ppt-resource-pack"),
            (str(element_dir).rstrip("/"), "index://ppt-element-catalog"),
        ]
        if tools_dir:
            pairs.append((str(tools_dir).rstrip("/"), "tool://"))
        self.pairs = []
        for old, new in sorted(pairs, key=lambda pair: len(pair[0]), reverse=True):
            if old:
                self.pairs.append((old, new))
                encoded = quote(old, safe="/")
                if encoded != old:
                    self.pairs.append((encoded, new))

    text_root_pattern = re.compile(r"(?:/private)?/var/folders/[^/\"'\s]+/[^/\"'\s]+/")
    temp_pattern = re.compile(r"(?:/private)?/tmp/")
    user_pattern = re.compile(r"/(?:Users|home)/[^/\"'\s]+/")
    volumes_pattern = re.compile(r"/Volumes/[^/\"'\s]+/")
    drive_pattern = re.compile(r"(?<!\w)([A-Za-z]):[\\/]+")
    windows_user_pattern = re.compile(
        r"resource://drive-[A-Z]/(?:Users|Documents and Settings)[\\/]+[^\\/\"']+[\\/]+",
        flags=re.IGNORECASE)
    file_uri_pattern = re.compile(r"file:/{2,3}(?=(?:resource|index|tool)://)")
    preview_pattern = re.compile(r"previews/(decks|slides)/")

    def text(self, value):
        if not value:
            return value
        result = value
        for old, new in self.pairs:
            replacement = new if new.endswith("://") else new + "/"
            result = result.replace(old + "/", replacement)
            result = result.replace('"' + old + '"', '"' + new + '"')
            result = result.replace("'" + old + "'", "'" + new + "'")
            if result == old:
                result = new
        result = self.text_root_pattern.sub("tool://omitted-cache/", result)
        result = self.temp_pattern.sub("tool://omitted-cache/", result)
        result = self.user_pattern.sub("tool://local-user/", result)
        result = self.volumes_pattern.sub("resource://external-volume/", result)
        result = self.drive_pattern.sub(
            lambda match: "resource://drive-" + match.group(1).upper() + "/", result)
        result = self.windows_user_pattern.sub("resource://local-user/", result)
        result = self.file_uri_pattern.sub("", result)
        result = self.preview_pattern.sub(r"previews/full/\1/", result)
        result = result.replace("index://ppt-resource-pack/previews/full/", "previews/full/")
        return result

    def clean(self, value):
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, dict):
            return {self.text(key): self.clean(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [self.clean(item) for item in value]
        return value


def js_payload(kind, rows):
    return b"window.PPT_INDEX_ADD(" + json_bytes(kind) + b"," + json_bytes(rows) + b");\n"


def iter_chunks(rows, max_records=5000, max_bytes=8 * 1024 * 1024):
    batch, size = [], 64
    for row in rows:
        encoded_size = len(json_bytes(row)) + 1
        if encoded_size + 64 > max_bytes:
            raise ValueError("A single search record is larger than the shard byte limit")
        if batch and (len(batch) >= max_records or size + encoded_size > max_bytes):
            yield batch
            batch, size = [], 64
        batch.append(row)
        size += encoded_size
    if batch:
        yield batch


def write_shards(output, kind, rows):
    paths, count, details = [], 0, []
    for index, batch in enumerate(iter_chunks(rows)):
        relative = "data/" + kind + "-" + str(index).zfill(3) + ".js"
        payload = js_payload(kind, batch)
        (output / relative).write_bytes(payload)
        paths.append(relative)
        count += len(batch)
        details.append({"path": relative, "records": len(batch), "bytes": len(payload),
                        "sha256": hashlib.sha256(payload).hexdigest()})
    return paths, count, details


def page_row(slide, exact_previews):
    return [
        slide["slide_id"], slide["deck_id"],
        slide.get("source_slide", slide.get("template_page")),
        slide.get("title_guess", ""), slide.get("layout_family", ""),
        " | ".join(slide.get("query_tags", [])),
        slide.get("visible_text", "\n".join(slide.get("texts", []))),
        exact_previews.get(slide["slide_id"], ""),
    ]


def element_row(row, path_to_deck):
    relative_path = row["source_relative_path"]
    if relative_path not in path_to_deck:
        raise ValueError("Element source missing match in deck catalog: " + relative_path)
    return [
        row["element_id"], path_to_deck[relative_path], row["page"], row["shape_id"],
        row["kind"], row["name"], row["semantic_hint"], row["context_text"], row["tags"],
        row["import_status"], row["risk"], bool(row["is_top_level"]), bool(row["animation"]),
    ]


def fts_tokens(value):
    """Same tokenizer as the source build_element_sqlite.py (v0.1.0)."""
    text = " ".join(unicodedata.normalize("NFKC", str(value or "")).casefold().split())
    tokens, seen = [], set()
    for token in re.findall(r"[a-z0-9][a-z0-9_.+%/-]*", text):
        if token not in seen:
            seen.add(token)
            tokens.append(token)
    for run in re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff]+", text):
        candidates = ([run] if len(run) <= 12 else []) + [run[index:index + 2] for index in range(len(run) - 1)]
        for token in candidates:
            if token not in seen:
                seen.add(token)
                tokens.append(token)
    return " ".join(tokens)


def sanitize_sqlite_connection(db, sanitizer):
    """Keep original FTS unless searchable text changes; retain its tokenizer."""
    db.execute("PRAGMA secure_delete=ON")
    text_columns = [
        row[1] for row in db.execute("PRAGMA table_info(elements)")
        if row[2].upper() == "TEXT"
    ]
    changed = []
    search_fields = {"semantic_hint", "context_text", "tags", "name", "page_title", "source_relative_path"}
    search_text_changed = False
    query = "SELECT id," + ",".join(text_columns) + " FROM elements ORDER BY id"
    assignment = ",".join(column + "=?" for column in text_columns)
    for row in db.execute(query):
        clean = tuple(sanitizer.text(value) if isinstance(value, str) else value for value in row[1:])
        if clean != tuple(row[1:]):
            search_text_changed = search_text_changed or any(
                column in search_fields and original != replacement
                for column, original, replacement in zip(text_columns, row[1:], clean))
            changed.append(clean + (row[0],))
        if len(changed) >= 5000:
            db.executemany("UPDATE elements SET " + assignment + " WHERE id=?", changed)
            changed.clear()
    if changed:
        db.executemany("UPDATE elements SET " + assignment + " WHERE id=?", changed)
    for key, value in list(db.execute("SELECT key,value FROM metadata")):
        clean = sanitizer.text(value)
        if clean != value:
            db.execute("UPDATE metadata SET value=? WHERE key=?", (clean, key))
    exists_fts = db.execute("SELECT 1 FROM sqlite_master WHERE name='elements_fts'").fetchone()
    if exists_fts and search_text_changed:
        db.execute("INSERT INTO elements_fts(elements_fts) VALUES('delete-all')")
        db.executemany(
            "INSERT INTO elements_fts(rowid,semantic_hint,context_text,tags,name,page_title,source_relative_path) VALUES(?,?,?,?,?,?,?)",
            ((row[0], *(fts_tokens(value) for value in row[1:]))
             for row in db.execute("SELECT id,semantic_hint,context_text,tags,name,page_title,source_relative_path FROM elements ORDER BY id")))
    db.commit()
    db.execute("VACUUM")
    result = db.execute("PRAGMA integrity_check").fetchone()[0]
    if result != "ok":
        raise RuntimeError("Exported SQLite failed integrity check: " + result)


def export_sqlite(source, destination, sanitizer):
    source_db = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
    destination_db = sqlite3.connect(destination)
    try:
        source_db.backup(destination_db)
        destination_db.execute("PRAGMA journal_mode=MEMORY")
        expected_count = source_db.execute("SELECT count(*) FROM elements").fetchone()[0]
        source_schema = source_db.execute(
            "SELECT name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name").fetchall()
        sanitize_sqlite_connection(destination_db, sanitizer)
        count = destination_db.execute("SELECT count(*) FROM elements").fetchone()[0]
        output_schema = destination_db.execute(
            "SELECT name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name").fetchall()
        if count != expected_count or output_schema != source_schema:
            raise RuntimeError("SQLite export changed the row count or schema")
    finally:
        destination_db.close()
        source_db.close()
    with open(destination, "rb") as stream:
        carry = b""
        while block := stream.read(1024 * 1024):
            scan = carry + block
            if any(marker.encode() in scan for marker in LOCAL_MARKERS):
                raise RuntimeError("Machine-specific paths remain in SQLite bytes")
            carry = scan[-256:]
    return count


def gzip_sanitized(source, destination, sanitizer, *, is_jsonl=False):
    """Line-streaming preserves every JSONL key/value and keeps memory bounded."""
    digest, line_count, raw_bytes = hashlib.sha256(), 0, 0
    with open(source, "rb") as input_stream, open(destination, "wb") as output_stream:
        with gzip.GzipFile(filename="", mode="wb", fileobj=output_stream, compresslevel=6, mtime=0) as compressed:
            for line in input_stream:
                digest.update(line)
                raw_bytes += len(line)
                clean_text = sanitizer.text(line.decode("utf-8"))
                if any(marker in clean_text for marker in LOCAL_MARKERS):
                    raise RuntimeError("An unredacted machine path remains in " + source.name)
                compressed.write(clean_text.encode("utf-8"))
                if is_jsonl and clean_text.strip():
                    line_count += 1
    return {"sourceBytes": raw_bytes, "sourceSha256": digest.hexdigest(),
            "bytes": destination.stat().st_size, "sha256": sha256_file(destination),
            **({"records": line_count} if is_jsonl else {})}


def write_json(destination, value):
    destination.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def export_bundle_data(catalog_dir, element_dir, output, stage="all"):
    started = time.monotonic()
    catalog_dir, element_dir, output = map(lambda path: Path(path).resolve(), (catalog_dir, element_dir, output))
    for directory in ("data", "engineering", "previews/full"):
        (output / directory).mkdir(parents=True, exist_ok=True)
    print("Loading the current catalog snapshot...", flush=True)
    catalog = json.loads((catalog_dir / "catalog.json").read_text(encoding="utf-8"))
    element_summary = json.loads((element_dir / "summary.json").read_text(encoding="utf-8"))
    resource_root = catalog["root"]
    workspace = catalog_dir
    while workspace.parent != workspace and workspace.name != "outputs":
        workspace = workspace.parent
    tools_dir = workspace.parent / "tools"
    sanitizer = Sanitizer(resource_root, catalog_dir, element_dir, tools_dir)
    generated_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    engineering = []
    files, chunks = {}, []
    preview_records, exact_previews, deck_previews = [], {}, {}
    valid_page_ids = {slide["slide_id"] for slide in catalog["slides"]}
    preview_source = catalog_dir / "previews"
    print("Copying original preview images and calculating checksums...", flush=True)
    for source in sorted(preview_source.rglob("*")):
        if not source.is_file():
            continue
        source_relative = source.relative_to(preview_source)
        destination_relative = "previews/full/" + source_relative.as_posix()
        destination = output / destination_relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix.lower() in IMAGE_SUFFIXES:
            shutil.copyfile(source, destination)
            checksum = sha256_file(source)
            if sha256_file(destination) != checksum:
                raise RuntimeError("Preview copy verification failed")
            kind = "exact_page" if source_relative.parts[0] == "slides" else "deck_cover"
            preview_records.append({"path": destination_relative, "source": "index://ppt-resource-pack/previews/" + source_relative.as_posix(),
                                    "bytes": destination.stat().st_size, "sha256": checksum, "kind": kind})
            if kind == "exact_page" and source.stem in valid_page_ids:
                exact_previews[source.stem] = destination_relative
            else:
                deck_previews["previews/" + source_relative.as_posix()] = destination_relative
        elif source.suffix.lower() == ".json":
            write_json(destination, sanitizer.clean(json.loads(source.read_text(encoding="utf-8"))))
    write_json(output / "data/previews.json", preview_records)
    tags_by_deck = collections.defaultdict(set)
    for slide in catalog["slides"]:
        tags_by_deck[slide["deck_id"]].update(slide.get("query_tags", []))
    decks = []
    for deck in catalog["decks"]:
        preview = deck_previews.get(deck.get("preview"), "")
        if deck.get("preview") and not preview:
            raise RuntimeError("Catalog references a missing deck preview: " + deck["deck_id"])
        decks.append({
            "id": deck["deck_id"], "name": deck.get("deck_name", deck.get("filename", "")),
            "path": deck["relative_path"], "collection": deck.get("collection", ""),
            "type": deck.get("asset_kind", ""), "typeLabel": TYPE_LABELS.get(deck.get("asset_kind"), deck.get("asset_kind", "")),
            "aspect": deck.get("aspect_label", ""), "tags": sorted(tags_by_deck[deck["deck_id"]]),
            "pages": deck.get("slide_count", 0), "preview": preview, "duplicate": bool(deck.get("is_duplicate")),
            "sha256": deck.get("sha256", ""), "bytes": deck.get("size_bytes", 0),
        })
    files["decks"], deck_count, detail = write_shards(output, "decks", (sanitizer.clean(deck) for deck in decks))
    chunks.extend(detail)
    files["pages"], page_count, detail = write_shards(
        output, "pages", (sanitizer.clean(page_row(slide, exact_previews)) for slide in catalog["slides"]))
    chunks.extend(detail)
    path_to_deck = {deck["relative_path"]: deck["deck_id"] for deck in catalog["decks"]}
    sqlite_source = element_dir / "elements.sqlite3"
    print("Streaming every SQLite element into browser shards...", flush=True)
    source_db = sqlite3.connect(sqlite_source.as_uri() + "?mode=ro", uri=True)
    source_db.row_factory = sqlite3.Row
    try:
        files["elements"], element_count, detail = write_shards(
            output, "elements",
            (sanitizer.clean(element_row(row, path_to_deck)) for row in source_db.execute("SELECT * FROM elements ORDER BY id")))
        chunks.extend(detail)
    finally:
        source_db.close()
    source_expected = element_summary.get("counts", {}).get("elements")
    if source_expected is not None and source_expected != element_count:
        raise RuntimeError("Element snapshot count disagrees with source summary")
    element_errors = json.loads((element_dir / "errors.json").read_text(encoding="utf-8"))
    source_counts = element_summary.get("counts", {})
    counts = {
        "decks": deck_count, "slides": page_count, "elements": element_count,
        "previews": len(preview_records), "deckPreviews": len(deck_previews), "exactPreviews": len(exact_previews),
        "duplicateDecks": sum(deck["duplicate"] for deck in decks),
        "elementParseErrors": len(element_errors), "elementDeckStatus": source_counts.get("deck_status", {}),
        "elementKindsCounts": source_counts.get("kinds", {}),
    }
    limitations = [
        "本次完整导出现有索引快照，没有重新解析或全量重新抽取 PPT 原件。",
        "本包只含查询工具、索引和预览；朋友需另行拥有并解压同一份 PPT 资源包。",
        f"已有 {len(preview_records)} 张预览，其中 {len(exact_previews)} 张是精确页预览；其余为模板首屏，不能冒充目标页画面。",
        f"元素索引保留已有 {len(element_errors)} 条解析错误；详情见 engineering/element-errors.json。缺失元素未伪造补全。",
        "元素仅指既有可复用组件筛选结果，不包含所有基础文字框、普通预设形状及嵌套图片。",
        "自动分类、语义标签和导入状态不是人工确认，也不等于 PowerPoint/WPS 原生验收。",
        "全部重复路径均保留；浏览器可按原始目录查找，原 PPT 文件一律不附带、不修改。",
        "工程数据中的 resource://、index://、tool:// 是脱敏定位 URI，不是可直接执行的操作命令；缓存文件未随包导出。",
    ]
    manifest = {
        "version": VERSION, "generatedAt": generated_at,
        "sourceGeneratedAt": {"catalog": catalog.get("generated_at"), "elements": element_summary.get("generated_at")},
        "counts": counts, "files": files, "limitations": limitations,
        "columns": {
            "pages": ["id", "deck_id", "page", "title", "family", "tagsJoined", "text", "exactPreview"],
            "elements": ["id", "deck_id", "page", "shape_id", "kind", "name", "semantic_hint", "context_text",
                         "tagsJoined", "import_status", "risk", "is_top_level", "animated"],
        },
        "checksums": "data/checksums.json", "previewInventory": "data/previews.json",
    }
    (output / "data/manifest.js").write_bytes(b"window.PPT_INDEX_MANIFEST=" + json_bytes(manifest) + b";\n")
    write_json(output / "data/counts.json", counts)
    write_json(output / "data/checksums.json", {"schema": "ppt-portable-checksums/v1", "chunks": chunks, "previews": preview_records})
    print("Browser data ready: " + json.dumps(counts, ensure_ascii=False), flush=True)
    if stage == "web":
        return counts
    inputs = [
        (catalog_dir / "catalog.json", "catalog.json.gz", False),
        (catalog_dir / "decks.csv", "decks.csv.gz", False),
        (catalog_dir / "slides.csv", "slides.csv.gz", False),
        (element_dir / "decks.jsonl", "element-decks.jsonl.gz", True),
        (element_dir / "elements.jsonl", "elements.jsonl.gz", True),
    ]
    for source, name, is_jsonl in inputs:
        print("Exporting complete engineering snapshot: " + name, flush=True)
        detail = gzip_sanitized(source, output / "engineering" / name, sanitizer, is_jsonl=is_jsonl)
        detail["path"] = "engineering/" + name
        detail["source"] = ("index://ppt-resource-pack/" if source.parent == catalog_dir else "index://ppt-element-catalog/") + source.name
        if name == "elements.jsonl.gz" and detail["records"] != element_count:
            raise RuntimeError("JSONL export count differs from SQLite/browser count")
        if name == "element-decks.jsonl.gz" and detail["records"] != deck_count:
            raise RuntimeError("Deck JSONL count differs from catalog/browser count")
        engineering.append(detail)
    for source, name in [
        (catalog_dir / "inventory-audit.json", "inventory-audit.json"),
        (catalog_dir / "inventory-audit-summary.json", "inventory-audit-summary.json"),
        (catalog_dir / "errors.json", "catalog-errors.json"),
        (catalog_dir / "preview-errors.json", "preview-errors.json"),
        (element_dir / "summary.json", "element-summary.json"),
        (element_dir / "errors.json", "element-errors.json"),
        (element_dir / "state.json", "element-state.json"),
    ]:
        if source.exists():
            destination = output / "engineering" / name
            write_json(destination, sanitizer.clean(json.loads(source.read_text(encoding="utf-8"))))
            engineering.append({"path": "engineering/" + name, "sourceSha256": sha256_file(source),
                                "bytes": destination.stat().st_size, "sha256": sha256_file(destination)})
    errors_jsonl = element_dir / "errors.jsonl"
    if errors_jsonl.exists():
        detail = gzip_sanitized(errors_jsonl, output / "engineering/element-errors.jsonl.gz", sanitizer, is_jsonl=True)
        detail["path"] = "engineering/element-errors.jsonl.gz"
        engineering.append(detail)
    print("Backing up SQLite and sanitizing all text, FTS and unused pages...", flush=True)
    destination_sqlite = output / "engineering/elements.sqlite3"
    sqlite_count = export_sqlite(sqlite_source, destination_sqlite, sanitizer)
    if sqlite_count != element_count:
        raise RuntimeError("Exported SQLite row count changed")
    engineering.append({"path": "engineering/elements.sqlite3", "bytes": destination_sqlite.stat().st_size,
                        "sha256": sha256_file(destination_sqlite), "sourceSha256": sha256_file(sqlite_source),
                        "records": sqlite_count, "integrityCheck": "ok", "schemaPreserved": True, "vacuumed": True})
    report = {
        "schema": "ppt-portable-export-data/v1", "version": VERSION,
        "generatedAt": generated_at, "sourceGeneratedAt": manifest["sourceGeneratedAt"],
        "counts": counts, "engineering": engineering, "limitations": limitations,
        "sourcePolicy": "read-only; no PPT re-indexing; no original PPT files included",
        "redactionPolicy": {"resourceRoot": "resource://", "catalogRoot": "index://ppt-resource-pack",
                            "elementRoot": "index://ppt-element-catalog", "toolsRoot": "tool://",
                            "cacheFiles": "omitted", "sqliteFts": "original FTS retained unless search text is redacted; same v0.1.0 tokenizer used when rebuilding"},
        "durationSeconds": round(time.monotonic() - started, 3),
    }
    write_json(output / "engineering/export-report.json", report)
    print("Data export complete in " + str(report["durationSeconds"]) + " seconds.", flush=True)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog-dir", type=Path, required=True)
    parser.add_argument("--element-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--stage", choices=("all", "web"), default="all")
    arguments = parser.parse_args()
    export_bundle_data(arguments.catalog_dir, arguments.element_dir, arguments.output_dir, arguments.stage)


if __name__ == "__main__":
    main()
