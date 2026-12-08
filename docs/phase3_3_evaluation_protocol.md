# Phase 3.3 — frozen adversarial evaluation protocol

Protocol date: 2026-11-08. This protocol and gold labels are fixed before either parser runs on the new reports. This is report-language engineering evaluation, not clinical validation.

## Development versus evaluation and blinding

Phase 3.1 fixtures and the Phase 3.2 80-report/93-claim set are development material. Preserve all their bytes/results and do not rename their perfect development scores as independent generalization performance.

Create a new internally authored adversarial set, spanning the requested language categories and including simpler compositional controls. Gold authoring imports no parser, prediction, tokenizer or parser-generated annotation. Literal source/mention quotations and labels are manually specified; code only calculates offsets from these quotations. Freeze the JSON, authoring source, protocol and parser/schema hashes before evaluation. No new-report parser call occurs before that freeze.

There is no separate human annotator in this session. The author is familiar with the earlier implementation/development examples. **Blinding is to new-report predictions, not to parser design or project vocabulary.** Describe this as internally authored, prediction-blinded synthetic evaluation, not independently annotated, inter-rater assessed, clinically representative or statistically powered. Distinct valid nonempty report strings must not duplicate Phase 3.2; empty/malformed structural controls may recur and are explicitly identified.

Neither parser is tuned or changed during this evaluation. Initial and final runs use the same frozen parser and gold; retain both artifacts even when identical. If a later authorized fix is made, preserve the initial artifact and disclose loss of frozen-test status for that comparison. No gold correction is made to improve a score.

## Gold definitions

The vocabulary is limited to sinus_rhythm, atrial_fibrillation, sinus_tachycardia and sinus_bradycardia. Null findings preserve unsupported meaning, not a successfully normalized diagnosis. Unknown polarity/uncertain certainty is preferred for genuinely ambiguous meta-negation; explicit text-level negation remains negative. The annotation is not a clinical truth judgment.

Use one claim per finding mention, including repetitions and contradictions; never resolve contradictions or silently delete a retracted statement. A gold source span is the smallest independent assertion retaining necessary cues and terminal punctuation. Shared governing cues can make several gold claims share a full source span. Each also has a literal mention anchor; unknown assertions use their full nonterminal-punctuation phrase. Offsets count original Unicode code points, end-exclusive. Recognizable typographic heading/bullet prefixes are structural and excluded from claim spans; the complete report remains preserved. Unrecognized medical text remains a claim.

Polarity, certainty and temporal context are independent. Explicit current/past expressions and unambiguous tense/intervals may establish gold temporal context. A comparison with a prior ECG does not make a clearly current assertion historical. Unspecified time never means current. Nested or ambiguous assertions may receive unknown polarity/uncertain certainty; time is still annotated separately. Location, severity and rate/qualifier text are literal substrings and attach only where the wording establishes the relationship. Preserve exclusion within location wording without changing the main finding's polarity. Unknown or disputed attachment can remain null; do not invent missing information.

All gold fields are explicit: finding, polarity, certainty, temporal_context, severity, rate_or_qualifier, location, normalization_status, source text/span and mention span. The artifact contains authored rationale/category tags. Difficult examples remain in all applicable denominators.

## Version-specific matching and scoring

**Common primary comparison for both versions:** exact source_start/source_end, one-to-one as a multiset. When several gold claims share a span, pair in annotated mention order with parser emission order. Finding labels never choose a matching partner. Missing gold occurrences are FN; extra/duplicate/unannotated emitted occurrences are FP. A correct finding at the wrong source boundary is not a primary TP. This deliberately strict boundary measure must not be confused with overall clinical/semantic correctness.

**v1.2 supplementary matching:** exact mention_start/mention_end, one-to-one, retaining the Phase 3.2 scorer's methodology. This diagnoses detection despite different clause boundaries; it does not replace the primary result or supply offsets to v1.1. Mention offsets and temporal accuracy for v1.1 are not applicable, not zero or imputed values.

For each common field, report:

1. End-to-end exact agreement: correct values on primary matched claims / (gold claims + primary FP). Missing/extra claims are incorrect. Explicitly annotated nulls can be correct null retention; omitted annotations are invalid.
2. Conditional exact agreement on primary matched claims, denominator TP, to distinguish boundary/detection errors from labeling errors. Display the denominator; never substitute this conditional number for end-to-end performance.
3. Canonical finding normalization and explicit-null retention separately. Non-null attribute exact precision/recall accompany null-inclusive severity/rate/location agreement.

Gold wording labels are shared across versions. v1.1 cannot expose temporal context and historically uses conservative unknowns for past assertions. Record resulting common-field disagreements and explain their representational limitation; do not silently map historical gold into current assertions or discard it. The versions are not interchangeable clinical interfaces.

Validate source-slice integrity on every prediction independently of gold boundaries. Score exact gold source boundaries, original-report preservation, and v1.2 mention/context-cue slice integrity separately. All source-preserving output can still be semantically incorrect. Unexpected parser exceptions count as missing claims and a report-level failure.

Malformed-input error classes are scored separately; they have no gold claims and do not enter claim-field denominators. Valid empty reports have zero gold claims; any output is FP. No difficult, unsupported, contradictory or partially normalized claim is excluded. Undefined zero-denominator scores are null. Categories overlap, so totals are not additive.

## Error analysis

Retain every mismatch with case ID, gold or prediction, version and error category. Classify source-boundary missing/extra occurrences as segmentation errors; separate genuine invalid source indices as source-offset errors. Classify matched-label errors as finding normalization, negation scope, certainty, temporal context, attribute attachment or unsupported-language/coverage errors. Preserve parser exceptions/input errors explicitly. Diagnostic v1.2 mention-aligned errors may identify semantic failures hidden by primary boundary mismatches. Counts from primary and diagnostic layers are not deduplicated incident counts.

Review examples in every observed category. Recommend remedies only from these observations, without fitting them during this frozen evaluation. Compare the existing deterministic v1.1/v1.2 strategies; a new tuned strategy is optional and would need separate provenance. No LLM or external NLP service is introduced.

## Gates, exclusions and interpretation

There is no predeclared parser-performance threshold for closing an evaluation phase. Completion requires an honest frozen evaluation, reproducibility, explicit error/limitation reporting, version-contract tests, a passing engineering regression suite and preservation checks. Poor parser scores remain poor; passing the infrastructure/regression suite does not mean agreement with all adversarial gold.

Any substantive language errors prohibit claiming unrestricted interpretation or clinical reliability. Phase 4 needs its own evidence semantics, safeguards and evaluation; no verifier, ECG evidence-alignment consumer, harm score or application is built here. The parser, schemas, Phase 3.2 gold/results, historical ECG implementations/artifacts and dependencies remain unchanged throughout this experiment.
