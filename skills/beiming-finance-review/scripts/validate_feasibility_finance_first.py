#!/usr/bin/env python3
"""Verify finance-first stage evidence; never authors approval/recalculation receipts."""
from __future__ import annotations
import argparse
import copy
import hashlib
import math
import re
import json
from pathlib import Path
import tempfile
from datetime import datetime, timezone
import zipfile
import xml.etree.ElementTree as ET
from validate_feasibility_financial_template import validate as validate_template, default_paths
import audit_financial_model

POLICY = 'FS_FINANCE_FIRST_20260927_V1'
BASELINE_SCHEMA = 'FS_FINANCIAL_BASELINE_20260927_V1'
WORKFLOW_SCHEMA = 'FS_FINANCE_FIRST_WORKFLOW_20260927_V1'
NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
CHECKS = ('input_sources', 'units_period_tax', 'entity_boundary', 'formula_results',
          'assumption_reasonableness', 'template_sample_clean', 'scenario_cashflow',
          'economic_function_completeness')
ECONOMIC_FUNCTION_GROUPS = ('cost_nature', 'break_even', 'single_factor_sensitivity',
    'pretax_irr_npv', 'discounted_payback', 'investment_and_project_funding_profitability',
    'interest_coverage')
PHASES = ('finance_initial', 'outline', 'body', 'delivery_qa')

class EvidenceError(Exception):
    pass

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def artifact(ref: dict, label: str) -> Path:
    if not isinstance(ref, dict):
        raise EvidenceError(label + '_REFERENCE_MISSING')
    value = ref.get('path')
    if not isinstance(value, str) or not Path(value).is_absolute():
        raise EvidenceError(label + '_ABSOLUTE_PATH_REQUIRED')
    path = Path(value)
    if not path.is_file():
        raise EvidenceError(label + '_FILE_MISSING')
    if ref.get('sha256') != sha(path):
        raise EvidenceError(label + '_SHA_MISMATCH')
    return path

def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise EvidenceError('JSON_OBJECT_REQUIRED')
    return value

def validate_economic_completion(ref, workbook, revision, author):
    """Verify physical function evidence; independent semantic review remains required."""
    path = artifact(ref, 'ECONOMIC_FUNCTION_COMPLETION')
    report = read_json(path)
    if (report.get('status') != 'PASS' or report.get('independent') is not True
            or not isinstance(report.get('reviewer'), str) or not report['reviewer'].strip()
            or report['reviewer'].strip() == author.strip()
            or report.get('workbook_sha256') != sha(workbook)
            or type(report.get('model_revision')) is not int
            or report.get('model_revision') != revision
            or type(report.get('missing_required_functions_count')) is not int
            or report.get('missing_required_functions_count') != 0
            or report.get('all_source_economic_roles_reviewed') is not True
            or report.get('industry_adaptations_reviewed') is not True):
        raise EvidenceError('FS_ECONOMIC_FUNCTION_COMPLETION_INVALID')
    groups = report.get('functions')
    if not isinstance(groups, dict) or not all(key in groups for key in ECONOMIC_FUNCTION_GROUPS):
        raise EvidenceError('FS_ECONOMIC_FUNCTION_GROUPS_MISSING')
    from openpyxl import load_workbook
    wb = load_workbook(workbook, read_only=False, data_only=False)
    try:
        for key in ECONOMIC_FUNCTION_GROUPS:
            item = groups[key]
            if (not isinstance(item, dict) or item.get('status') not in ('implemented', 'industry_adapted')
                    or not isinstance(item.get('source_economic_duties'), list)
                    or not item['source_economic_duties']
                    or not all(isinstance(duty, str) and duty.strip() for duty in item['source_economic_duties'])
                    or not isinstance(item.get('targets'), list) or not item['targets']
                    or (item.get('status') == 'industry_adapted' and
                        (not isinstance(item.get('adaptation_reason'), str) or not item['adaptation_reason'].strip()))):
                raise EvidenceError('FS_ECONOMIC_FUNCTION_GROUP_INVALID')
            for target in item['targets']:
                if (not isinstance(target, dict) or target.get('sheet') not in wb.sheetnames
                        or not isinstance(target.get('cell'), str)
                        or not re.fullmatch(r'[A-Z]{1,3}[1-9][0-9]{0,6}', target['cell'])):
                    raise EvidenceError('FS_ECONOMIC_FORMULA_TARGET_INVALID')
                if wb[target['sheet']][target['cell']].data_type != 'f':
                    raise EvidenceError('FS_ECONOMIC_FORMULA_TARGET_INVALID')
    finally:
        wb.close()
    return path

def timestamp(value) -> datetime:
    if not isinstance(value, str):
        raise EvidenceError('TIMESTAMP_REQUIRED')
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise EvidenceError('TIMESTAMP_TIMEZONE_REQUIRED')
    if parsed > datetime.now(timezone.utc):
        raise EvidenceError('FUTURE_TIMESTAMP')
    return parsed

NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
EXCEL_ERRORS = {'#NULL!', '#DIV/0!', '#VALUE!', '#REF!', '#NAME?', '#NUM!', '#N/A',
                '#GETTING_DATA', '#SPILL!', '#CALC!', '#FIELD!', '#BLOCKED!',
                '#CONNECT!', '#UNKNOWN!', '#BUSY!', '#DATA!', '#PYTHON!'}
WORKBOOK_SUFFIXES = {'.xlsx', '.xlsm', '.xltx', '.xltm', '.xls', '.xlsb'}

def numeric_cache(text: str) -> bool:
    value = text.strip()
    try:
        return bool(NUMBER.fullmatch(value)) and math.isfinite(float(value))
    except (ValueError, OverflowError):
        return False

def inspect_cache(workbook: Path) -> dict:
    rows, missing, errors, invalid = [], [], [], []
    with zipfile.ZipFile(workbook) as z:
        shared_count = None
        if 'xl/sharedStrings.xml' in z.namelist():
            shared_count = len(ET.fromstring(z.read('xl/sharedStrings.xml')).findall('s:si', NS))
        for name in sorted(z.namelist()):
            if not name.startswith('xl/worksheets/') or not name.endswith('.xml'):
                continue
            root = ET.fromstring(z.read(name))
            for cell in root.findall('.//s:c', NS):
                if cell.find('s:f', NS) is None:
                    continue
                address = name + ':' + cell.get('r', '?')
                kind = cell.get('t', 'n')
                value = cell.find('s:v', NS)
                text = None if value is None else value.text
                inline = cell.find('s:is', NS)
                if kind == 'inlineStr' and inline is not None:
                    text = ''.join(x.text or '' for x in inline.findall('.//s:t', NS))
                absent = value is None and not (kind == 'inlineStr' and inline is not None)
                if absent or (text is None and kind not in ('str', 'inlineStr')):
                    missing.append(address)
                elif kind == 'e' or (text or '').strip().upper() in EXCEL_ERRORS:
                    errors.append(address)
                elif kind == 'n':
                    if not numeric_cache(text or ''):
                        invalid.append(address)
                elif kind == 'b':
                    if (text or '').strip() not in ('0', '1'):
                        invalid.append(address)
                elif kind == 's':
                    index = (text or '').strip()
                    if not index.isdecimal() or shared_count is None or int(index) >= shared_count:
                        invalid.append(address)
                elif kind == 'd':
                    try:
                        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T.+)?", text or ''):
                            raise ValueError('invalid date syntax')
                        datetime.fromisoformat((text or '').replace('Z', '+00:00'))
                    except ValueError:
                        invalid.append(address)
                elif kind not in ('str', 'inlineStr'):
                    invalid.append(address)
                rows.append([name, cell.get('r'), kind, text])
    signature = hashlib.sha256(json.dumps(rows, ensure_ascii=False,
                                        separators=(',', ':')).encode()).hexdigest()
    return {'workbook_sha256': sha(workbook), 'formula_cells': len(rows),
            'cached_formula_cells': len(rows) - len(missing),
            'missing_formula_cache_count': len(missing),
            'invalid_formula_cache_count': len(invalid),
            'formula_error_count': len(errors), 'cache_signature_sha256': signature,
            'missing_examples': missing[:5], 'error_examples': errors[:5],
            'invalid_examples': invalid[:5]}

def is_workbook_file(path: Path) -> bool:
    if path.suffix.lower() in WORKBOOK_SUFFIXES:
        return True
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            return 'xl/workbook.xml' in archive.namelist()
    return False

# User-decided outline-only delivery (shared by the commercial gate): outline first without
# finance_initial. Only the outline phase is reachable; body always needs finance first.
OUTLINE_ONLY_BASES = ('client_requested_outline_only', 'pre_signing_user_decision')
OUTLINE_ONLY_EXIT_CODE = 3
UNMEASURED_NUMERIC = re.compile(
    # Money: digits with 元/千元/万元/亿元, or bare 万/亿 not followed by a physical-quantity unit
    # (client-given scale such as “3万吨”“2万平方米” stays allowed).
    r'\d[\d,，.]*\s*(?:千元|万元|亿元|元|美元|欧元|%|％)'
    r'|\d[\d,，.]*\s*[万亿](?!\s*(?:吨|平|亩|人|户|台|辆|间|个|家|只|头|件|套|张|册|份|株|立方|方|米|公里|千瓦|瓦|度|千克|公斤|克|升|床|座|块|次))'
    # Indicators followed by a number within a short span (“回收期大约6年”“回收期（税后）6.5年”).
    r'|(?:回收期|回本|内部收益率|IRR|NPV|净现值|投资利润率|收益率|利润率|毛利率|净利率)[^\n\d]{0,10}\d')


def outline_text(path: Path) -> str:
    if path.suffix.lower() == '.docx':
        with zipfile.ZipFile(path) as archive:
            xml = archive.read('word/document.xml').decode('utf-8', errors='ignore')
        return re.sub(r'<[^>]+>', '', xml)
    return path.read_text(encoding='utf-8')


def assess_outline_only(payload: dict, target_phase: str, gate: str) -> dict:
    if target_phase != 'outline':
        raise EvidenceError('CF_OUTLINE_ONLY_CANNOT_ENTER_BODY')
    decision = payload.get('outline_only_decision')
    if not (isinstance(decision, dict) and decision.get('basis') in OUTLINE_ONLY_BASES
            and decision.get('decided_by') == 'user'
            and isinstance(decision.get('source_note'), str) and decision['source_note'].strip()):
        raise EvidenceError('CF_OUTLINE_ONLY_USER_DECISION_REQUIRED')
    timestamp(decision.get('recorded_at'))
    evidence = artifact(decision.get('evidence'), 'CF_OUTLINE_ONLY_DECISION_EVIDENCE')
    outline = artifact(payload.get('outline_artifact'), 'CF_OUTLINE_ONLY_OUTLINE')
    if evidence.resolve() == outline.resolve():
        raise EvidenceError('CF_OUTLINE_ONLY_DECISION_EVIDENCE_IS_OUTLINE')
    if payload.get('outline_numeric_conclusions') is not False or UNMEASURED_NUMERIC.search(outline_text(outline)):
        raise EvidenceError('CF_OUTLINE_ONLY_NUMERIC_CONCLUSIONS_FORBIDDEN')
    return {'status': 'OUTLINE_ONLY_NO_FINANCE', 'gate': gate, 'reason': 'CF_OUTLINE_ONLY_USER_DECISION',
            'document_type': payload.get('document_type'), 'target_phase': 'outline', 'basis': decision['basis'],
            'outline_only': True, 'finance_ready_for_outline': False, 'stage_entry_eligible': True,
            'finance_initial_required_before_body': True, 'release_eligible': False,
            'decision_evidence': {'path': str(evidence), 'sha256': sha(evidence)},
            'outline_artifact': {'path': str(outline), 'sha256': sha(outline)},
            'exit_code': OUTLINE_ONLY_EXIT_CODE,
            'limits': 'Outline delivered without initial finance by recorded user decision; not a finance PASS. '
                      'The decision record is bound but its authorship cannot be proven by this gate. Expanding to a '
                      'full report requires finance_initial first and an outline recheck against the model.'}


_METHOD_AUDIT_CACHE: dict = {}

def validate_method_audit(ref, workbook):
    """Bind the method-audit report to the current workbook and re-run the audit live."""
    path = artifact(ref, 'FINANCIAL_METHOD_AUDIT')
    report = read_json(path)
    workbook_sha = sha(workbook)
    if (report.get('status') != 'PASS' or report.get('mode') != 'workbook'
            or report.get('workbook_sha256') != workbook_sha):
        raise EvidenceError('FS_FINANCIAL_METHOD_AUDIT_REPORT_INVALID')
    if workbook_sha not in _METHOD_AUDIT_CACHE:
        try:
            _METHOD_AUDIT_CACHE[workbook_sha] = audit_financial_model.workbook_audit(workbook)
        except Exception as exc:
            raise EvidenceError('FS_FINANCIAL_METHOD_AUDIT_UNREADABLE') from exc
    live = _METHOD_AUDIT_CACHE[workbook_sha]
    if live['status'] != 'PASS':
        raise EvidenceError('FS_FINANCIAL_METHOD_AUDIT_FAIL:' + ','.join(sorted(live['finding_counts'])))
    return path

def assess(payload: dict, target_phase: str = 'outline', historical: bool = False) -> dict:
    def fail(reason):
        return {'status': 'FAIL', 'gate': 'FS_FINANCE_FIRST_WORKFLOW_FIT',
                'reason': reason, 'finance_ready_for_outline': False,
                'release_eligible': False}
    if historical:
        if payload.get('historical_read_only') is True and payload.get('new_artifacts_requested') is False:
            return {'status': 'HISTORICAL_AUDIT_ONLY', 'gate': 'FS_FINANCE_FIRST_WORKFLOW_FIT',
                    'finance_ready_for_outline': False, 'release_eligible': False,
                    'reason': 'HISTORICAL_MODE_DOES_NOT_AUTHORIZE_NEW_ARTIFACTS'}
        return fail('HISTORICAL_MODE_NEW_ARTIFACTS_FORBIDDEN')
    if isinstance(payload, dict) and payload.get('delivery_scope') == 'outline_only':
        try:
            return assess_outline_only(payload, target_phase, 'FS_FINANCE_FIRST_WORKFLOW_FIT')
        except (EvidenceError, OSError, ValueError, TypeError, KeyError, zipfile.BadZipFile) as exc:
            return fail(str(exc))
    if payload.get('document_type') != 'feasibility_study':
        return {'status': 'NOT_APPLICABLE', 'gate': 'FS_FINANCE_FIRST_WORKFLOW_FIT',
                'finance_ready_for_outline': False, 'release_eligible': False}
    try:
        if payload.get('schema') != WORKFLOW_SCHEMA or payload.get('workflow_policy') != POLICY:
            raise EvidenceError('FS_WORKFLOW_POLICY_REQUIRED')
        if target_phase not in PHASES:
            raise EvidenceError('FS_TARGET_PHASE_INVALID')
        events = payload.get('events')
        if not isinstance(events, list) or not events:
            raise EvidenceError('FS_FINANCE_INITIAL_EVENT_REQUIRED')
        if not isinstance(events[0], dict) or events[0].get('phase') != 'finance_initial':
            raise EvidenceError('FS_FINANCE_NOT_FIRST')
        baseline_path = artifact({'path': payload.get('financial_baseline_path'),
                                  'sha256': payload.get('financial_baseline_sha256')}, 'FINANCIAL_BASELINE')
        baseline_sha = sha(baseline_path)
        baseline = read_json(baseline_path)
        if baseline.get('schema') != BASELINE_SCHEMA or baseline.get('financial_stage') != 'initial_model':
            raise EvidenceError('FS_INITIAL_MODEL_BASELINE_REQUIRED')
        revision = baseline.get('model_revision')
        if type(revision) is not int or revision < 1 or type(payload.get('model_revision')) is not int or payload.get('model_revision') != revision:
            raise EvidenceError('FS_MODEL_REVISION_MISMATCH')
        frozen_at = timestamp(baseline.get('frozen_at'))
        refs = {name: artifact(baseline.get(name), name.upper()) for name in
                ('workbook', 'inputs', 'results', 'native_recalculation', 'independent_financial_review')}
        current_inputs = artifact(payload.get('current_inputs'), 'CURRENT_INPUTS')
        if current_inputs.resolve() != refs['inputs'].resolve() or sha(current_inputs) != baseline['inputs']['sha256']:
            raise EvidenceError('FS_INPUT_CHANGE_INVALIDATES_BASELINE')
        if payload.get('finance_ready_for_outline') is not True:
            raise EvidenceError('FS_FINANCE_NOT_READY')
        manifest_path, _ = default_paths()
        structure = validate_template(refs['workbook'], read_json(manifest_path), project_mode=True)
        if structure['status'] != 'PASS':
            raise EvidenceError('FS_TEMPLATE_STRUCTURE_INVALID')
        caches = inspect_cache(refs['workbook'])
        if (not caches['formula_cells'] or caches['missing_formula_cache_count']
                or caches['formula_error_count'] or caches['invalid_formula_cache_count']):
            raise EvidenceError('FS_NATIVE_FORMULA_CACHE_INVALID')
        native = read_json(refs['native_recalculation'])
        if (native.get('status') != 'PASS' or native.get('engine') not in ('WPS', 'Excel')
                or native.get('workbook_sha256') != sha(refs['workbook'])
                or native.get('cache_signature_sha256') != caches['cache_signature_sha256']
                or native.get('formula_error_count') != 0):
            raise EvidenceError('FS_NATIVE_RECALC_EVIDENCE_INVALID')
        review = read_json(refs['independent_financial_review'])
        if not isinstance(review.get('checks'), dict):
            raise EvidenceError('FS_INDEPENDENT_FINANCIAL_REVIEW_INVALID')
        author, reviewer = baseline.get('model_author'), review.get('reviewer')
        if (not isinstance(author, str) or not author.strip() or not isinstance(reviewer, str)
                or not reviewer.strip() or reviewer.strip() == author.strip()
                or review.get('status') != 'PASS' or review.get('independent') is not True
                or review.get('financial_stage') != 'initial_model'
                or review.get('workbook_sha256') != sha(refs['workbook'])
                or review.get('inputs_sha256') != sha(refs['inputs'])
                or review.get('results_sha256') != sha(refs['results'])
                or not all(review.get('checks', {}).get(key) is True for key in CHECKS)):
            raise EvidenceError('FS_INDEPENDENT_FINANCIAL_REVIEW_INVALID')
        refs['economic_function_completion'] = validate_economic_completion(
            review.get('economic_function_completion_report'), refs['workbook'], revision, author)
        refs['financial_method_audit'] = validate_method_audit(
            review.get('financial_method_audit_report'), refs['workbook'])
        if baseline.get('body_appendix_workbook_same_model') is True:
            raise EvidenceError('FS_PRE_BODY_SAME_MODEL_CLAIM_INVALID')
        finance_paths = {baseline_path.resolve(), *(path.resolve() for path in refs.values())}
        finance_hashes = {baseline_sha, *(sha(path) for path in refs.values())}
        stage_paths, stage_hashes = set(), set()
        seen, prior_time = [], frozen_at
        for event in events:
            if not isinstance(event, dict) or event.get('phase') not in PHASES:
                raise EvidenceError('FS_STAGE_SEQUENCE_INVALID')
            phase = event['phase']
            if phase in seen or PHASES.index(phase) != len(seen):
                raise EvidenceError('FS_STAGE_SEQUENCE_INVALID')
            completed = timestamp(event.get('completed_at'))
            if completed < prior_time:
                raise EvidenceError('FS_STAGE_TIME_ORDER_INVALID')
            prior_time = completed
            event_file = artifact(event.get('artifact'), phase.upper())
            if event.get('financial_baseline_sha256') != baseline_sha:
                raise EvidenceError('FS_DOWNSTREAM_BASELINE_STALE')
            if phase == 'finance_initial' and event_file.resolve() != baseline_path.resolve():
                raise EvidenceError('FS_INITIAL_EVENT_BASELINE_MISMATCH')
            if phase in ('outline', 'body'):
                if event.get('artifact_role') != phase:
                    raise EvidenceError('FS_STAGE_ARTIFACT_ROLE_MISMATCH')
                event_path, event_sha = event_file.resolve(), sha(event_file)
                if event_path in finance_paths or event_sha in finance_hashes:
                    raise EvidenceError('FS_STAGE_ARTIFACT_REUSES_FINANCE_EVIDENCE')
                if event_path in stage_paths or event_sha in stage_hashes:
                    raise EvidenceError('FS_STAGE_ARTIFACT_REUSED')
                if is_workbook_file(event_file):
                    raise EvidenceError('FS_STAGE_WORKBOOK_ARTIFACT_FORBIDDEN')
                stage_paths.add(event_path)
                stage_hashes.add(event_sha)
            seen.append(phase)
        needed = PHASES[:PHASES.index(target_phase)]
        if any(phase not in seen for phase in needed):
            raise EvidenceError('FS_REQUIRED_PREDECESSOR_MISSING')
        return {'status': 'PASS', 'gate': 'FS_FINANCE_FIRST_WORKFLOW_FIT',
                'reason': 'FS_FINANCE_FIRST_STAGE_ENTRY_VERIFIED', 'target_phase': target_phase,
                'finance_ready_for_outline': True, 'financial_baseline_path': str(baseline_path),
                'financial_baseline_sha256': baseline_sha, 'model_revision': revision,
                'verified_phases': seen, 'cache_inspection': caches,
                'release_eligible': False,
                'limits': 'Validates bound evidence and stage entry, not professional approval, native UI actions or final release.'}
    except (EvidenceError, OSError, ValueError, TypeError, KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        return fail(str(exc))

def plugged_sheet_part(archive) -> str:
    """Path of the balance-sheet worksheet part inside a template copy (self-test helper)."""
    wb = archive.read('xl/workbook.xml').decode('utf-8')
    rels = archive.read('xl/_rels/workbook.xml.rels').decode('utf-8')
    rid = re.search(r'<sheet [^>]*name="12-资产负债表资产"[^>]*r:id="(rId\d+)"', wb).group(1)
    target = re.search(r'Id="' + rid + r'"[^>]*Target="([^"]+)"', rels) or re.search(r'Target="([^"]+)"[^>]*Id="' + rid + '"', rels)
    path = target.group(1).lstrip('/')
    return path if path.startswith('xl/') else 'xl/' + path

def reference(path: Path) -> dict:
    return {'path': str(path.resolve()), 'sha256': sha(path)}

def self_test() -> dict:
    """Synthetic receipts test the contract, not an actual project or business model."""
    with tempfile.TemporaryDirectory(prefix='beiming-finance-first-test-') as temp:
        root = Path(temp)
        _, template = default_paths()
        workbook = root / 'synthetic.xlsx'
        workbook.write_bytes(template.read_bytes())
        def write(name, value):
            p = root / name
            p.write_text(json.dumps(value, ensure_ascii=False, indent=2))
            return p
        inputs = write('inputs.json', {'synthetic_test_only': True, 'quantity': 1})
        results = write('results.json', {'synthetic_test_only': True, 'result': 1})
        caches = inspect_cache(workbook)
        from openpyxl import load_workbook
        fixture_wb = load_workbook(workbook, data_only=False)
        fixture_target = next({'sheet': ws.title, 'cell': cell.coordinate}
            for ws in fixture_wb for row in ws for cell in row if cell.data_type == 'f')
        fixture_wb.close()
        economic_template = {'synthetic_test_only': True, 'status': 'PASS', 'independent': True,
            'reviewer': 'synthetic-independent-reviewer', 'workbook_sha256': sha(workbook),
            'model_revision': 1, 'missing_required_functions_count': 0,
            'all_source_economic_roles_reviewed': True, 'industry_adaptations_reviewed': True,
            'functions': {key: {'status': 'implemented', 'source_economic_duties': ['synthetic-only fixture'],
                'targets': [fixture_target]} for key in ECONOMIC_FUNCTION_GROUPS}}
        economic = write('economic.json', economic_template)
        def method_report(name, target):
            try:
                report = audit_financial_model.workbook_audit(target)
            except Exception as exc:  # unreadable fixture workbooks fail at the cache gate first
                report = {'status': 'FAIL', 'mode': 'workbook', 'workbook_sha256': sha(target), 'error': str(exc)}
            return write(name, report)
        method = method_report('method-audit.json', workbook)
        native = write('native.json', {'synthetic_test_only': True, 'status': 'PASS', 'engine': 'WPS',
                    'workbook_sha256': sha(workbook), 'cache_signature_sha256': caches['cache_signature_sha256'],
                    'formula_error_count': 0})
        review = write('review.json', {'synthetic_test_only': True, 'status': 'PASS', 'independent': True,
                    'financial_stage': 'initial_model', 'reviewer': 'synthetic-independent-reviewer',
                    'workbook_sha256': sha(workbook), 'inputs_sha256': sha(inputs), 'results_sha256': sha(results),
                    'economic_function_completion_report': reference(economic),
                    'financial_method_audit_report': reference(method),
                    'checks': {key: True for key in CHECKS}})
        frozen = '2026-09-27T00:00:00+08:00'
        b = {'schema': BASELINE_SCHEMA, 'financial_stage': 'initial_model', 'model_revision': 1,
             'model_author': 'synthetic-model-author', 'frozen_at': frozen,
             'workbook': reference(workbook), 'inputs': reference(inputs), 'results': reference(results),
             'native_recalculation': reference(native), 'independent_financial_review': reference(review)}
        baseline = write('baseline.json', b)
        outline = write('outline.json', {'synthetic_test_only': True, 'phase': 'outline'})
        body = write('body.json', {'synthetic_test_only': True, 'phase': 'body'})
        p = {'schema': WORKFLOW_SCHEMA, 'workflow_policy': POLICY, 'document_type': 'feasibility_study',
             'financial_baseline_path': str(baseline), 'financial_baseline_sha256': sha(baseline),
             'model_revision': 1, 'finance_ready_for_outline': True, 'current_inputs': reference(inputs),
             'events': [{'phase': phase, 'artifact_role': phase, 'completed_at': frozen, 'artifact': reference(path),
                         'financial_baseline_sha256': sha(baseline)} for phase, path in
                        zip(PHASES[:3], [baseline, outline, body])]}
        cases = []
        def run(identifier, name, value, expected, reason=None, target='delivery_qa', historical=False):
            actual = assess(value, target, historical)
            ok = actual['status'] == expected and (reason is None or actual.get('reason') == reason)
            cases.append({'id': identifier, 'name': name, 'expected': expected,
                          'actual': actual['status'], 'reason': actual.get('reason'), 'passed': ok})
        run('FF01', 'verified finance then outline then body', p, 'PASS')
        x = copy.deepcopy(p); x['events'] = x['events'][:1]
        run('FF02', 'no outline or body needed for finance completion; research is internal', x, 'PASS', target='outline')
        x = copy.deepcopy(p); x['events'][0]['phase'] = 'outline'
        run('FF03', 'outline cannot precede verified finance', x, 'FAIL', 'FS_FINANCE_NOT_FIRST')
        x = copy.deepcopy(p); x['events'][0]['phase'] = 'body'
        run('FF04', 'body cannot precede verified finance', x, 'FAIL', 'FS_FINANCE_NOT_FIRST')
        x = copy.deepcopy(p); x['events'].pop(1)
        run('FF05', 'cannot skip outline', x, 'FAIL', 'FS_STAGE_SEQUENCE_INVALID')
        x = copy.deepcopy(p); x['events'][0]['phase'] = 'source_intake'
        run('FF06', 'source intake cannot be an outer predecessor of finance', x, 'FAIL', 'FS_FINANCE_NOT_FIRST')
        x = copy.deepcopy(p); x['financial_baseline_path'] = str(root/'absent.json')
        run('FF07', 'claimed ready with missing evidence', x, 'FAIL', 'FINANCIAL_BASELINE_FILE_MISSING')
        rb = copy.deepcopy(b); rb['independent_financial_review']['sha256'] = '0'*64
        modified = write('bad-review-baseline.json', rb)
        x = copy.deepcopy(p); x['financial_baseline_path'] = str(modified); x['financial_baseline_sha256'] = sha(modified)
        run('FF08', 'structure alone cannot replace independent review', x, 'FAIL', 'INDEPENDENT_FINANCIAL_REVIEW_SHA_MISMATCH')
        rb = copy.deepcopy(b); rb['body_appendix_workbook_same_model'] = True
        modified = write('false-body-baseline.json', rb)
        x = copy.deepcopy(p); x['financial_baseline_path'] = str(modified); x['financial_baseline_sha256'] = sha(modified)
        run('FF09', 'initial model cannot claim a body already tied out', x, 'FAIL', 'FS_PRE_BODY_SAME_MODEL_CLAIM_INVALID')
        new_inputs = write('new-inputs.json', {'synthetic_test_only': True, 'quantity': 2})
        x = copy.deepcopy(p); x['current_inputs'] = reference(new_inputs)
        run('FF10', 'changed input invalidates old baseline', x, 'FAIL', 'FS_INPUT_CHANGE_INVALIDATES_BASELINE')
        x = copy.deepcopy(p); x['events'][1]['financial_baseline_sha256'] = '0'*64
        run('FF11', 'old downstream baseline rejected', x, 'FAIL', 'FS_DOWNSTREAM_BASELINE_STALE')
        x = copy.deepcopy(p); x['existing_old_draft'] = reference(body); x['events'] = x['events'][1:]
        run('FF12', 'old draft still requires finance first', x, 'FAIL', 'FS_FINANCE_NOT_FIRST')
        def economic_payload(identifier, changed_report=None, missing_check=False, missing_ref=False):
            local_review = read_json(review)
            if missing_check: local_review['checks'].pop('economic_function_completeness')
            if missing_ref: local_review.pop('economic_function_completion_report')
            if changed_report is not None:
                local_economic = write(identifier + '-economic.json', changed_report)
                local_review['economic_function_completion_report'] = reference(local_economic)
            local_review_path = write(identifier + '-review.json', local_review)
            local_b = copy.deepcopy(b); local_b['independent_financial_review'] = reference(local_review_path)
            local_b_path = write(identifier + '-baseline.json', local_b)
            x = copy.deepcopy(p)
            x.update(financial_baseline_path=str(local_b_path), financial_baseline_sha256=sha(local_b_path))
            x['events'][0]['artifact'] = reference(local_b_path)
            for event in x['events']: event['financial_baseline_sha256'] = sha(local_b_path)
            return x
        run('FF33', 'seven old checks cannot replace function completeness',
            economic_payload('FF33', missing_check=True), 'FAIL', 'FS_INDEPENDENT_FINANCIAL_REVIEW_INVALID')
        run('FF34', 'native and structure pass without physical function evidence',
            economic_payload('FF34', missing_ref=True), 'FAIL', 'ECONOMIC_FUNCTION_COMPLETION_REFERENCE_MISSING')
        e = copy.deepcopy(economic_template); e['workbook_sha256'] = '0'*64
        run('FF35', 'economic report for another workbook is stale',
            economic_payload('FF35', e), 'FAIL', 'FS_ECONOMIC_FUNCTION_COMPLETION_INVALID')
        e = copy.deepcopy(economic_template); e['missing_required_functions_count'] = 1
        run('FF36', 'missing required economic function invalidates completion',
            economic_payload('FF36', e), 'FAIL', 'FS_ECONOMIC_FUNCTION_COMPLETION_INVALID')
        e = copy.deepcopy(economic_template); e['reviewer'] = 'synthetic-model-author'
        run('FF37', 'author cannot certify own complete economic functions',
            economic_payload('FF37', e), 'FAIL', 'FS_ECONOMIC_FUNCTION_COMPLETION_INVALID')
        e = copy.deepcopy(economic_template); e['functions']['cost_nature']['targets'] = [{'sheet': fixture_target['sheet'], 'cell': 'A1'}]
        run('FF38', 'a table title is not an implemented economic formula',
            economic_payload('FF38', e), 'FAIL', 'FS_ECONOMIC_FORMULA_TARGET_INVALID')
        e = copy.deepcopy(economic_template); e['functions']['break_even']['targets'] = [{'sheet': 'not-a-sheet', 'cell': 'A1'}]
        run('FF39', 'economic formula target must exist in current workbook',
            economic_payload('FF39', e), 'FAIL', 'FS_ECONOMIC_FORMULA_TARGET_INVALID')
        e = copy.deepcopy(economic_template); e['functions'].pop('single_factor_sensitivity')
        run('FF40', 'multi-factor scenarios do not silently replace single-factor sensitivity',
            economic_payload('FF40', e), 'FAIL', 'FS_ECONOMIC_FUNCTION_GROUPS_MISSING')
        e = copy.deepcopy(economic_template); e['functions']['cost_nature']['source_economic_duties'] = [None]
        run('FF41', 'empty source-duty elements are not a real economic mapping',
            economic_payload('FF41', e), 'FAIL', 'FS_ECONOMIC_FUNCTION_GROUP_INVALID')
        e = copy.deepcopy(economic_template); e['functions']['break_even'].update(status='industry_adapted', adaptation_reason=1)
        run('FF42', 'industry-adaptation reason must be meaningful text',
            economic_payload('FF42', e), 'FAIL', 'FS_ECONOMIC_FUNCTION_GROUP_INVALID')
        for identifier, invalid_revision in [('FF43', True), ('FF44', 1.0)]:
            e = copy.deepcopy(economic_template); e['model_revision'] = invalid_revision
            run(identifier, 'economic revision requires a genuine integer',
                economic_payload(identifier, e), 'FAIL', 'FS_ECONOMIC_FUNCTION_COMPLETION_INVALID')
        # Remove a genuine formula cache while keeping formula count/template topology unchanged.
        broken = root / 'cache-missing.xlsx'; removed = False
        with zipfile.ZipFile(workbook) as src, zipfile.ZipFile(broken, 'w') as dst:
            for info in src.infolist():
                data = src.read(info.filename)
                if not removed and info.filename.startswith('xl/worksheets/') and info.filename.endswith('.xml'):
                    xml = ET.fromstring(data)
                    for cell in xml.findall('.//s:c', NS):
                        if cell.find('s:f', NS) is not None:
                            cell.remove(cell.find('s:v', NS)); removed = True; break
                    data = ET.tostring(xml, encoding='utf-8')
                dst.writestr(info, data)
        rb = copy.deepcopy(b); rb['workbook'] = reference(broken)
        modified = write('missing-cache-baseline.json', rb)
        x = copy.deepcopy(p); x['financial_baseline_path'] = str(modified); x['financial_baseline_sha256'] = sha(modified)
        run('FF13', 'native receipt alone cannot conceal missing formula cache', x, 'FAIL', 'FS_NATIVE_FORMULA_CACHE_INVALID')
        x = copy.deepcopy(p); x['events'][1].pop('artifact_role')
        run('FF14', 'outline role must be explicit', x, 'FAIL', 'FS_STAGE_ARTIFACT_ROLE_MISMATCH')
        x = copy.deepcopy(p); x['events'][1]['artifact'] = reference(baseline)
        run('FF15', 'baseline cannot be used as outline', x, 'FAIL', 'FS_STAGE_ARTIFACT_REUSES_FINANCE_EVIDENCE')
        x = copy.deepcopy(p); x['events'][1]['artifact'] = reference(inputs)
        run('FF16', 'financial inputs cannot be used as outline', x, 'FAIL', 'FS_STAGE_ARTIFACT_REUSES_FINANCE_EVIDENCE')
        x = copy.deepcopy(p); x['events'][2]['artifact'] = reference(outline)
        run('FF17', 'outline cannot also be used as body', x, 'FAIL', 'FS_STAGE_ARTIFACT_REUSED')
        duplicate = root / 'same-outline-other-path.json'; duplicate.write_bytes(outline.read_bytes())
        x = copy.deepcopy(p); x['events'][2]['artifact'] = reference(duplicate)
        run('FF18', 'duplicate outline bytes at another path cannot become body', x, 'FAIL', 'FS_STAGE_ARTIFACT_REUSED')
        foreign = root / 'foreign.xlsx'
        foreign.write_bytes(workbook.read_bytes())
        with zipfile.ZipFile(foreign, 'a') as archive: archive.comment = b'unrelated stage workbook'
        x = copy.deepcopy(p); x['events'][1]['artifact'] = reference(foreign)
        run('FF19', 'XLSX cannot masquerade as outline', x, 'FAIL', 'FS_STAGE_WORKBOOK_ARTIFACT_FORBIDDEN')
        renamed = root / 'foreign.md'; renamed.write_bytes(foreign.read_bytes())
        x = copy.deepcopy(p); x['events'][1]['artifact'] = reference(renamed)
        run('FF20', 'renaming workbook as Markdown does not make an outline', x, 'FAIL', 'FS_STAGE_WORKBOOK_ARTIFACT_FORBIDDEN')
        def cache_payload(identifier, kind, content, omit=False):
            changed = False
            modified_workbook = root / (identifier + '.xlsx')
            with zipfile.ZipFile(workbook) as src, zipfile.ZipFile(modified_workbook, 'w') as dst:
                for info in src.infolist():
                    data = src.read(info.filename)
                    if not changed and info.filename.startswith('xl/worksheets/') and info.filename.endswith('.xml'):
                        xml = ET.fromstring(data)
                        for cell in xml.findall('.//s:c', NS):
                            if cell.find('s:f', NS) is not None:
                                cell.set('t', kind)
                                value = cell.find('s:v', NS)
                                if omit: cell.remove(value)
                                else: value.text = content
                                changed = True; break
                        data = ET.tostring(xml, encoding='utf-8')
                    dst.writestr(info, data)
            cache = inspect_cache(modified_workbook)
            local_native = write(identifier + '-native.json', dict(synthetic_test_only=True,
                status='PASS', engine='WPS', workbook_sha256=sha(modified_workbook),
                cache_signature_sha256=cache['cache_signature_sha256'], formula_error_count=0))
            local_review = read_json(review); local_review['workbook_sha256'] = sha(modified_workbook)
            local_economic = copy.deepcopy(economic_template)
            local_economic['workbook_sha256'] = sha(modified_workbook)
            local_economic_path = write(identifier + '-economic.json', local_economic)
            local_review['economic_function_completion_report'] = reference(local_economic_path)
            local_review['financial_method_audit_report'] = reference(
                method_report(identifier + '-method.json', modified_workbook))
            local_review_path = write(identifier + '-review.json', local_review)
            local_baseline = copy.deepcopy(b)
            local_baseline.update(workbook=reference(modified_workbook),
                                  native_recalculation=reference(local_native),
                                  independent_financial_review=reference(local_review_path))
            local_baseline_path = write(identifier + '-baseline.json', local_baseline)
            x = copy.deepcopy(p)
            x.update(financial_baseline_path=str(local_baseline_path),
                     financial_baseline_sha256=sha(local_baseline_path))
            x['events'][0]['artifact'] = reference(local_baseline_path)
            for event in x['events']: event['financial_baseline_sha256'] = sha(local_baseline_path)
            return x
        for identifier, name, kind, content, expected, omit in (
            ('FF21', 'numeric cache rejects text', 'n', 'not-a-number', 'FAIL', False),
            ('FF22', 'boolean cache rejects 2', 'b', '2', 'FAIL', False),
            ('FF23', 'numeric cache rejects NaN', 'n', 'NaN', 'FAIL', False),
            ('FF24', 'numeric cache rejects infinity', 'n', 'INF', 'FAIL', False),
            ('FF25', 'string cannot conceal Excel error value', 'str', '#NUM!', 'FAIL', False),
            # FF26: the first formula cell is 项目概况!B9 = '1-投资估算表'!F51; its cached value is rewritten in
            # scientific notation but kept equal to the linked cell, so FORMULA_CACHE_STALE does not apply.
            ('FF26', 'scientific numeric cache is valid', 'n', '2.4063409075229911E+03', 'PASS', False),
            ('FF27', 'empty string value element is valid', 'str', None, 'PASS', False),
            ('FF28', 'boolean 1 cache is valid', 'b', '1', 'PASS', False),
            ('FF29', 'boolean 0 cache is valid', 'b', '0', 'PASS', False),
            ('FF30', 'string without value element is missing', 'str', None, 'FAIL', True),
            ('FF31', 'valid ISO date cache is allowed', 'd', '2026-09-27T00:00:00Z', 'PASS', False),
            ('FF32', 'invalid ISO date cache is rejected', 'd', '2026-02-30', 'FAIL', False),
        ):
            run(identifier, name, cache_payload(identifier, kind, content, omit), expected,
                'FS_NATIVE_FORMULA_CACHE_INVALID' if expected == 'FAIL' else None)
        def method_payload(identifier, workbook_variant=None, report_override=None, drop=False):
            target = workbook_variant or workbook
            cache = inspect_cache(target)
            local_native = write(identifier + '-native.json', dict(synthetic_test_only=True,
                status='PASS', engine='WPS', workbook_sha256=sha(target),
                cache_signature_sha256=cache['cache_signature_sha256'], formula_error_count=0))
            local_review = read_json(review); local_review['workbook_sha256'] = sha(target)
            local_economic = copy.deepcopy(economic_template); local_economic['workbook_sha256'] = sha(target)
            local_review['economic_function_completion_report'] = reference(write(identifier + '-economic.json', local_economic))
            if drop:
                local_review.pop('financial_method_audit_report')
            else:
                report = audit_financial_model.workbook_audit(target)
                if report_override:
                    report.update(report_override)
                local_review['financial_method_audit_report'] = reference(write(identifier + '-method.json', report))
            local_review_path = write(identifier + '-review.json', local_review)
            local_baseline = copy.deepcopy(b)
            local_baseline.update(workbook=reference(target), native_recalculation=reference(local_native),
                                  independent_financial_review=reference(local_review_path))
            local_baseline_path = write(identifier + '-baseline.json', local_baseline)
            x = copy.deepcopy(p)
            x.update(financial_baseline_path=str(local_baseline_path), financial_baseline_sha256=sha(local_baseline_path))
            x['events'][0]['artifact'] = reference(local_baseline_path)
            for event in x['events']: event['financial_baseline_sha256'] = sha(local_baseline_path)
            return x
        run('FF45', 'method audit report is required', method_payload('FF45', drop=True),
            'FAIL', 'FINANCIAL_METHOD_AUDIT_REFERENCE_MISSING')
        run('FF46', 'self-reported PASS for another workbook is rejected',
            method_payload('FF46', report_override={'workbook_sha256': '0' * 64}), 'FAIL', 'FS_FINANCIAL_METHOD_AUDIT_REPORT_INVALID')
        # A balance sheet that no longer balances. The live audit must catch it even when the
        # bound report claims PASS.
        plugged = root / 'plugged.xlsx'
        with zipfile.ZipFile(workbook) as src, zipfile.ZipFile(plugged, 'w') as dst:
            for info in src.infolist():
                data = src.read(info.filename)
                if info.filename == plugged_sheet_part(src):
                    text = data.decode('utf-8')
                    text, count = re.subn(r'(<c r="E15"[^>]*>(?:<f[^>]*/>|<f[^>]*>[^<]*</f>)<v>)([^<]*)(</v>)',
                                          lambda m: m.group(1) + repr(float(m.group(2)) + 100) + m.group(3), text, count=1)
                    if count != 1:
                        raise EvidenceError('SELF_TEST_FIXTURE_BUILD_FAILED')
                    data = text.encode('utf-8')
                dst.writestr(info, data)
        run('FF47', 'live audit rejects an unbalanced balance sheet despite a PASS report',
            method_payload('FF47', plugged, report_override={'status': 'PASS', 'workbook_sha256': sha(plugged), 'mode': 'workbook'}),
            'FAIL')
        if cases[-1]['passed']:
            cases[-1]['passed'] = (cases[-1]['reason'] or '').startswith('FS_FINANCIAL_METHOD_AUDIT_FAIL')
        return {'status': 'PASS' if all(c['passed'] for c in cases) else 'FAIL',
                'test_scope': f'{len(cases)} synthetic evidence-contract fixtures; no project/native/professional approval claimed',
                'passed': sum(c['passed'] for c in cases), 'total': len(cases), 'cases': cases}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', type=Path)
    parser.add_argument('--target-phase', choices=PHASES, default='outline')
    parser.add_argument('--historical-read-only', action='store_true')
    parser.add_argument('--inspect-workbook', type=Path)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    try:
        if args.self_test:
            report = self_test()
        elif args.inspect_workbook:
            report = inspect_cache(args.inspect_workbook)
        elif args.payload:
            report = assess(read_json(args.payload), args.target_phase, args.historical_read_only)
        else:
            parser.error('--payload, --inspect-workbook or --self-test is required')
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if report.get('status') == 'OUTLINE_ONLY_NO_FINANCE':
            return OUTLINE_ONLY_EXIT_CODE
        return 1 if report.get('status') == 'FAIL' else 0
    except (OSError, ValueError, TypeError, zipfile.BadZipFile, ET.ParseError, EvidenceError) as exc:
        print(json.dumps({'status': 'FAIL', 'reason': str(exc), 'release_eligible': False}, ensure_ascii=False))
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
