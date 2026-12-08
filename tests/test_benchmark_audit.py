"""Phase 5.1 reference/design safeguards; never execute an ECG model."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

from cardioguard.benchmark_audit import (
    annotation_listing, audit_splits, check_fold_role, integral_id,
    review_mapping, synthetic_confusion_check, validate_readiness,
)

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "artifacts/phase51"
spec = importlib.util.spec_from_file_location("phase51_audit_tests", ROOT / "scripts/audit_benchmark_readiness.py")
AUDIT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(AUDIT)
FIXTURES = json.loads((FOLDER / "synthetic_benchmark_fixtures.json").read_text())
MATRIX = json.loads((FOLDER / "benchmark_readiness.json").read_text())


@pytest.mark.parametrize("case", FIXTURES["cases"], ids=lambda c: c["case_id"])
def test_fictional_fixture_contract(case):
    before = deepcopy(case)
    result = AUDIT.evaluate_fixtures(dict(cases=[case]))
    assert result["expectations_met"] == 1
    assert result["clinical_or_model_benchmark_result"] is False
    assert result["results"][0]["actual"] == case["expected"]
    assert case == before


def test_fixture_generation_reproducible_and_separate():
    generated = AUDIT.synthetic_fixtures()
    assert generated["cases"] == FIXTURES["cases"]
    assert AUDIT.evaluate_fixtures(generated) == FIXTURES["tool_validation"]
    assert generated["synthetic_only"] and not generated["clinical_or_model_benchmark"]


@pytest.mark.parametrize("value", [True, False, None, "nan", float("inf"), "1.5", 0, -1, "not_an_id"])
def test_invalid_identifiers_rejected(value):
    with pytest.raises(ValueError): integral_id(value)


def test_real_catalog_mapping_missingness_and_denominators():
    labels = json.loads((FOLDER / "label_mapping_audit.json").read_text())
    assert (labels["dataset_version"], labels["records"], labels["unique_patients"]) == ("1.0.3", 21799, 18869)
    assert len(labels["scp_catalog"]) == 71
    expected = {"AFIB": (4, 1514, 20285), "SBRAD": (59, 637, 21162), "SR": (61, 16748, 5051), "STACH": (62, 826, 20973)}
    for mapping in labels["mappings"]:
        code = mapping["source_scp_code"]
        assert (mapping["model_class_index"], mapping["dataset_listed_recordings"], mapping["not_listed_clinical_unknown"]) == expected[code]
        assert mapping["independently_verified_clinical_negatives"] == 0
        assert mapping["source_rhythm_flag"] == "1.0"
        assert mapping["listing_fraction"]["denominator"] == 21799
        assert sum(mapping["listed_by_partition"].values()) == expected[code][1]
        assert mapping["status"] == "exact_term_mapping"
        assert review_mapping(code, mapping["source_description"], mapping["canonical_finding"])["usable"]
        assert annotation_listing({}, code) == dict(state="not_listed_unknown", likelihood=None, clinical_reference=None)
        assert annotation_listing({code: 0.0}, code) == dict(state="dataset_listed", likelihood=0.0, clinical_reference=None)
    assert all(m["status"] == "unsupported" for m in labels["unsupported_mapping_requests"])
    assert labels["actual_ambiguous_target_mappings"] == 0
    assert not labels["clinical_ground_truth_established"]
    assert labels["waveforms"]["complete_pairs"] == 16
    assert len(labels["waveforms"]["unique_local_ecg_ids"]) == 13
    assert labels["waveforms"]["by_partition"]["test"]["100_hz_pairs"] == 0


@pytest.mark.parametrize("likelihood", [True, None, "0.0", -1, 101, float("nan"), float("inf")])
def test_ambiguous_reference_value_rejected(likelihood):
    with pytest.raises(ValueError): annotation_listing({"SR": likelihood}, "SR")


def test_current_split_and_historical_exposure_are_distinct_claims():
    split = json.loads((FOLDER / "split_audit.json").read_text())
    assert split["split_integrity_pass"]
    expected = {"train": (17418, 15023), "validation": (2183, 1942), "test": (2198, 1904)}
    for partition, (records, patients) in expected.items():
        assert split["partition_counts"][partition] == dict(records=records, unique_record_ids=records, unique_patients=patients)
    assert all(not overlap for kinds in split["overlaps"].values() for overlap in kinds.values())
    assert not split["patients_in_multiple_folds"] and not split["duplicate_record_ids"] and not split["duplicate_metadata_paths"]
    hist = split["source_protocol_historical_training"]
    assert hist["records"] == 17441 and hist["actual_run_manifest"] is False
    assert all(not values for group in hist["current_intersections"].values() for values in group.values())
    assert split["saved_report_file_count"] == 12 and len(split["unique_saved_ecg_ids"]) == 11
    assert split["saved_unique_records_by_partition"] == dict(train=1, validation=10, test=0)
    assert not split["independent_test_established"] and not split["actual_checkpoint_training_exposure_verified"]
    assert not split["new_test_performance_calculated"]
    assert split["historical_parity_reuse"]["probability_comparisons"] == 710


def test_duplicate_path_within_training_detected_without_cross_partition_overlap():
    rows = [dict(ecg_id=i, patient_id=i, strat_fold=1, filename_lr="fictional/same") for i in (1, 2)]
    result = audit_splits(rows)
    assert not result["split_integrity_pass"]
    assert "fictional/same" in result["duplicate_metadata_paths"]
    assert all(not overlaps for values in result["overlaps"].values() for overlaps in values.values())


def test_invalid_rows_retained_as_exclusions_without_reassigning_fold():
    result = audit_splits([dict(ecg_id=1, patient_id=1, strat_fold=11), dict(ecg_id=2, strat_fold=9)])
    assert result["records_examined"] == 2 and len(result["invalid_records"]) == 2
    assert result["unique_record_ids"] == 0 and not result["split_integrity_pass"]


def test_fixed_multilabel_synthetic_denominators_and_unknown_exclusion():
    case = next(c for c in FIXTURES["cases"] if c["operation"] == "synthetic_confusion" and c["expected"] == "checked" and c["inputs"])
    result = synthetic_confusion_check(case["inputs"])
    afib = result["per_class"]["AFIB"]
    assert afib["counts"] == dict(observations=6, positive_reference=3, negative_reference=2, unknown_reference=1, tp=2, fp=1, fn=1, tn=1)
    assert afib["precision"] == dict(numerator=2, denominator=3, value=2/3)
    assert afib["recall"] == dict(numerator=2, denominator=3, value=2/3)
    assert afib["specificity"] == dict(numerator=1, denominator=2, value=1/2)
    assert afib["f1"] == dict(numerator=4, denominator=6, value=2/3)
    assert result["per_class"]["SR"]["counts"]["tp"] == 1
    assert result["per_class"]["SR"]["specificity"]["value"] is None
    for code in ["SBRAD", "STACH"]:
        for field in ["precision", "recall", "specificity", "f1"]:
            assert result["per_class"][code][field] == dict(numerator=0, denominator=0, value=None)
    with pytest.raises(ValueError, match="Duplicate"):
        synthetic_confusion_check(case["inputs"] + case["inputs"][:1])
    assert result["composite_metric"] is None and not result["clinical_or_model_benchmark_result"]


@pytest.mark.parametrize("field,value", [("decision", None), ("decision", 0), ("reference", 1), ("synthetic", False), ("reference_kind", "dataset_annotation")])
def test_real_scores_or_inferred_binary_truth_cannot_enter_tool_metrics(field, value):
    row = dict(record_id="fictional", **{"class": "AFIB"}, synthetic=True, reference_kind="synthetic_gold", reference=True, decision=True)
    row[field] = value
    with pytest.raises(ValueError): synthetic_confusion_check([row])


@pytest.mark.parametrize("mutation", ["composite", "ecg_scoring", "missing_track", "bad_status", "clinical_ready", "missing_reference"])
def test_readiness_cannot_overstate_available_evidence(mutation):
    matrix = deepcopy(MATRIX)
    if mutation == "composite": matrix["composite_metric"] = 0.9
    elif mutation == "ecg_scoring": matrix["actual_ecg_performance_calculated"] = True
    elif mutation == "missing_track": del matrix["track_status"]["A"]
    elif mutation == "bad_status": matrix["track_status"]["A"] = "clinically_validated"
    elif mutation == "missing_reference": del matrix["benchmarks"][0]["reference_source"]
    else:
        matrix["benchmarks"][1].update(scope="clinical", status="ready_for_engineering_evaluation")
    with pytest.raises(ValueError): validate_readiness(matrix)


def test_track_readiness_historical_baselines_and_seven_provenance_kinds():
    validate_readiness(MATRIX)
    assert MATRIX["track_status"] == dict(A="partially_ready", B="partially_ready", C="ready_for_engineering_evaluation", D="ready_for_engineering_evaluation")
    assert len(MATRIX["reference_kinds"]) == 7
    baseline = MATRIX["historical_baselines"]
    assert baseline["phase33"]["claims"] == 104 and baseline["phase33"]["reports"] == 72
    assert baseline["phase44_expected_subsets"] == dict(valid=36, invalid_input=18, corrupted_output=5, injected_execution_error=1)
    assert MATRIX["clinical_diagnostic_evaluation_ready"] is False
    for entry in MATRIX["benchmarks"]:
        assert entry["prohibited_claims"] and entry["next_action"] and entry["reference_source"]


def test_protocol_freeze_and_source_hashes_are_still_exact():
    freeze = json.loads((FOLDER / "protocol_freeze.json").read_text())
    assert hashlib.sha256((ROOT / freeze["protocol_path"]).read_bytes()).hexdigest() == freeze["protocol_sha256"]
    assert MATRIX["protocol_sha256"] == freeze["protocol_sha256"]
    for name, digest in freeze["sources_sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
    assert not freeze["new_model_test_performance_calculated"]
    assert not freeze["threshold_tuning_performed"] and not freeze["phase52_authorized"]
    assert check_fold_role("final_test", [10])["execution_authorized"] is False


def test_preservation_covers_history_annotations_assets_and_environment():
    result = AUDIT.verify_preservation()
    assert result["captured_files"] == 365 and result["unexpected_changes"] == []
    assert result["unchanged_files"] + len(result["allowed_document_changes"]) == 365
    assert result["legacy_package_versions_verified"] == 27
    assert result["phase1_distribution_metadata_files_verified"] == 42


def test_audit_repeat_is_byte_identical_and_cannot_write_historical_products(tmp_path):
    repeat = tmp_path / "phase51-repeat"
    subprocess.run([sys.executable, str(ROOT / "scripts/audit_benchmark_readiness.py"), "--output-dir", str(repeat)], cwd=ROOT, capture_output=True, text=True, check=True)
    products = ["benchmark_readiness.json", "benchmark_readiness.md", "label_mapping_audit.json", "split_audit.json", "synthetic_benchmark_fixtures.json"]
    assert sorted(p.name for p in repeat.iterdir()) == sorted(products)
    for name in products: assert (repeat / name).read_bytes() == (FOLDER / name).read_bytes()
    with pytest.raises(ValueError, match="Output must"):
        AUDIT.run(ROOT / "artifacts/phase44")


def test_audit_imports_no_waveform_or_model_runtime():
    code = "import runpy,sys; runpy.run_path('scripts/audit_benchmark_readiness.py',run_name='audit_import_only'); assert not {'torch','fastai','wfdb','cardioguard.ecg_inference','cardioguard.exp0_preprocessing'} & sys.modules.keys()"
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
