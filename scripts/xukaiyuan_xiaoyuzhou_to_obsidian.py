#!/usr/bin/env python3
"""Build the "徐开源小宇宙" podcast transcription vault.

Pipeline:
- parse the public Xiaoyuzhou RSS feed into a durable manifest
- download selected public episode audio
- call the ElevenLabs long-audio transcription script
- generate an independent ElevenLabs-only Obsidian vault with per-episode notes and status
"""

from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
VAULT_NAME = "徐开源小宇宙"
SLUG = "xukaiyuan-xiaoyuzhou"
PODCAST_ID = "67528e45011ce60ad927ed36"
PODCAST_URL = f"https://www.xiaoyuzhoufm.com/podcast/{PODCAST_ID}"
FEED_URL = "https://feed.xyzfm.space/6x7un6q9bvat"

WORK_ROOT = ROOT / "outputs" / SLUG
SOURCE_DIR = WORK_ROOT / "source"
AUDIO_DIR = WORK_ROOT / "audio"
VAULT_DIR = ROOT / "outputs" / VAULT_NAME

FEED_XML = SOURCE_DIR / "feed.xml"
MANIFEST_JSON = SOURCE_DIR / "podcast_manifest.json"

ELEVENLABS_SCRIPT = ROOT / "scripts" / "elevenlabs_audio_course_to_obsidian.py"
WHISPER_SCRIPT = ROOT / "scripts" / "whisper_audio_course_to_obsidian.py"
ELEVENLABS_TRANSCRIPT_DIR = ROOT / "outputs" / "elevenlabs" / "transcripts" / f"{SLUG}-20260620"
WHISPER_TRANSCRIPT_DIR = ROOT / "outputs" / "whisper" / "transcripts" / f"{SLUG}-20260621"
TRANSCRIPT_DIRS = {
    "elevenlabs": ELEVENLABS_TRANSCRIPT_DIR,
    "whisper": WHISPER_TRANSCRIPT_DIR,
}
VAULT_TRANSCRIPT_PROVIDERS = ("elevenlabs",)
PROVIDER_LABELS = {
    "elevenlabs": "ElevenLabs",
    "whisper": "Whisper",
}
DEFAULT_FFMPEG = Path("/opt/homebrew/bin/ffmpeg")
DEFAULT_FFPROBE = Path("/opt/homebrew/bin/ffprobe")
DEFAULT_WHISPER = Path.home() / ".local" / "bin" / "whisper"
DEFAULT_MLX_WHISPER = Path.home() / ".local" / "share" / "codex-mlx-whisper" / "venv" / "bin" / "mlx_whisper"

ITUNES_NS = "http://www.itunes.com/dtds/podcast-1.0.dtd"
CONTENT_NS = "http://purl.org/rss/1.0/modules/content/"


def safe_slug(value: str, max_len: int = 90) -> str:
    value = re.sub(r'[\\/:"*?<>|]+', "-", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value[:max_len].rstrip(" .")


def hms(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def parse_hms(value: str | None) -> int:
    if not value:
        return 0
    parts = [int(part) for part in value.strip().split(":") if part.strip()]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 1:
        return parts[0]
    return 0


def parse_pub_date(value: str | None) -> str:
    if not value:
        return ""
    try:
        return email.utils.parsedate_to_datetime(value).isoformat()
    except Exception:
        return value


def strip_html(value: str | None) -> str:
    if not value:
        return ""
    text = html.unescape(value)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<a\b[^>]*>在小宇宙查看该单集文稿</a>", "", text, flags=re.I)
    text = re.sub(r"<a\b[^>]*>去小宇宙查看完整单集简介</a>", "", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


def fetch_feed(force: bool = False) -> Path:
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    if FEED_XML.exists() and FEED_XML.stat().st_size > 0 and not force:
        return FEED_XML
    req = urllib.request.Request(
        FEED_URL,
        headers={"User-Agent": "Mozilla/5.0 Codex podcast archiver"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    FEED_XML.write_bytes(data)
    return FEED_XML


def parse_feed(force: bool = False) -> dict[str, Any]:
    feed_path = fetch_feed(force=force)
    root = ET.parse(feed_path).getroot()
    channel = root.find("channel")
    if channel is None:
        raise RuntimeError("RSS feed has no channel")

    image = channel.find(f"{{{ITUNES_NS}}}image")
    episodes = []
    for index, item in enumerate(channel.findall("item"), 1):
        enclosure = item.find("enclosure")
        if enclosure is None or not enclosure.get("url"):
            continue
        duration_hms = item.findtext(f"{{{ITUNES_NS}}}duration") or ""
        title = item.findtext("title") or f"Episode {index}"
        eid = item.findtext("guid") or ""
        episode = {
            "index": index,
            "eid": eid,
            "title": title,
            "label": f"{index:02d}-{title}",
            "pub_date": item.findtext("pubDate") or "",
            "pub_date_iso": parse_pub_date(item.findtext("pubDate")),
            "duration": duration_hms,
            "duration_seconds": parse_hms(duration_hms),
            "audio_url": enclosure.get("url"),
            "audio_type": enclosure.get("type") or "",
            "audio_length": int(enclosure.get("length") or 0),
            "episode_url": (item.findtext("link") or "").replace("?utm_source=rss", ""),
            "description": strip_html(item.findtext("description")),
            "content": strip_html(item.findtext(f"{{{CONTENT_NS}}}encoded")),
            "image_url": "",
        }
        item_image = item.find(f"{{{ITUNES_NS}}}image")
        if item_image is not None:
            episode["image_url"] = item_image.get("href") or ""
        episodes.append(episode)

    manifest = {
        "vault_name": VAULT_NAME,
        "slug": SLUG,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "feed_url": FEED_URL,
        "podcast_url": PODCAST_URL,
        "podcast_id": PODCAST_ID,
        "title": channel.findtext("title") or "",
        "author": channel.findtext(f"{{{ITUNES_NS}}}author") or "",
        "description": channel.findtext("description") or "",
        "image_url": image.get("href") if image is not None else "",
        "episode_count": len(episodes),
        "total_duration_seconds": sum(item["duration_seconds"] for item in episodes),
        "total_audio_length": sum(item["audio_length"] for item in episodes),
        "episodes": episodes,
    }
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_JSON.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_episode_inputs(manifest)
    return manifest


def load_manifest() -> dict[str, Any]:
    if not MANIFEST_JSON.exists():
        return parse_feed()
    return json.loads(read_text(MANIFEST_JSON))


def write_episode_inputs(manifest: dict[str, Any]) -> None:
    lines = []
    for episode in manifest["episodes"]:
        lines.append(f"{episode['label']}={audio_path_for(episode)}")
    write_text(SOURCE_DIR / "episode_inputs.txt", "\n".join(lines) + "\n")


def audio_path_for(episode: dict[str, Any]) -> Path:
    return AUDIO_DIR / f"{episode['index']:02d}-{safe_slug(episode['title'])}.m4a"


def parse_selection(value: str, count: int) -> list[int]:
    if not value.strip():
        return list(range(1, count + 1))
    selected: set[int] = set()
    for part in value.split(","):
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
        raise SystemExit(f"Invalid episode indexes: {invalid}")
    return sorted(selected)


def selected_episodes(manifest: dict[str, Any], only: str) -> list[dict[str, Any]]:
    indexes = set(parse_selection(only, len(manifest["episodes"])))
    return [episode for episode in manifest["episodes"] if episode["index"] in indexes]


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, text=True)


def remote_audio_length(url: str) -> int:
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            return int(resp.headers.get("Content-Length") or 0)
    except Exception:
        return 0


def range_complete_audio(url: str, dest: Path, expected: int) -> None:
    remote_length = remote_audio_length(url) or expected
    if remote_length <= 0:
        raise RuntimeError(f"cannot determine remote audio length for {dest.name}")

    chunk_size = 16 * 1024 * 1024
    part = dest.with_name(dest.name + ".range-part")
    while not dest.exists() or dest.stat().st_size < remote_length:
        start = dest.stat().st_size if dest.exists() else 0
        end = min(start + chunk_size - 1, remote_length - 1)
        print(f"  range fill {start}-{end}/{remote_length}", flush=True)
        run(
            [
                "curl",
                "-L",
                "--fail",
                "--silent",
                "--show-error",
                "--retry",
                "5",
                "--retry-delay",
                "5",
                "--range",
                f"{start}-{end}",
                "-A",
                "Mozilla/5.0",
                "-o",
                str(part),
                url,
            ]
        )
        needed = end - start + 1
        got = part.stat().st_size
        if got != needed:
            raise RuntimeError(f"range download size mismatch for {dest.name}: expected {needed}, got {got}")
        with part.open("rb") as src, dest.open("ab") as out:
            shutil.copyfileobj(src, out)
        part.unlink()


def download_audio(manifest: dict[str, Any], only: str) -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    episodes = selected_episodes(manifest, only)
    for episode in episodes:
        dest = audio_path_for(episode)
        if dest.exists() and dest.stat().st_size > 0:
            expected = int(episode.get("audio_length") or 0)
            if not expected or dest.stat().st_size >= min(expected, max(1, int(expected * 0.98))):
                print(f"reuse audio {episode['index']:02d}: {dest.name}", flush=True)
                continue
        print(f"download audio {episode['index']:02d}/{len(manifest['episodes'])}: {episode['title']}", flush=True)
        try:
            run(
                [
                    "curl",
                    "-L",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--retry",
                    "5",
                    "--retry-delay",
                    "5",
                    "--continue-at",
                    "-",
                    "-A",
                    "Mozilla/5.0",
                    "-o",
                    str(dest),
                    episode["audio_url"],
                ]
            )
        except subprocess.CalledProcessError:
            print("  curl download incomplete; trying range fallback", flush=True)
            range_complete_audio(episode["audio_url"], dest, int(episode.get("audio_length") or 0))


def transcribe_elevenlabs(manifest: dict[str, Any], only: str, download_missing: bool, args: argparse.Namespace) -> None:
    if download_missing:
        download_audio(manifest, only)
    inputs = []
    for episode in manifest["episodes"]:
        inputs.extend(["--input", f"{episode['label']}={audio_path_for(episode)}"])
    cmd = [
        sys.executable,
        str(ELEVENLABS_SCRIPT),
        "--output-dir",
        str(ELEVENLABS_TRANSCRIPT_DIR),
        "--course-name",
        f"{VAULT_NAME} ElevenLabs 转写",
        "--ffmpeg",
        str(args.ffmpeg),
        "--ffprobe",
        str(args.ffprobe),
        "--chunk-seconds",
        str(args.chunk_seconds),
        "--language-code",
        "zh",
        "--bitrate",
        args.bitrate,
        "--stt-attempts",
        str(args.stt_attempts),
        "--stt-retry-delay",
        str(args.stt_retry_delay),
    ]
    if only:
        cmd.extend(["--only-day", only])
    if args.max_chunks_per_day:
        cmd.extend(["--max-chunks-per-day", str(args.max_chunks_per_day)])
    cmd.extend(inputs)
    run(cmd)


def transcribe_whisper(manifest: dict[str, Any], only: str, download_missing: bool, args: argparse.Namespace) -> None:
    if download_missing:
        download_audio(manifest, only)
    inputs = []
    for episode in manifest["episodes"]:
        inputs.extend(["--input", f"{episode['label']}={audio_path_for(episode)}"])
    cmd = [
        sys.executable,
        str(WHISPER_SCRIPT),
        "--output-dir",
        str(WHISPER_TRANSCRIPT_DIR),
        "--course-name",
        f"{VAULT_NAME} Whisper 转写",
        "--ffmpeg",
        str(args.ffmpeg),
        "--ffprobe",
        str(args.ffprobe),
        "--whisper",
        str(args.whisper),
        "--backend",
        args.backend,
        "--mlx-whisper",
        str(args.mlx_whisper),
        "--model",
        args.model,
        "--language",
        "zh",
        "--device",
        args.device,
        "--fallback-device",
        args.fallback_device,
        "--chunk-seconds",
        str(args.chunk_seconds),
        "--bitrate",
        args.bitrate,
        "--condition-on-previous-text",
        args.condition_on_previous_text,
    ]
    if args.fp16:
        cmd.extend(["--fp16", args.fp16])
    if args.verbose:
        cmd.extend(["--verbose", args.verbose])
    if args.initial_prompt:
        cmd.extend(["--initial-prompt", args.initial_prompt])
    if only:
        cmd.extend(["--only-day", only])
    if args.max_chunks_per_day:
        cmd.extend(["--max-chunks-per-day", str(args.max_chunks_per_day)])
    if args.threads:
        cmd.extend(["--threads", str(args.threads)])
    cmd.extend(inputs)
    run(cmd)


def frontmatter(title: str, tags: list[str] | None = None, extra: dict[str, Any] | None = None) -> str:
    lines = ["---", f"title: {json.dumps(title, ensure_ascii=False)}"]
    if tags:
        lines.append("tags:")
        for tag in tags:
            lines.append(f"  - {json.dumps(tag, ensure_ascii=False)}")
    lines.append(f"created: {json.dumps(dt.date.today().isoformat())}")
    lines.append(f"source: {json.dumps(SLUG)}")
    for key, value in (extra or {}).items():
        lines.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
    lines.extend(["---", ""])
    return "\n".join(lines) + "\n"


def wiki(path: str, label: str | None = None) -> str:
    clean = path[:-3] if path.endswith(".md") else path
    return f"[[{clean}|{label or Path(clean).name}]]"


def transcript_manifest(provider: str) -> dict[str, Any]:
    path = TRANSCRIPT_DIRS[provider] / "manifest.json"
    if not path.exists():
        return {"days": []}
    return json.loads(read_text(path))


def transcript_records(provider: str) -> dict[int, dict[str, Any]]:
    result = {}
    transcript_dir = TRANSCRIPT_DIRS[provider]
    for day in transcript_manifest(provider).get("days", []):
        day = dict(day)
        day["_provider"] = provider
        day["_transcript_dir"] = str(transcript_dir)
        label = str(day.get("label") or "")
        match = re.match(r"^(\d+)-", label)
        if match:
            result[int(match.group(1))] = day
        else:
            result[int(day.get("index") or 0)] = day
    return result


def transcript_by_index() -> dict[int, dict[str, Any]]:
    result: dict[int, dict[str, Any]] = {}
    for provider in VAULT_TRANSCRIPT_PROVIDERS:
        for index, day in transcript_records(provider).items():
            if day.get("status") == "done":
                result[index] = day
            elif index not in result:
                result[index] = day
    return result


def provider_done_counts() -> dict[str, int]:
    return {
        provider: sum(1 for day in transcript_records(provider).values() if day.get("status") == "done")
        for provider in VAULT_TRANSCRIPT_PROVIDERS
    }


def vault_episode_rel(episode: dict[str, Any]) -> str:
    return f"播客单集/{episode['index']:02d}-{safe_slug(episode['title'])}.md"


def vault_transcript_rel(day: dict[str, Any], key: str) -> str:
    provider = day.get("_provider") or day.get("provider") or "elevenlabs"
    transcript_dir = Path(day.get("_transcript_dir") or TRANSCRIPT_DIRS[provider])
    return f"outputs/{provider}/transcripts/{transcript_dir.name}/days/{Path(day[key]).name}"


def sanitize_for_vault(text: str) -> str:
    text = text.replace(str(ROOT) + "/", "")
    text = text.replace(str(AUDIO_DIR) + "/", "audio/")
    text = re.sub(r'"source_audio":\s*"[^"]*/([^"/]+\.m4a)"', r'"source_audio_basename": "\1"', text)
    return text


def copy_transcripts_to_vault() -> None:
    for provider in VAULT_TRANSCRIPT_PROVIDERS:
        transcript_dir = TRANSCRIPT_DIRS[provider]
        dest_root = VAULT_DIR / "outputs" / provider / "transcripts" / transcript_dir.name
        if not transcript_dir.exists():
            continue
        for name in ["STATUS.md", "READABLE_TRANSCRIPT.md", "CHUNKED_TRANSCRIPT.md", "FULL_TRANSCRIPT.txt", "manifest.json"]:
            src = transcript_dir / name
            if src.exists():
                write_text(dest_root / name, sanitize_for_vault(read_text(src)))
        for day in transcript_manifest(provider).get("days", []):
            if day.get("status") != "done":
                continue
            for key in ["readable_transcript", "full_transcript", "chunked_transcript"]:
                src = Path(day[key])
                if src.exists():
                    write_text(dest_root / "days" / src.name, sanitize_for_vault(read_text(src)))


def render_entry(manifest: dict[str, Any], complete: int, counts: dict[str, int]) -> str:
    return f"""# {VAULT_NAME}

这是一个可直接用 Obsidian 打开的独立知识库。来源是小宇宙播客「{manifest['title']}」的公开 RSS feed，转写按单集分批生成；单集页面只指向已完成的 ElevenLabs `scribe_v2` 说话人分离稿，未完成的集数保持待转写状态。

## 从这里开始

- {wiki(f"知识库/{VAULT_NAME}.md", VAULT_NAME)}
- {wiki(f"主题/{VAULT_NAME}/单集索引.md", "单集索引")}
- {wiki(f"主题/{VAULT_NAME}/转写状态.md", "转写状态")}
- {wiki(f"主题/{VAULT_NAME}/来源索引.md", "来源索引")}

## 当前规模

- RSS 单集：{manifest['episode_count']} 集
- 总时长：{hms(manifest['total_duration_seconds'])}
- 音频体积：{manifest['total_audio_length'] / 1024 ** 3:.2f} GB
- 已完成转写：{complete} 集
- ElevenLabs：{counts.get('elevenlabs', 0)} 集
"""


def render_root_note(manifest: dict[str, Any], complete: int, counts: dict[str, int]) -> str:
    return f"""{frontmatter(VAULT_NAME, ["知识库", "小宇宙", "ElevenLabs"])}# {VAULT_NAME}

这份知识库单独存放小宇宙播客「{manifest['title']}」的单集索引、RSS 摘要和转写稿。单集页面只使用已完成的 ElevenLabs `scribe_v2` 说话人分离稿；未完成的集数保持待转写状态。

## 阅读路径

- 先看 {wiki(f"主题/{VAULT_NAME}/单集索引.md", "单集索引")}，按时间进入具体单集。
- 需要追踪进度时看 {wiki(f"主题/{VAULT_NAME}/转写状态.md", "转写状态")}。
- 需要核对来源时看 {wiki(f"主题/{VAULT_NAME}/来源索引.md", "来源索引")}。

## 范围

- 来源节目：{manifest['title']}
- 作者：{manifest.get('author') or '未知'}
- RSS 单集：{manifest['episode_count']} 集
- 总时长：{hms(manifest['total_duration_seconds'])}
- 音频体积：{manifest['total_audio_length'] / 1024 ** 3:.2f} GB
- 已完成转写：{complete} 集
- ElevenLabs 已完成：{counts.get('elevenlabs', 0)} 集

## 转写说明

- ElevenLabs：保留已完成的 `scribe_v2` 输出；有 diarization，`speaker_0` 等标签只在相邻切片内有参考价值，不等于全节目固定身份。
- 音频：原始音频不复制进 vault；本地下载缓存位于主库 `outputs/{SLUG}/audio/`。
"""


def render_episode_note(episode: dict[str, Any], day: dict[str, Any] | None) -> str:
    done = bool(day and day.get("status") == "done")
    title = f"{episode['index']:02d}-{episode['title']}"
    transcript_lines = ["## 转写", ""]
    if done and day:
        provider = str(day.get("_provider") or day.get("provider") or "elevenlabs")
        provider_label = PROVIDER_LABELS.get(provider, provider)
        readable_rel = vault_transcript_rel(day, "readable_transcript")
        chunked_rel = vault_transcript_rel(day, "chunked_transcript")
        full_rel = vault_transcript_rel(day, "full_transcript")
        transcript_lines.extend(
            [
                f"- 转写来源：{provider_label}",
                f"- 可读转写：{wiki(readable_rel, 'READABLE_TRANSCRIPT')}",
                f"- 分段转写：{wiki(chunked_rel, 'CHUNKED_TRANSCRIPT')}",
                f"- 纯文本：`{full_rel}`",
                f"- 文本字符：{day.get('text_chars', 0):,}",
                f"- 切片：{day.get('completed_chunks', 0)}/{day.get('chunk_count', 0)}",
            ]
        )
        if provider == "elevenlabs":
            transcript_lines.append("- 说话人：ElevenLabs diarization，`speaker_0` 等标签不等于全节目固定身份。")
    else:
        transcript_lines.append("- 状态：待转写。")
    source_summary = episode.get("content") or episode.get("description") or "RSS 未提供单集简介。"
    return f"""{frontmatter(title, ["小宇宙", "播客单集"], {
        "episode_index": episode["index"],
        "episode_id": episode["eid"],
        "pub_date": episode["pub_date_iso"],
        "duration": episode["duration"],
        "transcript_status": "done" if done else "pending",
    })}# {title}

上级：{wiki(f"主题/{VAULT_NAME}/单集索引.md", "单集索引")}

## 元信息

- 标题：{episode['title']}
- 发布时间：{episode['pub_date']}
- 时长：{episode['duration']}
- 小宇宙单集：{episode['episode_url']}

{chr(10).join(transcript_lines)}

## RSS 简介

{source_summary}
"""


def render_episode_index(manifest: dict[str, Any], by_index: dict[int, dict[str, Any]]) -> str:
    lines = [
        frontmatter("单集索引", ["小宇宙", "索引"]),
        f"上级：{wiki(f'知识库/{VAULT_NAME}.md', VAULT_NAME)}",
        "",
        "| # | 单集 | 日期 | 时长 | 转写 | 来源 |",
        "|---:|---|---|---:|---|---|",
    ]
    for episode in manifest["episodes"]:
        day = by_index.get(episode["index"])
        status = "done" if day and day.get("status") == "done" else "pending"
        provider = PROVIDER_LABELS.get(str(day.get("_provider")) if day else "", "") if day and status == "done" else ""
        date = episode.get("pub_date_iso", "")[:10]
        lines.append(
            f"| {episode['index']} | {wiki(vault_episode_rel(episode), episode['title'])} | {date} | {episode['duration']} | {status} | {provider} |"
        )
    return "\n".join(lines) + "\n"


def render_status(manifest: dict[str, Any], by_index: dict[int, dict[str, Any]]) -> str:
    complete = sum(1 for day in by_index.values() if day.get("status") == "done")
    remaining = manifest["episode_count"] - complete
    counts = provider_done_counts()
    lines = [
        frontmatter("转写状态", ["小宇宙", "ElevenLabs", "状态"]),
        f"上级：{wiki(f'知识库/{VAULT_NAME}.md', VAULT_NAME)}",
        "",
        f"- RSS 单集：{manifest['episode_count']} 集",
        f"- 已完成：{complete} 集",
        f"- 未完成：{remaining} 集",
        f"- 总时长：{hms(manifest['total_duration_seconds'])}",
        f"- 音频体积：{manifest['total_audio_length'] / 1024 ** 3:.2f} GB",
        f"- ElevenLabs 已完成：{counts.get('elevenlabs', 0)} 集",
        f"- ElevenLabs 输出目录：`outputs/elevenlabs/transcripts/{ELEVENLABS_TRANSCRIPT_DIR.name}/`",
        f"- 本地音频缓存：`outputs/{SLUG}/audio/`",
        "",
        "## 单集状态",
        "",
        "| # | 标题 | 时长 | 状态 | 来源 |",
        "|---:|---|---:|---|---|",
    ]
    for episode in manifest["episodes"]:
        day = by_index.get(episode["index"])
        status = "done" if day and day.get("status") == "done" else "pending"
        provider = PROVIDER_LABELS.get(str(day.get("_provider")) if day else "", "") if status == "done" else ""
        chunks = ""
        if day:
            chunks = f" {day.get('completed_chunks', 0)}/{day.get('chunk_count', 0)} chunks"
        lines.append(f"| {episode['index']} | {episode['title']} | {episode['duration']} | {status}{chunks} | {provider} |")
    return "\n".join(lines) + "\n"


def render_source_index(manifest: dict[str, Any]) -> str:
    return f"""{frontmatter("来源索引", ["小宇宙", "来源"])}上级：{wiki(f"知识库/{VAULT_NAME}.md", VAULT_NAME)}

## 在线来源

- 小宇宙播客页：{PODCAST_URL}
- RSS feed：{FEED_URL}
- 节目标题：{manifest['title']}
- 节目作者：{manifest.get('author') or '未知'}

## 本地来源

- RSS XML：`outputs/{SLUG}/source/feed.xml`
- 解析 manifest：`outputs/{SLUG}/source/podcast_manifest.json`
- 音频缓存：`outputs/{SLUG}/audio/`
- ElevenLabs 转写：`outputs/elevenlabs/transcripts/{ELEVENLABS_TRANSCRIPT_DIR.name}/`

## 生成脚本

- 小宇宙到 vault 脚本：`scripts/xukaiyuan_xiaoyuzhou_to_obsidian.py`
- ElevenLabs 长音频转写脚本：`scripts/elevenlabs_audio_course_to_obsidian.py`

## 注意

- vault 内保留转写稿和 RSS 元信息，不包含 API key。
- 原始音频缓存留在主库 `outputs/` 下，不复制进独立 vault。
- 若后续 RSS 增加新单集，重新运行 `manifest` 后再按新增编号转写即可。
"""


def render_readme() -> str:
    return f"""# {VAULT_NAME} 导入说明

用 Obsidian 打开本目录即可。建议先读 [[入口]]，再进入 [[知识库/{VAULT_NAME}|{VAULT_NAME}]]。

本包包含播客单集索引、RSS 摘要、ElevenLabs 转写副本和转写状态；不包含 API key。
"""


def build_vault(manifest: dict[str, Any]) -> None:
    by_index = transcript_by_index()
    complete = sum(1 for day in by_index.values() if day.get("status") == "done")
    counts = provider_done_counts()
    VAULT_DIR.mkdir(parents=True, exist_ok=True)
    write_text(VAULT_DIR / "入口.md", render_entry(manifest, complete, counts))
    write_text(VAULT_DIR / "README_导入说明.md", render_readme())
    write_text(VAULT_DIR / "知识库" / f"{VAULT_NAME}.md", render_root_note(manifest, complete, counts))
    write_text(VAULT_DIR / "主题" / VAULT_NAME / "单集索引.md", render_episode_index(manifest, by_index))
    write_text(VAULT_DIR / "主题" / VAULT_NAME / "转写状态.md", render_status(manifest, by_index))
    write_text(VAULT_DIR / "主题" / VAULT_NAME / "来源索引.md", render_source_index(manifest))
    for episode in manifest["episodes"]:
        write_text(VAULT_DIR / vault_episode_rel(episode), render_episode_note(episode, by_index.get(episode["index"])))
    write_text(VAULT_DIR / "原始资料" / "RSS" / "podcast_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    if FEED_XML.exists():
        raw = read_text(FEED_XML)
        raw = re.sub(r"\s*<itunes:owner>.*?</itunes:owner>", "", raw, flags=re.S)
        write_text(VAULT_DIR / "原始资料" / "RSS" / "feed.sanitized.xml", raw)
    copy_transcripts_to_vault()
    print(f"vault: {VAULT_DIR}", flush=True)
    print(f"episodes: {manifest['episode_count']}; transcribed: {complete}", flush=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    manifest = sub.add_parser("manifest")
    manifest.add_argument("--force", action="store_true")
    download = sub.add_parser("download")
    download.add_argument("--only", default="", help="Episode selection, e.g. 1,3 or 1-5. Defaults to all.")
    trans = sub.add_parser("transcribe")
    trans.add_argument("--only", default="", help="Episode selection, e.g. 1,3 or 1-5. Defaults to all.")
    trans.add_argument("--no-download", action="store_true")
    trans.add_argument("--ffmpeg", default=str(DEFAULT_FFMPEG))
    trans.add_argument("--ffprobe", default=str(DEFAULT_FFPROBE))
    trans.add_argument("--chunk-seconds", type=int, default=1800)
    trans.add_argument("--bitrate", default="64k")
    trans.add_argument("--max-chunks-per-day", type=int, default=0)
    trans.add_argument("--stt-attempts", type=int, default=4)
    trans.add_argument("--stt-retry-delay", type=int, default=30)
    whisper = sub.add_parser("whisper")
    whisper.add_argument("--only", default="", help="Episode selection, e.g. 1,3 or 1-5. Defaults to all.")
    whisper.add_argument("--no-download", action="store_true")
    whisper.add_argument("--ffmpeg", default=str(DEFAULT_FFMPEG))
    whisper.add_argument("--ffprobe", default=str(DEFAULT_FFPROBE))
    whisper.add_argument("--backend", choices=["mlx", "openai"], default="mlx")
    whisper.add_argument("--whisper", default=str(DEFAULT_WHISPER))
    whisper.add_argument("--mlx-whisper", default=str(DEFAULT_MLX_WHISPER))
    whisper.add_argument("--model", default="mlx-community/whisper-large-v3-turbo")
    whisper.add_argument("--device", default="cpu")
    whisper.add_argument("--fallback-device", default="cpu")
    whisper.add_argument("--fp16", default="True")
    whisper.add_argument("--chunk-seconds", type=int, default=1800)
    whisper.add_argument("--bitrate", default="64k")
    whisper.add_argument("--max-chunks-per-day", type=int, default=0)
    whisper.add_argument("--verbose", default="False")
    whisper.add_argument("--condition-on-previous-text", default="False")
    whisper.add_argument(
        "--initial-prompt",
        default="dontbesilent，徐开源，冬哥，抖音，小红书，直播，流量，变现，知识付费，自媒体，AI，创业。",
    )
    whisper.add_argument("--threads", type=int, default=0)
    sub.add_parser("vault")
    all_cmd = sub.add_parser("all")
    all_cmd.add_argument("--only", default="", help="Episode selection, e.g. 1,3 or 1-5. Defaults to all.")
    all_cmd.add_argument("--ffmpeg", default=str(DEFAULT_FFMPEG))
    all_cmd.add_argument("--ffprobe", default=str(DEFAULT_FFPROBE))
    all_cmd.add_argument("--chunk-seconds", type=int, default=1800)
    all_cmd.add_argument("--bitrate", default="64k")
    all_cmd.add_argument("--max-chunks-per-day", type=int, default=0)
    all_cmd.add_argument("--stt-attempts", type=int, default=4)
    all_cmd.add_argument("--stt-retry-delay", type=int, default=30)
    whisper_all = sub.add_parser("whisper-all")
    whisper_all.add_argument("--only", default="", help="Episode selection, e.g. 1,3 or 1-5. Defaults to all.")
    whisper_all.add_argument("--ffmpeg", default=str(DEFAULT_FFMPEG))
    whisper_all.add_argument("--ffprobe", default=str(DEFAULT_FFPROBE))
    whisper_all.add_argument("--backend", choices=["mlx", "openai"], default="mlx")
    whisper_all.add_argument("--whisper", default=str(DEFAULT_WHISPER))
    whisper_all.add_argument("--mlx-whisper", default=str(DEFAULT_MLX_WHISPER))
    whisper_all.add_argument("--model", default="mlx-community/whisper-large-v3-turbo")
    whisper_all.add_argument("--device", default="cpu")
    whisper_all.add_argument("--fallback-device", default="cpu")
    whisper_all.add_argument("--fp16", default="True")
    whisper_all.add_argument("--chunk-seconds", type=int, default=1800)
    whisper_all.add_argument("--bitrate", default="64k")
    whisper_all.add_argument("--max-chunks-per-day", type=int, default=0)
    whisper_all.add_argument("--verbose", default="False")
    whisper_all.add_argument("--condition-on-previous-text", default="False")
    whisper_all.add_argument(
        "--initial-prompt",
        default="dontbesilent，徐开源，冬哥，抖音，小红书，直播，流量，变现，知识付费，自媒体，AI，创业。",
    )
    whisper_all.add_argument("--threads", type=int, default=0)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.command == "manifest":
        manifest = parse_feed(force=args.force)
        print(f"manifest: {MANIFEST_JSON}", flush=True)
        print(f"episodes: {manifest['episode_count']}; duration: {hms(manifest['total_duration_seconds'])}", flush=True)
    elif args.command == "download":
        download_audio(load_manifest(), args.only)
    elif args.command == "transcribe":
        transcribe_elevenlabs(load_manifest(), args.only, not args.no_download, args)
    elif args.command == "whisper":
        transcribe_whisper(load_manifest(), args.only, not args.no_download, args)
    elif args.command == "vault":
        build_vault(load_manifest())
    elif args.command == "all":
        manifest = parse_feed()
        transcribe_elevenlabs(manifest, args.only, True, args)
        build_vault(manifest)
    elif args.command == "whisper-all":
        manifest = parse_feed()
        transcribe_whisper(manifest, args.only, True, args)
        build_vault(manifest)


if __name__ == "__main__":
    main()
