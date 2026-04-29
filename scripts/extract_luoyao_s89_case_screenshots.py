#!/usr/bin/env python3

from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import ImageStat
from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
ATOM_DIR = ROOT / "主题/罗耀S89版式设计原理/知识点"
ATTACHMENT_DIR = ROOT / "附件/罗耀S89案例截图"
REPORT_PATH = ROOT / "outputs/luoyao_s89_knowledge_network/case_screenshots.json"

# Run with the bundled workspace Python so `pypdf` and `Pillow` are available:
# /Users/fangyuan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/extract_luoyao_s89_case_screenshots.py

MANUAL_OVERRIDES = {
    "字体对比": {
        "pdf": "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/pdfs/26-S89-26.字体对比.pdf",
        "page_number": 3,
        "reason": "Agent Team 复核发现自动页讲无衬线字体特征，不是字体对比；改用字号/字体层级对比页。",
    },
    "视觉张力": {
        "pdf": "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/pdfs/33-S89-33.吸引力.pdf",
        "page_number": 4,
        "reason": "Agent Team 复核发现自动页只是尺寸对比；改用吸引力课程中的动势案例页。",
    },
    "视觉形式": {
        "pdf": "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/pdfs/01-S89-01.版式设计知识树.pdf",
        "page_number": 2,
        "reason": "Agent Team 复核发现自动页只讲色彩识别；改用明确列出视觉形式分支的知识树页。",
    },
    "过渡期": {
        "pdf": "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/pdfs/01-S89-01.版式设计知识树.pdf",
        "page_number": 5,
        "reason": "Agent Team 复核发现自动页仍偏视觉期；改用讲三个知识分支融合的过渡期页。",
    },
    "设计法则": {
        "pdf": "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/pdfs/05-S89-05.视觉动线原理.pdf",
        "page_number": 5,
        "reason": "Agent Team 复核发现自动页是纯文字总结；改用实际版面动线调整案例页。",
    },
    "重复与构成": {
        "pdf": "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/pdfs/06-S89-06.重复与构成.pdf",
        "page_number": 5,
        "reason": "Agent Team 复核发现自动页偏完形心理学概念；改用位置重复案例页。",
    },
    "色彩可访问性": {
        "pdf": "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/pdfs/45-S89-45.如何运用色盲模式.pdf",
        "page_number": 6,
        "reason": "Agent Team 复核发现自动页偏后果说明；改用色盲模式下颜色混淆示例页。",
    },
    "形式美与功能美": {
        "pdf": "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/pdfs/02-S89-02.信息的传达.pdf",
        "page_number": 2,
        "reason": "Agent Team 复核发现自动页只覆盖形式美；改用信息传达页补足功能美维度。",
    },
    "色彩基本原理": {
        "pdf": "outputs/elevenlabs/luoyao-s89-video-pdf-20260427/pdfs/43-S89-43.色彩的视觉识别.pdf",
        "page_number": 5,
        "reason": "Agent Team 复核发现自动页只讲物理色源；改用色相对比和强调色识别页。",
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
        output_rel = f"附件/罗耀S89案例截图/{sanitize_file_name(title)}.jpg"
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
            missing = []
            override = MANUAL_OVERRIDES.get(title)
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
