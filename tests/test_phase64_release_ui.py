"""Focused UI status semantics for the Phase 6.4 stabilization pass."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("cardioguard_streamlit_ui", ROOT / "app/streamlit_app.py")
UI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(UI)


def test_final_navigation_and_workflow_modes_remain_explicit():
    assert UI.SECTIONS == ("Overview", "ECG & report", "Processing", "Results", "Limitations & audit")
    assert "Three clearly labeled modes" in (ROOT / "app/streamlit_app.py").read_text(encoding="utf-8")


def test_audited_pipeline_failure_is_not_displayed_as_success():
    assert UI.audit_status_label("validated") == "Validated"
    assert UI.audit_status_label("pipeline_failed") == "Failure audited"
    assert UI.audit_status_label("unrecognized") == "Unavailable"
