"""Frozen evaluation integrity, visible failure analysis and consumer contracts.

These tests validate the experiment/contract, not perfect adversarial agreement.
The retained evaluation artifacts expose parser mistakes without xfail/skips.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cardioguard.adversarial_evaluation import evaluate_versions,score_version
from cardioguard.claim_schema_v12 import upgrade_v11
from cardioguard.report_contracts import UnsupportedSchemaVersion,validate_report_claims
from cardioguard.report_parser import parse_report

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/"artifacts/phase33"
DATA=json.loads((FOLDER/"annotated_reports.json").read_text())


@pytest.mark.parametrize("case",DATA["reports"],ids=[c["case_id"] for c in DATA["reports"]])
def test_adversarial_reports_retain_schema_and_exact_source_trace(case):
    # Gold agreement is measured in the artifacts, including all failures.
    # This structural invariant makes no assertion of semantic correctness.
    for version in ["1.1","1.2"]:
        if case["expected_error"]:
            with pytest.raises({"TypeError":TypeError,"ValueError":ValueError}[case["expected_error"]]):parse_report(case["original_report"],schema_version=version)
            continue
        first=parse_report(case["original_report"],schema_version=version)
        assert first.model_dump_json()==parse_report(case["original_report"],schema_version=version).model_dump_json()
        assert first.original_report==case["original_report"]
        assert validate_report_claims(first.model_dump()).model_dump()==first.model_dump()
        for claim in first.claims:
            assert first.original_report[claim.source_start:claim.source_end]==claim.original_text
            if version=="1.2":
                assert claim.source_start<=claim.mention_start<claim.mention_end<=claim.source_end
        for gold in case["claims"]:
            assert case["original_report"][gold["source_start"]:gold["source_end"]]==gold["original_text"]
            assert gold["source_start"]<=gold["mention_start"]<gold["mention_end"]<=gold["source_end"]


def test_gold_and_parsers_were_frozen_and_never_changed():
    freeze=json.loads((FOLDER/"annotation_freeze.json").read_text())
    h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    assert h(FOLDER/"annotated_reports.json")==freeze["dataset_sha256"]
    assert h(FOLDER/"annotation_source.py")==freeze["authoring_source_sha256"]
    assert h(ROOT/"docs/phase3_3_evaluation_protocol.md")==freeze["protocol_sha256"]
    assert freeze["new_report_predictions_observed_before_freeze"] is False
    assert freeze["independent_human_annotator"] is False
    for name,value in freeze["locked_files_sha256"].items():assert h(ROOT/name)==value
    spec=importlib.util.spec_from_file_location("phase33_gold_authoring",FOLDER/"annotation_source.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    assert module.build()==DATA
    source=(FOLDER/"annotation_source.py").read_text()
    assert "import cardioguard" not in source and "from cardioguard" not in source


def test_no_valid_nonempty_report_is_a_phase32_duplicate():
    old=json.loads((ROOT/"artifacts/phase32/annotated_reports.json").read_text())["reports"]
    old_text={c["original_report"] for c in old if isinstance(c["original_report"],str) and c["original_report"].strip()}
    assert not [c for c in DATA["reports"] if isinstance(c["original_report"],str) and c["original_report"].strip() and c["original_report"] in old_text]


def test_initial_and_final_results_are_identical_without_parser_tuning():
    initial=json.loads((FOLDER/"initial_evaluation_results.json").read_text())
    final=json.loads((FOLDER/"evaluation_results.json").read_text())
    computed=evaluate_versions(DATA["reports"],parse_report)
    assert initial==final
    assert computed["versions"]==final["versions"]
    assert final["parser_tuned_on_evaluation"] is False
    for version in ["1.1","1.2"]:
        score=final["versions"][version]
        assert score["primary"]["gold_claims"]==104 and score["primary"]["reports"]==72
        assert score["primary"]["extraction"]["false_positive"]>0
        assert score["primary"]["extraction"]["false_negative"]>0
        assert score["errors"] and score["primary"]["malformed_input"]["correct"]==6


def toy():
    case=dict(case_id="toy",categories=["toy"],original_report="AF.",expected_error=None,
        claims=[dict(gold_id="g1",finding="atrial_fibrillation",polarity="positive",certainty="definite",temporal_context="unspecified",
            severity=None,rate_or_qualifier=None,location=None,normalization_status="normalized",source_start=0,source_end=3,
            original_text="AF.",mention_start=0,mention_end=2)])
    output=dict(case_id="toy",report=parse_report("AF.",schema_version="1.2").model_dump())
    return case,output


def test_primary_matching_is_source_only_and_does_not_use_labels():
    case,out=toy();out["report"]["claims"][0]["finding"]="sinus_rhythm"
    score=score_version([case],[out],"1.2")
    assert score["primary"]["extraction"]["true_positive"]==1
    assert score["primary"]["field_accuracy"]["finding"]["value"]==0


def test_duplicate_or_extra_predictions_are_false_positives():
    case,out=toy();out["report"]["claims"]*=2
    score=score_version([case],[out],"1.2")
    assert score["primary"]["extraction"]["false_positive"]==1
    assert score["primary"]["field_accuracy"]["polarity"]["value"]==.5
    assert score["matched_only_field_agreement"]["polarity"]["value"]==1


def test_correct_source_slice_is_not_equal_to_correct_gold_boundary():
    case,out=toy();claim=out["report"]["claims"][0]
    claim["source_end"]=2;claim["original_text"]="AF"
    score=score_version([case],[out],"1.2")
    assert score["primary"]["extraction"]["false_positive"]==score["primary"]["extraction"]["false_negative"]==1
    assert score["primary"]["source_slice_integrity"]["value"]==1
    assert score["mention_metrics"]["score"]["extraction"]["recall"]["value"]==1
    assert score["matched_only_field_agreement"]["finding"]["value"] is None


def test_v11_outputs_are_not_given_fake_temporal_or_mention_fields():
    case,_=toy();out=dict(case_id="toy",report=parse_report("AF.").model_dump());before=deepcopy(out)
    score=score_version([case],[out],"1.1")
    assert out==before
    assert score["mention_metrics"]["applicable"] is False
    assert score["temporal_agreement"]["applicable"] is False
    assert "temporal_context" not in score["primary"]["field_accuracy"]
    assert "mention_start" not in out["report"]["claims"][0]


def test_observed_meta_negation_failure_is_exposed_not_marked_correct():
    result=json.loads((FOLDER/"initial_evaluation_results.json").read_text())["versions"]["1.2"]
    errors=[e for e in result["errors"] if e["case_id"]=="e001" and e["analysis_layer"]=="primary_source"]
    assert any(e["field"]=="polarity" and e["expected"]=="unknown" and e["actual"]=="negative" and e["error_category"]=="negation_scope_error" for e in errors)


def test_unknown_subphrase_omission_is_retained_in_diagnostic_error_list():
    result=json.loads((FOLDER/"initial_evaluation_results.json").read_text())["versions"]["1.2"]
    assert any(e["case_id"]=="e061" and e["analysis_layer"]=="diagnostic_mention" and e["field"]=="missing_claim" and e["expected"]["finding"] is None for e in result["errors"])


@pytest.mark.parametrize("version",[None,"1.0","2.0","v1.2",1.2,False,[]])
def test_consumer_rejects_missing_or_unsupported_root_versions(version):
    payload=parse_report("AF.").model_dump()
    if version is None:payload.pop("schema_version")
    else:payload["schema_version"]=version
    with pytest.raises(UnsupportedSchemaVersion):validate_report_claims(payload)


@pytest.mark.parametrize("version",["1.1","1.2"])
def test_consumer_requires_producer_metadata_and_nested_versions(version):
    payload=parse_report("AF.",schema_version=version).model_dump()
    broken=deepcopy(payload);broken.pop("parser_version")
    with pytest.raises(ValueError,match="Missing"):validate_report_claims(broken)
    broken=deepcopy(payload);broken["claims"][0]["schema_version"]="1.0"
    with pytest.raises(ValueError,match="Nested"):validate_report_claims(broken)
    before=deepcopy(payload);validated=validate_report_claims(payload)
    assert payload==before and validated.model_dump()==payload


@pytest.mark.parametrize("field",["temporal_context","mention_start","mention_end","context_cues"])
def test_v12_consumer_does_not_invent_missing_temporal_metadata(field):
    payload=parse_report("Prior AF.",schema_version="1.2").model_dump();payload["claims"][0].pop(field)
    with pytest.raises(ValueError,match="Missing"):validate_report_claims(payload)


def test_explicit_upgrade_remains_unassessed_and_does_not_reparse_history():
    original=parse_report("History of AF.");before=original.model_dump()
    upgraded=upgrade_v11(original)
    accepted=validate_report_claims(upgraded.model_dump())
    assert original.model_dump()==before
    assert accepted.claims[0].temporal_context=="uncertain" and accepted.claims[0].mention_start is None
    assert accepted.parser_version=="v1.1-upgrade" and accepted.source_parser_version=="rules-0.1.0"
    assert accepted.claims[0].polarity==original.claims[0].polarity


def test_null_unknown_and_unspecified_are_not_reinterpreted_as_current_or_negative():
    report=validate_report_claims(parse_report("Tachycardia.",schema_version="1.2").model_dump())
    claim=report.claims[0]
    assert claim.finding is None and claim.temporal_context=="unspecified" and claim.polarity=="positive"
    assert "prediction" not in claim.model_dump() and "verification_status" not in claim.model_dump()


@pytest.mark.parametrize("change",["offset","clinical_extra","canonical_extra","migration_provenance"])
def test_payload_validation_keeps_structural_and_vocabulary_safeguards(change):
    payload=parse_report("AF.",schema_version="1.2").model_dump()
    if change=="offset":payload["claims"][0]["source_start"]=1
    if change=="clinical_extra":payload["claims"][0]["confidence"]=.99
    if change=="canonical_extra":payload["claims"][0]["finding"]="st_elevation"
    if change=="migration_provenance":payload["parser_version"]="v1.1-upgrade"
    with pytest.raises((ValueError,ValidationError)):validate_report_claims(payload)
