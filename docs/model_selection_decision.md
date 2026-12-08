# Model selection decision — exp0 accepted

Decision record updated 2026-11-07. **The user explicitly selected the original May 2020 official exp0 XResNet1d101 bundle as CardioGuard's primary development model in Phase 2.2, replacing exp3.** Exp3 is retained as a blocked alternative with its historical audits. The comparison below records the Phase 2.1B rationale; the selection is now enacted.

Phase 2.2 outcome: the unchanged original architecture and all 71 outputs loaded with strict=True, with no missing or unexpected parameters. The original scaler and encoder loaded and matched the offline audit. Phase 2.3 subsequently verified one real-record forward path and local source-path agreement; no clinical finding is enabled. See [loading report](phase2_2_runtime_report.md) and [single-record report](phase2_3_inference_report.md).

Evidence and full class inventory: [model_recovery_investigation.md](model_recovery_investigation.md). Exact binaries, SHA-256 hashes and URLs: [manifest.json](../artifacts/ptbxl_exp0_audit/manifest.json).

## Compare the three decisions

| Option | Scientific validity and four-target fit | Implementation cost | Limitations | Recommendation |
|---|---|---|---|---|
| A — recover exp3 and continue | Direct rhythm-task alignment. Exact target positions and all required companions must be recovered, not reconstructed from exp0. | Unknown retrieval delay; moderate legacy-runtime/adapter work after recovery. | No identifiable exp3 artifact from inspected official locations; exact scaler/class map/run provenance absent. | Preserve as a future option if authors supply the bundle; do not spend another open-ended search cycle now. |
| B — explicitly select exp0 | Actual official weights, original co-published scaler/encoder, 71-output head and all four exact target codes recovered. Archived validation predictions provide classwise feasibility evidence. Multi-task training is scientifically acceptable for a four-output subset if each output is separately validated; it is a different model than exp3. | Lowest remaining artifact-recovery cost. Moderate effort to reconstruct an isolated historical runtime or validate a faithful port; still needs input, calibration and independent evaluation work. No training is required for this route. | Current scaler differs from original; use the pinned historical bundle. Actual runtime, numerical parity, exact training IDs and version remain unresolved. SR discrimination and SBRAD precision require attention. Broad outputs do not authorize broad clinical claims. | **Selected primary development model in Phase 2.2**; future inference/evaluation gates still apply. |
| C — switch to another documented model | Ribeiro's official six-output model covers AF/sinus bradycardia/sinus tachycardia, but has no SR. ECG-FM has SR/AF and generic rate outputs, not the exact sinus-subtype mapping by default. | Higher change cost: 400 Hz Ribeiro resampling/padding plus TensorFlow adaptation, or 500 Hz ECG-FM transformer/framework work and mapping/overlap audit. | Ribeiro's documented gain ambiguity and artifact terms still need resolution; ECG-FM has PTB-XL pretraining exposure and label-definition/runtime issues. Neither is a simpler drop-in four-target replacement. | Retain as a separately researched fallback if exp0 cannot be made reproducible; no alternative selected or downloaded here. |

Sources for C: [Ribeiro official model/input/output documentation](https://github.com/antonior92/automatic-ecg-diagnosis), [ECG-FM official release](https://github.com/bowang-lab/ECG-FM), and detailed [Phase 1 feasibility comparison](feasibility_report.md). No cross-cohort leaderboard ranking was used. No test-fold metrics influenced this recommendation.

## Selected exp0 bundle

- Weight path: `output/exp0/models/fastai_xresnet1d101/models/fastai_xresnet1d101.pth`.
- Source and companion commit: `903cadc903772b7800fa17f1556c6a320de45fd3` (2020-05-18). The current main weight bytes are identical to this commit's tracked blob by official history; original scaler/encoder were separately recovered there.
- Weight SHA-256: `ca52f8c81308d9fb07ccbfca2a0f53db9007e8fb5c5de3c28b382d05d6c087cb`.
- Original scaler SHA-256: `3c5273f9b2375fcb8605382219b9f8b823d2cbb22334dccc6d3bc870b7f9173d`.
- Original encoder SHA-256: `d7d209e072c4c09500a53f6d86b7671f73fc3a11a639153dec7bfefd3037a25b`.
- Output subset, **zero-based**: AFIB=4, SBRAD=59, SR=61, STACH=62. Preserve the full 71-output head and output provenance.
- Reconstruction contract: 100 Hz, twelve named leads, physical mV, original saved global normalization, source-matched 2.5-second/50%-overlap crops and max aggregation. Sampling/crop settings are supported by source and historical consistency, not a completed runtime test.
- Original reference core: Python 3.7.4, PyTorch 1.2.0, fastai 1.0.59, sklearn 0.21.3. Phase 2.2 installed and verified those core versions in a native Windows CPU loading subset (torch 1.2.0+cpu), preserving Phase 1. It is not the full historical training environment; see the runtime report.

## Why the selected exp0 model is not an enabled detector

It predicts all 71 SCP statements, including the four rhythm targets; coverage is demonstrated by its saved encoder and 71-row output layer. Choosing a validated subset does not require retraining or changing the head. Claims outside the selected four remain uncertain regardless of extra model outputs.

The co-published historical scaler has stronger pairing evidence than the later same-folder scaler: the current scaler has different statistics and a fivefold sample count while the named checkpoint is unchanged. Do not use the updated scaler interchangeably, patch it by arbitrary constants or refit on local ECG samples.

Archived validation AUROCs are approximately SR 0.8933, AFIB 0.9926, STACH 0.9903 and SBRAD 0.9671. These are descriptive recomputations of supplied predictions, not current-dataset or clinical validation. At a non-optimized 0.5 cutoff, SBRAD precision is only 0.5052. No fixed score threshold or guaranteed supported/contradicted decision follows from these numbers. Preserve uncertainty and evaluate each output separately.

Exact historical training version/IDs are not independently proven. Original acquisition source points to PTB-XL 1.0.1, and the weights predate 1.0.3. Treat it as a 1.0.1-era candidate; never claim it was trained on our 1.0.3 release. Reconcile retained IDs and duplicate/label changes before evaluating held-out 1.0.3 data.

The original repository supplies GPL-3.0 terms and explicitly advertises exp0 as a pretrained example; no distinct weight-specific terms/model card were recovered. Record that distinction and retain attribution. This recommendation is for research reconstruction, not a clinical-use authorization or a claim that all deployment terms are resolved.

## Gate status after Phase 2.2

1. Complete: explicit exp0 selection recorded and original bundle hashes verified. Keep exp3 and exp0 names distinct in provenance.
2. Complete for loading: isolated Windows Python 3.7.4 / PyTorch 1.2.0+cpu / fastai 1.0.59 / sklearn 0.21.3; strict loading and companion identity checks passed. Phase 1 dependencies unchanged. Full historical NLP/vision/training environment not reproduced.
3. Pending, outside Phase 2.2: validate the source-matched adapter and reference-output parity where record IDs can be recovered. Phase 2.3 requires a separate instruction.
4. Independently evaluate the four target outputs against defined references on patient-aware folds. Use validation data for calibration/abstention, reserve current fold 10 for final evaluation, and document any pretrained-data exposure.
5. Enable only findings that pass agreed classwise criteria. Missing outputs, quality failures and uncertain scores stay unknown. Defer ST/T, lead localization, severity and composite normality claims.

**Status:** exp0 is selected; strict loading and the Phase 2.3 single-record forward/source-path smoke test are verified. Independent archived-output parity, calibration and clinical validity are not established. Stop before Phase 2.4.
