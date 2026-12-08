"""Independent validation, explicit source binding and mandatory abstention."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest
from pydantic import ValidationError

from cardioguard.integration_contract import (
    ReportECGIntegration, payload_hash, serialize_integration, validate_report_ecg_integration,
)
from cardioguard.report_ecg_integration import (
    IntegrationInputError, integrate_report_ecg, validate_integration_sources,
)

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "artifacts/phase42"
DATA = json.loads((FOLDER / "synthetic_integration_examples.json").read_text())
RESULTS = {r["case_id"]: r for r in json.loads((FOLDER / "integration_results.json").read_text())["results"]}


def inputs(case_id="unspecified"):
    case = deepcopy(next(c for c in DATA["cases"] if c["case_id"] == case_id))
    return case["report_payload"], deepcopy(DATA["evidence_fixtures"][case["evidence_fixture"]]), case["association"]


def rebind(report, evidence, association):
    association["report_payload"]["canonical_sha256"] = payload_hash(report)
    association["evidence_payload"]["canonical_sha256"] = payload_hash(evidence)
    return association


def record_for(case_id="unspecified"):
    r, e, a = inputs(case_id)
    case = next(c for c in DATA["cases"] if c["case_id"] == case_id)
    return integrate_report_ecg(r, e, a, migrate_v11=case["migrate_v11"])


@pytest.mark.parametrize("case", DATA["cases"], ids=[c["case_id"] for c in DATA["cases"]])
def test_every_synthetic_case_is_reproducible_source_bound_and_non_mutating(case):
    report, evidence, association = inputs(case["case_id"])
    before = deepcopy((report, evidence, association))
    if case["expected_outcome"] == "rejected":
        with pytest.raises((TypeError, ValueError)):
            integrate_report_ecg(report, evidence, association, migrate_v11=case["migrate_v11"])
    else:
        record = integrate_report_ecg(report, evidence, association, migrate_v11=case["migrate_v11"])
        assert record.model_dump(mode="json") == RESULTS[case["case_id"]]["integration"]
        assert record.overall_status == case["expected_outcome"]
        assert validate_integration_sources(record.model_dump(mode="json"), report, evidence) == record
        assert record.automatic_comparison_allowed is False and record.review_required is True
        assert all(c.review_required and not c.automatic_comparison_allowed for c in record.claims)
        assert serialize_integration(record) == serialize_integration(integrate_report_ecg(report, evidence, association, migrate_v11=case["migrate_v11"]))
    assert (report, evidence, association) == before


@pytest.mark.parametrize("version", ["1.1", "1.2"])
def test_four_exact_targets_preserve_polarity_certainty_score_and_source(version):
    record = record_for("v" + version.replace(".", "") + "_four_targets")
    expected = {"sinus_rhythm": ("SR", 61), "atrial_fibrillation": ("AFIB", 4),
                "sinus_tachycardia": ("STACH", 62), "sinus_bradycardia": ("SBRAD", 59)}
    report, evidence, _ = inputs("v" + version.replace(".", "") + "_four_targets")
    assert len(record.claims) == 4
    for claim, source in zip(record.claims, report["claims"]):
        assert (claim.candidate.model_class, claim.candidate.class_index) == expected[claim.finding]
        assert claim.candidate.raw_probability == evidence["scores"][claim.candidate.class_index]["raw_probability"]
        for field in ["claim_id", "original_text", "source_start", "source_end", "finding", "polarity", "certainty", "normalization_status"]:
            assert getattr(claim, field) == source[field]
        assert record.evidence.preprocessing_sha256 == payload_hash(evidence["preprocessing"])
        assert record.evidence.model_weights.model_dump() == evidence["model"]["weights"]


@pytest.mark.parametrize("which", ["report", "evidence"])
@pytest.mark.parametrize("version", [None, "0.9", "2.0", 1.0, False, []])
def test_both_input_families_reject_missing_or_unsupported_versions(which, version):
    report, evidence, association = inputs()
    target = report if which == "report" else evidence
    if version is None: target.pop("schema_version")
    else: target["schema_version"] = version
    with pytest.raises(IntegrationInputError) as error:
        integrate_report_ecg(report, evidence, association)
    assert which in error.value.errors


def test_both_validators_execute_independently_even_when_both_inputs_fail(monkeypatch):
    import cardioguard.report_ecg_integration as module
    report, evidence, association = inputs()
    report.pop("schema_version"); evidence.pop("schema_version")
    called = []
    report_validator, evidence_validator = module.validate_report_claims, module.validate_ecg_evidence

    def validate_report(payload):
        called.append("report"); return report_validator(payload)

    def validate_evidence(payload):
        called.append("evidence"); return evidence_validator(payload)

    monkeypatch.setattr(module, "validate_report_claims", validate_report)
    monkeypatch.setattr(module, "validate_ecg_evidence", validate_evidence)
    with pytest.raises(IntegrationInputError) as exc:
        module.integrate_report_ecg(report, evidence, association)
    assert called == ["report", "evidence"]
    assert set(exc.value.errors) == {"report", "evidence"}


@pytest.mark.parametrize("change", ["nested_version", "source_offset", "missing_claim_metadata", "missing_target", "target_mapping", "target_score", "quality", "input_contradiction"])
def test_invalid_source_contracts_are_never_repaired(change):
    report, evidence, association = inputs()
    if change == "nested_version": report["claims"][0]["schema_version"] = "1.1"
    if change == "source_offset": report["claims"][0]["source_start"] += 1
    if change == "missing_claim_metadata": report["claims"][0].pop("temporal_context")
    if change == "missing_target": evidence["approved_targets"].pop()
    if change == "target_mapping": evidence["approved_targets"][0]["class_index"] = 5
    if change == "target_score": evidence["approved_targets"][0]["raw_probability"] = 0.9
    if change == "quality": evidence["signal_quality"]["status"] = "passed"
    if change == "input_contradiction": evidence["signal"]["nan_values"] = 1
    before = deepcopy((report, evidence))
    with pytest.raises(IntegrationInputError):
        integrate_report_ecg(report, evidence, association)
    assert (report, evidence) == before


def test_explicit_migration_and_no_automatic_migration_preserve_original_source():
    report, evidence, association = inputs("v11_four_targets")
    original = deepcopy(report)
    legacy = integrate_report_ecg(report, evidence, association)
    upgraded = integrate_report_ecg(report, evidence, association, migrate_v11=True)
    assert legacy.report.effective_schema_version == "1.1"
    assert all(c.temporal_context is None and c.temporal_metadata == "not_represented_v11" for c in legacy.claims)
    assert upgraded.report.source_schema_version == "1.1" and upgraded.report.effective_schema_version == "1.2"
    assert upgraded.report.effective_parser_version == "v1.1-upgrade"
    assert upgraded.report.original_migration_parser == "rules-0.1.0"
    assert all(c.temporal_context == "uncertain" and c.temporal_metadata == "unassessed_migration" for c in upgraded.claims)
    assert all("migrated_time_unassessed" in c.review_reasons for c in upgraded.claims)
    assert report == original
    assert upgraded.association.report_payload.canonical_sha256 == payload_hash(original)
    with pytest.raises(ValueError, match="original v1.1"):
        integrate_report_ecg(*inputs(), migrate_v11=True)
    with pytest.raises(TypeError, match="boolean"):
        integrate_report_ecg(report, evidence, association, migrate_v11="true")


def test_external_migration_may_not_claim_assessed_current_time():
    report, evidence, association = inputs("already_migrated")
    report["claims"][0]["temporal_context"] = "current"
    rebind(report, evidence, association)
    with pytest.raises(ValueError, match="Migration cannot assess time"):
        integrate_report_ecg(report, evidence, association)


@pytest.mark.parametrize("field", ["report_id", "evidence_id", "ecg_record_id"])
def test_explicit_id_mismatch_rejected_even_if_other_context_matches(field):
    report, evidence, association = inputs()
    association[field] = "different-identity"
    with pytest.raises(ValueError, match="identity mismatch"):
        integrate_report_ecg(report, evidence, association)


@pytest.mark.parametrize("change", ["missing_association", "two_associations", "missing_source", "blank_reference", "invalid_hash", "stale_report_hash", "stale_evidence_hash", "shared_reference"])
def test_missing_ambiguous_or_invalid_identity_provenance_is_rejected(change):
    report, evidence, association = inputs()
    if change == "missing_association": association = None
    if change == "two_associations": association = [association, deepcopy(association)]
    if change == "missing_source": association.pop("association_source")
    if change == "blank_reference": association["report_payload"]["reference"] = " "
    if change == "invalid_hash": association["association_source"]["sha256"] = "not-sha256"
    if change == "stale_report_hash": association["report_payload"]["canonical_sha256"] = "0" * 64
    if change == "stale_evidence_hash": association["evidence_payload"]["canonical_sha256"] = "0" * 64
    if change == "shared_reference": association["report_payload"]["reference"] = association["evidence_payload"]["reference"]
    with pytest.raises(ValueError): integrate_report_ecg(report, evidence, association)


@pytest.mark.parametrize("kind", ["patient", "acquisition"])
def test_source_attestation_requires_same_namespace_ids_and_rejects_conflict(kind):
    report, evidence, association = inputs("source_attested_time")
    association[kind + "_identity"]["report_identity"] = "conflicting-id"
    with pytest.raises(ValueError, match="Conflicting"):
        integrate_report_ecg(report, evidence, association)
    report, evidence, association = inputs("source_attested_time")
    association[kind + "_identity"]["source"] = None
    with pytest.raises(ValueError, match="attestation requires"):
        integrate_report_ecg(report, evidence, association)


def test_patient_and_acquisition_identity_remain_distinct_unverified_relationships():
    missing = record_for()
    assert missing.association.patient_identity.status == missing.association.acquisition_identity.status == "unavailable"
    assert "patient_identity_unavailable" in missing.abstention_reasons
    assert "acquisition_identity_unavailable" in missing.abstention_reasons
    asserted = record_for("source_attested_time")
    assert asserted.record_relationship == "caller_asserted_unverified"
    assert "patient_identity_caller_attested_unverified" in asserted.abstention_reasons
    assert "acquisition_identity_caller_attested_unverified" in asserted.abstention_reasons
    assert asserted.temporal_compatibility == "unassessed" and asserted.automatic_comparison_allowed is False


def test_patient_conflict_with_explicit_evidence_metadata_rejected():
    report, evidence, association = inputs("source_attested_time")
    evidence["record"]["patient_id"] = "actual-explicit-patient"
    rebind(report, evidence, association)
    with pytest.raises(ValueError, match="patient identity conflicts"):
        integrate_report_ecg(report, evidence, association)


@pytest.mark.parametrize("case_id", ["generic_tachycardia", "generic_bradycardia", "irregular", "st_t", "unknown_finding"])
def test_unknown_generic_and_st_t_wording_never_gets_fuzzy_target_mapping(case_id):
    for claim in record_for(case_id).claims:
        assert claim.finding is None and claim.candidate is None and claim.eligibility == "unsupported"
        assert "unsupported_finding" in claim.review_reasons


@pytest.mark.parametrize("case_id,reason", [
    ("possible", "linguistic_uncertainty"), ("unknown_polarity", "unknown_polarity"),
    ("partial_normalization", "incomplete_normalization"), ("repeated", "repeated_finding_or_assertion"),
    ("opposing_assertions", "opposing_polarities_for_same_finding"), ("definite_unsafe_scope", "ambiguous_negation_or_scope"),
    ("metatext", "report_metatext_or_unknown_status"), ("inherited_context", "inherited_context_requires_review"),
    ("coordination", "overlapping_claim_spans"), ("attributes", "attributes_outside_model_scope"),
])
def test_review_gate_flags_identifiable_risk_without_reinterpreting_claims(case_id, reason):
    record = record_for(case_id)
    assert any(reason in c.review_reasons for c in record.claims)
    assert all("parser_review_required" in c.review_reasons for c in record.claims)


def test_definite_claim_never_bypasses_default_or_detected_unsafe_wording_review():
    for case_id in ["unspecified", "definite_unsafe_scope", "source_attested_time"]:
        record = record_for(case_id)
        definite = [c for c in record.claims if c.certainty == "definite"]
        assert definite
        assert all(c.review_required and c.eligibility != "eligible" and not c.automatic_comparison_allowed for c in definite)


@pytest.mark.parametrize("case_id,expected", [("historical", "historical"), ("unspecified", "unspecified"),
    ("uncertain_time", "uncertain"), ("already_migrated", "uncertain"), ("source_attested_time", "current")])
def test_claim_time_is_preserved_and_never_resolves_temporal_compatibility(case_id, expected):
    record = record_for(case_id)
    assert all(c.temporal_context == expected and c.temporal_compatibility == "unassessed" for c in record.claims)
    assert record.temporal_compatibility == "unassessed"
    assert "temporal_applicability_unassessed" in record.abstention_reasons


def test_missing_and_synthetic_attested_timestamps_do_not_create_alignment():
    missing = record_for("unspecified")
    assert missing.evidence.recording_time.timestamp is None
    assert missing.evidence.recording_time.interval_start is None
    attested = record_for("source_attested_time")
    assert attested.is_synthetic and attested.evidence.recording_time.status == "available"
    assert "recording_time_does_not_establish_claim_alignment" in attested.abstention_reasons
    report, evidence, association = inputs("source_attested_time")
    association["origin"] = "caller_asserted"
    with pytest.raises(ValueError, match="Synthetic evidence"):
        integrate_report_ecg(report, evidence, association)


@pytest.mark.parametrize("case_id", ["unavailable", "invalid_input", "unsupported_input"])
def test_missing_output_never_becomes_zero_or_negative_evidence(case_id):
    record = record_for(case_id)
    claim = record.claims[0]
    assert claim.candidate.raw_probability is None and claim.eligibility == "unavailable"
    assert claim.candidate.status == "vocabulary_match_score_unavailable"
    assert "model_output_unavailable" in claim.abstention_reasons
    assert record.evidence.input_validation in ("invalid", "unsupported", "unavailable")


def test_high_low_or_middle_score_has_no_effect_on_eligibility_or_review():
    report, evidence, association = inputs()
    statuses = []
    for probability in [0.0, 0.5, 1.0]:
        evidence["scores"][4]["raw_probability"] = evidence["approved_targets"][0]["raw_probability"] = probability
        rebind(report, evidence, association)
        record = integrate_report_ecg(report, evidence, association)
        c = record.claims[0]
        assert c.candidate.raw_probability == probability
        statuses.append((c.eligibility, c.review_required, c.abstention_reasons))
        assert record.evidence.calibration == record.evidence.signal_quality == record.evidence.clinical_diagnostic_validity == "unassessed"
    assert statuses[0] == statuses[1] == statuses[2]
    low_negative = record_for("negative_low_raw").claims[0]
    assert low_negative.polarity == "negative" and low_negative.candidate.raw_probability == 0.0


def test_repeated_and_opposing_assertions_are_never_merged_or_resolved():
    for name in ["repeated", "opposing_assertions"]:
        record = record_for(name)
        report, _, _ = inputs(name)
        assert len(record.claims) == len(report["claims"]) == 2
        assert [c.polarity for c in record.claims] == [c["polarity"] for c in report["claims"]]
        assert [c.claim_id for c in record.claims] == [c["claim_id"] for c in report["claims"]]


def test_missing_optional_fields_are_hashed_exactly_without_changing_source_payload():
    report, evidence, association = inputs()
    report["claims"][0].pop("severity")
    rebind(report, evidence, association)
    before = deepcopy(report)
    record = integrate_report_ecg(report, evidence, association)
    assert report == before and "severity" not in report["claims"][0]
    assert record.association.report_payload.canonical_sha256 == payload_hash(before)


def test_identity_is_not_inferred_from_report_text_or_matching_paths():
    from cardioguard.report_parser import parse_report
    report, evidence, association = inputs()
    report = parse_report("Patient 123. AF.", report_id=report["report_id"], schema_version="1.2").model_dump(mode="json")
    rebind(report, evidence, association)
    record = integrate_report_ecg(report, evidence, association)
    assert record.association.patient_identity.report_identity is None
    assert record.association.patient_identity.ecg_identity is None
    assert record.record_relationship == "caller_asserted_unverified"


@pytest.mark.parametrize("evidence", json.loads((ROOT / "artifacts/phase41/adapted_saved_evidence.json").read_text())["evidence"], ids=lambda e: e["record"]["ecg_id"])
def test_existing_saved_evidence_is_compatible_only_with_explicit_fictitious_report_association(evidence):
    report, _, association = inputs()
    association.update(evidence_id=evidence["evidence_id"], ecg_record_id=evidence["record"]["ecg_id"])
    rebind(report, evidence, association)
    before = deepcopy(evidence)
    record = integrate_report_ecg(report, evidence, association)
    assert record.is_synthetic  # the report/association is fictional, not a real patient report
    assert record.evidence.evidence_origin == "saved_inference"
    assert record.claims[0].candidate.raw_probability == evidence["scores"][4]["raw_probability"]
    assert record.evidence.recording_time.status == "unknown"
    assert evidence == before and record.automatic_comparison_allowed is False


def test_source_validation_rejects_forged_values_even_after_an_attacker_rehashes_record():
    report, evidence, association = inputs()
    data = integrate_report_ecg(report, evidence, association).model_dump(mode="json")
    data["claims"][0]["candidate"]["raw_probability"] = 0.8
    with pytest.raises(ValueError, match="content hash"):
        validate_report_ecg_integration(data)
    data["integration_id"] = "integration1:" + payload_hash({k: v for k, v in data.items() if k != "integration_id"})
    validate_report_ecg_integration(data)  # content digest is integrity, not authentication
    with pytest.raises(ValueError, match="differs from source"):
        validate_integration_sources(data, report, evidence)


@pytest.mark.parametrize("field", ["verification_status", "confidence", "clinical_verdict", "harm_score"])
def test_clinical_verdict_fields_cannot_be_added_at_root_or_claim(field):
    data = record_for().model_dump(mode="json")
    for target in [data, data["claims"][0]]:
        target[field] = "supported"
        with pytest.raises(ValidationError): validate_report_ecg_integration(data)
        target.pop(field)


@pytest.mark.parametrize("change", ["schema_version", "eligible", "review_false", "missing_parser_gate", "known_temporal", "calibrated", "bad_model", "wrong_candidate"])
def test_integration_cannot_upgrade_readiness_or_corrupt_mapping(change):
    data = record_for().model_dump(mode="json")
    if change == "schema_version": data["schema_version"] = "2.0"
    if change == "eligible": data["claims"][0]["eligibility"] = "eligible"
    if change == "review_false": data["claims"][0]["review_required"] = False
    if change == "missing_parser_gate": data["claims"][0]["review_reasons"].remove("parser_review_required")
    if change == "known_temporal": data["temporal_compatibility"] = "compatible"
    if change == "calibrated": data["evidence"]["calibration"] = "passed"
    if change == "bad_model": data["evidence"]["model_weights"]["sha256"] = "0" * 64
    if change == "wrong_candidate": data["claims"][0]["candidate"]["class_index"] = 5
    with pytest.raises(ValidationError): validate_report_ecg_integration(data)


def test_no_verdict_keys_and_no_full_original_payload_duplication():
    forbidden = {"verification_status", "prediction", "confidence", "harm_score", "clinical_verdict", "original_report", "scores"}

    def visit(value):
        if isinstance(value, dict):
            assert not forbidden & value.keys()
            for item in value.values(): visit(item)
        elif isinstance(value, list):
            for item in value: visit(item)

    for result in RESULTS.values():
        if "integration" in result: visit(result["integration"])


def test_generated_schema_and_repeat_products_are_exact(tmp_path):
    schema = json.loads((FOLDER / "integration.schema.json").read_text())
    assert schema.pop("$schema").endswith("2020-12/schema")
    assert schema.pop("$id") == "urn:cardioguard:report-ecg-integration:1.0"
    assert "validate_integration_sources" in schema.pop("$comment")
    assert schema == ReportECGIntegration.model_json_schema()
    spec = importlib.util.spec_from_file_location("phase42_examples", ROOT / "scripts/evaluate_report_ecg_integration.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    summary = module.run(tmp_path / "phase42-repeat")
    assert summary["all_automatic_comparisons_blocked"] and summary["source_payloads_unchanged"]
    for path in (tmp_path / "phase42-repeat").iterdir(): assert path.read_bytes() == (FOLDER / path.name).read_bytes()
    with pytest.raises(ValueError, match="Output must"):
        module.run(ROOT / "artifacts/phase41")


def test_integration_imports_no_parser_or_neural_runtime():
    result = subprocess.run([sys.executable, "-c", "import sys; import cardioguard.report_ecg_integration; assert not {'torch','fastai','sklearn','wfdb','cardioguard.report_parser'} & set(sys.modules)"], capture_output=True, text=True, cwd=ROOT)
    assert result.returncode == 0, result.stderr
