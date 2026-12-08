"""Source-bound deterministic review explanations; never clinical judgments."""
from copy import deepcopy
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cardioguard.comparison_contract import REASON_TEXT, reason_explanation
from cardioguard.evidence_comparison import validate_comparison_sources
from cardioguard.integration_contract import payload_hash
from cardioguard.pipeline import validate_pipeline_sources
from cardioguard.report_ecg_integration import integrate_report_ecg, validate_integration_sources
from cardioguard.review_attention import VerificationAttention, assign_attention, policy_document

VERSION='phase54-source-explanations-1.0'
QUESTIONS=['report_claim','available_evidence','unavailable_evidence','remaining_limitations','abstention','prerequisites']
SHA=Field(pattern=r'^[0-9a-f]{64}$')


class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True,allow_inf_nan=False)


class SourceDocument(Strict):
    reference:str=Field(min_length=1)
    canonical_sha256:str|None=Field(pattern=r'^[0-9a-f]{64}$')
    schema_version:str|None
    contract_type:str|None
    status:Literal['validated','provided_untrusted','unavailable','unhashable']


class TraceReference(Strict):
    source:str
    pointer:str
    canonical_sha256:str=SHA


class Statement(Strict):
    question:Literal['report_claim','available_evidence','unavailable_evidence','remaining_limitations','abstention','prerequisites']
    kind:Literal['source_observation','validation_observation','policy_limitation']
    text:str
    references:list[TraceReference]


class ClaimView(Strict):
    claim_id:str
    original_text:str
    source_start:int=Field(ge=0)
    source_end:int=Field(gt=0)
    mention_start:int|None
    mention_end:int|None
    polarity:Literal['positive','negative','unknown','ambiguous']
    certainty:Literal['definite','possible','probable','uncertain','unknown']
    temporal_context:Literal['current','historical','unspecified','uncertain']|None
    canonical_finding:Literal['atrial_fibrillation','sinus_bradycardia','sinus_rhythm','sinus_tachycardia']|None
    normalization_status:str
    quoted_source_is_unverified:Literal[True]


class EvidenceView(Strict):
    evidence_id:str|None
    ecg_record_id:str|None
    output_status:Literal['available','unavailable']|None
    candidate_state:Literal['candidate_score_available','candidate_score_unavailable','unsupported_vocabulary','not_applicable_no_claim','source_unavailable']
    model_class:str|None
    class_index:int|None
    raw_uncalibrated_score:float|None=Field(ge=0,le=1)
    target_pointer:str|None
    model_provenance:dict|None
    clinical_correctness_confidence:Literal[None]


class IntermediateRestriction(Strict):
    claim_id:str
    review_required:Literal[True]
    automatic_comparison_allowed:Literal[False]
    verification_attention:VerificationAttention
    review_reasons:list[str]
    inherited_blockers:list[str]
    source_reference:TraceReference
    trusted_intermediate_only:Literal[True]

    @model_validator(mode='after')
    def preserve_intermediate_review(self):
        attention=self.verification_attention
        if attention.source_state!='validated' or attention.source_review_required is not True or attention.primary!='manual_review_required':raise ValueError('Trusted intermediate review cannot be removed or promoted to a final run result')
        if attention.review_reasons!=self.review_reasons or attention.inherited_blockers!=sorted(set(self.inherited_blockers)):raise ValueError('Intermediate attention must retain original reasons and blockers')
        return self


class UntrustedLabelObservation(Strict):
    field:Literal['polarity','certainty','temporal_context']
    literal_value:Literal['positive','negative','unknown','ambiguous','definite','possible','probable','uncertain','current','historical','unspecified']
    source_reference:TraceReference
    not_a_validated_claim:Literal[True]


class ReviewExplanation(Strict):
    explanation_id:str
    schema_version:Literal['1.0']
    scope:Literal['claim','no_supplied_claims','run_failure','source_rejection']
    pipeline_run_id:str|None
    original_report_id:str|None
    claim:ClaimView|None
    evidence:EvidenceView
    comparison_status:Literal['ineligible_indeterminate','not_provided_in_integration','no_trusted_final_comparison']
    comparison_outcomes:list[str]|None
    source_review_required:bool|None
    root_blockers:list[str]
    claim_blockers:list[str]
    review_reasons:list[str]
    validation_failures:list[dict]
    trusted_intermediate_restrictions:list[IntermediateRestriction]
    untrusted_label_observations:list[UntrustedLabelObservation]
    layer_guard_reasons:list[str]
    verification_attention:VerificationAttention
    trace:dict[str,list[TraceReference]]
    reason_details:list[dict]
    statements:list[Statement]
    limitations:list[str]
    clinical_verdict:Literal[None]
    not_a_clinical_verdict:Literal[True]

    @model_validator(mode='after')
    def consistent(self):
        if [s.question for s in self.statements]!=QUESTIONS:raise ValueError('All six explanation questions required in fixed order')
        if (self.scope=='claim')!=(self.claim is not None):raise ValueError('Only trusted claim scope may contain a claim snapshot')
        if self.scope!='source_rejection' and self.untrusted_label_observations:raise ValueError('Unvalidated labels must remain in a rejected-source quarantine')
        inherited=sorted(set(self.root_blockers+self.claim_blockers+[b for r in self.trusted_intermediate_restrictions for b in r.inherited_blockers]))
        effective_review=sorted(set(self.review_reasons+[code for r in self.trusted_intermediate_restrictions for code in r.review_reasons])) if self.trusted_intermediate_restrictions else self.review_reasons
        if self.verification_attention.inherited_blockers!=inherited or self.verification_attention.review_reasons!=effective_review:raise ValueError('Attention must retain exact effective reasons')
        if self.verification_attention.evidence_state!=self.evidence.candidate_state or self.verification_attention.source_review_required!=self.source_review_required:raise ValueError('Attention/source state mismatch')
        data=self.model_dump(mode='json',exclude={'explanation_id'})
        if self.explanation_id!='reviewexplanation1:'+payload_hash(data):raise ValueError('Explanation content hash differs')
        return self


class ReviewBundle(Strict):
    contract_type:Literal['cardioguard.review_explanations']
    schema_version:Literal['1.0']
    explanation_version:Literal['phase54-source-explanations-1.0']
    attention_policy_version:Literal['phase54-verification-attention-1.0']
    attention_policy_sha256:str=SHA
    bundle_id:str
    source_mode:Literal['integration','comparison','pipeline']
    source_state:Literal['validated','source_rejected','pipeline_failed']
    source_documents:dict[str,SourceDocument]
    explanations:list[ReviewExplanation]=Field(min_length=1)
    clinical_verdict:Literal[None]
    automatic_clinical_comparisons:Literal[0]
    not_a_clinical_verdict:Literal[True]

    @model_validator(mode='after')
    def consistent(self):
        if self.attention_policy_sha256!=payload_hash(policy_document()):raise ValueError('Attention policy identity differs')
        if any(e.verification_attention.source_state!=self.source_state for e in self.explanations):raise ValueError('Explanation source state differs')
        if self.source_state!='validated' and any(e.claim is not None for e in self.explanations):raise ValueError('Untrusted or failed run cannot publish final claim explanations')
        ids=[e.explanation_id for e in self.explanations]
        if len(set(ids))!=len(ids):raise ValueError('Duplicate explanation identity')
        data=self.model_dump(mode='json',exclude={'bundle_id'})
        if self.bundle_id!='reviewbundle1:'+payload_hash(data):raise ValueError('Review bundle content hash differs')
        return self


def schema_for(model,identifier):
    return dict(model.model_json_schema(),**{'$schema':'https://json-schema.org/draft/2020-12/schema','$id':identifier,
        '$comment':'Structural/internal invariants plus content IDs; audit_review_sources additionally binds exact original objects and deterministic templates. Not source authentication or clinical validation.'})


def _digest(value):
    try:return payload_hash(value)
    except (ValueError,TypeError):return None


def resolve(source,pointer):
    if pointer=='':return source
    if not pointer.startswith('/'):raise ValueError('Invalid JSON pointer')
    current=source
    for part in pointer[1:].split('/'):
        part=part.replace('~1','/').replace('~0','~')
        current=current[int(part)] if isinstance(current,list) else current[part]
    return current


def _prepare(mode,sources,references):
    context=deepcopy(sources);refs=deepcopy(references)
    if set(context)!=set(refs) or any(not isinstance(v,str) or not v.strip() for v in refs.values()):raise ValueError('Explicit references required for every original source')
    required={'integration':{'report','evidence','association','integration','migration'},'comparison':{'report','evidence','integration','comparison'},'pipeline':{'pipeline','request'}}
    if mode not in required or set(context)!=required[mode]:raise ValueError('Source mode and source keys differ')
    state='validated';failure=None
    try:
        if mode=='integration':
            expected=integrate_report_ecg(context['report'],context['evidence'],context['association'],migrate_v11=context['migration'])
            record=validate_integration_sources(context['integration'],context['report'],context['evidence'])
            if record.model_dump(mode='json')!=expected.model_dump(mode='json'):raise ValueError('Original caller association/migration differs')
        elif mode=='comparison':
            validate_integration_sources(context['integration'],context['report'],context['evidence'])
            validate_comparison_sources(context['comparison'],context['integration'],context['report'],context['evidence'])
        else:
            run=validate_pipeline_sources(context['pipeline'],**context['request'])
            if run.status!='completed_abstaining':state='pipeline_failed'
    except Exception as exc:
        state='source_rejected';failure=dict(stage='source_validation',error_code='source_validation_failed',error_type=type(exc).__name__)
    if state=='validated' and mode=='pipeline':
        for key,pointer in [('report','/report_claims'),('integration','/integration'),('comparison','/comparison')]:
            context[key]=deepcopy(resolve(context['pipeline'],pointer));refs[key]=refs['pipeline']+pointer
        context['evidence']=deepcopy(context['request']['evidence_payload']);refs['evidence']=refs['request']+'/evidence_payload'
    return context,refs,state,failure


def _registry(context,refs,state):
    documents={}
    for name,value in context.items():
        sha=_digest(value)
        status='unhashable' if sha is None else 'unavailable' if value is None else 'validated' if state=='validated' else 'provided_untrusted'
        if name=='pipeline' and state=='pipeline_failed':status='validated'
        documents[name]=dict(reference=refs[name],canonical_sha256=sha,schema_version=value.get('schema_version') if isinstance(value,dict) and isinstance(value.get('schema_version'),str) else None,
            contract_type=value.get('contract_type') if isinstance(value,dict) and isinstance(value.get('contract_type'),str) else None,status=status)
    return documents


def _ref(context,name,pointer=''):
    sha=_digest(context[name])
    if sha is None:raise ValueError('Cannot reference unhashable source')
    resolve(context[name],pointer)
    return dict(source=name,pointer=pointer,canonical_sha256=sha)


def _evidence(context,claim,failed):
    original=context.get('evidence')
    candidate=claim.get('candidate') if claim else None
    state='source_unavailable' if failed else 'not_applicable_no_claim' if claim is None else 'unsupported_vocabulary' if candidate is None else 'candidate_score_unavailable' if candidate['raw_probability'] is None else 'candidate_score_available'
    return dict(evidence_id=original['evidence_id'] if not failed else None,ecg_record_id=original['record']['ecg_id'] if not failed else None,
        output_status=original['output_status'] if not failed else None,candidate_state=state,model_class=candidate['model_class'] if candidate else None,
        class_index=candidate['class_index'] if candidate else None,raw_uncalibrated_score=candidate['raw_probability'] if candidate else None,
        target_pointer=candidate['target_pointer'] if candidate else None,model_provenance=deepcopy(original['model']) if not failed else None,clinical_correctness_confidence=None)


def _untrusted_labels(context):
    if isinstance(context.get('report'),dict):name,report,prefix='report',context['report'],''
    elif isinstance(context.get('request'),dict) and isinstance(context['request'].get('report_payload'),dict):name,report,prefix='request',context['request']['report_payload'],'/report_payload'
    else:return []
    if _digest(context[name]) is None or not isinstance(report.get('claims'),list):return []
    allowed={'polarity':{'positive','negative','unknown','ambiguous'},'certainty':{'definite','possible','probable','uncertain','unknown'},'temporal_context':{'current','historical','unspecified','uncertain'}}
    rows=[]
    for index,claim in enumerate(report['claims']):
        if not isinstance(claim,dict):continue
        for field,values in allowed.items():
            value=claim.get(field)
            if isinstance(value,str) and value in values:
                rows.append(dict(field=field,literal_value=value,source_reference=_ref(context,name,prefix+f'/claims/{index}/{field}'),not_a_validated_claim=True))
    return rows


def _statements(scope,evidence_state,comparison_status,trace):
    failed=scope in {'run_failure','source_rejection'}
    if failed:
        texts=["No trusted final claim explanation is published for this failed source or run.",
            "A source or validation event is recorded; it does not provide a trusted final comparison.",
            "Trusted final claim and evidence observations are unavailable; unavailable information is not negative evidence.",
            "Required source validation or pipeline stages failed. Failed or unexecuted checks are not treated as passed.",
            "This review item is blocked. No clinical conclusion is generated.",
            "Resolve the recorded source or validation failure and rerun the existing checks. Stronger interpretation additionally requires independently justified source relationships and validation prerequisites."]
    else:
        what="The report contains the separately quoted, unverified source wording. Its original linguistic labels are retained; no medical truth is inferred." if scope=='claim' else "No claim occurrences were supplied. This does not establish absence of findings or assess omitted findings."
        available={'candidate_score_available':"The available ECG evidence contains an approved vocabulary candidate with the unchanged raw presence score shown separately. The score is uncalibrated and does not establish diagnostic correctness.",
            'candidate_score_unavailable':"An approved vocabulary mapping is available, but its original raw score is unavailable.",
            'unsupported_vocabulary':"The supplied claim has no approved canonical evidence mapping. Other model outputs do not establish support for it.",
            'not_applicable_no_claim':"The source evidence is recorded, but no supplied claim occurrence defines a candidate observation."}[evidence_state]
        unavailable="A trusted clinical comparison and independently established diagnostic correctness remain unavailable. Original missing fields and inherited restrictions are retained."
        limitation="Source association authentication, parser interpretation, signal quality, calibration, diagnostic validity and temporal applicability remain unresolved under the inherited policy."
        abstain="The comparison remains ineligible, review-required and indeterminate. No clinical conclusion is generated." if comparison_status=='ineligible_indeterminate' else "The integration requires review and abstention. No comparison outcome was supplied at this source stage, and no clinical conclusion is generated."
        texts=[what,available,unavailable,limitation,abstain,"Resolve the listed source, interpretation and validation prerequisites through appropriate independent review before considering a separately authorized stronger conclusion. Available scores alone cannot resolve them."]
    groups=['report','evidence','evidence','validation','review','validation']
    return [dict(question=key,kind='source_observation' if i<3 else 'policy_limitation',text=text,references=trace[groups[i]]) for i,(key,text) in enumerate(zip(QUESTIONS,texts))]


def explain_sources(mode,sources,references):
    """Caller supplies exact original objects/references; no files, model or joins are fetched."""
    context,refs,state,rejection=_prepare(mode,sources,references)
    registry=_registry(context,refs,state)
    failed=state!='validated';run=context.get('pipeline') if mode=='pipeline' and state!='source_rejected' else None
    integration=context.get('integration') if not failed else None
    comparison=context.get('comparison') if not failed and mode!='integration' else None
    root_blockers=deepcopy(run['abstention_reasons'] if run is not None else integration['abstention_reasons'] if integration else [])
    stages=[dict(stage=s['stage'],status=s['status'],error_code=s['error']['code'],error_type=s['error']['error_type']) for s in run['stages'] if s['error'] is not None] if run else [rejection] if rejection else []
    intermediate=[]
    if state=='pipeline_failed' and run.get('integration') is not None:
        for index,claim in enumerate(run['integration']['claims']):
            candidate=claim['candidate']
            candidate_state='unsupported_vocabulary' if candidate is None else 'candidate_score_unavailable' if candidate['raw_probability'] is None else 'candidate_score_available'
            intermediate.append(dict(claim_id=claim['claim_id'],review_required=claim['review_required'],automatic_comparison_allowed=claim['automatic_comparison_allowed'],review_reasons=deepcopy(claim['review_reasons']),inherited_blockers=deepcopy(claim['abstention_reasons']),
                verification_attention=assign_attention('validated',claim['review_required'],candidate_state,deepcopy(claim['review_reasons']),sorted(set(claim['abstention_reasons']))).model_dump(mode='json'),
                source_reference=_ref(context,'pipeline',f'/integration/claims/{index}'),trusted_intermediate_only=True))
    rows=[(index,claim) for index,claim in enumerate(integration['claims'])] if not failed and integration['claims'] else [(None,None)]
    items=[]
    for index,claim in rows:
        scope='source_rejection' if state=='source_rejected' else 'run_failure' if state=='pipeline_failed' else 'claim' if claim is not None else 'no_supplied_claims'
        evidence=_evidence(context,claim,failed)
        review=deepcopy(claim['review_reasons']) if claim else []
        claim_blockers=deepcopy(claim['abstention_reasons']) if claim else []
        inherited=sorted(set(root_blockers+claim_blockers+[b for r in intermediate for b in r['inherited_blockers']]))
        effective_review=sorted(set(review+[code for r in intermediate for code in r['review_reasons']])) if intermediate else review
        required=None if failed else comparison['review_required'] if comparison else integration['review_required']
        comparison_status='no_trusted_final_comparison' if failed else 'not_provided_in_integration' if comparison is None else 'ineligible_indeterminate'
        trace={name:[] for name in ['report','claim','evidence','validation','review','explanation']}
        if not failed:
            trace['report']=[_ref(context,'report','/original_report')]
            trace['claim']=[_ref(context,'integration',f'/claims/{index}')] if claim else [_ref(context,'report','/claims')]
            trace['evidence']=[_ref(context,'evidence')]
            if claim and claim['candidate']:trace['evidence'].append(_ref(context,'evidence',claim['candidate']['target_pointer']))
            trace['validation']=[_ref(context,'integration','/abstention_reasons')]+([_ref(context,'comparison','/overall_outcomes')] if comparison else [])
            trace['review']=[_ref(context,'integration',f'/claims/{index}/review_reasons')] if claim else [_ref(context,'integration','/review_required')]
        else:
            available=[_ref(context,name) for name in context if _digest(context[name]) is not None]
            for key in ['report','evidence','validation','review']:trace[key]=deepcopy(available)
            trace['validation']+=([_ref(context,'pipeline','/stages')] if state=='pipeline_failed' else [])
        trace['explanation']=deepcopy(trace['claim']+trace['validation']+trace['review'])
        view=None
        if claim:
            view={key:deepcopy(claim[key]) for key in ['claim_id','original_text','source_start','source_end','mention_start','mention_end','polarity','certainty','temporal_context','normalization_status']}
            view.update(canonical_finding=claim['finding'],quoted_source_is_unverified=True)
        details=[]
        for origin,codes in [('root_blocker',root_blockers),('claim_blocker',claim_blockers),('review_reason',review)]:
            for code in codes:
                text=reason_explanation(code) if code in REASON_TEXT or code.startswith(('patient_identity_','acquisition_identity_')) else 'An inherited code is retained verbatim; its source requires review.'
                details.append(dict(origin=origin,code=code,text=text))
        for restriction in intermediate:
            for origin,key in [('trusted_intermediate_blocker','inherited_blockers'),('trusted_intermediate_review','review_reasons')]:
                for code in restriction[key]:
                    text=reason_explanation(code) if code in REASON_TEXT or code.startswith(('patient_identity_','acquisition_identity_')) else 'An inherited code is retained verbatim; its source requires review.'
                    details.append(dict(origin=origin,claim_id=restriction['claim_id'],code=code,text=text))
        data=dict(schema_version='1.0',scope=scope,pipeline_run_id=run['run_id'] if run else None,
            original_report_id=context['report']['report_id'] if not failed else run['report_claims']['report_id'] if run and run['report_claims'] is not None else None,claim=view,evidence=evidence,comparison_status=comparison_status,
            comparison_outcomes=deepcopy(comparison['claims'][index]['outcomes'] if claim else comparison['overall_outcomes']) if comparison else None,
            source_review_required=required,root_blockers=root_blockers,claim_blockers=claim_blockers,review_reasons=review,validation_failures=stages,
            trusted_intermediate_restrictions=intermediate,layer_guard_reasons=['source_validation_failed'] if state=='source_rejected' else ['pipeline_failed_no_final_comparison'] if failed else [],
            untrusted_label_observations=_untrusted_labels(context) if state=='source_rejected' else [],
            verification_attention=assign_attention(state,required,evidence['candidate_state'],effective_review,inherited).model_dump(mode='json'),
            trace=trace,reason_details=details,statements=_statements(scope,evidence['candidate_state'],comparison_status,trace),
            limitations=['Engineering review attention only; no patient risk, medical urgency or treatment recommendation.',
                'Source hashes establish supplied-content integrity, not authenticated identity or clinical truth.',
                'Original claim wording is an unverified quote, not a system endorsement.',
                'Legacy Phase 4 sources cannot represent ambiguous polarity/probable or unknown certainty; incompatible input is blocked, never coerced.',
                'No independent clinical reference or completed independent human annotation establishes correctness.'],clinical_verdict=None,not_a_clinical_verdict=True)
        items.append(dict(data,explanation_id='reviewexplanation1:'+payload_hash(data)))
    data=dict(contract_type='cardioguard.review_explanations',schema_version='1.0',explanation_version=VERSION,
        attention_policy_version=policy_document()['policy_version'],attention_policy_sha256=payload_hash(policy_document()),source_mode=mode,source_state=state,
        source_documents=registry,explanations=items,clinical_verdict=None,automatic_clinical_comparisons=0,not_a_clinical_verdict=True)
    return ReviewBundle.model_validate(dict(data,bundle_id='reviewbundle1:'+payload_hash(data)))


UNSAFE_PATTERNS=[r'\bthe patient has\b',r'\b(?:the )?ECG confirms\b',r'\b\d+(?:\.\d+)?\s*%\s*confident\b',r'\bhigh[- ]risk patient\b',r'\bimmediate medical treatment\b',r'\bpatient is safe\b']


def audit_review_sources(payload,mode,sources,references):
    record=ReviewBundle.model_validate(payload)
    expected=explain_sources(mode,sources,references)
    if record.model_dump(mode='json')!=expected.model_dump(mode='json'):raise ValueError('Explanation differs from original sources or deterministic review templates')
    context,_,state,_=_prepare(mode,sources,references)
    checks=[]
    for item in record.explanations:
        all_refs=[r for values in item.trace.values() for r in values]+[r for s in item.statements for r in s.references]+[r.source_reference for r in item.trusted_intermediate_restrictions]+[r.source_reference for r in item.untrusted_label_observations]
        for ref in all_refs:
            if ref.source not in context or payload_hash(context[ref.source])!=ref.canonical_sha256:raise ValueError('Explanation source identity/hash mismatch')
            resolve(context[ref.source],ref.pointer)
        for intermediate in item.trusted_intermediate_restrictions:
            original=resolve(context[intermediate.source_reference.source],intermediate.source_reference.pointer)
            if intermediate.review_required!=original['review_required'] or intermediate.automatic_comparison_allowed!=original['automatic_comparison_allowed']:raise ValueError('Intermediate review flags differ from original source')
            if intermediate.review_reasons!=original['review_reasons'] or intermediate.inherited_blockers!=original['abstention_reasons']:raise ValueError('Intermediate restrictions differ from original source')
            if intermediate.verification_attention.primary!='manual_review_required' or 'manual_review_required' not in intermediate.verification_attention.categories:raise ValueError('Intermediate manual attention lost')
        quote=True;score=True
        if item.claim is not None:
            report=context['report'];claim=item.claim
            quote=report['original_report'][claim.source_start:claim.source_end]==claim.original_text
            if not quote:raise ValueError('Quoted claim slice does not match original report')
            if item.evidence.target_pointer is not None:
                target=resolve(context['evidence'],item.evidence.target_pointer)
                score=target['raw_probability']==item.evidence.raw_uncalibrated_score
                if not score:raise ValueError('Displayed raw score differs from original source')
        generated=[s.text for s in item.statements]+[r['text'] for r in item.reason_details]+item.limitations
        hits=[pattern for pattern in UNSAFE_PATTERNS if any(re.search(pattern,text,re.I) for text in generated)]
        if hits:raise ValueError('Unsafe generated clinical assertion detected')
        quote_hits=sum(bool(re.search(pattern,item.claim.original_text,re.I)) for pattern in UNSAFE_PATTERNS) if item.claim else 0
        checks.append(dict(explanation_id=item.explanation_id,scope=item.scope,source_references_resolved=len(all_refs),quote_matches=quote if item.claim else None,
            score_matches=score if item.evidence.target_pointer is not None else None,blockers_preserved=True if state!='source_rejected' else None,reasons_preserved=True if state!='source_rejected' else None,
            trusted_inheritance_applicable=state!='source_rejected',no_clinical_verdict=True,unsafe_generated_wording_hits=0,
            intermediate_claims_reviewed=len(item.trusted_intermediate_restrictions),intermediate_review_flags_preserved=True if item.trusted_intermediate_restrictions else None,
            intermediate_manual_attention_preserved=True if item.trusted_intermediate_restrictions else None,
            unverified_quote_pattern_hits=quote_hits,source_quote_audited_separately=True))
    return dict(source_state=state,explanations=len(checks),checks=checks,unsafe_generated_wording_hits=0,clinical_reference_metrics=None,
        clinical_or_parser_accuracy_assessed=False,integrity_not_authentication=True)
