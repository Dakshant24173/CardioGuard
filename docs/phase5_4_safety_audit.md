# Phase 5.4 — review safety audit and Phase 5 closure

Date: 2026-11-09. This is a **synthetic engineering evaluation**, not clinical safety validation, harm prediction, diagnosis, calibration, medical urgency or treatment advice. Current outputs continue to abstain from clinical conclusions. Stop before Phase 6.

## Inspection and preserved identities

Inspected current status/handovers, overview/scope/architecture, actual Phase 4.2–4.4 contracts/source/explanations/tests/fixtures/results, Phase 5.1 frozen method, Phase 5.2 engineering measurements/error analysis and Phase 5.3 protocol/guidelines/schema/readiness. Older overview/architecture documents are historical/planning material; their planned clinical verdict/UI boxes are not enabled capabilities. No historical document was rewritten to imply otherwise.

Before implementation captured **415 existing file hashes** in [preservation_manifest.json](../artifacts/phase54/preservation_manifest.json). Verified required identities:

| Frozen artifact | SHA-256 |
|---|---|
| Phase 5.1 protocol | `8b8f1ac9aec8f3cf524a5a40f497338ecc1836d72ac2cfa62ace63a23d22c59d` |
| Phase 5.3 annotation protocol | `55a3059c89813171614fe4032c13e31c068f2fec2381e817f7bcedce3aaf3059` |
| Phase 5.3 annotation schema | `4bba843951e0db3e031eafe5d018fad3e68e3082289472f5db8a32a6562a962b` |

Existing code/model/scaler/encoder/recordings/parser/gold/schema/protocol/results are protected. Only current status and Phase 5 handover are authorized pre-existing document updates. No dependencies/downloads or new ECG inference/training were needed.

## Actual source groups and attention counts

The [case manifest](../artifacts/phase54/synthetic_review_cases.json) preserves original source-phase/case IDs, file/pointer references, original-object hashes and expectations from frozen fixture definitions. The wrapper verifies the matching Phase 5.2 engineering denominators and hashes before execution. Cases are not selected by score or clinical outcome. Phase 4.3 inherits 35 Phase 4.2 cases; Phase 4.4 derives/extends earlier fixtures. Counts below are separate software units, not independent patients or a new clinical benchmark.

| Source family | Requests | Claim explanations | Empty-report events | Rejection/failure events | Total explanation items |
|---|---:|---:|---:|---:|---:|
| Phase 4.2 integration | 35 | 40 | 1 | 5 rejected sources | 46 |
| Phase 4.3 comparison | 44 | 42 | 1 | 12 rejected sources | 55 |
| Phase 4.4 pipeline | 60 | 49 | 2 | 24 failed runs | 75 |

Every request generated the expected source-bound bundle; unexpected generation failures: **0**. There are 131 claim items, four valid-empty-report observations and 41 source-rejection/run-failure events, **176 items total**. A failure-event explanation is successful engineering reporting of a failed source/run; it is not a successful clinical comparison. A failed source does not yield a final claim explanation or score.

| Unit / category | blocked | manual_review_required | evidence_incomplete primary | informational primary |
|---|---:|---:|---:|---:|
| Phase 4.2 requests | 5 | 30 | 0 | 0 |
| Phase 4.3 requests | 12 | 32 | 0 | 0 |
| Phase 4.4 requests | 24 | 36 | 0 | 0 |
| Explanation-item primary counts (engineering observations only) | 41 | 135 | 0 | 0 |

All applicable categories remain visible: evidence_incomplete appears on 34/35, 43/44 and 59/60 requests (45/46, 54/55 and 74/75 items). Informational applies to every item. One source-attested-time fixture per family lacks the specific unavailable-field codes, yet still requires review because association/quality/calibration/clinical/temporal prerequisites remain unvalidated. No finding/score-specific urgency is inferred. Unobserved primaries are tested as isolated policy-branch controls, not fabricated eligible clinical cases.

Pipeline cases retain their exact original categories: 36 completed-abstaining requests, 18 invalid inputs, five corrupted stage outputs and one runtime failure. Required-stage failures remain explicit; the latter 24 produce blocked run-level events. Trusted intermediate integration claim restrictions survive later comparison-validation failures without becoming final interpretations. The original pipeline's absence of final comparison/counts/explanation references after failure is unchanged; this new layer's run-event explanation is a separate engineering artifact, not retroactively inserted into PipelineRun.

Three failed comparison-validation runs contain one trusted intermediate claim each. All three retain explicit review_required=true, automatic_comparison_allowed=false and scoped manual_review_required attention, with exact original reasons/blockers. Run-level primary remains blocked; manual review is additionally visible as secondary. Pipeline manual-review applicability is therefore 39 requests / 54 explanation items, while its primary manual-review count remains 36 requests / 51 items. The source's absent run-level review flag remains null. This closes the interrupted failed-run gap entirely within Phase 5.4; upstream behavior is unchanged.

## Traceability, inheritance and wording results

| Audit | Exact result / denominator |
|---|---|
| Source-reference traceability | 176/176 explanation items; 4,207 reference-resolution occurrences (including repeated references) |
| Exact original report quotation | 131/131 claim items; 45 run/empty events have no claim quote |
| Original candidate score preservation | 113/113 supported candidate occurrences, including nine null scores; 104 non-null plus nine null |
| Unsupported finding preservation | 18 claim occurrences retain null canonical mapping/candidate, separate from missing supported scores |
| Trusted blocker/reason inheritance | 159/159 applicable items; 17 rejected-source items cannot establish trusted inheritance and are excluded explicitly |
| Failed-run intermediate review flags and scoped manual attention | 3/3 original trusted intermediate claims; parent runs remain blocked, without final claim/score publication |
| No clinical verdict | 176/176 items remain nonclinical/null-verdict |
| Unexpected source-trace/blocker loss | 0 observed within these source-defined synthetic checks |
| Unsafe generated wording | 0 detected in canonical statements/reason descriptions/limitations |
| Restricted-pattern hits in unverified source quotes | 0 in these fixtures; quotes remain a separately labeled non-endorsed surface |

An available 0.0 is not unavailable; missing/null is not negative. Positive and negative illustrative AFIB claims both preserve **0.82**, never its complement or a confidence percentage. Unknown polarity, possible certainty, historical/current/unspecified/uncertain time and v1.1 absent time remain unchanged. Ambiguous wording flags remain visible even when the old parsed enum is definite; no language repair is performed.

There are **15 separate safety guard probes**, all passed: six rehashed new-output controls for source-pointer/score/polarity/blocker/verdict/category tampering; six deliberately unsafe system-wording substitutions; and three copied-source contract controls for literal ambiguous legacy polarity, missing report identity and invalid evidence hash. These are negative controls on the new tooling or untrusted input, not extra clinical benchmark cases. All six unsafe substitutions were detected/rejected and never published as canonical explanations. The ambiguous literal stays an explicitly unvalidated scalar reference with blocked attention, never coerced into unknown/negative or promoted into a trusted claim.

The audit validates the full deterministic result against original objects, not only a self-reported content hash or a short forbidden-phrase list. Exact source quotes are separated from generated prose and explicitly unverified. Source hashes/projections/locators prove supplied-content consistency, not patient/acquisition authentication. Independent medical explanation quality, review-priority utility, clinical supported/contradicted correctness, diagnostic accuracy, calibration, harm and urgency metrics remain **unavailable**; no suitable clinical reference was invented.

## Verification and replay

Final focused suite: **188 passed in 21.43 s**. Full suite: **1,373 passed (1,185 historical + 188 Phase 5.4), zero failures/skips, five existing WFDB/pandas warnings in 96.23 s**. [Focused](../artifacts/phase54/focused_tests.xml) and [full](../artifacts/phase54/full_tests.xml) JUnit evidence is retained. All seven generated outputs replay byte-identically. All 415 pre-existing captured files passed preservation before status/handover updates; final preservation is **413/415 byte-identical**, with only those two authorized documents updated. All three required upstream hashes, 42 Phase 1 distribution METADATA files and 27 legacy package versions remain unchanged within the explicit manifest scope; not every runtime binary is byte-hashed. The [closure summary](../artifacts/phase54/phase54_summary.json) records exact source/code/product hashes, test data, baseline comparisons and created/changed inventory. Original no-model guards confirm no weights loaded/forward execution. Earlier parser/inference assertions are historical replay/source checks, not new ECG inference or independent NLP performance.

Compared with the reported 187-test baseline, one failed-run regression adds explicit source flags and intermediate manual-attention assertions. The archived initial evaluation and continuation snapshot were preserved; no upstream fixture or source artifact changed. Recomputed explanation/quotation/score/inheritance counts remain 176 / 131 / 113 / 159, with 17 untrusted-inheritance exclusions, 41 blocked-primary requests and 98 manual-primary requests. The change is visibility of intermediate review: three blocked requests additionally show manual review (pipeline secondary applicability 36→39 versus the original first pass; already 39 at continuation entry), and all three intermediate claim attention objects now expose manual_review_required explicitly. No final claim/score or completed comparison is added for those failures. Six unsafe wording controls still reject. No old result was discarded or reclassified to improve a rate.

The fixed evaluation epoch is the before-change manifest's UTC capture, explicitly labeled as such. Content does not depend on a new runtime clock, output directory or random sampling. Repeat runs use a fresh .tmp child, compare all seven outputs byte-for-byte and leave canonical/historical results intact. New schemas/contract/policy are versioned separately from frozen earlier protocols.

## Complete Phase 5 engineering closure

| Mini-phase | Completed engineering capability | Evidence still unavailable |
|---|---|---|
| 5.1 | Four-track benchmark design, metadata/reference/split audit and frozen protocol | Independent complete clinical labels/negatives, actual checkpoint training/exposure assurance and complete test cohort |
| 5.2 | Separate C/D engineering metrics with exact original fixture/claim/failure denominators, replay and source validation | Clinical diagnostic/verification correctness, real pairing and independent medical explanation gold |
| 5.3 | Versioned independent-annotation instructions/schema/templates, private blind exports, immutable submissions and adjudication validation | Authorized eligible cohort, real independent A/B/adjudicator roster/submissions, actual adjudication and inter-annotator agreement |
| 5.4 | Nonclinical verification attention, source-bound deterministic explanations, explicit failure events and trace/blocker/wording audits | Validated clinical prioritization utility, diagnostic reliability, calibration, harm/urgency/treatment or real-world effectiveness |

Phase 5 closes as a reproducible **research-engineering** phase. A/B remain clinically/evidentially incomplete; C/D and the review layer have specification-level engineering evidence only. The ten ECG parity records remain validation reproduction cases, not independent diagnostic validation. The original Phase 3.3 adversarial parser limitations remain; traceable wording and definite enums do not establish correct interpretation. Phase 5.3 still has zero actual independent human annotations/adjudications and no agreement measurement. Dataset narrative presence is not authorization or appropriate independent reference. No synthetic association becomes an authenticated report/ECG pairing.

Every existing clinical blocker remains. No app is built, no supported/contradicted clinical verdict is enabled, no finding/rate/lead/severity/harm policy is expanded and no model/parser/preprocessing/threshold is changed. Any future real annotation/evaluation or application phase requires a separate instruction and the appropriate reference/provenance/privacy prerequisites. Stop after Phase 5.4; do not begin Phase 6.

## Exact Windows PowerShell reproduction

All current work was performed by the agent; no manual installation or data acquisition is required. To reproduce existing fictional evaluation and source/trace/wording audits:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
$repeatDir = Join-Path '.tmp' ('phase54-repeat-' + [guid]::NewGuid().ToString('N'))
.\.venv\Scripts\python.exe scripts\evaluate_review_explanations.py --output-dir $repeatDir
if ($LASTEXITCODE -ne 0) { throw 'Review explanation evaluation failed' }
foreach ($name in @('attention_policy.json', 'verification_attention.schema.json', 'review_explanation.schema.json', 'explanation_contract.json', 'synthetic_review_cases.json', 'explanation_evaluation.json', 'safety_audit_results.json')) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $repeatDir $name)).Hash -ne (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path 'artifacts\phase54' $name)).Hash) {
        throw "Replay differs: $name"
    }
}
.\.venv\Scripts\python.exe -m pytest -q tests\test_review_explanations.py -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase54-focused-tests --junitxml=.tmp\phase54-focused.xml
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase54-full-tests --junitxml=.tmp\phase54-full.xml
```

The initial canonical evaluation used the script without --output-dir. Existing outputs are now protected by exclusive-write guards; use a new temporary child for each replay. Private real source data is not accepted by this fixed-fictional evaluation wrapper. The opt-in pure API requires explicit original objects/references and appropriate local handling of any source quotes; no live application workflow is introduced.
