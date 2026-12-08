# Phase 5.1 — local reference data audit

Audit date: 2026-11-08. All counts below come from local hash-verified files and the new offline audit. No dataset/waveform download, model execution, score-based cohort selection, clinical accuracy evaluation or threshold tuning was performed. [Machine label audit](../artifacts/phase51/label_mapping_audit.json) and [split audit](../artifacts/phase51/split_audit.json) retain source identity, catalog, membership lists/hashes, file inventories and limitations.

## Sources inspected and identity

The audit read PROJECT_STATUS; overview/scope/architecture/Phase 1 report and dataset interface; Phase 2–4 handovers; original model configuration/provenance; Phase 2.5 manifest/results; Phase 3.1–3.3 reports, guidelines, gold, metric definitions/results; and actual Phase 4.1–4.4 contracts/schemas/results/products. Historical documents remain historical. The Phase 1 report exists at [phase1_report.md](phase1_report.md).

Local current release: **PTB-XL 1.0.3**, 21,799 recordings, **18,869 unique patients**, with `ecg_id` and `patient_id` available on every audited row. All patient identifiers are integral-valued even where source CSV represents them with `.0`. Metadata SHA-256: `7600de9c1b27d181d850b3c6038a35d7c3ddb6bb33b702e3a20252a6859d216b`. SCP catalog SHA-256: `ad05b0b1fcae83bb1230755ad9cfc7c96f303feddc08a4a9ad5bdc9ca63bac8f`. Both agree with the pre-existing release audit and new before-change manifest. Catalog: 71 code/description entries; all 71 occur in current metadata. The complete descriptions and diagnostic/form/rhythm flags are in the label audit.

All 21,799 `recording_date` cells are nonempty; timezone/acquisition-clock assurance is not established. Raw report narrative is not used as a new parser corpus or reference gold. No report-to-ECG association is invented from narrative or row order.

## Exact target mappings

All four SCP catalog rows are rhythm statements (`rhythm=1.0`, diagnostic/form flags absent). Original saved encoder literals agree with the unchanged 71-class selected configuration; indices below are zero-based. No clinical phenotype is inferred merely from a matching name.

| SCP / actual description | Canonical finding | Encoder index | Rationale / status | Unsupported assumptions |
|---|---|---:|---|---|
| AFIB / atrial fibrillation | atrial_fibrillation | 4 | Exact source term, `exact_term_mapping` | Not independently confirmed episode/currentness/duration, severity or localization; AFLT/irregularity is not AFIB |
| SBRAD / sinus bradycardia | sinus_bradycardia | 59 | Exact source term, `exact_term_mapping` | Generic bradycardia/low rate does not establish sinus origin or a validated rate cutoff |
| SR / sinus rhythm | sinus_rhythm | 61 | Exact source term, `exact_term_mapping` | Does not establish a normal ECG, normal rate, absence of disease or a clinical negative for another target |
| STACH / sinus tachycardia | sinus_tachycardia | 62 | Exact source term, `exact_term_mapping` | Generic tachycardia/high rate does not establish sinus origin, severity, cause or a validated rate cutoff |

All four mappings are exact vocabulary correspondences; none is an independent clinical-ground-truth mapping. Five proposed substitutions are explicitly rejected: NORM→sinus_rhythm, AFLT→atrial_fibrillation, SARRH→sinus_rhythm, STACH→generic tachycardia, SBRAD→generic bradycardia. No actual target description was ambiguous. A separately fictional incomplete sinus description tests ambiguity rejection. ST/T, localization, severity, generic rate and other findings remain outside the four-target benchmark.

## Annotation support and missingness

Counts mean **SCP dictionary key listed**, including likelihood zero; they are not adjudicated clinical positives. Likelihood zero means unknown likelihood in the existing source convention, not an absent finding. Never turn an unlisted key into a clinical negative, infer negatives from NORM/another rhythm, or divide likelihood by 100 into clinical confidence.

| Code | Listed / all 21,799 | Train listed | Validation listed | Test listed | Unlisted / clinical unknown | Independently verified clinical negatives |
|---|---:|---:|---:|---:|---:|---:|
| AFIB | 1,514 | 1,211 | 151 | 152 | 20,285 | 0 established |
| SBRAD | 637 | 509 | 64 | 64 | 21,162 | 0 established |
| SR | 16,748 | 13,404 | 1,670 | 1,674 | 5,051 | 0 established |
| STACH | 826 | 661 | 83 | 82 | 20,973 | 0 established |

Likelihood distributions: AFIB 0:1466, 100:48; SBRAD 0:637; SR 0:16748; STACH 0:822, 50:2, 80:1, 100:1. Preserve these source values and count missing/ambiguous cases separately. Co-listed targets are inventoried without imposing mutually exclusive clinical states. Fractions in JSON use denominator 21,799 and are explicitly annotation-listing fractions, not disease prevalence. Without explicit appropriate negative ascertainment, confusion matrices/specificity/precision/F1/AUROC/AP for actual ECG findings are withheld. Independent reference/adjudication is not established for positive listings either.

## Actual folds and overlap

| Fold | Recordings | Role |
|---|---:|---|
| 1 | 2,175 | training |
| 2 | 2,181 | training |
| 3 | 2,192 | training |
| 4 | 2,174 | training |
| 5 | 2,174 | training |
| 6 | 2,173 | training |
| 7 | 2,176 | training |
| 8 | 2,173 | training |
| 9 | 2,183 | validation |
| 10 | 2,198 | final test |

| Partition | Recordings | Unique patients |
|---|---:|---:|
| Training 1–8 | 17,418 | 15,023 |
| Validation 9 | 2,183 | 1,942 |
| Test 10 | 2,198 | 1,904 |

Train/validation, train/test and validation/test each have **zero patient, recording and waveform-path intersection**. No duplicate recording IDs, duplicate metadata paths, multi-fold patients/recordings, malformed identifiers/folds or declared-role conflicts were found. No source fold was reassigned. This is metadata separation, not a waveform-content duplicate study or proof of actual pretrained exposure.

Original exp0 source uses train≤8, validation 9, test 10 on the **1.0.1-era** metadata. Applying that source filter to the saved official 1.0.1 metadata yields 17,441 training rows / 15,031 patients with nonempty annotations. Those source-protocol training IDs/patients have zero intersections with current validation/test IDs/patients. This corroborates the source design; no actual checkpoint-run training-ID/cache/exposure manifest is available. Do not assert the checkpoint trained on 1.0.3 or that current fold 10 is an independently unexposed test. The audit records `independent_test_established=false` and withholds independent test performance.

## Signal/output availability and parity reuse

Existing local waveforms comprise **16 header/signal pairs / 13 unique ECG IDs**: 13 at 100 Hz, three at 500 Hz. Training has three unique ECGs at both resolutions (six pairs); validation has ten at 100 Hz; test has zero pairs. Merely having a pair does not validate clinical signal quality. Full-cohort model scoring is unavailable from these local inputs. No additional recording is retrieved.

There are **12 saved inference report files for 11 unique ECGs**: ECG 1 is fold 3/training; ten Phase 2.5 unique ECGs are fold 9/validation. ECG 8 occurs in Phase 2.4 and Phase 2.5 files and is counted once. No saved fold-10 inference report is found in the audited inference directories. Each saved report's exact path/metadata/class order was checked against preserved sources; this phase does not use raw score values to select cases or design thresholds.

The preserved Phase 2.5 sample is ECG **8, 8251, 13041, 11079, 3273, 3401, 16116, 7045, 21388, 6233**, ten distinct patients, all validation fold 9. Its 710/710 archived probability comparisons remain numerical reproduction evidence. It may be reused for engineering replay/inventory, not representative diagnostic performance or an independent test. Phase 2.5 patient/checksum/probability details remain unchanged in its original manifest/results.

## Parser and engineering reference audit

Phase 3.1: 60 authored development reports. Phase 3.2: 80 synthetic reports / 93 claims, specification-driven development. Phase 3.3: 72 reports / 104 claims, internally authored prediction-blinded challenge; no independent human annotator/adjudicator or clinical corpus is established. Preserve its source-first and supplemental mention definitions and existing limitations. [Benchmark design](phase5_1_benchmark_design.md) reports the historical primary/supplemental baselines with exact denominators. All four phases' relevant original gold/results/source hashes remain checked.

Phase 4.2/4.3 use fictional association assertions, not authenticated real pairings; accepted records remain abstaining. Phase 4.4 has 60 known synthetic cases: 36 valid expected completions, 18 invalid inputs, five injected corrupted outputs and one injected execution failure. These subsets support engineering denominators only. Stage/outcome/claim counts are retained in `benchmark_readiness.json`; no clinical correctness rate or new overall accuracy was derived.

## Validation, preservation and reproducibility

The before-change manifest covers **365 existing files**: historical source/tests/configuration/docs/gold/results/model assets/raw recordings, root dependency files, 42 Phase 1 distribution METADATA files and legacy isolation configuration. Legacy package inventory separately records 27 versions. Final preservation permits only PROJECT_STATUS.md to change; new Phase 5 documentation goes into a new handover, leaving the Phase 4 handover and every historical report intact. This is an explicit scoped file/distribution inventory, not a byte hash of every Python-runtime binary. Final exact results and closure hashes are in [phase51_summary.json](../artifacts/phase51/phase51_summary.json).

Forty-one fictional tooling cases passed. The 79 focused tests passed in 6.98 s, including byte-identical regeneration of all five audit outputs and rejection of writes to historical artifact directories. The complete suite passed **974 tests (895 historical + 79 new), zero failures/skips, five existing WFDB/pandas warnings in 51.85 s**. Final preservation found **364/365 unchanged, only PROJECT_STATUS.md updated**, with all 42 captured Phase 1 distribution metadata files and 27 legacy versions preserved. No tests/guards from prior phases were changed. Existing cache plugins confirm saved loader/ECG1/ECG8 replay with no model weights loaded or forward execution. Exact results also appear in the closure summary and status.

Run from Windows PowerShell; all commands use the existing Phase 1 environment and local data. No installation/activation or manual download is needed. These commands were executed by the agent; the user only needs them to repeat the audit.

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')

# Read-only source audit; regenerates only Phase 5.1's five audit outputs.
.\.venv\Scripts\python.exe scripts\audit_benchmark_readiness.py

# Dedicated safeguards, including deterministic output comparison and preservation.
.\.venv\Scripts\python.exe -m pytest -q tests\test_benchmark_audit.py -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase51-focused-tests

# Complete existing + Phase 5.1 suite, with original verified-output replay guards.
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase51-full-tests
```

The protocol/freeze/before-change manifest and final closure summary are not regenerated by the audit. To compare generated audit output without replacing it, use `--output-dir .tmp\phase51-repeat`; the focused replay test compares every output byte to the saved five files. A changed historical source, source hash, encoder mapping or frozen protocol fails the audit. Missing binaries/full clinical references remain explicit blockers; this phase does not repair them by downloading, inferring labels or altering source behavior.

## Verdict and limits

Phase 5.1 reference/design closure is complete. Metadata inventory, synthetic parser baselines and integration/pipeline engineering metrics are supportable within their stated units. Actual ECG diagnostic metrics, independent clinical NLP generalization and clinical supported/contradicted accuracy remain blocked or inapplicable. Dates/patient splits do not authenticate report pairing or checkpoint exposure. No clinical reliability follows from numerical parity or passing software tests. Stop at Phase 5.1.
