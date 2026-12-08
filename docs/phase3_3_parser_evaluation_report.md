# Phase 3.3 — adversarial parser evaluation and Phase 3 closure

Date: 2026-11-08 (Asia/Kolkata). **The evaluation/contract phase is complete; parser limitations remain substantial.** Both parser versions were frozen and left untuned. Completing this engineering investigation does not establish unrestricted interpretation, clinical accuracy or readiness for automatic verification. Stop after Phase 3.3.

## Inspection, provenance and prediction blinding

Inspected project status/handover, both Phase 3.1 documents, Phase 3.2 guidelines/report, all Phase 3.2 annotations/results/summary, both schemas/parsers, migration, scoring and existing tests. Preserved the Phase 3.2 development set and its results unchanged; it remains a specification-driven development result.

Before any new-report parser execution, wrote [the evaluation protocol](phase3_3_evaluation_protocol.md) and the [manual authoring source](../artifacts/phase33/annotation_source.py). Gold labels and literal quotations were explicitly authored by this coding assistant in that source; only offsets/novelty/hashes are computed. No parser or predictions are imported. The author knows the earlier implementation, so this is **internally authored, prediction-blinded evaluation**, not independent human annotation, blinded-to-design assessment, inter-rater agreement or clinical validation.

[Frozen gold](../artifacts/phase33/annotated_reports.json): **72 reports, 104 claims**. There are **64 nonempty valid reports**, two empty/whitespace controls and six malformed inputs. The deliberately varied set covers repeated constructions across the requested themes plus controls. This is adequate for a bounded engineering coverage/error audit, not for statistical power or clinical representativeness. None of its valid nonempty strings duplicates a Phase 3.2 report; recurring empty/malformed structural input types are acknowledged, retained and scored separately.

[Freeze record](../artifacts/phase33/annotation_freeze.json): **2026-11-07T20:17:57.431136+00:00**, or **2026-11-08 01:47:57 Asia/Kolkata**. Dataset SHA-256: **f100b303fd539db12b66e42602d9aa8a2e6987d08dcce2da752f0dc275a35869**. Protocol/authoring/parser/schema hashes were locked at that point. Gold, protocol and parser files remain unchanged.

## Scoring and version comparability

The [frozen protocol](phase3_3_evaluation_protocol.md) defines the common primary metric as exact **source-clause spans**, one-to-one with occurrence order for shared spans; predicted labels never choose a partner. Extra/duplicate occurrences are FP, missing occurrences FN. Semantic and attribute end-to-end agreements use **gold claims + primary FP** as denominator; every missing/extra claim receives no credit. Exact null retention is separate from canonical diagnosis normalization.

Conditional field agreement on primary matches is diagnostic and displays its smaller denominator. Non-null attribute exact precision/recall accompanies null-inclusive slot accuracy. V1.2 also has supplemental **mention-offset matching**, following the Phase 3.2 method, to diagnose detections with different clause boundaries. V1.1 has no temporal/mention field: those metrics are not applicable, not imputed. Stored v1.1 outputs remain unchanged; scoring-only source keys do not create a fake public mention field.

Phase 3.2's headline extraction used mention offsets; its 100% development scores cannot be directly compared with this phase's stricter source-boundary headline. The v1.2 supplementary mention view below uses that same matching unit and still shows a robustness gap on the new data.

Shared-span ordinal matching is conservative but imperfect: if a parser omits an earlier unknown mention, a later canonical mention can pair with that earlier gold slot. This can turn an omission into a primary label disagreement. Mention diagnostics disambiguate these instances; no labels are used post hoc to inflate primary matching. Literal preposition differences in location are exact-text disagreements, not necessarily different named leads. Both measurement limitations remain explicit.

## Initial and final results — no parser fixes or tuning

[Initial results](../artifacts/phase33/initial_evaluation_results.json), [final results](../artifacts/phase33/evaluation_results.json) and the repeated evaluation are **identical**. No parser, gold or scoring rule was changed to improve a score. Canonical result digest: **f8bab447cca4f079bbb903ef3bd092ef50e7a4ebb0a081e0ba7acc130a74f19f**. [Initial provenance](../artifacts/phase33/initial_evaluation_provenance.json) records evaluator/result hashes.

| Strict common source-span extraction | v1.1 | v1.2 |
|---|---:|---:|
| Gold claims | 104 | 104 |
| Predicted claims | 120 | 119 |
| Exact matched occurrences (TP) | 77 | 81 |
| Extra occurrences (FP) | 43 | 38 |
| Missing occurrences (FN) | 27 | 23 |
| Precision | 77/120 = **64.17%** | 81/119 = **68.07%** |
| Recall | 77/104 = **74.04%** | 81/104 = **77.88%** |

### Exact field agreement

E2E denominators are **147 = 104+43** for v1.1 and **142 = 104+38** for v1.2. Matched-only denominators are 77 and 81. The latter exclude missing/extra boundary cases and must not be used as overall accuracy.

| Field | v1.1 E2E | v1.2 E2E | v1.1 matched-only | v1.2 matched-only |
|---|---:|---:|---:|---:|
| Finding, including annotated nulls | 72/147, 48.98% | 78/142, 54.93% | 72/77, 93.51% | 78/81, 96.30% |
| Polarity | 63/147, 42.86% | 69/142, 48.59% | 63/77, 81.82% | 69/81, 85.19% |
| Certainty | 63/147, 42.86% | 69/142, 48.59% | 63/77, 81.82% | 69/81, 85.19% |
| Temporal context | N/A | 75/142, 52.82% | N/A | 75/81, 92.59% |
| Severity | 77/147, 52.38% | 81/142, 57.04% | 77/77, 100% | 81/81, 100% |
| Rate/qualifier | 73/147, 49.66% | 80/142, 56.34% | 73/77, 94.81% | 80/81, 98.77% |
| Location wording | 74/147, 50.34% | 78/142, 54.93% | 74/77, 96.10% | 78/81, 96.30% |
| Normalization status | 59/147, 40.14% | 76/142, 53.52% | 59/77, 76.62% | 76/81, 93.83% |

There are **81 canonical and 23 null-finding gold claims**. Strict canonical-only normalization with the same extra-output penalty is **57/(81+43)=45.97%** for v1.1 and **62/(81+38)=52.10%** for v1.2. Annotated-null retention is **15/(23+43)** and **16/(23+38)**, not successful diagnosis normalization. The field table includes these explicit nulls transparently; unannotated outputs are never correct.

| Non-null exact attribute precision / recall | v1.1 | v1.2 |
|---|---|---|
| Severity, 8 gold values | 4/6, 66.67% / 4/8, 50% | 5/6, 83.33% / 5/8, 62.50% |
| Rate/qualifier, 9 gold values | 5/14, 35.71% / 5/9, 55.56% | 5/9, 55.56% / 5/9, 55.56% |
| Location, 7 gold values | 1/8, 12.50% / 1/7, 14.29% | 2/8, 25% / 2/7, 28.57% |

### Source integrity, mention diagnostics and malformed inputs

Both versions preserve the original report for **66/66 valid inputs**, including the two empty reports, and return the expected error for **6/6 malformed inputs**. There are zero unexpected parser exceptions. Every predicted source slice is internally correct: **120/120** for v1.1 and **119/119** for v1.2. This **100% trace integrity does not establish correct segmentation or meaning**. Exact gold source-span E2E agreement is 77/147 and 81/142 respectively.

V1.2's supplementary literal-mention extraction has **98 TP, 21 FP, 6 FN**: precision **82.35%**, recall **94.23%**. Its mention-based E2E polarity/certainty/time agreement is **84/125=67.20%**, **83/125=66.40%**, **88/125=70.40%**. These diagnostics retain their different denominator/matching unit and do not replace the primary scores. Exact gold mention offsets on primary source matches are **78/142**; all emitted mention ranges satisfy their structural bounds. All **21/21** emitted context cues recover exact original text. V1.1 has no corresponding fields; none are invented for its output.

## Category-wise distribution and extraction

Tags overlap, so counts are not additive. Full field/attribute/source/error data for every category is in the results JSON.

| Category | Reports | Gold claims | v1.1 P / R | v1.2 P / R |
|---|---:|---:|---:|---:|
| abbreviations | 6 | 8 | 55.56 / 62.50% | 75 / 75% |
| attributes | 15 | 21 | 42.86 / 57.14% | 50 / 66.67% |
| certainty | 8 | 15 | 86.67 / 86.67% | 86.67 / 86.67% |
| control | 7 | 13 | 85.71 / 92.31% | 100 / 100% |
| coordination | 5 | 11 | 58.33 / 63.64% | 58.33 / 63.64% |
| correction | 1 | 2 | 100 / 100% | 100 / 100% |
| formatting | 11 | 17 | 39.13 / 52.94% | 52.17 / 70.59% |
| headings | 5 | 8 | 41.67 / 62.50% | 50 / 75% |
| input validation | 8 | 0 | Undefined | Undefined |
| long range | 4 | 6 | 44.44 / 66.67% | 44.44 / 66.67% |
| mixed time | 9 | 20 | 65.22 / 75% | 65.22 / 75% |
| negation | 2 | 2 | 33.33 / 50% | 33.33 / 50% |
| nested negation | 8 | 9 | 80 / 88.89% | 80 / 88.89% |
| repeated | 8 | 22 | 100 / 100% | 100 / 100% |
| temporal comparison | 3 | 4 | 16.67 / 25% | 16.67 / 25% |
| temporal interval | 5 | 7 | 75 / 85.71% | 75 / 85.71% |
| uncertainty | 2 | 3 | 75 / 100% | 75 / 100% |
| Unicode | 7 | 10 | 60 / 60% | 80 / 80% |
| unknown | 18 | 26 | 74.07 / 76.92% | 74.07 / 76.92% |

High extraction for repeated mentions does not mean their labels are right. For example, an excluded AF assertion can still be labeled positive. Conversely, literal boundary differences can lower extraction even where the mention is detected. The category breakdown and semantic errors must be read together.

## Error analysis and examples

[error_analysis.json](../artifacts/phase33/error_analysis.json) and the main results retain every primary/diagnostic mismatch, raw source, expected/actual value, version and classification. **48/66** valid reports have a primary mismatch in v1.1; **42/66** in v1.2. Counts below are mismatch events, not independent incidents or unique error rates. Primary and diagnostic layers overlap and are not summed.

| Primary mismatch category | v1.1 events | v1.2 events |
|---|---:|---:|
| Segmentation (FP/FN occurrences) | 70 | 61 |
| Negation scope | 14 | 12 |
| Certainty | 14 | 12 |
| Temporal context | N/A | 6 |
| Finding normalization/alignment | 5 | 3 |
| Attribute attachment/surface wording | 7 | 4 |
| Unsupported-language/normalization coverage | 18 | 5 |

No invalid emitted source offset or unexpected parser exception occurred. Gold-boundary failures are segmentation disagreements, not corrupt raw-text offsets.

- **FP/FN segmentation, e011:** `AF between 2018 and 2020;` becomes `AF between 2018` and an extra `2020;` claim. The gold interval assertion is missing under exact source matching. Fix direction: scope conjunctions inside date/interval expressions before splitting findings.
- **Formatting FP/FN, e025:** the unknown `RHYTHM INTERPRETATION »` heading becomes a claim; `→ AF` differs from gold `AF`. The mention remains detectable, but the primary boundary is wrong. Fix direction: independently specified heading/layout recognition, while retaining real all-capital medical claims.
- **Unsupported mention omission, e061:** `No epsilon-wave pattern or AF.` produces only an AF claim whose raw source still includes the unknown text; it does not emit the separate unknown mention. Source preservation alone does not meet complete semantic extraction. Fix direction: clause coverage/unknown-mention accounting, not broader canonical vocabulary.
- **Nested negation, e001/e002/e003/e046/e047:** meta-negation or lack of contrary evidence is flattened into a negative or possible-positive finding. Fix direction: explicit nested scope representation or conservative rejection/review of unresolved scope.
- **Absence of mention, e042:** `no AF mentioned` becomes negative AF rather than unknown presence. Fix direction: distinguish metatext from finding negation.
- **Unknown status, e048:** `AF status unknown.` becomes definite positive AF. Fix direction: attach uncertainty to the asserted status; do not trust definite as clinical confidence.
- **Temporal comparison/interval, e007/e008/e009/e013/e028:** prior references contaminate current time; last-winter/yesterday/ongoing duration or new headings are missed. Fix direction: explicit comparison targets and interval/tense rules under new annotations, without assuming unspecified is current.
- **Mixed certainty, e043:** a definite second finding is grouped under an earlier possible cue; exact source segmentation also fails. Fix direction: explicit cue-reset scope, supported by new frozen examples.
- **Attributes, e019/e021/e024/e052/e056/e057/e060:** long-range or shared adjectives are missed, a unit/range variant is not extracted, or the literal location differs only by `in`. Three matched v1.2 location disagreements are preposition-boundary differences, not different named leads. Distinguish boundary conventions from substantive wrong attachment before remedy design.
- **Normalization/alignment, e031/e035/e061:** A-fibrillation is an unsupported variant. Two v1.2 primary finding disagreements are shared-span ordinal pairing artifacts after an earlier unknown slot was omitted; mention diagnostics show the actual omission rather than a false claim that AF's label itself changed. No post hoc label-based rematching was used.

Some v1.1 past-assertion polarity/certainty differences are its documented temporal representational conservatism. They stay in common-field results, with temporal accuracy N/A. Gold is internal and unadjudicated: exact spans, attachment and conservative uncertainty are conventions, and ambiguous cases merit independent adjudication later. No case was removed because its annotation or outcome was difficult.

## Alternatives and adequacy decision

The existing clause-based v1.1 and context/mention-aware v1.2 paths are the two measured deterministic strategies. V1.2 offers needed temporal/mention representation and handles some formats better, but remains inadequate for unrestricted report language. Its higher scores here are descriptive, not statistically significant generalization evidence or proof of safety; nested-scope errors remain in both.

An explicit token/scope state machine or small grammar is a justified future direction for nested scope, interval boundaries and long-range attributes. A conservative unsupported-construction detector is another candidate, but its coverage/abstention must be independently evaluated. None is implemented or selected here, because tuning on this challenge would compromise its frozen-test interpretation. No LLM parser, external NLP service, dependency or canonical finding expansion was introduced.

## Consumer contract, tests and preservation

[Consumer requirements](report_claims_consumer_contract.md) define explicit version identification/rejection, migration, source/mention use, null handling and the limits of linguistic labels. [report_contracts.py](../src/cardioguard/report_contracts.py) validates serialized payload structure only; it is not an evidence consumer. Compatibility tests reject missing/unsupported producer versions, inconsistent nested versions, missing temporal metadata, invalid offsets, clinical extras and unsupported canonical names. Explicit v1.1 upgrade remains unassessed in time and preserves legacy fields.

**Complete suite: 435 passed, zero failures/skips, five existing WFDB/pandas warnings in 22.07 seconds.** All 335 earlier tests remain unchanged; 100 new cases test structural/source invariants on all 72 reports, freeze/novelty/reproducibility, visible failure capture, strict matching/FP penalties and consumer compatibility. New adversarial gold agreement is deliberately measured as the failing results above, not converted into a perfect regression assertion. No xfail or weakened old test hides those disagreements.

The unchanged Phase 3.2 no-model test layer and historical guards replay validated saved loader/ECG1/ECG8 evidence. No ECG weights were deserialized or run, and legacy integration assertions are saved-evidence replay, not fresh runtime validation. No real report, dataset or dependency was downloaded. [phase33_summary.json](../artifacts/phase33/phase33_summary.json) records final preservation hashes, runtime package inventory, gate results and file inventory. Parsers/schemas, Phase 3.2 gold/results, all Phase 1/2 implementations/artifacts and existing test/cache guards remain unchanged. Only the authorized current status/handover documents change among pre-existing files.

## Exact PowerShell reproduction

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.venv\Scripts\python.exe scripts/evaluate_parser_generalization.py
.\.venv\Scripts\python.exe scripts/evaluate_parser_generalization.py --output .tmp\phase33-repeated-evaluation.json

$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase33-repeat-tests
```

The evaluator verifies frozen gold/protocol/parser/development-file hashes first. Its output is restricted to its own result or a project .tmp path, protecting earlier artifacts. All work above has been performed in the existing environments; no manual setup is required.

## Phase 3 closure and Phase 4 boundary

Within the tested synthetic scope, the system reliably preserves full input reports, literal emitted spans, strict version structure and malformed-input behavior, and handles several simple approved findings/repetitions. It cannot safely interpret unrestricted negation, report metatext, temporal comparisons, unconventional layouts or long-range attachment. Exact source lineage and a definite enum do not repair those semantic errors.

Future modules can consume explicitly validated v1.1 or v1.2 objects with the documented limits. A future Phase 4 must independently establish parser coverage/review/abstention policy, ECG evidence validity/calibration/availability, recording-time alignment, unknown/missing evidence semantics and patient-aware claim-verification evaluation. Numerical ECG parity and synthetic parser scores establish none of those clinical criteria. No evidence alignment, supported/contradicted verdict, clinical confidence, harm prioritization or application is started.

All evaluation/contract/preservation gates are met; adverse parser performance is retained rather than hidden. **Phase 3 is closed as an engineering parsing/evaluation phase. Stop here; Phase 4 requires a separate instruction.**
