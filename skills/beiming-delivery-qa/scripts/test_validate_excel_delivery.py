#!/usr/bin/env python3
"""Regression tests for validate_excel_delivery.py (03-21 print area, 12-D05/D08 client layout, 12-D16/D30 stale cache)."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_excel_delivery as ved  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Border, Side  # noqa: E402

THIN = Side(style='thin')
FULL = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def client_book(tmp: Path, name: str, *, borders=True, serial=True, print_area=True, stale=False) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = '收入测算表'
    ws['A1'] = '营业收入测算表'
    ws.merge_cells('A1:E1')
    ws['A2'] = '单位：万元'
    rows = [['序号' if serial else '项目编号', '项目', '数量（人）', '单价（万元/人）', '金额（万元）'],
            [1, '高中学费', 1350, 0.6, '=C4*D4'],
            [2, '初中学费', 900, 0.5, '=C5*D5'],
            ['', '合计', '', '', '=E4+E5'],
            ['', '小计复核', '', '', '=E6']]
    for r, values in enumerate(rows, 3):
        for c, v in enumerate(values, 1):
            cell = ws.cell(r, c, v)
            if borders or r != 5:  # one table row left on gridlines only
                cell.border = FULL
    if print_area:
        ws.print_area = 'A1:E7'
    path = tmp / name
    wb.save(path)
    ved._inject_cache(path, {'E4': ('n', '810'), 'E5': ('n', '450'), 'E6': ('n', '1260'),
                             'E7': ('n', '1200' if stale else '1260')})
    return path


def codes(result: dict) -> set[str]:
    return {f['code'] for f in result['findings']}


class ExcelDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='beiming-excel-test-'))

    def test_self_test_still_passes(self):
        self.assertEqual('PASS', ved.self_test()['self_test'])

    def test_clean_client_workbook_passes_client_mode(self):
        result = ved.validate(client_book(self.tmp, 'good.xlsx'), client=True)
        self.assertEqual('PASS', result['status'], result['findings'])
        self.assertEqual('client', result['mode'])

    def test_print_area_only_required_when_asked(self):
        path = client_book(self.tmp, 'noarea.xlsx', print_area=False)
        self.assertNotIn('PRINT_AREA_MISSING', codes(ved.validate(path)))
        self.assertIn('PRINT_AREA_MISSING', codes(ved.validate(path, require_print_area=True)))
        self.assertIn('PRINT_AREA_MISSING', codes(ved.validate(path, client=True)))

    def test_missing_border_and_serial_column_in_client_mode(self):
        path = client_book(self.tmp, 'loose.xlsx', borders=False, serial=False)
        self.assertEqual(set(), codes(ved.validate(path)) & {'CLIENT_BORDER_MISSING', 'CLIENT_SERIAL_COLUMN_MISSING'})
        found = codes(ved.validate(path, client=True))
        self.assertTrue({'CLIENT_BORDER_MISSING', 'CLIENT_SERIAL_COLUMN_MISSING'} <= found, found)

    def test_stale_link_cache_is_caught(self):
        good = ved.validate(client_book(self.tmp, 'fresh.xlsx'))
        self.assertNotIn('FORMULA_CACHE_STALE', codes(good))
        stale = ved.validate(client_book(self.tmp, 'stale.xlsx', stale=True))
        self.assertIn('FORMULA_CACHE_STALE', codes(stale))
        self.assertTrue(any('E7' in e for f in stale['findings'] for e in f['examples']))

    def test_stale_aggregate_cache_is_caught(self):
        wb = Workbook()
        ws = wb.active
        ws.append(['a', 'b'])
        ws.append([1, 2])
        ws.append([3, 4])
        ws['C3'] = '=SUM(A2:B3)'
        path = self.tmp / 'agg.xlsx'
        wb.save(path)
        ved._inject_cache(path, {'C3': ('n', '9')})
        self.assertIn('FORMULA_CACHE_STALE', codes(ved.validate(path)))
        ved._inject_cache(path, {'C3': ('n', '10')})
        self.assertNotIn('FORMULA_CACHE_STALE', codes(ved.validate(path)))


if __name__ == '__main__':
    unittest.main()
