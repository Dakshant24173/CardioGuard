"""Streamlit's actual app script, widgets and session behavior with existing fictional data."""
from pathlib import Path

import pytest

# UI tests run fully in .runtime/app. Keep collection usable in the protected
# backend-only environment, where installing Streamlit is explicitly forbidden.
AppTest = pytest.importorskip("streamlit.testing.v1", reason="Run UI tests with .runtime/app/Scripts/python.exe").AppTest

from cardioguard_app import review_adapter
from cardioguard_app.demo_loader import load_source

ROOT = Path(__file__).resolve().parents[1]


def start():
    app = AppTest.from_file(str(ROOT / "app/streamlit_app.py"), default_timeout=30).run()
    assert not app.exception
    return app


def inputs(app):
    app.button(key="start_review").click().run()
    assert not app.exception
    return app


def complete(app):
    app.button(key="load_demo").click().run()
    assert not app.warning
    app.button(key="prepare_sources").click().run()
    assert app.button(key="run_review").disabled
    app.checkbox(key="_pairing_checkbox").check().run()
    app.button(key="run_review").click().run()
    assert not app.exception
    return app


def test_startup_and_all_five_sections_without_model_import():
    app = start()
    assert app.title[0].value == "A clearer view of every claim."
    assert len(app.radio(key="section").options) == 5
    assert app.session_state["review_session"].submission_count == 0
    assert not app.query_params


def test_fictional_ui_real_workflow_and_reruns():
    app = complete(inputs(start()))
    session = app.session_state["review_session"]
    assert session.state == "review_ready" and session.submission_count == 1
    assert len(session.publication["review"]["explanations"]) == 4
    assert app.metric[0].value == "Completed · abstaining"
    app.run()
    assert not app.exception and app.session_state["review_session"].submission_count == 1
    assert not app.query_params
    app.radio(key="section").set_value("Processing").run()
    assert not app.exception and len(app.dataframe[0].value) == 10
    app.radio(key="section").set_value("Limitations & audit").run()
    assert not app.exception
    app.radio(key="section").set_value("ECG & report").run()
    assert app.text_area(key="_report_widget").value == load_source("demo-rhythm").suggested_report
    assert app.session_state["review_session"].submission_count == 1


def test_saved_mode_requires_user_text_and_explicit_pairing():
    app = inputs(start())
    app.radio(key="_source_kind").set_value("saved").run()
    assert not app.exception and app.text_area(key="_report_widget").value == ""
    assert not any(b.key == "load_demo" for b in app.button)
    app.text_area(key="_report_widget").set_value(load_source("demo-rhythm").suggested_report).run()
    app.button(key="prepare_sources").click().run()
    assert app.button(key="run_review").disabled
    app.checkbox(key="_pairing_checkbox").check().run()
    app.button(key="run_review").click().run()
    assert not app.exception and app.session_state["review_session"].state == "review_ready"
    assert app.session_state["review_session"].publication["original_request"]["association_payload"]["origin"] == "caller_asserted"


def test_editing_input_immediately_hides_results_and_reset_clears_data():
    app = complete(inputs(start()))
    app.radio(key="section").set_value("ECG & report").run()
    app.text_area(key="_report_widget").set_value(load_source("demo-history").suggested_report).run()
    assert app.session_state["review_session"].publication is None
    assert app.session_state["review_session"].confirmation is None
    app.radio(key="section").set_value("Results").run()
    assert not app.metric
    app.button(key="reset_session").click().run()
    assert app.session_state["draft_report"] == ""
    assert app.session_state["review_session"].state == "draft"
    assert app.session_state["review_session"].publication is None


def test_two_independent_streamlit_sessions_do_not_share_report_or_result():
    first, second = inputs(start()), inputs(start())
    complete(first)
    assert second.text_area(key="_report_widget").value == ""
    assert second.session_state["review_session"].publication is None
    assert first.session_state["review_session"].analysis_id != second.session_state["review_session"].analysis_id
    second.button(key="reset_session").click().run()
    first.run()
    assert first.session_state["review_session"].publication is not None


def test_empty_input_shows_safe_error_without_traceback():
    app = inputs(start())
    app.button(key="prepare_sources").click().run()
    assert not app.exception
    assert app.session_state["review_session"].application_event["code"] == "invalid_report"
    assert not any(b.key == "run_review" for b in app.button)


def test_failed_explanation_audit_does_not_render_old_or_partial_claims(monkeypatch):
    app = inputs(start())
    def reject(*args, **kwargs): raise RuntimeError("private-source-sentinel")
    monkeypatch.setattr(review_adapter, "audit_review_sources", reject)
    complete(app)
    assert not app.exception and not app.metric
    assert app.session_state["review_session"].publication is None
    assert app.session_state["review_session"].application_event["code"] == "explanation_audit_failed"
    rendered = " ".join(x.value for x in app.markdown) + " ".join(x.value for x in app.warning)
    assert "private-source-sentinel" not in rendered and "Uncalibrated model score:" not in rendered


@pytest.mark.parametrize("selection", ["demo-unavailable", "demo-unsupported", "demo-history", "demo-unknown", "demo-repeated"])
def test_existing_fixture_states_render_without_clinical_verdict(selection):
    app = inputs(start())
    app.selectbox(key="_source_choice").set_value(selection).run()
    complete(app)
    assert not app.exception
    p = app.session_state["review_session"].publication
    assert p["pipeline"]["clinical_verdict"] is None and p["review"]["clinical_verdict"] is None


def test_failed_run_ui_never_renders_final_claim_interpretations_or_scores():
    from scripts.evaluate_pipeline import injected_fault
    app = inputs(start())
    app.button(key="load_demo").click().run()
    app.button(key="prepare_sources").click().run()
    app.checkbox(key="_pairing_checkbox").check().run()
    with injected_fault("tampered_comparison"):
        app.button(key="run_review").click().run()
    assert not app.exception
    p = app.session_state["review_session"].publication
    assert p["pipeline"]["status"] == "rejected"
    assert all(e["claim"] is None and e["evidence"]["raw_uncalibrated_score"] is None for e in p["review"]["explanations"])
    assert not any(m.value.startswith("Uncalibrated model score:") for m in app.markdown)
    assert any("Trusted intermediate" in e.label for e in app.expander)
