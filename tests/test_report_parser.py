"""Synthetic text only; no clinical truth labels or ECG-model inputs."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest
from pydantic import ValidationError

from cardioguard.claim_schema import ReportClaim, ReportClaims
from cardioguard.report_parser import parse_report
from cardioguard.schemas import Claim as LegacyClaim, ReportClaims as LegacyReportClaims
from test_support.phase31 import frozen_source_scope

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = json.loads((Path(__file__).parent / "fixtures/phase31_synthetic_reports.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("fixture", FIXTURES, ids=[f["id"] for f in FIXTURES])
def test_synthetic_report(fixture):
    report = parse_report(fixture["text"])
    assert report.original_report == fixture["text"]
    assert len(report.claims) == len(fixture["claims"])
    for claim, expected in zip(report.claims, fixture["claims"]):
        for field, value in expected.items():
            assert getattr(claim, field) == value, (fixture["id"], field, claim.model_dump())
        assert report.original_report[claim.source_start:claim.source_end] == claim.original_text
        assert claim.schema_version == "1.1"
    assert len({c.claim_id for c in report.claims}) == len(report.claims)


@pytest.mark.parametrize("invalid", [None, 12, True, b"AF", ["AF"], {"report":"AF"}])
def test_malformed_input_is_not_coerced(invalid):
    with pytest.raises(TypeError): parse_report(invalid)


@pytest.mark.parametrize("invalid", ["AF\x00", "\x08AF", "\ud800"])
def test_malformed_text_is_rejected_explicitly(invalid):
    with pytest.raises(ValueError): parse_report(invalid)


@pytest.mark.parametrize("invalid", [12, True, [], "", "  "])
def test_malformed_report_id(invalid):
    with pytest.raises((TypeError, ValueError)): parse_report("AF", report_id=invalid)


def test_exact_unicode_offsets_and_whitespace_preservation():
    text = "  🫀 Sinus rhythm; No AF.  "
    report = parse_report(text, report_id="synthetic-unicode")
    assert report.original_report == text
    assert report.claims[0].source_start == 2
    assert report.claims[0].original_text == "🫀 Sinus rhythm;"
    assert report.claims[1].original_text == "No AF."
    assert report.claims[1].source_start == text.index("No AF")
    assert report.claims[1].source_end == len(text)-2
    assert report.claims[0].source_end != len(report.claims[0].original_text.encode("utf-8"))+2


def test_reproducible_identifiers_serialization_and_nullable_fields():
    text = "Sinus rhythm."
    first, second = parse_report(text), parse_report(text)
    assert first.model_dump_json() == second.model_dump_json()
    assert first.report_id == "report_"+hashlib.sha256(text.encode()).hexdigest()
    assert first.claims[0].claim_id == "claim_0001_0_13"
    assert ReportClaims.model_validate_json(first.model_dump_json()) == first
    for field in ["severity", "location", "rate_or_qualifier", "lead_localization"]:
        assert getattr(first.claims[0], field) is None


def test_shared_scope_retains_original_cues_with_overlapping_spans():
    text = "No AF or sinus tachycardia."
    claims = parse_report(text).claims
    assert [c.original_text for c in claims] == [text, text]
    assert all(c.source_start == 0 and c.source_end == len(text) for c in claims)
    assert claims[0].claim_id != claims[1].claim_id


def test_attributes_are_not_propagated_to_a_different_finding():
    claims = parse_report("Possible AF, mild ST depression in V2.").claims
    assert len(claims) == 2
    assert claims[0].finding == "atrial_fibrillation"
    assert claims[0].severity is None and claims[0].location is None
    assert claims[1].finding is None and claims[1].severity == "mild" and claims[1].location == "V2"
    assert all(c.certainty == "possible" for c in claims)
    claims = parse_report("Possible AF or sinus rhythm at 75 bpm.").claims
    assert claims[0].rate_or_qualifier is None
    assert claims[1].rate_or_qualifier == "75 bpm"


def test_unknown_meaningful_phrase_is_not_discarded():
    text = "AF; Polymorphic ventricular ectopy; mild ST depression in V2."
    report = parse_report(text)
    assert len(report.claims) == 3
    assert report.claims[1].original_text == "Polymorphic ventricular ectopy;"
    assert report.claims[1].finding is None and report.claims[1].normalization_status == "unrecognized"
    assert report.claims[2].location == "V2"


@pytest.mark.parametrize("text", ["Tachycardia", "Bradycardia", "Ventricular tachycardia", "Junctional bradycardia", "Irregular rhythm", "Normal ECG", "Atrial flutter", "AFTER reviewing the tracing"])
def test_no_unsupported_normalization_or_inferred_diagnosis(text):
    assert all(c.finding is None for c in parse_report(text).claims)


def test_absent_findings_do_not_create_negative_claims():
    report = parse_report("Sinus rhythm.")
    assert len(report.claims) == 1
    assert all(c.finding != "atrial_fibrillation" for c in report.claims)


def claim_data():
    return parse_report("AF.").claims[0].model_dump()


@pytest.mark.parametrize("field,value", [
    ("finding", "st_elevation"), ("source_start", -1), ("source_start", True), ("source_end", 0),
    ("polarity", "absent"), ("certainty", "certain"), ("schema_version", "1.0"),
    ("normalization_status", "verified"), ("location", "invented lead"), ("severity", "severe"),
    ("rate_or_qualifier", "120 bpm"), ("lead_localization", ["V1"]),
])
def test_schema_rejects_invalid_or_invented_fields(field, value):
    values = claim_data(); values[field] = value
    with pytest.raises(ValidationError): ReportClaim.model_validate(values)


@pytest.mark.parametrize("field", ["confidence", "verification_status", "prediction", "harm_score"])
def test_clinical_verdict_fields_are_forbidden(field):
    values = claim_data(); values[field] = 1
    with pytest.raises(ValidationError): ReportClaim.model_validate(values)


@pytest.mark.parametrize("change", ["span", "duplicate_id", "unordered", "normalization", "unknown_certainty"])
def test_claim_and_report_consistency_validation(change):
    data = parse_report("AF. Sinus rhythm.").model_dump()
    if change == "span": data["claims"][0]["source_end"] += 1
    if change == "duplicate_id": data["claims"][1]["claim_id"] = data["claims"][0]["claim_id"]
    if change == "unordered": data["claims"].reverse()
    if change == "normalization": data["claims"][0]["finding"] = None
    if change == "unknown_certainty": data["claims"][0]["polarity"] = "unknown"
    with pytest.raises(ValidationError): ReportClaims.model_validate(data)


def test_versioned_extension_preserves_legacy_contract():
    legacy = LegacyReportClaims(report_id="old", original_report="AF.", claims=[dict(claim_id="a", finding="atrial_fibrillation", polarity="positive", certainty="definite", original_text="AF.")])
    parsed = parse_report("AF.")
    assert legacy.schema_version == "1.0" and parsed.schema_version == "1.1"
    assert isinstance(parsed, LegacyReportClaims) and isinstance(parsed.claims[0], LegacyClaim)
    assert legacy.model_dump()["claims"][0]["schema_version"] == "1.0"


def test_parser_import_and_execution_are_independent_of_ecg_runtime():
    code = "import sys;sys.path.insert(0,'src');from cardioguard.report_parser import parse_report;assert parse_report('Possible AF.').claims[0].certainty=='possible';assert not any(x in sys.modules for x in ['torch','fastai','wfdb','numpy','cardioguard.ecg_inference','cardioguard.dataset'])"
    result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout+result.stderr
    with pytest.raises(TypeError): parse_report("AF", probabilities=[.9])


def test_historical_test_scope_excludes_only_new_files_and_keeps_old_hashes():
    assert frozen_source_scope({"old.py":"current-hash", "new.py":"new-hash"}, {"old.py":"original-hash"}) == {"old.py":"current-hash"}
    with pytest.raises(ValueError, match="missing"): frozen_source_scope({}, {"old.py":"original-hash"})
