"""Explicit full Streamlit AppTest workflow with the REAL isolated worker, no mocks.

Uses existing ECG 8 plus existing fictional report wording; never clinical evaluation.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from streamlit.testing.v1 import AppTest
from cardioguard_app.upload_protocol import digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output.exists() or not any(parent in output.parents for parent in [(ROOT / ".tmp").resolve(), (ROOT / "artifacts/phase63").resolve()]):
        parser.error("Select a fresh .tmp or artifacts/phase63 child")
    app = AppTest.from_file(str(ROOT / "app/streamlit_app.py"), default_timeout=150).run()
    app.button(key="start_review").click().run()
    app.radio(key="_source_kind").set_value("upload").run()
    record = ROOT / "data/raw/ptb-xl/records100/00000/00008_lr"
    app.file_uploader[0].set_value(("00008_lr.hea", record.with_suffix(".hea").read_bytes(), "text/plain")).run()
    app.file_uploader[1].set_value(("00008_lr.dat", record.with_suffix(".dat").read_bytes(), "application/octet-stream")).run()
    app.button(key="validate_upload").click().run()
    if app.exception or app.session_state["ecg_upload"].status != "ecg_validated":
        raise RuntimeError("Actual app upload validation failed")
    if not app.button(key="run_fresh_inference").disabled:
        raise RuntimeError("Inference confirmation gate missing")
    app.checkbox(key="_ecg_confirm").check().run()
    app.button(key="run_fresh_inference").click().run(timeout=150)
    if app.exception or app.session_state["ecg_upload"].status != "inference_completed":
        raise RuntimeError("Actual app fresh inference failed")
    result = app.session_state["ecg_upload"].inference
    fixtures = json.loads((ROOT / "artifacts/phase44/synthetic_pipeline_examples.json").read_bytes())
    report = next(c for c in fixtures["cases"] if c["case_id"] == "v11_four_targets")["options"]["report_payload"]["original_report"]
    app.text_area(key="_report_widget").set_value(report).run()
    app.button(key="prepare_sources").click().run()
    if not app.button(key="run_review").disabled:
        raise RuntimeError("Report pairing confirmation gate missing")
    app.checkbox(key="_pairing_checkbox").check().run()
    app.button(key="run_review").click().run()
    if app.exception or app.session_state["review_session"].state != "review_ready":
        raise RuntimeError("Actual app audited review failed")
    publication = app.session_state["review_session"].publication
    app.run()
    if app.session_state["review_session"].submission_count != 1:
        raise RuntimeError("Duplicate submission on app rerun")
    summary = dict(phase="6.3", status="passed", actual_Streamlit_app_script=True, AppTest_simulated_browser_widgets=True,
        live_manual_browser_upload_claimed=False, worker_mocked=False, model_mocked=False, fresh_inference_executed=True,
        model="exp0 fastai_xresnet1d101", legacy_python="3.7.4", ecg_id="8", source=app.session_state["ecg_upload"].validation["source"],
        inference_confirmation_required=True, report_pairing_confirmation_required=True, inference_report_sha256=digest(result["report_bytes"]),
        evidence_sha256=result["receipt"]["evidence_sha256"], original_outputs=71, displayed_claims=publication["pipeline"]["claim_count"],
        pipeline_status=publication["pipeline"]["status"], explanation_audit=publication["audit"]["source_state"],
        clinical_verdict=publication["pipeline"]["clinical_verdict"], duplicate_submission_blocked=True,
        report_is_existing_fictional_wording=True, clinical_metrics=None)
    output.mkdir(parents=True)
    with (output / "inference_report.json").open("xb") as stream:
        stream.write(result["report_bytes"])
    for name, value in [("smoke_summary.json", summary), ("fresh_receipt.json", result["receipt"]),
                        ("ecg_evidence.json", result["evidence"]), ("review_result.json", publication)]:
        with (output / name).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
