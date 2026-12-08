"""Source-bound engineering observations; no clinical decision or threshold."""
from collections import Counter
from copy import deepcopy

from cardioguard.comparison_contract import (
    BLOCKED_OUTCOMES, OUTCOMES, ClaimComparison, coverage_explanation, explain_claim,
    observation_for, reason_explanation, validate_evidence_comparison,
)
from cardioguard.integration_contract import payload_hash
from cardioguard.report_ecg_integration import validate_integration_sources


def _reason_records(codes):
    return [dict(code=code, explanation=reason_explanation(code)) for code in codes]


def compare_evidence(integration_payload, report_payload, evidence_payload, *, integration_reference):
    """Require full Phase 4.2 source reconstruction before observing any claim.

    Original dictionaries are snapshotted and never modified. Source references
    identify caller-provided content, not authenticated patient relationships.
    """
    integration_payload, report_payload, evidence_payload = deepcopy((integration_payload, report_payload, evidence_payload))
    source = validate_integration_sources(integration_payload, report_payload, evidence_payload)
    claims = []
    for index, claim in enumerate(source.claims):
        observation = observation_for(claim)
        claims.append(ClaimComparison(source_claim_pointer="/claims/" + str(index), source_claim=claim,
            candidate_evidence_observation=observation, outcomes=[observation] + BLOCKED_OUTCOMES,
            comparison_eligibility="comparison_ineligible", review_required=True, automatic_comparison_allowed=False,
            restrictions=_reason_records(claim.abstention_reasons), review_observations=_reason_records(claim.review_reasons),
            explanation=explain_claim(claim), clinical_verdict=None, not_a_clinical_verdict=True))
    counts = Counter(o for c in claims for o in c.outcomes)
    data = dict(contract_type="cardioguard.evidence_comparison", schema_version="1.0", policy_version="phase43-engineering-1.0",
        source_integration=dict(reference=integration_reference, canonical_sha256=payload_hash(integration_payload),
            integration_id=source.integration_id, schema_version=source.schema_version, policy_version=source.policy_version),
        report_payload=source.association.report_payload.model_dump(mode="json"),
        evidence_payload=source.association.evidence_payload.model_dump(mode="json"), association_sha256=source.association_sha256,
        report=source.report.model_dump(mode="json"), evidence=source.evidence.model_dump(mode="json"),
        patient_identity=source.association.patient_identity.model_dump(mode="json"),
        acquisition_identity=source.association.acquisition_identity.model_dump(mode="json"),
        record_relationship=source.record_relationship, temporal_compatibility=source.temporal_compatibility,
        is_synthetic=source.is_synthetic, inherited_root_blockers=source.abstention_reasons,
        root_restrictions=_reason_records(source.abstention_reasons), claims=[c.model_dump(mode="json") for c in claims],
        report_coverage=dict(status="claims_present" if claims else "no_claims_provided", omitted_clinical_findings_assessed=False,
            explanation=coverage_explanation(bool(claims))),
        dataset_reference=dict(status="unavailable", reason="independently_established_report_acquisition_association_unavailable", annotation_observation=None),
        overall_outcomes=list(BLOCKED_OUTCOMES), outcome_counts={o: counts[o] for o in OUTCOMES},
        comparison_eligibility="comparison_ineligible", review_required=True, automatic_clinical_comparisons=0,
        clinical_verdict=None, not_a_clinical_verdict=True)
    return validate_evidence_comparison(dict(data, comparison_id="comparison1:" + payload_hash(data)))


def validate_comparison_sources(payload, integration_payload, report_payload, evidence_payload):
    """Check source IDs/hashes, every copied value, explanations and current policy."""
    record = validate_evidence_comparison(payload)
    expected = compare_evidence(integration_payload, report_payload, evidence_payload,
                                integration_reference=record.source_integration.reference)
    if record.model_dump(mode="json") != expected.model_dump(mode="json"):
        raise ValueError("Comparison differs from validated sources or engineering policy")
    return record
