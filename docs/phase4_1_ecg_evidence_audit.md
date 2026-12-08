# Phase 4.1 — ECG evidence capability and readiness audit

Date: 2026-11-08. **Phase 4.1 completes the engineering evidence-contract/audit gates. Automatic clinical verification remains unready.** No ECG inference, model deserialization, training, download, report-to-ECG matching or clinical verdict occurs here. Phase 3 stays closed; its adverse parser results remain unchanged.

## Inspected evidence

Read current status, Phase 2/3 handovers, Phase 2.4/2.5 parity reports, Phase 3.3 report and consumer contract, both report schemas, original selected bundle/runtime/source configurations, preprocessing/inference/strict-loader source and existing tests. Inspected actual companion/weight bytes by hash, original encoder pickle literal opcodes, retained architecture/training sources, metadata/time fields and all existing saved report outputs. Reading a checkpoint's bytes to hash it is not torch.load or model execution.

Primary local evidence: [selected bundle](../configs/exp0/selected_bundle.json), [original inspection](../artifacts/ptbxl_exp0_audit/inspection.json), [source configuration](../configs/exp0/phase23_source.json), [strict loading report](../artifacts/ptbxl_exp0_runtime/loading_result.json), [saved ECG 1 report](../artifacts/ptbxl_exp0_runtime/single_record_inference.json), [Phase 2.5 execution ledger](../artifacts/ptbxl_exp0_runtime/phase25_execution_manifest.json), [archived parity](../artifacts/ptbxl_exp0_runtime/phase25_reference_parity.json). This is an offline source/artifact audit; historical external research and licensing conclusions are not freshly reverified online.

## Actual model identity and output vocabulary

Selected architecture **fastai_xresnet1d101**, experiment **exp0 / all**, official commit **903cadc903772b7800fa17f1556c6a320de45fd3**. This is a 71-output multilabel model, not the unrecovered exp3 rhythm checkpoint or a newly trained four-class model. Original xresnet1d101 uses expansion 4 with block counts [3,4,23,3]. The existing strict loader reconstructs 12 input channels, kernel_size=5, hidden head [128], head dropout 0.5 and num_classes=71. Prior strict loading found no missing/unexpected keys; this phase verifies its preserved evidence, not a fresh load.

| Artifact | SHA-256 |
|---|---|
| Original weights | ca52f8c81308d9fb07ccbfca2a0f53db9007e8fb5c5de3c28b382d05d6c087cb |
| Original saved global StandardScaler | 3c5273f9b2375fcb8605382219b9f8b823d2cbb22334dccc6d3bc870b7f9173d |
| Original MultiLabelBinarizer | d7d209e072c4c09500a53f6d86b7671f73fc3a11a639153dec7bfefd3037a25b |

Exact paths, artifact/source/input hashes and all 71 ordered codes are in [evidence_source_audit.json](../artifacts/phase41/evidence_source_audit.json). The actual encoder's ordered literal code sequence, pinned configuration and retained original strict-loader inspection agree exactly. Pickle opcodes were inspected without constructing objects or loading model tensors.

| Zero-based index | Original class | Approved canonical finding |
|---:|---|---|
| 4 | AFIB | atrial_fibrillation |
| 59 | SBRAD | sinus_bradycardia |
| 61 | SR | sinus_rhythm |
| 62 | STACH | sinus_tachycardia |

The other 67 code/score pairs are preserved for source traceability only; they do not expand approved finding scope. ST/T, lead localization, severity, broad normality, measured heart rate, episode timing/duration and clinical harm are not established by the four approved model scores.

## Existing input, processing and inference behavior

The audited adapter expects exactly **1000 samples × 12 leads**, **100 Hz**, **10 seconds**, real floating physical values in **mV** for each lead. Exact header order: **I, II, III, AVR, AVL, AVF, V1, V2, V3, V4, V5, V6**; uppercase augmented-lead names are retained literally. Original validation rejects missing/masked inputs, nonfloating arrays, wrong shape/rate/lead order/units and NaN/Infinity. The saved records are float64; evidence contract 1.0 supports the saved float32/float64 metadata cases. No raw ECG is modified.

Preprocessing flattens all samples/leads into one column, uses the original saved scaler.transform, restores shape, then casts to float32. Original scaler mean is -0.0008197140693385297, scale 0.23621993960159735; 209292000 samples_seen and the original hash remain preserved. No fitting or per-record/per-lead replacement normalization is allowed. No filtering, resampling, interpolation, unit conversion or lead reordering occurs.

Seven 250-sample (2.5 s) crops start at **0,125,250,375,500,625,750**, end exclusively at **250,375,500,625,750,875,1000**. Stride 125 samples = 1.25 s, 50% overlap. Channel-first model tensor is **(7,12,250), float32**. Existing eval/no_grad inference emits (7,71) logits; sigmoid is applied per crop, then classwise maximum gives the 71-vector. It does not average logits, apply softmax or choose a threshold. Different class maxima can originate in different crops; simultaneous findings and episode duration are not established.

Runtime evidence remains the isolated Windows Python 3.7.4, torch 1.2.0+cpu, FastAI 1.0.59, sklearn 0.21.3 and retained pinned packages. Contract/adapter work uses the preserved Phase 1 environment and adds no dependency. The full original historical training environment and actual run seed/device/cache manifest remain incomplete.

## Established engineering facts versus unknown validity

Original source acquisition points to PTB-XL **1.0.1**; source protocol trains folds ≤8, validates fold 9 and tests fold 10. Current local data is **1.0.3**, not a claimed training release. The reconstructed source protocol and scaler count support training provenance, but no signed run-specific training-ID/cache manifest or complete exposure/duplicate audit is available. Existing annotations are diagnostic/rhythm statements, not independently complete clinical ground truth.

Phase 2.4 matched historical identity; Phase 2.5 retained seed 20261107 and ten patient-distinct fold-9 ECGs: **8,8251,13041,11079,3273,3401,16116,7045,21388,6233**. Both waveform files for each matched historical checksums; **710/710** archived probabilities passed unchanged rtol=1e-5/atol=1e-6, max absolute difference **4.172325134277344e-7**, mean **1.58757327945488e-8**. This is numerical reproduction only. The remaining 2173 reconciled validation records were not waveform-compared; ten historical validation IDs are missing from the current release. Source-derived ordering, incomplete run/cache provenance, changed cross-release metadata and a bounded nonrepresentative sample remain limitations. No test-fold waveform evaluation is performed here.

No classwise clinical accuracy, sensitivity, specificity, calibration, validated operating cutoff or clinical safety is established. Original code licensing was recorded as GPL-3.0 in the prior recovery audit; separately explicit weight-specific terms/model card remain unresolved. This phase does not resolve deployment rights or grant clinical-use authorization.

## Input validity, quality and recording time

Format/finite-value validation is implemented; a clinical signal-quality assessment is not. Existing checks do not establish acceptable noise, electrode placement, clipping, flatline/lead dropout, physiologic plausibility, SNR or diagnostic interpretability. Dataset baseline_drift/static_noise/burst_noise/electrodes_problems fields exist, but are not used as a validated quality-pass algorithm. Evidence **signal_quality=unassessed** even when input_validation=valid.

The separate metadata has patient IDs, folds and timezone-naive recording_date strings for all 11 saved reports. Saved inference JSON omits these identity/time fields. All 11 inspected headers have no base-time/date fields. Neither acquisition timezone nor clock/date reliability is established; no assumptions about de-identification shifts or absolute historical chronology are made. Adapter patient/fold fields remain null; timestamp and recording interval remain unknown/null. Source dates and identity observations remain separately available in the audit with metadata hash **7600de9c1b27d181d850b3c6038a35d7c3ddb6bb33b702e3a20252a6859d216b**.

Known sample duration does not create a wall-clock interval. File IDs, filesystem times, model-run completion timestamps and audit dates are not ECG acquisition dates. No actual claim/time matching is implemented. Detailed temporal and abstention requirements are in the [evidence contract](phase4_1_evidence_contract.md).

## Adapter and schema delivered

Created [ecg_evidence.py](../src/cardioguard/ecg_evidence.py), [evidence_adapter.py](../src/cardioguard/evidence_adapter.py), [offline audit script](../scripts/audit_ecg_evidence.py) and [JSON Schema](../artifacts/phase41/ecg_evidence.schema.json). The schema family/version is cardioguard.ecg_evidence / 1.0; both report interfaces and the old ECG contracts remain separate and unchanged.

The adapter converts successful, trusted-hash saved inference reports without calling the old inference code. It retains exact 71 scores, identifies the four targets, copies complete preprocessing metadata and references the saved source/runtime/implementation. Quality, calibration, temporal applicability and clinical validity remain independently unassessed. Missing values remain null; unavailable/invalid/unsupported input states carry no model scores. Structural JSON Schema and stricter Pydantic cross-field validation are documented separately; no external JSON Schema package was installed or claimed executed.

[Adapted saved evidence](../artifacts/phase41/adapted_saved_evidence.json) contains **11 existing reports / 781 exact saved scores**, including ECG 1's earlier fold-3 smoke report and the ten fold-9 parity reports. This is metadata/score conversion, not 11 newly tested ECGs or an expanded historical parity/accuracy experiment. Source input files, reports and artifacts were rehashed; all 34 listed artifact/source/input hashes pass. All 11 adaptations repeat deterministically, including serialized output hashes.

[Synthetic examples](../artifacts/phase41/synthetic_examples.json) include available output, middle raw scores with unreliable time, unavailable input/output, a valid record of nonfinite input rejection, unsupported frequency, and a deliberately contradictory target-score payload that must fail. Fictitious metadata/scores are explicitly marked synthetic_example and establish no model result. Only synthetic tests exercise an offset-aware source-attested recording interval; no real timestamp is invented.

## Validation, warnings and preservation

Focused new suite: **92 passed in 1.63 s**. Complete existing suite plus new cases: **527 passed, zero failures/skips, five existing warnings, 20.18 s**. The five warnings are upstream WFDB Pandas4Warning messages about deprecated pandas inplace arguments. All 435 prior tests/cache guards remain unchanged. New cases cover versions, exact mapping/all target and non-target scores, invalid/unavailable states, raw-score semantics, input/provenance contradictions, time/interval representation, deterministic serialization, source corruption, replay products and separate Phase 2/3 interfaces. Imports do not load neural runtime modules.

The preserved Phase 2.5/3.1/3.2 guards replay historical strict-load/ECG1/ECG8 test evidence. No model tensors are deserialized or executed; these old integration assertions remain saved-evidence replay, not a fresh model-runtime validation. All old assertions remain active; no skip/xfail or weakened rule was introduced.

[phase41_summary.json](../artifacts/phase41/phase41_summary.json) records gate results, before/after hashes, source/product hashes, test results and package inventory. Of **315 pre-existing captured files**, **314 remain byte-identical**; only PROJECT_STATUS.md changes. Phase 4 handover is new; all earlier reports/handover files, parser/gold/results, raw recordings, weights/scaler/encoder, runtime configuration and historical test guards remain unchanged. The 42 Phase 1 installed distribution METADATA files and 27 legacy package names/versions are unchanged; no installation/replacement occurred. This is a dependency/protected-file audit, not a bytewise snapshot of every runtime binary.

## Exact Windows PowerShell repetition

All work above was executed here. No manual setup, environment replacement, download or model rerun is needed. At the existing repository:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.venv\Scripts\python.exe scripts/audit_ecg_evidence.py
.\.venv\Scripts\python.exe scripts/audit_ecg_evidence.py --output-dir .tmp\phase41-repeat-audit

$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase41-repeat-tests
```

The audit writes only its four Phase 4.1 products or an explicitly chosen project .tmp child. It does not overwrite Phase 1–3 outputs or the final summary. Tests also regenerate/compare the products byte-for-byte. Direct validation uses validate_ecg_evidence; schema metadata alone does not authenticate a report or its declared source.

## Completion verdict and Phase 4.2 prerequisites

All Phase 4.1 engineering gates pass. What exists is structured, traceable, uncalibrated output evidence and explicit readiness gaps. It is not clinically ready for automatic support/contradiction. Before Phase 4.2, separately authorize and specify identity/provenance joining, explicit version-aware report consumption, parser-error review/abstention, supported vocabulary semantics, missing/unsupported/quality/calibration handling, recording/report-time applicability and a patient-aware separately annotated integration evaluation. Calibration and diagnostic acceptance require their own authorized validation protocol; no cutoff is selected here. Contract validity and definite NLP wording cannot satisfy these prerequisites.

See [Phase 4 handover](phase4_handover.md). **Stop after Phase 4.1. No evidence alignment, clinical verdicts, harm prioritization or application work is implemented.**
