# Phase 4.3 — EvidenceComparison contract 1.0

Date: 2026-11-08. Family **cardioguard.evidence_comparison**, schema **1.0**, policy **phase43-engineering-1.0**. This contract exposes exact vocabulary/score observations, inherited restrictions and deterministic explanations. **It never supplies a clinical verdict.** Clinical comparison stays ineligible, review-required and indeterminate for every current record.

## Public interface and source validation

```python
from cardioguard.evidence_comparison import compare_evidence, validate_comparison_sources
from cardioguard.comparison_contract import serialize_comparison

record = compare_evidence(
    integration_payload, original_report_payload, original_evidence_payload,
    integration_reference="caller-provided-source-reference",
)
validate_comparison_sources(
    record.model_dump(mode="json"), integration_payload,
    original_report_payload, original_evidence_payload,
)
stable_json = serialize_comparison(record)
```

All three input dictionaries are snapshotted and remain unchanged. Before observing any claim, `compare_evidence` invokes the unchanged Phase 4.2 `validate_integration_sources`. That validates the integration and reconstructs it from both independently validated original contracts, explicit association, hashes, version/migration metadata and policy. A merely self-hashed integration is insufficient. Missing association/source, altered mappings/scores/IDs/offsets/blockers or unsupported versions are rejected without a partial comparison or silent repair.

`validate_evidence_comparison` checks the new internal structure, content ID, states/counts, inherited reasons and deterministic explanation text. **Use `validate_comparison_sources` for actual source binding**: it reconstructs the entire comparison against all original inputs and rejects changes even after an attacker recomputes a result's digest. Reference syntax and matching content hashes do not authenticate a caller or a patient relationship; no external source is fetched by this module.

[comparison.schema.json](../artifacts/phase43/comparison.schema.json) exports Draft 2020-12 structural constraints. Cross-field/content/source rules additionally require the Python validators; a generic JSON Schema check alone is insufficient. No external JSON Schema dependency was installed or claimed executed. Historical report, evidence and integration schemas remain unchanged.

## Field definitions

| Field | Meaning |
|---|---|
| contract_type / schema_version / policy_version | Explicit family/version and engineering policy; unknown versions are rejected. |
| comparison_id | comparison1: plus SHA-256 of the normalized comparison object excluding comparison_id. Deterministic integrity, not authentication. |
| source_integration | Caller-provided trace reference, exact canonical payload hash, original integration ID, schema 1.0 and phase42-conservative-1.0 policy. |
| report_payload / evidence_payload / association_sha256 | Unchanged original source references/hashes and explicit association hash inherited from Phase 4.2. |
| report | Original/effective report ID/schema/parser, migration provenance and effective payload hash. V1.1 is not reparsed or implicitly migrated. |
| evidence | Evidence/ECG identity, original model/scaler/encoder references, model/preprocessing pointers/hash, inference source report and separately unassessed readiness/time metadata. |
| patient_identity / acquisition_identity / record_relationship | Existing caller assertions, retained separately; the relationship remains caller_asserted_unverified. |
| temporal_compatibility | unassessed. No unknown/historical/unspecified/migrated context becomes current or aligned. |
| is_synthetic | Original integration synthetic-association marker. Synthetic evidence cannot lose it. |
| inherited_root_blockers / root_restrictions | Exact root blocker codes, each accompanied by deterministic human-readable explanation. |
| claims[].source_claim_pointer | Exact /claims/N pointer into the source integration, preserving order and repeated claims. |
| claims[].source_claim | Entire unchanged Phase 4.2 claim snapshot: literal text, IDs/offsets/mentions/cues, finding, normalization, polarity, certainty/time, raw attributes, target candidate, original eligibility/review/abstention. This is not a clinical truth label. |
| claims[].candidate_evidence_observation | observed, unavailable or unsupported engineering observation, defined below. Target/class/index/source pointer and unchanged raw_probability are under source_claim.candidate. |
| claims[].outcomes | All simultaneous observation/ineligibility/review/indeterminate states; no simplistic replacement label. |
| claims[].restrictions / review_observations | Every inherited abstention/review code in its original order, with deterministic explanations. Potential linguistic discrepancies remain review observations, not adjudicated contradictions. |
| claims[].explanation | Template output derived solely from that structured claim, target and observation, with explicit limits and abstention. |
| report_coverage | claims_present or no_claims_provided; omitted_clinical_findings_assessed=false. Unmentioned or unextracted findings are not invented as omissions/negatives. |
| dataset_reference | Explicit unavailable state and null annotation_observation. No guessed annotation join is implemented. |
| overall_outcomes / outcome_counts | Root blocked states and per-claim counts for all six engineering outcomes. Counts overlap and are not clinical rates. |
| comparison_eligibility / review_required | comparison_ineligible and true, at root and claim level. |
| automatic_clinical_comparisons | Always zero; per-claim automatic_comparison_allowed is false. |
| clinical_verdict / not_a_clinical_verdict | Verdict must be null, and explicit nonclinical marker true, at root and claim level. Any supported/contradicted/uncertain verdict value is rejected. |

Original full report/evidence payloads and the full 71-score vector are not duplicated in the comparison. Source references/hashes, model/preprocessing lineage and necessary claim/target snapshots retain traceability. The comparison does not rewrite source artifacts. Serialization revalidates, sorts keys and rejects nonfinite numbers. Source payload hashes retain the project's existing compact sorted ASCII-escaped JSON convention; they are not hashes of original pretty-printed file bytes.

## Exact mapping and original scores

| Canonical finding | Model class | Zero-based index | Source target pointer |
|---|---|---:|---|
| atrial_fibrillation | AFIB | 4 | /approved_targets/0 |
| sinus_bradycardia | SBRAD | 59 | /approved_targets/1 |
| sinus_rhythm | SR | 61 | /approved_targets/2 |
| sinus_tachycardia | STACH | 62 | /approved_targets/3 |

These are the only mappings. They are inherited from the fully source-validated integration, not inferred from report words, filenames or the other 67 model labels. Generic tachycardia/bradycardia, irregular rhythm, unknown/ST/T and broader normality remain unsupported. Severity/localization/lead/rate wording stays in source metadata and review restrictions, with no waveform interpretation added.

Available candidate values are the original uncalibrated multilabel sigmoid crop-maximum class-presence scores. They are not probabilities of report correctness, clinical confidence or diagnoses. Positive and negative claims retain the same raw score: a negative AFIB assertion with score 0.82 still has 0.82, never 0.18. No complement, threshold, confidence conversion or magnitude-based support/contradiction exists. Null is distinguished from 0.0; malformed available output with a missing score is rejected rather than imputed.

## Engineering outcomes coexist

| Outcome | Exact meaning |
|---|---|
| candidate_evidence_observed | An approved vocabulary candidate has a non-null original model score. No clinical confirmation follows. |
| candidate_evidence_unavailable | An approved vocabulary item exists but model output is unavailable; raw score remains null. No negative finding follows. |
| unsupported_claim | No approved canonical candidate exists; no fuzzy mapping or absent-finding claim is manufactured. |
| comparison_ineligible | Mandatory clinical comparison prerequisites are unmet. Applies even when a raw score is available. |
| review_required | Inherited parser/identity/evidence restrictions require review, including for definite claims. |
| indeterminate | Clinical support/contradiction is not determined. This is an engineering state, not an uncertain clinical verification verdict. |

Each claim has exactly one observation outcome followed by all three blocked outcomes. The original Phase 4.2 eligibility (ineligible / unavailable / unsupported) is retained separately. Root overall outcomes contain all three blocked states even for an empty report. Every outcome count is a per-claim occurrence count; the sum is four times the number of claims, not a set of mutually exclusive categories or an accuracy measure.

## Restrictions and review observations

All Phase 4.2 blockers are inherited without removal. The mandatory root set includes unauthenticated caller association, parser review and unassessed quality, calibration, clinical diagnostic validity and temporal applicability. Patient/acquisition unavailable/unverified/caller-attested-unverified states are separately retained; caller attestation is not independent authentication. Missing/unreliable recording time, unavailable/invalid/unsupported input, unavailable model output and empty parsed reports remain explicit where present.

The framework renders every inherited code in human-readable language. Unknown inherited reason codes have a conservative fallback that retains the code and requires review; they never silently disappear. It exposes existing repeated/opposing assertions, uncertainty, unknown polarity, nested-scope/metatext flags, context/offset limitations and unsupported attributes. These are inherited unvalidated review indicators, not a new clinical contradiction detector. Repeated claims are not merged, opposing polarities are not resolved, and different times/contexts may explain them. All original semantics survive unchanged.

Signal format validity does not imply signal quality. Source-attested synthetic dates remain marked synthetic and do not authenticate a report-reference time or establish temporal compatibility. V1.1 absent time remains null; migrated time remains uncertain/unassessed; historical, unspecified and uncertain contexts never become current. High/low scores and definite/current NLP enums cannot remove a blocker or enable an automatic clinical comparison.

## Deterministic explanation

`explain_claim` uses only the structured source snapshot. It quotes the literal claim, states original polarity/certainty/time, identifies the exact target/index and available unchanged raw score or explicit unavailability/unsupported status, explains uncalibrated score semantics and states review/ineligibility/indeterminacy. Separate per-reason explanation lists expose every restriction in full. No LLM, medical-correctness judgment or external service participates.

The validator regenerates explanations and rejects substituted clinical claims or altered text, even with a recomputed content digest. Full source-bound validation additionally rejects a coherently rehashed but fabricated score/label/time observation. Deterministic explanations establish traceability to supplied data, not clinical reliability of the supplied data.

## Missing claims and optional dataset observations

An empty claim list produces no fabricated observations, zero per-claim counts, a no_claims_provided coverage record and root abstention. A high model score for an unmentioned finding does not establish a missing clinical claim. For nonempty reports, unextracted/omitted findings remain unassessed without an independent appropriate reference.

Existing PTB-XL metadata/data access expose ECG/patient IDs, SCP annotations, paths and folds. They do not authenticate a synthetic/caller-unverified report/acquisition association. Therefore optional dataset-reference support remains unavailable: no metadata join, reference-label comparison, test-fold evaluation or annotation-derived verdict is performed. A separately authenticated appropriate association would be needed; dataset annotations would still remain distinct from model scores and independent clinical adjudication.

See the [results, preservation evidence and exact commands](phase4_3_comparison_report.md). **Stop after Phase 4.3.**
