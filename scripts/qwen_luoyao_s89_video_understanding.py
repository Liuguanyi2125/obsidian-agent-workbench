#!/usr/bin/env python3
from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path


ROOT = Path("/Users/fangyuan/Documents/New project")
ENV_PATH = Path("/Users/fangyuan/Documents/New project 5/.env.local")
TRANSCRIPTS_DIR = ROOT / "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/transcripts"
FRAMES_DIR = ROOT / "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/frames"
OUT_DIR = ROOT / "outputs/qwen/luoyao-s89-video-understanding-20260504"
MODEL = "qwen3.6-plus"
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"


def load_env(path: Path) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def segment_key(path: Path) -> int:
    match = re.search(r"(\d+)", path.name)
    return int(match.group(1)) if match else 0


def image_data_url(path: Path) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def qwen_video_frame_paths(frame_paths: list[Path]) -> list[Path]:
    if not frame_paths:
        return []
    padded = list(frame_paths)
    while len(padded) < 4:
        padded.append(padded[-1])
    return padded


def request_qwen(messages: list[dict], *, temperature: float = 0.2, timeout: int = 300) -> dict:
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise RuntimeError("DASHSCOPE_API_KEY is missing")

    payload = {
        "model": MODEL,
        "messages": messages,
        "enable_thinking": False,
        "temperature": temperature,
    }
    request = urllib.request.Request(
        BASE_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )

    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if attempt == 3 or exc.code < 500:
                raise RuntimeError(f"HTTP {exc.code}: {body[:1200]}") from exc
        except Exception:
            if attempt == 3:
                raise
        time.sleep(8 * attempt)
    raise RuntimeError("unreachable")


def lesson_prompt(title: str, transcript: str) -> str:
    return f"""你是一个严谨的版式设计课程研究助手。请结合视频关键画面和转写，理解罗耀 S89《版式设计原理》的这一课。

请只输出 Markdown，不要输出寒暄。结构必须包含：

## 核心命题
用 2-4 句话说明这节课到底在解决什么版式问题。

## 画面证据
列出你从关键帧里直接看到的画面、案例、示意图、文字或版式结构。不要把转写内容伪装成画面证据。

## 关键概念
列出 3-8 个概念，每个概念包含：定义、它解释的视觉现象、在 PPT/版式中的用法。

## 可执行原则
把这节课转成可操作的设计原则。每条原则写成“当……时，应该……，因为……”。

## 易错点
指出学习者最容易误解或滥用的地方。

## 原子知识点
列出适合写入知识库的原子知识点，格式为“知识点名：一句话定义”。

## 一句话总结
用一句话压缩本课。

课程标题：{title}

转写内容：
{transcript}
"""


def run_lessons() -> list[dict]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw_dir = OUT_DIR / "raw"
    lesson_dir = OUT_DIR / "lessons"
    raw_dir.mkdir(exist_ok=True)
    lesson_dir.mkdir(exist_ok=True)

    records: list[dict] = []
    transcript_paths = sorted(TRANSCRIPTS_DIR.glob("*.segmented.md"), key=lambda p: p.name)
    for transcript_path in transcript_paths:
        stem = transcript_path.name.removesuffix(".segmented.md")
        lesson_no_match = re.match(r"(\d+)-", stem)
        lesson_no = int(lesson_no_match.group(1)) if lesson_no_match else None
        frame_dir = FRAMES_DIR / stem
        frame_paths = sorted(frame_dir.glob("*.jpg"), key=segment_key)
        out_md = lesson_dir / f"{stem}.qwen.md"
        out_json = raw_dir / f"{stem}.response.json"

        record = {
            "lesson_no": lesson_no,
            "title": stem,
            "transcript": str(transcript_path),
            "frame_dir": str(frame_dir),
            "frame_count": len(frame_paths),
            "output": str(out_md),
            "raw_response": str(out_json),
            "status": "pending",
        }
        records.append(record)

        if out_md.exists() and out_json.exists():
            record["status"] = "skipped"
            print(f"[skip] {stem}", flush=True)
            continue

        if not frame_paths:
            record["status"] = "missing_frames"
            print(f"[missing frames] {stem}", flush=True)
            continue

        transcript = transcript_path.read_text(encoding="utf-8")
        request_frame_paths = qwen_video_frame_paths(frame_paths)
        frames = [image_data_url(path) for path in request_frame_paths]
        prompt = lesson_prompt(stem, transcript)
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "video", "video": frames, "fps": 1},
                    {"type": "text", "text": prompt},
                ],
            }
        ]

        print(
            f"[qwen] {stem} frames={len(frame_paths)} request_frames={len(frames)} transcript_chars={len(transcript)}",
            flush=True,
        )
        started = time.time()
        response = request_qwen(messages)
        content = response["choices"][0]["message"]["content"]
        usage = response.get("usage", {})

        out_json.write_text(json.dumps(response, ensure_ascii=False, indent=2), encoding="utf-8")
        out_md.write_text(
            f"# {stem}\n\n"
            f"- 模型：`{MODEL}`\n"
            f"- 关键帧：{len(frame_paths)} 张\n"
            f"- 转写字符数：{len(transcript)}\n"
            f"- Token 用量：`{usage}`\n\n"
            f"{content.rstrip()}\n",
            encoding="utf-8",
        )
        record["status"] = "done"
        record["usage"] = usage
        record["seconds"] = round(time.time() - started, 2)
        print(f"[done] {stem} seconds={record['seconds']} usage={usage}", flush=True)
        time.sleep(1)

    return records


def run_course_synthesis(records: list[dict]) -> None:
    lesson_dir = OUT_DIR / "lessons"
    complete_lessons = []
    for path in sorted(lesson_dir.glob("*.qwen.md"), key=lambda p: p.name):
        complete_lessons.append(path.read_text(encoding="utf-8"))

    combined = "\n\n---\n\n".join(complete_lessons)
    prompt = f"""你是版式设计课程研究者。下面是你已经用 qwen3.6-plus 对罗耀 S89《版式设计原理》45 节课逐节理解后的结果。

请输出一份课程总览 Markdown，结构如下：

## 总体判断
说明这 45 节课的总目标、学习路径和底层方法。

## 课程结构
把 45 节课归并成 5-8 个模块，说明每个模块解决什么问题。

## 45 节速查表
用 Markdown 表格列出：序号、课名、核心问题、关键原则、可用于诊断什么版式问题。

## 版式设计原理总模型
提炼一个可复用模型，解释信息、空间、对比、动线、形态、色彩、故事之间的关系。

## PPT 页面诊断清单
输出一份可以拿来检查页面的清单。

## 学习路径
给初学者、中阶设计者、PPT 实战者各一条学习路径。

## 关键词索引
列出重要术语和一句话解释。

逐节理解结果：
{combined}
"""
    messages = [{"role": "user", "content": prompt}]
    print("[qwen] course synthesis", flush=True)
    response = request_qwen(messages, temperature=0.15, timeout=600)
    content = response["choices"][0]["message"]["content"]
    usage = response.get("usage", {})

    (OUT_DIR / "course-synthesis.response.json").write_text(
        json.dumps(response, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (OUT_DIR / "课程总览.qwen.md").write_text(
        f"# 罗耀 S89 版式设计原理 45 节课程总览\n\n"
        f"- 模型：`{MODEL}`\n"
        f"- 生成时间：{datetime.now().isoformat(timespec='seconds')}\n"
        f"- Token 用量：`{usage}`\n\n"
        f"{content.rstrip()}\n",
        encoding="utf-8",
    )


def write_manifest(records: list[dict]) -> None:
    usage_totals: dict[str, int] = {}
    for record in records:
        for key, value in record.get("usage", {}).items():
            if isinstance(value, int):
                usage_totals[key] = usage_totals.get(key, 0) + value

    manifest = {
        "model": MODEL,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_transcripts": str(TRANSCRIPTS_DIR),
        "source_frames": str(FRAMES_DIR),
        "output_dir": str(OUT_DIR),
        "lesson_count": len(records),
        "status_counts": {
            status: sum(1 for record in records if record["status"] == status)
            for status in sorted({record["status"] for record in records})
        },
        "usage_totals": usage_totals,
        "records": records,
    }
    (OUT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main() -> None:
    load_env(ENV_PATH)
    records = run_lessons()
    write_manifest(records)
    if sum(1 for record in records if record["status"] in {"done", "skipped"}) == 45:
        run_course_synthesis(records)
        write_manifest(records)


if __name__ == "__main__":
    main()
