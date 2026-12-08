"""Privacy-minimized annotation readiness and clearly fictional infrastructure checks."""
import argparse
from copy import deepcopy
import csv
from datetime import datetime, timedelta, timezone
import importlib.metadata
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from cardioguard.annotation_workflow import (
    AnnotationError, AnnotationRecord, FROZEN_PATHS, PROTOCOL, SafeArgumentParser, StudyManifest,
    digest, empty_annotation, encoded, export_workspace, frozen_hashes, package_schema,
    read_json, submit_annotation, text_hash, validate_disk, validate_package,
)

FOLDER=ROOT/'artifacts/phase53'
PRODUCTS=['annotation_readiness.json','schema_validation_results.json','synthetic_annotation_fixtures.json','synthetic_fixture_results.json']


def verify_preservation():
    manifest=read_json(FOLDER/'preservation_manifest.json');unchanged=[];allowed=[];bad=[]
    for name,expected in manifest['sha256'].items():
        path=ROOT/name;actual=digest(path.read_bytes()) if path.is_file() else None
        if actual==expected:unchanged.append(name)
        elif name in manifest['allowed_existing_document_updates'] and actual is not None:allowed.append(name)
        else:bad.append(name)
    current=sorted([dict(name=d.metadata['Name'],version=d.version) for d in importlib.metadata.distributions(path=[str(ROOT/'.runtime/exp0/python/Lib/site-packages')])],key=lambda d:d['name'].casefold())
    if bad or current!=sorted(manifest['legacy_packages'],key=lambda d:d['name'].casefold()):raise AnnotationError('historical_preservation_failed')
    freeze=read_json(ROOT/'artifacts/phase33/annotation_freeze.json')
    for name,expected in freeze['locked_files_sha256'].items():
        if digest((ROOT/name).read_bytes())!=expected:raise AnnotationError('historical_parser_or_gold_changed')
    if digest((ROOT/'artifacts/phase33/annotated_reports.json').read_bytes())!=freeze['dataset_sha256']:raise AnnotationError('historical_gold_changed')
    p51=read_json(ROOT/'artifacts/phase51/protocol_freeze.json')
    if digest((ROOT/p51['protocol_path']).read_bytes())!=p51['protocol_sha256']:raise AnnotationError('historical_protocol_changed')
    return dict(captured_files=len(manifest['sha256']),unchanged_files=len(unchanged),allowed_document_updates=allowed,unexpected_changes=[],
        phase1_distribution_metadata_files_verified=sum(n.startswith('.venv/') and n.endswith('/METADATA') for n in unchanged),legacy_package_versions_verified=len(current),scope=manifest['scope'])


def initialize():
    if (FOLDER/'annotation_protocol_freeze.json').exists():raise AnnotationError('annotation_protocol_already_frozen')
    schema=encoded(package_schema())
    with (FOLDER/'annotation_package.schema.json').open('xb') as stream:stream.write(schema)
    hashes={key:digest((ROOT/name).read_bytes()) for key,name in FROZEN_PATHS.items()}
    freeze=dict(protocol_version=PROTOCOL,protocol_frozen_at=datetime.now(timezone.utc).isoformat(),**hashes,
        independent_human_annotation_started=False,parser_predictions_used=False,
        history_manifest_sha256=digest((FOLDER/'preservation_manifest.json').read_bytes()))
    with (FOLDER/'annotation_protocol_freeze.json').open('xb') as stream:stream.write(encoded(freeze))
    templates=FOLDER/'templates';templates.mkdir(exist_ok=True)
    for role in ['annotator_a','annotator_b','adjudicator']:
        with (templates/(role+'.template.json')).open('xb') as stream:stream.write(encoded(empty_annotation(role,hashes)))


def span(text,phrase,start=0):
    begin=text.index(phrase,start);return dict(start=begin,end=begin+len(phrase),text=phrase)


def finding(text,phrase='AF',*,occurrence_id='fictional-occurrence',source_phrase=None,polarity='positive',certainty='probable',temporal='unspecified',canonical='atrial_fibrillation',status='supported',start=0):
    return dict(occurrence_id=occurrence_id,source_span=span(text,source_phrase or text,start),mention_span=span(text,phrase,start),canonical_finding=canonical,
        finding_status=status,polarity=polarity,certainty=certainty,temporal_context=temporal,
        attributes=dict(rate=None,severity=None,lead_location=None,duration=None,other=None),context_cues=[],ambiguity_flags=[],comments=None)


def fictional_package(text='AF.',findings=None):
    hashes=frozen_hashes();base=datetime.fromisoformat(hashes['protocol_frozen_at'])
    stamp=lambda second:(base+timedelta(seconds=second)).isoformat()
    report=dict(report_id='fictional-report',source_sha256=text_hash(text),text=text,source_reference='fictional://infrastructure-only/report',
        language='en',language_status='coordinator_verified',language_provenance='fictional://schema-test/language',patient_grouping=dict(status='unavailable',pseudonymous_group_id=None,provenance_reference=None))
    corpus=dict(corpus_version='1.0',data_classification='fictional',reports=[report]);ch=digest(encoded(corpus))
    study=dict(contract_type='cardioguard.annotation_study',schema_version='1.0',protocol_version=PROTOCOL,study_id='fictional-study',status='frozen_for_annotation',
        data_classification='fictional',**hashes,corpus_sha256=ch,eligible_report_ids=['fictional-report'],
        roster=dict(annotator_a='fictional-A',annotator_b='fictional-B',adjudicator='fictional-J'),frozen_at=stamp(1),
        authorization=dict(status='fixture_only',authorization_reference=None,privacy_review_reference=None,access_control_attested=False,access_control_reference=None,independence_coordinator_reference=None))
    sh=digest(encoded(study));records={}
    for role in ['annotator_a','annotator_b']:
        record=empty_annotation(role,hashes)
        record.update(study_id=study['study_id'],study_manifest_sha256=sh,annotation_id='fictional-'+role,report_id=report['report_id'],source_sha256=report['source_sha256'],
            annotator_id=study['roster'][role],record_origin='fictional_infrastructure_fixture',created_at=stamp(2),submitted_at=stamp(3),submission_status='submitted',
            report_disposition='contains_findings' if text.strip() else 'empty_report',findings=deepcopy(findings if findings is not None else [finding(text)] if text.strip() else []),
            blinding=dict(parser_predictions_seen=False,peer_labels_seen=False,working_independently=False))
        records[digest(encoded(record))]=record
    return dict(study=study,corpus=corpus,annotations=records,study_sha256=sh,corpus_sha256=ch,synthetic_only=True)


def add_adjudication(package):
    originals=package['annotations'];study=package['study'];base=datetime.fromisoformat(study['frozen_at'])
    record=empty_annotation('adjudicator',frozen_hashes());values=list(originals.items());a=next(r for r in originals.values() if r['role']=='annotator_a');b=next(r for r in originals.values() if r['role']=='annotator_b')
    record.update(study_id=study['study_id'],study_manifest_sha256=package['study_sha256'],annotation_id='fictional-adjudication',report_id=a['report_id'],source_sha256=a['source_sha256'],
        annotator_id=study['roster']['adjudicator'],record_origin='fictional_infrastructure_fixture',created_at=(base+timedelta(seconds=3)).isoformat(),submitted_at=(base+timedelta(seconds=4)).isoformat(),
        submission_status='submitted',report_disposition=a['report_disposition'],findings=deepcopy(a['findings']),blinding=dict(parser_predictions_seen=False,peer_labels_seen=True,working_independently=False),
        adjudication_references=[dict(role=r['role'],annotation_id=r['annotation_id'],annotator_id=r['annotator_id'],annotation_sha256=sha) for sha,r in values])
    decisions=[]
    for index,final in enumerate(record['findings']):
        decisions.append(dict(decision_id='fictional-decision-'+str(index),scope='occurrences',annotator_a_occurrence_ids=[a['findings'][index]['occurrence_id']],annotator_b_occurrence_ids=[b['findings'][index]['occurrence_id']],
            annotator_a_labels=[deepcopy(a['findings'][index])],annotator_b_labels=[deepcopy(b['findings'][index])],final_occurrence_ids=[final['occurrence_id']],
            annotator_a_report_disposition=None,annotator_b_report_disposition=None,final_report_disposition=None,disagreement_categories=['no_disagreement'],rationale='Fictional schema/coverage exercise only; no human adjudication.'))
    decisions.append(dict(decision_id='fictional-disposition',scope='report_disposition',annotator_a_occurrence_ids=[],annotator_b_occurrence_ids=[],annotator_a_labels=[],annotator_b_labels=[],final_occurrence_ids=[],
        annotator_a_report_disposition=a['report_disposition'],annotator_b_report_disposition=b['report_disposition'],final_report_disposition=record['report_disposition'],disagreement_categories=['no_disagreement'],rationale='Fictional disposition bookkeeping only.'))
    record['decisions']=decisions
    originals[digest(encoded(record))]=record
    return package


def validate_fixture_package(package):
    return validate_package(package['study'],package['corpus'],package['annotations'],frozen_hashes(),package['study_sha256'],package['corpus_sha256'])


def fixture_cases():
    cases=[]
    def add(name,package,valid,operation='validate'):
        cases.append(dict(case_id=name,synthetic_only=True,operation=operation,expected_valid=valid,package=package))
    add('valid_independent_schema_not_human_work',fictional_package(),True)
    add('empty_source_explicit_zero_occurrences',fictional_package(''),True)
    text='It is not clear that AF is absent.';f=finding(text,polarity='ambiguous',certainty='uncertain');f.update(ambiguity_flags=['polarity','scope'],comments='Fictional nested-scope representation, not clinical gold.',context_cues=[dict(kind='negation',span=span(text,'not'))])
    add('nested_negation_and_ambiguous_polarity',fictional_package(text,[f]),True)
    text='Previously AF. Now sinus rhythm.'
    fs=[finding(text,source_phrase='Previously AF.',occurrence_id='past',temporal='historical'),finding(text,phrase='sinus rhythm',source_phrase='Now sinus rhythm.',canonical='sinus_rhythm',occurrence_id='present',temporal='current')]
    add('historical_current_kept_separate',fictional_package(text,fs),True)
    text='No AF or sinus tachycardia.'
    fs=[finding(text,occurrence_id='first',polarity='negative'),finding(text,phrase='sinus tachycardia',canonical='sinus_tachycardia',occurrence_id='second',polarity='negative')]
    add('identical_shared_scope_disjoint_mentions',fictional_package(text,fs),True)
    text='AF. AF.'
    fs=[finding(text,source_phrase='AF.',occurrence_id='first'),finding(text,source_phrase='AF.',occurrence_id='second',start=4)]
    add('repeated_mentions_not_merged',fictional_package(text,fs),True)
    text='ST changes.'
    add('unsupported_canonical_null_and_null_attributes',fictional_package(text,[finding(text,phrase='ST changes',canonical=None,status='unsupported')]),True)
    text='CURRENT:\r\nPossible AF — review.'
    f=finding(text,source_phrase='Possible AF — review.',certainty='possible',temporal='current');f['context_cues']=[dict(kind='heading',span=span(text,'CURRENT:'))]
    add('unicode_crlf_offsets',fictional_package(text,[f]),True)
    text='Mild AF in V2 at 80 bpm for 2 minutes.';f=finding(text)
    for name,value in [('rate','80 bpm'),('severity','Mild'),('lead_location','V2'),('duration','2 minutes')]:f['attributes'][name]=dict(span=span(text,value),attachment='local',comment=None)
    add('source_supported_attributes',fictional_package(text,[f]),True)
    add('separate_adjudication_with_immutable_originals',add_adjudication(fictional_package()),True)
    add('empty_report_adjudication',add_adjudication(fictional_package('')),True)
    def bad(name,mutation,*,adjudicate=False):
        package=add_adjudication(fictional_package()) if adjudicate else fictional_package();mutation(package)
        package['annotations']={digest(encoded(r)):r for r in package['annotations'].values()}
        add(name,package,False)
    first=lambda p:next(r for r in p['annotations'].values() if r['role']=='annotator_a')
    adjud=lambda p:next(r for r in p['annotations'].values() if r['role']=='adjudicator')
    def invalid_offsets(p):
        f=first(p)['findings'][0]
        for field in ['source_span','mention_span']:f[field]['start']+=1;f[field]['end']+=1
    bad('invalid_source_offsets',invalid_offsets)
    bad('missing_source_hash',lambda p:first(p).pop('source_sha256'))
    bad('unknown_canonical_name_rejected',lambda p:first(p)['findings'][0].update(canonical_finding='atrial_flutter'))
    bad('ambiguous_polarity_requires_flag_and_comment',lambda p:first(p)['findings'][0].update(polarity='ambiguous'))
    bad('invalid_polarity',lambda p:first(p)['findings'][0].update(polarity='absent'))
    bad('invalid_certainty',lambda p:first(p)['findings'][0].update(certainty='certainly'))
    bad('invalid_temporal_context',lambda p:first(p)['findings'][0].update(temporal_context='now'))
    bad('explicit_null_field_cannot_be_omitted',lambda p:first(p)['findings'][0]['attributes'].pop('duration'))
    bad('protocol_version_mismatch',lambda p:first(p).update(protocol_version='other-protocol'))
    bad('annotation_schema_version_mismatch',lambda p:first(p).update(schema_version='2.0'))
    bad('parser_predictions_seen',lambda p:first(p)['blinding'].update(parser_predictions_seen=True))
    bad('peer_labels_seen_before_initial_submission',lambda p:first(p)['blinding'].update(peer_labels_seen=True))
    bad('fictional_annotation_cannot_claim_human_authorship',lambda p:first(p).update(human_authorship_attested=True))
    bad('duplicate_report_identifiers',lambda p:p['corpus']['reports'].append(deepcopy(p['corpus']['reports'][0])))
    bad('duplicate_annotation_identifiers',lambda p:next(r for r in p['annotations'].values() if r['role']=='annotator_b').update(annotation_id=first(p)['annotation_id']))
    bad('duplicate_logical_role_submission',lambda p:p['annotations'].update(extra=dict(deepcopy(first(p)),annotation_id='fictional-extra')))
    bad('overlapping_mention_spans',lambda p:first(p)['findings'].append(dict(deepcopy(first(p)['findings'][0]),occurrence_id='overlap')))
    bad('missing_second_annotator_before_adjudication',lambda p:p['annotations'].pop(next(k for k,r in p['annotations'].items() if r['role']=='annotator_b')),adjudicate=True)
    bad('invalid_adjudicator_reference',lambda p:adjud(p)['adjudication_references'][0].update(annotation_sha256='0'*64),adjudicate=True)
    bad('altered_original_annotation_snapshot',lambda p:adjud(p)['decisions'][0]['annotator_a_labels'][0].update(polarity='negative'),adjudicate=True)
    bad('uncovered_original_occurrence',lambda p:adjud(p)['decisions'].pop(0),adjudicate=True)
    bad('premature_adjudication_timestamp',lambda p:adjud(p).update(created_at=p['study']['frozen_at']),adjudicate=True)
    bad('duplicate_role_identity',lambda p:p['study']['roster'].update(annotator_b=p['study']['roster']['annotator_a']))
    for name,operation in [('duplicate_submit_preserves_original','duplicate_submit'),('external_tamper_detected','tamper'),('blind_exports_and_adjudicator_gate','exports'),('protected_output_rejected','protected_output')]:add(name,fictional_package(),True,operation)
    return dict(synthetic_only=True,independent_human_annotation=False,clinical_gold=False,parser_benchmark=False,cases=cases)


def evaluate_fixtures(fixtures,directory):
    results=[]
    for index,case in enumerate(fixtures['cases']):
        package=deepcopy(case['package']);operation=case['operation'];ok=True;code=None
        try:
            if operation=='validate':validate_fixture_package(package)
            else:
                location=directory/('case-'+str(index));location.mkdir()
                (location/'study_manifest.json').write_bytes(encoded(package['study']));(location/'sources.json').write_bytes(encoded(package['corpus']))
                records=list(package['annotations'].values());first=records[0]
                if operation=='duplicate_submit':
                    submit_annotation(location,first);before={p.name:p.read_bytes() for p in (location/'submissions').iterdir()}
                    try:submit_annotation(location,first)
                    except AnnotationError:pass
                    else:raise AssertionError('Duplicate submission was not rejected')
                    assert before=={p.name:p.read_bytes() for p in (location/'submissions').iterdir()}
                elif operation=='tamper':
                    submit_annotation(location,first);path=next((location/'submissions').iterdir());path.write_bytes(path.read_bytes()+b' ')
                    try:validate_disk(location)
                    except AnnotationError:pass
                    else:raise AssertionError('Tamper was not detected')
                elif operation=='exports':
                    for role in ['annotator_a','annotator_b']:
                        target=directory/('export-'+str(index)+'-'+role);export_workspace(location,role,target)
                        assert not (target/'originals').exists() and not (target/'submissions').exists()
                        assignment=read_json(target/'assignment.json');assert not assignment['parser_predictions_included'] and not assignment['peer_labels_included']
                        assert all(not read_json(p)['adjudication_references'] for p in (target/'drafts').iterdir())
                    try:export_workspace(location,'adjudicator',directory/('premature-'+str(index)))
                    except AnnotationError:pass
                    else:raise AssertionError('Premature adjudicator access was not rejected')
                    for r in records:submit_annotation(location,r)
                    target=directory/('adjudicator-'+str(index));export_workspace(location,'adjudicator',target)
                    assert len(list((target/'originals').iterdir()))==2
                elif operation=='protected_output':
                    try:export_workspace(location,'annotator_a',ROOT/'artifacts/phase33')
                    except AnnotationError:pass
                    else:raise AssertionError('Protected output was not rejected')
                else:raise AssertionError('Unknown fixture operation')
        except (ValueError,TypeError) as exc:ok=False;code=exc.code if isinstance(exc,AnnotationError) else 'schema_invalid'
        if ok is not case['expected_valid']:raise AssertionError('Infrastructure fixture expectation failed: '+case['case_id'])
        results.append(dict(case_id=case['case_id'],expected_valid=case['expected_valid'],accepted=ok,error_code=code,expectation_met=True,synthetic_only=True))
    return dict(cases=len(results),expectations_met=len(results),results=results,independent_human_annotations_completed=0,human_adjudications_completed=0,agreement_calculated=False,clinical_or_parser_performance_calculated=False)


def data_readiness():
    sources=[]
    for path in sorted(list((ROOT/'data').rglob('*.csv'))+list((ROOT/'artifacts').rglob('*.csv'))):
        if 'private-annotations' in path.parts:continue
        with path.open(encoding='utf-8-sig',newline='') as stream:
            reader=csv.DictReader(stream);columns=reader.fieldnames or []
            if 'report' not in columns:continue
            rows=nonempty=0
            for row in reader:rows+=1;nonempty+=bool((row.get('report') or '').strip())
        known=path.relative_to(ROOT).as_posix()
        safe_name=known if known in {'data/raw/ptb-xl/ptbxl_database.csv','data/raw/ptb-xl-phase25/ptbxl_database.csv','artifacts/ptbxl_exp0_runtime/phase24_metadata/ptbxl_database.csv'} else 'unreviewed_csv_source_'+str(len(sources)+1)
        sources.append(dict(source=safe_name,sha256=digest(path.read_bytes()),rows=rows,nonempty_report_cells=nonempty,patient_identifier_column_present='patient_id' in columns,
            authorized_independent_annotation_eligibility_established=False))
    candidates=sum(1 for base in [ROOT/'data',ROOT/'artifacts'] for path in base.rglob('study_manifest.json') if path.is_file())
    return dict(status='prepared_awaiting_annotation',potential_narrative_sources=sources,unique_csv_content_hashes=len({s['sha256'] for s in sources}),
        unreviewed_local_study_manifest_count=candidates,confirmed_eligible_real_reports=0,two_independent_human_annotators_available=False,availability_evidence='No assigned independent human roster/authorized study established in inspected project sources',
        independent_human_annotations_completed=0,human_adjudications_completed=0,agreement_metrics=None,agreement_calculated=False,new_parser_performance_calculated=False,
        raw_report_text_logged=False,patient_identifiers_logged=False,clinical_text_copied_into_templates_or_fixtures=False,
        missing_prerequisites=['Authorized privacy-reviewed language-eligible cohort','Two independent qualified annotators and distinct adjudicator','Coordinator identity/blinding evidence and restrictive local access controls','Frozen actual study/source/roster manifest','Actual independent submissions, adjudication and separately authorized evaluation'],
        synthetic_development_sources=dict(phase31_reports=60,phase32_reports=80,phase33_reports=72,interpretation='Internal authored material, not independent human/clinical gold'),
        scope='Local project data/artifact CSV headers, aggregate nonempty cells and existing synthetic provenance; no outside-folder search or clinical text disclosure; temporary/vendor/runtime files not a new corpus')


def run(output_dir,init=False):
    output_dir=Path(output_dir).resolve()
    if output_dir!=FOLDER and not output_dir.is_relative_to((ROOT/'.tmp').resolve()):raise AnnotationError('audit_output_must_be_phase53_or_temporary')
    verify_preservation()
    if init:initialize()
    hashes=frozen_hashes()
    if any((output_dir/name).exists() for name in PRODUCTS):raise AnnotationError('audit_outputs_exist_use_fresh_repeat_directory')
    template_checks=[]
    for role in ['annotator_a','annotator_b','adjudicator']:
        path=FOLDER/'templates'/(role+'.template.json');record=AnnotationRecord.model_validate(read_json(path))
        if record.role!=role or record.submission_status!='draft' or record.annotator_id is not None or record.findings or record.protocol_sha256!=hashes['protocol_sha256']:raise AnnotationError('template_claims_completed_annotation')
        template_checks.append(dict(role=role,path=path.relative_to(ROOT).as_posix(),sha256=digest(path.read_bytes()),valid=True,independent_annotation=False))
    fixtures=fixture_cases()
    with TemporaryDirectory(prefix='phase53-infrastructure-',dir=ROOT/'.tmp') as location:
        work=Path(location).resolve()
        if not work.is_relative_to((ROOT/'.tmp').resolve()):raise AnnotationError('temporary_directory_escape')
        fixture_results=evaluate_fixtures(fixtures,work)
    common=dict(phase='5.3',protocol_version=PROTOCOL,**hashes,synthetic_infrastructure_only=True,independent_human_annotation=False,
        validation_code_sha256={n:digest((ROOT/n).read_bytes()) for n in ['src/cardioguard/annotation_workflow.py','scripts/manage_annotations.py','scripts/audit_annotation_readiness.py']})
    products={'annotation_readiness.json':dict(common,**data_readiness()),'schema_validation_results.json':dict(common,schema_version='1.0',schema_matches_actual_models=True,templates=template_checks,templates_validated=len(template_checks),structural_and_contextual_validation='Pydantic plus source/hash/package/adjudication validation; no external JSON Schema engine claimed'),
        'synthetic_annotation_fixtures.json':dict(common,**fixtures),'synthetic_fixture_results.json':dict(common,**fixture_results)}
    output_dir.mkdir(parents=True,exist_ok=True)
    for name,value in products.items():
        with (output_dir/name).open('xb') as stream:stream.write(encoded(value))
    return dict(status='prepared_awaiting_annotation',schema_version='1.0',templates_validated=3,synthetic_cases=fixture_results['cases'],synthetic_expectations_met=fixture_results['expectations_met'],confirmed_eligible_real_reports=0,independent_human_annotations_completed=0,human_adjudications_completed=0,agreement_calculated=False)


if __name__=='__main__':
    parser=SafeArgumentParser(description=__doc__);parser.add_argument('--initialize',action='store_true');parser.add_argument('--output-dir',type=Path,default=FOLDER)
    args=parser.parse_args()
    try:result=run(args.output_dir,args.initialize)
    except Exception as exc:
        print(json.dumps(dict(status='rejected',error_code=exc.code if isinstance(exc,AnnotationError) else 'audit_invalid',input_values_redacted=True)),file=sys.stderr);raise SystemExit(2)
    print(json.dumps(result,sort_keys=True))
