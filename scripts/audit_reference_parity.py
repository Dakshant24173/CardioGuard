"""Phase 2.4 metadata alignment and at most ten already-local reference checks.

Run with the Phase 1 interpreter. This command never downloads anything. If
matched recordings exist, the unchanged Phase 2.3 entry point runs separately
in its existing legacy interpreter. No test-fold signals or accuracy metrics.
"""
import argparse
import ast
import csv
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cardioguard.reference_parity import (ValidationIndex, validate_archived_arrays,
                                         reconcile_records, lookup_prediction, compare_probabilities)

AUDIT = ROOT / "artifacts/ptbxl_exp0_audit"
RUNTIME = ROOT / "artifacts/ptbxl_exp0_runtime"
METADATA = RUNTIME / "phase24_metadata/ptbxl_database.csv"
HISTORICAL_SHA256 = "cd9bf4e6445c5e022605857c4d6f90c90ff0e62df847da52efaebe94de786156"
CHECKSUMS = RUNTIME / "phase24_metadata/SHA256SUMS_1.0.1.first32k.txt"
CHECKSUM_SHA256 = "a6dc1dee7019ffdde310b67de146af4e27e552327184f9d5e514859ec14ae87f"
COMMIT = "903cadc903772b7800fa17f1556c6a320de45fd3"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")


def inspect_inputs():
    manifest = json.loads((AUDIT / "manifest.json").read_text())
    listed = {entry["path"]: entry for entry in manifest["files"]}
    wanted = ["inspect_artifacts.py", "recovery_sources/original_mlb.pkl",
              "recovery_sources/original_standard_scaler.pkl", "recovery_sources/original_tree.json",
              "output/exp0/data/mlb.pkl", "output/exp0/data/y_val.npy",
              "output/exp0/models/fastai_xresnet1d101/y_val_pred.npy",
              "output/exp0/models/fastai_xresnet1d101/models/fastai_xresnet1d101.pth",
              "original_source/output/exp0/data/y_val.npy",
              "original_source/get_datasets.sh", "original_source/code/reproduce_results.py",
              "original_source/code/experiments/scp_experiment.py",
              "original_source/code/utils/utils.py", "original_source/code/models/fastai_model.py"]
    evidence = {}
    for relative in wanted:
        path = AUDIT / relative
        expected = listed[relative]
        if digest(path) != expected["sha256"] or path.stat().st_size != expected["size_bytes"]:
            raise ValueError("Existing source/artifact changed: " + relative)
        evidence[relative] = dict(size_bytes=path.stat().st_size, sha256=digest(path),
                                 source_url=expected.get("source_url"))
    # The existing allowlist reader handles ndarray.dump pickles despite .npy
    # extensions. Its implementation is hash-checked before importing it.
    spec = importlib.util.spec_from_file_location("phase24_artifact_reader", AUDIT / "inspect_artifacts.py")
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    labels = reader.read(AUDIT / "output/exp0/data/y_val.npy")
    original_labels = reader.read(AUDIT / "original_source/output/exp0/data/y_val.npy")
    predictions = reader.read(AUDIT / "output/exp0/models/fastai_xresnet1d101/y_val_pred.npy")
    classes = reader.read(AUDIT / "recovery_sources/original_mlb.pkl").classes_.tolist()
    config = json.loads((ROOT / "configs/exp0/selected_bundle.json").read_text())
    if classes != config["classes"] or classes != reader.read(AUDIT / "output/exp0/data/mlb.pkl").classes_.tolist():
        raise ValueError("Saved encoder class orders differ")
    array_info = validate_archived_arrays(labels, predictions, classes, expected_rows=2193)
    if not np.array_equal(labels, original_labels):
        raise ValueError("Original and later archived validation labels differ")
    # Verify the prediction bytes are already present in the May 2020 Git tree,
    # rather than assuming current-folder packaging establishes their vintage.
    tree = json.loads((AUDIT / "recovery_sources/original_tree.json").read_text())
    pred_path = "output/exp0/models/fastai_xresnet1d101/y_val_pred.npy"
    entry = next(item for item in tree["tree"] if item["path"] == pred_path)
    payload = (AUDIT / pred_path).read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(payload)).encode("ascii") + b"\0" + payload).hexdigest()
    if blob != entry["sha"] or len(payload) != entry["size"]:
        raise ValueError("Prediction bytes do not match pinned historical Git tree")
    if digest(METADATA) != HISTORICAL_SHA256:
        raise ValueError("Historical metadata differs from recovered official bytes")
    if digest(CHECKSUMS) != CHECKSUM_SHA256 or CHECKSUMS.stat().st_size != 32768:
        raise ValueError("Recovered historical checksum excerpt differs")
    checksum_headers = (CHECKSUMS.parent / "checksums_1.0.1.headers.txt").read_text()
    if "206 Partial Content" not in checksum_headers or "Content-Range: bytes 0-32767/8298464" not in checksum_headers:
        raise ValueError("Historical checksum range response unverified")
    historical_checksums = {}
    for line in CHECKSUMS.read_text().splitlines():
        parts = line.split()
        if len(parts) == 2 and len(parts[0]) == 64:
            historical_checksums[parts[1]] = parts[0]
    if historical_checksums.get("ptbxl_database.csv") != HISTORICAL_SHA256:
        raise ValueError("Metadata does not match published historical checksum")
    current_metadata = ROOT / "data/raw/ptb-xl/ptbxl_database.csv"
    closure = json.loads((ROOT / "data/reports/closure_audit.json").read_text())
    if digest(current_metadata) != closure["source_sha256"]["ptbxl_database.csv"]:
        raise ValueError("Current metadata differs from audited PTB-XL 1.0.3")
    provenance = dict(official_model_commit=COMMIT, inspected_files=evidence,
        historical_metadata=dict(release="1.0.1", path=METADATA.relative_to(ROOT).as_posix(),
            source_url="https://physionet.org/files/ptb-xl/1.0.1/ptbxl_database.csv",
            redirected_url="https://physionet-open.s3.amazonaws.com/ptb-xl/1.0.1/ptbxl_database.csv",
            size_bytes=METADATA.stat().st_size, sha256=HISTORICAL_SHA256,
            published_checksum_verified=True,
            retrieval_date="2026-11-07", license="CC-BY-4.0",
            response_headers="phase24_metadata/ptbxl_1.0.1.headers.txt"),
        current_metadata=dict(release="1.0.3", path=current_metadata.relative_to(ROOT).as_posix(),
            size_bytes=current_metadata.stat().st_size, sha256=digest(current_metadata)),
        archived_arrays=dict(array_info, serialization="ndarray.dump pickle; not np.save",
            original_and_later_labels_identical=True, historical_prediction_git_blob_sha1=blob),
        historical_checksum_excerpt=dict(
            source_url="https://physionet-open.s3.amazonaws.com/ptb-xl/1.0.1/SHA256SUMS.txt",
            range="bytes 0-32767/8298464", size_bytes=32768, sha256=CHECKSUM_SHA256,
            complete_checksum_file_downloaded=False,
            checksums_for_retrieved_record={name: value for name, value in historical_checksums.items() if "00008_lr." in name}),
        ordering_assumptions=[
            "Pinned exp0 all/min_samples=0/fold9 source protocol generated the supplied arrays.",
            "Any historical raw100.npy cache retained the same CSV-defined signal order; original cache/ID sidecar absent.",
            "Exact full-matrix label equality corroborates this source-derived order; labels are not used to infer IDs."])
    return labels, predictions, classes, provenance, historical_checksums


def run(output_dir, max_records=10):
    if not 1 <= max_records <= 10:
        raise ValueError("Phase 2.4 permits at most ten records")
    labels, predictions, classes, provenance, historical_checksums = inspect_inputs()
    historical = read_csv(METADATA)
    current = read_csv(ROOT / "data/raw/ptb-xl/ptbxl_database.csv")
    index = ValidationIndex(historical, classes, labels)
    reconciliation = reconcile_records(index, current)
    reconciliation.update(status="historical_identity_reconstructed", provenance=provenance,
        historical_total_records=len(historical), current_total_records=len(current),
        source_defined_historical_training_count=sum(int(r["strat_fold"]) <= 8 and bool(ast.literal_eval(r["scp_codes"])) for r in historical),
        source_filter_excluded_empty_label_ids=[r["ecg_id"] for r in historical if not ast.literal_eval(r["scp_codes"])],
        historical_validation_ecg_ids_in_archived_order=[r["ecg_id"] for r in index.records],
        full_archived_label_matrix_equal=True, differing_label_cells=0,
        labels_are_annotation_membership_not_clinical_ground_truth=True)
    data_root = ROOT / "data/raw/ptb-xl"
    local_inventory = []
    for path in sorted((data_root / "records100").rglob("*.hea")):
        relative = path.relative_to(data_root).with_suffix("").as_posix()
        candidates = [r for r in current if r["filename_lr"] == relative]
        local_inventory.append(dict(filename_lr=relative,
            metadata_ecg_ids=[r["ecg_id"] for r in candidates],
            strat_folds=[int(r["strat_fold"]) for r in candidates],
            data_file_present=path.with_suffix(".dat").is_file()))
    eligible = []
    available_count = 0
    for match in reconciliation["matched_records"]:
        base = (data_root / match["filename_lr"]).resolve()
        if data_root.resolve() not in base.parents:
            raise ValueError("Metadata waveform path escapes data root")
        paths = [base.with_suffix(ext) for ext in [".hea", ".dat"]]
        available = all(path.is_file() and path.stat().st_size > 0 for path in paths)
        match["local_100hz_waveform_pair_available"] = available
        match["parity_exclusion_reasons"] = [] if available else ["local_100hz_waveform_pair_missing"]
        if available:
            available_count += 1
            match["input_file_sha256"] = {p.name: digest(p) for p in paths}
            published = {p.name: historical_checksums.get(p.relative_to(data_root).as_posix()) for p in paths}
            match["historical_waveform_byte_equivalence_verified"] = all(
                published[p.name] == match["input_file_sha256"][p.name] for p in paths)
            if match["historical_waveform_byte_equivalence_verified"]:
                eligible.append(match)
            else:
                match["parity_exclusion_reasons"] = ["historical_waveform_checksum_missing_or_different"]
    reconciliation["local_waveform_inventory"] = local_inventory
    reconciliation["available_matched_waveform_count"] = available_count
    reconciliation["parity_eligible_waveform_count"] = len(eligible)
    reconciliation["parity_exclusion_counts"] = dict(
        identity_excluded=len(reconciliation["excluded_records"]),
        matched_but_local_waveform_missing=reconciliation["reconciled_count"] - available_count,
        available_but_historical_checksum_unverified=available_count-len(eligible))
    write_json(output_dir / "record_reconciliation.json", reconciliation)
    if not reconciliation["matched_records"]:
        return reconciliation, None
    reference = dict(status="blocked_no_local_matched_waveforms" if available_count == 0 else "blocked_unverified_historical_waveform_checksum", archived_prediction_parity_tested=False,
        historical_identity_recovered=True, reconciled_record_count=reconciliation["reconciled_count"],
        available_matched_waveform_count=available_count, parity_eligible_waveform_count=len(eligible),
        sample_limit=max_records, records_tested=0,
        records=[], maximum_absolute_difference=None, mean_absolute_difference=None,
        matches_within_tolerance=None, tolerance=dict(rtol=1e-5, atol=1e-6,
            criterion="abs(actual-reference) <= atol + rtol*abs(reference), all 71 outputs",
            justification="Predeclared float32 engineering allowance for unknown archived device/batch kernels; no tolerance tuning or clinical cutoff."),
        sample_selection="First at most ten identity-eligible records in historical order with a complete local 100 Hz pair and matching historical checksums; this command downloads nothing.",
        blocker="No matched local historical validation pair with verified historical signal/header checksums.",
        numerical_reproduction_only=True, independent_accuracy_evaluation=False,
        clinical_validation=False, clinical_findings_enabled=False,
        test_fold_waveform_evaluation=False, training_or_threshold_selection=False,
        reconciliation_path="record_reconciliation.json", provenance=provenance)
    for match in eligible[:max_records]:
        ecg_id = match["ecg_id"]
        archived = lookup_prediction(ecg_id, predictions, index, reconciliation)
        destination = output_dir / "phase24_records" / (ecg_id + ".json")
        destination.parent.mkdir(parents=True, exist_ok=True)
        result = subprocess.run([str(ROOT / ".runtime/exp0/python/python.exe"),
            str(ROOT / "scripts/run_single_record_inference.py"), "--record", match["filename_lr"],
            "--report", str(destination)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=180)
        if result.returncode:
            raise RuntimeError("Unchanged Phase 2.3 command failed: " + result.stdout + result.stderr)
        inferred = json.loads(destination.read_text())
        if inferred["record_id"] != ecg_id or inferred["outputs"]["classes"] != classes:
            raise ValueError("Inference identity or encoder ordering differs")
        if inferred["input_sha256"] != match["input_file_sha256"]:
            raise ValueError("Waveform bytes changed during parity investigation")
        comparison = compare_probabilities(inferred["outputs"]["aggregated_probabilities"], archived, classes)
        reference["records"].append(dict(ecg_id=ecg_id,
            archived_row_zero_based=index.row_for(ecg_id), input_sha256=inferred["input_sha256"],
            dataset_release="1.0.3", input_validation=inferred["input"],
            historical_waveform_byte_equivalence_verified=True,
            inference_report=destination.relative_to(output_dir).as_posix(), **comparison))
    if reference["records"]:
        reference["records_tested"] = len(reference["records"])
        reference["archived_prediction_parity_tested"] = True
        reference["blocker"] = None
        reference["maximum_absolute_difference"] = max(r["maximum_absolute_difference"] for r in reference["records"])
        reference["mean_absolute_difference"] = float(np.mean([r["mean_absolute_difference"] for r in reference["records"]]))
        reference["matches_within_tolerance"] = all(r["matches_within_tolerance"] for r in reference["records"])
        reference["status"] = "numerical_match" if reference["matches_within_tolerance"] else "numerical_discrepancy"
    write_json(output_dir / "reference_parity.json", reference)
    return reconciliation, reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=RUNTIME)
    parser.add_argument("--max-records", type=int, default=10)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    for protected in [ROOT / "data/raw", AUDIT, ROOT / "src", ROOT / "configs"]:
        if output == protected or protected in output.parents:
            parser.error("Output directory targets protected source/data/artifacts")
    reconciliation, reference = run(output, args.max_records)
    print(json.dumps(dict(historical_validation_count=reconciliation["historical_validation_count"],
        reconciled_count=reconciliation["reconciled_count"],
        missing_current_ids=reconciliation["missing_current_ids"],
        available_matched_waveform_count=reconciliation["available_matched_waveform_count"],
        parity_status=reference["status"] if reference else "blocked_no_identity_matches",
        records_tested=reference["records_tested"] if reference else 0), indent=2))


if __name__ == "__main__":
    main()
