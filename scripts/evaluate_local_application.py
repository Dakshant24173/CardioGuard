"""Reproduce Phase 6.2 application/session engineering checks using existing sources.

No server, model execution, waveform download, private report persistence or source writes.
"""
import argparse
from copy import deepcopy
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
from cardioguard_app import session_controller as c, review_adapter
from cardioguard_app.demo_loader import load_source, source_options


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def junit(path):
    suites = list(ET.parse(path).getroot().iter("testsuite"))
    counts = {key: sum(int(s.attrib[key]) for s in suites) for key in ("tests", "failures", "errors", "skipped")}
    if not suites or any(counts[key] for key in ("failures", "errors", "skipped")):
        raise ValueError("Passing, complete JUnit evidence is required")
    return dict(**counts, junit_suite_seconds=sum(float(s.attrib["time"]) for s in suites), sha256=sha(path))


def prepared(selection="demo-rhythm"):
    source = load_source(selection)
    # Only this synthetic evaluation pairs a saved score with an existing fictional report.
    text = source.suggested_report or load_source("demo-rhythm").suggested_report
    session = c.ReviewSession()
    c.prepare(session, text, selection, "1.2")
    c.confirm_pairing(session, True)
    return session


def evaluate(app_junit, backend_junit):
    results = []
    for kind in ("saved", "fictional"):
        for option in source_options(kind):
            session = prepared(option.selection_id)
            c.submit(session)
            if session.state != "review_ready":
                raise ValueError("Allowlisted engineering round trip failed")
            p = session.publication
            results.append(dict(selection_id=option.selection_id, kind=kind, processing=p["pipeline"]["status"],
                source_state=p["review"]["source_state"], claim_count=p["pipeline"]["claim_count"],
                explanation_count=p["audit"]["explanations"], unsafe_generated_wording_hits=p["audit"]["unsafe_generated_wording_hits"],
                clinical_verdict=p["pipeline"]["clinical_verdict"], automatic_clinical_comparisons=p["pipeline"]["automatic_clinical_comparisons"]))
    if len(results) != 7:
        raise ValueError("An approved source is unavailable; do not substitute another")
    session_checks = []

    def record(name, passed):
        session_checks.append(dict(check=name, passed=bool(passed)))

    first, second = prepared(), prepared("demo-history")
    c.submit(first)
    record("other_session_has_no_report_result_or_confirmation_alias", second.publication is None and first.prepared is not second.prepared and first.confirmation is not second.confirmation)
    c.submit(second)
    before = deepcopy(second.publication)
    record("analysis_ids_differ", first.analysis_id != second.analysis_id)
    c.reset(first)
    record("reset_removes_own_source_result_and_confirmation_references", first.prepared is first.publication is first.confirmation is None and first.current_fingerprint is None)
    record("reset_does_not_change_other_session", second.publication == before)
    count = second.submission_count
    record("identical_rerun_does_not_submit", not c.submit(second) and second.submission_count == count)
    for field in ("report", "selection", "schema"):
        session = prepared()
        c.submit(session)
        text = load_source("demo-rhythm").suggested_report
        c.synchronize(session, text + "\r\n" if field == "report" else text,
            "demo-history" if field == "selection" else "demo-rhythm", "1.1" if field == "schema" else "1.2")
        record(field + "_edit_clears_publication_pairing_and_preparation", session.publication is session.confirmation is session.prepared is None)
    session = prepared()
    c.confirm_pairing(session, False)
    record("missing_confirmation_blocks_submission", not c.submit(session) and session.publication is None)
    session = prepared()
    original = review_adapter.audit_review_sources
    try:
        def reject(*args, **kwargs):
            raise ValueError("synthetic-private-exception-sentinel")
        review_adapter.audit_review_sources = reject
        c.submit(session)
        record("failed_audit_publishes_no_partial_claims_or_scores", session.publication is None and session.state == "blocked")
        record("exception_message_not_exposed", "synthetic-private-exception-sentinel" not in str(session.application_event))
    finally:
        review_adapter.audit_review_sources = original
    if not all(row["passed"] for row in session_checks):
        raise ValueError("Session isolation audit failed")

    baseline = json.loads((ROOT / "artifacts/phase62/preservation_manifest.json").read_text())
    changes = [path for path, expected in baseline["sha256"].items() if not (ROOT / path).is_file() or sha(ROOT / path) != expected]
    if set(changes) - set(baseline["allowed_existing_document_updates"]):
        raise ValueError("Protected historical source changed")
    frozen = {path: sha(ROOT / path) for path in baseline["frozen_identities"]}
    if frozen != baseline["frozen_identities"]:
        raise ValueError("Frozen identity changed")
    command = [str(ROOT / ".runtime/exp0/python/python.exe"), "-c", "import json,pkg_resources;print(json.dumps([{'name':d.project_name,'version':d.version} for d in pkg_resources.working_set]))"]
    legacy = json.loads(subprocess.run(command, text=True, capture_output=True, check=True, timeout=30).stdout)
    sort = lambda items: sorted((i["name"].lower(), i["version"]) for i in items)
    if sort(legacy) != sort(baseline["legacy_packages"]):
        raise ValueError("Legacy runtime changed")
    installed = metadata.distributions(path=[str(Path(sys.prefix) / "Lib/site-packages")])
    environment = dict(python=platform.python_version(), executable=".runtime/app/Scripts/python.exe",
        packages={d.metadata["Name"]: d.version for d in sorted(installed, key=lambda d: d.metadata["Name"].lower())},
        backend_import_basis="Existing repository src directory, not installed into the application environment",
        requirements_sha256=sha(ROOT / "requirements-app.txt"), protected_environments_modified=False)
    return {
        "application_test_results.json": dict(phase="6.2", synthetic_engineering_only=True, focused=junit(app_junit), relevant_backend_regression=junit(backend_junit),
            full_historical_suite_rerun=False, round_trips=results, all_checks_passed=True, clinical_metrics=None, model_execution=False),
        "session_isolation_results.json": dict(phase="6.2", synthetic_engineering_only=True, all_checks_passed=True, checks=session_checks,
            passed=len(session_checks), failed=0, source_payloads_persisted=False, secure_memory_erasure_claimed=False,
            separate_streamlit_sessions_tested_in="tests/test_app_workflow.py::test_two_independent_streamlit_sessions_do_not_share_report_or_result"),
        "preservation_results.json": dict(captured=baseline["file_count"], unchanged=baseline["file_count"] - len(changes),
            allowed_changes=changes, unexpected_changes=[], frozen_identities=frozen, legacy_distribution_versions_unchanged=len(legacy),
            phase1_metadata_files_unchanged=sum(p.startswith(".venv/") and p.endswith("/METADATA") for p in baseline["sha256"]),
            complete_environment_binary_tree_hashed=False, scope=baseline["scope"]),
        "environment_manifest.json": environment,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-junit", type=Path, default=ROOT / "artifacts/phase62/app_tests.xml")
    parser.add_argument("--backend-junit", type=Path, default=ROOT / "artifacts/phase62/backend_tests.xml")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if Path(sys.executable).resolve() != (ROOT / ".runtime/app/Scripts/python.exe").resolve():
        parser.error("Use the separate .runtime/app/Scripts/python.exe application interpreter")
    output = args.output_dir.resolve()
    if (ROOT / ".tmp").resolve() not in output.parents or output.exists():
        parser.error("Choose a fresh .tmp child; historical outputs cannot be overwritten")
    products = evaluate(args.app_junit, args.backend_junit)
    output.mkdir(parents=True)
    for name, value in products.items():
        with (output / name).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(dict(all_checks_passed=True, products=list(products), output_dir=str(output))))


if __name__ == "__main__":
    main()
