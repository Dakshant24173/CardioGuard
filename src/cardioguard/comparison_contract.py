"""Engineering observations and deterministic explanations, not clinical verdicts."""
from collections import Counter
import json
from typing import Literal

from pydantic import Field, model_validator

from cardioguard.ecg_evidence import EvidenceContract, SHA256, Text
from cardioguard.integration_contract import (
    BASE_ABSTENTION, ClaimIntegration, EvidenceDescriptor, IdentityAssertion,
    PayloadReference, ReportDescriptor, payload_hash,
)

Observation = Literal["candidate_evidence_observed", "candidate_evidence_unavailable", "unsupported_claim"]
Outcome = Literal["candidate_evidence_observed", "candidate_evidence_unavailable", "unsupported_claim",
                  "comparison_ineligible", "review_required", "indeterminate"]
OUTCOMES = ["candidate_evidence_observed", "candidate_evidence_unavailable", "unsupported_claim",
            "comparison_ineligible", "review_required", "indeterminate"]
BLOCKED_OUTCOMES = ["comparison_ineligible", "review_required", "indeterminate"]
REASON_TEXT = {
    "caller_association_not_authenticated": "The caller association has not been independently authenticated.",
    "parser_review_required": "Parser interpretation requires review even when its certainty enum is definite.",
    "signal_quality_unassessed": "Input format validity does not establish interpretable waveform quality.",
    "calibration_unassessed": "Raw model scores have no validated clinical calibration or operating cutoff.",
    "clinical_validity_unassessed": "Independent clinical diagnostic validity has not been established.",
    "temporal_applicability_unassessed": "Report-to-record temporal applicability has not been established.",
    "recording_time_unknown": "Recording time and its usable interval are unknown; no date is inferred.",
    "recording_time_unreliable": "The recording time is unreliable and cannot supply a usable interval.",
    "recording_time_does_not_establish_claim_alignment": "A recording timestamp alone does not establish the report claim's reference time or interval.",
    "linguistic_uncertainty": "The claim is possible or uncertain; its meaning is not converted to a definite assertion.",
    "unknown_polarity": "The claim's assertion polarity is unknown and remains unknown.",
    "incomplete_normalization": "Partially normalized or unrecognized wording requires interpretation review.",
    "unsupported_finding": "The claim has no approved canonical finding; no fuzzy target is manufactured.",
    "temporal_metadata_not_represented_v11": "The original v1.1 contract has no temporal representation; current time is not assumed.",
    "migrated_time_unassessed": "Structural v1.1 migration leaves temporal interpretation unassessed.",
    "claim_time_unspecified": "Unspecified claim time is not assumed current.",
    "claim_time_uncertain": "Uncertain claim time remains uncertain.",
    "historical_claim_requires_period_evidence": "A historical assertion requires evidence for its actual period; a short trace cannot resolve arbitrary past episodes.",
    "repeated_finding_or_assertion": "Repeated assertions remain separate and require review; they are not merged.",
    "opposing_polarities_for_same_finding": "Opposing textual polarity enums require review; different contexts or times may explain them, and no clinical contradiction is resolved.",
    "overlapping_claim_spans": "Shared or overlapping source scope requires interpretation review.",
    "inherited_context_requires_review": "Context inherited from another source span requires review.",
    "mention_metadata_unavailable": "Literal mention offsets are unavailable and are not guessed.",
    "ambiguous_negation_or_scope": "Identifiable nested or ambiguous negation requires review without rewriting the assertion.",
    "report_metatext_or_unknown_status": "Report metatext or an unknown-status construction may be misparsed and requires review.",
    "attributes_outside_model_scope": "Severity, location, lead or rate wording is not verified by the four approved model scores.",
    "input_invalid": "Recorded ECG input is invalid and supplies no usable model output.",
    "input_unsupported": "Recorded ECG input configuration is unsupported; no repair is inferred.",
    "input_unavailable": "The ECG input is unavailable; no negative finding follows.",
    "model_output_unavailable": "Model output is unavailable; null scores are not zero or negative evidence.",
    "no_claims_extracted": "No claims were supplied; this does not establish a report omission or absence of clinical findings.",
}


def reason_explanation(code):
    if code in REASON_TEXT:
        return REASON_TEXT[code]
    for kind in ("patient", "acquisition"):
        prefix = kind + "_identity_"
        if code.startswith(prefix):
            state = code[len(prefix):]
            if state in ("unavailable", "unverified", "caller_attested_unverified"):
                return f"The {kind} relationship is {state.replace('_', ' ')}; matching payload IDs do not authenticate it."
    return "Inherited restriction " + code + " is retained and requires review; this policy does not resolve it."


def observation_for(claim):
    if claim.candidate is None:
        return "unsupported_claim"
    return "candidate_evidence_unavailable" if claim.candidate.raw_probability is None else "candidate_evidence_observed"


def explain_claim(claim):
    quoted = json.dumps(claim.original_text, ensure_ascii=False)
    time = claim.temporal_context if claim.temporal_context is not None else "not represented in v1.1"
    lead = f"Claim {claim.claim_id}: {quoted} (polarity={claim.polarity}, certainty={claim.certainty}, time={time}). "
    if claim.candidate is None:
        evidence = "No exact approved target is available for this unsupported finding. "
    else:
        target = claim.candidate
        if target.raw_probability is None:
            evidence = f"Vocabulary target {target.model_class} at class index {target.class_index} exists, but its raw score is unavailable, not zero or a negative finding. "
        else:
            evidence = f"Vocabulary target {target.model_class} at class index {target.class_index} has unchanged raw presence score {target.raw_probability!r}. This is an uncalibrated sigmoid crop-maximum model score, not a probability of clinical correctness. "
    return lead + evidence + (
        "Automatic comparison is ineligible, review is required and the result is indeterminate. "
        "Inherited association/patient/acquisition, parser, quality, calibration, clinical-validity and temporal restrictions apply; all per-reason explanations are retained. "
        "Clinical support or contradiction is not determined; this is not a clinical verdict."
    )


class ReasonExplanation(EvidenceContract):
    code: Text
    explanation: Text


class IntegrationReference(EvidenceContract):
    reference: Text
    canonical_sha256: SHA256
    integration_id: Text
    schema_version: Literal["1.0"]
    policy_version: Literal["phase42-conservative-1.0"]


class ClaimComparison(EvidenceContract):
    source_claim_pointer: Text
    source_claim: ClaimIntegration
    candidate_evidence_observation: Observation
    outcomes: list[Outcome]
    comparison_eligibility: Literal["comparison_ineligible"]
    review_required: Literal[True]
    automatic_comparison_allowed: Literal[False]
    restrictions: list[ReasonExplanation] = Field(min_length=1)
    review_observations: list[ReasonExplanation] = Field(min_length=1)
    explanation: Text
    clinical_verdict: Literal[None]
    not_a_clinical_verdict: Literal[True]

    @model_validator(mode="after")
    def faithful_observation(self):
        observation = observation_for(self.source_claim)
        if self.candidate_evidence_observation != observation or self.outcomes != [observation] + BLOCKED_OUTCOMES:
            raise ValueError("Comparison outcomes cannot upgrade or hide observation/review/abstention states")
        for actual, expected in [(self.restrictions, self.source_claim.abstention_reasons),
                                 (self.review_observations, self.source_claim.review_reasons)]:
            if [x.code for x in actual] != expected or any(x.explanation != reason_explanation(x.code) for x in actual):
                raise ValueError("Every inherited reason and deterministic explanation must be preserved")
        if self.explanation != explain_claim(self.source_claim):
            raise ValueError("Claim explanation differs from structured facts")
        return self


class DatasetReferenceObservation(EvidenceContract):
    status: Literal["unavailable"]
    reason: Literal["independently_established_report_acquisition_association_unavailable"]
    annotation_observation: Literal[None]


class ReportCoverage(EvidenceContract):
    status: Literal["claims_present", "no_claims_provided"]
    omitted_clinical_findings_assessed: Literal[False]
    explanation: Text


def coverage_explanation(has_claims):
    return ("Only supplied claims are observed; unmentioned findings are not assessed as omissions or negatives."
            if has_claims else "No claims were provided; this does not establish absence of findings or identify missing clinical claims.")


class EvidenceComparison(EvidenceContract):
    contract_type: Literal["cardioguard.evidence_comparison"]
    schema_version: Literal["1.0"]
    policy_version: Literal["phase43-engineering-1.0"]
    comparison_id: Text
    source_integration: IntegrationReference
    report_payload: PayloadReference
    evidence_payload: PayloadReference
    association_sha256: SHA256
    report: ReportDescriptor
    evidence: EvidenceDescriptor
    patient_identity: IdentityAssertion
    acquisition_identity: IdentityAssertion
    record_relationship: Literal["caller_asserted_unverified"]
    temporal_compatibility: Literal["unassessed"]
    is_synthetic: bool
    inherited_root_blockers: list[Text] = Field(min_length=1)
    root_restrictions: list[ReasonExplanation] = Field(min_length=1)
    claims: list[ClaimComparison]
    report_coverage: ReportCoverage
    dataset_reference: DatasetReferenceObservation
    overall_outcomes: list[Outcome]
    outcome_counts: dict[Outcome, int]
    comparison_eligibility: Literal["comparison_ineligible"]
    review_required: Literal[True]
    automatic_clinical_comparisons: Literal[0]
    clinical_verdict: Literal[None]
    not_a_clinical_verdict: Literal[True]

    @model_validator(mode="after")
    def consistent_comparison(self):
        if self.evidence.evidence_origin == "synthetic_example" and not self.is_synthetic:
            raise ValueError("Synthetic comparison origin cannot be removed")
        if not self.report.explicit_migration_performed and self.report.effective_payload_sha256 != self.report_payload.canonical_sha256:
            raise ValueError("Original report hash must be retained without migration")
        if not BASE_ABSTENTION.issubset(self.inherited_root_blockers):
            raise ValueError("Mandatory Phase 4.2 blockers cannot be removed")
        for kind in ("patient", "acquisition"):
            assertion = getattr(self, kind + "_identity")
            state = "caller_attested_unverified" if assertion.status == "source_attested" else assertion.status
            if kind + "_identity_" + state not in self.inherited_root_blockers:
                raise ValueError("Identity relationship blocker cannot be removed")
        if [r.code for r in self.root_restrictions] != self.inherited_root_blockers or any(r.explanation != reason_explanation(r.code) for r in self.root_restrictions):
            raise ValueError("Root restrictions/explanations must be complete")
        ids = [c.source_claim.claim_id for c in self.claims]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate comparison claim identity")
        for index, claim in enumerate(self.claims):
            if claim.source_claim_pointer != "/claims/" + str(index):
                raise ValueError("Incorrect original integration claim pointer/order")
            if not set(self.inherited_root_blockers).issubset(claim.source_claim.abstention_reasons):
                raise ValueError("Claim cannot bypass inherited root restrictions")
            original = claim.source_claim
            if original.candidate is not None and (original.candidate.raw_probability is not None) != (self.evidence.output_status == "available"):
                raise ValueError("Candidate observation disagrees with evidence availability")
            if (self.report.effective_schema_version == "1.1") != (original.temporal_metadata == "not_represented_v11"):
                raise ValueError("Claim temporal metadata differs from source report version")
            if (self.report.effective_parser_version == "v1.1-upgrade") != (original.temporal_metadata == "unassessed_migration"):
                raise ValueError("Migrated time provenance cannot be removed")
        if self.overall_outcomes != BLOCKED_OUTCOMES:
            raise ValueError("Current comparisons must remain ineligible, review-required and indeterminate")
        expected = Counter(o for c in self.claims for o in c.outcomes)
        if self.outcome_counts != {o: expected[o] for o in OUTCOMES}:
            raise ValueError("Engineering outcome counts differ from claim observations")
        present = bool(self.claims)
        if self.report_coverage.status != ("claims_present" if present else "no_claims_provided") or self.report_coverage.explanation != coverage_explanation(present):
            raise ValueError("Missing claims cannot be reinterpreted as absent findings")
        data = self.model_dump(mode="json", exclude={"comparison_id"})
        if self.comparison_id != "comparison1:" + payload_hash(data):
            raise ValueError("Comparison content hash differs")
        return self


def validate_evidence_comparison(payload):
    """Internal structure/consistency only; bind actual inputs with source validation."""
    return EvidenceComparison.model_validate(payload)


def serialize_comparison(record):
    validated = validate_evidence_comparison(record.model_dump(mode="json"))
    return json.dumps(validated.model_dump(mode="json"), sort_keys=True, ensure_ascii=True, allow_nan=False, indent=2)
