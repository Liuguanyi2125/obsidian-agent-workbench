#!/usr/bin/env python3
import json
import re
import argparse
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "ai-video-papers-20260430"
PDF_DIR = OUT / "pdfs"
RAW_DIR = OUT / "raw"
SELECT_LIMIT = 40

ARXIV_API = "https://export.arxiv.org/api/query"
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}

QUERIES = [
    ("recent_video_generation", 'all:"video generation" AND cat:cs.CV', 80),
    ("text_to_video", 'all:"text-to-video" AND cat:cs.CV', 70),
    ("image_to_video", 'all:"image-to-video" AND cat:cs.CV', 70),
    ("video_diffusion", 'all:"video diffusion" AND cat:cs.CV', 70),
    ("diffusion_transformer_video", 'all:"diffusion transformer" AND all:video AND cat:cs.CV', 70),
    ("video_editing_generation", 'all:"video editing" AND all:generation AND cat:cs.CV', 60),
    ("audio_video_generation", 'all:"audio-video generation" AND cat:cs.CV', 50),
    ("human_video_generation", 'all:"human video generation" AND cat:cs.CV', 50),
]

MANUAL_IDS = [
    "2604.07823",  # LPM 1.0 / Anuttacon
    "2604.14148",  # Seedance 2.0
    "2503.20314",  # Wan
    "2412.03603",  # HunyuanVideo
    "2410.13720",  # Movie Gen
    "2408.06072",  # CogVideoX
    "2412.07730",  # STIV
    "2503.07598",  # VACE
    "2504.13074",  # SkyReels-V2
    "2504.12626",  # FramePack
    "2505.13211",  # MAGI-1
    "2503.09642",  # Open-Sora 2.0
    "2412.00131",  # Open-Sora Plan
    "2412.20404",  # Open-Sora
]

MANUAL_FALLBACKS = {
    "2604.07823": {
        "arxiv_id": "2604.07823",
        "title": "LPM 1.0: Video-based Character Performance Model",
        "authors": [
            "Ailing Zeng",
            "Casper Yang",
            "Chauncey Ge",
            "Eddie Zhang",
            "Garvey Xu",
            "Gavin Lin",
            "Gilbert Gu",
            "Jeremy Pi",
            "Leo Li",
            "Mingyi Shi",
            "Shawn Wang",
            "Sheng Bi",
            "Steven Tang",
            "Thorn Hang",
            "Tobey Guo",
            "Vincent Li",
            "Xin Tong",
            "Yikang Li",
            "Yuchen Sun",
            "Yue Zhao",
            "Yuhan Lu",
            "Yuwei Li",
            "Zane Zhang",
            "Zeshi Yang",
            "Zi Ye",
        ],
        "published": "2026-04-09T05:26:09Z",
        "updated": "2026-04-14T22:09:01Z",
        "abstract": "Performance, the externalization of intent, emotion, and personality through visual, vocal, and temporal behavior, is what makes a character alive. Learning such performance from video is a promising alternative to traditional 3D pipelines. However, existing video models struggle to jointly achieve high expressiveness, real-time inference, and long-horizon identity stability, a tension we call the performance trilemma. Conversation is the most comprehensive performance scenario, as characters simultaneously speak, listen, react, and emote while maintaining identity over time. To address this, we present LPM 1.0 (Large Performance Model), focusing on single-person full-duplex audio-visual conversational performance. Concretely, we build a multimodal human-centric dataset through strict filtering, speaking-listening audio-video pairing, performance understanding, and identity-aware multi-reference extraction; train a 17B-parameter Diffusion Transformer (Base LPM) for highly controllable, identity-consistent performance through multimodal conditioning; and distill it into a causal streaming generator (Online LPM) for low-latency, infinite-length interaction. At inference, given a character image with identity-aware references, LPM 1.0 generates listening videos from user audio and speaking videos from synthesized audio, with text prompts for motion control, all at real-time speed with identity-stable, infinite-length generation. LPM 1.0 thus serves as a visual engine for conversational agents, live streaming characters, and game NPCs. To systematically evaluate this setting, we propose LPM-Bench, the first benchmark for interactive character performance. LPM 1.0 achieves state-of-the-art results across all evaluated dimensions while maintaining real-time inference.",
        "categories": ["cs.CV", "cs.AI", "cs.MM"],
        "primary_category": "cs.CV",
        "abs_url": "https://arxiv.org/abs/2604.07823",
        "pdf_url": "https://arxiv.org/pdf/2604.07823v2",
        "source_queries": ["manual_fallback"],
    }
}

POSITIVE = [
    "video generation",
    "text-to-video",
    "image-to-video",
    "video-to-video",
    "video diffusion",
    "diffusion transformer",
    "dit",
    "flow matching",
    "generative video",
    "large video generative",
    "audio-video generation",
    "synchronized audio",
    "video editing",
    "video creation",
    "controllable video",
    "long video",
    "multi-shot",
    "world model",
    "human animation",
    "motion control",
    "subject consistency",
    "personalized video",
    "reference",
]

NEGATIVE = [
    "classification",
    "segmentation",
    "detection",
    "recognition",
    "retrieval",
    "captioning",
    "vqa",
    "question answering",
    "compression",
    "super-resolution",
    "restoration",
    "deblurring",
    "inpainting benchmark",
    "tracking",
    "autonomous driving",
    "medical",
    "surveillance",
]

THEME_KEYWORDS = {
    "foundation_model": ["large video generative", "foundation", "scaling", "systematic framework", "open and advanced"],
    "text_to_video": ["text-to-video", "text to video", "t2v"],
    "image_to_video": ["image-to-video", "image to video", "i2v", "image conditioned"],
    "audio_video": ["audio-video", "synchronized audio", "audio visual", "audio-visual"],
    "editing_control": ["video editing", "editing", "controllable", "motion control", "trajectory", "compositing"],
    "long_video": ["long video", "long-form", "long-horizon", "autoregressive", "multi-shot"],
    "human_digital_human": ["human animation", "character", "portrait", "talking", "avatar", "identity"],
    "efficiency_open_source": ["efficient", "mobile", "open-source", "inference", "fast"],
}


def request_text(url: str, timeout: int = 45) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 ai-video-paper-crawler/20260430 (local research index)"
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def arxiv_query(name: str, query: str, max_results: int) -> list[dict]:
    params = {
        "search_query": query,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "start": "0",
        "max_results": str(max_results),
    }
    url = f"{ARXIV_API}?{urllib.parse.urlencode(params)}"
    raw = request_text(url)
    (RAW_DIR / f"{name}.xml").write_text(raw, encoding="utf-8")
    return parse_arxiv_feed(raw, source_query=name)


def arxiv_id_query(ids: list[str]) -> list[dict]:
    params = {"id_list": ",".join(ids), "max_results": str(len(ids))}
    url = f"{ARXIV_API}?{urllib.parse.urlencode(params)}"
    raw = request_text(url)
    (RAW_DIR / "manual_ids.xml").write_text(raw, encoding="utf-8")
    return parse_arxiv_feed(raw, source_query="manual_ids")


def parse_arxiv_feed(raw: str, source_query: str) -> list[dict]:
    root = ET.fromstring(raw)
    papers = []
    for entry in root.findall("atom:entry", NS):
        abs_url = entry.findtext("atom:id", default="", namespaces=NS).strip()
        arxiv_id = re.sub(r"v\d+$", "", abs_url.rsplit("/", 1)[-1])
        links = entry.findall("atom:link", NS)
        pdf_url = ""
        for link in links:
            if link.attrib.get("type") == "application/pdf":
                pdf_url = link.attrib.get("href", "")
        authors = [normalize_space(a.findtext("atom:name", default="", namespaces=NS)) for a in entry.findall("atom:author", NS)]
        categories = [c.attrib.get("term", "") for c in entry.findall("atom:category", NS)]
        primary = entry.find("arxiv:primary_category", NS)
        papers.append(
            {
                "arxiv_id": arxiv_id,
                "title": normalize_space(entry.findtext("atom:title", default="", namespaces=NS)),
                "authors": authors,
                "published": entry.findtext("atom:published", default="", namespaces=NS),
                "updated": entry.findtext("atom:updated", default="", namespaces=NS),
                "abstract": normalize_space(entry.findtext("atom:summary", default="", namespaces=NS)),
                "categories": categories,
                "primary_category": primary.attrib.get("term", "") if primary is not None else "",
                "abs_url": abs_url.replace("http://", "https://"),
                "pdf_url": pdf_url.replace("http://", "https://"),
                "source_queries": [source_query],
            }
        )
    return papers


def score_paper(paper: dict) -> tuple[int, list[str], list[str]]:
    text = f"{paper['title']} {paper['abstract']}".lower()
    score = 0
    positives = []
    negatives = []
    for kw in POSITIVE:
        if kw in text:
            positives.append(kw)
            score += 3
    for kw in NEGATIVE:
        if kw in text:
            negatives.append(kw)
            score -= 4
    year = int((paper.get("published") or "1900")[:4] or 1900)
    if year >= 2026:
        score += 8
    elif year == 2025:
        score += 5
    elif year == 2024:
        score += 2
    if paper["arxiv_id"].split("v")[0] in MANUAL_IDS:
        score += 12
    if "cs.CV" in paper.get("categories", []):
        score += 1
    return score, positives, negatives


def classify_themes(paper: dict) -> list[str]:
    text = f"{paper['title']} {paper['abstract']}".lower()
    themes = []
    for theme, kws in THEME_KEYWORDS.items():
        if any(kw in text for kw in kws):
            themes.append(theme)
    return themes or ["misc"]


def download_pdf(paper: dict) -> dict:
    pdf_url = paper.get("pdf_url")
    if not pdf_url:
        return {"arxiv_id": paper["arxiv_id"], "status": "no_pdf_url"}
    clean_id = paper["arxiv_id"].replace("/", "_")
    path = PDF_DIR / f"{clean_id}.pdf"
    if is_complete_pdf(path):
        return {"arxiv_id": paper["arxiv_id"], "status": "skipped", "path": str(path), "bytes": path.stat().st_size}
    try:
        req = urllib.request.Request(pdf_url, headers={"User-Agent": "Mozilla/5.0 ai-video-paper-crawler/20260430"})
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = resp.read()
        tmp = path.with_suffix(".pdf.part")
        tmp.write_bytes(data)
        if b"%%EOF" not in data[-4096:]:
            return {"arxiv_id": paper["arxiv_id"], "status": "failed", "error": "downloaded PDF missing EOF marker", "url": pdf_url, "bytes": len(data)}
        tmp.replace(path)
        return {"arxiv_id": paper["arxiv_id"], "status": "success", "path": str(path), "bytes": len(data)}
    except Exception as exc:
        return {"arxiv_id": paper["arxiv_id"], "status": "failed", "error": str(exc), "url": pdf_url}


def is_complete_pdf(path: Path) -> bool:
    if not path.exists() or path.stat().st_size <= 20_000:
        return False
    try:
        with path.open("rb") as fh:
            fh.seek(max(0, path.stat().st_size - 4096))
            tail = fh.read()
        return b"%%EOF" in tail
    except OSError:
        return False


def existing_pdf_status(paper: dict) -> dict:
    clean_id = paper["arxiv_id"].replace("/", "_")
    path = PDF_DIR / f"{clean_id}.pdf"
    if is_complete_pdf(path):
        return {"arxiv_id": paper["arxiv_id"], "status": "exists", "path": str(path), "bytes": path.stat().st_size}
    return {"arxiv_id": paper["arxiv_id"], "status": "missing", "url": paper.get("pdf_url", "")}


def short_authors(authors: list[str]) -> str:
    if not authors:
        return ""
    if len(authors) <= 3:
        return ", ".join(authors)
    return ", ".join(authors[:3]) + " et al."


def write_index(selected: list[dict], download_log: list[dict]) -> None:
    status_by_id = {item["arxiv_id"]: item for item in download_log}
    lines = [
        "# AI 生视频硬核论文索引（2026-04-30）",
        "",
        "本索引由本地脚本从 arXiv 公开 API 抓取并筛选，优先保留 2025-2026 年的视频生成、图生视频、视频编辑、长视频、音画同步、数字人和基础大模型论文。",
        "",
        "## Top 论文清单",
        "",
        "| # | 论文 | 年份 | 方向 | PDF | 关键词 |",
        "|---:|---|---:|---|---|---|",
    ]
    for idx, paper in enumerate(selected, 1):
        year = (paper.get("published") or "")[:4]
        themes = ", ".join(paper["themes"])
        dl = status_by_id.get(paper["arxiv_id"], {})
        pdf_cell = ""
        if dl.get("path"):
            pdf_cell = f"[PDF]({dl['path']})"
        elif paper.get("pdf_url"):
            pdf_cell = f"[arXiv PDF]({paper['pdf_url']})"
        kw = ", ".join(paper.get("positive_hits", [])[:5])
        title = paper["title"].replace("|", "\\|")
        lines.append(f"| {idx} | [{title}]({paper['abs_url']})<br>{short_authors(paper['authors'])} | {year} | {themes} | {pdf_cell} | {kw} |")
    lines += [
        "",
        "## 抓取说明",
        "",
        f"- 生成时间：{datetime.now().isoformat(timespec='seconds')}",
        f"- 抓取论文数：{len(selected)}",
        "- 排除倾向：纯视频理解、检测、分割、压缩、检索、医学等非生成主线论文。",
        "- 后续可重跑：`python3 scripts/crawl_ai_video_papers.py`。",
    ]
    (OUT / "paper-index.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_review(selected: list[dict]) -> None:
    buckets: dict[str, list[dict]] = {}
    for paper in selected:
        for theme in paper["themes"]:
            buckets.setdefault(theme, []).append(paper)

    theme_titles = {
        "foundation_model": "基础大模型与规模化训练",
        "text_to_video": "文生视频",
        "image_to_video": "图生视频与参考控制",
        "audio_video": "原生音画同步",
        "editing_control": "视频编辑与可控生成",
        "long_video": "长视频、多镜头与自回归生成",
        "human_digital_human": "数字人、角色和身份一致性",
        "efficiency_open_source": "开源、效率和端侧部署",
        "misc": "其他相关",
    }

    lines = [
        "# AI 生视频技术论文前沿综述（2026-04-30）",
        "",
        "## 结论先行",
        "",
        "- 2026 年的硬核方向已经从“短片段 T2V”转向“多模态参考 + 音画同步 + 可编辑 + 长时一致性”。",
        "- 真正值得深读的论文不是只展示好看样例，而是讲清楚数据管线、视频 VAE / tokenizer、DiT 或自回归架构、训练阶段、条件注入、评估基准和推理效率。",
        "- 对创作者最有用的技术概念是：条件生成、主体一致性、时序一致性、动作建模、参考图 / 参考视频控制、局部编辑、长镜头和多镜头规划。",
        "",
        "## 必读论文",
        "",
    ]

    must_read_ids = {"2604.07823", "2604.14148", "2503.20314", "2412.03603", "2410.13720", "2408.06072"}
    must = [p for p in selected if p["arxiv_id"].split("v")[0] in must_read_ids]
    for paper in must[:8]:
        lines += [
            f"### {paper['title']}",
            "",
            f"- 链接：{paper['abs_url']}",
            f"- 年份：{(paper.get('published') or '')[:4]}",
            f"- 方向：{', '.join(paper['themes'])}",
            f"- 为什么重要：{paper['abstract'][:360]}...",
            "",
        ]

    lines += ["## 按方向阅读", ""]
    for theme, title in theme_titles.items():
        papers = buckets.get(theme, [])
        if not papers:
            continue
        lines += [f"### {title}", ""]
        for paper in papers[:8]:
            lines.append(f"- [{paper['title']}]({paper['abs_url']})：{paper['abstract'][:220]}...")
        lines.append("")

    lines += [
        "## 读论文时要抽取的硬指标",
        "",
        "- 视频表示：用 3D VAE、tokenizer、latent patch，还是直接像素空间。",
        "- 主干架构：Diffusion Transformer、flow matching、自回归、混合结构。",
        "- 条件注入：文本、图片、视频、音频、mask、轨迹、深度、姿态如何进入模型。",
        "- 时序一致性：短片段、长片段、多镜头和视频延展怎么保证。",
        "- 训练数据：是否讲清楚视频过滤、caption、分辨率、时长、审美和安全过滤。",
        "- 评估：VBench、人工偏好、运动质量、主体一致性、指令遵循、音画同步。",
        "- 推理：显存、采样步数、并行策略、端侧 / 开源可用性。",
        "",
        "## 和创作工作流的映射",
        "",
        "- 文生视频基础：优先读条件生成、DiT / flow matching 和大规模 T2V 论文。",
        "- 图生视频：优先读 image-conditioned、reference-based、subject consistency。",
        "- 分镜和短片：优先读 long video、multi-shot、storyboard、autoregressive generation。",
        "- 视频编辑：优先读 mask、trajectory、instruction editing、video compositing。",
        "- 数字人：优先读 human animation、identity preserving、audio-driven talking head。",
    ]
    (OUT / "frontier-review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-downloads", type=int, default=24)
    parser.add_argument("--skip-download", action="store_true")
    parser.add_argument("--manual-only", action="store_true")
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    all_papers: dict[str, dict] = {}
    if not args.manual_only:
        for name, query, max_results in QUERIES:
            print(f"[query] {name}: {query}", flush=True)
            try:
                papers = arxiv_query(name, query, max_results)
            except Exception as exc:
                print(f"[warn] query failed {name}: {exc}")
                continue
            print(f"[query] {name}: {len(papers)} papers", flush=True)
            for paper in papers:
                key = paper["arxiv_id"].split("v")[0]
                if key in all_papers:
                    all_papers[key]["source_queries"].extend(paper["source_queries"])
                else:
                    all_papers[key] = paper
            time.sleep(3)

    existing_path = OUT / "papers.json"
    if existing_path.exists():
        try:
            for paper in json.loads(existing_path.read_text(encoding="utf-8")):
                key = re.sub(r"v\d+$", "", paper["arxiv_id"])
                all_papers.setdefault(key, paper)
        except Exception as exc:
            print(f"[warn] failed loading existing papers.json: {exc}", flush=True)

    try:
        print(f"[query] manual_ids: {', '.join(MANUAL_IDS)}", flush=True)
        for paper in arxiv_id_query(MANUAL_IDS):
            key = paper["arxiv_id"].split("v")[0]
            if key in all_papers:
                all_papers[key]["source_queries"].extend(paper["source_queries"])
            else:
                all_papers[key] = paper
    except Exception as exc:
        print(f"[warn] manual id query failed: {exc}")
        for key, paper in MANUAL_FALLBACKS.items():
            if key not in all_papers:
                all_papers[key] = paper

    scored = []
    for paper in all_papers.values():
        score, positive_hits, negative_hits = score_paper(paper)
        paper["score"] = score
        paper["positive_hits"] = positive_hits
        paper["negative_hits"] = negative_hits
        paper["themes"] = classify_themes(paper)
        if score >= 9 and positive_hits:
            scored.append(paper)

    scored.sort(key=lambda p: (p["score"], p.get("published", "")), reverse=True)
    selected = scored[:SELECT_LIMIT]

    (OUT / "papers.json").write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8")
    write_review(selected)

    download_log = [existing_pdf_status(paper) for paper in selected]
    if not args.skip_download and args.max_downloads > 0:
        download_log = []
        for paper in selected[: args.max_downloads]:
            print(f"[pdf] {paper['arxiv_id']} {paper['title'][:72]}", flush=True)
            download_log.append(download_pdf(paper))
            time.sleep(2)
        for paper in selected[args.max_downloads :]:
            download_log.append(existing_pdf_status(paper))

    (OUT / "download-log.json").write_text(json.dumps(download_log, ensure_ascii=False, indent=2), encoding="utf-8")
    write_index(selected, download_log)
    print(json.dumps({"total_seen": len(all_papers), "selected": len(selected), "downloaded_attempts": len([d for d in download_log if d.get("status") in {"success", "skipped", "exists"}]), "output": str(OUT)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
