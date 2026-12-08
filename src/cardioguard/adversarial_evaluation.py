"""Frozen-parser comparison with strict source-span and version-aware scoring."""
from collections import Counter,defaultdict
from copy import deepcopy

from cardioguard.claim_evaluation import FIELDS,ratio,score_reports


def _source_view(cases,outputs):
    # Scoring-only keys reuse the tested Phase 3.2 scorer. No offsets are
    # invented in the stored v1.1 parser outputs or public claim contract.
    gold,predicted=deepcopy(cases),deepcopy(outputs)
    for case in gold:
        for claim in case["claims"]:
            claim["mention_start"],claim["mention_end"]=claim["source_start"],claim["source_end"]
    for output in predicted:
        for claim in output.get("report",{}).get("claims",[]):
            claim["mention_start"],claim["mention_end"]=claim["source_start"],claim["source_end"]
    return gold,predicted


def _pairs(cases,outputs):
    pairs=[]
    for case,output in zip(cases,outputs):
        if case["expected_error"]:continue
        slots=defaultdict(list)
        for claim in case["claims"]:slots[(claim["source_start"],claim["source_end"])].append(claim)
        for actual in output.get("report",{}).get("claims",[]):
            key=(actual["source_start"],actual["source_end"])
            if slots[key]:pairs.append((case,slots[key].pop(0),actual))
    return pairs


def _kind(mismatch):
    field=mismatch["field"]
    return ({"extra_claim":"segmentation_error","missing_claim":"segmentation_error", "finding":"finding_normalization_error",
        "polarity":"negation_scope_error","certainty":"certainty_error","temporal_context":"temporal_context_error",
        "severity":"attribute_attachment_error","rate_or_qualifier":"attribute_attachment_error","location":"attribute_attachment_error",
        "normalization_status":"unsupported_language_limitation","source_span":"source_boundary_disagreement",
        "unexpected_error":"parser_exception","expected_error":"input_handling_error"}).get(field,"source_offset_error")


def score_version(cases,outputs,version):
    gold,predicted=_source_view(cases,outputs)
    primary=score_reports(gold,predicted)
    applicable=[field for field in FIELDS if version=="1.2" or field!="temporal_context"]
    if version=="1.1":
        primary["field_accuracy"].pop("temporal_context")
        primary["mismatches"]=[m for m in primary["mismatches"] if m["field"]!="temporal_context"]
    # This key was a scoring surrogate, not a real mention-integrity measure.
    primary.pop("mention_offset_integrity")
    matched=_pairs(cases,outputs)
    conditional={field:ratio(sum(actual.get(field)==expected[field] for _,expected,actual in matched),len(matched)) for field in applicable}
    categories=Counter();errors=[]
    case_map={c["case_id"]:c for c in cases}
    for mismatch in primary["mismatches"]:
        category=_kind(mismatch);categories[category]+=1
        errors.append(dict(mismatch,error_category=category,analysis_layer="primary_source",original_report=case_map[mismatch["case_id"]]["original_report"]))
    result=dict(schema_version=version,primary_matching="exact_source_span_occurrence_order",primary=primary,
        matched_only_field_agreement=conditional,primary_error_counts=dict(categories),errors=errors,
        temporal_agreement=primary["field_accuracy"]["temporal_context"] if version=="1.2" else dict(applicable=False,reason="v1.1 has no temporal field"),
        mention_metrics=dict(applicable=False,reason="v1.1 has no mention offsets"))
    if version=="1.2":
        diagnostic=score_reports(cases,outputs)
        result["mention_metrics"]=dict(applicable=True,matching="exact_mention_offsets",score=diagnostic)
        for mismatch in diagnostic["mismatches"]:
            result["errors"].append(dict(mismatch,error_category=_kind(mismatch),analysis_layer="diagnostic_mention",original_report=case_map[mismatch["case_id"]]["original_report"]))
        result["exact_gold_mention_offsets_on_source_matches"]=ratio(sum((actual["mention_start"],actual["mention_end"])==(expected["mention_start"],expected["mention_end"]) for _,expected,actual in matched),primary["gold_claims"]+primary["extraction"]["false_positive"])
        cues=[cue for o in outputs for c in o.get("report",{}).get("claims",[]) for cue in c.get("context_cues",[])]
        cue_good=0
        for case,output in zip(cases,outputs):
            for claim in output.get("report",{}).get("claims",[]):
                for cue in claim.get("context_cues",[]):
                    cue_good+=case["original_report"][cue["source_start"]:cue["source_end"]]==cue["original_text"]
        result["context_cue_slice_integrity"]=ratio(cue_good,len(cues))
    return result


def evaluate_versions(cases,parser):
    versions={}
    for version in ["1.1","1.2"]:
        outputs=[]
        for case in cases:
            try:outputs.append(dict(case_id=case["case_id"],report=parser(case["original_report"],schema_version=version).model_dump()))
            except Exception as exc:outputs.append(dict(case_id=case["case_id"],error=type(exc).__name__,detail=str(exc)))
        score=score_version(cases,outputs,version)
        score["by_category"]={tag:score_version([c for c in cases if tag in c["categories"]],[o for c,o in zip(cases,outputs) if tag in c["categories"]],version) for tag in sorted({tag for c in cases for tag in c["categories"]})}
        score["outputs"]=outputs
        versions[version]=score
    return dict(synthetic_only=True,clinical_validation=False,protocol_version="phase33-source-first-1.0",versions=versions)
