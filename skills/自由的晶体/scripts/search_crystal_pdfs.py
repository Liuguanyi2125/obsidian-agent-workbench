#!/usr/bin/env python3
import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path("/Users/fangyuan/Documents/New project")
CORPUS_ROOT = PROJECT_ROOT / "outputs" / "elevenlabs" / "free-crystal-video-pdf-20260426"


def ensure_local_site_packages(project_root):
    candidates = [
        project_root / ".venv-elevenlabs-pdf" / "lib" / "python3.9" / "site-packages",
        project_root / ".venv-video-to-pdf" / "lib" / "python3.9" / "site-packages",
        Path("/Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages"),
    ]
    for path in candidates:
        if path.exists() and str(path) not in sys.path:
            sys.path.insert(0, str(path))


def load_manifest(project_root):
    corpus_root = project_root / "outputs" / "elevenlabs" / "free-crystal-video-pdf-20260426"
    status_csv = corpus_root / "conversion_status.csv"
    if not status_csv.exists():
        raise FileNotFoundError(f"Missing status CSV: {status_csv}")
    collections = {}
    with status_csv.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("status") and row["status"] != "done":
                continue
            pdf_path = Path(row["pdf_path"])
            if not pdf_path.is_absolute():
                pdf_path = project_root / pdf_path
            visible_pdf = Path(row["visible_pdf_path"])
            if not visible_pdf.is_absolute():
                visible_pdf = project_root / visible_pdf
            transcript_txt = Path(row["transcript_txt"])
            if not transcript_txt.is_absolute():
                transcript_txt = project_root / transcript_txt
            segmented_markdown = Path(row["segmented_markdown"])
            if not segmented_markdown.is_absolute():
                segmented_markdown = project_root / segmented_markdown
            collection_index = int(row["collection_index"])
            collection = collections.setdefault(
                collection_index,
                {
                    "index": collection_index,
                    "season_id": "",
                    "title": row["collection_title"],
                    "root": pdf_path.parents[1],
                    "full_pdf": None,
                    "records": [],
                },
            )
            collection["records"].append(
                {
                    "video_index": int(row["video_index"]),
                    "title": row["title"],
                    "pdf": pdf_path,
                    "visible_pdf": visible_pdf,
                    "transcript_txt": transcript_txt,
                    "segmented_markdown": segmented_markdown,
                    "page_count": int(row["page_count"]),
                    "segments": int(row["segments"]),
                    "duration_seconds": float(row["duration_seconds"]),
                }
            )

    for collection in collections.values():
        collection["records"].sort(key=lambda item: item["video_index"])
        collection["video_total"] = len(collection["records"])
        full_pdf_name = f"{collection['title']}-合集-完整版.pdf"
        full_pdf = collection["root"] / full_pdf_name
        if full_pdf.exists():
            collection["full_pdf"] = full_pdf
    return [collections[index] for index in sorted(collections)]


def list_single_pdfs(collections, collection_filter=None):
    records = []
    for collection in collections:
        if collection_filter and collection_filter not in collection["title"] and collection_filter not in str(collection["index"]):
            continue
        for item in collection["records"]:
            records.append(
                {
                    "collection": collection["title"],
                    "collection_index": collection["index"],
                    "pdf": item["pdf"],
                    "visible_pdf": item["visible_pdf"],
                    "transcript_txt": item["transcript_txt"],
                    "segmented_markdown": item["segmented_markdown"],
                    "title": item["title"],
                    "page_count": item["page_count"],
                    "segments": item["segments"],
                    "duration_seconds": item["duration_seconds"],
                }
            )
    return records


def cache_key(path):
    stat = path.stat()
    raw = f"{path.resolve()}::{stat.st_size}::{stat.st_mtime_ns}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def load_cache(cache_path):
    if not cache_path.exists():
        return {}
    try:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_cache(cache_path, cache):
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")


def extract_pdf_text(path, cache, use_cache=True):
    key = cache_key(path)
    if use_cache and key in cache:
        return cache[key]
    ensure_local_site_packages(PROJECT_ROOT)
    try:
        from pypdf import PdfReader
    except ImportError:
        raise SystemExit(
            "Missing pypdf. Expected it under this project's .venv-elevenlabs-pdf, .venv-video-to-pdf, or Codex primary runtime."
        )

    reader = PdfReader(str(path))
    pages = []
    for page_index, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        pages.append({"page": page_index, "text": re.sub(r"\s+", " ", text).strip()})
    if use_cache:
        cache[key] = pages
    return pages


def make_snippet(text, query, width):
    compact = re.sub(r"\s+", " ", text).strip()
    lower = compact.lower()
    q = query.lower()
    idx = lower.find(q)
    if idx < 0:
        tokens = [part.lower() for part in re.split(r"\s+", query) if part]
        idx = min([lower.find(token) for token in tokens if lower.find(token) >= 0] or [0])
    start = max(0, idx - width // 2)
    end = min(len(compact), start + width)
    return compact[start:end]


def score_text(text, query, collection, title):
    haystack = f"{collection} {title} {text}".lower()
    query_lower = query.lower().strip()
    tokens = [token.lower() for token in re.split(r"\s+", query_lower) if token]
    score = 0
    if query_lower and query_lower in haystack:
        score += 20 + haystack.count(query_lower) * 5
    for token in tokens:
        score += haystack.count(token) * 3
    if query_lower in collection.lower() or query_lower in title.lower():
        score += 10
    return score


def search(records, query, limit, context_width, cache_path, use_cache):
    cache = load_cache(cache_path) if use_cache else {}
    hits = []
    for record in records:
        pages = extract_pdf_text(record["pdf"], cache, use_cache=use_cache)
        for page in pages:
            score = score_text(page["text"], query, record["collection"], record["title"])
            if score <= 0:
                continue
            hits.append(
                {
                    "score": score,
                    "collection": record["collection"],
                    "collection_index": record["collection_index"],
                    "title": record["title"],
                    "page": page["page"],
                    "pdf": str(record["pdf"]),
                    "visible_pdf": str(record["visible_pdf"]),
                    "transcript_txt": str(record["transcript_txt"]),
                    "segmented_markdown": str(record["segmented_markdown"]),
                    "page_count": record["page_count"],
                    "segments": record["segments"],
                    "snippet": make_snippet(page["text"], query, context_width),
                }
            )
    if use_cache:
        save_cache(cache_path, cache)
    hits.sort(key=lambda item: item["score"], reverse=True)
    return hits[:limit]


def print_markdown(hits):
    if not hits:
        print("No matching PDF text found.")
        return
    for index, hit in enumerate(hits, start=1):
        print(f"## {index}. {hit['collection']} / p.{hit['page']}")
        print(f"- PDF: `{hit['pdf']}`")
        print(f"- Obsidian PDF: `{hit['visible_pdf']}`")
        print(f"- Transcript: `{hit['transcript_txt']}`")
        print(f"- Video PDF: {hit['title']}")
        print(f"- Score: {hit['score']}")
        print(f"- Snippet: {hit['snippet']}")
        print()


def main():
    parser = argparse.ArgumentParser(description="Search local 自由的晶体 PPT PDFs.")
    parser.add_argument("--query", help="Search query. Use focused PPT keywords.")
    parser.add_argument("--collection", help="Restrict to collection title or season_id substring.")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--context", type=int, default=260)
    parser.add_argument("--root", default=str(PROJECT_ROOT))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--list-collections", action="store_true")
    args = parser.parse_args()

    project_root = Path(args.root)
    ensure_local_site_packages(project_root)
    collections = load_manifest(project_root)

    if args.list_collections:
        for collection in collections:
            pdf_count = len(collection["records"])
            full_pdf = str(collection["full_pdf"]) if collection["full_pdf"] else ""
            print(f"{collection['index']:02d}\t{collection['title']}\t{pdf_count} PDFs\t{full_pdf}")
        return

    if not args.query:
        raise SystemExit("--query is required unless --list-collections is used")

    records = list_single_pdfs(collections, collection_filter=args.collection)
    cache_path = project_root / "outputs" / "elevenlabs" / "free-crystal-video-pdf-20260426" / ".crystal_pdf_text_cache.json"
    hits = search(records, args.query, args.limit, args.context, cache_path, use_cache=not args.no_cache)

    if args.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
    else:
        print_markdown(hits)


if __name__ == "__main__":
    main()
