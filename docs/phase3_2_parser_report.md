# Phase 3.2 — advanced deterministic parsing and synthetic evaluation

Date: 2026-11-08 (Asia/Kolkata). **Phase 3.2 complete for its report-language scope.** The opt-in v1.2 path adds temporal context, coordination/negation handling and formatting coverage. The default v1.1 API remains compatible. No clinical verifier, ECG inference, application or later phase is implemented.

## Specification and independent expected annotations

Inspected current status/handover, both Phase 3.1 documents, its validation summary, schemas/parser, all prior parser/schema tests and all 60 Phase 3.1 fixtures. Before advanced implementation, wrote [annotation guidelines](phase3_2_annotation_guidelines.md) and [manual annotation source](../artifacts/phase32/annotation_source.py). The latter imports only standard-library authoring utilities and contains explicit source quotations and expected labels; it never imports or invokes a parser. Only character-offset arithmetic is generated.

The resulting [annotated_reports.json](../artifacts/phase32/annotated_reports.json) contains **80 synthetic reports, 93 gold claims**, including **74 valid inputs** (two empty/whitespace cases) and **six malformed inputs**. It covers simple, compound, ambiguous/adversarial, positive/negative, uncertain, historical, repeated, unsupported and formatted text. No patient report or external clinical dataset was used.

[annotation_freeze.json](../artifacts/phase32/annotation_freeze.json) records the freeze before advanced-parser execution: `2026-11-07T19:45:15.805310+00:00` (2026-11-08 locally). Dataset SHA-256: **039428c3a4955f49a6812b0c47e7b9ec54d02a3f6f9aafd5334de14f31ed46a8**. Authoring source and guideline hashes are checked before evaluation. All three remain unchanged.

Independence here means that gold was manually specified from the guideline rather than generated from parser outputs. The same development author wrote the specification, examples and rules. These are **specification-driven development measurements**, not blinded clinical annotation, independent-expert agreement or a held-out generalization estimate. No label was changed after observing the parser.

## Explicit schema 1.2 and compatibility

The guideline first records why v1.1 cannot distinguish definite historical/current assertions independently of wording certainty, or identify individual mentions inside overlapping clause spans. [claim_schema_v12.py](../src/cardioguard/claim_schema_v12.py) adds:

- temporal_context: historical, current, unspecified or uncertain. Unspecified never means current.
- mention_start/mention_end: the literal mention anchor, within the existing exact source phrase.
- context_cues: typed original source spans for inherited temporal, negation, uncertainty or heading context, including cues outside a claim's own span.

All existing fields/source-slice checks remain. Original v1.1 classes/JSON Schema are unchanged; the default `parse_report(text)` still returns v1.1/rules-0.1.0. Explicit `parse_report(text, schema_version="1.2")` returns v1.2/rules-0.2.0. Strict old consumers reject the new version rather than silently ignoring temporal information.

`upgrade_v11(report)` is an explicit structural migration: it preserves all original fields, assigns unassessed time as uncertain, leaves mention offsets null and records parser_version=v1.1-upgrade plus source_parser_version=rules-0.1.0. It does not reparse text or invent historical/current knowledge. Fresh v1.2 extraction requires mention offsets. No automatic lossy downgrade exists. Migration, round trips, rejected versions and unchanged v1.1 behavior are tested.

Machine-readable [v1.2 JSON Schema](../artifacts/phase32/report_claims_v12.schema.json) is exported from the actual models. Python validators additionally enforce cross-field source, mention and context-cue consistency.

## Language changes and safeguards

[report_parser.py](../src/cardioguard/report_parser.py) adds version dispatch and a shared input validator; its existing v1.1 rules remain intact. [advanced_parser.py](../src/cardioguard/advanced_parser.py) builds on the original anchors, lexical cues, attributes, validation and scope helpers. No dependency, LLM, NLP service, ECG library or probability input was added.

The new rules cover neither/nor, shared suffix negation, coordinated historical context, cannot-exclude contractions, incomplete cues, explicit current/past/uncertain time, repeated mentions, headings and bullets. They keep ambiguous scope uncertain and keep possible/negative combinations from becoming definite positive claims. Local attribute windows prevent a neighboring finding's severity/location from being copied to AF. Repeated contradictory assertions remain separate; no contradiction verdict is assigned.

Only four canonical names remain. Additional anchors are exact uppercase **SR/STACH/SBRAD** (the already documented project rhythm codes), explicit **sinus tachy/sinus brady** contractions, **atrial fib**, dotted **A. fib** and Unicode-hyphen **A‑fib**. These are terminology variants, not additional diagnoses. Ambiguous ST/SB remain unsupported. Generic tachycardia/bradycardia, irregular rhythm, normal ECG, ST/T and unknown terminology do not become target findings or model-verifiable assertions.

## Fixed scoring rules

[claim_evaluation.py](../src/cardioguard/claim_evaluation.py) implements the frozen guideline's rules. Matching is one-to-one by exact **mention offsets**, independently of predicted finding/polarity; duplicate/unannotated claims are false positives. Source-clause boundaries and source-slice integrity are scored separately.

Field agreement uses exact values with denominator **gold claims + unmatched predictions**. Missing/extra claims receive no credit. Gold explicitly annotates nulls, so a null finding can represent correct retention of unsupported text; it is not successful normalization of an unsupported diagnosis. Canonical normalization and annotated-null retention are reported separately. Every output is accounted for; unsupported/difficult claims are not removed.

Attribute slot accuracy includes explicitly annotated nulls. Exact-value non-null precision/recall is also reported, exposing the small non-null counts. Malformed cases are scored for their error class separately and excluded only from claim-field denominators. Empty valid cases produce no claims; spurious output would be a false positive. Undefined zero-denominator scores are null, not 100%.

## Actual synthetic results

Final [evaluation_results.json](../artifacts/phase32/evaluation_results.json) contains all predictions, per-case mismatches, aggregate metrics and complete category metrics. No unexpected parser errors or final mismatches occurred.

| Measurement | Numerator / denominator | Result on authored set |
|---|---:|---:|
| Claim extraction precision | 93 / 93 emitted mentions | 100% |
| Claim extraction recall | 93 / 93 gold mentions | 100% |
| Canonical finding normalization | 73 / 73 canonical gold mentions | 100% |
| Explicitly annotated null-finding retention | 20 / 20 | 100%; not diagnosis normalization |
| All-slot finding / polarity / certainty / temporal-context agreement | 93 / 93 each | 100% each |
| Normalization-status agreement | 93 / 93 | 100% |
| Severity / rate-qualifier / location slot agreement | 93 / 93 each | 100% each |
| Non-null severity exact precision and recall | 6 / 6 each | 100% |
| Non-null rate/qualifier exact precision and recall | 9 / 9 each | 100% |
| Non-null location exact precision and recall | 6 / 6 each | 100% |
| Exact annotated source-clause spans | 93 / 93 | 100% |
| Exact source-slice and valid mention-offset integrity | 93 / 93 each | 100% |
| Complete original-report preservation | 74 / 74 valid reports | 100% |
| Expected malformed-input errors | 6 / 6 | 100% |

There are zero false-positive and zero missing mentions on this set. The small specification-driven sample and attribute counts strongly limit interpretation. These values are **not real-world clinical NLP accuracy or evidence of clinical reliability**.

### Category results

Tags overlap; counts are not additive. For every category with gold claims, extraction precision/recall and annotated field/span agreement are 100% on that category. JSON includes every field's numerator and denominator, including canonical/null strata and non-null attributes.

| Category | Reports | Gold claims | Extraction precision / recall |
|---|---:|---:|---|
| abbreviations | 10 | 11 | 100% / 100% |
| ambiguous | 7 | 8 | 100% / 100% |
| attributes | 13 | 14 | 100% / 100% |
| coordination | 10 | 20 | 100% / 100% |
| formatting | 11 | 17 | 100% / 100% |
| input validation | 8 | 0 | Undefined; six expected errors and two valid empty inputs |
| negation | 13 | 19 | 100% / 100% |
| repetition | 4 | 8 | 100% / 100% |
| safeguards | 7 | 9 | 100% / 100% |
| simple | 8 | 8 | 100% / 100% |
| temporal | 14 | 19 | 100% / 100% |
| uncertainty | 13 | 16 | 100% / 100% |
| unknown | 8 | 9 | 100% / 100% |

## Initial discrepancies and reproducibility

The retained [initial result](../artifacts/phase32/initial_evaluation_results.json) had five normalization-status disagreements: two neither/nor claims (r011), a recognized auxiliary in not-been-excluded (r022), Definite wording (r060) and the isn’t contraction (r070). All other measured fields already matched. Coverage status was 88/93 (94.62%). The advanced residual-word handling was corrected to consume these recognized grammatical cues, including the same contraction analysis used for polarity. No gold label, span or scoring rule was weakened. [Initial provenance](../artifacts/phase32/initial_evaluation_provenance.json) preserves the relevant code/result hashes.

The final evaluator was run twice with byte-equivalent data/results, yielding **e113c5add551d041caa7116e8326ec08a06c5bf634a6cabcc6c4fd23962ca34f** as its canonical result digest. Reports and IDs are deterministic; no clocks, random sampling or model scores enter parsing/evaluation.

## Tests, preservation and model boundary

**335 tests passed, zero failures/skips, five existing WFDB/pandas warnings, in 46.62 seconds.** All 219 earlier tests remain unchanged; 116 new cases cover the 80 gold examples, language safeguards, migration, exact source/context offsets, repeated outputs, annotation freeze and scorer adversarial checks. Duplicate/extra outputs, wrong finding labels, missing mentions, invented attributes, unannotated gold fields and malformed-output mistakes are tested so incorrect outputs cannot obtain false credit.

No historical Phase 2 test/cache guard was modified. Existing test_support.phase31 keeps its historical inventory checks on frozen filenames. New [test_support/phase32.py](../test_support/phase32.py) adds an explicit NLP-only execution boundary: legacy loader/ECG1 integration subprocesses consume hash-verified prior reports; ECG8 uses the unchanged Phase 2.5 cache guard. No test is skipped, but these legacy integration assertions are **saved-evidence replays, not fresh model-runtime validation**. The guard blocks other legacy-runtime execution. No model tensors were deserialized, model constructed or weights run in this phase. File bytes were hashed for preservation only.

[phase32_summary.json](../artifacts/phase32/phase32_summary.json) records the final baseline/file checks, dependency metadata/version preservation, test replay usage and full new/modified inventory. Phase 1/2 implementations, recordings, model/scaler/encoder, configurations, previous test/cache guards, saved parity and historical reports are unchanged. The v1.1 schema file/JSON artifact and earlier tests are unchanged. Existing modified files are report_parser.py (explicitly authorized extension), PROJECT_STATUS.md and phase3_handover.md. No environment installation or data download occurred.

New files comprise advanced_parser.py, claim_schema_v12.py, claim_evaluation.py, scripts/evaluate_claim_parser.py, tests/test_advanced_parser.py, test_support/phase32.py, these two Phase 3.2 documents, and the phase32 annotation/evaluation/schema/replay/preservation artifacts. The detailed hash inventory is machine-readable in the summary.

## Exact Windows PowerShell commands

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.venv\Scripts\python.exe scripts/evaluate_claim_parser.py
.\.venv\Scripts\python.exe scripts/evaluate_claim_parser.py --output .tmp\phase32-evaluation-repeat.json

$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase32-repeat-tests
```

Use the advanced API explicitly:

```powershell
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'src'); from cardioguard.report_parser import parse_report; print(parse_report('History of AF. Now sinus rhythm.', schema_version='1.2').model_dump_json(indent=2))"
```

All initial work is already performed here. Evaluation reads only the frozen synthetic annotations; it verifies their provenance before scoring. Tests use existing environments and saved model evidence. No new setup is required on this prepared repository.

## Limitations and completion gate

English regex rules do not provide general language understanding. Nested negation, temporal comparisons/intervals, pronouns, unsupported abbreviations, unconventional headings and long-range attachment can be incorrectly segmented or labeled, not merely marked unknown. Exact source preservation is not semantic correctness. The set has no independent annotator, inter-rater agreement or held-out clinical validation; grammar refinements were developed against its specification. Non-null attribute counts are only 6/9/6, with no broad morphology/lead dataset. Ambiguous ST/SB and other medical diagnoses stay outside canonical vocabulary.

Annotation/gold provenance, required regression/safeguard tests, reproducible metrics, full-suite results and preservation checks meet this phase's gate. No report-to-ECG evidence comparison, clinical verification/diagnosis/treatment, calibration, harm scoring, application or real patient report use occurred. Remaining Phase 3.3 work is explicitly scoped in [handover](phase3_handover.md). **Stop after Phase 3.2.**
