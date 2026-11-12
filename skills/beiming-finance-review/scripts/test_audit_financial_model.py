#!/usr/bin/env python3
"""Regression tests for audit_financial_model.py."""
from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_financial_model as am  # noqa: E402
from openpyxl import Workbook  # noqa: E402

TEMPLATE = Path(__file__).resolve().parents[2] / 'beiming-writing' / 'assets' / 'feasibility-financial-template' / '讲课测算专用.xlsx'
RETIRED_V1 = Path(__file__).resolve().parent / 'fixtures' / 'lecture-template-v1-20260822.xlsx'
FLOWS = [-1000.0, -200.0, 350.0, 420.0, 480.0, 520.0]


def clean_series() -> dict:
    rate = 0.08
    model = {'schema': am.SERIES_SCHEMA, 'timing_convention': 'end_of_period', 'discount_rate': rate,
             'cash_flows': {'project_after_tax': list(FLOWS)}}
    model['reported'] = {'project_after_tax': {
        'fnpv': am.npv(rate, FLOWS, 'end_of_period'), 'firr': am.irr(FLOWS),
        'static_payback': am.payback(FLOWS),
        'dynamic_payback': am.payback(am.discounted(rate, FLOWS, 'end_of_period'))}}
    model['balance_sheet'] = {'assets': [1000, 1100], 'liabilities': [600, 550], 'equity': [400, 550]}
    model['loan'] = {'opening': [0, 630], 'drawdown': [600, 0], 'capitalized_interest': [30, 0],
                     'repayment': [0, 126], 'closing': [630, 504], 'interest': [30, 28.35]}
    model['financial_plan'] = {'net_cash_flow': [50, -20, 80], 'cumulative_surplus': [50, 30, 110]}
    model['profit'] = {'revenue': [1000], 'taxes_and_surcharges': [10], 'total_cost': [800], 'subsidy': [0],
                       'total_profit': [190], 'income_tax': [47.5], 'net_profit': [142.5],
                       'operating_cost': [700], 'depreciation_amortization': [70], 'interest': [30]}
    model['debt_service'] = {'ebit': [220, 240], 'ebitda': [290, 310], 'income_tax': [47.5, 52],
                             'interest_due': [30, 25], 'principal_due': [126, 126]}
    model['debt_service']['reported_icr'] = [220 / 30, 240 / 25]
    model['debt_service']['reported_icr_min'] = 220 / 30
    model['break_even'] = {'fixed_cost': 300, 'revenue': 1000, 'variable_cost': 400, 'taxes_and_surcharges': 10,
                           'reported_bep': 300 / 590}
    model['sensitivity'] = {'base': 0.15, 'model_base': 0.15,
                            'rows': [{'factor': 'price', 'change': -0.1, 'value': 0.12, 'reported_coefficient': 2.0}]}
    model['funding'] = {'sources_total': [500, 700], 'uses_total': [500, 700]}
    return model


def codes(report: dict) -> set[str]:
    return {item['code'] for item in report['findings']}


class SeriesTests(unittest.TestCase):
    def test_clean_series_passes(self):
        report = am.series_audit(clean_series())
        self.assertEqual(report['status'], 'PASS', report['findings'])

    def test_wrong_npv_timing_and_undeclared_convention(self):
        model = clean_series()
        model['reported']['project_after_tax']['fnpv'] = am.npv(0.08, FLOWS, 'first_period_t0')
        self.assertIn('INDICATOR_RECOMPUTE_MISMATCH', codes(am.series_audit(model)))
        model = clean_series()
        model.pop('timing_convention')
        self.assertIn('TIMING_CONVENTION_UNDECLARED', codes(am.series_audit(model)))

    def test_balance_sheet_plug_and_imbalance(self):
        model = clean_series()
        model['balance_sheet']['equity'][1] = 500
        self.assertIn('BALANCE_SHEET_NOT_BALANCED', codes(am.series_audit(model)))
        model = clean_series()
        model['balance_sheet']['balancing_item'] = [0, 12.3]
        self.assertIn('BALANCE_SHEET_PLUG_CONSTANT', codes(am.series_audit(model)))

    def test_loan_rollforward(self):
        model = clean_series()
        model['loan']['capitalized_interest'] = [0, 0]
        self.assertIn('LOAN_ROLLFORWARD_BROKEN', codes(am.series_audit(model)))

    def test_single_negative_year_is_allowed_but_negative_cumulative_fails(self):
        self.assertNotIn('CUMULATIVE_SURPLUS_NEGATIVE', codes(am.series_audit(clean_series())))
        model = clean_series()
        model['financial_plan'] = {'net_cash_flow': [50, -80, 80], 'cumulative_surplus': [50, -30, 50]}
        self.assertIn('CUMULATIVE_SURPLUS_NEGATIVE', codes(am.series_audit(model)))

    def test_profit_identities_and_negative_tax(self):
        model = clean_series()
        model['profit']['total_cost'] = [760]
        self.assertTrue({'PROFIT_IDENTITY_BROKEN', 'TOTAL_COST_IDENTITY_BROKEN'} <= codes(am.series_audit(model)))
        model = clean_series()
        model['profit'].update({'total_profit': [-50], 'income_tax': [-12.5], 'net_profit': [-37.5],
                                'total_cost': [1040], 'operating_cost': [940]})
        self.assertIn('NEGATIVE_TAX_VALUE', codes(am.series_audit(model)))

    def test_coverage_ratios_and_minimum(self):
        model = clean_series()
        model['debt_service']['reported_icr_min'] = 240 / 25
        self.assertIn('COVERAGE_MIN_NOT_MIN', codes(am.series_audit(model)))
        model = clean_series()
        model['debt_service']['reported_dscr'] = [2.0, None]
        self.assertIn('COVERAGE_RATIO_MISMATCH', codes(am.series_audit(model)))

    def test_break_even_must_use_the_stated_formula(self):
        model = clean_series()
        model['break_even']['reported_bep'] = 300 / 600
        self.assertIn('BEP_RECOMPUTE_MISMATCH', codes(am.series_audit(model)))

    def test_sensitivity_base_and_coefficient(self):
        model = clean_series()
        model['sensitivity']['model_base'] = 0.19
        self.assertIn('SENSITIVITY_BASE_MISMATCH', codes(am.series_audit(model)))
        model = clean_series()
        model['sensitivity']['rows'][0]['reported_coefficient'] = -2.0
        self.assertIn('SENSITIVITY_COEFFICIENT_MISMATCH', codes(am.series_audit(model)))

    def test_funding_source_equals_use(self):
        model = clean_series()
        model['funding']['uses_total'][1] = 720
        self.assertIn('FUNDING_SOURCE_USE_MISMATCH', codes(am.series_audit(model)))

    def test_schema_and_empty(self):
        self.assertIn('SERIES_SCHEMA_INVALID', codes(am.series_audit({'schema': 'x'})))
        self.assertIn('SERIES_EMPTY', codes(am.series_audit({'schema': am.SERIES_SCHEMA})))


def cashflow_workbook(npv_formula: str, discount_formulas: list[str], extra=None) -> Path:
    wb = Workbook()
    params = wb.active
    params.title = '基础数据表'
    params['B6'], params['C6'] = '基准收益率（ic）', 0.08
    ws = wb.create_sheet('9-投资现金流量表')
    ws['B3'] = '项目'
    for i in range(5):
        ws.cell(3, 3 + i, i + 1)
        ws.cell(19, 3 + i, FLOWS[i])
        ws.cell(24, 3 + i, discount_formulas[i])
    ws['B19'], ws['B24'], ws['B29'] = '所得税后净现金流量', '折现净现金流（税后）', '财务净现值（税后）'
    ws['D29'] = npv_formula
    if extra:
        extra(wb, ws)
    path = Path(tempfile.mkdtemp(prefix='beiming-audit-')) / 'model.xlsx'
    wb.save(path)
    return path


T0_DISCOUNT = ['=C19'] + [f'={c}19/POWER(1+基础数据表!$C$6,{c}3-1)' for c in 'DEFG']
EOP_DISCOUNT = [f'={c}19/POWER(1+基础数据表!$C$6,{c}3)' for c in 'CDEFG']


class WorkbookRuleTests(unittest.TestCase):
    def audit(self, path):
        return codes(am.workbook_audit(path, profile='generic'))

    def test_consistent_first_period_t0_model_has_no_discount_findings(self):
        found = self.audit(cashflow_workbook('=NPV(基础数据表!$C$6,D19:G19)+C19', T0_DISCOUNT))
        self.assertFalse(found & {'NPV_RATE_LITERAL', 'NPV_FIRST_PERIOD_OMITTED', 'DISCOUNT_TIMING_INCONSISTENT'}, found)
        self.assertIn('FORMULA_CACHE_MISSING', found)

    def test_end_of_period_convention_is_accepted_when_consistent(self):
        found = self.audit(cashflow_workbook('=NPV(基础数据表!$C$6,C19:G19)', EOP_DISCOUNT))
        self.assertNotIn('DISCOUNT_TIMING_INCONSISTENT', found)

    def test_mixed_timing_literal_rate_and_omitted_first_period(self):
        self.assertIn('DISCOUNT_TIMING_INCONSISTENT', self.audit(cashflow_workbook('=NPV(基础数据表!$C$6,D19:G19)+C19', EOP_DISCOUNT)))
        self.assertIn('NPV_RATE_LITERAL', self.audit(cashflow_workbook('=NPV(8%,D19:G19)+C19', T0_DISCOUNT)))
        self.assertIn('NPV_FIRST_PERIOD_OMITTED', self.audit(cashflow_workbook('=NPV(基础数据表!$C$6,D19:G19)', T0_DISCOUNT)))

    def test_typed_payback_year_and_text_numbers(self):
        def extra(wb, ws):
            ws['B31'], ws['D31'] = '静态投资回收期', '=4-1+(-E20/F19)'
            ws['B12'], ws['C12'], ws['D12'] = '经营成本', '120', '=C12*2'
        found = self.audit(cashflow_workbook('=NPV(基础数据表!$C$6,D19:G19)+C19', T0_DISCOUNT, extra))
        self.assertTrue({'PAYBACK_YEAR_HARDCODED', 'NUMBER_STORED_AS_TEXT'} <= found, found)

    def test_row_shift_is_caught_and_own_row_is_not(self):
        def extra(wb, ws):
            est = wb.create_sheet('1-投资估算表')
            est['F4'] = 1000
            for r, rate in zip(range(33, 38), (0.01, 0.02, 0.015, 0.003, 0.004)):
                est.cell(r, 2, f'费用{r}')
                est.cell(r, 10, rate)
                est.cell(r, 6, f'=$F$4*J{r}')
            est['F37'] = '=$F$4*J36'
        found = self.audit(cashflow_workbook('=NPV(基础数据表!$C$6,D19:G19)+C19', T0_DISCOUNT, extra))
        self.assertIn('ROW_REFERENCE_SHIFT', found)

    def test_retired_v1_template_reports_every_known_defect(self):
        report = am.workbook_audit(RETIRED_V1)
        self.assertEqual(report['status'], 'FAIL')
        self.assertTrue(report['numeric_checks_ran'])
        self.assertEqual(set(), am.EXPECTED_TEMPLATE_CODES - set(report['finding_counts']))
        plugs = [f for f in report['findings'] if f['code'] == 'BALANCE_SHEET_PLUG_CONSTANT']
        self.assertEqual(10, len(plugs))

    def test_retired_v1_cached_indicators(self):
        report = am.workbook_audit(RETIRED_V1)
        self.assertNotIn('CUMULATIVE_SURPLUS_NEGATIVE', report['finding_counts'])
        after_tax = report['facts']['9-投资现金流量表:所得税后净现金流量']
        self.assertAlmostEqual(after_tax['内部收益率'], 0.198368, places=5)

    def test_text_dash_in_arithmetic_is_caught(self):
        wb = Workbook()
        ws = wb.active
        ws.title = '投资估算汇总表'
        ws.append(['序号', '名称', '建筑工程费', '安装工程费', '其他费用', '合计'])
        ws.append([1, '管网', 3866.09, 5257.40, '—', '=C2+D2+E2'])
        ws.append([2, '检查井', 82.5, 0, '—', '=C3+D3+E3'])
        path = Path(tempfile.mkdtemp(prefix='beiming-audit-')) / 'dash.xlsx'
        wb.save(path)
        found = codes(am.workbook_audit(path, profile='generic'))
        self.assertIn('TEXT_IN_ARITHMETIC', found)

    def test_current_v2_template_passes_with_numeric_checks(self):
        report = am.workbook_audit(TEMPLATE)
        self.assertEqual('PASS', report['status'], report['finding_counts'])
        self.assertTrue(report['numeric_checks_ran'])
        self.assertGreaterEqual(report['facts']['cumulative_surplus_min'], 0)



def template_books():
    """The designated template loaded twice (formulas / cached values), plus its sheet map."""
    from openpyxl import load_workbook
    wbf = load_workbook(TEMPLATE, data_only=False)
    wbv = load_workbook(TEMPLATE, data_only=True)
    return wbf, wbv, {key: am.find_sheet(wbf, key) for key in am.CORE_SHEETS}


def set_period(wbf, wbv, sheet: str, label_tokens: tuple, period: int, value: float, start: int = 1) -> int:
    ws = wbf[sheet]
    row = am.find_row(ws, *label_tokens, start=start)
    header = am.period_header(ws)
    col = next(c for c, p in header[1].items() if p == period)
    wbv[sheet].cell(row, col).value = value
    return row


class WorkingCapitalTerminalTests(unittest.TestCase):
    """WORKING_CAPITAL_TERMINAL_DOUBLE_RECOVERY (10-08, 11-03): v2 before revision 20261026 released working
    capital a second time in the year after the calculation period."""

    CODE = 'WORKING_CAPITAL_TERMINAL_DOUBLE_RECOVERY'

    def test_positive_fixture_current_template_has_no_finding(self):
        wbf, wbv, sheets = template_books()
        self.assertEqual([], am.working_capital_terminal_rules(wbf, wbv, sheets))

    def test_negative_fixture_post_period_negative_increase(self):
        wbf, wbv, sheets = template_books()
        wc = wbv['3-流动资金估算表']
        total = wc['O16'].value  # period 12 = last year of the 12-year calculation period
        self.assertGreater(total, 0)
        set_period(wbf, wbv, '3-流动资金估算表', ('流动资金', '增加额'), 13, -total)
        set_period(wbf, wbv, '9-投资现金流量表', ('流动资金',), 13, -total)
        found = am.working_capital_terminal_rules(wbf, wbv, sheets)
        sheets_hit = {f['sheet'] for f in found if f['code'] == self.CODE}
        self.assertEqual({'3-流动资金估算表', '9-投资现金流量表'}, sheets_hit, found)
        self.assertTrue(any('negative' in f['detail'] for f in found))

    def test_negative_fixture_second_recovery_and_unequal_totals(self):
        wbf, wbv, sheets = template_books()
        ws = wbf['9-投资现金流量表']
        rec_row = am.find_row(ws, '回收流动资金')
        wbv['9-投资现金流量表'].cell(rec_row, 4 + 12).value = 100.0  # period 13: recovered again
        details = [f['detail'] for f in am.working_capital_terminal_rules(wbf, wbv, sheets)]
        self.assertTrue(any('recovered in 2 periods' in d for d in details), details)
        self.assertTrue(any('invested' in d and 'recovered' in d for d in details), details)

    def test_negative_fixture_sensitivity_block(self):
        wbf, wbv, sheets = template_books()
        ws = wbf['15-敏感性分析']
        cols, blocks = am._sensitivity_blocks(ws, wbv['15-敏感性分析'])
        name, start, end = blocks[3]
        row = am._block_rows(ws, start, end)['流动资金增加额']
        col = next(c for c, p in cols.items() if p == 13)
        wbv['15-敏感性分析'].cell(row, col).value = -554.375
        found = [f for f in am.working_capital_terminal_rules(wbf, wbv, sheets) if f['code'] == self.CODE]
        self.assertTrue(found and all(name in f['detail'] for f in found), found)


class SensitivityWorkbookTests(unittest.TestCase):
    """Per-scenario recomputation and base-scenario tie-back (10-09, 12-D19, 12-D30)."""

    def test_current_template_scenarios_recompute(self):
        wbf, wbv, sheets = template_books()
        self.assertEqual([], am.sensitivity_workbook_rules(wbf, wbv, sheets))

    def test_stale_scenario_irr_is_caught(self):
        wbf, wbv, sheets = template_books()
        ws = wbf['15-敏感性分析']
        _, blocks = am._sensitivity_blocks(ws, wbv['15-敏感性分析'])
        name, start, end = blocks[5]
        row = am._block_rows(ws, start, end)['方案IRR']
        wbv['15-敏感性分析'].cell(row, 4).value += 0.01
        found = am.sensitivity_workbook_rules(wbf, wbv, sheets)
        self.assertEqual(['INDICATOR_RECOMPUTE_MISMATCH'], [f['code'] for f in found])
        self.assertIn(name, found[0]['detail'])

    def test_base_scenario_must_reproduce_the_main_table(self):
        wbf, wbv, sheets = template_books()
        ws = wbf['15-敏感性分析']
        _, blocks = am._sensitivity_blocks(ws, wbv['15-敏感性分析'])
        name, start, end = blocks[0]
        self.assertIn('基准', name)
        row = am._block_rows(ws, start, end)['所得税后净现金流量']
        for c in range(4, 24):  # the base block keeps an old cash-flow series (main table moved on)
            v = wbv['15-敏感性分析'].cell(row, c).value
            if isinstance(v, (int, float)) and v > 0:
                wbv['15-敏感性分析'].cell(row, c).value = v * 1.02
        codes_found = {f['code'] for f in am.sensitivity_workbook_rules(wbf, wbv, sheets)}
        self.assertIn('SENSITIVITY_BASE_MISMATCH', codes_found)


class TemplateResidueTests(unittest.TestCase):
    """TEMPLATE_SAMPLE_RESIDUE (10-03)."""

    def test_designated_template_itself_is_exempt(self):
        report = am.workbook_audit(TEMPLATE, check_template_residue=True)
        self.assertTrue(report['facts']['is_designated_template'])
        self.assertNotIn('TEMPLATE_SAMPLE_RESIDUE', report['finding_counts'])

    def test_working_copy_with_sample_text_fails(self):
        from openpyxl import load_workbook
        wb = load_workbook(TEMPLATE)
        wb['项目概况']['B2'] = '某某项目'  # any edit: the copy no longer is the designated template
        path = Path(tempfile.mkdtemp(prefix='beiming-audit-')) / 'copy.xlsx'
        wb.save(path)
        self.assertNotIn('TEMPLATE_SAMPLE_RESIDUE', am.workbook_audit(path)['finding_counts'])  # opt-in only
        report = am.workbook_audit(path, check_template_residue=True)
        self.assertFalse(report['facts'].get('is_designated_template', False))
        self.assertIn('TEMPLATE_SAMPLE_RESIDUE', report['finding_counts'])

    def test_clean_project_text_passes_and_samples_are_caught(self):
        wb = Workbook()
        ws = wb.active
        ws.title = '7-运营收入及税金估算表'
        ws['B5'], ws['B6'], ws['F5'] = '高中学费收入', '初中学费收入', '客户事实'
        ws['B8'], ws['B9'] = '教学楼及教学设备', '产品演示中心'  # real project words, not residue
        self.assertEqual([], am.template_residue_rules(wb))
        ws['B7'], ws['F6'] = '产品A收入', '样例'
        found = am.template_residue_rules(wb)
        self.assertEqual(1, len(found))
        self.assertEqual(2, found[0]['count'])


if __name__ == '__main__':
    unittest.main()
