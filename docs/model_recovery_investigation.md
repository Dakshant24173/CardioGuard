# Phase 2.1B — official model recovery investigation

Date: 2026-11-07. This bounded investigation extends [model_artifact_audit.md](model_artifact_audit.md) and [model_provenance.md](model_provenance.md), which remain accurate for exp3. It changes no active model selection or Phase 1 implementation. No training, fine-tuning, model inference, preprocessing pipeline or model runtime installation occurred.

**Result:** the official exp0 checkpoint, current scaler and encoder are downloadable and statically inspectable. The original co-published scaler/encoder were also recovered, allowing a better-defined historical candidate bundle. Exp0 covers all four targets, but is a 71-label model rather than the missing exp3 rhythm model. [model_selection_decision.md](model_selection_decision.md) recommends an explicit future selection of the original bundle; this is not an implemented switch.

## 1. Actual artifact recovery and provenance

Official repository: [helme/ecg_ptbxl_benchmarking](https://github.com/helme/ecg_ptbxl_benchmarking). Current inspected master remains `cdbf4e66d7e57d9b6a2657b6024716212b8d0afa`. All five current downloaded artifacts match both byte size and Git blob SHA-1 in the previously retrieved official tree. SHA-256 digests and download URLs for all retained files are in [manifest.json](../artifacts/ptbxl_exp0_audit/manifest.json).

| Current official file | Bytes | SHA-256 |
|---|---:|---|
| output/exp0/models/fastai_xresnet1d101/models/fastai_xresnet1d101.pth | 22,998,039 | ca52f8c81308d9fb07ccbfca2a0f53db9007e8fb5c5de3c28b382d05d6c087cb |
| output/exp0/data/standard_scaler.pkl | 474 | 1bd0fed7e5ea7cb00f3ebe4f0cf13cf2ba9a42496ec9931515a6793cef6ec53f |
| output/exp0/data/mlb.pkl | 1,099 | 0275bd503ea7132a52fcf5d8ae0fdc130580560223292f792e97b004800d8d9d |
| output/exp0/data/y_val.npy | 1,245,833 | cb0549173014d81c892dcdfc41abce16d2f2a1f20158746baa8c80c5520bee55 |
| output/exp0/models/fastai_xresnet1d101/y_val_pred.npy | 853,977 | f8626f84dee06543d520dce605ef50f4b826db3146ba87a397081b3c1aee8a8e |

These are actual recovered bytes, not links alone. Weight history shows the checkpoint was introduced in commit `903cadc903772b7800fa17f1556c6a320de45fd3` on 2020-05-18 and has not changed. In contrast, the current scaler and encoder were updated in commit `c1efb0275c0d278e5a09d5e9dbbbb85fad629ce3` on 2021-01-04. Official commit-history API responses and the correction commit are retained under `recovery_sources/`.

The original author-published companions, recovered from the same May 2020 commit as the weights, are:

| Original artifact | Bytes | SHA-256 |
|---|---:|---|
| output/exp0/data/standard_scaler.pkl (retained as recovery_sources/original_standard_scaler.pkl) | 540 | 3c5273f9b2375fcb8605382219b9f8b823d2cbb22334dccc6d3bc870b7f9173d |
| output/exp0/data/mlb.pkl (retained as recovery_sources/original_mlb.pkl) | 1,414 | d7d209e072c4c09500a53f6d86b7671f73fc3a11a639153dec7bfefd3037a25b |

Original source/configuration, runtime declaration and validation labels were recovered at that commit too. This provides co-published pairing evidence, not a signed training manifest or demonstrated numerical reproduction. No replacement scaler was fitted.

## 2. How the weights and pickles were inspected

Retained [inspect_artifacts.py](../artifacts/ptbxl_exp0_audit/inspect_artifacts.py) is an offline audit utility, not product inference code. It does not import PyTorch or sklearn. A narrow allowlist maps sklearn objects to neutral records, reconstructs their NumPy data, and maps Torch tensors to shape/storage metadata. Unexpected pickle globals fail. No model constructor, forward pass, optimizer step or arbitrary stored constructor is run.

The legacy Torch file contains `model` and `opt` objects. It has **1,226 model-state entries** and **1,266 storage records** including optimizer state. Every declared storage payload was read with length checks to end of file; no nonfinite storage values were found. This is structural/integrity inspection, not successful load_state_dict or inference.

Architecture evidence:

- First convolution `0.0.weight`: `[32,12,5]` — 12 input channels.
- Residual stages 4/5/6/7: `[3,4,23,3]` blocks, matching XResNet1d101.
- Intermediate head `8.4.weight`: `[128,512]`.
- Final `8.8.weight`: `[71,128]`; final bias `[71]`.
- The original and current xresnet1d.py files are byte-identical; the basic_conv1d.py difference is a documentation typo. The wrapper difference inspected is a metric-callback correction, not a changed model architecture.

**Conclusion:** structurally compatible with the official XResNet1d101 definition and 71-output exp0 head. Actual framework loading and numerical parity remain future checks.

## 3. Exact output vocabulary

Recovered `classes_` and the current encoder's cached index dictionary agree. Original and current encoder class orders are identical. The mapping is read from saved state, not inferred from frequency or alphabetical sorting.

| Target | Zero-based output index | Human-readable position |
|---|---:|---:|
| SR | 61 | 62nd |
| AFIB | 4 | 5th |
| STACH | 62 | 63rd |
| SBRAD | 59 | 60th |

Complete 71-class sequence, in saved output order:

```json
["1AVB", "2AVB", "3AVB", "ABQRS", "AFIB", "AFLT", "ALMI", "AMI", "ANEUR", "ASMI", "BIGU", "CLBBB", "CRBBB", "DIG", "EL", "HVOLT", "ILBBB", "ILMI", "IMI", "INJAL", "INJAS", "INJIL", "INJIN", "INJLA", "INVT", "IPLMI", "IPMI", "IRBBB", "ISCAL", "ISCAN", "ISCAS", "ISCIL", "ISCIN", "ISCLA", "ISC_", "IVCD", "LAFB", "LAO/LAE", "LMI", "LNGQT", "LOWT", "LPFB", "LPR", "LVH", "LVOLT", "NDT", "NORM", "NST_", "NT_", "PAC", "PACE", "PMI", "PRC(S)", "PSVT", "PVC", "QWAVE", "RAO/RAE", "RVH", "SARRH", "SBRAD", "SEHYP", "SR", "STACH", "STD_", "STE_", "SVARR", "SVTAC", "TAB_", "TRIGU", "VCLVH", "WPW"]
```

Machine-readable [class_mapping.csv](../artifacts/ptbxl_exp0_audit/class_mapping.csv) preserves every index. Retain the 71-output head and read only validated target outputs; do not reinitialize a four-output head. Missing, failed or unvalidated outputs remain unknown, not negative.

## 4. Scaler pairing: an important historical distinction

| Saved state | Original May 2020 scaler | Current January 2021 scaler |
|---|---:|---:|
| Serialized sklearn version | 0.21.3 | 0.23.2 |
| Mean | -0.0008197140693385297 | -0.0007771724002828525 |
| Variance | 0.0557998598653823 | 0.05710017152167737 |
| Scale | 0.23621993960159735 | 0.23895642180464072 |
| Samples seen | 209,292,000 | 1,046,460,000 |
| Features | One scalar feature implied by saved shape; old version lacks n_features_in_ | n_features_in_ = 1 |

Both use with_mean/with_std true. Source fits one StandardScaler to flattened training samples, not one per lead or per ECG. The original count equals `17,441 * 1000 * 12`, consistent with ten-second 100 Hz inputs. The current count is five times larger and equals `17,441 * 5000 * 12`, consistent with a 500 Hz fit under the same source recipe. These are evidence-based interpretations, not definitive run manifests; counts alone do not prove sampling rate.

The [author's issue 10 response](https://github.com/helme/ecg_ptbxl_benchmarking/issues/10) says the example output folder was updated after a scaler compatibility problem. Inspection shows the scaler statistics changed while the named main checkpoint did not. Therefore same-folder placement at current master does not establish identical normalization to the original weights. Prefer the original co-published companions for a controlled reconstruction candidate. Do not mix versions or silently refit the scaler. Numerical pairing must still be checked by a future reference-output test.

## 5. Input/preprocessing and runtime evidence

The [original experiment source](https://github.com/helme/ecg_ptbxl_benchmarking/blob/903cadc903772b7800fa17f1556c6a320de45fd3/code/experiments/scp_experiment.py) defaults to 100 Hz and folds 1–8/9/10. Original model configuration inherits 2.5-second crops, 125-sample evaluation stride and max aggregation. For ten seconds at 100 Hz: physical mV record `(1000,12)`; seven `(12,250)` evaluation crops at starts 0,125,...,750. WFDB/header order is preserved by the source loader. Verify lead names explicitly; no model-specific lead manifest is stored in the weights.

Use the saved original global scaler, physical mV units and float32 model inputs. No extra filtering is justified by this source path. These are reconstruction requirements inferred from original source plus artifact consistency, not a completed working adapter. The source notebook is a fine-tuning demonstration that changes the head and uses a different split; it is not a ready-made four-target inference program and was not executed.

The recovered [original environment](https://github.com/helme/ecg_ptbxl_benchmarking/blob/903cadc903772b7800fa17f1556c6a320de45fd3/ecg_env.yml) declares Python **3.7.4**, PyTorch **1.2.0**, fastai **1.0.59**, sklearn **0.21.3**, NumPy **1.17.2** and WFDB **2.2.1**. These align with the original scaler's serialized version. The later 3.8.6/PyTorch 1.4/fastai 1.0.61 environment is a later repository state, not proof of this artifact's original runtime. No new runtime was installed; no modern or Windows inference compatibility is claimed. Preserve Phase 1's environment.

## 6. Training dataset and usage terms

The [original acquisition script](https://github.com/helme/ecg_ptbxl_benchmarking/blob/903cadc903772b7800fa17f1556c6a320de45fd3/get_datasets.sh) names PTB-XL **1.0.1**. The original experiment protocol uses patient folds 1–8 for training, 9 for validation, 10 for test. Together with the artifact date, training-size consistency and archived labels, this supports a **1.0.1-era, 100 Hz candidate**. Exact training version, seed, training IDs and actual run configuration are not embedded in the checkpoint and are not independently proven. It is not a model verified as trained on PTB-XL 1.0.3.

Our current validation fold has 2,183 records; the archived validation arrays have 2,193. Do not align old/current data by row position. Reconcile ECG IDs, patient splits and release duplicate/label changes before evaluating on 1.0.3. No held-out test predictions were used for model selection in this investigation.

The weights are directly tracked in the author's GPL-3.0 repository, and the [original root LICENSE](https://github.com/helme/ecg_ptbxl_benchmarking/blob/903cadc903772b7800fa17f1556c6a320de45fd3/LICENSE) is identical to the current license. The maintainer explicitly presents exp0 weights and a standardizer as an example in [issue 1](https://github.com/helme/ecg_ptbxl_benchmarking/issues/1). No separate weight-specific license/model card, clinical approval or signed provenance declaration was found. Record repository-level GPL terms and attribution; do not assert a separate permissive weight grant. This evidence supports research-candidate consideration, not a clinical deployment claim.

## 7. Descriptive evaluation of archived validation outputs

Both author-supplied validation arrays are `(2193,71)`; labels are int64, scores float32 and finite in [0,1]. Original and current saved label matrices have identical values despite different serialization bytes. The unchanged saved predictions were analyzed against these labels using the recovered encoder order. AUROC was independently checked by rank-based and direct pairwise calculations.

| Target | Validation positives | AUROC | Precision at 0.5 | Recall at 0.5 | F1 at 0.5 |
|---|---:|---:|---:|---:|---:|
| SR | 1678 | 0.8933 | 0.8837 | 0.9958 | 0.9364 |
| AFIB | 151 | 0.9926 | 0.7717 | 0.9404 | 0.8478 |
| STACH | 83 | 0.9903 | 0.6552 | 0.9157 | 0.7638 |
| SBRAD | 64 | 0.9671 | 0.5052 | 0.7656 | 0.6087 |

**These are computations on the authors' archived predictions, not local inference or independent CardioGuard results.** Their association to this weight file comes from author packaging; exact output reproduction has not been demonstrated. No threshold was optimized. The fixed 0.5 threshold is descriptive only, not an approved operating point. SR's high prevalence and SBRAD's roughly 0.51 precision show why overall metrics or label coverage alone are insufficient. Sensitivity to calibration, annotation incompleteness and false contradictions must be evaluated independently before enabling a finding.

## 8. Legitimate recovery options and investigation bound

- Current master commit was rechecked and is unchanged. Fresh official releases/tags remain empty; issue 49 still has no response. Previous checks of all six official branches, historical author links and the full author-linked ZIP directory remain applicable; no new exp3 location was found. No random third-party checkpoint was used or downloaded.
- The author documents exp0 as a 71-label pretrained example with companion standardizer and a fine-tuning demonstration. This is an official alternative candidate, not evidence that exp0 equals exp3.
- An official training recipe exists: `code/reproduce_results.py`, exp3 rhythm definition, model configs, label selection, saved scaler and encoder routines. It trains many experiments and also ICBEB; it was not executed. Code availability does not guarantee bitwise reproduction of the missing historical weights because seed/run/hardware provenance and environment availability are incomplete.
- Exp3 remains recoverable in principle if the authors later supply its complete bundle. No author was contacted. The bounded investigation stops with the documented exp0 alternative; it does not continue an open-ended archive search.

## 9. Validation and repeatability

Existing tests: **7 passed, 5 upstream warnings, 9.71 seconds**. No Phase 1 source, scripts, tests, raw recordings, environment or dependency files changed. Static weight payloads, encoder ordering, scaler consistency, architecture shape checks and archive-derived validation calculations passed their stated checks.

Repeat only the offline audit, from the repository root:

```powershell
.\.venv\Scripts\python.exe artifacts/ptbxl_exp0_audit/inspect_artifacts.py
```

This reads downloaded artifacts and rewrites inspection.json; it performs no inference. Complete evidence and hashes are local in artifacts/ptbxl_exp0_audit/. **Stop before Phase 2.2.**
