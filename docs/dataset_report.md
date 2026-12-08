# Dataset report — closure audit

Audit date: 2026-11-07. This file was absent at audit start. Existing implementations, distributions and plots were preserved. Acquisition instructions remain in [dataset_documentation.md](dataset_documentation.md).

## Method and evidence

Read local `ptbxl_database.csv` through the existing loader, count SCP dictionary membership once per recording, and group positives by patient-aware folds. Join descriptions/group flags from `scp_statements.csv`. Recomputed frequencies for all 71 observed codes exactly match `data/reports/label_counts.csv`; all observed codes exist in the dictionary.

New aggregate evidence: [feasibility_counts.csv](../data/reports/feasibility_counts.csv) and [closure_audit.json](../data/reports/closure_audit.json). JSON records source metadata SHA-256 hashes and fresh read-only inspection of all six local waveforms. Labels and groups overlap.

| Measure | Local observation |
|---|---:|
| Recordings / unique patients | 21,799 / 18,869 |
| Distinct SCP codes | 71 |
| Multi-label recordings (existing exploration) | 21,090 |
| Patients assigned to multiple folds | 0 |
| Local unique recordings / waveform representations | 3 / 6 |
| Absent waveform representations | 43,592; intentionally not downloaded |

| Code | Meaning | All | Train 1–8 | Validation 9 | Test 10 | Zero/unknown likelihood |
|---|---|---:|---:|---:|---:|---:|
| SR | Sinus rhythm | 16,748 | 13,404 | 1,670 | 1,674 | 16,748 |
| AFIB | Atrial fibrillation | 1,514 | 1,211 | 151 | 152 | 1,466 |
| STACH | Sinus tachycardia | 826 | 661 | 83 | 82 | 822 |
| SBRAD | Sinus bradycardia | 637 | 509 | 64 | 64 | 637 |
| NORM | Normal ECG | 9,514 | 7,596 | 955 | 963 | 0 |
| STD_ | Non-specific ST depression | 1,009 | 807 | 101 | 101 | 1,009 |
| STE_ | Non-specific ST elevation | 28 | 22 | 3 | 3 | 28 |
| NST_ | Non-specific ST changes | 767 | 615 | 75 | 77 | 208 |
| NDT | Non-diagnostic T abnormalities | 1,825 | 1,461 | 182 | 182 | 0 |
| NT_ | Non-specific T-wave changes | 423 | 340 | 41 | 42 | 423 |
| LOWT | Low amplitude T waves | 438 | 350 | 44 | 44 | 438 |
| INVT | Inverted T waves | 294 | 235 | 30 | 29 | 294 |
| TAB_ | T-wave abnormality | 35 | 28 | 4 | 3 | 35 |

SR/AFIB/STACH/SBRAD are rhythm statements, not diagnostic superclasses. STD_/STE_/NT_/LOWT/INVT/TAB_ are form statements. NST_ and NDT belong to both diagnostic and form groups and map to STTC. Existing superclass counts: NORM 9,514; MI 5,469; STTC 5,235; CD 4,898; HYP 2,649. Categories are not disjoint.

## Waveform audit

All six available representations loaded successfully. Three are `(1000, 12)` at 100 Hz; three are `(5000, 12)` at 500 Hz. All last ten seconds, use mV, and have header order `I, II, III, AVR, AVL, AVF, V1, V2, V3, V4, V5, V6`. AVR precedes AVL. No NaN/infinity was observed. Combined sample range: -3.335 to 2.356 mV. These are three ECGs at two resolutions, not six independent recordings.

## Limitations

Zero means unavailable annotation likelihood according to [PhysioNet](https://physionet.org/content/ptb-xl/1.0.3/). Filtering by likelihood > 0 would erase all SR/SBRAD annotations. A missing code is not an exhaustively verified negative. No predictions or independent clinical adjudication were produced.

The first three records are not a representative quality study. Undownloaded waveforms are not corrupt records. The loader reports nonfinite values without automatically rejecting them; the downloader skips nonempty files without checksum validation. Existing schemas check structural constraints, not medical consistency or the exact standard-lead vocabulary. The seven tests establish basic behavior, not comprehensive malformed-input coverage or model readiness. These are Phase 2 validation requirements, not new features in this audit.
