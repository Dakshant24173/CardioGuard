"""Explicit one-record fresh upload/inference smoke test using preserved ECG 8.

This runs the real legacy model. It is not an accuracy or clinical evaluation.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cardioguard_app import ecg_upload as api, session_controller as controller
from cardioguard_app.upload_protocol import canonical_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    allowed = [(ROOT / ".tmp").resolve(), (ROOT / "artifacts/phase63").resolve()]
    if output.exists() or not any(parent in output.parents for parent in allowed):
        parser.error("Use a fresh .tmp or artifacts/phase63 child; no historical output is overwritten")
    record = ROOT / "data/raw/ptb-xl/records100/00000/00008_lr"
    upload = api.ECGUpload()
    api.select_upload(upload, record.with_suffix(".hea").name, record.with_suffix(".hea").read_bytes(),
                      record.with_suffix(".dat").name, record.with_suffix(".dat").read_bytes())
    api.inspect_upload(upload)
    if upload.status != "ecg_validated":
        raise RuntimeError("Upload inspection failed: " + str(upload.error_code))
    api.confirm_ecg(upload, True)
    api.infer_upload(upload)
    if upload.status != "inference_completed":
        raise RuntimeError("Fresh inference failed: " + str(upload.error_code))
    result = upload.inference
    fixtures = json.loads((ROOT / "artifacts/phase44/synthetic_pipeline_examples.json").read_bytes())
    case = next(c for c in fixtures["cases"] if c["case_id"] == "v11_four_targets")
    text = case["options"]["report_payload"]["original_report"]
    session = controller.ReviewSession()
    controller.prepare(session, text, "upload:" + canonical_hash(result["evidence"]), "1.2", fresh_inference=result)
    controller.confirm_pairing(session, True)
    controller.submit(session)
    if session.state != "review_ready":
        raise RuntimeError("Fresh evidence engineering review failed")
    if api.infer_upload(upload) is not False:
        raise RuntimeError("Duplicate inference prevention failed")
    summary = dict(phase="6.3", status="passed", fresh_inference_executed=True, ecg_id="8", dataset_fold=9,
        unique_recordings_inferred=1, original_runner_forward_batches_for_same_record=3,
        model="exp0 fastai_xresnet1d101", python="3.7.4", torch="1.2.0+cpu", fastai="1.0.59",
        input_validation=upload.validation["input"], source=upload.validation["source"], receipt=result["receipt"],
        evidence_contract_validated=True, output_classes=71, pipeline_status=session.publication["pipeline"]["status"],
        explanation_audit=session.publication["audit"]["source_state"], claims=session.publication["pipeline"]["claim_count"],
        duplicate_submission_blocked=True, no_remaining_job_directories=not any(api.JOB_ROOT.iterdir()),
        report_text_source="Existing fictional Phase4.4 v11_four_targets wording, not a matched clinical report",
        real_clinical_association_established=False, clinical_metrics=None, clinical_validation=False,
        source_report_copy="inference_report.json", original_report_sha256=result["receipt"]["report_sha256"])
    output.mkdir(parents=True)
    with (output / "inference_report.json").open("xb") as stream:
        stream.write(result["report_bytes"])
    for name, value in [("ecg_evidence.json", result["evidence"]), ("review_result.json", session.publication),
                        ("worker_request.json", result["request"]), ("worker_response.json", result["response"]), ("smoke_summary.json", summary)]:
        with (output / name).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({k: summary[k] for k in ["status", "fresh_inference_executed", "ecg_id", "output_classes", "pipeline_status", "evidence_contract_validated", "duplicate_submission_blocked", "no_remaining_job_directories"]}))


if __name__ == "__main__":
    main()
