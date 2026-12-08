"""Engineering verification attention: no clinical ranking or score thresholds."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

Category = Literal['blocked','manual_review_required','evidence_incomplete','informational']
ORDER = ['blocked','manual_review_required','evidence_incomplete','informational']
VERSION = 'phase54-verification-attention-1.0'
MISSING_CODES = {
    'model_output_unavailable','input_unavailable','input_invalid','input_unsupported',
    'mention_metadata_unavailable','temporal_metadata_not_represented_v11',
    'recording_time_unknown','recording_time_unreliable','patient_identity_unavailable','acquisition_identity_unavailable',
}


def policy_document():
    return dict(concept='verification_attention',schema_version='1.0',policy_version=VERSION,
        precedence=ORDER,precedence_meaning='Engineering workflow only; not medical severity, urgency or patient risk',
        definitions=dict(blocked='Source validation rejected or a required pipeline stage failed',
            manual_review_required='Inherited review/abstention/interpretation prerequisites remain unresolved',
            evidence_incomplete='A source-derived required field/candidate is unavailable or unsupported; not a negative',
            informational='A source-bound observation or explicit validation event is present'),
        incomplete_reason_codes=sorted(MISSING_CODES),score_magnitude_used=False,finding_identity_used_to_rank=False,
        clinical_comparisons_enabled=False,all_applicable_categories_retained=True,
        trusted_intermediate_review_reasons_contribute_secondary_attention=True,
        supported_sources=['Phase 4.2 integration','Phase 4.3 comparison','Phase 4.4 pipeline'],
        legacy_ambiguous_polarity='Never coerce to unknown/negative; incompatible legacy input remains blocked and hash-referenced')


def categories_for(*, source_state, source_review_required, evidence_state, review_reasons, inherited_blockers):
    categories=set()
    if source_state in {'source_rejected','pipeline_failed'}:categories.add('blocked')
    if source_review_required is True or review_reasons:categories.add('manual_review_required')
    if evidence_state in {'candidate_score_unavailable','unsupported_vocabulary','source_unavailable'} or (set(review_reasons)|set(inherited_blockers)) & MISSING_CODES:
        categories.add('evidence_incomplete')
    categories.add('informational')
    return [value for value in ORDER if value in categories]


class VerificationAttention(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    contract_type:Literal['cardioguard.verification_attention']
    schema_version:Literal['1.0']
    policy_version:Literal['phase54-verification-attention-1.0']
    source_state:Literal['validated','source_rejected','pipeline_failed']
    source_review_required:bool|None
    evidence_state:Literal['candidate_score_available','candidate_score_unavailable','unsupported_vocabulary','not_applicable_no_claim','source_unavailable']
    review_reasons:list[str]
    inherited_blockers:list[str]
    categories:list[Category]
    primary:Category
    engineering_workflow_only:Literal[True]

    @model_validator(mode='after')
    def consistent(self):
        expected=categories_for(source_state=self.source_state,source_review_required=self.source_review_required,evidence_state=self.evidence_state,
            review_reasons=self.review_reasons,inherited_blockers=self.inherited_blockers)
        if self.categories!=expected or self.primary!=expected[0]:raise ValueError('Attention categories differ from source-derived engineering policy')
        return self


def assign_attention(source_state,source_review_required,evidence_state,review_reasons,inherited_blockers):
    categories=categories_for(source_state=source_state,source_review_required=source_review_required,evidence_state=evidence_state,
        review_reasons=review_reasons,inherited_blockers=inherited_blockers)
    return VerificationAttention(contract_type='cardioguard.verification_attention',schema_version='1.0',policy_version=VERSION,
        source_state=source_state,source_review_required=source_review_required,evidence_state=evidence_state,review_reasons=review_reasons,
        inherited_blockers=inherited_blockers,categories=categories,primary=categories[0],engineering_workflow_only=True)
