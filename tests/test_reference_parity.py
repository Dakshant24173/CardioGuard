"""Historical metadata identity and reference comparison, never clinical metrics."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from cardioguard.reference_parity import (ValidationIndex, canonical_id, compare_probabilities,
    lookup_prediction, reconcile_records, validate_archived_arrays)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def classes():
    return json.loads((ROOT / "configs/exp0/selected_bundle.json").read_text())["classes"]


def row(ecg_id, patient_id=None, fold=9, codes=None):
    return dict(ecg_id=str(ecg_id), patient_id=str(patient_id or 1000 + ecg_id),
                strat_fold=str(fold), filename_lr="records100/00000/{:05d}_lr".format(ecg_id),
                scp_codes=str(codes if codes is not None else {"SR": 0.0}))


@pytest.fixture
def example(classes):
    historical = [row(8), row(10, codes={"AFIB": 0.0}), row(17, codes={"SBRAD": 0.0}), row(99, fold=2)]
    labels = np.zeros((3, 71), dtype=np.int64)
    labels[0, 61] = labels[1, 4] = labels[2, 59] = 1
    predictions = np.full((3, 71), .1, dtype=np.float32)
    predictions[0, :] = .2
    predictions[1, :] = .3
    index = ValidationIndex(historical, classes, labels)
    current = [historical[2].copy(), historical[0].copy(), historical[1].copy(), historical[3].copy()]
    return historical, current, labels, predictions, index


def test_record_id_uniqueness_and_annotation_zero_membership(example):
    _, _, _, _, index = example
    assert list(index.row_by_id) == ["8", "10", "17"]
    assert index.row_for("00008") == 0
    assert index.records[0]["scp_codes"] == {"SR": 0.0}
    with pytest.raises(ValueError):
        index.row_for(0)  # A row position is never accepted as an ECG identity.


def test_duplicate_historical_id_rejected(example, classes):
    historical, _, labels, _, _ = example
    with pytest.raises(ValueError, match="Duplicate/ambiguous historical"):
        ValidationIndex(historical + [historical[0]], classes, labels)


def test_no_label_similarity_or_order_repair(example, classes):
    historical, _, labels, _, _ = example
    with pytest.raises(ValueError, match="label matrix mismatch"):
        ValidationIndex([historical[1], historical[0], *historical[2:]], classes, labels)


def test_correct_reference_lookup_by_id_despite_current_reordering(example):
    _, current, _, predictions, index = example
    reconciled = reconcile_records(index, current)
    assert reconciled["reconciled_count"] == 3
    np.testing.assert_array_equal(lookup_prediction("8", predictions, index, reconciled), predictions[0])
    np.testing.assert_array_equal(lookup_prediction("17", predictions, index, reconciled), predictions[2])
    assert reconciled["patient_information"]["historical_validation_overlap_current_training"] == []


def test_unmatched_excluded_and_new_current_id_not_assigned_archive_row(example):
    _, current, _, predictions, index = example
    current = [r for r in current if r["ecg_id"] != "10"] + [row(20)]
    result = reconcile_records(index, current)
    assert result["missing_current_ids"] == ["10"]
    assert result["current_only_validation_ids"] == ["20"]
    for ecg_id in ["10", "20"]:
        with pytest.raises(ValueError, match="Unmatched/ambiguous"):
            lookup_prediction(ecg_id, predictions, index, result)


@pytest.mark.parametrize("variant", ["identical", "conflicting"])
def test_duplicate_current_id_rejected(example, variant):
    _, current, _, predictions, index = example
    duplicate = current[1].copy()
    if variant == "conflicting":
        duplicate["patient_id"] = "9000"
    result = reconcile_records(index, current + [duplicate])
    assert result["duplicate_current_ids"] == {"8": 2}
    assert next(r for r in result["excluded_records"] if r["ecg_id"] == "8")["exclusion_reasons"] == ["duplicate_or_ambiguous_current_ecg_id"]
    with pytest.raises(ValueError, match="Unmatched/ambiguous"):
        lookup_prediction("8", predictions, index, result)


@pytest.mark.parametrize("field,value,reason", [
    ("patient_id", "9000", "patient_id_changed"),
    ("strat_fold", "2", "current_record_outside_validation_fold"),
    ("filename_lr", "records100/00000/00009_lr", "waveform_path_changed"),
])
def test_identity_changes_excluded(example, field, value, reason):
    _, current, _, _, index = example
    current[1][field] = value
    result = reconcile_records(index, current)
    excluded = next(r for r in result["excluded_records"] if r["ecg_id"] == "8")
    assert reason in excluded["exclusion_reasons"]


def test_shared_filename_between_ids_is_ambiguous(example):
    _, current, _, _, index = example
    extra = row(20)
    extra["filename_lr"] = current[1]["filename_lr"]
    result = reconcile_records(index, current + [extra])
    excluded = next(r for r in result["excluded_records"] if r["ecg_id"] == "8")
    assert "ambiguous_waveform_path" in excluded["exclusion_reasons"]


def test_patient_cannot_leak_across_folds(example):
    _, current, _, _, index = example
    extra = row(20, patient_id=1008, fold=2)
    result = reconcile_records(index, current + [extra])
    excluded = next(r for r in result["excluded_records"] if r["ecg_id"] == "8")
    assert "patient_split_integrity_violation" in excluded["exclusion_reasons"]
    assert result["patient_information"]["current_validation_patients"] == 3
    assert result["patient_information"]["historical_validation_overlap_current_training"] == ["1008"]


def test_changed_annotations_are_explicit_not_used_to_reassign_identity(example):
    _, current, _, predictions, index = example
    current[1]["scp_codes"] = "{'AFIB': 100.0}"
    result = reconcile_records(index, current)
    assert result["reconciled_count"] == 3
    assert result["changed_metadata_field_counts"] == {"scp_codes": 1}
    np.testing.assert_array_equal(lookup_prediction("8", predictions, index, result), predictions[0])


def test_unverified_or_tampered_mapping_cannot_lookup(example):
    _, current, _, predictions, index = example
    result = reconcile_records(index, current)
    result["identity_verified"] = False
    with pytest.raises(ValueError, match="Verified historical"):
        lookup_prediction("8", predictions, index, result)
    result["identity_verified"] = True
    next(r for r in result["matched_records"] if r["ecg_id"] == "8")["archived_row_zero_based"] = 1
    with pytest.raises(ValueError, match="row differs"):
        lookup_prediction("8", predictions, index, result)


@pytest.mark.parametrize("invalid", [True, 0, -1, "1.2", "NaN", "", None])
def test_invalid_ids_never_truncated_or_guessed(invalid):
    with pytest.raises(ValueError):
        canonical_id(invalid)


@pytest.mark.parametrize("case", ["class_count", "class_order", "label_shape", "pred_shape", "label_dtype", "pred_dtype", "label_value", "nonfinite", "range", "row_count"])
def test_bad_archived_arrays_rejected(example, classes, case):
    _, _, labels, predictions, _ = example
    expected_rows = 3
    if case == "class_count": classes = classes[:-1]
    if case == "class_order": classes[4], classes[61] = classes[61], classes[4]
    if case == "label_shape": labels = labels[:, :-1]
    if case == "pred_shape": predictions = predictions[:-1]
    if case == "label_dtype": labels = labels.astype(np.int32)
    if case == "pred_dtype": predictions = predictions.astype(np.float64)
    if case == "label_value": labels[0, 0] = 2
    if case == "nonfinite": predictions[0, 0] = np.nan
    if case == "range": predictions[0, 0] = 1.1
    if case == "row_count": expected_rows = 4
    with pytest.raises(ValueError):
        validate_archived_arrays(labels, predictions, classes, expected_rows)


def test_all_71_differences_and_fixed_tolerance(classes):
    reference = np.full(71, .5)
    actual = reference.copy()
    actual[4] += 1e-7
    result = compare_probabilities(actual, reference, classes)
    assert result["matches_within_tolerance"]
    assert len(result["per_class"]) == 71
    assert set(result["selected_targets"]) == {"AFIB", "SBRAD", "SR", "STACH"}
    assert result["selected_targets"]["AFIB"]["absolute_difference"] == pytest.approx(1e-7)
    actual[59] += .01
    result = compare_probabilities(actual, reference, classes)
    assert not result["matches_within_tolerance"]
    assert result["maximum_absolute_difference"] == pytest.approx(.01)
    assert result["mean_absolute_difference"] == pytest.approx((.01 + 1e-7) / 71)
    assert result["selected_targets"]["SBRAD"]["within_tolerance"] is False


@pytest.mark.parametrize("options", [{"rtol": -1}, {"atol": np.nan}, {"rtol": np.inf}])
def test_invalid_numerical_tolerance_rejected(classes, options):
    with pytest.raises(ValueError, match="tolerances"):
        compare_probabilities(np.zeros(71), np.zeros(71), classes, **options)


@pytest.mark.parametrize("bad", [np.zeros(70), np.full(71, np.nan), np.full(71, -.1), np.full(71, 1.1)])
def test_invalid_comparison_values_rejected(classes, bad):
    with pytest.raises(ValueError):
        compare_probabilities(bad, np.zeros(71), classes)


def load_audit():
    spec = importlib.util.spec_from_file_location("reference_audit_test", ROOT / "scripts/audit_reference_parity.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    return audit


def test_actual_archives_metadata_alignment_and_reference_parity(tmp_path):
    audit = load_audit()
    result, parity = audit.run(tmp_path)
    assert result["historical_validation_count"] == 2193
    assert result["current_validation_count"] == result["reconciled_count"] == 2183
    assert result["full_archived_label_matrix_equal"] and result["differing_label_cells"] == 0
    assert result["missing_current_ids"] == ["140", "143", "461", "3798", "3800", "3832", "7777", "11838", "13797", "15742"]
    assert result["current_only_validation_ids"] == []
    assert len(set(result["historical_validation_ecg_ids_in_archived_order"])) == 2193
    assert result["duplicate_current_ids"] == {} and result["duplicate_historical_ids"] == []
    assert result["available_matched_waveform_count"] == result["parity_eligible_waveform_count"] == 1
    unavailable = [r for r in result["matched_records"] if r["ecg_id"] != "8"]
    assert len(unavailable) == 2182
    assert all(r["parity_exclusion_reasons"] == ["local_100hz_waveform_pair_missing"] for r in unavailable)
    assert result["provenance"]["archived_arrays"]["shape"] == [2193, 71]
    assert result["provenance"]["archived_arrays"]["historical_prediction_git_blob_sha1"] == "15d6e302fc7acefbc0e3f6da2345de3277c8278c"
    assert result["provenance"]["historical_metadata"]["published_checksum_verified"]
    assert parity["status"] == "numerical_match"
    assert parity["archived_prediction_parity_tested"] and parity["records_tested"] == 1
    assert parity["matches_within_tolerance"]
    record = parity["records"][0]
    assert record["ecg_id"] == "8" and record["archived_row_zero_based"] == 0
    assert record["historical_waveform_byte_equivalence_verified"]
    assert len(record["per_class"]) == 71 and all(r["within_tolerance"] for r in record["per_class"])
    assert record["maximum_absolute_difference"] < 1e-6
    assert record["input_validation"]["shape"] == [1000, 12]
    assert not parity["clinical_findings_enabled"] and not parity["independent_accuracy_evaluation"]
    for value in result["patient_information"]["split_integrity"].values():
        assert not any(value.values())


def test_missing_waveforms_block_inference_and_do_not_create_numerical_results(example, classes, tmp_path, monkeypatch):
    audit = load_audit()
    historical, current, labels, predictions, _ = example
    monkeypatch.setattr(audit, "inspect_inputs", lambda: (labels, predictions, classes, {}, {}))
    monkeypatch.setattr(audit, "read_csv", lambda path: historical if path == audit.METADATA else current)
    original_is_file = Path.is_file
    monkeypatch.setattr(Path, "is_file", lambda path: False if "records100" in path.parts else original_is_file(path))
    def forbidden(*args, **kwargs):
        raise AssertionError("Inference must not run without matched waveform evidence")
    monkeypatch.setattr(audit.subprocess, "run", forbidden)
    result, parity = audit.run(tmp_path)
    assert result["reconciled_count"] == 3 and result["available_matched_waveform_count"] == 0
    assert parity["status"] == "blocked_no_local_matched_waveforms"
    assert not parity["archived_prediction_parity_tested"] and parity["records_tested"] == 0
    assert parity["records"] == [] and parity["matches_within_tolerance"] is None
    assert parity["maximum_absolute_difference"] is parity["mean_absolute_difference"] is None


def test_available_waveform_without_historical_checksum_is_excluded(example, classes, tmp_path, monkeypatch):
    audit = load_audit()
    historical, current, labels, predictions, _ = example
    monkeypatch.setattr(audit, "inspect_inputs", lambda: (labels, predictions, classes, {}, {}))
    monkeypatch.setattr(audit, "read_csv", lambda path: historical if path == audit.METADATA else current)
    def forbidden(*args, **kwargs):
        raise AssertionError("Unverified historical waveform must not reach inference")
    monkeypatch.setattr(audit.subprocess, "run", forbidden)
    result, parity = audit.run(tmp_path)
    assert result["available_matched_waveform_count"] == 1
    assert result["parity_eligible_waveform_count"] == 0
    assert parity["status"] == "blocked_unverified_historical_waveform_checksum"
    assert parity["records_tested"] == 0 and parity["maximum_absolute_difference"] is None


@pytest.mark.parametrize("count", [0, 11])
def test_sample_bounds_enforced_before_any_inference(tmp_path, count):
    with pytest.raises(ValueError, match="at most ten"):
        load_audit().run(tmp_path, count)
