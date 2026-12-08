"""Phase 6.3 engineering safeguards; worker simulations are not new model executions."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import io
import json
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace

import numpy as np
import pytest

from cardioguard.preprocessing import validate_ecg
from cardioguard_app import ecg_upload as api, session_controller as controller, review_adapter
from cardioguard_app.upload_protocol import UploadRejected, canonical_hash, digest, validate_pair, validate_request

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "data/raw/ptb-xl/records100/00000/00008_lr"
FOLDER = ROOT / "artifacts/phase63/live_smoke"


def fresh_fixture():
    """Replay actual separately recorded fresh worker objects; never execute a model here."""
    return dict(evidence=json.loads((FOLDER / "ecg_evidence.json").read_bytes()),
        receipt=json.loads((FOLDER / "smoke_summary.json").read_bytes())["receipt"],
        report_bytes=(FOLDER / "inference_report.json").read_bytes(),
        request=json.loads((FOLDER / "worker_request.json").read_bytes()), response=json.loads((FOLDER / "worker_response.json").read_bytes()))


def upload():
    state = api.ECGUpload()
    api.select_upload(state, "00008_lr.hea", RECORD.with_suffix(".hea").read_bytes(), "00008_lr.dat", RECORD.with_suffix(".dat").read_bytes())
    return state


def inspection(state):
    source = validate_pair(state.header_name, state.header_bytes, state.signal_name, state.signal_bytes)
    # Independent byte-level oracle for this preserved format16 / 1000(0)/mV fixture only.
    signal = np.frombuffer(state.signal_bytes, dtype="<i2").reshape(1000, 12).astype(np.float64) / 1000
    info = validate_ecg(signal, 100, api.LEADS, ["mV"] * 12)
    return dict(source=source, input=info, preview=signal, model_execution=False)


def mock_process(callback=None):
    def run(arguments, **kwargs):
        assert arguments[:3] == [str(api.INTERPRETER), "-B", str(api.WORKER)]
        assert kwargs["shell"] is False and kwargs["timeout"] == 120
        assert kwargs["stdout"] == kwargs["stderr"] == subprocess.DEVNULL
        job = Path(arguments[3])
        request = json.loads((job / "request.json").read_bytes())
        assert job.resolve().parent == api.JOB_ROOT.resolve()
        response = dict(protocol_version=request["protocol_version"], job_id=request["job_id"], action=request["action"], status="passed",
            request_sha256=canonical_hash(request), source=request["source"], worker_sha256=request["worker_sha256"],
            input=fresh_fixture()["response"]["input"], model_execution=request["action"] == "infer")
        if request["action"] == "inspect":
            response["preview"] = inspection(upload())["preview"].tolist()
        else:
            raw = fresh_fixture()["report_bytes"]
            (job / "inference_report.json").write_bytes(raw)
            response["inference_report_sha256"] = digest(raw)
        if callback:
            callback(job, request, response)
        (job / "response.json").write_text(json.dumps(response), encoding="utf-8")
        return SimpleNamespace(returncode=0)
    return run


def test_original_verified_pair_and_live_execution_evidence_exist():
    source = validate_pair(upload().header_name, upload().header_bytes, upload().signal_name, upload().signal_bytes)
    assert source["ecg_id"] == "8"
    recorded = json.loads((FOLDER / "smoke_summary.json").read_bytes())
    assert recorded["fresh_inference_executed"] and recorded["evidence_contract_validated"]
    assert recorded["pipeline_status"] == "completed_abstaining" and recorded["output_classes"] == 71
    assert api.validate_fresh_inference(fresh_fixture())["evidence_origin"] == "saved_inference"
    assert "torch" not in sys.modules and "fastai" not in sys.modules


@pytest.mark.parametrize("change", ["dimensions", "lead_count", "frequency", "lead_order", "units", "corrupt", "truncated", "external_reference", "changed_signal", "oversized_header", "oversized_signal"])
def test_bad_upload_content_and_metadata_rejected(change):
    state = upload()
    if change == "dimensions": state.header_bytes = state.header_bytes.replace(b"12 100 1000", b"12 100 999")
    if change == "lead_count": state.header_bytes = state.header_bytes.replace(b"12 100 1000", b"11 100 1000")
    if change == "frequency": state.header_bytes = state.header_bytes.replace(b"12 100 1000", b"12 500 1000")
    if change == "lead_order": state.header_bytes = state.header_bytes.replace(b"0 AVR\n", b"0 AVL\n")
    if change == "units": state.header_bytes = state.header_bytes.replace(b"/mV", b"/uV")
    if change == "corrupt": state.header_bytes = b"\xff\x00not-a-header"
    if change == "truncated": state.signal_bytes = state.signal_bytes[:-2]
    if change == "external_reference": state.header_bytes = state.header_bytes.replace(b"00008_lr.dat", b"../escape.dat")
    if change == "changed_signal": state.signal_bytes = b"\x00" * 24000
    if change == "oversized_header": state.header_bytes = b"x" * 4097
    if change == "oversized_signal": state.signal_bytes += b"\x00"
    with pytest.raises(UploadRejected): validate_pair(state.header_name, state.header_bytes, state.signal_name, state.signal_bytes)


@pytest.mark.parametrize("filename", ["ecg.npy", "ecg.npz", "ecg.csv", "ecg.pdf", "../00008_lr.hea", "C:\\00008_lr.hea", "https://example.test/00008_lr.hea"])
def test_unsupported_formats_and_paths_never_reach_a_deserializer(filename, monkeypatch):
    def unsafe(*args, **kwargs): raise AssertionError("NumPy loading is not allowed on this WFDB-only path")
    monkeypatch.setattr(np, "load", unsafe)
    data = io.BytesIO()
    np.save(data, np.array([{"unsafe": "object"}], dtype=object), allow_pickle=True)
    with pytest.raises(UploadRejected): validate_pair(filename, data.getvalue(), "00008_lr.dat", upload().signal_bytes)


@pytest.mark.parametrize("signal", [np.zeros((12, 1000)), np.zeros((999, 12)), np.zeros((1000, 12), dtype=np.int16), np.full((1000, 12), np.nan), np.full((1000, 12), np.inf), np.zeros((1000, 12), dtype=complex), np.zeros((1000, 12), dtype=object)])
def test_unchanged_canonical_signal_validation_rejects_invalid_values(signal):
    with pytest.raises(ValueError): validate_ecg(signal, 100, api.LEADS, ["mV"] * 12)


def test_original_canonical_physical_input_contract_is_preserved():
    result = inspection(upload())
    assert result["input"]["shape"] == [1000, 12]
    assert result["input"]["sampling_frequency"] == 100 and result["input"]["duration_seconds"] == 10
    assert result["input"]["lead_names"] == list(api.LEADS)


@pytest.mark.parametrize("role", ["header", "signal"])
def test_object_numpy_file_disguised_with_accepted_extension_is_rejected(role, monkeypatch):
    data = io.BytesIO()
    np.save(data, np.array([{"object_payload": "not ECG data"}], dtype=object), allow_pickle=True)
    def unsafe(*args, **kwargs): raise AssertionError("Untrusted objects must never be loaded")
    monkeypatch.setattr(np, "load", unsafe)
    state = upload()
    if role == "header": state.header_bytes = data.getvalue()
    else: state.signal_bytes = data.getvalue().ljust(24000, b"\x00")
    with pytest.raises(UploadRejected): validate_pair(state.header_name, state.header_bytes, state.signal_name, state.signal_bytes)


@pytest.mark.parametrize("field,value", [("action", "shell"), ("job_id", "../escape"), ("confirmation", None), ("protocol_version", "unverified"), ("worker_sha256", "bad")])
def test_invalid_worker_requests_rejected(field, value):
    request = fresh_fixture()["request"]
    request[field] = value
    with pytest.raises(UploadRejected): validate_request(request)


def test_valid_worker_request_is_exact_and_source_hash_bound():
    request = fresh_fixture()["request"]
    assert validate_request(request) == request["source"]
    request["source"]["metadata_sha256"] = "0" * 64
    with pytest.raises(UploadRejected): validate_request(request)


@pytest.mark.parametrize("action", ["inspect", "infer"])
def test_valid_isolated_job_simulation_has_bounded_args_and_cleans_files(action, monkeypatch):
    monkeypatch.setattr(api.subprocess, "run", mock_process())
    state = upload()
    confirmation = fresh_fixture()["request"]["confirmation"] if action == "infer" else None
    result = api.run_job(state, action, confirmation)
    assert result["model_execution"] is False if action == "inspect" else result["receipt"]["model_execution"] is True
    assert not any(api.JOB_ROOT.iterdir())


@pytest.mark.parametrize("failure", ["crash", "timeout", "bad_json", "oversized_response", "wrong_request_hash", "wrong_worker_hash", "string_preview", "boolean_preview"])
def test_worker_failure_or_malformed_output_never_publishes(failure, monkeypatch):
    if failure == "timeout":
        def run(*args, **kwargs): raise subprocess.TimeoutExpired("fixed-worker", 120)
    elif failure == "crash":
        def run(*args, **kwargs): return SimpleNamespace(returncode=7)
    elif failure in ("bad_json", "oversized_response"):
        def run(arguments, **kwargs):
            (Path(arguments[3]) / "response.json").write_bytes(b"{" if failure == "bad_json" else b"x" * (api.OUTPUT_LIMIT + 1))
            return SimpleNamespace(returncode=0)
    else:
        def alter(job, request, response):
            if failure in ("string_preview", "boolean_preview"):
                response["preview"][0][0] = "0.1" if failure == "string_preview" else True
            else:
                response["request_sha256" if failure == "wrong_request_hash" else "worker_sha256"] = "0" * 64
        run = mock_process(alter)
    monkeypatch.setattr(api.subprocess, "run", run)
    with pytest.raises(UploadRejected): api.run_job(upload(), "inspect")
    assert not any(api.JOB_ROOT.iterdir())


def test_missing_weights_blocks_before_starting_worker(monkeypatch):
    original = Path.is_file
    weights = ROOT / json.loads((ROOT / "configs/exp0/selected_bundle.json").read_bytes())["files"]["weights"]["path"]
    monkeypatch.setattr(Path, "is_file", lambda p: False if p == weights else original(p))
    with pytest.raises(UploadRejected, match="model_artifacts_unavailable"): api.run_job(upload(), "infer", fresh_fixture()["request"]["confirmation"])


def test_concurrent_jobs_have_disjoint_paths_and_receipts(monkeypatch):
    barrier = threading.Barrier(2)
    paths = []
    def inspect_job(job, request, response):
        paths.append(job)
        barrier.wait(timeout=10)
    monkeypatch.setattr(api.subprocess, "run", mock_process(inspect_job))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: api.run_job(upload(), "infer", fresh_fixture()["request"]["confirmation"]), range(2)))
    assert len(set(paths)) == 2
    assert results[0]["request"]["job_id"] != results[1]["request"]["job_id"]
    assert results[0]["receipt"]["report_reference"] != results[1]["receipt"]["report_reference"]
    assert not any(api.JOB_ROOT.iterdir())


@pytest.mark.parametrize("tamper", ["score", "source", "hash", "confirmation", "encoder_order"])
def test_fresh_evidence_or_provenance_tampering_rejected(tamper):
    result = fresh_fixture()
    if tamper == "score": result["evidence"]["approved_targets"][0]["raw_probability"] = 0.99
    if tamper == "source": result["request"]["source"]["ecg_id"] = "other"
    if tamper == "hash": result["response"]["inference_report_sha256"] = "0" * 64
    if tamper == "confirmation": result["request"]["confirmation"]["confirmed"] = False
    if tamper == "encoder_order":
        report = json.loads(result["report_bytes"])
        report["outputs"]["classes"].reverse()
        result["report_bytes"] = json.dumps(report).encode()
        result["response"]["inference_report_sha256"] = digest(result["report_bytes"])
    with pytest.raises(UploadRejected): api.validate_fresh_inference(result)


def test_explicit_confirmation_and_duplicate_inference_prevention(monkeypatch):
    state = upload()
    state.validation = inspection(state)
    calls = []
    def run(*args): calls.append(1); return fresh_fixture()
    monkeypatch.setattr(api, "run_job", run)
    assert not api.infer_upload(state)
    api.confirm_ecg(state, True)
    assert api.infer_upload(state) and not api.infer_upload(state)
    assert len(calls) == 1 and state.status == "inference_completed"


def test_failed_inference_clears_result_and_does_not_automatically_retry(monkeypatch):
    state = upload(); state.validation = inspection(state); api.confirm_ecg(state, True)
    def fail(*args): raise UploadRejected("worker_timeout")
    monkeypatch.setattr(api, "run_job", fail)
    api.infer_upload(state)
    assert state.inference is None and state.status == "inference_failed"
    assert not api.infer_upload(state)


def test_replacing_input_during_job_discards_stale_result(monkeypatch):
    state = upload(); state.validation = inspection(state); api.confirm_ecg(state, True)
    def run(*args):
        api.select_upload(state, state.header_name, state.header_bytes, state.signal_name, b"\x00" * 24000)
        return fresh_fixture()
    monkeypatch.setattr(api, "run_job", run)
    api.infer_upload(state)
    assert state.inference is state.confirmation is state.validation is None
    assert state.status == "upload_selected"


def test_fresh_result_report_pairing_and_original_source_audits():
    result = fresh_fixture()
    text = json.loads((ROOT / "artifacts/phase44/synthetic_pipeline_examples.json").read_bytes())["cases"][0]["options"]["report_payload"]["original_report"]
    session = controller.ReviewSession()
    controller.prepare(session, text, "upload:" + canonical_hash(result["evidence"]), "1.2", fresh_inference=result)
    assert not controller.submit(session)
    controller.confirm_pairing(session, True)
    controller.submit(session)
    assert session.state == "review_ready" and session.publication["source_kind"] == "upload"
    assert session.publication["fresh_inference_receipt"] == result["receipt"]
    assert session.publication["pipeline"]["clinical_verdict"] is None


def test_failed_fresh_source_audit_never_leaves_previous_publication(monkeypatch):
    result = fresh_fixture(); session = controller.ReviewSession()
    text = "\r\n" + json.loads((FOLDER / "review_result.json").read_bytes())["original_request"]["report_payload"]["original_report"]
    controller.prepare(session, text, "upload:" + canonical_hash(result["evidence"]), "1.2", fresh_inference=result)
    controller.confirm_pairing(session, True)
    def fail(*args, **kwargs): raise ValueError("private-source-sentinel")
    monkeypatch.setattr(review_adapter, "validate_pipeline_sources", fail)
    controller.submit(session)
    assert session.publication is None and session.state == "blocked"
    assert "private-source-sentinel" not in str(session.application_event)
