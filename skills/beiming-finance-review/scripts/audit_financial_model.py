#!/usr/bin/env python3
"""Audit a financial model for method defects and broken reconciliations.

Two modes:
  --workbook  scan an XLSX built on the designated feasibility template layout
              (formula patterns + cached-value reconciliations);
  --series    recompute indicators and identities from an annual-series JSON
              (any report type, including business plans and financing plans).

The audit reports defects only. PASS means none of the checks below found a
defect; it is not professional approval of assumptions, tax treatment or the
investment decision. Method source: financial-modeling-method-contract.md.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

from openpyxl.utils import get_column_letter

SERIES_SCHEMA = 'BEIMING_FIN_SERIES_V1'
TIMING = ('first_period_t0', 'end_of_period')
DEFAULT_TOL = {'amount': 0.01, 'rate': 0.0001, 'years': 0.01, 'ratio': 0.001}
CELL_RE = re.compile(r"(?<![A-Za-z0-9_!$.])(\$?)([A-Z]{1,3})(\$?)([1-9][0-9]{0,6})(?![0-9(A-Za-z_])")
XSHEET_RE = re.compile(r"(?:'[^']+'|[^\s'!=+\-*/(),:<>&]+)!\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?")
ALLOWED_LITERALS = {0, 0.5, 1, 2, 3, 4, 10, 12, 100, 360, 365, 1000, 10000, 666.67, 666.6667}
CONCLUSION_WORDS = ('实现', '较强', '较弱', '健康', '下降', '上升', '达到', '具备', '可行', '良好', '优秀', '充足')
AGGREGATE_OR_REF = re.compile(r'^=\s*(?:(?:SUM|AVERAGE|MIN|MAX)\([^()]*\)|\$?[A-Z]{1,3}\$?\d+)\s*$', re.I)
NUMERIC_TEXT = re.compile(r'^\s*-?\d+(?:\.\d+)?\s*$')
CORE_SHEETS = {
    'params': ('基础数据',), 'estimate': ('投资估算',), 'funding': ('资金筹措',),
    'working_capital': ('流动资金估算',), 'depreciation': ('折旧摊销',), 'loan': ('借款还本付息',),
    'cost': ('总成本费用',), 'revenue_tax': ('运营收入及税金',), 'profit': ('利润',),
    'project_cf': ('投资现金流量',), 'equity_cf': ('资本金现金流量',), 'plan_cf': ('财务计划现金流量',),
    'balance': ('资产负债',), 'summary': ('指标汇总',), 'bep': ('盈亏平衡',), 'sensitivity': ('敏感性',),
}


# ---------------------------------------------------------------- finance math

def npv(rate: float, flows: list[float], timing: str) -> float:
    shift = 0 if timing == 'first_period_t0' else 1
    return sum(cf / (1 + rate) ** (i + shift) for i, cf in enumerate(flows))


def irr(flows: list[float]) -> float | None:
    if not flows or min(flows) >= 0 or max(flows) <= 0:
        return None
    def f(r):
        return sum(cf / (1 + r) ** i for i, cf in enumerate(flows))
    lo, hi = -0.99, 10.0
    flo, fhi = f(lo), f(hi)
    if flo * fhi > 0:
        return None
    for _ in range(300):
        mid = (lo + hi) / 2
        fm = f(mid)
        if abs(fm) < 1e-10:
            return mid
        if flo * fm < 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def payback(flows: list[float]) -> float | None:
    """Years from the start of period 1 until cumulative flow turns non-negative."""
    cum = 0.0
    for i, cf in enumerate(flows):
        prev = cum
        cum += cf
        if cum >= 0 and prev < 0:
            return i + (-prev / cf if cf else 0.0)
    return None


def discounted(rate: float, flows: list[float], timing: str) -> list[float]:
    shift = 0 if timing == 'first_period_t0' else 1
    return [cf / (1 + rate) ** (i + shift) for i, cf in enumerate(flows)]


def close(a: Any, b: Any, tol: float) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= tol + 1e-9 * max(abs(float(a)), abs(float(b)))


def finding(code: str, detail: str, **where) -> dict:
    item = {'code': code, 'detail': detail}
    item.update({k: v for k, v in where.items() if v is not None})
    return item


# ---------------------------------------------------------------- series mode

def series_audit(model: dict) -> dict:
    out: list[dict] = []
    if model.get('schema') != SERIES_SCHEMA:
        return {'status': 'FAIL', 'mode': 'series', 'findings': [finding('SERIES_SCHEMA_INVALID', 'schema must be ' + SERIES_SCHEMA)]}
    tol = dict(DEFAULT_TOL)
    tol.update(model.get('tolerance') or {})
    timing = model.get('timing_convention')
    ran: list[str] = []
    flows = model.get('cash_flows') or {}
    if flows:
        ran.append('indicators')
        if timing not in TIMING:
            out.append(finding('TIMING_CONVENTION_UNDECLARED', 'timing_convention must be first_period_t0 or end_of_period'))
        rate = model.get('discount_rate')
        if not isinstance(rate, (int, float)):
            out.append(finding('DISCOUNT_RATE_MISSING', 'discount_rate is required when cash_flows are given'))
        reported = model.get('reported') or {}
        for name, cf in flows.items():
            if not isinstance(cf, list) or not cf:
                continue
            rep = reported.get(name) or {}
            calc = {'firr': irr(cf), 'static_payback': payback(cf)}
            if timing in TIMING and isinstance(rate, (int, float)):
                calc['fnpv'] = npv(rate, cf, timing)
                calc['dynamic_payback'] = payback(discounted(rate, cf, timing))
            for key, value in calc.items():
                if key not in rep:
                    continue
                t = tol['rate'] if key == 'firr' else tol['years'] if 'payback' in key else tol['amount']
                if not close(rep[key], value, t):
                    out.append(finding('INDICATOR_RECOMPUTE_MISMATCH', f'{name}.{key} reported {rep[key]} recomputed {value}', series=name))
    bs = model.get('balance_sheet')
    if bs:
        ran.append('balance_sheet')
        for i, (a, l, e) in enumerate(zip(bs['assets'], bs['liabilities'], bs['equity'])):
            if not close(a, l + e, tol['amount']):
                out.append(finding('BALANCE_SHEET_NOT_BALANCED', f'period {i + 1}: assets {a} vs liabilities+equity {l + e}', period=i + 1))
        if bs.get('balancing_item'):
            out.append(finding('BALANCE_SHEET_PLUG_CONSTANT', 'balancing_item declared: a plug figure is not allowed'))
    loan = model.get('loan')
    if loan:
        ran.append('loan')
        n = len(loan['closing'])
        cap = loan.get('capitalized_interest') or [0] * n
        for i in range(n):
            expect = loan['opening'][i] + loan['drawdown'][i] + cap[i] - loan['repayment'][i]
            if not close(loan['closing'][i], expect, tol['amount']):
                out.append(finding('LOAN_ROLLFORWARD_BROKEN', f'period {i + 1}: closing {loan["closing"][i]} vs {expect}', period=i + 1))
            if i and not close(loan['opening'][i], loan['closing'][i - 1], tol['amount']):
                out.append(finding('LOAN_OPENING_NOT_PRIOR_CLOSING', f'period {i + 1}', period=i + 1))
            if loan['closing'][i] < -tol['amount']:
                out.append(finding('LOAN_BALANCE_NEGATIVE', f'period {i + 1}', period=i + 1))
    plan = model.get('financial_plan')
    if plan:
        ran.append('financial_plan')
        cum = 0.0
        for i, (net, rep) in enumerate(zip(plan['net_cash_flow'], plan['cumulative_surplus'])):
            cum += net
            if not close(rep, cum, tol['amount']):
                out.append(finding('CUMULATIVE_SURPLUS_ROLLFORWARD_BROKEN', f'period {i + 1}: {rep} vs {cum}', period=i + 1))
            if rep < -tol['amount']:
                out.append(finding('CUMULATIVE_SURPLUS_NEGATIVE', f'period {i + 1}: {rep}', period=i + 1))
    profit = model.get('profit')
    if profit:
        ran.append('profit')
        n = len(profit['revenue'])
        sub = profit.get('subsidy') or [0] * n
        for i in range(n):
            pt = profit['revenue'][i] - profit['taxes_and_surcharges'][i] - profit['total_cost'][i] + sub[i]
            if not close(profit['total_profit'][i], pt, tol['amount']):
                out.append(finding('PROFIT_IDENTITY_BROKEN', f'period {i + 1}: total_profit {profit["total_profit"][i]} vs {pt}', period=i + 1))
            if not close(profit['net_profit'][i], profit['total_profit'][i] - profit['income_tax'][i], tol['amount']):
                out.append(finding('NET_PROFIT_IDENTITY_BROKEN', f'period {i + 1}', period=i + 1))
            if all(k in profit for k in ('operating_cost', 'depreciation_amortization', 'interest')):
                tc = profit['operating_cost'][i] + profit['depreciation_amortization'][i] + profit['interest'][i]
                if not close(profit['total_cost'][i], tc, tol['amount']):
                    out.append(finding('TOTAL_COST_IDENTITY_BROKEN', f'period {i + 1}: {profit["total_cost"][i]} vs {tc}', period=i + 1))
            for key in ('income_tax', 'taxes_and_surcharges'):
                if profit[key][i] < -tol['amount']:
                    out.append(finding('NEGATIVE_TAX_VALUE', f'{key} period {i + 1}: {profit[key][i]}', period=i + 1))
    ds = model.get('debt_service')
    if ds:
        ran.append('debt_service')
        icr_vals, dscr_vals = [], []
        for i, ebit in enumerate(ds['ebit']):
            interest, principal = ds['interest_due'][i], ds['principal_due'][i]
            icr_v = ebit / interest if interest else None
            service = interest + principal
            dscr_v = (ds['ebitda'][i] - ds['income_tax'][i]) / service if service else None
            if icr_v is not None:
                icr_vals.append(icr_v)
            if dscr_v is not None:
                dscr_vals.append(dscr_v)
            for key, value in (('reported_icr', icr_v), ('reported_dscr', dscr_v)):
                rep = (ds.get(key) or [None] * len(ds['ebit']))[i]
                if rep is not None and value is not None and not close(rep, value, tol['ratio']):
                    out.append(finding('COVERAGE_RATIO_MISMATCH', f'{key} period {i + 1}: {rep} vs {value}', period=i + 1))
        for key, values in (('reported_icr_min', icr_vals), ('reported_dscr_min', dscr_vals)):
            if key in ds and values and not close(ds[key], min(values), tol['ratio']):
                out.append(finding('COVERAGE_MIN_NOT_MIN', f'{key} {ds[key]} vs yearly minimum {min(values)}'))
    bep = model.get('break_even')
    if bep:
        ran.append('break_even')
        margin = bep['revenue'] - bep['variable_cost'] - bep['taxes_and_surcharges']
        value = bep['fixed_cost'] / margin if margin else None
        if 'reported_bep' in bep and not close(bep['reported_bep'], value, tol['ratio']):
            out.append(finding('BEP_RECOMPUTE_MISMATCH', f'reported {bep["reported_bep"]} vs {value}'))
    sens = model.get('sensitivity')
    if sens:
        ran.append('sensitivity')
        base = sens['base']
        if 'model_base' in sens and not close(base, sens['model_base'], tol['rate']):
            out.append(finding('SENSITIVITY_BASE_MISMATCH', f'sensitivity base {base} vs model {sens["model_base"]}'))
        for row in sens.get('rows', []):
            if row.get('change') and base and 'reported_coefficient' in row:
                coef = (row['value'] - base) / base / row['change']
                if not close(row['reported_coefficient'], coef, tol['ratio']):
                    out.append(finding('SENSITIVITY_COEFFICIENT_MISMATCH', f'{row.get("factor")} {row["change"]}: {row["reported_coefficient"]} vs {coef}'))
    funding = model.get('funding')
    if funding:
        ran.append('funding')
        for i, (s, u) in enumerate(zip(funding['sources_total'], funding['uses_total'])):
            if not close(s, u, tol['amount']):
                out.append(finding('FUNDING_SOURCE_USE_MISMATCH', f'period {i + 1}: sources {s} vs uses {u}', period=i + 1))
    status = 'PASS' if not out and ran else 'FAIL'
    if not ran:
        out.append(finding('SERIES_EMPTY', 'no auditable blocks supplied'))
    return {'status': status, 'mode': 'series', 'checks_run': ran, 'findings': out,
            'limits': 'Recomputes identities and indicators only; assumptions, tax policy and sources need independent review.'}


# ---------------------------------------------------------------- series map (commercial models)

SERIES_MAP_SCHEMA = 'BEIMING_FIN_SERIES_MAP_V1'
SERIES_BLOCKS = {
    'balance_sheet': ('assets', 'liabilities', 'equity'),
    'loan': ('opening', 'drawdown', 'capitalized_interest', 'repayment', 'closing', 'interest'),
    'financial_plan': ('net_cash_flow', 'cumulative_surplus'),
    'profit': ('revenue', 'taxes_and_surcharges', 'total_cost', 'subsidy', 'total_profit', 'income_tax',
               'net_profit', 'operating_cost', 'depreciation_amortization', 'interest'),
    'debt_service': ('ebit', 'ebitda', 'income_tax', 'interest_due', 'principal_due', 'reported_icr', 'reported_dscr'),
    'funding': ('sources_total', 'uses_total'),
}
SCALAR_KEYS = {'debt_service': ('reported_icr_min', 'reported_dscr_min'),
               'break_even': ('fixed_cost', 'revenue', 'variable_cost', 'taxes_and_surcharges', 'reported_bep')}
OPTIONAL_SERIES = {'capitalized_interest', 'interest', 'subsidy', 'operating_cost', 'depreciation_amortization',
                   'interest', 'reported_icr', 'reported_dscr'}


def required_blocks(document_type: str, debt: bool) -> tuple[str, ...]:
    """Blocks a commercial model must map so the gate has something real to recompute."""
    blocks = ['profit', 'financial_plan']
    if document_type == 'financing_plan':
        blocks.append('funding')
    if debt:
        blocks += ['loan', 'debt_service']
    return tuple(blocks)


class SeriesMapError(ValueError):
    pass


def _cell_ranges(ref: dict) -> tuple[str, list[str]]:
    from openpyxl.utils.cell import range_boundaries
    if not isinstance(ref, dict) or not isinstance(ref.get('sheet'), str):
        raise SeriesMapError('SERIES_MAP_REFERENCE_INVALID')
    if isinstance(ref.get('cell'), str):
        return ref['sheet'], [ref['cell']]
    rng = ref.get('range')
    if not isinstance(rng, str) or not re.fullmatch(r'[A-Z]{1,3}[1-9]\d*:[A-Z]{1,3}[1-9]\d*', rng):
        raise SeriesMapError('SERIES_MAP_REFERENCE_INVALID')
    c1, r1, c2, r2 = range_boundaries(rng)
    if c1 != c2 and r1 != r2:
        raise SeriesMapError('SERIES_MAP_RANGE_NOT_ONE_DIMENSIONAL')
    return ref['sheet'], [f'{get_column_letter(c)}{r}' for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]


def series_from_map(mapping: dict, workbook_path: Path) -> dict:
    """Build a BEIMING_FIN_SERIES_V1 model from cached workbook values, never from typed numbers."""
    from openpyxl import load_workbook
    if mapping.get('schema') != SERIES_MAP_SCHEMA:
        raise SeriesMapError('SERIES_MAP_SCHEMA_INVALID')
    wb = load_workbook(workbook_path, data_only=True)
    try:
        def read(ref, allow_blank=False, scalar=False):
            sheet, cells = _cell_ranges(ref)
            if sheet not in wb.sheetnames:
                raise SeriesMapError('SERIES_MAP_SHEET_MISSING:' + sheet)
            out = []
            for cell in cells:
                v = wb[sheet][cell].value
                if isinstance(v, bool) or (v is not None and not isinstance(v, (int, float)) and v != ''):
                    raise SeriesMapError(f'SERIES_MAP_CELL_NOT_NUMERIC:{sheet}!{cell}')
                if v in (None, ''):
                    if scalar and not allow_blank:
                        raise SeriesMapError(f'SERIES_MAP_CELL_EMPTY:{sheet}!{cell}')
                    v = None if allow_blank else 0.0
                out.append(None if v is None else float(v))
            if scalar:
                if len(out) != 1:
                    raise SeriesMapError('SERIES_MAP_SCALAR_EXPECTED')
                return out[0]
            return out

        timing = mapping.get('timing_convention')
        model: dict = {'schema': SERIES_SCHEMA, 'timing_convention': timing}
        blocks = mapping.get('blocks') or {}
        if not isinstance(blocks, dict):
            raise SeriesMapError('SERIES_MAP_BLOCKS_INVALID')
        if 'discount_rate' in mapping:
            model['discount_rate'] = read(mapping['discount_rate'], scalar=True)
        if 'cash_flows' in blocks:
            model['cash_flows'] = {name: read(ref) for name, ref in blocks['cash_flows'].items()}
            model['reported'] = {name: {metric: read(ref, scalar=True) for metric, ref in metrics.items()}
                                 for name, metrics in (blocks.get('reported') or {}).items()}
        for block, keys in SERIES_BLOCKS.items():
            if block not in blocks:
                continue
            spec = blocks[block]
            data = {}
            for key in keys:
                if key in spec:
                    data[key] = read(spec[key], allow_blank=key.startswith('reported_'))
                elif key not in OPTIONAL_SERIES:
                    raise SeriesMapError(f'SERIES_MAP_FIELD_MISSING:{block}.{key}')
            for key in SCALAR_KEYS.get(block, ()):
                if key in spec:
                    data[key] = read(spec[key], scalar=True)
            lengths = {len(v) for k, v in data.items() if isinstance(v, list)}
            if len(lengths) > 1:
                raise SeriesMapError(f'SERIES_MAP_LENGTH_MISMATCH:{block}')
            model[block] = data
        if 'break_even' in blocks:
            spec = blocks['break_even']
            model['break_even'] = {k: read(spec[k], scalar=True) for k in SCALAR_KEYS['break_even'] if k in spec}
        if 'sensitivity' in blocks:
            spec = blocks['sensitivity']
            rows = []
            for row in spec.get('rows', []):
                change = row.get('change')
                change = read(change, scalar=True) if isinstance(change, dict) else change
                if not isinstance(change, (int, float)) or isinstance(change, bool):
                    raise SeriesMapError('SERIES_MAP_SENSITIVITY_CHANGE_INVALID')
                item = {'factor': row.get('factor'), 'change': float(change), 'value': read(row['value'], scalar=True)}
                if 'reported_coefficient' in row:
                    item['reported_coefficient'] = read(row['reported_coefficient'], scalar=True)
                rows.append(item)
            model['sensitivity'] = {'base': read(spec['base'], scalar=True), 'rows': rows}
            if 'model_base' in spec:
                model['sensitivity']['model_base'] = read(spec['model_base'], scalar=True)
        return model
    except KeyError as exc:
        raise SeriesMapError(f'SERIES_MAP_FIELD_MISSING:{exc}') from exc
    finally:
        wb.close()


def mapped_cells(mapping: dict) -> set[tuple[str, str]]:
    """Every (sheet, cell) a map points at, for checking that reported results are covered."""
    found: set[tuple[str, str]] = set()

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get('sheet'), str) and ('cell' in node or 'range' in node):
                try:
                    sheet, cells = _cell_ranges(node)
                    found.update((sheet, c) for c in cells)
                except SeriesMapError:
                    pass
                return
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    walk(mapping.get('blocks'))
    return found


# ---------------------------------------------------------------- workbook helpers

def find_sheet(wb, key: str):
    for name in wb.sheetnames:
        if any(token in name for token in CORE_SHEETS[key]):
            if key == 'profit' and ('现金' in name):
                continue
            if key == 'project_cf' and '资本金' in name:
                continue
            return name
    return None


def label(ws, row: int) -> str:
    parts = []
    for col in (1, 2):
        value = ws.cell(row, col).value
        if isinstance(value, str) and not (value.startswith('=') or NUMERIC_TEXT.match(value)):
            parts.append(value.strip())
    return ' '.join(parts)


def find_row(ws, *tokens, exclude=(), start=1) -> int | None:
    for r in range(start, ws.max_row + 1):
        text = label(ws, r).replace(' ', '')
        if text and all(t in text for t in tokens) and not any(x in text for x in exclude):
            return r
    return None


def as_number(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and NUMERIC_TEXT.match(value):
        return float(value)
    return None


def period_header(ws) -> tuple[int, dict[int, int]] | None:
    """Return (row, {column: period}) for the first row with >=3 consecutive integer periods."""
    for r in range(1, min(ws.max_row, 12) + 1):
        cols = {}
        for c in range(3, ws.max_column + 1):
            n = as_number(ws.cell(r, c).value)
            if n is not None and float(n).is_integer() and 0 < n < 100:
                cols[c] = int(n)
        if len(cols) >= 3:
            ordered = sorted(cols.items())
            run = [ordered[0]]
            for col, p in ordered[1:]:
                if col == run[-1][0] + 1 and p == run[-1][1] + 1:
                    run.append((col, p))
                elif len(run) < 3:
                    run = [(col, p)]
            if len(run) >= 3:
                return r, dict(run)
    return None


def col_index(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


def same_sheet_refs(formula: str) -> list[tuple[bool, int, bool, int]]:
    """(col_abs, col, row_abs, row) references that point at the formula's own sheet."""
    text = XSHEET_RE.sub(' ', formula)
    text = re.sub(r'"[^"]*"', ' ', text)
    return [(bool(a), col_index(c), bool(b), int(r)) for a, c, b, r in CELL_RE.findall(text)]


def row_series(ws, row: int, cols: list[int]) -> list[float]:
    return [as_number(ws.cell(row, c).value) or 0.0 for c in cols]


def first_value(ws, row: int):
    for c in range(3, ws.max_column + 1):
        v = ws.cell(row, c).value
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(v), c
    return None, None


# ---------------------------------------------------------------- workbook rules

def static_rules(wbf, wbv, sheets: dict) -> list[dict]:
    out: list[dict] = []
    # S01 balance-sheet plug: equity rows that pull an unlabeled constant.
    if sheets.get('balance'):
        ws, wv = wbf[sheets['balance']], wbv[sheets['balance']]
        for r in range(1, ws.max_row + 1):
            text = label(ws, r)
            if not any(t in text for t in ('未分配利润', '盈余公积', '资本公积', '所有者权益', '实收资本')):
                continue
            for c in range(3, ws.max_column + 1):
                f = ws.cell(r, c).value
                if not (isinstance(f, str) and f.startswith('=')):
                    continue
                for _, rc, _, rr in same_sheet_refs(f):
                    target = ws.cell(rr, rc).value
                    if isinstance(target, (int, float)) and not isinstance(target, bool) and target != 0 and not label(ws, rr):
                        out.append(finding('BALANCE_SHEET_PLUG_CONSTANT',
                                           f'{text} pulls unlabeled constant {ws.cell(rr, rc).coordinate}={target}',
                                           sheet=ws.title, cell=ws.cell(r, c).coordinate))
                    elif any(t in label(ws, rr) for t in ('差额', '调平', '平衡项')):
                        out.append(finding('BALANCE_SHEET_PLUG_CONSTANT', f'{text} pulls balancing row {rr}',
                                           sheet=ws.title, cell=ws.cell(r, c).coordinate))
    # S02-S04 discounting: literal rates, omitted first period, inconsistent timing.
    for name in wbf.sheetnames:
        ws = wbf[name]
        header = period_header(ws)
        npv_timing = None
        for row in ws.iter_rows():
            for cell in row:
                f = cell.value
                if not (isinstance(f, str) and f.startswith('=') and 'NPV(' in f.upper()):
                    continue
                m = re.search(r'NPV\(\s*([^,]+?)\s*,\s*\$?([A-Z]{1,3})\$?(\d+)\s*:\s*\$?([A-Z]{1,3})\$?\d+\s*\)', f, re.I)
                if not m:
                    continue
                if re.fullmatch(r'[\d.]+%?', m.group(1).strip()):
                    out.append(finding('NPV_RATE_LITERAL', f'NPV uses literal rate {m.group(1)} instead of the parameter cell',
                                       sheet=name, cell=cell.coordinate))
                if header:
                    first_col = min(header[1])
                    start = col_index(m.group(2).upper())
                    if start == first_col:
                        npv_timing = 'end_of_period'
                    elif start == first_col + 1:
                        letter = get_column_letter(first_col)
                        first_ref = f'{letter}{m.group(3)}'
                        if not re.search(r'\+\s*\$?' + letter + r'\$?' + m.group(3) + r'\b', f):
                            out.append(finding('NPV_FIRST_PERIOD_OMITTED', f'NPV range starts after period 1 but {first_ref} is not added back',
                                               sheet=name, cell=cell.coordinate))
                        npv_timing = 'first_period_t0'
        if header and npv_timing:
            hrow, cols = header
            first_period = min(cols.values())
            for r in range(hrow + 1, ws.max_row + 1):
                text = label(ws, r)
                if '折现' not in text or '累计' in text:
                    continue
                bad = []
                for c, p in cols.items():
                    f = ws.cell(r, c).value
                    if not (isinstance(f, str) and f.startswith('=')):
                        continue
                    pm = re.search(r'POWER\(\s*\(?\s*1\s*\+[^,]+,\s*\$?([A-Z]{1,3})\$?(\d+)\s*(?:-\s*(\d+))?\s*\)', f, re.I)
                    if pm and int(pm.group(2)) == hrow:
                        exponent = p - int(pm.group(3) or 0)
                    elif re.fullmatch(r'=\s*\$?[A-Z]{1,3}\$?\d+\s*', f):
                        exponent = 0
                    else:
                        continue
                    expected = p - first_period + (1 if npv_timing == 'end_of_period' else 0)
                    if exponent != expected:
                        bad.append(f'{ws.cell(r, c).coordinate}:t={exponent}≠{expected}')
                if bad:
                    out.append(finding('DISCOUNT_TIMING_INCONSISTENT',
                                       f'{text} disagrees with the NPV timing ({npv_timing}): ' + ', '.join(bad[:6]),
                                       sheet=name, row=r))
    # S05 payback with a typed year index.
    for name in wbf.sheetnames:
        ws = wbf[name]
        for r in range(1, ws.max_row + 1):
            if '回收期' not in label(ws, r):
                continue
            for c in range(3, ws.max_column + 1):
                f = ws.cell(r, c).value
                if isinstance(f, str) and re.match(r'^=\s*\d+(?:\.\d+)?\s*-\s*1\s*\+', f):
                    out.append(finding('PAYBACK_YEAR_HARDCODED', f'{label(ws, r)}: {f} stops updating when cash flows move',
                                       sheet=name, cell=ws.cell(r, c).coordinate))
    # S06 sensitivity results typed in instead of recalculated.
    if sheets.get('sensitivity'):
        ws = wbf[sheets['sensitivity']]
        result_cols, base_row = set(), None
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if isinstance(v, str) and any(t in v.upper() for t in ('FIRR', 'FNPV', '内部收益率', '净现值')):
                    result_cols.add(cell.column)
                if isinstance(v, str) and '基准' in v and base_row is None:
                    base_row = cell.row
        static = []
        if base_row:
            for r in range(base_row, ws.max_row + 1):
                for c in result_cols:
                    v = ws.cell(r, c).value
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        static.append(ws.cell(r, c).coordinate)
        if static:
            out.append(finding('SENSITIVITY_NOT_LINKED', f'{len(static)} sensitivity results are typed constants, e.g. {", ".join(static[:5])}',
                               sheet=ws.title))
    # S07 BEP formula and trial table must use the same cost basis.
    if sheets.get('bep'):
        ws = wbf[sheets['bep']]
        bep_row = find_row(ws, '盈亏平衡点')
        tax_row = find_row(ws, '税金')
        bep_uses_tax = False
        if bep_row and tax_row:
            for c in range(3, ws.max_column + 1):
                f = ws.cell(bep_row, c).value
                if isinstance(f, str) and f.startswith('=') and any(rr == tax_row for _, _, _, rr in same_sheet_refs(f)):
                    bep_uses_tax = True
        if bep_uses_tax:
            profit_col = head_row = None
            for row in ws.iter_rows(min_row=bep_row + 1):
                for cell in row:
                    if isinstance(cell.value, str) and cell.value.strip() == '利润':
                        profit_col, head_row = cell.column, cell.row
                        break
                if profit_col:
                    break
            if profit_col:
                tax_cols = {cell.column for row in ws.iter_rows(min_row=head_row, max_row=head_row) for cell in row
                            if isinstance(cell.value, str) and '税' in cell.value}
                f = ws.cell(head_row + 1, profit_col).value
                if isinstance(f, str) and f.startswith('='):
                    def touches_tax(formula, depth=0):
                        for _, rc, _, rr in same_sheet_refs(formula):
                            if rr == tax_row or rc in tax_cols:
                                return True
                            sub = ws.cell(rr, rc).value
                            if depth < 3 and isinstance(sub, str) and sub.startswith('=') and touches_tax(sub, depth + 1):
                                return True
                        return False
                    if not touches_tax(f):
                        out.append(finding('BEP_TRIAL_TABLE_INCONSISTENT',
                                           'BEP formula deducts taxes and surcharges but the trial-table profit does not',
                                           sheet=ws.title, cell=ws.cell(head_row + 1, profit_col).coordinate))
    # S08 static result text and conclusions.
    for key in ('bep', 'balance', 'summary'):
        if not sheets.get(key):
            continue
        ws = wbf[sheets[key]]
        conclusion_col = value_col = None
        for row in ws.iter_rows(max_row=5):
            for cell in row:
                if cell.value == '结论':
                    conclusion_col = cell.column
                if cell.value == '数值':
                    value_col = cell.column
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if not isinstance(v, str) or v.startswith('='):
                    continue
                if conclusion_col and cell.column == conclusion_col and cell.row > 2:
                    out.append(finding('STATIC_INDICATOR_CONCLUSION', f'conclusion "{v}" is typed, not derived from the result',
                                       sheet=ws.title, cell=cell.coordinate))
                elif key == 'summary' and value_col and cell.column == value_col and cell.row > 2:
                    out.append(finding('STATIC_INDICATOR_VALUE', f'value "{v}" is typed text', sheet=ws.title, cell=cell.coordinate))
                elif (re.search(r'\d+(?:\.\d+)?\s*%', v) and '=' not in v
                      and any(t in v for t in CONCLUSION_WORDS)):
                    out.append(finding('STATIC_RESULT_TEXT', f'typed result sentence: {v[:40]}', sheet=ws.title, cell=cell.coordinate))
    # S09/S10/S17 floors and carry-forwards.
    floor_rows = []
    if sheets.get('profit'):
        ws = wbf[sheets['profit']]
        for r in range(1, ws.max_row + 1):
            text = label(ws, r).replace(' ', '')
            if '所得税' in text and not any(t in text for t in ('应纳税所得额', '调整', '税前', '税后', '息税')):
                floor_rows.append((ws, r, 'INCOME_TAX_WITHOUT_LOSS_FLOOR'))
            if '盈余公积' in text and '提取' in text:
                floor_rows.append((ws, r, 'RESERVE_WITHOUT_LOSS_FLOOR'))
            if '弥补' in text and '亏损' in text:
                for c in range(3, ws.max_column + 1):
                    f = ws.cell(r, c).value
                    if isinstance(f, str) and f.startswith('=') and not AGGREGATE_OR_REF.match(f):
                        refs = same_sheet_refs(f)
                        if refs and all(rr == r for _, _, _, rr in refs):
                            out.append(finding('LOSS_CARRYFORWARD_BROKEN',
                                               f'{f} only reads its own row, so earlier losses never reach taxable income',
                                               sheet=ws.title, cell=ws.cell(r, c).coordinate))
                            break
    if sheets.get('revenue_tax'):
        ws = wbf[sheets['revenue_tax']]
        r = find_row(ws, '应纳增值税')
        if r:
            floor_rows.append((ws, r, 'VAT_WITHOUT_CARRYFORWARD'))
    for ws, r, code in floor_rows:
        for c in range(3, ws.max_column + 1):
            f = ws.cell(r, c).value
            if not (isinstance(f, str) and f.startswith('=')) or AGGREGATE_OR_REF.match(f):
                continue
            if not re.search(r'\b(MAX|IF|MIN)\(', f, re.I):
                out.append(finding(code, f'{label(ws, r)}: {f} can turn negative in loss or credit years',
                                   sheet=ws.title, cell=ws.cell(r, c).coordinate))
                break
    # S11 literals and numbers stored as text in calculation sheets.
    param_sheets = {sheets.get('params')} | {n for n in wbf.sheetnames if '概况' in n or '总结' in n}
    for name in wbf.sheetnames:
        if name in param_sheets:
            continue
        ws = wbf[name]
        header = period_header(ws)
        hrow = header[0] if header else 0
        literal_cells, text_cells = [], []
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if isinstance(v, str) and v.startswith('='):
                    body = XSHEET_RE.sub(' ', v[1:])
                    body = re.sub(r'IRR\(([^,()]+),\s*[\d.]+%?\s*\)', r'IRR(\1)', body, flags=re.I)
                    body = re.sub(r'"[^"]*"', ' ', body)
                    body = CELL_RE.sub(' ', body)
                    body = re.sub(r'[A-Z_一-鿿][A-Z0-9_.一-鿿]*', ' ', body, flags=re.I)
                    for lit in re.findall(r'\d+(?:\.\d+)?%?', body):
                        num = float(lit.rstrip('%')) / (100 if lit.endswith('%') else 1)
                        if lit.endswith('%') or round(num, 4) not in ALLOWED_LITERALS:
                            literal_cells.append(f'{cell.coordinate}({lit})')
                            break
                elif isinstance(v, str) and NUMERIC_TEXT.match(v) and cell.column > 1 and cell.row > max(hrow, 3):
                    header_text = ws.cell(3, cell.column).value
                    if not (isinstance(header_text, str) and '序号' in header_text):
                        text_cells.append(cell.coordinate)
        if literal_cells:
            out.append(finding('PARAMETER_LITERAL_IN_FORMULA',
                               f'{len(literal_cells)} formulas embed typed rates/constants, e.g. {", ".join(literal_cells[:6])}', sheet=name))
        if text_cells:
            out.append(finding('NUMBER_STORED_AS_TEXT',
                               f'{len(text_cells)} inputs are text, so SUM skips them, e.g. {", ".join(text_cells[:6])}', sheet=name))
    # S12 conflicting duplicate parameters.
    if sheets.get('params'):
        ws, wv = wbf[sheets['params']], wbv[sheets['params']]
        seen: dict[str, tuple[str, Any]] = {}
        for r in range(1, ws.max_row + 1):
            name = ws.cell(r, 2).value
            if not isinstance(name, str):
                continue
            key = re.sub(r'[（(].*?[）)]|\s', '', name)
            value = wv.cell(r, 3).value
            if not isinstance(value, (int, float)):
                continue
            if key in seen and not close(seen[key][1], value, 1e-9):
                out.append(finding('PARAMETER_CONFLICT', f'{key}: {seen[key][0]}={seen[key][1]} vs C{r}={value}',
                                   sheet=ws.title, cell=f'C{r}'))
            seen.setdefault(key, (f'C{r}', value))
    # S13 row-shifted references into a rate/quantity column.
    for name in wbf.sheetnames:
        ws = wbf[name]
        by_col: dict[int, list] = {}
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith('='):
                    by_col.setdefault(cell.column, []).append(cell)
        for col, cells in by_col.items():
            own: dict[int, int] = {}
            for cell in cells:
                for _, rc, rabs, rr in same_sheet_refs(cell.value):
                    if not rabs and rr == cell.row and rc != col:
                        own[rc] = own.get(rc, 0) + 1
            for cell in cells:
                for _, rc, rabs, rr in same_sheet_refs(cell.value):
                    if rabs or rr == cell.row or own.get(rc, 0) < 3:
                        continue
                    target = ws.cell(rr, rc).value
                    if as_number(target) is not None and not (isinstance(target, str) and target.startswith('=')):
                        out.append(finding('ROW_REFERENCE_SHIFT',
                                           f'{label(ws, cell.row)} uses {ws.cell(rr, rc).coordinate} from another row; siblings use their own row',
                                           sheet=name, cell=cell.coordinate))
    # S14 "minimum"/"maximum" indicators must be MIN/MAX over the years.
    if sheets.get('summary'):
        ws = wbf[sheets['summary']]
        for r in range(1, ws.max_row + 1):
            text = label(ws, r)
            for token, fn in (('最低', 'MIN('), ('最高', 'MAX(')):
                if token not in text:
                    continue
                for c in range(3, ws.max_column + 1):
                    f = ws.cell(r, c).value
                    if isinstance(f, str) and f.startswith('='):
                        if fn not in f.upper():
                            out.append(finding('MIN_MAX_INDICATOR_SINGLE_CELL', f'{text}: {f} reads one year, not {fn[:-1]} over the years',
                                               sheet=ws.title, cell=ws.cell(r, c).coordinate))
                        break
    # S15 funding total must come from the investment estimate.
    if sheets.get('funding'):
        ws = wbf[sheets['funding']]
        for r in range(1, ws.max_row + 1):
            for c in range(3, ws.max_column + 1):
                f = ws.cell(r, c).value
                if isinstance(f, str) and f.startswith('=') and re.search(r'(基础数据|项目概况)[^!]*!\$?C\$?2\b|项目概况[^!]*!\$?B\$?9\b', f):
                    out.append(finding('FUNDING_TOTAL_NOT_LINKED_TO_ESTIMATE',
                                       f'{label(ws, r)}: {f} uses a typed total investment instead of the estimate',
                                       sheet=ws.title, cell=ws.cell(r, c).coordinate))
    # S16 cost behaviour: rows summed as fixed cost must not scale with load.
    if sheets.get('cost'):
        ws = wbf[sheets['cost']]
        fixed_row, load_row = find_row(ws, '固定成本'), find_row(ws, '生产负荷')
        if fixed_row and load_row:
            header = period_header(ws)
            col = min(header[1]) if header else 4
            f = ws.cell(fixed_row, col).value
            rows = set()
            if isinstance(f, str):
                for a, b in re.findall(r'\$?[A-Z]{1,3}\$?(\d+)\s*:\s*\$?[A-Z]{1,3}\$?(\d+)', XSHEET_RE.sub(' ', f)):
                    rows.update(range(int(a), int(b) + 1))
                rows.update(rr for _, _, _, rr in same_sheet_refs(re.sub(r'\$?[A-Z]{1,3}\$?\d+\s*:\s*\$?[A-Z]{1,3}\$?\d+', ' ', f)))
            scaled = []
            for rr in sorted(rows):
                g = ws.cell(rr, col).value
                if isinstance(g, str) and any(r2 == load_row for _, _, _, r2 in same_sheet_refs(g)):
                    scaled.append(label(ws, rr))
            if scaled:
                out.append(finding('COST_BEHAVIOR_INCONSISTENT',
                                   'classified as fixed cost but scaled by production load: ' + '、'.join(scaled),
                                   sheet=ws.title, row=fixed_row))
    return out


def numeric_rules(wbf, wbv, sheets: dict) -> tuple[list[dict], dict]:
    out: list[dict] = []
    facts: dict[str, Any] = {}
    rate = None
    rates: dict[str, float | None] = {}
    if sheets.get('params'):
        wp = wbv[sheets['params']]
        r = find_row(wbf[sheets['params']], '基准收益率')
        rate = as_number(wp.cell(r, 3).value) if r else None
        for tag in ('税前', '税后', '资本金'):
            rt = find_row(wbf[sheets['params']], '基准收益率', tag)
            if rt:
                rates[tag] = as_number(wp.cell(rt, 3).value)
        r = find_row(wbf[sheets['params']], '建设期')
        facts['construction_years'] = int(as_number(wp.cell(r, 3).value) or 0) if r else 0
    facts['discount_rate'] = rate
    rates[''] = rate
    # N01 balance identity
    if sheets.get('balance'):
        ws, wv = wbf[sheets['balance']], wbv[sheets['balance']]
        header = period_header(ws)
        a_row = find_row(ws, '资产', exclude=('负债', '净值', '流动'))
        le_row = find_row(ws, '负债及所有者权益') or find_row(ws, '负债和所有者权益')
        if header and a_row and le_row:
            for c, p in header[1].items():
                a, le = as_number(wv.cell(a_row, c).value), as_number(wv.cell(le_row, c).value)
                if a is not None and le is not None and not close(a, le, DEFAULT_TOL['amount']):
                    out.append(finding('BALANCE_SHEET_NOT_BALANCED', f'period {p}: assets {a} vs {le}', sheet=ws.title, period=p))
    # N02 cumulative surplus
    if sheets.get('plan_cf'):
        ws, wv = wbf[sheets['plan_cf']], wbv[sheets['plan_cf']]
        header = period_header(ws)
        r = find_row(ws, '累计盈余资金')
        if header and r:
            values = [(p, as_number(wv.cell(r, c).value)) for c, p in sorted(header[1].items())]
            facts['cumulative_surplus_min'] = min((v for _, v in values if v is not None), default=None)
            for p, v in values:
                if v is not None and v < -DEFAULT_TOL['amount']:
                    out.append(finding('CUMULATIVE_SURPLUS_NEGATIVE', f'period {p}: {v}', sheet=ws.title, period=p))
    # N03 indicators recomputed from the displayed cash flows
    for key, rows in (('project_cf', (('所得税前净现金流量', '税前'), ('所得税后净现金流量', '税后'))),
                      ('equity_cf', (('净现金流量', ''),))):
        if not sheets.get(key) or rate is None:
            continue
        ws, wv = wbf[sheets[key]], wbv[sheets[key]]
        header = period_header(ws)
        if not header:
            continue
        cols = [c for c, _ in sorted(header[1].items(), key=lambda x: x[1])]
        timing = 'end_of_period'
        for row in ws.iter_rows():
            for cell in row:
                f = cell.value
                if isinstance(f, str) and 'NPV(' in f.upper():
                    m = re.search(r'NPV\([^,]+,\s*\$?([A-Z]{1,3})', f, re.I)
                    if m and col_index(m.group(1).upper()) == cols[0] + 1:
                        timing = 'first_period_t0'
        for flow_label, tag in rows:
            r = find_row(ws, flow_label, exclude=('累计', '折现'))
            if not r:
                continue
            rate = rates.get(tag if key == 'project_cf' else '资本金') or rates.get('')
            flows = row_series(wv, r, cols)
            calc = {'财务净现值': npv(rate, flows, timing), '内部收益率': irr(flows),
                    '静态投资回收期': payback(flows), '动态投资回收期': payback(discounted(rate, flows, timing))}
            facts[f'{ws.title}:{flow_label}'] = {k: (round(v, 6) if v is not None else None) for k, v in calc.items()}
            for name, value in calc.items():
                rr = None
                for r2 in range(1, ws.max_row + 1):
                    text = label(ws, r2)
                    if name in text and (not tag or tag in text):
                        rr = r2
                        break
                if not rr:
                    continue
                reported, rc = first_value(wv, rr)
                tol = DEFAULT_TOL['rate'] if name == '内部收益率' else DEFAULT_TOL['years'] if '回收期' in name else 0.05
                if reported is not None and not close(reported, value, tol):
                    out.append(finding('INDICATOR_RECOMPUTE_MISMATCH',
                                       f'{label(ws, rr)} shows {round(reported, 6)}, the displayed cash flows give {value if value is None else round(value, 6)} ({timing})',
                                       sheet=ws.title, cell=ws.cell(rr, rc).coordinate))
    # N04 funding source = use
    if sheets.get('funding'):
        ws, wv = wbf[sheets['funding']], wbv[sheets['funding']]
        src = find_row(ws, '资金筹措')
        uses = [find_row(ws, t) for t in ('建设投资', '建设期利息', '流动资金')]
        if src and all(uses):
            for c in range(3, ws.max_column + 1):
                s = as_number(wv.cell(src, c).value)
                u = [as_number(wv.cell(r, c).value) for r in uses]
                if s is None or any(x is None for x in u) or ws.cell(2, c).value == '占比' or ws.cell(3, c).value == '占比':
                    continue
                if not close(s, sum(u), DEFAULT_TOL['amount']):
                    out.append(finding('FUNDING_SOURCE_USE_MISMATCH', f'column {get_column_letter(c)}: sources {s} vs uses {sum(u)}',
                                       sheet=ws.title))
    # N05 the loan balance at the end of construction must carry the capitalized construction interest
    if sheets.get('funding') and sheets.get('loan') and facts.get('construction_years'):
        wf, wfv = wbf[sheets['funding']], wbv[sheets['funding']]
        r = find_row(wf, '建设期利息', exclude=('借款',))
        total_idc = as_number(wfv.cell(r, 3).value) if r else None
        wl, wlv = wbf[sheets['loan']], wbv[sheets['loan']]
        header = period_header(wl)
        draw_row = next((rr for rr in range(1, wl.max_row + 1)
                         if '当年' in label(wl, rr) and ('借款' in label(wl, rr) or '贷款' in label(wl, rr))), None)
        close_row = find_row(wl, '年末', '余额')
        if total_idc and total_idc > DEFAULT_TOL['amount'] and header and draw_row and close_row:
            build_cols = sorted(c for c, p in header[1].items() if p <= facts['construction_years'])
            draws = sum(as_number(wlv.cell(draw_row, c).value) or 0 for c in build_cols)
            balance = as_number(wlv.cell(close_row, build_cols[-1]).value) or 0
            if not close(balance, draws + total_idc, DEFAULT_TOL['amount']):
                out.append(finding('CONSTRUCTION_INTEREST_NOT_IN_LOAN_SCHEDULE',
                                   f'loan balance at end of construction {round(balance, 4)} vs draws {round(draws, 4)} + capitalized interest {round(total_idc, 4)}',
                                   sheet=wl.title, row=close_row))
    # N06 negative taxes
    for key, tokens in (('profit', ('所得税',)), ('revenue_tax', ('应纳增值税', '税金及附加', '城市维护建设税'))):
        if not sheets.get(key):
            continue
        ws, wv = wbf[sheets[key]], wbv[sheets[key]]
        header = period_header(ws)
        if not header:
            continue
        for token in tokens:
            r = find_row(ws, token, exclude=('应纳税所得额', '息税'))
            if not r:
                continue
            neg = [p for c, p in header[1].items() if (as_number(wv.cell(r, c).value) or 0) < -DEFAULT_TOL['amount']]
            if neg:
                out.append(finding('NEGATIVE_TAX_VALUE', f'{label(ws, r)} negative in periods {neg}', sheet=ws.title, row=r))
    # N07 working capital must follow the production load
    if sheets.get('project_cf') and sheets.get('cost'):
        ws, wv = wbf[sheets['project_cf']], wbv[sheets['project_cf']]
        wc, wcv = wbf[sheets['cost']], wbv[sheets['cost']]
        h1, h2 = period_header(ws), period_header(wc)
        wr, lr = find_row(ws, '流动资金', exclude=('回收',)), find_row(wc, '生产负荷')
        if h1 and h2 and wr and lr:
            loads = {p: as_number(wcv.cell(lr, c).value) for c, p in h2[1].items()}
            op = [p for p, v in loads.items() if v is not None and v > 0]
            ramp = any(0 < (loads[p] or 0) < 1 for p in op)
            outflow_op = [as_number(wv.cell(wr, c).value) or 0 for c, p in h1[1].items() if p in op]
            if ramp and op and all(abs(x) <= DEFAULT_TOL['amount'] for x in outflow_op):
                out.append(finding('WORKING_CAPITAL_NOT_LOAD_LINKED',
                                   'production ramps up but no working capital is added in operating years',
                                   sheet=ws.title, row=wr))
    return out, facts


def _operating_periods(wbf, wbv, sheets: dict, header: dict[int, int]) -> tuple[set[int], int | None]:
    """Operating periods (load > 0, else construction < p <= calculation period) and the calculation period."""
    n = None
    if sheets.get('params'):
        r = find_row(wbf[sheets['params']], '计算期', exclude=('评价基准', '标志', '时点'))
        n = as_number(wbv[sheets['params']].cell(r, 3).value) if r else None
        n = int(n) if n else None
    op: set[int] = set()
    if sheets.get('cost'):
        wc, wcv = wbf[sheets['cost']], wbv[sheets['cost']]
        h, lr = period_header(wc), find_row(wc, '生产负荷')
        if h and lr:
            op = {p for c, p in h[1].items() if (as_number(wcv.cell(lr, c).value) or 0) > 0}
    if not op and n:
        build = 0
        if sheets.get('params'):
            r = find_row(wbf[sheets['params']], '建设期')
            build = int(as_number(wbv[sheets['params']].cell(r, 3).value) or 0) if r else 0
        op = {p for p in header.values() if build < p <= n}
    if n is None and op:
        n = max(op)
    return op, n


def _block_rows(ws, start: int, end: int) -> dict[str, int]:
    rows = {}
    for r in range(start, end):
        text = label(ws, r).replace(' ', '')
        if text and text not in rows:
            rows[text] = r
    return rows


def _sensitivity_blocks(ws, wv=None) -> tuple[dict[int, int] | None, list[tuple[str, int, int]]]:
    """Year columns of the per-scenario recalculation area and its blocks (label, first row, end row)."""
    year_row = next((r for r in range(1, ws.max_row + 1) if label(ws, r).replace(' ', '') == '年份'), None)
    if not year_row:
        return None, []
    cols = {}
    for c in range(3, ws.max_column + 1):
        n = as_number((wv or ws).cell(year_row, c).value)
        if n is not None and float(n).is_integer() and 0 < n < 100:
            cols[c] = int(n)
    starts = [(label(ws, r), r) for r in range(year_row + 1, ws.max_row + 1) if '方案：' in label(ws, r) or '方案:' in label(ws, r)]
    blocks = [(name, r, starts[i + 1][1] if i + 1 < len(starts) else ws.max_row + 1) for i, (name, r) in enumerate(starts)]
    return (cols or None), blocks


def working_capital_terminal_rules(wbf, wbv, sheets: dict) -> list[dict]:
    """FM-06: working capital is put in during operation and recovered once, at the end of the calculation period.

    WORKING_CAPITAL_TERMINAL_DOUBLE_RECOVERY fires when (a) the increase is negative or non-zero outside the
    operating periods (the year after the calculation period drops working capital to 0 and books a second
    recovery), (b) the recovery row is non-zero in more than one period, or (c) total investment differs from
    total recovery. Checked in the working-capital table, the project / equity cash-flow tables and every
    scenario block of the sensitivity sheet (cases 10-08, 11-03)."""
    out: list[dict] = []
    tol = DEFAULT_TOL['amount']
    code = 'WORKING_CAPITAL_TERMINAL_DOUBLE_RECOVERY'

    def check(where: str, sheet: str, header: dict[int, int], wv, inc_row: int | None, rec_row: int | None,
              op: set[int], n: int | None, wc_row: int | None = None):
        if not inc_row:
            return
        inc = {p: as_number(wv.cell(inc_row, c).value) or 0.0 for c, p in header.items()}
        outside = [p for p, v in sorted(inc.items()) if op and p not in op and abs(v) > tol]
        negative_outside = [p for p in outside if inc[p] < -tol]
        if negative_outside:
            out.append(finding(code, f'{where}: working-capital increase is negative in non-operating periods {negative_outside} '
                                     f'({[round(inc[p], 4) for p in negative_outside]}), a second recovery', sheet=sheet, row=inc_row))
        elif outside:
            out.append(finding(code, f'{where}: working-capital increase is non-zero outside the operating periods {outside}',
                               sheet=sheet, row=inc_row))
        recovered = None
        if rec_row:
            rec = {p: as_number(wv.cell(rec_row, c).value) or 0.0 for c, p in header.items()}
            hits = [p for p, v in sorted(rec.items()) if abs(v) > tol]
            if len(hits) > 1:
                out.append(finding(code, f'{where}: working capital is recovered in {len(hits)} periods {hits}', sheet=sheet, row=rec_row))
            if n and any(p > n for p in hits):
                out.append(finding(code, f'{where}: working capital recovered after the calculation period {n}: {[p for p in hits if p > n]}',
                                   sheet=sheet, row=rec_row))
            recovered = sum(rec.values())
        elif wc_row and n:
            col = next((c for c, p in header.items() if p == n), None)
            recovered = as_number(wv.cell(wc_row, col).value) if col else None
        invested = sum(inc.values())
        if recovered is not None and not close(invested, recovered, max(tol, 1e-6 * abs(invested))):
            out.append(finding(code, f'{where}: working capital invested {round(invested, 4)} vs recovered {round(recovered, 4)}',
                               sheet=sheet, row=rec_row or inc_row))

    for key, inc_tokens, rec_tokens in (('working_capital', ('增加额',), None),
                                        ('project_cf', ('流动资金',), ('回收流动资金',)),
                                        ('equity_cf', ('流动资金',), ('回收流动资金',))):
        if not sheets.get(key):
            continue
        ws, wv = wbf[sheets[key]], wbv[sheets[key]]
        header = period_header(ws)
        if not header:
            continue
        op, n = _operating_periods(wbf, wbv, sheets, header[1])
        inc_row = find_row(ws, *inc_tokens, exclude=('回收', '借款', '资本金', '估算'))
        if key == 'working_capital':
            inc_row = find_row(ws, '流动资金', '增加额')
        rec_row = find_row(ws, *rec_tokens) if rec_tokens else None
        if key == 'equity_cf' and not inc_row and not rec_row:
            continue
        check(ws.title, ws.title, header[1], wv, inc_row, rec_row, op, n)
    if sheets.get('sensitivity'):
        ws, wv = wbf[sheets['sensitivity']], wbv[sheets['sensitivity']]
        cols, blocks = _sensitivity_blocks(ws, wv)
        if cols:
            op, n = _operating_periods(wbf, wbv, sheets, cols)
            for name, start, end in blocks:
                rows = _block_rows(ws, start, end)
                inc_row = next((r for t, r in rows.items() if '流动资金增加额' in t), None)
                wc_row = rows.get('流动资金')
                rec_row = next((r for t, r in rows.items() if '回收流动资金' in t), None)
                check(f'{ws.title} {name}', ws.title, cols, wv, inc_row, rec_row, op, n, wc_row=wc_row)
    return out


def sensitivity_workbook_rules(wbf, wbv, sheets: dict) -> list[dict]:
    """FM-30 in workbook mode (cases 10-09, 12-D19, 12-D30).

    - every scenario block's IRR / NPV must equal a recomputation of that block's own after-tax cash flows
      (INDICATOR_RECOMPUTE_MISMATCH, per scenario, not just the main table);
    - the base scenario (0% change) must reproduce the project cash-flow table: same yearly after-tax flows and
      the same FIRR / FNPV as reported there (SENSITIVITY_BASE_MISMATCH)."""
    out: list[dict] = []
    if not sheets.get('sensitivity'):
        return out
    ws, wv = wbf[sheets['sensitivity']], wbv[sheets['sensitivity']]
    cols, blocks = _sensitivity_blocks(ws, wv)
    if not cols or not blocks:
        return out
    year_cols = [c for c, _ in sorted(cols.items(), key=lambda x: x[1])]
    params = wbf[sheets['params']] if sheets.get('params') else None
    after_rate = None
    if params is not None:
        r = find_row(params, '基准收益率', '税后') or find_row(params, '基准收益率')
        after_rate = as_number(wbv[sheets['params']].cell(r, 3).value) if r else None
    main_flows = main_irr = main_npv = None
    if sheets.get('project_cf'):
        pf, pv = wbf[sheets['project_cf']], wbv[sheets['project_cf']]
        ph = period_header(pf)
        fr = find_row(pf, '所得税后净现金流量', exclude=('累计', '折现'))
        if ph and fr:
            main_flows = {p: as_number(pv.cell(fr, c).value) or 0.0 for c, p in ph[1].items()}
        ir = find_row(pf, '内部收益率', '税后')
        nr = find_row(pf, '净现值', '税后')
        main_irr = first_value(pv, ir)[0] if ir else None
        main_npv = first_value(pv, nr)[0] if nr else None
    for name, start, end in blocks:
        rows = _block_rows(ws, start, end)
        flow_row = next((r for t, r in rows.items() if '所得税后净现金流量' in t), None)
        irr_row = next((r for t, r in rows.items() if 'IRR' in t.upper() or '内部收益率' in t), None)
        npv_row = next((r for t, r in rows.items() if '净现值' in t or 'NPV' in t.upper()), None)
        if not flow_row:
            continue
        flows = [as_number(wv.cell(flow_row, c).value) or 0.0 for c in year_cols]
        timing = 'end_of_period'
        rate = after_rate
        if npv_row:
            for c in range(3, ws.max_column + 1):
                f = ws.cell(npv_row, c).value
                if isinstance(f, str) and 'NPV(' in f.upper():
                    m = re.search(r'NPV\(([^,]+),\s*\$?([A-Z]{1,3})', f, re.I)
                    if m and col_index(m.group(2).upper()) == year_cols[0] + 1:
                        timing = 'first_period_t0'
                    if m:
                        ref = m.group(1).strip()
                        if '!' in ref:
                            sh, cell = ref.rsplit('!', 1)
                            sh = sh.strip("'")
                            if sh in wbv.sheetnames:
                                rate = as_number(wbv[sh][cell.replace('$', '')].value) or rate
                    break
        calc = {'IRR': irr(flows), 'NPV': npv(rate, flows, timing) if rate is not None else None}
        for key, row, tol in (('IRR', irr_row, DEFAULT_TOL['rate']), ('NPV', npv_row, 0.05)):
            if not row or calc[key] is None:
                continue
            reported, rc = first_value(wv, row)
            if reported is not None and not close(reported, calc[key], tol):
                out.append(finding('INDICATOR_RECOMPUTE_MISMATCH',
                                   f'{name}: cached {key} {round(reported, 6)}, its own cash flows give {round(calc[key], 6)} ({timing})',
                                   sheet=ws.title, cell=ws.cell(row, rc).coordinate))
        if '基准' in name and main_flows:
            diff = [p for c, p in sorted(cols.items(), key=lambda x: x[1])
                    if p in main_flows and not close(as_number(wv.cell(flow_row, c).value) or 0.0, main_flows[p], DEFAULT_TOL['amount'])]
            if diff:
                out.append(finding('SENSITIVITY_BASE_MISMATCH',
                                   f'{name}: after-tax cash flows differ from {sheets["project_cf"]} in periods {diff[:10]}',
                                   sheet=ws.title, row=flow_row))
            for key, main_value, tol in (('IRR', main_irr, DEFAULT_TOL['rate']), ('NPV', main_npv, 0.05)):
                row = irr_row if key == 'IRR' else npv_row
                reported = first_value(wv, row)[0] if row else None
                if reported is not None and main_value is not None and not close(reported, main_value, tol):
                    out.append(finding('SENSITIVITY_BASE_MISMATCH',
                                       f'{name}: base {key} {round(reported, 6)} vs main table {round(main_value, 6)}',
                                       sheet=ws.title, row=row))
    return out


# Sample content of the designated template (manifest: sample values are untrusted input and must be replaced).
SAMPLE_RESIDUE_MARKERS = ('样例', '仅为演示', '讲课', '教学说明', '教学参考', '指定财务模板第二版')
SAMPLE_RESIDUE_PATTERN = re.compile(r'产品\s*[AB]|[AB]\s*/?\s*[AB]?\s*型|机床|加工中心|精密金属零件')
_TEMPLATE_SAMPLE_CACHE: dict[str, set[str]] = {}


def designated_template_path() -> Path:
    return Path(__file__).resolve().parents[2] / 'beiming-writing' / 'assets' / 'feasibility-financial-template' / '讲课测算专用.xlsx'


def designated_template_sha() -> str | None:
    manifest = Path(__file__).resolve().parents[2] / 'beiming-writing' / 'references' / 'feasibility-financial-template-manifest.json'
    try:
        return json.loads(manifest.read_text(encoding='utf-8')).get('runtime_asset_sha256')
    except (OSError, ValueError):
        return None


def template_sample_texts(template: Path) -> set[str]:
    key = str(template)
    if key not in _TEMPLATE_SAMPLE_CACHE:
        texts: set[str] = set()
        if template.is_file():
            from openpyxl import load_workbook
            for ws in load_workbook(template).worksheets:
                for row in ws.iter_rows():
                    for cell in row:
                        v = cell.value
                        if isinstance(v, str) and not v.startswith('=') and SAMPLE_RESIDUE_PATTERN.search(v):
                            texts.add(v.strip())
        _TEMPLATE_SAMPLE_CACHE[key] = texts
    return _TEMPLATE_SAMPLE_CACHE[key]


def template_residue_rules(wbf, template: Path | None = None) -> list[dict]:
    """TEMPLATE_SAMPLE_RESIDUE (case 10-03): a working copy still carries the template's sample text —
    the source layer '样例', editing notes, or verbatim sample labels such as '产品A收入' / '线切割机床'."""
    samples = template_sample_texts(template or designated_template_path())
    hits: list[str] = []
    for ws in wbf.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if not isinstance(v, str) or v.startswith('='):
                    continue
                text = v.strip()
                if any(m in text for m in SAMPLE_RESIDUE_MARKERS) or text in samples:
                    hits.append(f'{ws.title}!{cell.coordinate}="{text[:30]}"')
    if not hits:
        return []
    return [finding('TEMPLATE_SAMPLE_RESIDUE', f'{len(hits)} cells keep template sample text, e.g. {"; ".join(hits[:6])}',
                    count=len(hits))]


def delivery_rules(path: Path) -> list[dict]:
    """Error results and text used in arithmetic (shared with beiming-delivery-qa/validate_excel_delivery.py)."""
    qa_dir = Path(__file__).resolve().parents[2] / 'beiming-delivery-qa' / 'scripts'
    if str(qa_dir) not in sys.path:
        sys.path.insert(0, str(qa_dir))
    try:
        import validate_excel_delivery as delivery
    except ImportError:
        return [finding('DELIVERY_CHECK_UNAVAILABLE', 'beiming-delivery-qa/scripts/validate_excel_delivery.py not found; install all 11 skills')]
    out = []
    for item in delivery.validate(path)['findings']:
        if item['code'] == 'FORMULA_CACHE_MISSING':
            continue  # reported below with the numeric-check threshold
        out.append(finding(item['code'], f"{item['count']} cells, e.g. {'; '.join(item['examples'][:4])}"))
    return out


def workbook_audit(path: Path, profile: str = 'fs_template', check_template_residue: bool = False) -> dict:
    """check_template_residue (CLI --project-copy): also report TEMPLATE_SAMPLE_RESIDUE on a project working copy."""
    from openpyxl import load_workbook
    wbf = load_workbook(path, data_only=False)
    wbv = load_workbook(path, data_only=True)
    sheets = {key: find_sheet(wbf, key) for key in CORE_SHEETS}
    findings: list[dict] = []
    missing = [k for k, v in sheets.items() if v is None]
    if profile == 'fs_template' and missing:
        findings.append(finding('CORE_SHEET_NOT_FOUND', 'missing template sheets: ' + ', '.join(missing)))
    findings += static_rules(wbf, wbv, sheets)
    findings += delivery_rules(Path(path))
    import hashlib
    workbook_sha = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    is_designated_template = workbook_sha == designated_template_sha()
    if check_template_residue and not is_designated_template:
        findings += template_residue_rules(wbf)
    formula_cells = cached = 0
    for name in wbf.sheetnames:
        for row in wbf[name].iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith('='):
                    formula_cells += 1
                    if wbv[name][cell.coordinate].value is not None:
                        cached += 1
    numeric_ran = formula_cells > 0 and cached / formula_cells >= 0.5
    facts: dict = {}
    if numeric_ran:
        extra, facts = numeric_rules(wbf, wbv, sheets)
        findings += extra
        findings += working_capital_terminal_rules(wbf, wbv, sheets)
        findings += sensitivity_workbook_rules(wbf, wbv, sheets)
    else:
        findings.append(finding('FORMULA_CACHE_MISSING',
                                'numeric reconciliations need values recalculated and saved by WPS/Excel'))
    codes: dict[str, int] = {}
    for item in findings:
        codes[item['code']] = codes.get(item['code'], 0) + 1
    facts['is_designated_template'] = is_designated_template
    return {'status': 'PASS' if not findings else 'FAIL', 'mode': 'workbook', 'profile': profile,
            'workbook': str(path), 'workbook_sha256': workbook_sha, 'sheets': sheets, 'numeric_checks_ran': numeric_ran,
            'finding_counts': codes, 'facts': facts, 'findings': findings,
            'limits': 'Finds method and reconciliation defects; assumptions, policy rates and sources need independent review.'}


# ---------------------------------------------------------------- self test

EXPECTED_TEMPLATE_CODES = {
    'BALANCE_SHEET_PLUG_CONSTANT', 'NPV_RATE_LITERAL', 'DISCOUNT_TIMING_INCONSISTENT', 'PAYBACK_YEAR_HARDCODED',
    'SENSITIVITY_NOT_LINKED', 'BEP_TRIAL_TABLE_INCONSISTENT', 'STATIC_INDICATOR_CONCLUSION', 'STATIC_RESULT_TEXT',
    'INCOME_TAX_WITHOUT_LOSS_FLOOR', 'RESERVE_WITHOUT_LOSS_FLOOR', 'LOSS_CARRYFORWARD_BROKEN', 'VAT_WITHOUT_CARRYFORWARD',
    'PARAMETER_LITERAL_IN_FORMULA', 'PARAMETER_CONFLICT', 'ROW_REFERENCE_SHIFT',
    'MIN_MAX_INDICATOR_SINGLE_CELL', 'FUNDING_TOTAL_NOT_LINKED_TO_ESTIMATE', 'COST_BEHAVIOR_INCONSISTENT',
    'INDICATOR_RECOMPUTE_MISMATCH', 'CONSTRUCTION_INTEREST_NOT_IN_LOAN_SCHEDULE', 'WORKING_CAPITAL_NOT_LOAD_LINKED',
    'WORKING_CAPITAL_TERMINAL_DOUBLE_RECOVERY',
}


def self_test() -> dict:
    root = Path(__file__).resolve().parents[2]
    retired = Path(__file__).resolve().parent / 'fixtures' / 'lecture-template-v1-20260822.xlsx'
    current = root / 'beiming-writing' / 'assets' / 'feasibility-financial-template' / '讲课测算专用.xlsx'
    report = workbook_audit(retired)
    found = set(report['finding_counts'])
    missing = sorted(EXPECTED_TEMPLATE_CODES - found)
    rows = [{'id': 'AM1', 'name': 'retired v1 template defects are all detected', 'matched': report['status'] == 'FAIL' and not missing,
             'missing_codes': missing}]
    current_report = workbook_audit(current)
    rows.append({'id': 'AM0', 'name': 'current designated template passes', 'matched': current_report['status'] == 'PASS',
                 'finding_counts': current_report['finding_counts']})
    clean = {'schema': SERIES_SCHEMA, 'timing_convention': 'end_of_period', 'discount_rate': 0.08,
             'cash_flows': {'project_after_tax': [-1000, 300, 400, 500, 300]}}
    flows = clean['cash_flows']['project_after_tax']
    clean['reported'] = {'project_after_tax': {'fnpv': npv(0.08, flows, 'end_of_period'), 'firr': irr(flows),
                                               'static_payback': payback(flows)}}
    rows.append({'id': 'AM2', 'name': 'consistent series passes', 'matched': series_audit(clean)['status'] == 'PASS'})
    bad = json.loads(json.dumps(clean))
    bad['reported']['project_after_tax']['fnpv'] = npv(0.08, flows, 'first_period_t0')
    rows.append({'id': 'AM3', 'name': 'NPV computed on the wrong timing is caught',
                 'matched': series_audit(bad)['status'] == 'FAIL'})
    errors = [r['id'] for r in rows if not r['matched']]
    return {'status': 'PASS' if not errors else 'FAIL', 'checks': len(rows), 'rows': rows, 'errors': errors,
            'template_finding_counts': report['finding_counts']}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--workbook', type=Path)
    group.add_argument('--series', type=Path)
    group.add_argument('--self-test', action='store_true')
    parser.add_argument('--series-map', type=Path, help='with --workbook: read a commercial model through a BEIMING_FIN_SERIES_MAP_V1 map')
    parser.add_argument('--profile', choices=('fs_template', 'generic'), default='fs_template')
    parser.add_argument('--project-copy', action='store_true',
                        help='the workbook is a project working copy of the designated template: also report TEMPLATE_SAMPLE_RESIDUE')
    parser.add_argument('--output', type=Path, help='also write the JSON report here')
    args = parser.parse_args()
    if args.self_test:
        report = self_test()
    elif args.workbook and args.series_map:
        try:
            mapping = json.loads(args.series_map.read_text(encoding='utf-8'))
            report = series_audit(series_from_map(mapping, args.workbook))
            report['mode'] = 'series_map'
        except (OSError, ValueError, KeyError, TypeError) as exc:
            report = {'status': 'FAIL', 'mode': 'series_map', 'findings': [finding('SERIES_MAP_INVALID', str(exc))]}
    elif args.workbook:
        if not args.workbook.is_file():
            report = {'status': 'FAIL', 'findings': [finding('WORKBOOK_MISSING', str(args.workbook))]}
        else:
            report = workbook_audit(args.workbook, args.profile, check_template_residue=args.project_copy)
    else:
        try:
            model = json.loads(args.series.read_text(encoding='utf-8'))
            report = series_audit(model)
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            report = {'status': 'FAIL', 'mode': 'series', 'findings': [finding('SERIES_INVALID', f'{type(exc).__name__}: {exc}')]}
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(text + '\n', encoding='utf-8')
    print(text)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
