"""Phase 4.3 synthetic engineering evaluation; no clinical scoring or inference."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cardioguard.comparison_contract import EvidenceComparison, OUTCOMES, serialize_comparison
from cardioguard.evidence_comparison import compare_evidence, validate_comparison_sources
from cardioguard.integration_contract import payload_hash
from cardioguard.report_ecg_integration import integrate_report_ecg
from cardioguard.report_parser import parse_report


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _synthetic_association(report, evidence, name):
    identity = dict(status="unavailable", namespace=None, report_identity=None, ecg_identity=None, source=None,
                    reason="Fictitious comparison fixture has no authenticated patient/acquisition association")
    declaration = dict(name=name, report_id=report["report_id"], evidence_id=evidence["evidence_id"], ecg_record_id=evidence["record"]["ecg_id"])
    return dict(association_id="synthetic-phase43:" + name, origin="synthetic_example",
        **{k: declaration[k] for k in ["report_id", "evidence_id", "ecg_record_id"]},
        report_payload=dict(reference="synthetic://phase43/" + name + "/report.json", canonical_sha256=payload_hash(report)),
        evidence_payload=dict(reference="synthetic://phase43/" + name + "/evidence.json", canonical_sha256=payload_hash(evidence)),
        association_source=dict(path="synthetic://phase43/" + name + "/declaration.json", sha256=payload_hash(declaration)),
        patient_identity=deepcopy(identity), acquisition_identity=deepcopy(identity))


def _rehash_integration(payload):
    payload["integration_id"] = "integration1:" + payload_hash({k: v for k, v in payload.items() if k != "integration_id"})


def build_examples():
    phase42 = ROOT / "artifacts/phase42"
    summary = _load(phase42 / "phase42_summary.json")
    for name in ["synthetic_integration_examples.json", "integration_results.json", "integration.schema.json"]:
        if hashlib.sha256((phase42 / name).read_bytes()).hexdigest() != summary["products"][name]["sha256"]:
            raise ValueError("Historical Phase 4.2 product hash mismatch: " + name)
    original = _load(phase42 / "synthetic_integration_examples.json")
    results = {r["case_id"]: r for r in _load(phase42 / "integration_results.json")["results"]}
    fixtures, cases = deepcopy(original["evidence_fixtures"]), []
    for case in original["cases"]:
        name = case["case_id"]
        integration = deepcopy(results[name].get("integration", results["unspecified"]["integration"]))
        if case["expected_outcome"] == "rejected":
            integration["association"] = deepcopy(case["association"])
        cases.append(dict(case_id=name, synthetic_only=True, expected_outcome="rejected" if case["expected_outcome"] == "rejected" else "observed_abstaining",
            report_payload=deepcopy(case["report_payload"]), evidence_fixture=case["evidence_fixture"], integration_payload=integration,
            integration_reference="synthetic://phase43/inputs/" + name + "/integration.json"))
    evidence = deepcopy(fixtures["available"])
    evidence["evidence_id"] = "synthetic:phase43-afib-082"
    evidence["scores"][4]["raw_probability"] = evidence["approved_targets"][0]["raw_probability"] = 0.82
    fixtures["afib_082"] = evidence
    for name, text in [("afib_positive_082", "Atrial fibrillation detected."), ("afib_negative_082", "No atrial fibrillation.")]:
        report = parse_report(text, report_id="synthetic-report:" + name, schema_version="1.2").model_dump(mode="json")
        integration = integrate_report_ecg(report, evidence, _synthetic_association(report, evidence, name))
        cases.append(dict(case_id=name, synthetic_only=True, expected_outcome="observed_abstaining", report_payload=report,
            evidence_fixture="afib_082", integration_payload=integration.model_dump(mode="json"),
            integration_reference="synthetic://phase43/inputs/" + name + "/integration.json"))
    for name in ["incorrect_mapping", "inverted_negative_score", "missing_available_target_score", "tampered_source_polarity", "removed_mandatory_blocker", "inconsistent_record_id", "unsupported_integration_version"]:
        base = "afib_negative_082" if name == "inverted_negative_score" else "afib_positive_082"
        case = deepcopy(next(c for c in cases if c["case_id"] == base))
        case.update(case_id=name, expected_outcome="rejected")
        integration = case["integration_payload"]
        if name == "incorrect_mapping": integration["claims"][0]["candidate"]["class_index"] = 5
        if name == "inverted_negative_score": integration["claims"][0]["candidate"]["raw_probability"] = 0.18
        if name == "missing_available_target_score":
            bad = deepcopy(fixtures["afib_082"])
            bad["approved_targets"][0]["raw_probability"] = None
            fixtures["invalid_missing_score"] = bad
            case["evidence_fixture"] = "invalid_missing_score"
        if name == "tampered_source_polarity": case["report_payload"]["claims"][0]["polarity"] = "negative"
        if name == "removed_mandatory_blocker":
            integration["abstention_reasons"].remove("signal_quality_unassessed")
            for claim in integration["claims"]: claim["abstention_reasons"].remove("signal_quality_unassessed")
        if name == "inconsistent_record_id": integration["evidence"]["ecg_record_id"] = "different-record"
        if name == "unsupported_integration_version": integration["schema_version"] = "2.0"
        _rehash_integration(integration)  # Test semantics/source binding, not only stale digest rejection.
        cases.append(case)
    return dict(synthetic_only=True, engineering_contract_evaluation_only=True, clinical_or_parser_accuracy_gold=False,
        provenance="Thirty preserved Phase 4.2 accepted fixtures and five association failures, two illustrative AFIB=0.82 fixtures from the unchanged parser, and seven deliberate tampering/contract failures. No real report association or new ECG inference.",
        evidence_fixtures=fixtures, cases=cases)


def run(output_dir):
    output_dir = Path(output_dir).resolve()
    if output_dir != ROOT / "artifacts/phase43" and (ROOT / ".tmp").resolve() not in output_dir.parents:
        raise ValueError("Output must be artifacts/phase43 or a project .tmp child")
    examples, results = build_examples(), []
    for case in examples["cases"]:
        integration, report = case["integration_payload"], case["report_payload"]
        evidence = examples["evidence_fixtures"][case["evidence_fixture"]]
        before = payload_hash(dict(integration=integration, report=report, evidence=evidence))
        try:
            record = compare_evidence(integration, report, evidence, integration_reference=case["integration_reference"])
        except (TypeError, ValueError) as exc:
            if case["expected_outcome"] != "rejected": raise
            results.append(dict(case_id=case["case_id"], outcome="rejected", error_type=type(exc).__name__, error_summary=str(exc).splitlines()[0]))
        else:
            if case["expected_outcome"] != "observed_abstaining": raise ValueError("Invalid fixture accepted: " + case["case_id"])
            validate_comparison_sources(record.model_dump(mode="json"), integration, report, evidence)
            repeated = compare_evidence(integration, report, evidence, integration_reference=case["integration_reference"])
            if serialize_comparison(repeated) != serialize_comparison(record): raise ValueError("Nondeterministic comparison")
            results.append(dict(case_id=case["case_id"], outcome="observed_abstaining", comparison=record.model_dump(mode="json")))
        if before != payload_hash(dict(integration=integration, report=report, evidence=evidence)):
            raise ValueError("Original source payload changed")
    records = [r["comparison"] for r in results if "comparison" in r]
    claims = [c for r in records for c in r["claims"]]
    counts = Counter(o for c in claims for o in c["outcomes"])
    evaluation = dict(cases=len(results), accepted_records=len(records), rejected=len(results)-len(records), claims=len(claims),
        outcome_counts={o: counts[o] for o in OUTCOMES}, claims_requiring_review=sum(c["review_required"] for c in claims),
        automatic_clinical_comparisons=0, no_claim_records=sum(not r["claims"] for r in records),
        deterministic=True, source_payloads_unchanged=True, model_execution=False, clinical_validation=False)
    schema = EvidenceComparison.model_json_schema()
    schema.update({"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "urn:cardioguard:evidence-comparison:1.0",
        "$comment": "Structural schema; validate_evidence_comparison additionally checks internal hashes, all outcomes/reasons and deterministic explanations. validate_comparison_sources requires original integration/report/evidence and full Phase 4.2 source validation. No clinical verdict or authentication is established."})
    products = {"comparison.schema.json": schema, "synthetic_comparison_examples.json": examples,
                "comparison_results.json": dict(synthetic_only=True, engineering_evaluation=evaluation, results=results)}
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, value in products.items():
        (output_dir / name).write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False), encoding="utf-8")
    return evaluation


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/phase43")
    print(json.dumps(run(parser.parse_args().output_dir), indent=2))
