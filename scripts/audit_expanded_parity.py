"""Phase 2.5 only: freeze sample, retrieve exact inputs, then audit <=10 ECGs.

Use separate prepare/download/audit commands. No model or preprocessing changes.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from cardioguard.expanded_parity import (SEED, LIMIT, RTOL, ATOL, select_sample,
    verify_record_identity, verify_waveform_pair, verify_metadata_file, aggregate_results)
from cardioguard.reference_parity import ValidationIndex, reconcile_records, lookup_prediction, compare_probabilities
from audit_reference_parity import inspect_inputs, read_csv, digest, write_json

RUNTIME = ROOT / "artifacts/ptbxl_exp0_runtime"
MANIFEST = RUNTIME / "phase25_sample_manifest.json"
REPORT = RUNTIME / "phase25_reference_parity.json"
DOWNLOADS = RUNTIME / "phase25_downloads.json"
LEDGER = RUNTIME / "phase25_execution_manifest.json"
CHECKSUMS = RUNTIME / "phase25_metadata/SHA256SUMS_1.0.1.txt"
ADDITIONAL_ROOT = ROOT / "data/raw/ptb-xl-phase25"
ORIGINAL_ROOT = ROOT / "data/raw/ptb-xl"


def now():
    return datetime.now(timezone.utc).isoformat()


def protected_sources():
    paths = [p for folder in ["src", "scripts", "tests"] for p in (ROOT / folder).rglob("*.py")
        if p.name not in {"expanded_parity.py", "audit_expanded_parity.py", "test_expanded_parity.py", "phase25_test_cache.py"}]
    paths += [ROOT / name for name in ["configs/exp0/selected_bundle.json", "configs/exp0/phase23_source.json",
        "artifacts/ptbxl_exp0_runtime/record_reconciliation.json", "artifacts/ptbxl_exp0_runtime/reference_parity.json",
        "artifacts/ptbxl_exp0_runtime/phase24_records/8.json", "docs/phase2_4_reference_parity_report.md",
        "data/raw/ptb-xl/ptbxl_database.csv", "artifacts/ptbxl_exp0_runtime/phase24_metadata/ptbxl_database.csv"]]
    config = json.loads((ROOT / "configs/exp0/selected_bundle.json").read_text())
    paths += [ROOT / entry["path"] for entry in config["files"].values()]
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in paths}


def prepare():
    reconciliation = json.loads((RUNTIME / "record_reconciliation.json").read_text())
    previous = json.loads((RUNTIME / "reference_parity.json").read_text())
    if reconciliation["reconciled_count"] != 2183 or previous["tolerance"]["rtol"] != RTOL or previous["tolerance"]["atol"] != ATOL:
        raise ValueError("Existing reconciliation/tolerance differs from Phase 2.4")
    selected = select_sample(reconciliation["matched_records"])
    for entry in selected:
        stem = ORIGINAL_ROOT / entry["filename_lr"]
        original_available = all(stem.with_suffix(ext).is_file() for ext in [".hea", ".dat"])
        entry["data_root"] = (ORIGINAL_ROOT if original_available else ADDITIONAL_ROOT).relative_to(ROOT).as_posix()
    pool = sorted([{key: r[key] for key in ["ecg_id", "patient_id", "archived_row_zero_based", "filename_lr", "current_strat_fold"]}
                   for r in reconciliation["matched_records"]], key=lambda r: int(r["ecg_id"]))
    manifest = dict(phase="2.5", created_utc=now(), selection_frozen_before_phase25_inference=True,
        phase25_inference_executed_at_selection=False, seed=SEED, maximum_unique_ecgs=LIMIT,
        candidate_count=len(pool), candidate_pool_sha256=hashlib.sha256(json.dumps(pool, sort_keys=True).encode()).hexdigest(),
        algorithm="Retain ECG 8. Rank remaining ECG IDs by SHA256(ASCII 'CardioGuard-Phase2.5|20261107|<canonical ecg_id>'), ascending hex digest, integer ECG ID tie-break. Take first nine unused patients. No replacement for failed identities/checksums.",
        selection_uses_archived_scores_or_labels=False, patient_distinct=True,
        tolerance=dict(rtol=RTOL, atol=ATOL), selected_records=selected, source_sha256=protected_sources())
    if MANIFEST.exists():
        stored = json.loads(MANIFEST.read_text())
        for key in manifest.keys() - {"created_utc"}:
            if stored[key] != manifest[key]:
                raise ValueError("Frozen sample/source manifest differs: " + key)
        return stored
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, allow_nan=False)
    return manifest


def load_manifest():
    if not MANIFEST.is_file():
        raise ValueError("Run prepare first; selection must be frozen before inference")
    manifest = json.loads(MANIFEST.read_text())
    if manifest["seed"] != SEED or manifest["maximum_unique_ecgs"] != LIMIT or manifest["tolerance"] != dict(rtol=RTOL, atol=ATOL):
        raise ValueError("Frozen selection/tolerance changed")
    for name, expected in manifest["source_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError("Protected earlier implementation/artifact changed: " + name)
    recon = json.loads((RUNTIME / "record_reconciliation.json").read_text())
    expected = select_sample(recon["matched_records"])
    actual = manifest["selected_records"]
    if [{k: v for k, v in r.items() if k != "data_root"} for r in actual] != expected:
        raise ValueError("Frozen sample does not match deterministic selection")
    allowed_roots = {ORIGINAL_ROOT.relative_to(ROOT).as_posix(), ADDITIONAL_ROOT.relative_to(ROOT).as_posix()}
    if any(r["data_root"] not in allowed_roots for r in actual):
        raise ValueError("Sample data root escapes dedicated input directories")
    return manifest


def retrieve(url, destination, expected_sha256=None, expected_size=None):
    """Write new files exclusively. Existing bytes are checked, never replaced."""
    destination = Path(destination)
    if destination.exists():
        actual = digest(destination)
        good = (expected_sha256 is None or actual == expected_sha256) and (expected_size is None or destination.stat().st_size == expected_size)
        return dict(url=url, path=destination.relative_to(ROOT).as_posix(), status="reused" if good else "excluded",
            reason=None if good else "existing_file_checksum_or_size_mismatch", size_bytes=destination.stat().st_size, sha256=actual)
    temporary = ROOT / ".tmp/phase25_downloads" / (uuid.uuid4().hex + ".part")
    temporary.parent.mkdir(parents=True, exist_ok=True)
    headers = destination.with_name(destination.name + ".headers.txt") if destination.parent == CHECKSUMS.parent else RUNTIME / "phase25_metadata/http" / (destination.stem + destination.suffix + ".headers.txt")
    headers.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["curl.exe", "--fail", "--location", "--silent", "--show-error",
        "--max-time", "55", "--max-filesize", str(9000000 if destination == CHECKSUMS else 100000),
        "--dump-header", str(headers), "--output", str(temporary), url], capture_output=True, text=True, timeout=60)
    entry = dict(url=url, path=destination.relative_to(ROOT).as_posix(), retrieved_utc=now(),
        response_headers=headers.relative_to(ROOT).as_posix())
    if result.returncode:
        return dict(entry, status="excluded", reason="download_failed", detail=result.stderr.strip())
    actual, size = digest(temporary), temporary.stat().st_size
    if (expected_sha256 is not None and actual != expected_sha256) or (expected_size is not None and size != expected_size):
        return dict(entry, status="excluded", reason="download_checksum_or_size_mismatch", size_bytes=size, sha256=actual)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        stream.write(temporary.read_bytes())
    return dict(entry, status="downloaded", size_bytes=size, sha256=actual)


def historical_checksums():
    if not CHECKSUMS.is_file() or CHECKSUMS.stat().st_size != 8298464:
        raise ValueError("Full published historical checksum text missing or incomplete")
    excerpt = RUNTIME / "phase24_metadata/SHA256SUMS_1.0.1.first32k.txt"
    payload = CHECKSUMS.read_bytes()
    if payload[:32768] != excerpt.read_bytes():
        raise ValueError("Historical checksum prefix differs from pinned Phase 2.4 evidence")
    checksums = {}
    for line in payload.decode("utf-8").splitlines():
        value, name = line.split(maxsplit=1)
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("Invalid published checksum encoding")
        if name in checksums:
            raise ValueError("Duplicate path in published checksum list")
        checksums[name] = value
    return checksums


def download_inputs():
    manifest = load_manifest()
    logs = json.loads(DOWNLOADS.read_text()) if DOWNLOADS.exists() else dict(files=[], metadata_copies=[])
    previous = {entry["path"]: entry for entry in logs["files"]}
    checksum_entry = retrieve("https://physionet-open.s3.amazonaws.com/ptb-xl/1.0.1/SHA256SUMS.txt", CHECKSUMS,
        previous.get(CHECKSUMS.relative_to(ROOT).as_posix(), {}).get("sha256"), 8298464)
    if checksum_entry["status"] == "excluded":
        logs["files"].append(checksum_entry)
        write_json(DOWNLOADS, logs)
        raise ValueError("Historical checksum retrieval failed")
    if checksum_entry["path"] not in previous:
        previous[checksum_entry["path"]] = checksum_entry
    checksums = historical_checksums()
    metadata = ORIGINAL_ROOT / "ptbxl_database.csv"
    destination = ADDITIONAL_ROOT / "ptbxl_database.csv"
    if not destination.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(metadata.read_bytes())
    if digest(metadata) != digest(destination):
        raise ValueError("Dedicated input metadata differs from current audited release")
    logs["metadata_copies"] = [dict(source=metadata.relative_to(ROOT).as_posix(),
        destination=destination.relative_to(ROOT).as_posix(), sha256=digest(destination),
        size_bytes=destination.stat().st_size, downloaded=False)]
    # Validate selected identities before requesting any waveform.
    labels, _, classes, _, _ = inspect_inputs()
    index = ValidationIndex(read_csv(RUNTIME / "phase24_metadata/ptbxl_database.csv"), classes, labels)
    reconciliation = reconcile_records(index, read_csv(metadata))
    jobs = []
    for record in manifest["selected_records"]:
        reasons = verify_record_identity(record, index, reconciliation)
        if reasons:
            raise ValueError("Selected identity changed before download: " + str(reasons))
        for ext in [".hea", ".dat"]:
            relative = record["filename_lr"] + ext
            if relative not in checksums:
                continue  # Audit records the missing published checksum explicitly.
            jobs.append(("https://physionet.org/files/ptb-xl/1.0.3/" + relative,
                ROOT / record["data_root"] / relative, checksums[relative], 24000 if ext == ".dat" else None))
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(retrieve, *job) for job in jobs]
        for future in as_completed(futures):
            entry = future.result()
            if entry["path"] not in previous or entry["status"] == "excluded":
                previous[entry["path"]] = entry
            logs["files"] = sorted(previous.values(), key=lambda e: e["path"])
            write_json(DOWNLOADS, logs)
            print(entry["status"], entry["path"], flush=True)
    return logs


def run_audit(output=REPORT):
    manifest = load_manifest()
    manifest_hash = digest(MANIFEST)
    checksums = historical_checksums()
    downloads = json.loads(DOWNLOADS.read_text())
    checksum_log = next(e for e in downloads["files"] if e["path"] == CHECKSUMS.relative_to(ROOT).as_posix())
    if digest(CHECKSUMS) != checksum_log["sha256"] or checksum_log["status"] == "excluded":
        raise ValueError("Historical checksum source changed after retrieval")
    labels, predictions, classes, provenance, _ = inspect_inputs()
    index = ValidationIndex(read_csv(RUNTIME / "phase24_metadata/ptbxl_database.csv"), classes, labels)
    reconciliation = reconcile_records(index, read_csv(ORIGINAL_ROOT / "ptbxl_database.csv"))
    ledger = json.loads(LEDGER.read_text()) if LEDGER.exists() else dict(sample_manifest_sha256=manifest_hash, records={})
    if ledger["sample_manifest_sha256"] != manifest_hash:
        raise ValueError("Execution ledger belongs to another sample")
    records = []
    for selected in manifest["selected_records"]:
        ecg_id = selected["ecg_id"]
        record = {key: selected[key] for key in ["ecg_id", "patient_id", "archived_row_zero_based", "filename_lr", "strat_fold", "data_root"]}
        reasons = verify_record_identity(selected, index, reconciliation)
        identity = verify_waveform_pair(selected, ROOT / selected["data_root"], checksums)
        metadata_identity = verify_metadata_file(ROOT / selected["data_root"], provenance["current_metadata"]["sha256"])
        record.update(input_identity=identity, metadata_identity=metadata_identity,
            exclusion_reasons=reasons + identity["exclusion_reasons"] + metadata_identity["exclusion_reasons"])
        if record["exclusion_reasons"]:
            records.append(dict(record, status="excluded"))
            print("excluded", ecg_id, record["exclusion_reasons"], flush=True)
            continue
        inference_path = RUNTIME / "phase25_records" / (ecg_id + ".json")
        cached = ledger["records"].get(ecg_id)
        if cached:
            if not inference_path.is_file() or digest(inference_path) != cached["report_sha256"]:
                records.append(dict(record, status="excluded", exclusion_reasons=["cached_inference_report_integrity_failure"]))
                continue
            execution = "reused_hash_verified_phase25_inference"
        else:
            if inference_path.exists():
                raise ValueError("Untracked inference evidence exists; refusing overwrite: " + str(inference_path))
            result = subprocess.run([str(ROOT / ".runtime/exp0/python/python.exe"),
                str(ROOT / "scripts/run_single_record_inference.py"), "--data-root", str(ROOT / selected["data_root"]),
                "--record", selected["filename_lr"], "--report", str(inference_path)], cwd=ROOT,
                capture_output=True, text=True, encoding="utf-8", timeout=180)
            if result.returncode:
                records.append(dict(record, status="excluded", exclusion_reasons=["unchanged_inference_failed"],
                    error=(result.stdout + result.stderr)[-2000:]))
                continue
            ledger["records"][ecg_id] = dict(report_path=inference_path.relative_to(ROOT).as_posix(),
                report_sha256=digest(inference_path), completed_utc=now())
            write_json(LEDGER, ledger)
            execution = "unchanged_phase23_entry_point"
        inferred = json.loads(inference_path.read_text())
        expected_hashes = {Path(e["filename"]).name: e["sha256"] for e in identity["files"]}
        config = json.loads((ROOT / "configs/exp0/selected_bundle.json").read_text())
        valid = (inferred["status"] == "passed" and inferred["record_id"] == ecg_id and
            inferred["dataset_release"] == "1.0.3" and inferred["outputs"]["classes"] == classes and
            inferred["metadata_sha256"] == metadata_identity["sha256"] and
            inferred["input_sha256"] == expected_hashes and inferred["raw_signal_unchanged"] and
            inferred["reproducibility"]["consistent"] and inferred["source_path_parity"]["passed"] and
            inferred["model"]["checkpoint_sha256"] == config["files"]["weights"]["sha256"] and
            inferred["model"]["scaler_sha256"] == config["files"]["scaler"]["sha256"] and
            inferred["model"]["encoder_sha256"] == config["files"]["encoder"]["sha256"])
        if not valid:
            records.append(dict(record, status="excluded", exclusion_reasons=["inference_identity_or_provenance_mismatch"]))
            continue
        archived = lookup_prediction(ecg_id, predictions, index, reconciliation)
        comparison = compare_probabilities(inferred["outputs"]["aggregated_probabilities"], archived, classes, rtol=RTOL, atol=ATOL)
        records.append(dict(record, status="compared", execution=execution, input_validation=inferred["input"],
            inference_report=inference_path.relative_to(ROOT).as_posix(), inference_report_sha256=digest(inference_path),
            repeatability=inferred["reproducibility"], local_source_path_parity=inferred["source_path_parity"]["passed"],
            classes_passing=sum(c["within_tolerance"] for c in comparison["per_class"]),
            discrepancies=[c for c in comparison["per_class"] if not c["within_tolerance"]], **comparison))
        print("compared", ecg_id, "max_diff", comparison["maximum_absolute_difference"], flush=True)
    aggregate = aggregate_results(records)
    report = dict(phase="2.5", sample_manifest_sha256=manifest_hash, seed=SEED,
        sample_manifest=MANIFEST.relative_to(ROOT).as_posix(), tolerance=dict(rtol=RTOL, atol=ATOL,
            criterion="abs(actual-reference) <= 1e-6 + 1e-5*abs(reference), every class"),
        status="numerical_match" if aggregate["all_within_tolerance"] else "numerical_discrepancy" if aggregate["records_compared"] else "blocked",
        records=records, aggregate=aggregate, provenance=provenance,
        historical_checksum_source=dict(url=checksum_log["url"], sha256=digest(CHECKSUMS), size_bytes=CHECKSUMS.stat().st_size),
        numerical_reproduction_only=True, independent_accuracy_evaluation=False, clinical_validation=False,
        clinical_findings_enabled=False, verification_verdicts_enabled=False, training_or_fine_tuning=False,
        calibration_or_threshold_selection=False, test_fold_waveform_evaluation=False, phase26_started=False)
    write_json(output, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "download", "audit"])
    args = parser.parse_args()
    if args.command == "prepare":
        manifest = prepare()
        print(json.dumps(manifest["selected_records"], indent=2))
        print("Frozen manifest SHA-256:", digest(MANIFEST))
    elif args.command == "download":
        download_inputs()
    else:
        report = run_audit()
        print(json.dumps({k: v for k, v in report["aggregate"].items() if k not in {"per_class", "selected_targets"}}, indent=2))


if __name__ == "__main__":
    main()
