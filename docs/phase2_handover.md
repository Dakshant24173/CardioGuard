# Phase 2 handover — ten-record archived prediction parity verified

Updated 2026-11-08 after Phase 2.5 closure. **Original exp0 remains selected. All 710 comparisons on ten patient-distinct validation ECGs pass. Phase 2.5 is complete; stop here.** Phase 2.6, Phase 3 and later work require a separate instruction.

Read [phase2_5_expanded_parity_report.md](phase2_5_expanded_parity_report.md), [frozen sample](../artifacts/ptbxl_exp0_runtime/phase25_sample_manifest.json), [expanded comparison](../artifacts/ptbxl_exp0_runtime/phase25_reference_parity.json) and [closure summary](../artifacts/ptbxl_exp0_runtime/phase25_summary.json). Earlier reports remain unchanged historical milestone records; exp3 remains a blocked alternative.

## Verified engineering state

Default record: ecg_id 1 / records100/00000/00001_lr, 100 Hz, (1000,12), float64 mV with exact header order and zero nonfinite values. Original global StandardScaler transforms flattened physical values before float32 conversion. Seven complete 250-sample windows start at 0,125,...,750; tensor layout is (7,12,250). The adapter rejects unsupported inputs rather than repairing them.

The existing strict loader returns its checked model/scaler/encoder for reuse. Model eval/no_grad produces (7,71) logits; sigmoid is applied per crop before classwise max aggregation into (71,). Target indices remain AFIB=4, SBRAD=59, SR=61, STACH=62. No threshold or diagnosis is produced.

Two repeated adapter forwards were identical locally. Unmodified original scaling/crop/aggregation definitions and installed FastAI get_preds/validate also matched exactly on this record. This Phase 2.3 source-path result remains separate from the new Phase 2.4 archived comparison. The historical verbose=False aggregation bug is documented; the witness uses the official default True.

Runtime remains the separate pinned Windows Python 3.7.4 environment. No package changes were needed. Phase 2.4 preserves all original recordings, artifacts and Phase 1/2.3 implementations. It adds historical metadata and exactly one current-release 100 Hz ECG pair; final suite results are in [phase24_summary.json](../artifacts/ptbxl_exp0_runtime/phase24_summary.json).

Phase 2.4's historical suite had 76 passing tests. Final Phase 2.5 closure suite: **107 passed, zero failures/skips, five existing warnings in 75.25 seconds**. The test-only cache guard reuses verified ECG 8 output in the legacy integration test; no ten-record inference was rerun during closure. Earlier source, artifacts, recordings and dependency environments are preserved.

## Phase 2.4 historical identity and reproduction

This section describes the preserved Phase 2.4 snapshot. The expanded result follows it below.

Official 1.0.1 metadata and pinned exp0 all/min_samples=0/fold9 logic reconstruct 2193 unique validation ECG IDs in archived order. All 155703 label cells match the saved y_val, using the saved encoder order. No current-row alignment or label-similarity mapping is used. The historical cache/explicit ID sidecar remains unavailable; source-protocol assumptions are recorded.

Current 1.0.3 contains 2183 matching validation IDs, with the same patients, folds and paths. Missing IDs: 140,143,461,3798,3800,3832,7777,11838,13797,15742. No current-only validation IDs, duplicate/ambiguous IDs or patient split intersections were found. Retained metadata has 42 changed age fields and two changed annotation/report records (3799,7778); labels are annotations, not complete clinical truth.

Initially ECGs 1–3 were local and ineligible training-fold inputs. Retrieved only exact current ECG 8, patient 11275, fold9, historical row0. Its 594-byte header and 24000-byte signal match published historical 1.0.1 checksums. The unchanged Phase 2.3 entry point passed input validation, strict loading, repeatability and source-path agreement. All 71 archived probabilities match at predeclared rtol=1e-5/atol=1e-6: max absolute difference 1.7881393432617188e-7; mean 1.0879702354989137e-8. Four targets all pass. No tolerance-exceeding discrepancy was observed on this one ECG.

The other 2182 retained validation ECGs have no local waveforms and remain explicitly excluded from numerical comparison; ten missing IDs are excluded by identity. No full dataset or historical/substitute waveform was downloaded. This is numerical reproduction, not accuracy, calibration or clinical validation.

## Phase 2.5 fixed sample and expanded reproduction

Seed **20261107**. Retain ECG 8, then rank remaining reconciled ECG IDs by SHA-256 of `CardioGuard-Phase2.5|20261107|<ecg_id>` and take the first nine unused patients. Frozen selection: **8, 8251, 13041, 11079, 3273, 3401, 16116, 7045, 21388, 6233**. The manifest records all ten distinct patient IDs, historical rows, exact paths, ranking reasons and protected-source hashes before inference. No prediction score or annotation determined selection.

All ten have exact ECG/patient/fold/path agreement, and both current 1.0.3 files match published historical 1.0.1 checksums. Nine new 100 Hz pairs were stored in data/raw/ptb-xl-phase25/ with an exact local metadata copy. ECG 8 uses its original files. Only the initial experiment retrieved those pairs and the published checksum text; closure downloaded nothing.

The unchanged Phase 2.3 entry point produced all ten saved inference reports. All **710/710** archived probability comparisons pass at unchanged **rtol=1e-5, atol=1e-6**. Maximum absolute difference: **4.172325134277344e-7**; mean: **1.58757327945488e-8**. Zero records excluded and zero tolerance-exceeding discrepancies. All AFIB/SBRAD/SR/STACH comparisons pass. Local repeated forwards had zero differences; original-source witnesses pass for every record.

Cached, hash-verified audit replay reproduced numerical-results digest **a7f6512ee562cd85906fa73d32730251efaf2ca540af44342769512021689011**. This is numerical reproduction on the fixed sample. No independent accuracy, calibration or clinical validation is established; no finding or verification verdict is enabled.

## Future gates — only after a separate instruction

1. The fixed ten-record archived numerical comparison is complete. Any further sample, hardware/batch comparison or additional download requires an authorized later scope; dataset-wide correctness is unestablished.
2. Metadata validation-ID reconciliation is complete. Actual training-run provenance, waveform duplicates/exposure and clinical reference definitions still need appropriate investigation before performance evaluation. Preserve patient folds and keep test data out of model/threshold choices.
3. Expand quality and adapter validation only under an explicitly defined later scope. Ten validation ECGs were compared, plus the earlier ECG 1 regression smoke test. No further inference is approved by this handover.
4. Evaluate each target's calibration, performance and abstention only when authorized. Preserve missing/ambiguous/poor-quality evidence as unknown. No numerical operating cutoff is approved.
5. Keep ST/T, lead location, severity, broad normality and harm claims outside initial scope. NLP/evidence alignment remain unimplemented.

## Interfaces and responsibilities for all five pairs

| Pair | Next responsibility | Contract / acceptance condition |
|---|---|---|
| 1 — Data and signals | Input quality, validated adapter, optional separately validated rate evidence | Consume ECGInput plus WFDB header units; preserve raw records. Verify duration, lead order, normalization and crop lineage. Generic rate claims require their own annotation protocol. |
| 2 — ECG ML | Checkpoint provenance/runtime; inference and independent evaluation | Emit ECGFindings with model/version, original output reference, exact class map and ecg_model evidence. Selected vocabulary: sinus_rhythm, atrial_fibrillation, sinus_tachycardia, sinus_bradycardia; each requires validation. |
| 3 — NLP | Use the vocabulary when report parsing is later scheduled | Emit ReportClaims, retaining original_report/original_text, positive/negative polarity, definite/possible/uncertain certainty. Preserve ST/T, location and severity wording without implying those claims are verifiable. Do not map generic tachycardia to sinus tachycardia. |
| 4 — Verification | Specify evidence semantics now; implement verifier in its scheduled phase | Nullable predictions and missing evidence stay unknown. For v1 Finding.confidence means class-presence score, not clinical certainty or 1-score after a negative decision. Verification.confidence stays null until separately justified. Unsupported lead/severity/ST/T claims remain uncertain. No validated harm score exists. |
| 5 — Benchmark/integration | Maintain contracts and plan evaluation; build UI in its scheduled phase | Preserve originals, injected changes, error labels and patient IDs privately. Start around 500 synthetic examples with patient-separated partitions; distinguish synthetic consistency from real-world validation. Test malformed/unsupported inputs. No application implementation is requested by this handover. |

## Existing commands (PowerShell)

From the repository root, run the complete suite with the opt-in cache guard. It replays the verified ECG 8 report for the earlier integration test and preserves the ten-record outputs. The earlier ECG 1 regression and strict-loading tests retain their existing execution:

```powershell
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache --basetemp=.tmp\phase25-repeat-tests
```

Repeat the expanded audit against the hash-verified saved reports (no downloads or fresh inference when all saved reports are intact):

```powershell
.\.venv\Scripts\python.exe scripts/audit_expanded_parity.py audit
```

Optionally regenerate the existing exploration outputs from already local data:

```powershell
.\.venv\Scripts\python.exe scripts/inspect_dataset.py
```

Do not execute full waveform downloads just to repeat this audit. The closure-specific count table records membership grouped by folds; its method and source hashes are documented in dataset_report.md and closure_audit.json.

## Remaining limits

The original three ECGs were waveform-audited at both resolutions. Archived-output parity now covers ten fixed, patient-distinct 100 Hz validation inputs; 2173 reconciled validation records remain outside the experiment. Broader reproduction, actual training-run IDs/seed/device/cache, waveform exposure, independent evaluation, full dependency closure and separate artifact terms remain pending. Exp3 remains blocked. Clinical truth, ST/T localization, severity and real-world reporting-error performance remain unestablished. Findings and verification verdicts remain disabled. **Phase 2.5 complete; stop here.**
