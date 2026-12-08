# Phase 4.4 — end-to-end orchestration and Phase 4 closure

Date: 2026-11-08. **Phase 4.4 and Phase 4's engineering scope are complete. Every successful run completes with clinical abstention.** No clinical verifier, score threshold, calibrated confidence, harm prioritization, recommendation, fresh inference or application is introduced. Stop before Phase 5 or any other later phase.

## Inspection and preserved baseline

Inspected status, overview/research scope/architecture, Phase 2/3/4 handovers, Phase 4.1–4.3 contracts/reports/implementations, actual parser/validator/adapter/integration/comparison signatures, relevant existing tests and synthetic scripts. Older overview/architecture files describe Phase 1 and planned future components; they are preserved historical/planning documents, not proof clinical verification or an application exists.

Before implementation captured [preservation_manifest.json](../artifacts/phase44/preservation_manifest.json): **348 existing files**, source/tests/schemas/artifacts/reports/raw/model/configuration hashes, 42 Phase 1 distribution METADATA files, legacy isolation configuration and the 27-package legacy inventory. Only current status and Phase 4 handover are authorized existing-file updates.

## What was implemented

- [pipeline.py](../src/cardioguard/pipeline.py): one run_pipeline entry point, explicit structured/raw input modes, independent source validation, unchanged integration/comparison calls and source reconstruction, deterministic finalization and source-bound run validation.
- [pipeline_contract.py](../src/cardioguard/pipeline_contract.py): strict PipelineRun 1.0 / phase44-orchestration-1.0; ordered stage status/errors/hashes, source references, trusted outputs, counts/explanation pointers, nonclinical markers and deterministic content ID.
- [run_pipeline.py](../scripts/run_pipeline.py): explicit local-file CLI, stage-by-stage output, nonzero rejection/error exit codes, new/empty output directories only and exclusive result/summary creation.
- [evaluate_pipeline.py](../scripts/evaluate_pipeline.py), [schema](../artifacts/phase44/pipeline.schema.json), [fictional examples](../artifacts/phase44/synthetic_pipeline_examples.json), [machine-readable results](../artifacts/phase44/pipeline_results.json), [tests](../tests/test_pipeline.py), [contract definitions](phase4_4_pipeline_contract.md) and [closure summary](../artifacts/phase44/phase44_summary.json).

The pipeline delegates to existing parse_report, validate_report_claims, validate_ecg_evidence, integrate_report_ecg, validate_integration_sources, compare_evidence and validate_comparison_sources. No integration/comparison/clinical rule is duplicated. Source-bound validation repeats structured computation to verify correspondence, never ECG inference. Stage output hashes and source reconstruction reject tampering even with recomputed malicious content digests.

## Input modes and failure semantics

Structured ReportClaims 1.1/1.2 is never reparsed or silently changed; original optional-field presence and parser metadata survive. Raw text is parsed only when explicitly selected, requires an explicit report ID and uses existing schema 1.1 by default or explicit 1.2. Exact source text, UTF-8/Unicode/CRLF and provenance are retained. Explicit migration delegates to the old structural upgrade and leaves time unassessed; it does not rewrite the original report.

Raw mode requires the caller association's expected report hash to match that exact parser output, report ID and schema. The caller prepares/reviews this association; the pipeline does not guess a patient, ECG, acquisition, time or source relationship, and does not repair stale hashes. Existing ECG Evidence 1.0 is accepted. Direct saved-inference JSON is rejected as the wrong contract; trusted conversion through the unchanged Phase 4.1 adapter remains an explicit upstream operation, not an advertised automatic fallback.

Source report/evidence validation is independent after valid mode selection. A rejected report does not become an empty report; unavailable evidence does not become zero. Valid unavailable-evidence metadata with null scores completes mechanically with clinical abstention. A missing target score in otherwise available evidence is inconsistent and rejected. Empty valid reports have zero supplied claims and unassessed omission coverage; they do not establish absence of abnormalities.

Stage completed means that specific mechanical action returned; builder outputs are not trusted until their separate source-validation stage completes. Rejected/unavailable stages stop dependent stages. Comparison becomes abstained only after full source validation. Final status is completed_abstaining, rejected or execution_error. Failed runs publish no final comparison, counts or explanation references; valid earlier report/integration outputs may remain clearly labeled as intermediate nonclinical trace evidence. All applicable trusted blockers remain.

The result includes exact integration/comparison IDs and source versions/policies, model/preprocessing/association lineage, original source hashes, per-claim comparison/explanation snapshots and pointers, simultaneous counts, explicit clinical_verdict=null and automatic_clinical_comparisons=0. It is not a partially successful clinical result. JSON Schema covers structure; Python validators add stage/hash/source semantics. No external JSON Schema validator dependency was installed or claimed executed.

## Actual synthetic end-to-end evaluation

**60 explicitly fictional cases: 36 completed_abstaining, 23 rejected, one deliberately injected execution_error.** The 36 completed records contain **49 claims**. Prior synthetic source fixtures are reused transparently; raw parsing, malformed inputs, partial missing-score corruption and controlled in-memory output faults extend coverage. This is contract/engineering reproducibility evaluation, not independent clinical/parser gold, accuracy or model generalization.

| Final engineering outcome | Claim occurrences |
|---|---:|
| candidate_evidence_observed | 40 |
| candidate_evidence_unavailable | 3 |
| unsupported_claim | 6 |
| comparison_ineligible | 49 |
| review_required | 49 |
| indeterminate | 49 |

All 49 claims require review and remain indeterminate; **zero automatic clinical comparisons**. Counts overlap, totaling four simultaneous states per claim. The 24 failed runs have null final counts, not fabricated zero-claim successes. Structured and raw valid empty reports remain distinct from rejected/missing reports.

| Stage | Completed | Rejected | Unavailable | Abstained | Not executed |
|---|---:|---:|---:|---:|---:|
| Input loading | 60 | 0 | 0 | 0 | 0 |
| Input selection | 57 | 3 | 0 | 0 | 0 |
| Report parsing | 4 | 1 | 1 | 0 | 54 |
| Report validation | 51 | 3 | 1 | 0 | 5 |
| Evidence validation | 52 | 4 | 1 | 0 | 3 |
| Integration builder | 41 | 6 | 0 | 0 | 13 |
| Integration source validation | 39 | 2 | 0 | 0 | 19 |
| Comparison builder | 3 | 0 | 0 | 36 | 21 |
| Comparison source validation | 36 | 3 | 0 | 0 | 21 |
| Finalization | 36 | 0 | 0 | 0 | 24 |

The three comparison-builder completed candidates were deliberately corrupted and then rejected by comparison source validation; they were discarded, not published as successful comparisons. Integration's six rejected stages include the one explicit unexpected RuntimeError, classified separately at pipeline level. Programmatic fixtures enter as loaded objects; additional real CLI tests exercise malformed JSON, JSON null, missing files, invalid contracts and protected output destinations.

Controlled fault injection is confined to the synthetic harness/tests and is always restored. It is not a production pipeline option. Tests alter integration/comparison output, remove a mandatory blocker, substitute a clinical verdict or coherently rehash a fabricated score. Existing validators reject each at the correct stage; no historical implementation or safeguard changes.

## Executed verification and reproducibility

**Final focused suite: 111 passed, zero failures/skips, 21.34 s. Final complete suite: 895 passed, zero failures/skips, five existing upstream warnings, 48.67 s.** This is **784 unchanged historical tests plus 111 new cases/tests**. The initial full suite also passed 894 tests before adding an explicit end-to-end partial missing-target-score case; the final results above are authoritative.

Coverage includes all 30 requested scenarios: both modes/four targets, exact source/score/polarity/time preservation, generic/ST/T/uncertain/unknown/historical/unspecified/migrated claims, repetitions/opposing assertions, shared candidates, valid unavailable versus invalid partial output, empty versus rejected input, independent validators, missing/stale/ambiguous association, tampered stages/malicious rehashing/blocker removal, deterministic repeats, immutability, correct stage errors/nonexecution and no score-based clinical verdict. Actual CLI subprocess tests verify both modes, unchanged outputs across different destination directories, exact CRLF/Unicode bytes, nonzero rejection exits, structured rejection output and refusal to overwrite/protected-history writes.

Also executed both standalone CLI demo commands below: each completed_abstaining with four claims and zero clinical comparisons, saving pipeline_result.json and summary.txt under .tmp/phase44-cli-structured and .tmp/phase44-cli-raw. The [summary](../artifacts/phase44/phase44_summary.json) records their output hashes and run IDs. CLI direct-input tests intentionally use fictional report/evidence/association fixtures only.

Separate repeated evaluation reproduced **all eight generated files byte-for-byte**: three main schema/example/result artifacts and five CLI input files. Pipeline runs contain no execution timestamps/random IDs/destination paths; identical inputs, options, references and fixed components produce identical content IDs, structured output and summaries. Raw mode parser provenance remains explicit. External transient file/runtime failures are reported honestly rather than assumed reproducible.

Five warnings are existing upstream WFDB Pandas4Warning messages about deprecated pandas inplace arguments. Historical loader/ECG1/ECG8 tests retain unchanged hash-checked saved-evidence replay guards; no model tensors are loaded/executed, and these replay assertions are not fresh model runtime validation. No old test is weakened, deleted, skipped or xfail-marked.

## Preservation

Final checks preserve **346 of 348 pre-existing captured files byte-for-byte**; only current PROJECT_STATUS.md and docs/phase4_handover.md change. All Phase 1–4.3 source/contracts/tests/schemas/results/gold/reports/raw/model companions and dependency configuration remain intact. All 42 Phase 1 distribution METADATA files and 27 legacy package versions are unchanged. No dataset download, new dependency, environment replacement, parser tuning, waveform/model/preprocessing change or fresh inference occurred. This is a protected-file/package metadata audit, not a bytewise snapshot of every environment binary.

The before-manifest and final summary retain baseline/after hashes, authorized document changes, new-file inventory, generated-product hashes, tests/replay records and completion gates. The CLI creates only a complete validated result and readable summary in a new/empty explicit destination; it cannot overwrite historical artifact trees. Evaluation only regenerates its own Phase 4.4 products, never the before-change manifest, final summary or earlier phases.

## Phase 4 closure

| Phase | Delivered engineering capability |
|---|---|
| 4.1 | ECG Evidence 1.0 and trusted-hash saved-output adapter; preserves all 71 scores and four target references, original preprocessing/model provenance and explicit unassessed dimensions. |
| 4.2 | Independent input validation, explicit caller association/source binding, exact four-target candidates, optional explicit migration and mandatory review/abstention. |
| 4.3 | Source-bound observed/unavailable/unsupported evidence with simultaneous ineligibility/review/indeterminacy, discrepancy review observations and deterministic explanations. |
| 4.4 | One backend API/CLI connecting those unchanged components, structured/raw report modes, stage status/error/hash trace, source validation, deterministic engineering result and readable export. |

The backend is ready for reproducible contract-driven research use, replay, failure analysis and separately authorized future evaluation design. No benchmarking dataset/performance experiment, harm model or application is implemented or started here.

Remaining unavailable/unassessed: authenticated report/patient/acquisition relationship; general parser correctness and omission coverage; waveform interpretability/quality; score calibration and classwise clinical diagnostic validity; trustworthy recording/report-time applicability; and independent appropriate clinical/reference evaluation. Phase 2's ten-record numerical parity and synthetic parser/integration tests do not establish those properties. Optional dataset annotation joins remain unavailable under caller-unverified synthetic association.

These limitations explain why every final claim retains review-required and indeterminate/ineligible status and every clinical verdict is null. Completing orchestration does not make a definite NLP enum correct, a low score negative evidence or an available score clinical confirmation. A future clinical-eligibility change needs independently justified evidence and explicit versioned policy acceptance; arbitrary cutoffs or dropped blockers cannot supply it.

**Phase 4 is closed as an engineering backend phase. Stop after Phase 4.4. Do not begin Phase 5 benchmarking, harm prioritization, Phase 6 application development or any other future phase without a separate instruction.**

## Exact PowerShell reproduction

Everything above was executed in the existing environments. No manual installation is needed. The CLI refuses nonempty destinations; use an unused directory name for each CLI run. Output destination names do not affect content identity.

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'

# Synthetic evaluation and repeat products; no model execution.
.\.venv\Scripts\python.exe scripts/evaluate_pipeline.py
.\.venv\Scripts\python.exe scripts/evaluate_pipeline.py --output-dir .tmp/phase44-repeat-evaluation

# Structured-mode CLI example (four claims).
.\.venv\Scripts\python.exe scripts/run_pipeline.py --report-claims artifacts/phase44/cli_inputs/report_claims.json --ecg-evidence artifacts/phase44/cli_inputs/ecg_evidence.json --association artifacts/phase44/cli_inputs/structured_association.json --output-dir .tmp/phase44-example-structured

# Raw-mode CLI example; caller association already matches this exact parser output.
.\.venv\Scripts\python.exe scripts/run_pipeline.py --report-text-file artifacts/phase44/cli_inputs/report.txt --report-id synthetic-report:v11_four_targets --parser-schema-version 1.1 --ecg-evidence artifacts/phase44/cli_inputs/ecg_evidence.json --association artifacts/phase44/cli_inputs/raw_association.json --output-dir .tmp/phase44-example-raw

$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q tests/test_pipeline.py --basetemp=.tmp\phase44-repeat-focused-tests
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase44-repeat-tests
```

CLI exit 0 means completed engineering execution with abstention, not a clinically verified report. Rejected required input returns 1; execution/usage/unsafe-output errors return nonzero (normally 2). File-loading errors produce stage-level rejection records when a safe destination is usable. No clinical result is published on failure. See [contract semantics](phase4_4_pipeline_contract.md) and [final handover](phase4_handover.md).
