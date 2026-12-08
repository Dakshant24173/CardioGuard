"""Engineering outcomes, literal preservation and full source-bound abstention."""
from collections import Counter
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest
from pydantic import ValidationError

from cardioguard.comparison_contract import (
    BLOCKED_OUTCOMES, OUTCOMES, EvidenceComparison, explain_claim,
    reason_explanation, serialize_comparison, validate_evidence_comparison,
)
from cardioguard.evidence_comparison import compare_evidence, validate_comparison_sources
from cardioguard.integration_contract import BASE_ABSTENTION, payload_hash

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "artifacts/phase43"
DATA = json.loads((FOLDER / "synthetic_comparison_examples.json").read_text())
RESULTS = {r["case_id"]: r for r in json.loads((FOLDER / "comparison_results.json").read_text())["results"]}


def inputs(name="unspecified"):
    case = deepcopy(next(c for c in DATA["cases"] if c["case_id"] == name))
    return case["integration_payload"], case["report_payload"], deepcopy(DATA["evidence_fixtures"][case["evidence_fixture"]]), case["integration_reference"]


def compare(name="unspecified"):
    integration, report, evidence, reference = inputs(name)
    return compare_evidence(integration, report, evidence, integration_reference=reference)


def rehash_comparison(payload):
    payload["comparison_id"] = "comparison1:" + payload_hash({k: v for k, v in payload.items() if k != "comparison_id"})


@pytest.mark.parametrize("case", DATA["cases"], ids=[c["case_id"] for c in DATA["cases"]])
def test_all_dedicated_cases_repeat_and_preserve_source_payloads(case):
    integration, report, evidence, reference = inputs(case["case_id"])
    before = deepcopy((integration, report, evidence))
    if case["expected_outcome"] == "rejected":
        with pytest.raises((TypeError, ValueError)):
            compare_evidence(integration, report, evidence, integration_reference=reference)
    else:
        record = compare_evidence(integration, report, evidence, integration_reference=reference)
        assert record.model_dump(mode="json") == RESULTS[case["case_id"]]["comparison"]
        assert validate_comparison_sources(record.model_dump(mode="json"), integration, report, evidence) == record
        assert record.source_integration.canonical_sha256 == payload_hash(integration)
        assert record.source_integration.integration_id == integration["integration_id"]
        assert record.report.report_id == report["report_id"] and record.evidence.evidence_id == evidence["evidence_id"]
        assert serialize_comparison(record) == serialize_comparison(compare_evidence(integration, report, evidence, integration_reference=reference))
        assert len(record.claims) == len(integration["claims"])
        for index, observation in enumerate(record.claims):
            assert observation.source_claim.model_dump(mode="json") == integration["claims"][index]
            assert observation.source_claim_pointer == "/claims/" + str(index)
            assert observation.clinical_verdict is None and observation.not_a_clinical_verdict
    assert (integration, report, evidence) == before


def test_four_exact_targets_and_original_raw_scores():
    record = compare("v12_four_targets")
    expected = {"atrial_fibrillation": ("AFIB", 4), "sinus_bradycardia": ("SBRAD", 59),
                "sinus_rhythm": ("SR", 61), "sinus_tachycardia": ("STACH", 62)}
    assert {c.source_claim.finding for c in record.claims} == set(expected)
    for observation in record.claims:
        target = observation.source_claim.candidate
        assert (target.model_class, target.class_index) == expected[observation.source_claim.finding]
        assert target.raw_probability == 0.2
        assert observation.candidate_evidence_observation == "candidate_evidence_observed"


def test_positive_and_negative_afib_keep_same_082_presence_score_without_inversion():
    positive, negative = compare("afib_positive_082").claims[0], compare("afib_negative_082").claims[0]
    assert positive.source_claim.polarity == "positive" and negative.source_claim.polarity == "negative"
    assert positive.source_claim.candidate.raw_probability == negative.source_claim.candidate.raw_probability == 0.82
    assert positive.outcomes == negative.outcomes
    for record in [positive, negative]:
        assert "unchanged raw presence score 0.82" in record.explanation
        assert record.clinical_verdict is None and record.comparison_eligibility == "comparison_ineligible"


@pytest.mark.parametrize("name", ["positive_high_raw", "negative_low_raw", "afib_positive_082", "afib_negative_082"])
def test_score_magnitude_does_not_produce_support_contradiction_or_confidence(name):
    record = compare(name)
    claim = record.claims[0]
    assert claim.outcomes == ["candidate_evidence_observed"] + BLOCKED_OUTCOMES
    assert claim.clinical_verdict is None and record.automatic_clinical_comparisons == 0
    assert "not a probability of clinical correctness" in claim.explanation
    assert record.evidence.calibration == "unassessed"
    assert "confidence" not in claim.source_claim.candidate.model_dump()


@pytest.mark.parametrize("name", ["generic_tachycardia", "generic_bradycardia", "irregular", "st_t", "unknown_finding"])
def test_unsupported_claims_stay_unsupported_with_otherwise_available_ecg_evidence(name):
    record = compare(name)
    assert record.evidence.output_status == "available"
    for claim in record.claims:
        assert claim.source_claim.finding is None and claim.source_claim.candidate is None
        assert claim.candidate_evidence_observation == "unsupported_claim"
        assert claim.outcomes == ["unsupported_claim"] + BLOCKED_OUTCOMES
        assert "No exact approved target" in claim.explanation


@pytest.mark.parametrize("name,status", [("unavailable", "unavailable"), ("invalid_input", "invalid"), ("unsupported_input", "unsupported")])
def test_missing_evidence_never_becomes_zero_or_a_negative_finding(name, status):
    record = compare(name)
    claim = record.claims[0]
    assert claim.source_claim.candidate.raw_probability is None
    assert claim.candidate_evidence_observation == "candidate_evidence_unavailable"
    assert record.evidence.input_validation == status and record.evidence.output_status == "unavailable"
    assert "unavailable, not zero or a negative finding" in claim.explanation
    assert claim.source_claim.polarity == "positive"  # unchanged report wording, not a derived ECG negative


@pytest.mark.parametrize("name,certainty,polarity", [("possible", "possible", "positive"), ("unknown_polarity", "uncertain", "unknown"),
    ("afib_positive_082", "definite", "positive"), ("afib_negative_082", "definite", "negative")])
def test_assertion_semantics_remain_separate_from_model_scores(name, certainty, polarity):
    claim = compare(name).claims[0].source_claim
    assert claim.certainty == certainty and claim.polarity == polarity


@pytest.mark.parametrize("name,temporal", [("historical", "historical"), ("unspecified", "unspecified"), ("uncertain_time", "uncertain"),
    ("explicit_migration", "uncertain"), ("already_migrated", "uncertain"), ("source_attested_time", "current")])
def test_temporal_context_never_creates_currentness_or_compatibility(name, temporal):
    record = compare(name)
    assert all(c.source_claim.temporal_context == temporal for c in record.claims)
    assert record.temporal_compatibility == record.evidence.evidence_temporal_applicability == "unassessed"
    assert "temporal_applicability_unassessed" in record.inherited_root_blockers
    assert all(c.comparison_eligibility == "comparison_ineligible" for c in record.claims)


def test_v11_missing_time_and_mentions_remain_missing():
    record = compare("v11_four_targets")
    assert record.report.source_schema_version == record.report.effective_schema_version == "1.1"
    for observation in record.claims:
        claim = observation.source_claim
        assert claim.temporal_context is None and claim.mention_start is None and claim.mention_end is None
        assert claim.temporal_metadata == "not_represented_v11"


@pytest.mark.parametrize("name,reason", [("repeated", "repeated_finding_or_assertion"), ("opposing_assertions", "opposing_polarities_for_same_finding"),
    ("attributes", "attributes_outside_model_scope"), ("definite_unsafe_scope", "ambiguous_negation_or_scope"),
    ("metatext", "report_metatext_or_unknown_status"), ("inherited_context", "inherited_context_requires_review")])
def test_potential_discrepancies_are_review_observations_never_resolutions(name, reason):
    integration, _, _, _ = inputs(name)
    record = compare(name)
    assert len(record.claims) == len(integration["claims"])
    assert any(reason in [r.code for r in c.review_observations] for c in record.claims)
    assert all(c.source_claim.model_dump(mode="json") == source for c, source in zip(record.claims, integration["claims"]))
    assert all(c.clinical_verdict is None and c.review_required for c in record.claims)


def test_all_mandatory_and_claim_specific_blockers_have_human_explanations():
    for result in RESULTS.values():
        if "comparison" not in result: continue
        record = validate_evidence_comparison(result["comparison"])
        assert BASE_ABSTENTION.issubset(record.inherited_root_blockers)
        assert [r.code for r in record.root_restrictions] == record.inherited_root_blockers
        for claim in record.claims:
            assert [r.code for r in claim.restrictions] == claim.source_claim.abstention_reasons
            assert set(record.inherited_root_blockers).issubset(claim.source_claim.abstention_reasons)
            assert [r.code for r in claim.review_observations] == claim.source_claim.review_reasons
            assert all(r.explanation == reason_explanation(r.code) and r.explanation.strip() for r in claim.restrictions)
            assert claim.explanation == explain_claim(claim.source_claim)
    fallback = reason_explanation("future_unknown_restriction")
    assert "future_unknown_restriction" in fallback and "retained" in fallback and "review" in fallback


def test_source_attestation_never_authenticates_patient_or_acquisition():
    record = compare("source_attested_time")
    assert record.is_synthetic and record.patient_identity.status == record.acquisition_identity.status == "source_attested"
    assert record.record_relationship == "caller_asserted_unverified"
    for kind in ["patient", "acquisition"]:
        assert kind + "_identity_caller_attested_unverified" in record.inherited_root_blockers
    assert record.evidence.recording_time.status == "available" and record.temporal_compatibility == "unassessed"


def test_missing_claims_and_high_model_score_do_not_establish_omissions_or_absence():
    from cardioguard.report_ecg_integration import integrate_report_ecg
    integration, report, evidence, reference = inputs("empty_report")
    evidence["scores"][4]["raw_probability"] = evidence["approved_targets"][0]["raw_probability"] = 1.0
    association = deepcopy(integration["association"])
    association["evidence_payload"]["canonical_sha256"] = payload_hash(evidence)
    source = integrate_report_ecg(report, evidence, association).model_dump(mode="json")
    record = compare_evidence(source, report, evidence, integration_reference=reference)
    assert record.claims == [] and all(n == 0 for n in record.outcome_counts.values())
    assert record.overall_outcomes == BLOCKED_OUTCOMES
    assert record.report_coverage.status == "no_claims_provided"
    assert record.report_coverage.omitted_clinical_findings_assessed is False
    assert "does not establish absence" in record.report_coverage.explanation


def test_engineering_outcomes_coexist_and_counts_are_not_single_label_verdicts():
    record = compare("v12_four_targets")
    assert sum(record.outcome_counts.values()) == 4 * len(record.claims)
    assert record.outcome_counts["candidate_evidence_observed"] == len(record.claims)
    for state in BLOCKED_OUTCOMES: assert record.outcome_counts[state] == len(record.claims)
    assert record.overall_outcomes == BLOCKED_OUTCOMES


@pytest.mark.parametrize("version", [None, "2.0", "1.1", 1.0, False])
def test_comparison_versions_are_explicit_and_strict(version):
    data = compare().model_dump(mode="json")
    if version is None: data.pop("schema_version")
    else: data["schema_version"] = version
    with pytest.raises(ValueError): validate_evidence_comparison(data)


@pytest.mark.parametrize("change", ["policy", "source_id", "source_hash", "missing_association", "wrong_mapping", "wrong_score", "temporal_assumption", "source_report", "input_quality", "missing_target"])
def test_invalid_or_tampered_sources_never_produce_a_partial_comparison(change):
    integration, report, evidence, reference = inputs()
    if change == "policy": integration["policy_version"] = "unapproved-policy"
    if change == "source_id": integration["evidence"]["evidence_id"] = "another-evidence"
    if change == "source_hash": integration["association"]["report_payload"]["canonical_sha256"] = "0" * 64
    if change == "missing_association": integration.pop("association")
    if change == "wrong_mapping": integration["claims"][0]["candidate"]["class_index"] = 5
    if change == "wrong_score": integration["claims"][0]["candidate"]["raw_probability"] = 0.8
    if change == "temporal_assumption": integration["temporal_compatibility"] = "compatible"
    if change == "source_report": report["claims"][0]["polarity"] = "negative"
    if change == "input_quality": evidence["signal_quality"]["status"] = "passed"
    if change == "missing_target": evidence["approved_targets"].pop()
    integration["integration_id"] = "integration1:" + payload_hash({k: v for k, v in integration.items() if k != "integration_id"})
    with pytest.raises(ValueError): compare_evidence(integration, report, evidence, integration_reference=reference)


@pytest.mark.parametrize("change", ["score", "polarity", "certainty", "time", "explanation"])
def test_recomputed_comparison_hash_does_not_authenticate_altered_source_values(change):
    integration, report, evidence, reference = inputs()
    data = compare_evidence(integration, report, evidence, integration_reference=reference).model_dump(mode="json")
    claim = data["claims"][0]
    if change == "score": claim["source_claim"]["candidate"]["raw_probability"] = 0.8
    if change == "polarity": claim["source_claim"]["polarity"] = "negative"
    if change == "certainty": claim["source_claim"]["certainty"] = "possible"
    if change == "time": claim["source_claim"]["temporal_context"] = "current"
    if change == "explanation":
        claim["explanation"] = "The report is clinically correct."
        rehash_comparison(data)
        with pytest.raises(ValueError, match="explanation"):
            validate_evidence_comparison(data)
        return
    from cardioguard.integration_contract import ClaimIntegration
    claim["explanation"] = explain_claim(ClaimIntegration.model_validate(claim["source_claim"]))
    rehash_comparison(data)
    validate_evidence_comparison(data)  # a content digest does not establish source authenticity
    with pytest.raises(ValueError, match="differs from validated sources"):
        validate_comparison_sources(data, integration, report, evidence)


@pytest.mark.parametrize("change", ["missing_root_blocker", "missing_claim_blocker", "bad_pointer", "bad_outcomes", "bad_counts", "review_false", "automatic_true", "clinical_flag_false", "dataset_label", "omission_claim", "synthetic_flag_false", "candidate_availability", "claim_schema_pairing"])
def test_comparison_cannot_weaken_readiness_or_invent_observations(change):
    data = compare().model_dump(mode="json")
    if change == "missing_root_blocker": data["inherited_root_blockers"].remove("signal_quality_unassessed")
    if change == "missing_claim_blocker": data["claims"][0]["restrictions"].pop()
    if change == "bad_pointer": data["claims"][0]["source_claim_pointer"] = "/claims/9"
    if change == "bad_outcomes": data["claims"][0]["outcomes"].pop()
    if change == "bad_counts": data["outcome_counts"]["review_required"] = 0
    if change == "review_false": data["claims"][0]["review_required"] = False
    if change == "automatic_true": data["automatic_clinical_comparisons"] = 1
    if change == "clinical_flag_false": data["not_a_clinical_verdict"] = False
    if change == "dataset_label": data["dataset_reference"]["annotation_observation"] = {"AFIB": True}
    if change == "omission_claim": data["report_coverage"]["omitted_clinical_findings_assessed"] = True
    if change == "synthetic_flag_false": data["is_synthetic"] = False
    if change == "candidate_availability":
        data["evidence"].update(output_status="unavailable", preprocessing_sha256=None, inference_source_report=None)
    if change == "claim_schema_pairing": data["report"]["effective_schema_version"] = "1.1"
    rehash_comparison(data)
    with pytest.raises(ValueError): validate_evidence_comparison(data)


@pytest.mark.parametrize("verdict", ["supported", "contradicted", "uncertain"])
@pytest.mark.parametrize("target", ["root", "claim"])
def test_accidental_clinical_verdict_is_rejected_even_with_a_recomputed_digest(verdict, target):
    data = compare().model_dump(mode="json")
    node = data if target == "root" else data["claims"][0]
    node["clinical_verdict"] = verdict
    rehash_comparison(data)
    with pytest.raises(ValidationError): validate_evidence_comparison(data)


@pytest.mark.parametrize("field", ["confidence", "calibrated_confidence", "diagnosis", "harm_score"])
def test_extra_clinical_fields_are_forbidden(field):
    data = compare().model_dump(mode="json")
    data[field] = 0.9
    with pytest.raises(ValidationError): validate_evidence_comparison(data)


def test_dataset_reference_is_explicitly_unavailable_without_guessing_a_join():
    for result in RESULTS.values():
        if "comparison" in result:
            reference = result["comparison"]["dataset_reference"]
            assert reference["status"] == "unavailable" and reference["annotation_observation"] is None


def test_schema_and_dedicated_evaluation_repeat_exactly(tmp_path):
    schema = json.loads((FOLDER / "comparison.schema.json").read_text())
    assert schema.pop("$schema").endswith("2020-12/schema")
    assert schema.pop("$id") == "urn:cardioguard:evidence-comparison:1.0"
    assert "validate_comparison_sources" in schema.pop("$comment")
    assert schema == EvidenceComparison.model_json_schema()
    spec = importlib.util.spec_from_file_location("phase43_eval", ROOT / "scripts/evaluate_evidence_comparison.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    evaluation = module.run(tmp_path / "phase43-repeat")
    assert evaluation["cases"] == 44 and evaluation["claims"] == 42
    assert evaluation["automatic_clinical_comparisons"] == 0
    for path in (tmp_path / "phase43-repeat").iterdir(): assert path.read_bytes() == (FOLDER / path.name).read_bytes()
    with pytest.raises(ValueError, match="Output must"):
        module.run(ROOT / "artifacts/phase42")


def test_historical_before_change_manifest_remains_intact():
    manifest = json.loads((FOLDER / "preservation_manifest.json").read_text())
    assert manifest["captured_before_implementation"] and manifest["existing_file_count"] == len(manifest["sha256"])
    allowed = set(manifest["allowed_existing_document_updates"])
    for name, expected in manifest["sha256"].items():
        if name not in allowed: assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name


def test_production_comparison_imports_no_parser_model_or_dataset_runtime():
    result = subprocess.run([sys.executable, "-c", "import sys; import cardioguard.evidence_comparison; assert not {'torch','fastai','sklearn','wfdb','cardioguard.report_parser','cardioguard.dataset'} & set(sys.modules)"], capture_output=True, text=True, cwd=ROOT)
    assert result.returncode == 0, result.stderr
