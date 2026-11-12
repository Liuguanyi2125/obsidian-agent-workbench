#!/usr/bin/env python3
"""Check that the report text and the Word financial appendix tables project the current Excel model.

用户反馈 10-10（正文资本金净利润率 6.08%，模型 5.66%）、12-D29（Word 附表漏了营业收入、期末回收行）、
12-D31、21：正文、Word 附表和工作簿不同源。本脚本按清单（manifest）读取 DOCX 与 XLSX 的缓存值
（工作簿须已在 Excel/WPS 完全重算并保存），逐项比对：

- INDICATOR_PROJECTION_MISMATCH：正文或 Word 表格里写的指标数，按其显示位数不是模型当前值的取整；
- DISPLAY_ROUNDING_CROSSES_THRESHOLD：取整后跨过判据（如 DSCR 0.996 写成 1.00，判据 1.00）；
- INDICATOR_NOT_IN_DOCX：清单标为 required 的指标在 DOCX 里找不到；
- APPENDIX_TABLE_NOT_FOUND：找不到表题对应的 Word 附表；
- APPENDIX_ROW_MISSING：工作簿该表的行（默认：带序号的行）在 Word 附表里没有；
- APPENDIX_COLUMN_COUNT_MISMATCH：Word 附表的数字列数既不等于计算期年数，也不等于“合计 + 计算期”；
- APPENDIX_VALUE_MISMATCH：Word 附表的数按显示位数不是工作簿当前值的取整；
- APPENDIX_IDENTITY_BROKEN：Word 附表内“现金流入 − 现金流出 = 净现金流量”等勾稽按表内数字不成立；
- NO_DEBT_FIELD_PRESENT：清单声明无借款（financing_debt=false）时，DOCX 里仍出现借款、偿债类字段。

Manifest（JSON，schema BEIMING_FIN_PROJECTION_V1；相对路径按 manifest 所在目录解析）::

    {
      "schema": "BEIMING_FIN_PROJECTION_V1",
      "docx": "报告.docx",
      "workbook": "财务模型.xlsx",
      "years": 12,                                   # 或 {"sheet": "基础数据表", "cell": "C5"}
      "summary": {"sheet": "13-财务评价指标汇总表"},   # 可选：指标汇总表各行自动成为指标
      "indicators": [
        {"name": "项目资本金净利润率", "aliases": ["资本金净利润率"], "cell": {"sheet": "13-财务评价指标汇总表", "cell": "D12"},
         "percent": true, "required": true, "thresholds": [1.0]}
      ],
      "appendix_tables": [
        {"title": "项目投资现金流量表", "sheet": "9-投资现金流量表", "header_row": 3,
         "label_col": "B", "serial_col": "A", "total_col": "C", "first_year_col": "D",
         "rows": "numbered",                          # 或标签列表
         "identities": [{"plus": ["现金流入"], "minus": ["现金流出"], "equals": "所得税前净现金流量"}]}
      ],
      "financing_debt": true
    }

PASS 只说明清单内的指标和附表与当前工作簿一致；清单必须覆盖正文引用的全部关键指标和全部财务附表。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = 'BEIMING_FIN_PROJECTION_V1'
VALIDATOR = 'validate_finance_projection'
VERSION = '1.0.0'
NUMBER_RE = re.compile(r'[（(]?[-−–]?\d[\d,，]*(?:\.\d+)?[)）]?\s*%?')
DASHES = {'', '—', '–', '-', '－', '──', '/', '—　'}
SENTENCE_STOP = re.compile(r'[。；;\n]')
NO_DEBT_TERMS = ('偿债备付率', '利息备付率', '借款还本付息', '建设期利息', '贷款利率', '借款偿还期', '长期借款', '银行贷款')
DEBT_INDICATOR_TOKENS = ('偿债备付率', '利息备付率', 'DSCR', 'ICR')


def norm(text: Any) -> str:
    text = str(text or '')
    text = text.replace('(', '（').replace(')', '）').replace(',', '，')
    return re.sub(r'\s+', '', text)


def strip_serial(text: str) -> str:
    return re.sub(r'^(?:[0-9]+(?:\.[0-9]+)*|[一二三四五六七八九十]+、|[（(][0-9一二三四五六七八九十]+[)）])\s*', '', text)


def parse_number(text: str) -> tuple[float, int, bool] | None:
    """'1,078.75' -> (1078.75, 2, False); '20.97%' -> (20.97, 2, True); dashes -> (0, 0, False)."""
    raw = str(text or '').strip()
    if raw in DASHES:
        return 0.0, 0, False
    m = re.fullmatch(r'([（(])?\s*([-−–])?\s*(\d[\d,，]*)(?:\.(\d+))?\s*([)）])?\s*(%?)', raw)
    if not m:
        return None
    digits = m.group(3).replace(',', '').replace('，', '')
    decimals = m.group(4) or ''
    value = float(f'{digits}.{decimals}' if decimals else digits)
    if m.group(2) or (m.group(1) and m.group(5)):
        value = -value
    return value, len(decimals), bool(m.group(6))


def shown_as(value: float, shown: float, decimals: int) -> bool:
    """True if `shown` is a correct rounding of `value` at `decimals` places."""
    return abs(value - shown) <= 0.5 * 10 ** (-decimals) + 1e-9


def column_index(letters: str) -> int:
    n = 0
    for ch in letters.strip().upper():
        n = n * 26 + ord(ch) - 64
    return n


# ---------------------------------------------------------------- docx reading

def docx_blocks(path: Path) -> list[tuple[str, Any]]:
    """Body paragraphs and tables in order: ('p', text) / ('t', [[cell text, ...], ...])."""
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(str(path))
    out: list[tuple[str, Any]] = []
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit('}', 1)[-1]
        if tag == 'p':
            out.append(('p', Paragraph(child, document).text))
        elif tag == 'tbl':
            table = Table(child, document)
            rows = []
            for row in table.rows:
                cells, last = [], None
                for cell in row.cells:  # merged cells repeat; keep each grid cell once
                    if cell._tc is last:
                        continue
                    last = cell._tc
                    cells.append(cell.text.strip())
                rows.append(cells)
            out.append(('t', rows))
    return out


def tables_with_title(blocks: list[tuple[str, Any]], title: str) -> list[list[list[str]]]:
    key = norm(title)
    found = []
    for i, (kind, body) in enumerate(blocks):
        if kind != 't':
            continue
        near = []
        j = i - 1
        while j >= 0 and len(near) < 2 and blocks[j][0] == 'p':
            if blocks[j][1].strip():
                near.append(norm(blocks[j][1]))
            j -= 1
        first_row = norm(''.join(body[0])) if body else ''
        if any(key in t for t in near) or key in first_row:
            found.append(body)
    return found


# ---------------------------------------------------------------- workbook reading

def cell_value(wb, ref: dict) -> Any:
    return wb[ref['sheet']][ref['cell']].value


def summary_indicators(wbv, spec: dict) -> list[dict]:
    ws = wbv[spec['sheet']]
    label_c = column_index(spec.get('label_col', 'B'))
    unit_c = column_index(spec.get('unit_col', 'C'))
    value_c = column_index(spec.get('value_col', 'D'))
    crit_c = column_index(spec.get('criterion_col', 'E'))
    items = []
    for r in range(int(spec.get('first_row', 3)), ws.max_row + 1):
        name = ws.cell(r, label_c).value
        value = ws.cell(r, value_c).value
        if not isinstance(name, str) or not isinstance(value, (int, float)) or isinstance(value, bool):
            continue
        thresholds = []
        crit = ws.cell(r, crit_c).value
        if isinstance(crit, (int, float)) and not isinstance(crit, bool):
            thresholds.append(float(crit))
        if any(t in name for t in DEBT_INDICATOR_TOKENS):
            thresholds.append(1.0)
        items.append({'name': name.strip(), 'value': float(value), 'percent': ws.cell(r, unit_c).value == '%',
                      'thresholds': thresholds, 'cell': f'{ws.title}!{ws.cell(r, value_c).coordinate}', 'auto': True})
    return items


def aliases_for(items: list[dict]) -> None:
    """Full label, label without a leading 项目/项目投资, and those without brackets — dropping any that collide."""
    candidates: dict[int, set[str]] = {}
    for i, item in enumerate(items):
        names = {norm(item['name'])} | {norm(a) for a in item.get('aliases', [])}
        for base in list(names):
            for prefix in ('项目投资', '项目'):
                if base.startswith(prefix) and len(base) > len(prefix) + 3:
                    names.add(base[len(prefix):])
        for base in list(names):
            bare = re.sub(r'（[^）]*）', '', base)
            if len(bare) >= 4:
                names.add(bare)
        candidates[i] = names
    owners: dict[str, set[int]] = {}
    for i, names in candidates.items():
        for n in names:
            owners.setdefault(n, set()).add(i)
    for i, item in enumerate(items):
        explicit = {norm(item['name'])} | {norm(a) for a in item.get('aliases', [])}
        keep = {n for n in candidates[i] if owners[n] == {i} or n in explicit}
        item['_aliases'] = sorted(keep, key=len, reverse=True)


def mentions(blocks, item: dict) -> list[tuple[str, str]]:
    """(where, number text) for every place the DOCX states this indicator."""
    hits = []
    for kind, body in blocks:
        if kind == 'p':
            text = norm(body)
            for alias in item['_aliases']:  # longest first; stop at the first alias the paragraph uses
                if alias not in text:
                    continue
                start = 0
                while (k := text.find(alias, start)) >= 0:
                    tail = SENTENCE_STOP.split(text[k + len(alias):k + len(alias) + 40])[0]
                    tail = re.sub(r'^（[^）]*）', '', tail)
                    m = NUMBER_RE.search(tail)
                    if m and m.start() <= 12:
                        hits.append(('正文', m.group(0)))
                    start = k + len(alias)
                break
        else:
            for row in body:
                cells = [norm(c) for c in row]
                for idx, cell in enumerate(cells):
                    if strip_serial(cell) in item['_aliases'] or cell in item['_aliases']:
                        nums = [row[j] for j in range(idx + 1, len(row)) if parse_number(row[j]) and row[j].strip() not in DASHES]
                        if nums:
                            hits.append(('表格', nums[0]))
                        break
    return hits


def check_indicators(blocks, items: list[dict], issues: list[dict]) -> list[dict]:
    aliases_for(items)
    results = []
    for item in items:
        value = item['value']
        hits = mentions(blocks, item)
        if not hits:
            if item.get('required'):
                issues.append({'code': 'INDICATOR_NOT_IN_DOCX', 'indicator': item['name'], 'cell': item.get('cell')})
            results.append({'name': item['name'], 'status': 'NOT_FOUND'})
            continue
        bad = []
        for where, text in hits:
            parsed = parse_number(text.strip())
            if not parsed:
                continue
            shown, decimals, has_pct = parsed
            scales = [100.0] if item.get('percent') and has_pct else [100.0, 1.0] if item.get('percent') else [1.0]
            scale = next((k for k in scales if shown_as(value * k, shown, decimals)), None)
            if scale is None:
                bad.append({'where': where, 'docx': text.strip(), 'model': round(value * scales[0], 6)})
                continue
            target = value * scale
            for threshold in item.get('thresholds') or []:
                t = threshold * scale
                if (shown >= t) != (target >= t) or (shown <= t) != (target <= t):
                    issues.append({'code': 'DISPLAY_ROUNDING_CROSSES_THRESHOLD', 'indicator': item['name'], 'where': where,
                                   'docx': text.strip(), 'model': round(target, 6), 'threshold': t,
                                   'hint': '是否达标按未取整值判断，显示位数要足以看出未达标（如 DSCR 写三位小数）'})
        if bad:
            issues.append({'code': 'INDICATOR_PROJECTION_MISMATCH', 'indicator': item['name'], 'cell': item.get('cell'),
                           'mismatches': bad[:5]})
        results.append({'name': item['name'], 'status': 'FAIL' if bad else 'PASS', 'mentions': len(hits)})
    return results


def check_appendix(blocks, wbv, spec: dict, years: int, issues: list[dict]) -> dict:
    title = spec['title']
    tables = tables_with_title(blocks, title)
    if not tables:
        issues.append({'code': 'APPENDIX_TABLE_NOT_FOUND', 'title': title})
        return {'title': title, 'status': 'FAIL'}
    doc_rows = [row for table in tables for row in table]
    ws = wbv[spec['sheet']]
    label_c = column_index(spec.get('label_col', 'B'))
    serial_c = column_index(spec['serial_col']) if spec.get('serial_col') else None
    total_c = column_index(spec['total_col']) if spec.get('total_col') else None
    first_c = column_index(spec.get('first_year_col', 'D'))
    header_row = int(spec.get('header_row', 3))
    wanted = spec.get('rows', 'numbered')
    model_rows: dict[str, list[float | None]] = {}
    for r in range(header_row + 1, ws.max_row + 1):
        name = ws.cell(r, label_c).value
        if not isinstance(name, str) or not name.strip():
            continue
        serial = ws.cell(r, serial_c).value if serial_c else None
        if wanted == 'numbered' and (serial is None or str(serial).strip() == ''):
            continue
        if isinstance(wanted, list) and norm(name) not in {norm(x) for x in wanted}:
            continue
        values = [ws.cell(r, first_c + k).value for k in range(years)]
        if not any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values):
            continue
        total = ws.cell(r, total_c).value if total_c else None
        model_rows[norm(strip_serial(name.strip()))] = [total if isinstance(total, (int, float)) else None] + \
            [float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0 for v in values]
    found: dict[str, list[tuple[float, int]]] = {}
    for row in doc_rows:
        cells = [norm(c) for c in row]
        for idx, cell in enumerate(cells):
            key = strip_serial(cell)
            if key in model_rows and key not in found:
                nums = []
                for raw in row[idx + 1:]:
                    parsed = parse_number(raw)
                    if parsed is None:
                        nums = None
                        break
                    nums.append((parsed[0], parsed[1]))
                if nums is not None:
                    found[key] = nums
                break
    missing = [k for k in model_rows if k not in found]
    if missing:
        issues.append({'code': 'APPENDIX_ROW_MISSING', 'title': title, 'rows': missing})
    value_bad, count_bad = [], []
    for key, nums in found.items():
        model = model_rows[key]
        if len(nums) == years + 1 and model[0] is not None:
            pairs = list(zip(['合计'] + list(range(1, years + 1)), model, nums))
        elif len(nums) == years:
            pairs = list(zip(range(1, years + 1), model[1:], nums))
        else:
            count_bad.append({'row': key, 'docx_numbers': len(nums), 'expected': [years, years + 1]})
            continue
        for period, m, (shown, decimals) in pairs:
            if m is not None and not shown_as(m, shown, decimals):
                value_bad.append({'row': key, 'period': period, 'docx': shown, 'model': round(m, 4)})
    if count_bad:
        issues.append({'code': 'APPENDIX_COLUMN_COUNT_MISMATCH', 'title': title, 'rows': count_bad[:5],
                       'hint': '附表只列实际计算期年份（可加合计列），计算期外的空列要隐藏'})
    if value_bad:
        issues.append({'code': 'APPENDIX_VALUE_MISMATCH', 'title': title, 'count': len(value_bad), 'first': value_bad[:6]})
    for ident in spec.get('identities') or []:
        names = [norm(x) for x in ident.get('plus', []) + ident.get('minus', []) + [ident['equals']]]
        if not all(n in found for n in names) or len({len(found[n]) for n in names}) != 1:
            continue
        broken = []
        for k in range(len(found[names[-1]])):
            plus = sum(found[norm(x)][k][0] for x in ident.get('plus', []))
            minus = sum(found[norm(x)][k][0] for x in ident.get('minus', []))
            eq, dec = found[norm(ident['equals'])][k]
            slack = sum(0.5 * 10 ** (-found[n][k][1]) for n in names) + 1e-9
            if abs(plus - minus - eq) > slack:
                broken.append({'column': k + 1, 'plus_minus': round(plus - minus, 4), 'equals': eq})
        if broken:
            issues.append({'code': 'APPENDIX_IDENTITY_BROKEN', 'title': title, 'identity': ident, 'columns': broken[:6]})
    status = 'FAIL' if missing or value_bad or count_bad else 'PASS'
    return {'title': title, 'status': status, 'rows_checked': len(found), 'rows_required': len(model_rows)}


def validate(manifest: dict, base: Path) -> dict:
    from openpyxl import load_workbook

    issues: list[dict] = []
    if manifest.get('schema') != SCHEMA:
        issues.append({'code': 'SCHEMA_MISMATCH', 'expected': SCHEMA, 'actual': manifest.get('schema')})

    def resolve(name: str) -> Path:
        path = Path(name or '').expanduser()
        return path if path.is_absolute() else base / path

    docx_path, wb_path = resolve(manifest.get('docx', '')), resolve(manifest.get('workbook', ''))
    for which, path in (('docx', docx_path), ('workbook', wb_path)):
        if not path.is_file():
            issues.append({'code': 'FILE_MISSING', 'which': which, 'path': str(path)})
    report: dict[str, Any] = {'validator': VALIDATOR, 'version': VERSION, 'rules': ['FS-R23', 'BM-R13', 'FM 第八节']}
    if issues:
        return {**report, 'status': 'FAIL', 'issues': issues}
    wbv = load_workbook(wb_path, data_only=True)
    years = manifest.get('years')
    if isinstance(years, dict):
        years = cell_value(wbv, years)
    years = int(years or 0)
    blocks = docx_blocks(docx_path)
    items: list[dict] = []
    if manifest.get('summary'):
        items += summary_indicators(wbv, manifest['summary'])
    for spec in manifest.get('indicators') or []:
        value = cell_value(wbv, spec['cell'])
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            issues.append({'code': 'MODEL_VALUE_MISSING', 'indicator': spec.get('name'), 'cell': spec['cell'],
                           'hint': '工作簿须在 Excel/WPS 完全重算并保存'})
            continue
        items = [i for i in items if norm(i['name']) != norm(spec['name'])]
        items.append({**spec, 'value': float(value), 'cell': f"{spec['cell']['sheet']}!{spec['cell']['cell']}"})
    if manifest.get('financing_debt') is False:
        items = [i for i in items if not any(t in i['name'] for t in DEBT_INDICATOR_TOKENS)]
        hits = []
        for kind, body in blocks:
            texts = [body] if kind == 'p' else [c for row in body for c in row]
            for text in texts:
                hits += [t for t in NO_DEBT_TERMS if t in text]
        if hits:
            issues.append({'code': 'NO_DEBT_FIELD_PRESENT', 'terms': sorted(set(hits)), 'count': len(hits),
                           'hint': '无借款方案：正文、表格和附件删去借款、偿债类字段与整行，资金筹措只写自筹'})
    indicator_results = check_indicators(blocks, items, issues)
    appendix_results = []
    if manifest.get('appendix_tables'):
        if years < 1:
            issues.append({'code': 'YEARS_MISSING', 'hint': 'years 写计算期年数或指向计算期单元格'})
        else:
            appendix_results = [check_appendix(blocks, wbv, spec, years, issues) for spec in manifest['appendix_tables']]
    return {**report, 'status': 'FAIL' if issues else 'PASS', 'docx': str(docx_path), 'workbook': str(wb_path),
            'years': years, 'indicators': indicator_results, 'appendix_tables': appendix_results, 'issues': issues,
            'note': 'PASS 只证明清单内的指标和附表与当前工作簿一致；清单须覆盖正文引用的关键指标和全部财务附表。'}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--out-json', type=Path, help='also write the JSON report here')
    args = parser.parse_args(argv)
    path = args.manifest.expanduser().resolve()
    report = validate(json.loads(path.read_text(encoding='utf-8')), path.parent)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_json:
        args.out_json.write_text(text + '\n', encoding='utf-8')
    print(text)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
