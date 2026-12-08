# Phase 4.1 — ECG evidence contract 1.0

Date: 2026-11-08. Contract family **cardioguard.ecg_evidence**, schema version **1.0**. This is a new, separate contract; it does not replace legacy ECGInput/ECGFindings 1.0 or ReportClaims 1.1/1.2. It represents uncalibrated model scores and provenance, not clinical findings or verification outcomes.

## Authoritative representation and validation

[ecg_evidence.py](../src/cardioguard/ecg_evidence.py) defines strict Pydantic models with extra fields forbidden and nonfinite numbers rejected. All metadata fields are explicit, including nullable fields; missing metadata cannot acquire an invented default. [Generated JSON Schema](../artifacts/phase41/ecg_evidence.schema.json) uses Draft 2020-12 and describes structural constraints. Cross-field rules for class order, matching duplicate scores, availability, provenance and temporal intervals additionally require `validate_ecg_evidence`; the schema's comment states this explicitly. A generic JSON Schema check alone does not establish full contract consistency.

```python
from cardioguard.ecg_evidence import validate_ecg_evidence, serialize_ecg_evidence
evidence = validate_ecg_evidence(decoded_payload)
stable_json = serialize_ecg_evidence(evidence)
```

Validation performs no inference, waveform processing, report parsing or evidence alignment. Serialization revalidates objects and uses sorted JSON keys without NaN/Infinity. Evidence IDs from the adapter contain ECG ID and saved-report SHA-256; they identify source output, not clinical identity or wall-clock time. They are not hashes of the entire evidence payload. Full serialized output hashes are recorded separately in the audit.

## Field definitions

| Field | Meaning and constraints |
|---|---|
| contract_type / schema_version | Required explicit family/version. Reject unsupported versions; never infer from other fields. |
| evidence_id / evidence_origin | Source-derived ID and saved_inference, synthetic_example or input_state. Fictitious examples are clearly marked; they are not model executions. |
| record | ECG ID, dataset/release/path, nullable patient/fold, input-file references/hashes and metadata hash. The saved inference JSON lacks patient/fold; the adapter retains nulls. |
| model | Exact exp0 / fastai_xresnet1d101 / official commit / 71 outputs; weight, original scaler and encoder references with pinned hashes. Artifact identity is separate from clinical validity. |
| signal | Sample/lead counts, Hz, duration in seconds, physical units per lead, exact lead order, dtype and reported missing/nonfinite counts. Fields can be null for unavailable input. |
| input_validation | valid, invalid, unsupported or unavailable; basis and explicit rejection reasons. Adapter validity means the checks recorded in the historical report, not a newly assessed waveform. |
| output_status / output_unavailable_reason | available requires all original scores, valid input and complete preprocessing/inference provenance. unavailable requires a reason, an empty score array, null target scores and no preprocessing/inference assertion. |
| scores | All 71 ordered class-index/code/raw_probability entries. raw_probability is a finite [0,1] uncalibrated multilabel sigmoid crop-maximum score. Only the four approved classes have canonical_finding; the other 67 retain code/score with canonical_finding=null. |
| approved_targets | Four explicit references, in AFIB/SBRAD/SR/STACH order. Index, canonical mapping and raw score must agree exactly with the original score vector. Null scores are required when output is unavailable; null is never zero. |
| preprocessing | Entire saved preprocessing object: input metadata, original scaler normalization, cast order, exact crop boundaries/layout and aggregation; no new processing is performed. |
| inference | Saved report reference/hash, three frozen implementation references/hashes, original Python/package versions, eval/no_grad/strict-loading flags, exact aggregation and uncalibrated score semantics. model_execution_in_adapter=false. The saved report retains crop logits/probabilities and fuller original diagnostics. |
| recording_time | Explicit unknown, unreliable or available time status, raw source value/reference/field, usable timestamp and optional interval. Unknown values remain null. See temporal rules below. |
| signal_quality | unassessed with reason. This contract/adapter has no quality assessment or quality-pass state. Future assessed quality needs its own evidence and contract extension. |
| temporal_applicability | unassessed; recording metadata alone does not align any report claim. |
| calibration | unassessed; no clinical confidence, validated cutoff or score-to-diagnosis transformation exists. |
| clinical_diagnostic_validity | unassessed; ten-record numerical parity does not supply diagnostic validation. |
| limitations | Required, nonduplicated machine-readable limitations: numerical_reproduction_only, uncalibrated_scores, signal_quality_unassessed, temporal_applicability_unassessed, clinical_validity_unassessed, four_finding_scope_only, short_recording, no_verification_verdict. |

The four exact mappings are AFIB index 4 → atrial_fibrillation; SBRAD 59 → sinus_bradycardia; SR 61 → sinus_rhythm; STACH 62 → sinus_tachycardia. No other canonical finding is accepted. Unsupported ST/T/lead/severity content is not enabled merely because exp0 has other output codes.

## Status semantics and contradictions

- **valid input:** recorded format/finite-value checks satisfy the audited input contract. It says nothing about interpretability, lead placement or diagnosis.
- **invalid input:** known malformed/nonfinite/missing values or inconsistent waveform content. Record the failure, emit no scores.
- **unsupported input:** an identified unsupported configuration, such as 500 Hz, different leads or units. No silent resampling/reordering/conversion; emit no scores.
- **unavailable input/output:** not obtained or not executed. Preserve null target scores, never negative findings.
- **unassessed:** the relevant assessment was not performed. Quality, calibration, temporal applicability and diagnostic validity remain separate, explicit unassessed dimensions.
- **uncertain:** a descriptive future interpretation/abstention concern, not a clinical verification state implemented here. The synthetic middle-score/unreliable-time case illustrates unassessed evidence; 0.5 has no adopted decision meaning.

Available output cannot accompany invalid/unsupported/unavailable input, missing outputs, altered classes, mismatching target scores, wrong artifact/runtime identity or missing source provenance. An unavailable record cannot retain old scores or pretend preprocessing/inference happened. A schema-valid record of invalid input is distinct from an invalid/contradictory payload, which must be rejected.

Raw probabilities are not named confidence, predictions or clinical certainty. Low scores do not prove absence; multilabel scores need not sum to one. Per-class maxima may originate from different crops, so the vector does not establish a simultaneous rhythm state, episode duration or onset. No score complement, argmax, softmax or threshold is introduced.

## Minimal adapter and source trust

[evidence_adapter.py](../src/cardioguard/evidence_adapter.py) accepts saved JSON bytes, an expected trusted SHA-256, a source reference, the pinned bundle and implementation references. It checks exact source-byte identity, successful saved execution, artifacts/classes/shapes, crop-max consistency, target-score equality and recorded input/preprocessing consistency. It copies scores directly and validates the resulting contract. It never imports torch/FastAI/sklearn/WFDB or executes the old inference implementation.

The [offline audit](../scripts/audit_ecg_evidence.py) supplies hashes from existing Phase 2 ledgers, rehashes artifacts/source/input files and inspects encoder literal opcodes without executing pickle. Hash declarations and source attestation are not signatures or authentication. A caller must establish trust in its expected hash/ledger and verify source-score correspondence through the adapter; arbitrary JSON validation alone cannot prove that claimed bytes or clinical events exist.

All 11 already saved reports are adapted: the ten Phase 2.5 records plus ECG 1's older smoke-test report. This preserves 781 saved numbers; it does not expand the 710-comparison parity experiment, run additional ECGs or evaluate accuracy. All seven crop rows remain accessible through the original report reference. Existing Phase 2 files are never rewritten.

## Recording time and temporal compatibility requirements

Dataset recording_date strings exist, but their timezone and acquisition-clock assurance are not established in this repository. All 11 inspected 100 Hz headers have no base-date/time fields. Saved inference JSON has no recording time, patient ID or fold. The audit records the separate metadata observations, but the adapter does not silently join them: usable time and interval remain unknown/null. File modification times, ECG IDs, inference completion times and audit dates must never substitute for acquisition time.

Ten seconds of sample duration is known independently of a wall-clock start. It does not justify manufacturing an interval. An unreliable raw date can be retained with a source reference and raw_value; timestamp/interval stay null and assurance stays unassessed. A structurally available time requires explicit source_attested assurance, provenance, an offset-aware ISO timestamp and, if supplied, both positive interval boundaries starting at that timestamp and matching signal duration. Only fictitious tests exercise this available-time branch. No actual recording is promoted to reliable time, and schema attestation is not authenticated clock validation.

Future integration must apply these requirements, without assuming a match here:

| Report interface/time | Future requirement |
|---|---|
| v1.1 | No temporal field. Require explicit migration/assessment or review; never infer current. |
| Explicit v1.1 → v1.2 migration | Preserve uncertain/unassessed time and source parser provenance; structural migration assesses no tense or episode. |
| v1.2 historical | Identify the asserted period and genuinely relevant recording evidence. A current ten-second ECG cannot contradict arbitrary past episodes. |
| v1.2 current | Establish report reference time, recording identity/time/interval and the finding's temporal applicability independently; the word current alone does not align a record. |
| v1.2 unspecified | Do not assume current. Require clarification/additional provenance or abstain. |
| v1.2 uncertain | Retain uncertainty; do not replace with current or historical automatically. |
| Unknown/unreliable recording time | No invented interval or temporal compatibility. Preserve missingness and require review/additional evidence. |

## Future abstention/review requirements — no implemented verifier

| Trigger | Required future handling |
|---|---|
| Outside the four approved findings, or unmatched vocabulary | Unsupported evidence; no diagnosis normalization or supported/contradicted decision from other model codes. Generic tachycardia is not sinus tachycardia. |
| Required class/score missing | Reject inconsistent available payload; represent unavailable output without imputing a negative. |
| Malformed/nonfinite waveform | Invalid input, no score-based clinical finding; preserve the rejection reason. |
| Unsupported Hz/leads/units | Unsupported input, no silent repair or reuse of incompatible scores. |
| Quality unassessed or external evidence indicates poor quality | Require a separately validated quality/review policy; format validity must not substitute for quality. Poor-quality evidence cannot be treated as usable by a definite NLP label. |
| Uncalibrated scores | No automatic presence/absence decision; calibration/clinical validity and acceptable operating criteria need separate patient-aware validation. |
| Ambiguous score or proximity to a future cutoff | Separately specify/evaluate abstention and ambiguity handling; no cutoff or band is approved here. |
| Missing time, historical/current mismatch, unspecified/uncertain/migrated time | Preserve unknown temporal applicability, require appropriate provenance/review; no arbitrary historical inference from a short trace. |
| Linguistic uncertainty, contradiction or suspected parser error | Retain original spans and uncertainty, require validated review/abstention; a definite enum cannot override missing or uncertain ECG evidence. |

Do not equate no output, null finding, low probability or unknown time with negative evidence. No report claim is compared with ECG evidence in this phase. No supported/contradicted/uncertain clinical verification verdict, harm score, recommendation or application exists.

See the [audit and exact reproduction commands](phase4_1_ecg_evidence_audit.md) and [Phase 4 handover](phase4_handover.md). Stop after Phase 4.1.
