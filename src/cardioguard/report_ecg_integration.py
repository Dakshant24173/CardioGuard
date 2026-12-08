"""Independent validation and conservative vocabulary association, no verifier."""
from copy import deepcopy
import re

from cardioguard.claim_schema_v12 import upgrade_v11
from cardioguard.ecg_evidence import TARGETS, validate_ecg_evidence
from cardioguard.integration_contract import (
    BASE_ABSTENTION, ClaimIntegration, EvidenceDescriptor, ExplicitAssociation,
    ReportDescriptor, VocabularyCandidate, payload_hash, validate_report_ecg_integration,
)
from cardioguard.report_contracts import validate_report_claims


class IntegrationInputError(ValueError):
    """Each source contract is checked independently, including on dual failure."""

    def __init__(self, errors):
        self.errors = errors
        super().__init__("Invalid integration inputs: " + ", ".join(sorted(errors)))


def _validate_sources(report_payload, evidence_payload):
    errors, validated = {}, {}
    for name, payload, validator in [("report", report_payload, validate_report_claims),
                                     ("evidence", evidence_payload, validate_ecg_evidence)]:
        try:
            validated[name] = validator(deepcopy(payload))
        except (ValueError, TypeError) as exc:
            errors[name] = str(exc)
    if errors:
        raise IntegrationInputError(errors)
    return validated["report"], validated["evidence"]


def _review_reasons(claim, report, repeated, opposed, overlaps):
    reasons = {"parser_review_required"}  # No unrestricted parser safety established.
    if claim.certainty != "definite": reasons.add("linguistic_uncertainty")
    if claim.polarity == "unknown": reasons.add("unknown_polarity")
    if claim.normalization_status != "normalized": reasons.add("incomplete_normalization")
    if claim.finding is None: reasons.add("unsupported_finding")
    if report.schema_version == "1.1": reasons.add("temporal_metadata_not_represented_v11")
    elif report.parser_version == "v1.1-upgrade": reasons.add("migrated_time_unassessed")
    elif claim.temporal_context in ("unspecified", "uncertain"): reasons.add("claim_time_" + claim.temporal_context)
    if report.schema_version == "1.2" and claim.temporal_context == "historical": reasons.add("historical_claim_requires_period_evidence")
    if claim.claim_id in repeated: reasons.add("repeated_finding_or_assertion")
    if claim.claim_id in opposed: reasons.add("opposing_polarities_for_same_finding")
    if claim.claim_id in overlaps: reasons.add("overlapping_claim_spans")
    cues = getattr(claim, "context_cues", [])
    if cues: reasons.add("inherited_context_requires_review")
    if getattr(claim, "mention_start", None) is None: reasons.add("mention_metadata_unavailable")
    text = " ".join([claim.original_text] + [cue.original_text for cue in cues]).casefold()
    negative_cues = re.findall(r"\b(?:no|not|without|absence|lack|denial|neither|cannot)\b", text)
    if len(negative_cues) > 1 or re.search(r"\bnot\s+(?:true|necessarily)\b|\b(?:absence|lack|denial)\b", text):
        reasons.add("ambiguous_negation_or_scope")
    if re.search(r"\b(?:mentioned|draft|report|denial)\b|\bstatus\s+unknown\b", text):
        reasons.add("report_metatext_or_unknown_status")
    if any(value is not None for value in [claim.severity, claim.location, claim.rate_or_qualifier, claim.lead_localization]):
        reasons.add("attributes_outside_model_scope")
    return sorted(reasons)


def integrate_report_ecg(report_payload, evidence_payload, association_payload, *, migrate_v11=False):
    """Bind caller-identified snapshots; preserve originals and always abstain.

    No temporal alignment, patient inference, score cutoff or clinical comparison
    is performed. Source attestation is a caller declaration, not authentication.
    """
    report_payload, evidence_payload, association_payload = deepcopy((report_payload, evidence_payload, association_payload))
    original_report, evidence = _validate_sources(report_payload, evidence_payload)
    if type(migrate_v11) is not bool:
        raise TypeError("Migration must be an explicit boolean")
    association = ExplicitAssociation.model_validate(deepcopy(association_payload))
    if (association.report_id, association.evidence_id, association.ecg_record_id) != (original_report.report_id, evidence.evidence_id, evidence.record.ecg_id):
        raise ValueError("Explicit association report/evidence/ECG identity mismatch")
    if association.report_payload.canonical_sha256 != payload_hash(report_payload) or association.evidence_payload.canonical_sha256 != payload_hash(evidence_payload):
        raise ValueError("Explicit association source payload hash mismatch")
    patient = association.patient_identity.ecg_identity
    if patient is not None and evidence.record.patient_id is not None and patient != evidence.record.patient_id:
        raise ValueError("Caller patient identity conflicts with explicit ECG metadata")
    if evidence.evidence_origin == "synthetic_example" and association.origin != "synthetic_example":
        raise ValueError("Synthetic evidence requires an explicitly synthetic association")
    if migrate_v11 and original_report.schema_version != "1.1":
        raise ValueError("Explicit v1.1 migration requires an original v1.1 payload")
    report = validate_report_claims(upgrade_v11(original_report).model_dump()) if migrate_v11 else original_report
    global_reasons = set(BASE_ABSTENTION)
    for kind in ["patient", "acquisition"]:
        status = getattr(association, kind + "_identity").status
        global_reasons.add(kind + "_identity_" + ("caller_attested_unverified" if status == "source_attested" else status))
    if evidence.recording_time.status != "available":
        global_reasons.add("recording_time_" + evidence.recording_time.status)
    else:
        global_reasons.add("recording_time_does_not_establish_claim_alignment")
    if evidence.input_validation.status != "valid": global_reasons.add("input_" + evidence.input_validation.status)
    if evidence.output_status == "unavailable": global_reasons.add("model_output_unavailable")
    if not report.claims: global_reasons.add("no_claims_extracted")
    global_reasons = sorted(global_reasons)
    groups = {}
    for claim in report.claims:
        key = ("finding", claim.finding) if claim.finding is not None else ("text", claim.original_text.casefold().strip())
        groups.setdefault(key, []).append(claim)
    repeated, opposed = set(), set()
    for claims in groups.values():
        if len(claims) > 1: repeated.update(c.claim_id for c in claims)
        if {c.polarity for c in claims} >= {"positive", "negative"}: opposed.update(c.claim_id for c in claims)
    overlaps = {c.claim_id for c in report.claims if any(c.claim_id != other.claim_id and c.source_start < other.source_end and other.source_start < c.source_end for other in report.claims)}
    target_by_finding = {t.canonical_finding: t for t in evidence.approved_targets}
    claims = []
    for claim in report.claims:
        target = target_by_finding.get(claim.finding)
        candidate = None
        if target is not None:
            candidate = VocabularyCandidate(model_class=target.model_class, class_index=target.class_index,
                canonical_finding=target.canonical_finding,
                target_pointer="/approved_targets/" + str(list(TARGETS).index(target.model_class)),
                raw_probability=target.raw_probability,
                status="vocabulary_match_score_unavailable" if target.raw_probability is None else "vocabulary_match_score_available",
                score_semantics="uncalibrated_model_score")
        review = _review_reasons(claim, report, repeated, opposed, overlaps)
        temporal_metadata = "not_represented_v11" if report.schema_version == "1.1" else "unassessed_migration" if report.parser_version == "v1.1-upgrade" else "reported_v12"
        claims.append(ClaimIntegration(claim_id=claim.claim_id, original_text=claim.original_text,
            source_start=claim.source_start, source_end=claim.source_end,
            mention_start=getattr(claim, "mention_start", None), mention_end=getattr(claim, "mention_end", None),
            context_cues=getattr(claim, "context_cues", []), finding=claim.finding,
            normalization_status=claim.normalization_status, polarity=claim.polarity, certainty=claim.certainty,
            temporal_context=getattr(claim, "temporal_context", None), temporal_metadata=temporal_metadata,
            severity=claim.severity, location=claim.location, rate_or_qualifier=claim.rate_or_qualifier,
            lead_localization=claim.lead_localization, candidate=candidate,
            eligibility="unsupported" if candidate is None else "unavailable" if target.raw_probability is None else "ineligible",
            automatic_comparison_allowed=False, review_required=True, review_reasons=review,
            abstention_reasons=sorted(set(global_reasons) | set(review)), temporal_compatibility="unassessed"))
    report_descriptor = ReportDescriptor(report_id=original_report.report_id,
        source_schema_version=original_report.schema_version, source_parser_version=original_report.parser_version,
        effective_schema_version=report.schema_version, effective_parser_version=report.parser_version,
        original_migration_parser=getattr(report, "source_parser_version", None), explicit_migration_performed=migrate_v11,
        effective_payload_sha256=payload_hash(report.model_dump(mode="json")) if migrate_v11 else payload_hash(report_payload))
    evidence_descriptor = EvidenceDescriptor(evidence_id=evidence.evidence_id, ecg_record_id=evidence.record.ecg_id,
        schema_version=evidence.schema_version, evidence_origin=evidence.evidence_origin,
        model_weights=evidence.model.weights, original_scaler=evidence.model.scaler, original_encoder=evidence.model.encoder,
        model_pointer="/model", preprocessing_pointer="/preprocessing",
        preprocessing_sha256=payload_hash(evidence_payload["preprocessing"]) if evidence.preprocessing is not None else None,
        inference_source_report=evidence.inference.source_report if evidence.inference is not None else None,
        input_validation=evidence.input_validation.status, output_status=evidence.output_status,
        signal_quality=evidence.signal_quality.status, calibration=evidence.calibration.status,
        clinical_diagnostic_validity=evidence.clinical_diagnostic_validity.status,
        evidence_temporal_applicability=evidence.temporal_applicability.status, recording_time=evidence.recording_time)
    data = dict(contract_type="cardioguard.report_ecg_integration", schema_version="1.0", policy_version="phase42-conservative-1.0",
        association=association.model_dump(mode="json"), association_sha256=payload_hash(association.model_dump(mode="json")),
        report=report_descriptor.model_dump(mode="json"), evidence=evidence_descriptor.model_dump(mode="json"),
        is_synthetic=association.origin == "synthetic_example", payload_identity="matched_explicit_hashes_and_ids",
        record_relationship="caller_asserted_unverified", temporal_compatibility="unassessed",
        claims=[c.model_dump(mode="json") for c in claims], overall_status="integrated_abstaining" if claims else "no_claims_abstaining",
        automatic_comparison_allowed=False, review_required=True, abstention_reasons=global_reasons)
    return validate_report_ecg_integration(dict(data, integration_id="integration1:" + payload_hash(data)))


def validate_integration_sources(payload, report_payload, evidence_payload):
    """Bind a serialized integration to the original immutable source snapshots."""
    record = validate_report_ecg_integration(payload)
    expected = integrate_report_ecg(report_payload, evidence_payload, record.association.model_dump(mode="json"),
                                   migrate_v11=record.report.explicit_migration_performed)
    if record.model_dump(mode="json") != expected.model_dump(mode="json"):
        raise ValueError("Integration differs from source contracts or current policy")
    return record
