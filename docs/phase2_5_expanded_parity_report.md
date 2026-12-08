# Phase 2.5 — expanded historical prediction parity

Experiment: 2026-11-07. Final closure: 2026-11-08 (Asia/Kolkata). **Passed on 10 validation ECGs from 10 distinct patients, including ECG 8. All 710 probability comparisons pass the unchanged Phase 2.4 tolerance. Stop after Phase 2.5.** This is engineering numerical reproduction; no accuracy, clinical validity, calibration or clinical verdict is established.

## Evidence and scope

Inspected PROJECT_STATUS.md, phase2_handover.md, the Phase 2.4 report, actual reconciliation/reference JSON, the unchanged Phase 2.3 entry point/preprocessing/inference and Phase 2.4 research helpers. All earlier recorded evidence hashes were intact before work. Earlier artifacts remain historical records and were not regenerated or overwritten.

- [Frozen sample manifest](../artifacts/ptbxl_exp0_runtime/phase25_sample_manifest.json): seed, identities, historical rows, ranking rationale, input roots and hashes of protected earlier code/artifacts.
- [Expanded numerical comparison](../artifacts/ptbxl_exp0_runtime/phase25_reference_parity.json): every input hash, identity result, all 71 actual/reference scores and differences, four target comparisons, exclusions and aggregates.
- [Download ledger](../artifacts/ptbxl_exp0_runtime/phase25_downloads.json): every requested URL, retained destination, body size/hash, HTTP evidence and reused file. Also records the local metadata copy.
- [Execution ledger](../artifacts/ptbxl_exp0_runtime/phase25_execution_manifest.json): the frozen manifest hash, completion timestamps and individual inference report hashes. Reports are under phase25_records/.
- [Final validation and preservation](../artifacts/ptbxl_exp0_runtime/phase25_summary.json): test result and final file/hash inventory.

## 1. Selection was frozen before inference

Candidate pool: the **2,183** uniquely reconciled historical/current validation records from Phase 2.4. Retain ECG 8 first. For every other candidate compute SHA-256 of the ASCII string `CardioGuard-Phase2.5|20261107|<canonical ecg_id>`. Rank by ascending hexadecimal digest, then integer ECG ID for ties. Traverse that order and select the first nine patients not already selected. No annotation, archived score, waveform availability or outcome enters the ranking. Failed identity/checksum checks do not trigger replacement sampling.

Seed: **20261107**. The algorithm uses SHA-256 ranking rather than a Python-version-dependent random shuffle. Reversing candidate input order or adding unused prediction/label fields leaves the selection unchanged in tests.

Manifest written at **2026-11-07T17:00:11.243857+00:00**, before downloads/inference. The first inference completion was 17:02:59 UTC and the last was 17:04:04 UTC. Frozen manifest SHA-256: **ad58d6748786c0a58fdea195e771d5cc5b879d68f77e243ee69adf0d5d8d05e8**. It is written exclusively and checked rather than replaced on repeat runs.

| Order | ECG ID | Patient ID | Archived row, zero-based | Rationale |
|---:|---:|---:|---:|---|
| 1 | 8 | 11275 | 0 | Retain verified Phase 2.4 anchor |
| 2 | 8251 | 12459 | 934 | Seeded ranking; unused patient |
| 3 | 13041 | 702 | 1431 | Seeded ranking; unused patient |
| 4 | 11079 | 11908 | 1235 | Seeded ranking; unused patient |
| 5 | 3273 | 1040 | 403 | Seeded ranking; unused patient |
| 6 | 3401 | 7511 | 419 | Seeded ranking; unused patient |
| 7 | 16116 | 14499 | 1734 | Seeded ranking; unused patient |
| 8 | 7045 | 19599 | 821 | Seeded ranking; unused patient |
| 9 | 21388 | 9032 | 2172 | Seeded ranking; unused patient |
| 10 | 6233 | 18411 | 732 | Seeded ranking; unused patient |

All ten patients are distinct. All selected records are validation fold 9 in both releases, with exact ECG ID, patient ID, fold and filename agreement. The historical mapping is reconstructed again from pinned source-defined filtering, actual 1.0.1 metadata and exact full archived label-matrix equality through the unchanged Phase 2.4 helpers. Prediction rows are looked up by verified ECG ID, never by current metadata position.

## 2. Historical waveform identity and exact downloads

Retrieved the [published historical checksum text](https://physionet-open.s3.amazonaws.com/ptb-xl/1.0.1/SHA256SUMS.txt), **8,298,464 bytes**, SHA-256 **2be684997575c9e8a006a6bc15ba0eb89a1b7ddfd585be39c19b103c7eb56ea3**. Its first 32,768 bytes exactly match the pinned Phase 2.4 excerpt. Full text is needed because the seeded sample spans ECG IDs 8–21388. This is a checksum listing, not waveform data. Its HTTP headers and each waveform response are retained under phase25_metadata/.

Fetched only the following nine exact **PTB-XL 1.0.3 100 Hz** pairs. Every link below is a file actually downloaded. Original ECG 8 files were reused without another waveform request.

| ECG | Exact header URL | Header bytes | Exact signal URL | Signal bytes |
|---:|---|---:|---|---:|
| 8251 | [records100/08000/08251_lr.hea](https://physionet.org/files/ptb-xl/1.0.3/records100/08000/08251_lr.hea) | 605 | [08251_lr.dat](https://physionet.org/files/ptb-xl/1.0.3/records100/08000/08251_lr.dat) | 24000 |
| 13041 | [records100/13000/13041_lr.hea](https://physionet.org/files/ptb-xl/1.0.3/records100/13000/13041_lr.hea) | 603 | [13041_lr.dat](https://physionet.org/files/ptb-xl/1.0.3/records100/13000/13041_lr.dat) | 24000 |
| 11079 | [records100/11000/11079_lr.hea](https://physionet.org/files/ptb-xl/1.0.3/records100/11000/11079_lr.hea) | 599 | [11079_lr.dat](https://physionet.org/files/ptb-xl/1.0.3/records100/11000/11079_lr.dat) | 24000 |
| 3273 | [records100/03000/03273_lr.hea](https://physionet.org/files/ptb-xl/1.0.3/records100/03000/03273_lr.hea) | 592 | [03273_lr.dat](https://physionet.org/files/ptb-xl/1.0.3/records100/03000/03273_lr.dat) | 24000 |
| 3401 | [records100/03000/03401_lr.hea](https://physionet.org/files/ptb-xl/1.0.3/records100/03000/03401_lr.hea) | 598 | [03401_lr.dat](https://physionet.org/files/ptb-xl/1.0.3/records100/03000/03401_lr.dat) | 24000 |
| 16116 | [records100/16000/16116_lr.hea](https://physionet.org/files/ptb-xl/1.0.3/records100/16000/16116_lr.hea) | 610 | [16116_lr.dat](https://physionet.org/files/ptb-xl/1.0.3/records100/16000/16116_lr.dat) | 24000 |
| 7045 | [records100/07000/07045_lr.hea](https://physionet.org/files/ptb-xl/1.0.3/records100/07000/07045_lr.hea) | 605 | [07045_lr.dat](https://physionet.org/files/ptb-xl/1.0.3/records100/07000/07045_lr.dat) | 24000 |
| 21388 | [records100/21000/21388_lr.hea](https://physionet.org/files/ptb-xl/1.0.3/records100/21000/21388_lr.hea) | 591 | [21388_lr.dat](https://physionet.org/files/ptb-xl/1.0.3/records100/21000/21388_lr.dat) | 24000 |
| 6233 | [records100/06000/06233_lr.hea](https://physionet.org/files/ptb-xl/1.0.3/records100/06000/06233_lr.hea) | 608 | [06233_lr.dat](https://physionet.org/files/ptb-xl/1.0.3/records100/06000/06233_lr.dat) | 24000 |

Nine new pairs occupy **221,411 bytes**. Together with the checksum text, downloaded response bodies total **8,519,875 bytes**; HTTP response-header evidence is separate. No full dataset, 500 Hz waveform or test-fold waveform was downloaded.

New pairs are under **data/raw/ptb-xl-phase25/records100/**; ECG 8 remains under data/raw/ptb-xl/. The dedicated root keeps Phase 2.4's original local-input inventory and tests reproducible. The already-audited current metadata CSV was copied locally, byte-for-byte, to that new root: **6,594,879 bytes**, SHA-256 **7600de9c1b27d181d850b3c6038a35d7c3ddb6bb33b702e3a20252a6859d216b**. It was not downloaded again, edited or replaced with another release. The existing entry point supports --data-root and requires this same audited hash. Both initial and cached audit execution verify the metadata copy.

Every header and signal below matches its **published 1.0.1** checksum exactly. Identity therefore includes historical byte equality, not just similar labels or filenames.

| ECG | Header SHA-256 | Signal SHA-256 | Historical identity |
|---:|---|---|---|
| 8 | 76578466fc1fb3813652a5642380b7eafb23aa5ad88aa1acb7217eb9b1d05941 | 8fbb29fe211d4fbfd718111c459efdcb6788bb5e9598a30961d98d54c7d490e7 | Verified |
| 8251 | aa0d57d270eb5b02ce204e9fd1b46e62736511de6bb69fad15aa6a2436f9fa99 | 001a006146babbaad91335e4200452adf5866de7f6848f3d13678ffc100c3acb | Verified |
| 13041 | 4c4b5850fa03e774a79137e663d47a65c5e8265dcf2599df6ad87ca65e44a37b | e780bedd845c9610f129cb6c3c355a2c45db83e81d5d9c16ce99542a3c4255fd | Verified |
| 11079 | c867a0ca0d39d2fb4b9c5744e4939c787044e27ff174f313063b06a92e7b71f8 | 6c9c15fbe71e4a039ab53e14e396e6949f2db4a5ad3a6ed8113f0092cf615808 | Verified |
| 3273 | 6c05511cfae24cc7573bfa5d4fd832f2fb3c791d18a801ef5e266ca7a72d2a28 | 94e1d4103f9e61d98d7c1851771a814894dc9a14f8a3f95bf9a9f0fdf4e5746e | Verified |
| 3401 | 6d61e07a0997a151813a61966e0efd5d8099b93db6def009e74f1ade3d2f3b13 | de0a74cf906613e64b6e041adc362bd84761ed196d287482007797ed9e15eb8a | Verified |
| 16116 | 3f5081ce4757711a68504020f8931b70bae2da2a73a86a1703f55ed4d042981e | 841a05764ce63fc0cb14cc5b487278509e120ff7e59966e2d4aa2537fa8e5600 | Verified |
| 7045 | 025b1fe2ee80bb18502d53a1a3d629d12b3793e8fb466a10d029cdea1f30f389 | 5e46fa43364cb21deccde3a0e221c2d393302e7feff42cc24cb18080b34c6de0 | Verified |
| 21388 | e6e2dd30aed5fe465281e98968f49fc5f15a3a74fea9f50c94d6b98d04ad5d2f | 3d52b91044c92dd37b7816f023e49e7c30fbfe3c62cce6186693907345c5f54f | Verified |
| 6233 | 1fc2a8240e983fecf8e92f96435d1a88fdda035f1efd583dc772712c638fd417 | 0e59170e98d65350f295e5d12af5e9f4a0049ec9b2eeddda8e107505cccaa7e8 | Verified |

The downloader writes new files exclusively, checks existing files without replacing them, verifies downloaded hashes before installing inputs, and records retrieval failures. All ten selected records were independently eligible; **zero exclusions or replacement records** occurred. Missing/ambiguous identity, changed fold/patient/path/row, missing checksums, mismatched bytes, invalid metadata or failed inference would instead produce an explicit exclusion. Mismatching probabilities remain discrepancies in the report.

## 3. Unchanged inference and actual numerical results

Every ECG was executed through the existing **scripts/run_single_record_inference.py**, in the existing isolated Python 3.7.4 runtime. Model weights, architecture, scaler, encoder, dependency environments, preprocessing, crop extraction and aggregation were unchanged. Existing hash checks and strict loading remain active.

All ten passed the entry point's 100 Hz, (1000,12), physical mV, exact lead-order and finite-signal checks. Seven crops per ECG used the original scaler and source-defined preprocessing; per-crop sigmoid probabilities were aggregated by classwise maximum. Individual reports retain raw input hashes, input validation, seven logits/probability rows and full 71-output aggregates.

**Tolerance remains rtol=1e-5 and atol=1e-6**, with `abs(actual-reference) <= 1e-6 + 1e-5*abs(reference)` required separately for all 71 classes. It was inherited unchanged from Phase 2.4 and fixed in the frozen manifest before comparison. No tolerance adjustment occurred.

| ECG | Patient | Historical row | Maximum absolute difference | Mean absolute difference | Classes passing |
|---:|---:|---:|---:|---:|---:|
| 8 | 11275 | 0 | 1.788139343262e-7 | 1.087970235499e-8 | 71 / 71 |
| 8251 | 12459 | 934 | 1.862645149231e-7 | 1.413916489367e-8 | 71 / 71 |
| 13041 | 702 | 1431 | 3.576278686523e-7 | 3.672909808532e-8 | 71 / 71 |
| 11079 | 11908 | 1235 | 6.705522537231e-8 | 3.958124976447e-9 | 71 / 71 |
| 3273 | 1040 | 403 | 1.564621925354e-7 | 2.932186541809e-9 | 71 / 71 |
| 3401 | 7511 | 419 | 2.682209014893e-7 | 2.797303711983e-8 | 71 / 71 |
| 16116 | 14499 | 1734 | 2.980232238770e-7 | 1.329781090250e-8 | 71 / 71 |
| 7045 | 19599 | 821 | 1.341104507446e-7 | 8.051624093587e-9 | 71 / 71 |
| 21388 | 9032 | 2172 | 4.172325134277e-7 | 2.743835351102e-8 | 71 / 71 |
| 6233 | 18411 | 732 | 2.980232238770e-7 | 1.335822546631e-8 | 71 / 71 |

Aggregate over **710 individual probabilities**, not an average of selected targets: maximum absolute difference **4.172325134277344e-7**, mean absolute difference **1.58757327945488e-8**. **710 pass, zero fail.** No tolerance-exceeding discrepancy was observed. The small differences do not establish their hardware/batch-kernel cause; archived device/run details remain incomplete.

## 4. Four selected targets

Exact saved encoder indices: AFIB=4, SBRAD=59, SR=61, STACH=62. The following are absolute probability differences, not diagnoses or performance estimates. Every cell passes the fixed numerical tolerance. Machine-readable records also contain both original and reconstructed scores and each permitted numerical error.

| ECG | AFIB difference | SBRAD difference | SR difference | STACH difference |
|---:|---:|---:|---:|---:|
| 8 | 4.038156475872e-10 | 1.047737896442e-9 | 0 | 1.367880031466e-9 |
| 8251 | 9.895302355289e-9 | 1.713633537292e-7 | 1.192092895508e-7 | 4.016328603029e-9 |
| 13041 | 1.091393642128e-10 | 2.793967723846e-9 | 0 | 2.095475792885e-9 |
| 11079 | 2.590240910649e-9 | 5.401670932770e-8 | 0 | 1.717125996947e-9 |
| 3273 | 1.728039933369e-11 | 2.153683453798e-9 | 0 | 2.364686224610e-11 |
| 3401 | 6.519258022308e-9 | 0 | 0 | 5.029141902924e-8 |
| 16116 | 1.396983861923e-8 | 0 | 0 | 0 |
| 7045 | 4.423782229424e-9 | 2.747401595116e-8 | 0 | 1.426087692380e-9 |
| 21388 | 1.192092895508e-7 | 6.402842700481e-10 | 6.984919309616e-10 | 0 |
| 6233 | 2.473825588822e-10 | 1.688022166491e-9 | 0 | 5.820766091347e-10 |

Per-target maximum differences across the sample: AFIB **1.1920928955078125e-7**, SBRAD **1.7136335372924805e-7**, SR **1.1920928955078125e-7**, STACH **5.029141902923584e-8**. Per-target means and all-class aggregates are in the JSON.

## 5. Repetition, tests and preservation

Each unchanged inference command executed its normal repeated forward checks and original-source-path witness on the same ECG. All ten had **zero local repeat differences** for logits, crop probabilities and aggregate probabilities; all ten source-path comparisons passed. These repetitions add no unique validation ECGs.

Repeated audit execution checks the frozen source hashes, historical checksums, current metadata, raw input files and saved inference-report hashes, then recomputes all archived comparisons. Hash-verified Phase 2.5 inference reports are reused for efficient replay; cached reports are never accepted on filename alone. The stable numerical-results SHA-256 was identical across repeats: **a7f6512ee562cd85906fa73d32730251efaf2ca540af44342769512021689011**. This distinguishes repeatable comparison from rerunning model computation; the latter's within-command repeats are recorded separately.

**Final closure: 107 tests passed, zero failures/skips, five existing upstream warnings, in 75.25 seconds.** The initial full run had also passed all 107 tests in 42.26 seconds. All 76 earlier tests remain unchanged and pass; 31 Phase 2.5 tests/parameter cases cover deterministic selection, patient uniqueness, actual smaller sample counts, the total limit, identity/path/row checks, checksum rejection, metadata-copy identity, non-overwriting retrieval, correct ECG-ID reference lookup, all-class differences, explicit exclusions, discrepancy reporting and actual frozen-sample/cached-audit reproducibility.

Closure follows the instruction to reuse valid saved outputs: the opt-in [test cache guard](../scripts/phase25_test_cache.py) supplies the hash-verified ECG 8 report to the legacy Phase 2.4 test's subprocess call, rather than executing ECG 8 inference again. It verifies manifest/report hashes, both historical file checksums and the current metadata, and writes only pytest-temporary report copies. No earlier test or inference implementation is modified and no tests are skipped. Phase 2.5 replay tests prohibit any inference subprocess and recompute the same archived comparisons twice from verified saved reports. The earlier ECG 1 smoke test and strict-loading tests execute their established paths; ECG 1 is outside this ten-record validation experiment. No selected validation ECG was re-inferred and nothing was downloaded during closure.

All original model/scaler/encoder bytes, raw recordings, Phase 1–2.4 implementations/reports, requirements/configuration and dependency environments remain preserved. Only the requested status/handover documents changed among pre-existing files. The final baseline check and unchanged runtime-package inventory are in phase25_summary.json.

Created code: src/cardioguard/expanded_parity.py (research selection/identity/summary helpers), scripts/audit_expanded_parity.py (bounded audit orchestration), tests/test_expanded_parity.py and scripts/phase25_test_cache.py (opt-in test support). Closure changes only the Phase 2.5 orchestrator's list of Phase 2.5 support filenames excluded from its earlier-source snapshot, so the new guard does not alter the frozen selection or its protected-source hashes. Created evidence: sample manifest, expanded comparison, download/execution ledgers, ten phase25_records reports, historical checksum text and HTTP responses, nine current 100 Hz pairs plus the exact local metadata copy, this report and final validation summary. No existing inference implementation was edited.

## 6. Exact Windows PowerShell commands

Everything above is already executed here. No manual installation or dependency changes are required. To repeat the numerical audit from the existing evidence, with no downloads or new sample:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.venv\Scripts\python.exe scripts/audit_expanded_parity.py audit
```

Initial sample preparation, retrieval and inference are already complete. With intact evidence, audit checks and reuses all ten outputs and recomputes their comparisons. Repeat the complete suite using the preserved Phase 1 environment and cache guard:

```powershell
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache --basetemp=.tmp\phase25-repeat-tests
```

## 7. Verdict and remaining limits

**Phase 2.5 complete: 10 selected, 10 independently verified, 10 compared, zero excluded, all 710 outputs within the unchanged tolerance.** ECG 8 remains included. No additional unique validation ECGs were inferred beyond this frozen set.

This bounded, metadata-selected sample is not a representative clinical cohort or evidence of accuracy, class coverage, calibration or deployment reliability. Historical labels remain annotations rather than complete clinical truth. Original run/seed/device/cache provenance remains incompletely documented, although historical input bytes and numerical output agreement now have concrete evidence on these ten ECGs. Other retained validation ECGs remain untested by this experiment. No test-fold waveform evaluation, training, fine-tuning, threshold optimization, NLP, clinical evidence alignment or application work occurred. Clinical findings and verification verdicts remain disabled. **Stop after Phase 2.5; Phase 2.6 requires a separate instruction.**
