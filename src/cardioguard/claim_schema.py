"""ReportClaims v1.1: traceable linguistic claims, extending frozen v1 contracts."""
from typing import Literal

from pydantic import ConfigDict, Field, model_validator

from cardioguard.schemas import Claim as LegacyClaim, ReportClaims as LegacyReportClaims

NormalizedFinding = Literal["sinus_rhythm", "atrial_fibrillation", "sinus_tachycardia", "sinus_bradycardia"]


class ReportClaim(LegacyClaim):
    """One textual assertion; attributes never mean waveform verification."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    schema_version: Literal["1.1"] = "1.1"
    finding: NormalizedFinding | None = None
    polarity: Literal["positive", "negative", "unknown"] = "unknown"
    certainty: Literal["definite", "possible", "uncertain"] = "uncertain"
    original_text: str = Field(min_length=1)
    location: str | None = None
    rate_or_qualifier: str | None = None
    source_start: int = Field(ge=0)
    source_end: int = Field(gt=0)
    normalization_status: Literal["normalized", "partially_normalized", "unrecognized"]

    @model_validator(mode="after")
    def consistent_claim(self):
        if not self.claim_id.strip() or not self.original_text.strip():
            raise ValueError("Claim ID and original phrase must be nonempty")
        if self.source_end <= self.source_start:
            raise ValueError("Claim span must have positive length")
        if self.normalization_status == "normalized" and (self.finding is None or self.polarity == "unknown"):
            raise ValueError("Fully normalized claims require an identified finding and polarity")
        if self.normalization_status == "unrecognized" and self.finding is not None:
            raise ValueError("An unrecognized phrase cannot assert a canonical finding")
        if self.polarity == "unknown" and self.certainty != "uncertain":
            raise ValueError("Unknown polarity must retain uncertainty")
        for value in [self.severity, self.location, self.rate_or_qualifier]:
            if value is not None and (not value.strip() or value not in self.original_text):
                raise ValueError("Attributes must preserve wording from the exact source phrase")
        if self.lead_localization is not None and any(not v or v not in self.original_text for v in self.lead_localization):
            raise ValueError("Legacy lead tokens must occur literally in the source phrase")
        return self


class ReportClaims(LegacyReportClaims):
    """Versioned extension; v1 remains available from cardioguard.schemas."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    schema_version: Literal["1.1"] = "1.1"
    parser_version: Literal["rules-0.1.0"] = "rules-0.1.0"
    claims: list[ReportClaim]

    @model_validator(mode="after")
    def traceable_report(self):
        if not self.report_id.strip():
            raise ValueError("Report ID must be nonempty")
        if len({claim.claim_id for claim in self.claims}) != len(self.claims):
            raise ValueError("Claim IDs must be unique within a report")
        previous = -1
        for claim in self.claims:
            if claim.source_end > len(self.original_report) or self.original_report[claim.source_start:claim.source_end] != claim.original_text:
                raise ValueError("Claim offsets must recover its exact original phrase")
            if claim.source_start < previous:
                raise ValueError("Claims must follow source order")
            previous = claim.source_start
        return self
