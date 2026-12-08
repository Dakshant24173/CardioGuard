"""Bounded research sample selection and historical identity safeguards."""
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from cardioguard.reference_parity import TARGETS, canonical_id

SEED = 20261107
LIMIT = 10
RTOL = 1e-5
ATOL = 1e-6


def select_sample(records, seed=SEED, limit=LIMIT):
    """SHA-256 ranking uses identifiers only; ECG 8 is always retained."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= LIMIT:
        raise ValueError("Sample limit must be 1..10 including ECG 8")
    pool = []
    for row in records:
        pool.append(dict(ecg_id=canonical_id(row["ecg_id"]), patient_id=canonical_id(row["patient_id"]),
            archived_row_zero_based=int(row["archived_row_zero_based"]), filename_lr=row["filename_lr"],
            strat_fold=int(row["current_strat_fold"])))
    if len({r["ecg_id"] for r in pool}) != len(pool):
        raise ValueError("Duplicate/ambiguous ECG IDs in candidate pool")
    if any(r["strat_fold"] != 9 or r["archived_row_zero_based"] < 0 for r in pool):
        raise ValueError("Only reconciled validation records are eligible")
    retained = [r for r in pool if r["ecg_id"] == "8"]
    if len(retained) != 1:
        raise ValueError("Exactly one reconciled ECG 8 is required")
    def rank(row):
        return hashlib.sha256(("CardioGuard-Phase2.5|{}|{}".format(seed, row["ecg_id"])).encode("ascii")).hexdigest()
    selected = [dict(retained[0], selection_rationale="Retain independently verified Phase 2.4 ECG 8", rank_sha256=None)]
    patients = {retained[0]["patient_id"]}
    for row in sorted(pool, key=lambda r: (rank(r), int(r["ecg_id"]))):
        if len(selected) >= limit:
            break
        if row["patient_id"] in patients:
            continue
        selected.append(dict(row, rank_sha256=rank(row),
            selection_rationale="First unused patient in seeded SHA-256 ECG-ID ranking"))
        patients.add(row["patient_id"])
    return selected


def verify_record_identity(selected, index, reconciliation):
    reasons = []
    matches = [r for r in reconciliation["matched_records"] if r["ecg_id"] == selected["ecg_id"]]
    if not reconciliation.get("identity_verified") or len(matches) != 1:
        return ["record_not_uniquely_reconciled"]
    actual = matches[0]
    for key in ["patient_id", "filename_lr", "archived_row_zero_based"]:
        if selected[key] != actual[key]:
            reasons.append(key + "_mismatch")
    if selected["strat_fold"] != 9 or actual["current_strat_fold"] != 9:
        reasons.append("record_outside_validation_fold")
    try:
        if index.row_for(selected["ecg_id"]) != selected["archived_row_zero_based"]:
            reasons.append("historical_row_mismatch")
    except (KeyError, ValueError):
        reasons.append("historical_ecg_id_missing")
    return reasons


def verify_waveform_pair(selected, data_root, published_checksums):
    root = Path(data_root).resolve()
    base = (root / selected["filename_lr"]).resolve()
    if root not in base.parents or not selected["filename_lr"].startswith("records100/"):
        return dict(verified=False, files=[], exclusion_reasons=["invalid_waveform_path"])
    files, reasons = [], []
    for suffix in [".hea", ".dat"]:
        path = base.with_suffix(suffix)
        relative = path.relative_to(root).as_posix()
        expected = published_checksums.get(relative)
        item = dict(filename=relative, historical_sha256=expected)
        if not path.is_file() or path.stat().st_size == 0:
            reasons.append("missing_waveform_file:" + relative)
        else:
            item.update(size_bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            if expected is None:
                reasons.append("missing_published_checksum:" + relative)
            elif item["sha256"] != expected:
                reasons.append("historical_checksum_mismatch:" + relative)
        files.append(item)
    return dict(verified=not reasons, files=files, exclusion_reasons=reasons)


def verify_metadata_file(data_root, expected_sha256):
    path = Path(data_root) / "ptbxl_database.csv"
    actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    return dict(verified=actual == expected_sha256, sha256=actual, expected_sha256=expected_sha256,
        exclusion_reasons=[] if actual == expected_sha256 else ["current_metadata_checksum_missing_or_different"])


def aggregate_results(records):
    compared = [r for r in records if r["status"] == "compared"]
    if len(records) > LIMIT or len({r["ecg_id"] for r in records}) != len(records):
        raise ValueError("Unique sample limit violated")
    if len({r["patient_id"] for r in records}) != len(records):
        raise ValueError("Selected patients must be distinct")
    result = dict(selected_records=len(records), records_compared=len(compared),
        records_excluded=len(records)-len(compared), unique_patients_compared=len({r["patient_id"] for r in compared}),
        probability_comparisons=len(compared)*71,
        classes_passing=sum(r["classes_passing"] for r in compared),
        classes_failing=sum(71-r["classes_passing"] for r in compared),
        exclusion_reasons=dict(Counter(reason for r in records for reason in r.get("exclusion_reasons", []))),
        maximum_absolute_difference=None, mean_absolute_difference=None, all_within_tolerance=None,
        per_class=[], selected_targets={})
    if compared:
        differences = np.array([[c["absolute_difference"] for c in r["per_class"]] for r in compared])
        if differences.shape != (len(compared), 71):
            raise ValueError("All 71 comparisons are required per record")
        result.update(maximum_absolute_difference=float(differences.max()),
            mean_absolute_difference=float(differences.mean()),
            all_within_tolerance=all(r["matches_within_tolerance"] for r in compared))
        result["per_class"] = [dict(index=i, code=compared[0]["per_class"][i]["code"],
            maximum_absolute_difference=float(differences[:, i].max()),
            mean_absolute_difference=float(differences[:, i].mean())) for i in range(71)]
        result["selected_targets"] = {code: result["per_class"][i] for code, i in TARGETS.items()}
    # Stable across cache reuse/reexecution: only identities, inputs and numeric
    # comparisons/exclusions enter this digest, never clocks or execution mode.
    stable = [{key: r[key] for key in ["ecg_id", "patient_id", "archived_row_zero_based", "status",
        "input_identity", "exclusion_reasons", "per_class"] if key in r} for r in records]
    result["results_sha256"] = hashlib.sha256(json.dumps(stable, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    return result
