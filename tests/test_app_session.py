"""Synthetic engineering checks of per-session state, pairing and repeat submission."""
from copy import deepcopy

import pytest

from cardioguard_app import session_controller as c
from cardioguard_app.demo_loader import load_source


def ready(selection="demo-rhythm"):
    session = c.ReviewSession()
    c.prepare(session, load_source(selection).suggested_report, selection, "1.2")
    c.confirm_pairing(session, True)
    return session


def test_pairing_is_mandatory_and_never_inferred():
    session = c.ReviewSession()
    c.prepare(session, load_source("demo-rhythm").suggested_report, "demo-rhythm", "1.2")
    assert session.confirmation is None and session.state == "awaiting_pair_confirmation"
    assert not c.submit(session)
    assert session.publication is None and session.application_event["code"] == "pairing_required"
    c.confirm_pairing(session, True)
    assert c.submit(session)
    assert session.state == "review_ready"


def test_reruns_and_repeated_prepare_do_not_repeat_submission(monkeypatch):
    session = ready()
    actual = c.review_adapter.execute_review
    calls = []
    def counted(*args):
        calls.append(1)
        return actual(*args)
    monkeypatch.setattr(c.review_adapter, "execute_review", counted)
    assert c.submit(session)
    publication = deepcopy(session.publication)
    for _ in range(4):
        assert not c.submit(session)
        c.prepare(session, load_source("demo-rhythm").suggested_report, "demo-rhythm", "1.2")
        assert session.publication == publication
    assert len(calls) == 1 and session.submission_count == 1


@pytest.mark.parametrize("changed", ["text", "evidence", "schema"])
def test_edits_clear_results_confirmation_and_pending_sources(changed):
    session = ready()
    c.submit(session)
    text = load_source("demo-rhythm").suggested_report
    selection, version = "demo-rhythm", "1.2"
    if changed == "text": text += "\r\n"
    if changed == "evidence": selection = "demo-history"
    if changed == "schema": version = "1.1"
    assert c.synchronize(session, text, selection, version)
    assert session.publication is None and session.confirmation is None and session.prepared is None
    assert session.submitted_fingerprint is None and session.state == "draft"


def test_sessions_are_independent_and_reset_is_scoped():
    first, second = ready(), ready("demo-history")
    c.submit(first)
    assert second.publication is None
    c.submit(second)
    before = deepcopy(second)
    first_id = first.analysis_id
    c.reset(first)
    assert first.analysis_id != first_id and first.state == "draft"
    assert first.publication is first.confirmation is first.prepared is None
    assert first.current_fingerprint is None and first.submission_count == 0
    assert second == before
    assert first.analysis_id != second.analysis_id


def test_failure_after_new_inputs_does_not_leave_previous_result(monkeypatch):
    session = ready()
    c.submit(session)
    old_id = session.publication["pipeline"]["run_id"]
    c.prepare(session, load_source("demo-history").suggested_report, "demo-history", "1.2")
    c.confirm_pairing(session, True)
    def broken(*args): raise RuntimeError("private-source-and-report-sentinel")
    monkeypatch.setattr(c.review_adapter, "execute_review", broken)
    c.submit(session)
    assert session.publication is None and session.state == "failed"
    assert old_id not in str(session.application_event)
    assert "private-source-and-report-sentinel" not in str(session.application_event)
    assert not c.submit(session)  # Failure is not automatically retried by Streamlit.


def test_unchecking_confirmation_removes_authorization():
    session = ready()
    c.confirm_pairing(session, False)
    assert session.confirmation is None and not c.submit(session)


@pytest.mark.parametrize("text", [None, "", " \r\n\t", 7, "x" * 20001])
def test_invalid_reports_produce_only_safe_application_events(text):
    session = c.ReviewSession()
    c.prepare(session, text, "demo-rhythm", "1.2")
    assert session.state == "blocked"
    assert session.prepared is None and session.publication is None
    assert session.application_event["code"] == "invalid_report"


def test_mutated_prepared_sources_cannot_reuse_confirmation():
    session = ready()
    session.prepared.report["original_report"] += " "
    c.submit(session)
    assert session.publication is None and session.application_event["code"] == "stale_pairing"
