# Phase 5.4 — source-bound review explanation contract 1.0

Date: 2026-11-09. Family/version: **cardioguard.review_explanations / 1.0**. Generator version: **phase54-source-explanations-1.0**. Attention family/version: **cardioguard.verification_attention / 1.0**. This is a separate presentation/audit layer; existing parser/integration/comparison/pipeline schemas and outputs are unchanged.

Read [attention policy](phase5_4_review_prioritization_policy.md), [contract metadata](../artifacts/phase54/explanation_contract.json), [attention schema](../artifacts/phase54/verification_attention.schema.json), [explanation schema](../artifacts/phase54/review_explanation.schema.json) and [implementation](../src/cardioguard/review_explanations.py).

## API and source validation

`explain_sources(mode, sources, references) -> ReviewBundle` accepts one explicit source mode:

| Mode | Required source objects |
|---|---|
| integration | report, evidence, association, integration, migration (explicit Boolean) |
| comparison | report, evidence, integration, comparison |
| pipeline | pipeline (original PipelineRun), request (exact original API options) |

Every source key requires an explicit nonempty caller reference. The layer calls unchanged source-bound validators and, for integration, verifies against the actual original caller association/migration. Pipeline validation reproduces the original run; historical fault-injection cases must be audited under the same original test-only fault context. Normal use introduces no faults or new parser/ECG behavior. Raw-mode historical reconstruction may invoke the unchanged parser as part of existing source validation; it is not a new NLP benchmark.

The API performs no file/network discovery, clinical metadata join, source repair, fresh ECG inference, model loading or thresholding. It resolves JSON pointers within the supplied original objects and checks their canonical hashes. Caller locators may be opaque references or explicitly documented projections. They are not independent proof of original file identity, patient/acquisition authenticity or research authorization. The evaluation wrapper additionally pins real local source artifact bytes to the preservation manifest. A synthetic-projection locator in pipeline evaluation denotes the unchanged historical options/evidence combination, not an invented report/ECG association.

## Fields and trust levels

A ReviewBundle includes version/policy identity and canonical policy hash, content-derived bundle ID, source mode/state, source registry, explanation items and enforced null clinical verdict / zero automatic clinical comparisons. Source state is validated, source_rejected or pipeline_failed. Source documents retain caller locator, canonical object hash where obtainable, available source schema/type and trust/unavailability state. Missing/unhashable inputs remain explicit; no invented hash or identity fills them.

Each ReviewExplanation has a content-derived ID and one scope: claim, no_supplied_claims, run_failure or source_rejection. Where trusted/available it retains pipeline run ID, original report ID, claim ID/text/source and mention offsets, original polarity/certainty/time/normalization/canonical finding, evidence ID/ECG ID/model provenance, original candidate class/index/pointer and uncalibrated score. Canonical null/unsupported differs from supported-but-score-null. A zero score stays 0.0, not null or clinical absence. Model/scaler/encoder provenance remains the original source object. No date, patient identity, lead/severity estimate or medical conclusion is generated.

Comparison outcomes/status, source review-required value, exact root/claim blockers/review arrays, validation failure-stage/code/type, trusted intermediate restrictions, layer guard reasons, all attention categories/primary, reason details, six statements, limitations and trace references remain separate. Failure event source_review_required is null when the upstream run has no such field, not inferred false. A failed run has no trusted final claim/candidate score or invented comparison outcomes; validated earlier report identity/intermediate restriction snapshots may remain explicitly identified. Untrusted error-message text is not rendered into new prose.

IntermediateRestriction explicitly carries the original review_required and automatic_comparison_allowed flags plus a verification_attention object. That nested attention's validated state/manual-review primary describes the trusted intermediate only; trusted_intermediate_only=true and the enclosing run_failure scope distinguish it from a final claim interpretation. Its exact original review reasons/blockers remain source-bound. The parent run remains blocked first, with manual_review_required secondary where those known intermediate reasons apply. No completed comparison, final claim or final score is published for the failed run.

Legacy-incompatible input labels, including literal ambiguous polarity, can appear only in source_rejection's untrusted_label_observations. Their field/value/reference is retained, not reinterpreted. They do not become ClaimView, trusted annotation or clinical evidence. Phase 5.3 human annotations remain uncollected; no adapter is implied by the wider reserved explanation enums.

## Deterministic explanation and trace

Six fixed questions are answered in fixed order: report_claim, available_evidence, unavailable_evidence, remaining_limitations, abstention and prerequisites. Source/validation observations carry original-object references; policy limitations are explicitly identified. Templates describe supplied language/candidate availability, uncalibrated scores, inherited unresolved prerequisites and review/abstention. No LLM supplies correctness, polarity, certainty or treatment advice. Existing reason codes retain source-bound conservative descriptions; unknown codes remain visible with a neutral limitation.

Literal original wording is stored separately in ClaimView with **quoted_source_is_unverified=true**. It is not interpolated into a system medical assertion. Generated statement/reason/limitation prose is audited separately from the exact source quote. Quoted adverse wording must remain intact and labeled rather than being silently sanitized or endorsed. Attribute/severity/lead wording remains accessible through the original claim source reference and is not verified by this layer.

```mermaid
flowchart LR
  R[Original report and hash] --> C[Exact claim span and labels]
  C --> E[Original evidence and candidate pointer]
  E --> V[Source validation and stage trace]
  V --> B[Inherited review reasons and blockers]
  B --> X[Deterministic explanation and attention]
```

The trace object exposes report, claim, evidence, validation, review and explanation reference groups. Each reference names a source registry object, its canonical hash and an exact JSON pointer. A reviewer can resolve the original report slice, full integration claim (including attributes), target score/model lineage, validation outcomes and reasons. The final explanation ID binds all rendered fields, and the bundle ID binds source registry plus items. Equivalent content may share a content ID; repeated source occurrences remain separate source claim IDs/order.

## Audit boundaries

`audit_review_sources(payload, mode, sources, references)` validates internal schemas/content IDs, reconstructs the complete source-bound result, resolves all references, checks quoted report slices and candidate scores (including null), validates reason/blocker inheritance and checks generated prose. Rehashing a fabricated output cannot bypass full reconstruction. The fixed templates provide a stronger restriction than a finite forbidden-phrase list; six deliberately unsafe wording probes are rejected after malicious rehashing. Clinical verdict/risk extras and unsupported attention categories are rejected.

JSON Schema describes structure; Python validation adds source reconstruction, pointer/hash/quote/score/template and inherited-policy checks. This is supplied-object integrity and engineering traceability, not independent authentication, medical explanation quality, clinical diagnostic correctness or validated prioritization utility. Generated prose and raw quotes are different audit surfaces. No clinical accuracy, calibration, harm or urgency metric is available from these fictional fixtures.

Historical interfaces are not changed, and no review layer is inserted automatically into the old pipeline. This opt-in API keeps original outputs intact. [Evaluation/safety report and commands](phase5_4_safety_audit.md) closes Phase 5's engineering work; stop before Phase 6.
