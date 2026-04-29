#!/usr/bin/env python3

from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import ImageStat
from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
ATOM_DIR = ROOT / "主题/自由的晶体/知识点"
ATTACHMENT_DIR = ROOT / "附件/自由的晶体案例截图"
REPORT_PATH = ROOT / "outputs/free_crystal_knowledge_network/case_screenshots.json"

# Run with the bundled workspace Python so `pypdf` and `Pillow` are available:
# /Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/extract_free_crystal_case_screenshots.py

MANUAL_OVERRIDES = {
    "一页一观点": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/05-1809779-PPT思维篇/pdfs/01-01-BV1iu411P74Z-【思维篇6】商业PPT的“道法术”.pdf",
        "page_number": 3,
        "reason": "自动候选页是空白编辑界面；改用讲清晰传达、页面目的和行动反应的原则页。",
    },
    "对齐": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/13-1809783-PPT技巧篇/pdfs/04-04-BV1KV4y1q7MS-【技巧篇2】PPT快捷键让你鼠标0移动完成PPT.pdf",
        "page_number": 3,
        "reason": "自动候选页是空白编辑界面；改用对齐快捷键和元素排列的操作示例页。",
    },
    "文字精简": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/15-1809787-PPT文字篇/pdfs/01-01-BV1Uu4y1B7Fc-【文字篇1】“断舍替”PPT文字精简思路.pdf",
        "page_number": 2,
        "reason": "自动候选页是占位符练习页；改用展示 PPT 文字本质和精简方法的讲解页。",
    },
    "断舍替": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/15-1809787-PPT文字篇/pdfs/01-01-BV1Uu4y1B7Fc-【文字篇1】“断舍替”PPT文字精简思路.pdf",
        "page_number": 2,
        "reason": "自动候选页是占位符练习页；改用展示删除、舍弃、替换方法的讲解页。",
    },
    "Think-cell": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/06-1809782-think-cell篇/pdfs/01-01-BV1PZyUYeEDG-【think-cell篇8】堆积柱状图可视化技巧.pdf",
        "page_number": 3,
        "reason": "复核发现自动候选页只是导入开场；改用实际商务图表操作页。",
    },
    "商务审美": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/05-1809779-PPT思维篇/pdfs/04-04-BV1P94y1B7N8-【思维篇3】那些看起来高级的PPT，只是你看起来.pdf",
        "page_number": 5,
        "reason": "复核发现自动候选页偏关系法则；改用高级感误区中的商务审美判断页。",
    },
    "图示": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/08-1809786-PPT图示篇/pdfs/01-01-BV1wk4y1w7uB-【图示篇2】PPT图示_模型の奥义—迄今含金量最高的一期.pdf",
        "page_number": 4,
        "reason": "复核发现自动候选页过淡且难读；改用图示类型分类更清楚的页。",
    },
    "并列图": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/08-1809786-PPT图示篇/pdfs/03-03-BV1WkmVYBEuJ-【PPT图示手册】之1.并列图.pdf",
        "page_number": 4,
        "reason": "复核发现自动候选页偏空白操作界面；改用已成型的并列结构示例页。",
    },
    "比较图": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/08-1809786-PPT图示篇/pdfs/04-04-BV1ZzmjYTEdH-【PPT图示手册】之2.比较图.pdf",
        "page_number": 4,
        "reason": "复核发现自动候选页是占位符 bad-good 空表格；改用已填充比较结构页。",
    },
    "阶梯图": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/08-1809786-PPT图示篇/pdfs/05-05-BV11CyJYnEvS-【PPT图示手册】之3.阶梯图.pdf",
        "page_number": 3,
        "reason": "复核发现自动候选页是系列目录；改用阶梯图讲解页。",
    },
    "流程图": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/08-1809786-PPT图示篇/pdfs/06-06-BV1cdyJYVELE-【PPT图示手册】之4.流程图.pdf",
        "page_number": 4,
        "reason": "复核发现自动候选页有大量占位符；改用输入-过程-输出图示页。",
    },
    "矩阵图": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/08-1809786-PPT图示篇/pdfs/09-09-BV1vuypY3Ein-【PPT图示手册】之7.矩阵图.pdf",
        "page_number": 3,
        "reason": "复核发现自动候选页是系列目录；改用程度/风险矩阵页。",
    },
    "视觉降噪": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/05-1809779-PPT思维篇/pdfs/02-02-BV1aN411B7yj-【思维篇5】商业PPT观点驱动思维(上)全网独家硬核PPT页面方法论.pdf",
        "page_number": 4,
        "reason": "复核发现自动候选页偏 AI 边界；改用观点驱动中删噪和信息筛选页。",
    },
    "杀手级页面": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/05-1809779-PPT思维篇/pdfs/02-02-BV1aN411B7yj-【思维篇5】商业PPT观点驱动思维(上)全网独家硬核PPT页面方法论.pdf",
        "page_number": 4,
        "reason": "原始杀手级页面视频截图为黑屏；复核后改用观点驱动中更接近杀手级页面判断的案例页。",
    },
    "知识复用": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/08-1809786-PPT图示篇/pdfs/01-01-BV1wk4y1w7uB-【图示篇2】PPT图示_模型の奥义—迄今含金量最高的一期.pdf",
        "page_number": 4,
        "reason": "复核发现自动候选页偏改变认知；改用图示类型库页说明资产沉淀和调用。",
    },
    "练习与反馈": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/09-1809775-PPT实战篇/pdfs/06-06-BV1ou4y1B73a-【实战篇6】鉴赏和优化一页经典商业PPT幻灯片.pdf",
        "page_number": 3,
        "reason": "复核发现自动候选页偏常识思维；改用经典商业 PPT 鉴赏和优化页。",
    },
    "数据故事": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/07-4177690-PPT图表篇/pdfs/11-11-BV1qhSwYPEV4-【PPT图表篇】4.3案例篇：望文生图3.pdf",
        "page_number": 4,
        "reason": "复核发现自动候选页只是文字原料；改用能看到图表化结果的页面。",
    },
    "望文生图": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/07-4177690-PPT图表篇/pdfs/09-09-BV1nPSAYrEhk-【PPT图表篇】4.1案例篇：望文生图1.pdf",
        "page_number": 3,
        "reason": "复核发现自动候选页只有文字原料；改用从文字转图形的结果页。",
    },
    "图表类型选择": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/07-4177690-PPT图表篇/pdfs/02-02-BV1ZjUHYHETD-【PPT图表篇】2.概述篇.pdf",
        "page_number": 4,
        "reason": "复核发现自动候选页是课程流程；改用图表类型概述页。",
    },
    "20分钟工作流": {
        "pdf": "outputs/elevenlabs/free-crystal-video-pdf-20260426/collections/09-1809775-PPT实战篇/pdfs/10-10-BV1YM4y1474t-【实战篇2】挑战二十分钟制作一页工作型PPT＃像咨询顾问一样画片子.pdf",
        "page_number": 5,
        "reason": "复核发现自动候选页偏中段诊断；改用更能体现限时交付结果的完成页。",
    },
}


def sanitize_file_name(name: str) -> str:
    return name.replace("/", "／").replace("\\", "／").replace(":", "：").strip()


def pdf_rels(markdown: str) -> list[str]:
    seen: set[str] = set()
    rels = []
    for match in re.finditer(r"PDF：`([^`]+)`", markdown):
        rel = match.group(1)
        if rel not in seen:
            seen.add(rel)
            rels.append(rel)
    return rels


def extract_section_bullets(markdown: str, heading: str) -> list[str]:
    match = re.search(rf"^## {re.escape(heading)}\n\n(.+?)(?=\n## |\Z)", markdown, flags=re.MULTILINE | re.DOTALL)
    if not match:
        return []
    return [line[2:].strip() for line in match.group(1).splitlines() if line.startswith("- ")]


def extract_definition(markdown: str) -> str:
    match = re.search(r"^## 精确定义\n\n(.+?)(?=\n## |\Z)", markdown, flags=re.MULTILINE | re.DOTALL)
    return " ".join(match.group(1).split()) if match else ""


def keyword_terms(title: str, markdown: str) -> list[str]:
    terms = [title]
    terms.extend(extract_section_bullets(markdown, "最小要素"))
    definition = extract_definition(markdown)
    for token in re.split(r"[，。；、：：“”（）\s]+", definition):
        token = token.strip()
        if len(token) >= 2:
            terms.append(token)
    seen: set[str] = set()
    unique = []
    for term in terms:
        if term and term not in seen:
            seen.add(term)
            unique.append(term)
    return unique


def title_from_markdown(markdown: str, fallback: str) -> str:
    match = re.search(r"^#\s+(.+)$", markdown, flags=re.MULTILINE)
    return match.group(1).strip() if match else fallback


def score_page(text: str, title: str, terms: list[str], page_index: int) -> int:
    text = text or ""
    score = 0
    if title in text:
        score += 80 + min(text.count(title), 8) * 12
    for term in terms:
        if term == title:
            continue
        hits = text.count(term)
        if hits:
            score += min(hits, 5) * (12 if len(term) <= 3 else 18)
    if page_index == 0:
        score -= 60
    if "Source:" in text or "Transcription ID" in text or "Generated" in text:
        score -= 80
    if page_index == 1:
        score -= 75
    score += min(len(text), 1200) // 120
    return score


def image_quality_score(image) -> tuple[int, float, float]:
    gray = image.convert("L").resize((96, 54))
    stat = ImageStat.Stat(gray)
    mean = float(stat.mean[0])
    stddev = float(stat.stddev[0])
    score = min(stddev * 4, 80)
    if stddev < 3:
        score -= 100
    elif stddev < 8:
        score -= 40
    if mean < 8 or mean > 250:
        score -= 30
    return int(round(score)), mean, stddev


def candidate_summary(candidate: dict) -> dict:
    return {
        "pdf": candidate["pdf"],
        "source_rank": candidate["source_rank"],
        "page_number": candidate["page_number"],
        "score": candidate["score"],
        "text_score": candidate["text_score"],
        "visual_score": candidate["visual_score"],
        "visual_mean": round(candidate["visual_mean"], 2),
        "visual_stddev": round(candidate["visual_stddev"], 2),
        "image_name": candidate["image_name"],
        "text_preview": candidate["text_preview"],
    }


def extract_candidates(pdf_path: Path, pdf_rel: str, source_rank: int, title: str, terms: list[str]) -> list[dict]:
    reader = PdfReader(str(pdf_path))
    candidates = []
    for page_index, page in enumerate(reader.pages):
        images = getattr(page, "images", [])
        if not images:
            continue
        image = images[0].image
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        text = page.extract_text() or ""
        text_score = score_page(text, title, terms, page_index)
        visual_score, visual_mean, visual_stddev = image_quality_score(image)
        # Text relevance and source order decide the match. Visual score mainly filters black or blank frames.
        combined_score = text_score * 3 + min(visual_score, 40) - source_rank * 400
        candidates.append({
            "score": combined_score,
            "text_score": text_score,
            "visual_score": visual_score,
            "visual_mean": visual_mean,
            "visual_stddev": visual_stddev,
            "pdf": pdf_rel,
            "source_rank": source_rank,
            "page_index": page_index,
            "page_number": page_index + 1,
            "image": image,
            "image_name": images[0].name,
            "text_preview": " ".join(text.split())[:240],
        })
    return candidates


def save_best_image(candidates: list[dict], output_path: Path) -> dict:
    if not candidates:
        return {"ok": False, "error": "no_images_in_candidate_pdfs"}
    usable_candidates = [candidate for candidate in candidates if candidate["visual_score"] >= -20]
    if usable_candidates:
        candidates = usable_candidates
    candidates.sort(key=lambda item: (item["score"], item["page_index"]), reverse=True)
    best = candidates[0]
    image = best["image"]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format="JPEG", quality=90, optimize=True)
    return {
        "ok": True,
        "score": best["score"],
        "text_score": best["text_score"],
        "visual_score": best["visual_score"],
        "visual_mean": round(best["visual_mean"], 2),
        "visual_stddev": round(best["visual_stddev"], 2),
        "pdf": best["pdf"],
        "source_rank": best["source_rank"],
        "page_index": best["page_index"],
        "page_number": best["page_number"],
        "image_name": best["image_name"],
        "width": image.width,
        "height": image.height,
        "text_preview": best["text_preview"],
        "candidate_count": len(candidates),
        "top_candidates": [candidate_summary(candidate) for candidate in candidates[:5]],
    }


def main() -> None:
    ATTACHMENT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    report = []
    for note_path in sorted(ATOM_DIR.glob("*.md")):
        markdown = note_path.read_text(encoding="utf-8")
        title = title_from_markdown(markdown, note_path.stem)
        terms = keyword_terms(title, markdown)
        candidates_pdf_rels = pdf_rels(markdown)
        output_rel = f"附件/自由的晶体案例截图/{sanitize_file_name(title)}.jpg"
        output_path = ROOT / output_rel

        item = {
            "title": title,
            "note": str(note_path.relative_to(ROOT)),
            "image": output_rel,
            "candidate_pdfs": candidates_pdf_rels,
        }
        if not candidates_pdf_rels:
            item.update({"ok": False, "error": "missing_pdf_reference"})
            report.append(item)
            continue

        try:
            override = MANUAL_OVERRIDES.get(title)
            missing = []
            if override:
                pdf_rel = override["pdf"]
                pdf_path = ROOT / pdf_rel
                if not pdf_path.exists():
                    item.update({"ok": False, "error": "manual_override_pdf_not_found"})
                    report.append(item)
                    continue
                source_rank = candidates_pdf_rels.index(pdf_rel) if pdf_rel in candidates_pdf_rels else -1
                override_candidates = [
                    candidate
                    for candidate in extract_candidates(pdf_path, pdf_rel, source_rank, title, terms)
                    if candidate["page_number"] == override["page_number"]
                ]
                item.update(save_best_image(override_candidates, output_path))
                item["manual_override"] = override["reason"]
            else:
                candidates = []
                for source_rank, pdf_rel in enumerate(candidates_pdf_rels[:8]):
                    pdf_path = ROOT / pdf_rel
                    if not pdf_path.exists():
                        missing.append(pdf_rel)
                        continue
                    candidates.extend(extract_candidates(pdf_path, pdf_rel, source_rank, title, terms))
                item.update(save_best_image(candidates, output_path))
            if missing:
                item["missing_pdfs"] = missing
            item["terms"] = terms[:12]
        except Exception as exc:  # noqa: BLE001
            item.update({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
        report.append(item)

    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    ok_count = sum(1 for item in report if item.get("ok"))
    print(f"Extracted {ok_count}/{len(report)} case screenshots.")
    print(f"Attachment dir: {ATTACHMENT_DIR}")
    print(f"Report: {REPORT_PATH}")
    failures = [item for item in report if not item.get("ok")]
    if failures:
        print("Failures:")
        for item in failures:
            print(f"- {item['title']}: {item.get('error')}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
