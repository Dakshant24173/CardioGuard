# Phase 5.1 — frozen future evaluation protocol 1.0

Protocol: **phase51-four-track-1.0**, date 2026-11-08. This is a frozen design, not authorization to begin Phase 5.2, tune thresholds, run new model inference or report test performance. A separate freeze record binds this document and existing reference/source hashes. Amendments require a new version and explicit disclosure before subsequent evaluation; never overwrite this version to improve outcomes.

## Objectives, units and reference separation

| Track | Objective and unit | Current reference and permitted interpretation |
|---|---|---|
| A — ECG model | Four independent class tasks per recording: AFIB, SBRAD, SR, STACH; patients are clustering units. | Local PTB-XL dataset annotations support annotation inventory and term mapping. Independent complete binary clinical references and checkpoint exposure assurance are not established. No diagnostic metrics are authorized now. |
| B — NLP | Claim occurrences, with reports/patients as grouping units where actual identity exists. | Preserve Phase 3.3's internal prediction-blinded synthetic baseline, not independent human/clinical NLP gold. Phase 3.1/3.2 are development material. New stronger interpretation claims need separately annotated material. |
| C — integration/comparison | Explicit source association, candidate and claim observations on fictional fixtures. | Test-specification expectations and synthetic caller assertions support engineering consistency only. No real report/ECG pairing or clinical-verdict reference follows. |
| D — orchestration | A complete request/stage trace and its expected completion/rejection/error class. | Phase 4.4's synthetic requests/fault injections support engineering execution, source binding, determinism and abstention tests only. |

Never pool these sources into a clinical ground-truth table or an overall accuracy/composite score. Independent adjudication, dataset annotation, internally authored synthetic gold, development examples, model output, caller assertion and unavailable reference must retain separate provenance. No independent human annotator or inter-rater agreement is established by the internally specified existing fixtures.

## Source identity, inclusion and exclusions

The current reference inventory is hash-pinned PTB-XL 1.0.3 metadata/SCP catalog; original exp0 source points to the 1.0.1-era dataset. Use exact ECG ID plus patient/fold/path identity and independently verified waveform/report provenance before attaching any score to a release-specific reference. Do not join by row order, label similarity, report wording or filename-derived ID guesses. Audit repeated reports/files as duplicates, not extra recordings. Record version, metadata/catalog/checkpoint/scaler/encoder/schema/parser/policy hashes and all exclusions.

Any future authorized recording cohort is the full predeclared eligible partition, not the ten historical parity ECGs or an outcome-selected subset. Inclusion: exact source identity, supported 100 Hz twelve-lead physical-mV input, required provenance and an applicable separately defined class reference. Eligibility/exclusions must be fixed before model outcomes: missing waveform/reference/identity, malformed/nonfinite signal or unsupported configuration remains explicit. Never replace an excluded record with one chosen for favorable labels/scores. File availability is not a quality assessment. No waveform acquisition or new cohort execution occurs in Phase 5.1.

For NLP, retain every valid difficult/repeated/unsupported claim plus empty/malformed controls in their appropriate denominators. New gold must be frozen before predictions, with literal original/source/mention offsets, explicit unknown/nulls and provenance. Independent human annotation/adjudication and documented ambiguous-case guidelines are required before claiming independently annotated generalization. Patient grouping requires actual trusted identities; synthetic report IDs are not patients. Related paraphrases/templates/source cases must stay in one development/evaluation group; do not call reused Phase 3/4 material new independent test data.

For C/D, freeze versioned fictional inputs, expected outcomes/error stages, complete source references and any declared fault injection before scoring. Keep valid-input, invalid-input, corrupted-output and runtime-failure denominators separate. Synthetic assertions never become authenticated real pairings. Clinical verdicts stay null, automatic clinical comparisons zero, and all inherited blockers survive.

## Patient isolation and test exposure

Fixed roles: folds **1–8 training**, **9 validation/development**, **10 final test**. Never silently move records or patients. Verify unique recording IDs, unique metadata paths, patient membership within individual folds and across aggregate partitions, and any declared role versus source fold. Check historical source-protocol training membership against current validation/test IDs/patients as corroboration only. ID/path separation does not prove absence of waveform duplicates or actual pretrained exposure.

The selected checkpoint lacks a signed/run-specific training-ID/cache/exposure manifest. Pinned source says train ≤8/validation 9/test 10, but source protocol is not proof of the actual run. Current 1.0.3 test independence remains unestablished despite metadata disjointness and source-protocol nonoverlap. No current fold-10 model predictions or performance are calculated in Phase 5.1.

Historical model outputs/parity and parser/engineering results are already known. Metadata, including fold-10 annotation support, was inspected before this freeze; do not claim a fully blinded/unexposed test. Declare this exposure. Future model/threshold/calibration/quality/abstention choices may use only separately authorized development data, never fold-10 scores/outcomes. Any final test requires provenance/reference resolution, sealed analysis settings, separate authorization and an immutable analysis manifest before first performance access. Test-driven revisions must be disclosed and evaluated on new appropriate material, not rebranded as untouched test results.

The ten Phase 2.5 records are validation-fold engineering reproduction cases selected by ID-only hashing, not a representative diagnostic cohort. ECG 1 is a training-fold smoke case. Reusing them can establish replay/annotation inventory; it cannot produce an independent test or clinical validation. No new train/fine-tune/threshold/score selection is performed here.

## Exact class reference mapping and missingness

Source terms from the local SCP catalog map exactly as vocabulary: AFIB atrial fibrillation → atrial_fibrillation; SBRAD sinus bradycardia → sinus_bradycardia; SR sinus rhythm → sinus_rhythm; STACH sinus tachycardia → sinus_tachycardia. These are rhythm statements. Exact terminology does not establish episode duration, currentness, normal rate/ECG, severity, localization or clinical truth. Generic rate/irregular rhythm, NORM, AFLT, ST/T and other codes do not become substitutes for these four targets.

An SCP dictionary key means **dataset-listed annotation**, including likelihood 0 (unknown likelihood). Do not filter out all zero-likelihood keys, divide likelihood by 100 as calibrated clinical confidence or treat zero as a negative. A missing key remains **not listed / clinical state unknown**, never a verified negative. Do not infer negatives from NORM, another rhythm, mutual exclusivity, report omission or a low model score. Out-of-range/malformed likelihood and ambiguous description/mapping must be rejected or recorded as ambiguous, not silently normalized.

Current annotation listing counts/fractions are descriptive inventory denominated by all relevant metadata rows, not disease prevalence or independently confirmed positives. Clinical negative references are not established. Future binary scoring needs explicit applicable positive/negative ascertainment with traceable reference provenance; unlisted/ambiguous/missing remains excluded from binary truth and counted separately. Multilabel coexistence must not be automatically adjudicated as contradiction.

## Per-track metrics and reporting gates

### A — future ECG metrics, currently blocked

Report each class separately, with cohort support, reference-positive/negative/unknown/ambiguous counts and all technical/score exclusions. No macro/micro aggregate may replace classwise results, and no four-track composite is permitted. A complete eligible cohort must have valid source-bound predictions and an independently justified reference policy. Missing scores cannot be negatives or silently dropped; withhold primary performance if missing-output/abstention handling is unspecified, and report coverage/exclusions separately.

For explicit reference labels and separately validated/predeclared operating decisions: TP/FP/FN/TN; recall=TP/(TP+FN); specificity=TN/(TN+FP); precision=TP/(TP+FP); F1=2TP/(2TP+FP+FN). Zero denominators yield undefined/null, never manufactured zero/perfect scores. Confusion counts require actual binary decisions; raw uncalibrated probabilities alone do not supply them. No operating cutoff is selected in this phase.

AUROC requires valid binary references with both classes and source-bound ranking scores. The proposed PR summary is **average precision**, sum of recall increments times their precision, explicitly labeled AP; do not silently substitute trapezoidal PR area or call them identical AUPRC definitions. Require both positive and negative support for an informative reported ranking comparison; withhold when class support/reference/provenance is insufficient. Ranking scores do not establish calibration. Clinical prevalence, calibration and decision usefulness require their own valid references and authorized design. None of these actual ECG performance metrics is calculated in Phase 5.1.

### B — unchanged historical NLP definitions

Retain Phase 3.3's source-first exact-span occurrence-order one-to-one primary matching; labels never select a partner. Duplicate/extra occurrences are FP, missing occurrences FN. Precision=TP/(TP+FP), recall=TP/(TP+FN). End-to-end field exact agreement uses gold claims + primary FP; matched-only diagnostic agreement uses TP and must show that denominator. Canonical normalization and explicit-null retention remain separate. Non-null attribute precision/recall accompanies null-inclusive slot agreement. Undefined denominators remain null.

V1.2 supplemental exact mention-offset matching retains its separate unit/denominator; never replace the stricter primary source measure post hoc. Temporal/mention metrics are not applicable for v1.1, not imputed. Source-slice integrity and full-report preservation are distinct from correct gold boundaries/meaning. Malformed-input behavior is reported separately. Keep all historical false positives/negatives, error layers and category overlap; same-source ordinal ambiguity remains disclosed. No old definition/gold/parser/result changes. Synthetic results cannot establish clinical NLP accuracy.

### C — engineering metric definitions

On a separately frozen specification-driven set, report exact counts and numerator/denominator for valid source-binding acceptance, invalid/corrupted source rejection, exact target mapping, polarity/score preservation, missing-output/unsupported handling, inherited review/abstention, deterministic replay and explanation/source traceability. Each denominator is the applicable fixture/claim subset fixed before execution; count unexpected exceptions separately. Repetitions and multiple outcomes are retained, not collapsed. Clinical support/contradiction accuracy is not applicable under the current all-abstaining policy and absent independent paired reference.

### D — engineering metric definitions

Valid-input completion: completed_abstaining / fixtures expected to be valid. Invalid-input rejection: rejected / malformed or inconsistent input fixtures, excluding injected corrupted outputs/runtime failures. Report injected-output rejection and execution-error attribution separately. Correct stage attribution: exact expected failed-stage set / applicable failure fixtures. No-final-output-on-failure: failure runs with null final counts/no comparison / all expected failure runs. Determinism and immutability use all replayed requests; blocker preservation uses accepted final claims/trusted intermediate outputs as specified. Report all denominators and outcome/stage counts; zero-denominator rates are null. Completed_abstaining is not clinical correctness.

## Uncertainty intervals and error analysis

For a future valid, appropriately sampled patient cohort, propose fixed-model **patient-cluster bootstrap, B=2000**, resampling patients with replacement and retaining all their recordings/claims per draw. Report the original cohort point estimate and 2.5/97.5 percentile interval per class/metric. Seed base **20261108**; derive per-track/target seed from the first 16 hex digits of SHA-256(`phase51-bootstrap|20261108|<track>|<target>`). Do not retrain/reselect thresholds inside bootstrap draws.

Keep undefined draws (for example one-class AUROC) counted. If fewer than 1900/2000 draws are defined, withhold that interval and report the count; do not selectively redraw until favorable/defined results appear. Intervals concern sampling variability conditional on the model/reference, not annotation validity, exposure, calibration or clinical safety. Related reports cluster by trusted patient; without such identity, only a separately justified report-cluster descriptive analysis is possible, never a claim of patient-independent clinical inference. Current authored engineering fixtures get exact counts; no population confidence interval is claimed or computed here.

Error categories: missing/ambiguous reference, wrong ID/version/association, fold/patient/record/path leakage, unsupported/invalid/missing waveform, missing output, class mapping error, parser segmentation/normalization/negation/certainty/time/attribute/source-offset/unsupported-language errors, review/blocker loss, incorrect stage attribution, fabricated final output and nondeterminism. Separate engineering failures from clinical diagnostic error. No clinical error label is manufactured without a suitable independent reference.

## Reproducibility and metric-blocking conditions

Freeze source/cohort/patient membership hashes, code/environment/checkpoint/scaler/encoder, schema/parser/policy/protocol versions, input/output hashes, grouping/random seeds, label definitions, missingness, exclusions, denominators and any independent adjudication. Preserve initial adverse results and all historical artifacts. Audit/replay must not alter raw recordings or earlier results. No new dependency or external dataset is required for this design audit.

Withhold a proposed metric whenever reference polarity/independence, applicable pairing, patient isolation, actual checkpoint exposure, operating decision, score validity/completeness, class support, denominator or analysis freeze is unestablished. Current A diagnostic scoring is blocked by missing explicit clinical negatives/independent reference and incomplete actual-run provenance, plus incomplete local waveform/score coverage. Current B independent clinical evaluation needs independent annotation. Current real report/ECG verification needs authenticated pairing and appropriate clinical reference; C/D can evaluate engineering fixtures now. Clinical validation remains outside this engineering benchmark.

**Phase 5.1 ends with design/audit/readiness only. No Phase 5.2, new model performance evaluation, threshold tuning, training, harm, new explanation behavior or application work is authorized by this protocol.**
