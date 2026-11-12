#!/usr/bin/env python3
"""Read-only commercial finance-first evidence gate; never creates receipts or models."""
from __future__ import annotations

import argparse
import sys
import subprocess
import copy
import json
import math
import re
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

import validate_feasibility_finance_first as fs
import audit_financial_model as am

POLICY = 'COMMERCIAL_FINANCE_FIRST_20260927_V1'
WORKFLOW_SCHEMA = 'COMMERCIAL_FINANCE_FIRST_WORKFLOW_20260927_V1'
BASELINE_SCHEMA = 'COMMERCIAL_FINANCIAL_BASELINE_20260927_V1'
INPUTS_SCHEMA = 'COMMERCIAL_FINANCIAL_INPUTS_20260927_V1'
RESULTS_SCHEMA = 'COMMERCIAL_FINANCIAL_RESULTS_20260927_V1'
DOCUMENT_TYPES = ('business_plan', 'financing_plan', 'feasibility_study')
PHASES = fs.PHASES
CHECKS = ('input_sources', 'units_period_tax', 'entity_boundary', 'formula_results',
          'assumption_reasonableness', 'scenario_cashflow', 'economic_function_completeness')
FUNCTIONS = {
    'business_plan': ('unit_economics', 'operating_model', 'cash_flow_and_funding', 'scenario_sensitivity'),
    'financing_plan': ('funding_uses', 'cash_runway', 'milestone_funding', 'scenario_sensitivity',
                       'equity_terms', 'debt_service'),
}
GATE = 'COMMERCIAL_FINANCE_FIRST_WORKFLOW_FIT'
EVIDENCE_NAMES = ('workbook', 'inputs', 'results', 'native_recalculation', 'independent_financial_review')


def require(condition, reason):
    if not condition:
        raise fs.EvidenceError(reason)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def target_key(value):
    require(isinstance(value, dict) and nonempty(value.get('sheet'))
            and isinstance(value.get('cell'), str)
            and re.fullmatch(r'[A-Z]{1,3}[1-9][0-9]{0,6}', value['cell']),
            'CF_FORMULA_TARGET_INVALID')
    return value['sheet'], value['cell']


def formula_target(value, workbook):
    sheet, cell = target_key(value)
    require(sheet in workbook.sheetnames and workbook[sheet][cell].data_type == 'f',
            'CF_FORMULA_TARGET_INVALID')
    return sheet, cell


def parameter_targets(parameter):
    """A single target is a supported shorthand; if both forms exist, verify both."""
    targets = parameter.get('targets')
    if targets is not None:
        require(isinstance(targets, list) and bool(targets), 'CF_PARAMETER_TARGET_REQUIRED')
        return targets + ([parameter['target']] if 'target' in parameter else [])
    require(isinstance(parameter.get('target'), dict), 'CF_PARAMETER_TARGET_REQUIRED')
    return [parameter['target']]


def validate_inputs(path, document_type):
    """Validate actual parameter content and physically bound sources, not a file label."""
    data = fs.read_json(path)
    require(data.get('schema') == INPUTS_SCHEMA and data.get('artifact_role') == 'financial_inputs'
            and data.get('document_type') == document_type, 'CF_INPUT_ARTIFACT_ROLE_INVALID')
    sources = data.get('sources')
    require(isinstance(sources, list) and bool(sources), 'CF_INPUT_SOURCES_REQUIRED')
    ids, source_paths, source_hashes = set(), set(), set()
    for source in sources:
        require(isinstance(source, dict) and nonempty(source.get('id'))
                and source['id'] not in ids and nonempty(source.get('locator'))
                and source.get('basis') in ('client_fact', 'researched', 'design_assumption'),
                'CF_INPUT_SOURCE_INVALID')
        source_path = fs.artifact(source.get('artifact'), 'INPUT_SOURCE')
        require(source_path.resolve() != path.resolve(), 'CF_INPUT_SOURCE_SELF_REFERENCE')
        ids.add(source['id']); source_paths.add(source_path.resolve()); source_hashes.add(fs.sha(source_path))
    parameters = data.get('parameters')
    require(isinstance(parameters, list) and bool(parameters), 'CF_PARAMETERS_REQUIRED')
    names = set()
    for parameter in parameters:
        require(isinstance(parameter, dict) and nonempty(parameter.get('name'))
                and parameter['name'] not in names and finite(parameter.get('value'))
                and all(nonempty(parameter.get(key)) for key in
                        ('definition', 'unit', 'period', 'tax_basis', 'entity', 'scenario'))
                and isinstance(parameter.get('source_ids'), list) and bool(parameter['source_ids'])
                and all(source_id in ids for source_id in parameter['source_ids']),
                'CF_PARAMETER_CONTENT_INVALID')
        for target in parameter_targets(parameter):
            target_key(target)
        names.add(parameter['name'])
    structure = data.get('financing_structure')
    require(isinstance(structure, dict) and all(type(structure.get(key)) is bool for key in ('equity', 'debt')),
            'CF_FINANCING_APPLICABILITY_REQUIRED')
    return data, ids, source_paths, source_hashes


def validate_parameter_bindings(inputs, formulas, cached):
    """Input values are in model units; source-to-model conversion remains independently reviewed."""
    for parameter in inputs['parameters']:
        for target in parameter_targets(parameter):
            sheet, cell = target_key(target)
            require(sheet in formulas.sheetnames, 'CF_PARAMETER_TARGET_INVALID')
            actual = cached[sheet][cell].value
            require(finite(actual) and math.isclose(parameter['value'], actual, rel_tol=1e-9, abs_tol=1e-8),
                    'CF_PARAMETER_WORKBOOK_MISMATCH:' + parameter['name'])


def validate_results(path, workbook_path, inputs_path, revision, document_type, formulas, cached):
    data = fs.read_json(path)
    require(data.get('schema') == RESULTS_SCHEMA and data.get('artifact_role') == 'financial_results'
            and data.get('document_type') == document_type
            and data.get('workbook_sha256') == fs.sha(workbook_path)
            and data.get('inputs_sha256') == fs.sha(inputs_path)
            and type(data.get('model_revision')) is int and data['model_revision'] == revision,
            'CF_RESULTS_BINDING_INVALID')
    scenarios = data.get('scenarios')
    require(isinstance(scenarios, list) and len(scenarios) >= 2, 'CF_RESULT_SCENARIOS_REQUIRED')
    kinds, targets = set(), set()
    for scenario in scenarios:
        require(isinstance(scenario, dict) and scenario.get('kind') in ('base', 'recommended', 'downside')
                and scenario['kind'] not in kinds and nonempty(scenario.get('assumptions')),
                'CF_RESULT_SCENARIO_INVALID')
        kinds.add(scenario['kind'])
        metrics = scenario.get('metrics')
        require(isinstance(metrics, list) and bool(metrics), 'CF_RESULT_METRICS_REQUIRED')
        for metric in metrics:
            require(isinstance(metric, dict) and all(nonempty(metric.get(key)) for key in ('name', 'unit', 'period'))
                    and finite(metric.get('value')), 'CF_RESULT_METRIC_INVALID')
            sheet, cell = formula_target(metric.get('target'), formulas)
            actual = cached[sheet][cell].value
            require(finite(actual) and math.isclose(metric['value'], actual, rel_tol=1e-9, abs_tol=1e-8),
                    'CF_RESULT_CACHE_MISMATCH')
            targets.add((sheet, cell))
    require({'base', 'downside'} <= kinds, 'CF_BASE_AND_DOWNSIDE_REQUIRED')
    return targets


def independent_report(report, author, workbook_path, revision):
    require(report.get('status') == 'PASS' and report.get('independent') is True
            and nonempty(report.get('reviewer')) and report['reviewer'].strip() != author.strip()
            and report.get('workbook_sha256') == fs.sha(workbook_path)
            and type(report.get('model_revision')) is int and report['model_revision'] == revision,
            'CF_INDEPENDENT_REPORT_INVALID')


def validate_functions(path, author, refs, revision, document_type, inputs, ids, formulas, result_targets):
    report = fs.read_json(path)
    independent_report(report, author, refs['workbook'], revision)
    require(report.get('document_type') == document_type
            and report.get('inputs_sha256') == fs.sha(refs['inputs'])
            and report.get('results_sha256') == fs.sha(refs['results'])
            and type(report.get('missing_required_functions_count')) is int
            and report['missing_required_functions_count'] == 0
            and report.get('all_source_economic_roles_reviewed') is True,
            'CF_ECONOMIC_FUNCTION_BINDING_INVALID')
    roles = report.get('source_role_reviews')
    require(isinstance(roles, dict) and all(nonempty(roles.get(source_id)) for source_id in ids),
            'CF_SOURCE_ECONOMIC_ROLE_REVIEW_REQUIRED')
    functions = report.get('functions')
    require(isinstance(functions, dict), 'CF_ECONOMIC_FUNCTIONS_REQUIRED')
    for key in FUNCTIONS[document_type]:
        item = functions.get(key)
        require(isinstance(item, dict) and nonempty(item.get('economic_judgement'))
                and item.get('applicability_reviewed') is True, 'CF_ECONOMIC_FUNCTION_MISSING:' + key)
        applicable = key not in ('equity_terms', 'debt_service') or inputs['financing_structure'][
            'equity' if key == 'equity_terms' else 'debt']
        if not applicable:
            require(item.get('status') == 'not_applicable' and nonempty(item.get('applicability_reason')),
                    'CF_NOT_APPLICABLE_JUSTIFICATION_REQUIRED:' + key)
            continue
        require(item.get('status') in ('implemented', 'industry_adapted')
                and isinstance(item.get('source_economic_duties'), list) and bool(item['source_economic_duties'])
                and all(nonempty(duty) for duty in item['source_economic_duties'])
                and isinstance(item.get('source_ids'), list) and bool(item['source_ids'])
                and all(source_id in ids for source_id in item['source_ids'])
                and isinstance(item.get('targets'), list) and bool(item['targets']),
                'CF_ECONOMIC_FUNCTION_INVALID:' + key)
        if item['status'] == 'industry_adapted':
            require(nonempty(item.get('adaptation_reason')), 'CF_ADAPTATION_REASON_REQUIRED:' + key)
        for target in item['targets']:
            require(formula_target(target, formulas) in result_targets,
                    'CF_ECONOMIC_TARGET_RESULT_MISSING:' + key)


INDICATOR_NAME = re.compile(r'IRR|NPV|内部收益率|净现值|回收期|备付率|DSCR|ICR|盈亏平衡|BEP', re.I)


def validate_method_audit(review, refs, document_type, inputs, results_path):
    """Read the model through the bound series map and recompute it live; self-reported PASS is not accepted."""
    map_path = fs.artifact(review.get('financial_method_audit_map'), 'FINANCIAL_METHOD_AUDIT_MAP')
    mapping = fs.read_json(map_path)
    require(mapping.get('schema') == am.SERIES_MAP_SCHEMA and mapping.get('document_type') == document_type
            and mapping.get('workbook_sha256') == fs.sha(refs['workbook']), 'CF_FINANCIAL_METHOD_AUDIT_MAP_INVALID')
    blocks = mapping.get('blocks')
    require(isinstance(blocks, dict), 'CF_FINANCIAL_METHOD_AUDIT_MAP_INVALID')
    missing = [b for b in am.required_blocks(document_type, inputs['financing_structure']['debt']) if b not in blocks]
    require(not missing, 'CF_FINANCIAL_METHOD_BLOCK_MISSING:' + ','.join(missing))
    try:
        model = am.series_from_map(mapping, refs['workbook'])
    except am.SeriesMapError as exc:
        raise fs.EvidenceError('CF_FINANCIAL_METHOD_AUDIT_MAP_INVALID:' + str(exc)) from exc
    report = am.series_audit(model)
    if report['status'] != 'PASS':
        raise fs.EvidenceError('CF_FINANCIAL_METHOD_AUDIT_FAIL:' + ','.join(sorted({f['code'] for f in report['findings']})))
    covered = am.mapped_cells(mapping)
    for scenario in fs.read_json(results_path).get('scenarios', []):
        for metric in scenario.get('metrics', []):
            if INDICATOR_NAME.search(str(metric.get('name', ''))):
                target = metric.get('target') or {}
                require((target.get('sheet'), target.get('cell')) in covered,
                        'CF_REPORTED_INDICATOR_NOT_AUDITED:' + str(metric.get('name')))
    return map_path


def assess(payload, target_phase='outline', audit_mode=None, historical=False):
    """FS delegates every old hard gate. compare/content_audit never authorize new drafts."""
    def fail(reason):
        return {'status': 'FAIL', 'gate': GATE, 'reason': reason,
                'finance_ready_for_outline': False, 'stage_entry_eligible': False, 'release_eligible': False}
    try:
        require(isinstance(payload, dict), 'CF_WORKFLOW_OBJECT_REQUIRED')
        document_type = payload.get('document_type')
        require(document_type in DOCUMENT_TYPES, 'CF_DOCUMENT_TYPE_INVALID')
        if historical:
            audit_mode = audit_mode or 'content_audit'
        if audit_mode:
            require(audit_mode in ('compare', 'content_audit') and payload.get('new_artifacts_requested') is False
                    and (payload.get('read_only') is True or payload.get('historical_read_only') is True),
                    'CF_READ_ONLY_MODE_NEW_ARTIFACTS_FORBIDDEN')
            return {'status': 'READ_ONLY_AUDIT_ONLY', 'gate': GATE, 'mode': audit_mode,
                    'reason': 'CF_AUDIT_MODE_DOES_NOT_AUTHORIZE_NEW_ARTIFACTS',
                    'finance_ready_for_outline': False, 'stage_entry_eligible': False, 'release_eligible': False}
        if payload.get('delivery_scope') == 'outline_only':
            return fs.assess_outline_only(payload, target_phase, GATE)
        if document_type == 'feasibility_study':
            compatible = copy.deepcopy(payload)
            if compatible.get('schema') == WORKFLOW_SCHEMA and compatible.get('workflow_policy') == POLICY:
                require(compatible.get('financial_stage') == 'initial_model', 'CF_INITIAL_MODEL_STAGE_REQUIRED')
                compatible.update(schema=fs.WORKFLOW_SCHEMA, workflow_policy=fs.POLICY)
            elif 'financial_stage' in compatible:
                require(compatible['financial_stage'] == 'initial_model', 'CF_INITIAL_MODEL_STAGE_REQUIRED')
            report = fs.assess(compatible, target_phase)
            report['delegated_validator'] = 'validate_feasibility_finance_first.py'
            report['stage_entry_eligible'] = report.get('status') == 'PASS'
            return report
        require(payload.get('schema') == WORKFLOW_SCHEMA and payload.get('workflow_policy') == POLICY,
                'CF_WORKFLOW_POLICY_REQUIRED')
        require(target_phase in PHASES, 'CF_TARGET_PHASE_INVALID')
        require(payload.get('financial_stage') == 'initial_model', 'CF_INITIAL_MODEL_STAGE_REQUIRED')
        events = payload.get('events')
        require(isinstance(events, list) and bool(events), 'CF_FINANCE_INITIAL_EVENT_REQUIRED')
        require(isinstance(events[0], dict) and events[0].get('phase') == 'finance_initial', 'CF_FINANCE_NOT_FIRST')
        baseline_path = fs.artifact({'path': payload.get('financial_baseline_path'),
                                     'sha256': payload.get('financial_baseline_sha256')}, 'FINANCIAL_BASELINE')
        baseline_sha = fs.sha(baseline_path)
        baseline = fs.read_json(baseline_path)
        require(baseline.get('schema') == BASELINE_SCHEMA and baseline.get('financial_stage') == 'initial_model'
                and baseline.get('document_type') == document_type, 'CF_INITIAL_MODEL_BASELINE_REQUIRED')
        revision = baseline.get('model_revision')
        require(type(revision) is int and revision > 0 and type(payload.get('model_revision')) is int
                and payload['model_revision'] == revision, 'CF_MODEL_REVISION_MISMATCH')
        author = baseline.get('model_author')
        require(nonempty(author), 'CF_MODEL_AUTHOR_REQUIRED')
        frozen_at = fs.timestamp(baseline.get('frozen_at'))
        refs = {name: fs.artifact(baseline.get(name), name.upper()) for name in EVIDENCE_NAMES}
        require(len({path.resolve() for path in refs.values()}) == len(EVIDENCE_NAMES)
                and len({fs.sha(path) for path in refs.values()}) == len(EVIDENCE_NAMES),
                'CF_FINANCE_ARTIFACT_ROLES_REUSED')
        current_inputs = fs.artifact(payload.get('current_inputs'), 'CURRENT_INPUTS')
        require(current_inputs.resolve() == refs['inputs'].resolve()
                and fs.sha(current_inputs) == baseline['inputs']['sha256'], 'CF_INPUT_CHANGE_INVALIDATES_BASELINE')
        require(payload.get('finance_ready_for_outline') is True, 'CF_FINANCE_NOT_READY')
        inputs, ids, source_paths, source_hashes = validate_inputs(refs['inputs'], document_type)
        require(fs.is_workbook_file(refs['workbook']) and refs['workbook'].suffix.lower() in ('.xlsx', '.xlsm'),
                'CF_XLSX_WORKBOOK_REQUIRED')
        caches = fs.inspect_cache(refs['workbook'])
        require(caches['formula_cells'] > 0 and not any(caches[key] for key in
                ('missing_formula_cache_count', 'invalid_formula_cache_count', 'formula_error_count')),
                'CF_NATIVE_FORMULA_CACHE_INVALID')
        native = fs.read_json(refs['native_recalculation'])
        require(native.get('status') == 'PASS' and native.get('engine') in ('WPS', 'Excel')
                and native.get('workbook_sha256') == fs.sha(refs['workbook'])
                and native.get('cache_signature_sha256') == caches['cache_signature_sha256']
                and type(native.get('formula_error_count')) is int and native['formula_error_count'] == 0
                and native.get('evidence_origin') == 'native_application_observation'
                and nonempty(native.get('observer')) and isinstance(native.get('observed_actions'), list)
                and all(action in native['observed_actions'] for action in ('open', 'recalculate', 'save')),
                'CF_NATIVE_RECALC_EVIDENCE_INVALID')
        require(fs.timestamp(native.get('observed_at')) <= frozen_at, 'CF_NATIVE_AFTER_FREEZE')
        observations = native.get('observation_artifacts')
        require(isinstance(observations, list) and bool(observations), 'CF_NATIVE_OBSERVATION_REQUIRED')
        observation_paths = {fs.artifact(ref, 'NATIVE_OBSERVATION').resolve() for ref in observations}
        require(not observation_paths.intersection({baseline_path.resolve(), *(path.resolve() for path in refs.values())})
                and not {fs.sha(path) for path in observation_paths}.intersection(
                    {baseline_sha, *(fs.sha(path) for path in refs.values())}),
                'CF_NATIVE_OBSERVATION_REUSES_FINANCE_EVIDENCE')
        review = fs.read_json(refs['independent_financial_review'])
        independent_report(review, author, refs['workbook'], revision)
        require(review.get('financial_stage') == 'initial_model' and review.get('document_type') == document_type
                and review.get('inputs_sha256') == fs.sha(refs['inputs'])
                and review.get('results_sha256') == fs.sha(refs['results'])
                and isinstance(review.get('checks'), dict) and all(review['checks'].get(key) is True for key in CHECKS)
                and nonempty(review.get('review_judgement')), 'CF_INDEPENDENT_FINANCIAL_REVIEW_INVALID')
        require(fs.timestamp(native['observed_at']) <= fs.timestamp(review.get('reviewed_at')) <= frozen_at,
                'CF_REVIEW_TIME_ORDER_INVALID')
        refs['economic_function_completion'] = fs.artifact(review.get('economic_function_completion_report'),
                                                            'ECONOMIC_FUNCTION_COMPLETION')
        economic_path = refs['economic_function_completion']
        require(economic_path.resolve() not in {baseline_path.resolve(), *(refs[name].resolve() for name in EVIDENCE_NAMES)}
                and fs.sha(economic_path) not in {baseline_sha, *(fs.sha(refs[name]) for name in EVIDENCE_NAMES)},
                'CF_ECONOMIC_REPORT_ROLE_REUSED')
        from openpyxl import load_workbook
        formulas = load_workbook(refs['workbook'], data_only=False)
        cached = load_workbook(refs['workbook'], data_only=True)
        try:
            validate_parameter_bindings(inputs, formulas, cached)
            targets = validate_results(refs['results'], refs['workbook'], refs['inputs'], revision,
                                       document_type, formulas, cached)
            validate_functions(refs['economic_function_completion'], author, refs, revision,
                               document_type, inputs, ids, formulas, targets)
        finally:
            formulas.close(); cached.close()
        refs['financial_method_audit_map'] = validate_method_audit(review, refs, document_type, inputs, refs['results'])
        require(baseline.get('body_appendix_workbook_same_model') is not True,
                'CF_PRE_BODY_SAME_MODEL_CLAIM_INVALID')
        finance_paths = {baseline_path.resolve(), *(path.resolve() for path in refs.values()),
                         *source_paths, *observation_paths}
        finance_hashes = {baseline_sha, *(fs.sha(path) for path in refs.values()), *source_hashes,
                          *(fs.sha(path) for path in observation_paths)}
        seen, stage_paths, stage_hashes, prior = [], set(), set(), frozen_at
        for event in events:
            require(isinstance(event, dict) and event.get('phase') in PHASES, 'CF_STAGE_SEQUENCE_INVALID')
            phase = event['phase']
            require(phase not in seen and PHASES.index(phase) == len(seen), 'CF_STAGE_SEQUENCE_INVALID')
            completed = fs.timestamp(event.get('completed_at'))
            require(completed >= prior, 'CF_STAGE_TIME_ORDER_INVALID'); prior = completed
            path = fs.artifact(event.get('artifact'), phase.upper())
            require(event.get('financial_baseline_sha256') == baseline_sha, 'CF_DOWNSTREAM_BASELINE_STALE')
            if phase == 'finance_initial':
                require(path.resolve() == baseline_path.resolve(), 'CF_INITIAL_EVENT_BASELINE_MISMATCH')
            if phase in ('outline', 'body'):
                require(event.get('artifact_role') == phase, 'CF_STAGE_ARTIFACT_ROLE_MISMATCH')
                require(path.resolve() not in finance_paths and fs.sha(path) not in finance_hashes,
                        'CF_STAGE_ARTIFACT_REUSES_FINANCE_EVIDENCE')
                require(path.resolve() not in stage_paths and fs.sha(path) not in stage_hashes,
                        'CF_STAGE_ARTIFACT_REUSED')
                require(not fs.is_workbook_file(path), 'CF_STAGE_WORKBOOK_ARTIFACT_FORBIDDEN')
                stage_paths.add(path.resolve()); stage_hashes.add(fs.sha(path))
            seen.append(phase)
        require(all(phase in seen for phase in PHASES[:PHASES.index(target_phase)]),
                'CF_REQUIRED_PREDECESSOR_MISSING')
        return {'status': 'PASS', 'gate': GATE, 'reason': 'CF_FINANCE_FIRST_STAGE_ENTRY_VERIFIED',
                'document_type': document_type, 'target_phase': target_phase,
                'finance_ready_for_outline': True, 'stage_entry_eligible': True, 'release_eligible': False,
                'financial_baseline_path': str(baseline_path), 'financial_baseline_sha256': baseline_sha,
                'model_revision': revision, 'verified_phases': seen, 'cache_inspection': caches,
                'limits': 'Checks bound records and cached outputs; cannot prove native actions or semantic truth, '
                          'and does not replace independent review, content gates or final delivery approval.'}
    except (fs.EvidenceError, OSError, ValueError, TypeError, KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        return fail(str(exc))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', '--workflow', dest='payload', type=Path)
    parser.add_argument('--target-phase', choices=PHASES, default='outline')
    parser.add_argument('--mode', choices=('stage_entry', 'compare', 'content_audit'), default='stage_entry')
    parser.add_argument('--historical-read-only', action='store_true')
    parser.add_argument('--inspect-workbook', type=Path)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    try:
        if args.self_test:
            completed = subprocess.run(
                [sys.executable, '-B', str(Path(__file__).with_name('test_validate_commercial_finance_first.py'))],
                capture_output=True, text=True, check=False,
            )
            summary = (completed.stderr or completed.stdout).strip()
            count = re.search(r'Ran\s+(\d+)\s+tests?', summary)
            report = {'self_test': 'PASS' if completed.returncode == 0 else 'FAIL',
                      'status': 'PASS' if completed.returncode == 0 else 'FAIL',
                      'tests_run': int(count.group(1)) if count else None,
                      'release_eligible': False,
                      'summary': summary,
                      'fixture_scope': 'Synthetic interface and state tests, including legacy FS regressions; not native operation proof.'}
        elif args.inspect_workbook:
            report = fs.inspect_cache(args.inspect_workbook)
        elif args.payload:
            report = assess(fs.read_json(args.payload), args.target_phase,
                            None if args.mode == 'stage_entry' else args.mode, args.historical_read_only)
        else:
            parser.error('--payload/--workflow or --inspect-workbook required')
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if report.get('status') == 'OUTLINE_ONLY_NO_FINANCE':
            return fs.OUTLINE_ONLY_EXIT_CODE
        return int(report.get('status') == 'FAIL')
    except (fs.EvidenceError, OSError, ValueError, TypeError, zipfile.BadZipFile, ET.ParseError) as exc:
        print(json.dumps({'status': 'FAIL', 'reason': str(exc), 'release_eligible': False}, ensure_ascii=False))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
