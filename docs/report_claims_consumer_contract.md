# Version-aware ReportClaims consumer requirements

Finalized for Phase 3 closure, 2026-11-08. This is a claim payload contract, not an ECG evidence-alignment consumer or clinical verifier. Structurally valid claims can still be linguistically wrong; Phase 3.3 demonstrates that limitation.

## Identify and validate the version explicitly

Use the required root schema_version string. Supported versions here are exactly **1.1** and **1.2**, not numbers, aliases or the older foundation version 1.0. Reject missing/unrecognized versions before choosing a model. Require parser_version, report_id, original_report and claims; require each nested claim's explicit version to match its report. Never guess a version from the presence of a field.

[report_contracts.py](../src/cardioguard/report_contracts.py) supplies only a structural validator:

```python
from cardioguard.report_contracts import validate_report_claims
validated = validate_report_claims(serialized_report_dict)
```

It performs no parsing, migration, model call, evidence lookup or verdict. The caller supplies a decoded dictionary, not an ECG record or probabilities. It preserves the payload's meanings/nulls and delegates to the existing strict Pydantic models. Extra clinical fields, unsupported canonical findings, invalid offsets or contradictory version metadata fail validation. Version 1.2 must explicitly include temporal_context, mention_start/mention_end and context_cues; missing temporal metadata is not filled with current or inferred from an ID.

All core claim fields must be explicit, including finding (which may be null), polarity, certainty, normalization_status, original_text and source offsets. Optional absent attributes retain schema-defined nulls. The validator is separate from the unchanged parser/schema implementations; all old contracts still exist.

## Supported producer interfaces

| Producer | Contract | Meaning and constraints |
|---|---|---|
| parse_report(text) | 1.1 / rules-0.1.0 | Legacy default; exact clause spans, no mention/time fields. Its historical-wording treatment is conservative and cannot expose historical/current context separately. |
| parse_report(text, schema_version="1.2") | 1.2 / rules-0.2.0 | Explicit temporal context, mention offsets and inherited context-cue provenance. No semantic correctness guarantee. |
| upgrade_v11(old_report) | 1.2 / v1.1-upgrade | Structural migration only; source_parser_version=rules-0.1.0, unassessed time and nullable mention offsets. |

Consumer version support must be explicit and tested. Strict v1.1 readers reject v1.2 fields rather than discard them. Parser IDs are deterministic for fixed text/parser versions; claim IDs alone are not globally unique and need report identity/version context. Treat validated objects as read-only; revalidate transformed serialized objects.

Producer/parser versions are declarative metadata, not authentication or proof that the named implementation actually ran. Trusted provenance must be established separately by the future integration.

## Migration and temporal interpretation

Use upgrade_v11 only as an explicit operation. It preserves original text, IDs, spans, labels and attributes; it never reparses a phrase. Every migrated claim has **temporal_context=uncertain**, even if a human might recognize history wording in the old text. The upgrader has not assessed that wording and must not invent temporal knowledge or claim the object was produced by rules-0.2.0. Mention offsets remain null rather than guessed from labels. Original v1.1 objects remain unchanged.

For fresh v1.2 objects, historical means a textual historical assertion, current means a textual current assertion, and **unspecified never means current**. Uncertain time also remains unassessed/ambiguous. None certifies the report is true, that the relevant episode occurs within an ECG window, or that historical absence implies current absence. v1.1 has no temporal field; do not synthesize current context when consuming it. There is no implicit downgrade that drops time or provenance.

## Source and null handling

Offsets use original Python Unicode code points with an exclusive end, not UTF-8 bytes or JavaScript UTF-16 indices. Always verify `original_report[start:end] == original_text`. Shared clauses may have overlapping source spans. v1.2 mention offsets disambiguate literal anchors within those spans; null migrated offsets cannot be treated as 0 or used for artificial anchor matching. Context cues can lie outside the claim span, for example in a heading, but must point to exact text in the whole original report.

Finding null means unknown/out-of-vocabulary meaning, not no finding or a clinically negative prediction. Attribute null means absent/unassessed extraction. Unknown polarity is not negative; linguistic certainty is not a clinical probability. Partially normalized and unrecognized text remains available for review. Do not discard it or convert it into a canonical diagnosis. An entirely absent mention creates no claim. Generic tachycardia/bradycardia, irregular rhythm and normal ECG do not imply the four target diagnoses. ST/T, lead and severity wording stays outside initial ECG verification scope.

## Preconditions for any future evidence consumer

Schema validity establishes structure/source lineage only. The adversarial evaluation contains wrong negation, certainty and temporal labels despite exact source preservation. A future consumer therefore needs its own validated interpretation/abstention or review policy; a definite enum alone cannot authorize automatic clinical contradiction.

Any Phase 4 implementation must independently establish ECG evidence semantics and availability, recording-time alignment, model validity/calibration/abstention, handling of unsupported or missing evidence, patient-aware evaluation, and explicit clinical-verification criteria. Parser output alone establishes none of these. No supported/contradicted status, clinical confidence, harm score, diagnosis/treatment recommendation or application is implemented by this contract validator.
