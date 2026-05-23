#!/usr/bin/env python3
from __future__ import annotations

import base64
import json
import os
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
VIDEO_PATH = Path(
    "/private/var/folders/xd/t8_v7r3n33l60l4lhdst1qh80000gn/T/TemporaryItems/"
    "com.apple.Photos.NSItemProvider/"
    "uuid=D4EF6F91-A66C-4928-A317-A0BAF8782999&code=001&library=1&type=3&mode=1&loc=true&cap=true.mp4/"
    "1779294209QDwater.mp4"
)
OUT_DIR = ROOT / "outputs/qwen/video-vba-workflow-20260521"
MODEL = "qwen3.6-plus"
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"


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


def video_data_url(path: Path) -> str:
    return "data:video/mp4;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def request_qwen(messages: list[dict], *, timeout: int = 600) -> dict:
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise RuntimeError("DASHSCOPE_API_KEY is missing")

    payload = {
        "model": MODEL,
        "messages": messages,
        "enable_thinking": False,
        "temperature": 0.15,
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
                raise RuntimeError(f"HTTP {exc.code}: {body[:1600]}") from exc
        except Exception:
            if attempt == 3:
                raise
        time.sleep(8 * attempt)

    raise RuntimeError("unreachable")


def workflow_prompt() -> str:
    return """你是一个严谨的 Office 自动化和 VBA 工作流分析师。请直接理解这段视频，不要泛泛而谈。

任务：还原视频中演示的工作流，并判断它如何用 VBA 宏实现。

请只输出 Markdown，结构必须包含：

## 视频工作流还原
按时间顺序列出视频里发生了什么。尽量写清楚软件界面、按钮、菜单、输入内容、输出结果、页面变化和关键视觉证据。如果画面看不清，请明确说“画面证据不足”，不要编造。

## 工作流目标
用 2-4 句话说明这个工作流想解决什么问题。

## 可被 VBA 自动化的步骤
用表格列出：步骤、Office 对象、可用 API / 方法、实现难度、备注。

## 不适合纯 VBA 的步骤
列出需要 AI API、OCR、外部程序、截图识别、浏览器自动化或人工确认的部分，并说明替代方案。

## VBA 实现架构
给出模块拆分，例如入口宏、数据读取、对象定位、版式生成、图片处理、导出、错误处理。

## 关键对象模型映射
如果是 PowerPoint，请映射 Presentation、Slide、Shape、TextFrame、Table、Chart、Selection 等对象。
如果是 Excel，请映射 Workbook、Worksheet、Range、ListObject、ChartObject、PivotTable 等对象。
如果视频涉及多个 Office 软件，请分别说明。

## VBA 伪代码
给出接近可运行的 VBA 骨架代码，重点体现主流程和关键 API，不要只写自然语言。

## 参数清单
列出实现前需要用户提供或从视频中提取的参数。

## 风险与验证
列出实现风险、兼容性问题和如何验证宏是否复现了视频工作流。
"""


def main() -> None:
    load_env()
    if not VIDEO_PATH.exists():
        raise FileNotFoundError(VIDEO_PATH)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "video_url",
                    "video_url": {"url": video_data_url(VIDEO_PATH)},
                    "fps": 2,
                },
                {"type": "text", "text": workflow_prompt()},
            ],
        }
    ]

    print(f"[qwen] model={MODEL} video={VIDEO_PATH.name} size={VIDEO_PATH.stat().st_size}", flush=True)
    started = time.time()
    response = request_qwen(messages)
    seconds = round(time.time() - started, 2)
    content = response["choices"][0]["message"]["content"]
    usage = response.get("usage", {})

    (OUT_DIR / "qwen-response.json").write_text(
        json.dumps(response, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (OUT_DIR / "理解结果.qwen.md").write_text(
        f"# 视频工作流 VBA 实现理解\n\n"
        f"- 模型：`{MODEL}`\n"
        f"- 生成时间：{datetime.now().isoformat(timespec='seconds')}\n"
        f"- 视频：`{VIDEO_PATH}`\n"
        f"- 服务端抽帧：`video_url`，`fps=2`\n"
        f"- 耗时：{seconds} 秒\n"
        f"- Token 用量：`{usage}`\n\n"
        f"{content.rstrip()}\n",
        encoding="utf-8",
    )
    print(f"[done] seconds={seconds} usage={usage}", flush=True)
    print(OUT_DIR / "理解结果.qwen.md", flush=True)


if __name__ == "__main__":
    main()
