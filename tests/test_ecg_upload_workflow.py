"""Actual Streamlit upload controls; successful worker outputs replay the live smoke run.

No model is executed by these UI tests. Actual fresh execution is recorded separately.
"""
from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pytest

AppTest = pytest.importorskip("streamlit.testing.v1", reason="Use the separate application environment").AppTest
from cardioguard_app import ecg_upload as api, review_adapter
from cardioguard_app.upload_protocol import UploadRejected, validate_pair

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "data/raw/ptb-xl/records100/00000/00008_lr"
FOLDER = ROOT / "artifacts/phase63/live_smoke"


def fresh_result():
    return dict(evidence=json.loads((FOLDER / "ecg_evidence.json").read_bytes()),
        receipt=json.loads((FOLDER / "smoke_summary.json").read_bytes())["receipt"], report_bytes=(FOLDER / "inference_report.json").read_bytes(),
        request=json.loads((FOLDER / "worker_request.json").read_bytes()), response=json.loads((FOLDER / "worker_response.json").read_bytes()))


def simulate_job(upload, action, confirmation=None):
    source = validate_pair(upload.header_name, upload.header_bytes, upload.signal_name, upload.signal_bytes)
    if action == "inspect":
        return dict(source=source, input=fresh_result()["response"]["input"],
            preview=np.frombuffer(upload.signal_bytes, dtype="<i2").reshape(1000, 12).astype(np.float64) / 1000,
            worker_sha256=fresh_result()["request"]["worker_sha256"], model_execution=False)
    return fresh_result()


def start(monkeypatch):
    monkeypatch.setattr(api, "run_job", simulate_job)
    app = AppTest.from_file(str(ROOT / "app/streamlit_app.py"), default_timeout=30).run()
    app.button(key="start_review").click().run()
    app.radio(key="_source_kind").set_value("upload").run()
    assert not app.exception and len(app.file_uploader) == 2
    return app


def select(app):
    app.file_uploader[0].set_value(("00008_lr.hea", RECORD.with_suffix(".hea").read_bytes(), "text/plain")).run()
    app.file_uploader[1].set_value(("00008_lr.dat", RECORD.with_suffix(".dat").read_bytes(), "application/octet-stream")).run()
    assert not app.exception
    return app


def inferred(app):
    select(app)
    app.button(key="validate_upload").click().run()
    assert app.session_state["ecg_upload"].status == "ecg_validated" and not app.exception
    assert app.button(key="run_fresh_inference").disabled
    app.checkbox(key="_ecg_confirm").check().run()
    app.button(key="run_fresh_inference").click().run()
    assert app.session_state["ecg_upload"].status == "inference_completed" and not app.exception
    return app


def test_upload_preview_confirmation_and_source_bound_review(monkeypatch):
    app = inferred(start(monkeypatch))
    text = json.loads((FOLDER / "review_result.json").read_bytes())["original_request"]["report_payload"]["original_report"]
    app.text_area(key="_report_widget").set_value(text).run()
    app.button(key="prepare_sources").click().run()
    assert not app.exception and app.button(key="run_review").disabled
    app.checkbox(key="_pairing_checkbox").check().run()
    app.button(key="run_review").click().run()
    assert not app.exception and app.session_state["review_session"].state == "review_ready"
    p = app.session_state["review_session"].publication
    assert p["source_kind"] == "upload" and p["fresh_inference_receipt"]["model_execution"] is True
    assert p["pipeline"]["clinical_verdict"] is None
    app.run()
    assert app.session_state["review_session"].submission_count == 1


def test_no_upload_and_rejected_upload_never_show_report_or_infer(monkeypatch):
    app = start(monkeypatch)
    assert app.session_state["ecg_upload"].status == "no_file_uploaded"
    assert app.button(key="validate_upload").disabled
    select(app)
    app.file_uploader[0].set_value(("00008_lr.hea", b"bad", "text/plain")).run()
    app.button(key="validate_upload").click().run()
    assert not app.exception
    assert app.session_state["ecg_upload"].status in ("upload_rejected", "ecg_validation_failed")
    assert not app.text_area


def test_oversized_upload_is_rejected_before_retaining_its_bytes(monkeypatch):
    app = start(monkeypatch)
    app.file_uploader[0].set_value(("00008_lr.hea", b"x" * 4097, "text/plain")).run()
    assert not app.exception and app.session_state["ecg_upload"].status == "upload_rejected"
    assert app.session_state["ecg_upload"].header_bytes == b""
    assert app.session_state["ecg_upload"].error_code == "oversized_upload"


@pytest.mark.parametrize("code,expected", [("worker_timeout", "inference_failed"), ("evidence_contract_rejected", "evidence_validation_failed"), ("worker_provenance_mismatch", "evidence_validation_failed")])
def test_failed_inference_and_evidence_validation_never_publish_stale_data(monkeypatch, code, expected):
    app = select(start(monkeypatch))
    app.button(key="validate_upload").click().run()
    app.checkbox(key="_ecg_confirm").check().run()
    def fail(*args, **kwargs): raise UploadRejected(code)
    monkeypatch.setattr(api, "run_job", fail)
    app.button(key="run_fresh_inference").click().run()
    assert not app.exception
    assert app.session_state["ecg_upload"].status == expected
    assert app.session_state["ecg_upload"].inference is None
    assert app.session_state["review_session"].publication is None and not app.text_area


def test_replaced_ecg_and_reset_clear_inference_pairing_and_review(monkeypatch):
    app = inferred(start(monkeypatch))
    app.file_uploader[1].set_value(("00008_lr.dat", b"\x00" * 24000, "application/octet-stream")).run()
    assert app.session_state["ecg_upload"].inference is None
    assert app.session_state["review_session"].publication is None
    assert not app.text_area
    app.button(key="reset_session").click().run()
    assert app.session_state["ecg_upload"].header_bytes == b""
    assert app.session_state["ecg_upload"].signal_bytes == b""


def test_report_edits_preserve_inference_but_invalidate_pairing(monkeypatch):
    app = inferred(start(monkeypatch))
    text = json.loads((FOLDER / "review_result.json").read_bytes())["original_request"]["report_payload"]["original_report"]
    app.text_area(key="_report_widget").set_value(text).run()
    app.button(key="prepare_sources").click().run()
    app.checkbox(key="_pairing_checkbox").check().run()
    app.text_area(key="_report_widget").set_value(text + "\r\n").run()
    assert app.session_state["ecg_upload"].inference is not None
    assert app.session_state["review_session"].confirmation is None


def test_upload_survives_navigation_in_own_session_only(monkeypatch):
    first = inferred(start(monkeypatch))
    before = deepcopy(first.session_state["ecg_upload"].inference)
    first.radio(key="section").set_value("Processing").run()
    first.radio(key="section").set_value("ECG & report").run()
    assert first.session_state["ecg_upload"].inference == before and not first.exception
    second = start(monkeypatch)
    assert second.session_state["ecg_upload"].inference is None
    second.button(key="reset_session").click().run()
    first.run()
    assert first.session_state["ecg_upload"].inference is not None


def test_fresh_source_audit_failure_is_blocked_and_private(monkeypatch):
    app = inferred(start(monkeypatch))
    text = json.loads((FOLDER / "review_result.json").read_bytes())["original_request"]["report_payload"]["original_report"]
    app.text_area(key="_report_widget").set_value(text).run()
    app.button(key="prepare_sources").click().run()
    app.checkbox(key="_pairing_checkbox").check().run()
    def fail(*args, **kwargs): raise RuntimeError("private-source-sentinel")
    monkeypatch.setattr(review_adapter, "validate_pipeline_sources", fail)
    app.button(key="run_review").click().run()
    assert not app.exception and not app.metric
    assert app.session_state["review_session"].publication is None
    assert "private-source-sentinel" not in " ".join(m.value for m in app.markdown)
