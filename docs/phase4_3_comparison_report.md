# Phase 4.3 — engineering evidence comparison and discrepancy observations

Date: 2026-11-08. **Phase 4.3 engineering framework complete; every clinical comparison remains ineligible/review-required/indeterminate.** No clinical verifier, threshold, calibration claim, quality classifier, model inference, parser change, harm priority or application is introduced. Stop before Phase 4.4 or Phase 5.

## Initial inspection and before-change preservation

Inspected current status; project_overview/research_scope/system_architecture; Phase 2/3/4 handovers; Phase 4.1 evidence audit/contract; Phase 4.2 contract/report/schema/code/tests/synthetic artifacts; existing parser, evidence and integration validators; and dataset-access source/metadata fields. Older overview/architecture documents describe Phase 1 and planned future clinical/application components. They remain historical/planning documents, not evidence those components are enabled; current status/handover and this phase's contracts describe actual behavior.

Before implementation, captured [preservation_manifest.json](../artifacts/phase43/preservation_manifest.json): **337 existing files**, their SHA-256 hashes, allowed current-document updates and the 27-package legacy inventory. It includes all protected source/tests/configuration/docs/data/artifacts, root project configuration, 42 Phase 1 distribution METADATA files and legacy isolation configuration. It is not a bytewise snapshot of every environment binary.

## Implementation and validated interfaces

Created [comparison_contract.py](../src/cardioguard/comparison_contract.py) and [evidence_comparison.py](../src/cardioguard/evidence_comparison.py). Family/version/policy: **cardioguard.evidence_comparison / 1.0 / phase43-engineering-1.0**. The full [contract/field definitions](phase4_3_comparison_contract.md) and [JSON Schema](../artifacts/phase43/comparison.schema.json) describe source integration ID/policy/hash, original report/evidence identity/references, full literal claim snapshots, model/target/preprocessing provenance, observation/outcome states, review/restriction explanations, coverage, counts and explicit null clinical verdicts.

`compare_evidence(integration_payload, report_payload, evidence_payload, integration_reference=...)` requires all original sources. It first calls unchanged `validate_integration_sources`, which validates/reconstructs Phase 4.2 against independently validated report/evidence contracts, explicit association, identities, mappings, source hashes and current policy. Invalid/unsupported/malformed/tampered input raises; it is not silently repaired or converted into a clinical fallback verdict. Snapshotted source dictionaries remain unchanged.

The new `validate_evidence_comparison` checks internal consistency, content ID, exact simultaneous outcomes/counts, source readiness, inherited reasons and generated explanation text. `validate_comparison_sources` additionally reconstructs every result from all source payloads. A content digest is not authentication: deliberately coherently rehashed fabricated scores/polarity/time still fail source validation. JSON Schema is structural; Python validators implement additional cross-field/source rules. No external JSON Schema package was installed or claimed executed.

## What is compared and what is retained

Only the four exact approved mappings exist: AFIB/4 → atrial_fibrillation, SBRAD/59 → sinus_bradycardia, SR/61 → sinus_rhythm, STACH/62 → sinus_tachycardia. No fuzzy matching, extra diagnosis, severity/localization/lead/ST/T/normality verification or generic-rate conversion is added. Other exp0 output codes do not expand scope.

For each source claim, the framework preserves its exact ID/text/span/mention/context, normalization/finding, polarity/certainty/time and attributes; original candidate target/code/index/raw score/source pointer; and all Phase 4.2 blockers. Source model/scaler/encoder/inference/preprocessing lineage and original payload hashes remain traceable. Repeated claims remain separate; multiple claims can share one candidate score. An opposing textual polarity is a review observation, not a resolved clinical contradiction.

The observed score is the unchanged uncalibrated model class-presence crop maximum. Positive and negative illustrative AFIB claims both retain **0.82**. Negative claims never receive 1-score. High, middle, low and missing scores do not establish clinical truth/falsehood/absence or calibrated confidence. Missing model output stays null; invalid available output with a missing target is rejected. Unsupported claims remain unsupported even when other model scores exist.

## Outcomes and deterministic explanations

Each claim gets one observation (candidate_evidence_observed, candidate_evidence_unavailable or unsupported_claim) **and** comparison_ineligible, review_required and indeterminate. All apply simultaneously where appropriate. Root states remain blocked even for an empty claim list. Clinical verdict fields are required null, explicit nonclinical markers true and automatic clinical comparison count zero.

Every inherited root/claim restriction and parser review reason is retained and rendered in human language. Explanations quote the source claim, original polarity/certainty/time, exact target/index and original raw score or explicit absence of a usable score; explain the uncalibrated score; and state restrictions, abstention and lack of a clinical verdict. Templates and per-reason mappings are deterministic. They do not use an LLM or decide medical correctness.

Inherited unvalidated indicators expose possible/uncertain/unknown claims, repeated/opposing assertions, nested-scope/metatext/context problems, historical/unspecified/migrated time and unsupported attributes. No new general clinical discrepancy detector or comprehensive omission detector is claimed. Empty/unextracted claims do not establish absence of findings; high scores do not create missing report claims. Report coverage explicitly marks omissions unassessed.

Unauthenticated caller association, unverified patient/acquisition linkage, parser review and unassessed quality/calibration/clinical/temporal validity remain mandatory blockers. Current null recording time is preserved. Synthetic source-attested dates remain synthetic and do not establish report-reference time or temporal compatibility. No eligible clinical path is introduced by a vocabulary match, definite NLP label or available score.

## Optional dataset reference: unavailable

Inspected the existing local PTB-XL 1.0.3 metadata: **21,799 records**, with ecg_id/patient_id/recording_date/scp_codes/strat_fold/filename_lr fields. The existing access interface exposes metadata and SCP dictionaries but supplies no authenticated report/acquisition relationship. All current comparison fixtures are synthetic associations, and Phase 4.2 relationships remain caller-unverified. Historical ECG 8 waveform/row identity does not authenticate an arbitrary report association.

Therefore no dataset annotation join/reference observation is implemented or forced. Machine-readable dataset_reference is unavailable with null annotation_observation. No external data, raw patient report parsing, test-fold evaluation, label-based clinical adjudication or threshold/model tuning occurs. Any future appropriate reference must preserve annotation/fold provenance separately from raw model scores; PTB-XL labels are not independent clinical truth.

## Actual synthetic evaluation

[Dedicated script](../scripts/evaluate_evidence_comparison.py), [synthetic source fixtures](../artifacts/phase43/synthetic_comparison_examples.json) and [per-claim results/explanations](../artifacts/phase43/comparison_results.json) are new. The fixture provenance is explicit: 30 preserved Phase 4.2 accepted cases and five association failures, two new illustrative positive/negative AFIB=0.82 cases using the unchanged parser, and seven deliberate source/integration corruptions. This is engineering contract evaluation, not independent clinical/NLP gold or a new parser generalization benchmark. No real patient/report relationship is invented.

**44 cases: 32 accepted abstaining comparison records, 12 rejected inputs; 42 source claims.**

| Engineering outcome | Per-claim count |
|---|---:|
| candidate_evidence_observed | 33 |
| candidate_evidence_unavailable | 3 |
| unsupported_claim | 6 |
| comparison_ineligible | 42 |
| review_required | 42 |
| indeterminate | 42 |

Outcome counts overlap: each claim has four simultaneous states, totaling 168 state occurrences. They are not mutually exclusive clinical categories or accuracy rates. **42/42 claims require review; zero automatic clinical comparisons.** One accepted empty-report record has zero claims/outcome counts and explicit unassessed report coverage with root abstention.

The 12 rejected cases cover five prior missing/conflicting/ambiguous/stale caller associations plus incorrect target mapping, inverted negative score, missing target score in available evidence, tampered source polarity, removed mandatory blocker, inconsistent record ID and unsupported integration version. Malformed available evidence is not silently converted into a missing/negative score. Deliberate semantic tampering includes recomputed integration hashes; source validation still rejects it.

All accepted outputs repeat deterministically, including content IDs and explanations. All three original source dictionaries remain unchanged. Separately repeated evaluation produces the three schema/example/result artifacts byte-for-byte identically. No original phase artifact is overwritten.

## Executed tests and warnings

Final focused Phase 4.3 suite: **126 passed, zero failures/skips, 4.04 s**. An earlier focused run passed 123 cases before three additional internal consistency safeguards/tests were added. Complete final suite: **784 passed, zero failures/skips, five existing upstream warnings, 26.62 s** — **658 unchanged prior tests plus 126 new tests**.

Coverage includes all 25 requested scenarios; exact four mappings and original scores; positive/negative AFIB=0.82 without inversion; unknown/possible/historical/unspecified/migrated semantics; unsupported/null/ST/T and available/unavailable evidence; repeated/opposing/multiple claims; empty claims despite a high score; mandatory blocker/reason preservation; source IDs/hashes and mapping/polarity/time tampering; recomputed malicious digests; deterministic explanations/serialization; forbidden clinical verdicts/confidence/harm fields; optional reference unavailability; output-path boundaries; and historical before/after preservation. Production comparison imports neither the parser nor ECG/dataset runtimes.

Five warnings are existing WFDB Pandas4Warning messages about deprecated pandas inplace parameters. No tests were weakened/deleted/skipped/xfail-marked. The unchanged historical replay guards retain loader/ECG1/ECG8 assertions using hash-verified saved evidence, without deserializing or executing ECG model tensors. These remain saved-evidence integration assertions, not fresh runtime validation. No new dependency or environment replacement occurs.

## Preservation and completion verdict

Before/after checks find **335 of 337 pre-existing files byte-identical**, with only authorized current PROJECT_STATUS.md and docs/phase4_handover.md updates. Historical Phase 1–4.2 source/contracts/tests/reports/gold/results, raw recordings, weights/scaler/encoder, dependency configurations and all cache guards are preserved. All 42 Phase 1 distribution METADATA files and 27 legacy package versions are unchanged. [phase43_summary.json](../artifacts/phase43/phase43_summary.json) records the before-manifest hash, after-update hashes, new-file/product inventory, actual tests/replay evidence and completion gates.

All Phase 4.3 engineering gates pass. Available: traceable exact candidate observations, preserved semantics/provenance/restrictions, review discrepancy observations and deterministic explanations. Unavailable/unassessed: authenticated report/patient/acquisition relationship, generally reliable parser interpretation, waveform quality, clinical diagnostic validity/calibration, recording/report-time compatibility, clinical omission references and safe dataset-reference association. No clinical support/contradiction or accuracy is established.

Further work requires a separate instruction. Any future clinical comparison would need independently justified identity/time, parser/review, quality/classwise diagnostic/calibration/abstention and patient-aware reference-evaluation evidence; removing current blockers or adding arbitrary cutoffs cannot supply it. **Stop after Phase 4.3; do not begin Phase 4.4, Phase 5, harm prioritization or application development.**

## Exact Windows PowerShell reproduction

All work above was executed here. No manual setup, download or inference is needed. The evaluator writes only its three Phase 4.3 products or a project .tmp child, leaving the before-change manifest, closure summary and all historical artifacts untouched.

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.venv\Scripts\python.exe scripts/evaluate_evidence_comparison.py
.\.venv\Scripts\python.exe scripts/evaluate_evidence_comparison.py --output-dir .tmp\phase43-repeat-evaluation

$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe -m pytest -q tests/test_evidence_comparison.py --basetemp=.tmp\phase43-repeat-focused-tests
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase43-repeat-tests
```

The dedicated tests include source-validation/tampering/repeat checks and a fresh hash audit of every protected before-change file excluding the two authorized current documents. Their final before/after hashes are retained separately in the summary.
