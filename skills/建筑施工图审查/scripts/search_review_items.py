#!/usr/bin/env python3
"""Search the bundled architectural construction drawing review checklist."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CSV = SKILL_DIR / "references" / "review-items.csv"

KNOWN_TERMS = [
    "卫生间",
    "厨房",
    "洁具",
    "门洞",
    "门宽",
    "门窗",
    "入户门",
    "套内门",
    "无障碍",
    "疏散门",
    "楼梯",
    "大堂",
    "电梯",
    "走道",
    "平面",
    "立面",
    "大样",
    "节点",
    "尺寸",
    "标高",
    "坡度",
    "防水",
    "栏杆",
    "消防",
    "管井",
    "墙体",
    "窗",
    "门",
]


def load_records(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def query_terms(raw_terms: list[str]) -> list[str]:
    terms: list[str] = []
    for raw in raw_terms:
        for part in raw.replace("，", " ").replace(",", " ").split():
            part = part.strip()
            if part:
                terms.append(part)
            if any(alias in part for alias in ["厕所", "洗手间", "盥洗室"]):
                terms.append("卫生间")
            if "卫生间" in part and "门" in part:
                terms.extend(["卫生间", "门洞", "套内门"])
            if "门" in part and "尺寸" in part:
                terms.extend(["门洞", "门宽"])
            for known in KNOWN_TERMS:
                if known in part and known not in terms:
                    terms.append(known)
    return list(dict.fromkeys(terms))


def haystack(record: dict[str, str]) -> str:
    return " ".join(
        record.get(k, "")
        for k in [
            "category",
            "subcategory",
            "review_item",
            "design_unit_opinion",
            "branch_opinion",
            "headquarters_opinion",
            "reply",
        ]
    )


def score_record(record: dict[str, str], terms: list[str], require_all: bool) -> int:
    text = haystack(record)
    if require_all and any(term not in text for term in terms):
        return 0
    score = 0
    for term in terms:
        if term in record.get("review_item", ""):
            score += 6
        if term in record.get("subcategory", ""):
            score += 4
        if term in record.get("category", ""):
            score += 3
        if term in text:
            score += 1
    room_terms = {"卫生间", "厨房", "大堂", "电梯", "楼梯", "阳台", "露台"}
    requested_rooms = [term for term in terms if term in room_terms]
    if requested_rooms and not any(term in text for term in requested_rooms + ["厨卫"]):
        score -= 12
    return score


def print_record(record: dict[str, str]) -> None:
    score = record.get("score", "")
    source_row = record.get("source_row", "")
    category = record.get("category", "")
    subcategory = record.get("subcategory", "")
    item = record.get("review_item", "")
    print(f"R{source_row} [{category} / {subcategory}] {score}分: {item}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Search review items from the local architectural drawing review checklist."
    )
    parser.add_argument("terms", nargs="*", help="Search terms, e.g. 卫生间 门洞")
    parser.add_argument("--csv", default=str(DEFAULT_CSV), help="Path to review-items.csv")
    parser.add_argument("--category", help="Filter by category")
    parser.add_argument("--subcategory", help="Filter by subcategory")
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--all", action="store_true", help="Require every search term to match")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    parser.add_argument("--list-categories", action="store_true", help="List categories and stop")
    args = parser.parse_args()

    records = load_records(Path(args.csv))
    if args.list_categories:
        counts: dict[str, int] = {}
        for record in records:
            counts[record.get("category", "")] = counts.get(record.get("category", ""), 0) + 1
        for category, count in counts.items():
            print(f"{category}: {count}")
        return 0

    terms = query_terms(args.terms)
    ranked = []
    for record in records:
        if args.category and args.category not in record.get("category", ""):
            continue
        if args.subcategory and args.subcategory not in record.get("subcategory", ""):
            continue
        score = score_record(record, terms, args.all) if terms else 1
        if score:
            ranked.append((score, record))
    ranked.sort(key=lambda item: (-item[0], int(item[1].get("source_row") or 0)))
    selected = [record for _, record in ranked[: args.limit]]

    if args.json:
        print(json.dumps(selected, ensure_ascii=False, indent=2))
    else:
        for record in selected:
            print_record(record)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
