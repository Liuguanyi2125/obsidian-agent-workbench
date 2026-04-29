#!/usr/bin/env python3
"""
Batch transcribe course videos with ElevenLabs Scribe and build screenshot PDFs.

The script is intentionally resumable:
- existing audio files are reused
- existing ElevenLabs JSON responses are reused
- existing PDFs are reused unless --force-pdf is passed
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "outputs" / "elevenlabs" / "video-course-pdf-20260426"
DEFAULT_INPUTS_FILE = DEFAULT_OUTPUT_DIR / "input_videos.txt"
DEFAULT_FFMPEG = ROOT / "tools" / "ffmpeg"
DEFAULT_FFPROBE = ROOT / "tools" / "ffprobe"
STT_URL = "https://api.elevenlabs.io/v1/speech-to-text"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Transcribe videos with ElevenLabs and build PDFs.")
    parser.add_argument("--inputs-file", default=str(DEFAULT_INPUTS_FILE))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--ffmpeg", default=str(DEFAULT_FFMPEG))
    parser.add_argument("--ffprobe", default=str(DEFAULT_FFPROBE))
    parser.add_argument("--hwaccel", default="", help="Optional ffmpeg hwaccel value, e.g. videotoolbox on macOS.")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--model-id", default="scribe_v2")
    parser.add_argument("--language-code", default="zh")
    parser.add_argument("--sample-interval", type=float, default=10.0)
    parser.add_argument("--scene-threshold", type=float, default=0.09)
    parser.add_argument("--segment-mode", choices=["scene", "fixed"], default="scene")
    parser.add_argument("--min-segment", type=float, default=75.0)
    parser.add_argument("--max-segment", type=float, default=180.0)
    parser.add_argument("--only", default="", help="1-based job selection, e.g. 1,3-5")
    parser.add_argument("--force-audio", action="store_true")
    parser.add_argument("--force-transcribe", action="store_true")
    parser.add_argument("--force-pdf", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def read_api_key() -> str:
    if os.environ.get("ELEVENLABS_API_KEY"):
        return os.environ["ELEVENLABS_API_KEY"].strip()
    if os.environ.get("ELEVENLABS_API_KEY_FILE"):
        value = Path(os.environ["ELEVENLABS_API_KEY_FILE"]).read_text(encoding="utf-8").strip()
        if value:
            return value
    default_key_file = Path.home() / ".config" / "elevenlabs" / "api_key"
    if default_key_file.exists():
        value = default_key_file.read_text(encoding="utf-8").strip()
        if value:
            return value
    raise SystemExit("ELEVENLABS_API_KEY is not set and ~/.config/elevenlabs/api_key was not found.")


def read_inputs(path: Path) -> list[Path]:
    if not path.exists():
        raise SystemExit(f"Inputs file not found: {path}")
    videos = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        videos.append(Path(line).expanduser())
    if not videos:
        raise SystemExit(f"No video paths found in {path}")
    missing = [str(p) for p in videos if not p.exists()]
    if missing:
        raise SystemExit("Missing input videos:\n" + "\n".join(missing))
    return videos


def parse_only(selection: str, count: int) -> set[int]:
    if not selection.strip():
        return set(range(1, count + 1))
    selected: set[int] = set()
    for part in selection.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            left, right = part.split("-", 1)
            selected.update(range(int(left), int(right) + 1))
        else:
            selected.add(int(part))
    invalid = sorted(i for i in selected if i < 1 or i > count)
    if invalid:
        raise SystemExit(f"Invalid --only indexes: {invalid}")
    return selected


def safe_stem(index: int, video: Path) -> str:
    stem = video.stem
    stem = re.sub(r'[\\/:"*?<>|]+', "-", stem)
    stem = re.sub(r"\s+", " ", stem).strip()
    return f"{index:02d}-{stem}"


def run(cmd: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    if capture:
        return subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return subprocess.run(cmd, check=True, text=True)


def hwaccel_args(value: str) -> list[str]:
    return ["-hwaccel", value] if value else []


def probe_duration(ffprobe: Path, video: Path) -> float:
    proc = run(
        [
            str(ffprobe),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(video),
        ],
        capture=True,
    )
    data = json.loads(proc.stdout)
    duration = data.get("format", {}).get("duration")
    if not duration:
        raise RuntimeError(f"Could not determine duration for {video}")
    return float(duration)


def hms(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def extract_audio(ffmpeg: Path, video: Path, audio_path: Path, force: bool) -> None:
    if audio_path.exists() and audio_path.stat().st_size > 0 and not force:
        print(f"  audio: reuse {audio_path.name}", flush=True)
        return
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"  audio: extracting {audio_path.name}", flush=True)
    run(
        [
            str(ffmpeg),
            "-nostdin",
            "-y",
            "-i",
            str(video),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-codec:a",
            "libmp3lame",
            "-b:a",
            "64k",
            str(audio_path),
        ],
        capture=True,
    )


def curl_quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def transcribe_with_elevenlabs(
    audio_path: Path,
    json_path: Path,
    api_key: str,
    model_id: str,
    language_code: str,
    force: bool,
) -> dict[str, Any]:
    if json_path.exists() and json_path.stat().st_size > 0 and not force:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        if data.get("text") or data.get("words"):
            print(f"  stt: reuse {json_path.name}", flush=True)
            return data

    print(f"  stt: uploading {audio_path.name} to ElevenLabs {model_id}", flush=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    config_lines = [
        "silent",
        "show-error",
        "fail-with-body",
        f'url = "{STT_URL}"',
        'request = "POST"',
        f'header = "xi-api-key: {curl_quote(api_key)}"',
        f'form = "model_id={curl_quote(model_id)}"',
        f'form = "file=@{curl_quote(str(audio_path))};type=audio/mpeg"',
        f'form = "language_code={curl_quote(language_code)}"',
        'form = "timestamps_granularity=word"',
        'form = "tag_audio_events=false"',
    ]
    proc = subprocess.run(
        [
            "curl",
            "--config",
            "-",
            "--http1.1",
            "--connect-timeout",
            "30",
            "--retry",
            "5",
            "--retry-delay",
            "10",
            "--retry-all-errors",
        ],
        input="\n".join(config_lines) + "\n",
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    response_body = proc.stdout.strip()
    if proc.returncode != 0:
        error_path = json_path.with_suffix(".error.json")
        error_path.write_text(response_body or proc.stderr, encoding="utf-8")
        raise RuntimeError(f"ElevenLabs STT failed for {audio_path.name}; details saved to {error_path}")
    try:
        data = json.loads(response_body)
    except json.JSONDecodeError as exc:
        json_path.with_suffix(".raw.txt").write_text(response_body, encoding="utf-8")
        raise RuntimeError(f"ElevenLabs returned non-JSON response for {audio_path.name}") from exc
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def extract_sample_frames(ffmpeg: Path, video: Path, sample_dir: Path, interval: float, force: bool, hwaccel: str) -> list[Path]:
    if sample_dir.exists() and any(sample_dir.glob("sample_*.jpg")) and not force:
        return sorted(sample_dir.glob("sample_*.jpg"))
    sample_dir.mkdir(parents=True, exist_ok=True)
    for old in sample_dir.glob("sample_*.jpg"):
        old.unlink()
    fps_expr = f"fps=1/{interval},scale=160:-2"
    print("  scenes: extracting low-res samples", flush=True)
    run(
        [
            str(ffmpeg),
            "-nostdin",
            "-y",
            *hwaccel_args(hwaccel),
            "-i",
            str(video),
            "-vf",
            fps_expr,
            "-q:v",
            "8",
            str(sample_dir / "sample_%05d.jpg"),
        ],
        capture=True,
    )
    return sorted(sample_dir.glob("sample_*.jpg"))


def image_diff_ratio(left: Path, right: Path) -> float:
    from PIL import Image

    with Image.open(left) as img_left, Image.open(right) as img_right:
        a = img_left.convert("L").resize((80, 45))
        b = img_right.convert("L").resize((80, 45))
        left_pixels = a.tobytes()
        right_pixels = b.tobytes()
    total = sum(abs(x - y) for x, y in zip(left_pixels, right_pixels))
    return total / (255.0 * len(left_pixels))


def normalize_boundaries(boundaries: list[float], duration: float, min_segment: float, max_segment: float) -> list[float]:
    cleaned = [0.0]
    for ts in sorted(set(round(x, 3) for x in boundaries if 0 < x < duration)):
        if ts - cleaned[-1] >= min_segment:
            cleaned.append(ts)
    if duration - cleaned[-1] < min_segment and len(cleaned) > 1:
        cleaned.pop()
    cleaned.append(duration)

    expanded = [cleaned[0]]
    for end in cleaned[1:]:
        start = expanded[-1]
        while end - start > max_segment:
            start = min(start + max_segment, end)
            expanded.append(start)
        if expanded[-1] != end:
            expanded.append(end)
    return expanded


def detect_segments(
    ffmpeg: Path,
    video: Path,
    duration: float,
    job_dir: Path,
    mode: str,
    interval: float,
    threshold: float,
    min_segment: float,
    max_segment: float,
    hwaccel: str,
    force: bool,
) -> list[dict[str, float]]:
    segment_path = job_dir / "segments.json"
    segment_path.parent.mkdir(parents=True, exist_ok=True)
    if segment_path.exists() and not force:
        data = json.loads(segment_path.read_text(encoding="utf-8"))
        if data:
            print(f"  scenes: reuse {len(data)} segments", flush=True)
            return data

    if mode == "fixed":
        boundaries = normalize_boundaries([], duration, min_segment, max_segment)
        segments = [{"start": boundaries[i], "end": boundaries[i + 1]} for i in range(len(boundaries) - 1)]
        segment_path.write_text(json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  scenes: fixed {len(segments)} segments", flush=True)
        return segments

    frames = extract_sample_frames(ffmpeg, video, job_dir / "samples", interval, force, hwaccel)
    boundaries = [0.0]
    if frames:
        reference = frames[0]
        last_boundary = 0.0
        for idx, frame in enumerate(frames[1:], start=1):
            timestamp = idx * interval
            if timestamp >= duration:
                break
            if timestamp - last_boundary < min_segment:
                continue
            diff = image_diff_ratio(reference, frame)
            if diff >= threshold:
                boundaries.append(timestamp)
                reference = frame
                last_boundary = timestamp

    boundaries = normalize_boundaries(boundaries, duration, min_segment, max_segment)
    segments = [{"start": boundaries[i], "end": boundaries[i + 1]} for i in range(len(boundaries) - 1)]
    segment_path.write_text(json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  scenes: {len(segments)} segments", flush=True)
    return segments


def extract_pdf_frames(
    ffmpeg: Path,
    video: Path,
    segments: list[dict[str, float]],
    frames_dir: Path,
    force: bool,
    hwaccel: str,
) -> list[Path]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    frame_paths = []
    for index, segment in enumerate(segments, start=1):
        frame_path = frames_dir / f"segment_{index:03d}.jpg"
        frame_paths.append(frame_path)
        if frame_path.exists() and frame_path.stat().st_size > 0 and not force:
            continue
        start = segment["start"]
        end = segment["end"]
        timestamp = min(end - 1, start + max(3, (end - start) * 0.25))
        timestamp = max(0, timestamp)
        cmd = [
            str(ffmpeg),
            "-nostdin",
            "-y",
            *hwaccel_args(hwaccel),
            "-ss",
            f"{timestamp:.3f}",
            "-i",
            str(video),
            "-vframes",
            "1",
            "-vf",
            "scale=1280:-2",
            "-q:v",
            "2",
            str(frame_path),
        ]
        try:
            run(cmd, capture=True)
        except subprocess.CalledProcessError as exc:
            error_path = frame_path.with_suffix(".error.txt")
            error_path.write_text((exc.stderr or exc.stdout or str(exc))[-4000:], encoding="utf-8")
            print(f"  frame: warning failed for segment {index}, transcript kept", flush=True)
    return frame_paths


def tokens_with_timestamps(words: list[dict[str, Any]]) -> bool:
    return any("start" in item and "end" in item for item in words)


def transcript_for_segments(stt: dict[str, Any], segments: list[dict[str, float]]) -> list[str]:
    words = stt.get("words") or []
    if words and tokens_with_timestamps(words):
        texts = []
        for segment in segments:
            start = segment["start"]
            end = segment["end"]
            pieces = []
            for item in words:
                item_start = item.get("start")
                item_end = item.get("end")
                if item_start is None or item_end is None:
                    continue
                if item_end >= start and item_start < end:
                    pieces.append(item.get("text", ""))
            texts.append("".join(pieces).strip() or "[No speech detected]")
        return texts

    full_text = (stt.get("text") or "").strip()
    if not full_text:
        return ["[No speech detected]" for _ in segments]
    total = sum(segment["end"] - segment["start"] for segment in segments)
    texts = []
    cursor = 0
    for i, segment in enumerate(segments):
        if i == len(segments) - 1:
            part = full_text[cursor:]
        else:
            ratio = (segment["end"] - segment["start"]) / total if total else 1 / len(segments)
            next_cursor = cursor + max(1, int(len(full_text) * ratio))
            part = full_text[cursor:next_cursor]
            cursor = next_cursor
        texts.append(part.strip() or "[No speech detected]")
    return texts


def write_text_outputs(stt: dict[str, Any], segments: list[dict[str, float]], segment_texts: list[str], txt_path: Path, md_path: Path) -> None:
    txt_path.write_text((stt.get("text") or "").strip() + "\n", encoding="utf-8")
    lines = ["# Segmented Transcript", ""]
    for index, (segment, text) in enumerate(zip(segments, segment_texts), start=1):
        lines.append(f"## {index:03d} {hms(segment['start'])} - {hms(segment['end'])}")
        lines.append("")
        lines.append(text)
        lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")


def register_pdf_font() -> str:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont

    font_name = "STSong-Light"
    pdfmetrics.registerFont(UnicodeCIDFont(font_name))
    return font_name


def paragraph_text(value: str) -> str:
    escaped = html.escape(value or "")
    return escaped.replace("\n", "<br/>")


def build_pdf(
    video: Path,
    pdf_path: Path,
    title: str,
    duration: float,
    stt: dict[str, Any],
    segments: list[dict[str, float]],
    frame_paths: list[Path],
    segment_texts: list[str],
) -> None:
    from PIL import Image as PILImage
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    font_name = register_pdf_font()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CourseTitle",
        parent=styles["Title"],
        fontName=font_name,
        fontSize=18,
        leading=24,
        spaceAfter=12,
        wordWrap="CJK",
    )
    meta_style = ParagraphStyle(
        "Meta",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#555555"),
        wordWrap="CJK",
    )
    label_style = ParagraphStyle(
        "SegmentLabel",
        parent=styles["Heading2"],
        fontName=font_name,
        fontSize=12,
        leading=16,
        spaceBefore=4,
        spaceAfter=8,
        wordWrap="CJK",
    )
    body_style = ParagraphStyle(
        "Transcript",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=10,
        leading=16,
        textColor=colors.HexColor("#222222"),
        wordWrap="CJK",
    )

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=1.35 * cm,
        rightMargin=1.35 * cm,
        topMargin=1.25 * cm,
        bottomMargin=1.25 * cm,
        title=title,
        author="Codex + ElevenLabs",
    )
    page_w, page_h = A4
    usable_w = page_w - 2.7 * cm
    story = [
        Paragraph(paragraph_text(title), title_style),
        Paragraph(
            paragraph_text(
                f"Source: {video}\n"
                f"Duration: {hms(duration)} | Segments: {len(segments)} | "
                f"STT: ElevenLabs {stt.get('model_id', 'scribe_v2')} | "
                f"Language: {stt.get('language_code', '?')} ({stt.get('language_probability', '?')})"
            ),
            meta_style,
        ),
        Spacer(1, 0.35 * cm),
    ]

    metadata_rows = [
        ["Transcription ID", str(stt.get("transcription_id", ""))],
        ["Audio duration", str(stt.get("audio_duration_secs", ""))],
        ["Generated", dt.datetime.now().isoformat(timespec="seconds")],
    ]
    table = Table(metadata_rows, colWidths=[3.6 * cm, usable_w - 3.6 * cm])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#555555")),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#dddddd")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f3f3")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(table)
    story.append(PageBreak())

    for index, (segment, frame_path, text) in enumerate(zip(segments, frame_paths, segment_texts), start=1):
        story.append(Paragraph(f"{index:03d}  {hms(segment['start'])} - {hms(segment['end'])}", label_style))
        if frame_path.exists():
            with PILImage.open(frame_path) as img:
                img_w, img_h = img.size
            disp_w = usable_w
            disp_h = img_h * (disp_w / img_w)
            max_h = page_h * 0.46
            if disp_h > max_h:
                disp_h = max_h
                disp_w = img_w * (disp_h / img_h)
            story.append(Image(str(frame_path), width=disp_w, height=disp_h))
            story.append(Spacer(1, 0.25 * cm))
        story.append(Paragraph(paragraph_text(text), body_style))
        if index < len(segments):
            story.append(PageBreak())

    doc.build(story)


def update_manifest(manifest_path: Path, record: dict[str, Any]) -> None:
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        manifest = {"generated_at": None, "records": []}
    records = [item for item in manifest.get("records", []) if item.get("index") != record.get("index")]
    records.append(record)
    records.sort(key=lambda item: item.get("index", 0))
    manifest["generated_at"] = dt.datetime.now().isoformat(timespec="seconds")
    manifest["records"] = records
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def process_job(index: int, video: Path, args: argparse.Namespace, api_key: str, manifest_path: Path) -> None:
    output_dir = Path(args.output_dir)
    stem = safe_stem(index, video)
    job_dir = output_dir / "work" / stem
    audio_path = output_dir / "audio" / f"{stem}.mp3"
    transcript_json = output_dir / "transcripts" / f"{stem}.json"
    transcript_txt = output_dir / "transcripts" / f"{stem}.txt"
    segmented_md = output_dir / "transcripts" / f"{stem}.segmented.md"
    pdf_path = output_dir / "pdfs" / f"{stem}.pdf"
    frames_dir = output_dir / "frames" / stem

    print(f"\n[{index:02d}] {video.name}", flush=True)
    duration = probe_duration(Path(args.ffprobe), video)
    print(f"  duration: {hms(duration)}", flush=True)
    if args.dry_run:
        return

    extract_audio(Path(args.ffmpeg), video, audio_path, args.force_audio)
    stt = transcribe_with_elevenlabs(
        audio_path,
        transcript_json,
        api_key,
        args.model_id,
        args.language_code,
        args.force_transcribe,
    )
    segments = detect_segments(
        Path(args.ffmpeg),
        video,
        duration,
        job_dir,
        args.segment_mode,
        args.sample_interval,
        args.scene_threshold,
        args.min_segment,
        args.max_segment,
        args.hwaccel,
        args.force_pdf,
    )
    segment_texts = transcript_for_segments(stt, segments)
    write_text_outputs(stt, segments, segment_texts, transcript_txt, segmented_md)
    frame_paths = extract_pdf_frames(Path(args.ffmpeg), video, segments, frames_dir, args.force_pdf, args.hwaccel)
    if pdf_path.exists() and pdf_path.stat().st_size > 0 and not args.force_pdf:
        print(f"  pdf: reuse {pdf_path.name}", flush=True)
    else:
        print(f"  pdf: building {pdf_path.name}", flush=True)
        build_pdf(video, pdf_path, video.stem, duration, stt, segments, frame_paths, segment_texts)

    record = {
        "index": index,
        "title": video.stem,
        "input_path": str(video),
        "duration_seconds": duration,
        "audio_path": str(audio_path),
        "transcript_json": str(transcript_json),
        "transcript_txt": str(transcript_txt),
        "segmented_markdown": str(segmented_md),
        "pdf_path": str(pdf_path),
        "segments": len(segments),
        "language_code": stt.get("language_code"),
        "language_probability": stt.get("language_probability"),
        "transcription_id": stt.get("transcription_id"),
        "audio_duration_secs": stt.get("audio_duration_secs"),
        "status": "done",
    }
    update_manifest(manifest_path, record)
    print(f"  done: {pdf_path}", flush=True)


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    videos = read_inputs(Path(args.inputs_file))
    selected = parse_only(args.only, len(videos))
    manifest_path = output_dir / "manifest.json"

    if not Path(args.ffmpeg).exists():
        raise SystemExit(f"ffmpeg not found: {args.ffmpeg}")
    if not Path(args.ffprobe).exists():
        raise SystemExit(f"ffprobe not found: {args.ffprobe}")

    api_key = "" if args.dry_run else read_api_key()
    print(f"Output: {output_dir}", flush=True)
    print(f"Jobs: {len(selected)} selected of {len(videos)}", flush=True)

    for index, video in enumerate(videos, start=1):
        if index not in selected:
            continue
        try:
            process_job(index, video, args, api_key, manifest_path)
        except Exception as exc:
            record = {
                "index": index,
                "title": video.stem,
                "input_path": str(video),
                "status": "failed",
                "error": str(exc),
            }
            update_manifest(manifest_path, record)
            print(f"  failed: {exc}", file=sys.stderr, flush=True)
            raise


if __name__ == "__main__":
    main()
