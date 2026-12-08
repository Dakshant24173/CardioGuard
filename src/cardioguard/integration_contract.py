"""Structural integration contract: vocabulary candidates, never clinical verdicts."""
import hashlib
import json
from typing import Literal

from pydantic import Field, model_validator

from cardioguard.claim_schema_v12 import ContextCue
from cardioguard.ecg_evidence import (
    ARTIFACT_HASHES, CanonicalFinding, EvidenceContract, FileReference, RecordingTime, SHA256,
    TARGETS, Text,
)


def canonical_json(payload):
    """Canonical application JSON; hashes dictionaries, not original file bytes."""
    return json.dumps(payload, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def payload_hash(payload):
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


class PayloadReference(EvidenceContract):
    reference: Text
    canonical_sha256: SHA256


class IdentityAssertion(EvidenceContract):
    status: Literal["unavailable", "unverified", "source_attested"]
    namespace: Text | None
    report_identity: Text | None
    ecg_identity: Text | None
    source: FileReference | None
    reason: Text

    @model_validator(mode="after")
    def explicit_identity(self):
        if self.status == "unavailable" and any(x is not None for x in [self.namespace, self.report_identity, self.ecg_identity, self.source]):
            raise ValueError("Unavailable relationship identity requires null metadata")
        if self.report_identity is not None and self.ecg_identity is not None and self.report_identity != self.ecg_identity:
            raise ValueError("Conflicting relationship identities; no implicit crosswalk")
        if self.status == "source_attested" and any(x is None for x in [self.namespace, self.report_identity, self.ecg_identity, self.source]):
            raise ValueError("Source attestation requires explicit same-namespace IDs and provenance")
        return self


class ExplicitAssociation(EvidenceContract):
    association_id: Text
    origin: Literal["caller_asserted", "synthetic_example"]
    report_id: Text
    evidence_id: Text
    ecg_record_id: Text
    report_payload: PayloadReference
    evidence_payload: PayloadReference
    association_source: FileReference
    patient_identity: IdentityAssertion
    acquisition_identity: IdentityAssertion

    @model_validator(mode="after")
    def distinct_source_references(self):
        if self.report_payload.reference == self.evidence_payload.reference:
            raise ValueError("Ambiguous shared payload reference; use distinct explicit identifiers or pointers")
        return self


class ReportDescriptor(EvidenceContract):
    report_id: Text
    source_schema_version: Literal["1.1", "1.2"]
    source_parser_version: Literal["rules-0.1.0", "rules-0.2.0", "v1.1-upgrade"]
    effective_schema_version: Literal["1.1", "1.2"]
    effective_parser_version: Literal["rules-0.1.0", "rules-0.2.0", "v1.1-upgrade"]
    original_migration_parser: Literal["rules-0.1.0"] | None
    explicit_migration_performed: bool
    effective_payload_sha256: SHA256


class EvidenceDescriptor(EvidenceContract):
    evidence_id: Text
    ecg_record_id: Text
    schema_version: Literal["1.0"]
    evidence_origin: Literal["saved_inference", "synthetic_example", "input_state"]
    model_weights: FileReference
    original_scaler: FileReference
    original_encoder: FileReference
    model_pointer: Literal["/model"]
    preprocessing_pointer: Literal["/preprocessing"]
    preprocessing_sha256: SHA256 | None
    inference_source_report: FileReference | None
    input_validation: Literal["valid", "invalid", "unsupported", "unavailable"]
    output_status: Literal["available", "unavailable"]
    signal_quality: Literal["unassessed"]
    calibration: Literal["unassessed"]
    clinical_diagnostic_validity: Literal["unassessed"]
    evidence_temporal_applicability: Literal["unassessed"]
    recording_time: RecordingTime

    @model_validator(mode="after")
    def unchanged_evidence_provenance(self):
        if (self.model_weights.sha256, self.original_scaler.sha256, self.original_encoder.sha256) != tuple(ARTIFACT_HASHES.values()):
            raise ValueError("Changed model artifact provenance")
        available = self.output_status == "available"
        if available and self.input_validation != "valid":
            raise ValueError("Nonvalid input cannot supply output")
        if available != (self.preprocessing_sha256 is not None) or available != (self.inference_source_report is not None):
            raise ValueError("Output status and inference/preprocessing provenance disagree")
        return self


class VocabularyCandidate(EvidenceContract):
    model_class: Literal["AFIB", "SBRAD", "SR", "STACH"]
    class_index: int
    canonical_finding: CanonicalFinding
    target_pointer: Text
    raw_probability: float | None = Field(ge=0, le=1)
    status: Literal["vocabulary_match_score_available", "vocabulary_match_score_unavailable"]
    score_semantics: Literal["uncalibrated_model_score"]

    @model_validator(mode="after")
    def exact_vocabulary(self):
        if (self.class_index, self.canonical_finding) != TARGETS[self.model_class]:
            raise ValueError("Incorrect exact target mapping")
        if self.target_pointer != "/approved_targets/" + str(list(TARGETS).index(self.model_class)):
            raise ValueError("Incorrect original target pointer")
        if (self.raw_probability is None) != (self.status == "vocabulary_match_score_unavailable"):
            raise ValueError("Missing score cannot be treated as available or negative")
        return self


class ClaimIntegration(EvidenceContract):
    claim_id: Text
    original_text: Text
    source_start: int = Field(ge=0)
    source_end: int = Field(gt=0)
    mention_start: int | None = Field(ge=0)
    mention_end: int | None = Field(gt=0)
    context_cues: list[ContextCue]
    finding: CanonicalFinding | None
    normalization_status: Literal["normalized", "partially_normalized", "unrecognized"]
    polarity: Literal["positive", "negative", "unknown"]
    certainty: Literal["definite", "possible", "uncertain"]
    temporal_context: Literal["historical", "current", "unspecified", "uncertain"] | None
    temporal_metadata: Literal["not_represented_v11", "reported_v12", "unassessed_migration"]
    severity: Text | None
    location: Text | None
    rate_or_qualifier: Text | None
    lead_localization: list[Text] | None
    candidate: VocabularyCandidate | None
    eligibility: Literal["ineligible", "unsupported", "unavailable"]
    automatic_comparison_allowed: Literal[False]
    review_required: Literal[True]
    review_reasons: list[Text] = Field(min_length=1)
    abstention_reasons: list[Text] = Field(min_length=1)
    temporal_compatibility: Literal["unassessed"]

    @model_validator(mode="after")
    def blocked_comparison(self):
        if self.source_end <= self.source_start or self.source_end - self.source_start != len(self.original_text):
            raise ValueError("Invalid source span")
        if (self.mention_start is None) != (self.mention_end is None):
            raise ValueError("Mention offsets must be supplied together")
        if self.mention_start is not None and not self.source_start <= self.mention_start < self.mention_end <= self.source_end:
            raise ValueError("Mention must lie within its original claim span")
        if self.temporal_metadata == "not_represented_v11" and (self.temporal_context is not None or self.mention_start is not None or self.mention_end is not None or self.context_cues):
            raise ValueError("Do not invent v1.1 temporal/mention/context fields")
        if self.temporal_metadata == "unassessed_migration" and self.temporal_context != "uncertain":
            raise ValueError("Migration cannot assess time")
        if self.temporal_metadata == "reported_v12" and self.temporal_context is None:
            raise ValueError("v1.2 time metadata cannot be discarded")
        if "parser_review_required" not in self.review_reasons:
            raise ValueError("Default conservative parser review cannot be bypassed")
        if self.candidate is None:
            if self.finding is not None or self.eligibility != "unsupported":
                raise ValueError("Only unsupported findings can have no candidate")
        elif self.candidate.canonical_finding != self.finding:
            raise ValueError("Candidate cannot reinterpret the finding")
        elif self.eligibility != ("unavailable" if self.candidate.raw_probability is None else "ineligible"):
            raise ValueError("Candidate availability and eligibility conflict")
        return self


BASE_ABSTENTION = {
    "parser_review_required", "caller_association_not_authenticated",
    "signal_quality_unassessed", "calibration_unassessed", "clinical_validity_unassessed",
    "temporal_applicability_unassessed",
}


class ReportECGIntegration(EvidenceContract):
    contract_type: Literal["cardioguard.report_ecg_integration"]
    schema_version: Literal["1.0"]
    policy_version: Literal["phase42-conservative-1.0"]
    integration_id: Text
    association: ExplicitAssociation
    association_sha256: SHA256
    report: ReportDescriptor
    evidence: EvidenceDescriptor
    is_synthetic: bool
    payload_identity: Literal["matched_explicit_hashes_and_ids"]
    record_relationship: Literal["caller_asserted_unverified"]
    temporal_compatibility: Literal["unassessed"]
    claims: list[ClaimIntegration]
    overall_status: Literal["integrated_abstaining", "no_claims_abstaining"]
    automatic_comparison_allowed: Literal[False]
    review_required: Literal[True]
    abstention_reasons: list[Text] = Field(min_length=1)

    @model_validator(mode="after")
    def consistent_record(self):
        a, r, e = self.association, self.report, self.evidence
        if (a.report_id, a.evidence_id, a.ecg_record_id) != (r.report_id, e.evidence_id, e.ecg_record_id):
            raise ValueError("Integration identity differs from association")
        if r.source_schema_version == "1.1" and r.source_parser_version != "rules-0.1.0":
            raise ValueError("Invalid original parser/schema pairing")
        if r.source_schema_version == "1.2" and r.source_parser_version not in ("rules-0.2.0", "v1.1-upgrade"):
            raise ValueError("Invalid original parser/schema pairing")
        if r.explicit_migration_performed:
            if (r.source_schema_version, r.effective_schema_version, r.effective_parser_version, r.original_migration_parser) != ("1.1", "1.2", "v1.1-upgrade", "rules-0.1.0"):
                raise ValueError("Inconsistent explicit migration metadata")
        elif (r.source_schema_version, r.source_parser_version, a.report_payload.canonical_sha256) != (r.effective_schema_version, r.effective_parser_version, r.effective_payload_sha256):
            raise ValueError("No-migration integration must retain original version/parser/hash")
        if (r.effective_parser_version == "v1.1-upgrade") != (r.original_migration_parser == "rules-0.1.0"):
            raise ValueError("Migration source parser metadata is inconsistent")
        if self.association_sha256 != payload_hash(a.model_dump(mode="json")):
            raise ValueError("Association content hash differs")
        if self.is_synthetic != (a.origin == "synthetic_example") or (e.evidence_origin == "synthetic_example" and not self.is_synthetic):
            raise ValueError("Synthetic evidence cannot masquerade as a real association")
        if len({c.claim_id for c in self.claims}) != len(self.claims):
            raise ValueError("Ambiguous duplicate claim identity")
        if self.overall_status != ("integrated_abstaining" if self.claims else "no_claims_abstaining"):
            raise ValueError("Incorrect overall integration status")
        if not BASE_ABSTENTION.issubset(self.abstention_reasons):
            raise ValueError("Mandatory abstention prerequisites cannot be removed")
        for claim in self.claims:
            if not set(self.abstention_reasons).issubset(claim.abstention_reasons):
                raise ValueError("Claim cannot bypass overall abstention")
            if claim.candidate is not None and (claim.candidate.raw_probability is not None) != (e.output_status == "available"):
                raise ValueError("Candidate disagrees with ECG output availability")
            if (r.effective_schema_version == "1.1") != (claim.temporal_metadata == "not_represented_v11"):
                raise ValueError("Claim metadata differs from report schema version")
            if (r.effective_parser_version == "v1.1-upgrade") != (claim.temporal_metadata == "unassessed_migration"):
                raise ValueError("Claim migration metadata differs from producer")
        data = self.model_dump(mode="json", exclude={"integration_id"})
        if self.integration_id != "integration1:" + payload_hash(data):
            raise ValueError("Integration content hash differs")
        return self


def validate_report_ecg_integration(payload):
    """Validate internal consistency; use source validation to bind actual inputs."""
    return ReportECGIntegration.model_validate(payload)


def serialize_integration(record):
    validated = validate_report_ecg_integration(record.model_dump(mode="json"))
    return json.dumps(validated.model_dump(mode="json"), sort_keys=True, ensure_ascii=True, allow_nan=False, indent=2)
