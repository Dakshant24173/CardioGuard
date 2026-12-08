"""Offline Phase 5.1 reference/split/readiness audit; never evaluates ECG scores."""
import argparse
import ast
from collections import Counter, defaultdict
from copy import deepcopy
import csv
import hashlib
import importlib.metadata
from itertools import combinations
import json
from pathlib import Path
import pickletools
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cardioguard.benchmark_audit import (
    DESCRIPTIONS, annotation_listing, audit_splits, check_fold_role, integral_id,
    partition_for_fold, require_design_action, review_mapping, synthetic_confusion_check,
    validate_readiness, validate_reference_use,
)
from cardioguard.ecg_evidence import TARGETS
from cardioguard.integration_contract import payload_hash


def synthetic_fixtures():
    cases = []
    def add(name, operation, inputs, expected):
        cases.append(dict(case_id=name, synthetic=True, operation=operation, inputs=inputs, expected=expected))
    for code, (_, canonical) in TARGETS.items():
        add("exact_" + code, "mapping", dict(code=code, description=DESCRIPTIONS[code], canonical=canonical), "exact_term_mapping")
    add("ambiguous_sinus_term", "mapping", dict(code="STACH", description="tachycardia", canonical="sinus_tachycardia"), "ambiguous")
    for name, code, desc, canonical in [("broad_normality", "NORM", "normal ECG", "sinus_rhythm"),
        ("flutter_not_fibrillation", "AFLT", "atrial flutter", "atrial_fibrillation"),
        ("generic_rate_not_sinus", "STACH", "sinus tachycardia", "tachycardia")]:
        add(name, "mapping", dict(code=code, description=desc, canonical=canonical), "unsupported")
    add("missing_reference_not_negative", "listing", dict(codes={"SR": 0.0}, code="AFIB"), "not_listed_unknown")
    add("zero_likelihood_not_negative", "listing", dict(codes={"AFIB": 0.0}, code="AFIB"), "dataset_listed")
    add("ambiguous_likelihood", "listing", dict(codes={"AFIB": True}, code="AFIB"), "rejected")
    records = [dict(ecg_id=str(i), patient_id=str(i), strat_fold=f, filename_lr=f"synthetic/{i}_lr") for i, f in [(1, 1), (2, 9), (3, 10)]]
    add("clean_patient_record_split", "split", records, True)
    patient = deepcopy(records); patient[2]["patient_id"] = "1"
    add("patient_overlap", "split", patient, False)
    duplicate = deepcopy(records); duplicate[2]["ecg_id"] = "1"
    add("recording_overlap", "split", duplicate, False)
    multifold = deepcopy(records); multifold.append(dict(ecg_id="4", patient_id="1", strat_fold=2, filename_lr="synthetic/4_lr"))
    add("same_partition_multiple_folds", "split", multifold, False)
    declared = deepcopy(records); declared[2]["declared_partition"] = "validation"
    add("declared_fold_leakage", "split", declared, False)
    path = deepcopy(records); path[2]["filename_lr"] = path[0]["filename_lr"]
    add("waveform_path_overlap", "split", path, False)
    invalid = deepcopy(records); invalid[2]["strat_fold"] = 11
    add("invalid_fold_not_reassigned", "split", invalid, False)
    for name, role, folds, outcome in [("validation_role", "validation", [9], "allowed_design_only"),
        ("test_not_development", "validation", [10], "rejected"), ("test_not_training", "training", [1, 10], "rejected"),
        ("final_test_role_is_not_execution", "final_test", [10], "allowed_design_only")]:
        add(name, "fold_role", dict(role=role, folds=folds), outcome)
    for action in ["threshold_tuning", "model_training", "test_performance", "calibration"]:
        add("reject_" + action, "design_action", dict(action=action), "rejected")
    add("metadata_audit_allowed", "design_action", dict(action="reference_inventory"), "allowed_design_only")
    for kind in ["dataset_annotation", "synthetic_gold", "model_output", "caller_assertion", "independent_reference"]:
        add("no_clinical_truth_from_" + kind, "reference_use", dict(kind=kind, use="clinical_diagnostic_accuracy"), "rejected")
    add("dataset_annotation_inventory_only", "reference_use", dict(kind="dataset_annotation", use="annotation_inventory"), "allowed_design_only")
    rows = [dict(record_id="fictional-" + str(i), **{"class": "AFIB"}, reference=ref, decision=decision, synthetic=True, reference_kind="synthetic_gold")
            for i, (ref, decision) in enumerate([(True, True), (True, True), (True, False), (False, True), (False, False), (None, False)])]
    rows.append(dict(record_id="fictional-0", **{"class": "SR"}, reference=True, decision=True, synthetic=True, reference_kind="synthetic_gold"))
    add("denominators_multilabel_unknown", "synthetic_confusion", rows, "checked")
    add("undefined_zero_denominators", "synthetic_confusion", [], "checked")
    bad = deepcopy(rows); bad[0]["decision"] = None
    add("missing_decision_not_negative", "synthetic_confusion", bad, "rejected")
    bad = deepcopy(rows); bad[0]["synthetic"] = False
    add("real_synthetic_provenance_separation", "synthetic_confusion", bad, "rejected")
    bad = deepcopy(rows); bad[0]["class"] = "NST_"
    add("unsupported_metric_class", "synthetic_confusion", bad, "rejected")
    readiness = dict(track_status=dict(A="blocked_missing_reference", B="partially_ready", C="ready_for_engineering_evaluation", D="ready_for_engineering_evaluation"),
        actual_ecg_performance_calculated=False, composite_metric=None, benchmarks=[dict(
            id="fictional_readiness", track="A", task="fictional diagnostic task", scope="clinical", reference_source="unavailable",
            sample_availability=dict(independent_references=0), patient_split="unavailable", annotation_limits=["Fictional fixture, not clinical evidence"],
            prerequisites=["Independent reference"], status="blocked_missing_reference", permitted_metrics=["Reference-gap reporting"],
            prohibited_claims=["Clinical accuracy"], next_action="Keep scoring blocked")])
    add("readiness_explicitly_blocked", "readiness", readiness, "allowed_design_only")
    bad = deepcopy(readiness); bad["benchmarks"][0]["status"] = "ready_for_engineering_evaluation"
    add("readiness_clinical_not_engineering_ready", "readiness", bad, "rejected")
    bad = deepcopy(readiness); del bad["track_status"]["D"]
    add("readiness_all_four_tracks_required", "readiness", bad, "rejected")
    return dict(synthetic_only=True, clinical_or_model_benchmark=False, cases=cases)


def evaluate_fixtures(fixtures):
    results = []
    for case in fixtures["cases"]:
        operation, data = case["operation"], case["inputs"]
        try:
            if operation == "mapping": detail = review_mapping(**data); actual = detail["status"]
            elif operation == "listing": detail = annotation_listing(**data); actual = detail["state"]
            elif operation == "split": detail = audit_splits(data); actual = detail["split_integrity_pass"]
            elif operation == "fold_role": detail = check_fold_role(**data); actual = "allowed_design_only"
            elif operation == "design_action": require_design_action(**data); detail = dict(execution_authorized=False); actual = "allowed_design_only"
            elif operation == "reference_use": validate_reference_use(**data); detail = dict(clinical_claim_authorized=False); actual = "allowed_design_only"
            elif operation == "synthetic_confusion": detail = synthetic_confusion_check(data); actual = "checked"
            elif operation == "readiness": detail = validate_readiness(data); actual = "allowed_design_only"
            else: raise ValueError("Unsupported fixture operation")
        except ValueError as exc:
            detail, actual = dict(error=str(exc)), "rejected"
        if actual != case["expected"]: raise ValueError("Synthetic tooling fixture failed: " + case["case_id"])
        results.append(dict(case_id=case["case_id"], actual=actual, detail=detail, expectation_met=True))
    return dict(synthetic_tooling_only=True, clinical_or_model_benchmark_result=False, cases=len(results), expectations_met=len(results), results=results)


def verify_preservation():
    """Check captured files and distribution versions without importing legacy code."""
    manifest = json.loads((ROOT / "artifacts/phase51/preservation_manifest.json").read_text())
    unchanged, allowed, unexpected = [], [], []
    for name, expected in manifest["sha256"].items():
        path = ROOT / name
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        if actual == expected: unchanged.append(name)
        elif name in manifest["allowed_existing_document_updates"] and actual is not None: allowed.append(name)
        else: unexpected.append(dict(path=name, expected=expected, actual=actual))
    distributions = importlib.metadata.distributions(path=[str(ROOT / ".runtime/exp0/python/Lib/site-packages")])
    current = sorted([dict(name=d.metadata["Name"], version=d.version) for d in distributions], key=lambda d: d["name"].casefold())
    expected = sorted(manifest["legacy_packages"], key=lambda d: d["name"].casefold())
    if unexpected or current != expected: raise ValueError("Preservation check failed: " + json.dumps(dict(files=unexpected, legacy_versions_match=current == expected)))
    return dict(captured_files=len(manifest["sha256"]), unchanged_files=len(unchanged), allowed_document_changes=allowed,
        unexpected_changes=unexpected, legacy_package_versions_verified=len(current), legacy_package_versions_unchanged=True,
        phase1_distribution_metadata_files_verified=sum(name.startswith('.venv/') and name.endswith('/METADATA') for name in unchanged),
        scope=manifest["scope"])


def run(output_dir):
    require_design_action("reference_inventory")
    output_dir = Path(output_dir).resolve()
    if output_dir != ROOT / "artifacts/phase51" and (ROOT / ".tmp").resolve() not in output_dir.parents:
        raise ValueError("Output must be artifacts/phase51 or a project .tmp child")
    verify_preservation()
    manifest = json.loads((ROOT / "artifacts/phase51/preservation_manifest.json").read_text())
    verified = {}
    def source(name):
        path = ROOT / name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if name not in manifest["sha256"] or digest != manifest["sha256"][name]: raise ValueError("Before-change source hash differs: " + name)
        verified[name] = digest
        return path
    def load(name): return json.loads(source(name).read_text(encoding="utf-8"))
    def rows(name):
        with source(name).open(encoding="utf-8", newline="") as stream: return list(csv.DictReader(stream))
    freeze = json.loads((ROOT / "artifacts/phase51/protocol_freeze.json").read_text())
    if hashlib.sha256((ROOT / freeze["protocol_path"]).read_bytes()).hexdigest() != freeze["protocol_sha256"]: raise ValueError("Frozen evaluation protocol changed")
    for name, expected in freeze["sources_sha256"].items():
        if hashlib.sha256(source(name).read_bytes()).hexdigest() != expected: raise ValueError("Frozen reference/source changed")
    data_path, statements_path = "data/raw/ptb-xl/ptbxl_database.csv", "data/raw/ptb-xl/scp_statements.csv"
    closure = load("data/reports/closure_audit.json")
    for name in [data_path, statements_path]:
        if verified.get(name) != closure["source_sha256"][Path(name).name]: raise ValueError("Metadata/catalog differs from audited release")
    catalog = {r[""]: r for r in rows(statements_path)}
    raw_rows = rows(data_path)
    metadata = [dict(ecg_id=integral_id(r["ecg_id"]), patient_id=integral_id(r["patient_id"]), strat_fold=int(integral_id(r["strat_fold"])),
        filename_lr=r["filename_lr"], filename_hr=r["filename_hr"], recording_date=r["recording_date"], scp_codes=ast.literal_eval(r["scp_codes"])) for r in raw_rows]
    del raw_rows  # report narrative columns are never inspected, retained or used
    split = audit_splits(metadata)
    by_id = {r["ecg_id"]: r for r in metadata}
    observed_codes = set().union(*(set(r["scp_codes"]) for r in metadata))
    if observed_codes - catalog.keys(): raise ValueError("Observed annotation outside catalog")
    config = load("configs/exp0/selected_bundle.json")
    for artifact in config["files"].values():
        if hashlib.sha256(source(artifact["path"]).read_bytes()).hexdigest() != artifact["sha256"]: raise ValueError("Selected model artifact mismatch")
    encoder = ROOT / config["files"]["encoder"]["path"]
    literals = [value for op, value, _ in pickletools.genops(encoder.read_bytes()) if op.name in ("BINUNICODE", "SHORT_BINUNICODE", "UNICODE") and value in config["classes"]]
    if literals != config["classes"] or config["target_indices"] != {k: v[0] for k, v in TARGETS.items()}: raise ValueError("Actual encoder/config target order differs")
    mappings = []
    for code, (index, canonical) in TARGETS.items():
        description = catalog.get(code, {}).get("description")
        mapping = dict(source_scp_code=code, source_description=description, canonical_finding=canonical, model_class_index=index, source_rhythm_flag=catalog.get(code, {}).get("rhythm"),
            **review_mapping(code, description, canonical))
        listed = [r for r in metadata if annotation_listing(r["scp_codes"], code)["state"] == "dataset_listed"]
        mapping.update(dataset_listed_recordings=len(listed), dataset_listed_unique_patients=len({r["patient_id"] for r in listed}),
            not_listed_clinical_unknown=len(metadata)-len(listed), independently_verified_clinical_negatives=0,
            likelihood_counts=dict(sorted(Counter(str(annotation_listing(r["scp_codes"], code)["likelihood"]) for r in listed).items())),
            listed_by_partition={p:sum(partition_for_fold(r["strat_fold"]) == p for r in listed) for p in ["train", "validation", "test"]},
            listing_fraction=dict(numerator=len(listed), denominator=len(metadata), value=len(listed)/len(metadata), meaning="Dataset annotation listing fraction, not clinical prevalence"),
            unsupported_assumptions=["No absent-label clinical negative", "No likelihood/100 clinical confidence", "No current episode/duration/severity/localization inference", "No broad normal ECG or generic-rate equivalence"])
        mappings.append(mapping)
    file_inventory = defaultdict(list)
    for directory in [ROOT / "data/raw/ptb-xl", ROOT / "data/raw/ptb-xl-phase25"]:
        for extension in ["*.hea", "*.dat"]:
            for path in directory.rglob(extension): file_inventory[path.relative_to(directory).as_posix()].append(path)
    available, availability_counts = [], {p:{"100_hz_pairs":0,"500_hz_pairs":0,"unique_ecg_ids":set()} for p in ["train","validation","test"]}
    for row in metadata:
        for field, frequency in [("filename_lr",100),("filename_hr",500)]:
            pair = {ext:file_inventory.get(row[field]+ext,[]) for ext in [".hea",".dat"]}
            if any(pair.values()):
                complete = all(pair.values())
                entry = dict(ecg_id=row["ecg_id"], patient_id=row["patient_id"], strat_fold=row["strat_fold"], frequency=frequency, record_path=row[field],
                    complete_pair=complete, multiple_file_locations=any(len(p)>1 for p in pair.values()), files=[p.relative_to(ROOT).as_posix() for paths in pair.values() for p in paths])
                available.append(entry)
                if complete:
                    group=availability_counts[partition_for_fold(row["strat_fold"])];group[str(frequency)+"_hz_pairs"]+=1;group["unique_ecg_ids"].add(row["ecg_id"])
    for group in availability_counts.values(): group["unique_ecg_ids"]=sorted(group["unique_ecg_ids"],key=int)
    rejected_requests = []
    for code, canonical in [("NORM","sinus_rhythm"),("AFLT","atrial_fibrillation"),("SARRH","sinus_rhythm"),("STACH","tachycardia"),("SBRAD","bradycardia")]:
        description=catalog[code]["description"]
        rejected_requests.append(dict(source_scp_code=code,source_description=description,requested_canonical=canonical,**review_mapping(code,description,canonical)))
    label_audit = dict(phase="5.1", dataset_version="1.0.3", metadata_sha256=verified[data_path],catalog_sha256=verified[statements_path],
        records=len(metadata),unique_patients=split["unique_patient_ids"],available_patient_identifier="patient_id",available_record_identifier="ecg_id",
        observed_scp_codes=sorted(observed_codes),scp_catalog=[dict(code=code,description=r["description"],diagnostic=r["diagnostic"] or None,form=r["form"] or None,rhythm=r["rhythm"] or None) for code,r in sorted(catalog.items())],
        mappings=mappings,unsupported_mapping_requests=rejected_requests,actual_ambiguous_target_mappings=sum(m["status"]=="ambiguous" for m in mappings),
        co_listed_targets={a+"__"+b:sum(a in r["scp_codes"] and b in r["scp_codes"] for r in metadata) for a,b in combinations(TARGETS,2)},
        waveforms=dict(available_representations=len(available),complete_pairs=sum(x["complete_pair"] for x in available),unique_local_ecg_ids=sorted({r["ecg_id"] for r in available},key=int),by_partition=availability_counts,inventory=available,
            waveform_quality_assessed=False,download_performed=False),
        recording_dates=dict(nonempty=sum(bool(r["recording_date"].strip()) for r in metadata),timezone_or_acquisition_clock_assurance_established=False),
        clinical_ground_truth_established=False,actual_ecg_performance_calculated=False,all_missing_target_labels_remain_unknown=True)
    historical = rows("artifacts/ptbxl_exp0_runtime/phase24_metadata/ptbxl_database.csv")
    htrain = [r for r in historical if int(r["strat_fold"])<=8 and ast.literal_eval(r["scp_codes"])]
    hids,hpatients={integral_id(r["ecg_id"]) for r in htrain},{integral_id(r["patient_id"]) for r in htrain}
    split["source_protocol_historical_training"] = dict(dataset_version="1.0.1",records=len(htrain),unique_patients=len(hpatients),actual_run_manifest=False,
        current_intersections={p:dict(record_ids=sorted(hids & set(split["memberships"][p]["record_ids"]),key=int),patient_ids=sorted(hpatients & set(split["memberships"][p]["patient_ids"]),key=int)) for p in ["validation","test"]},
        meaning="Pinned source protocol corroboration, not actual checkpoint exposure proof")
    saved=[]
    paths=[ROOT/"artifacts/ptbxl_exp0_runtime/single_record_inference.json"]+sorted((ROOT/"artifacts/ptbxl_exp0_runtime/phase24_records").glob('*.json'))+sorted((ROOT/"artifacts/ptbxl_exp0_runtime/phase25_records").glob('*.json'))
    for path in paths:
        name=path.relative_to(ROOT).as_posix();report=load(name);rid=integral_id(report["record_id"]);row=by_id[rid]
        if report["record_path"]!=row["filename_lr"] or report["metadata_sha256"]!=verified[data_path]: raise ValueError("Saved inference/current identity mismatch")
        if report["outputs"]["classes"]!=config["classes"]: raise ValueError("Saved report class map differs")
        saved.append(dict(path=name,sha256=verified[name],ecg_id=rid,patient_id=row["patient_id"],strat_fold=row["strat_fold"],partition=partition_for_fold(row["strat_fold"]),
            reference_kind="model_output",clinical_reference=False,raw_score_values_inspected_for_design=False))
    split.update(phase="5.1",dataset_version="1.0.3",metadata_sha256=verified[data_path],saved_inference_reports=saved,saved_report_file_count=len(saved),
        unique_saved_ecg_ids=sorted({r["ecg_id"] for r in saved},key=int),saved_unique_records_by_partition={p:len({r["ecg_id"] for r in saved if r["partition"]==p}) for p in ["train","validation","test"]},
        actual_checkpoint_training_exposure_verified=False,independent_test_established=False,test_metadata_support_previously_exposed=True,new_test_performance_calculated=False)
    gold32=load("artifacts/phase32/annotated_reports.json");eval32=load("artifacts/phase32/evaluation_results.json")
    gold33=load("artifacts/phase33/annotated_reports.json");eval33=load("artifacts/phase33/evaluation_results.json")
    if eval32["dataset_sha256"]!=verified["artifacts/phase32/annotated_reports.json"] or eval33["dataset_sha256"]!=verified["artifacts/phase33/annotated_reports.json"]:raise ValueError("Historical evaluation/gold provenance differs")
    development31=load("tests/fixtures/phase31_synthetic_reports.json")
    baseline=dict(phase31=dict(reports=len(development31),role="internally authored development, no independent human annotation established"),
        phase32=dict(reports=len(gold32["reports"]),claims=sum(len(r["claims"]) for r in gold32["reports"]),role="specification-driven development",extraction=eval32["overall"]["extraction"]),
        phase33=dict(reports=len(gold33["reports"]),claims=sum(len(r["claims"]) for r in gold33["reports"]),role="internal prediction-blinded, not design-blinded or independently annotated",versions={v:dict(extraction=s["primary"]["extraction"],field_agreement=s["primary"]["field_accuracy"],primary_error_counts=s["primary_error_counts"],mention_metrics=s["mention_metrics"]["score"]["extraction"] if s["mention_metrics"]["applicable"] else None) for v,s in eval33["versions"].items()}))
    phase_products={}
    for phase in ["phase41","phase42","phase43","phase44"]:
        summary=load("artifacts/"+phase+"/"+phase+"_summary.json")
        for name,detail in summary["products"].items():
            artifact="artifacts/"+phase+"/"+name
            if hashlib.sha256(source(artifact).read_bytes()).hexdigest()!=detail["sha256"]:raise ValueError("Historical product changed")
            if name.endswith('.json'): json.loads((ROOT/artifact).read_text())  # inspect actual payload/schema
        phase_products[phase]=dict(products_sha256={n:d["sha256"] for n,d in summary["products"].items()})
    c=load("artifacts/phase42/integration_results.json");comp=load("artifacts/phase43/comparison_results.json");pipe=load("artifacts/phase44/pipeline_results.json");pipe_inputs=load("artifacts/phase44/synthetic_pipeline_examples.json")
    baseline.update(phase42=dict(cases=len(c["results"]),accepted=sum('integration' in r for r in c["results"]),reference="synthetic specification/caller assertions, not real pairings"),phase43=comp["engineering_evaluation"],phase44=pipe["engineering_evaluation"],
        phase44_expected_subsets=dict(valid=sum(r["expected_status"]=='completed_abstaining' for r in pipe_inputs["cases"]),invalid_input=sum(r["expected_status"]=='rejected' and r["fault"] is None for r in pipe_inputs["cases"]),corrupted_output=sum(r["expected_status"]=='rejected' and r["fault"] is not None for r in pipe_inputs["cases"]),injected_execution_error=sum(r["expected_status"]=='execution_error' for r in pipe_inputs["cases"])))
    parity=load("artifacts/ptbxl_exp0_runtime/phase25_reference_parity.json")
    split["historical_parity_reuse"]=dict(unique_records=parity["aggregate"]["records_compared"],patients=parity["aggregate"]["unique_patients_compared"],all_validation=True,probability_comparisons=parity["aggregate"]["probability_comparisons"],permitted="Engineering replay and annotation inventory only",not_independent_accuracy_or_representative_cohort=True)
    entries=[]
    def entry(ident,track,task,scope,reference,sample,patient,status,permitted,blocked,prerequisites,next_action):
        entries.append(dict(id=ident,track=track,task=task,scope=scope,reference_source=reference,sample_availability=sample,patient_split=patient,annotation_limits=blocked,prerequisites=prerequisites,status=status,permitted_metrics=permitted,prohibited_claims=["Clinical validation", "Composite four-track accuracy"]+blocked,next_action=next_action))
    entry("A_inventory","A","Reference/mapping/availability inventory","engineering","dataset_annotation",dict(records=len(metadata),patients=split['unique_patient_ids'],local_100_hz_pairs=sum(v['100_hz_pairs'] for v in availability_counts.values())),"Metadata-disjoint patient folds; waveform duplicate/exposure independence not established","ready_for_engineering_evaluation",["annotation listing support/fractions","unknown label counts","split intersections","local file availability"],["Disease prevalence or diagnostic accuracy from unlisted labels"],[],"Preserve census and resolve binary reference/provenance before performance")
    for m in mappings:
        entry("A_"+m['source_scp_code'],"A",m['canonical_finding']+" discrimination","clinical","dataset_annotation, no independent complete binary reference",dict(listed=m['dataset_listed_recordings'],unlisted_unknown=m['not_listed_clinical_unknown'],clinical_negatives=0),"Source metadata split verified; actual run/exposure unresolved","blocked_missing_reference",["Annotation inventory only"],["Sensitivity/specificity/precision/F1/AUROC/AP/clinical prevalence now"],["Explicit positive/negative reference ascertainment","Actual checkpoint exposure assurance","Complete predeclared waveform/score cohort","Approved validation/operating policy if binary decisions"],"Do not calculate model performance; independently justify references first")
    entry("A_independent_test","A","Independent current fold-10 test","clinical","dataset_annotation; actual checkpoint run manifest unavailable",dict(records=split['partition_counts']['test']['records'],local_100_hz_pairs=availability_counts['test']['100_hz_pairs'],saved_inference_records=split['saved_unique_records_by_partition']['test']),"Current patient separation passes, independence unproven","blocked_provenance",["Metadata/exposure limitation reporting"],["Independent unseen test accuracy"],["Checkpoint actual training/exposure provenance","Appropriate independent references and waveform coverage","Sealed authorized final analysis"],"No test performance or threshold choices")
    entry("B_historical_synthetic","B","Frozen parser engineering baseline","engineering","internal synthetic gold",dict(reports=72,claims=104),"not_applicable: synthetic report IDs are not real patient identities","ready_for_engineering_evaluation",["Unchanged Phase 3.3 source/mention P/R and field/error/span metrics"],["Independent human/clinical NLP gold or generalization"],["Retain historical matching units and denominators"],"Preserve baseline; any new tuning needs new development and separately frozen evaluation")
    entry("B_independent_annotation","B","Independent report-language evaluation","clinical","unavailable",dict(independently_annotated_reports=0),"Unavailable until trusted cohort/patient identity exists","blocked_independent_annotation",["Reference-gap reporting"],["Clinical/parser accuracy from internal authored cases"],["Independent annotation/adjudication","Frozen gold before new predictions","Template/patient grouping"],"Obtain separately authorized independent material; do not relabel development as test")
    entry("C_engineering","C","Association/mapping/comparison invariants","engineering","synthetic specification and caller assertions",dict(phase42_cases=len(c['results']),phase43_cases=comp['engineering_evaluation']['cases']),"not_applicable: no actual report/ECG pairing established","ready_for_engineering_evaluation",["Source binding acceptance/rejection","Exact mapping/polarity preservation","Unknown/abstention/review handling","Replay and explanation traceability"],["Diagnostic or verification accuracy"],[],"Design versioned engineering cases only; retain all blockers")
    entry("C_clinical_verification","C","Clinical supported/contradicted decisions","clinical","unavailable independent pairing/reference",dict(clinical_verdicts=0),"Unavailable/unverified real pairing","not_applicable",["Abstention coverage as an engineering state"],["Clinical verification confusion matrix under all-abstaining policy"],["Authenticated report/acquisition pairing","Independent adjudication and justified eligible policy"],"Do not manufacture verdicts or ground truth")
    entry("D_pipeline","D","Orchestration execution/failure consistency","engineering","fictional requests and explicit fault expectations",baseline['phase44_expected_subsets'],"not_applicable: fictional identity assertions","ready_for_engineering_evaluation",["Valid-input completion","Invalid-input rejection","Separate corrupted-output/runtime failure attribution","No final output on failure","Determinism/immutability/blocker preservation"],["Clinical correctness or model generalization"],[],"Use explicit frozen expected subsets/denominators; do not score a composite")
    matrix=validate_readiness(dict(phase="5.1",protocol_version=freeze['protocol_version'],protocol_sha256=freeze['protocol_sha256'],track_status={"A":"partially_ready","B":"partially_ready","C":"ready_for_engineering_evaluation","D":"ready_for_engineering_evaluation"},
        benchmarks=entries,historical_baselines=baseline,historical_phase_products=phase_products,
        reference_kinds={"independent_reference":"Not available for current clinical evaluation","dataset_annotation":"PTB-XL code membership, not exhaustive clinical truth","synthetic_gold":"Internally specified/frozen, not independent clinical gold","internally_authored_development":"Phase 3.1/3.2; no separate human annotation established","model_output":"Saved predictions, never ground-truth reference","caller_assertion":"Explicit synthetic/unverified associations, not authenticated pairing","unavailable":"Clinical negatives, independent NLP/paired references, actual-run proof missing"},
        actual_ecg_performance_calculated=False,clinical_diagnostic_evaluation_ready=False,composite_metric=None,source_sha256=verified))
    fixtures=synthetic_fixtures();fixture_results=evaluate_fixtures(fixtures)
    output_dir.mkdir(parents=True,exist_ok=True)
    products={"label_mapping_audit.json":label_audit,"split_audit.json":split,"benchmark_readiness.json":matrix,"synthetic_benchmark_fixtures.json":dict(fixtures,tool_validation=fixture_results)}
    for name,value in products.items():(output_dir/name).write_text(json.dumps(value,indent=2,sort_keys=True,ensure_ascii=True,allow_nan=False),encoding='utf-8')
    lines=["# Benchmark readiness — generated Phase 5.1 matrix","", "Clinical diagnostic evaluation is not ready. No composite accuracy or actual ECG performance is calculated.","", "| ID | Track | Task | Status |", "|---|---|---|---|"]
    lines += [f"| {e['id']} | {e['track']} | {e['task']} | {e['status']} |" for e in entries]
    for e in entries:
        lines += ["", "## "+e['id'],"", "Reference: "+e['reference_source'],"", "Availability: "+json.dumps(e['sample_availability'],sort_keys=True),"", "Patient split: "+e['patient_split'],"", "Annotation limits: "+"; ".join(e['annotation_limits']),"", "Prerequisites: "+("; ".join(e['prerequisites']) or "Engineering fixture requirements only"),"", "Permitted metrics: "+"; ".join(e['permitted_metrics']),"", "Prohibited claims: "+"; ".join(e['prohibited_claims']),"", "Next action: "+e['next_action']]
    (output_dir/'benchmark_readiness.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return dict(records=len(metadata),patients=split['unique_patient_ids'],split_integrity_pass=split['split_integrity_pass'],exact_target_mappings=sum(m['status']=='exact_term_mapping' for m in mappings),unsupported_mapping_requests=len(rejected_requests),
        local_waveform_pairs=label_audit['waveforms']['complete_pairs'],unique_saved_inference_records=len(split['unique_saved_ecg_ids']),synthetic_cases=fixture_results['cases'],synthetic_expectations_met=fixture_results['expectations_met'],
        track_status=matrix['track_status'],actual_ecg_performance_calculated=False,clinical_diagnostic_evaluation_ready=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',type=Path,default=ROOT/'artifacts/phase51')
    print(json.dumps(run(parser.parse_args().output_dir),indent=2))
