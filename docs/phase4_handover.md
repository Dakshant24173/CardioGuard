# Phase 4 closure and backend handover

Updated 2026-11-08. **Phase 4.4 complete; Phase 4 closed as an engineering backend phase. Stop before Phase 5 or any later phase.** A single reproducible API/CLI coordinates existing components. Every completed run abstains from clinical conclusions. No clinical verdict, confidence/cutoff, harm model, recommendation or application is enabled.

Read the [pipeline contract](phase4_4_pipeline_contract.md), [pipeline report/Phase 4 closure and commands](phase4_4_pipeline_report.md), [JSON Schema](../artifacts/phase44/pipeline.schema.json), [fictional examples](../artifacts/phase44/synthetic_pipeline_examples.json), [stage results](../artifacts/phase44/pipeline_results.json), [before-change manifest](../artifacts/phase44/preservation_manifest.json) and [closure summary](../artifacts/phase44/phase44_summary.json). Phase 4.1–4.3 contracts, source and historical results remain unchanged.

## Completed Phase 4 components

| Phase | Implemented engineering interface |
|---|---|
| 4.1 | ECG Evidence 1.0 plus trusted-hash saved-output adapter; all 71 original scores/four targets, provenance, explicit unavailable/unassessed metadata. |
| 4.2 | Independent report/evidence validation, explicit caller/source association, exact four-target candidates, explicit structural migration and mandatory review/abstention. |
| 4.3 | Full source-bound evidence observation with simultaneous availability/ineligibility/review/indeterminacy, unresolved discrepancy observations and deterministic explanations. |
| 4.4 | PipelineRun 1.0 / phase44-orchestration-1.0, one backend API/CLI, structured/raw report inputs, stage status/errors/hashes, trusted outputs, final counts and readable export. |

## Public workflow

`cardioguard.pipeline.run_pipeline(report_mode=..., report_payload=... or report_text=..., evidence_payload=..., association_payload=...)` calls existing interfaces in order. Raw mode additionally requires report_id, with parser schema 1.1 by established default or explicit 1.2. Structured mode never reparses/overrides the source. Explicit migrate_v11 delegates to the unchanged structural upgrade; original report and unassessed temporal information are preserved.

The caller supplies the association, including exact IDs/canonical source hashes; raw mode association must match the chosen parser output/report ID/schema. No automatic discovery, identity inference or stale-hash repair occurs. The pipeline accepts existing ECG Evidence JSON. Direct saved-inference JSON is not evidence: the unchanged Phase 4.1 adapter is an explicit trusted upstream option, not an automatic format/pairing fallback. Fresh ECG inference is not performed.

Both source validators run independently after valid mode selection. Integration and comparison each receive separate unchanged source-bound reconstruction before their outputs become trusted. `validate_pipeline_run` checks internal stage/hash/count semantics; `validate_pipeline_sources` reconstructs against exact original call inputs. `serialize_pipeline_run` revalidates stable JSON. The content ID covers inputs/references/options and deterministic output; it is not source authentication or an acquisition timestamp.

Ten ordered stages expose completed/rejected/unavailable/abstained/not_executed, error code/type/message and output hash. A builder completed candidate remains untrusted until its validation stage passes. Errors stop dependent work. Successful runs are completed_abstaining. Rejected/execution-error runs have null final counts, no final comparison or final explanation references; trusted earlier intermediate objects may remain clearly labeled as forensic nonclinical trace. Invalid input never becomes an empty report or zero score.

Complete per-claim output remains in comparison.claims, including original wording/finding/polarity/certainty/time, exact candidate/raw score, original integration eligibility, simultaneous comparison outcomes/restrictions and unchanged deterministic explanation. Explanation pointers/hashes and exact integration/comparison versions/IDs remain traceable. Model/preprocessing/association provenance survives. Negative claims never invert scores; generic/ST/T/unknown/broad-normality/attribute claims gain no new verification scope. Valid unavailable evidence retains null targets; inconsistent available evidence with a missing target is rejected.

The local-file CLI `scripts/run_pipeline.py` accepts one --report-claims JSON or --report-text-file UTF-8 input, --ecg-evidence, --association and --output-dir, with raw --report-id and optional --parser-schema-version. It prints stages/counts, saves pipeline_result.json and summary.txt and exits nonzero on rejected/error inputs. Output must be new/empty and outside protected project/history trees; files are created exclusively. Exact raw CRLF/Unicode bytes survive. Select a new directory for each repetition; output destination does not change result identity. No web service/UI is created.

## Final validation and preservation

60 fictional end-to-end cases produce 36 completed_abstaining runs, 23 rejected inputs and one intentionally injected execution_error. The completed runs contain 49 claims: 40 candidate scores observed, three unavailable and six unsupported, with all 49 also comparison_ineligible/review_required/indeterminate. Counts overlap; automatic clinical comparisons remain zero. Failed final counts are null, not invented zero-claim successes. Raw/structured valid empty reports remain distinct from rejected reports.

**Final focused suite: 111 passed in 21.34 s. Full suite: 895 passed, zero failures/skips, five existing upstream warnings in 48.67 s.** All 784 prior tests and guards remain unchanged. Actual CLI tests/demos cover both modes, rejection exits, exact text, overwrite prevention and deterministic bundles across different destinations. All eight evaluation/CLI-input products repeat byte-for-byte; all source inputs remain unchanged. Synthetic corruption is controlled test-only fault injection, not a production option. No clinical/parser accuracy or model generalization is measured.

The before-change manifest covers 348 existing files; final checks preserve 346 byte-identically, with only status and this handover updated. All Phase 1–4.3 code/contracts/tests/schemas/gold/results/reports/raw/model companions and dependency configuration remain unchanged. The 42 Phase 1 distribution METADATA files and 27 legacy package versions are unchanged. Historical loader/ECG1/ECG8 tests retain their existing hash-verified saved-evidence replay guards without model deserialization/execution. Existing WFDB/pandas inplace warnings remain; no test was weakened/deleted/skipped. Environment checks are protected-file/package metadata audits, not every runtime binary.

## What remains unassessed and why all clinical verdicts are null

Authenticated report/patient/acquisition identity, general parser correctness/omission coverage, signal interpretability/quality, score calibration, classwise clinical diagnostic validity and trustworthy recording/report temporal applicability remain unassessed/unverified. Phase 2's bounded numerical parity and the synthetic parser/integration cases do not establish them. Definite/current wording and raw high/low scores cannot remove any inherited blocker. Empty claims do not establish absence; missing scores do not establish negatives. Optional dataset annotation joins remain unavailable without an independently established appropriate association.

No positive clinical eligibility path is currently justified. A future change would require independent identity/time, parser/review, quality/classwise validity/calibration/abstention and patient-aware reference-evaluation evidence with explicit versioned policy acceptance. Arbitrary cutoffs or dropping restrictions cannot supply those prerequisites.

## Ready for separately authorized future research-engineering work

The backend interfaces, JSON artifacts/CLI export, replay/regression coverage, deterministic source validation and stage-level failure analysis are available for reproducible research. No Phase 5 benchmark cohort/performance experiment, harm prioritization or Phase 6 application is started. Any next scope requires a separate instruction and appropriate patient/data/reference/partition and scientific acceptance definitions; engineering closure is not clinical readiness.

## Exact PowerShell repetition

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.venv\Scripts\python.exe scripts/evaluate_pipeline.py --output-dir .tmp/phase44-repeat-evaluation
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q tests/test_pipeline.py --basetemp=.tmp\phase44-repeat-focused-tests
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase44-repeat-tests
```

Structured/raw CLI commands and generated fictional input files are documented in the pipeline report. No manual installation, model rerun or download is required. **Stop after Phase 4.4. Do not start any later phase.**
