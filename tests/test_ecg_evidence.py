"""Evidence semantics/provenance only: no model runtime or claim alignment."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest
from pydantic import ValidationError

from cardioguard.ecg_evidence import (
    ARTIFACT_HASHES, CLASSES, IMPLEMENTATION_HASHES, TARGETS, ECGEvidence,
    serialize_ecg_evidence, validate_ecg_evidence,
)
from cardioguard.evidence_adapter import adapt_saved_inference

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "artifacts/phase41"
EXAMPLES = json.loads((FOLDER / "synthetic_examples.json").read_text())["examples"]
SAVED = json.loads((FOLDER / "adapted_saved_evidence.json").read_text())["evidence"]
BUNDLE = json.loads((ROOT / "configs/exp0/selected_bundle.json").read_text())


@pytest.fixture
def payload():
    return deepcopy(EXAMPLES[0]["evidence"])


def adapt(report=None, data=None, expected=None):
    path = ROOT / "artifacts/ptbxl_exp0_runtime/single_record_inference.json"
    original = path.read_bytes()
    if report is not None:
        data = json.dumps(report, allow_nan=False).encode()
    data = original if data is None else data
    return adapt_saved_inference(data, reference=path.relative_to(ROOT).as_posix(),
        expected_sha256=expected or hashlib.sha256(data).hexdigest(), bundle=BUNDLE,
        implementation=[dict(path=p, sha256=h) for p, h in IMPLEMENTATION_HASHES.items()])


@pytest.mark.parametrize("case", EXAMPLES, ids=[case["case_id"] for case in EXAMPLES])
def test_synthetic_available_invalid_unavailable_uncertain_states(case):
    if case["expected_valid"]:
        evidence = validate_ecg_evidence(case["evidence"])
        assert evidence.evidence_origin == "synthetic_example"
        assert evidence.calibration.status == evidence.signal_quality.status == "unassessed"
    else:
        with pytest.raises(ValidationError):
            validate_ecg_evidence(case["evidence"])


@pytest.mark.parametrize("item", SAVED, ids=[x["record"]["ecg_id"] for x in SAVED])
def test_all_existing_saved_scores_and_preprocessing_are_preserved_exactly(item):
    record = validate_ecg_evidence(item)
    source = record.inference.source_report
    raw = (ROOT / source.path).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == source.sha256
    report = json.loads(raw)
    assert [score.raw_probability for score in record.scores] == report["outputs"]["aggregated_probabilities"]
    assert record.preprocessing.model_dump() == report["preprocessing"]
    assert record.record.ecg_id == report["record_id"]
    assert record.record.patient_id is None and record.record.strat_fold is None
    assert record.recording_time.status == "unknown" and record.recording_time.timestamp is None
    assert record.temporal_applicability.status == record.clinical_diagnostic_validity.status == "unassessed"
    for target in record.approved_targets:
        index, finding = TARGETS[target.model_class]
        assert (target.class_index, target.canonical_finding) == (index, finding)
        assert target.raw_probability == report["outputs"]["target_probability_scores"][target.model_class]
    repeated = adapt_saved_inference(raw, reference=source.path, expected_sha256=source.sha256,
        bundle=BUNDLE, implementation=[dict(path=p, sha256=h) for p, h in IMPLEMENTATION_HASHES.items()])
    assert serialize_ecg_evidence(repeated) == serialize_ecg_evidence(record)


def test_json_schema_is_exact_generated_contract_with_documented_semantic_validator():
    schema = json.loads((FOLDER / "ecg_evidence.schema.json").read_text())
    assert schema.pop("$schema") == "https://json-schema.org/draft/2020-12/schema"
    assert schema.pop("$id") == "urn:cardioguard:ecg-evidence:1.0"
    assert "validate_ecg_evidence" in schema.pop("$comment")
    assert schema == ECGEvidence.model_json_schema()
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize("version", [None, "1.1", "1.2", "2.0", 1.0, False])
def test_version_is_explicit_and_distinct_from_report_contracts(payload, version):
    if version is None:
        payload.pop("schema_version")
    else:
        payload["schema_version"] = version
    with pytest.raises(ValidationError):
        validate_ecg_evidence(payload)


@pytest.mark.parametrize("field", ["confidence", "calibrated_confidence", "prediction", "verification_status", "harm_score"])
def test_no_confidence_threshold_decision_or_verdict_fields(payload, field):
    payload[field] = 0.9
    with pytest.raises(ValidationError):
        validate_ecg_evidence(payload)


def test_low_or_middle_raw_scores_create_no_positive_negative_or_uncertain_verdict(payload):
    for value in [0.0, 0.5, 1.0]:
        payload["scores"][4]["raw_probability"] = value
        payload["approved_targets"][0]["raw_probability"] = value
        result = validate_ecg_evidence(payload)
        assert result.approved_targets[0].raw_probability == value
        assert result.calibration.status == "unassessed"
        assert "prediction" not in result.approved_targets[0].model_dump()


@pytest.mark.parametrize("value", [None, -0.1, 1.1, float("nan"), float("inf"), True, "0.5"])
def test_invalid_raw_score_rejected(payload, value):
    payload["scores"][4]["raw_probability"] = value
    with pytest.raises(ValidationError):
        validate_ecg_evidence(payload)


@pytest.mark.parametrize("change", ["missing", "duplicate", "reordered", "wrong_code", "wrong_canonical", "unsupported_canonical", "wrong_target_index", "missing_target", "changed_target_score"])
def test_exact_71_classes_four_targets_and_scope_are_required(payload, change):
    if change == "missing": payload["scores"].pop()
    if change == "duplicate": payload["scores"][1] = deepcopy(payload["scores"][0])
    if change == "reordered": payload["scores"][0], payload["scores"][1] = payload["scores"][1], payload["scores"][0]
    if change == "wrong_code": payload["scores"][4]["model_class"] = "SR"
    if change == "wrong_canonical": payload["scores"][0]["canonical_finding"] = "sinus_rhythm"
    if change == "unsupported_canonical": payload["scores"][63]["canonical_finding"] = "st_depression"
    if change == "wrong_target_index": payload["approved_targets"][0]["class_index"] = 5
    if change == "missing_target": payload["approved_targets"].pop()
    if change == "changed_target_score": payload["approved_targets"][0]["raw_probability"] = 0.7
    with pytest.raises(ValidationError):
        validate_ecg_evidence(payload)


@pytest.mark.parametrize("field,value", [("sampling_frequency_hz", 500.0), ("units", ["V"] * 12),
    ("lead_order", list(reversed(["I", "II", "III", "AVR", "AVL", "AVF", "V1", "V2", "V3", "V4", "V5", "V6"]))),
    ("nan_values", 1), ("missing_values", 1), ("duration_seconds", 20.0), ("dtype", "int16")])
def test_valid_input_status_cannot_hide_unsupported_or_invalid_signal(payload, field, value):
    payload["signal"][field] = value
    with pytest.raises(ValidationError):
        validate_ecg_evidence(payload)


@pytest.mark.parametrize("status", ["invalid", "unsupported", "unavailable"])
def test_nonvalid_input_never_provides_model_scores(payload, status):
    payload["input_validation"].update(status=status, reasons=["Explicit rejection"])
    with pytest.raises(ValidationError):
        validate_ecg_evidence(payload)


def test_unavailable_output_does_not_invent_negatives_or_preprocessing():
    payload = deepcopy(EXAMPLES[2]["evidence"])
    assert validate_ecg_evidence(payload).scores == []
    payload["approved_targets"][0]["raw_probability"] = 0.0
    with pytest.raises(ValidationError):
        validate_ecg_evidence(payload)


@pytest.mark.parametrize("field", ["signal_quality", "calibration", "clinical_diagnostic_validity", "temporal_applicability"])
def test_unassessed_dimensions_cannot_be_upgraded_by_schema_or_score(payload, field):
    payload[field]["status"] = "passed"
    with pytest.raises(ValidationError):
        validate_ecg_evidence(payload)


@pytest.mark.parametrize("change", ["artifact", "source_hash", "runtime", "crop", "filter", "input", "missing_input_file", "missing_metadata_hash", "missing_limit"])
def test_contradictory_or_missing_provenance_rejected(payload, change):
    if change == "artifact": payload["model"]["scaler"]["sha256"] = "0" * 64
    if change == "source_hash": payload["inference"]["implementation"][0]["sha256"] = "0" * 64
    if change == "runtime": payload["inference"]["runtime_packages"]["fastai"] = "2.0"
    if change == "crop": payload["preprocessing"]["crop_starts"][1] = 126
    if change == "filter": payload["preprocessing"]["filters"] = ["new_filter"]
    if change == "input": payload["preprocessing"]["input"]["dtype"] = "float32"
    if change == "missing_input_file": payload["record"]["input_files"].pop()
    if change == "missing_metadata_hash": payload["record"]["metadata_sha256"] = None
    if change == "missing_limit": payload["limitations"].pop()
    with pytest.raises(ValidationError):
        validate_ecg_evidence(payload)


def synthetic_time(payload):
    payload["recording_time"].update(status="available", raw_value="2000-01-01T00:00:00+00:00",
        timestamp="2000-01-01T00:00:00+00:00", source=dict(path="synthetic/clock.json", sha256="0" * 64),
        source_field="source_attested_time", assurance="source_attested",
        interval_start="2000-01-01T00:00:00+00:00", interval_end="2000-01-01T00:00:10+00:00",
        reason="Fictitious source-attested aware time; structural test only")


def test_explicit_synthetic_source_attested_time_and_interval_still_do_not_align_claims(payload):
    synthetic_time(payload)
    result = validate_ecg_evidence(payload)
    assert result.recording_time.interval_end is not None
    assert result.temporal_applicability.status == "unassessed"


@pytest.mark.parametrize("change", ["unknown_invented_time", "naive_time", "missing_source", "missing_end", "wrong_duration", "unreliable_usable_time", "unassessed_attestation"])
def test_missing_unreliable_and_contradictory_time_never_gets_usable_interval(payload, change):
    synthetic_time(payload)
    time = payload["recording_time"]
    if change == "unknown_invented_time": time["status"] = "unknown"
    if change == "naive_time": time["timestamp"] = "2000-01-01T00:00:00"
    if change == "missing_source": time["source"] = None
    if change == "missing_end": time["interval_end"] = None
    if change == "wrong_duration": time["interval_end"] = "2000-01-01T00:01:00+00:00"
    if change == "unreliable_usable_time": time["status"] = "unreliable"
    if change == "unassessed_attestation": time["assurance"] = "unassessed"
    with pytest.raises(ValidationError):
        validate_ecg_evidence(payload)


def test_adapter_rejects_source_hash_mismatch_and_does_not_mutate_input():
    path = ROOT / "artifacts/ptbxl_exp0_runtime/single_record_inference.json"
    before = path.read_bytes()
    with pytest.raises(ValueError, match="hash mismatch"):
        adapt(data=before + b" ", expected=hashlib.sha256(before).hexdigest())
    assert path.read_bytes() == before


@pytest.mark.parametrize("change", ["failed", "classes", "scaler", "aggregation", "targets", "missing_crop", "input", "clinical", "strict"])
def test_adapter_rejects_inconsistent_saved_reports_even_with_matching_test_hash(change):
    report = json.loads((ROOT / "artifacts/ptbxl_exp0_runtime/single_record_inference.json").read_text())
    if change == "failed": report["status"] = "failed"
    if change == "classes": report["outputs"]["classes"].reverse()
    if change == "scaler": report["model"]["scaler_sha256"] = "0" * 64
    if change == "aggregation": report["outputs"]["aggregated_probabilities"][4] = 0.9
    if change == "targets": report["outputs"]["target_probability_scores"]["SR"] = 0.9
    if change == "missing_crop": report["outputs"]["crop_probabilities"].pop()
    if change == "input": report["input"]["lead_count"] = 11
    if change == "clinical": report["clinical_validation"] = True
    if change == "strict": report["model"]["strict_loading"]["strict"] = False
    with pytest.raises(ValueError):
        adapt(report=report)


def test_serialization_revalidates_mutated_objects_and_is_deterministic(payload):
    first = validate_ecg_evidence(payload)
    assert serialize_ecg_evidence(first) == serialize_ecg_evidence(validate_ecg_evidence(deepcopy(payload)))
    first.approved_targets[0].raw_probability = 0.8
    with pytest.raises(ValidationError):
        serialize_ecg_evidence(first)


def test_previous_contracts_remain_separate_and_import_compatible(payload):
    from cardioguard.claim_schema import ReportClaims as V11
    from cardioguard.claim_schema_v12 import ReportClaims as V12, upgrade_v11
    from cardioguard.report_parser import parse_report
    from cardioguard.schemas import ECGInput, ECGFindings
    legacy = parse_report("Historical AF.")
    assert isinstance(legacy, V11) and legacy.schema_version == "1.1"
    assert isinstance(upgrade_v11(legacy), V12)
    assert all(c.temporal_context == "uncertain" for c in upgrade_v11(legacy).claims)
    assert ECGInput.model_fields["schema_version"].default == "1.0"
    assert ECGFindings.model_fields["schema_version"].default == "1.0"
    with pytest.raises(ValidationError): V11.model_validate(payload)
    with pytest.raises(ValidationError): V12.model_validate(payload)
    with pytest.raises(ValidationError): validate_ecg_evidence(legacy.model_dump())


def test_offline_audit_repeat_products_are_identical_and_output_is_bounded(tmp_path):
    spec = importlib.util.spec_from_file_location("phase41_audit", ROOT / "scripts/audit_ecg_evidence.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    audit.run(tmp_path / "phase41-products")
    for path in (tmp_path / "phase41-products").iterdir():
        assert path.read_bytes() == (FOLDER / path.name).read_bytes(), path.name
    with pytest.raises(ValueError, match="Output must"):
        audit.run(ROOT / "data/raw/unsafe-output")


def test_adapter_and_validator_import_no_neural_runtime():
    command = [sys.executable, "-c", "import sys; from cardioguard.evidence_adapter import adapt_saved_inference; assert not {'torch','fastai','sklearn','wfdb'} & set(sys.modules)"]
    result = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
    assert result.returncode == 0, result.stderr
