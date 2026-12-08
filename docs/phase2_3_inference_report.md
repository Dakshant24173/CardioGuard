# Phase 2.3 — ECG preprocessing and first single-record inference

Date: 2026-11-07. **Phase 2.3 engineering objectives passed. Stop before Phase 2.4.** One existing local PTB-XL 1.0.3 recording passed source-matched normalization/cropping, strict model loading, forward execution, probability aggregation and repeated-output checks. No clinical finding, threshold, calibration or verification verdict was enabled.

## Milestones and limits

| Milestone | Result |
|---|---|
| Original artifacts and strict loading | Passed; unchanged 71-output exp0 model and original companions |
| Real one-record forward pass | Passed, with seven evaluation crops |
| Source-path numerical agreement | Passed on this record: identical crops, per-crop probabilities and aggregate using original definitions and installed FastAI |
| Repeated local inference | Passed: maximum absolute differences all 0.0 |
| Archived authors' prediction/reference parity | **Not established**: no independently matched historical record/output pair was used |
| Dataset-wide accuracy / calibration / clinical validity | **Not evaluated** |
| Clinical findings / supported-contradicted decisions | **Disabled** |

Evidence: [single_record_inference.json](../artifacts/ptbxl_exp0_runtime/single_record_inference.json). It is about 40 KB and retains all 71 class names, all seven raw logit/probability vectors and the 71 aggregated probabilities. It stores no raw ECG array or patient demographics. The four target scores are model estimates only, with no binary predictions or diagnoses.

## 1. Exact source verification

Inspected original source at commit `903cadc903772b7800fa17f1556c6a320de45fd3`, not only earlier summaries. The original crop helper was newly recovered from the official repository and retained without overwriting earlier audit files. [phase23_source.json](../configs/exp0/phase23_source.json) records its source URL, and SHA-256 hashes for every inspected implementation. No model/data replacement was downloaded.

| Source function | Verified behavior |
|---|---|
| utils.py `load_raw_data_ptbxl` (line 198) | Calls WFDB rdsamp on the selected representation; preserves physical signal channels. |
| utils.py `preprocess_signals` / `apply_standardizer` (360 / 371) | Training code fits one global flattened scaler; inference applies the already saved scaler to x.flatten()[:,None], then restores original dimensions. **Only apply_standardizer was executed; no fitting function was called.** |
| fastai_model.py `fastai_model.predict` (line 287) | Casts standardized records to float32, gets evaluation predictions and passes them to aggregate_predictions with max by default. |
| fastai_model.py `_get_learner` | Uses binary_cross_entropy_with_logits and the validation crop dataset. Source default input_size is 2.5 seconds and validation stride half that length. |
| timeseries_utils.py `TimeseriesDatasetCrops` (131) | Extracts full 250-sample windows every 125 samples; drops incomplete tails. Each complete validation chunk equals the output crop size, so no random crop offset is drawn. |
| timeseries_utils.py `ToTensor` (406) | Transposes time-by-channel arrays to channel-by-time; no filtering/reordering. |
| FastAI 1.0.59 basic_train.py `Learner.get_preds` (331), `_loss_func2activ` (124) and activation map (114) | Binary-cross-entropy-with-logits selects torch.sigmoid. The standalone get_preds applies this activation after collecting model logits. |
| FastAI `get_preds` / `validate` (40 / 50) | Evaluation mode with torch.no_grad; returns activated crop predictions when given the source-selected activation. |
| timeseries_utils.py `aggregate_predictions` (534) | Receives already activated probabilities and applies per-class np.amax across crops for the same record. |

Original benchmark sources: [utils.py](../artifacts/ptbxl_exp0_audit/original_source/code/utils/utils.py), [model wrapper](../artifacts/ptbxl_exp0_audit/original_source/code/models/fastai_model.py), [retained original crop helper](../artifacts/ptbxl_exp0_runtime/phase23_source/timeseries_utils.py). Installed FastAI source is pinned by the runtime/source specifications.

**Important source bug:** the historical aggregate_predictions implementation places its aggregation body inside `if verbose`. Passing verbose=False with repeated record IDs returns None. The official wrapper leaves the default verbose=True. The witness initially exposed this problem, then used that unchanged default; the pinned source was not patched. This does not change the intended max-of-probabilities calculation.

## 2. Actual input ECG

| Property | Observation |
|---|---|
| Dataset | Local PTB-XL 1.0.3; metadata SHA-256 matches the Phase 1 audited release |
| Metadata ecg_id | 1 |
| Record stem | records100/00000/00001_lr |
| Sampling rate / duration | 100 Hz / exactly 10.0 seconds |
| Samples / channels | 1,000 / 12 |
| Signal shape / dtype | (1000,12) / float64 physical values |
| Header units | mV on every lead |
| Header order | I, II, III, AVR, AVL, AVF, V1, V2, V3, V4, V5, V6 |
| Missing / NaN / infinity | 0 / 0 / 0 |
| Header/data files | Existing local .hea/.dat pair; hashes recorded before/after |

The record must match exactly one filename_lr entry in the audited metadata. Paths stay inside the provided data root. Missing or unsuitable inputs stop the command; there is no download fallback. No resampling, unit conversion, interpolation or channel reordering occurs.

## 3. Implemented adapter

[preprocessing.py](../src/cardioguard/preprocessing.py) validates exactly 1000 x 12 real floating-point values at 100 Hz, the verified header lead sequence, mV units, and finite/unmasked values. Incorrect dimensions, frequency, channels/order, units, masked/missing values or invalid transformed output are rejected.

Normalization applies the original saved May 2020 scaler to a flattened copy at the physical input precision, restores the record shape, and only then casts to float32. It introduces no per-lead statistics, fitting, filters or additional transforms. The scaler hash is `3c5273f9b2375fcb8605382219b9f8b823d2cbb22334dccc6d3bc870b7f9173d`.

Seven crop starts: **0, 125, 250, 375, 500, 625, 750**. End-exclusive boundaries: **250, 375, 500, 625, 750, 875, 1000**. The resulting contiguous model tensor is float32 **(7,12,250)**. Aggregate probabilities are the classwise maximum over the seven sigmoid outputs; raw logits are preserved separately and are not called probabilities.

The existing Phase 1 loader uses newer Python syntax and stays unchanged. The new small adapter modules support both the Phase 1 environment and isolated Python 3.7 runtime; the entry point exposes those modules without installing the modern project into the legacy interpreter. WFDB 2.2.1 supplies the same rdsamp input route used by the original benchmark.

## 4. Loading, forward pass and source witness

[run_single_record_inference.py](../scripts/run_single_record_inference.py) reuses Phase 2.2 verify_loading rather than recreating its loader. A one-line return of model/scaler/encoder was added to that helper; its standalone strict-loading behavior/tests remain intact. The original checkpoint/scaler/encoder/source hashes are still required, and all 1,226 parameters/buffers load strictly with no missing/unexpected keys. The 71-output architecture is unchanged.

[ecg_inference.py](../src/cardioguard/ecg_inference.py) sets eval mode and wraps every crop batch forward in torch.no_grad. It checks (7,71) finite logits, applies sigmoid, validates finite [0,1] probabilities and produces an aggregate **(71,)**. Inference runs on CPU with one thread for a bounded, repeatable smoke check. No optimizer, training or threshold logic is used.

Exact target mapping was rechecked from the original encoder: AFIB=4, SBRAD=59, SR=61, STACH=62 (zero-based). All 71 output names and values remain available; no head was replaced.

The successful command processes **one unique ECG** in three batches: two repeated adapter forwards and one source-reference forward. [exp0_source_witness.py](../scripts/exp0_source_witness.py) executes the unmodified AST definitions for original apply_standardizer, TimeseriesDatasetCrops, ToTensor and aggregate_predictions. It supplies ordinary NumPy/pandas/Torch globals and avoids unrelated skimage/filter imports, which are not needed for this path. It then calls installed FastAI's actual get_preds/validate using the source-selected sigmoid. The original whole wrapper/DataBunch orchestration is not claimed to have been reproduced end-to-end.

Observed differences versus this local source witness:

- Crops: bitwise equal; maximum absolute difference 0.0.
- Crop probabilities: maximum absolute difference 0.0.
- Aggregated probabilities: maximum absolute difference 0.0.

This validates the reconstructed used source path on this record; it does not reproduce an independently matched archived reference prediction or validate the model's accuracy.

## 5. Reproducibility and validation

Repeated adapter inference on the same raw record produced maximum absolute differences **0.0** for crop logits, crop probabilities and the aggregate. Documented tolerance is rtol=1e-6 / atol=1e-7. The source-path comparison uses the same tolerance, with exact crop equality required. These are local CPU observations, not a cross-platform determinism guarantee.

Runtime versions remain the Phase 2.2 pinned versions: Python 3.7.4, PyTorch 1.2.0+cpu, fastai 1.0.59, sklearn 0.21.3, NumPy 1.17.2, SciPy 1.3.1, pandas 0.25.2 and WFDB 2.2.1. No package installation or upgrade was needed for this phase. Full unrelated FastAI dependency closure remains unclaimed.

**All 32 tests passed, with 5 existing upstream WFDB/pandas warnings, in 18.86 seconds.** All 11 previous tests still pass. New tests cover shape/channel/frequency rejection, missing/masked/NaN/infinite values, lead order and units, flattened scaling before float32, crop boundaries/count/layout, raw-array preservation, probability output dimensions/ranges, exact target indices and a real local-record inference/repetition/source-path integration test. Synthetic ECGs are used only for preprocessing/validation, never for the model smoke test. Tests never download data; the integration test skips if its local runtime/record pair is absent.

## 6. Files and preservation

Created:

- src/cardioguard/preprocessing.py and ecg_inference.py.
- scripts/run_single_record_inference.py and exp0_source_witness.py.
- tests/test_exp0_preprocessing.py and test_single_record_inference.py.
- configs/exp0/phase23_source.json and retained pinned source under artifacts/ptbxl_exp0_runtime/phase23_source/.
- artifacts/ptbxl_exp0_runtime/single_record_inference.json and this report.

Updated PROJECT_STATUS.md, phase2_handover.md and current model-selection/README pointers. Phase 2.2 verifier adds only the reusable return; selected_bundle.json changes only the allowed execution-scope description. Existing Phase 1 source/scripts/tests, raw waveforms/metadata, original model artifacts, original audit snapshots and environment/dependency files remain unchanged. No unnecessary raw ECG array is duplicated in artifacts.

Early diagnostic attempts exposed process-local Matplotlib cache permissions, the portable interpreter's exclusion of the scripts directory, and the historical verbose=False helper bug. The entry point sets a project-local cache/import path and uses the official helper default. No global environment, package, architecture or original source patch was needed. No blocker remains for this single-record path.

## 7. Exact PowerShell commands and next boundary

From the repository root, using the existing isolated runtime:

```powershell
.\.runtime\exp0\python\python.exe scripts/run_single_record_inference.py
```

This uses one already-local record and writes the compact JSON report. It does not download data. Optional --record accepts one local 100 Hz filename stem; this phase validates only the default record.

Repeat all tests in the preserved Phase 1 environment:

```powershell
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.tmp\phase23-review-tests
```

Remaining work is not authorized here: historical record/output alignment, wider quality/performance assessment, calibration, thresholds, clinical findings, NLP and evidence alignment. A successful one-record forward pass is an engineering milestone. **Stop after Phase 2.3; Phase 2.4 requires a separate instruction.**
