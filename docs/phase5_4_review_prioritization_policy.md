# Phase 5.4 — verification-attention policy 1.0

Date: 2026-11-09. Concept: **verification_attention**. Policy: **phase54-verification-attention-1.0**. This is deterministic engineering workflow attention, not a clinical harm, severity, patient-risk, mortality, urgency or treatment mechanism. It changes no Phase 4 eligibility or clinical decision rule.

## Source truth and precedence

The layer uses the existing Phase 4.2 source-bound integration, Phase 4.3 comparison and Phase 4.4 pipeline APIs/validators. Required caller source objects/references are explicit; no report/ECG association is discovered or repaired. Upstream objects and all original statuses remain unchanged. Before development, 415 historical files were hash-captured and all three supplied frozen Phase 5.1/5.3 identities verified.

| Category | Applicability | Display precedence |
|---|---|---:|
| blocked | Required source validation rejects, or a required pipeline stage fails; no trusted final claim explanation is published | first |
| manual_review_required | The validated upstream source requires review, or retains interpretation/review reasons | second |
| evidence_incomplete | A relevant candidate/score/input/identity/time/mention field is unavailable, or the claim lacks an approved evidence vocabulary mapping | third |
| informational | A source-bound observation or an explicit validation event is recorded | fourth |

All applicable categories are retained in this order; primary is the first applicable one. This is an ordering of engineering tasks, not medical seriousness. Claim order/repetitions remain the original source order. No numerical harm score, finding-specific urgency, raw-score cutoff or sorting by score/polarity is implemented. A high score, definite enum or current-time label never resolves a blocker.

An unauthenticated/unassessed relationship or quality/calibration/clinical/temporal prerequisite is not automatically an integrity failure. Validated current sources retain manual review and unresolved blockers. A stale hash, mismatched association, rejected contract or explicit failed stage instead produces blocked attention. Evidence incomplete may coexist with an available candidate score when required identity/time metadata is unavailable. Unsupported vocabulary is labeled separately from a supported target with a null score. Neither implies a negative finding.

The exact deterministic availability-code set is in [attention_policy.json](../artifacts/phase54/attention_policy.json) and [review_attention.py](../src/cardioguard/review_attention.py): unavailable model/input, invalid/unsupported input, unavailable mention/v1.1 time metadata, unknown/unreliable recording time and unavailable patient/acquisition identity. Scores and finding identities are not inputs to the ranking rule. Other unresolved codes remain visible in their original review/blocker arrays even when they do not add another category.

## Inheritance and failure handling

Each explanation retains original root blockers, claim blockers and review reasons separately and in original order. The attention object also carries their deterministic effective union. Repeated reasons across layers are not mistaken for additional clinical events. Source failures are new layer guard reasons, clearly separate from inherited upstream blockers. Trusted intermediate integration restrictions in a failed PipelineRun are retained with original claim IDs, codes and exact source pointers, but do not become final claim interpretations or published candidate scores.

Each trusted intermediate restriction explicitly retains review_required=true, automatic_comparison_allowed=false and its own scoped verification_attention object showing manual_review_required. This describes only the validated intermediate integration snapshot. The run-level object stays pipeline_failed with blocked primary; known intermediate review reasons additionally make manual_review_required visible as a run-level secondary category. An absent run-level source review flag remains null, not invented true/false. The three comparison-validation failure fixtures therefore retain both blocked run attention and explicit intermediate manual-review attention.

Source-rejected inputs cannot establish a trusted blocker list. Their original objects/hashes and failure event are referenced, no source repair or claim promotion occurs, and trusted-inheritance metrics are unavailable for those items. A valid failed PipelineRun retains its actual error-stage/code/type and existing root/intermediate restrictions. Failed/unexecuted checks never become passed checks; no final comparison or fabricated indeterminate claim is created.

Valid empty reports receive one no_supplied_claims observation, retaining root review/abstention and explicit unassessed omissions. This does not mean a normal ECG, absence of disease, a negative finding or an assessed missing diagnosis. Integration-only inputs have no supplied comparison outcome; their explanation says so rather than manufacturing Phase 4.3 indeterminacy.

## Linguistic states and unsupported representations

Original positive/negative/unknown polarity, definite/possible/uncertain certainty and current/historical/unspecified/uncertain time (or v1.1 null) are copied without inference. A negative claim retains the original presence score; no 1-score or confidence conversion is used. Ambiguous wording flags are retained even when the old parser emitted a definite positive enum; the layer does not silently repair it.

The new explanation contract reserves explicit ambiguous polarity and richer annotation enums, but frozen Phase 4 source contracts cannot validate ambiguous polarity/probable or unknown certainty. Such incompatible input is **blocked**, not coerced to unknown/negative/definite. Known literal input labels are preserved separately as unvalidated scalar observations with exact field references; they are not trusted claims or completed independent annotations. No Phase 5.3 annotation is automatically converted or joined to an ECG. This is an explicit source limitation, not evidence the legacy pathway supports those representations.

## Evaluation interpretation

Existing Phase 4 families remain separate: 35 integration requests, 44 comparison requests and 60 pipeline requests. The latter families inherit/extend earlier cases, so they are not independent clinical samples. Expected primary attention comes from their frozen success/rejection/failure specifications, not desired new results. Policy-only branch controls exercise other primaries without inventing new eligible clinical cases.

| Source family | blocked primary requests | manual_review_required primary requests | evidence_incomplete applicable requests | informational applicable requests |
|---|---:|---:|---:|---:|
| Phase 4.2 | 5 | 30 | 34 | 35 |
| Phase 4.3 | 12 | 32 | 43 | 44 |
| Phase 4.4 | 24 | 36 | 59 | 60 |

Neither evidence_incomplete nor informational is primary in these current frozen fixtures because mandatory review or blocking takes precedence. Their zero primary counts are not missing evidence handling or evidence of clinical completeness. All counts concern engineering fixtures, not patient risk. [Safety audit and Phase 5 closure](phase5_4_safety_audit.md) records precise explanation-unit denominators, tests, negative controls and limitations.

Stop after Phase 5.4. The current system continues to abstain; Phase 6/application development requires a separate instruction.
