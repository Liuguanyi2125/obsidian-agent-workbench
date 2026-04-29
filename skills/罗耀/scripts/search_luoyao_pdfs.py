#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path

PROJECT_ROOT = Path("/Users/fangyuan/Documents/New project")
CORPUS_ROOT = PROJECT_ROOT / "outputs" / "elevenlabs" / "luoyao-s89-video-pdf-20260427"


def as_abs(project_root, value):
    path = Path(value)
    return path if path.is_absolute() else project_root / path


def load_records(project_root):
    manifest_path = project_root / "outputs" / "elevenlabs" / "luoyao-s89-video-pdf-20260427" / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = []
    for row in manifest.get("records", []):
        if row.get("status") != "done":
            continue
        records.append(
            {
                "index": int(row["index"]),
                "title": row["title"],
                "pdf": as_abs(project_root, row["pdf_path"]),
                "transcript_txt": as_abs(project_root, row["transcript_txt"]),
                "segmented_markdown": as_abs(project_root, row["segmented_markdown"]),
                "segments": int(row.get("segments") or 0),
                "duration_seconds": float(row.get("duration_seconds") or 0),
            }
        )
    return sorted(records, key=lambda item: item["index"])


def normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def make_snippet(text, query, width):
    compact = normalize(text)
    lower = compact.lower()
    query_lower = query.lower()
    idx = lower.find(query_lower)
    if idx < 0:
        tokens = [part.lower() for part in re.split(r"\s+", query_lower) if part]
        idx = min([lower.find(token) for token in tokens if lower.find(token) >= 0] or [0])
    start = max(0, idx - width // 2)
    end = min(len(compact), start + width)
    return compact[start:end]


def score_text(text, query, title):
    haystack = f"{title} {text}".lower()
    query_lower = query.lower().strip()
    tokens = [token.lower() for token in re.split(r"\s+", query_lower) if token]
    score = 0
    if query_lower and query_lower in haystack:
        score += 20 + haystack.count(query_lower) * 5
    for token in tokens:
        score += haystack.count(token) * 3
    if query_lower in title.lower():
        score += 10
    return score


def read_text(path):
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def search(records, query, limit, context_width, lesson_filter=None):
    hits = []
    for record in records:
        if lesson_filter and lesson_filter not in str(record["index"]) and lesson_filter not in record["title"]:
            continue
        transcript = read_text(record["transcript_txt"])
        segmented = read_text(record["segmented_markdown"])
        text = f"{transcript}\n{segmented}"
        score = score_text(text, query, record["title"])
        if score <= 0:
            continue
        hits.append(
            {
                "score": score,
                "lesson": record["index"],
                "title": record["title"],
                "pdf": str(record["pdf"]),
                "transcript_txt": str(record["transcript_txt"]),
                "segmented_markdown": str(record["segmented_markdown"]),
                "segments": record["segments"],
                "duration_seconds": record["duration_seconds"],
                "snippet": make_snippet(text, query, context_width),
            }
        )
    hits.sort(key=lambda item: item["score"], reverse=True)
    return hits[:limit]


def print_markdown(hits):
    if not hits:
        print("No matching 罗耀 S89 text found.")
        return
    for index, hit in enumerate(hits, start=1):
        print(f"## {index}. S89-{hit['lesson']:02d} / {hit['title']}")
        print(f"- PDF: {hit['pdf']}")
        print(f"- Transcript: {hit['transcript_txt']}")
        print(f"- Segmented: {hit['segmented_markdown']}")
        print(f"- Score: {hit['score']}")
        print(f"- Snippet: {hit['snippet']}")
        print()


def main():
    parser = argparse.ArgumentParser(description="Search local 罗耀 S89 layout design transcripts.")
    parser.add_argument("--query", help="Search query. Use focused layout-design keywords.")
    parser.add_argument("--lesson", help="Restrict to lesson number or title substring.")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--context", type=int, default=260)
    parser.add_argument("--root", default=str(PROJECT_ROOT))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--list-lessons", action="store_true")
    args = parser.parse_args()

    project_root = Path(args.root)
    records = load_records(project_root)

    if args.list_lessons:
        for record in records:
            print(f"{record['index']:02d}\t{record['title']}\t{record['segments']} segments\t{record['pdf']}")
        return

    if not args.query:
        raise SystemExit("--query is required unless --list-lessons is used")

    hits = search(records, args.query, args.limit, args.context, lesson_filter=args.lesson)
    if args.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
    else:
        print_markdown(hits)


if __name__ == "__main__":
    main()
