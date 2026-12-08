# Phase 4.2 — ReportECGIntegration contract 1.0

Date: 2026-11-08. Family **cardioguard.report_ecg_integration**, version **1.0**, policy **phase42-conservative-1.0**. This contract records independently validated input snapshots, an explicit caller association, exact vocabulary candidates and mandatory review/abstention. It does not determine whether a report is clinically true, supported or contradicted.

## Interfaces and independent validation

```python
from cardioguard.report_ecg_integration import (
    integrate_report_ecg, validate_integration_sources,
)
from cardioguard.integration_contract import serialize_integration

record = integrate_report_ecg(report_payload, evidence_payload, caller_association)
# Optional explicit migration, only for an original v1.1 report:
# record = integrate_report_ecg(report_payload, evidence_payload,
#                               caller_association, migrate_v11=True)
validate_integration_sources(record.model_dump(mode="json"), report_payload, evidence_payload)
stable_json = serialize_integration(record)
```

`integrate_report_ecg` snapshots caller inputs, independently invokes existing `validate_report_claims` and `validate_ecg_evidence`, then checks the explicit association. Both validators run even if one fails. `IntegrationInputError.errors` identifies report/evidence contract failures; no partial integration record is returned. Missing/unsupported versions, inconsistent nested metadata, malformed source offsets, missing output classes or contradictory evidence fail without repair.

The integration imports neither the NLP parser nor an ECG execution runtime. It does not reparse text, run the model, change normalization, complement scores, infer identity/time or introduce thresholds. The separate synthetic reproduction script uses the unchanged parser to construct fictional inputs; explicit adversarial fixture overrides are declared and are not purported parser accuracy annotations.

## Machine-readable and semantic validation

[integration_contract.py](../src/cardioguard/integration_contract.py) defines strict Pydantic models; [JSON Schema](../artifacts/phase42/integration.schema.json) exports Draft 2020-12 structural rules. Extra fields and nonfinite values are forbidden. `validate_report_ecg_integration` additionally checks internal cross-field/hash invariants. **Use `validate_integration_sources` with both original payloads to bind actual source content and reproduce the policy decisions.** A generic JSON Schema check or self-computed content digest is not source authentication. No external JSON Schema validator dependency was added or claimed executed.

Integration serialization uses sorted keys, ASCII JSON escapes and no NaN/Infinity. `integration_id` is `integration1:` plus SHA-256 over the normalized integration object excluding that ID. Any change to the source hashes, association, claims, policy or readiness changes the content ID. This is deterministic integrity, not a signature; an attacker who recomputes a digest still fails source-bound validation if values differ from supplied source payloads.

## Explicit caller association

The caller must supply one `ExplicitAssociation`. There is no default join or discovery operation.

| Field | Required meaning |
|---|---|
| association_id | Nonempty caller trace identifier. |
| origin | caller_asserted or synthetic_example. Synthetic evidence requires synthetic_example; all generated examples are explicitly fictional. |
| report_id | Exact supplied ReportClaims.report_id. |
| evidence_id | Exact supplied ECGEvidence.evidence_id. |
| ecg_record_id | Exact supplied ECGEvidence.record.ecg_id. This is not inferred from a filename or patient. |
| report_payload / evidence_payload | Distinct explicit source references and canonical_sha256 hashes of the exact original decoded dictionaries. |
| association_source | Caller declaration source path/reference and SHA-256. Syntax is validated; this module does not retrieve/authenticate an external declaration. |
| patient_identity | Status, namespace, report_identity, ecg_identity, source and reason for the separate patient relationship. |
| acquisition_identity | The same explicit fields for an acquisition/event relationship. An acquisition ID is not guessed from an ECG record ID. |

`patient_identity` and `acquisition_identity` use these states:

- **unavailable:** no relationship identity metadata is established; namespace, both IDs and source are null.
- **unverified:** incomplete or unverified caller identity information; never a verified patient/acquisition match.
- **source_attested:** the caller supplies both exact equal IDs in one declared namespace and a source reference/hash. This is a caller attestation, **not independent verification or authenticated provenance**. Both relationships still block automatic comparison.

Conflicting explicit IDs, absent fields for an attestation, ambiguous lists of associations, shared ambiguous report/evidence references and stale/mismatched payload hashes are rejected. When the ECG payload itself contains a patient ID, a conflicting explicit caller ECG patient ID is rejected. ReportClaims has no patient/acquisition identifier: no such ID is inferred from report text. Null evidence metadata is not filled from context, directories or the separate Phase 4.1 metadata audit.

## Five distinct identity/applicability concepts

| Concept | What this phase establishes |
|---|---|
| Payload identity | Exact caller-referenced report/evidence IDs and canonical source hashes match the supplied snapshots. |
| Record identity | The caller's explicit ECG record ID matches the evidence's record ID. The relationship remains caller_asserted_unverified; no clinical association is authenticated. |
| Patient identity | A separate unavailable/unverified/caller-attested relationship, not implied by matching payload or record IDs. |
| Acquisition identity | A separate unavailable/unverified/caller-attested episode/event relationship, not implied by the patient or record ID. |
| Temporal compatibility | Always unassessed in this policy; none of the above establishes report-to-record temporal alignment. |

Canonical hashes use UTF-8 encoding of sorted, compact, ASCII-escaped JSON without NaN. They cover the original dictionaries, including which optional fields were omitted; they do not hash pretty-print whitespace or original file bytes, and do not normalize original report text/Unicode. A separate source file's byte hash, when needed, is a caller provenance responsibility. References can be paths, URIs or explicit container pointers; their existence, authority and access are not inferred by this pure integration layer.

## Integration record fields

| Field | Meaning |
|---|---|
| contract_type / schema_version / policy_version | Explicit integration family, version and conservative policy. Neither source family is replaced. |
| integration_id | Deterministic content identity for this integration result. |
| association / association_sha256 | Exact validated caller association and its canonical content hash. No guessed association is added. |
| report | Original report ID/schema/parser; effective schema/parser; original migration parser when applicable; explicit migration flag; effective payload hash. |
| evidence | Evidence/record IDs, schema/origin, pinned weight/scaler/encoder references, model/preprocessing JSON pointers, original preprocessing hash and inference report reference, separately preserved input/output/quality/calibration/clinical/time states and recording metadata. |
| is_synthetic | Marks a fictitious integration association; does not imply that an existing cached ECG was acquired synthetically. |
| payload_identity | matched_explicit_hashes_and_ids means snapshot identity, not authenticity or clinical association. |
| record_relationship | caller_asserted_unverified, even for supplemental source attestations. |
| temporal_compatibility | unassessed. |
| claims | One record per original/effective claim, preserving IDs, literal wording/spans, nullable finding, normalization, polarity, certainty, temporal/mention/cue metadata and raw attributes. Repetitions remain separate. |
| claims[].candidate | Exact approved target code/index/canonical finding, source JSON pointer and original uncalibrated raw score or explicit score-unavailable state. Unsupported findings have no candidate. |
| claims[].eligibility | ineligible, unsupported or unavailable, defined below. No eligible path exists under the present unassessed ECG contract. |
| review_required / review_reasons | Required review at claim/root level; specific visible risks accompany the default parser gate. |
| automatic_comparison_allowed | Always false. |
| abstention_reasons | Required machine-readable blockers; root blockers are retained on every claim. |
| overall_status | integrated_abstaining for a nonempty accepted report; no_claims_abstaining for an empty accepted report. Invalid inputs/associations raise errors instead of producing a record. |

The integration does not embed either entire original payload or the full 71-score vector. Original payload references/hashes and source pointers retain traceability; claim snapshots and individual candidate scores are copied only as required for integration. The original report/evidence dictionaries and all historical artifacts remain unchanged. Source-bound validation checks these copies against the inputs.

## Version behavior and explicit migration

Original v1.1 stays v1.1 unless `migrate_v11=True` is explicitly supplied. Its integration temporal context is null/not_represented_v11, never current or a fabricated v1.2 field. Mention offsets stay null. Existing source optional attributes can validate to null in the integration without being inserted into the original payload.

Explicit migration invokes the existing structural `upgrade_v11`, preserves source hashes/fields, records source version/parser and effective v1.2/v1.1-upgrade provenance, and hashes the derived payload separately. Time remains uncertain/unassessed, and mention metadata remains unavailable. No wording is reparsed. Already migrated v1.2 input is recognized by its original parser metadata and remains unassessed; asking to migrate a v1.2 input again is rejected. A migrated producer claiming assessed current/historical time is rejected by the integration rather than silently corrected. No downgrade or temporal-field removal is performed.

## Exact vocabulary candidates and eligibility

Only these exact input normalized findings produce candidates:

| Finding | Original class/index | Source target pointer |
|---|---|---|
| atrial_fibrillation | AFIB / 4 | /approved_targets/0 |
| sinus_bradycardia | SBRAD / 59 | /approved_targets/1 |
| sinus_rhythm | SR / 61 | /approved_targets/2 |
| sinus_tachycardia | STACH / 62 | /approved_targets/3 |

No fuzzy or text-to-target normalization is added. Generic tachycardia/bradycardia, irregular rhythm, ST/T and unknown findings remain null/unsupported. Existing validators reject invented canonical values. Other exp0 codes do not extend this scope. Positive and negative claims both retain the same raw presence score; negative claims never receive 1-score. A candidate means vocabulary correspondence only.

- **unsupported:** claim finding is null/outside approved canonical scope; candidate=null. If output is also missing, root readiness/reasons retain that fact; unsupported is the per-claim precedence.
- **unavailable:** an approved vocabulary target exists, but its raw score is null because model output is unavailable. It is a metadata-only candidate, not negative evidence.
- **ineligible:** an exact target score is available, but mandatory comparison prerequisites are unmet. It remains review-required and blocked.

Truncated/contradictory available output is rejected by the evidence validator; no missing score is filled with zero. Low, middle and high scores produce the same eligibility policy. No cutoff, ambiguity band, confidence, positive/negative prediction or verification verdict field exists.

## Conservative parser review gate

Every claim receives **parser_review_required**, including definite, fully normalized, current-worded claims. No unrestricted parser safety or independently validated automated review detector exists. Additional descriptive reasons include:

| Reason code | Trigger |
|---|---|
| linguistic_uncertainty / unknown_polarity | Non-definite certainty or unknown polarity. |
| incomplete_normalization / unsupported_finding | Partial/unrecognized normalization or null finding. |
| temporal_metadata_not_represented_v11 / migrated_time_unassessed | Absent v1.1 representation or unassessed migration. |
| claim_time_unspecified / claim_time_uncertain / historical_claim_requires_period_evidence | Temporal context cannot authorize a current comparison. |
| repeated_finding_or_assertion | Repeated canonical finding, or repeated literal unknown assertion. |
| opposing_polarities_for_same_finding | Opposing claim enums for the same canonical item; a potential textual conflict, not an adjudicated clinical contradiction. |
| overlapping_claim_spans / inherited_context_requires_review / mention_metadata_unavailable | Shared source scope, context cues or absent mention anchors require interpretation/review. |
| ambiguous_negation_or_scope | Identifiable multiple negation cues, nested scope or absence/lack/denial wording. |
| report_metatext_or_unknown_status | Identifiable mention/draft/report/denial/status-unknown wording. |
| attributes_outside_model_scope | Location, severity, rate qualifiers or lead tokens are not verified by these scores. |

These are broad, unvalidated review indicators with false positives/negatives. Repetitions/opposing assertions can describe different times; they are not merged or resolved. Synonyms, implicit scope, sarcasm, long-range cues and entirely missed findings can escape specific indicators. An empty parsed report is not evidence of no clinical finding. The unconditional review gate prevents absence of an indicator from authorizing automatic comparison; it does not detect or repair every parser error. Phase 3.3 gold/results and both parsers remain unchanged.

## Temporal and ECG readiness abstention

Mandatory root blockers are parser_review_required, caller_association_not_authenticated, signal_quality_unassessed, calibration_unassessed, clinical_validity_unassessed and temporal_applicability_unassessed. Patient/acquisition unavailable/unverified/caller-attested-unverified states add their own reasons. Unknown/unreliable recording time, invalid/unsupported/unavailable input and unavailable model output remain distinct reasons. Every claim retains all root blockers plus its own review reasons.

Actual Phase 4.1 timestamps/intervals remain unknown/null. The integration copies this metadata without inferring dates from ECG IDs, files, folders or inference completion. Source-attested synthetic timestamps retain their synthetic flag and still cannot establish report time or claim/episode alignment. ReportClaims lacks an authenticated report-reference-time/episode interval, and no validated temporal window policy exists. Historical, unspecified, uncertain and migrated time is never changed to current; even a current enum does not establish alignment.

Input validity does not become signal quality. Quality, calibration, clinical diagnostic validity and temporal applicability remain separately unassessed. Thus no accepted record or score can make automatic clinical comparison eligible in this contract/policy. Any future positive eligibility path requires separately justified prerequisites and a versioned policy change, not dropping blockers or trusting a definite enum.

See [integration report and repeat commands](phase4_2_integration_report.md) and [Phase 4 handover](phase4_handover.md). Stop after Phase 4.2; clinical verdicts, harm and application work remain unimplemented.
