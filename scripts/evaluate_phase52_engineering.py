"""Evaluate frozen Phase 4 engineering fixtures; exclusive outputs, no ECG inference."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cardioguard.engineering_evaluation import VERSION, encoded, error_analysis, evaluate_c, evaluate_d, verify_case_plan
from cardioguard.integration_contract import ReportECGIntegration
from cardioguard.comparison_contract import EvidenceComparison
from cardioguard.pipeline_contract import PipelineRun

CANONICAL = ROOT / "artifacts/phase52"
OUTPUTS = ["track_c_results.json", "track_d_results.json", "engineering_metrics.json", "error_analysis.json", "evaluation_manifest.json"]
CODE = ["src/cardioguard/engineering_evaluation.py", "scripts/evaluate_phase52_engineering.py"]


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path): return json.loads(path.read_text(encoding="utf-8"))


def verify_history(root=ROOT):
    manifest = load(root / "artifacts/phase52/preservation_manifest.json")
    unchanged, allowed, bad = [], [], []
    for name, expected in manifest["sha256"].items():
        path = root / name; actual = sha(path) if path.is_file() else None
        if actual == expected: unchanged.append(name)
        elif name in manifest["allowed_existing_document_updates"] and actual is not None: allowed.append(name)
        else: bad.append(name)
    current = sorted([dict(name=d.metadata['Name'],version=d.version) for d in importlib.metadata.distributions(path=[str(root/'.runtime/exp0/python/Lib/site-packages')])],key=lambda d:d['name'].casefold())
    if bad or current != sorted(manifest['legacy_packages'],key=lambda d:d['name'].casefold()): raise ValueError("Historical file/package preservation failed: " + repr(bad))
    freeze = load(root/'artifacts/phase51/protocol_freeze.json')
    if sha(root/freeze['protocol_path']) != freeze['protocol_sha256']: raise ValueError("Frozen Phase 5.1 protocol hash differs")
    for name,digest in freeze['sources_sha256'].items():
        if sha(root/name) != digest: raise ValueError("Frozen protocol source changed: " + name)
    return dict(captured_files=len(manifest['sha256']),unchanged_files=len(unchanged),allowed_document_updates=allowed,unexpected_changes=[],
        phase1_distribution_metadata_files_verified=sum(n.startswith('.venv/') and n.endswith('/METADATA') for n in unchanged),legacy_package_versions_verified=len(current),scope=manifest['scope'])


def sources():
    baseline=load(CANONICAL/'preservation_manifest.json')
    names=[n for n in baseline['sha256'] if n.startswith('src/cardioguard/') and n.endswith('.py') or n.startswith(('artifacts/phase42/','artifacts/phase43/','artifacts/phase44/')) and n.endswith('.json')]
    names += ['scripts/evaluate_report_ecg_integration.py','scripts/evaluate_evidence_comparison.py','scripts/evaluate_pipeline.py',
        'docs/phase5_1_evaluation_protocol.md','artifacts/phase51/protocol_freeze.json','artifacts/phase51/benchmark_readiness.json',
        'artifacts/phase51/phase51_summary.json','configs/exp0/selected_bundle.json']
    return {n:baseline['sha256'][n] for n in sorted(set(names))}


def read_sources():
    loaded={}
    for phase,fixture,result,cls,schema in [
        ('phase42','synthetic_integration_examples.json','integration_results.json',ReportECGIntegration,'integration.schema.json'),
        ('phase43','synthetic_comparison_examples.json','comparison_results.json',EvidenceComparison,'comparison.schema.json'),
        ('phase44','synthetic_pipeline_examples.json','pipeline_results.json',PipelineRun,'pipeline.schema.json')]:
        folder=ROOT/'artifacts'/phase
        examples,historical=load(folder/fixture),load(folder/result)
        actual_schema=load(folder/schema)
        if {k:v for k,v in actual_schema.items() if k not in {'$schema','$id','$comment'}} != cls.model_json_schema():raise ValueError('Historical schema/source version differs: '+phase)
        if [c['case_id'] for c in examples['cases']] != [r['case_id'] for r in historical['results']]: raise ValueError('Historical result/fixture order differs: '+phase)
        # Validate each saved successful payload, and every saved PipelineRun (including failures).
        for row in historical['results']:
            payload=row.get('integration' if phase=='phase42' else 'comparison' if phase=='phase43' else 'pipeline')
            if payload is not None:cls.model_validate(payload)
        loaded[phase]=(examples,historical)
    return loaded


def prepare_manifest(data):
    path=CANONICAL/'evaluation_manifest.json'
    freeze=load(ROOT/'artifacts/phase51/protocol_freeze.json')
    plan=verify_case_plan(*(data[p][0] for p in ['phase42','phase43','phase44']))
    base=dict(evaluation_version=VERSION,protocol_identifier=freeze['protocol_version'],protocol_sha256=freeze['protocol_sha256'],
        source_artifact_sha256=sources(),evaluation_code_sha256={n:sha(ROOT/n) for n in CODE},case_plan=plan,
        engineering_only=True,clinical_performance_calculated=False,random_sampling=False,
        test_results_reference='artifacts/phase52/phase52_summary.json#/tests',
        timestamp_policy='Fixed at first evaluation manifest creation; all later replay uses this same timestamp, not a new run clock')
    if path.exists():
        value=load(path)
        if {k:v for k,v in value.items() if k!='evaluation_timestamp_utc'} != base:raise ValueError('Frozen evaluation manifest/input/code differs; do not overwrite')
        return value
    value=dict(base,evaluation_timestamp_utc=datetime.now(timezone.utc).isoformat())
    with path.open('xb') as stream:stream.write(encoded(value))
    return value


def run(output_dir):
    output_dir=Path(output_dir).resolve()
    if output_dir!=CANONICAL and (ROOT/'.tmp').resolve() not in output_dir.parents:raise ValueError('Output must be artifacts/phase52 or a project .tmp child')
    existing=set(p.name for p in output_dir.iterdir()) if output_dir.exists() else set()
    permitted={'preservation_manifest.json','evaluation_manifest.json'} if output_dir==CANONICAL else set()
    if existing-permitted:raise ValueError('Output directory must be new/empty; canonical first results cannot be overwritten. Use --output-dir with a fresh .tmp child')
    verify_history()
    data=read_sources();manifest=prepare_manifest(data)
    for name,digest in manifest['source_artifact_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Evaluation source hash changed: '+name)
    spec=importlib.util.spec_from_file_location('preserved_phase44_harness',ROOT/'scripts/evaluate_pipeline.py')
    harness=importlib.util.module_from_spec(spec);spec.loader.exec_module(harness)
    c=[evaluate_c(*data[p],p) for p in ['phase42','phase43']]
    d=evaluate_d(*data['phase44'],harness)
    metrics=[m for phase in c+[d] for m in phase['metrics']]
    errors=error_analysis(metrics)
    common=dict(evaluation_version=VERSION,evaluation_timestamp_utc=manifest['evaluation_timestamp_utc'],
        protocol_identifier=manifest['protocol_identifier'],protocol_sha256=manifest['protocol_sha256'],
        source_artifact_sha256=manifest['source_artifact_sha256'],evaluation_code_sha256=manifest['evaluation_code_sha256'],
        evaluation_manifest_sha256=sha(CANONICAL/'evaluation_manifest.json'),engineering_only=True,clinical_performance_calculated=False,
        test_results=dict(reference=manifest['test_results_reference'],meaning='Executed test results recorded separately at closure; no pass count inferred from metric rates'))
    products={
        'track_c_results.json':dict(common,track='C',evaluations=c,case_overlap=manifest['case_plan']['overlap_phase42_phase43'],pooling_permitted=False),
        'track_d_results.json':dict(common,**d),
        'engineering_metrics.json':dict(common,tracks=['C','D'],metrics=metrics,composite_metric=None,independence_assumption=False),
        'error_analysis.json':dict(common,tracks=['C','D'],**errors),
        'evaluation_manifest.json':manifest}
    output_dir.mkdir(parents=True,exist_ok=True)
    for name,value in products.items():
        if output_dir==CANONICAL and name=='evaluation_manifest.json':continue
        with (output_dir/name).open('xb') as stream:stream.write(encoded(value))
    return dict(track_c_fixture_counts={r['source_phase']:r['fixture_count'] for r in c},track_d_category_counts=d['category_counts'],
        available_metrics=sum(m['status']=='available' for m in metrics),unavailable_metrics=sum(m['status']=='unavailable' for m in metrics),
        failed_metric_observations=errors['total_failed_metric_observations'],clinical_performance_calculated=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,default=CANONICAL)
    print(json.dumps(run(parser.parse_args().output_dir),indent=2))
