#!/usr/bin/env python3
"""Extract recent human/assistant text from Claude Code session JSONL files.

Output is a Markdown digest (one section per session) meant to be read by an
agent looking for open commitments. Tool calls, tool results, thinking blocks,
sub-agent sidechains and injected reminders are dropped; long messages are
truncated; strings that look like credentials or ID numbers are masked.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)
MASKS = [
    (re.compile(r"\b\d{17}[\dXx]\b"), "[证件号已隐去]"),
    (re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "[手机号已隐去]"),
    (re.compile(r"\b(?:sk|pk|ghp|gho|xox[abp])[-_][A-Za-z0-9_\-]{16,}"), "[密钥已隐去]"),
    (re.compile(r"(?<![/\w])[A-Za-z0-9+]{40,}={0,2}"), "[长串已隐去]"),
]


def clean(text: str, limit: int) -> str:
    text = REMINDER.sub("", text).strip()
    for pattern, replacement in MASKS:
        text = pattern.sub(replacement, text)
    if len(text) > limit:
        text = text[:limit] + f" …（截断，原长 {len(text)} 字）"
    return text


def message_text(message: object) -> str:
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        return "\n".join(part for part in parts if part)
    return ""


def read_session(path: Path, since: datetime, limit: int, agent_limit: int) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if '"type":"user"' not in line and '"type":"assistant"' not in line \
                    and '"type": "user"' not in line and '"type": "assistant"' not in line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            role = row.get("type")
            if role not in ("user", "assistant") or row.get("isSidechain"):
                continue
            stamp = row.get("timestamp", "")
            try:
                when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            except ValueError:
                continue
            if when < since:
                continue
            text = clean(message_text(row.get("message")), limit if role == "user" else agent_limit)
            if not text:
                continue
            local = when.astimezone().strftime("%Y-%m-%d %H:%M")
            rows.append((local, "用户" if role == "user" else "Agent", text))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dirs", nargs="+", required=True, help="聊天记录目录，递归查找 *.jsonl")
    parser.add_argument("--days", type=int, default=7, help="只看最近几天，默认 7")
    parser.add_argument("--out", required=True, help="输出 Markdown 路径")
    parser.add_argument("--max-chars", type=int, default=1200, help="用户单条消息保留字数")
    parser.add_argument("--agent-max-chars", type=int, default=300, help="Agent 单条消息保留字数")
    parser.add_argument("--exclude-session", default="", help="要跳过的会话 ID（通常是当前会话）")
    args = parser.parse_args()

    if args.days < 1:
        print("错误：--days 必须大于等于 1", file=sys.stderr)
        return 2

    roots = [Path(item).expanduser() for item in args.dirs]
    missing = [str(root) for root in roots if not root.is_dir()]
    if missing:
        print("错误：目录不存在：" + "、".join(missing), file=sys.stderr)
        return 2

    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    cutoff = time.time() - args.days * 86400
    files = sorted(
        {
            path
            for root in roots
            for path in root.rglob("*.jsonl")
            if path.stat().st_mtime >= cutoff and "subagents" not in path.parts
        },
        key=lambda path: path.stat().st_mtime,
    )

    sections: list[str] = []
    total = 0
    for path in files:
        if args.exclude_session and path.stem == args.exclude_session:
            continue
        rows = read_session(path, since, args.max_chars, args.agent_max_chars)
        if not any(role == "用户" for _, role, _ in rows):
            continue
        total += len(rows)
        body = "\n\n".join(f"**{role} {stamp}**\n{text}" for stamp, role, text in rows)
        sections.append(f"## 会话 {path.stem}\n\n来源：{path}\n\n{body}")

    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    header = (
        f"# 最近 {args.days} 天聊天摘录\n\n"
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}；"
        f"会话 {len(sections)} 个，消息 {total} 条。\n"
    )
    out.write_text(header + "\n" + "\n\n---\n\n".join(sections) + "\n", encoding="utf-8")
    print(f"已写入 {out}：会话 {len(sections)} 个，消息 {total} 条，扫描文件 {len(files)} 个")
    return 0


if __name__ == "__main__":
    sys.exit(main())
