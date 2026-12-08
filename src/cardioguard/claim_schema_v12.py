"""Explicit v1.2 temporal/mention extension; the v1.1 contract stays frozen."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cardioguard.claim_schema import ReportClaim as ClaimV11, ReportClaims as ReportV11


class ContextCue(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["temporal", "negation", "uncertainty", "heading"]
    original_text: str = Field(min_length=1)
    source_start: int = Field(ge=0)
    source_end: int = Field(gt=0)


class ReportClaim(ClaimV11):
    schema_version: Literal["1.2"] = "1.2"
    temporal_context: Literal["historical", "current", "unspecified", "uncertain"] = "unspecified"
    mention_start: int | None = Field(default=None, ge=0)
    mention_end: int | None = Field(default=None, gt=0)
    context_cues: list[ContextCue] = Field(default_factory=list)

    @model_validator(mode="after")
    def valid_mention(self):
        if (self.mention_start is None) != (self.mention_end is None):
            raise ValueError("Mention offsets must be provided together")
        if self.mention_start is not None and not (self.source_start <= self.mention_start < self.mention_end <= self.source_end):
            raise ValueError("Mention must lie inside the exact source phrase")
        return self


class ReportClaims(ReportV11):
    schema_version: Literal["1.2"] = "1.2"
    parser_version: Literal["rules-0.2.0", "v1.1-upgrade"] = "rules-0.2.0"
    source_parser_version: Literal["rules-0.1.0"] | None = None
    claims: list[ReportClaim]

    @model_validator(mode="after")
    def context_provenance(self):
        if self.parser_version == "v1.1-upgrade" and self.source_parser_version != "rules-0.1.0":
            raise ValueError("Migration must retain its original parser version")
        if self.parser_version == "rules-0.2.0" and self.source_parser_version is not None:
            raise ValueError("Fresh parsing must not claim migration provenance")
        for claim in self.claims:
            if self.parser_version == "rules-0.2.0" and claim.mention_start is None:
                raise ValueError("Advanced extraction requires mention offsets")
            for cue in claim.context_cues:
                if not (0 <= cue.source_start < cue.source_end <= len(self.original_report)) or self.original_report[cue.source_start:cue.source_end] != cue.original_text:
                    raise ValueError("Context cue must recover exact original report text")
        return self


def upgrade_v11(report: ReportV11) -> ReportClaims:
    """Structural upgrade only; time remains unassessed and no text is reparsed."""
    if not isinstance(report, ReportV11) or report.schema_version != "1.1":
        raise TypeError("Expected an original v1.1 report")
    claims = [ReportClaim(**dict(c.model_dump(), schema_version="1.2", temporal_context="uncertain")) for c in report.claims]
    return ReportClaims(report_id=report.report_id, original_report=report.original_report,
        parser_version="v1.1-upgrade", source_parser_version=report.parser_version, claims=claims)
