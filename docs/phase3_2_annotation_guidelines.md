# Phase 3.2 — annotation and synthetic scoring specification

Specification date: 2026-11-08. Author these expectations before implementing the advanced rules. The dataset is authored from these linguistic conventions, never from parser outputs. The same development author supplies the conventions and synthetic examples; this is not blinded, independent-clinician annotation or an unseen clinical test set.

## Schema decision before implementation

Version 1.1 has no temporal field. Its historical wording conservatively uses unknown polarity/uncertain certainty, so it cannot express a definite past assertion independently of current presence. It also lacks a mention anchor within overlapping shared-scope source clauses. Do not put either distinction into certainty or a rate field.

Introduce opt-in **ReportClaims 1.2**, retaining every 1.1 field and its source-slice validation, with temporal_context (historical/current/unspecified/uncertain), mention_start/mention_end and context_cues (typed exact source spans). The default parse_report API and 1.1 schema remain unchanged. Explicit schema migration upgrades legacy objects with unassessed temporal context; it does not infer current findings or silently discard temporal information. Version-aware consumers must explicitly select 1.2.

## Annotation unit and source spans

One textual finding mention is one claim, including repeated or contradictory mentions. Preserve unknown assertions. The source span is the smallest independent clause that retains its governing linguistic cues and terminal punctuation. Shared-scope lists may repeat the complete clause as each claim's source span. A separate mention span identifies the literal finding anchor; unknown assertions use their nonterminal-punctuation phrase as anchor. Both spans use exact original Python Unicode code-point offsets, end-exclusive. Do not rewrite text to remove bullets/headings; adjust offsets instead.

Recognized headings/bullet markers alone are structural, not claims. Their text remains in original_report; inherited cues have exact context_cues provenance. Unknown terminology is not a structural heading and must survive. Attributes must be literal substrings of the corresponding source phrase; never expand lead ranges or infer rates/severity.

## Expected labels and examples

The normalized vocabulary stays at four findings. P/N/U below mean positive/negative/unknown; D/P/U certainty means definite/possible/uncertain. Certainty describes assertion wording, independently of temporal context and clinical correctness.

| Category | Example | Expected claim behavior |
|---|---|---|
| Simple/multiple | AF and sinus tachycardia. | Two positive/definite mentions, temporal unspecified; each independent coordinated item has its own source span. |
| Shared negation | No AF or sinus tachycardia. | Two negative/definite mentions; full clause spans preserve shared no. |
| Neither/nor | Neither AF nor sinus bradycardia. | Two negative/definite mentions; no positive conversion. |
| Postposed negation | AF and sinus tachycardia are absent. | Two negative/definite mentions, with the shared suffix retained. |
| Ambiguous negation | No AF and sinus rhythm. | Explicit first negation N/D; second U/U. Do not guess the second item's scope. |
| Incomplete cue | AF cannot. | AF U/U, partially normalized; do not infer what cannot means. |
| Possible/probable/suspected | Suspected AF. | P/P, never definite. |
| Cannot exclude | AF cannot be ruled out. | P/P; not a negative AF assertion. |
| Uncertain | AF is not definite. | U/U; no confirmed absence. |
| Historical | History of AF. | AF P/D, temporal historical; no current AF assertion. |
| Historical negative | No history of AF. | AF N/D, historical; does not establish current absence. |
| Current | Currently sinus rhythm. | sinus_rhythm P/D, current. |
| Unspecified | Sinus rhythm. | P/D, unspecified; unspecified never means current. |
| Uncertain time | AF, timing unclear. | AF P/D, temporal uncertain; do not overload linguistic certainty. |
| Resolved | AF resolved. | One historical positive/definite AF mention; no invented current-negative claim. |
| Separate times | Previously AF, now sinus rhythm. | Historical AF and current SR as separate claims. |
| Severity/localization | Mild ST depression in V2–V4. | finding null, partial; retain Mild and V2–V4, without model-verifiability. |
| Rate/response | AF with RVR. | AF P/D; preserve RVR as qualifier. No measured rate or cutoff is inferred. |
| Generic rate | Tachycardia at 120 bpm. | finding null; generic rate does not imply sinus subtype. |
| Normal/irregular | Normal ECG. Irregular rhythm. | Two retained partial/null-finding claims; neither implies SR/AF. |
| Abbreviations | SR; STACH; SBRAD; A. fib. | Same four canonical findings. Exact uppercase project rhythm codes and explicit sinus tachy/brady contractions are allowed; ST/SB alone remain unsupported. |
| Unknown | Brugada pattern. | finding null, U/U, unrecognized; retain phrase. |
| Repetition/conflict | AF. No AF. | Retain both assertions independently; do not adjudicate contradiction. |
| Formatting | History:\n• AF\nCurrent:\n- sinus rhythm | Two claims with inherited historical/current cues. Heading-only lines emit no claims. |
| Empty/malformed | Empty/whitespace vs null/list/control character | Empty report yields no claims; malformed input raises its annotated error class. |

Shared historical prefixes apply to a coordinated list until an explicit new temporal cue or independent sentence. Heading scope applies across its bullet lines; a new heading or blank line resets it. Neutral headings do not imply current time. Negation/possible headings supply traceable cues; a locally explicit conflicting cue stays conservative. Rate/localization attributes belong to their nearby coordination item, not every mention in a sentence. Ellipsis does not license inventing a sinus subtype.

## Scoring fixed before parser implementation

The authored JSON requires explicit gold fields for finding, polarity, certainty, temporal context, severity, rate_or_qualifier, location, normalization_status and both spans. Null means explicitly annotated absence; omitted fields are invalid, not free correct answers.

1. **Extraction precision/recall:** finding-independent, one-to-one multiset matching by exact mention_start/mention_end. Duplicate or unannotated emitted claims are false positives; missing mentions are false negatives. Matching never uses predicted finding/polarity/labels. Source-clause boundary agreement is scored separately.
2. **Field accuracies:** exact gold value on matched claims. Denominator is gold claim count plus unmatched predicted claims. Missing claims and extra claims are incorrect for every field; a null finding is correct only when explicitly annotated null. Report the numerator/denominator and unsupported-null/identified-finding strata.
3. **Attributes:** exact-match severity/rate/location accuracy uses the same denominator, including annotated nulls. Also report non-null exact-value precision/recall so null-heavy data cannot conceal failures. Wrong values contribute both a false positive and false negative.
4. **Source preservation:** validate each predicted original_text against the original report slice and its mention range against its source range. Separately score exact annotated source-span boundaries. Report-level original_report must match input exactly.
5. **Malformed inputs:** score error handling separately. They have no gold claims and are excluded from claim-field denominators. Empty valid inputs have zero gold claims, and any output is a false positive. No claims/cases are excluded for being unsupported or difficult.
6. **Category metrics:** apply identical rules to each tagged category. Tags can overlap, so category totals are not additive. Report every mismatch and parser exception, not only aggregate percentages.

Metrics are synthetic, specification-driven development measurements. The authored set is not a held-out clinical corpus. Freeze and hash the expected annotations before running the advanced parser; any later correction requires explicit provenance and a new dataset version. Do not alter gold labels or matching rules to hide a parser failure.
