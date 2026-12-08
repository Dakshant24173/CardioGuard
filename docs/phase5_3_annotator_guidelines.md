# Phase 5.3 — annotator guidelines 1.0

Protocol: phase53-independent-annotation-1.0. Date: 2026-11-09. These instructions must be frozen before annotation. They describe textual assertions, not ECG diagnosis. No independent annotator has been recruited or labeled reports in this phase.

1. Work only in your assigned private A or B workspace. Read the frozen protocol and original authorized report; do not run the parser, inspect predictions or consult the other annotator. Verify your pseudonymous role and source hash; report a mismatch to the coordinator without guessing/replacing text.
2. Preserve each literal mention, including repetition and opposing assertions. Select the smallest independent assertion retaining governing cues/punctuation, then its exact finding anchor. Multiple findings under one clause may share the complete source span but have disjoint mention spans. Distinct nonidentical source spans cannot partially/nested-overlap. Context headings/cues have their own exact spans. Do not edit Unicode, accents, CRLF/LF or whitespace to improve offsets.
3. Normalize only one of the four approved canonical findings when the wording supports it. Unsupported/unrecognized/ambiguous wording retains exact spans and null canonical identity with status/comment; generic tachycardia is not automatically sinus tachycardia. Do not convert normal ECG, lead/ST/T wording or an unmentioned finding into a target diagnosis/negative.
4. Annotate polarity, certainty and time separately using the full categories in the protocol. Uncertainty is useful data; unknown and ambiguous are not failed annotation. Preserve context, questions, metatext, nested negation and temporal comparisons when present. Comments explain scope/attachment ambiguity without resolving clinical truth.
5. Record source-supported rate/severity/lead-location/duration/other attributes only. Every absent slot is null. Keep exact spans/units; no inferred rates/severity or expanded lead lists. Shared/uncertain attachment is explicit; uncertainty gets an attributes flag/comment.
6. For empty/whitespace-only text choose empty_report with no findings. For a nonempty report containing no explicit finding choose no_explicit_findings with no findings; administrative material does not imply clinical normality. Unsupported finding wording is still a finding occurrence, not automatically an empty report.
7. Submit only after independently reviewing the complete assigned cohort. Use aware timestamps, the exact study/protocol/source hashes, your pseudonymous ID and truthful blinding/authorship declarations. Once submitted, do not edit or overwrite files. Request a separately versioned correction through the coordinator; retain the original.

## Contextual reasoning examples

These short public phrases illustrate questions for annotators, **not universal preassigned labels or new clinical gold**. Full source context governs each decision.

| Wording | Contextual rule / question |
|---|---|
| No evidence of atrial fibrillation. | Does the author directly deny evidence of the finding in the relevant episode, or quote/describe another report? Annotate the actual assertion scope; do not infer time from the absence of a date. |
| Cannot exclude atrial fibrillation. | In a direct finding assessment, exclusion failure preserves possibility rather than definite absence. A quoted/historical/metatext use may change whose assertion/time is described. |
| History of atrial fibrillation. | A direct historical assertion does not establish current presence. Determine whether it is affirmed history, a heading, a question or reported uncertainty. |
| No history of atrial fibrillation. | Negation may target historical occurrence, not the current rhythm. Preserve that time/scope; do not manufacture a current negative. |
| Atrial fibrillation status unknown. | Status is explicitly unavailable; do not treat the bare finding words as a definite positive. Preserve the distinction between unknown status and ambiguous sentence meaning. |
| It is not clear that AF is absent. | Identify the nested scope. If no unique reading can be justified, retain ambiguous/unknown fields, exact negation cues and a rationale rather than canceling words mechanically. |
| Probable AF; now sinus rhythm. | Determine independent assertions, separate certainty and temporal cues and keep both mentions. Do not let one clause's cue silently govern the other. |

Use definite/possible/probable/uncertain/unknown as distinct **language** categories, never as probabilities. A statement of unknown status may have clear wording while its finding certainty remains unknown/uncertain; comments can distinguish those levels. Do not force labels to match parser capabilities. The new contract permits distinctions that ReportClaims 1.1/1.2 cannot represent directly. Those gaps remain visible for a future separately authorized evaluator.

Clinical text and comments must remain in the authorized access-controlled package. Do not paste examples from real reports into issues, logs, documentation or public fixtures. The CLI returns generic error codes; privately correct the specified schema/source issue without publishing source values. The coordinator must resolve language eligibility, training on separate non-evaluation material, clinical expertise where needed and privacy/consent/institutional requirements before actual work.
