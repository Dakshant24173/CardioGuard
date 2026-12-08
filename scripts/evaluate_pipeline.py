"""Fictional end-to-end orchestration evaluation and reproducible CLI input files."""
import argparse
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import cardioguard.pipeline as pipeline
from cardioguard.comparison_contract import explain_claim
from cardioguard.integration_contract import ClaimIntegration, payload_hash
from cardioguard.pipeline_contract import PipelineRun, STAGES, serialize_pipeline_run
from cardioguard.report_parser import parse_report


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _association(report, evidence, name):
    absent = dict(status="unavailable", namespace=None, report_identity=None, ecg_identity=None, source=None, reason="Fictitious pipeline example supplies no authenticated relationship")
    declaration = dict(name=name, report_id=report["report_id"], evidence_id=evidence["evidence_id"], ecg_record_id=evidence["record"]["ecg_id"])
    return dict(association_id="synthetic-phase44:" + name, origin="synthetic_example",
        **{k: declaration[k] for k in ["report_id", "evidence_id", "ecg_record_id"]},
        report_payload=dict(reference="synthetic://phase44/" + name + "/report", canonical_sha256=payload_hash(report)),
        evidence_payload=dict(reference="synthetic://phase44/" + name + "/evidence", canonical_sha256=payload_hash(evidence)),
        association_source=dict(path="synthetic://phase44/" + name + "/caller-declaration", sha256=payload_hash(declaration)),
        patient_identity=deepcopy(absent), acquisition_identity=deepcopy(absent))


def build_examples():
    prior = ROOT / "artifacts/phase43"
    summary = _load(prior / "phase43_summary.json")
    for name in ["synthetic_comparison_examples.json", "comparison_results.json", "comparison.schema.json"]:
        if hashlib.sha256((prior / name).read_bytes()).hexdigest() != summary["products"][name]["sha256"]:
            raise ValueError("Historical Phase 4.3 product changed: " + name)
    old = _load(prior / "synthetic_comparison_examples.json")
    fixtures = deepcopy(old["evidence_fixtures"])
    cases = []
    for row in old["cases"]:
        # Integration/comparison-only corruptions are reintroduced as controlled
        # stage fault injections below; the public API never accepts such outputs.
        if row["expected_outcome"] == "rejected" and row["case_id"] not in {"mismatched_report", "mismatched_evidence", "missing_association", "stale_source_hash", "ambiguous_association"}:
            continue
        source = row["integration_payload"]
        options = dict(report_mode="structured", report_payload=deepcopy(row["report_payload"]), association_payload=deepcopy(source["association"]),
                       migrate_v11=source["report"]["explicit_migration_performed"])
        cases.append(dict(case_id=row["case_id"], synthetic_only=True, options=options, evidence_fixture=row["evidence_fixture"], fault=None,
            expected_status="rejected" if row["expected_outcome"] == "rejected" else "completed_abstaining",
            expected_failure_stages=["integration"] if row["expected_outcome"] == "rejected" else []))
    for name, base, version in [("raw_v11_default", "v11_four_targets", None), ("raw_v12", "afib_positive_082", "1.2")]:
        case = deepcopy(next(c for c in cases if c["case_id"] == base))
        original = case["options"].pop("report_payload")
        case.update(case_id=name)
        case["options"].update(report_mode="raw_text", report_text=original["original_report"], report_id=original["report_id"], parser_schema_version=version)
        cases.append(case)
    for name, text in [("raw_crlf_unicode", "CURRENT:\r\nSinus rhythm.\r\nPossible AF — review."), ("raw_empty", "")]:
        report_id = "synthetic-report:" + name
        report = parse_report(text, report_id=report_id, schema_version="1.2").model_dump(mode="json")
        cases.append(dict(case_id=name, synthetic_only=True, options=dict(report_mode="raw_text", report_text=text, report_id=report_id,
            parser_schema_version="1.2", association_payload=_association(report, fixtures["available"], name)), evidence_fixture="available", fault=None,
            expected_status="completed_abstaining", expected_failure_stages=[]))
    bad = [
        ("invalid_report", "report_validation"), ("unsupported_report_version", "report_validation"),
        ("invalid_evidence", "evidence_validation"), ("both_invalid", "both"),
        ("missing_available_target_score", "evidence_validation"),
        ("missing_report", "report_validation"), ("missing_evidence", "evidence_validation"),
        ("raw_missing_text", "report_parsing"), ("raw_malformed_text", "report_parsing"),
        ("raw_without_id", "input_selection"), ("raw_unsupported_schema", "input_selection"),
        ("ambiguous_report_modes", "input_selection"), ("saved_inference_is_not_evidence", "evidence_validation"),
    ]
    for name, failure in bad:
        case = deepcopy(next(c for c in cases if c["case_id"] == "unspecified"))
        case.update(case_id=name, expected_status="rejected", expected_failure_stages=["report_validation", "evidence_validation"] if failure == "both" else [failure])
        options = case["options"]
        if name in ("invalid_report", "both_invalid"): options["report_payload"] = {}
        if name == "unsupported_report_version": options["report_payload"]["schema_version"] = "2.0"
        if name in ("invalid_evidence", "both_invalid"):
            fixtures["invalid_payload"] = {}; case["evidence_fixture"] = "invalid_payload"
        if name == "missing_available_target_score":
            broken = deepcopy(fixtures[case["evidence_fixture"]])
            broken["approved_targets"][0]["raw_probability"] = None
            fixtures["invalid_available_target_score"] = broken
            case["evidence_fixture"] = "invalid_available_target_score"
        if name == "missing_report": options["report_payload"] = None
        if name == "missing_evidence": case["evidence_fixture"] = None
        if name.startswith("raw_"):
            original = options.pop("report_payload")
            options.update(report_mode="raw_text", report_id=original["report_id"], report_text=original["original_report"], parser_schema_version="1.2")
            if name == "raw_missing_text": options["report_text"] = None
            if name == "raw_malformed_text": options["report_text"] = 123
            if name == "raw_without_id": options["report_id"] = None
            if name == "raw_unsupported_schema": options["parser_schema_version"] = "2.0"
        if name == "ambiguous_report_modes": options["report_text"] = "Conflicting raw input"
        if name == "saved_inference_is_not_evidence":
            fixtures["unsupported_saved_format"] = dict(status="passed", inference_executed=True, outputs={"aggregated_probabilities": [0.2] * 71})
            case["evidence_fixture"] = "unsupported_saved_format"
        cases.append(case)
    for fault in ["tampered_integration", "tampered_comparison", "malicious_rehashed_comparison", "missing_mandatory_blocker", "accidental_clinical_verdict", "unexpected_execution_error"]:
        case = deepcopy(next(c for c in cases if c["case_id"] == "unspecified"))
        failure = "integration" if fault == "unexpected_execution_error" else "integration_validation" if fault in ("tampered_integration", "missing_mandatory_blocker") else "comparison_validation"
        case.update(case_id=fault, fault=fault, expected_status="execution_error" if fault == "unexpected_execution_error" else "rejected", expected_failure_stages=[failure])
        cases.append(case)
    for case in cases:
        case["options"]["references"] = {name: "synthetic://phase44/" + case["case_id"] + "/" + name for name in ["report", "evidence", "association"]}
    return dict(synthetic_only=True, clinical_or_parser_accuracy_gold=False,
        provenance="Preserved synthetic Phase 4.3 valid inputs/association failures, explicit raw-parser modes and malformed inputs; stage-output tampering is controlled test-only fault injection, never a public pipeline option.",
        evidence_fixtures=fixtures, cases=cases)


@contextmanager
def injected_fault(fault):
    """Only this synthetic harness mutates in-memory test aliases, always restored."""
    if fault is None:
        yield; return
    is_integration = fault in ("tampered_integration", "missing_mandatory_blocker", "unexpected_execution_error")
    name = "integrate_report_ecg" if is_integration else "compare_evidence"
    original = getattr(pipeline, name)

    def altered(*args, **kwargs):
        if fault == "unexpected_execution_error": raise RuntimeError("Synthetic stage execution failure")
        payload = original(*args, **kwargs).model_dump(mode="json")
        if fault == "tampered_integration": payload["claims"][0]["candidate"]["raw_probability"] = 0.8
        if fault == "tampered_comparison": payload["claims"][0]["source_claim"]["polarity"] = "negative"
        if fault == "accidental_clinical_verdict": payload["clinical_verdict"] = "supported"
        if fault == "malicious_rehashed_comparison":
            claim = payload["claims"][0]
            claim["source_claim"]["candidate"]["raw_probability"] = 0.8
            claim["explanation"] = explain_claim(ClaimIntegration.model_validate(claim["source_claim"]))
            payload["comparison_id"] = "comparison1:" + payload_hash({k: v for k, v in payload.items() if k != "comparison_id"})
        if fault == "missing_mandatory_blocker":
            payload["abstention_reasons"].remove("signal_quality_unassessed")
            for claim in payload["claims"]: claim["abstention_reasons"].remove("signal_quality_unassessed")
            payload["integration_id"] = "integration1:" + payload_hash({k: v for k, v in payload.items() if k != "integration_id"})
        return payload

    with patch.object(pipeline, name, altered): yield


def case_inputs(examples, case):
    return dict(deepcopy(case["options"]), evidence_payload=deepcopy(examples["evidence_fixtures"][case["evidence_fixture"]]) if case["evidence_fixture"] is not None else None)


def run(output_dir):
    output_dir = Path(output_dir).resolve()
    if output_dir != ROOT / "artifacts/phase44" and (ROOT / ".tmp").resolve() not in output_dir.parents:
        raise ValueError("Output must be artifacts/phase44 or a project .tmp child")
    examples, results = build_examples(), []
    for case in examples["cases"]:
        options = case_inputs(examples, case)
        before = payload_hash(options)
        with injected_fault(case["fault"]):
            record = pipeline.run_pipeline(**options)
            repeat = pipeline.run_pipeline(**options)
            pipeline.validate_pipeline_sources(record.model_dump(mode="json"), **options)
        if record.status != case["expected_status"]: raise ValueError("Unexpected pipeline status: " + case["case_id"])
        if [s.stage for s in record.stages if s.error is not None] != case["expected_failure_stages"]: raise ValueError("Incorrect failed stage: " + case["case_id"])
        if serialize_pipeline_run(record) != serialize_pipeline_run(repeat) or before != payload_hash(options): raise ValueError("Nondeterminism or input mutation")
        results.append(dict(case_id=case["case_id"], pipeline=record.model_dump(mode="json")))
    success = [r["pipeline"] for r in results if r["pipeline"]["status"] == "completed_abstaining"]
    outcomes = Counter(); stage_counts = {name: Counter() for name in STAGES}
    for row in results:
        record = row["pipeline"]
        for stage in record["stages"]: stage_counts[stage["stage"]][stage["status"]] += 1
        if record["outcome_counts"] is not None: outcomes.update(record["outcome_counts"])
    evaluation = dict(cases=len(results), completed_abstaining=len(success), rejected=sum(r["pipeline"]["status"] == "rejected" for r in results),
        execution_errors=sum(r["pipeline"]["status"] == "execution_error" for r in results), claims=sum(r["claim_count"] for r in success),
        outcome_counts=dict(outcomes), stage_status_counts={k: dict(v) for k, v in stage_counts.items()},
        review_required_claims=outcomes["review_required"], indeterminate_claims=outcomes["indeterminate"], automatic_clinical_comparisons=0,
        deterministic=True, source_inputs_unchanged=True, model_execution=False, clinical_validation=False)
    schema = PipelineRun.model_json_schema()
    schema.update({"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "urn:cardioguard:pipeline-run:1.0",
        "$comment": "Structural schema plus validate_pipeline_run internal stage/hash/output invariants. validate_pipeline_sources reconstructs against exact original API inputs. No clinical verdict or source authentication is established."})
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, value in {"pipeline.schema.json": schema, "synthetic_pipeline_examples.json": examples,
                        "pipeline_results.json": dict(synthetic_only=True, engineering_evaluation=evaluation, results=results)}.items():
        (output_dir / name).write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False), encoding="utf-8")
    cli = output_dir / "cli_inputs"; cli.mkdir(exist_ok=True)
    structured = next(c for c in examples["cases"] if c["case_id"] == "v12_four_targets")
    raw = next(c for c in examples["cases"] if c["case_id"] == "raw_v11_default")
    for name, value in {"report_claims.json": structured["options"]["report_payload"], "ecg_evidence.json": examples["evidence_fixtures"][structured["evidence_fixture"]],
                        "structured_association.json": structured["options"]["association_payload"], "raw_association.json": raw["options"]["association_payload"]}.items():
        (cli / name).write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False), encoding="utf-8")
    (cli / "report.txt").write_bytes(raw["options"]["report_text"].encode("utf-8"))
    return evaluation


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/phase44")
    print(json.dumps(run(parser.parse_args().output_dir), indent=2))
