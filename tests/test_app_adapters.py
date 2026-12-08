"""Actual unchanged backend APIs connected through application-only adapters."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

from cardioguard.integration_contract import payload_hash
from cardioguard_app import demo_loader as loader, review_adapter as adapter, session_controller as c
from cardioguard_app.application_events import ApplicationFailure

ROOT = Path(__file__).resolve().parents[1]


def prepared_session(selection="demo-rhythm", schema="1.2"):
    selected = loader.load_source(selection)
    # Saved mode borrows only an explicitly fictional existing report for this engineering test.
    text = selected.suggested_report or loader.load_source("demo-rhythm").suggested_report
    session = c.ReviewSession()
    c.prepare(session, text, selection, schema)
    c.confirm_pairing(session, True)
    return session


@pytest.mark.parametrize("selection", ["saved-ecg8", "demo-rhythm", "demo-history", "demo-unavailable", "demo-unsupported", "demo-unknown", "demo-repeated"])
def test_each_allowlisted_source_runs_real_abstaining_backend(selection):
    session = prepared_session(selection)
    c.submit(session)
    assert session.state == "review_ready"
    p = session.publication
    assert p["pipeline"]["status"] == "completed_abstaining"
    assert p["audit"]["source_state"] == "validated"
    assert p["pipeline"]["clinical_verdict"] is p["review"]["clinical_verdict"] is None
    assert p["pipeline"]["automatic_clinical_comparisons"] == 0
    association = p["original_request"]["association_payload"]
    assert association["origin"] == ("caller_asserted" if selection == "saved-ecg8" else "synthetic_example")
    assert association["patient_identity"]["status"] == association["acquisition_identity"]["status"] == "unavailable"
    assert association["association_source"]["sha256"] == payload_hash(p["confirmation"])
    assert all(item["source_review_required"] is True for item in p["review"]["explanations"])
    assert not any(name in sys.modules for name in ["torch", "fastai"])


def test_catalog_does_not_offer_unknown_or_unapproved_sources(tmp_path, monkeypatch):
    assert len(loader.source_options("saved")) == 1
    assert len(loader.source_options("fictional")) == 6
    assert loader.source_options("arbitrary") == ()
    registry = json.loads(loader.REGISTRY.read_text())
    for item in registry["sources"]: item["enabled"] = False
    path = tmp_path / "disabled.json"
    path.write_text(json.dumps(registry))
    monkeypatch.setattr(loader, "REGISTRY", path)
    assert loader.source_options("saved") == loader.source_options("fictional") == ()
    with pytest.raises(ApplicationFailure): loader.load_source("saved-ecg8")


@pytest.mark.parametrize("identifier", ["", "../data", "unknown", "saved-ecg9", None])
def test_unknown_evidence_selection_is_rejected(identifier):
    with pytest.raises(ApplicationFailure, match="predefined evidence"):
        loader.load_source(identifier)


def test_tampered_file_is_rejected_and_removed_from_options(monkeypatch):
    def wrong(*args): raise ValueError("private-path-sentinel")
    monkeypatch.setattr(loader, "_checked_file", wrong)
    assert loader.source_options("saved") == ()
    with pytest.raises(ApplicationFailure) as caught: loader.load_source("saved-ecg8")
    assert "private-path-sentinel" not in str(caught.value)


def test_every_load_returns_independent_data_without_source_mutation():
    first = loader.load_source("demo-rhythm")
    before = deepcopy(loader.load_source("demo-rhythm").evidence)
    first.evidence["approved_targets"][0]["raw_probability"] = None
    assert loader.load_source("demo-rhythm").evidence == before


def test_saved_evidence_has_no_clinical_report_or_patient_identifier():
    source = loader.load_source("saved-ecg8")
    assert source.suggested_report is None and source.evidence["record"]["patient_id"] is None
    assert source.evidence["record"]["ecg_id"] == "8"
    assert source.approval_scope == "local-engineering-review-only"
    assert source.evidence["inference"]["model_execution_in_adapter"] is False


@pytest.mark.parametrize("version", ["1.1", "1.2"])
def test_exact_original_report_and_offsets_survive(version):
    text = "\r\n  " + loader.load_source("demo-rhythm").suggested_report + "\r\n"
    session = c.ReviewSession()
    c.prepare(session, text, "demo-rhythm", version)
    c.confirm_pairing(session, True)
    c.submit(session)
    p = session.publication
    assert p["original_request"]["report_payload"]["original_report"] == text
    for item in p["review"]["explanations"]:
        claim = item["claim"]
        assert text[claim["source_start"]:claim["source_end"]] == claim["original_text"]
        assert claim["quoted_source_is_unverified"] is True


@pytest.mark.parametrize("selection,field,value", [("demo-history", "temporal_context", "historical"), ("demo-unknown", "polarity", "positive"), ("demo-unsupported", "canonical_finding", None)])
def test_unknown_historical_and_unsupported_labels_stay_distinct(selection, field, value):
    session = prepared_session(selection)
    c.submit(session)
    assert session.publication["review"]["explanations"][0]["claim"][field] == value


def test_unknown_polarity_from_existing_unclassified_wording_is_preserved():
    fixtures = json.loads((ROOT / "artifacts/phase44/synthetic_pipeline_examples.json").read_text())
    text = next(case for case in fixtures["cases"] if case["case_id"] == "unknown_finding")["options"]["report_payload"]["original_report"]
    session = c.ReviewSession()
    c.prepare(session, text, "demo-rhythm", "1.2")
    c.confirm_pairing(session, True)
    c.submit(session)
    assert session.publication["review"]["explanations"][0]["claim"]["polarity"] == "unknown"


def test_uncertain_language_is_not_repaired_by_the_app():
    # Frozen parser emits positive/definite for this existing wording, despite the fixture's
    # manually supplied unknown enum. Preserve the actual parser result and mandatory review;
    # this is a documented semantic limitation, not clinical correctness.
    session = prepared_session("demo-unknown")
    c.submit(session)
    item = session.publication["review"]["explanations"][0]
    assert item["claim"]["polarity"] == "positive"
    assert item["claim"]["certainty"] == "definite"
    assert item["source_review_required"] is True
    assert "parser_review_required" in item["root_blockers"]


def test_missing_scores_are_not_negative_and_repeated_claims_are_not_merged():
    session = prepared_session("demo-unavailable")
    c.submit(session)
    item = session.publication["review"]["explanations"][0]
    assert item["evidence"]["candidate_state"] == "candidate_score_unavailable"
    assert item["evidence"]["raw_uncalibrated_score"] is None
    session = prepared_session("demo-repeated")
    c.submit(session)
    assert len(session.publication["review"]["explanations"]) == 2


@pytest.mark.parametrize("fault", ["tampered_comparison", "malicious_rehashed_comparison", "accidental_clinical_verdict"])
def test_failed_runs_preserve_only_trusted_intermediate_restrictions(fault):
    from scripts.evaluate_pipeline import injected_fault
    session = prepared_session()
    with injected_fault(fault): c.submit(session)
    assert session.state == "blocked"
    p = session.publication
    assert p["pipeline"]["comparison"] is None and p["pipeline"]["claim_count"] is None
    for item in p["review"]["explanations"]:
        assert item["scope"] == "run_failure" and item["claim"] is None
        assert item["evidence"]["raw_uncalibrated_score"] is None
        assert item["verification_attention"]["primary"] == "blocked"
        assert item["trusted_intermediate_restrictions"]
        for restriction in item["trusted_intermediate_restrictions"]:
            assert restriction["review_required"] is True
            assert restriction["verification_attention"]["primary"] == "manual_review_required"


def test_pipeline_source_rejection_publishes_no_partial_output(monkeypatch):
    session = prepared_session()
    def reject(*args, **kwargs): raise ValueError("private-source-sentinel")
    monkeypatch.setattr(adapter, "validate_pipeline_sources", reject)
    c.submit(session)
    assert session.publication is None and session.application_event["code"] == "source_validation_failed"


def test_explanation_audit_failure_clears_all_results_and_private_errors(monkeypatch, capsys):
    session = prepared_session()
    def reject(*args, **kwargs): raise RuntimeError("private-source-sentinel")
    monkeypatch.setattr(adapter, "audit_review_sources", reject)
    c.submit(session)
    assert session.publication is None and session.application_event["code"] == "explanation_audit_failed"
    captured = capsys.readouterr()
    assert "private-source-sentinel" not in captured.out + captured.err + str(session.application_event)


def test_original_request_is_complete_and_confirmation_trace_resolves():
    session = prepared_session()
    c.submit(session)
    p = session.publication
    assert "report_payload" not in p["pipeline"]["request"]
    assert "report_payload" in p["original_request"] and "evidence_payload" in p["original_request"]
    assert p["confirmation"]["report_sha256"] == payload_hash(p["original_request"]["report_payload"])
    assert p["confirmation"]["evidence_sha256"] == payload_hash(p["original_request"]["evidence_payload"])
