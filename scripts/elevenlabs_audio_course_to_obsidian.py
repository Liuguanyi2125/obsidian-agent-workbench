#!/usr/bin/env python3
"""
Transcribe long course recordings with ElevenLabs Scribe and prepare Obsidian-friendly outputs.

The script is intentionally resumable:
- existing audio chunks are reused
- existing ElevenLabs JSON responses are reused
- combined transcript files are regenerated from successful chunks
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "outputs" / "elevenlabs" / "transcripts" / "dbs-offline-course-20260424-20260426"
DEFAULT_FFMPEG = ROOT / "tools" / "ffmpeg"
DEFAULT_FFPROBE = ROOT / "tools" / "ffprobe"
STT_URL = "https://api.elevenlabs.io/v1/speech-to-text"

DEFAULT_INPUTS = [
    (
        "01-第一天",
        Path("/Users/fangyuan/Desktop/dbs终极录音整理/dbs第一天完整录音.mp3"),
    ),
    (
        "02-第二天",
        Path("/Users/fangyuan/Desktop/dbs终极录音整理/dbs第二天完整录音.mp3"),
    ),
    (
        "03-第三天",
        Path("/Users/fangyuan/Desktop/dbs终极录音整理/dbs第三天完整录音.mp3"),
    ),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Transcribe long audio recordings with ElevenLabs.")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--course-name", default="dbs线下课4.24-4.26")
    parser.add_argument(
        "--input",
        action="append",
        default=[],
        help="Optional input in label=/absolute/path.mp3 form. Repeatable. Defaults to the three DBS recordings.",
    )
    parser.add_argument("--ffmpeg", default=str(DEFAULT_FFMPEG))
    parser.add_argument("--ffprobe", default=str(DEFAULT_FFPROBE))
    parser.add_argument("--model-id", default="scribe_v2")
    parser.add_argument("--language-code", default="zh")
    parser.add_argument("--chunk-seconds", type=int, default=900)
    parser.add_argument("--bitrate", default="64k")
    parser.add_argument("--only-day", default="", help="1-based day selection, e.g. 1,3 or 1-2.")
    parser.add_argument("--max-chunks-per-day", type=int, default=0, help="Optional test limit.")
    parser.add_argument("--force-transcribe", action="store_true")
    parser.add_argument("--stt-attempts", type=int, default=4)
    parser.add_argument("--stt-retry-delay", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-diarize", action="store_true")
    parser.add_argument("--num-speakers", type=int, default=0)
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


def parse_inputs(values: list[str]) -> list[tuple[str, Path]]:
    if not values:
        return DEFAULT_INPUTS
    result = []
    for raw in values:
        if "=" not in raw:
            raise SystemExit(f"--input must be label=/path form: {raw}")
        label, path = raw.split("=", 1)
        label = label.strip()
        audio = Path(path).expanduser()
        if not label:
            raise SystemExit(f"--input label is empty: {raw}")
        result.append((label, audio))
    return result


def parse_selection(selection: str, count: int) -> set[int]:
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
        raise SystemExit(f"Invalid --only-day indexes: {invalid}")
    return selected


def safe_slug(value: str) -> str:
    slug = re.sub(r'[\\/:"*?<>|]+', "-", value)
    slug = re.sub(r"\s+", " ", slug).strip()
    return slug


def run(cmd: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    if capture:
        return subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return subprocess.run(cmd, check=True, text=True)


def probe_duration(ffprobe: Path, audio: Path) -> float:
    proc = run(
        [
            str(ffprobe),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(audio),
        ],
        capture=True,
    )
    data = json.loads(proc.stdout)
    duration = data.get("format", {}).get("duration")
    if not duration:
        raise RuntimeError(f"Could not determine duration for {audio}")
    return float(duration)


def hms(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def expected_chunk_count(duration: float, chunk_seconds: int) -> int:
    return max(1, math.ceil(duration / chunk_seconds))


def ensure_chunks(
    ffmpeg: Path,
    audio: Path,
    chunks_dir: Path,
    duration: float,
    chunk_seconds: int,
    bitrate: str,
    dry_run: bool,
) -> list[Path]:
    chunks_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted(chunks_dir.glob("chunk-*.mp3"))
    expected = expected_chunk_count(duration, chunk_seconds)
    if len(existing) >= expected and all(path.stat().st_size > 0 for path in existing[:expected]):
        print(f"  chunks: reuse {len(existing)} files", flush=True)
        return existing
    if dry_run:
        print(f"  chunks: would create ~{expected} chunks", flush=True)
        return []

    print(f"  chunks: creating ~{expected} chunks", flush=True)
    output_pattern = chunks_dir / "chunk-%03d.mp3"
    run(
        [
            str(ffmpeg),
            "-nostdin",
            "-y",
            "-i",
            str(audio),
            "-vn",
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-codec:a",
            "libmp3lame",
            "-b:a",
            bitrate,
            "-f",
            "segment",
            "-segment_time",
            str(chunk_seconds),
            "-reset_timestamps",
            "1",
            str(output_pattern),
        ],
        capture=True,
    )
    chunks = sorted(chunks_dir.glob("chunk-*.mp3"))
    if not chunks:
        raise RuntimeError(f"No chunks produced for {audio}")
    return chunks


def curl_quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def transcribe_chunk(
    chunk_path: Path,
    json_path: Path,
    api_key: str,
    model_id: str,
    language_code: str,
    diarize: bool,
    num_speakers: int,
    force: bool,
) -> tuple[dict[str, Any], float]:
    if json_path.exists() and json_path.stat().st_size > 0 and not force:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        if data.get("text") or data.get("words") or data.get("transcription_id"):
            print(f"    stt: reuse {json_path.name}", flush=True)
            return data, 0.0

    print(f"    stt: upload {chunk_path.name}", flush=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    config_lines = [
        "silent",
        "show-error",
        "fail-with-body",
        f'url = "{STT_URL}"',
        'request = "POST"',
        f'header = "xi-api-key: {curl_quote(api_key)}"',
        f'form = "model_id={curl_quote(model_id)}"',
        f'form = "file=@{curl_quote(str(chunk_path))};type=audio/mpeg"',
        f'form = "language_code={curl_quote(language_code)}"',
        'form = "timestamps_granularity=word"',
        'form = "tag_audio_events=false"',
        f'form = "diarize={str(diarize).lower()}"',
    ]
    if num_speakers > 0:
        config_lines.append(f'form = "num_speakers={num_speakers}"')
    started = time.time()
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
    elapsed = time.time() - started
    response_body = proc.stdout.strip()
    if proc.returncode != 0:
        error_path = json_path.with_suffix(".error.txt")
        error_path.write_text(response_body or proc.stderr, encoding="utf-8")
        raise RuntimeError(f"ElevenLabs STT failed for {chunk_path.name}; details saved to {error_path}")
    try:
        data = json.loads(response_body)
    except json.JSONDecodeError as exc:
        json_path.with_suffix(".raw.txt").write_text(response_body, encoding="utf-8")
        raise RuntimeError(f"ElevenLabs returned non-JSON response for {chunk_path.name}") from exc
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data, elapsed


def transcribe_chunk_with_retries(
    chunk_path: Path,
    json_path: Path,
    api_key: str,
    model_id: str,
    language_code: str,
    diarize: bool,
    num_speakers: int,
    force: bool,
    attempts: int,
    retry_delay: int,
) -> tuple[dict[str, Any], float]:
    attempts = max(1, attempts)
    last_error: Exception | None = None
    total_elapsed = 0.0
    for attempt in range(1, attempts + 1):
        try:
            data, elapsed = transcribe_chunk(
                chunk_path,
                json_path,
                api_key,
                model_id,
                language_code,
                diarize,
                num_speakers,
                force if attempt == 1 else False,
            )
            return data, total_elapsed + elapsed
        except Exception as exc:
            last_error = exc
            if attempt >= attempts:
                break
            print(f"    stt: attempt {attempt}/{attempts} failed; retry in {retry_delay}s", flush=True)
            time.sleep(max(0, retry_delay))
    if last_error:
        raise last_error
    raise RuntimeError(f"ElevenLabs STT failed for {chunk_path.name}")


def write_chunk_text(data: dict[str, Any], txt_path: Path) -> None:
    txt_path.parent.mkdir(parents=True, exist_ok=True)
    text = (data.get("text") or "").strip()
    txt_path.write_text(text + "\n", encoding="utf-8")


def word_start(item: dict[str, Any]) -> float | None:
    value = item.get("start")
    if isinstance(value, (int, float)):
        return float(value)
    return None


def word_end(item: dict[str, Any]) -> float | None:
    value = item.get("end")
    if isinstance(value, (int, float)):
        return float(value)
    return None


def speaker_turns(words: list[dict[str, Any]], offset: float, max_pause: float = 2.8) -> list[dict[str, Any]]:
    turns: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    last_end: float | None = None
    for item in words:
        text = str(item.get("text") or "")
        if not text:
            continue
        start = word_start(item)
        end = word_end(item)
        speaker = str(item.get("speaker_id") or "speaker_unknown")
        pause = start - last_end if start is not None and last_end is not None else 0
        should_break = (
            current is None
            or current["speaker"] != speaker
            or (start is not None and pause > max_pause and "".join(current["parts"]).strip())
        )
        if should_break:
            if current and "".join(current["parts"]).strip():
                turns.append(current)
            current = {"speaker": speaker, "start": offset + (start or 0), "parts": []}
        current["parts"].append(text)
        if end is not None:
            last_end = end
    if current and "".join(current["parts"]).strip():
        turns.append(current)
    return turns


def readable_for_chunk(data: dict[str, Any], offset: float) -> str:
    words = data.get("words") or []
    if words:
        lines = []
        for turn in speaker_turns(words, offset):
            text = "".join(turn["parts"]).strip()
            if text:
                lines.append(f"- **{turn['speaker']}** `{hms(turn['start'])}`：{text}")
        if lines:
            return "\n".join(lines)
    text = (data.get("text") or "").strip()
    if text:
        return f"- **speaker_unknown** `{hms(offset)}`：{text}"
    return f"- `{hms(offset)}`：[No speech detected]"


def load_manifest(path: Path) -> dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"course_name": "", "generated_at": None, "days": []}


def save_manifest(path: Path, manifest: dict[str, Any]) -> None:
    manifest["generated_at"] = dt.datetime.now().isoformat(timespec="seconds")
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def upsert_day(manifest: dict[str, Any], day_record: dict[str, Any]) -> None:
    days = [item for item in manifest.get("days", []) if item.get("index") != day_record.get("index")]
    days.append(day_record)
    days.sort(key=lambda item: item.get("index", 0))
    manifest["days"] = days


def write_day_outputs(
    output_dir: Path,
    label: str,
    source_audio: Path,
    duration: float,
    chunk_records: list[dict[str, Any]],
    chunk_seconds: int,
) -> tuple[Path, Path, Path]:
    days_dir = output_dir / "days"
    days_dir.mkdir(parents=True, exist_ok=True)
    slug = safe_slug(label)
    full_txt = days_dir / f"{slug}-FULL_TRANSCRIPT.txt"
    chunked_md = days_dir / f"{slug}-CHUNKED_TRANSCRIPT.md"
    readable_md = days_dir / f"{slug}-READABLE_TRANSCRIPT.md"

    txt_lines = [f"{label}", f"Source: {source_audio}", f"Duration: {hms(duration)}", ""]
    chunked_lines = [
        f"# {label} 分段转写",
        "",
        f"- Source: `{source_audio}`",
        f"- Duration: `{hms(duration)}`",
        "",
    ]
    readable_lines = [
        f"# {label} 可读转写",
        "",
        f"说明：说话人标签来自 ElevenLabs diarization，长录音按约 {max(1, round(chunk_seconds / 60))} 分钟切片处理，`speaker_0` 等标签只保证在相邻片段内有参考价值，不等于全程固定身份。",
        "",
        f"- Source: `{source_audio}`",
        f"- Duration: `{hms(duration)}`",
        "",
    ]
    for record in chunk_records:
        chunk_label = f"{record['chunk_index']:03d} {hms(record['start_seconds'])} - {hms(record['end_seconds'])}"
        text = Path(record["txt"]).read_text(encoding="utf-8").strip()
        txt_lines.extend([f"=== {chunk_label} ===", text, ""])
        chunked_lines.extend([f"## {chunk_label}", "", text or "[No speech detected]", ""])
        data = json.loads(Path(record["json"]).read_text(encoding="utf-8"))
        readable_lines.extend([f"## {chunk_label}", "", readable_for_chunk(data, record["start_seconds"]), ""])

    full_txt.write_text("\n".join(txt_lines).rstrip() + "\n", encoding="utf-8")
    chunked_md.write_text("\n".join(chunked_lines).rstrip() + "\n", encoding="utf-8")
    readable_md.write_text("\n".join(readable_lines).rstrip() + "\n", encoding="utf-8")
    return full_txt, chunked_md, readable_md


def write_combined_outputs(output_dir: Path, course_name: str, manifest: dict[str, Any]) -> None:
    full_txt = output_dir / "FULL_TRANSCRIPT.txt"
    chunked_md = output_dir / "CHUNKED_TRANSCRIPT.md"
    readable_md = output_dir / "READABLE_TRANSCRIPT.md"
    status_md = output_dir / "STATUS.md"

    chunk_seconds = 0
    for day in manifest.get("days", []):
        chunk_seconds = int(day.get("chunk_seconds") or 0)
        if chunk_seconds:
            break
    chunk_note = f"约 {max(1, round(chunk_seconds / 60))} 分钟" if chunk_seconds else "固定长度"
    txt_lines = [course_name, ""]
    chunked_lines = [f"# {course_name} 完整分段转写", ""]
    readable_lines = [
        f"# {course_name} 可读转写",
        "",
        f"说明：长录音按{chunk_note}切片后调用 ElevenLabs `scribe_v2` 转写。说话人标签来自切片内 diarization，不应被当作跨全程稳定身份。",
        "",
    ]
    status_lines = [
        f"# {course_name} 转写状态",
        "",
        f"- Generated: `{dt.datetime.now().isoformat(timespec='seconds')}`",
        f"- Model: `{manifest.get('model_id', '')}`",
        f"- Language: `{manifest.get('language_code', '')}`",
        f"- Diarize: `{manifest.get('diarize', False)}`",
        "",
        "| Day | Duration | Chunks | Text chars | Status |",
        "|---|---:|---:|---:|---|",
    ]

    for day in manifest.get("days", []):
        if not all(k in day for k in ("full_transcript", "chunked_transcript", "readable_transcript")):
            continue
        ft = Path(day["full_transcript"])
        if not ft.exists():
            continue
        label = day["label"]
        status_lines.append(
            f"| {label} | {hms(float(day.get('duration_seconds', 0)))} | "
            f"{day.get('completed_chunks', 0)}/{day.get('chunk_count', 0)} | "
            f"{day.get('text_chars', 0)} | {day.get('status', '')} |"
        )
        txt_lines.extend(["", f"===== {label} =====", ""])
        txt_lines.append(ft.read_text(encoding="utf-8").strip())
        chunked_lines.extend([f"## {label}", "", Path(day["chunked_transcript"]).read_text(encoding="utf-8").strip(), ""])
        readable_lines.extend([f"## {label}", "", Path(day["readable_transcript"]).read_text(encoding="utf-8").strip(), ""])

    full_txt.write_text("\n".join(txt_lines).rstrip() + "\n", encoding="utf-8")
    chunked_md.write_text("\n".join(chunked_lines).rstrip() + "\n", encoding="utf-8")
    readable_md.write_text("\n".join(readable_lines).rstrip() + "\n", encoding="utf-8")
    status_md.write_text("\n".join(status_lines).rstrip() + "\n", encoding="utf-8")


def process_day(
    index: int,
    label: str,
    audio: Path,
    args: argparse.Namespace,
    api_key: str,
    manifest: dict[str, Any],
) -> None:
    if not audio.exists():
        raise SystemExit(f"Input audio not found: {audio}")
    output_dir = Path(args.output_dir)
    day_slug = safe_slug(label)
    chunks_dir = output_dir / "chunks" / day_slug
    json_dir = output_dir / "chunk-json" / day_slug
    txt_dir = output_dir / "chunk-txt" / day_slug

    print(f"\n[{index:02d}] {label}", flush=True)
    print(f"  source: {audio}", flush=True)
    duration = probe_duration(Path(args.ffprobe), audio)
    print(f"  duration: {hms(duration)}", flush=True)
    chunks = ensure_chunks(
        Path(args.ffmpeg),
        audio,
        chunks_dir,
        duration,
        args.chunk_seconds,
        args.bitrate,
        args.dry_run,
    )
    if args.max_chunks_per_day:
        chunks = chunks[: args.max_chunks_per_day]
    if args.dry_run:
        return

    chunk_records = []
    completed = 0
    total_chars = 0
    for chunk_index, chunk_path in enumerate(chunks):
        start_seconds = chunk_index * args.chunk_seconds
        end_seconds = min(duration, start_seconds + args.chunk_seconds)
        print(f"  chunk {chunk_index + 1}/{len(chunks)} {hms(start_seconds)} - {hms(end_seconds)}", flush=True)
        json_path = json_dir / f"{chunk_path.stem}.json"
        txt_path = txt_dir / f"{chunk_path.stem}.txt"
        data, elapsed = transcribe_chunk_with_retries(
            chunk_path,
            json_path,
            api_key,
            args.model_id,
            args.language_code,
            not args.no_diarize,
            args.num_speakers,
            args.force_transcribe,
            args.stt_attempts,
            args.stt_retry_delay,
        )
        write_chunk_text(data, txt_path)
        text = (data.get("text") or "").strip()
        text_chars = len(text)
        total_chars += text_chars
        completed += 1
        chunk_records.append(
            {
                "chunk_index": chunk_index,
                "chunk": str(chunk_path),
                "json": str(json_path),
                "txt": str(txt_path),
                "start_seconds": start_seconds,
                "end_seconds": end_seconds,
                "text_chars": text_chars,
                "word_items": len(data.get("words") or []),
                "elapsed_seconds": round(elapsed, 2),
                "transcription_id": data.get("transcription_id"),
                "language_code": data.get("language_code"),
                "language_probability": data.get("language_probability"),
            }
        )

    full_txt, chunked_md, readable_md = write_day_outputs(output_dir, label, audio, duration, chunk_records, args.chunk_seconds)
    day_record = {
        "index": index,
        "label": label,
        "source_audio": str(audio),
        "duration_seconds": duration,
        "chunk_seconds": args.chunk_seconds,
        "chunk_count": len(chunks),
        "completed_chunks": completed,
        "text_chars": total_chars,
        "full_transcript": str(full_txt),
        "chunked_transcript": str(chunked_md),
        "readable_transcript": str(readable_md),
        "chunks": chunk_records,
        "status": "done" if completed == len(chunks) else "partial",
    }
    upsert_day(manifest, day_record)
    save_manifest(output_dir / "manifest.json", manifest)
    write_combined_outputs(output_dir, args.course_name, manifest)
    print(f"  done: {label} ({total_chars} chars)", flush=True)


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    inputs = parse_inputs(args.input)
    selected = parse_selection(args.only_day, len(inputs))
    if not Path(args.ffmpeg).exists():
        raise SystemExit(f"ffmpeg not found: {args.ffmpeg}")
    if not Path(args.ffprobe).exists():
        raise SystemExit(f"ffprobe not found: {args.ffprobe}")

    api_key = "" if args.dry_run else read_api_key()
    manifest_path = output_dir / "manifest.json"
    manifest = load_manifest(manifest_path)
    manifest.update(
        {
            "course_name": args.course_name,
            "model_id": args.model_id,
            "language_code": args.language_code,
            "diarize": not args.no_diarize,
            "num_speakers": args.num_speakers or None,
            "chunk_seconds": args.chunk_seconds,
            "output_dir": str(output_dir),
        }
    )
    save_manifest(manifest_path, manifest)

    print(f"Output: {output_dir}", flush=True)
    print(f"Jobs: {len(selected)} selected of {len(inputs)}", flush=True)
    if args.dry_run:
        print("Dry run: no transcription request will be sent.", flush=True)

    for index, (label, audio) in enumerate(inputs, start=1):
        if index not in selected:
            continue
        try:
            process_day(index, label, audio, args, api_key, manifest)
        except Exception as exc:
            failed = {
                "index": index,
                "label": label,
                "source_audio": str(audio),
                "status": "failed",
                "error": str(exc),
            }
            upsert_day(manifest, failed)
            save_manifest(manifest_path, manifest)
            print(f"  failed: {exc}", file=sys.stderr, flush=True)
            raise

    if not args.dry_run:
        write_combined_outputs(output_dir, args.course_name, manifest)


if __name__ == "__main__":
    main()
