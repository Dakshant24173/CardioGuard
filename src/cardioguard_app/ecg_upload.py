"""Controlled upload bridge. Legacy model execution stays in a fixed subprocess."""
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import subprocess
import threading
from uuid import uuid4

import numpy as np

from cardioguard.ecg_evidence import IMPLEMENTATION_HASHES, validate_ecg_evidence
from cardioguard.evidence_adapter import adapt_saved_inference
from cardioguard.preprocessing import validate_ecg
from .upload_protocol import HEADER_LIMIT, SIGNAL_BYTES, LEADS, VERSION, UploadRejected, canonical_hash, digest, scope_document, validate_pair, validate_request

ROOT = Path(__file__).resolve().parents[2]
WORKER = ROOT / "scripts/run_uploaded_ecg_worker.py"
INTERPRETER = ROOT / ".runtime/exp0/python/python.exe"
JOB_ROOT = ROOT / ".tmp/phase63-jobs"
TIMEOUT_SECONDS = 120
OUTPUT_LIMIT = 2_000_000


def _read_json(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > OUTPUT_LIMIT:
        raise UploadRejected("malformed_worker_output")
    try:
        return json.loads(path.read_bytes())
    except Exception:
        raise UploadRejected("malformed_worker_output") from None


def _preflight():
    if not INTERPRETER.is_file():
        raise UploadRejected("legacy_runtime_unavailable")
    bundle = json.loads((ROOT / "configs/exp0/selected_bundle.json").read_bytes())
    if any(not (ROOT / item["path"]).is_file() for item in bundle["files"].values()):
        raise UploadRejected("model_artifacts_unavailable")
    for reference, expected in IMPLEMENTATION_HASHES.items():
        if digest((ROOT / reference).read_bytes()) != expected:
            raise UploadRejected("implementation_provenance_mismatch")
    return bundle


def _check_response(response, request):
    base = {"protocol_version", "job_id", "action", "status", "request_sha256", "source", "worker_sha256", "input", "model_execution"}
    extras = {"preview"} if request["action"] == "inspect" else {"inference_report_sha256"}
    if type(response) is not dict or set(response) != base | extras:
        raise UploadRejected("malformed_worker_output")
    for key in ("protocol_version", "job_id", "action", "source", "worker_sha256"):
        if response[key] != request[key]:
            raise UploadRejected("worker_provenance_mismatch")
    if response["status"] != "passed" or response["request_sha256"] != canonical_hash(request) or response["model_execution"] is not (request["action"] == "infer"):
        raise UploadRejected("worker_provenance_mismatch")


def run_job(upload, action, confirmation=None):
    """Unique temporary files, bounded subprocess and deterministic source/output checks."""
    source = validate_pair(upload.header_name, upload.header_bytes, upload.signal_name, upload.signal_bytes)
    bundle = _preflight() if action == "infer" else None
    if not INTERPRETER.is_file():
        raise UploadRejected("legacy_runtime_unavailable")
    scope, _ = scope_document()
    metadata = (ROOT / scope["metadata_reference"]).read_bytes()
    if digest(metadata) != source["metadata_sha256"]:
        raise UploadRejected("metadata_provenance_mismatch")
    JOB_ROOT.mkdir(parents=True, exist_ok=True)
    # All names are server-generated. Input filenames/paths are validated and never commands.
    destination = JOB_ROOT.resolve() / uuid4().hex
    if ROOT.resolve() not in destination.parents or destination.parent != JOB_ROOT.resolve():
        raise UploadRejected("unsafe_worker_path")
    destination.mkdir()
    try:
        if destination.resolve().parent != JOB_ROOT.resolve():
            raise UploadRejected("unsafe_worker_path")
        source_path = destination / "data" / source["record_path"]
        source_path.parent.mkdir(parents=True)
        for path, data in [(source_path.with_suffix(".hea"), upload.header_bytes), (source_path.with_suffix(".dat"), upload.signal_bytes), (destination / "data/ptbxl_database.csv", metadata)]:
            with path.open("xb") as stream:
                stream.write(data)
        request = dict(protocol_version=VERSION, job_id=destination.name, action=action, source=source,
                       worker_sha256=digest(WORKER.read_bytes()), confirmation=confirmation)
        validate_request(request)
        with (destination / "request.json").open("x", encoding="utf-8") as stream:
            json.dump(request, stream, sort_keys=True, allow_nan=False)
        environment = os.environ.copy()
        environment.update(TEMP=str(destination), TMP=str(destination), MPLCONFIGDIR=str(destination / "matplotlib"), MPLBACKEND="Agg")
        try:
            process = subprocess.run([str(INTERPRETER), "-B", str(WORKER), str(destination)], cwd=str(ROOT),
                env=environment, shell=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            raise UploadRejected("worker_timeout") from None
        except OSError:
            raise UploadRejected("worker_start_failed") from None
        if process.returncode != 0 and not (destination / "response.json").is_file():
            raise UploadRejected("worker_failed")
        response = _read_json(destination / "response.json")
        if type(response) is not dict:
            raise UploadRejected("malformed_worker_output")
        if process.returncode != 0:
            safe_codes = ("worker_failed", "model_artifacts_unavailable", "worker_provenance_mismatch", "invalid_worker_request")
            raise UploadRejected(response.get("code") if response.get("code") in safe_codes else "worker_failed")
        _check_response(response, request)
        if action == "inspect":
            try:
                preview = response["preview"]
                if type(preview) is not list or len(preview) != 1000 or any(type(row) is not list or len(row) != 12 for row in preview):
                    raise ValueError("Invalid preview dimensions")
                if any(type(value) not in (int, float) for row in preview for value in row):
                    raise ValueError("Preview requires JSON numbers; no string/bool coercion")
                signal = np.asarray(response["preview"], dtype=np.float64)
                info = validate_ecg(signal, response["input"]["sampling_frequency"], response["input"]["lead_names"], response["input"]["units"])
                if info != response["input"]:
                    raise ValueError("Different decoded metadata")
            except Exception:
                raise UploadRejected("invalid_canonical_signal") from None
            return dict(source=source, input=info, preview=signal, request_sha256=canonical_hash(request),
                        worker_sha256=request["worker_sha256"], model_execution=False)
        report_path = destination / "inference_report.json"
        if not report_path.is_file() or report_path.stat().st_size > OUTPUT_LIMIT:
            raise UploadRejected("malformed_worker_output")
        raw_report = report_path.read_bytes()
        evidence, receipt = adapt_fresh_result(raw_report, response, request, bundle)
        return dict(evidence=evidence, receipt=receipt, report_bytes=raw_report, request=request, response=response)
    finally:
        # The resolved, newly generated exact child was checked above; no caller path is deleted.
        import shutil
        if destination.is_dir() and destination.resolve().parent == JOB_ROOT.resolve():
            shutil.rmtree(destination)


def adapt_fresh_result(raw_report, response, request, bundle):
    """Reuse the original adapter; add truthful fresh-run context without changing evidence rules."""
    _check_response(response, request)
    if digest(raw_report) != response["inference_report_sha256"]:
        raise UploadRejected("worker_provenance_mismatch")
    source = request["source"]
    try:
        report = json.loads(raw_report)
        expected_files = {f["filename"]: f["sha256"] for f in source["input_files"].values()}
        if (report["input_sha256"] != expected_files or report["record_path"] != source["record_path"] or report["record_id"] != source["ecg_id"]
                or report["metadata_sha256"] != source["metadata_sha256"] or report["input"] != response["input"]
                or report["reproducibility"]["consistent"] is not True or report["source_path_parity"]["passed"] is not True):
            raise ValueError("Fresh inference source mismatch")
        reference = "session://" + request["job_id"] + "/inference_report.json"
        evidence = adapt_saved_inference(raw_report, reference=reference, expected_sha256=digest(raw_report), bundle=bundle,
            implementation=[dict(path=p, sha256=h) for p, h in IMPLEMENTATION_HASHES.items()]).model_dump(mode="json")
        evidence["input_validation"]["basis"] = "Fresh Phase 6.3 checks by the unchanged Phase 2.3 runner on an uploaded checksum-matched original PTB-XL record; not a clinical quality assessment"
        evidence["limitations"].append("fresh_execution_on_verified_ptbxl_upload_only")
        validate_ecg_evidence(evidence)
    except Exception:
        raise UploadRejected("evidence_contract_rejected") from None
    receipt = dict(protocol_version=VERSION, source=source, uploaded_source_sha256=canonical_hash(source["input_files"]),
        request_sha256=canonical_hash(request), worker_sha256=request["worker_sha256"],
        report_reference=reference, report_sha256=digest(raw_report), evidence_sha256=canonical_hash(evidence),
        model_execution=True, saved_result_origin="fresh_worker_execution_not_archived_prediction_reuse",
        input_confirmation=request["confirmation"], source_identity="matches_original_historical_waveform_bytes_not_patient_authentication",
        input_format="original_ptbxl_wfdb16_pair", signal_quality="unassessed")
    return evidence, receipt


def validate_fresh_inference(result):
    """Revalidate retained worker objects before report pairing and publication."""
    try:
        validate_request(result["request"])
        if result["request"]["worker_sha256"] != digest(WORKER.read_bytes()):
            raise ValueError("Worker implementation changed")
        evidence, receipt = adapt_fresh_result(result["report_bytes"], result["response"], result["request"], _preflight())
        if result["evidence"] != evidence or result["receipt"] != receipt:
            raise ValueError("Retained inference result changed")
        return evidence
    except Exception:
        raise UploadRejected("evidence_contract_rejected") from None


@dataclass
class ECGUpload:
    header_name: str = ""
    header_bytes: bytes = b""
    signal_name: str = ""
    signal_bytes: bytes = b""
    fingerprint: str | None = None
    status: str = "no_file_uploaded"
    validation: dict | None = None
    confirmation: dict | None = None
    inference: dict | None = None
    attempted: bool = False
    error_code: str | None = None
    lock: object = field(default_factory=threading.Lock, repr=False, compare=False)


def select_upload(upload, header_name, header_bytes, signal_name, signal_bytes):
    fingerprint = canonical_hash(dict(header_name=header_name, header_sha256=digest(header_bytes), signal_name=signal_name, signal_sha256=digest(signal_bytes)))
    if fingerprint == upload.fingerprint:
        return False
    with upload.lock:
        upload.header_name, upload.header_bytes = header_name, header_bytes
        upload.signal_name, upload.signal_bytes = signal_name, signal_bytes
        upload.fingerprint = fingerprint
        upload.validation = upload.confirmation = upload.inference = None
        upload.error_code = None
        upload.attempted = False
        upload.status = "upload_selected" if header_bytes and signal_bytes else "no_file_uploaded"
    return True


def inspect_upload(upload):
    expected_fingerprint = upload.fingerprint
    snapshot = ECGUpload(upload.header_name, upload.header_bytes, upload.signal_name, upload.signal_bytes, expected_fingerprint)
    upload.validation = upload.confirmation = upload.inference = None
    upload.error_code = None
    try:
        result = run_job(snapshot, "inspect")
        if upload.fingerprint == expected_fingerprint:
            upload.validation = result
            upload.status = "ecg_validated"
    except UploadRejected as exc:
        if upload.fingerprint == expected_fingerprint:
            upload.error_code = exc.code
            upload.status = "upload_rejected" if exc.code in ("unsupported_format", "oversized_upload", "source_identity_not_in_verified_scope") else "ecg_validation_failed"
    except Exception:
        if upload.fingerprint == expected_fingerprint:
            upload.error_code = "ecg_validation_failed"
            upload.status = "ecg_validation_failed"


def confirm_ecg(upload, confirmed):
    upload.confirmation = None
    if upload.validation is not None and confirmed is True:
        upload.confirmation = dict(confirmed=True, source_sha256=canonical_hash(upload.validation["source"]),
            declaration="Caller confirmed this exact checksum-matched ECG and its metadata for fresh engineering inference")


def infer_upload(upload):
    with upload.lock:
        if upload.attempted or upload.confirmation is None or upload.validation is None:
            return False
        upload.attempted = True
        upload.status = "inference_running"
        upload.inference = None
        upload.error_code = None
        fingerprint = upload.fingerprint
        snapshot = ECGUpload(upload.header_name, upload.header_bytes, upload.signal_name, upload.signal_bytes, fingerprint)
        confirmation = dict(upload.confirmation)
    try:
        result = run_job(snapshot, "infer", confirmation)
        with upload.lock:
            if upload.fingerprint == fingerprint:
                upload.inference = result
                upload.status = "inference_completed"
    except UploadRejected as exc:
        if upload.fingerprint == fingerprint:
            upload.error_code = exc.code
            upload.status = "evidence_validation_failed" if exc.code in ("evidence_contract_rejected", "worker_provenance_mismatch") else "inference_failed"
    except Exception:
        if upload.fingerprint == fingerprint:
            upload.error_code = "worker_failed"
            upload.status = "inference_failed"
    return True
