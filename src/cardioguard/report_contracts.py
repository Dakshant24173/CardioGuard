"""Version-aware claim payload validation only; no evidence consumer/verifier."""
from cardioguard.claim_schema import ReportClaims as ReportV11
from cardioguard.claim_schema_v12 import ReportClaims as ReportV12


class UnsupportedSchemaVersion(ValueError):
    pass


def validate_report_claims(payload):
    """Require explicit producer versions and preserve nulls/unknowns verbatim."""
    if not isinstance(payload,dict):raise TypeError("Expected a serialized report object")
    version=payload.get("schema_version")
    if version not in ("1.1","1.2"):
        raise UnsupportedSchemaVersion("Supported claim schema versions are exactly 1.1 and 1.2")
    required={"schema_version","parser_version","report_id","original_report","claims"}
    if required-payload.keys():raise ValueError("Missing explicit report contract fields: "+str(sorted(required-payload.keys())))
    if not isinstance(payload["claims"],list):raise TypeError("claims must be a list")
    core={"schema_version","claim_id","original_text","finding","polarity","certainty","source_start","source_end","normalization_status"}
    if version=="1.2":core|={"temporal_context","mention_start","mention_end","context_cues"}
    for claim in payload["claims"]:
        if not isinstance(claim,dict):raise TypeError("Claims must be serialized objects")
        if claim.get("schema_version")!=version:raise ValueError("Nested claim schema version differs or is missing")
        if core-claim.keys():raise ValueError("Missing explicit claim contract fields: "+str(sorted(core-claim.keys())))
    return (ReportV11 if version=="1.1" else ReportV12).model_validate(payload)
