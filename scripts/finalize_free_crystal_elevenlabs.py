#!/usr/bin/env python3
"""Finalize the free-crystal ElevenLabs video-to-PDF rebuild."""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import shutil
from pathlib import Path

from pypdf import PdfReader, PdfWriter


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "outputs" / "elevenlabs" / "free-crystal-video-pdf-20260426"
COURSE_DIR = ROOT / "课程PDF" / "自由的晶体"


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT))


def hms(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def safe_filename(name: str) -> str:
    return "".join("-" if char in '/\\:"*?<>|' else char for char in name).strip()


def ensure_hardlink(source: Path, dest: Path) -> str:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() or dest.is_symlink():
        dest.unlink()
    try:
        os.link(source, dest)
        return "hardlink"
    except OSError:
        shutil.copy2(source, dest)
        return "copy"


def page_count(path: Path) -> int:
    return len(PdfReader(str(path)).pages)


def merge_pdfs(pdf_paths: list[Path], output_path: Path) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    writer = PdfWriter()
    total_pages = 0
    for pdf_path in pdf_paths:
        reader = PdfReader(str(pdf_path))
        total_pages += len(reader.pages)
        for page in reader.pages:
            writer.add_page(page)
    with output_path.open("wb") as handle:
        writer.write(handle)
    return total_pages


def load_jobs() -> list[dict]:
    path = BASE / "collection_jobs.json"
    if not path.exists():
        raise SystemExit(f"Missing collection job manifest: {path}")
    return json.loads(path.read_text(encoding="utf-8"))["collections"]


def load_manifest(collection: dict) -> dict:
    manifest_path = Path(collection["output_dir"]) / "manifest.json"
    if not manifest_path.exists():
        return {"records": []}
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def write_collection_status(collection: dict, records: list[dict], merged_pdf: Path | None, total_pages: int) -> None:
    status_path = Path(collection["output_dir"]) / "STATUS.md"
    lines = [
        f"# {collection['title']} ElevenLabs 转写 PDF 状态",
        "",
        f"- 状态：{'全部完成' if len(records) == collection['video_count'] else '未完成'}",
        f"- 视频数：{collection['video_count']}",
        f"- 已完成：{len(records)}",
        f"- 总时长：{collection['duration_seconds'] / 60:.1f} 分钟",
        f"- PDF 总页数：{total_pages}",
        "- 转写模型：ElevenLabs `scribe_v2`",
        f"- 目录：`{rel(Path(collection['output_dir']))}/`",
        "",
        "## 明细",
        "",
        "| # | 视频 | 时长 | 分段 | 页数 | PDF |",
        "|---:|---|---:|---:|---:|---|",
    ]
    for record in records:
        pdf_path = Path(record["pdf_path"])
        lines.append(
            f"| {record['index']:02d} | {record['title']} | "
            f"{record['duration_seconds'] / 60:.1f} 分钟 | {record['segments']} | "
            f"{page_count(pdf_path)} | [打开 PDF](<pdfs/{pdf_path.name}>) |"
        )
    if merged_pdf:
        lines.extend(["", "## 合集 PDF", "", f"- [打开合集](<{merged_pdf.name}>)"])
    status_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    jobs = load_jobs()
    (COURSE_DIR / "合集完整版").mkdir(parents=True, exist_ok=True)
    (COURSE_DIR / "单集PDF").mkdir(parents=True, exist_ok=True)

    # Remove stale generated links from previous finalize runs.
    for pdf in COURSE_DIR.rglob("*.pdf"):
        pdf.unlink()

    all_rows: list[dict] = []
    index_rows: list[dict] = []
    link_modes: set[str] = set()
    total_videos = 0
    total_done = 0
    total_duration = 0.0
    total_pages = 0
    total_segments = 0

    for collection in jobs:
        manifest = load_manifest(collection)
        records = [
            item
            for item in manifest.get("records", [])
            if item.get("status") == "done" and item.get("pdf_path") and Path(item["pdf_path"]).exists()
        ]
        records.sort(key=lambda item: item["index"])
        total_videos += collection["video_count"]
        total_done += len(records)
        total_duration += collection["duration_seconds"]

        pdf_paths = [Path(item["pdf_path"]) for item in records]
        merged_pdf = None
        collection_pages = 0
        if pdf_paths:
            merged_pdf = Path(collection["output_dir"]) / f"{safe_filename(collection['title'])}-合集-完整版.pdf"
            collection_pages = merge_pdfs(pdf_paths, merged_pdf)
            link_mode = ensure_hardlink(
                merged_pdf,
                COURSE_DIR / "合集完整版" / merged_pdf.name,
            )
            link_modes.add(link_mode)

        write_collection_status(collection, records, merged_pdf, collection_pages)

        visible_single_dir = COURSE_DIR / "单集PDF" / safe_filename(collection["title"])
        for record in records:
            pdf_path = Path(record["pdf_path"])
            pages = page_count(pdf_path)
            total_pages += pages
            total_segments += int(record["segments"])
            visible_pdf = visible_single_dir / pdf_path.name
            link_modes.add(ensure_hardlink(pdf_path, visible_pdf))
            all_rows.append(
                {
                    "collection_index": collection["index"],
                    "collection_title": collection["title"],
                    "video_index": record["index"],
                    "title": record["title"],
                    "duration_seconds": f"{record['duration_seconds']:.2f}",
                    "segments": record["segments"],
                    "page_count": pages,
                    "language_code": record.get("language_code") or "",
                    "language_probability": record.get("language_probability") or "",
                    "transcription_id": record.get("transcription_id") or "",
                    "input_path": record["input_path"],
                    "pdf_path": record["pdf_path"],
                    "visible_pdf_path": rel(visible_pdf),
                    "transcript_txt": record["transcript_txt"],
                    "segmented_markdown": record["segmented_markdown"],
                    "status": "done",
                }
            )
        index_rows.append(
            {
                "collection": collection,
                "records": records,
                "merged_pdf": merged_pdf,
                "collection_pages": collection_pages,
                "visible_merged_pdf": COURSE_DIR / "合集完整版" / merged_pdf.name if merged_pdf else None,
            }
        )

    csv_path = BASE / "conversion_status.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "collection_index",
        "collection_title",
        "video_index",
        "title",
        "duration_seconds",
        "segments",
        "page_count",
        "language_code",
        "language_probability",
        "transcription_id",
        "input_path",
        "pdf_path",
        "visible_pdf_path",
        "transcript_txt",
        "segmented_markdown",
        "status",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    generated_at = dt.datetime.now().isoformat(timespec="seconds")
    status_lines = [
        "# 自由的晶体 ElevenLabs 转写 PDF 状态",
        "",
        f"- 状态：{'全部完成' if total_done == total_videos else '未完成'}",
        f"- 合集数：{len(jobs)}",
        f"- 视频数：{total_videos}",
        f"- 已完成：{total_done}",
        f"- 总时长：{total_duration / 60:.1f} 分钟",
        f"- 单集 PDF 总页数：{total_pages}",
        f"- 分段总数：{total_segments}",
        "- 转写模型：ElevenLabs `scribe_v2`",
        f"- 权威目录：`{rel(BASE)}/`",
        f"- 可见入口：`{rel(COURSE_DIR / '索引.md')}`",
        f"- 旧版归档：`归档/自由的晶体旧版PDF-20260426/`",
        f"- 生成时间：{generated_at}",
        "",
        "## 目录",
        "",
        "- 每个合集目录：`collections/<序号-season_id-合集名>/`",
        "- 单集 PDF：`collections/<合集>/pdfs/*.pdf`",
        "- 合集 PDF：`collections/<合集>/*-合集-完整版.pdf`",
        "- 原始转写 JSON：`collections/<合集>/transcripts/*.json`",
        "- 纯文本转写：`collections/<合集>/transcripts/*.txt`",
        "- 分段 Markdown：`collections/<合集>/transcripts/*.segmented.md`",
        "- 机器状态表：`conversion_status.csv`",
        "",
        "## 合集明细",
        "",
        "| # | 合集 | 视频 | 时长 | 单集页数 | 合集 PDF |",
        "|---:|---|---:|---:|---:|---|",
    ]
    for row in index_rows:
        collection = row["collection"]
        merged = row["merged_pdf"]
        status_lines.append(
            f"| {collection['index']:02d} | {collection['title']} | {len(row['records'])}/{collection['video_count']} | "
            f"{collection['duration_seconds'] / 60:.1f} 分钟 | {row['collection_pages']} | "
            f"{'[打开 PDF](<' + rel(merged) + '>)' if merged else '未生成'} |"
        )
    (BASE / "STATUS.md").write_text("\n".join(status_lines) + "\n", encoding="utf-8")

    index_lines = [
        "# 自由的晶体课程 PDF 索引",
        "",
        "这里是 Obsidian 可见入口。新版 PDF 由 ElevenLabs `scribe_v2` 转写生成，实际权威产物保存在 `outputs/elevenlabs/free-crystal-video-pdf-20260426/`。",
        "",
        "## 总览",
        "",
        f"- 状态：{'全部完成' if total_done == total_videos else '未完成'}",
        f"- 合集数：{len(jobs)}",
        f"- 视频数：{total_done}/{total_videos}",
        f"- 总时长：{total_duration / 60:.1f} 分钟",
        f"- 单集 PDF 总页数：{total_pages}",
        f"- 分段总数：{total_segments}",
        "- 转写模型：ElevenLabs `scribe_v2`",
        f"- 状态清单：`{rel(BASE / 'STATUS.md')}`",
        f"- 旧版归档：`归档/自由的晶体旧版PDF-20260426/`",
        f"- 可见 PDF 链接方式：{', '.join(sorted(link_modes)) or '未生成'}",
        "",
        "## 合集完整版",
        "",
        "| # | 合集 | 视频 | 页数 | PDF |",
        "|---:|---|---:|---:|---|",
    ]
    for row in index_rows:
        collection = row["collection"]
        visible_merged = row["visible_merged_pdf"]
        index_lines.append(
            f"| {collection['index']:02d} | {collection['title']} | {len(row['records'])}/{collection['video_count']} | "
            f"{row['collection_pages']} | "
            f"{'[打开 PDF](<合集完整版/' + visible_merged.name + '>)' if visible_merged else '未生成'} |"
        )
    index_lines.extend(["", "## 单集 PDF", ""])
    for row in index_rows:
        collection = row["collection"]
        records = row["records"]
        index_lines.extend(
            [
                f"### {collection['index']:02d}. {collection['title']}",
                "",
                "| # | 视频 | 页数 | PDF |",
                "|---:|---|---:|---|",
            ]
        )
        for record in records:
            pdf_path = Path(record["pdf_path"])
            visible_rel = f"单集PDF/{safe_filename(collection['title'])}/{pdf_path.name}"
            index_lines.append(
                f"| {record['index']:02d} | {record['title']} | {page_count(pdf_path)} | [打开 PDF](<{visible_rel}>) |"
            )
        index_lines.append("")
    (COURSE_DIR / "索引.md").write_text("\n".join(index_lines).rstrip() + "\n", encoding="utf-8")

    print(f"collections={len(jobs)} videos={total_done}/{total_videos} pages={total_pages}")
    print(f"status={BASE / 'STATUS.md'}")
    print(f"index={COURSE_DIR / '索引.md'}")


if __name__ == "__main__":
    main()
