# Phase 6.1 — Web interface specification

Date: 2026-11-09. **Planned interface only; no Streamlit files or widgets created.** Clean, readable research dashboard with generous spacing, restrained colors, accessible labels and five sections. Desktop browser first; narrower browser layouts stack cards. Status always uses text/icons as well as color, with no medical traffic-light classification.

## A. Home / Overview

Title: **CardioGuard**. Description: “Review the claims in an AI-generated ECG interpretation against explicitly supplied ECG evidence.” Persistent disclaimer: “Research prototype. Outputs are engineering review observations, not a clinical diagnosis or validated clinical decision-support result.” Start review navigates to input; it does not launch model inference. Show current mode (saved evidence / fictional demonstration / new ECG processing unavailable).

## B. ECG and Report Input

Label a disabled future ECG upload with the exact supported numerical target and the missing upload/provenance bridge. The intended first digital format is a single bounded WFDB header/data pair, not an ECG photograph. When enabled in a separately authorized phase, show accepted format/size limits and validation errors without echoing sensitive file paths. Do not advertise a general upload capability from the numerical validator alone.

Provide report text area and optional UTF-8 `.txt` input; only one is active. The verified decoder is a text loader, not a PDF/Word parser. Preserve original decoded text without silent strip, newline, Unicode or BOM rewriting. Advanced structured ReportClaims input must explicitly declare 1.1/1.2 and cannot combine with raw parsing overrides. Proposed app default is explicit parser 1.2; backend defaults remain unchanged.

Show source preview and exact four-finding scope, followed by explicit caller pairing confirmation. Patient/acquisition identity is unavailable unless legitimately supplied, and caller confirmation is not independent authentication. A submitted result binds a frozen source snapshot; editing any source resets the pairing and hides old results. Disable Analyze until actual prerequisites are present; never show a working new-ECG action that substitutes cached evidence.

## C. Processing

The app has its own states: draft, validating_inputs, awaiting_pair_confirmation, running_review, review_ready, blocked, failed, unavailable. These are **proposed session states**, not extra fields inserted into PipelineRun. A running operation gets an honest spinner, not guessed percentages or claimed intermediate completion.

The backend synchronous function has no progress callback. After return, show its ten actual stage records in source order; before return show only the currently invoked outer operation. Future streaming events require an explicit adapter design. ECG worker status, input byte validation and explanation audit are separate application stages and must not be presented as existing pipeline stage fields.

| Actual backend value | Display meaning |
|---|---|
| run completed_abstaining | “Processing completed; clinical comparison abstained” |
| run rejected | “Input or validation blocked this review” |
| run execution_error | “Processing failed”; show safe stage/code, no traceback |
| stage completed | “Completed” for that engineering operation only |
| stage abstained | “Abstained”; never medical success |
| stage rejected + error.code execution_error | “Failed”; retain original status/code in audit detail |
| stage rejected otherwise | “Blocked/rejected” |
| stage unavailable | “Unavailable” |
| stage not_executed | “Not run”; do not imply success |

## D. Results Dashboard

| Display | Actual source / rule |
|---|---|
| Overall status | PipelineRun.status and ReviewBundle.source_state; explanation failure overrides publishable UI state to blocked without rewriting backend |
| Workflow attention | Each explanation.verification_attention.primary plus every category/reason; label “Engineering review attention”; no medical risk rank |
| Claim list | Existing ordered explanation claim items; keep repetitions separate; no sorting by score or diagnosis |
| Original quotation | Exact claim text and start/end Unicode offsets; label “Unverified source quotation”; render as escaped plain text, never active HTML |
| Interpretation labels | Exact polarity/certainty/temporal/canonical or unsupported status; absent v1.1 time says unavailable, never current |
| Available evidence | Evidence source/model/class/index/pointer and original raw_probability only where the validated claim scope supplies it |
| Score label | “Uncalibrated model score (does not establish diagnostic correctness)”; preserve numeric value, no percent-confidence conversion, threshold/color decision or complement for negative claims |
| Missing evidence | Explicit null/unavailable/unsupported distinction; retain 0.0 as numeric, not missing or a negative finding |
| Comparison | Existing simultaneous outcomes and ineligible/review-required/indeterminate statuses; never supported/contradicted clinical badges |
| Why review | Exact review reasons, inherited root/claim blockers, reason details and all six deterministic explanation statements |
| Source trace | Session-scoped Report → Claim → Evidence → Validation → Review reason → Explanation pointers, hashes and schema/policy versions |

No supplied claims means no assessed omission coverage; no “normal” summary. A failed run shows a run-failure item and actual stage errors. Trusted intermediate restrictions, their explicit review flags and manual-review attention are shown in a clearly marked **intermediate restrictions** panel. They must not become final claim cards or score displays. Untrusted labels from source-rejected input stay labeled unvalidated, separate from trusted ClaimView. Source quotes may themselves contain medical assertions; the UI displays them as quotations without adopting them as system conclusions.

## E. Limitations and Audit

Keep inherited limitations visible: caller association unauthenticated; parser requires review; quality, calibration, temporal applicability and clinical validity unassessed; missing identity/time; four-finding vocabulary only; unsupported localization/severity/rate claims. Explicitly distinguish source integrity checks, numerical historical parity and synthetic engineering tests from clinical validation. No clinician endorsement, harm/urgency/mortality ranking or treatment advice.

Audit view includes exact run/explanation IDs, schema/policy versions and owning-session references. File-byte SHA-256 and canonical decoded JSON SHA-256 are different labeled identities; neither proves authenticity. Avoid displaying original private file paths or identifiers by default. Do not put sensitive contents/IDs/hashes in the URL, shared cache or operational logs. No auto-save/export or cross-session result gallery.

The first future UI acceptance check must demonstrate a completed-abstaining result, a blocked failure, missing evidence and a failed explanation audit without any success or clinical verdict substitution. Streamlit installation and render/session testing remain Phase 6.2 work. See [workflow](phase6_1_user_workflow.md) and [architecture](phase6_1_application_architecture.md).
