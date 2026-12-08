# Phase 3.1 — initial report parser

Date: 2026-11-08. **Phase 3.1 implements deterministic, traceable report parsing only.** No ECG claim verification, clinical correctness confidence, harm scoring, clinical finding enablement, NLP model training or application work is implemented.

## Inspection and architecture

Inspected project status, Phase 2 handover, research scope, architecture/overview, existing schemas, configuration and tests. Existing schemas.py already defines Claim and ReportClaims 1.0, but lacks nullable findings, unknown polarity and offsets. [claim_schema.py](../src/cardioguard/claim_schema.py) extends those frozen contracts as 1.1; [the schema document](phase3_1_claim_schema.md) explains version-aware compatibility. No duplicate unrelated report interface or modification of the old contracts was introduced.

[report_parser.py](../src/cardioguard/report_parser.py) depends on standard-library regex/hash functions and the existing Pydantic contract family. Its public API is `parse_report(original_report, report_id=None) -> ReportClaims`. It imports no dataset, waveform, NumPy, WFDB, Torch or FastAI module, reads no artifact, accepts no model probabilities and makes no network request. A fresh-process test verifies this import/execution boundary. No new dependency or environment change was needed.

## Deterministic procedure

1. Validate text/optional ID types. Preserve original_report exactly. Assign a content-derived report ID when the caller supplies none.
2. Locate sentence/independent-clause spans. Preserve terminal punctuation; decimal rates are not sentence boundaries. Lead lists and rate expressions protect internal separators.
3. Detect canonical anchors and supported surface structure. Contrast, explicit new cues and simple coordination establish separate claims. Shared negation/possible lists retain full original-clause spans in each extracted claim.
4. Resolve explicit negation, hedging and uncertainty as linguistic properties. Possible/probable/likely wording stays possible; unknown or ambiguous direction stays unknown/uncertain. `Cannot rule out`, `not excluded` and `not been ruled out` do not become negative findings. `Not definite`, requests to exclude, history and artifact-like wording retain uncertainty.
5. Extract original severity, location, literal lead tokens and rate/qualifier wording. Attribute windows avoid assigning the severity/location of ST depression to an adjacent AF mention. No numeric rate cutoff, location inference or severity grade is applied.
6. Retain unknown/residual wording in original_text, mark partial/unrecognized coverage, assign deterministic IDs and validate all spans against original_report.

The parser does not deduplicate contradictions or judge whether two asserted findings can coexist. Every source phrase remains available for later review. Compound unsupported prose can remain grouped as a partially normalized clause; this baseline does not claim exhaustive semantic decomposition of unrestricted language.

## Vocabulary and aliases

| Canonical finding | Explicit surface anchors |
|---|---|
| sinus_rhythm | sinus rhythm, sinus-rhythm, NSR |
| atrial_fibrillation | atrial fibrillation, AF, AFib, A-fib / A fib |
| sinus_tachycardia | explicit sinus tachycardia, including hyphenation |
| sinus_bradycardia | explicit sinus bradycardia, including hyphenation |

Matching is case-insensitive and uses word boundaries. NSR/normal sinus rhythm retain their additional wording as a qualifier and partial coverage; no entirely normal ECG or normal-rate verdict follows. Model codes SR/STACH/SBRAD are not additional text aliases in this release. AF is interpreted as the documented ECG-report abbreviation; abbreviation ambiguity in other domains is outside this parser's English ECG context.

Generic tachycardia/bradycardia, irregular rhythm, normal ECG, ST-segment/T-wave descriptions, lead/anatomical wording and severity can be structurally retained without adding a canonical finding. Unrecognized medical terminology is retained verbatim. Neither a missing mention nor irregular rhythm creates an AF claim. A generic rate word never creates a sinus-subtype claim.

## Representative synthetic examples

| Input | Extraction behavior |
|---|---|
| Sinus rhythm and no AF. | Positive sinus_rhythm plus explicitly negative atrial_fibrillation |
| Probable sinus bradycardia. | Positive sinus_bradycardia, certainty possible |
| Cannot rule out AF. | Positive candidate atrial_fibrillation, certainty possible |
| AF is not definite. | atrial_fibrillation with unknown polarity / uncertain certainty |
| No AF or sinus tachycardia. | Two negative claims; both preserve the complete shared-scope source phrase |
| No AF and sinus rhythm. | First explicit negation retained; ambiguous second direction remains unknown/uncertain |
| Possible AF, mild ST depression in V2. | Possible AF has no invented severity/location; the ST phrase retains mild/V2 separately |
| Tachycardia at 125 bpm. | finding null; generic term/rate retained; no sinus_tachycardia inference |
| Normal ECG. | finding null; broad normal statement retained |
| Mobitz II block. | finding null; unrecognized wording retained |

All fixtures are authored synthetic English text. No real patient report or external clinical corpus was used. [Synthetic examples](../artifacts/phase31/synthetic_claim_examples.json) retain three complete example objects. [Fixture file](../tests/fixtures/phase31_synthetic_reports.json) contains **60** synthetic cases.

## Validation and preservation

The parser-specific suite has **112 passing tests/parameter cases**. It covers all required fixture categories, exact text/Unicode offsets, stable IDs and JSON round trips, absent/unknown fields, source-scope preservation, local attributes, malformed input, forbidden clinical fields, conservative canonical mapping and ECG-runtime isolation. The schema also rejects invalid cross-field combinations and invented attribute values. One new scope test initially exposed that explicit possible cues were being overridden in a comma-coordinated list; the rule ordering was corrected, and that case remains covered.

**Final full suite: 219 passed, zero failures/skips, five existing upstream warnings in 31.65 seconds.** This includes all 107 earlier tests and 112 new parser/schema cases. The warnings are the existing WFDB/pandas deprecations. The execution command and preservation hashes are recorded in [phase31_summary.json](../artifacts/phase31/phase31_summary.json). No earlier source, tests, model/scaler/encoder, waveform, saved parity result, schema, dependency configuration or historical report is edited. Only the current PROJECT_STATUS.md is updated among pre-existing files.

Two explicit test-support plugins keep the historical checks meaningful as the project grows:

- Existing scripts.phase25_test_cache reuses the hash-verified ECG 8 output for the old integration test. The ten validation ECGs are not re-inferred. The earlier ECG 1 regression/strict-loading checks retain their established execution.
- New [test_support/phase31.py](../test_support/phase31.py) restricts one historical inventory test to the exact source filenames in its immutable Phase 2.5 manifest. The old helper's rglob would otherwise mistake newly added Phase 3 files for changes to that archived snapshot. Every original filename/current hash remains checked, missing old files fail, and changed old hashes are not replaced by recorded hashes. A dedicated test covers this distinction. No Phase 2 implementation, manifest or test file is changed.

## Exact Windows PowerShell commands

Run the parser on synthetic input from the repository root:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'src'); from cardioguard.report_parser import parse_report; print(parse_report('Sinus rhythm. Possible AF.').model_dump_json(indent=2))"
```

Run only parser/schema tests:

```powershell
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
.\.venv\Scripts\python.exe -m pytest -q tests/test_report_parser.py --basetemp=.tmp\phase31-parser-repeat-tests
```

Run the complete existing and new suite, preserving the frozen earlier source inventory and saved validation inference:

```powershell
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 --basetemp=.tmp\phase31-repeat-tests
```

The existing Phase 1 interpreter runs NLP/tests; the old isolated model runtime remains separate. No installation or manual setup is required on this prepared repository.

## Limits and stop

This is a rule-based English baseline with a documented alias/cue list. It has no measured real-report NLP accuracy, multilingual coverage, general grammar understanding or calibrated uncertainty. Nested negation, long-range attachments, unsupported abbreviations, lists/formatting and ellipsis can remain partial/unrecognized or grouped. Numeric values remain textual qualifiers; no rates are measured or clinically categorized. Unsupported residual wording remains present but is not exhaustively classified into independent diagnoses. Some cues deliberately produce conservative unknowns rather than definitive polarity.

Future Phase 3 work requires a separate scope: independently specified annotation guidelines, broader synthetic/approved report coverage, adversarial scope/format cases, parser comparison/evaluation and any versioned interface evolution. Evidence alignment, supported/contradicted decisions, clinical confidence, harm scores, application work and Phase 4 are not implemented. **Stop after Phase 3.1.**
