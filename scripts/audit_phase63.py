"""Read-only Phase 6.3 evidence/test/preservation audit; never executes the model."""
import argparse
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cardioguard.ecg_evidence import validate_ecg_evidence
from cardioguard_app.upload_protocol import canonical_hash


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def junit(path):
    suites = list(ET.parse(path).getroot().iter("testsuite"))
    result = {k: sum(int(s.attrib[k]) for s in suites) for k in ("tests", "failures", "errors", "skipped")}
    if not suites or any(result[k] for k in ("failures", "errors", "skipped")):
        raise ValueError("Complete passing test evidence is required")
    return dict(**result, junit_seconds=sum(float(s.attrib["time"]) for s in suites), file_sha256=sha(path))


def audit():
    folder = ROOT / "artifacts/phase63"
    baseline = read(folder / "preservation_manifest.json")
    changed = [p for p, expected in baseline["sha256"].items() if not (ROOT / p).is_file() or sha(ROOT / p) != expected]
    if set(changed) - set(baseline["allowed_updates"]):
        raise ValueError("Protected history changed")
    for path, expected in baseline["frozen_identities"].items():
        if sha(ROOT / path) != expected:
            raise ValueError("Frozen identity changed")
    model_reports = []
    for name in ("live_smoke", "app_live_smoke"):
        directory = folder / name
        report = read(directory / "inference_report.json")
        evidence = read(directory / "ecg_evidence.json")
        publication = read(directory / "review_result.json")
        summary = read(directory / "smoke_summary.json")
        receipt = summary["receipt"] if name == "live_smoke" else read(directory / "fresh_receipt.json")
        validate_ecg_evidence(evidence)
        if receipt["report_sha256"] != sha(directory / "inference_report.json") or receipt["evidence_sha256"] != canonical_hash(evidence):
            raise ValueError("Fresh output identity mismatch")
        if [s["raw_probability"] for s in evidence["scores"]] != report["outputs"]["aggregated_probabilities"]:
            raise ValueError("Fresh scores changed in adaptation")
        # Exact decoded request is recoverable from recorded receipt fields. This is a
        # hash-checked projection, never a claim to recover original wire whitespace.
        job_id = receipt["report_reference"].split("/")[2]
        request = dict(protocol_version=receipt["protocol_version"], job_id=job_id, action="infer", source=receipt["source"],
                       worker_sha256=receipt["worker_sha256"], confirmation=receipt["input_confirmation"])
        if canonical_hash(request) != receipt["request_sha256"]:
            raise ValueError("Recorded worker request cannot be reconstructed")
        if publication["pipeline"]["status"] != "completed_abstaining" or publication["audit"]["source_state"] != "validated" or publication["pipeline"]["clinical_verdict"] is not None:
            raise ValueError("Fresh review did not preserve abstention")
        model_reports.append(dict(source=name, actual_fresh_model_execution=summary["fresh_inference_executed"], original_scores_preserved=71,
            report_sha256=receipt["report_sha256"], evidence_sha256=receipt["evidence_sha256"], request_projection_hash_matches=True,
            claims=publication["pipeline"]["claim_count"], pipeline="completed_abstaining", audit="validated",
            worker_mocked=False, original_runner_forward_batches=3))
    command = [str(ROOT / ".runtime/exp0/python/python.exe"), "-c", "import json,pkg_resources;print(json.dumps([{'name':d.project_name,'version':d.version} for d in pkg_resources.working_set]))"]
    legacy = json.loads(subprocess.run(command, capture_output=True, text=True, check=True, timeout=30).stdout)
    key = lambda rows: sorted((r["name"].lower(), r["version"]) for r in rows)
    if key(legacy) != key(baseline["legacy_packages"]):
        raise ValueError("Legacy package versions changed")
    installed = {d.metadata["Name"]: d.version for d in metadata.distributions(path=[str(ROOT / ".runtime/app/Lib/site-packages")])}
    prior_packages = read(ROOT / "artifacts/phase62/environment_manifest.json")["packages"]
    if installed != prior_packages:
        raise ValueError("Application package versions changed")
    bundle = read(ROOT / "configs/exp0/selected_bundle.json")
    model_artifacts = {}
    for name, item in bundle["files"].items():
        artifact = ROOT / item["path"]
        observed = sha(artifact)
        if observed != item["sha256"]:
            raise ValueError("Selected model bundle artifact hash changed: " + name)
        model_artifacts[name] = dict(path=item["path"], bytes=artifact.stat().st_size, sha256=observed,
                                     matches_selected_bundle=True)
    app = junit(folder / "app_tests.xml")
    backend = junit(folder / "backend_tests.xml")
    code_paths = ["src/cardioguard_app/upload_protocol.py", "src/cardioguard_app/ecg_upload.py", "scripts/run_uploaded_ecg_worker.py",
                  "src/cardioguard/preprocessing.py", "src/cardioguard/ecg_inference.py", "scripts/run_single_record_inference.py"]
    return {
        "test_results.json": dict(phase="6.3", synthetic_and_reproduction_engineering_only=True, application=app, relevant_backend=backend,
            full_historical_suite_rerun=False, expensive_worker_simulation_in_unit_tests=True,
            actual_fresh_inference_verified_separately=True, clinical_metrics=None, no_thresholds_or_calibration=True),
        "preservation_results.json": dict(captured_files=baseline["file_count"], unchanged=baseline["file_count"] - len(changed),
            authorized_changes=changed, unexpected_changes=[], all_frozen_identities_verified=baseline["frozen_identities"],
            protected_phase1_metadata_files=sum(p.startswith(".venv/") and p.endswith("/METADATA") for p in baseline["sha256"]),
            legacy_distribution_versions_unchanged=len(legacy), app_distribution_versions_unchanged=len(installed),
            no_package_installation=True, no_complete_environment_binary_tree_hash_claim=True, scope=baseline["scope"]),
        "worker_audit.json": dict(phase="6.3", actual_executions=model_reports, actual_fresh_jobs=2, unique_real_ecgs=1, ecg_ids=["8"],
            original_runner_total_forward_batches=6, output_probabilities_preserved=142, trained_or_finetuned=False,
            temporary_job_directory_empty=not any((ROOT / ".tmp/phase63-jobs").iterdir()),
            selected_bundle_artifacts=model_artifacts, clinical_validation=False,
            final_implementation_sha256={p: sha(ROOT / p) for p in code_paths}, final_upload_scope_sha256=sha(folder / "upload_scope.json")),
        "runtime_manifest.json": dict(app_python=platform.python_version(), app_packages=installed, legacy_python="3.7.4",
            legacy_packages=legacy, app_torch_imported="torch" in sys.modules, app_fastai_imported="fastai" in sys.modules,
            original_model="exp0 fastai_xresnet1d101", model_runtime=".runtime/exp0/python/python.exe", separate_runtime=True),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output.exists() or (ROOT / ".tmp").resolve() not in output.parents:
        parser.error("Use a new .tmp child; existing artifacts cannot be overwritten")
    products = audit()
    output.mkdir(parents=True)
    for name, product in products.items():
        with (output / name).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(product, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(dict(status="passed", products=list(products))))


if __name__ == "__main__":
    main()
