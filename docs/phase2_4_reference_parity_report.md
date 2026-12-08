# Phase 2.4 — historical record alignment and archived prediction parity

Date: 2026-11-07. **Passed for one independently identified validation ECG. Stop after Phase 2.4.** The original exp0 pipeline reproduces the author's archived 71-class prediction for ECG 8 within the numerical tolerance declared before comparison. No accuracy evaluation, calibration, threshold selection, clinical finding or verification verdict was performed or enabled.

## Evidence and inspection

Read the project status, handover, Phase 2.2/2.3 reports, recovery investigation, selection decision, artifact manifest, single-record evidence and actual historical experiment/loading/crop/prediction sources. The original model, scaler, encoder and Phase 2.3 implementation remain unchanged.

Machine-readable results:

- [record_reconciliation.json](../artifacts/ptbxl_exp0_runtime/record_reconciliation.json): full historical ID order, every retained/excluded record, patient checks, field changes, source/artifact hashes and input availability.
- [reference_parity.json](../artifacts/ptbxl_exp0_runtime/reference_parity.json): comparison of all 71 classes, four target comparisons, tolerance, provenance and explicit limits.
- [phase24_records/8.json](../artifacts/ptbxl_exp0_runtime/phase24_records/8.json): unchanged Phase 2.3 command's complete input validation, strict loading, crops, logits, probabilities, repetition and local source-path witness for ECG 8.

The last file retains the Phase 2.3 field `archived_prediction_reference_parity=false`: that entry point does not perform an archive comparison. The separate Phase 2.4 reference report now performs and records that comparison; the existing entry point/report schema was not altered.

## 1. Actual arrays and encoder

All listed files were rehashed before use against the existing artifact manifest. Saved original and later encoder class orders agree exactly with all 71 configured output names. Zero-based targets remain **AFIB=4, SBRAD=59, SR=61, STACH=62**.

| Artifact under artifacts/ptbxl_exp0_audit/ | Bytes | SHA-256 |
|---|---:|---|
| output/exp0/data/y_val.npy | 1,245,833 | cb0549173014d81c892dcdfc41abce16d2f2a1f20158746baa8c80c5520bee55 |
| original_source/output/exp0/data/y_val.npy | 1,245,835 | 1287bd007cf31b05bbbb4262e5ee73552ccf1f2a80061a7cca1ec0516acbf4ff |
| output/exp0/models/fastai_xresnet1d101/y_val_pred.npy | 853,977 | f8626f84dee06543d520dce605ef50f4b826db3146ba87a397081b3c1aee8a8e |
| recovery_sources/original_mlb.pkl | 1,414 | d7d209e072c4c09500a53f6d86b7671f73fc3a11a639153dec7bfefd3037a25b |

Labels: **(2193,71), int64**, finite, encoded membership values 0/1. Predictions: **(2193,71), float32**, finite and in [0,1]. Original and later label arrays are value-identical despite different serialization bytes. An absent annotation is not a clinically confirmed negative.

These .npy files were saved with ndarray.dump and contain pickles. The existing hash-checked allowlist reader reads them; they are not treated as ordinary np.save files. The prediction's Git blob SHA-1, `15d6e302fc7acefbc0e3f6da2345de3277c8278c`, also matches the retained official Git tree at original commit `903cadc903772b7800fa17f1556c6a320de45fd3`. Thus its historical presence was checked independently of its later folder location.

## 2. How historical validation identity was recovered

Recovered only [official PTB-XL 1.0.1 metadata](https://physionet.org/files/ptb-xl/1.0.1/ptbxl_database.csv), following PhysioNet's redirect to its official public S3 mirror. Stored separately under phase24_metadata; current raw metadata was preserved. Historical metadata size **6,602,796 bytes**, SHA-256 **cd9bf4e6445c5e022605857c4d6f90c90ff0e62df847da52efaebe94de786156**. This digest also matches the published historical checksum list. Retained HTTP headers record the redirect and final 200 response. Dataset attribution/license: [PTB-XL 1.0.1, CC-BY-4.0](https://physionet.org/content/ptb-xl/1.0.1/).

The reconstruction follows the actual pinned source:

1. [get_datasets.sh](https://github.com/helme/ecg_ptbxl_benchmarking/blob/903cadc903772b7800fa17f1556c6a320de45fd3/get_datasets.sh) acquires release 1.0.1. [reproduce_results.py](https://github.com/helme/ecg_ptbxl_benchmarking/blob/903cadc903772b7800fa17f1556c6a320de45fd3/code/reproduce_results.py) defines exp0 as task `all`.
2. [utils.py](https://github.com/helme/ecg_ptbxl_benchmarking/blob/903cadc903772b7800fa17f1556c6a320de45fd3/code/utils/utils.py) reads CSV rows with ecg_id as index. Its uncached loader reads filename_lr in that metadata order. All SCP dictionary keys are retained, including likelihood 0, which means unknown likelihood. With min_samples=0, every observed code survives. Empty-code records are excluded; this metadata has none.
3. [SCP_Experiment.prepare](https://github.com/helme/ecg_ptbxl_benchmarking/blob/903cadc903772b7800fa17f1556c6a320de45fd3/code/experiments/scp_experiment.py) takes strat_fold==9 after that filtering. Boolean filtering preserves historical CSV order; there is no sort/reset against today's CSV.
4. The saved encoder supplies the class positions. A metadata membership matrix in that exact class order matches **all 155,703 archived label cells**, with **zero differences**. No encoder or scaler is fitted. IDs are not guessed from label similarity or matched by labels.
5. The [original prediction wrapper](https://github.com/helme/ecg_ptbxl_benchmarking/blob/903cadc903772b7800fa17f1556c6a320de45fd3/code/models/fastai_model.py) predicts X_val in that order; the retained crop helper aggregates crops by the ordered record index. The historical array index is attached to the historical ecg_id before any cross-release reconciliation.

Historical metadata contains 21,837 records, including 17,441 source-defined training records and 2,193 validation records. The training count is consistent with the original scaler's sample count; this is not a recovered signed training-run manifest.

Assumptions remain explicit: the published arrays followed this pinned exp0 protocol, and any original raw100.npy cache retained CSV-defined signal order. Neither the cache nor a separately saved validation-ID sidecar was recovered. Full-matrix agreement corroborates the source-derived order; it is not a cryptographic ID sidecar. The selected record's independently verified waveform checksums and archived numerical agreement provide additional concrete evidence.

## 3. Reconciliation with current PTB-XL 1.0.3

The current metadata remains the Phase 1 audited file, SHA-256 **7600de9c1b27d181d850b3c6038a35d7c3ddb6bb33b702e3a20252a6859d216b**. Cross-release matching uses normalized integral ecg_id plus patient_id, fold and waveform path agreement. Current row order and filename sorting do not determine the archived row.

| Check | Result |
|---|---:|
| Historical / current total ECGs | 21,837 / 21,799 |
| Historical / current validation ECGs | 2,193 / 2,183 |
| Exact ID matches, also satisfying patient/fold/path checks | 2,183 |
| Missing historical validation IDs | 10 |
| Current-only validation IDs | 0 |
| Duplicate or ambiguous historical/current ECG IDs | 0 |
| Historical / current validation patients | 1,947 / 1,942 |
| Shared validation patients | 1,942 |
| Historical validation patients overlapping current training/test | 0 / 0 |
| Train/validation/test patient intersections within either release | All empty |

Every excluded historical ID is listed below and in the JSON. Each is absent from current metadata, so no current waveform is substituted or reassigned.

| ECG ID | Historical patient ID | Archived row, zero-based | Exclusion reason |
|---:|---:|---:|---|
| 140 | 13451 | 23 | ID missing from current release |
| 143 | 16914 | 24 | ID missing from current release |
| 461 | 16942 | 77 | ID missing from current release |
| 3798 | 17602 | 469 | ID missing from current release |
| 3800 | 20052 | 471 | ID missing from current release |
| 3832 | 1254 | 477 | ID missing from current release |
| 7777 | 14938 | 877 | ID missing from current release |
| 11838 | 15034 | 1296 | ID missing from current release |
| 13797 | 8715 | 1494 | ID missing from current release |
| 15742 | 10662 | 1681 | ID missing from current release |

Five historical validation patients are entirely absent from current validation: 1254, 10662, 13451, 16942 and 20052. None moves into current training/test. These are metadata split checks, not waveform-duplicate or pretraining-exposure audits.

Among retained validation ECGs, **44 have changed fields**: 42 age changes, and two records with changed SCP dictionaries plus report text. The 42 current age values are 300; the historical values were 90–95 or missing. They are retained as release differences, not interpreted as actual age. ECG 3799 loses the historical IMI annotation; ECG 7778 loses NORM. All historical/current dictionary values and changed text are retained in reconciliation.json. There are no patient, fold or filename changes among matched validation records. Annotation changes do not reassign IDs or become clinically confirmed negatives.

The [official current release notes](https://physionet.org/content/ptb-xl/1.0.3/#release-notes) describe duplicate removal and consensus-label updates. Their separate release_notes_v102.txt link could not be recovered at either tested 1.0.2 or 1.0.3 file URL (404). Per-ID duplicate partners are therefore not asserted; the directly demonstrated exclusion reason is absence from current metadata.

## 4. Bounded input acquisition and unchanged inference

Initially only ECGs 1, 2 and 3 were local; their folds are 3, 2 and 5, so they were ineligible for this comparison. After establishing stable historical/current identity, retrieved **only the exact current-release ECG 8** from the official [100 Hz header](https://physionet.org/files/ptb-xl/1.0.3/records100/00000/00008_lr.hea) and [signal](https://physionet.org/files/ptb-xl/1.0.3/records100/00000/00008_lr.dat) URLs. Existing files were checked for absence before writing; no original recording was overwritten. No historical/substitute waveform or full dataset was downloaded.

Retrieved bytes 0–32767 only of the [official historical checksum list](https://physionet-open.s3.amazonaws.com/ptb-xl/1.0.1/SHA256SUMS.txt). Retained response is HTTP 206, Content-Range `bytes 0-32767/8298464`. Excerpt SHA-256 **a6dc1dee7019ffdde310b67de146af4e27e552327184f9d5e514859ec14ae87f**. Both current ECG files match their published **1.0.1** digests exactly, establishing byte equality to the historical release without downloading a historical waveform.

| Newly acquired current ECG 8 file | Bytes | SHA-256; matches published historical digest |
|---|---:|---|
| 00008_lr.hea | 594 | 76578466fc1fb3813652a5642380b7eafb23aa5ad88aa1acb7217eb9b1d05941 |
| 00008_lr.dat | 24,000 | 8fbb29fe211d4fbfd718111c459efdcb6788bb5e9598a30961d98d54c7d490e7 |

Selection was by verified identity, availability and historical checksum evidence, before reading the archived score row. Only **one unique validation ECG** was selected, within the maximum of ten. The other 2,182 retained validation ECGs have no local waveform pair; each has that explicit parity exclusion reason. The ten missing IDs remain excluded separately.

ECG 8 maps to historical row **0** and patient **11275**, in validation fold **9** in both releases. It has shape (1000,12), float64 physical mV, 100 Hz, 10 seconds, exact leads I, II, III, AVR, AVL, AVF, V1–V6 and no nonfinite/masked values. The unchanged Phase 2.3 command revalidates current metadata, input headers, raw file hashes, original model/scaler/encoder, strict loading, normalization, seven crops, eval/no_grad, sigmoid-before-max aggregation, repeatability and local source-path agreement.

No Phase 2.3 preprocessing, architecture, weights, scaler or encoder was changed. The command's normal repeat/source-witness forwards all use this same ECG. Existing tests also repeat the earlier ECG 1 smoke test; that is not an additional validation-reference sample.

## 5. Actual archived prediction comparison

Before any comparison, fixed **rtol=1e-5, atol=1e-6** and criterion `abs(actual-reference) <= atol + rtol*abs(reference)` for every class. This small float32 engineering allowance accommodates possible archived device/batch-kernel differences; no numerical tolerance was tuned to observed discrepancies. It is not a clinical decision threshold. Differences are computed in float64 from the stored float32 outputs.

| Tested ECG | Archived row | Classes passing | Maximum absolute difference | Mean absolute difference | Result |
|---:|---:|---:|---:|---:|---|
| 8 | 0 | 71 / 71 | 1.7881393432617188e-7 | 1.0879702354989137e-8 | Within tolerance |

| Selected output | Index | Absolute difference | Within tolerance |
|---|---:|---:|---|
| AFIB | 4 | 4.0381564758718014e-10 | Yes |
| SBRAD | 59 | 1.0477378964424133e-9 | Yes |
| SR | 61 | 0.0 | Yes |
| STACH | 62 | 1.367880031466484e-9 | Yes |

Every class's actual/reference score, absolute difference, permitted error and pass/fail is in reference_parity.json. There is no tolerance-exceeding discrepancy on this record. One record cannot establish the absence of systematic discrepancies across other signals, classes, devices or batches. No classwise accuracy or label-based performance was calculated here.

## 6. Tests, preservation and files

**76 tests passed, zero failures, five existing upstream warnings in 38.08 seconds**, including all 32 prior tests and 44 new checks/cases. Exact results and preservation evidence are recorded in [phase24_summary.json](../artifacts/ptbxl_exp0_runtime/phase24_summary.json). New tests cover archived dimensions/dtypes/finite ranges/class order; canonical/unique IDs; duplicate/ambiguous ID/path rejection; patient split integrity; changed/missing records; protection against current-row alignment and label-based reassignment; verified ID reference lookup; all-class and target differences; numerical tolerance handling; maximum sample bounds; blocked missing/unverified waveform paths; and actual official metadata/ECG 8 parity.

An initial new test expected KeyError for invalid ID 0, while the implementation correctly rejected it with ValueError; the test expectation was corrected. Earlier 72-test execution passed before the bounded waveform comparison was added. Final validation includes that added comparison and its safeguards.

Created: this report; scripts/audit_reference_parity.py; src/cardioguard/reference_parity.py (research-only helpers); tests/test_reference_parity.py; record_reconciliation.json; reference_parity.json; phase24_records/8.json; phase24_metadata/ (historical CSV, checksum excerpt and HTTP evidence); phase24_summary.json; and the two previously absent current ECG 8 files. Updated only PROJECT_STATUS.md and phase2_handover.md among pre-existing files. Original raw files, old artifacts, source snapshots, Phase 1/2.3 code, model companions and both dependency environments are preserved. Final baseline/hash evidence is in phase24_summary.json.

## 7. Repeat and stop

All work and downloads above have been executed here. No manual installation or dependency change is required. From Windows PowerShell:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.venv\Scripts\python.exe scripts/audit_reference_parity.py --max-records 1

$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.tmp\phase24-repeat-tests
```

The audit never downloads data. It checks stored hashes, reconstructs identity and delegates eligible record execution to the existing isolated runtime. Missing inputs/checksums produce explicit blocked/excluded evidence, not positional comparisons. A numerical mismatch is recorded as a discrepancy rather than changing preprocessing to force agreement.

**Verdict:** historical validation identity/reconciliation and archived author-prediction reproduction passed for the one selected record. Local source-path parity (Phase 2.3) and archived author-output parity (this phase) are separate demonstrated engineering checks. Independent accuracy evaluation, calibration and clinical validation are **not performed**. No finding/verdict is enabled. Additional sampling, broader evaluation and Phase 2.5 require a separate instruction; stop here.
