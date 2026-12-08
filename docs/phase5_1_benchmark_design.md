# Phase 5.1 — benchmark design

Date: 2026-11-08. Phase 5.1 establishes the benchmark design, reference census and reproducible safeguards. It does not evaluate new ECG predictions, enable clinical verification or authorize Phase 5.2. CardioGuard remains a research-engineering prototype.

## Four separate evaluation tracks

| Track | Question and unit | Available evidence | Current readiness |
|---|---|---|---|
| A: ECG model | Can AFIB, SBRAD, SR and STACH be evaluated per recording, grouping by patient? | PTB-XL 1.0.3 metadata/catalog, original exp0 encoder/checkpoint provenance and saved historical outputs | `partially_ready`: inventory/mapping ready; diagnostic scoring `blocked_missing_reference`; independent test `blocked_provenance` |
| B: NLP | Does each claim occurrence preserve finding, polarity, certainty, time, attributes and exact offsets? | Frozen Phase 3.3 internal synthetic gold/results, with Phase 3.1/3.2 development examples identified separately | `partially_ready`: historical synthetic baseline usable; independent evaluation `blocked_independent_annotation` |
| C: integration/comparison | Are source binding, vocabulary, polarity, scores, unknowns, blockers and explanation references preserved per fixture/claim? | Phase 4.2/4.3 fictional specification-driven cases and explicit caller assertions | `ready_for_engineering_evaluation`; clinical verdict scoring `not_applicable` under current abstention policy |
| D: end-to-end orchestration | Do valid requests complete abstaining, bad requests fail at the right stage, and replay preserve inputs/blockers? | Phase 4.4 fictional requests and controlled fault expectations | `ready_for_engineering_evaluation`; no clinical interpretation |

No overall accuracy, four-track composite or pooled clinical ground truth is defined. The complete machine/human readiness matrix includes each task's reference, availability, split, limitations, prerequisites, permitted metrics, prohibited claims and next action: [JSON](../artifacts/phase51/benchmark_readiness.json), [generated Markdown](../artifacts/phase51/benchmark_readiness.md).

## Reference types stay separate

| Reference kind | What it can establish here | What it cannot establish |
|---|---|---|
| Independent reference annotation | A prerequisite whose acquisition/quality must be documented; none established for current clinical tracks | Independence from a type label or caller assertion alone |
| Dataset annotation | PTB-XL vocabulary, listed-key support, missingness and patient/fold inventory | Exhaustive binary clinical truth, clinical negatives from omissions, current episode or severity |
| Synthetic gold | Specification agreement and the unchanged internal parser baseline | Independent clinical NLP accuracy or population generalization |
| Internally authored development | Phase 3.1/3.2 examples and known limitations | A new unseen test merely because fixtures are frozen |
| Model output | Hash-bound numerical reproduction and output availability | A ground-truth label, calibrated confidence or independently correct finding |
| Caller assertion | Explicit association input and enforcement of its unverified status | Authenticated real report/acquisition pairing |
| Unavailable reference | Explicit unknowns and reasons for withholding metrics | An inferred negative, clinical verdict or fabricated denominator |

Phase 3.3 gold was internally authored by the coding assistant before challenge predictions, with design knowledge; no independent human annotation/adjudication or inter-rater agreement is established. Phase 4 synthetic associations are fictional. Phase 2's 710 probability comparisons establish engineering parity only. None of these becomes a clinical reference through combination.

## Metrics and interpretation

**A:** Report current annotation-listed support/fractions, unlisted/ambiguous counts, patient/record/path intersections and file availability. Listing fraction is not disease prevalence. Future classwise TP/FP/FN/TN, recall/sensitivity, specificity, precision and F1 require explicit appropriate positive/negative references, independently justified cohort/exposure and separately predeclared binary decisions. AUROC and AP require applicable binary references, both classes and source-bound scores. AP is the frozen recall-increment weighted precision definition, not an interchangeable trapezoidal PR area. Undefined denominators are null. No actual ECG performance, clinical prevalence or confidence interval is computed now. Classes can coexist: do not infer complementary negatives or replace classwise analysis with one multiclass accuracy.

**B:** Preserve Phase 3.3 primary exact-source-span occurrence-order matching, TP/FP/FN and field/error definitions. Primary precision/recall: v1.1 **77/120 (64.17%) / 77/104 (74.04%)**; v1.2 **81/119 (68.07%) / 81/104 (77.88%)**. V1.2 supplemental mention precision/recall **98/119 (82.35%) / 98/104 (94.23%)** remains supplemental. End-to-end field denominators are gold + primary FP (147 and 142); matched-only diagnostics use TP. V1.1 time/mention capability is not applicable. All source slices can be literal while meaning/gold boundary errors remain. Historical field/error counts are copied without redefining them into the matrix; complete null/attribute/span/unsupported breakdowns stay in the preserved [Phase 3.3 results](../artifacts/phase33/evaluation_results.json). These are historical synthetic measurements, not new independently annotated generalization results.

**C:** Freeze applicable fixture/claim subsets before counting correct source acceptance/rejection, exact mapping, polarity/score preservation, missing/unsupported handling, review/abstention, deterministic replay and explanation/source traceability. Denominator is the relevant specification-defined subset, not all clinical claims. Existing Phase 4.2 has 35 cases (30 accepted, five rejected); Phase 4.3 has 44 (32 accepted, 12 rejected; 42 review-required/indeterminate claims). Preserve overlapping outcome categories. Clinical supported/contradicted accuracy is not applicable.

**D:** Keep expected-valid requests (36), invalid inputs (18), injected corrupted outputs (five) and runtime failure (one) separate. Phase 4.4's historical outcomes are 36 completed-abstaining, 23 rejected and one execution error, with 49 indeterminate/review-required final claims and zero automatic clinical comparisons. These known engineering results are not a newly sampled population. Future rates must expose numerator/denominator: valid completion, invalid-input rejection, output-fault rejection, exact failed-stage attribution, no final result on failure, byte-identical replay, input immutability and blocker preservation. Do not report `23/60` as invalid-input rejection performance or `36/60` as success on valid inputs.

## Frozen analysis and implementation

[Evaluation protocol 1.0](phase5_1_evaluation_protocol.md) freezes inclusion/exclusions, grouping, missingness, metrics, error analysis, provenance, test exposure and metric-blocking conditions. [Freeze record](../artifacts/phase51/protocol_freeze.json) binds the protocol and existing source hashes; protocol SHA-256 is `8b8f1ac9aec8f3cf524a5a40f497338ecc1836d72ac2cfa62ace63a23d22c59d`. Metadata support, including fold 10, and historical results were already exposed; this is not a claim of a completely blinded test. No subsequent model test performance or threshold tuning occurs here.

For a future valid patient sample only, the protocol specifies patient-cluster bootstrap B=2000, base seed 20261108 with fixed SHA-derived per-track/target seeds and percentile 95% intervals. Undefined draws are counted; fewer than 1900 defined draws withholds an interval. No population CI is calculated on authored fixtures.

New [audit helpers](../src/cardioguard/benchmark_audit.py) and [offline script](../scripts/audit_benchmark_readiness.py) inspect real metadata, original encoder opcode literals, saved report identities, historical products and hashes. They do not import a waveform/model runtime, execute pickle payloads, read waveform samples, generate predictions or threshold scores. Forty-one explicitly fictional fixtures exercise mapping/ambiguity, missingness, overlap/leakage, multilabel denominators, provenance separation and test-isolation policy. Their numbers validate tooling only. Additional dedicated tests cover actual source consistency and replay. No existing Phase 1–4 implementation, test, gold, result, dependency or model configuration is edited.

## Prerequisites for stronger evaluation

Track A needs independently justified class references including explicit negatives, actual checkpoint exposure/run evidence, a complete predeclared signal/score cohort and authorized analysis. Track B needs separately frozen independent annotation/adjudication and justified report/template/patient grouping. Real clinical verification needs authenticated report/ECG association and applicable adjudication plus a separately justified policy. Clinical validation and calibration are separate studies; this benchmark design does not supply them. Phase 5.2 needs a separate user instruction.

See [reference audit and repeat commands](phase5_1_reference_data_audit.md), [closure summary](../artifacts/phase51/phase51_summary.json) and [Phase 5 handover](phase5_handover.md).
