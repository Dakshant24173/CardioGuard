"""Fictional annotation infrastructure only: no human labels, parser or agreement."""
from copy import deepcopy
from datetime import datetime, timedelta
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

import cardioguard.annotation_workflow as workflow

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'artifacts/phase53'
spec=importlib.util.spec_from_file_location('phase53_audit_tests',ROOT/'scripts/audit_annotation_readiness.py')
AUDIT=importlib.util.module_from_spec(spec);spec.loader.exec_module(AUDIT)
FIXTURES=workflow.read_json(FOLDER/'synthetic_annotation_fixtures.json')


def record_for(package,role='annotator_a'):
    return next(r for r in package['annotations'].values() if r['role']==role)


def write_package(tmp_path,package=None):
    package=package or AUDIT.fictional_package();directory=tmp_path/'private-collector';directory.mkdir()
    (directory/'study_manifest.json').write_bytes(workflow.encoded(package['study']))
    (directory/'sources.json').write_bytes(workflow.encoded(package['corpus']))
    return directory,package


@pytest.mark.parametrize('case',FIXTURES['cases'],ids=lambda c:c['case_id'])
def test_every_explicitly_fictional_infrastructure_case(case,tmp_path):
    result=AUDIT.evaluate_fixtures(dict(cases=[case]),tmp_path)
    assert result['expectations_met']==1 and result['results'][0]['accepted']==case['expected_valid']
    assert result['independent_human_annotations_completed']==0 and result['human_adjudications_completed']==0
    assert result['agreement_calculated'] is False


def test_all_generated_fixture_inputs_are_reproducible_not_clinical_gold():
    fixtures=AUDIT.fixture_cases()
    assert fixtures['cases']==FIXTURES['cases'] and fixtures['synthetic_only']
    assert not fixtures['independent_human_annotation'] and not fixtures['clinical_gold'] and not fixtures['parser_benchmark']


@pytest.mark.parametrize('role',['annotator_a','annotator_b','adjudicator'])
def test_blank_templates_do_not_fabricate_identity_or_submissions(role):
    payload=workflow.read_json(FOLDER/'templates'/(role+'.template.json'))
    record=workflow.AnnotationRecord.model_validate(payload)
    assert payload==workflow.empty_annotation(role,workflow.frozen_hashes())
    assert record.role==role and record.submission_status=='draft' and record.record_origin=='unassigned'
    assert record.annotator_id is None and record.annotation_id is None and record.report_id is None
    assert record.submitted_at is None and record.created_at is None
    assert not record.findings and not record.human_authorship_attested and not record.adjudication_references


def test_schema_is_distinct_from_parser_contracts_and_frozen_exactly():
    hashes=workflow.frozen_hashes()
    assert workflow.encoded(workflow.package_schema())==(FOLDER/'annotation_package.schema.json').read_bytes()
    schema=workflow.package_schema()
    assert schema['$id']=='urn:cardioguard:independent-annotation-package:1.0'
    assert schema['$defs']['Finding']['properties']['polarity']['enum']==['positive','negative','unknown','ambiguous']
    assert schema['$defs']['Finding']['properties']['certainty']['enum']==['definite','possible','probable','uncertain','unknown']
    assert hashes['protocol_sha256']==workflow.digest((ROOT/'docs/phase5_3_annotation_protocol.md').read_bytes())
    assert hashes['schema_sha256']==workflow.digest((FOLDER/'annotation_package.schema.json').read_bytes())
    old=workflow.read_json(ROOT/'artifacts/phase33/annotation_freeze.json')
    for name,digest in old['locked_files_sha256'].items():assert workflow.digest((ROOT/name).read_bytes())==digest


@pytest.mark.parametrize('value',['positive','negative','unknown','ambiguous'])
def test_all_annotation_polarities_preserved_without_parser_coercion(value):
    record=deepcopy(record_for(AUDIT.fictional_package()));f=record['findings'][0];f['polarity']=value
    if value=='ambiguous':f.update(ambiguity_flags=['polarity'],comments='Fictional ambiguity representation.')
    assert workflow.AnnotationRecord.model_validate(record).findings[0].polarity==value


@pytest.mark.parametrize('value',['definite','possible','probable','uncertain','unknown'])
def test_certainty_is_separate_and_lossless(value):
    record=deepcopy(record_for(AUDIT.fictional_package()));record['findings'][0]['certainty']=value
    assert workflow.AnnotationRecord.model_validate(record).findings[0].certainty==value


@pytest.mark.parametrize('value',['current','historical','unspecified','uncertain'])
def test_temporal_context_does_not_become_current_by_default(value):
    record=deepcopy(record_for(AUDIT.fictional_package()));record['findings'][0]['temporal_context']=value
    assert workflow.AnnotationRecord.model_validate(record).findings[0].temporal_context==value


@pytest.mark.parametrize('value',['rate','severity','lead_location','duration','other'])
def test_explicit_null_slots_required_and_retained(value):
    record=deepcopy(record_for(AUDIT.fictional_package()))
    checked=workflow.AnnotationRecord.model_validate(record).model_dump(mode='json')
    assert value in checked['findings'][0]['attributes'] and checked['findings'][0]['attributes'][value] is None
    del record['findings'][0]['attributes'][value]
    with pytest.raises(ValueError):workflow.AnnotationRecord.model_validate(record)


def test_unicode_codepoints_crlf_and_no_normalization():
    text='🙂 AF.\r\n';package=AUDIT.fictional_package(text)
    assert record_for(package)['findings'][0]['mention_span']['start']==2
    AUDIT.validate_fixture_package(package)
    assert workflow.text_hash(text)!=workflow.text_hash(text.replace('\r\n','\n'))
    assert workflow.text_hash('e\u0301')!=workflow.text_hash('é')
    record=deepcopy(record_for(package));record['findings'][0]['mention_span'].update(start=3,end=5)
    with pytest.raises(ValueError):workflow.AnnotationRecord.model_validate(record)


def test_identical_source_scope_allowed_but_partial_or_nested_overlap_rejected():
    text='AF and sinus rhythm.'
    findings=[AUDIT.finding(text,occurrence_id='first'),AUDIT.finding(text,phrase='sinus rhythm',canonical='sinus_rhythm',occurrence_id='second')]
    package=AUDIT.fictional_package(text,findings);AUDIT.validate_fixture_package(package)
    record=deepcopy(record_for(package));record['findings'][1]['source_span']=AUDIT.span(text,'sinus rhythm.')
    with pytest.raises(ValueError,match='prohibited_assertion_overlap'):workflow.AnnotationRecord.model_validate(record)


def test_shared_attribute_spans_are_source_bound_and_uncertainty_explicit():
    text='Lead V2: AF.';f=AUDIT.finding(text,source_phrase='AF.')
    f['attributes']['lead_location']=dict(span=AUDIT.span(text,'V2'),attachment='shared',comment=None)
    package=AUDIT.fictional_package(text,[f]);AUDIT.validate_fixture_package(package)
    record=deepcopy(record_for(package));record['findings'][0]['attributes']['lead_location']['attachment']='local'
    with pytest.raises(ValueError,match='local_attribute_outside_assertion'):workflow.AnnotationRecord.model_validate(record)
    record=deepcopy(record_for(package));record['findings'][0]['attributes']['lead_location']['attachment']='uncertain'
    with pytest.raises(ValueError,match='attribute_ambiguity_flag_required'):workflow.AnnotationRecord.model_validate(record)


def test_unavailable_grouping_never_gets_inferred_patient_identity():
    grouping=dict(status='unavailable',pseudonymous_group_id=None,provenance_reference=None)
    assert workflow.Grouping.model_validate(grouping).pseudonymous_group_id is None
    for bad in [dict(grouping,pseudonymous_group_id='fictional-patient'),dict(grouping,status='trusted')]:
        with pytest.raises(ValueError):workflow.Grouping.model_validate(bad)


def test_submission_duplicates_and_external_tampering_never_overwrite_original(tmp_path):
    directory,package=write_package(tmp_path);first=record_for(package)
    result=workflow.submit_annotation(directory,first)
    assert result['independent_human_submissions']==0 and result['initial_submissions']==1
    path=directory/'submissions'/(result['submitted_file_sha256']+'.json');original=path.read_bytes()
    for payload in [first,dict(deepcopy(first),annotation_id='fictional-retry')]:
        with pytest.raises(workflow.AnnotationError,match='duplicate_annotation_submission'):workflow.submit_annotation(directory,payload)
        assert path.read_bytes()==original
    path.write_bytes(original+b' ')
    with pytest.raises(workflow.AnnotationError,match='submitted_file_hash_mismatch'):workflow.validate_disk(directory)


def test_complete_initial_and_adjudication_lifecycle_retains_both_original_files(tmp_path):
    package=AUDIT.add_adjudication(AUDIT.fictional_package());directory,_=write_package(tmp_path,package)
    for role in ['annotator_a','annotator_b']:workflow.submit_annotation(directory,record_for(package,role))
    assert workflow.validate_disk(directory)['status']=='ready_for_adjudication'
    before={p.name:p.read_bytes() for p in (directory/'submissions').iterdir()}
    result=workflow.submit_annotation(directory,record_for(package,'adjudicator'))
    assert result['status']=='adjudicated' and result['adjudications']==1 and result['independent_human_submissions']==0
    assert all((directory/'submissions'/name).read_bytes()==data for name,data in before.items())
    assert len(list((directory/'submissions').iterdir()))==3


def refresh_bindings(package):
    package['corpus_sha256']=workflow.digest(workflow.encoded(package['corpus']));package['study']['corpus_sha256']=package['corpus_sha256']
    package['study_sha256']=workflow.digest(workflow.encoded(package['study']))
    old=list(package['annotations'].items())
    for _,record in old:record['study_manifest_sha256']=package['study_sha256']
    replacements={sha:workflow.digest(workflow.encoded(record)) for sha,record in old if record['role']!='adjudicator'}
    for _,record in old:
        for ref in record['adjudication_references']:ref['annotation_sha256']=replacements.get(ref['annotation_sha256'],ref['annotation_sha256'])
    package['annotations']={workflow.digest(workflow.encoded(record)):record for _,record in old}


def test_adjudication_requires_both_whole_cohorts_not_just_one_matched_report():
    package=AUDIT.add_adjudication(AUDIT.fictional_package())
    second=deepcopy(package['corpus']['reports'][0]);second.update(report_id='fictional-second',text='Sinus rhythm.',source_sha256=workflow.text_hash('Sinus rhythm.'))
    package['corpus']['reports'].append(second);package['study']['eligible_report_ids'].append(second['report_id'])
    record=deepcopy(record_for(package));record.update(annotation_id='fictional-second-A',report_id=second['report_id'],source_sha256=second['source_sha256'],findings=[AUDIT.finding(second['text'],phrase='Sinus rhythm',canonical='sinus_rhythm')])
    package['annotations'][workflow.digest(workflow.encoded(record))]=record;refresh_bindings(package)
    with pytest.raises(workflow.AnnotationError,match='both_complete_initial_cohorts_required'):AUDIT.validate_fixture_package(package)
    b=deepcopy(record);b.update(annotation_id='fictional-second-B',role='annotator_b',annotator_id='fictional-B')
    b['submitted_at']=(datetime.fromisoformat(b['submitted_at'])+timedelta(seconds=20)).isoformat()
    package['annotations'][workflow.digest(workflow.encoded(b))]=b;refresh_bindings(package)
    with pytest.raises(workflow.AnnotationError,match='adjudication_precedes_complete_cohort_seal'):AUDIT.validate_fixture_package(package)


def test_blind_workspaces_contain_sources_and_frozen_instructions_but_no_peer_labels(tmp_path):
    directory,package=write_package(tmp_path)
    workflow.submit_annotation(directory,record_for(package,'annotator_b'))
    target=tmp_path/'A-workspace';workflow.export_workspace(directory,'annotator_a',target)
    data=b''.join(p.read_bytes() for p in target.rglob('*') if p.is_file())
    assert b'fictional-B' not in data and b'fictional-annotator_b' not in data
    assert not (target/'originals').exists() and not (target/'submissions').exists()
    assert len(list((target/'instructions').iterdir()))==4
    draft=workflow.read_json(target/'drafts/00001.json');assert draft['findings']==[] and draft['adjudication_references']==[]
    assert not workflow.read_json(target/'assignment.json')['parser_predictions_included']
    with pytest.raises(workflow.AnnotationError,match='both_complete_initial_cohorts_required'):workflow.export_workspace(directory,'adjudicator',tmp_path/'J-workspace')
    with pytest.raises(workflow.AnnotationError,match='workspace_destination_must_be_new'):workflow.export_workspace(directory,'annotator_a',target)


def test_clinical_gate_precedes_source_opening_and_never_claims_authorization(tmp_path,monkeypatch):
    directory,package=write_package(tmp_path)
    study=deepcopy(package['study']);study['data_classification']='clinical';study['authorization']['status']='pending'
    (directory/'study_manifest.json').write_bytes(workflow.encoded(study))
    original=workflow.read_json
    def guarded(path):
        if Path(path).name=='sources.json':raise AssertionError('Unapproved clinical source must not be opened')
        return original(path)
    monkeypatch.setattr(workflow,'read_json',guarded)
    with pytest.raises(workflow.AnnotationError,match='clinical_source_access_not_authorized'):workflow.load_package(directory)


def test_active_lock_and_protected_destinations_are_rejected(tmp_path):
    directory,package=write_package(tmp_path);lock=directory/'.annotation-write.lock';lock.write_bytes(b'fictional active lock')
    with pytest.raises(workflow.AnnotationError,match='package_write_in_progress'):workflow.submit_annotation(directory,record_for(package))
    assert lock.read_bytes()==b'fictional active lock';lock.unlink()
    with pytest.raises(workflow.AnnotationError,match='write_destination_not_private_or_temporary'):workflow.writable(ROOT/'artifacts/phase33')
    with pytest.raises(workflow.AnnotationError,match='workspace_must_be_separate'):workflow.export_workspace(directory,'annotator_a',directory/'nested')


@pytest.mark.parametrize('kind',['invalid_record','invalid_argument','template_hash'])
def test_cli_rejects_without_echoing_sensitive_input_values(tmp_path,kind):
    sentinel='FICTIONAL-PRIVATE-SENTINEL-DO-NOT-LOG'
    args=[sys.executable,str(ROOT/'scripts/manage_annotations.py')]
    if kind=='invalid_argument':args+=['export','--package-dir',str(tmp_path),'--role',sentinel,'--output-dir',str(tmp_path/'out')]
    else:
        payload=workflow.empty_annotation('annotator_a',workflow.frozen_hashes())
        if kind=='invalid_record':payload['role']=sentinel
        else:payload.update(protocol_sha256='0'*64,comments=sentinel)
        path=tmp_path/'input.json';path.write_bytes(workflow.encoded(payload));args+=['validate-template','--file',str(path)]
    result=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
    assert result.returncode==2 and sentinel not in result.stdout+result.stderr and 'Traceback' not in result.stderr
    assert json.loads(result.stderr)['input_values_redacted'] is True


def test_cli_validates_templates_and_packages_without_parser_or_data_export(tmp_path):
    directory,_=write_package(tmp_path)
    for args in [['validate-template','--file',str(FOLDER/'templates/annotator_a.template.json')],['validate','--package-dir',str(directory)]]:
        result=subprocess.run([sys.executable,str(ROOT/'scripts/manage_annotations.py')]+args,cwd=ROOT,capture_output=True,text=True,check=True)
        payload=json.loads(result.stdout)
        assert 'original_report' not in payload and 'findings' not in payload


def test_actual_readiness_is_awaiting_people_and_authorized_data():
    result=workflow.read_json(FOLDER/'annotation_readiness.json')
    assert result['status']=='prepared_awaiting_annotation' and result['confirmed_eligible_real_reports']==0
    assert result['independent_human_annotations_completed']==result['human_adjudications_completed']==0
    assert result['two_independent_human_annotators_available'] is False and result['agreement_metrics'] is None and not result['agreement_calculated']
    assert [s['nonempty_report_cells'] for s in result['potential_narrative_sources']]==[21835,21797,21797]
    assert result['unique_csv_content_hashes']==2 and not result['raw_report_text_logged'] and not result['patient_identifiers_logged']
    assert not result['clinical_text_copied_into_templates_or_fixtures']


def test_historical_preservation_and_audit_repeat_are_exact(tmp_path):
    preservation=AUDIT.verify_preservation()
    assert preservation['captured_files']==394 and preservation['unexpected_changes']==[]
    assert preservation['unchanged_files']+len(preservation['allowed_document_updates'])==394
    assert preservation['phase1_distribution_metadata_files_verified']==42 and preservation['legacy_package_versions_verified']==27
    destination=tmp_path/'repeat'
    subprocess.run([sys.executable,str(ROOT/'scripts/audit_annotation_readiness.py'),'--output-dir',str(destination)],cwd=ROOT,capture_output=True,text=True,check=True)
    for name in AUDIT.PRODUCTS:assert (destination/name).read_bytes()==(FOLDER/name).read_bytes()
    with pytest.raises(workflow.AnnotationError):AUDIT.run(ROOT/'artifacts/phase33')
    with pytest.raises(workflow.AnnotationError):AUDIT.run(FOLDER)


def test_workflow_and_cli_import_no_parser_inference_or_waveform_runtime():
    code="import runpy,sys; runpy.run_path('scripts/manage_annotations.py',run_name='annotation_import_only'); assert not {'torch','fastai','wfdb','sklearn','cardioguard.report_parser','cardioguard.advanced_parser','cardioguard.ecg_inference'} & sys.modules.keys()"
    subprocess.run([sys.executable,'-c',code],cwd=ROOT,capture_output=True,text=True,check=True)
