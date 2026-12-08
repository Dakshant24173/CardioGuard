# Phase 3.1 — ReportClaims schema 1.1

Date: 2026-11-08. This contract describes **what the report text says**. It contains no clinical correctness score, waveform evidence, verification verdict or harm score.

Implementation: [claim_schema.py](../src/cardioguard/claim_schema.py). Machine-readable [JSON Schema](../artifacts/phase31/report_claims.schema.json). Three [synthetic examples](../artifacts/phase31/synthetic_claim_examples.json) retain complete reports and parsed objects.

## Versioning and compatibility

The existing Phase 1 [schemas.py](../src/cardioguard/schemas.py) is unchanged. Its Claim/ReportClaims 1.0 contracts remain available and existing tests still exercise them. The new ReportClaim and ReportClaims classes extend those legacy classes with the same identifying/text fields and version **1.1**. The new parser imports the extended types from cardioguard.claim_schema.

Version 1.0 cannot represent a nullable finding, unknown polarity or source offsets. Version-aware consumers must accept the 1.1 schema explicitly; a strict 1.0 consumer will reject its new version/fields. No lossy automatic downgrade or conversion of unknowns into negatives exists. The existing lead_localization field is retained for compatibility; location is the new exact-wording field. ECGInput, Finding, ECGFindings and Verification contracts are untouched.

## Report fields

| Field | Type | Meaning |
|---|---|---|
| schema_version | literal `1.1` | Serialized contract version |
| parser_version | literal `rules-0.1.0` | Baseline rule implementation |
| report_id | nonempty string | Caller-supplied ID, or `report_` plus SHA-256 of the exact UTF-8 report |
| original_report | string | Entire original report, including whitespace and punctuation |
| claims | list of ReportClaim | Source-ordered extractions; empty for an empty/whitespace-only report |

## Claim fields

| Field | Type | Meaning |
|---|---|---|
| schema_version | literal `1.1` | Claim contract version |
| claim_id | nonempty string | Parser generates `claim_<ordinal:04d>_<start>_<end>` |
| original_text | nonempty string | Exact contiguous slice of original_report |
| finding | four-name enum or null | Identified canonical text finding; null when outside vocabulary or unidentified |
| polarity | positive / negative / unknown | Assertion, explicit negation, or unresolved assertion direction |
| certainty | definite / possible / uncertain | Wording of the assertion, not probability of clinical correctness |
| severity | string or null | Original matched severity wording, without a clinical grade |
| location | string or null | Original lead/anatomical wording, without localization verification |
| lead_localization | list of strings or null | Legacy field; only explicitly mentioned lead tokens, preserving case |
| rate_or_qualifier | string or null | Original rate/response/temporal/descriptive wording; no inferred rate category |
| source_start | integer >=0 | Start offset in original_report |
| source_end | integer > source_start | End-exclusive offset in original_report |
| normalization_status | normalized / partially_normalized / unrecognized | Linguistic extraction coverage |

Canonical finding names are **only** sinus_rhythm, atrial_fibrillation, sinus_tachycardia and sinus_bradycardia. Generic tachycardia/bradycardia, irregular rhythm, normal ECG, ST/T abnormalities and other diagnoses do not add enum values.

All absent optional attributes serialize as null. Absence of a report mention creates no claim and no negative finding. An unrecognized phrase can still have an explicit negative or possible cue; an uninterpretable unhedged phrase uses unknown/uncertain.

## Offset and identity rules

Offsets count **Python Unicode code points**, zero-based, with an exclusive end. They are not UTF-8 byte positions or JavaScript UTF-16 indices. Every claim must satisfy `original_report[source_start:source_end] == original_text`. A report retains all original whitespace even when a claim's surrounding whitespace is trimmed.

Shared-scope clauses may create overlapping, identical source spans. For example, `No AF or sinus tachycardia.` emits two claims, each retaining the entire phrase and its original negation cue. The ordinal keeps their IDs distinct. A later edit or parser-version change may change IDs; stability is guaranteed for repeated parsing of the same exact input with the same parser version.

Severity, location and rate_or_qualifier values must occur literally inside original_text. When several expressions belong to one field, the parser retains the contiguous source substring spanning them. Lead ranges remain literal: V1–V3 is not expanded into a newly asserted V2 mention. Attributes are restricted to nearby coordination items rather than copied to another finding.

The Pydantic validators reject duplicate IDs, out-of-range/wrong-text spans, reverse source order, unsupported canonical names, invented attribute text, incompatible status/finding combinations and extra fields. Unknown polarity requires uncertain certainty. JSON Schema describes the structural contract; Python model validation is also required for cross-field source-slice equality and ordering constraints.

## Interpretation of normalization status

- **normalized:** a four-vocabulary finding and assertion direction are identifiable, with no detected unresolved residual wording.
- **partially_normalized:** a finding or surface attributes are identifiable but broader/ambiguous/unsupported meaning remains. Finding can be null. Normal ECG, generic rate, ST/T wording and unknown assertion direction use this path when their surface structure is recognized.
- **unrecognized:** canonical meaning and supported surface attributes are unidentified. The exact phrase remains available; no diagnosis is guessed.

None of these statuses means supported, contradicted, clinically true or model-verifiable. Even a normalized rhythm claim can have modifiers that require separately scoped future handling.

## Example API

```python
from cardioguard.report_parser import parse_report

parsed = parse_report("Sinus rhythm. Possible AF.", report_id="synthetic-1")
assert parsed.schema_version == "1.1"
assert parsed.claims[0].finding == "sinus_rhythm"
assert parsed.claims[1].certainty == "possible"
payload = parsed.model_dump(mode="json")
```

Non-string reports/IDs are rejected rather than coerced. Invalid Unicode and unsupported control characters are rejected explicitly. Empty text is valid and remains preserved. No patient reports, external clinical dataset or ECG probabilities are required by this interface.
