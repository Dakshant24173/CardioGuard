# Benchmark readiness — generated Phase 5.1 matrix

Clinical diagnostic evaluation is not ready. No composite accuracy or actual ECG performance is calculated.

| ID | Track | Task | Status |
|---|---|---|---|
| A_inventory | A | Reference/mapping/availability inventory | ready_for_engineering_evaluation |
| A_AFIB | A | atrial_fibrillation discrimination | blocked_missing_reference |
| A_SBRAD | A | sinus_bradycardia discrimination | blocked_missing_reference |
| A_SR | A | sinus_rhythm discrimination | blocked_missing_reference |
| A_STACH | A | sinus_tachycardia discrimination | blocked_missing_reference |
| A_independent_test | A | Independent current fold-10 test | blocked_provenance |
| B_historical_synthetic | B | Frozen parser engineering baseline | ready_for_engineering_evaluation |
| B_independent_annotation | B | Independent report-language evaluation | blocked_independent_annotation |
| C_engineering | C | Association/mapping/comparison invariants | ready_for_engineering_evaluation |
| C_clinical_verification | C | Clinical supported/contradicted decisions | not_applicable |
| D_pipeline | D | Orchestration execution/failure consistency | ready_for_engineering_evaluation |

## A_inventory

Reference: dataset_annotation

Availability: {"local_100_hz_pairs": 13, "patients": 18869, "records": 21799}

Patient split: Metadata-disjoint patient folds; waveform duplicate/exposure independence not established

Annotation limits: Disease prevalence or diagnostic accuracy from unlisted labels

Prerequisites: Engineering fixture requirements only

Permitted metrics: annotation listing support/fractions; unknown label counts; split intersections; local file availability

Prohibited claims: Clinical validation; Composite four-track accuracy; Disease prevalence or diagnostic accuracy from unlisted labels

Next action: Preserve census and resolve binary reference/provenance before performance

## A_AFIB

Reference: dataset_annotation, no independent complete binary reference

Availability: {"clinical_negatives": 0, "listed": 1514, "unlisted_unknown": 20285}

Patient split: Source metadata split verified; actual run/exposure unresolved

Annotation limits: Sensitivity/specificity/precision/F1/AUROC/AP/clinical prevalence now

Prerequisites: Explicit positive/negative reference ascertainment; Actual checkpoint exposure assurance; Complete predeclared waveform/score cohort; Approved validation/operating policy if binary decisions

Permitted metrics: Annotation inventory only

Prohibited claims: Clinical validation; Composite four-track accuracy; Sensitivity/specificity/precision/F1/AUROC/AP/clinical prevalence now

Next action: Do not calculate model performance; independently justify references first

## A_SBRAD

Reference: dataset_annotation, no independent complete binary reference

Availability: {"clinical_negatives": 0, "listed": 637, "unlisted_unknown": 21162}

Patient split: Source metadata split verified; actual run/exposure unresolved

Annotation limits: Sensitivity/specificity/precision/F1/AUROC/AP/clinical prevalence now

Prerequisites: Explicit positive/negative reference ascertainment; Actual checkpoint exposure assurance; Complete predeclared waveform/score cohort; Approved validation/operating policy if binary decisions

Permitted metrics: Annotation inventory only

Prohibited claims: Clinical validation; Composite four-track accuracy; Sensitivity/specificity/precision/F1/AUROC/AP/clinical prevalence now

Next action: Do not calculate model performance; independently justify references first

## A_SR

Reference: dataset_annotation, no independent complete binary reference

Availability: {"clinical_negatives": 0, "listed": 16748, "unlisted_unknown": 5051}

Patient split: Source metadata split verified; actual run/exposure unresolved

Annotation limits: Sensitivity/specificity/precision/F1/AUROC/AP/clinical prevalence now

Prerequisites: Explicit positive/negative reference ascertainment; Actual checkpoint exposure assurance; Complete predeclared waveform/score cohort; Approved validation/operating policy if binary decisions

Permitted metrics: Annotation inventory only

Prohibited claims: Clinical validation; Composite four-track accuracy; Sensitivity/specificity/precision/F1/AUROC/AP/clinical prevalence now

Next action: Do not calculate model performance; independently justify references first

## A_STACH

Reference: dataset_annotation, no independent complete binary reference

Availability: {"clinical_negatives": 0, "listed": 826, "unlisted_unknown": 20973}

Patient split: Source metadata split verified; actual run/exposure unresolved

Annotation limits: Sensitivity/specificity/precision/F1/AUROC/AP/clinical prevalence now

Prerequisites: Explicit positive/negative reference ascertainment; Actual checkpoint exposure assurance; Complete predeclared waveform/score cohort; Approved validation/operating policy if binary decisions

Permitted metrics: Annotation inventory only

Prohibited claims: Clinical validation; Composite four-track accuracy; Sensitivity/specificity/precision/F1/AUROC/AP/clinical prevalence now

Next action: Do not calculate model performance; independently justify references first

## A_independent_test

Reference: dataset_annotation; actual checkpoint run manifest unavailable

Availability: {"local_100_hz_pairs": 0, "records": 2198, "saved_inference_records": 0}

Patient split: Current patient separation passes, independence unproven

Annotation limits: Independent unseen test accuracy

Prerequisites: Checkpoint actual training/exposure provenance; Appropriate independent references and waveform coverage; Sealed authorized final analysis

Permitted metrics: Metadata/exposure limitation reporting

Prohibited claims: Clinical validation; Composite four-track accuracy; Independent unseen test accuracy

Next action: No test performance or threshold choices

## B_historical_synthetic

Reference: internal synthetic gold

Availability: {"claims": 104, "reports": 72}

Patient split: not_applicable: synthetic report IDs are not real patient identities

Annotation limits: Independent human/clinical NLP gold or generalization

Prerequisites: Retain historical matching units and denominators

Permitted metrics: Unchanged Phase 3.3 source/mention P/R and field/error/span metrics

Prohibited claims: Clinical validation; Composite four-track accuracy; Independent human/clinical NLP gold or generalization

Next action: Preserve baseline; any new tuning needs new development and separately frozen evaluation

## B_independent_annotation

Reference: unavailable

Availability: {"independently_annotated_reports": 0}

Patient split: Unavailable until trusted cohort/patient identity exists

Annotation limits: Clinical/parser accuracy from internal authored cases

Prerequisites: Independent annotation/adjudication; Frozen gold before new predictions; Template/patient grouping

Permitted metrics: Reference-gap reporting

Prohibited claims: Clinical validation; Composite four-track accuracy; Clinical/parser accuracy from internal authored cases

Next action: Obtain separately authorized independent material; do not relabel development as test

## C_engineering

Reference: synthetic specification and caller assertions

Availability: {"phase42_cases": 35, "phase43_cases": 44}

Patient split: not_applicable: no actual report/ECG pairing established

Annotation limits: Diagnostic or verification accuracy

Prerequisites: Engineering fixture requirements only

Permitted metrics: Source binding acceptance/rejection; Exact mapping/polarity preservation; Unknown/abstention/review handling; Replay and explanation traceability

Prohibited claims: Clinical validation; Composite four-track accuracy; Diagnostic or verification accuracy

Next action: Design versioned engineering cases only; retain all blockers

## C_clinical_verification

Reference: unavailable independent pairing/reference

Availability: {"clinical_verdicts": 0}

Patient split: Unavailable/unverified real pairing

Annotation limits: Clinical verification confusion matrix under all-abstaining policy

Prerequisites: Authenticated report/acquisition pairing; Independent adjudication and justified eligible policy

Permitted metrics: Abstention coverage as an engineering state

Prohibited claims: Clinical validation; Composite four-track accuracy; Clinical verification confusion matrix under all-abstaining policy

Next action: Do not manufacture verdicts or ground truth

## D_pipeline

Reference: fictional requests and explicit fault expectations

Availability: {"corrupted_output": 5, "injected_execution_error": 1, "invalid_input": 18, "valid": 36}

Patient split: not_applicable: fictional identity assertions

Annotation limits: Clinical correctness or model generalization

Prerequisites: Engineering fixture requirements only

Permitted metrics: Valid-input completion; Invalid-input rejection; Separate corrupted-output/runtime failure attribution; No final output on failure; Determinism/immutability/blocker preservation

Prohibited claims: Clinical validation; Composite four-track accuracy; Clinical correctness or model generalization

Next action: Use explicit frozen expected subsets/denominators; do not score a composite
