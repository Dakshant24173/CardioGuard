"""Reproduce synthetic Phase 4.2 integration cases; no real reports or inference."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cardioguard.claim_schema_v12 import upgrade_v11
from cardioguard.integration_contract import ReportECGIntegration, payload_hash, serialize_integration
from cardioguard.report_ecg_integration import integrate_report_ecg, validate_integration_sources
from cardioguard.report_parser import parse_report


def identity_unavailable():
    return dict(status="unavailable", namespace=None, report_identity=None, ecg_identity=None, source=None,
                reason="Synthetic fixture supplies no independently established relationship identity")


def fixture_association(report, evidence, case_id):
    """An explicit caller fixture, not a default association inside integration."""
    declaration = dict(case_id=case_id, report_id=report["report_id"], evidence_id=evidence["evidence_id"], ecg_record_id=evidence["record"]["ecg_id"])
    return dict(association_id="synthetic-association:" + case_id, origin="synthetic_example", **{k: declaration[k] for k in ["report_id", "evidence_id", "ecg_record_id"]},
        report_payload=dict(reference="synthetic://phase42/" + case_id + "/report.json", canonical_sha256=payload_hash(report)),
        evidence_payload=dict(reference="synthetic://phase42/" + case_id + "/evidence.json", canonical_sha256=payload_hash(evidence)),
        association_source=dict(path="synthetic://phase42/" + case_id + "/caller-declaration.json", sha256=payload_hash(declaration)),
        patient_identity=identity_unavailable(), acquisition_identity=identity_unavailable())


def build_examples():
    source = ROOT / "artifacts/phase41/synthetic_examples.json"
    summary = json.loads((ROOT / "artifacts/phase41/phase41_summary.json").read_text())
    if hashlib.sha256(source.read_bytes()).hexdigest() != summary["products"][source.name]["sha256"]:
        raise ValueError("Preserved Phase 4.1 synthetic evidence changed")
    original = json.loads(source.read_text())["examples"]
    fixtures = {"available": deepcopy(original[0]["evidence"]), "unreliable_time": deepcopy(original[1]["evidence"]),
                "unavailable": deepcopy(original[2]["evidence"]), "invalid_input": deepcopy(original[3]["evidence"]),
                "unsupported_input": deepcopy(original[4]["evidence"])}
    for key, value in [("high_raw", 1.0), ("low_raw", 0.0)]:
        e = deepcopy(fixtures["available"])
        e["evidence_id"] = "synthetic:" + key
        e["scores"][4]["raw_probability"] = e["approved_targets"][0]["raw_probability"] = value
        fixtures[key] = e
    time = deepcopy(fixtures["available"])
    time["evidence_id"] = "synthetic:source-attested-time"
    time["recording_time"].update(status="available", raw_value="2000-01-01T00:00:00+00:00",
        timestamp="2000-01-01T00:00:00+00:00", source=dict(path="synthetic/clock.json", sha256="0" * 64),
        source_field="source_attested_time", assurance="source_attested",
        interval_start="2000-01-01T00:00:00+00:00", interval_end="2000-01-01T00:00:10+00:00",
        reason="Fictitious source-attested time; no real acquisition or report alignment claimed")
    fixtures["attested_time"] = time
    cases = []

    def add(name, text, *, version="1.2", evidence="available", migrate=False):
        report = parse_report(text, report_id="synthetic-report:" + name, schema_version=version).model_dump(mode="json")
        case = dict(case_id=name, synthetic_only=True, report_payload=report, evidence_fixture=evidence,
                    migrate_v11=migrate, expected_outcome="integrated_abstaining")
        cases.append(case)
        return case

    add("v11_four_targets", "Sinus rhythm. AF. Sinus tachycardia. Sinus bradycardia.", version="1.1")
    add("v12_four_targets", "Sinus rhythm. AF. Sinus tachycardia. Sinus bradycardia.")
    add("explicit_migration", "History of AF.", version="1.1", migrate=True)
    external = add("already_migrated", "History of AF.", version="1.1")
    external["report_payload"] = upgrade_v11(parse_report("History of AF.", report_id=external["report_payload"]["report_id"])).model_dump(mode="json")
    add("positive_high_raw", "Current AF.", evidence="high_raw")
    add("negative_low_raw", "Currently no AF.", evidence="low_raw")
    add("possible", "Possible AF.")
    unknown = add("unknown_polarity", "AF status cannot be determined.")
    # Explicit adversarial contract fixture overrides, not purported parser gold.
    for c in unknown["report_payload"]["claims"]:
        c.update(polarity="unknown", certainty="uncertain", normalization_status="partially_normalized")
    add("historical", "Previously AF.")
    add("unspecified", "AF.")
    uncertain = add("uncertain_time", "AF.")
    for c in uncertain["report_payload"]["claims"]: c["temporal_context"] = "uncertain"
    partial = add("partial_normalization", "AF.")
    partial["report_payload"]["claims"][0]["normalization_status"] = "partially_normalized"
    add("generic_tachycardia", "Tachycardia.")
    add("generic_bradycardia", "Bradycardia.")
    add("irregular", "Irregular rhythm.")
    add("st_t", "ST depression and T-wave abnormalities.")
    add("unknown_finding", "Unclassified waveform pattern.")
    add("repeated", "AF. AF.")
    add("opposing_assertions", "AF. No AF.")
    nested = add("definite_unsafe_scope", "AF is not necessarily absent from this draft.")
    # Ensure a structurally valid definite enum cannot bypass raw wording review.
    for c in nested["report_payload"]["claims"]:
        if c["finding"] is not None: c.update(polarity="positive", certainty="definite")
    add("metatext", "AF is mentioned in the preliminary report.")
    add("inherited_context", "HISTORY:\nAF\nCURRENT:\nSinus rhythm")
    add("coordination", "No AF or sinus tachycardia.")
    add("attributes", "Mild AF in V2 at 80 bpm.")
    add("unavailable", "AF.", evidence="unavailable")
    add("invalid_input", "AF.", evidence="invalid_input")
    add("unsupported_input", "AF.", evidence="unsupported_input")
    add("unreliable_time", "Current AF.", evidence="unreliable_time")
    add("source_attested_time", "Current AF.", evidence="attested_time")
    empty = add("empty_report", "")
    empty["expected_outcome"] = "no_claims_abstaining"
    for case in cases:
        case["association"] = fixture_association(case["report_payload"], fixtures[case["evidence_fixture"]], case["case_id"])
    attested = next(c for c in cases if c["case_id"] == "source_attested_time")
    for kind in ["patient", "acquisition"]:
        attested["association"][kind + "_identity"] = dict(status="source_attested", namespace="synthetic:" + kind,
            report_identity="synthetic-" + kind + "-1", ecg_identity="synthetic-" + kind + "-1",
            source=attested["association"]["association_source"], reason="Fictitious caller source attestation, not independently authenticated")
    for name in ["mismatched_report", "mismatched_evidence", "missing_association", "stale_source_hash", "ambiguous_association"]:
        case = deepcopy(next(c for c in cases if c["case_id"] == "unspecified"))
        case.update(case_id=name, expected_outcome="rejected")
        if name == "mismatched_report": case["association"]["report_id"] = "wrong-report"
        if name == "mismatched_evidence": case["association"]["evidence_id"] = "wrong-evidence"
        if name == "missing_association": case["association"] = None
        if name == "stale_source_hash": case["association"]["report_payload"]["canonical_sha256"] = "0" * 64
        if name == "ambiguous_association": case["association"] = [case["association"], deepcopy(case["association"])]
        cases.append(case)
    return dict(synthetic_only=True, no_real_report_text=True, no_clinical_gold=True,
        note="Integration fixtures use unchanged parser output with explicit adversarial metadata overrides; not a parser accuracy benchmark. Association declarations are fictitious caller assertions.",
        evidence_fixtures=fixtures, cases=cases)


def run(output_dir):
    output_dir = Path(output_dir).resolve()
    if output_dir != ROOT / "artifacts/phase42" and (ROOT / ".tmp").resolve() not in output_dir.parents:
        raise ValueError("Output must be artifacts/phase42 or a project .tmp child")
    examples = build_examples()
    results = []
    for case in examples["cases"]:
        report, evidence = case["report_payload"], examples["evidence_fixtures"][case["evidence_fixture"]]
        before = payload_hash(dict(report=report, evidence=evidence, association=case["association"]))
        try:
            record = integrate_report_ecg(report, evidence, case["association"], migrate_v11=case["migrate_v11"])
        except (ValueError, TypeError) as exc:
            if case["expected_outcome"] != "rejected": raise
            results.append(dict(case_id=case["case_id"], outcome="rejected", error_type=type(exc).__name__))
        else:
            if record.overall_status != case["expected_outcome"]:
                raise ValueError("Unexpected integration outcome: " + case["case_id"])
            validate_integration_sources(record.model_dump(mode="json"), report, evidence)
            repeat = integrate_report_ecg(report, evidence, case["association"], migrate_v11=case["migrate_v11"])
            if serialize_integration(repeat) != serialize_integration(record): raise ValueError("Nondeterministic integration")
            results.append(dict(case_id=case["case_id"], outcome=record.overall_status, integration=record.model_dump(mode="json")))
        if before != payload_hash(dict(report=report, evidence=evidence, association=case["association"])):
            raise ValueError("Source payload mutation")
    schema = ReportECGIntegration.model_json_schema()
    schema.update({"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "urn:cardioguard:report-ecg-integration:1.0",
                   "$comment": "Structural schema; validate_report_ecg_integration checks internal invariants and content hashes. validate_integration_sources additionally binds both independently validated original payloads and policy results. Caller assertions are not authentication or clinical verification."})
    products = {"integration.schema.json": schema, "synthetic_integration_examples.json": examples,
                "integration_results.json": dict(synthetic_only=True, clinical_verdicts=False, results=results)}
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, value in products.items():
        (output_dir / name).write_text(json.dumps(value, indent=2, ensure_ascii=True, sort_keys=True, allow_nan=False), encoding="utf-8")
    records = [r["integration"] for r in results if "integration" in r]
    claims = [c for r in records for c in r["claims"]]
    return dict(cases=len(results), integrated_records=len(records), rejected=len(results)-len(records), claims=len(claims),
        candidates=sum(c["candidate"] is not None for c in claims), unsupported=sum(c["eligibility"] == "unsupported" for c in claims),
        unavailable=sum(c["eligibility"] == "unavailable" for c in claims), ineligible=sum(c["eligibility"] == "ineligible" for c in claims),
        all_review_required=all(c["review_required"] for c in claims), all_automatic_comparisons_blocked=all(not c["automatic_comparison_allowed"] for c in claims),
        source_payloads_unchanged=True, deterministic=True, clinical_verdicts=False, model_execution=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/phase42")
    print(json.dumps(run(parser.parse_args().output_dir), indent=2))
