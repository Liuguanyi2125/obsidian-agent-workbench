#!/usr/bin/env python3
"""Synthetic contract fixtures only. No receipt proves real WPS/Excel actions or project QA."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
import sys
import subprocess
import hashlib
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from unittest.mock import patch

from openpyxl import Workbook

import validate_commercial_finance_first as cf
import validate_feasibility_finance_first as fs

FIXTURE_NOTICE = 'Synthetic test fixture only; not native action, independent project review, or delivery evidence.'
SERIES_ROWS = {
    'profit.revenue': [0, 0, 0], 'profit.taxes_and_surcharges': [0, 0, 0], 'profit.total_cost': [20, 20, 20],
    'profit.subsidy': [0, 0, 0], 'profit.total_profit': [-20, -20, -20], 'profit.income_tax': [0, 0, 0],
    'profit.net_profit': [-20, -20, -20],
    'plan.net_cash_flow': [50, -20, -20], 'plan.cumulative_surplus': [50, 30, 10],
    'funding.sources_total': [50, 0, 0], 'funding.uses_total': [50, 0, 0],
    'loan.opening': [0, 30, 20], 'loan.drawdown': [30, 0, 0], 'loan.repayment': [0, 10, 10], 'loan.closing': [30, 20, 10],
    'ds.ebit': [5, 6, 7], 'ds.ebitda': [8, 9, 10], 'ds.income_tax': [0, 0, 0], 'ds.interest_due': [1, 1, 1],
    'ds.principal_due': [0, 10, 10],
    'plan.cumulative_negative': [50, -30, -50], 'loan.closing_wrong': [30, 25, 10],
}
WHEN = '2026-09-27T00:00:00+08:00'


class Fixture:
    def __init__(self, root, document_type='business_plan', equity=False, debt=False):
        self.root, self.document_type = root, document_type
        self.root.mkdir(parents=True, exist_ok=True)
        self.workbook = root / 'synthetic-model.xlsx'
        wb = Workbook(); ws = wb.active; ws.title = 'Model'
        ws['A1'] = 10
        for cell, formula in {'B1': '=A1*2', 'B2': '=A1-30', 'B3': '=A1*0', 'B4': '=A1+5'}.items():
            ws[cell] = formula
        series = wb.create_sheet('Series')
        self.series_rows = {}
        for row, (name, values) in enumerate(SERIES_ROWS.items(), start=1):
            series.cell(row, 1, name)
            for col, value in enumerate(values, start=2):
                series.cell(row, col, value)
            self.series_rows[name] = row
        wb.save(self.workbook); wb.close()
        with zipfile.ZipFile(self.workbook) as archive:
            entries = [(info, archive.read(info.filename)) for info in archive.infolist()]
        with zipfile.ZipFile(self.workbook, 'w') as archive:
            for info, data in entries:
                if info.filename.startswith('xl/worksheets/') and info.filename.endswith('.xml'):
                    xml = ET.fromstring(data)
                    for cell in xml.findall('.//s:c', fs.NS):
                        if cell.find('s:f', fs.NS) is not None:
                            value = cell.find('s:v', fs.NS)
                            if value is None:
                                value = ET.SubElement(cell, '{' + fs.NS['s'] + '}v')
                            value.text = {'B1': '20', 'B2': '-20', 'B3': '0', 'B4': '15'}[cell.get('r')]
                    data = ET.tostring(xml)
                archive.writestr(info, data)
        source = root / 'synthetic-budget-source.md'; source.write_text(FIXTURE_NOTICE)
        observation = root / 'synthetic-native-observation.txt'; observation.write_text(FIXTURE_NOTICE + '\nOpen/recalculate/save fixture.')
        inputs = {'schema': cf.INPUTS_SCHEMA, 'artifact_role': 'financial_inputs',
                  'document_type': document_type, 'fixture_notice': FIXTURE_NOTICE,
                  'financing_structure': {'equity': equity, 'debt': debt},
                  'sources': [{'id': 'budget', 'locator': 'synthetic budget, line 1',
                               'basis': 'design_assumption', 'artifact': fs.reference(source)}],
                  'parameters': [{'name': 'volume', 'value': 10, 'definition': 'budgeted service count',
                                  'unit': 'services', 'period': 'year 1', 'tax_basis': 'tax excluded',
                                  'entity': 'new business', 'scenario': 'base', 'source_ids': ['budget'],
                                  'targets': [{'sheet': 'Model', 'cell': 'A1'}]}]}
        self.inputs = self.write('inputs.json', inputs)
        metrics = [{'name': name, 'value': value, 'unit': 'CNY', 'period': 'year 1',
                    'target': {'sheet': 'Model', 'cell': cell}} for name, value, cell in
                   [('budget', 20, 'B1'), ('loss', -20, 'B2'), ('revenue', 0, 'B3'), ('downside funding', 15, 'B4')]]
        results = {'schema': cf.RESULTS_SCHEMA, 'artifact_role': 'financial_results',
                   'document_type': document_type, 'fixture_notice': FIXTURE_NOTICE,
                   'workbook_sha256': fs.sha(self.workbook), 'inputs_sha256': fs.sha(self.inputs), 'model_revision': 1,
                   'scenarios': [{'kind': kind, 'assumptions': 'Synthetic budget and stress contract values',
                                  'metrics': metrics} for kind in ('base', 'downside')]}
        self.results = self.write('results.json', results)
        functions = {}
        for index, key in enumerate(cf.FUNCTIONS[document_type]):
            applicable = key not in ('equity_terms', 'debt_service') or (equity if key == 'equity_terms' else debt)
            item = {'economic_judgement': FIXTURE_NOTICE + ' This record exercises a function proof field.',
                    'applicability_reviewed': True}
            if applicable:
                item.update(status='implemented', source_economic_duties=['budget economic role'],
                            source_ids=['budget'], targets=[{'sheet': 'Model', 'cell': 'B' + str(index % 4 + 1)}])
            else:
                item.update(status='not_applicable', applicability_reason='No ' + key + ' in the input financing structure.')
            functions[key] = item
        economic = {'status': 'PASS', 'independent': True, 'fixture_notice': FIXTURE_NOTICE,
                    'reviewer': 'synthetic reviewer', 'document_type': document_type, 'model_revision': 1,
                    'workbook_sha256': fs.sha(self.workbook), 'inputs_sha256': fs.sha(self.inputs),
                    'results_sha256': fs.sha(self.results), 'missing_required_functions_count': 0,
                    'all_source_economic_roles_reviewed': True, 'source_role_reviews': {'budget': FIXTURE_NOTICE},
                    'functions': functions}
        self.economic = self.write('economic.json', economic)
        self.series_map = self.write('series-map.json', self.build_map(document_type, debt))
        caches = fs.inspect_cache(self.workbook)
        self.native = self.write('native.json', {'status': 'PASS', 'engine': 'WPS', 'fixture_notice': FIXTURE_NOTICE,
                    'workbook_sha256': fs.sha(self.workbook), 'cache_signature_sha256': caches['cache_signature_sha256'],
                    'formula_error_count': 0, 'evidence_origin': 'native_application_observation',
                    'observer': 'synthetic observer', 'observed_actions': ['open', 'recalculate', 'save'],
                    'observed_at': WHEN, 'observation_artifacts': [fs.reference(observation)]})
        self.review = self.write('review.json', {'status': 'PASS', 'independent': True, 'fixture_notice': FIXTURE_NOTICE,
                    'financial_stage': 'initial_model', 'document_type': document_type, 'model_revision': 1,
                    'reviewer': 'synthetic reviewer', 'workbook_sha256': fs.sha(self.workbook),
                    'inputs_sha256': fs.sha(self.inputs), 'results_sha256': fs.sha(self.results),
                    'economic_function_completion_report': fs.reference(self.economic), 'reviewed_at': WHEN,
                    'financial_method_audit_map': fs.reference(self.series_map),
                    'review_judgement': FIXTURE_NOTICE, 'checks': {key: True for key in cf.CHECKS}})
        self.baseline_data = {'schema': cf.BASELINE_SCHEMA, 'document_type': document_type,
                    'financial_stage': 'initial_model', 'model_revision': 1, 'model_author': 'synthetic author',
                    'frozen_at': WHEN, 'fixture_notice': FIXTURE_NOTICE,
                    **{key: fs.reference(getattr(self, key)) for key in ('workbook', 'inputs', 'results', 'native')},
                    'independent_financial_review': fs.reference(self.review)}
        self.baseline_data['native_recalculation'] = self.baseline_data.pop('native')
        self.baseline = self.write('baseline.json', self.baseline_data)
        outline = root / 'outline.md'; outline.write_text('# Synthetic outline\n' + FIXTURE_NOTICE)
        body = root / 'body.md'; body.write_text('# Synthetic body\n' + FIXTURE_NOTICE)
        self.payload = {'schema': cf.WORKFLOW_SCHEMA, 'workflow_policy': cf.POLICY, 'document_type': document_type,
                        'financial_stage': 'initial_model', 'financial_baseline_path': str(self.baseline),
                        'financial_baseline_sha256': fs.sha(self.baseline), 'model_revision': 1,
                        'finance_ready_for_outline': True, 'current_inputs': fs.reference(self.inputs),
                        'events': [{'phase': phase, 'artifact_role': phase, 'completed_at': WHEN,
                                    'artifact': fs.reference(path), 'financial_baseline_sha256': fs.sha(self.baseline)}
                                   for phase, path in zip(cf.PHASES[:3], (self.baseline, outline, body))]}

    def ref(self, name):
        row = self.series_rows[name]
        return {'sheet': 'Series', 'range': f'B{row}:D{row}'}

    def build_map(self, document_type, debt):
        blocks = {'profit': {key: self.ref('profit.' + key) for key in
                             ('revenue', 'taxes_and_surcharges', 'total_cost', 'subsidy', 'total_profit', 'income_tax', 'net_profit')},
                  'financial_plan': {key: self.ref('plan.' + key) for key in ('net_cash_flow', 'cumulative_surplus')}}
        if document_type == 'financing_plan':
            blocks['funding'] = {key: self.ref('funding.' + key) for key in ('sources_total', 'uses_total')}
        if debt:
            blocks['loan'] = {key: self.ref('loan.' + key) for key in ('opening', 'drawdown', 'repayment', 'closing')}
            blocks['debt_service'] = {key: self.ref('ds.' + key) for key in
                                      ('ebit', 'ebitda', 'income_tax', 'interest_due', 'principal_due')}
        return {'schema': 'BEIMING_FIN_SERIES_MAP_V1', 'document_type': document_type, 'fixture_notice': FIXTURE_NOTICE,
                'workbook_sha256': fs.sha(self.workbook), 'timing_convention': 'end_of_period', 'blocks': blocks}

    def change_map(self, mutate):
        data = fs.read_json(self.series_map); mutate(data); self.write('series-map.json', data)
        review = fs.read_json(self.review); review['financial_method_audit_map'] = fs.reference(self.series_map)
        self.write('review.json', review)
        self.baseline_data['independent_financial_review'] = fs.reference(self.review); self.reseal()

    def write(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        return path

    def reseal(self):
        self.write('baseline.json', self.baseline_data)
        digest = fs.sha(self.baseline)
        self.payload.update(financial_baseline_sha256=digest)
        self.payload['events'][0]['artifact'] = fs.reference(self.baseline)
        for event in self.payload['events']:
            event['financial_baseline_sha256'] = digest

    def change_economic(self, mutate):
        data = fs.read_json(self.economic); mutate(data); self.write('economic.json', data)
        review = fs.read_json(self.review); review['economic_function_completion_report'] = fs.reference(self.economic)
        review['financial_method_audit_map'] = fs.reference(self.series_map)
        self.write('review.json', review)
        self.baseline_data['independent_financial_review'] = fs.reference(self.review); self.reseal()


class CommercialFinanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='beiming-commercial-finance-fixtures-')
        self.fixture = Fixture(Path(self.temp.name) / 'bp')

    def tearDown(self):
        self.temp.cleanup()

    def assess(self, payload=None, **kwargs):
        return cf.assess(payload or self.fixture.payload, target_phase='delivery_qa', **kwargs)

    def assert_fail(self, payload=None, reason=None):
        result = self.assess(payload)
        self.assertEqual(result['status'], 'FAIL', result)
        self.assertFalse(result['finance_ready_for_outline'])
        if reason:
            self.assertIn(reason, result['reason'])

    def test_method_audit_map_is_required_and_bound_to_workbook(self):
        review = fs.read_json(self.fixture.review); review.pop('financial_method_audit_map')
        self.fixture.write('review.json', review)
        self.fixture.baseline_data['independent_financial_review'] = fs.reference(self.fixture.review); self.fixture.reseal()
        self.assert_fail(reason='FINANCIAL_METHOD_AUDIT_MAP_REFERENCE_MISSING')

    def test_method_audit_map_for_another_workbook_is_rejected(self):
        self.fixture.change_map(lambda data: data.update(workbook_sha256='0' * 64))
        self.assert_fail(reason='CF_FINANCIAL_METHOD_AUDIT_MAP_INVALID')

    def test_required_block_cannot_be_left_out(self):
        self.fixture.change_map(lambda data: data['blocks'].pop('financial_plan'))
        self.assert_fail(reason='CF_FINANCIAL_METHOD_BLOCK_MISSING:financial_plan')

    def test_negative_cumulative_cash_fails_the_live_audit(self):
        self.fixture.change_map(lambda data: data['blocks']['financial_plan'].update(
            net_cash_flow=self.fixture.ref('plan.net_cash_flow'), cumulative_surplus=self.fixture.ref('plan.cumulative_negative')))
        self.assert_fail(reason='CF_FINANCIAL_METHOD_AUDIT_FAIL')

    def test_reported_irr_must_be_mapped_for_recomputation(self):
        results = fs.read_json(self.fixture.results)
        results['scenarios'][0]['metrics'][0]['name'] = '项目投资财务内部收益率'
        self.fixture.write('results.json', results)
        for name in ('economic', 'review'):
            data = fs.read_json(getattr(self.fixture, name)); data['results_sha256'] = fs.sha(self.fixture.results)
            if name == 'review':
                data['economic_function_completion_report'] = fs.reference(self.fixture.economic)
            self.fixture.write(name + '.json', data)
        self.fixture.baseline_data['results'] = fs.reference(self.fixture.results)
        self.fixture.baseline_data['independent_financial_review'] = fs.reference(self.fixture.review)
        self.fixture.reseal()
        self.assert_fail(reason='CF_REPORTED_INDICATOR_NOT_AUDITED')

    def test_debt_financing_needs_a_reconciling_loan_schedule(self):
        fixture = Fixture(Path(self.temp.name) / 'fp-debt', 'financing_plan', equity=True, debt=True)
        self.assertEqual(self.assess(fixture.payload)['status'], 'PASS')
        fixture.change_map(lambda data: data['blocks']['loan'].update(closing=fixture.ref('loan.closing_wrong')))
        self.assert_fail(fixture.payload, 'CF_FINANCIAL_METHOD_AUDIT_FAIL:LOAN')
        fixture.change_map(lambda data: data['blocks'].pop('debt_service'))
        self.assert_fail(fixture.payload, 'CF_FINANCIAL_METHOD_BLOCK_MISSING:debt_service')

    def test_bp_loss_budget_zero_revenue_is_allowed(self):
        result = self.assess()
        self.assertEqual(result['status'], 'PASS', result)
        self.assertFalse(result['release_eligible'])
        self.fixture.change_economic(lambda data: data['functions']['unit_economics'].update(
            status='industry_adapted', adaptation_reason='Budget cost per service; no earned revenue or valuation assumed.'))
        self.assertEqual(self.assess()['status'], 'PASS')

    def test_financing_equity_and_no_debt_are_allowed(self):
        fixture = Fixture(Path(self.temp.name) / 'financing', 'financing_plan', equity=True, debt=False)
        result = self.assess(fixture.payload)
        self.assertEqual(result['status'], 'PASS', result)

    def test_financing_self_funded_budget_and_debt_model(self):
        for index, debt in enumerate((False, True)):
            fixture = Fixture(Path(self.temp.name) / str(index), 'financing_plan', debt=debt)
            self.assertEqual(self.assess(fixture.payload)['status'], 'PASS')

    def test_order_and_required_predecessor(self):
        for mutate, reason in ((lambda p: p['events'].reverse(), 'CF_FINANCE_NOT_FIRST'),
                (lambda p: p.update(events=p['events'][:1]), 'CF_REQUIRED_PREDECESSOR_MISSING'),
                (lambda p: p['events'][1].update(completed_at='2026-09-26T00:00:00+08:00'), 'CF_STAGE_TIME_ORDER_INVALID')):
            payload = copy.deepcopy(self.fixture.payload); mutate(payload); self.assert_fail(payload, reason)

    def test_missing_evidence_and_stale_sha(self):
        payload = copy.deepcopy(self.fixture.payload); payload['financial_baseline_sha256'] = '0' * 64
        self.assert_fail(payload, 'SHA_MISMATCH')
        self.fixture.baseline_data.pop('native_recalculation'); self.fixture.reseal()
        self.assert_fail(reason='REFERENCE_MISSING')

    def test_parameters_and_downstream_bindings_invalidate(self):
        payload = copy.deepcopy(self.fixture.payload); payload['events'][1]['financial_baseline_sha256'] = '0' * 64
        self.assert_fail(payload, 'CF_DOWNSTREAM_BASELINE_STALE')
        new_inputs = self.fixture.write('changed-inputs.json', {'quantity': 999})
        payload = copy.deepcopy(self.fixture.payload); payload['current_inputs'] = fs.reference(new_inputs)
        self.assert_fail(payload, 'CF_INPUT_CHANGE_INVALIDATES_BASELINE')
        self.fixture.inputs.write_text('{"quantity": 999}')
        self.assert_fail(reason='INPUTS_SHA_MISMATCH')

    def test_manuscript_cannot_masquerade_as_input(self):
        self.fixture.write('inputs.json', {'schema': cf.INPUTS_SCHEMA, 'artifact_role': 'financial_inputs',
             'document_type': 'business_plan', 'paragraph': 'A completed report, not a parameter dictionary.'})
        self.fixture.baseline_data['inputs'] = fs.reference(self.fixture.inputs)
        self.fixture.payload['current_inputs'] = fs.reference(self.fixture.inputs); self.fixture.reseal()
        self.assert_fail(reason='CF_INPUT_SOURCES_REQUIRED')

    def test_resealed_parameter_does_not_match_actual_model(self):
        inputs = fs.read_json(self.fixture.inputs); inputs['parameters'][0]['value'] = 999
        self.fixture.write('inputs.json', inputs)
        self.fixture.payload['current_inputs'] = fs.reference(self.fixture.inputs)
        self.fixture.baseline_data['inputs'] = fs.reference(self.fixture.inputs)
        results = fs.read_json(self.fixture.results); results['inputs_sha256'] = fs.sha(self.fixture.inputs)
        self.fixture.write('results.json', results); self.fixture.baseline_data['results'] = fs.reference(self.fixture.results)
        def change(report):
            report.update(inputs_sha256=fs.sha(self.fixture.inputs), results_sha256=fs.sha(self.fixture.results))
        self.fixture.change_economic(change)
        review = fs.read_json(self.fixture.review); change(review); self.fixture.write('review.json', review)
        self.fixture.baseline_data['independent_financial_review'] = fs.reference(self.fixture.review); self.fixture.reseal()
        self.assert_fail(reason='CF_PARAMETER_WORKBOOK_MISMATCH')

    def test_source_change_and_document_type_change_fail(self):
        payload = copy.deepcopy(self.fixture.payload); payload['document_type'] = 'financing_plan'
        self.assert_fail(payload, 'CF_INITIAL_MODEL_BASELINE_REQUIRED')
        source = self.fixture.root / 'synthetic-budget-source.md'; source.write_text('Changed physical source')
        self.assert_fail(reason='INPUT_SOURCE_SHA_MISMATCH')

    def test_financial_artifact_and_renamed_workbook_cannot_be_body(self):
        payload = copy.deepcopy(self.fixture.payload)
        payload['events'][2]['artifact'] = fs.reference(self.fixture.results)
        self.assert_fail(payload, 'CF_STAGE_ARTIFACT_REUSES_FINANCE_EVIDENCE')
        disguised = self.fixture.root / 'fake-body.md'; disguised.write_bytes(self.fixture.workbook.read_bytes())
        # Change one zip comment so the copied workbook does not fail merely by matching SHA.
        with zipfile.ZipFile(disguised, 'a') as archive:
            archive.comment = b'synthetic disguised workbook'
        payload['events'][2]['artifact'] = fs.reference(disguised)
        self.assert_fail(payload, 'CF_STAGE_WORKBOOK_ARTIFACT_FORBIDDEN')

    def test_missing_core_function(self):
        self.fixture.change_economic(lambda data: data['functions'].pop('cash_flow_and_funding'))
        self.assert_fail(reason='CF_ECONOMIC_FUNCTION_MISSING')

    def test_applicable_debt_cannot_be_skipped(self):
        fixture = Fixture(Path(self.temp.name) / 'borrower', 'financing_plan', debt=True)
        fixture.change_economic(lambda data: data['functions']['debt_service'].update(
            status='not_applicable', applicability_reason='Claimed exception despite an actual loan.'))
        self.assert_fail(fixture.payload, 'CF_ECONOMIC_FUNCTION_INVALID:debt_service')

    def test_self_review_and_missing_source_judgement(self):
        self.fixture.change_economic(lambda data: data.update(reviewer='synthetic author'))
        self.assert_fail(reason='CF_INDEPENDENT_REPORT_INVALID')
        self.fixture.change_economic(lambda data: data.update(reviewer='synthetic reviewer', source_role_reviews={}))
        self.assert_fail(reason='CF_SOURCE_ECONOMIC_ROLE_REVIEW_REQUIRED')

    def test_formula_target_and_source_judgement_required(self):
        self.fixture.change_economic(lambda data: data['functions']['unit_economics'].update(
            targets=[{'sheet': 'Model', 'cell': 'A1'}]))
        self.assert_fail(reason='CF_FORMULA_TARGET_INVALID')

    def test_native_observation_missing(self):
        data = fs.read_json(self.fixture.native); data.pop('observation_artifacts')
        self.fixture.write('native.json', data)
        self.fixture.baseline_data['native_recalculation'] = fs.reference(self.fixture.native); self.fixture.reseal()
        self.assert_fail(reason='CF_NATIVE_OBSERVATION_REQUIRED')

    def test_native_workbook_does_not_prove_ui_observation(self):
        data = fs.read_json(self.fixture.native)
        data['observation_artifacts'] = [fs.reference(self.fixture.workbook)]
        self.fixture.write('native.json', data)
        self.fixture.baseline_data['native_recalculation'] = fs.reference(self.fixture.native); self.fixture.reseal()
        self.assert_fail(reason='CF_NATIVE_OBSERVATION_REUSES_FINANCE_EVIDENCE')

    def test_missing_or_error_formula_cache_invalidates_baseline(self):
        for remove, expected in ((True, 'missing'), (False, 'error')):
            fixture = Fixture(Path(self.temp.name) / expected)
            with zipfile.ZipFile(fixture.workbook) as archive:
                entries = [(info, archive.read(info.filename)) for info in archive.infolist()]
            with zipfile.ZipFile(fixture.workbook, 'w') as archive:
                for info, data in entries:
                    if info.filename.startswith('xl/worksheets/') and info.filename.endswith('.xml'):
                        xml = ET.fromstring(data)
                        cell = next(cell for cell in xml.findall('.//s:c', fs.NS) if cell.get('r') == 'B1')
                        value = cell.find('s:v', fs.NS)
                        if remove:
                            cell.remove(value)
                        else:
                            cell.set('t', 'e'); value.text = '#NUM!'
                        data = ET.tostring(xml)
                    archive.writestr(info, data)
            fixture.baseline_data['workbook'] = fs.reference(fixture.workbook); fixture.reseal()
            self.assert_fail(fixture.payload, 'CF_NATIVE_FORMULA_CACHE_INVALID')

    def test_result_does_not_match_cached_output(self):
        data = fs.read_json(self.fixture.results); data['scenarios'][0]['metrics'][0]['value'] = 1000
        self.fixture.write('results.json', data)
        self.fixture.baseline_data['results'] = fs.reference(self.fixture.results)
        review = fs.read_json(self.fixture.review); review['results_sha256'] = fs.sha(self.fixture.results)
        self.fixture.write('review.json', review)
        self.fixture.baseline_data['independent_financial_review'] = fs.reference(self.fixture.review); self.fixture.reseal()
        self.assert_fail(reason='CF_RESULT_CACHE_MISMATCH')

    def outline_only_payload(self, document_type='business_plan', basis='client_requested_outline_only',
                             outline_text='# 第一章 项目概况\n## 1.1 投资规模（待测算）\n## 1.2 收益与回收期（待测算）\n'):
        root = Path(self.temp.name)
        evidence = root / f'decision-{document_type}-{basis}.md'
        evidence.write_text('用户在对话中确认：客户只要大纲，本阶段不做首轮测算。', encoding='utf-8')
        outline = root / f'outline-{document_type}-{basis}.md'
        outline.write_text(outline_text, encoding='utf-8')
        ref = lambda path: {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
        return {'document_type': document_type, 'delivery_scope': 'outline_only', 'outline_numeric_conclusions': False,
                'outline_artifact': ref(outline),
                'outline_only_decision': {'basis': basis, 'decided_by': 'user', 'recorded_at': '2026-10-01T09:00:00+08:00',
                                          'source_note': '用户确认客户只要大纲，本阶段不做首轮测算', 'evidence': ref(evidence)}}

    def test_outline_only_user_decision_allows_outline_without_finance(self):
        for document_type in ('business_plan', 'financing_plan', 'feasibility_study'):
            for basis in ('client_requested_outline_only', 'pre_signing_user_decision'):
                report = cf.assess(self.outline_only_payload(document_type, basis), target_phase='outline')
                self.assertEqual(report['status'], 'OUTLINE_ONLY_NO_FINANCE', report)
                self.assertFalse(report['finance_ready_for_outline'])
                self.assertTrue(report['finance_initial_required_before_body'])
                self.assertFalse(report['release_eligible'])

    def test_feasibility_gate_accepts_the_same_outline_only_record(self):
        report = cf.fs.assess(self.outline_only_payload('feasibility_study'), 'outline')
        self.assertEqual(report['status'], 'OUTLINE_ONLY_NO_FINANCE', report)
        self.assertEqual(cf.fs.assess(self.outline_only_payload('feasibility_study'), 'body')['status'], 'FAIL')

    def test_outline_only_never_enters_body_or_delivery(self):
        for phase in ('finance_initial', 'body', 'delivery_qa'):
            report = cf.assess(self.outline_only_payload(), target_phase=phase)
            self.assertEqual(report['status'], 'FAIL')
            self.assertIn('CF_OUTLINE_ONLY_CANNOT_ENTER_BODY', report['reason'])

    def test_outline_only_requires_bound_user_decision(self):
        mutations = (lambda d: d.pop('outline_only_decision'),
                     lambda d: d['outline_only_decision'].update(decided_by='client'),
                     lambda d: d['outline_only_decision'].update(basis='writer_preference'),
                     lambda d: d['outline_only_decision'].update(source_note=' '),
                     lambda d: d['outline_only_decision'].update(recorded_at='2026-10-15 09:40'),
                     lambda d: d['outline_only_decision'].pop('evidence'),
                     lambda d: d['outline_only_decision']['evidence'].update(sha256='0' * 64),
                     lambda d: d['outline_only_decision'].update(evidence=d['outline_artifact']),
                     lambda d: d.pop('outline_artifact'))
        for mutate in mutations:
            payload = self.outline_only_payload(); mutate(payload)
            self.assertEqual(cf.assess(payload, target_phase='outline')['status'], 'FAIL', payload)

    def test_outline_only_forbids_unmeasured_numeric_conclusions(self):
        payload = self.outline_only_payload(); payload['outline_numeric_conclusions'] = True
        self.assertIn('CF_OUTLINE_ONLY_NUMERIC_CONCLUSIONS_FORBIDDEN', cf.assess(payload, target_phase='outline')['reason'])
        for text in ('## 总投资 1200万元', '## 内部收益率 12%', '## 投资回收期约 5.2 年', '## 年净利润 300 万元',
                     '## 总投资约1.2亿', '## 投资约500万', '## 1,200 万 元', '## 回收期大约6年', '## 回收期（税后）6.5年', '## 预计 3 年回本，回本周期3年', '## 毛利率约 35'):
            report = cf.assess(self.outline_only_payload(outline_text=text), target_phase='outline')
            self.assertIn('CF_OUTLINE_ONLY_NUMERIC_CONCLUSIONS_FORBIDDEN', report['reason'], text)
        for allowed in ('## 建设内容：客户计划建设 3 万吨冷库（规模待测算复核）', '## 用地约 2 万平方米，建筑 1.5 万平方米', '## 第3章 市场分析\n### 3.1 区域需求'):
            report = cf.assess(self.outline_only_payload(outline_text=allowed), target_phase='outline')
            self.assertEqual(report['status'], 'OUTLINE_ONLY_NO_FINANCE', (allowed, report))

    def test_outline_only_cli_exit_code_is_not_pass(self):
        payload_path = Path(self.temp.name) / 'outline-only-workflow.json'
        payload_path.write_text(json.dumps(self.outline_only_payload(), ensure_ascii=False), encoding='utf-8')
        for script in ('validate_commercial_finance_first.py', 'validate_feasibility_finance_first.py'):
            result = subprocess.run([sys.executable, '-B', str(Path(__file__).with_name(script)), '--payload', str(payload_path),
                                     '--target-phase', 'outline'], capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 3, result.stdout + result.stderr)

    def test_audit_never_grants_generation_or_release(self):
        payload = {'document_type': 'business_plan', 'read_only': True, 'new_artifacts_requested': False}
        for mode in ('compare', 'content_audit'):
            report = cf.assess(payload, audit_mode=mode)
            self.assertEqual(report['status'], 'READ_ONLY_AUDIT_ONLY')
            self.assertFalse(report['stage_entry_eligible'])
            self.assertFalse(report['release_eligible'])
        payload['new_artifacts_requested'] = True
        self.assertEqual(cf.assess(payload, audit_mode='compare')['status'], 'FAIL')

    def test_non_fs_does_not_receive_not_applicable(self):
        for document_type in ('business_plan', 'financing_plan', 'unknown'):
            result = cf.assess({'document_type': document_type})
            self.assertEqual(result['status'], 'FAIL')

    def test_fs_old_hard_gate_regression_and_compatible_delegate(self):
        regression = fs.self_test()
        self.assertEqual(regression['status'], 'PASS', regression)
        old = {'document_type': 'feasibility_study', 'schema': fs.WORKFLOW_SCHEMA, 'workflow_policy': fs.POLICY}
        self.assertEqual(cf.assess(old)['reason'], fs.assess(old)['reason'])
        outer = dict(old, schema=cf.WORKFLOW_SCHEMA, workflow_policy=cf.POLICY, financial_stage='initial_model')
        with patch.object(fs, 'assess', wraps=fs.assess) as delegate:
            cf.assess(outer)
            actual = delegate.call_args.args[0]
            self.assertEqual(actual['schema'], fs.WORKFLOW_SCHEMA)
            self.assertEqual(actual['workflow_policy'], fs.POLICY)

    def test_fs_projection_recheck_cannot_masquerade_as_initial(self):
        for schema, policy in ((cf.WORKFLOW_SCHEMA, cf.POLICY), (fs.WORKFLOW_SCHEMA, fs.POLICY)):
            result = cf.assess({'document_type': 'feasibility_study', 'schema': schema, 'workflow_policy': policy,
                                'financial_stage': 'projection_recheck'})
            self.assertEqual(result['reason'], 'CF_INITIAL_MODEL_STAGE_REQUIRED')


if __name__ == '__main__':
    unittest.main()
