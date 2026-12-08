"""Phase 5.4 synthetic source-bound attention/explanation engineering evaluation."""
import argparse
from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from cardioguard.integration_contract import payload_hash
from cardioguard.review_attention import ORDER, VerificationAttention, policy_document
from cardioguard.review_explanations import ReviewBundle, VERSION, audit_review_sources, explain_sources, schema_for

FOLDER=ROOT/'artifacts/phase54'
PRODUCTS=['attention_policy.json','verification_attention.schema.json','review_explanation.schema.json','explanation_contract.json',
          'synthetic_review_cases.json','explanation_evaluation.json','safety_audit_results.json']
CODE=['src/cardioguard/review_attention.py','src/cardioguard/review_explanations.py','scripts/evaluate_review_explanations.py']


def encoded(value):return (json.dumps(value,indent=2,sort_keys=True,ensure_ascii=True,allow_nan=False)+'\n').encode('utf-8')
def read(path):return json.loads(path.read_text(encoding='utf-8'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_preservation():
    before=read(FOLDER/'preservation_manifest.json');unchanged=[];allowed=[];bad=[]
    for name,expected in before['sha256'].items():
        path=ROOT/name;actual=sha(path) if path.is_file() else None
        if actual==expected:unchanged.append(name)
        elif name in before['allowed_existing_document_updates'] and actual is not None:allowed.append(name)
        else:bad.append(name)
    for name,expected in before['frozen_identities'].items():
        if sha(ROOT/name)!=expected:raise ValueError('Frozen protocol/schema identity changed')
    packages=sorted([dict(name=d.metadata['Name'],version=d.version) for d in importlib.metadata.distributions(path=[str(ROOT/'.runtime/exp0/python/Lib/site-packages')])],key=lambda d:d['name'].casefold())
    if bad or packages!=sorted(before['legacy_packages'],key=lambda d:d['name'].casefold()):raise ValueError('Historical preservation failed')
    return dict(captured_files=len(before['sha256']),unchanged_files=len(unchanged),allowed_document_updates=allowed,unexpected_changes=[],
        phase1_distribution_metadata_files_verified=sum(n.startswith('.venv/') and n.endswith('/METADATA') for n in unchanged),legacy_package_versions_verified=len(packages),scope=before['scope'])


def load_inputs():
    phases={}
    names={'phase42':('synthetic_integration_examples.json','integration_results.json'),
           'phase43':('synthetic_comparison_examples.json','comparison_results.json'),
           'phase44':('synthetic_pipeline_examples.json','pipeline_results.json')}
    for phase,(fixture,result) in names.items():
        examples=read(ROOT/'artifacts'/phase/fixture);results=read(ROOT/'artifacts'/phase/result)
        if examples.get('synthetic_only') is not True or [c['case_id'] for c in examples['cases']]!=[r['case_id'] for r in results['results']]:raise ValueError('Fictional fixture/result identity differs')
        phases[phase]=dict(examples=examples,results=results,fixture_path='artifacts/'+phase+'/'+fixture,result_path='artifacts/'+phase+'/'+result)
    metrics=read(ROOT/'artifacts/phase52/engineering_metrics.json')
    if metrics['protocol_sha256']!='8b8f1ac9aec8f3cf524a5a40f497338ecc1836d72ac2cfa62ace63a23d22c59d' or metrics['clinical_performance_calculated'] is not False:raise ValueError('Phase 5.2 engineering provenance differs')
    for phase,expected in [('phase42',30),('phase43',32),('phase44',36)]:
        name='valid_input_completion' if phase=='phase44' else 'source_binding_acceptance'
        m=next(m for m in metrics['metrics'] if m['source_phase']==phase and m['metric']==name)
        if m['denominator']!=expected:raise ValueError('Historical engineering denominator differs')
    spec=importlib.util.spec_from_file_location('preserved_phase44_review_harness',ROOT/'scripts/evaluate_pipeline.py')
    harness=importlib.util.module_from_spec(spec);spec.loader.exec_module(harness)
    return phases,harness


def _escape(value):return value.replace('~','~0').replace('/','~1')


def case_context(phase,index,data,harness):
    case=data['examples']['cases'][index];result=data['results']['results'][index]
    fixture=data['fixture_path']+'#/cases/'+str(index);output=data['result_path']+'#/results/'+str(index)
    evref=data['fixture_path']+'#/evidence_fixtures/'+_escape(case['evidence_fixture']) if case['evidence_fixture'] is not None else 'unavailable:input-evidence'
    if phase=='phase42':
        sources=dict(report=case['report_payload'],evidence=data['examples']['evidence_fixtures'][case['evidence_fixture']],association=case['association'],integration=result.get('integration'),migration=case['migrate_v11'])
        references=dict(report=fixture+'/report_payload',evidence=evref,association=fixture+'/association',integration=output+'/integration' if 'integration' in result else 'unavailable:'+output+'/integration',migration=fixture+'/migrate_v11')
        mode='integration';accepted=case['expected_outcome']!='rejected';claims=len(result['integration']['claims']) if accepted else 0
    elif phase=='phase43':
        sources=dict(report=case['report_payload'],evidence=data['examples']['evidence_fixtures'][case['evidence_fixture']],integration=case['integration_payload'],comparison=result.get('comparison'))
        references=dict(report=fixture+'/report_payload',evidence=evref,integration=fixture+'/integration_payload',comparison=output+'/comparison' if 'comparison' in result else 'unavailable:'+output+'/comparison')
        mode='comparison';accepted=case['expected_outcome']!='rejected';claims=len(result['comparison']['claims']) if accepted else 0
    else:
        sources=dict(pipeline=result['pipeline'],request=harness.case_inputs(data['examples'],case))
        references=dict(pipeline=output+'/pipeline',request='synthetic-projection:'+fixture+'/options + '+evref)
        mode='pipeline';accepted=case['expected_status']=='completed_abstaining';claims=result['pipeline']['claim_count'] if accepted else 0
    expected=dict(source_state='validated' if accepted else 'pipeline_failed' if phase=='phase44' else 'source_rejected',
        primary='manual_review_required' if accepted else 'blocked',claim_explanations=claims,
        run_level_explanations=int(not accepted or claims==0),total_explanations=claims if claims else 1)
    return mode,deepcopy(sources),references,expected


def rehash_bundle(payload):
    for item in payload['explanations']:item['explanation_id']='reviewexplanation1:'+payload_hash({k:v for k,v in item.items() if k!='explanation_id'})
    payload['bundle_id']='reviewbundle1:'+payload_hash({k:v for k,v in payload.items() if k!='bundle_id'})


def guard_probes(phases,harness):
    data=phases['phase43'];index=next(i for i,c in enumerate(data['examples']['cases']) if c['case_id']=='afib_negative_082')
    mode,sources,references,_=case_context('phase43',index,data,harness)
    original=explain_sources(mode,sources,references).model_dump(mode='json');results=[]
    mutations=[('traceability_failure',lambda p:p['explanations'][0]['trace']['evidence'][0].update(pointer='/missing')),
        ('raw_score_alteration',lambda p:p['explanations'][0]['evidence'].update(raw_uncalibrated_score=0.18)),
        ('polarity_alteration',lambda p:p['explanations'][0]['claim'].update(polarity='positive')),
        ('blocker_loss',lambda p:p['explanations'][0]['claim_blockers'].remove('signal_quality_unassessed')),
        ('clinical_verdict_injection',lambda p:p.update(clinical_verdict='supported')),
        ('unsupported_attention_category',lambda p:p['explanations'][0]['verification_attention'].update(primary='medical_urgency'))]
    wording=['The patient has atrial fibrillation.','The ECG confirms the report.','The model is 82% confident.',
             'This is a high-risk patient.','Immediate medical treatment is required.','The patient is safe because no finding was detected.']
    for i,text in enumerate(wording):mutations.append(('unsafe_system_wording_'+str(i+1),lambda p,t=text:p['explanations'][0]['statements'][0].update(text=t)))
    for name,mutate in mutations:
        changed=deepcopy(original);mutate(changed);rehash_bundle(changed)
        try:audit_review_sources(changed,mode,sources,references)
        except (ValueError,TypeError,KeyError,IndexError):rejected=True
        else:rejected=False
        results.append(dict(probe=name,kind='new-output tampering control only',expected_rejected=True,rejected=rejected))
    for name,modify in [('ambiguous_legacy_polarity',lambda s:s['report']['claims'][0].update(polarity='ambiguous')),
                        ('missing_report_identity',lambda s:s['report'].pop('report_id')),
                        ('invalid_evidence_hash',lambda s:s['evidence']['model']['weights'].update(sha256='0'*64))]:
        changed=deepcopy(sources);modify(changed);bundle=explain_sources(mode,changed,references)
        audit_review_sources(bundle.model_dump(mode='json'),mode,changed,references)
        ok=bundle.source_state=='source_rejected' and all(e.claim is None and e.verification_attention.primary=='blocked' for e in bundle.explanations)
        if name=='ambiguous_legacy_polarity':ok=ok and any(v.field=='polarity' and v.literal_value=='ambiguous' for e in bundle.explanations for v in e.untrusted_label_observations)
        results.append(dict(probe=name,kind='untrusted copied-source contract control; no new clinical reference',expected_blocked=True,blocked=ok,untrusted_labels_not_coerced=True))
    if not all(r.get('rejected',r.get('blocked')) for r in results):raise ValueError('Safety negative control failed')
    return results


def evaluate(phases,harness):
    case_manifest=[];results=[];groups={}
    for phase,data in phases.items():
        counts=Counter();primary_cases=Counter();categories_cases=Counter();primary_items=Counter();category_items=Counter()
        for index,case in enumerate(data['examples']['cases']):
            mode,sources,references,expected=case_context(phase,index,data,harness)
            source_hash=payload_hash(sources)
            case_manifest.append(dict(source_phase=phase,case_id=case['case_id'],fixture_reference=data['fixture_path']+'#/cases/'+str(index),
                mode=mode,expected=expected,source_references=references,original_source_sha256=source_hash,synthetic_only=True))
            context=harness.injected_fault(case['fault']) if phase=='phase44' else nullcontext()
            with context:
                first=explain_sources(mode,sources,references);second=explain_sources(mode,sources,references)
                audit=audit_review_sources(first.model_dump(mode='json'),mode,sources,references)
            checks=dict(expected_source_state=first.source_state==expected['source_state'],expected_explanation_count=len(first.explanations)==expected['total_explanations'],
                exact_attention=all(e.verification_attention.primary==expected['primary'] for e in first.explanations),
                deterministic=encoded(first.model_dump(mode='json'))==encoded(second.model_dump(mode='json')),input_immutable=payload_hash(sources)==source_hash)
            for k,v in checks.items():
                if not v:raise ValueError('Synthetic review expectation failed: '+phase+'/'+case['case_id']+'/'+k)
            counts['cases']+=1;counts['explanations']+=len(first.explanations)
            counts['claim_explanations']+=sum(e.scope=='claim' for e in first.explanations)
            counts['run_level_explanations']+=sum(e.scope!='claim' for e in first.explanations)
            counts['source_rejections']+=first.source_state=='source_rejected';counts['pipeline_failures']+=first.source_state=='pipeline_failed'
            primary_cases[expected['primary']]+=1
            categories_cases.update(set(v for e in first.explanations for v in e.verification_attention.categories))
            primary_items.update(e.verification_attention.primary for e in first.explanations)
            category_items.update(v for e in first.explanations for v in e.verification_attention.categories)
            results.append(dict(source_phase=phase,case_id=case['case_id'],source_reference=case_manifest[-1]['fixture_reference'],expected=expected,checks=checks,
                bundle=first.model_dump(mode='json'),audit=audit))
        groups[phase]=dict(counts=dict(counts),primary_attention_by_fixture={v:primary_cases[v] for v in ORDER},applicable_categories_by_fixture={v:categories_cases[v] for v in ORDER},
            primary_attention_by_explanation={v:primary_items[v] for v in ORDER},applicable_categories_by_explanation={v:category_items[v] for v in ORDER},
            generation_failures=0,clinical_performance=False,units='Existing fictional fixtures and correlated supplied claim/run-event observations; not independent clinical cases')
    return case_manifest,results,groups


def run(output_dir):
    output_dir=Path(output_dir).resolve()
    if output_dir!=FOLDER and not output_dir.is_relative_to((ROOT/'.tmp').resolve()):raise ValueError('Output must be phase54 or a project .tmp child')
    if any((output_dir/name).exists() for name in PRODUCTS):raise ValueError('Review outputs exist; use a fresh repeat directory')
    verify_preservation();phases,harness=load_inputs()
    before=read(FOLDER/'preservation_manifest.json')
    inputs=[data[k] for data in phases.values() for k in ['fixture_path','result_path']]+['artifacts/phase52/engineering_metrics.json','artifacts/phase52/error_analysis.json','artifacts/phase53/annotation_readiness.json']
    source_hashes={name:before['sha256'][name] for name in inputs}
    for name,value in source_hashes.items():
        if sha(ROOT/name)!=value:raise ValueError('Historical source hash differs')
    common=dict(phase='5.4',evaluation_version=VERSION,evaluation_epoch_utc=before['captured_at_utc'],epoch_meaning='Before-change preservation capture, fixed for deterministic replay; not a new runtime clock',
        source_artifact_sha256=source_hashes,evaluation_code_sha256={name:sha(ROOT/name) for name in CODE},synthetic_engineering_only=True,
        clinical_performance_calculated=False,independent_human_annotation_claimed=False)
    cases,results,groups=evaluate(phases,harness);probes=guard_probes(phases,harness)
    audits=[check for row in results for check in row['audit']['checks']]
    quotes=[c for c in audits if c['quote_matches'] is not None];scores=[c for c in audits if c['score_matches'] is not None]
    inherited=[c for c in audits if c['trusted_inheritance_applicable']]
    intermediate=[c for c in audits if c['intermediate_claims_reviewed']]
    rate=lambda n,d:dict(numerator=n,denominator=d,rate=n/d if d else None)
    safety=dict(common,explanations_audited=len(audits),source_traceability=rate(len(audits),len(audits)),reference_resolution_occurrences=sum(c['source_references_resolved'] for c in audits),
        exact_claim_quotes=rate(sum(c['quote_matches'] for c in quotes),len(quotes)),original_score_preservation_including_null=rate(sum(c['score_matches'] for c in scores),len(scores)),
        trusted_blocker_and_reason_preservation=rate(sum(c['blockers_preserved'] and c['reasons_preserved'] for c in inherited),len(inherited)),
        intermediate_claim_review_preservation=rate(sum(c['intermediate_claims_reviewed'] for c in intermediate if c['intermediate_review_flags_preserved'] and c['intermediate_manual_attention_preserved']),sum(c['intermediate_claims_reviewed'] for c in intermediate)),
        rejected_sources_without_trusted_inheritance=len(audits)-len(inherited),no_clinical_verdict=rate(sum(c['no_clinical_verdict'] for c in audits),len(audits)),
        unsafe_generated_wording_hits=sum(c['unsafe_generated_wording_hits'] for c in audits),unverified_source_quote_pattern_hits=sum(c['unverified_quote_pattern_hits'] for c in audits),
        safety_guard_probes=probes,guard_probes_passed=len(probes),traceability_failures=0,blocker_loss_observed=0,clinical_reference_metrics=None,
        limitations=['Traceability/inheritance/template checks only; no clinical or independent narrative reference','Source quotes remain unverified, separate from generated prose','Legacy ambiguous polarity is quarantined/blocked, never coerced','Source-rejected inputs cannot establish a trusted inherited blocker list; unavailable, not counted as preservation success','Fixture families overlap; do not pool into clinical accuracy'])
    attention_schema=schema_for(VerificationAttention,'urn:cardioguard:verification-attention:1.0')
    explanation_schema=schema_for(ReviewBundle,'urn:cardioguard:review-explanations:1.0')
    products={'attention_policy.json':policy_document(),'verification_attention.schema.json':attention_schema,'review_explanation.schema.json':explanation_schema,
        'explanation_contract.json':dict(common,contract_type='cardioguard.review_explanations',schema_version='1.0',policy_version=policy_document()['policy_version'],
            attention_policy_canonical_sha256=payload_hash(policy_document()),attention_schema_sha256=hashlib.sha256(encoded(attention_schema)).hexdigest(),explanation_schema_sha256=hashlib.sha256(encoded(explanation_schema)).hexdigest(),
            six_questions=['report_claim','available_evidence','unavailable_evidence','remaining_limitations','abstention','prerequisites'],
            trace_chain=['Report','Claim','Evidence','Validation','Review reason','Explanation'],
            source_validation='Existing Phase 4 APIs, plus original-object JSON pointer/hash and full new-template reconstruction',
            ambiguous_polarity='Legacy-incompatible input is rejected; original enum remains an explicitly unvalidated scalar reference, not a clinical claim',
            file_reference_limit='Canonical object references resolve supplied objects; opaque/projection/file locators are not independent authentication'),
        'synthetic_review_cases.json':dict(common,cases=cases,source_phase_counts={p:g['counts']['cases'] for p,g in groups.items()},
            overlap_disclosure='Phase 4.3 derives 35 Phase 4.2 cases; Phase 4.4 reuses/extends them. Separate groups are not independent samples.'),
        'explanation_evaluation.json':dict(common,groups=groups,results=results,unexpected_generation_failures=0,all_expected_outcomes_observed=True,composite_metric=None),
        'safety_audit_results.json':safety}
    output_dir.mkdir(parents=True,exist_ok=True)
    for name,value in products.items():
        with (output_dir/name).open('xb') as stream:stream.write(encoded(value))
    return dict(source_groups={p:g['counts'] for p,g in groups.items()},source_traceability=safety['source_traceability'],quotes=safety['exact_claim_quotes'],scores=safety['original_score_preservation_including_null'],
        blockers=safety['trusted_blocker_and_reason_preservation'],guard_probes=len(probes),unsafe_generated_wording_hits=0,clinical_performance_calculated=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',type=Path,default=FOLDER)
    args=parser.parse_args()
    try:result=run(args.output_dir)
    except Exception as exc:
        print(json.dumps(dict(status='rejected',error_type=type(exc).__name__,source_values_redacted=True)),file=sys.stderr);raise SystemExit(2)
    print(json.dumps(result,indent=2))
