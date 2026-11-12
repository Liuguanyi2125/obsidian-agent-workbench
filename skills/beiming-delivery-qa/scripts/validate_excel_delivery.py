#!/usr/bin/env python3
"""Pre-delivery check for any Excel workbook handed to a client (user report 2026-10-17).

A generated investment-estimate sheet showed #VALUE! everywhere because amount
columns held the text placeholder "—" and totals used "+". The workbook had
never been recalculated, so the generator never saw the error. This gate checks:

- FORMULA_CACHE_MISSING: formulas without a saved result (not recalculated in Excel/WPS);
- FORMULA_ERROR_CACHE: saved results that are Excel errors (#VALUE!, #REF!, #DIV/0! ...);
- TEXT_IN_ARITHMETIC: + - * / ^ applied to a cell that holds text such as "—", "-", "待定";
- TEXT_PLACEHOLDER_IN_NUMBER_COLUMN: dash-like text typed into a column that otherwise holds numbers;
- FORMULA_CACHE_STALE: a pure link (=D51, ='表'!C9) or a plain SUM/MIN/MAX/AVERAGE over one range whose saved
  result differs from the saved values it points at — the workbook was edited or imported after the last full
  recalculation (cases 12-D16, 12-D30). Formulas with arithmetic are not re-evaluated (no formula engine).

With ``--client`` (the client-facing view, cases 03-21, 06-09, 12-D05/D07/D08) it also checks:

- PRINT_AREA_MISSING: a visible sheet has no print area (also on its own with ``--require-print-area``);
- CLIENT_BORDER_MISSING: a cell inside a table block lacks a solid border on some edge (full grid required);
- CLIENT_SERIAL_COLUMN_MISSING: a table's first column header is not 序号.

Dashes for zero amounts belong in the number format (e.g. #,##0.00;-#,##0.00;"—"),
not in the cell value.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

EXCEL_ERRORS = {'#NULL!', '#DIV/0!', '#VALUE!', '#REF!', '#NAME?', '#NUM!', '#N/A', '#SPILL!', '#CALC!',
                '#GETTING_DATA', '#FIELD!', '#BLOCKED!', '#CONNECT!', '#UNKNOWN!', '#BUSY!', '#DATA!'}
PLACEHOLDER_RE = re.compile(r'^\s*(?:[—–\-－─/／]+|待定|待测算|待补|暂无|无|N/?A|n/?a|TBD)\s*$')
NUMERIC_TEXT_RE = re.compile(r'^\s*[+-]?[\d,]*\.?\d+(?:[eE][+-]?\d+)?%?\s*$')
# A single-cell reference, optionally sheet-qualified, not part of a range.
REF_RE = re.compile(r"(?:(?P<sheet>'[^']+'|[^\s'!=(),+\-*/^&<>:]+)!)?\$?(?P<col>[A-Z]{1,3})\$?(?P<row>\d+)(?![\d(:])")
OPS = set('+-*/^')
NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip_strings(formula: str) -> str:
    return re.sub(r'"[^"]*"', lambda m: ' ' * len(m.group(0)), formula)


def arithmetic_refs(formula: str) -> list[tuple[str | None, str]]:
    """References that sit directly next to an arithmetic operator."""
    body = strip_strings(formula.lstrip('='))
    refs = []
    for match in REF_RE.finditer(body):
        start, end = match.span()
        if start > 0 and body[start - 1] == ':' or end < len(body) and body[end] == ':':
            continue
        before = body[:start].rstrip()
        after = body[end:].lstrip()
        if (before and before[-1] in OPS) or (after and after[0] in OPS):
            sheet = match.group('sheet')
            if sheet:
                sheet = sheet.strip("'")
            refs.append((sheet, f"{match.group('col')}{match.group('row')}"))
    return refs


def is_bad_text(value) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text or text.startswith('='):
        return False
    return not NUMERIC_TEXT_RE.match(text.replace(',', ''))


def scan_cache(path: Path) -> tuple[list[str], list[str]]:
    """Cached error results, and formula cells without a saved result (an empty value only counts for string results)."""
    errors, missing = [], []
    with zipfile.ZipFile(path) as z:
        workbook = ET.fromstring(z.read('xl/workbook.xml'))
        rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        targets = {r.get('Id'): r.get('Target') for r in rels}
        rid = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
        for sheet in workbook.findall('.//s:sheet', NS):
            target = targets.get(sheet.get(rid), '')
            part = target.lstrip('/') if target.startswith('/') else 'xl/' + target
            if part not in z.namelist():
                continue
            root = ET.fromstring(z.read(part))
            for cell in root.findall('.//s:c', NS):
                value = cell.find('s:v', NS)
                empty = value is None or (not (value.text or '').strip() and cell.get('t') not in ('str', 'inlineStr'))
                if cell.find('s:f', NS) is not None and empty:
                    missing.append(f"{sheet.get('name')}!{cell.get('r')}")
                    continue
                text = (value.text or '').strip() if value is not None else ''
                if cell.get('t') == 'e' or text.upper() in EXCEL_ERRORS:
                    errors.append(f"{sheet.get('name')}!{cell.get('r')}={text}")
    return errors, missing


LINK_RE = re.compile(r"^=\s*(?:(?P<sheet>'[^']+'|[^\s'!=(),+\-*/^&<>:]+)!)?\$?(?P<col>[A-Z]{1,3})\$?(?P<row>\d+)\s*$")
AGG_RE = re.compile(r"^=\s*(?P<fn>SUM|MIN|MAX|AVERAGE)\(\s*(?:(?P<sheet>'[^']+'|[^\s'!=(),+\-*/^&<>:]+)!)?"
                    r"\$?(?P<c1>[A-Z]{1,3})\$?(?P<r1>\d+):\$?(?P<c2>[A-Z]{1,3})\$?(?P<r2>\d+)\s*\)\s*$", re.I)
SOLID_BORDERS = {'thin', 'medium', 'thick', 'double'}


def _num(value):
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def stale_links(wbf, wbv) -> list[str]:
    """Pure links and single-range aggregates whose cached result disagrees with the cached inputs."""
    from openpyxl.utils import column_index_from_string
    stale = []
    for ws in wbf.worksheets:
        wv = wbv[ws.title]
        for row in ws.iter_rows():
            for cell in row:
                f = cell.value
                if not (isinstance(f, str) and f.startswith('=')):
                    continue
                cached = _num(wv[cell.coordinate].value)
                if cached is None:
                    continue
                m = LINK_RE.match(f)
                if m:
                    sheet = (m.group('sheet') or ws.title).strip("'")
                    if sheet not in wbv.sheetnames:
                        continue
                    target = wbv[sheet][f"{m.group('col')}{m.group('row')}"].value
                    expect = _num(target) if target is not None else 0.0
                    if expect is None:
                        continue
                else:
                    m = AGG_RE.match(f)
                    if not m:
                        continue
                    sheet = (m.group('sheet') or ws.title).strip("'")
                    if sheet not in wbv.sheetnames:
                        continue
                    tv = wbv[sheet]
                    c1, c2 = sorted((column_index_from_string(m.group('c1')), column_index_from_string(m.group('c2'))))
                    r1, r2 = sorted((int(m.group('r1')), int(m.group('r2'))))
                    if (r2 - r1 + 1) * (c2 - c1 + 1) > 5000:
                        continue
                    nums = [_num(tv.cell(r, c).value) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
                    nums = [x for x in nums if x is not None]
                    fn = m.group('fn').upper()
                    if fn == 'SUM':
                        expect = sum(nums)
                    elif not nums:
                        continue
                    else:
                        expect = {'MIN': min, 'MAX': max}.get(fn, lambda v: sum(v) / len(v))(nums)
                if abs(cached - expect) > max(1e-6, 1e-9 * abs(expect)):
                    stale.append(f'{ws.title}!{cell.coordinate} 缓存 {cached:g}，引用值 {expect:g}')
    return stale


def missing_print_areas(wbf) -> list[str]:
    return [ws.title for ws in wbf.worksheets if ws.sheet_state == 'visible' and not ws.print_area]


def _table_blocks(ws) -> list[tuple[int, int, int, int]]:
    """Contiguous runs of rows holding >= 2 filled cells: (r1, r2, c1, c2).

    A title or note that is one (possibly merged) cell is not a table row; merged areas widen the column span."""
    real: dict[int, set[int]] = {}
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is not None and str(cell.value).strip() != '':
                real.setdefault(cell.row, set()).add(cell.column)
    filled = {r: set(cols) for r, cols in real.items()}
    for rng in ws.merged_cells.ranges:
        if ws.cell(rng.min_row, rng.min_col).value not in (None, ''):
            for r in range(rng.min_row, rng.max_row + 1):
                filled.setdefault(r, set()).update(range(rng.min_col, rng.max_col + 1))
    rows = sorted(r for r, cols in real.items() if len(cols) >= 2)
    blocks, run = [], []
    for r in rows:
        if run and r != run[-1] + 1:
            blocks.append(run)
            run = []
        run.append(r)
    if run:
        blocks.append(run)
    out = []
    for run in blocks:
        cols = set().union(*(filled[r] for r in run))
        out.append((run[0], run[-1], min(cols), max(cols)))
    return out


def client_layout_issues(wbf) -> tuple[list[str], list[str]]:
    """Missing solid borders inside table blocks, and tables whose first header cell is not 序号."""
    borders, serial = [], []
    for ws in wbf.worksheets:
        if ws.sheet_state != 'visible':
            continue
        merged = list(ws.merged_cells.ranges)

        def inside_merge(r, c, side):
            dr, dc = {'left': (0, -1), 'right': (0, 1), 'top': (-1, 0), 'bottom': (1, 0)}[side]
            return any(rng.min_row <= r <= rng.max_row and rng.min_col <= c <= rng.max_col and
                       rng.min_row <= r + dr <= rng.max_row and rng.min_col <= c + dc <= rng.max_col for rng in merged)

        def edge(r, c, side):
            own = getattr(ws.cell(r, c).border, side).style
            dr, dc, other = {'left': (0, -1, 'right'), 'right': (0, 1, 'left'), 'top': (-1, 0, 'bottom'), 'bottom': (1, 0, 'top')}[side]
            nb = getattr(ws.cell(r + dr, c + dc).border, other).style if r + dr >= 1 and c + dc >= 1 else None
            return own in SOLID_BORDERS or nb in SOLID_BORDERS

        for r1, r2, c1, c2 in _table_blocks(ws):
            bad = 0
            first = None
            for r in range(r1, r2 + 1):
                for c in range(c1, c2 + 1):
                    for side in ('left', 'right', 'top', 'bottom'):
                        if inside_merge(r, c, side):
                            continue
                        if not edge(r, c, side):
                            bad += 1
                            first = first or ws.cell(r, c).coordinate
                            break
            if bad:
                borders.append(f'{ws.title}!{ws.cell(r1, c1).coordinate}:{ws.cell(r2, c2).coordinate} 有 {bad} 格缺实线边框（首个 {first}）')
            if r2 - r1 >= 2:
                head = str(ws.cell(r1, c1).value or '').replace(' ', '')
                if head != '序号':
                    serial.append(f'{ws.title}!{ws.cell(r1, c1).coordinate}="{head[:12]}"')
    return borders, serial


def validate(path: Path, client: bool = False, require_print_area: bool = False) -> dict:
    from openpyxl import load_workbook

    wbf = load_workbook(path, data_only=False)
    wbv = load_workbook(path, data_only=True)
    findings: list[dict] = []
    formula_cells = 0
    text_arith: list[str] = []
    placeholders: list[str] = []
    for ws in wbf.worksheets:
        wv = wbv[ws.title]
        column_numeric: dict[int, int] = {}
        column_dash: dict[int, list[str]] = {}
        for row in ws.iter_rows():
            for cell in row:
                value = cell.value
                if isinstance(value, str) and value.startswith('='):
                    formula_cells += 1
                    cached = wv[cell.coordinate].value
                    if isinstance(cached, (int, float)):
                        column_numeric[cell.column] = column_numeric.get(cell.column, 0) + 1
                    for sheet, ref in arithmetic_refs(value):
                        target_ws = wbf[sheet] if sheet and sheet in wbf.sheetnames else ws if not sheet else None
                        if target_ws is None:
                            continue
                        target = target_ws[ref].value
                        target_cached = wbv[target_ws.title][ref].value
                        if is_bad_text(target) or (isinstance(target, str) and target.startswith('=') and is_bad_text(target_cached)):
                            text_arith.append(f'{ws.title}!{cell.coordinate} 引用 {target_ws.title}!{ref}="{target_cached if target_cached is not None else target}"')
                elif isinstance(value, (int, float)) and not isinstance(value, bool):
                    column_numeric[cell.column] = column_numeric.get(cell.column, 0) + 1
                elif isinstance(value, str) and PLACEHOLDER_RE.match(value):
                    column_dash.setdefault(cell.column, []).append(f'{ws.title}!{cell.coordinate}="{value.strip()}"')
        for column, cells in column_dash.items():
            if column_numeric.get(column, 0) >= 2:
                placeholders.extend(cells)
    errors, missing = scan_cache(path)
    if missing:
        findings.append({'code': 'FORMULA_CACHE_MISSING', 'count': len(missing), 'examples': missing[:6],
                         'detail': '公式没有保存计算结果，交付前须在 Excel 或 WPS 中完全重算并保存'})
    if errors:
        findings.append({'code': 'FORMULA_ERROR_CACHE', 'count': len(errors), 'examples': errors[:8],
                         'detail': '单元格的计算结果是错误值'})
    if text_arith:
        findings.append({'code': 'TEXT_IN_ARITHMETIC', 'count': len(text_arith), 'examples': text_arith[:8],
                         'detail': '加减乘除引用了文字单元格，Excel 会返回 #VALUE!；金额为零填 0，用数字格式显示“—”，合计用 SUM'})
    if placeholders:
        findings.append({'code': 'TEXT_PLACEHOLDER_IN_NUMBER_COLUMN', 'count': len(placeholders), 'examples': placeholders[:8],
                         'detail': '数字列里填了文字占位（如“—”）；改填 0 或留空，并用数字格式 #,##0.00;-#,##0.00;"—" 显示'})
    stale = stale_links(wbf, wbv)
    if stale:
        findings.append({'code': 'FORMULA_CACHE_STALE', 'count': len(stale), 'examples': stale[:8],
                         'detail': '公式缓存与它引用的单元格当前缓存不一致：改动或导入后没有完全重算；在 Excel/WPS 完全重算并保存后再交付'})
    if client or require_print_area:
        no_area = missing_print_areas(wbf)
        if no_area:
            findings.append({'code': 'PRINT_AREA_MISSING', 'count': len(no_area), 'examples': no_area[:8],
                             'detail': '可见工作表没有设置打印区域；再次导出后要复查'})
    if client:
        borders, serial = client_layout_issues(wbf)
        if borders:
            findings.append({'code': 'CLIENT_BORDER_MISSING', 'count': len(borders), 'examples': borders[:8],
                             'detail': '客户版表格须黑色细实线全框，不得依赖网格线'})
        if serial:
            findings.append({'code': 'CLIENT_SERIAL_COLUMN_MISSING', 'count': len(serial), 'examples': serial[:8],
                             'detail': '客户版明细表首列应为序号'})
    return {
        'validator': 'EXCEL_DELIVERY_FIT',
        'mode': 'client' if client else 'standard',
        'status': 'FAIL' if findings else 'PASS',
        'workbook': str(path), 'workbook_sha256': sha256(path),
        'formula_cells': formula_cells, 'findings': findings,
        'limits': '只查确定性错误；数值是否正确、口径是否合理由财务复核负责。',
    }


# ---------------------------------------------------------------- self-test

def _inject_cache(path: Path, values: dict[str, tuple[str, str]]) -> None:
    """Write cached results into formula cells: {'A1': ('n'|'e'|'str', text)}."""
    tmp = path.with_suffix('.tmp')
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == 'xl/worksheets/sheet1.xml':
                xml = data.decode()
                for ref, (kind, text) in values.items():
                    xml = re.sub(rf'<c r="{ref}"([^>]*?)(?: t="[^"]*")?>(<f>[^<]*</f>)(?:<v>[^<]*</v>|<v\s*/>)?</c>',
                                 lambda m, k=kind, t=text: f'<c r="{ref}"{m.group(1)}' + ('' if k == 'n' else f' t="{k}"') + f'>{m.group(2)}<v>{t}</v></c>', xml)
                data = xml.encode()
            dst.writestr(item, data)
    tmp.replace(path)


def _fixture(tmp: Path, name: str, dash: bool, use_sum: bool, cache: dict | None) -> Path:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = '投资估算'
    ws.append(['序号', '名称', '建筑工程费', '安装工程费', '其他费用', '合计'])
    rows = [(1, '管网', 3866.09, 5257.40, '—' if dash else 0), (2, '检查井', 82.5, 0, '—' if dash else 0),
            (3, '其他费用', '—' if dash else 0, '—' if dash else 0, 1946.02)]
    for r, row in enumerate(rows, 2):
        ws.append(list(row))
        ws.cell(r, 6, f'=SUM(C{r}:E{r})' if use_sum else f'=C{r}+D{r}+E{r}')
        for c in (3, 4, 5, 6):
            ws.cell(r, c).number_format = '#,##0.00;-#,##0.00;"—"'
    path = tmp / name
    wb.save(path)
    if cache:
        _inject_cache(path, cache)
    return path


def self_test() -> dict:
    cases = []
    with tempfile.TemporaryDirectory(prefix='beiming-excel-') as raw:
        tmp = Path(raw)
        good = _fixture(tmp, 'good.xlsx', dash=False, use_sum=False,
                        cache={'F2': ('n', '9123.49'), 'F3': ('n', '82.5'), 'F4': ('n', '1946.02')})
        cases.append(('clean_recalculated_passes', validate(good)['status'] == 'PASS'))
        bad = _fixture(tmp, 'dash.xlsx', dash=True, use_sum=False,
                       cache={'F2': ('e', '#VALUE!'), 'F3': ('e', '#VALUE!'), 'F4': ('e', '#VALUE!')})
        codes = {f['code'] for f in validate(bad)['findings']}
        cases.append(('dash_plus_formula_caught', {'TEXT_IN_ARITHMETIC', 'FORMULA_ERROR_CACHE', 'TEXT_PLACEHOLDER_IN_NUMBER_COLUMN'} <= codes))
        summed = _fixture(tmp, 'sum.xlsx', dash=True, use_sum=True,
                          cache={'F2': ('n', '9123.49'), 'F3': ('n', '82.5'), 'F4': ('n', '1946.02')})
        codes = {f['code'] for f in validate(summed)['findings']}
        cases.append(('sum_avoids_error_but_placeholder_still_flagged', 'TEXT_IN_ARITHMETIC' not in codes and 'TEXT_PLACEHOLDER_IN_NUMBER_COLUMN' in codes))
        uncached = _fixture(tmp, 'uncached.xlsx', dash=False, use_sum=False, cache=None)
        codes = {f['code'] for f in validate(uncached)['findings']}
        cases.append(('unrecalculated_workbook_caught', 'FORMULA_CACHE_MISSING' in codes))
    cases.append(('range_reference_not_arithmetic', arithmetic_refs('=SUM(A1:B2)*2') == []))
    cases.append(('cross_sheet_reference_parsed', arithmetic_refs("='基础数据'!C6*B2") == [('基础数据', 'C6'), (None, 'B2')]))
    cases.append(('string_literal_ignored', arithmetic_refs('="A1"&B2') == []))
    failed = [name for name, ok in cases if not ok]
    return {'self_test': 'FAIL' if failed else 'PASS', 'cases': len(cases), 'failed': failed}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('workbook', type=Path, nargs='?')
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--client', action='store_true',
                        help='client-facing view: also require print areas, full solid borders and a 序号 column')
    parser.add_argument('--require-print-area', action='store_true', help='require a print area on every visible sheet')
    args = parser.parse_args()
    if args.self_test:
        result = self_test()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result['self_test'] == 'PASS' else 1
    if not args.workbook:
        parser.error('workbook is required')
    path = args.workbook.expanduser().resolve()
    if not path.is_file():
        print(json.dumps({'status': 'FAIL', 'reason': 'WORKBOOK_NOT_FOUND', 'path': str(path)}, ensure_ascii=False))
        return 1
    result = validate(path, client=args.client, require_print_area=args.require_print_area)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
