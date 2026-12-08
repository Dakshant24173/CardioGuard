"""Phase 2.5 bounded selection, identity, exclusions and cached audit replay."""
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from cardioguard.expanded_parity import (SEED, select_sample, verify_record_identity,
    verify_waveform_pair, verify_metadata_file, aggregate_results)
from cardioguard.reference_parity import ValidationIndex, reconcile_records, lookup_prediction, compare_probabilities

ROOT = Path(__file__).resolve().parents[1]


def pool():
    return [dict(ecg_id=str(i), patient_id=str(1000+i), archived_row_zero_based=i,
        filename_lr="records100/00000/{:05d}_lr".format(i), current_strat_fold=9) for i in range(1, 40)]


def classes():
    return json.loads((ROOT / "configs/exp0/selected_bundle.json").read_text())["classes"]


def load_audit():
    spec = importlib.util.spec_from_file_location("expanded_audit_test", ROOT / "scripts/audit_expanded_parity.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_selection_is_deterministic_and_independent_of_input_order_or_scores():
    candidates = pool()
    first = select_sample(candidates)
    for row in candidates:
        row["archived_probability"] = 0.99999
        row["label"] = "unused"
    assert select_sample(list(reversed(candidates))) == first
    assert first[0]["ecg_id"] == "8" and len(first) == 10
    assert select_sample(candidates, seed=SEED+1) != first


def test_patient_distinct_selection_skips_same_patient():
    candidates = pool()
    for row in candidates[:25]:
        row["patient_id"] = "1008"
    selected = select_sample(candidates)
    assert len(selected) == len({r["patient_id"] for r in selected}) == 10
    assert selected[0]["ecg_id"] == "8"


def test_insufficient_distinct_patients_returns_actual_count():
    candidates = pool()
    for row in candidates:
        row["patient_id"] = "1008"
    assert [r["ecg_id"] for r in select_sample(candidates)] == ["8"]


@pytest.mark.parametrize("limit", [0, 11, True, 2.5])
def test_selection_never_exceeds_total_limit(limit):
    with pytest.raises(ValueError, match="1..10"):
        select_sample(pool(), limit=limit)


@pytest.mark.parametrize("limit", [1, 3, 10])
def test_valid_sample_limit_includes_ecg8(limit):
    selected = select_sample(pool(), limit=limit)
    assert len(selected) == limit and selected[0]["ecg_id"] == "8"


@pytest.mark.parametrize("case", ["missing8", "duplicate", "test_fold"])
def test_ineligible_candidate_pool_rejected(case):
    candidates = pool()
    if case == "missing8": candidates = [r for r in candidates if r["ecg_id"] != "8"]
    if case == "duplicate": candidates.append(candidates[0].copy())
    if case == "test_fold": candidates[0]["current_strat_fold"] = 10
    with pytest.raises(ValueError):
        select_sample(candidates)


@pytest.fixture
def identity_case():
    selected = select_sample(pool(), limit=1)[0]
    matched = dict(selected, current_strat_fold=9)
    class Index:
        def row_for(self, ecg_id):
            if ecg_id != "8": raise KeyError(ecg_id)
            return 8
    return selected, Index(), dict(identity_verified=True, matched_records=[matched])


@pytest.mark.parametrize("key,value,reason", [
    ("patient_id", "9999", "patient_id_mismatch"),
    ("filename_lr", "records100/00000/00009_lr", "filename_lr_mismatch"),
    ("archived_row_zero_based", 9, "archived_row_zero_based_mismatch"),
    ("strat_fold", 10, "record_outside_validation_fold"),
])
def test_identity_changes_have_explicit_exclusion_reasons(identity_case, key, value, reason):
    selected, index, reconciliation = identity_case
    assert verify_record_identity(selected, index, reconciliation) == []
    selected[key] = value
    assert reason in verify_record_identity(selected, index, reconciliation)


def test_ambiguous_or_unmatched_identity_rejected(identity_case):
    selected, index, reconciliation = identity_case
    reconciliation["matched_records"] *= 2
    assert verify_record_identity(selected, index, reconciliation) == ["record_not_uniquely_reconciled"]
    reconciliation["matched_records"] = []
    assert verify_record_identity(selected, index, reconciliation) == ["record_not_uniquely_reconciled"]


@pytest.fixture
def waveform_pair(tmp_path):
    selected = select_sample(pool(), limit=1)[0]
    published = {}
    for ext in [".hea", ".dat"]:
        path = (tmp_path / selected["filename_lr"]).with_suffix(ext)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(("checksum fixture"+ext).encode())
        published[path.relative_to(tmp_path).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return selected, tmp_path, published


def test_both_historical_waveform_hashes_required(waveform_pair):
    selected, root, published = waveform_pair
    result = verify_waveform_pair(selected, root, published)
    assert result["verified"] and len(result["files"]) == 2
    assert all(f["sha256"] == f["historical_sha256"] for f in result["files"])


@pytest.mark.parametrize("case", ["bad_header", "bad_signal", "missing_file", "missing_checksum", "path_escape"])
def test_checksum_and_missing_input_rejection(waveform_pair, case):
    selected, root, published = waveform_pair
    if case == "bad_header": (root / selected["filename_lr"]).with_suffix(".hea").write_bytes(b"changed")
    if case == "bad_signal": (root / selected["filename_lr"]).with_suffix(".dat").write_bytes(b"changed")
    if case == "missing_file": selected["filename_lr"] = "records100/00000/99999_lr"
    if case == "missing_checksum": published = {}
    if case == "path_escape": selected["filename_lr"] = "../outside"
    result = verify_waveform_pair(selected, root, published)
    assert not result["verified"] and result["exclusion_reasons"]


def test_existing_download_destination_is_never_overwritten(tmp_path, monkeypatch):
    audit = load_audit()
    monkeypatch.setattr(audit, "ROOT", tmp_path)
    path = tmp_path / "existing.dat"
    path.write_bytes(b"original recording")
    before = path.read_bytes()
    def forbidden(*args, **kwargs): raise AssertionError("Existing files must not trigger network access")
    monkeypatch.setattr(audit.subprocess, "run", forbidden)
    assert audit.retrieve("unused", path, "0"*64)["status"] == "excluded"
    assert audit.retrieve("unused", path, hashlib.sha256(before).hexdigest())["status"] == "reused"
    assert path.read_bytes() == before


@pytest.mark.parametrize("case", ["valid", "missing", "changed"])
def test_current_release_metadata_copy_must_match(case, tmp_path):
    payload = b"audited current release metadata"
    expected = hashlib.sha256(payload).hexdigest()
    if case != "missing":
        (tmp_path / "ptbxl_database.csv").write_bytes(payload if case == "valid" else b"changed metadata")
    result = verify_metadata_file(tmp_path, expected)
    assert result["verified"] == (case == "valid")
    if case != "valid":
        assert result["exclusion_reasons"] == ["current_metadata_checksum_missing_or_different"]


def test_archived_lookup_uses_ecg_id_after_current_row_shuffle():
    historical = [dict(ecg_id=str(i), patient_id=str(1000+i), strat_fold="9",
        filename_lr="records100/00000/{:05d}_lr".format(i), scp_codes="{'SR': 0.0}") for i in [8, 10]]
    labels = np.zeros((2, 71), dtype=np.int64)
    labels[:, 61] = 1
    index = ValidationIndex(historical, classes(), labels)
    recon = reconcile_records(index, list(reversed(historical)))
    predictions = np.array([[.2]*71, [.8]*71], dtype=np.float32)
    np.testing.assert_array_equal(lookup_prediction("8", predictions, index, recon), predictions[0])
    np.testing.assert_array_equal(lookup_prediction("10", predictions, index, recon), predictions[1])


def test_all_class_comparison_exclusions_and_aggregate_are_reproducible():
    selected = select_sample(pool(), limit=2)
    comparison = compare_probabilities(np.full(71, .5000001), np.full(71, .5), classes())
    compared = dict(selected[0], status="compared", classes_passing=71, input_identity={}, **comparison)
    excluded = dict(selected[1], status="excluded", exclusion_reasons=["missing_waveform_file"], input_identity={})
    first = aggregate_results([compared, excluded])
    assert first == aggregate_results([compared, excluded])
    assert first["records_compared"] == 1 and first["records_excluded"] == 1
    assert first["classes_passing"] == first["probability_comparisons"] == 71
    assert first["exclusion_reasons"] == {"missing_waveform_file": 1}
    assert len(first["per_class"]) == 71 and len(first["selected_targets"]) == 4
    actual = np.full(71, .5); actual[62] = .6
    mismatch = compare_probabilities(actual, np.full(71, .5), classes())
    failing = dict(selected[0], status="compared", classes_passing=70, input_identity={}, **mismatch)
    result = aggregate_results([failing])
    assert not result["all_within_tolerance"] and result["classes_failing"] == 1
    assert result["maximum_absolute_difference"] == pytest.approx(.1)


def test_real_frozen_sample_and_cached_audit_replay(tmp_path, monkeypatch):
    audit = load_audit()
    if not audit.LEDGER.is_file() or not audit.REPORT.is_file():
        pytest.skip("Run the authorized Phase 2.5 audit first; tests never download ECGs")
    manifest_hash = audit.digest(audit.MANIFEST)
    manifest = audit.load_manifest()
    assert audit.prepare() == manifest and audit.digest(audit.MANIFEST) == manifest_hash
    ids = [r["ecg_id"] for r in manifest["selected_records"]]
    assert ids == ["8", "8251", "13041", "11079", "3273", "3401", "16116", "7045", "21388", "6233"]
    assert len(set(r["patient_id"] for r in manifest["selected_records"])) == 10
    ledger = json.loads(audit.LEDGER.read_text())
    assert set(ledger["records"]) == set(ids)
    assert all(datetime.fromisoformat(r["completed_utc"]) >= datetime.fromisoformat(manifest["created_utc"]) for r in ledger["records"].values())
    def forbidden(*args, **kwargs): raise AssertionError("Replay must reuse hash-verified inference evidence")
    monkeypatch.setattr(audit.subprocess, "run", forbidden)
    first = audit.run_audit(tmp_path / "first.json")
    second = audit.run_audit(tmp_path / "second.json")
    original = json.loads(audit.REPORT.read_text())
    assert first["aggregate"] == second["aggregate"] == original["aggregate"]
    assert first["aggregate"]["records_compared"] == 10
    assert all(r["input_identity"]["verified"] and r["local_source_path_parity"] for r in first["records"])
    assert all(r["execution"] == "reused_hash_verified_phase25_inference" for r in first["records"])
    assert not first["clinical_findings_enabled"] and not first["clinical_validation"]
