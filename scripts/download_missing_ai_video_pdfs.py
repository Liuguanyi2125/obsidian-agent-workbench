#!/usr/bin/env python3
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "ai-video-papers-20260430"
PDF_DIR = OUT / "pdfs"
TRASH = ROOT / ".trash"


def is_complete_pdf(path: Path) -> bool:
    if not path.exists() or path.stat().st_size <= 20_000:
        return False
    try:
        with path.open("rb") as fh:
            fh.seek(max(0, path.stat().st_size - 4096))
            return b"%%EOF" in fh.read()
    except OSError:
        return False


def seed_partial(clean_id: str, part_path: Path) -> str:
    if part_path.exists():
        return "existing-part"
    candidates = sorted(TRASH.glob(f"*_{clean_id}.partial.pdf"))
    if not candidates:
        return "none"
    source = candidates[-1]
    shutil.copy2(source, part_path)
    return str(source)


def load_targets() -> list[dict]:
    papers_path = OUT / "papers.json"
    if not papers_path.exists():
        raise SystemExit(f"missing {papers_path}")
    papers = json.loads(papers_path.read_text(encoding="utf-8"))
    targets = []
    for paper in papers:
        arxiv_id = paper["arxiv_id"]
        clean_id = arxiv_id.replace("/", "_")
        pdf_url = paper.get("pdf_url")
        if not pdf_url:
            continue
        pdf_path = PDF_DIR / f"{clean_id}.pdf"
        if is_complete_pdf(pdf_path):
            continue
        targets.append(
            {
                "arxiv_id": arxiv_id,
                "clean_id": clean_id,
                "title": paper.get("title", ""),
                "pdf_url": pdf_url,
                "pdf_path": pdf_path,
                "part_path": pdf_path.with_suffix(".pdf.part"),
            }
        )
    return targets


def download(target: dict, sleep_seconds: int) -> dict:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    seed = seed_partial(target["clean_id"], target["part_path"])
    cmd = [
        "curl",
        "-L",
        "--fail",
        "-C",
        "-",
        "--retry",
        "4",
        "--retry-all-errors",
        "--retry-delay",
        "10",
        "--connect-timeout",
        "30",
        "--speed-time",
        "75",
        "--speed-limit",
        "1024",
        "--max-time",
        "900",
        "-A",
        "Mozilla/5.0 ai-video-paper-resumer/20260430",
        "-o",
        str(target["part_path"]),
        target["pdf_url"],
    ]
    print(f"[download] {target['arxiv_id']} seed={seed}", flush=True)
    result = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    status = {
        "arxiv_id": target["arxiv_id"],
        "url": target["pdf_url"],
        "seed": seed,
        "returncode": result.returncode,
        "stderr_tail": result.stderr[-1200:],
    }
    if is_complete_pdf(target["part_path"]):
        target["part_path"].replace(target["pdf_path"])
        status.update(
            {
                "status": "downloaded",
                "path": str(target["pdf_path"]),
                "bytes": target["pdf_path"].stat().st_size,
            }
        )
    else:
        status.update(
            {
                "status": "failed",
                "part_path": str(target["part_path"]),
                "bytes": target["part_path"].stat().st_size if target["part_path"].exists() else 0,
            }
        )
    if sleep_seconds:
        time.sleep(sleep_seconds)
    return status


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="maximum missing PDFs to try; 0 means all")
    parser.add_argument("--sleep", type=int, default=8, help="seconds to sleep between downloads")
    args = parser.parse_args()

    targets = load_targets()
    if args.limit > 0:
        targets = targets[: args.limit]
    print(json.dumps({"missing": len(targets), "output": str(OUT)}, ensure_ascii=False), flush=True)
    results = []
    for target in targets:
        results.append(download(target, args.sleep))
        print(json.dumps(results[-1], ensure_ascii=False), flush=True)
    result_path = OUT / "resume-download-results.json"
    result_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    failed = [item for item in results if item.get("status") != "downloaded"]
    print(json.dumps({"attempted": len(results), "downloaded": len(results) - len(failed), "failed": len(failed), "result_path": str(result_path)}, ensure_ascii=False), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
