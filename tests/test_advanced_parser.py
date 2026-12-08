"""Frozen gold evaluation, version migration and language safety regressions."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest
from pydantic import ValidationError

from cardioguard.claim_schema import ReportClaims as V11
from cardioguard.claim_schema_v12 import ReportClaims as V12, upgrade_v11
from cardioguard.report_parser import parse_report
from cardioguard.claim_evaluation import evaluate, score_reports

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/"artifacts/phase32"
DATA=json.loads((FOLDER/"annotated_reports.json").read_text())


@pytest.mark.parametrize("case",DATA["reports"],ids=[c["case_id"] for c in DATA["reports"]])
def test_manually_annotated_language_case(case):
    if case["expected_error"]:
        with pytest.raises({"TypeError":TypeError,"ValueError":ValueError}[case["expected_error"]]):
            parse_report(case["original_report"],schema_version="1.2")
        return
    report=parse_report(case["original_report"],schema_version="1.2")
    assert report.original_report==case["original_report"]
    assert len(report.claims)==len(case["claims"])
    for actual,gold in zip(report.claims,case["claims"]):
        values=actual.model_dump()
        for field,value in gold.items():
            if field!="gold_id":assert values[field]==value,(case["case_id"],field,values)
        assert report.original_report[actual.source_start:actual.source_end]==actual.original_text
        for cue in actual.context_cues:
            assert report.original_report[cue.source_start:cue.source_end]==cue.original_text


def test_gold_was_frozen_independently_and_never_changed():
    freeze=json.loads((FOLDER/"annotation_freeze.json").read_text())
    for path,key in [(FOLDER/"annotated_reports.json","dataset_sha256"),(FOLDER/"annotation_source.py","authoring_source_sha256"),(ROOT/"docs/phase3_2_annotation_guidelines.md","guidelines_sha256")]:
        assert hashlib.sha256(path.read_bytes()).hexdigest()==freeze[key]
    source=(FOLDER/"annotation_source.py").read_text()
    assert "from cardioguard" not in source and "import cardioguard" not in source
    spec=importlib.util.spec_from_file_location("authored_annotations",FOLDER/"annotation_source.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    assert module.build()==DATA


def test_original_v11_contract_and_parser_path_remain_identical():
    assert V11.model_json_schema()==json.loads((ROOT/"artifacts/phase31/report_claims.schema.json").read_text())
    text="History of AF."
    old=parse_report(text)
    assert old.schema_version=="1.1" and old.parser_version=="rules-0.1.0"
    assert old.claims[0].polarity=="unknown" and old.claims[0].certainty=="uncertain"
    advanced=parse_report(text,schema_version="1.2")
    assert advanced.claims[0].polarity=="positive" and advanced.claims[0].certainty=="definite"
    assert advanced.claims[0].temporal_context=="historical"
    with pytest.raises(ValidationError):V11.model_validate_json(advanced.model_dump_json())
    with pytest.raises(ValueError):parse_report("AF",schema_version="9")


def test_explicit_upgrade_does_not_invent_temporal_knowledge():
    old=parse_report("History of AF.")
    before=old.model_dump_json();upgraded=upgrade_v11(old)
    assert old.model_dump_json()==before
    assert upgraded.schema_version=="1.2" and upgraded.parser_version=="v1.1-upgrade"
    assert upgraded.source_parser_version=="rules-0.1.0"
    assert upgraded.claims[0].temporal_context=="uncertain" and upgraded.claims[0].mention_start is None
    for key,value in old.claims[0].model_dump().items():
        if key!="schema_version":assert getattr(upgraded.claims[0],key)==value
    assert V12.model_validate_json(upgraded.model_dump_json())==upgraded
    with pytest.raises(TypeError):upgrade_v11(upgraded)


@pytest.mark.parametrize("text",["Tachycardia.","Bradycardia.","Irregular rhythm.","Normal ECG.","ST elevation.","T-wave inversion.","Atrial flutter.","ST.","SB."])
def test_semantic_safeguards_keep_unsupported_findings_null(text):
    assert all(c.finding is None for c in parse_report(text,schema_version="1.2").claims)


@pytest.mark.parametrize("text",["Possible AF.","Suspected AF.","Cannot rule out AF.","AF is not excluded.","AF isn’t excluded."])
def test_possible_is_never_promoted_to_definite(text):
    claim=parse_report(text,schema_version="1.2").claims[0]
    assert claim.certainty=="possible" and claim.polarity=="positive"


@pytest.mark.parametrize("text",["No AF.","Neither AF nor sinus tachycardia.","AF and sinus tachycardia are absent."])
def test_shared_explicit_negative_never_becomes_positive(text):
    assert all(c.polarity=="negative" for c in parse_report(text,schema_version="1.2").claims)


@pytest.mark.parametrize("text",["Possible AF and sinus tachycardia are absent.","Neither possible AF nor sinus tachycardia.","Possible findings:\nNo AF."])
def test_ambiguous_negative_and_hedge_does_not_become_definite(text):
    assert all(c.certainty!="definite" for c in parse_report(text,schema_version="1.2").claims)


@pytest.mark.parametrize("heading,polarity,certainty",[("Possible findings:","positive","possible"),("No evidence of:","negative","definite")])
def test_unknown_heading_claim_keeps_explicit_scope(heading,polarity,certainty):
    report=parse_report(heading+"\nBrugada pattern.",schema_version="1.2")
    assert len(report.claims)==1
    claim=report.claims[0]
    assert claim.finding is None and claim.normalization_status=="unrecognized"
    assert (claim.polarity,claim.certainty)==(polarity,certainty)
    assert claim.context_cues[0].source_start==0


def test_heading_scope_resets_at_blank_line_or_new_heading():
    report=parse_report("History:\nAF\n\nSinus rhythm.\nCurrent:\nSR.",schema_version="1.2")
    assert [c.temporal_context for c in report.claims]==["historical","unspecified","current"]
    assert len(parse_report("Sinus rhythm.",schema_version="1.2").claims)==1


def test_repeated_and_contradictory_mentions_remain_independent():
    report=parse_report("AF. No AF. AF.",schema_version="1.2")
    assert [c.polarity for c in report.claims]==["positive","negative","positive"]
    assert len({c.claim_id for c in report.claims})==3
    assert len({c.mention_start for c in report.claims})==3


def test_temporal_context_never_means_clinical_correctness_or_current_default():
    a=parse_report("Prior AF.",schema_version="1.2").claims[0]
    b=parse_report("AF.",schema_version="1.2").claims[0]
    assert a.temporal_context=="historical" and b.temporal_context=="unspecified"
    for field in ["confidence","verification_status","harm_score","model_supported"]:
        assert field not in a.model_dump()


def test_mention_and_external_context_offsets_are_validated():
    report=parse_report("History:\nAF.",schema_version="1.2")
    values=report.model_dump();values["claims"][0]["mention_start"]=0
    with pytest.raises(ValidationError):V12.model_validate(values)
    values=report.model_dump();values["claims"][0]["context_cues"][0]["original_text"]="invented"
    with pytest.raises(ValidationError):V12.model_validate(values)


def test_dataset_evaluation_is_repeatable_and_preserves_all_errors():
    first=evaluate(DATA["reports"],parse_report);second=evaluate(DATA["reports"],parse_report)
    assert first==second
    assert first["overall"]["gold_claims"]==93
    assert first["overall"]["mismatches"]==[]
    assert first["overall"]["malformed_input"]["correct"]==6
    assert all(o.get("report",{}).get("original_report")==c["original_report"] for c,o in zip(DATA["reports"],first["outputs"]) if not c["expected_error"])


def scoring_fixture():
    case=DATA["reports"][0]
    output=dict(report=parse_report(case["original_report"],schema_version="1.2").model_dump())
    return case,output


def test_extra_and_unsupported_outputs_are_not_counted_correct():
    case,output=scoring_fixture()
    extra=dict(output["report"]["claims"][0],finding=None,mention_start=99,mention_end=100)
    output["report"]["claims"].append(extra)
    score=score_reports([case],[output])
    assert score["extraction"]["false_positive"]==1
    assert score["extraction"]["precision"]["value"]==.5
    assert score["field_accuracy"]["finding"]==dict(correct=1,total=2,value=.5)
    assert score["finding_strata"]["canonical_finding"]["value"]==.5


def test_duplicate_output_does_not_match_gold_twice():
    case,output=scoring_fixture();output["report"]["claims"]*=2
    score=score_reports([case],[output])
    assert score["extraction"]["true_positive"]==score["extraction"]["false_positive"]==1


def test_wrong_finding_cannot_influence_extraction_matching():
    case,output=scoring_fixture();output["report"]["claims"][0]["finding"]="atrial_fibrillation"
    score=score_reports([case],[output])
    assert score["extraction"]["precision"]["value"]==1
    assert score["field_accuracy"]["finding"]["value"]==0


def test_missing_claim_and_wrong_attribute_are_explicit_errors():
    case,output=scoring_fixture();output["report"]["claims"][0]["severity"]="severe"
    score=score_reports([case],[output])
    assert score["nonnull_attributes"]["severity"]["false_positive"]==1
    output["report"]["claims"]=[]
    score=score_reports([case],[output])
    assert score["extraction"]["false_negative"]==1 and score["field_accuracy"]["certainty"]["value"]==0


def test_unannotated_fields_are_rejected_and_malformed_outputs_not_credited():
    case,output=scoring_fixture();case=json.loads(json.dumps(case));del case["claims"][0]["severity"]
    with pytest.raises(ValueError,match="Unannotated"):score_reports([case],[output])
    malformed=next(c for c in DATA["reports"] if c["expected_error"])
    score=score_reports([malformed],[dict(error=malformed["expected_error"],report=output["report"])])
    assert score["malformed_input"]["value"]==0


def test_nlp_import_and_execution_do_not_load_ecg_runtime():
    code="import sys;sys.path.insert(0,'src');from cardioguard.report_parser import parse_report;r=parse_report('History of AF.',schema_version='1.2');assert r.claims[0].temporal_context=='historical';assert not any(m in sys.modules for m in ['torch','fastai','wfdb','numpy','cardioguard.ecg_inference','cardioguard.dataset'])"
    result=subprocess.run([sys.executable,"-c",code],cwd=ROOT,capture_output=True,text=True,timeout=30)
    assert result.returncode==0,result.stdout+result.stderr
