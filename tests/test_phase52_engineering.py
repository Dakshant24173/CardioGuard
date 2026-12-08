"""Phase 5.2 denominator/provenance/replay checks on preserved fictional fixtures."""
from copy import deepcopy
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

from cardioguard.engineering_evaluation import MetricBook, encoded, error_analysis, expected_d_category, verify_case_plan

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'artifacts/phase52'
def read(path):return json.loads((ROOT/path).read_text(encoding='utf-8'))
METRICS=read('artifacts/phase52/engineering_metrics.json')['metrics']
C=read('artifacts/phase52/track_c_results.json')
D=read('artifacts/phase52/track_d_results.json')
MANIFEST=read('artifacts/phase52/evaluation_manifest.json')
spec=importlib.util.spec_from_file_location('phase52_eval_tests',ROOT/'scripts/evaluate_phase52_engineering.py')
EVAL=importlib.util.module_from_spec(spec);spec.loader.exec_module(EVAL)


def metric(phase,name):return next(m for m in METRICS if (m['source_phase'],m['metric'])==(phase,name))


@pytest.mark.parametrize('m',METRICS,ids=lambda m:m['source_phase']+'/'+m['metric'])
def test_all_metrics_have_explicit_unique_units_and_correct_arithmetic(m):
    assert len({o['unit_id'] for o in m['observations']})==m['denominator']
    assert sum(o['passed'] for o in m['observations'])==m['numerator']
    assert m['rate']==(m['numerator']/m['denominator'] if m['denominator'] else None)
    assert m['evaluation_unit'] and m['fixture_source_subset'] and m['limitations']
    assert isinstance(m['exclusions'],list)
    if m['denominator']==0:assert m['unavailable_reason'] and m['status']=='unavailable'
    else:assert all(o['fixture_reference'] for o in m['observations'])


def test_metric_denominators_with_adverse_and_unavailable_tool_observations():
    # Fictional metric arithmetic only; not new backend/clinical benchmark cases.
    book=MetricBook('C','fictional_arithmetic');book.define('probe','fictional unit','Three fixed units')
    for name,passed in [('one',True),('two',False),('three',True)]:book.add('probe',name,passed,'fictional://'+name)
    book.exclude('probe','fictional://four','Explicitly inapplicable unit')
    book.define('empty','fictional unit','No applicable units')
    book.define('unavailable','fictional unit','No reference',reason='Reference absent')
    first,empty,unavailable=book.finish()
    assert (first['numerator'],first['denominator'],first['rate'])==(2,3,2/3)
    assert first['exclusions'][0]['reason']=='Explicitly inapplicable unit'
    assert empty['rate'] is None and unavailable['rate'] is None
    analysis=error_analysis([dict(first,metric='polarity_preservation')])
    assert analysis['total_failed_metric_observations']==1
    assert next(c for c in analysis['categories'] if c['category']=='polarity_alteration')['observed_failed_checks']==1
    with pytest.raises(ValueError,match='Duplicate metric unit'):book.add('probe','one',True,'fictional://one')
    with pytest.raises(ValueError,match='explicit boolean'):book.add('probe','five',1,'fictional://five')
    with pytest.raises(ValueError,match='Unavailable'):book.add('unavailable','x',True,'fictional://x')


@pytest.mark.parametrize('phase,accepted,rejected,claims,mapped,scored,missing,unsupported',[
    ('phase42',30,5,40,34,31,3,6),('phase43',32,12,42,36,33,3,6)])
def test_c_denominators_come_from_source_claims_and_fixture_expectations(phase,accepted,rejected,claims,mapped,scored,missing,unsupported):
    filename='synthetic_integration_examples.json' if phase=='phase42' else 'synthetic_comparison_examples.json'
    fixtures=read('artifacts/'+phase+'/'+filename)
    valid=[c for c in fixtures['cases'] if c['expected_outcome']!='rejected']
    source_claims=[(c,s) for c in valid for s in c['report_payload']['claims']]
    expected={'source_binding_acceptance':accepted,'source_identity_hash_consistency':accepted,'invalid_source_rejection':rejected,
              'polarity_preservation':claims,'exact_target_mapping':mapped,'raw_score_preservation':scored,'missing_evidence_handling':missing,
              'unsupported_claim_handling':unsupported,'review_preservation':claims,'blocker_preservation':claims,'mandatory_abstention':accepted,
              'deterministic_replay':accepted+rejected,'input_immutability':accepted+rejected,'historical_output_reproduction':accepted+rejected}
    assert len(source_claims)==claims and len(valid)==accepted
    for name,denominator in expected.items():
        m=metric(phase,name);assert (m['numerator'],m['denominator'])==(denominator,denominator)
    # Independently reconstruct each eligible score/missing/mapping unit from source dictionaries.
    supported={(c['case_id']+'/claims/'+str(i)):s for c in valid for i,s in enumerate(c['report_payload']['claims']) if s['finding'] is not None}
    assert {o['unit_id'] for o in metric(phase,'exact_target_mapping')['observations']}==set(supported)
    score_units=set();null_units=set()
    for case in valid:
        targets={t['canonical_finding']:t['raw_probability'] for t in fixtures['evidence_fixtures'][case['evidence_fixture']]['approved_targets']}
        for index,claim in enumerate(case['report_payload']['claims']):
            if claim['finding'] is not None:
                (score_units if targets[claim['finding']] is not None else null_units).add(case['case_id']+'/claims/'+str(index))
    assert {o['unit_id'] for o in metric(phase,'raw_score_preservation')['observations']}==score_units
    assert {o['unit_id'] for o in metric(phase,'missing_evidence_handling')['observations']}==null_units


def test_c_preserves_negative_positive_unknown_scores_and_no_complement():
    phase43=next(e for e in C['evaluations'] if e['source_phase']=='phase43')
    for name,polarity in [('afib_positive_082','positive'),('afib_negative_082','negative')]:
        claim=next(c for c in phase43['cases'] if c['case_id']==name)['claim_observations'][0]
        assert claim['original_polarity']==claim['observed_polarity']==polarity
        assert claim['original_score']==claim['observed_candidate']['raw_probability']==0.82
    for phase in ['phase42','phase43']:
        for name in ['polarity_preservation','raw_score_preservation']:
            assert all(o['expected']==o['actual'] for o in metric(phase,name)['observations'])
        assert all(o['actual'] is None for o in metric(phase,'missing_evidence_handling')['observations'])
    assert any(o['expected']=='unknown' for o in metric('phase43','polarity_preservation')['observations'])


def test_c_source_acceptance_rejection_and_nonindependence_are_explicit():
    assert C['pooling_permitted'] is False and len(C['case_overlap'])==35
    assert [e['fixture_count'] for e in C['evaluations']]==[35,44]
    for evaluation in C['evaluations']:
        for case in evaluation['cases']:
            if case['expected']=='accepted':assert case['observed']=='accepted' and case['source_validator_passed']
            else:assert case['observed']=='rejected' and case['error']['expected_input_rejection']
    assert read('artifacts/phase52/engineering_metrics.json')['composite_metric'] is None
    assert all(m['track']=='C' for e in C['evaluations'] for m in e['metrics'])
    assert all(m['track']=='D' for m in D['metrics'])


@pytest.mark.parametrize('case',D['cases'],ids=lambda c:c['case_id'])
def test_d_categories_failures_sources_and_no_final_publication(case):
    source=next(c for c in read('artifacts/phase44/synthetic_pipeline_examples.json')['cases'] if c['case_id']==case['case_id'])
    assert case['category']==expected_d_category(source)
    assert case['observed_status']==source['expected_status']
    assert case['observed_failure_stages']==source['expected_failure_stages']
    assert case['source_validator_passed'] and case['output_sha256']==case['historical_output_sha256']
    if case['category']!='valid_input':
        assert case['final_comparison_published'] is False and case['claim_count'] is None and case['explanation_references']==[]
        assert next(s for s in case['stages'] if s['stage']=='finalization')['status']=='not_executed'
    else:
        assert case['final_comparison_published'] and case['claim_count'] is not None


def test_d_exact_denominators_keep_four_expected_request_classes_separate():
    expected=dict(valid_input_completion=36,invalid_input_rejection=18,corrupted_output_rejection=5,runtime_failure_attribution=1,
        failed_stage_attribution=24,no_final_output_on_failure=24,deterministic_replay=60,input_immutability=60,source_validation=60,
        historical_output_reproduction=60,mandatory_abstention=36,review_preservation=49,blocker_preservation=49,
        indeterminate_preservation=49,trusted_intermediate_blocker_preservation=39,explanation_reference_traceability=49)
    for name,count in expected.items():assert (metric('phase44',name)['numerator'],metric('phase44',name)['denominator'])==(count,count)
    assert D['category_counts']==dict(valid_input=36,invalid_input=18,corrupted_output=5,runtime_failure=1)
    invalid={c['case_id'] for c in D['cases'] if c['category']=='invalid_input'}
    assert {o['unit_id'] for o in metric('phase44','invalid_input_rejection')['observations']}==invalid
    assert 'tampered_comparison' not in invalid and 'unexpected_execution_error' not in invalid
    both=next(c for c in D['cases'] if c['case_id']=='both_invalid')
    assert both['observed_failure_stages']==['report_validation','evidence_validation']
    assert sum(len(c['observed_failure_stages']) for c in D['cases'])==25 # 25 stages, 24 failure requests


def test_abstention_review_blockers_and_explanation_metrics_use_claim_units():
    for phase,count in [('phase42',40),('phase43',42),('phase44',49)]:
        assert metric(phase,'review_preservation')['denominator']==count
        assert metric(phase,'blocker_preservation')['denominator']==count
    assert metric('phase43','explanation_source_traceability')['denominator']==42
    for observation in metric('phase44','explanation_reference_traceability')['observations']:
        assert observation['actual']==observation['expected']
        assert observation['actual']['pointer'].endswith('/explanation')


def test_unavailable_metrics_have_no_fabricated_success_or_clinical_reference():
    unavailable=[m for m in METRICS if m['status']=='unavailable']
    assert len(unavailable)==11
    assert metric('phase42','explanation_source_traceability')['rate'] is None
    assert metric('phase42','indeterminate_preservation')['rate'] is None
    assert all(m['denominator']==0 and m['rate'] is None and m['unavailable_reason'] for m in unavailable)
    assert len(read('artifacts/phase52/error_analysis.json')['categories'])==15
    assert read('artifacts/phase52/error_analysis.json')['total_failed_metric_observations']==0


def fake_preservation_root(tmp_path):
    root=tmp_path/'fictional-history';(root/'artifacts/phase52').mkdir(parents=True);(root/'artifacts/phase51').mkdir()
    (root/'source.txt').write_text('fictional protected content')
    (root/'protocol.md').write_text('fictional frozen protocol')
    digest=lambda name:hashlib.sha256((root/name).read_bytes()).hexdigest()
    freeze=dict(protocol_path='protocol.md',protocol_sha256=digest('protocol.md'),sources_sha256={})
    (root/'artifacts/phase51/protocol_freeze.json').write_text(json.dumps(freeze))
    manifest=dict(sha256={'source.txt':digest('source.txt')},allowed_existing_document_updates=[],legacy_packages=[],scope='fictional unit-test history')
    (root/'artifacts/phase52/preservation_manifest.json').write_text(json.dumps(manifest))
    return root


@pytest.mark.parametrize('change',['missing_history','altered_history','protocol_hash','frozen_source'])
def test_hash_guards_fail_before_evaluation_on_missing_or_changed_sources(tmp_path,change):
    root=fake_preservation_root(tmp_path)
    assert EVAL.verify_history(root)['captured_files']==1
    if change=='missing_history':(root/'source.txt').unlink() # Only this test's verified .tmp child.
    elif change=='altered_history':(root/'source.txt').write_text('fictional alteration')
    elif change=='protocol_hash':(root/'protocol.md').write_text('fictional changed protocol')
    else:
        freeze=json.loads((root/'artifacts/phase51/protocol_freeze.json').read_text());freeze['sources_sha256']={'source.txt':'0'*64}
        (root/'artifacts/phase51/protocol_freeze.json').write_text(json.dumps(freeze))
    with pytest.raises(ValueError):EVAL.verify_history(root)


def test_actual_protocol_inputs_code_hashes_and_historical_preservation():
    preservation=EVAL.verify_history()
    assert preservation['captured_files']==380 and preservation['unexpected_changes']==[]
    assert preservation['phase1_distribution_metadata_files_verified']==42 and preservation['legacy_package_versions_verified']==27
    assert preservation['unchanged_files']+len(preservation['allowed_document_updates'])==380
    for hashes in [MANIFEST['source_artifact_sha256'],MANIFEST['evaluation_code_sha256']]:
        for name,digest in hashes.items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest
    freeze=read('artifacts/phase51/protocol_freeze.json')
    assert MANIFEST['protocol_identifier']==freeze['protocol_version']=='phase51-four-track-1.0'
    assert MANIFEST['protocol_sha256']==hashlib.sha256((ROOT/freeze['protocol_path']).read_bytes()).hexdigest()
    assert datetime.fromisoformat(MANIFEST['evaluation_timestamp_utc']).utcoffset().total_seconds()==0
    assert not MANIFEST['clinical_performance_calculated'] and not MANIFEST['random_sampling']


def test_inconsistent_source_category_or_plan_is_not_reinterpreted():
    fixtures=[read('artifacts/'+phase+'/'+filename) for phase,filename in [('phase42','synthetic_integration_examples.json'),('phase43','synthetic_comparison_examples.json'),('phase44','synthetic_pipeline_examples.json')]]
    assert verify_case_plan(*fixtures)==MANIFEST['case_plan']
    altered=deepcopy(fixtures[2]['cases'][0]);altered['fault']='unexpected_execution_error'
    with pytest.raises(ValueError):expected_d_category(altered)
    modified=deepcopy(fixtures);modified[2]['cases'].pop()
    with pytest.raises(ValueError):verify_case_plan(*modified)


def test_repeat_is_byte_identical_preserves_first_outputs_and_cannot_overwrite(tmp_path):
    initial={name:(FOLDER/name).read_bytes() for name in EVAL.OUTPUTS}
    destination=tmp_path/'phase52-repeat'
    subprocess.run([sys.executable,str(ROOT/'scripts/evaluate_phase52_engineering.py'),'--output-dir',str(destination)],cwd=ROOT,capture_output=True,text=True,check=True)
    assert sorted(p.name for p in destination.iterdir())==sorted(EVAL.OUTPUTS)
    for name,data in initial.items():assert (destination/name).read_bytes()==data==(FOLDER/name).read_bytes()
    for directory in [destination,FOLDER]:
        with pytest.raises(ValueError,match='new/empty'):EVAL.run(directory)
    with pytest.raises(ValueError,match='Output must'):EVAL.run(ROOT/'artifacts/phase44')


def test_evaluator_imports_no_ecg_model_or_waveform_runtime():
    code="import runpy,sys; runpy.run_path('scripts/evaluate_phase52_engineering.py',run_name='audit_import_only'); assert not {'torch','fastai','wfdb','sklearn','cardioguard.ecg_inference'} & sys.modules.keys()"
    subprocess.run([sys.executable,'-c',code],cwd=ROOT,capture_output=True,text=True,check=True)
