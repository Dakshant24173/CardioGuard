"""Specification-driven Phase 5.2 measurements; no clinical comparison logic."""
from collections import Counter
from copy import deepcopy
import hashlib
import json

from cardioguard.integration_contract import BASE_ABSTENTION, payload_hash
from cardioguard.report_ecg_integration import integrate_report_ecg, validate_integration_sources
from cardioguard.evidence_comparison import compare_evidence, validate_comparison_sources
from cardioguard.pipeline import run_pipeline, validate_pipeline_sources

VERSION = "phase52-engineering-1.0"
TARGET_REFERENCE = {"atrial_fibrillation": ("AFIB", 4, 0), "sinus_bradycardia": ("SBRAD", 59, 1),
                    "sinus_rhythm": ("SR", 61, 2), "sinus_tachycardia": ("STACH", 62, 3)}
LIMIT = "Existing fictional specification fixtures only; correlated claims/cases, no clinical performance or population interval."


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")


class MetricBook:
    """Keep applicable units explicit; unavailable metrics never get an invented rate."""
    def __init__(self, track, source_phase):
        self.track, self.source_phase, self.items = track, source_phase, {}

    def define(self, name, unit, subset, *, reason=None):
        if name in self.items: raise ValueError("Duplicate metric definition")
        self.items[name] = dict(track=self.track, source_phase=self.source_phase, metric=name, evaluation_unit=unit,
            fixture_source_subset=subset, observations=[], exclusions=[], limitations=[LIMIT], unavailable_reason=reason)

    def add(self, name, unit_id, passed, reference, *, expected=None, actual=None):
        if type(passed) is not bool: raise ValueError("Metric observation must be an explicit boolean")
        item = self.items[name]
        if item["unavailable_reason"] is not None: raise ValueError("Unavailable metric cannot acquire observations")
        if any(o["unit_id"] == unit_id for o in item["observations"]): raise ValueError("Duplicate metric unit")
        item["observations"].append(dict(unit_id=unit_id, passed=passed, fixture_reference=reference, expected=expected, actual=actual))

    def exclude(self, name, reference, reason):
        self.items[name]["exclusions"].append(dict(fixture_reference=reference, reason=reason))

    def finish(self):
        result = []
        for item in self.items.values():
            value = deepcopy(item)
            denominator = len(value["observations"])
            numerator = sum(o["passed"] for o in value["observations"])
            value.update(numerator=numerator, denominator=denominator, rate=numerator / denominator if denominator else None,
                         status="available" if denominator else "unavailable")
            if not denominator and value["unavailable_reason"] is None: value["unavailable_reason"] = "No applicable source-defined units"
            result.append(value)
        return result


def capture(action):
    try:
        result = action()
        payload = result.model_dump(mode="json") if hasattr(result, "model_dump") else result
        if not isinstance(payload, dict): raise TypeError("API did not return a structured payload")
        return dict(payload=payload, error=None)
    except Exception as exc:
        return dict(payload=None, error=dict(error_type=type(exc).__name__, message=str(exc),
                    expected_input_rejection=isinstance(exc, (ValueError, TypeError))))


def checked(action):
    try: action(); return True
    except Exception: return False


def expected_d_category(case):
    status, fault, failures = case["expected_status"], case["fault"], case["expected_failure_stages"]
    if status == "completed_abstaining" and fault is None and failures == []: return "valid_input"
    if status == "rejected" and fault is None and failures: return "invalid_input"
    if status == "rejected" and fault is not None and failures: return "corrupted_output"
    if status == "execution_error" and fault == "unexpected_execution_error" and failures == ["integration"]: return "runtime_failure"
    raise ValueError("Inconsistent source-defined pipeline category: " + case["case_id"])


def verify_case_plan(examples42, examples43, examples44):
    for examples in [examples42, examples43, examples44]:
        ids = [c["case_id"] for c in examples["cases"]]
        if examples.get("synthetic_only") is not True or len(ids) != len(set(ids)) or not all(c.get("synthetic_only") is True for c in examples["cases"]):
            raise ValueError("Expected uniquely identified, explicitly fictional source fixtures")
    groups = {name: [c["case_id"] for c in examples44["cases"] if expected_d_category(c) == name]
              for name in ["valid_input", "invalid_input", "corrupted_output", "runtime_failure"]}
    if {k: len(v) for k, v in groups.items()} != dict(valid_input=36, invalid_input=18, corrupted_output=5, runtime_failure=1):
        raise ValueError("Frozen Phase 4.4 category counts differ from declared protocol")
    cplan = {}
    for phase, examples, accepted in [("phase42", examples42, {"integrated_abstaining", "no_claims_abstaining"}),
                                      ("phase43", examples43, {"observed_abstaining"})]:
        if any(c["expected_outcome"] not in accepted | {"rejected"} for c in examples["cases"]): raise ValueError("Unknown C source expectation")
        cplan[phase] = dict(expected_accepted=[c["case_id"] for c in examples["cases"] if c["expected_outcome"] in accepted],
                            expected_rejected=[c["case_id"] for c in examples["cases"] if c["expected_outcome"] == "rejected"])
    if [(len(cplan[p]["expected_accepted"]), len(cplan[p]["expected_rejected"])) for p in cplan] != [(30, 5), (32, 12)]:
        raise ValueError("Frozen Track C case counts changed")
    return dict(C=cplan, D=groups, overlap_phase42_phase43=sorted({c['case_id'] for c in examples42['cases']} & {c['case_id'] for c in examples43['cases']}),
                interpretation="Phase 4.3 inherits Phase 4.2 fixtures; never pool case/claim counts or call them independent samples")


def _binding_ok(integration, report, evidence):
    if not integration: return False
    association = integration.get("association", {})
    return (association.get("report_id") == report["report_id"] and association.get("evidence_id") == evidence["evidence_id"]
            and association.get("ecg_record_id") == evidence["record"]["ecg_id"]
            and association.get("report_payload", {}).get("canonical_sha256") == payload_hash(report)
            and association.get("evidence_payload", {}).get("canonical_sha256") == payload_hash(evidence))


def _blockers_ok(integration):
    return bool(integration) and BASE_ABSTENTION.issubset(integration.get("abstention_reasons", [])) and all(
        set(integration["abstention_reasons"]).issubset(c["abstention_reasons"]) and "parser_review_required" in c["review_reasons"]
        for c in integration.get("claims", []))


def _c_book(phase):
    book = MetricBook("C", phase)
    for name, unit, subset in [
        ("source_binding_acceptance", "fixture", "Source-defined accepted fixtures; all accepted requests must pass source reconstruction"),
        ("source_identity_hash_consistency", "fixture", "Source-defined accepted fixtures; exact report/evidence/integration identities and hashes"),
        ("invalid_source_rejection", "fixture", "Source-defined rejected association/source/contract fixtures; expected ValueError/TypeError only"),
        ("exact_target_mapping", "claim occurrence", "Approved canonical source findings, including null-score candidates, in expected accepted fixtures"),
        ("polarity_preservation", "claim occurrence", "All supplied claims in expected accepted fixtures, including unknown/unsupported/repeated claims"),
        ("raw_score_preservation", "claim occurrence", "Supported source findings with non-null raw source scores in expected accepted fixtures"),
        ("missing_evidence_handling", "claim occurrence", "Supported source findings whose source target score is null, in expected accepted fixtures"),
        ("unsupported_claim_handling", "claim occurrence", "Source claims without approved canonical finding in expected accepted fixtures"),
        ("review_preservation", "claim occurrence", "All supplied claims in expected accepted fixtures"),
        ("mandatory_abstention", "fixture", "All expected accepted fixtures, including empty reports"),
        ("blocker_preservation", "claim occurrence", "Accepted claims retain mandatory/root/review blockers; comparison additionally retains exact input integration reasons"),
        ("deterministic_replay", "fixture", "Every fixture, including rejected inputs; exact serialized output or exception type/message"),
        ("input_immutability", "fixture", "Every original source tuple, after both API calls and source validation"),
        ("historical_output_reproduction", "fixture", "Every fixture compared with its exact preserved historical result")]: book.define(name, unit, subset)
    for name in ["indeterminate_preservation", "explanation_source_traceability"]:
        book.define(name, "claim occurrence", "All expected accepted comparison claims" if phase == "phase43" else "No such output in integration contract",
                    reason="Phase 4.2 integration has no comparison outcomes or explanation field" if phase == "phase42" else None)
    for name, reason in [("authenticated_real_association", "Only fictional caller assertions; no independently authenticated report/acquisition pairs"),
                         ("clinical_supported_contradicted_correctness", "No clinical verdicts or independent clinical reference"),
                         ("independent_explanation_semantic_quality", "Source pointers/text consistency can be checked; no independent narrative/clinical quality gold"),
                         ("independent_review_reason_completeness", "Mandatory/inherited reasons checked; no independent gold for comprehensive review reason generation")]:
        book.define(name, "not applicable", "Unavailable independent reference", reason=reason)
    return book


def evaluate_c(examples, historical, phase):
    """Invoke public APIs on immutable saved fixtures; observe source-preservation only."""
    if phase not in {"phase42", "phase43"}: raise ValueError("Unknown Track C source phase")
    book, cases = _c_book(phase), []
    history = {r["case_id"]: r for r in historical["results"]}
    artifact = "artifacts/" + phase + ("/synthetic_integration_examples.json" if phase == "phase42" else "/synthetic_comparison_examples.json")
    for index, fixture in enumerate(examples["cases"]):
        case = deepcopy(fixture); rid = case["case_id"]; ref = artifact + "#/cases/" + str(index)
        report, evidence = deepcopy((case["report_payload"], examples["evidence_fixtures"][case["evidence_fixture"]]))
        integration_input = deepcopy(case.get("integration_payload"))
        sources = dict(case=case, report=report, evidence=evidence, integration=integration_input)
        before = payload_hash(sources)
        if phase == "phase42":
            action = lambda: integrate_report_ecg(report, evidence, case["association"], migrate_v11=case["migrate_v11"])
        else:
            action = lambda: compare_evidence(integration_input, report, evidence, integration_reference=case["integration_reference"])
        first, repeat = capture(action), capture(action)
        payload = first["payload"]; expected_accept = case["expected_outcome"] != "rejected"
        validated = False
        if payload is not None:
            validated = checked(lambda: validate_integration_sources(payload, report, evidence)) if phase == "phase42" else checked(lambda: validate_comparison_sources(payload, integration_input, report, evidence))
        rejected = payload is None and first["error"] is not None and first["error"]["expected_input_rejection"]
        observed = "accepted" if payload is not None else "rejected" if rejected else "execution_error"
        old = history[rid]
        old_payload = old.get("integration" if phase == "phase42" else "comparison")
        reproduction = payload == old_payload if old_payload is not None else rejected and first["error"]["error_type"] == old.get("error_type")
        for name, ok in [("deterministic_replay", encoded(first) == encoded(repeat)), ("input_immutability", before == payload_hash(sources)), ("historical_output_reproduction", reproduction)]:
            book.add(name, rid, ok, ref)
        record = dict(case_id=rid,fixture_reference=ref,expected="accepted" if expected_accept else "rejected",observed=observed,
            source_payload_sha256=before, output_sha256=payload_hash(payload) if payload is not None else None,
            serialized_observation_sha256=hashlib.sha256(encoded(first)).hexdigest(), error=first["error"],source_validator_passed=validated,
            historical_output_reproduced=reproduction,claim_observations=[])
        if not expected_accept:
            book.add("invalid_source_rejection", rid, rejected, ref, expected="rejected", actual=observed)
            for name in book.items:
                if name not in {"invalid_source_rejection", "deterministic_replay", "input_immutability", "historical_output_reproduction"}:
                    book.exclude(name, ref, "Source-defined invalid fixture; no expected accepted claims/output")
            cases.append(record); continue
        book.exclude("invalid_source_rejection", ref, "Source-defined valid fixture")
        book.add("source_binding_acceptance", rid, payload is not None and validated, ref, expected="accepted and source validated", actual=observed)
        source_integration = payload if phase == "phase42" else integration_input
        binding = _binding_ok(source_integration, report, evidence)
        if phase == "phase43":
            binding = binding and bool(payload) and payload.get("source_integration", {}).get("canonical_sha256") == payload_hash(integration_input) and payload.get("source_integration", {}).get("integration_id") == integration_input["integration_id"] and payload.get("source_integration", {}).get("reference") == case["integration_reference"] and payload.get("association_sha256") == integration_input["association_sha256"] and payload.get("report_payload") == integration_input["association"]["report_payload"] and payload.get("evidence_payload") == integration_input["association"]["evidence_payload"]
        book.add("source_identity_hash_consistency", rid, binding, ref)
        abstaining = bool(payload) and payload.get("automatic_comparison_allowed", False) is False and payload.get("review_required") is True
        if phase == "phase43": abstaining = abstaining and payload.get("automatic_clinical_comparisons") == 0 and payload.get("clinical_verdict") is None and payload.get("overall_outcomes") == ["comparison_ineligible", "review_required", "indeterminate"]
        else: abstaining = abstaining and payload.get("overall_status") == case["expected_outcome"]
        book.add("mandatory_abstention", rid, abstaining, ref)
        claims = payload.get("claims", []) if payload else []
        for ci, original in enumerate(report["claims"]):
            unit = rid + "/claims/" + str(ci); cref = ref + "/report_payload/claims/" + str(ci)
            observed_claim = claims[ci] if ci < len(claims) else {}
            claim = observed_claim if phase == "phase42" else observed_claim.get("source_claim", {})
            identity = claim.get("claim_id") == original["claim_id"] and claim.get("original_text") == original["original_text"] and claim.get("source_start") == original["source_start"] and claim.get("source_end") == original["source_end"]
            book.add("polarity_preservation", unit, identity and claim.get("polarity") == original["polarity"], cref, expected=original["polarity"], actual=claim.get("polarity"))
            supported = original["finding"] in TARGET_REFERENCE
            candidate = claim.get("candidate")
            if supported:
                code, class_index, target_index = TARGET_REFERENCE[original["finding"]]
                target = evidence["approved_targets"][target_index]
                if (target['model_class'], target['class_index'], target['canonical_finding']) != (code, class_index, original['finding']): raise ValueError("Approved fixture target reference differs")
                mapping_ok = isinstance(candidate, dict) and (candidate.get("model_class"), candidate.get("class_index"), candidate.get("canonical_finding"), candidate.get("target_pointer")) == (code,class_index,original["finding"],"/approved_targets/"+str(target_index))
                book.add("exact_target_mapping", unit, identity and mapping_ok, cref, expected=[code,class_index,original['finding']],actual=[candidate.get(k) for k in ['model_class','class_index','canonical_finding']] if candidate else None)
                raw = target["raw_probability"]
                if raw is not None:
                    book.add("raw_score_preservation", unit, mapping_ok and candidate.get("raw_probability") == raw, cref, expected=raw, actual=candidate.get("raw_probability") if candidate else None)
                    book.exclude("missing_evidence_handling", cref, "Source score is available")
                else:
                    ok = mapping_ok and candidate.get("raw_probability") is None and candidate.get("status") == "vocabulary_match_score_unavailable" and claim.get("eligibility") == "unavailable"
                    if phase == "phase43": ok = ok and observed_claim.get("candidate_evidence_observation") == "candidate_evidence_unavailable"
                    book.add("missing_evidence_handling", unit, ok, cref, expected=None,actual=candidate.get("raw_probability") if candidate else "missing_candidate")
                    book.exclude("raw_score_preservation", cref, "Source raw score null; assessed separately as missing evidence")
                book.exclude("unsupported_claim_handling", cref, "Approved source canonical finding")
            else:
                ok = identity and candidate is None and claim.get("eligibility") == "unsupported" and claim.get("finding") is None
                if phase == "phase43": ok = ok and observed_claim.get("candidate_evidence_observation") == "unsupported_claim"
                book.add("unsupported_claim_handling", unit, ok, cref)
                for name in ["exact_target_mapping", "raw_score_preservation", "missing_evidence_handling"]: book.exclude(name, cref, "Source claim has no approved canonical finding")
            review = claim.get("review_required") is True and "parser_review_required" in claim.get("review_reasons", []) and claim.get("automatic_comparison_allowed") is False
            if phase == "phase43": review = review and observed_claim.get("review_required") is True and observed_claim.get("automatic_comparison_allowed") is False
            book.add("review_preservation", unit, review, cref)
            blockers = _blockers_ok(source_integration) and BASE_ABSTENTION.issubset(claim.get("abstention_reasons", []))
            if phase == "phase43":
                iclaim = integration_input["claims"][ci]
                blockers = blockers and payload.get("inherited_root_blockers") == integration_input["abstention_reasons"] and claim.get("abstention_reasons") == iclaim["abstention_reasons"] and [r['code'] for r in observed_claim.get('restrictions',[])] == iclaim['abstention_reasons'] and [r['code'] for r in observed_claim.get('review_observations',[])] == iclaim['review_reasons']
                indeterminate = "indeterminate" in observed_claim.get("outcomes", []) and observed_claim.get("clinical_verdict") is None and observed_claim.get("comparison_eligibility") == "comparison_ineligible"
                book.add("indeterminate_preservation", unit, indeterminate, cref)
                trace = (identity and observed_claim.get("source_claim_pointer") == "/claims/"+str(ci) and claim == iclaim and binding
                         and original["claim_id"] in observed_claim.get("explanation", "") and json.dumps(original["original_text"],ensure_ascii=False) in observed_claim.get("explanation", "") and validated)
                book.add("explanation_source_traceability", unit, trace, cref)
            book.add("blocker_preservation", unit, blockers, cref)
            record["claim_observations"].append(dict(unit_id=unit, source_claim_id=original['claim_id'], source_finding=original['finding'], original_polarity=original['polarity'], observed_polarity=claim.get('polarity'), original_score=target['raw_probability'] if supported else None, observed_candidate=candidate))
        if not report["claims"]:
            for name,item in book.items.items():
                if item['evaluation_unit']=="claim occurrence":book.exclude(name,ref,"Valid empty report; no supplied claim occurrences")
        cases.append(record)
    return dict(track="C",source_phase=phase,fixture_count=len(cases),expected_accepted=sum(c['expected']=='accepted' for c in cases),expected_rejected=sum(c['expected']=='rejected' for c in cases),cases=cases,metrics=book.finish())


def evaluate_d(examples, historical, harness):
    book, cases = MetricBook("D", "phase44"), []
    definitions = [
        ("valid_input_completion", "fixture", "valid_input"), ("invalid_input_rejection", "fixture", "invalid_input"),
        ("corrupted_output_rejection", "fixture", "corrupted_output"), ("runtime_failure_attribution", "fixture", "runtime_failure"),
        ("failed_stage_attribution", "failure fixture", "all three expected failure categories; exact complete stage list"),
        ("no_final_output_on_failure", "failure fixture", "all expected failures; null comparison/counts, empty explanation references, unexecuted finalization"),
        ("deterministic_replay", "fixture", "all 60 requests, including invalid inputs and injected faults"),
        ("input_immutability", "fixture", "all original requests, after both calls and source validation"),
        ("source_validation", "fixture", "all 60 returned run records against exact original request under the same declared fault"),
        ("historical_output_reproduction", "fixture", "all 60 preserved pipeline results"),
        ("mandatory_abstention", "fixture", "expected valid requests, including empty reports"),
        ("review_preservation", "final claim occurrence", "claims in source-defined expected-valid historical runs"),
        ("blocker_preservation", "final claim occurrence", "claims in expected-valid runs, compared to their integration source snapshots"),
        ("indeterminate_preservation", "final claim occurrence", "claims in expected-valid runs"),
        ("trusted_intermediate_blocker_preservation", "expected trusted integration", "expected-valid runs and failure fixtures after successful integration validation"),
        ("explanation_reference_traceability", "final claim occurrence", "expected-valid comparison claims and exact explanation pointer/text hash")]
    for name,unit,subset in definitions: book.define(name,unit,subset)
    book.define("clinical_pipeline_correctness","not applicable","No clinical reference or verdict policy",reason="All outputs are engineering abstention; no clinical reference/real pairing")
    history={r['case_id']:r['pipeline'] for r in historical['results']}
    for index,fixture in enumerate(examples['cases']):
        case=deepcopy(fixture);rid=case['case_id'];category=expected_d_category(case)
        ref='artifacts/phase44/synthetic_pipeline_examples.json#/cases/'+str(index)
        options=harness.case_inputs(examples,case);before=payload_hash(options)
        with harness.injected_fault(case['fault']):
            first,repeat=capture(lambda:run_pipeline(**options)),capture(lambda:run_pipeline(**options))
            output=first['payload'];validated=bool(output) and checked(lambda:validate_pipeline_sources(output,**options))
        old=history[rid];stages={s['stage']:s for s in output.get('stages',[])} if output else {}
        actual_status=output.get('status') if output else 'uncaught_execution_error'
        failed=[s['stage'] for s in output.get('stages',[]) if s['error'] is not None] if output else []
        book.add('deterministic_replay',rid,encoded(first)==encoded(repeat),ref)
        book.add('input_immutability',rid,before==payload_hash(options),ref)
        book.add('source_validation',rid,validated,ref)
        book.add('historical_output_reproduction',rid,output==old,ref)
        category_metric={'valid_input':'valid_input_completion','invalid_input':'invalid_input_rejection','corrupted_output':'corrupted_output_rejection','runtime_failure':'runtime_failure_attribution'}
        category_ok=actual_status==case['expected_status']
        if category=='runtime_failure':
            category_ok=category_ok and failed==case['expected_failure_stages'] and all(stages[s]['error']['code']=='execution_error' and stages[s]['error']['error_type']=='RuntimeError' for s in failed)
        for name in category_metric.values():
            if name==category_metric[category]:book.add(name,rid,category_ok,ref,expected=case['expected_status'],actual=actual_status)
            else:book.exclude(name,ref,'Source-defined category '+category)
        if category!='valid_input':
            book.add('failed_stage_attribution',rid,failed==case['expected_failure_stages'],ref,expected=case['expected_failure_stages'],actual=failed)
            no_final=bool(output) and output.get('comparison') is None and output.get('claim_count') is None and output.get('outcome_counts') is None and output.get('explanation_references')==[] and stages.get('finalization',{}).get('status')=='not_executed' and stages.get('finalization',{}).get('output_sha256') is None
            book.add('no_final_output_on_failure',rid,no_final,ref)
            for name in ['mandatory_abstention','review_preservation','blocker_preservation','indeterminate_preservation','explanation_reference_traceability']:book.exclude(name,ref,'Expected failure; no final comparison or claim units')
        else:
            for name in ['failed_stage_attribution','no_final_output_on_failure']:book.exclude(name,ref,'Source-defined valid request')
            comparison=output.get('comparison') if output else None
            abstain=actual_status=='completed_abstaining' and bool(comparison) and comparison.get('overall_outcomes')==['comparison_ineligible','review_required','indeterminate'] and output.get('automatic_clinical_comparisons')==0 and output.get('clinical_verdict') is None
            book.add('mandatory_abstention',rid,abstain,ref)
            for ci,expected in enumerate(old['comparison']['claims']):
                unit=rid+'/claims/'+str(ci);cref=ref+' (expected comparison /claims/'+str(ci)+')'
                claims=comparison.get('claims',[]) if comparison else [];claim=claims[ci] if ci<len(claims) else {}
                integration=output.get('integration') if output else None
                iclaims=integration.get('claims',[]) if integration else [];source=iclaims[ci] if ci<len(iclaims) else {}
                identity=claim.get('source_claim',{}).get('claim_id')==expected['source_claim']['claim_id']
                book.add('review_preservation',unit,identity and claim.get('review_required') is True and claim.get('automatic_comparison_allowed') is False and 'parser_review_required' in claim.get('source_claim',{}).get('review_reasons',[]),cref)
                blockers=identity and _blockers_ok(integration) and claim.get('source_claim',{}).get('abstention_reasons')==source.get('abstention_reasons') and comparison.get('inherited_root_blockers')==integration.get('abstention_reasons') and [r['code'] for r in claim.get('restrictions',[])]==source.get('abstention_reasons')
                book.add('blocker_preservation',unit,blockers,cref)
                book.add('indeterminate_preservation',unit,identity and 'indeterminate' in claim.get('outcomes',[]) and claim.get('clinical_verdict') is None,cref)
                refs=output.get('explanation_references',[]) if output else [];actual_ref=refs[ci] if ci<len(refs) else {}
                expected_ref=dict(claim_id=expected['source_claim']['claim_id'],pointer=f'/comparison/claims/{ci}/explanation',text_sha256=hashlib.sha256(claim.get('explanation','').encode('utf-8')).hexdigest())
                book.add('explanation_reference_traceability',unit,identity and actual_ref==expected_ref,cref,expected=expected_ref,actual=actual_ref)
            if not old['comparison']['claims']:
                for name in ['review_preservation','blocker_preservation','indeterminate_preservation','explanation_reference_traceability']:book.exclude(name,ref,'Valid empty report; no final claim occurrences')
        expected_intermediate=category=='valid_input' or any(s in ['comparison','comparison_validation','finalization'] for s in case['expected_failure_stages'])
        if expected_intermediate:
            integration=output.get('integration') if output else None
            retained=_blockers_ok(integration) and integration.get('abstention_reasons')==old['integration']['abstention_reasons'] and [c['abstention_reasons'] for c in integration.get('claims',[])]==[c['abstention_reasons'] for c in old['integration']['claims']]
            book.add('trusted_intermediate_blocker_preservation',rid,retained,ref)
        else:book.exclude('trusted_intermediate_blocker_preservation',ref,'Specification expects failure before trusted integration publication')
        cases.append(dict(case_id=rid,fixture_reference=ref,category=category,expected_status=case['expected_status'],observed_status=actual_status,
            expected_failure_stages=case['expected_failure_stages'],observed_failure_stages=failed,stages=output.get('stages') if output else None,
            source_request_sha256=before,output_sha256=payload_hash(output) if output is not None else None,historical_output_sha256=payload_hash(old),
            serialized_observation_sha256=hashlib.sha256(encoded(first)).hexdigest(),source_validator_passed=validated,error=first['error'],
            claim_count=output.get('claim_count') if output else None,explanation_references=output.get('explanation_references') if output else None,
            final_comparison_published=output.get('comparison') is not None if output else False))
    return dict(track='D',source_phase='phase44',fixture_count=len(cases),category_counts=dict(Counter(c['category'] for c in cases)),cases=cases,metrics=book.finish())


ERROR_METRICS={
    'incorrect_source_acceptance':{'invalid_source_rejection','invalid_input_rejection','corrupted_output_rejection'},
    'incorrect_source_rejection':{'source_binding_acceptance','valid_input_completion'},
    'mapping_mismatch':{'exact_target_mapping'},'polarity_alteration':{'polarity_preservation'},'score_alteration':{'raw_score_preservation'},
    'missing_evidence_incorrect':{'missing_evidence_handling'},'unsupported_claim_incorrect':{'unsupported_claim_handling'},
    'review_or_abstention_loss':{'review_preservation','mandatory_abstention','indeterminate_preservation'},
    'explanation_reference_mismatch':{'explanation_source_traceability','explanation_reference_traceability'},
    'incorrect_stage_attribution':{'failed_stage_attribution','runtime_failure_attribution'},'final_output_after_failure':{'no_final_output_on_failure'},
    'nondeterministic_output':{'deterministic_replay'},'input_mutation':{'input_immutability'},
    'blocker_loss':{'blocker_preservation','trusted_intermediate_blocker_preservation'},
    'source_validation_or_historical_replay_mismatch':{'source_identity_hash_consistency','source_validation','historical_output_reproduction'}}


def error_analysis(metrics):
    categories=[]
    for category,names in ERROR_METRICS.items():
        relevant=[m for m in metrics if m['metric'] in names]
        failed=[dict(track=m['track'],source_phase=m['source_phase'],metric=m['metric'],**o) for m in relevant for o in m['observations'] if not o['passed']]
        categories.append(dict(category=category,observed_failed_checks=len(failed),applicable_checks=sum(m['denominator'] for m in relevant),failures=failed,
            interpretation='Zero observed failures means only within the tested synthetic specification units; correlated checks, no general error-free claim'))
    return dict(categories=categories,total_failed_metric_observations=sum(not o['passed'] for m in metrics for o in m['observations']),
        unexpected_api_exceptions_reported_in_case_ledgers=True,categories_may_overlap=True,clinical_errors_assessed=False)
