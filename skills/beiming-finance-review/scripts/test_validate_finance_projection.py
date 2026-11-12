#!/usr/bin/env python3
"""Regression tests for validate_finance_projection.py (10-10, 12-D29, 12-D31, 04-8, 21-D14)."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_finance_projection as vfp  # noqa: E402

CF_ROWS = [  # serial, label, total, years 1..3
    ('1', '现金流入', 3354.37, [0, 1400, 1954.37]),
    ('1.1', '营业收入', 2800, [0, 1400, 1400]),
    ('1.2', '回收流动资金', 554.37, [0, 0, 554.37]),
    ('2', '现金流出', 3478.75, [1078.75, 1200, 1200]),
    ('2.1', '建设投资', 1078.75, [1078.75, 0, 0]),
    ('2.2', '经营成本', 2400, [0, 1200, 1200]),
    ('3', '所得税前净现金流量', -124.38, [-1078.75, 200, 754.37]),
    (None, '累计所得税前净现金流量', None, [-1078.75, -878.75, -124.38]),
]


def build_workbook(path: Path) -> None:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = '13-财务评价指标汇总表'
    ws.append(['财务评价指标汇总表'])
    ws.append(['类别', '指标名称', '单位', '数值', '判据'])
    ws.append(['盈利能力', '项目投资财务内部收益率（所得税后）', '%', 0.209726, 0.08])
    ws.append([None, '项目资本金净利润率（ROE，运营期平均）', '%', 0.05662])
    ws.append(['偿债能力', '偿债备付率（DSCR）最低值', '倍', 0.99612, 1.3])
    cf = wb.create_sheet('9-投资现金流量表')
    cf.append(['项目投资现金流量表'])
    cf.append([])
    cf.append(['序号', '项目', '合计', 1, 2, 3])
    for serial, name, total, years in CF_ROWS:
        cf.append([serial, name, total, *years])
    wb.save(path)


def build_docx(path: Path, *, roe='5.66%', dscr='0.996', drop_row=None, change=None, extra_years=0,
               title='附表7 项目投资现金流量表', debt_words=True) -> None:
    from docx import Document
    doc = Document()
    text = f'项目投资财务内部收益率（所得税后）为20.97%，资本金净利润率为{roe}。'
    if debt_words:
        text += f'偿债备付率（DSCR）最低值为{dscr}。'
    doc.add_paragraph(text)
    doc.add_paragraph(title)
    rows = [r for r in CF_ROWS if r[0] and r[1] != drop_row]
    table = doc.add_table(rows=1, cols=3 + 3 + extra_years)
    for i, h in enumerate(['序号', '项目', '合计', '1', '2', '3'] + [str(4 + k) for k in range(extra_years)]):
        table.rows[0].cells[i].text = h
    for serial, name, total, years in rows:
        cells = table.add_row().cells
        values = [total, *years] + [0] * extra_years
        if change and change[0] == name:
            values[change[1]] = change[2]
        cells[0].text, cells[1].text = serial, name
        for i, v in enumerate(values):
            cells[2 + i].text = '—' if v == 0 else f'{v:,.2f}'
    doc.save(path)


class FinanceProjectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='beiming-projection-'))
        build_workbook(self.tmp / 'model.xlsx')

    def run_case(self, **docx_kwargs):
        debt = docx_kwargs.pop('financing_debt', True)
        build_docx(self.tmp / 'report.docx', **docx_kwargs)
        manifest = {
            'schema': vfp.SCHEMA, 'docx': 'report.docx', 'workbook': 'model.xlsx', 'years': 3,
            'summary': {'sheet': '13-财务评价指标汇总表'},
            'indicators': [{'name': '项目资本金净利润率（ROE，运营期平均）', 'aliases': ['资本金净利润率'], 'percent': True,
                            'required': True, 'cell': {'sheet': '13-财务评价指标汇总表', 'cell': 'D4'}}],
            'appendix_tables': [{'title': '项目投资现金流量表', 'sheet': '9-投资现金流量表', 'header_row': 3,
                                 'serial_col': 'A', 'label_col': 'B', 'total_col': 'C', 'first_year_col': 'D',
                                 'identities': [{'plus': ['现金流入'], 'minus': ['现金流出'], 'equals': '所得税前净现金流量'}]}],
            'financing_debt': debt,
        }
        return vfp.validate(manifest, self.tmp)

    @staticmethod
    def codes(report):
        return {i['code'] for i in report['issues']}

    def test_consistent_report_passes(self):
        report = self.run_case()
        self.assertEqual('PASS', report['status'], report['issues'])
        self.assertEqual('PASS', report['appendix_tables'][0]['status'])
        self.assertTrue(all(r['status'] == 'PASS' for r in report['indicators']), report['indicators'])

    def test_body_indicator_from_an_older_model_fails(self):  # 10-10: 6.08% vs model 5.66%
        report = self.run_case(roe='6.08%')
        issue = next(i for i in report['issues'] if i['code'] == 'INDICATOR_PROJECTION_MISMATCH')
        self.assertIn('资本金净利润率', issue['indicator'])

    def test_rounding_across_the_threshold_fails(self):  # 04-8: DSCR 0.996 shown as 1.00
        self.assertIn('DISPLAY_ROUNDING_CROSSES_THRESHOLD', self.codes(self.run_case(dscr='1.00')))
        self.assertNotIn('INDICATOR_PROJECTION_MISMATCH', self.codes(self.run_case(dscr='1.00')))

    def test_appendix_missing_row_fails(self):  # 12-D29: revenue / recovery rows dropped from the Word table
        report = self.run_case(drop_row='营业收入')
        issue = next(i for i in report['issues'] if i['code'] == 'APPENDIX_ROW_MISSING')
        self.assertEqual(['营业收入'], issue['rows'])
        self.assertNotIn('累计所得税前净现金流量', issue['rows'])

    def test_appendix_value_and_identity(self):
        report = self.run_case(change=('所得税前净现金流量', 2, 300.0))
        self.assertTrue({'APPENDIX_VALUE_MISMATCH', 'APPENDIX_IDENTITY_BROKEN'} <= self.codes(report), report['issues'])

    def test_years_beyond_the_calculation_period_fail(self):  # 02-13
        self.assertIn('APPENDIX_COLUMN_COUNT_MISMATCH', self.codes(self.run_case(extra_years=17)))

    def test_missing_table_fails(self):
        self.assertIn('APPENDIX_TABLE_NOT_FOUND', self.codes(self.run_case(title='附表7 现金流量')))

    def test_no_debt_project_must_not_show_debt_fields(self):  # 02-11, 21-D14
        self.assertIn('NO_DEBT_FIELD_PRESENT', self.codes(self.run_case(financing_debt=False)))
        report = self.run_case(financing_debt=False, debt_words=False)
        self.assertEqual('PASS', report['status'], report['issues'])

    def test_number_parsing(self):
        self.assertEqual((1078.75, 2, False), vfp.parse_number('1,078.75'))
        self.assertEqual((20.97, 2, True), vfp.parse_number('20.97%'))
        self.assertEqual((-12.5, 1, False), vfp.parse_number('(12.5)'))
        self.assertEqual((0.0, 0, False), vfp.parse_number('—'))
        self.assertTrue(vfp.shown_as(0.99612, 1.00, 2))
        self.assertFalse(vfp.shown_as(0.05662 * 100, 6.08, 2))


if __name__ == '__main__':
    unittest.main()
