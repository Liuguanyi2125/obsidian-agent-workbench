#!/usr/bin/env python3
import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

from bili_collection_utils import DEFAULT_MID, collection_dir_name, fetch_all_seasons, safe_filename

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESS_ONE_SCRIPT = PROJECT_ROOT / "scripts" / "process_bili_collection.py"
VENV_PYTHON = PROJECT_ROOT / ".venv-video-to-pdf" / "bin" / "python"


def resolve_python() -> str:
    return str(VENV_PYTHON if VENV_PYTHON.exists() else Path(sys.executable))


def build_collection_overview(output_base: Path, metas: List[Dict[str, Any]]) -> None:
    rows: List[Dict[str, Any]] = []
    for index, meta in enumerate(metas, start=1):
        root = output_base / collection_dir_name(meta)
        csv_path = root / "conversion_status.csv"
        title = meta.get("title") or meta.get("name") or f"season-{meta['season_id']}"
        current_pdf = root / f"{safe_filename(title)}-合集-当前可访问版.pdf"
        full_pdf = root / f"{safe_filename(title)}-合集-完整版.pdf"
        status_counts = {"完整": 0, "不完整": 0, "缺视频": 0, "待转PDF": 0}
        if csv_path.exists():
            with open(csv_path, newline="", encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
        rows.append(
            {
                "index": index,
                "season_id": meta["season_id"],
                "title": meta["title"],
                "video_total": meta.get("total") or 0,
                "complete_count": status_counts.get("完整", 0),
                "incomplete_count": status_counts.get("不完整", 0),
                "missing_video_count": status_counts.get("缺视频", 0),
                "pending_pdf_count": status_counts.get("待转PDF", 0),
                "root_path": str(root.resolve()),
                "current_pdf": str(current_pdf.resolve()) if current_pdf.exists() else "",
                "full_pdf": str(full_pdf.resolve()) if full_pdf.exists() else "",
            }
        )

    csv_out = output_base / "ALL_COLLECTIONS_STATUS.csv"
    with open(csv_out, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "index",
                "season_id",
                "title",
                "video_total",
                "complete_count",
                "incomplete_count",
                "missing_video_count",
                "pending_pdf_count",
                "root_path",
                "current_pdf",
                "full_pdf",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    total_collections = len(rows)
    total_videos = sum(int(row["video_total"]) for row in rows)
    total_complete = sum(int(row["complete_count"]) for row in rows)
    markdown = [
        "# 自由的晶体 合集总览",
        "",
        f"- 合集数：`{total_collections}`",
        f"- 视频总数：`{total_videos}`",
        f"- 已完整产出的单集 PDF 数：`{total_complete}`",
        f"- 汇总 CSV：`{csv_out.resolve()}`",
        "",
        "| # | 合集 | 视频数 | 完整 | 不完整 | 缺视频 | 待转PDF | 完整版PDF |",
        "|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        markdown.append(
            f"| {row['index']:02d} | {row['title']} | {row['video_total']} | "
            f"{row['complete_count']} | {row['incomplete_count']} | "
            f"{row['missing_video_count']} | {row['pending_pdf_count']} | "
            f"{'已生成' if row['full_pdf'] else '未完成'} |"
        )
    (output_base / "ALL_COLLECTIONS_STATUS.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Process all Bilibili collections for a creator.")
    parser.add_argument("--mid", type=int, default=DEFAULT_MID)
    parser.add_argument("--output-base", default=str(PROJECT_ROOT / "outputs" / "bili_collections"))
    parser.add_argument(
        "--manifest",
        default=str(PROJECT_ROOT / "outputs" / "bili_collections_manifest.json"),
    )
    parser.add_argument("--include", help="Only process collections whose title/name contains this text.")
    parser.add_argument("--start-at", help="Start processing when season_id or title contains this text.")
    parser.add_argument("--limit", type=int, help="Only process the first N matching collections.")
    parser.add_argument("--continue-on-error", action="store_true")
    parser.add_argument("--skip-download", action="store_true")
    parser.add_argument("--skip-safari", action="store_true")
    parser.add_argument("--skip-convert", action="store_true")
    parser.add_argument("--skip-report", action="store_true")
    parser.add_argument("--model", default="small")
    parser.add_argument("--threshold", type=float, default=0.85)
    parser.add_argument("--min-duration", type=int, default=10)
    parser.add_argument("--lang", default="zh")
    args = parser.parse_args()

    output_base = Path(args.output_base)
    output_base.mkdir(parents=True, exist_ok=True)

    seasons = fetch_all_seasons(args.mid)
    metas = [season["meta"] for season in seasons]
    if args.include:
        metas = [
            meta
            for meta in metas
            if args.include in (meta.get("title") or "") or args.include in (meta.get("name") or "")
        ]

    if args.start_at:
        started = False
        filtered: List[Dict[str, Any]] = []
        for meta in metas:
            if not started:
                haystack = f"{meta.get('season_id')} {meta.get('title')} {meta.get('name')}"
                if args.start_at in haystack:
                    started = True
            if started:
                filtered.append(meta)
        metas = filtered

    if args.limit is not None:
        metas = metas[: args.limit]

    manifest = {
        "mid": args.mid,
        "collection_count": len(metas),
        "video_count": sum(int(meta.get("total") or 0) for meta in metas),
        "collections": [
            {
                "season_id": meta["season_id"],
                "title": meta.get("title"),
                "name": meta.get("name"),
                "total": meta.get("total"),
                "output_dir_name": collection_dir_name(meta),
            }
            for meta in metas
        ],
    }
    manifest_path = Path(args.manifest)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    failures: List[str] = []
    for index, meta in enumerate(metas, start=1):
        root = output_base / collection_dir_name(meta)
        command = [
            resolve_python(),
            str(PROCESS_ONE_SCRIPT),
            "--mid",
            str(args.mid),
            "--season-id",
            str(meta["season_id"]),
            "--output-root",
            str(root),
            "--model",
            args.model,
            "--threshold",
            str(args.threshold),
            "--min-duration",
            str(args.min_duration),
            "--lang",
            args.lang,
        ]
        if args.skip_download:
            command.append("--skip-download")
        if args.skip_safari:
            command.append("--skip-safari")
        if args.skip_convert:
            command.append("--skip-convert")
        if args.skip_report:
            command.append("--skip-report")

        print(f"[{index:02d}/{len(metas):02d}] Processing season {meta['season_id']} {meta['title']}")
        try:
            subprocess.run(command, check=True)
        except subprocess.CalledProcessError as exc:
            failures.append(f"{meta['season_id']} {meta['title']}: exit {exc.returncode}")
            print(f"FAILED: {failures[-1]}")
            if not args.continue_on_error:
                break

    build_collection_overview(output_base, metas)

    if failures:
        raise SystemExit("Failures:\n" + "\n".join(failures))


if __name__ == "__main__":
    main()
