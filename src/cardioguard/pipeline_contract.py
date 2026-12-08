"""Versioned orchestration status and trusted stage outputs, never clinical verdicts."""
import hashlib
import json
from typing import Literal

from pydantic import JsonValue, model_validator

from cardioguard.comparison_contract import EvidenceComparison, OUTCOMES
from cardioguard.ecg_evidence import EvidenceContract, SHA256, Text
from cardioguard.integration_contract import ReportECGIntegration, payload_hash
from cardioguard.report_contracts import validate_report_claims

STAGES = ["input_loading", "input_selection", "report_parsing", "report_validation", "evidence_validation",
          "integration", "integration_validation", "comparison", "comparison_validation", "finalization"]
StageName = Literal["input_loading", "input_selection", "report_parsing", "report_validation", "evidence_validation",
                    "integration", "integration_validation", "comparison", "comparison_validation", "finalization"]


class StageError(EvidenceContract):
    code: Literal["input_rejected", "input_unavailable", "execution_error"]
    error_type: Text
    message: Text


class StageResult(EvidenceContract):
    stage: StageName
    status: Literal["completed", "rejected", "unavailable", "abstained", "not_executed"]
    reason: Text
    error: StageError | None
    output_sha256: SHA256 | None

    @model_validator(mode="after")
    def transparent_failure(self):
        if (self.status in ("rejected", "unavailable")) != (self.error is not None):
            raise ValueError("Failed stages require explicit errors; other stages cannot hide an error")
        if self.status in ("rejected", "unavailable", "not_executed") and self.output_sha256 is not None:
            raise ValueError("Unexecuted/rejected stage cannot claim a validated output")
        return self


class InputTrace(EvidenceContract):
    name: Literal["report", "evidence", "association"]
    reference: str | None
    status: Literal["available", "unavailable"]
    hash_kind: Literal["canonical_json", "utf8_text", "file_bytes", "unavailable"]
    sha256: SHA256 | None
    note: Text

    @model_validator(mode="after")
    def explicit_missing_hash(self):
        if (self.sha256 is None) != (self.status == "unavailable"):
            raise ValueError("Missing input hash must remain explicitly unavailable")
        if (self.hash_kind == "unavailable") != (self.sha256 is None):
            raise ValueError("Hash kind must agree with hash availability")
        return self


class ExplanationReference(EvidenceContract):
    claim_id: Text
    pointer: Text
    text_sha256: SHA256


def explanation_references(comparison):
    return [dict(claim_id=c.source_claim.claim_id, pointer=f"/comparison/claims/{index}/explanation",
                 text_sha256=hashlib.sha256(c.explanation.encode("utf-8")).hexdigest())
            for index, c in enumerate(comparison.claims)]


def execution_summary(status, stages, count, outcomes):
    if status != "completed_abstaining":
        failures = "; ".join(f"{s.stage}: {s.status} ({s.error.error_type})" for s in stages if s.error is not None)
        return "Pipeline " + status + ". " + failures + ". No final claim counts or comparison result is published; no clinical verdict was generated."
    return (f"Processed {count} supplied claims: {outcomes['candidate_evidence_observed']} candidate scores observed, "
            f"{outcomes['candidate_evidence_unavailable']} unavailable and {outcomes['unsupported_claim']} unsupported. "
            f"All {outcomes['review_required']} claims require review and remain indeterminate/ineligible; automatic clinical comparisons: 0. "
            "Signal quality, calibration, clinical validity, temporal applicability and authenticated identity remain unassessed/unverified. "
            "An empty claim list does not establish absence of abnormalities. This is an engineering result, not a clinical verdict.")


class PipelineRun(EvidenceContract):
    contract_type: Literal["cardioguard.pipeline_run"]
    schema_version: Literal["1.0"]
    policy_version: Literal["phase44-orchestration-1.0"]
    run_id: Text
    request: dict[str, JsonValue]
    inputs: list[InputTrace]
    report_mode: Literal["structured", "raw_text", "invalid"]
    status: Literal["completed_abstaining", "rejected", "execution_error"]
    stages: list[StageResult]
    report_claims: dict[str, JsonValue] | None
    report_claims_sha256: SHA256 | None
    integration: ReportECGIntegration | None
    comparison: EvidenceComparison | None
    claim_count: int | None
    outcome_counts: dict[str, int] | None
    explanation_references: list[ExplanationReference]
    abstention_reasons: list[Text]
    is_synthetic: bool | None
    execution_summary: Text
    automatic_clinical_comparisons: Literal[0]
    clinical_verdict: Literal[None]
    not_a_clinical_verdict: Literal[True]

    @model_validator(mode="after")
    def faithful_pipeline(self):
        if [s.stage for s in self.stages] != STAGES or [i.name for i in self.inputs] != ["report", "evidence", "association"]:
            raise ValueError("Every pipeline stage/input must be explicit and ordered")
        stages = {s.stage: s for s in self.stages}
        inputs = {i.name: i for i in self.inputs}
        errors = [s.error for s in self.stages if s.error is not None]
        def dependent_stages_stop(stage, following):
            if stages[stage].status not in ("completed", "abstained") and any(stages[n].status != "not_executed" for n in following):
                raise ValueError("Dependent stages cannot continue after " + stage + " fails")
        dependent_stages_stop("input_loading", STAGES[1:])
        dependent_stages_stop("input_selection", STAGES[2:])
        if self.report_mode == "raw_text":
            dependent_stages_stop("report_parsing", ["report_validation"])
        if any(stages[n].status != "completed" for n in ["report_validation", "evidence_validation"]):
            if any(stages[n].status != "not_executed" for n in STAGES[5:]):
                raise ValueError("Integration requires both independent source validations")
        dependent_stages_stop("integration", STAGES[6:])
        dependent_stages_stop("integration_validation", STAGES[7:])
        dependent_stages_stop("comparison", STAGES[8:])
        dependent_stages_stop("comparison_validation", ["finalization"])
        if self.status == "completed_abstaining":
            expected = {name: "completed" for name in STAGES}
            expected["report_parsing"] = "not_executed" if self.report_mode == "structured" else "completed"
            expected["comparison"] = "abstained"
            if errors or self.report_mode == "invalid" or any(s.status != expected[s.stage] for s in self.stages):
                raise ValueError("A rejected/unexecuted required stage cannot be reported as success")
            if self.integration is None or self.comparison is None or self.report_claims is None:
                raise ValueError("Successful engineering run requires all trusted stage outputs")
        else:
            if not errors or self.comparison is not None or self.claim_count is not None or self.outcome_counts is not None or self.explanation_references:
                raise ValueError("Failed run cannot publish final counts, explanations or a partially successful comparison")
            expected = "execution_error" if any(e.code == "execution_error" for e in errors) else "rejected"
            if self.status != expected or stages["finalization"].status != "not_executed":
                raise ValueError("Failure classification/finalization is inconsistent")
        if self.report_claims is not None:
            validated_report = validate_report_claims(self.report_claims)
            if stages["report_validation"].status != "completed" or payload_hash(self.report_claims) != self.report_claims_sha256:
                raise ValueError("Report output must be validated and retain its content hash")
            if stages["report_validation"].output_sha256 != payload_hash(validated_report.model_dump(mode="json")):
                raise ValueError("Report validation stage output hash differs")
            if self.report_mode == "structured" and inputs["report"].sha256 != self.report_claims_sha256:
                raise ValueError("Structured report must not be reparsed or silently changed")
            if self.report_mode == "raw_text":
                text = self.report_claims["original_report"]
                if hashlib.sha256(text.encode("utf-8")).hexdigest() != inputs["report"].sha256:
                    raise ValueError("Raw report source text changed")
        elif self.report_claims_sha256 is not None:
            raise ValueError("Missing report cannot have a fabricated output hash")
        if self.integration is not None:
            if stages["integration_validation"].status != "completed" or self.report_claims is None:
                raise ValueError("Unvalidated integration output cannot be retained")
            a = self.integration.association
            if a.report_payload.canonical_sha256 != self.report_claims_sha256 or a.evidence_payload.canonical_sha256 != inputs["evidence"].sha256 or self.integration.association_sha256 != inputs["association"].sha256:
                raise ValueError("Integration source hashes differ from pipeline inputs")
            digest = payload_hash(self.integration.model_dump(mode="json"))
            if any(stages[n].output_sha256 != digest for n in ["integration", "integration_validation"]):
                raise ValueError("Integration stage hashes must identify the trusted output")
        if self.comparison is not None:
            if stages["comparison_validation"].status != "completed" or self.integration is None:
                raise ValueError("Unvalidated comparison cannot be retained")
            integration = self.integration.model_dump(mode="json")
            if self.comparison.source_integration.integration_id != self.integration.integration_id or self.comparison.source_integration.canonical_sha256 != payload_hash(integration):
                raise ValueError("Comparison must reference the exact source integration")
            if self.claim_count != len(self.comparison.claims) or self.outcome_counts != self.comparison.outcome_counts or set(self.outcome_counts) != set(OUTCOMES):
                raise ValueError("Final counts cannot reinterpret simultaneous comparison outcomes")
            if [r.model_dump() for r in self.explanation_references] != explanation_references(self.comparison):
                raise ValueError("Explanation references must recover unchanged comparison explanations")
            if self.abstention_reasons != self.comparison.inherited_root_blockers or self.is_synthetic != self.comparison.is_synthetic:
                raise ValueError("Comparison restrictions/origin cannot be removed")
            digest = payload_hash(self.comparison.model_dump(mode="json"))
            if any(stages[n].output_sha256 != digest for n in ["comparison", "comparison_validation"]):
                raise ValueError("Comparison stage hashes must identify the trusted output")
            projection = dict(claim_count=self.claim_count, outcome_counts=self.outcome_counts,
                              explanation_references=[r.model_dump() for r in self.explanation_references])
            if stages["finalization"].output_sha256 != payload_hash(projection):
                raise ValueError("Finalization must reference the exact unmodified projection")
        elif self.abstention_reasons != (self.integration.abstention_reasons if self.integration is not None else ["pipeline_required_stage_failed"]):
            raise ValueError("Failed run must retain applicable abstention or required-stage failure")
        if self.execution_summary != execution_summary(self.status, self.stages, self.claim_count, self.outcome_counts):
            raise ValueError("Readable summary differs from structured pipeline facts")
        if self.run_id != "pipeline1:" + payload_hash(self.model_dump(mode="json", exclude={"run_id"})):
            raise ValueError("Pipeline content ID differs")
        return self


def validate_pipeline_run(payload):
    """Internal consistency only; source validation additionally requires original inputs."""
    return PipelineRun.model_validate(payload)


def serialize_pipeline_run(record):
    validated = validate_pipeline_run(record.model_dump(mode="json"))
    return json.dumps(validated.model_dump(mode="json"), indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False)
