"""Design/reference audit helpers; actual model performance is out of scope."""
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from itertools import combinations
import math

from cardioguard.ecg_evidence import TARGETS
from cardioguard.integration_contract import payload_hash

DESCRIPTIONS = {"AFIB": "atrial fibrillation", "SBRAD": "sinus bradycardia", "SR": "sinus rhythm", "STACH": "sinus tachycardia"}
READINESS_STATES = {"ready_for_engineering_evaluation", "partially_ready", "blocked_missing_reference", "blocked_provenance", "blocked_independent_annotation", "not_applicable"}


def integral_id(value):
    if isinstance(value, bool): raise ValueError("Boolean is not an identifier")
    try: number = Decimal(str(value))
    except InvalidOperation as exc: raise ValueError("Invalid integral identifier") from exc
    if not number.is_finite() or number <= 0 or number != number.to_integral_value():
        raise ValueError("Expected a positive integral identifier")
    return str(int(number))


def partition_for_fold(fold):
    value = int(integral_id(fold))
    if value > 10: raise ValueError("Fold must be in 1..10")
    return "train" if value <= 8 else "validation" if value == 9 else "test"


def check_fold_role(role, folds):
    """Validate a declared design role, never authorize model execution/tuning."""
    allowed = {"training": set(range(1, 9)), "validation": {9}, "final_test": {10}, "metadata_audit": set(range(1, 11))}
    if role not in allowed: raise ValueError("Unknown fold role")
    actual = {int(integral_id(v)) for v in folds}
    if not actual or not actual.issubset(allowed[role]): raise ValueError("Fold role/test isolation violation")
    return dict(role=role, folds=sorted(actual), execution_authorized=False)


def require_design_action(action):
    if action not in {"reference_inventory", "split_inventory", "protocol_validation", "synthetic_tool_validation"}:
        raise ValueError("Phase 5.1 permits design/reference audits only; scoring, training and threshold tuning are not authorized")


def validate_reference_use(kind, use):
    allowed = {
        "dataset_annotation": {"annotation_inventory"},
        "synthetic_gold": {"synthetic_tool_validation", "synthetic_parser_baseline", "engineering_consistency"},
        "internally_authored_development": {"development_inventory", "engineering_consistency"},
        "independent_reference": {"reference_inventory"},
        "model_output": {"output_inventory"},
        "caller_assertion": {"association_inventory", "engineering_consistency"},
        "unavailable": {"availability_inventory"},
    }
    if kind not in allowed or use not in allowed[kind]:
        raise ValueError("Reference provenance cannot support the requested evaluation claim in Phase 5.1")


def review_mapping(code, description, canonical):
    if code not in TARGETS or canonical != TARGETS.get(code, (None, None))[1]:
        return dict(status="unsupported", usable=False, reason="No exact approved source-code/canonical mapping; no synonym or broad-category substitution")
    if not isinstance(description, str) or description.strip().casefold() != DESCRIPTIONS[code]:
        return dict(status="ambiguous", usable=False, reason="Description does not establish the exact approved source term")
    return dict(status="exact_term_mapping", usable=True,
                reason="Exact dataset vocabulary correspondence only; clinical truth/currentness/severity/localization are not established")


def annotation_listing(codes, code):
    if not isinstance(codes, dict) or code not in TARGETS: raise ValueError("Expected an annotation dictionary and approved code")
    if code not in codes:
        return dict(state="not_listed_unknown", likelihood=None, clinical_reference=None)
    value = codes[code]
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 100:
        raise ValueError("Malformed/ambiguous annotation likelihood")
    return dict(state="dataset_listed", likelihood=float(value), clinical_reference=None)


def audit_splits(records):
    """Audit source folds as-is, including duplicates/conflicting declarations."""
    partitions = {name: dict(records=set(), patients=set(), paths=set()) for name in ["train", "validation", "test"]}
    patient_folds, record_folds, ids, fold_counts = defaultdict(set), defaultdict(set), Counter(), Counter()
    path_owners = defaultdict(list)
    invalid, declared_conflicts = [], []
    for index, row in enumerate(records):
        try:
            rid, pid = integral_id(row["ecg_id"]), integral_id(row["patient_id"])
            fold = int(integral_id(row["strat_fold"]))
            partition = partition_for_fold(fold)
        except (KeyError, ValueError, TypeError) as exc:
            invalid.append(dict(row_index=index, reason=str(exc))); continue
        ids[rid] += 1; fold_counts[fold] += 1
        patient_folds[pid].add(fold); record_folds[rid].add(fold)
        group = partitions[partition]
        group["records"].add(rid); group["patients"].add(pid)
        for key in ["filename_lr", "filename_hr"]:
            if row.get(key):
                group["paths"].add(row[key])
                path_owners[row[key]].append(dict(ecg_id=rid, field=key, row_index=index))
        if row.get("declared_partition") is not None and row["declared_partition"] != partition:
            declared_conflicts.append(dict(ecg_id=rid, source_fold=fold, source_partition=partition, declared_partition=row["declared_partition"]))
    overlaps = {kind: {} for kind in ["records", "patients", "paths"]}
    for a, b in combinations(partitions, 2):
        for kind in overlaps:
            overlaps[kind][a + "__" + b] = sorted(partitions[a][kind] & partitions[b][kind])
    memberships = {name: dict(record_ids=sorted(g["records"], key=int), patient_ids=sorted(g["patients"], key=int)) for name, g in partitions.items()}
    patient_multifold = {pid: sorted(folds) for pid, folds in patient_folds.items() if len(folds) > 1}
    record_multifold = {rid: sorted(folds) for rid, folds in record_folds.items() if len(folds) > 1}
    duplicate_ids = {rid: count for rid, count in ids.items() if count > 1}
    duplicate_paths = {path: owners for path, owners in path_owners.items() if len(owners) > 1}
    clean = not (invalid or declared_conflicts or duplicate_ids or duplicate_paths or patient_multifold or record_multifold or any(v for values in overlaps.values() for v in values.values()))
    return dict(records_examined=len(records), unique_record_ids=len(ids), unique_patient_ids=len(patient_folds),
        fold_record_counts={str(fold): fold_counts[fold] for fold in range(1, 11)},
        partition_counts={name: dict(records=sum(fold_counts[f] for f in range(1, 11) if partition_for_fold(f) == name),
                                     unique_record_ids=len(g["records"]), unique_patients=len(g["patients"])) for name, g in partitions.items()},
        overlaps=overlaps, duplicate_record_ids=duplicate_ids, duplicate_metadata_paths=duplicate_paths, patients_in_multiple_folds=patient_multifold,
        records_in_multiple_folds=record_multifold, invalid_records=invalid, declared_partition_conflicts=declared_conflicts,
        memberships=memberships, membership_sha256={name: payload_hash(value) for name, value in memberships.items()},
        split_integrity_pass=clean, waveform_content_duplication_assessed=False)


def _ratio(numerator, denominator):
    return dict(numerator=numerator, denominator=denominator, value=numerator / denominator if denominator else None)


def synthetic_confusion_check(observations):
    """Only explicit fictional binary decisions; no real scores or thresholding.

    The numbers validate denominator mechanics, not benchmark/model performance.
    Unknown references remain excluded/visible and can never become TN/FN.
    """
    counters = {code: Counter() for code in TARGETS}
    seen = set()
    for row in observations:
        if row.get("synthetic") is not True or row.get("reference_kind") != "synthetic_gold":
            raise ValueError("Binary denominator fixture must be explicitly fictional synthetic gold")
        code = row["class"]
        if code not in TARGETS: raise ValueError("Unsupported class in denominator fixture")
        key = (row["record_id"], code)
        if key in seen: raise ValueError("Duplicate record/class fixture would distort denominators")
        seen.add(key)
        reference, decision = row["reference"], row["decision"]
        if reference is not None and type(reference) is not bool: raise ValueError("Reference must be explicit bool or unknown/null")
        if type(decision) is not bool: raise ValueError("Decision must be an explicit fictional bool; no missing-score-to-negative conversion")
        counter = counters[code]; counter["observations"] += 1
        if reference is None: counter["unknown_reference"] += 1; continue
        counter["positive_reference" if reference else "negative_reference"] += 1
        counter["tp" if reference and decision else "fn" if reference else "fp" if decision else "tn"] += 1
    result = {}
    for code, count in counters.items():
        tp, fp, fn, tn = [count[x] for x in ["tp", "fp", "fn", "tn"]]
        result[code] = dict(counts={k: count[k] for k in ["observations", "positive_reference", "negative_reference", "unknown_reference", "tp", "fp", "fn", "tn"]},
            precision=_ratio(tp, tp + fp), recall=_ratio(tp, tp + fn), specificity=_ratio(tn, tn + fp), f1=_ratio(2 * tp, 2 * tp + fp + fn))
    return dict(synthetic_tool_validation_only=True, clinical_or_model_benchmark_result=False, per_class=result, composite_metric=None)


def validate_readiness(matrix):
    if matrix.get("composite_metric") is not None or matrix.get("actual_ecg_performance_calculated") is not False:
        raise ValueError("No composite/actual ECG performance result is permitted")
    if set(matrix["track_status"]) != {"A", "B", "C", "D"}: raise ValueError("All four tracks required")
    if any(state not in READINESS_STATES for state in matrix["track_status"].values()): raise ValueError("Invalid track readiness status")
    required = {"id", "track", "task", "scope", "reference_source", "sample_availability", "patient_split", "annotation_limits", "prerequisites", "status", "permitted_metrics", "prohibited_claims", "next_action"}
    for entry in matrix["benchmarks"]:
        if required - entry.keys() or entry["status"] not in READINESS_STATES or entry["track"] not in matrix["track_status"]: raise ValueError("Malformed readiness entry")
        if entry["scope"] == "clinical" and entry["status"] == "ready_for_engineering_evaluation":
            raise ValueError("Clinical evaluation cannot be relabeled ready engineering")
    return matrix
