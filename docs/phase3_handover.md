# Phase 3 closure and prerequisites for Phase 4

Updated 2026-11-08. **Phase 3.3 complete; Phase 3 is closed as an engineering parsing/evaluation phase. Parser limitations remain material. Clinical findings and verification verdicts remain disabled. Stop before Phase 4.**

Read [Phase 3.3 protocol](phase3_3_evaluation_protocol.md), [evaluation/closure report](phase3_3_parser_evaluation_report.md), [consumer contract](report_claims_consumer_contract.md), [new frozen gold](../artifacts/phase33/annotated_reports.json), [initial/final results](../artifacts/phase33/evaluation_results.json), [classified errors](../artifacts/phase33/error_analysis.json) and [preservation summary](../artifacts/phase33/phase33_summary.json). All earlier reports and Phase 3.2 gold/results remain unchanged historical records.

## Delivered interface

```python
from cardioguard.report_parser import parse_report
legacy = parse_report("Sinus rhythm. Possible AF.", report_id="synthetic")
advanced = parse_report("History of AF. Now sinus rhythm.", schema_version="1.2")
```

Default output remains cardioguard.claim_schema.ReportClaims **1.1** / rules-0.1.0. Explicit advanced output is cardioguard.claim_schema_v12.ReportClaims **1.2** / rules-0.2.0. Legacy schemas, JSON Schema and existing tests remain unchanged. The normalized vocabulary is still only sinus_rhythm, atrial_fibrillation, sinus_tachycardia and sinus_bradycardia.

Every claim retains its exact phrase/source offsets, nullable finding, polarity/certainty and raw attributes. Version 1.2 adds historical/current/unspecified/uncertain temporal_context, literal mention offsets and source-traceable context_cues for inherited headings/scope. Shared clause spans can overlap; mention spans identify individual anchors without label-based matching. Time is separate from certainty, and unspecified time never means current. Offsets remain Unicode code points. Unknown terminology remains traceable and missing mentions create no negatives.

`upgrade_v11` explicitly preserves old fields without reparsing, marks time unassessed/uncertain and records migration/source parser versions. There is no silent temporal-field loss or automatic downgrade. Version-aware consumers must explicitly select/validate 1.2.

The intended semantic safeguards remain: generic rate/irregular/normal wording must not imply target diagnoses; ST/T/location/severity are not model-verifiable; possible/negated/history/unknown text must retain its meaning. The new adversarial evaluation demonstrates that the rules do not satisfy every safeguard on unrestricted constructions. Future consumers must not treat a definite enum or valid payload as proof of correct interpretation, much less clinical truth.

The new pure validator `cardioguard.report_contracts.validate_report_claims(payload)` requires explicit root/nested versions, producer metadata and core fields, preserves nulls, and rejects invalid structures. It does not migrate, reparse or consume ECG evidence. Use explicit upgrade_v11 for migration; no time/mention metadata is guessed.

## Boundaries and preservation

Neither new parsing evaluation nor contract validation loads an ECG model or uses ECG probabilities. No patient report, external clinical dataset, service, training, dependency installation or verifier is used. Phase 1/2 implementations/artifacts/guards, parser/schema files, prior annotations/results and dependency configurations remain unchanged. New code adds evaluation and structural contract validation only; no parser was tuned on the challenge.

The unchanged historical cache/inventory guards retain their existing checks. The existing Phase 3.2 test-only execution layer replays previously verified loader/ECG1 evidence so the complete suite loads/runs no model weights. These are saved-evidence integration assertions, not renewed model-runtime validation. Detailed replay evidence is in the Phase 3.3 preservation summary, with the earlier layer's provenance in phase32_summary.json.

**Complete suite: 435 passed, zero failures/skips, five existing warnings in 22.07 seconds.** All 335 earlier tests plus 100 new experiment/traceability/consumer cases pass. This does not assert perfect adversarial gold agreement. The previous 80-report development results remain historical, not an independent benchmark.

## Separate frozen challenge outcome

72 internally authored prediction-blinded synthetic reports contain 104 gold claims: 64 nonempty valid reports, two valid empty controls and six malformed inputs. No valid nonempty string duplicates Phase 3.2. Gold/protocol/parser hashes were frozen before new-report predictions. The author knew the parser design; no independent annotator or clinical validation is claimed.

Initial/final/repeat results are identical because the parsers remain unchanged. The common strict source-span metric is **v1.1 precision 64.17%, recall 74.04%** (77 TP/43 FP/27 FN), versus **v1.2 68.07%, 77.88%** (81 TP/38 FP/23 FN). The v1.2 supplementary mention view is 82.35%/94.23%, with persistent semantic mistakes. V1.1 has no temporal or mention field; none is invented for scoring.

All emitted source slices and 66/66 valid full reports remain exact, and malformed errors are 6/6 for both versions. Nevertheless nested negation, report metatext, unknown status, comparison/interval time, unfamiliar headings and long-range attributes cause real errors. Unknown phrases can survive in raw text without becoming separate extracted claims. The full report differentiates strict boundary disagreements, semantic errors, literal location-span differences and same-span ordinal matching ambiguities. These limitations prohibit claiming general or clinical reliability.

## Repeat verification

From Windows PowerShell at the repository root:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_parser_generalization.py

$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase33-repeat-tests
```

## Exact prerequisites for any Phase 4 — no implementation authorized here

1. Define a validated parser coverage/review/abstention policy and remediate documented scope/metatext/time errors on new development material before making stronger automation claims. Use a new separately frozen evaluation after any tuning; retain this challenge's initial results. Independent annotation/adjudication is still needed for stronger interpretation claims.
2. Explicitly accept the version-aware contract: reject unsupported versions, keep migration unassessed, preserve original/mention/cue spans and unknowns, and never assume unspecified temporal context is current. A schema-valid positive/definite claim can still be mislabeled.
3. Establish ECG evidence independently: approved finding coverage, preprocessing provenance, actual model validity/calibration/abstention, historical training exposure/patient partitions and recording-time applicability. Phase 2's ten-record numerical reproduction is not an accuracy or clinical-validation result.
4. Specify missing/unsupported/poor-quality evidence semantics and temporal compatibility. A short current ECG cannot resolve arbitrary historical text; ST/T, lead location and severity remain outside initial verified ECG scope.
5. Define a patient-aware, separately annotated claim-evidence benchmark and acceptance criteria for verification outcomes. Parser certainty is not a clinical probability; no validated harm score exists. Real-report access, clinical data or broader evaluation require their own explicit scope.
6. Obtain a separate instruction to begin Phase 4. No actual evidence consumer, alignment, supported/contradicted verdict, harm priority or application has been implemented in this phase.

Phase 3's engineering evaluation/contract gates are complete; adverse parser performance is explicitly retained. **Stop here. No Phase 4 or application work has begun.**
