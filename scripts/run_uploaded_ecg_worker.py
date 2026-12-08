"""Fixed isolated legacy worker for hash-matched original PTB-XL WFDB inputs only.

No generic metadata, model, preprocessing or evidence implementation is introduced.
"""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from cardioguard_app.upload_protocol import VERSION, UploadRejected, canonical_hash, digest, scope_document, validate_pair, validate_request


def execute(job):
    if (job / "request.json").stat().st_size > 8192:
        raise UploadRejected("invalid_worker_request")
    request = json.loads((job / "request.json").read_text(encoding="utf-8"))
    source = validate_request(request)
    if request["job_id"] != job.name or digest(Path(__file__).read_bytes()) != request["worker_sha256"]:
        raise UploadRejected("worker_provenance_mismatch")
    record = job / "data" / source["record_path"]
    data_paths = [record.with_suffix(".hea"), record.with_suffix(".dat")]
    for path in data_paths:
        if path.is_symlink() or path.resolve().parent != record.parent.resolve():
            raise UploadRejected("unsafe_worker_path")
    actual = validate_pair(data_paths[0].name, data_paths[0].read_bytes(), data_paths[1].name, data_paths[1].read_bytes())
    if actual != source:
        raise UploadRejected("worker_provenance_mismatch")
    if digest((job / "data/ptbxl_database.csv").read_bytes()) != source["metadata_sha256"]:
        raise UploadRejected("worker_provenance_mismatch")
    os.environ["MPLCONFIGDIR"] = str(job / "matplotlib")
    os.environ["MPLBACKEND"] = "Agg"
    import numpy as np
    import wfdb
    from cardioguard.preprocessing import validate_ecg
    signal, header = wfdb.rdsamp(str(record))
    info = validate_ecg(signal, header["fs"], header["sig_name"], header["units"])
    response = dict(protocol_version=VERSION, job_id=request["job_id"], action=request["action"], status="passed",
                    request_sha256=canonical_hash(request), source=source, worker_sha256=request["worker_sha256"], input=info,
                    model_execution=False)
    if request["action"] == "inspect":
        response["preview"] = signal.astype(np.float64).tolist()
    else:
        # Invoke the original complete runner, including its original loading, crop,
        # repeat and source-witness checks; never rewrite or fabricate its metadata.
        from run_single_record_inference import execute as original_execute
        report = original_execute(str(job / "data"), source["record_path"])
        report_data = json.dumps(report, sort_keys=True, indent=2, allow_nan=False).encode("utf-8")
        with (job / "inference_report.json").open("xb") as stream:
            stream.write(report_data)
        response.update(model_execution=True, inference_report_sha256=digest(report_data))
    return response


def main():
    if Path(sys.executable).resolve() != (ROOT / ".runtime/exp0/python/python.exe").resolve() or len(sys.argv) != 2:
        return 2
    job = Path(sys.argv[1]).resolve()
    job_root = (ROOT / ".tmp/phase63-jobs").resolve()
    if job.parent != job_root or len(job.name) != 32 or not job.is_dir():
        return 2
    try:
        response = execute(job)
        code = 0
    except Exception as exc:
        category = exc.code if isinstance(exc, UploadRejected) else "model_artifacts_unavailable" if isinstance(exc, FileNotFoundError) else "worker_failed"
        response = dict(protocol_version=VERSION, status="failed", code=category)
        code = 1
    with (job / "response.json").open("x", encoding="utf-8") as stream:
        json.dump(response, stream, sort_keys=True, allow_nan=False)
    return code


if __name__ == "__main__":
    sys.exit(main())
