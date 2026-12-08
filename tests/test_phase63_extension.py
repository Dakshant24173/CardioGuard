"""Phase 6.3 extension feasibility and upload-session regression checks.

These tests deliberately confirm that unverified generic ECGs stay blocked.
AppTest checks session state across reruns; it is not a browser transport test.
"""
import json
from pathlib import Path

import numpy as np
import pytest

AppTest = pytest.importorskip("streamlit.testing.v1", reason="Use the separate application environment").AppTest
from cardioguard.pipeline import run_pipeline
from cardioguard.preprocessing import validate_ecg
from cardioguard_app import ecg_upload as api
from cardioguard_app.upload_protocol import UploadRejected, validate_pair

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "data/raw/ptb-xl/records100/00000/00008_lr"


def test_generic_wfdb_and_array_inputs_remain_explicitly_rejected():
    scope = json.loads((ROOT / "artifacts/phase63/upload_scope.json").read_bytes())
    assert scope["generic_ecg_supported"] is False
    assert scope["canonical_array_upload_supported"] is False
    with pytest.raises(UploadRejected, match="unsupported_format"):
        validate_pair("external.hea", b"", "external.dat", b"")


def test_well_formed_but_unrecognized_wfdb_bytes_do_not_acquire_ptbxl_identity():
    hea = RECORD.with_suffix(".hea").read_bytes()
    dat = RECORD.with_suffix(".dat").read_bytes()
    altered = bytearray(dat)
    altered[0] ^= 1
    with pytest.raises(UploadRejected, match="source_identity_not_in_verified_scope"):
        validate_pair("00008_lr.hea", hea, "00008_lr.dat", bytes(altered))


@pytest.mark.parametrize(
    "sampling_frequency,leads,units",
    [
        (250, api.LEADS, ["mV"] * 12),
        (100, list(reversed(api.LEADS)), ["mV"] * 12),
        (100, api.LEADS, ["uV"] * 12),
    ],
)
def test_current_model_preprocessor_rejects_unverified_generic_metadata(sampling_frequency, leads, units):
    with pytest.raises(ValueError):
        validate_ecg(np.zeros((1000, 12), dtype=np.float64), sampling_frequency, leads, units)


def test_phase4_pipeline_rejects_a_separate_generic_contract_without_fallback():
    result = run_pipeline(
        report_mode="structured",
        evidence_payload={
            "contract_type": "cardioguard.generic_ecg_evidence",
            "schema_version": "1.0",
            "source_hashes": {"signal": "0" * 64},
            "clinical_verdict": None,
        },
    )
    stages = {stage.stage: stage for stage in result.stages}
    assert stages["evidence_validation"].status == "rejected"
    assert result.clinical_verdict is None


def test_partial_upload_survives_app_reruns_and_reset_clears_it():
    app = AppTest.from_file(str(ROOT / "app/streamlit_app.py"), default_timeout=30).run()
    app.button(key="start_review").click().run()
    app.radio(key="_source_kind").set_value("upload").run()
    app.file_uploader[0].set_value(("00008_lr.hea", RECORD.with_suffix(".hea").read_bytes(), "text/plain")).run()
    state = app.session_state["ecg_upload"]
    assert state.header_bytes and state.signal_bytes == b""
    assert app.button(key="validate_upload").disabled

    # Navigation and ordinary script reruns preserve the partial pair in its session.
    app.radio(key="section").set_value("Processing").run()
    app.radio(key="section").set_value("ECG & report").run()
    app.run()
    state = app.session_state["ecg_upload"]
    assert state.header_name == "00008_lr.hea" and state.header_bytes
    assert state.signal_bytes == b""
    assert app.button(key="validate_upload").disabled

    app.button(key="reset_session").click().run()
    state = app.session_state["ecg_upload"]
    assert state.header_bytes == b"" and state.signal_bytes == b""
    assert not app.exception
