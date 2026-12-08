"""Bounded WFDB upload protocol, stdlib-only and compatible with Python 3.7.

No inference/evidence rules are implemented here. Generic records are rejected.
"""
import hashlib
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
SCOPE = ROOT / "artifacts/phase63/upload_scope.json"
VERSION = "phase63-upload-1.0"
LEADS = ("I", "II", "III", "AVR", "AVL", "AVF", "V1", "V2", "V3", "V4", "V5", "V6")
HEADER_LIMIT = 4096
SIGNAL_BYTES = 24000


class UploadRejected(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical_hash(value):
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("utf-8"))


def scope_document():
    data = SCOPE.read_bytes()
    scope = json.loads(data)
    if scope["protocol_version"] != VERSION or scope["generic_ecg_supported"] is not False:
        raise UploadRejected("scope_invalid")
    return scope, digest(data)


def validate_pair(header_name, header_bytes, signal_name, signal_bytes):
    """Content/header validation precedes allowlist lookup. Never follows header paths."""
    if not isinstance(header_name, str) or not isinstance(signal_name, str):
        raise UploadRejected("unsupported_format")
    if not re.fullmatch(r"[0-9]{5}_lr\.hea", header_name) or not re.fullmatch(r"[0-9]{5}_lr\.dat", signal_name):
        raise UploadRejected("unsupported_format")
    if type(header_bytes) is not bytes or type(signal_bytes) is not bytes:
        raise UploadRejected("invalid_bytes")
    if len(header_bytes) > HEADER_LIMIT or len(signal_bytes) > SIGNAL_BYTES:
        raise UploadRejected("oversized_upload")
    if not header_bytes or len(signal_bytes) != SIGNAL_BYTES:
        raise UploadRejected("invalid_dimensions")
    try:
        lines = header_bytes.decode("ascii").splitlines()
        fields = lines[0].split()
        if len(lines) != 13 or len(fields) != 4 or fields[0] + ".hea" != header_name or fields[0] + ".dat" != signal_name:
            raise UploadRejected("invalid_header")
        if fields[1:] != ["12", "100", "1000"]:
            raise UploadRejected("unsupported_dimensions_or_frequency")
        for index, line in enumerate(lines[1:]):
            values = line.split()
            if len(values) != 9 or values[0] != signal_name or values[1] != "16":
                raise UploadRejected("unsupported_wfdb_format_or_reference")
            gain = re.fullmatch(r"([0-9.]+)\((-?[0-9]+)\)/mV", values[2])
            if gain is None or not math.isfinite(float(gain.group(1))) or float(gain.group(1)) <= 0:
                raise UploadRejected("unsupported_units_or_gain")
            if values[-1] != LEADS[index]:
                raise UploadRejected("unsupported_lead_order")
    except UploadRejected:
        raise
    except Exception:
        raise UploadRejected("invalid_header") from None
    scope, scope_hash = scope_document()
    files = {"hea": dict(filename=header_name, sha256=digest(header_bytes), bytes=len(header_bytes)),
             "dat": dict(filename=signal_name, sha256=digest(signal_bytes), bytes=len(signal_bytes))}
    matches = [row for row in scope["records"] if row["files"] == files]
    if len(matches) != 1:
        raise UploadRejected("source_identity_not_in_verified_scope")
    row = matches[0]
    return dict(protocol_version=VERSION, scope_sha256=scope_hash, record_path=row["record_path"], ecg_id=row["ecg_id"],
                input_files=files, metadata_sha256=scope["metadata_sha256"])


def validate_request(request):
    required = {"protocol_version", "job_id", "action", "source", "worker_sha256", "confirmation"}
    if type(request) is not dict or set(request) != required or request["protocol_version"] != VERSION:
        raise UploadRejected("invalid_worker_request")
    if not isinstance(request["job_id"], str) or not re.fullmatch(r"[0-9a-f]{32}", request["job_id"]):
        raise UploadRejected("invalid_worker_request")
    if type(request["source"]) is not dict or type(request["worker_sha256"]) is not str or request["action"] not in ("inspect", "infer") or not re.fullmatch(r"[0-9a-f]{64}", request["worker_sha256"]):
        raise UploadRejected("invalid_worker_request")
    if request["action"] == "infer":
        expected = dict(confirmed=True, source_sha256=canonical_hash(request["source"]),
                        declaration="Caller confirmed this exact checksum-matched ECG and its metadata for fresh engineering inference")
        if request["confirmation"] != expected:
            raise UploadRejected("inference_confirmation_required")
    elif request["confirmation"] is not None:
        raise UploadRejected("invalid_worker_request")
    scope, scope_hash = scope_document()
    row = next((r for r in scope["records"] if r["record_path"] == request["source"].get("record_path")), None)
    if row is None:
        raise UploadRejected("source_identity_not_in_verified_scope")
    expected_source = dict(protocol_version=VERSION, scope_sha256=scope_hash, record_path=row["record_path"], ecg_id=row["ecg_id"],
                           input_files=row["files"], metadata_sha256=scope["metadata_sha256"])
    if request["source"] != expected_source:
        raise UploadRejected("worker_provenance_mismatch")
    return expected_source
