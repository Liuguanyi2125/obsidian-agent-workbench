#!/usr/bin/env python3
"""Safely turn user-provided WeChat screenshots/text into AI-ready files.

This tool deliberately avoids WeChat databases, process memory, signatures,
MCP servers, and message sending. It only reads files, screenshots, or the
clipboard content that the user explicitly provides.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


TOOL_DIR = Path(__file__).resolve().parent
WORK_ROOT = TOOL_DIR.parents[1]
DEFAULT_OUT_ROOT = WORK_ROOT / "outputs" / "wechat-safe-extract"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".heic", ".tif", ".tiff", ".webp"}
SAFETY_BOUNDARY = [
    "no-wechat-network",
    "no-wechat-database",
    "no-process-memory-scan",
    "no-client-resign",
    "no-personal-wechat-mcp",
    "no-send-message",
    "user-visible-data-only",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Safely extract user-provided WeChat screenshots/text into AI-ready Markdown and JSON.",
    )
    parser.add_argument("--out-root", default=str(DEFAULT_OUT_ROOT), help="Output root directory.")
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--chat-name", default="", help="Chat/group name for metadata.")
    common.add_argument("--note", default="", help="Optional note saved into manifest.")

    p_clipboard = sub.add_parser("clipboard", parents=[common], help="Read text from macOS clipboard via pbpaste.")
    p_clipboard.add_argument("--source-label", default="clipboard", help="Source label.")

    p_images = sub.add_parser("images", parents=[common], help="OCR image files or directories.")
    p_images.add_argument("paths", nargs="+", help="Image paths or directories containing images.")

    p_screenshot = sub.add_parser("screenshot", parents=[common], help="Interactively select a screenshot region, then OCR it.")
    p_screenshot.add_argument("--filename", default="manual-screenshot.png", help="Screenshot filename inside the run directory.")

    p_text = sub.add_parser("text", parents=[common], help="Read one or more text files.")
    p_text.add_argument("paths", nargs="+", help="Text files.")

    sub.add_parser("self-check", help="Print safety boundary and dependency status.")
    return parser.parse_args()


def run_dir(out_root: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = Path(out_root).expanduser().resolve() / stamp
    path.mkdir(parents=True, exist_ok=False)
    return path


def natural_key(path: Path) -> list[Any]:
    parts = re.split(r"(\d+)", path.name)
    return [int(p) if p.isdigit() else p.lower() for p in parts]


def collect_images(paths: list[str]) -> list[Path]:
    images: list[Path] = []
    for raw in paths:
        path = Path(raw).expanduser().resolve()
        if path.is_dir():
            images.extend(p for p in path.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
        elif path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
            images.append(path)
        else:
            raise SystemExit(f"Not an image file or directory: {raw}")
    return sorted(dict.fromkeys(images), key=natural_key)


def pbpaste() -> str:
    if not shutil.which("pbpaste"):
        raise SystemExit("pbpaste not found; clipboard mode is macOS-only.")
    result = subprocess.run(["pbpaste"], check=True, text=True, capture_output=True)
    return result.stdout


def compile_ocr_helper() -> Path:
    swift_file = TOOL_DIR / "vision_ocr.swift"
    if not swift_file.exists():
        raise SystemExit(f"Missing OCR helper: {swift_file}")
    swiftc = shutil.which("swiftc") or shutil.which("xcrun")
    if not swiftc:
        raise SystemExit("swiftc/xcrun not found; image OCR needs macOS Command Line Tools.")
    build_dir = TOOL_DIR / ".build"
    build_dir.mkdir(exist_ok=True)
    binary = build_dir / "vision_ocr"
    if binary.exists() and binary.stat().st_mtime >= swift_file.stat().st_mtime:
        return binary
    if Path(swiftc).name == "xcrun":
        cmd = ["xcrun", "swiftc", str(swift_file), "-o", str(binary)]
    else:
        cmd = [swiftc, str(swift_file), "-o", str(binary)]
    subprocess.run(cmd, check=True)
    return binary


def ocr_images(images: list[Path], run_path: Path) -> tuple[str, list[dict[str, Any]]]:
    if not images:
        raise SystemExit("No images found.")
    helper = compile_ocr_helper()
    result = subprocess.run([str(helper), *map(str, images)], check=True, text=True, capture_output=True)
    raw_jsonl = run_path / "raw_ocr.jsonl"
    raw_jsonl.write_text(result.stdout, encoding="utf-8")
    sections: list[str] = []
    records: list[dict[str, Any]] = []
    for image_index, line in enumerate(result.stdout.splitlines(), start=1):
        if not line.strip():
            continue
        payload = json.loads(line)
        image = payload.get("image", "")
        ocr_lines = payload.get("lines", [])
        sections.append(f"## Image {image_index}: {image}")
        for line_index, item in enumerate(ocr_lines, start=1):
            text = normalize_line(item.get("text", ""))
            if not text:
                continue
            sections.append(text)
            records.append({
                "index": len(records) + 1,
                "source": image,
                "source_type": "image_ocr",
                "line_in_source": line_index,
                "text": text,
                "confidence": item.get("confidence"),
                "kind": classify_line(text),
            })
        sections.append("")
    return "\n".join(sections).strip() + "\n", records


def normalize_line(value: str) -> str:
    value = value.replace("\u3000", " ")
    value = re.sub(r"[ \t]+", " ", value)
    return value.strip()


def normalize_text(value: str) -> str:
    lines = [normalize_line(line) for line in value.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    compact: list[str] = []
    previous_blank = False
    for line in lines:
        blank = not line
        if blank and previous_blank:
            continue
        compact.append(line)
        previous_blank = blank
    return "\n".join(compact).strip() + "\n"


TIME_RE = re.compile(r"^(?:\d{1,2}:\d{2}|今天\s*\d{1,2}:\d{2}|昨天\s*\d{1,2}:\d{2}|\d{4}[/-]\d{1,2}[/-]\d{1,2})$")


def classify_line(text: str) -> str:
    if TIME_RE.match(text):
        return "time"
    if len(text) <= 12 and not re.search(r"[，。！？,.!?]", text):
        return "possible_sender_or_short_line"
    return "content"


def records_from_text(text: str, source_label: str) -> list[dict[str, Any]]:
    records = []
    for line_index, line in enumerate(normalize_text(text).splitlines(), start=1):
        if not line:
            continue
        records.append({
            "index": len(records) + 1,
            "source": source_label,
            "source_type": "text",
            "line_in_source": line_index,
            "text": line,
            "kind": classify_line(line),
        })
    return records


def write_outputs(
    run_path: Path,
    *,
    chat_name: str,
    note: str,
    source_mode: str,
    raw_text: str,
    records: list[dict[str, Any]],
    sources: list[str],
) -> None:
    (run_path / "raw_text.txt").write_text(raw_text, encoding="utf-8")
    (run_path / "messages.json").write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "tool": "tools/wechat-safe-extract/safe_wechat_extract.py",
        "chatName": chat_name,
        "note": note,
        "sourceMode": source_mode,
        "sources": sources,
        "recordCount": len(records),
        "safetyBoundary": SAFETY_BOUNDARY,
    }
    (run_path / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = [
        "# 微信聊天安全提取包",
        "",
        f"- chatName: {chat_name or '(未填写)'}",
        f"- sourceMode: {source_mode}",
        f"- generatedAt: {manifest['generatedAt']}",
        f"- recordCount: {len(records)}",
        "",
        "## 安全边界",
        "",
        "- 本工具只处理用户手动提供的截图、剪贴板或文本文件。",
        "- 不连接微信服务器，不读取微信数据库，不扫描微信进程内存。",
        "- 不重签名微信，不注册个人微信 MCP，不发送消息。",
        "",
        "## AI 分析提示",
        "",
        "请基于下面的原始提取文本分析。OCR 可能有错字；如果判断涉及关键事实，请优先保留不确定性。",
        "",
        "## 原始提取文本",
        "",
        "```text",
        raw_text.rstrip(),
        "```",
        "",
    ]
    (run_path / "chat_for_ai.md").write_text("\n".join(md), encoding="utf-8")
    print(f"wrote: {run_path}")
    print(f"- {run_path / 'chat_for_ai.md'}")
    print(f"- {run_path / 'messages.json'}")


def handle_clipboard(args: argparse.Namespace) -> None:
    text = pbpaste()
    if not text.strip():
        raise SystemExit("Clipboard is empty.")
    path = run_dir(args.out_root)
    normalized = normalize_text(text)
    records = records_from_text(normalized, args.source_label)
    write_outputs(path, chat_name=args.chat_name, note=args.note, source_mode="clipboard", raw_text=normalized, records=records, sources=[args.source_label])


def handle_text(args: argparse.Namespace) -> None:
    texts = []
    sources = []
    for raw in args.paths:
        path = Path(raw).expanduser().resolve()
        texts.append(f"## File: {path}\n{path.read_text(encoding='utf-8', errors='replace')}")
        sources.append(str(path))
    raw_text = normalize_text("\n\n".join(texts))
    records = records_from_text(raw_text, "text_files")
    path = run_dir(args.out_root)
    write_outputs(path, chat_name=args.chat_name, note=args.note, source_mode="text", raw_text=raw_text, records=records, sources=sources)


def handle_images(args: argparse.Namespace) -> None:
    path = run_dir(args.out_root)
    images = collect_images(args.paths)
    raw_text, records = ocr_images(images, path)
    write_outputs(path, chat_name=args.chat_name, note=args.note, source_mode="image_ocr", raw_text=raw_text, records=records, sources=[str(p) for p in images])


def handle_screenshot(args: argparse.Namespace) -> None:
    if not shutil.which("screencapture"):
        raise SystemExit("screencapture not found; screenshot mode is macOS-only.")
    path = run_dir(args.out_root)
    shot_path = path / args.filename
    print("Use the crosshair to manually select the WeChat chat area. Press Esc to cancel.")
    subprocess.run(["screencapture", "-i", str(shot_path)], check=True)
    if not shot_path.exists():
        raise SystemExit("Screenshot was not created.")
    raw_text, records = ocr_images([shot_path], path)
    write_outputs(path, chat_name=args.chat_name, note=args.note, source_mode="manual_screenshot_ocr", raw_text=raw_text, records=records, sources=[str(shot_path)])


def handle_self_check() -> None:
    checks = {
        "python": sys.version.split()[0],
        "swiftc_or_xcrun": bool(shutil.which("swiftc") or shutil.which("xcrun")),
        "pbpaste": bool(shutil.which("pbpaste")),
        "screencapture": bool(shutil.which("screencapture")),
        "safetyBoundary": SAFETY_BOUNDARY,
        "doesNotUse": [
            "WeChat database path",
            "process memory scanning",
            "codesign",
            "MCP registration",
            "message sending",
            "network calls",
        ],
    }
    print(json.dumps(checks, ensure_ascii=False, indent=2))


def main() -> None:
    args = parse_args()
    if args.command == "clipboard":
        handle_clipboard(args)
    elif args.command == "images":
        handle_images(args)
    elif args.command == "screenshot":
        handle_screenshot(args)
    elif args.command == "text":
        handle_text(args)
    elif args.command == "self-check":
        handle_self_check()
    else:
        raise SystemExit(f"Unknown command: {args.command}")


if __name__ == "__main__":
    main()
