"""Version 1 contracts. Missing predictions remain unknown."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    schema_version: Literal["1.0"] = "1.0"
class ECGInput(Contract):
    record_id: str
    patient_id: str | None = None
    sampling_frequency: float = Field(gt=0)
    lead_names: list[str] = Field(min_length=12, max_length=12)
    signal_shape: tuple[int, int]
    signal_path: str
    @model_validator(mode="after")
    def dimensions(self):
        if self.signal_shape[0] <= 0 or self.signal_shape[1] != 12 or len(set(self.lead_names)) != 12:
            raise ValueError("Expected positive sample count and twelve distinct leads")
        return self
class Evidence(Contract):
    source: Literal["dataset_annotation", "ecg_model", "signal_measurement"]
    reference: str
class Finding(Contract):
    finding: str
    prediction: bool | None
    confidence: float | None = Field(default=None, ge=0, le=1)
    evidence: list[Evidence]
class ECGFindings(Contract):
    record_id: str
    model_name: str
    model_version: str
    original_output_reference: str
    findings: list[Finding]
class Claim(Contract):
    claim_id: str
    finding: str
    polarity: Literal["positive", "negative"]
    certainty: Literal["definite", "possible", "uncertain"]
    lead_localization: list[str] | None = None
    severity: str | None = None
    original_text: str
class ReportClaims(Contract):
    report_id: str
    original_report: str
    claims: list[Claim]
class Verification(Contract):
    claim_id: str
    verification_status: Literal["supported", "contradicted", "uncertain"]
    error_category: Literal["unsupported_finding", "missed_abnormality", "negation_error", "localization_error", "severity_mismatch", "internal_contradiction"] | None = None
    evidence: list[Evidence]
    confidence: float | None = Field(default=None, ge=0, le=1)
    reason: str
