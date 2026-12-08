"""Research-only historical identity checks and numerical reference comparison.

No waveform processing, model evaluation, clinical metrics or threshold selection.
"""
import ast
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation

import numpy as np

TARGETS = {"AFIB": 4, "SBRAD": 59, "SR": 61, "STACH": 62}


def canonical_id(value):
    """Normalize integral CSV identifiers without truncating fractional values."""
    if isinstance(value, bool):
        raise ValueError("Boolean is not a record/patient identifier")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid record/patient identifier") from exc
    if not number.is_finite() or number != number.to_integral_value() or number <= 0:
        raise ValueError("Identifier must be a positive integer")
    return str(int(number))


def normalize_record(row):
    result = dict(row)
    result["ecg_id"] = canonical_id(row["ecg_id"])
    result["patient_id"] = canonical_id(row["patient_id"])
    fold = canonical_id(row["strat_fold"])
    if int(fold) > 10:
        raise ValueError("Invalid patient fold")
    result["strat_fold"] = int(fold)
    path = row["filename_lr"]
    if not path.startswith("records100/") or "\\" in path or ".." in path.split("/"):
        raise ValueError("Invalid 100 Hz metadata path")
    codes = row["scp_codes"]
    result["scp_codes"] = ast.literal_eval(codes) if isinstance(codes, str) else dict(codes)
    if not isinstance(result["scp_codes"], dict):
        raise ValueError("SCP annotations must be a dictionary")
    return result


def _groups(records, key):
    groups = defaultdict(list)
    for row in records:
        groups[row[key]].append(row)
    return groups


def patient_folds(records):
    groups = defaultdict(set)
    for row in records:
        groups[row["patient_id"]].add(row["strat_fold"])
    return groups


def validate_archived_arrays(labels, predictions, classes, expected_rows=None):
    if len(classes) != 71 or len(set(classes)) != 71:
        raise ValueError("Exactly 71 unique ordered encoder classes required")
    for code, index in TARGETS.items():
        if classes[index] != code:
            raise ValueError("Saved encoder target order differs")
    if not isinstance(labels, np.ndarray) or not isinstance(predictions, np.ndarray):
        raise ValueError("Archived arrays must be NumPy arrays")
    if labels.ndim != 2 or labels.shape[1] != 71 or predictions.shape != labels.shape:
        raise ValueError("Archived array dimensions/class count differ")
    if expected_rows is not None and labels.shape[0] != expected_rows:
        raise ValueError("Unexpected archived validation row count")
    if labels.dtype != np.dtype("int64") or predictions.dtype != np.dtype("float32"):
        raise ValueError("Unexpected archived array dtypes")
    if not np.isfinite(labels).all() or not np.isin(labels, [0, 1]).all():
        raise ValueError("Invalid archived annotation encoding")
    if not np.isfinite(predictions).all() or np.any((predictions < 0) | (predictions > 1)):
        raise ValueError("Archived probabilities must be finite and in [0,1]")
    return dict(shape=list(labels.shape), label_dtype=str(labels.dtype),
                prediction_dtype=str(predictions.dtype), finite=True,
                probabilities_in_unit_interval=True, classes=list(classes))


class ValidationIndex:
    """Source-defined historical fold order, corroborated by the entire label matrix.

    Identity comes from historical metadata and the pinned source protocol, never
    from nearest labels, current row positions, filenames alone or predictions.
    """

    def __init__(self, historical_rows, classes, archived_labels):
        historical = [normalize_record(row) for row in historical_rows]
        ids = _groups(historical, "ecg_id")
        if any(len(rows) != 1 for rows in ids.values()):
            raise ValueError("Duplicate/ambiguous historical ECG ID; order unverified")
        unknown = set().union(*(set(row["scp_codes"]) for row in historical)) - set(classes)
        if unknown:
            raise ValueError("Historical annotations outside saved encoder")
        # Original exp0: all dictionary keys, counts > min_samples=0, nonempty
        # records, then strat_fold==9. Boolean selection preserves CSV order.
        self.records = tuple(row for row in historical
                             if row["scp_codes"] and row["strat_fold"] == 9)
        reconstructed = np.array([[int(code in row["scp_codes"]) for code in classes]
                                  for row in self.records], dtype=np.int64).reshape(-1, 71)
        if reconstructed.shape != archived_labels.shape or not np.array_equal(reconstructed, archived_labels):
            raise ValueError("Full historical label matrix mismatch; archive order unverified")
        self.row_by_id = {row["ecg_id"]: i for i, row in enumerate(self.records)}
        self.classes = tuple(classes)
        self.historical_records = historical

    def row_for(self, ecg_id):
        # There is deliberately no positional lookup fallback.
        return self.row_by_id[canonical_id(ecg_id)]


def reconcile_records(index, current_rows):
    """Match only unique stable ECG IDs with patient, fold and path agreement."""
    current = [normalize_record(row) for row in current_rows]
    current_groups = _groups(current, "ecg_id")
    old_paths = _groups(index.historical_records, "filename_lr")
    current_paths = _groups(current, "filename_lr")
    old_patient_folds = patient_folds(index.historical_records)
    new_patient_folds = patient_folds(current)
    matched, excluded, changes = [], [], []
    for old in index.records:
        ecg_id = old["ecg_id"]
        base = dict(ecg_id=ecg_id, patient_id=old["patient_id"],
                    archived_row_zero_based=index.row_for(ecg_id), filename_lr=old["filename_lr"])
        candidates = current_groups.get(ecg_id, [])
        reasons = []
        if not candidates:
            reasons.append("ecg_id_missing_from_current_release")
        elif len(candidates) != 1:
            reasons.append("duplicate_or_ambiguous_current_ecg_id")
        else:
            new = candidates[0]
            if old["patient_id"] != new["patient_id"]:
                reasons.append("patient_id_changed")
            if new["strat_fold"] != 9:
                reasons.append("current_record_outside_validation_fold")
            if old["filename_lr"] != new["filename_lr"]:
                reasons.append("waveform_path_changed")
            if len(old_paths[old["filename_lr"]]) != 1 or len(current_paths[new["filename_lr"]]) != 1:
                reasons.append("ambiguous_waveform_path")
            if old_patient_folds[old["patient_id"]] != {9} or new_patient_folds[new["patient_id"]] != {9}:
                reasons.append("patient_split_integrity_violation")
            differences = {key: dict(historical=old.get(key), current=new.get(key))
                           for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
            if differences:
                changes.append(dict(ecg_id=ecg_id, fields=differences))
            base["changed_metadata_fields"] = sorted(differences)
            base["current_patient_id"] = new["patient_id"]
            base["current_strat_fold"] = new["strat_fold"]
        if reasons:
            excluded.append(dict(base, exclusion_reasons=reasons))
        else:
            matched.append(base)

    historical_ids = set(index.row_by_id)
    current_val_ids = {r["ecg_id"] for r in current if r["strat_fold"] == 9}
    old_val_patients = {r["patient_id"] for r in index.records}
    new_val_patients = {r["patient_id"] for r in current if r["strat_fold"] == 9}
    def patients_in(records, folds):
        return {r["patient_id"] for r in records if r["strat_fold"] in folds}
    integrity = {}
    for name, records in [("historical", index.historical_records), ("current", current)]:
        train = patients_in(records, set(range(1, 9)))
        val = patients_in(records, {9})
        test = patients_in(records, {10})
        integrity[name] = dict(train_validation_overlap=sorted(train & val, key=int),
                               train_test_overlap=sorted(train & test, key=int),
                               validation_test_overlap=sorted(val & test, key=int))
    return dict(identity_verified=True, historical_validation_count=len(index.records),
                current_validation_count=sum(r["strat_fold"] == 9 for r in current),
                exact_id_intersection_count=len(historical_ids & set(current_groups)),
                reconciled_count=len(matched), missing_current_ids=sorted(historical_ids - set(current_groups), key=int),
                current_only_validation_ids=sorted(current_val_ids - historical_ids, key=int),
                duplicate_current_ids={key: len(value) for key, value in current_groups.items() if len(value) > 1},
                duplicate_historical_ids=[], matched_records=matched, excluded_records=excluded,
                metadata_changes=changes,
                changed_metadata_field_counts=dict(Counter(key for change in changes for key in change["fields"])),
                patient_information=dict(historical_validation_patients=len(old_val_patients),
                    current_validation_patients=len(new_val_patients),
                    shared_validation_patients=len(old_val_patients & new_val_patients),
                    historical_validation_patients_missing_current_validation=sorted(old_val_patients - new_val_patients, key=int),
                    historical_validation_overlap_current_training=sorted(old_val_patients & patients_in(current, set(range(1, 9))), key=int),
                    historical_validation_overlap_current_test=sorted(old_val_patients & patients_in(current, {10}), key=int),
                    split_integrity=integrity))


def lookup_prediction(ecg_id, predictions, index, reconciliation):
    ecg_id = canonical_id(ecg_id)
    if not isinstance(index, ValidationIndex) or not reconciliation.get("identity_verified"):
        raise ValueError("Verified historical identity mapping required")
    eligible = {row["ecg_id"]: row for row in reconciliation["matched_records"]}
    if ecg_id not in eligible:
        raise ValueError("Unmatched/ambiguous ECG ID excluded from reference lookup")
    row = index.row_for(ecg_id)
    if eligible[ecg_id]["archived_row_zero_based"] != row:
        raise ValueError("Reconciliation row differs from historical identity mapping")
    if predictions.shape != (len(index.records), 71):
        raise ValueError("Prediction shape differs from verified historical order")
    return predictions[row].copy()


def compare_probabilities(actual, reference, classes, rtol=1e-5, atol=1e-6):
    """Compare all outputs; tolerance is numerical, never a decision threshold."""
    if not np.isfinite([rtol, atol]).all() or rtol < 0 or atol < 0:
        raise ValueError("Numerical tolerances must be finite and nonnegative")
    actual, reference = np.asarray(actual, dtype=np.float64), np.asarray(reference, dtype=np.float64)
    if actual.shape != (71,) or reference.shape != (71,) or len(classes) != 71 or len(set(classes)) != 71:
        raise ValueError("Expected exactly 71 ordered probabilities")
    if not all(classes[position] == code for code, position in TARGETS.items()):
        raise ValueError("Target class ordering differs")
    for values in [actual, reference]:
        if not np.isfinite(values).all() or np.any((values < 0) | (values > 1)):
            raise ValueError("Invalid probability values")
    difference = np.abs(actual - reference)
    limits = atol + rtol * np.abs(reference)
    rows = [dict(index=i, code=code, actual=float(actual[i]), reference=float(reference[i]),
                 absolute_difference=float(difference[i]), tolerance_limit=float(limits[i]),
                 within_tolerance=bool(difference[i] <= limits[i])) for i, code in enumerate(classes)]
    return dict(maximum_absolute_difference=float(difference.max()),
                mean_absolute_difference=float(difference.mean()), rtol=rtol, atol=atol,
                matches_within_tolerance=bool(np.all(difference <= limits)),
                per_class=rows, selected_targets={code: rows[i] for code, i in TARGETS.items()})
