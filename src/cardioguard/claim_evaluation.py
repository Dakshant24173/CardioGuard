"""Strict synthetic claim scoring; no ECG/clinical accuracy interpretation."""
from collections import Counter, defaultdict

FIELDS = ["finding", "polarity", "certainty", "temporal_context", "severity", "rate_or_qualifier", "location", "normalization_status"]


def ratio(numerator, denominator):
    return dict(correct=numerator, total=denominator, value=numerator/denominator if denominator else None)


def score_reports(cases, outputs):
    """One-to-one mention-span matching; no label-dependent correspondence."""
    if len(cases) != len(outputs): raise ValueError("Every annotated case needs exactly one output")
    tp=fp=fn=0;gold_total=0;matches=[];extras=[];mismatches=[]
    valid_outputs=preserved_outputs=source_correct=mention_correct=0
    errors_expected=errors_correct=unexpected_errors=0;reports_preserved=0;valid_reports=0
    for case,output in zip(cases,outputs):
        case_id=case["case_id"]
        if case["expected_error"] is not None:
            errors_expected+=1
            good=output.get("error")==case["expected_error"] and "report" not in output
            errors_correct+=good
            if not good:mismatches.append(dict(case_id=case_id,field="expected_error",expected=case["expected_error"],actual=output.get("error")))
            continue
        valid_reports+=1;gold=case["claims"];gold_total+=len(gold)
        predicted=output.get("report",{}).get("claims",[])
        if output.get("error"):
            unexpected_errors+=1
            mismatches.append(dict(case_id=case_id,field="unexpected_error",actual=output["error"]))
        reports_preserved+=output.get("report",{}).get("original_report")==case["original_report"]
        slots=defaultdict(list)
        for i,c in enumerate(gold):
            if any(k not in c for k in FIELDS): raise ValueError("Unannotated gold fields are not scorable")
            slots[(c["mention_start"],c["mention_end"])].append(i)
        used=set()
        for claim in predicted:
            valid_outputs+=1
            text=case["original_report"]
            start,end=claim.get("source_start"),claim.get("source_end")
            intact=isinstance(start,int) and isinstance(end,int) and 0<=start<end<=len(text) and text[start:end]==claim.get("original_text")
            preserved_outputs+=int(intact)
            a,b=claim.get("mention_start"),claim.get("mention_end")
            inside=intact and isinstance(a,int) and isinstance(b,int) and start<=a<b<=end
            mention_correct+=int(bool(inside))
            key=(a,b)
            possible=[i for i in slots.get(key,[]) if i not in used]
            if not possible:
                fp+=1;extras.append(claim)
                mismatches.append(dict(case_id=case_id,field="extra_claim",actual=claim))
                continue
            i=possible[0];used.add(i);tp+=1;expected=gold[i]
            matches.append((expected,claim))
            source_correct+=int((start,end)==(expected["source_start"],expected["source_end"]))
            for field in FIELDS:
                if expected[field]!=claim.get(field):
                    mismatches.append(dict(case_id=case_id,gold_id=expected["gold_id"],field=field,expected=expected[field],actual=claim.get(field)))
            if (start,end)!=(expected["source_start"],expected["source_end"]):
                mismatches.append(dict(case_id=case_id,gold_id=expected["gold_id"],field="source_span",expected=[expected["source_start"],expected["source_end"]],actual=[start,end]))
        for i,c in enumerate(gold):
            if i not in used:
                fn+=1;matches.append((c,None))
                mismatches.append(dict(case_id=case_id,gold_id=c["gold_id"],field="missing_claim",expected=c))
    denominator=gold_total+fp
    fields={f:ratio(sum(p is not None and p.get(f)==g[f] for g,p in matches),denominator) for f in FIELDS}
    attributes={}
    for field in ["severity","rate_or_qualifier","location"]:
        good=sum(p is not None and g[field] is not None and p.get(field)==g[field] for g,p in matches)
        wrong_pred=sum(p is not None and p.get(field) is not None and p.get(field)!=g[field] for g,p in matches)+sum(p.get(field) is not None for p in extras)
        nonnull_gold=sum(g[field] is not None for g,p in matches)
        attributes[field]=dict(exact_value_true_positive=good,false_positive=wrong_pred,false_negative=nonnull_gold-good,
            precision=ratio(good,good+wrong_pred),recall=ratio(good,nonnull_gold))
    strata={}
    for name,condition in [("canonical_finding",lambda g:g["finding"] is not None),("explicit_null_finding",lambda g:g["finding"] is None)]:
        rows=[(g,p) for g,p in matches if condition(g)]
        strata[name]=ratio(sum(p is not None and p.get("finding")==g["finding"] for g,p in rows),len(rows)+fp)
    return dict(reports=len(cases),valid_reports=valid_reports,gold_claims=gold_total,
        predicted_claims=valid_outputs,extraction=dict(true_positive=tp,false_positive=fp,false_negative=fn,
            precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn)),field_accuracy=fields,finding_strata=strata,
        nonnull_attributes=attributes,exact_gold_source_span=ratio(source_correct,denominator),
        source_slice_integrity=ratio(preserved_outputs,valid_outputs),mention_offset_integrity=ratio(mention_correct,valid_outputs),
        original_report_preservation=ratio(reports_preserved,valid_reports),malformed_input=ratio(errors_correct,errors_expected),
        unexpected_parser_errors=unexpected_errors,mismatches=mismatches)


def evaluate(cases, parser):
    outputs=[]
    for case in cases:
        try: outputs.append(dict(case_id=case["case_id"],report=parser(case["original_report"],schema_version="1.2").model_dump()))
        except Exception as exc: outputs.append(dict(case_id=case["case_id"],error=type(exc).__name__,detail=str(exc)))
    overall=score_reports(cases,outputs)
    categories={category:score_reports([c for c in cases if category in c["categories"]],
        [o for c,o in zip(cases,outputs) if category in c["categories"]])
        for category in sorted({t for c in cases for t in c["categories"]})}
    return dict(synthetic_only=True,clinical_validation=False,scoring_version="exact-mention-end-to-end-1.0",overall=overall,by_category=categories,outputs=outputs)
