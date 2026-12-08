# Phase 4.4 — PipelineRun contract 1.0

Date: 2026-11-08. Family **cardioguard.pipeline_run**, schema **1.0**, policy **phase44-orchestration-1.0**. This contract coordinates the existing parser, evidence validation, integration, comparison and explanations. Successful execution is **completed_abstaining**, not clinical verification. Every clinical verdict stays null and automatic clinical comparisons stay zero.

## Existing components, one entry point

```python
from cardioguard.pipeline import run_pipeline, validate_pipeline_sources
from cardioguard.pipeline_contract import serialize_pipeline_run

original_inputs = dict(
    report_mode="structured", report_payload=report_claims,
    evidence_payload=ecg_evidence, association_payload=caller_association,
)
record = run_pipeline(**original_inputs)
validate_pipeline_sources(record.model_dump(mode="json"), **original_inputs)
stable_json = serialize_pipeline_run(record)
```

The orchestrator calls the existing functions without recreating their rules: parse_report (raw mode only), validate_report_claims, validate_ecg_evidence, integrate_report_ecg, validate_integration_sources, compare_evidence and validate_comparison_sources. Source validators intentionally reconstruct structured results; they never rerun ECG inference. No new score/clinical decision algorithm or alternate integration/comparison implementation exists.

Input dictionaries are snapshotted and remain unchanged. `validate_pipeline_run` enforces internal stage/output/hash/count invariants. `validate_pipeline_sources` additionally reruns the orchestration against the **exact original keyword inputs** and compares its complete result. Internal content IDs are not authentication. Source reconstruction verifies deterministic successes and reproducible input failures under fixed components; transient file/runtime failures are retained as error traces, not promises that external failures recur identically.

## Input modes and explicit association

| Input | Behavior |
|---|---|
| report_mode="structured" | Supply report_payload in existing ReportClaims 1.1 or 1.2. No parsing or ID/schema override occurs. Original optional-field presence, wording and parser provenance are preserved. Raw text/report-ID/parser overrides in this mode are rejected as ambiguous. |
| report_mode="raw_text" | Supply report_text and an explicit nonempty report_id. Existing parser runs once in the normal workflow; parser_schema_version is explicitly 1.1/1.2 or defaults to the established parser default 1.1. Text, codepoints, CRLF and producer provenance survive unchanged. |
| evidence_payload | Supply existing ECG Evidence 1.0. The existing strict validator runs independently of report validation. No ECG is loaded, normalized, inferred or downloaded. |
| association_payload | Supply the unchanged explicit Phase 4.2 caller association with exact report/evidence/ECG IDs and canonical source hashes. No association is discovered, guessed, created or repaired by the orchestrator. |
| migrate_v11 | False by default. True explicitly delegates to existing Phase 4.2 structural upgrade; original report remains unchanged and effective time stays unassessed/uncertain. |
| references | Optional nonempty logical/path/URI trace references for report, evidence and association. Defaults caller:report/evidence/association are content trace labels, never inferred patient/record identity. |

In raw mode the caller association must already identify the exact deterministic ReportClaims output for that text, report ID and parser schema. A caller can use the existing parser separately to prepare/review that source hash, then explicitly associate it with the intended evidence. The orchestrator reproduces the parsing and rejects stale or mismatched hashes. Changing parser schema, report ID or text does not authorize updating an association. Raw mode does not solve authenticated patient/acquisition identity.

Direct saved-inference JSON is **not** ECG Evidence JSON and is rejected by this input contract. The unchanged Phase 4.1 `adapt_saved_inference` remains an explicit upstream option requiring a trusted report hash, bundle and implementation references. This CLI deliberately accepts validated evidence payloads only; no saved-format detection, guessed artifact pairing or automatic adapter fallback is introduced. No unsupported input mode is advertised as complete.

## Versioned result fields

[pipeline_contract.py](../src/cardioguard/pipeline_contract.py) defines strict Pydantic models; [pipeline.schema.json](../artifacts/phase44/pipeline.schema.json) exports Draft 2020-12 structural rules. Cross-field/source semantics additionally require Python validators. No external JSON Schema package was installed or claimed executed.

| Field | Meaning |
|---|---|
| contract_type / schema_version / policy_version | Explicit pipeline family/version/policy, distinct from source schemas. |
| run_id | pipeline1: plus SHA-256 of the normalized complete run excluding run_id. No timestamp/randomness/output directory participates. |
| request | Original mode/parser/report-ID/migration/reference options; invalid options remain traceable in rejected records. Unsupported non-JSON Python configuration is described as unsupported, not treated as a valid request. |
| inputs | Report/evidence/association reference, hash availability, hash_kind, sha256 and explanatory note. JSON hashes cover decoded canonical content; raw text uses exact UTF-8. CLI loading failures can preserve file_bytes hashes when bytes exist. Missing/unhashable input keeps hash null/unavailable. |
| report_mode | structured, raw_text, or invalid for rejected configuration. No content-based mode inference. |
| status | completed_abstaining, rejected or execution_error; definitions below. |
| stages | All ten ordered stages, with status, reason, optional explicit error and output hash. |
| report_claims / report_claims_sha256 | Validated exact supplied or parsed source report and canonical hash. Invalid report is null, never replaced with an empty report. |
| integration | Existing ReportECGIntegration including source/version/parser/model/preprocessing/association provenance. Retained only after source-bound integration validation. |
| comparison | Existing EvidenceComparison, retaining per-claim semantics, targets/raw scores, simultaneous outcomes, restrictions and explanations. Retained only after full comparison source validation. Failed runs never publish a final comparison. |
| claim_count / outcome_counts | Exact projection from the validated comparison. Counts are null on failed runs, zero only for a valid empty report. All six outcome counts remain simultaneous/overlapping. |
| explanation_references | Exact /comparison/claims/N/explanation pointer, claim ID and UTF-8 explanation hash. No new explanation algorithm is substituted. |
| abstention_reasons | All inherited root blockers for successful/trusted integration output, or pipeline_required_stage_failed when no trusted integration exists. No validated blocker is dropped on a later-stage failure. |
| is_synthetic | Trusted source association origin when available; null before a validated relationship descriptor exists. |
| execution_summary | Deterministic readable projection of status/stage errors or final engineering counts/limits. Not a diagnosis. |
| automatic_clinical_comparisons / clinical_verdict / not_a_clinical_verdict | Always 0 / null / true. |

Complete per-claim output lives under `comparison.claims`: original source wording/finding/polarity/certainty/time, mention/context, exact candidate/raw score and original Phase 4.2 eligibility are retained under source_claim; Phase 4.3 observation/outcomes/restrictions/explanation remain alongside it. Integration and comparison retain their exact IDs/schema/policy versions. Original evidence/71-score content remains referenced/hashed rather than silently rewritten.

## Ordered stages and precise statuses

| Stage | Responsibility |
|---|---|
| input_loading | CLI UTF-8/JSON loading, or receipt of objects by the API. CLI file failures stop here. |
| input_selection | Explicit mode/options and reference checks; no automatic relationship discovery. |
| report_parsing | Existing parser for raw text; deliberately not_executed for structured mode. |
| report_validation | Existing strict ReportClaims validator; original source content retained. |
| evidence_validation | Existing strict ECG Evidence validator, independently executed even if report parsing/validation fails after valid mode selection. |
| integration | Existing Phase 4.2 builder returns a candidate; source validation is still required. |
| integration_validation | Reconstruct candidate against both original validated sources. Untrusted candidate is discarded on rejection. |
| comparison | Existing Phase 4.3 builder returns observations/explanations; after source validation, status is abstained. |
| comparison_validation | Reconstruct comparison against original integration/report/evidence. Untrusted comparison is discarded on rejection. |
| finalization | Copy existing counts, explanation references and engineering summary; no clinical reinterpretation. |

- **completed:** this mechanical stage executed, not a claim of clinical success. A builder marked completed can still have its candidate rejected by the following validation stage. No candidate is published as trusted before that validation.
- **rejected:** malformed/unsupported/inconsistent required input or an explicitly recorded stage failure; dependent stages do not execute.
- **unavailable:** required input/text/file is absent or cannot be obtained; distinct from a valid evidence payload whose model output is unavailable.
- **abstained:** comparison executed and passed source validation, but inherited policy blocks every automatic clinical conclusion.
- **not_executed:** optional parsing was not requested or a required preceding stage failed. It does not mean passed validation.

Overall **completed_abstaining** requires every mandatory mechanical/validation stage, a trusted comparison and finalization. **rejected** records deterministic required-input/contract failures. **execution_error** records an unexpected stage exception separately. Rejected runs have no final claim counts, explanation references or comparison; valid earlier linguistic/integration outputs can remain for forensic traceability, explicitly under a failed nonclinical run.

No rejected/unexecuted stage claims an output hash. Successful stage hashes identify the returned stage payload; report validation's returned object may include existing schema-defined optional null defaults, while report_claims preserves the exact original dictionary. Finalization hashes the exact counts/explanation-reference projection. Semantics/source validators prevent stage/hash/count inconsistencies and fabricated success.

## Missing, malformed and empty inputs

Malformed report/evidence fails its validator rather than becoming an empty report or zero score. Valid empty reports produce zero supplied claims and explicit unassessed omission coverage, not absence of abnormalities. A valid unavailable-evidence state with null target scores completes mechanically with candidate_evidence_unavailable and clinical abstention. Removing a target score from otherwise available evidence is inconsistent and rejected; it is never silently repaired into unavailable evidence. Unsupported findings remain unsupported.

All Phase 4.2/4.3 restrictions remain: unauthenticated caller/patient/acquisition relationship, parser review, unassessed signal quality/calibration/clinical/temporal validity, missing dates and unsupported attributes. Definite/current NLP wording and high/low scores cannot remove blockers. Negative claims retain the original raw presence score; no complement, threshold, confidence or clinical verdict is introduced.

## CLI file and output boundary

[scripts/run_pipeline.py](../scripts/run_pipeline.py) accepts exactly one explicit --report-claims JSON or --report-text-file UTF-8 path, plus --ecg-evidence JSON, --association JSON and --output-dir. Raw mode requires --report-id and optionally --parser-schema-version. --migrate-v11 is explicit. Neither file extension nor source text guesses record identity or input mode. Exact raw UTF-8 decode preserves CRLF/BOM/codepoints instead of universal-newline conversion.

The CLI prints every stage status and a final summary, saves **pipeline_result.json** and **summary.txt**, and returns 0 only for completed_abstaining; required-input rejection returns 1, execution/usage/output errors return nonzero (normally 2). Malformed/unreadable files yield a structured input_loading rejection/unavailability when an output destination is usable. Argument-parser usage errors or an unsafe/unwritable output path fail before creating a result; they never publish a successful artifact.

Output must be an explicitly chosen new/empty directory. Protected project/history trees (source/tests/docs/configs/data/artifacts/environments/git) are disallowed after path resolution, including symlink/junction targets. A new .tmp child or separate unprotected output directory is suitable. Files are created exclusively; no existing result or historical artifact is overwritten. If an external I/O failure prevents writing a complete bundle, the CLI returns nonzero rather than claiming successful export.

Choose an unused output directory for each CLI repetition. Destination names do not change deterministic result identity. Evaluation-script artifact generation is separate: it writes only its own Phase 4.4 schema/examples/results/fictional CLI inputs or an explicit project .tmp child, leaving preservation manifests, summaries and historical phases untouched.

See the [pipeline report/Phase 4 closure and exact commands](phase4_4_pipeline_report.md). **Stop after Phase 4.4; no later phase is authorized.**
