---
name: 建筑施工图审查
description: Review architectural construction drawings against the user's local 2020 建筑专业施工图审查要点 checklist. Use when Codex needs to inspect CAD/DWG/DXF/PDF architectural drawings, answer whether a design item such as 卫生间、门洞、门窗、楼梯、大堂、电梯、平面图、立面图、大样图 meets the local review checklist, or extract applicable review clauses from the bundled industry standard.
---

# 建筑施工图审查

## Overview

Use this skill to turn the bundled `2020版建筑专业施工图审查要点0111.xls` into practical drawing-review behavior. Treat the checklist as the user's local industry/group review basis, not as a national legal code unless another source confirms that status.

## Quick Start

1. Identify the design object and drawing evidence: room name, door/window tag, dimension text, sheet title, scale, screenshot, or CAD entities.
2. Search applicable clauses before judging:

```bash
python scripts/search_review_items.py 卫生间 门洞
python scripts/search_review_items.py --category 单体户内 卫生间
python scripts/search_review_items.py --list-categories
```

3. Read `references/key-clauses.md` for high-frequency clauses around 卫生间、门洞、门窗 and drawing expression.
4. Use `references/review-items.csv` or `references/review-items.json` for the full 388-row normalized checklist.

## CAD Review Workflow

When the user supplies a CAD file:

1. Do not modify the original CAD file. Copy it to a work directory before conversion or annotation.
2. Prefer file-driven inspection first: extract text, dimensions, layers, block names, and sheet titles from DWG/DXF when tools are available.
3. Use GUI screenshots only as visual evidence or when entity extraction is incomplete.
4. Preserve units. Most architectural drawing dimensions are in mm; confirm scale/title block when using measured geometry instead of dimension text.
5. Distinguish three evidence levels:
   - `confirmed`: clause and drawing evidence directly match.
   - `likely`: drawing text or visual evidence is clear but not fully cross-checked.
   - `needs manual confirmation`: missing tag, missing scale, incomplete conversion, ambiguous door/window identity, or conflicting table/elevation values.

## Reporting Format

For each checked item, report:

- **Conclusion**: pass / fail / likely pass / needs manual confirmation.
- **Drawing Evidence**: exact dimension text, door/window number, sheet title, screenshot path, or CAD extraction source.
- **Checklist Basis**: Excel row number, category/subcategory, and short clause text.
- **Reasoning**: one sentence comparing drawing value with the clause.

Example:

```text
结论：满足。
图纸证据：卫生间门宽标注 900mm。
审查依据：R182 [单体户内 / 套内门] 厨房、卫生间、工人房门洞宽度不小于 0.8m。
判断：900mm ≥ 800mm，所以按本审查要点满足门洞宽度要求。
```

## Bundled Resources

- `assets/source/2020版建筑专业施工图审查要点0111.xls`: source workbook supplied by the user.
- `references/review-items.csv`: normalized checklist with merged cells expanded.
- `references/review-items.json`: JSON version for programmatic filtering.
- `references/category-summary.json`: counts and score totals by category.
- `references/key-clauses.md`: short index of high-frequency clauses.
- `scripts/search_review_items.py`: keyword/category search over the normalized checklist.

## Guardrails

- Do not invent a clause. If no matching row exists, say the bundled checklist has no clear clause for that item.
- Do not treat old project comments in the Excel as universal requirements; use the `review_item` field as the primary clause.
- If a drawing table conflicts with a dimension on plan/elevation, report the conflict and ask which source should govern before editing CAD.
- When editing CAD, create a revised copy and describe exactly which entities or annotations changed.
