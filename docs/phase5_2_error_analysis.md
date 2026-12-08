# Phase 5.2 — engineering adverse-case analysis

Date: 2026-11-08. Source: [engineering metrics](../artifacts/phase52/engineering_metrics.json), [Track C](../artifacts/phase52/track_c_results.json), [Track D](../artifacts/phase52/track_d_results.json) and [machine analysis](../artifacts/phase52/error_analysis.json), under frozen `phase51-four-track-1.0`. All units are existing fictional specification fixtures or their correlated claim occurrences. No clinical errors or accuracy are assessed.

## Observed failures within the tested specifications

| Error category | Observed failed checks | What was checked |
|---|---:|---|
| Incorrect source acceptance | 0 | Expected-invalid C requests and separate D invalid-input/output-corruption requests are rejected |
| Incorrect source rejection | 0 | Expected-valid C requests source-validate and expected-valid D requests complete abstaining |
| Mapping mismatch | 0 | Exact supported canonical/code/index/pointer matches, including null-score candidates |
| Polarity alteration | 0 | Original positive/negative/unknown polarity and claim identity retained |
| Score alteration | 0 | Exact non-null original scores; positive and negative AFIB examples both retain 0.82 |
| Incorrect missing-evidence handling | 0 | Null supported scores stay unavailable, never zero/negative |
| Incorrect unsupported-claim handling | 0 | No manufactured candidate or supported finding |
| Review/abstention/indeterminate gate loss | 0 | Required review, blocked clinical comparison and existing indeterminacy retained |
| Explanation reference mismatch | 0 | Source snapshots/pointers/hashes, existing explanation quote/claim identity and pipeline explanation references |
| Incorrect stage attribution | 0 | Complete expected failed-stage lists and distinct runtime error status/code/type |
| Final output after failure | 0 | No final comparison/counts/explanation references; finalization unexecuted after failure |
| Nondeterminism | 0 | Exact serialized payloads or C rejection exception type/message on both calls |
| Input mutation | 0 | Original source tuple/request hash after both calls and source validation |
| Blocker loss | 0 | Mandatory/inherited blockers in final claims and all expected trusted integrations |
| Source validation/historical replay mismatch | 0 | Exact identities/hashes/source reconstruction and preserved original results |

The machine artifact exposes the applicable **check** count and failure references per category. Categories can overlap and checks can refer to correlated claims/fixtures; sums are not independent case counts or a composite failure rate. Zero observed failures refers only to these source-defined checks. No claim is made that the system is error-free in general.

## Expected adverse conditions were retained

Phase 4.2's five invalid association cases and Phase 4.3's 12 invalid association/source/contract cases all reject. Phase 4.3 includes deliberate mapping, score, polarity, blocker, record identity and version inconsistencies. Coherently rehashed malicious inputs are still source-validated. These are historical fixtures reused unchanged; no new bad clinical cases were fabricated.

Pipeline categories were verified from actual fixtures: 18 invalid inputs, five corrupted outputs and one runtime failure. The two integration-validation corruptions are `tampered_integration` and `missing_mandatory_blocker`; the three comparison-validation corruptions are `tampered_comparison`, `malicious_rehashed_comparison` and `accidental_clinical_verdict`. The runtime case is `unexpected_execution_error`, correctly represented as execution_error at integration, not merely input rejection. The invalid `both_invalid` request expects two failed validation stages but counts as one failed request. All 24 failure requests publish no final result/counts/explanation references.

Planned failure injections are **not** unexpected observed engineering defects; correctness here is the specified rejection/error handling. No Phase 4 code or fixture was edited in response to results. Historical source-bound outputs reproduce exactly. If a future authorized run exposes a defect, retain its adverse observation and denominator and report it; this phase supplies no authorization to repair Phase 4 behavior or alter a source expectation.

## Explicitly unmeasured properties

Integration has no comparison indeterminate/explanation field: two metrics remain null. Each Track C source phase also lacks independently authenticated real associations, clinical supported/contradicted reference, independent narrative semantic gold and an independent comprehensive review-reason reference. Pipeline clinical correctness is likewise unavailable. These are the 11 unavailable metric entries, not inferred successes or negatives.

Source-bound validators reconstruct through the existing APIs. Direct source-field, exact mapping, raw-score, blocker, stage and publication checks plus historical byte reproduction provide additional engineering observations; the evaluator does not claim algorithmic independence of every validator from its builder. Traceability is not proof of medical explanation quality. Mandatory reason inheritance is not independently adjudicated coverage of every possible language hazard. Empty/unparsed claims do not prove absence of findings or omitted clinical claims. Shared synthetic source cases across phases and multiple claims sharing one score prevent an independent-sample interpretation.

The existing five upstream WFDB/pandas deprecation warnings concern the test environment, not observed metric failures. No dependency is changed to suppress them. Test counts, final preservation/replay verification and exact file hashes are in [closure summary](../artifacts/phase52/phase52_summary.json); commands and denominators are in the [evaluation report](phase5_2_engineering_evaluation.md).

Phase 5.2 ends with engineering measurements. Clinical validity, diagnostic accuracy, calibration, real-world verification reliability, new explanation behavior, harm prioritization and application development remain outside scope. Stop before Phase 5.3.
