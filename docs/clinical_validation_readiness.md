# Clinical Validation Readiness — CardioGuard

CardioGuard is a research-engineering prototype. It has not been clinically validated and must not be used to make diagnostic or treatment decisions. The following items describe prerequisites for a future independent study; none is represented as completed.

## Governance and data access

- Obtain institutional review/ethics approval or a documented determination from the responsible institutional authority before accessing identifiable or protected clinical data.
- Establish lawful data-use agreements, consent or waiver where applicable, privacy controls, retention limits, access logging, and a protocol for security incidents.
- Use authorized ECG datasets with documented acquisition systems, sampling rates, lead definitions, units, patient linkage, and inclusion/exclusion criteria.
- Keep any development data separate from the independent external evaluation cohort. Prevent patient-level overlap, including repeated ECGs, across partitions.

## Reference annotations

- Define a clinical annotation manual before review, including the supported findings, time window, required evidence, and treatment of uncertain, absent, historical, and technically limited recordings.
- Have qualified independent experts annotate records without access to CardioGuard outputs when feasible.
- Prespecify how disagreements are recorded and adjudicated by an appropriately qualified reviewer. Preserve original annotations, adjudication decisions, annotator roles, and provenance.
- Do not treat model outputs, report text, or a single automated label as independent ground truth.

## Study design and analysis

- Freeze the model, preprocessing, label definitions, thresholds (if any), comparison rules, and statistical analysis plan before evaluating the external cohort.
- Use patient-level development/validation/test separation and a genuinely independent external test cohort from a relevant acquisition population. Document site, device, population, and temporal differences.
- Define primary and secondary endpoints with clinical collaborators before accessing test labels. Select metrics appropriate to the study question and prevalence; report uncertainty intervals and the handling of indeterminate/unavailable cases.
- Justify sample size from the prespecified endpoint, expected prevalence, desired precision or power, and patient-level clustering. No sample-size value is prescribed here because the endpoint, cohort prevalence, and intended precision have not been set.
- Evaluate calibration and clinically meaningful subgroups where scientifically justified, with prespecified analyses and enough data to support interpretable estimates. Do not infer subgroup safety from sparse counts.
- Preserve a complete analysis trail, including exclusions, missing data, software/model versions, protocol deviations, and all prespecified results. Report negative and inconclusive findings.

## Prospective evaluation and deployment gates

If a future intended-use claim requires it, plan prospective evaluation under the applicable institutional and regulatory framework, with predefined enrollment, reference standard, workflow, failure handling, monitoring, and stopping criteria. Separate research performance from any claim of clinical utility. Public release or clinical use would require independent governance, safety, security, usability, and regulatory review appropriate to the intended use.

## Current readiness

No independent expert annotations, ethics approval, authorized external clinical cohort, adjudication process, endpoint, sample-size justification, calibration study, subgroup study, or prospective evaluation has been supplied or completed in this repository. Numerical inference parity, schema validation, synthetic fixtures, and successful application tests are engineering evidence only; they do not establish diagnostic accuracy, clinical validity, or clinical benefit.
