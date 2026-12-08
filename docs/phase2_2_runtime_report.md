# Phase 2.2 — exp0 selection, isolated runtime and strict loading

Date: 2026-11-07. **Phase 2.2 loading objectives passed. Stop before Phase 2.3.** The user explicitly selected the original official May 2020 exp0 XResNet1d101 bundle, replacing exp3 as the active development selection. Exp3 remains a blocked alternative with its earlier audit/provenance evidence intact.

## Milestones — deliberately separate

| Milestone | Actual status |
|---|---|
| Official exp0 artifacts recovered | Complete in Phase 2.1B; existing files reused |
| Selected artifact hashes verified | Passed for weights, original scaler and original encoder; no replacements downloaded |
| Isolated runtime installed | Passed: native Windows x64, portable CPython 3.7.4, CPU loading subset |
| Original model strictly loaded | Passed: 1,226 state entries, zero missing/unexpected keys |
| Final head dimension / full encoder order | Passed: 71 outputs and all 71 class names preserved |
| Original scaler / encoder deserialized | Passed in real sklearn 0.21.3; state exactly matches the offline audit |
| Full historical training environment reproduced | Not claimed; unrelated training/NLP/vision dependencies omitted |
| ECG inference / reference-output parity verified | **Not performed**; no forward pass, signal processing or inference |
| Findings enabled / calibration / clinical validation | **Not performed** |

Machine-readable evidence: [loading_result.json](../artifacts/ptbxl_exp0_runtime/loading_result.json), [installed_packages.json](../artifacts/ptbxl_exp0_runtime/installed_packages.json), [dependency_check.json](../artifacts/ptbxl_exp0_runtime/dependency_check.json).

## 1. Inspection and pinned bundle

Read PROJECT_STATUS.md, phase2_handover.md, model_selection_decision.md, model_recovery_investigation.md, the exp0 artifact manifest and offline inspector. Inspected existing pyproject/requirements, Phase 1 interpreter configuration and the original architecture, head helper and historical environment declaration. Only global Python 3.14 was registered; no conda/uv/docker command was found. No existing runtime path was assumed.

Canonical active bundle specification: [selected_bundle.json](../configs/exp0/selected_bundle.json). Original source commit: `903cadc903772b7800fa17f1556c6a320de45fd3`.

| Artifact | Verified SHA-256 |
|---|---|
| Original named weights | ca52f8c81308d9fb07ccbfca2a0f53db9007e8fb5c5de3c28b382d05d6c087cb |
| Original scaler | 3c5273f9b2375fcb8605382219b9f8b823d2cbb22334dccc6d3bc870b7f9173d |
| Original encoder | d7d209e072c4c09500a53f6d86b7671f73fc3a11a639153dec7bfefd3037a25b |

The named weight file is under artifacts/ptbxl_exp0_audit/output/exp0/models/fastai_xresnet1d101/models/. Original companion files are recovery_sources/original_standard_scaler.pkl and original_mlb.pkl, not the later master scaler. The loader verifies these hashes and original architecture/helper hashes before importing model code. Missing/mismatched artifacts stop the process; setup never fetches model replacements.

## 2. Environment actually installed

Runtime executable: `.runtime/exp0/python/python.exe`. This is a project-local portable Python distribution configured with a restricted python37._pth, not the Phase 1 .venv or a registered system installation. Its isolated flag is true; sys.path contains only this runtime and the pinned official model source directory. No PATH/registry/global package modifications were made.

| Component | Installed version |
|---|---|
| CPython | 3.7.4, Windows x64 embeddable distribution |
| PyTorch | 1.2.0+cpu, official Windows CPU wheel |
| fastai | 1.0.59, built from unmodified official source distribution |
| scikit-learn | 0.21.3 |
| NumPy / SciPy | 1.17.2 / 1.3.1 |
| pandas / matplotlib | 0.25.2 / 3.1.1 |
| WFDB | 2.2.1, built from unmodified official source distribution |
| fastprogress / joblib | 0.1.21 / 0.13.2 |
| pip / setuptools / wheel | 24.0 / 41.4.0 / 0.33.6 |
| pytest-runner build helper | 5.1 |

All 27 installed distribution versions are in [installed-runtime.txt](../configs/exp0/installed-runtime.txt). The complete 28-file download specification is [downloads.lock.json](../configs/exp0/downloads.lock.json), with exact package/archive versions, source URLs, sizes and SHA-256 digests. PyPI package digests were checked against publisher metadata. Python/PyTorch downloads were pinned from official HTTPS sources; their recorded hashes identify the recovered bytes. Bootstrapping pip 24.0 differs from the original installer version but does not replace the original computation-library versions. The CPU build intentionally avoids the historical CUDA runtime; model architecture and parameters remain unchanged.

Sources: [Python 3.7.4 release](https://www.python.org/downloads/release/python-374/), [official PyTorch CPU wheel index](https://download.pytorch.org/whl/cpu/torch/), [original author environment](https://github.com/helme/ecg_ptbxl_benchmarking/blob/903cadc903772b7800fa17f1556c6a320de45fd3/ecg_env.yml).

## 3. Strict checkpoint loading result

The verifier imports xresnet1d.py and basic_conv1d.py directly from the recovered, hash-checked historical source. It instantiates the official constructor with the original wrapper settings: 12 input channels, 71 classes, kernel size 5, head hidden width 128 and dropout 0.5. No source patch, framework substitution, output-head replacement or weight conversion was needed.

The checkpoint is loaded on CPU, and its `model` dictionary is passed to `load_state_dict(..., strict=True)`. The `opt` optimizer state is not used. Result:

- Missing keys: `[]`.
- Unexpected keys: `[]`.
- Model state entries: 1,226.
- Final layer weight: `[71,128]`; out_features: 71.
- Negative checks: removing `0.0.weight` raises a missing-key RuntimeError; adding `__unexpected_audit_parameter__` raises an unexpected-key RuntimeError.
- Exact original state is reloaded after the negative probes. Only in-memory test dictionaries are altered; artifact files and stored parameters are unchanged.

No strict=False path exists. No forward pass was executed, including synthetic forward tests. Thus output-head dimensionality is verified, but numerical inference behavior is not.

## 4. Original scaler and encoder results

Real sklearn 0.21.3 deserialization succeeded without fitting or patching either artifact. All 71 ordered class names exactly match the recovered offline audit. Target indices are **zero-based**: AFIB=4, SBRAD=59, SR=61, STACH=62.

Exact scaler state matched:

- mean_: `[-0.0008197140693385297]`
- var_: `[0.0557998598653823]`
- scale_: `[0.23621993960159735]`
- n_samples_seen_: `209292000`
- with_mean and with_std: true.

No signal transform or preprocessing pipeline was created or called.

## 5. Windows/build limitations and resolved issues

Windows native loading succeeded with the original core versions. No model-load DLL/architecture blocker remains for this tested path. An initial read-only WSL status check returned access denied; no Linux installation or configuration was attempted because Windows worked.

FastAI 1.0.59 and WFDB 2.2.1 are source-only releases on PyPI. They were built locally without source changes, using the installed historical setuptools/wheel. FastAI setup required pytest-runner 5.1; that build helper was pinned after the first metadata attempt failed. The initial binary-only WFDB search failed, then its official source release installed successfully. Temporary directories were kept within the project. These resolved setup attempts are not reported as successful first attempts.

**Dependency metadata remains intentionally incomplete for the full FastAI distribution.** `pip check` returns nonzero for nine declarations: beautifulsoup4, bottleneck, numexpr, nvidia-ml-py3, pillow, spacy, torchvision, nose, and the legacy sklearn shim package. Actual scikit-learn 0.21.3 is installed and its artifact loading passes. NLP/vision/training features and other WFDB features are not validated by this loading subset. Setup uses --no-deps with a pinned import-path subset rather than silently installing unrelated modern packages. See [dependency_check.txt](../artifacts/ptbxl_exp0_runtime/dependency_check.txt). This is a recorded limitation, not a clean full-environment dependency check.

## 6. Exact PowerShell commands

The runtime is already installed and verified here. To repeat strict loading from the repository root:

```powershell
.\.runtime\exp0\python\python.exe scripts/verify_exp0_loading.py
```

To reproduce setup using the checked-in specification (bootstrap Python 3.11+; current host is 3.14.7):

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_exp0_runtime.ps1
```

This process-local execution-policy option does not change system policy. Setup checks existing model hashes, downloads/verifies only runtime packages, creates .runtime/exp0, installs offline from the pinned downloads, then verifies strict loading. Its repeat run on the already prepared runtime completed successfully. It is not a claim of testing installation on a second clean machine. Individual package requirements and installation flags are visible in setup_exp0_runtime.ps1 and requirements-loading.txt. No model training command is invoked.

Run the complete project suite using the preserved Phase 1 environment:

```powershell
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.tmp\phase22-review-tests
```

## 7. Tests, files and preservation

**11 tests passed, 5 warnings, 18.26 seconds.** This includes all seven original tests and four new artifact/strict-loading tests. Warnings are existing WFDB/pandas deprecations in the preserved Phase 1 environment. New tests cover actual selected hashes, rejection of a corrupted artifact, exact 71-class/index contracts and a subprocess integration run in the isolated runtime, including strict missing/unexpected-key rejection and real scaler/encoder loading.

Created: this report; configs/exp0/{selected_bundle.json,requirements-loading.txt,downloads.lock.json,installed-runtime.txt}; scripts/{prepare_exp0_runtime.py,setup_exp0_runtime.ps1,verify_exp0_loading.py}; tests/test_exp0_loading.py; runtime evidence under artifacts/ptbxl_exp0_runtime/. Local interpreter/downloads are ignored under .runtime/.

Updated: PROJECT_STATUS.md, phase2_handover.md, model_selection_decision.md, scope/feasibility pointers, README and .gitignore. Existing package source, original scripts/tests, raw signals, selected model artifacts, global Python packages and Phase 1 dependencies remain unchanged. No full waveform dataset was downloaded.

## 8. Remaining gates and stop

No blocker remains for the demonstrated strict-loading task. Full historical dependency closure, ECG adapter/forward behavior, reference-output parity, exact training IDs/version reconciliation, calibration, independent evaluation and clinical validity remain unverified. Neither a successful load nor the earlier archived predictions enables a clinical finding.

**Phase 2.2 complete for its stated loading scope. Phase 2.3 and all later work require a separate instruction.**
