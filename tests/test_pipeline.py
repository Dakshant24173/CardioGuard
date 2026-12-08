"""End-to-end coordination, independent stage failures and nonclinical CLI output."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

import cardioguard.pipeline as pipeline
from cardioguard.integration_contract import payload_hash
from cardioguard.pipeline_contract import STAGES, PipelineRun, serialize_pipeline_run, validate_pipeline_run

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "artifacts/phase44"
DATA = json.loads((FOLDER / "synthetic_pipeline_examples.json").read_text())
RESULTS = {r["case_id"]: r["pipeline"] for r in json.loads((FOLDER / "pipeline_results.json").read_text())["results"]}
spec = importlib.util.spec_from_file_location("phase44_eval_tests", ROOT / "scripts/evaluate_pipeline.py")
EVAL = importlib.util.module_from_spec(spec); spec.loader.exec_module(EVAL)


def case_named(name="unspecified"):
    return next(c for c in DATA["cases"] if c["case_id"] == name)


def options(name="unspecified"):
    return EVAL.case_inputs(DATA, case_named(name))


def execute(name="unspecified"):
    with EVAL.injected_fault(case_named(name)["fault"]):
        return pipeline.run_pipeline(**options(name))


def stages(record):
    return {s.stage: s for s in record.stages}


def rehash(data):
    data["run_id"] = "pipeline1:" + payload_hash({k: v for k, v in data.items() if k != "run_id"})


@pytest.mark.parametrize("case", DATA["cases"], ids=[c["case_id"] for c in DATA["cases"]])
def test_every_end_to_end_fixture_reproduces_and_preserves_inputs(case):
    request = EVAL.case_inputs(DATA, case); before = deepcopy(request)
    with EVAL.injected_fault(case["fault"]):
        first = pipeline.run_pipeline(**request)
        assert first.model_dump(mode="json") == RESULTS[case["case_id"]]
        assert pipeline.validate_pipeline_sources(first.model_dump(mode="json"), **request) == first
        assert serialize_pipeline_run(first) == serialize_pipeline_run(pipeline.run_pipeline(**request))
    assert request == before
    assert [s.stage for s in first.stages] == STAGES
    assert first.status == case["expected_status"]
    assert [s.stage for s in first.stages if s.error is not None] == case["expected_failure_stages"]
    assert first.automatic_clinical_comparisons == 0 and first.clinical_verdict is None
    if first.status != "completed_abstaining":
        assert first.claim_count is None and first.outcome_counts is None and first.comparison is None
        assert first.explanation_references == [] and stages(first)["finalization"].status == "not_executed"
    else:
        assert all(c.clinical_verdict is None and c.review_required for c in first.comparison.claims)


def test_structured_mode_never_calls_parser_and_preserves_omitted_optional_fields(monkeypatch):
    def forbidden(*args, **kwargs): raise AssertionError("Structured reports must never be reparsed")
    monkeypatch.setattr(pipeline, "parse_report", forbidden)
    request = options()
    request["report_payload"]["claims"][0].pop("severity")
    request["association_payload"]["report_payload"]["canonical_sha256"] = payload_hash(request["report_payload"])
    before = deepcopy(request)
    result = pipeline.run_pipeline(**request)
    assert result.status == "completed_abstaining" and stages(result)["report_parsing"].status == "not_executed"
    assert result.report_claims == request["report_payload"] and "severity" not in result.report_claims["claims"][0]
    assert request == before


@pytest.mark.parametrize("name,version", [("raw_v11_default", "1.1"), ("raw_v12", "1.2"), ("raw_crlf_unicode", "1.2"), ("raw_empty", "1.2")])
def test_raw_mode_uses_established_parser_and_preserves_exact_text(name, version):
    request = options(name); result = pipeline.run_pipeline(**request)
    assert result.status == "completed_abstaining"
    assert stages(result)["report_parsing"].status == "completed"
    assert result.report_claims["schema_version"] == version
    assert result.report_claims["original_report"] == request["report_text"]
    assert result.inputs[0].sha256 == hashlib.sha256(request["report_text"].encode("utf-8")).hexdigest()
    if name == "raw_crlf_unicode": assert "\r\n" in result.report_claims["original_report"]


def test_raw_mode_never_repairs_stale_caller_association():
    request = options("raw_v12")
    request["report_text"] = "No atrial fibrillation."
    result = pipeline.run_pipeline(**request)
    assert result.status == "rejected" and stages(result)["integration"].status == "rejected"
    assert "hash mismatch" in stages(result)["integration"].error.message
    assert stages(result)["comparison"].status == "not_executed"


def test_source_validators_run_independently_and_failures_do_not_become_empty_reports(monkeypatch):
    called = []
    report_validator, evidence_validator = pipeline.validate_report_claims, pipeline.validate_ecg_evidence
    def report(value): called.append("report"); return report_validator(value)
    def evidence(value): called.append("evidence"); return evidence_validator(value)
    monkeypatch.setattr(pipeline, "validate_report_claims", report)
    monkeypatch.setattr(pipeline, "validate_ecg_evidence", evidence)
    result = pipeline.run_pipeline(**options("both_invalid"))
    assert called == ["report", "evidence"]
    assert result.report_claims is None and result.claim_count is None
    assert stages(result)["report_validation"].status == stages(result)["evidence_validation"].status == "rejected"
    assert stages(result)["integration"].status == "not_executed"


@pytest.mark.parametrize("name,failure", [("tampered_integration", "integration_validation"), ("missing_mandatory_blocker", "integration_validation"),
    ("tampered_comparison", "comparison_validation"), ("malicious_rehashed_comparison", "comparison_validation"), ("accidental_clinical_verdict", "comparison_validation")])
def test_existing_source_validators_reject_injected_stage_outputs(name, failure):
    result = execute(name)
    assert result.status == "rejected" and stages(result)[failure].status == "rejected"
    assert result.comparison is None and result.claim_count is None
    if failure == "integration_validation": assert result.integration is None
    else:
        assert result.integration is not None
        assert result.abstention_reasons == result.integration.abstention_reasons
    assert stages(result)["finalization"].status == "not_executed"


def test_unexpected_stage_exception_has_distinct_execution_error_status():
    result = execute("unexpected_execution_error")
    assert result.status == "execution_error"
    assert stages(result)["integration"].error.code == "execution_error"
    assert stages(result)["integration"].error.error_type == "RuntimeError"
    assert result.comparison is None and result.outcome_counts is None


def test_pipeline_calls_existing_interfaces_in_the_required_order(monkeypatch):
    called = []
    for name in ["validate_report_claims", "validate_ecg_evidence", "integrate_report_ecg", "validate_integration_sources", "compare_evidence", "validate_comparison_sources"]:
        original = getattr(pipeline, name)
        def traced(*args, _name=name, _original=original, **kwargs):
            called.append(_name); return _original(*args, **kwargs)
        monkeypatch.setattr(pipeline, name, traced)
    result = pipeline.run_pipeline(**options())
    assert result.status == "completed_abstaining"
    assert called == ["validate_report_claims", "validate_ecg_evidence", "integrate_report_ecg", "validate_integration_sources", "compare_evidence", "validate_comparison_sources"]


@pytest.mark.parametrize("name", ["positive_high_raw", "negative_low_raw", "afib_positive_082", "afib_negative_082", "possible", "unknown_polarity", "historical", "unspecified", "repeated", "opposing_assertions"])
def test_claim_semantics_scores_blockers_and_simultaneous_outcomes_survive_end_to_end(name):
    request = options(name); result = pipeline.run_pipeline(**request)
    assert result.status == "completed_abstaining"
    for i, observation in enumerate(result.comparison.claims):
        assert observation.source_claim.model_dump() == result.integration.claims[i].model_dump()
        if observation.source_claim.candidate is not None:
            target = observation.source_claim.candidate
            assert target.raw_probability == request["evidence_payload"]["approved_targets"][int(target.target_pointer.rsplit('/', 1)[1])]["raw_probability"]
        assert observation.outcomes[-3:] == ["comparison_ineligible", "review_required", "indeterminate"]
        assert set(result.abstention_reasons).issubset(observation.source_claim.abstention_reasons)
    assert sum(result.outcome_counts.values()) == 4 * result.claim_count


def test_four_findings_and_explanation_pointers_are_exact():
    result = execute("v12_four_targets")
    assert {c.source_claim.candidate.model_class: c.source_claim.candidate.class_index for c in result.comparison.claims} == {"AFIB": 4, "SBRAD": 59, "SR": 61, "STACH": 62}
    for index, reference in enumerate(result.explanation_references):
        assert reference.pointer == f"/comparison/claims/{index}/explanation"
        assert reference.text_sha256 == hashlib.sha256(result.comparison.claims[index].explanation.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("name", ["unavailable", "invalid_input", "unsupported_input"])
def test_valid_evidence_of_unavailable_output_is_not_an_invalid_payload_or_negative(name):
    result = execute(name)
    assert result.status == "completed_abstaining" and stages(result)["evidence_validation"].status == "completed"
    assert result.comparison.claims[0].source_claim.candidate.raw_probability is None
    assert result.outcome_counts["candidate_evidence_unavailable"] == 1


def test_empty_valid_reports_differ_from_rejected_or_missing_reports():
    for name in ["empty_report", "raw_empty"]:
        result = execute(name)
        assert result.status == "completed_abstaining" and result.claim_count == 0
        assert result.comparison.report_coverage.omitted_clinical_findings_assessed is False
    for name in ["invalid_report", "missing_report", "raw_missing_text"]:
        result = execute(name)
        assert result.status == "rejected" and result.claim_count is None and result.comparison is None


def test_explicit_migration_remains_visible_and_unassessed():
    result = execute("explicit_migration")
    assert result.report_claims["schema_version"] == "1.1"
    assert result.integration.report.effective_schema_version == "1.2"
    assert result.integration.report.explicit_migration_performed
    assert all(c.source_claim.temporal_context == "uncertain" for c in result.comparison.claims)


@pytest.mark.parametrize("change", ["version", "failed_success", "fake_completed_stage", "changed_count", "bad_explanation_pointer", "removed_blocker", "bad_stage_hash", "clinical_verdict", "automatic_comparison"])
def test_pipeline_internal_validator_rejects_inconsistent_or_clinical_results(change):
    data = execute("invalid_report" if change in ("failed_success", "fake_completed_stage") else "unspecified").model_dump(mode="json")
    if change == "version": data["schema_version"] = "2.0"
    if change == "failed_success": data["status"] = "completed_abstaining"
    if change == "fake_completed_stage":
        next(s for s in data["stages"] if s["stage"] == "integration").update(status="completed", reason="Forged success")
    if change == "changed_count": data["outcome_counts"]["review_required"] = 0
    if change == "bad_explanation_pointer": data["explanation_references"][0]["pointer"] = "/comparison/claims/9/explanation"
    if change == "removed_blocker": data["abstention_reasons"].pop()
    if change == "bad_stage_hash": next(s for s in data["stages"] if s["stage"] == "comparison_validation")["output_sha256"] = "0" * 64
    if change == "clinical_verdict": data["clinical_verdict"] = "supported"
    if change == "automatic_comparison": data["automatic_clinical_comparisons"] = 1
    rehash(data)
    with pytest.raises(ValueError): validate_pipeline_run(data)


def test_source_bound_pipeline_validation_rejects_coherently_changed_request_reference():
    request = options(); data = pipeline.run_pipeline(**request).model_dump(mode="json")
    data["request"]["references"]["report"] = "another-source"
    rehash(data)
    validate_pipeline_run(data)  # content IDs are not source authentication
    with pytest.raises(ValueError, match="differs from original inputs"):
        pipeline.validate_pipeline_sources(data, **request)


def cli(args):
    return subprocess.run([sys.executable, str(ROOT / "scripts/run_pipeline.py"), *[str(a) for a in args]], cwd=ROOT, capture_output=True, text=True, timeout=90)


def cli_args(destination, raw=False):
    inputs = FOLDER / "cli_inputs"
    args = ["--ecg-evidence", inputs / "ecg_evidence.json", "--association", inputs / ("raw_association.json" if raw else "structured_association.json"), "--output-dir", destination]
    return args + (["--report-text-file", inputs / "report.txt", "--report-id", "synthetic-report:v11_four_targets"] if raw else ["--report-claims", inputs / "report_claims.json"])


@pytest.mark.parametrize("raw", [False, True])
def test_actual_cli_structured_and_raw_outputs_and_repeat_identity(tmp_path, raw):
    first, second = tmp_path / "first", tmp_path / "second"
    a, b = cli(cli_args(first, raw)), cli(cli_args(second, raw))
    assert a.returncode == b.returncode == 0, a.stdout + a.stderr + b.stdout + b.stderr
    assert "comparison: abstained" in a.stdout and "finalization: completed" in a.stdout
    for name in ["pipeline_result.json", "summary.txt"]: assert (first / name).read_bytes() == (second / name).read_bytes()
    record = validate_pipeline_run(json.loads((first / "pipeline_result.json").read_text()))
    assert record.status == "completed_abstaining" and record.claim_count == 4
    assert record.report_mode == ("raw_text" if raw else "structured")


@pytest.mark.parametrize("bad", ["invalid_json", "json_null", "missing_file", "invalid_contract"])
def test_cli_input_failures_save_structured_rejection_and_return_nonzero(tmp_path, bad):
    path = tmp_path / "bad_report.json"
    if bad == "invalid_json": path.write_text("{invalid", encoding="utf-8")
    if bad == "json_null": path.write_text("null", encoding="utf-8")
    if bad == "invalid_contract": path.write_text("{}", encoding="utf-8")
    args = cli_args(tmp_path / "rejected")
    args[args.index("--report-claims") + 1] = path
    result = cli(args)
    assert result.returncode == 1, result.stdout + result.stderr
    record = validate_pipeline_run(json.loads((tmp_path / "rejected/pipeline_result.json").read_text()))
    assert record.status == "rejected" and record.claim_count is None
    failure = "report_validation" if bad == "invalid_contract" else "input_loading"
    assert stages(record)[failure].status in ("rejected", "unavailable")
    assert record.report_claims is None and record.comparison is None


def test_cli_preserves_raw_crlf_and_unicode_bytes(tmp_path):
    request = options("raw_crlf_unicode")
    paths = {}
    for name, value in [("report.txt", request["report_text"]), ("evidence.json", request["evidence_payload"]), ("association.json", request["association_payload"])]:
        paths[name] = tmp_path / name
        paths[name].write_bytes(value.encode("utf-8") if isinstance(value, str) else json.dumps(value).encode("utf-8"))
    result = cli(["--report-text-file", paths["report.txt"], "--report-id", request["report_id"], "--parser-schema-version", "1.2",
        "--ecg-evidence", paths["evidence.json"], "--association", paths["association.json"], "--output-dir", tmp_path / "raw-run"])
    assert result.returncode == 0, result.stdout + result.stderr
    record = json.loads((tmp_path / "raw-run/pipeline_result.json").read_text())
    assert record["report_claims"]["original_report"].encode("utf-8") == paths["report.txt"].read_bytes()


def test_cli_refuses_overwrite_and_protected_output_directories(tmp_path):
    destination = tmp_path / "existing"
    first = cli(cli_args(destination)); assert first.returncode == 0
    before = (destination / "pipeline_result.json").read_bytes()
    assert cli(cli_args(destination)).returncode == 2
    assert (destination / "pipeline_result.json").read_bytes() == before
    for protected in [ROOT, ROOT / "artifacts/phase43", ROOT / "src", ROOT / "data/raw"]:
        result = cli(cli_args(protected))
        assert result.returncode == 2 and "protected" in result.stderr


def test_schema_and_synthetic_evaluation_repeat_exactly(tmp_path):
    schema = json.loads((FOLDER / "pipeline.schema.json").read_text())
    assert schema.pop("$schema").endswith("2020-12/schema")
    assert schema.pop("$id") == "urn:cardioguard:pipeline-run:1.0"
    assert "validate_pipeline_sources" in schema.pop("$comment")
    assert schema == PipelineRun.model_json_schema()
    evaluation = EVAL.run(tmp_path / "phase44-repeat")
    assert evaluation["cases"] == 60 and evaluation["claims"] == 49
    assert evaluation["automatic_clinical_comparisons"] == 0
    for path in (tmp_path / "phase44-repeat").rglob('*'):
        if path.is_file(): assert path.read_bytes() == (FOLDER / path.relative_to(tmp_path / "phase44-repeat")).read_bytes()
    with pytest.raises(ValueError): EVAL.run(ROOT / "artifacts/phase43")


def test_before_change_manifest_and_all_historical_components_are_preserved():
    manifest = json.loads((FOLDER / "preservation_manifest.json").read_text())
    assert manifest["captured_before_implementation"]
    for name, digest in manifest["sha256"].items():
        if name not in manifest["allowed_existing_document_updates"]:
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name


def test_pipeline_import_loads_no_ecg_model_or_dataset_runtime():
    result = subprocess.run([sys.executable, "-c", "import sys; import cardioguard.pipeline; assert not {'torch','fastai','sklearn','wfdb','cardioguard.ecg_inference','cardioguard.dataset'} & set(sys.modules)"], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
