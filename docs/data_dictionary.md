# Version 1 contracts
Source: src/cardioguard/schemas.py. Export machine-readable JSON Schema with each model's model_json_schema(). Unknown fields are rejected. All contracts carry schema_version=1.0.

ECGInput: record/patient identifiers, positive header sampling_frequency, twelve distinct header lead_names, positive samples-by-12 signal_shape, local signal_path. Physical units stay in inspection output.
ECGFindings: record_id, model_name/version, original_output_reference and findings. Each finding has a normalized name, nullable prediction, bounded nullable confidence and evidence list. Confidence is model confidence, not clinical certainty. Evidence source distinguishes dataset_annotation, ecg_model and signal_measurement, with traceable reference.
ReportClaims: report_id, original_report and claims. Each claim preserves original_text, identifier, finding, positive/negative polarity, definite/possible/uncertain certainty, nullable lead list and severity. Severity is textual attribution, not validated estimation.
Verification: claim_id, supported/contradicted/uncertain verification_status, nullable enumerated error_category, evidence, bounded nullable confidence and required reason. No decision algorithm is implemented. Missing evidence must remain uncertain in future logic.

Closure semantics (design for future adapters): Finding.confidence stores the model class-presence score for either positive or negative prediction; it is not automatically 1-score when prediction is false. Prediction null means unavailable/insufficient evidence. Keep Verification.confidence null until its verification-level meaning is separately validated. These meanings are documented policy, not semantic validators in the current schema implementation.
