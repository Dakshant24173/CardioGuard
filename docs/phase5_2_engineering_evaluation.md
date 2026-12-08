# Phase 5.2 — integration, comparison and pipeline engineering evaluation

Date: 2026-11-08. Evaluation version: `phase52-engineering-1.0`. This evaluates existing fictional Phase 4 specifications and software invariants. These are engineering measurements, not clinical diagnostic accuracy, calibration, independently annotated parser performance or real report-verification reliability. Stop before Phase 5.3.

## Frozen inputs and method

Before implementation, verified `phase51-four-track-1.0` against SHA-256 **8b8f1ac9aec8f3cf524a5a40f497338ecc1836d72ac2cfa62ace63a23d22c59d** and captured [380 pre-existing file hashes](../artifacts/phase52/preservation_manifest.json). Inspected status/Phase 5 handover/design/protocol/readiness/summary/freeze, Phase 4 handover, actual integration/comparison/pipeline source/contracts/schemas/fixtures/results/reports/tests and replay utilities. Original Phase 4 and Phase 5.1 evidence remains unchanged.

The [evaluation manifest](../artifacts/phase52/evaluation_manifest.json) binds 50 source artifact/code hashes, the two new evaluation implementation hashes, the protocol and source-defined case plan. Its UTC evaluation timestamp was recorded before first execution and reused for replay, rather than replacing it with a new wall clock. The manifest preserves source-phase/case IDs, accepted/rejected membership and the four pipeline subsets before measurement. The unchanged schemas match their current Pydantic definitions, and all saved successful records/every saved PipelineRun pass structural/semantic validation. Malformed input fixtures are deliberately retained for rejection tests, not rejected by a preliminary evaluator filter.

[New measurement helpers](../src/cardioguard/engineering_evaluation.py) call the existing public APIs and validators. They do not implement integration/comparison/orchestration a second time. Each source tuple/request is snapshotted, executed twice, source-validated and checked for immutability. Canonical JSON bytes or exact exception type/message are compared for replay. Accepted payloads also reproduce their preserved historical results. Rejected Track C fixtures require the expected input-rejection exception family, not just any exception. Unexpected exceptions are captured in case ledgers and cannot become successful rejections. The preserved Phase 4.4 `case_inputs` and `injected_fault` harness is reused unchanged; its in-memory aliases are restored after each declared source fault.

Each metric includes track/source phase, numerator, denominator, rate/null, unit, exact observation/fixture pointers, expected/actual values where applicable, exclusions and limitations. Denominators come from **source-defined expectations and source claims**, not the number of successfully returned outputs. Unexpected missing outputs therefore fail their expected units instead of shrinking denominators. Empty reports remain valid request units and supply no claim units. Synthetic patient/case IDs are not independently sampled people; no population confidence interval or composite is reported.

First outputs are exclusive-write artifacts. Replays use a new `.tmp` child and never overwrite the first canonical results. [Engineering metrics](../artifacts/phase52/engineering_metrics.json) and both track results reference final tests in the separately produced closure summary, so immutable first evaluation outputs do not acquire invented or post hoc test counts.

## Track C — separate source phases and units

[Track C case ledgers](../artifacts/phase52/track_c_results.json) preserve Phase 4.2 and Phase 4.3 separately. Phase 4.2 has **35 fixtures: 30 expected accepted, five association failures, 40 accepted-source claim occurrences**. Phase 4.3 has **44 fixtures: 32 expected accepted, 12 invalid association/source/contract fixtures, 42 accepted-source claim occurrences**. All 35 Phase 4.2 case IDs have derivatives in Phase 4.3; these counts must not be pooled as independent cases. Repeated/opposing claims remain separate occurrences even when they share a source score.

All defined rates in this table equal 1.0 within their stated synthetic subsets. This is not an overall accuracy score.

| Engineering metric | Unit / source-defined subset | Phase 4.2 numerator/denominator | Phase 4.3 numerator/denominator |
|---|---|---:|---:|
| Correct source-binding acceptance | Expected-accepted fixtures; API plus source reconstruction | 30/30 | 32/32 |
| Source identity/hash consistency | Expected-accepted fixtures; original report/evidence/ECG IDs and canonical hashes, comparison input identity/reference | 30/30 | 32/32 |
| Correct invalid-source rejection | Expected-rejected association/source/contract fixtures | 5/5 | 12/12 |
| Exact target mapping | Supported source finding occurrences, including null-score candidates | 34/34 | 36/36 |
| Polarity preservation | All supplied source claim occurrences, including unknown/unsupported/repeated | 40/40 | 42/42 |
| Raw score preservation | Supported occurrences with non-null original score | 31/31 | 33/33 |
| Missing-evidence handling | Supported occurrences with null original score | 3/3 | 3/3 |
| Unsupported-claim handling | Occurrences without an approved canonical finding | 6/6 | 6/6 |
| Review preservation | All supplied accepted-source claim occurrences | 40/40 | 42/42 |
| Mandatory abstention | Expected-accepted fixtures, including empty reports | 30/30 | 32/32 |
| Mandatory/inherited blocker preservation | Accepted-source claim occurrences | 40/40 | 42/42 |
| Indeterminate outcome preservation | Accepted comparison claim occurrences | unavailable | 42/42 |
| Explanation/source traceability | Accepted comparison claim occurrences | unavailable | 42/42 |
| Byte-identical deterministic replay | Every fixture; accepted payload or rejected exception type/message | 35/35 | 44/44 |
| Input immutability | Every original fixture/source tuple after calls/validation | 35/35 | 44/44 |
| Historical output reproduction | Every fixture against its exact preserved result | 35/35 | 44/44 |

Mapping checks use the four approved canonical/code/index/pointer references and actual source evidence targets. Missing targets never become zeros/negatives; null-score occurrences are excluded from the non-null score denominator and measured in the missingness denominator. Unsupported findings are excluded from supported mapping/score denominators. Source-defined invalid fixtures have no accepted output/claim denominator; they remain in rejection, replay and immutability units with explicit exclusion reasons elsewhere. Valid empty reports are excluded from claim-only measurements, not from valid acceptance/abstention.

Both positive and negative illustrative AFIB claims preserve the same **0.82** source score. Unknown polarity remains unknown. Source availability, exact vocabulary and copied scores do not establish a clinical positive/negative. Integration has no independent comparison-outcome or explanation field, so its indeterminate and explanation metrics are **0 applicable units, rate null** rather than invented successes.

Traceability checks compare original claim IDs/text/spans, exact integration claim pointers/snapshots, original source hashes/references and existing validator-consistent explanation text/restriction records. Blocker checks retain mandatory/root/review reasons; Phase 4.3 additionally retains exact original integration reasons. These demonstrate source consistency and inheritance. They do not independently establish completeness of every generated review reason or medical correctness of explanation wording.

## Track D — verify four categories before counting

[Track D results](../artifacts/phase52/track_d_results.json) retain every original expected/observed status, exact failed-stage list, input/output hashes, stage trace, source-validation result, final publication state, final count and explanation references.

| Source-defined category | Fixtures | Observed outcome |
|---|---:|---|
| Valid requests | 36 | 36 completed_abstaining |
| Invalid input | 18 | 18 rejected |
| Injected corrupted stage output | 5 | 5 rejected: two integration_validation, three comparison_validation |
| Injected runtime failure | 1 | 1 execution_error at integration, RuntimeError/code execution_error |

Categories are computed from each frozen `expected_status`, `fault` and `expected_failure_stages`, then verified against 36/18/5/1. No source fixture is relabeled according to the observed result. There are 24 expected failure **requests** and 25 failed **stages**, because `both_invalid` expects report_validation and evidence_validation. Failure attribution is per request with the complete exact expected list, not 25 independent failures.

| Engineering metric | Numerator/denominator | Unit / applicability |
|---|---:|---|
| Valid-input completion with abstention | 36/36 | Expected-valid request |
| Invalid-input rejection | 18/18 | Invalid-input request only |
| Corrupted-output rejection | 5/5 | Declared output-corruption fixture only |
| Runtime failure attribution | 1/1 | Declared runtime-failure fixture; exact status/stage/error kind |
| Failed-stage attribution | 24/24 | Expected-failure request; exact complete failed-stage list |
| No final output on failure | 24/24 | Expected-failure request; no comparison/counts/explanation references, finalization unexecuted/no output hash |
| Byte-identical deterministic replay | 60/60 | Every request under its original fault context |
| Input immutability | 60/60 | Every original request after calls and source validation |
| Source-bound run validation | 60/60 | Every run against its original inputs/fault context |
| Historical output reproduction | 60/60 | Every run against its original saved PipelineRun |
| Mandatory abstention | 36/36 | Expected-valid request, including empty reports |
| Review preservation | 49/49 | Expected-valid final claim occurrence |
| Inherited blocker preservation | 49/49 | Expected-valid final claim occurrence, compared to integration source |
| Indeterminate outcome preservation | 49/49 | Expected-valid final claim occurrence |
| Trusted intermediate blockers | 39/39 | Expected trusted integration: 36 valid plus three comparison-validation failures |
| Explanation reference traceability | 49/49 | Expected-valid claim; exact pointer, claim ID and SHA-256 of existing explanation text |

All defined rates above equal 1.0 on their declared fictional subsets. Failures are excluded from final-claim units, and valid requests are excluded from failure-only metrics, with recorded reasons. Empty valid reports supply no final claims. Trusted intermediate integrations may remain after later failure, but never imply a final comparison: 36 successful requests plus three comparison-validation failures supply 39 expected trusted integrations. Earlier failed integrations do not enter that denominator. The 23 total rejected requests are **not** an invalid-input rejection denominator of 60; the 36 completions are **not** valid-input performance out of 60.

## Unavailable metrics and adverse outcomes

There are **46 available engineering metrics and 11 explicitly unavailable metrics** across separate source-phase lists. Unavailable: integration indeterminate/explanation fields (two); independently authenticated real associations, clinical supported/contradicted correctness, independent explanation semantic quality and comprehensive independent review-reason correctness for each C source phase (eight); clinical pipeline correctness (one). Every unavailable metric has numerator/denominator 0/0, rate null and a reason. These do not imply zero clinical errors or success.

[Error analysis](phase5_2_error_analysis.md) and [machine error analysis](../artifacts/phase52/error_analysis.json) report zero observed failed metric checks in all 15 documented categories, within these specifications only. Planned malformed inputs, five corrupted outputs and one runtime fault are real test conditions, not unexpected implementation defects. They were handled as specified. No historical implementation was changed to improve a rate.

## Validation and preservation

Focused tests: **133 passed in 6.54 s**. Full suite: **1,107 passed (974 historical + 133 new), zero failures/skips, five existing WFDB/pandas warnings in 47.74 s**. All five outputs repeat byte-identically; the canonical first results were never overwritten. Of 380 captured existing files, **378 are byte-identical** and only PROJECT_STATUS.md / docs/phase5_handover.md are updated. The protocol/freeze, Phase 4 implementations/fixtures/results, model artifacts, recordings, historical gold/tests and dependency inventory remain unchanged. Executed JUnit evidence is retained as [focused XML](../artifacts/phase52/focused_tests.xml) and [full XML](../artifacts/phase52/full_tests.xml). Exact test/replay/preservation hashes and created/changed inventory are in [phase52_summary.json](../artifacts/phase52/phase52_summary.json). The dedicated tests independently check source-derived unit sets/denominators, positive/negative score preservation, nulls, categories, stage units, no final publication, immutable hashes, zero denominators, explicit arithmetic failures and replay/write guards. Isolated tooling tests use fictional temporary files/metric arithmetic; they do not add or alter any scored Phase 4 fixture.

The prior 974 tests and original replay guards remain unchanged. Existing model weights/scaler/encoder, recordings, parser/gold, preprocessing and Phase 4 source/policies/fixtures/results remain unchanged. Preservation includes 42 Phase 1 distribution METADATA files and 27 legacy package versions; scope is not a byte hash of every runtime binary. Only current status and Phase 5 handover are authorized pre-existing document updates. No downloads, dependencies, model execution, training, thresholds, new explanation behavior or application work is needed.

## Exact Windows PowerShell commands

All commands were executed by the agent; no manual installation/action is required. Canonical first outputs are retained. To rerun both tracks and compare all five output files in a fresh temporary directory:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
$repeatDir = Join-Path '.tmp' ('phase52-repeat-' + [guid]::NewGuid().ToString('N'))
.\.venv\Scripts\python.exe scripts\evaluate_phase52_engineering.py --output-dir $repeatDir
if ($LASTEXITCODE -ne 0) { throw 'Engineering evaluation failed' }
foreach ($name in @('track_c_results.json', 'track_d_results.json', 'engineering_metrics.json', 'error_analysis.json', 'evaluation_manifest.json')) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $repeatDir $name)).Hash -ne (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path 'artifacts\phase52' $name)).Hash) {
        throw "Replay differs: $name"
    }
}
.\.venv\Scripts\python.exe -m pytest -q tests\test_phase52_engineering.py -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase52-focused-tests --junitxml=.tmp\phase52-focused.xml
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase52-full-tests --junitxml=.tmp\phase52-full.xml
```

The temporary directory identifier varies only the output destination, not sampling or output content. Running the script without `--output-dir` was the initial canonical evaluation; repeating that command now fails clearly to preserve the first outputs. Hash/code/protocol changes also fail rather than silently resetting the manifest. The focused replay test additionally verifies the complete before/after preservation inventory. Stop after Phase 5.2; Phase 5.3 or subsequent work requires a separate instruction.
