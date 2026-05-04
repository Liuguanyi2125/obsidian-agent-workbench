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
ENV_CANDIDATES = [
    Path("/Users/fangyuan/Documents/New project 5/.env.local"),
    ROOT / ".env.local",
    Path.home() / ".env.local",
]
SOURCE_ROOT = ROOT / "outputs/elevenlabs/free-crystal-video-pdf-20260426"
OUT_DIR = ROOT / "outputs/qwen/free-crystal-video-understanding-20260504"
MODEL = "qwen3.6-plus"
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
PARTITIONS = [
    "底层认知与顾问思维",
    "问题定义与结构化表达",
    "单页构建与版式系统",
    "图表与数据表达",
    "图示与模型表达",
    "文字配色与视觉规范",
    "工具效率与实战流程",
    "知识迁移与学习系统",
]


def load_env() -> None:
    for env_path in ENV_CANDIDATES:
        if not env_path.exists():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        return
    raise RuntimeError("No .env.local file found for DASHSCOPE_API_KEY")


def segment_key(path: Path) -> int:
    match = re.search(r"(\d+)", path.name)
    return int(match.group(1)) if match else 0


def image_data_url(path: Path) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def sample_frame_paths(frame_paths: list[Path], *, max_frames: int = 6) -> list[Path]:
    if not frame_paths:
        return []

    if len(frame_paths) <= max_frames:
        padded = list(frame_paths)
        while len(padded) < 4:
            padded.append(padded[-1])
        return padded

    if max_frames <= 1:
        return [frame_paths[len(frame_paths) // 2]]

    indices = []
    for i in range(max_frames):
        index = round(i * (len(frame_paths) - 1) / (max_frames - 1))
        if index not in indices:
            indices.append(index)
    selected = [frame_paths[index] for index in indices]
    while len(selected) < 4:
        selected.append(selected[-1])
    return selected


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

    retryable_statuses = {408, 425, 429, 500, 502, 503, 504}
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if attempt == 3 or exc.code not in retryable_statuses:
                raise RuntimeError(f"HTTP {exc.code}: {body[:1200]}") from exc
        except Exception:
            if attempt == 3:
                raise
        time.sleep(8 * attempt)

    raise RuntimeError("unreachable")


def video_prompt(title: str, transcript: str) -> str:
    partitions_text = "\n".join(f"{i + 1}. {name}" for i, name in enumerate(PARTITIONS))
    return f"""你是一个严谨的自由的晶体视频理解助手。请结合视频关键帧和转写，理解这条视频在自由的晶体知识网络中的位置。

自由的晶体 8 个分区如下：
{partitions_text}

请先判断这条视频的主分区，再判断交叉分区。交叉分区最多 3 个，且必须来自上面的分区列表。

请只输出 Markdown，不要输出寒暄。结构必须包含：

## 模块定位
- 主分区：只写 1 个分区名
- 交叉分区：可为空，或写 1-3 个分区名，用顿号分隔

## 核心命题
用 2-4 句话说明这条视频到底在解决什么问题。

## 画面证据
列出你从关键帧里直接看到的画面、案例、示意图、文字或版式结构。不要把转写内容伪装成画面证据。

## 关键概念
列出 3-8 个概念，每个概念包含：定义、它解释的视觉现象、在 PPT/版式中的用法。

## 可执行原则
把这条视频转成可操作的设计原则。每条原则写成“当……时，应该……，因为……”。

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


def extract_section(text: str, heading: str) -> str:
    pattern = rf"^## {re.escape(heading)}\s*$\n(.*?)(?=^## |\Z)"
    match = re.search(pattern, text, flags=re.M | re.S)
    return match.group(1).strip() if match else ""


def extract_bullets(section: str) -> list[str]:
    items = []
    for line in section.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            items.append(stripped[2:].strip())
        elif stripped.startswith("* "):
            items.append(stripped[2:].strip())
    return items


def first_paragraph(section: str) -> str:
    lines = []
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped:
            if lines:
                break
            continue
        if stripped.startswith(("- ", "* ")):
            stripped = stripped[2:].strip()
        lines.append(stripped)
    return " ".join(lines).strip()


def compact(text: str, limit: int = 120) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def normalize_partition_name(value: str) -> str:
    value = value.strip()
    value = re.sub(r"^[0-9一二三四五六七八九十]+[.、\s]+", "", value)
    return value


def normalize_partition_list(value: str) -> str:
    parts = []
    for raw in re.split(r"[、,，;；]\s*", value.strip()):
        cleaned = normalize_partition_name(raw)
        if cleaned:
            parts.append(cleaned)
    return "、".join(parts)


def iter_transcript_paths() -> list[Path]:
    return sorted(
        SOURCE_ROOT.glob("collections/*/transcripts/*.segmented.md"),
        key=lambda path: path.as_posix(),
    )


def run_videos() -> list[dict]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw_dir = OUT_DIR / "raw"
    video_dir = OUT_DIR / "videos"
    raw_dir.mkdir(exist_ok=True)
    video_dir.mkdir(exist_ok=True)

    records: list[dict] = []
    transcript_paths = iter_transcript_paths()
    for transcript_path in transcript_paths:
        stem = transcript_path.name.removesuffix(".segmented.md")
        collection = transcript_path.parent.parent.name
        frame_dir = transcript_path.parent.parent / "frames" / stem
        frame_paths = sorted(frame_dir.glob("*.jpg"), key=segment_key)
        out_md = video_dir / f"{stem}.qwen.md"
        out_json = raw_dir / f"{stem}.response.json"

        record = {
            "collection": collection,
            "title": stem,
            "transcript": str(transcript_path),
            "frame_dir": str(frame_dir),
            "frame_count_total": len(frame_paths),
            "frame_count_sent": 0,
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
        request_frame_paths = sample_frame_paths(frame_paths)
        record["frame_count_sent"] = len(request_frame_paths)
        frames = [image_data_url(path) for path in request_frame_paths]
        prompt = video_prompt(stem, transcript)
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
            f"[qwen] {stem} collection={collection} "
            f"frames={len(frame_paths)} request_frames={len(frames)} "
            f"transcript_chars={len(transcript)}",
            flush=True,
        )
        started = time.time()
        response = request_qwen(messages)
        content = response["choices"][0]["message"]["content"]
        usage = response.get("usage", {})

        out_json.write_text(json.dumps(response, ensure_ascii=False, indent=2), encoding="utf-8")
        out_md.write_text(
            f"# {stem}\n\n"
            f"- 合集：`{collection}`\n"
            f"- 模型：`{MODEL}`\n"
            f"- 关键帧：{len(frame_paths)} 张\n"
            f"- 实际发送帧：{len(request_frame_paths)} 张\n"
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


def build_video_index(records: list[dict]) -> tuple[Path, dict[str, int]]:
    video_dir = OUT_DIR / "videos"
    index_path = OUT_DIR / "video-index.qwen.md"

    rows = []
    partition_counts = {name: 0 for name in PARTITIONS}
    for record in records:
        path = video_dir / f"{record['title']}.qwen.md"
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        module_section = extract_section(text, "模块定位")
        summary_section = extract_section(text, "一句话总结")
        atomics_section = extract_section(text, "原子知识点")

        main_partition = ""
        cross_partitions = ""
        for line in module_section.splitlines():
            stripped = line.strip().lstrip("-").strip()
            if stripped.startswith("主分区："):
                main_partition = normalize_partition_name(stripped.split("：", 1)[1].strip())
            elif stripped.startswith("交叉分区："):
                cross_partitions = normalize_partition_list(stripped.split("：", 1)[1].strip())

        if main_partition in partition_counts:
            partition_counts[main_partition] += 1

        atomics = extract_bullets(atomics_section)[:3]
        rows.append(
            {
                "title": record["title"],
                "main_partition": main_partition,
                "cross_partitions": cross_partitions,
                "summary": compact(first_paragraph(summary_section), 90),
                "atomics": compact("；".join(atomics), 120),
            }
        )

    lines = [
        "# 自由的晶体 101 讲 qwen 视频索引",
        "",
        f"- 模型：`{MODEL}`",
        f"- 生成时间：{datetime.now().isoformat(timespec='seconds')}",
        f"- 视频数：{len(rows)}",
        "",
        "## 分区统计",
        "",
        "| 分区 | 数量 |",
        "| --- | ---: |",
    ]
    for name in PARTITIONS:
        lines.append(f"| {name} | {partition_counts.get(name, 0)} |")
    lines.extend(
        [
            "",
            "## 101 讲速查表",
            "",
            "| 序号 | 标题 | 主分区 | 交叉分区 | 一句话总结 | 原子知识点 |",
            "| ---: | --- | --- | --- | --- | --- |",
        ]
    )

    for idx, row in enumerate(rows, start=1):
        lines.append(
            "| "
            + " | ".join(
                [
                    str(idx),
                    row["title"].replace("|", "\\|"),
                    row["main_partition"].replace("|", "\\|"),
                    row["cross_partitions"].replace("|", "\\|"),
                    row["summary"].replace("|", "\\|"),
                    row["atomics"].replace("|", "\\|"),
                ]
            )
            + " |"
        )

    index_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return index_path, partition_counts


def run_course_synthesis(index_path: Path, partition_counts: dict[str, int]) -> None:
    prompt = f"""你是自由的晶体知识网络研究者。下面是已经用 qwen3.6-plus 对自由的晶体 101 个视频逐条理解后生成的索引，请输出一份课程总览 Markdown。

自由的晶体 8 个分区如下：
{chr(10).join(f"{i + 1}. {name}" for i, name in enumerate(PARTITIONS))}

分区统计：
{chr(10).join(f"- {name}：{count}" for name, count in partition_counts.items())}

请输出的结构必须包含：

## 总体判断
说明自由的晶体这 101 讲到底在训练什么能力，课程的总目标是什么。

## 课程结构
把 101 讲归并成 5-8 个模块，说明每个模块解决什么问题。

## 八个分区
逐个说明 8 个分区的职责、边界和学习顺序。

## 关键主线
提炼这 101 讲反复出现的主线、方法链和判断链。

## 学习路径
给初学者、中阶设计者、PPT 实战者各一条学习路径。

## 关键词索引
列出重要术语和一句话解释。

## 可回填到 skill 的路由句
给出 6-10 条可以直接写进 skill 入口说明的路由判断句。

下面是 101 讲索引：

{index_path.read_text(encoding="utf-8")}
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
        f"# 自由的晶体 101 讲课程总览\n\n"
        f"- 模型：`{MODEL}`\n"
        f"- 生成时间：{datetime.now().isoformat(timespec='seconds')}\n"
        f"- Token 用量：`{usage}`\n\n"
        f"{content.rstrip()}\n",
        encoding="utf-8",
    )


def write_manifest(records: list[dict], index_path: Path | None = None) -> None:
    usage_totals: dict[str, int] = {}
    partition_counts: dict[str, int] = {name: 0 for name in PARTITIONS}
    for record in records:
        for key, value in record.get("usage", {}).items():
            if isinstance(value, int):
                usage_totals[key] = usage_totals.get(key, 0) + value

    if index_path and index_path.exists():
        text = index_path.read_text(encoding="utf-8")
        for line in text.splitlines():
            match = re.match(r"\| (.+?) \| (\d+) \|$", line)
            if match and match.group(1) in partition_counts:
                partition_counts[match.group(1)] = int(match.group(2))

    manifest = {
        "model": MODEL,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_root": str(SOURCE_ROOT),
        "output_dir": str(OUT_DIR),
        "video_count": len(records),
        "status_counts": {
            status: sum(1 for record in records if record["status"] == status)
            for status in sorted({record["status"] for record in records})
        },
        "usage_totals": usage_totals,
        "partition_counts": partition_counts,
        "index_path": str(index_path) if index_path else None,
        "records": records,
    }
    (OUT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main() -> None:
    load_env()
    records = run_videos()
    write_manifest(records)

    completed = sum(1 for record in records if record["status"] in {"done", "skipped"})
    if completed == 101:
        index_path, partition_counts = build_video_index(records)
        write_manifest(records, index_path=index_path)
        run_course_synthesis(index_path, partition_counts)
        write_manifest(records, index_path=index_path)


if __name__ == "__main__":
    main()
