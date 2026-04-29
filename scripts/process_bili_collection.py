#!/usr/bin/env python3
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from bili_collection_utils import (
    DEFAULT_MID,
    UA,
    best_audio_stream,
    best_video_stream,
    build_collection_payload,
    collection_dir_name,
    fetch_anon_playurl,
    fetch_view,
    find_season_meta,
    get_json,
    safe_filename,
    signed_query,
    video_basename,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = PROJECT_ROOT / "tools"
VENV_PYTHON = PROJECT_ROOT / ".venv-video-to-pdf" / "bin" / "python"
CONVERT_SCRIPT = PROJECT_ROOT / "skills" / "video-to-pdf" / "scripts" / "convert.py"
FFMPEG = os.path.expanduser("~/Library/Application Support/bilibili/ffmpeg/ffmpeg")


def maybe_reexec_in_venv() -> None:
    if os.environ.get("BILI_COLLECTION_VENV_REEXEC") == "1":
        return
    if not VENV_PYTHON.exists():
        return
    current_bin_dir = Path(sys.executable).parent
    target_bin_dir = VENV_PYTHON.parent
    if current_bin_dir == target_bin_dir:
        return
    env = os.environ.copy()
    env["BILI_COLLECTION_VENV_REEXEC"] = "1"
    os.execve(
        str(VENV_PYTHON),
        [str(VENV_PYTHON), str(Path(__file__).resolve())] + sys.argv[1:],
        env,
    )


def ensure_paths(root: Path) -> Dict[str, Path]:
    paths = {
        "root": root,
        "meta": root / "collection.json",
        "videos": root / "videos",
        "raw": root / "raw",
        "raw_safari": root / "raw_safari",
        "pdfs": root / "pdfs",
        "logs": root / "logs",
        "safari_playurl": root / "safari_playurl",
        "downloaded": root / "downloaded_videos.txt",
        "csv": root / "conversion_status.csv",
        "status": root / "STATUS.md",
    }
    for key, path in paths.items():
        if key in {"meta", "downloaded", "csv", "status"}:
            continue
        path.mkdir(parents=True, exist_ok=True)
    return paths


def download_url(url: str, path: Path, referer: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    if tmp.exists():
        tmp.unlink()
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Referer": referer,
            "Origin": "https://www.bilibili.com",
            "Accept": "*/*",
        },
    )
    last_error: Optional[Exception] = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=180) as response, open(tmp, "wb") as handle:
                total = int(response.headers.get("Content-Length") or 0)
                done = 0
                last_mark = 0
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    done += len(chunk)
                    if total and done - last_mark >= max(total // 5, 8 * 1024 * 1024):
                        print(f"      {done / 1024 / 1024:.1f}/{total / 1024 / 1024:.1f} MiB")
                        last_mark = done
            tmp.replace(path)
            return
        except Exception as exc:  # pragma: no cover - network retry path
            last_error = exc
            if tmp.exists():
                tmp.unlink()
            if attempt == 2:
                raise
            time.sleep(1.0 + attempt)
    if last_error is not None:
        raise last_error


def run_ffmpeg(inputs: List[str], output: Path) -> None:
    tmp = output.with_name(output.stem + ".tmp" + output.suffix)
    if tmp.exists():
        tmp.unlink()
    command = [FFMPEG, "-y"]
    for item in inputs:
        command.extend(["-i", item])
    command.extend(["-c", "copy", str(tmp)])
    subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    tmp.replace(output)


def probe_duration(video_path: Path) -> Optional[float]:
    if not video_path.exists():
        return None
    ffprobe = TOOLS_DIR / "ffprobe"
    command = [
        str(ffprobe),
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(video_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        return None
    try:
        payload = json.loads(result.stdout or "{}")
        duration = (payload.get("format") or {}).get("duration")
        return float(duration) if duration is not None else None
    except Exception:
        return None


def is_complete(expected_duration: Optional[int], actual_duration: Optional[float]) -> bool:
    if expected_duration is None or actual_duration is None:
        return False
    tolerance = max(3.0, float(expected_duration) * 0.005)
    return actual_duration + tolerance >= float(expected_duration)


def safari_xhr(url: str, page_url: str) -> str:
    subprocess.run(
        ["open", "-a", "Safari", page_url],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2)
    js = """
(function() {
  var xhr = new XMLHttpRequest();
  xhr.open('GET', %s, false);
  xhr.withCredentials = true;
  xhr.setRequestHeader('Accept', 'application/json, text/plain, */*');
  xhr.send(null);
  return String(xhr.status) + '\\n' + xhr.responseText;
})()
""" % json.dumps(url)
    applescript = f"""
set jsCode to {json.dumps(js)}
tell application "Safari"
    set targetTab to missing value
    repeat with w in windows
        repeat with t in tabs of w
            try
                if (URL of t) contains "bilibili.com" then
                    set targetTab to t
                    set current tab of w to t
                    exit repeat
                end if
            end try
        end repeat
        if targetTab is not missing value then exit repeat
    end repeat
    if targetTab is missing value then error "Safari 没有 bilibili.com 标签页"
    return do JavaScript jsCode in targetTab
end tell
"""
    return subprocess.check_output(["osascript", "-e", applescript], text=True, timeout=120)


def fetch_safari_playurl(item: Dict[str, Any], play_dir: Path) -> Path:
    bvid = item["bvid"]
    view = fetch_view(bvid)
    params = {
        "avid": view["aid"],
        "bvid": bvid,
        "cid": view["cid"],
        "qn": 80,
        "fnval": 4048,
        "fnver": 0,
        "fourk": 1,
        "gaia_source": "view-card",
        "from_client": "BROWSER",
        "is_main_page": "false",
        "need_fragment": "false",
        "isGaiaAvoided": "true",
        "client_attr": 0,
        "version_name": "4.9.73",
        "app_id": 100,
        "web_location": 1315873,
    }
    url = "https://api.bilibili.com/x/player/wbi/playurl?" + signed_query(params)
    raw = safari_xhr(url, f"https://www.bilibili.com/video/{bvid}/")
    status_line, _, body = raw.partition("\n")

    play_dir.mkdir(parents=True, exist_ok=True)
    raw_path = play_dir / f"{bvid}.raw.txt"
    json_path = play_dir / f"{bvid}.json"
    raw_path.write_text(raw, encoding="utf-8")
    try:
        payload = json.loads(body)
    except Exception:
        payload = {"http_status": status_line.strip(), "raw_prefix": body[:500]}
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return json_path


def merge_streams_from_playurl(
    bvid: str,
    title: str,
    output: Path,
    raw_base: Path,
    playurl_data: Dict[str, Any],
) -> None:
    dash = playurl_data.get("dash") or {}
    if dash.get("video") and dash.get("audio"):
        video_stream = best_video_stream(dash["video"])
        audio_stream = best_audio_stream(dash["audio"])
        print(
            f"    video: {video_stream.get('id')} "
            f"{video_stream.get('width')}x{video_stream.get('height')} "
            f"{video_stream.get('codecs')}"
        )
        print(
            f"    audio: {audio_stream.get('id')} "
            f"{audio_stream.get('codecs')}"
        )
        video_path = raw_base.with_suffix(".video.m4s")
        audio_path = raw_base.with_suffix(".audio.m4s")
        download_url(video_stream.get("baseUrl") or video_stream.get("base_url"), video_path, f"https://www.bilibili.com/video/{bvid}/")
        download_url(audio_stream.get("baseUrl") or audio_stream.get("base_url"), audio_path, f"https://www.bilibili.com/video/{bvid}/")
        run_ffmpeg([str(video_path), str(audio_path)], output)
        return

    durl = playurl_data.get("durl") or []
    if durl:
        segment = max(durl, key=lambda item: item.get("size") or 0)
        print(f"    combined durl: {(segment.get('size') or 0) / 1024 / 1024:.1f} MiB")
        combined_path = raw_base.with_suffix(".combined.mp4")
        download_url(segment["url"], combined_path, f"https://www.bilibili.com/video/{bvid}/")
        run_ffmpeg([str(combined_path)], output)
        return

    raise RuntimeError(f"No downloadable audio/video found for {bvid} {title}")


def download_videos(collection: Dict[str, Any], paths: Dict[str, Path], skip_download: bool) -> List[str]:
    available_outputs: List[str] = []
    warnings: List[str] = []
    for item in collection["videos"]:
        basename = video_basename(item["index"], item["bvid"], item["title"])
        output = paths["videos"] / f"{basename}.mp4"
        available_outputs.append(str(output.resolve()))
        expected_duration = item.get("duration")
        actual_duration = probe_duration(output)

        if output.exists() and is_complete(expected_duration, actual_duration):
            print(f"[{item['index']:02d}] exists and complete: {output.name}")
            continue
        if skip_download:
            print(f"[{item['index']:02d}] skip anonymous download: {output.name}")
            continue

        print(f"[{item['index']:02d}] {item['bvid']} {item['title']}")
        try:
            view = fetch_view(item["bvid"])
            playurl_data = fetch_anon_playurl(item["bvid"], view["cid"])
            raw_base = paths["raw"] / f"{item['index']:02d}-{item['bvid']}"
            merge_streams_from_playurl(item["bvid"], item["title"], output, raw_base, playurl_data)
            print(f"    saved: {output}")
        except Exception as exc:
            message = f"{item['bvid']} {item['title']}: anonymous download failed ({exc})"
            warnings.append(message)
            print(f"    warning: {message}")

    paths["downloaded"].write_text("\n".join(available_outputs) + "\n", encoding="utf-8")
    return warnings


def repair_incomplete_with_safari(
    collection: Dict[str, Any],
    paths: Dict[str, Path],
    skip_safari: bool,
) -> List[str]:
    incomplete_items: List[Dict[str, Any]] = []
    for item in collection["videos"]:
        basename = video_basename(item["index"], item["bvid"], item["title"])
        output = paths["videos"] / f"{basename}.mp4"
        actual_duration = probe_duration(output)
        if not is_complete(item.get("duration"), actual_duration):
            incomplete_items.append(item)

    if not incomplete_items:
        print("No incomplete videos detected after anonymous download.")
        return []
    if skip_safari:
        print(f"Skipping Safari fallback for {len(incomplete_items)} incomplete videos.")
        return []

    print(f"Safari fallback for {len(incomplete_items)} incomplete videos...")
    failures: List[str] = []
    for item in incomplete_items:
        basename = video_basename(item["index"], item["bvid"], item["title"])
        output = paths["videos"] / f"{basename}.mp4"
        print(f"[{item['index']:02d}] Safari refresh {item['bvid']} {item['title']}")
        try:
            play_json = fetch_safari_playurl(item, paths["safari_playurl"])
            payload = json.loads(play_json.read_text(encoding="utf-8"))
            playurl_data = payload.get("data") or {}
            raw_base = paths["raw_safari"] / f"{item['index']:02d}-{item['bvid']}"
            merge_streams_from_playurl(item["bvid"], item["title"], output, raw_base, playurl_data)
            print(f"    repaired: {output}")
        except Exception as exc:
            message = f"{item['bvid']} {item['title']}: Safari fallback failed ({exc})"
            failures.append(message)
            print(f"    warning: {message}")
    return failures


def convert_videos_to_pdfs(
    collection: Dict[str, Any],
    paths: Dict[str, Path],
    *,
    model: str,
    threshold: float,
    min_duration: int,
    lang: str,
    skip_convert: bool,
) -> List[str]:
    if skip_convert:
        print("Skipping PDF conversion.")
        return []

    env = os.environ.copy()
    env["PATH"] = str(TOOLS_DIR) + os.pathsep + env.get("PATH", "")
    warnings: List[str] = []

    for item in collection["videos"]:
        basename = video_basename(item["index"], item["bvid"], item["title"])
        video_path = paths["videos"] / f"{basename}.mp4"
        pdf_path = paths["pdfs"] / f"{basename}.pdf"
        log_path = paths["logs"] / f"{basename}.log"

        if not video_path.exists():
            print(f"[{item['index']:02d}] missing video, skip convert: {video_path.name}")
            continue
        if pdf_path.exists() and pdf_path.stat().st_size > 0 and pdf_path.stat().st_mtime >= video_path.stat().st_mtime:
            print(f"[{item['index']:02d}] PDF up to date: {pdf_path.name}")
            continue

        print(f"[{item['index']:02d}] converting: {video_path.name}")
        command = [
            str(VENV_PYTHON if VENV_PYTHON.exists() else Path(sys.executable)),
            str(CONVERT_SCRIPT),
            "--input",
            str(video_path),
            "--output",
            str(pdf_path),
            "--model",
            model,
            "--threshold",
            str(threshold),
            "--min-duration",
            str(min_duration),
        ]
        if lang:
            command.extend(["--lang", lang])

        with open(log_path, "w", encoding="utf-8") as log_file:
            try:
                subprocess.run(command, check=True, stdout=log_file, stderr=subprocess.STDOUT, env=env)
                print(f"[{item['index']:02d}] PDF saved: {pdf_path.name}")
            except Exception as exc:
                message = f"{item['bvid']} {item['title']}: PDF conversion failed ({exc})"
                warnings.append(message)
                print(f"    warning: {message}")
    return warnings


def build_status_rows(collection: Dict[str, Any], paths: Dict[str, Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    from pypdf import PdfReader

    for item in collection["videos"]:
        basename = video_basename(item["index"], item["bvid"], item["title"])
        video_path = paths["videos"] / f"{basename}.mp4"
        pdf_path = paths["pdfs"] / f"{basename}.pdf"
        expected_duration = item.get("duration")
        actual_duration = probe_duration(video_path)
        page_count = 0
        if pdf_path.exists():
            try:
                page_count = len(PdfReader(str(pdf_path)).pages)
            except Exception:
                page_count = 0

        if not video_path.exists() or actual_duration is None:
            status = "缺视频"
        elif not is_complete(expected_duration, actual_duration):
            status = "不完整"
        elif not pdf_path.exists():
            status = "待转PDF"
        else:
            status = "完整"

        rows.append(
            {
                "index": item["index"],
                "bvid": item["bvid"],
                "title": item["title"],
                "expected_duration_seconds": expected_duration,
                "downloaded_duration_seconds": round(actual_duration, 3) if actual_duration is not None else "",
                "status": status,
                "page_count": page_count,
                "video_path": str(video_path.resolve()),
                "pdf_path": str(pdf_path.resolve()),
            }
        )
    return rows


def write_csv(rows: List[Dict[str, Any]], csv_path: Path) -> None:
    fieldnames = [
        "index",
        "bvid",
        "title",
        "expected_duration_seconds",
        "downloaded_duration_seconds",
        "status",
        "page_count",
        "video_path",
        "pdf_path",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def merge_collection_pdfs(
    rows: List[Dict[str, Any]],
    root: Path,
    collection_title: str,
) -> Dict[str, Optional[Path]]:
    from pypdf import PdfReader, PdfWriter

    current_pdf = root / f"{safe_filename(collection_title)}-合集-当前可访问版.pdf"
    full_pdf = root / f"{safe_filename(collection_title)}-合集-完整版.pdf"
    pdf_paths = [Path(row["pdf_path"]) for row in rows if Path(row["pdf_path"]).exists()]

    if not pdf_paths:
        if current_pdf.exists():
            current_pdf.unlink()
        if full_pdf.exists():
            full_pdf.unlink()
        return {"current": None, "full": None}

    writer = PdfWriter()
    for pdf_path in pdf_paths:
        reader = PdfReader(str(pdf_path))
        for page in reader.pages:
            writer.add_page(page)
    with open(current_pdf, "wb") as handle:
        writer.write(handle)

    if all(row["status"] == "完整" for row in rows):
        shutil.copyfile(current_pdf, full_pdf)
    elif full_pdf.exists():
        full_pdf.unlink()
    return {
        "current": current_pdf,
        "full": full_pdf if full_pdf.exists() else None,
    }


def write_status_markdown(
    collection: Dict[str, Any],
    rows: List[Dict[str, Any]],
    paths: Dict[str, Path],
    merged: Dict[str, Optional[Path]],
    warnings: List[str],
) -> None:
    complete_count = sum(1 for row in rows if row["status"] == "完整")
    total_count = len(rows)
    lines = [
        f"# {collection['collection']['title']} 转换状态",
        "",
        f"- 单集 PDF 目录：`{paths['pdfs'].resolve()}`",
    ]
    if merged["current"] is not None:
        lines.append(f"- 当前可访问版合并 PDF：`{merged['current'].resolve()}`")
    else:
        lines.append("- 当前可访问版合并 PDF：`尚未生成`")
    if merged["full"] is not None:
        lines.append(f"- 完整版合并 PDF：`{merged['full'].resolve()}`")
    else:
        lines.append("- 完整版合并 PDF：`尚未生成（仍有视频不完整或未转成 PDF）`")
    lines.extend(
        [
            f"- 明细 CSV：`{paths['csv'].resolve()}`",
            f"- 完成情况：`{complete_count}/{total_count}`",
        ]
    )
    if warnings:
        lines.append("- 运行告警：")
        for warning in warnings:
            lines.append(f"  - `{warning}`")
    lines.extend(
        [
            "",
            "| # | 状态 | 下载/总时长 | 页数 | 标题 |",
            "|---:|---|---:|---:|---|",
        ]
    )
    for row in rows:
        downloaded = row["downloaded_duration_seconds"]
        expected = row["expected_duration_seconds"]
        if downloaded == "":
            duration_text = f"0/{expected or 0}s"
        else:
            duration_text = f"{int(round(float(downloaded)))}/{expected or 0}s"
        lines.append(
            f"| {int(row['index']):02d} | {row['status']} | "
            f"{duration_text} | {row['page_count']} | {row['title']} |"
        )
    paths["status"].write_text("\n".join(lines) + "\n", encoding="utf-8")


def process_collection(args: argparse.Namespace) -> Path:
    season_meta = find_season_meta(args.mid, args.season_id)
    root = Path(args.output_root) if args.output_root else Path(args.output_base) / collection_dir_name(season_meta)
    paths = ensure_paths(root)

    collection = build_collection_payload(args.mid, season_meta)
    paths["meta"].write_text(json.dumps(collection, ensure_ascii=False, indent=2), encoding="utf-8")

    warnings: List[str] = []
    warnings.extend(download_videos(collection, paths, skip_download=args.skip_download))
    warnings.extend(repair_incomplete_with_safari(collection, paths, skip_safari=args.skip_safari))
    warnings.extend(
        convert_videos_to_pdfs(
            collection,
            paths,
            model=args.model,
            threshold=args.threshold,
            min_duration=args.min_duration,
            lang=args.lang,
            skip_convert=args.skip_convert,
        )
    )

    if args.skip_report:
        print("Skipping report generation.")
        return root

    rows = build_status_rows(collection, paths)
    write_csv(rows, paths["csv"])
    merged = merge_collection_pdfs(rows, root, collection["collection"]["title"])
    write_status_markdown(collection, rows, paths, merged, warnings)
    return root


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download one Bilibili collection and build video/PDF outputs.")
    parser.add_argument("--mid", type=int, default=DEFAULT_MID)
    parser.add_argument("--season-id", type=int, required=True)
    parser.add_argument("--output-base", default=str(PROJECT_ROOT / "outputs" / "bili_collections"))
    parser.add_argument("--output-root", help="Override the per-collection output directory.")
    parser.add_argument("--skip-download", action="store_true", help="Skip anonymous download attempts.")
    parser.add_argument("--skip-safari", action="store_true", help="Skip Safari login-state fallback for incomplete videos.")
    parser.add_argument("--skip-convert", action="store_true", help="Skip video-to-PDF conversion.")
    parser.add_argument("--skip-report", action="store_true", help="Skip CSV/STATUS/merged-PDF generation.")
    parser.add_argument("--model", default="small")
    parser.add_argument("--threshold", type=float, default=0.85)
    parser.add_argument("--min-duration", type=int, default=10)
    parser.add_argument("--lang", default="zh")
    return parser.parse_args()


def main() -> None:
    maybe_reexec_in_venv()
    args = parse_args()
    root = process_collection(args)
    print(f"Finished collection {args.season_id}: {root.resolve()}")


if __name__ == "__main__":
    main()
