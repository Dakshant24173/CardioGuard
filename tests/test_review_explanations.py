"""Phase 5.4 synthetic engineering attention, provenance and wording safeguards."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

from cardioguard.integration_contract import BASE_ABSTENTION, payload_hash
from cardioguard.review_attention import ORDER, VerificationAttention, assign_attention, policy_document
from cardioguard.review_explanations import ReviewBundle, audit_review_sources, explain_sources, resolve, schema_for

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'artifacts/phase54'
spec=importlib.util.spec_from_file_location('phase54_eval_tests',ROOT/'scripts/evaluate_review_explanations.py')
EVAL=importlib.util.module_from_spec(spec);spec.loader.exec_module(EVAL)
PHASES,HARNESS=EVAL.load_inputs()
RESULTS=EVAL.read(FOLDER/'explanation_evaluation.json')
ROWS=RESULTS['results']
SAFETY=EVAL.read(FOLDER/'safety_audit_results.json')


def context_named(phase='phase43',name='unspecified'):
    index=next(i for i,c in enumerate(PHASES[phase]['examples']['cases']) if c['case_id']==name)
    return EVAL.case_context(phase,index,PHASES[phase],HARNESS)


def row_named(phase='phase43',name='unspecified'):
    return next(r for r in ROWS if r['source_phase']==phase and r['case_id']==name)


@pytest.mark.parametrize('row',ROWS,ids=lambda r:r['source_phase']+'/'+r['case_id'])
def test_every_original_fixture_has_source_bound_repeatable_review_output(row):
    phase=row['source_phase'];index=next(i for i,c in enumerate(PHASES[phase]['examples']['cases']) if c['case_id']==row['case_id'])
    case=PHASES[phase]['examples']['cases'][index]
    mode,sources,refs,expected=EVAL.case_context(phase,index,PHASES[phase],HARNESS)
    before=deepcopy(sources)
    from contextlib import nullcontext
    with HARNESS.injected_fault(case['fault']) if phase=='phase44' else nullcontext():
        generated=explain_sources(mode,sources,refs)
        assert generated.model_dump(mode='json')==row['bundle']
        assert audit_review_sources(row['bundle'],mode,sources,refs)==row['audit']
    assert sources==before
    assert generated.source_state==expected['source_state']
    assert all(e.verification_attention.primary==expected['primary'] for e in generated.explanations)
    assert len(generated.explanations)==expected['total_explanations']


@pytest.mark.parametrize('state,review,evidence,primary,categories',[
    ('source_rejected',None,'source_unavailable','blocked',['blocked','evidence_incomplete','informational']),
    ('pipeline_failed',True,'candidate_score_unavailable','blocked',ORDER),
    ('validated',True,'candidate_score_available','manual_review_required',['manual_review_required','informational']),
    ('validated',False,'candidate_score_unavailable','evidence_incomplete',['evidence_incomplete','informational']),
    ('validated',False,'candidate_score_available','informational',['informational'])])
def test_policy_precedence_is_workflow_only_and_retains_simultaneous_categories(state,review,evidence,primary,categories):
    # Hypothetical policy branch controls only, not newly eligible clinical cases.
    record=assign_attention(state,review,evidence,[],[])
    assert record.primary==primary and record.categories==categories and record.engineering_workflow_only
    assert 'raw_score' not in record.model_dump() and policy_document()['score_magnitude_used'] is False


@pytest.mark.parametrize('change',['primary','drop_category','new_category','risk_field'])
def test_attention_schema_rejects_ranking_changes_or_clinical_extras(change):
    data=assign_attention('validated',True,'candidate_score_unavailable',['linguistic_uncertainty'],['calibration_unassessed']).model_dump(mode='json')
    if change=='primary':data['primary']='informational'
    elif change=='drop_category':data['categories'].remove('evidence_incomplete')
    elif change=='new_category':data['categories'].append('high_risk')
    else:data['patient_risk']=0.9
    with pytest.raises(ValueError):VerificationAttention.model_validate(data)


def test_exact_fixture_and_explanation_counts_keep_source_phases_separate():
    expected={'phase42':(35,46,40,6,5,0),'phase43':(44,55,42,13,12,0),'phase44':(60,75,49,26,0,24)}
    for phase,values in expected.items():
        group=RESULTS['groups'][phase];counts=group['counts']
        assert tuple(counts[k] for k in ['cases','explanations','claim_explanations','run_level_explanations','source_rejections','pipeline_failures'])==values
        failures=values[4]+values[5]
        assert group['primary_attention_by_fixture']==dict(blocked=failures,manual_review_required=values[0]-failures,evidence_incomplete=0,informational=0)
    assert RESULTS['composite_metric'] is None
    assert sum(g['counts']['explanations'] for g in RESULTS['groups'].values())==176
    assert len(ROWS)==139 # Correlated inherited engineering requests, not clinical sample size.


def test_score_and_quote_audit_denominators_exclude_inapplicable_run_events():
    assert SAFETY['source_traceability']==dict(numerator=176,denominator=176,rate=1.0)
    assert SAFETY['exact_claim_quotes']==dict(numerator=131,denominator=131,rate=1.0)
    assert SAFETY['original_score_preservation_including_null']==dict(numerator=113,denominator=113,rate=1.0)
    assert SAFETY['trusted_blocker_and_reason_preservation']==dict(numerator=159,denominator=159,rate=1.0)
    assert SAFETY['rejected_sources_without_trusted_inheritance']==17
    assert SAFETY['no_clinical_verdict']==dict(numerator=176,denominator=176,rate=1.0)
    for row in ROWS:
        for check in row['audit']['checks']:
            if row['bundle']['source_state']=='source_rejected':assert check['blockers_preserved'] is None and check['reasons_preserved'] is None


@pytest.mark.parametrize('name,polarity',[('afib_positive_082','positive'),('afib_negative_082','negative')])
def test_positive_negative_score_never_complemented_or_called_confidence(name,polarity):
    item=row_named(name=name)['bundle']['explanations'][0]
    assert item['claim']['polarity']==polarity
    assert item['evidence']['raw_uncalibrated_score']==0.82
    assert item['evidence']['clinical_correctness_confidence'] is None
    assert item['verification_attention']['primary']=='manual_review_required'


@pytest.mark.parametrize('phase,name,state,score',[
    ('phase42','positive_high_raw','candidate_score_available',1.0),('phase42','negative_low_raw','candidate_score_available',0.0),
    ('phase43','unavailable','candidate_score_unavailable',None),('phase43','invalid_input','candidate_score_unavailable',None),
    ('phase43','unsupported_input','candidate_score_unavailable',None),('phase43','generic_tachycardia','unsupported_vocabulary',None)])
def test_availability_unsupported_and_zero_are_separate_without_priority_from_magnitude(phase,name,state,score):
    item=row_named(phase,name)['bundle']['explanations'][0]
    assert item['evidence']['candidate_state']==state and item['evidence']['raw_uncalibrated_score']==score
    assert item['verification_attention']['primary']=='manual_review_required'
    assert item['clinical_verdict'] is None
    if state=='unsupported_vocabulary':assert item['claim']['canonical_finding'] is None and item['evidence']['model_class'] is None


@pytest.mark.parametrize('name,field,expected',[
    ('unknown_polarity','polarity','unknown'),('historical','temporal_context','historical'),('unspecified','temporal_context','unspecified'),
    ('uncertain_time','temporal_context','uncertain'),('source_attested_time','temporal_context','current'),('possible','certainty','possible'),
    ('v11_four_targets','temporal_context',None),('explicit_migration','temporal_context','uncertain')])
def test_original_linguistic_states_and_missing_legacy_time_are_retained(name,field,expected):
    item=row_named(name=name)['bundle']['explanations'][0]
    assert item['claim'][field]==expected
    assert item['comparison_status']=='ineligible_indeterminate' and 'indeterminate' in item['comparison_outcomes']


def test_ambiguous_wording_keeps_upstream_enum_and_all_existing_review_reasons():
    item=row_named(name='definite_unsafe_scope')['bundle']['explanations'][0]
    assert item['claim']['polarity']=='positive' and item['claim']['certainty']=='definite'
    assert 'ambiguous_negation_or_scope' in item['review_reasons']
    assert BASE_ABSTENTION.issubset(item['root_blockers']) and BASE_ABSTENTION.issubset(item['verification_attention']['inherited_blockers'])
    assert item['verification_attention']['primary']=='manual_review_required'


def test_literal_ambiguous_polarity_is_quarantined_without_coercion_or_claim_publication():
    mode,sources,refs,_=context_named(name='afib_negative_082')
    sources['report']['claims'][0]['polarity']='ambiguous';before=deepcopy(sources)
    bundle=explain_sources(mode,sources,refs)
    assert sources==before and bundle.source_state=='source_rejected'
    item=bundle.explanations[0]
    assert item.claim is None and item.verification_attention.primary=='blocked'
    assert any(o.field=='polarity' and o.literal_value=='ambiguous' and o.not_a_validated_claim for o in item.untrusted_label_observations)
    audit_review_sources(bundle.model_dump(mode='json'),mode,sources,refs)


@pytest.mark.parametrize('name',['both_invalid','missing_mandatory_blocker','tampered_comparison','unexpected_execution_error'])
def test_failed_pipeline_has_only_run_event_no_final_claims_or_scores(name):
    bundle=row_named('phase44',name)['bundle'];assert bundle['source_state']=='pipeline_failed'
    assert len(bundle['explanations'])==1
    item=bundle['explanations'][0]
    assert item['scope']=='run_failure' and item['claim'] is None and item['evidence']['raw_uncalibrated_score'] is None
    assert item['comparison_status']=='no_trusted_final_comparison' and item['comparison_outcomes'] is None
    assert item['source_review_required'] is None and item['verification_attention']['primary']=='blocked'
    assert item['pipeline_run_id'] and item['validation_failures']
    if name=='tampered_comparison':
        assert item['original_report_id'] is not None and len(item['trusted_intermediate_restrictions'])==1
        restriction=item['trusted_intermediate_restrictions'][0]
        assert BASE_ABSTENTION.issubset(restriction['inherited_blockers']) and 'parser_review_required' in restriction['review_reasons']


def test_failed_runs_retain_intermediate_review_flags_and_secondary_attention():
    assert SAFETY['intermediate_claim_review_preservation']==dict(numerator=3,denominator=3,rate=1.0)
    for name in ['tampered_comparison','malicious_rehashed_comparison','accidental_clinical_verdict']:
        item=row_named('phase44',name)['bundle']['explanations'][0]
        assert item['source_review_required'] is None and item['review_reasons']==[]
        assert item['verification_attention']['primary']=='blocked'
        assert 'manual_review_required' in item['verification_attention']['categories']
        for original in item['trusted_intermediate_restrictions']:
            assert original['review_required'] is True and original['automatic_comparison_allowed'] is False
            assert set(original['review_reasons']).issubset(item['verification_attention']['review_reasons'])
            attention=original['verification_attention']
            assert attention['primary']=='manual_review_required' and 'manual_review_required' in attention['categories']
            assert attention['source_review_required'] is True and original['trusted_intermediate_only'] is True
            assert attention['review_reasons']==original['review_reasons']
            assert attention['inherited_blockers']==sorted(set(original['inherited_blockers']))
        assert item['scope']=='run_failure' and item['claim'] is None and item['comparison_outcomes'] is None
        assert item['evidence']['raw_uncalibrated_score'] is None


@pytest.mark.parametrize('phase,name',[('phase42','empty_report'),('phase43','empty_report'),('phase44','raw_empty')])
def test_empty_reports_have_run_observation_without_inventing_negative_findings(phase,name):
    item=row_named(phase,name)['bundle']['explanations'][0]
    assert item['scope']=='no_supplied_claims' and item['claim'] is None
    assert item['evidence']['candidate_state']=='not_applicable_no_claim'
    assert item['evidence']['raw_uncalibrated_score'] is None and 'no_claims_extracted' in item['root_blockers']
    assert item['verification_attention']['primary']=='manual_review_required'


@pytest.mark.parametrize('change',['trace','score','quote','drop_blocker','drop_review','clinical_text','verdict'])
def test_rehashed_forged_new_explanations_fail_source_audit(change):
    row=row_named(name='afib_negative_082');payload=deepcopy(row['bundle']);item=payload['explanations'][0]
    if change=='trace':item['trace']['evidence'][0]['pointer']='/not_present'
    elif change=='score':item['evidence']['raw_uncalibrated_score']=0.18
    elif change=='quote':item['claim']['original_text']='A different claim.'
    elif change=='drop_blocker':item['claim_blockers'].remove('signal_quality_unassessed')
    elif change=='drop_review':item['review_reasons'].remove('parser_review_required')
    elif change=='clinical_text':item['statements'][0]['text']='The patient has atrial fibrillation.'
    else:payload['clinical_verdict']='supported'
    EVAL.rehash_bundle(payload)
    mode,sources,refs,_=context_named(name='afib_negative_082')
    with pytest.raises((ValueError,TypeError,KeyError,IndexError)):audit_review_sources(payload,mode,sources,refs)


def test_safety_controls_reject_all_deliberate_negative_probes():
    actual=EVAL.guard_probes(PHASES,HARNESS)
    assert actual==SAFETY['safety_guard_probes'] and len(actual)==15
    assert all(p.get('rejected',p.get('blocked')) for p in actual)
    assert sum(p['probe'].startswith('unsafe_system_wording_') for p in actual)==6
    assert SAFETY['unsafe_generated_wording_hits']==0 and SAFETY['clinical_reference_metrics'] is None


def test_frozen_policy_schemas_and_history_are_unchanged():
    assert EVAL.read(FOLDER/'attention_policy.json')==policy_document()
    assert EVAL.read(FOLDER/'verification_attention.schema.json')==schema_for(VerificationAttention,'urn:cardioguard:verification-attention:1.0')
    assert EVAL.read(FOLDER/'review_explanation.schema.json')==schema_for(ReviewBundle,'urn:cardioguard:review-explanations:1.0')
    contract=EVAL.read(FOLDER/'explanation_contract.json')
    assert EVAL.sha(FOLDER/'verification_attention.schema.json')==contract['attention_schema_sha256']
    assert EVAL.sha(FOLDER/'review_explanation.schema.json')==contract['explanation_schema_sha256']
    before=EVAL.verify_preservation()
    assert before['captured_files']==415 and before['unexpected_changes']==[]
    assert before['unchanged_files']+len(before['allowed_document_updates'])==415
    assert before['phase1_distribution_metadata_files_verified']==42 and before['legacy_package_versions_verified']==27


def test_pointer_resolution_is_exact_and_does_not_guess_missing_fields():
    assert resolve({'a/b':{'~x':[None,0.0]}},'/a~1b/~0x/1')==0.0
    with pytest.raises((KeyError,IndexError,ValueError)):resolve({'source':[]},'/missing')
    with pytest.raises(ValueError):resolve({},'not/a/pointer')


def test_full_evaluation_repeats_byte_identically_without_overwriting_history(tmp_path):
    output=tmp_path/'phase54-repeat'
    subprocess.run([sys.executable,str(ROOT/'scripts/evaluate_review_explanations.py'),'--output-dir',str(output)],cwd=ROOT,capture_output=True,text=True,check=True)
    assert sorted(p.name for p in output.iterdir())==sorted(EVAL.PRODUCTS)
    for name in EVAL.PRODUCTS:assert (output/name).read_bytes()==(FOLDER/name).read_bytes()
    for directory in [output,FOLDER]:
        with pytest.raises(ValueError,match='outputs exist'):EVAL.run(directory)
    with pytest.raises(ValueError,match='Output must'):EVAL.run(ROOT/'artifacts/phase43')


def test_review_layer_imports_no_neural_waveform_or_training_runtime():
    code="import sys; import cardioguard.review_explanations; assert not {'torch','fastai','wfdb','sklearn','cardioguard.ecg_inference','cardioguard.dataset'} & sys.modules.keys()"
    subprocess.run([sys.executable,'-c',code],cwd=ROOT,capture_output=True,text=True,check=True)
