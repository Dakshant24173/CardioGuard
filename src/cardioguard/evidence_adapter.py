"""Pure adapter over saved Phase 2 JSON bytes; never executes inference."""
import hashlib
import json
import math

from cardioguard.ecg_evidence import (
    ARTIFACT_HASHES, CLASSES, COMMIT, LIMITATIONS, TARGETS, ECGEvidence,
    FileReference, validate_ecg_evidence,
)


def adapt_saved_inference(report_bytes: bytes, *, reference: str,
                          expected_sha256: str, bundle: dict,
                          implementation: list[dict]) -> ECGEvidence:
    """Caller supplies a trusted report hash; the offline audit uses old ledgers.

    Hash equality proves identity with that reference, not clinical authenticity.
    Patient/fold/time were not saved in Phase 2 JSON: they stay explicitly null.
    """
    source = FileReference(path=reference, sha256=expected_sha256)
    if hashlib.sha256(report_bytes).hexdigest() != expected_sha256:
        raise ValueError("Saved inference report hash mismatch")
    report = json.loads(report_bytes)
    if report.get("status") != "passed" or report.get("inference_executed") is not True:
        raise ValueError("No successful saved inference output; use an unavailable evidence record")
    if (bundle["selection"], bundle["architecture"], bundle["official_commit"], bundle["output_dimension"]) != ("exp0", "fastai_xresnet1d101", COMMIT, 71):
        raise ValueError("Different selected model")
    if bundle["classes"] != list(CLASSES) or bundle["target_indices"] != {k: v[0] for k, v in TARGETS.items()}:
        raise ValueError("Bundle class map differs")
    for name, value in ARTIFACT_HASHES.items():
        if bundle["files"][name]["sha256"] != value:
            raise ValueError("Bundle artifact differs")
    model = report["model"]
    if model["selection"] != "exp0" or model["official_commit"] != COMMIT:
        raise ValueError("Saved output has another experiment/source")
    for name, key in [("weights", "checkpoint_sha256"), ("scaler", "scaler_sha256"), ("encoder", "encoder_sha256")]:
        if model[key] != ARTIFACT_HASHES[name]:
            raise ValueError("Saved output artifact differs")
    strict = model["strict_loading"]
    if strict["strict"] is not True or strict["missing_keys"] or strict["unexpected_keys"]:
        raise ValueError("Saved loading was not strict and complete")
    out = report["outputs"]
    if out["classes"] != list(CLASSES) or out["target_indices"] != bundle["target_indices"]:
        raise ValueError("Saved output class order differs")
    if out["per_crop_logit_shape"] != [7, 71] or out["per_crop_probability_shape"] != [7, 71] or out["aggregated_shape"] != [71]:
        raise ValueError("Saved output dimensions differ")
    values = out["aggregated_probabilities"]
    crops, logits = out["crop_probabilities"], out["crop_logits"]
    if len(values) != 71 or len(crops) != 7 or len(logits) != 7 or any(len(row) != 71 for row in crops + logits):
        raise ValueError("Missing original score or crop")
    numbers = values + [x for row in crops + logits for x in row]
    if any(type(x) not in (int, float) or not math.isfinite(x) for x in numbers):
        raise ValueError("Invalid/nonfinite raw model output")
    if any(not 0 <= x <= 1 for row in crops for x in row) or any(values[i] != max(row[i] for row in crops) for i in range(71)):
        raise ValueError("Saved aggregation or probability values are inconsistent")
    if out["all_finite"] is not True or out["probabilities_in_unit_interval"] is not True:
        raise ValueError("Saved output checks failed")
    for code, (index, _) in TARGETS.items():
        if out["target_probability_scores"][code] != values[index]:
            raise ValueError("Saved target score differs")
    if report["raw_signal_unchanged"] is not True or report["clinical_validation"] is not False or report["clinical_findings_enabled"] is not False:
        raise ValueError("Saved output has incompatible scope/input provenance")
    inp = report["input"]
    if inp["shape"] != [inp["samples"], inp["lead_count"]] or inp != report["preprocessing"]["input"]:
        raise ValueError("Saved input/provenance mismatch")
    unassessed = lambda reason: dict(status="unassessed", reason=reason)
    payload = dict(
        contract_type="cardioguard.ecg_evidence", schema_version="1.0",
        evidence_id="ecg-exp0:" + report["record_id"] + ":" + source.sha256,
        evidence_origin="saved_inference",
        record=dict(ecg_id=report["record_id"], dataset="PTB-XL", dataset_release=report["dataset_release"],
            record_path=report["record_path"], patient_id=None, strat_fold=None,
            input_files=[dict(path=name, sha256=sha) for name, sha in sorted(report["input_sha256"].items())],
            metadata_sha256=report["metadata_sha256"]),
        model=dict(architecture=bundle["architecture"], experiment="exp0", official_commit=COMMIT,
            output_dimension=71, identity_basis="pinned_bundle_and_saved_report_hashes",
            **{name: bundle["files"][name] for name in ARTIFACT_HASHES}),
        signal=dict(sample_count=inp["samples"], lead_count=inp["lead_count"],
            sampling_frequency_hz=inp["sampling_frequency"], duration_seconds=inp["duration_seconds"],
            lead_order=inp["lead_names"], units=inp["units"], dtype=inp["dtype"],
            **{key: inp[key] for key in ["nan_values", "infinite_values", "missing_values"]}),
        input_validation=dict(status="valid", basis="Recorded Phase 2 input checks, not a new waveform/quality assessment", reasons=[]),
        output_status="available", output_unavailable_reason=None,
        scores=[dict(class_index=i, model_class=code, canonical_finding=TARGETS.get(code, (i, None))[1], raw_probability=values[i]) for i, code in enumerate(CLASSES)],
        approved_targets=[dict(class_index=i, model_class=code, canonical_finding=finding, raw_probability=values[i]) for code, (i, finding) in TARGETS.items()],
        preprocessing=report["preprocessing"],
        inference=dict(source_report=source.model_dump(), implementation=implementation,
            runtime_python=report["runtime"]["python"], runtime_packages=report["runtime"]["packages"],
            evaluation_mode=model["evaluation_mode"], gradient_tracking=model["gradient_tracking"], strict_loading=True,
            aggregation=out["aggregation"], score_semantics="uncalibrated_multilabel_sigmoid_crop_max", model_execution_in_adapter=False),
        recording_time=dict(status="unknown", raw_value=None, timestamp=None, source=None, source_field=None,
            assurance="unassessed", interval_start=None, interval_end=None,
            reason="Saved inference report contains no recording timestamp; acquisition timezone/clock reliability not established"),
        signal_quality=unassessed("Existing pipeline has no clinical signal-quality assessment"),
        temporal_applicability=unassessed("No report/ECG time alignment is implemented"),
        calibration=unassessed("Raw multilabel crop-max scores have no validated calibration or operating cutoff"),
        clinical_diagnostic_validity=unassessed("Ten-record archived parity is numerical reproduction only"),
        limitations=list(LIMITATIONS),
    )
    return validate_ecg_evidence(payload)
