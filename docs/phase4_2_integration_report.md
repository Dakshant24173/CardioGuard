# Phase 4.2 — report claims and ECG evidence integration

Date: 2026-11-08. **Engineering integration complete; automatic clinical comparison remains unjustified and blocked. Stop before Phase 4.3.** This phase associates exact vocabulary items after independent source validation and explicit caller identity/provenance binding. It produces no clinical verification verdict.

## Inspection and preservation scope

Inspected project status, Phase 2/3/4 handovers, Phase 4.1 audit/contract/schema/synthetic and saved artifacts, Phase 3.3 report, report consumer requirements, both report schemas, strict report/evidence validators, adapter and parser/inference/evidence/validation tests. Captured a 327-file before-change hash baseline, dependency configurations, 42 Phase 1 installed distribution METADATA files and the 27-package legacy runtime inventory. No existing implementation was recreated or modified.

The earlier evidence remains: ten archived validation ECGs / 710 numerical comparisons, plus the separate ECG 1 smoke report; 781 preserved scores were adapted in Phase 4.1. None is new clinical validity, calibrated confidence, waveform-quality evidence or authenticated temporal alignment. Phase 3.3's adverse parser results remain unchanged. No real patient report text or new external clinical data was used here.

## Delivered contract and implementation

- [integration_contract.py](../src/cardioguard/integration_contract.py): ReportECGIntegration 1.0, explicit association/identity/source reference models, claim candidate/readiness structures, content hashing and stable serialization.
- [report_ecg_integration.py](../src/cardioguard/report_ecg_integration.py): independent original validators, exact identity/hash binding, optional explicit migration, conservative parser review, exact canonical target association, readiness abstention and source-bound result validation.
- [integration.schema.json](../artifacts/phase42/integration.schema.json): Draft 2020-12 structure; Python internal/source validators additionally enforce semantic/cross-field rules. No external JSON Schema engine was installed or claimed executed.
- [Reproduction script](../scripts/evaluate_report_ecg_integration.py), [synthetic inputs](../artifacts/phase42/synthetic_integration_examples.json), [machine-readable results](../artifacts/phase42/integration_results.json) and [closure summary](../artifacts/phase42/phase42_summary.json).

The full [contract/field definitions](phase4_2_integration_contract.md) specify:

| Group | Contents and meaning |
|---|---|
| Contract identity | cardioguard.report_ecg_integration / 1.0; phase42-conservative-1.0 policy; deterministic integration content ID. |
| Caller association | Exact report/evidence/ECG record IDs, canonical hashes and explicit distinct source references, caller declaration provenance, separate patient/acquisition assertions. |
| Report descriptor | Original/effective schema and parser versions, explicit migration flag/source parser and effective payload hash. |
| Evidence descriptor | Evidence identity/version, pinned model/scaler/encoder references, preprocessing pointer/hash, original inference source and separate readiness/time metadata. |
| Per-claim snapshot | Literal text/offsets/mention/context, original normalization/finding/polarity/certainty/time and raw attributes; one record per claim, including repeats. |
| Candidate | Exact four-target vocabulary pointer with the original uncalibrated raw score, or explicit score-unavailable state; null for unsupported findings. |
| Eligibility/review | ineligible / unsupported / unavailable, required review reasons and mandatory abstention; automatic_comparison_allowed=false. |
| Overall outcome | integrated_abstaining or no_claims_abstaining. Invalid source/association is rejected without a partial record. |

Neither original payload is embedded, silently migrated or mutated. Their canonical hashes retain exact decoded dictionary content, including omitted optional fields. These are not original file-byte hashes or authentication. The integration copies necessary claim/score metadata, with source pointers/hashes for everything else. `validate_integration_sources` reruns the policy against both original inputs; a recomputed integration digest alone cannot authenticate changed scores/labels.

## Independent validation, identity and version behavior

The existing report/evidence validators run independently, including on simultaneous failure. Missing/unsupported versions, inconsistent nested metadata, malformed spans, missing classes, wrong mapping and contradictory evidence are rejected. There is no inferred schema version or silent repair.

The caller supplies one explicit association matching report ID, evidence ID, ECG record ID and both canonical payload hashes. No filenames, row order, folders, patient names, claim IDs or timestamps discover a join. Missing/conflicting/ambiguous associations and invalid references/hashes fail. Explicit ECG patient metadata cannot be contradicted by a caller identity.

Payload identity, record identity, patient identity, acquisition identity and temporal compatibility are separate. Matching hashes/IDs establishes snapshot identity only. Patient/acquisition relationships remain unavailable, unverified or caller-source-attested; even an attested relationship is not independently authenticated. Record relationship remains caller_asserted_unverified, and temporal compatibility remains unassessed.

V1.1 is consumed without migration by default; time/mention representation stays null, not current. Explicit migration uses only the existing upgrade_v11, preserves original source hashes/fields, exposes effective v1.2/v1.1-upgrade provenance and leaves time uncertain/unassessed. Already migrated v1.2 remains unassessed; repeated migration or a migrated producer claiming assessed time is rejected. V1.2 temporal/mention/cue fields are preserved rather than dropped. The original report/evidence contracts and parsers remain unchanged.

## Candidate association and conservative review

Exact mappings: atrial_fibrillation → AFIB/4, sinus_bradycardia → SBRAD/59, sinus_rhythm → SR/61, sinus_tachycardia → STACH/62. Raw probabilities are copied directly; negative claims retain the same presence score rather than 1-score. Generic rate, irregular rhythm, ST/T and unknown findings receive no manufactured canonical target. Other 67 model codes do not expand scope. Candidate correspondence is not support or contradiction.

All claims require parser review, including definite/normalized/current labels. Additional indicators record linguistic uncertainty/unknown polarity, incomplete normalization, unsupported findings, absent/migrated/unspecified/uncertain/historical time, repetitions/opposing polarities, shared spans, inherited cues, unavailable mentions, identifiable nested negation/metatext and unsupported attributes. The indicators are unvalidated and incomplete. Opposing claims can concern different times; no clinical/textual contradiction is adjudicated, merged or resolved. A parser miss can be absent from the claim list entirely. No indicator-free claim is automatically accepted because the default review gate is unconditional.

## Temporal applicability and evidence readiness

Actual saved recording time/interval remains unknown/null. The integration never infers currentness or acquisition time. Historical claims remain historical, unspecified time remains unspecified, and migrated time remains unassessed. Even the synthetic offset-aware source-attested interval cannot establish a report reference time or claim interval; all temporal compatibility remains unassessed. No temporal matching algorithm or approved window is introduced.

Input validity, score availability, quality, calibration, temporal applicability and clinical validity remain separate. Required root blockers include unauthenticated caller association, parser review and unassessed quality/calibration/clinical/temporal readiness; patient/acquisition/time and unavailable/invalid/unsupported states add explicit reasons. Every claim retains these blockers. No accepted current-contract record can be eligible for automatic clinical comparison. Middle/high/low scores change neither this policy nor review requirements. Missing scores are null, not zero/negative. No threshold, confidence, supported/contradicted/uncertain clinical verdict, quality classifier, harm score or recommendation is produced.

## Actual synthetic results

The reproduction artifact has **35 cases**: **30 accepted abstaining integrations**, **five rejected associations**. Accepted reports contain **40 claims**:

| Result | Count |
|---|---:|
| Exact approved vocabulary candidates | 34 |
| Candidate score available, comparison ineligible | 31 |
| Candidate score unavailable, eligibility unavailable | 3 |
| Unsupported/null finding, no candidate | 6 |
| Review-required claims | 40 / 40 |
| Automatic clinical comparisons allowed | 0 |

Cases cover both report versions, all four mappings, explicit/already-performed migration, positive/negative/possible/unknown claims, high/low scores, historical/current/unspecified/uncertain time, generic/unknown/ST/T wording, repetitions/opposing assertions, unsafe definite wording/metatext, context/overlap/attributes, invalid/unsupported/unavailable input, unreliable time, synthetic attested identity/time and empty reports. Rejections cover report/evidence mismatch, missing/ambiguous association and stale provenance hash. No difficult case was removed to produce a clinical claim.

These are engineering fixture counts, not accuracy or clinical validation. Synthetic inputs are constructed using unchanged parser output plus clearly declared adversarial metadata overrides, not independent NLP gold. Generated report/evidence/association fixtures are fictional; the tests additionally exercise compatibility with all 11 existing saved evidence payloads using explicitly fictitious report associations. They establish no real patient-report relationship or new model result.

All accepted cases repeat identically and pass source-bound reconstruction; all input snapshots remain unchanged. A separately repeated script run produces all three output products byte-for-byte identically. Machine-readable per-claim reasons, source hashes/pointers, candidate raw scores and content IDs remain in integration_results.json.

## Tests and preservation

Focused suite: **131 passed in 3.01 s**. Complete suite: **658 passed, zero failures/skips, five existing upstream warnings in 28.76 s**. All 527 earlier tests and cache guards are unchanged. The warnings are existing WFDB Pandas4Warning messages about deprecated pandas inplace parameters. No xfail, skipped adversarial case or weakened historical assertion was introduced.

Coverage includes both independent validators on dual failure; identity/provenance rejection; version/migration rules; all four exact mappings; unsupported and unavailable states; preservation of scores, polarity and source fields; parser review/adversarial definite wording; unknown and synthetic attested time; missing patient/acquisition identity; no score-based verdict; deterministic content IDs/serialization; tampering despite attacker-recomputed IDs; original-payload immutability; all 11 saved evidence interfaces; output-path boundaries; and no parser/ECG-runtime import in the production integration module.

The unchanged historical guards replay hash-verified loader/ECG1/ECG8 evidence during the full suite. This preserves legacy integration assertions without loading or running model tensors and is not a renewed model runtime validation. No inference, training, preprocessing change, external report/dataset download or environment installation occurs.

Final preservation checks cover **327 pre-existing captured files**: **325 byte-identical**, with only the authorized current PROJECT_STATUS.md and docs/phase4_handover.md updated. Phase 1–4.1 source, schemas, raw recordings, original model companions, earlier reports/results/gold, dependency configurations and historical test/cache guards remain preserved. All 42 Phase 1 distribution METADATA files and 27 legacy package names/versions remain unchanged. This is a protected-file/dependency audit, not a bytewise snapshot of every environment binary. The [summary](../artifacts/phase42/phase42_summary.json) records before/after hashes, new-file inventory, test/replay evidence and completion gates.

## Exact PowerShell reproduction

All work has been executed here; no manual installation or model execution is needed. These commands use existing environments and synthetic inputs:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.venv\Scripts\python.exe scripts/evaluate_report_ecg_integration.py
.\.venv\Scripts\python.exe scripts/evaluate_report_ecg_integration.py --output-dir .tmp\phase42-repeat-integration

$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase42-repeat-tests
```

The reproduction script writes only its three Phase 4.2 products or a project .tmp child; previous artifacts and the final summary are not overwritten. The full test run regenerates/compares all products and retains every old cache guard.

## Phase 4.2 verdict and Phase 4.3 prerequisites

All engineering integration gates pass. Safely integrated: validated immutable snapshots, explicit caller identity/provenance binding, exact vocabulary/score candidates, preserved claim semantics and conservative review/abstention. Still unavailable/unassessed: authenticated patient/acquisition relationship, real recording/report-time compatibility, waveform quality, calibration, independent diagnostic validity and generally reliable parser interpretation. No clinical comparison is presently justified by these artifacts.

Phase 4.3 needs a separate instruction and justified scope. Any proposed clinical comparison first requires trusted identity/acquisition provenance, separately validated parser/review coverage, quality and classwise clinical/calibration/abstention evidence, temporal reference definitions and a separately annotated patient-aware evaluation protocol with exposure/partition safeguards. Do not add an eligible path by removing blockers or inventing thresholds. If those requirements remain absent, a later phase must remain engineering-only and abstaining. See [handover](phase4_handover.md).

**Stop after Phase 4.2. No clinical verification verdicts, harm prioritization, recommendations or application development are implemented.**
