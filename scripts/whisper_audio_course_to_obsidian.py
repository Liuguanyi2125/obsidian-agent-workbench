#!/usr/bin/env python3
"""Transcribe long audio recordings with local Whisper and prepare Obsidian-friendly outputs.

The script is resumable:
- existing audio chunks are reused
- existing Whisper JSON outputs are reused
- combined transcript files are regenerated from successful chunks

Whisper provides timestamps but does not provide speaker diarization by itself.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "outputs" / "whisper" / "transcripts" / "local-whisper"
DEFAULT_FFMPEG = Path("/opt/homebrew/bin/ffmpeg")
DEFAULT_FFPROBE = Path("/opt/homebrew/bin/ffprobe")
DEFAULT_WHISPER = Path.home() / ".local" / "bin" / "whisper"
DEFAULT_MLX_WHISPER = Path.home() / ".local" / "share" / "codex-mlx-whisper" / "venv" / "bin" / "mlx_whisper"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Transcribe long audio recordings with local Whisper.")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--course-name", default="Local Whisper 转写")
    parser.add_argument(
        "--input",
        action="append",
        default=[],
        help="Input in label=/absolute/path.mp3 form. Repeatable.",
    )
    parser.add_argument("--ffmpeg", default=str(DEFAULT_FFMPEG))
    parser.add_argument("--ffprobe", default=str(DEFAULT_FFPROBE))
    parser.add_argument("--backend", choices=["mlx", "openai"], default="mlx")
    parser.add_argument("--whisper", default=str(DEFAULT_WHISPER))
    parser.add_argument("--mlx-whisper", default=str(DEFAULT_MLX_WHISPER))
    parser.add_argument("--model", default="mlx-community/whisper-large-v3-turbo")
    parser.add_argument("--language", default="zh")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--fallback-device", default="cpu")
    parser.add_argument("--fp16", default="True")
    parser.add_argument("--chunk-seconds", type=int, default=1800)
    parser.add_argument("--bitrate", default="64k")
    parser.add_argument("--only-day", default="", help="1-based day selection, e.g. 1,3 or 1-2.")
    parser.add_argument("--max-chunks-per-day", type=int, default=0, help="Optional test limit.")
    parser.add_argument("--force-transcribe", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--verbose", default="False")
    parser.add_argument("--condition-on-previous-text", default="False")
    parser.add_argument(
        "--initial-prompt",
        default="dontbesilent，徐开源，冬哥，抖音，小红书，直播，流量，变现，知识付费，自媒体，AI，创业。",
    )
    parser.add_argument("--threads", type=int, default=0)
    return parser.parse_args()


def parse_inputs(values: list[str]) -> list[tuple[str, Path]]:
    if not values:
        raise SystemExit("At least one --input label=/path is required.")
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
        return existing[:expected]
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
    return chunks[:expected]


def openai_whisper_cmd(args: argparse.Namespace, chunk_path: Path, json_dir: Path, device: str, fp16: str) -> list[str]:
    cmd = [
        str(args.whisper),
        str(chunk_path),
        "--model",
        args.model,
        "--language",
        args.language,
        "--task",
        "transcribe",
        "--device",
        device,
        "--output_dir",
        str(json_dir),
        "--output_format",
        "json",
        "--verbose",
        args.verbose,
        "--fp16",
        fp16,
        "--condition_on_previous_text",
        args.condition_on_previous_text,
    ]
    if args.initial_prompt:
        cmd.extend(["--initial_prompt", args.initial_prompt])
    if args.threads:
        cmd.extend(["--threads", str(args.threads)])
    return cmd


def mlx_whisper_cmd(args: argparse.Namespace, chunk_path: Path, json_dir: Path) -> list[str]:
    cmd = [
        str(args.mlx_whisper),
        str(chunk_path),
        "--model",
        args.model,
        "--language",
        args.language,
        "--task",
        "transcribe",
        "--output-dir",
        str(json_dir),
        "--output-name",
        chunk_path.stem,
        "--output-format",
        "json",
        "--verbose",
        args.verbose,
        "--condition-on-previous-text",
        args.condition_on_previous_text,
    ]
    if args.initial_prompt:
        cmd.extend(["--initial-prompt", args.initial_prompt])
    return cmd


def transcribe_chunk_openai(chunk_path: Path, json_path: Path, args: argparse.Namespace) -> tuple[dict[str, Any], float, str]:
    devices = [args.device]
    if args.fallback_device and args.fallback_device not in devices:
        devices.append(args.fallback_device)
    last_error = ""
    started = time.time()
    for index, device in enumerate(devices):
        fp16 = args.fp16 if device != "cpu" else "False"
        print(f"    whisper-openai: {chunk_path.name} on {device}", flush=True)
        proc = subprocess.run(
            openai_whisper_cmd(args, chunk_path, json_path.parent, device, fp16),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if proc.returncode == 0 and json_path.exists() and json_path.stat().st_size > 0:
            data = json.loads(json_path.read_text(encoding="utf-8"))
            elapsed = time.time() - started
            return data, elapsed, f"openai:{device}"
        last_error = (proc.stderr or proc.stdout or "").strip()
        error_path = json_path.with_suffix(f".openai-{device}.error.txt")
        error_path.write_text(last_error, encoding="utf-8")
        if index + 1 < len(devices):
            print(f"    whisper-openai: {device} failed; retry on {devices[index + 1]}", flush=True)

    raise RuntimeError(f"OpenAI Whisper failed for {chunk_path.name}: {last_error[:500]}")


def transcribe_chunk_mlx(chunk_path: Path, json_path: Path, args: argparse.Namespace) -> tuple[dict[str, Any], float, str]:
    started = time.time()
    print(f"    whisper-mlx: {chunk_path.name}", flush=True)
    proc = subprocess.run(
        mlx_whisper_cmd(args, chunk_path, json_path.parent),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode == 0 and json_path.exists() and json_path.stat().st_size > 0:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        elapsed = time.time() - started
        return data, elapsed, "mlx"
    error_text = (proc.stderr or proc.stdout or "").strip()
    error_path = json_path.with_suffix(".mlx.error.txt")
    error_path.write_text(error_text, encoding="utf-8")
    raise RuntimeError(f"MLX Whisper failed for {chunk_path.name}: {error_text[:500]}")


def transcribe_chunk(chunk_path: Path, json_path: Path, args: argparse.Namespace) -> tuple[dict[str, Any], float, str]:
    if json_path.exists() and json_path.stat().st_size > 0 and not args.force_transcribe:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        if data.get("text") or data.get("segments"):
            print(f"    whisper: reuse {json_path.name}", flush=True)
            return data, 0.0, "reuse"

    json_path.parent.mkdir(parents=True, exist_ok=True)
    if args.backend == "mlx":
        return transcribe_chunk_mlx(chunk_path, json_path, args)
    return transcribe_chunk_openai(chunk_path, json_path, args)


def chunk_text(data: dict[str, Any]) -> str:
    text = str(data.get("text") or "").strip()
    if text:
        return text
    segments = data.get("segments") or []
    return "\n".join(str(item.get("text") or "").strip() for item in segments if str(item.get("text") or "").strip())


def write_chunk_text(data: dict[str, Any], txt_path: Path) -> None:
    txt_path.parent.mkdir(parents=True, exist_ok=True)
    txt_path.write_text(chunk_text(data).strip() + "\n", encoding="utf-8")


def segment_lines(data: dict[str, Any], offset: float, with_speaker: bool) -> list[str]:
    lines = []
    for segment in data.get("segments") or []:
        text = str(segment.get("text") or "").strip()
        if not text:
            continue
        start = offset + float(segment.get("start") or 0)
        end = offset + float(segment.get("end") or segment.get("start") or 0)
        if with_speaker:
            lines.append(f"- **speaker_unknown** `{hms(start)} - {hms(end)}`：{text}")
        else:
            lines.append(f"- `{hms(start)} - {hms(end)}`：{text}")
    if lines:
        return lines
    text = chunk_text(data)
    if text:
        if with_speaker:
            return [f"- **speaker_unknown** `{hms(offset)}`：{text}"]
        return [f"- `{hms(offset)}`：{text}"]
    return [f"- `{hms(offset)}`：[No speech detected]"]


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
        "- Provider: `Whisper`",
        "- Speaker diarization: `false`",
        "",
    ]
    readable_lines = [
        f"# {label} 可读转写",
        "",
        "说明：本稿由本地 Whisper 生成，保留 segment 级时间戳；Whisper 本身不提供说话人分离，`speaker_unknown` 仅表示未分离说话人。",
        "",
        f"- Source: `{source_audio}`",
        f"- Duration: `{hms(duration)}`",
        f"- Chunk length: `{max(1, round(chunk_seconds / 60))} min`",
        "",
    ]
    for record in chunk_records:
        chunk_label = f"{record['chunk_index']:03d} {hms(record['start_seconds'])} - {hms(record['end_seconds'])}"
        text = Path(record["txt"]).read_text(encoding="utf-8").strip()
        txt_lines.extend([f"=== {chunk_label} ===", text, ""])
        data = json.loads(Path(record["json"]).read_text(encoding="utf-8"))
        chunked_lines.extend([f"## {chunk_label}", "", *segment_lines(data, record["start_seconds"], False), ""])
        readable_lines.extend([f"## {chunk_label}", "", *segment_lines(data, record["start_seconds"], True), ""])

    full_txt.write_text("\n".join(txt_lines).rstrip() + "\n", encoding="utf-8")
    chunked_md.write_text("\n".join(chunked_lines).rstrip() + "\n", encoding="utf-8")
    readable_md.write_text("\n".join(readable_lines).rstrip() + "\n", encoding="utf-8")
    return full_txt, chunked_md, readable_md


def write_combined_outputs(output_dir: Path, course_name: str, manifest: dict[str, Any]) -> None:
    full_txt = output_dir / "FULL_TRANSCRIPT.txt"
    chunked_md = output_dir / "CHUNKED_TRANSCRIPT.md"
    readable_md = output_dir / "READABLE_TRANSCRIPT.md"
    status_md = output_dir / "STATUS.md"

    txt_lines = [course_name, ""]
    chunked_lines = [f"# {course_name} 完整分段转写", ""]
    readable_lines = [
        f"# {course_name} 可读转写",
        "",
        "说明：本稿由本地 Whisper 生成，保留 segment 级时间戳；Whisper 本身不提供说话人分离。",
        "",
    ]
    status_lines = [
        f"# {course_name} 转写状态",
        "",
        f"- Generated: `{dt.datetime.now().isoformat(timespec='seconds')}`",
        f"- Provider: `Whisper`",
        f"- Model: `{manifest.get('model_id', '')}`",
        f"- Language: `{manifest.get('language_code', '')}`",
        f"- Diarize: `False`",
        "",
        "| Day | Duration | Chunks | Text chars | Status | Device |",
        "|---|---:|---:|---:|---|---|",
    ]

    for day in manifest.get("days", []):
        label = day["label"]
        status_lines.append(
            f"| {label} | {hms(float(day.get('duration_seconds', 0)))} | "
            f"{day.get('completed_chunks', 0)}/{day.get('chunk_count', 0)} | "
            f"{day.get('text_chars', 0)} | {day.get('status', '')} | {day.get('device', '')} |"
        )
        if day.get("status") != "done":
            continue
        txt_lines.extend(["", f"===== {label} =====", ""])
        txt_lines.append(Path(day["full_transcript"]).read_text(encoding="utf-8").strip())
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
    devices_used: set[str] = set()
    for chunk_index, chunk_path in enumerate(chunks):
        start_seconds = chunk_index * args.chunk_seconds
        end_seconds = min(duration, start_seconds + args.chunk_seconds)
        print(f"  chunk {chunk_index + 1}/{len(chunks)} {hms(start_seconds)} - {hms(end_seconds)}", flush=True)
        json_path = json_dir / f"{chunk_path.stem}.json"
        txt_path = txt_dir / f"{chunk_path.stem}.txt"
        data, elapsed, device_used = transcribe_chunk(chunk_path, json_path, args)
        devices_used.add(device_used)
        write_chunk_text(data, txt_path)
        text = chunk_text(data)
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
                "segments": len(data.get("segments") or []),
                "elapsed_seconds": round(elapsed, 2),
                "device": device_used,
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
        "provider": f"whisper-{args.backend}",
        "backend": args.backend,
        "model_id": args.model,
        "language_code": args.language,
        "diarize": False,
        "device": ",".join(sorted(devices_used)),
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
    if args.backend == "openai" and not Path(args.whisper).exists():
        raise SystemExit(f"whisper not found: {args.whisper}")
    if args.backend == "mlx" and not Path(args.mlx_whisper).exists():
        raise SystemExit(f"mlx_whisper not found: {args.mlx_whisper}")

    manifest_path = output_dir / "manifest.json"
    manifest = load_manifest(manifest_path)
    manifest.update(
        {
            "course_name": args.course_name,
            "provider": f"whisper-{args.backend}",
            "backend": args.backend,
            "model_id": args.model,
            "language_code": args.language,
            "diarize": False,
            "chunk_seconds": args.chunk_seconds,
            "output_dir": str(output_dir),
            "whisper": str(args.whisper),
            "mlx_whisper": str(args.mlx_whisper),
            "device": args.device,
            "fallback_device": args.fallback_device,
        }
    )
    save_manifest(manifest_path, manifest)

    print(f"Output: {output_dir}", flush=True)
    print(f"Jobs: {len(selected)} selected of {len(inputs)}", flush=True)
    if args.dry_run:
        print("Dry run: no Whisper transcription will run.", flush=True)

    for index, (label, audio) in enumerate(inputs, start=1):
        if index not in selected:
            continue
        try:
            process_day(index, label, audio, args, manifest)
        except Exception as exc:
            failed = {
                "index": index,
                "label": label,
                "source_audio": str(audio),
                "provider": f"whisper-{args.backend}",
                "backend": args.backend,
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
