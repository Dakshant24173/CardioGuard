# Research scope — Phase 1 closure

Decision date: 2026-11-07. The intended vocabulary is finalized below; detection is not yet implemented. Model evidence and technical decisions are in [feasibility_report.md](feasibility_report.md); measured results are in [dataset_report.md](dataset_report.md).

## Selected initial findings

Counts were recomputed from local PTB-XL 1.0.3 SCP dictionary membership and agree with the existing report. Labels overlap. Zero likelihood means unknown likelihood, not a negative annotation; see [PhysioNet metadata semantics](https://physionet.org/content/ptb-xl/1.0.3/).

| Normalized finding | SCP reference | Records | Feasibility | Inclusion and limitation |
|---|---|---:|---|---|
| `sinus_rhythm` | SR | 16,748 | Medium | Direct rhythm label. Does not establish normal rate, normal ECG or absence of abnormalities; requires a validated SR model output. |
| `atrial_fibrillation` | AFIB | 1,514 | Medium | Direct rhythm label and candidate heads. Ten seconds cannot rule out intermittent AF outside the recording; flutter/artefact and model errors remain possible. |
| `sinus_tachycardia` | STACH | 826 | Medium | Direct sinus-subtype label, not every fast rhythm. Rhythm/rate evidence requires independent validation. |
| `sinus_bradycardia` | SBRAD | 637 | Medium | Direct sinus-subtype label, not every slow rhythm, conduction disorder or age-dependent clinical interpretation. |

These four are the six-week targets, conditional on classwise validation. Phase 2.2 formally selected the official exp0 71-label XResNet1d101 bundle; strict loading passed, but ECG inference and clinical findings are not enabled. Use its verified target subset without changing the 71-output head. Exp3 remains a blocked alternative; Ribeiro is not selected. Do not infer SR from low abnormality scores. See model_selection_decision.md and phase2_2_runtime_report.md.

Generic `tachycardia`/`bradycardia` claims require validated rate evidence and a defined reference protocol; they are not aliases for STACH/SBRAD. Rate extraction and clinical cutoffs are not implemented or finalized here.

## Deferred or excluded findings

| Finding | Local annotation support | Initial decision |
|---|---|---|
| Normal sinus rhythm (normal-rate sinus) / entirely normal ECG | NORM 9,514; joint SR+NORM 8,204 | Exclude both broader verdicts. SR occurs without NORM in 8,544 records. SR does not establish normal rate; SR+NORM is not a validated rate assessment, and sinus rhythm alone does not establish an entirely normal ECG. |
| Non-specific ST depression | STD_ 1,009 | Defer form-model extension. The selected rhythm head cannot predict it; no independent lead-level measurements exist in the current pipeline. |
| Non-specific ST elevation | STE_ 28; only 3 validation and 3 test positives | Exclude initial implementation: sparse evaluation support, no equivalence to STEMI or acute injury. |
| Non-specific ST changes | NST_ 767 | Defer broad finding; cannot establish elevation/depression, cause, leads or severity. |
| T-wave abnormalities | NDT 1,825; LOWT 438; NT_ 423; INVT 294; TAB_ 35 | Defer. Distinct overlapping definitions; NDT/NT_ do not establish inverted T waves. The selected head has no T-wave output. |
| Broad ST/T change | STTC superclass 5,235 | Exclude as evidence for specific ST or T claims: combined diagnostic category, not a morphology measurement. |
| Lead localization, severity, acute ischemia/infarction, harm prediction | Some codes contain regional/disease descriptions | Exclude: descriptions do not provide independent lead measurements, severity references or outcome validation. |

Other outputs remain outside the initial vocabulary even if a model exposes them. Preserve out-of-scope claims as `uncertain` with a reason; do not invent contradictions or error categories.

## Scientific boundaries

PTB-XL annotations are evaluation references, not independently adjudicated clinical truth for every sentence. A model trained on these annotations and evaluated against label-derived synthetic reports measures annotation consistency, not independent diagnosis. Keep dataset annotations distinct from waveform-derived evidence and retain original outputs.

Use patient folds 1–8 for training/adaptation, fold 9 for development/calibration, and fold 10 for locked final evaluation. No patient spans folds locally. Verify checkpoint training IDs and historical dataset version before treating fold 10 as unseen; unsupervised exposure also matters. Never select models or thresholds by published test scores.

Evaluate each finding separately: sensitivity, specificity, precision, recall, F1, AUROC/AUPRC, calibration, abstention coverage and patient-aware intervals. Missing labels/outputs are not clinical proof of absence. Evaluate the ECG module independently of claim verification.

The planned roughly 500-example benchmark must preserve original/modified text, injected-error labels, patient separation and synthetic provenance. It cannot establish real-world effectiveness. Clinical review is needed for stronger conclusions; no clinical validation or validated harm score is claimed.
