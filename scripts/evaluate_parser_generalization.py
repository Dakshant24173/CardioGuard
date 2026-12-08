"""Evaluate the frozen existing parsers on separately frozen synthetic gold."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from cardioguard.adversarial_evaluation import evaluate_versions
from cardioguard.report_parser import parse_report


def run(output):
    folder=ROOT/"artifacts/phase33"
    freeze=json.loads((folder/"annotation_freeze.json").read_text())
    locked=dict(freeze["locked_files_sha256"])
    locked.update({"artifacts/phase33/annotated_reports.json":freeze["dataset_sha256"],
        "artifacts/phase33/annotation_source.py":freeze["authoring_source_sha256"],
        "docs/phase3_3_evaluation_protocol.md":freeze["protocol_sha256"]})
    for name,expected in locked.items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:raise ValueError("Frozen experiment file changed: "+name)
    # Protect all prior files and the frozen gold/protocol from output mistakes.
    output=Path(output).resolve()
    if output!=folder/"evaluation_results.json" and not (ROOT/".tmp").resolve() in output.parents:
        raise ValueError("Output must be the Phase 3.3 result or a project .tmp path")
    data=json.loads((folder/"annotated_reports.json").read_text())
    result=evaluate_versions(data["reports"],parse_report)
    result.update(dataset_version=data["dataset_version"],dataset_sha256=freeze["dataset_sha256"],parser_files_sha256=freeze["locked_files_sha256"],parser_tuned_on_evaluation=False)
    result["results_sha256"]=hashlib.sha256(json.dumps(result,sort_keys=True,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()
    payload=json.dumps(result,indent=2,ensure_ascii=True)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(payload,encoding="utf-8")
    if output==folder/"evaluation_results.json":
        initial=folder/"initial_evaluation_results.json"
        if not initial.exists():
            with initial.open("x",encoding="utf-8") as stream:stream.write(payload)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"artifacts/phase33/evaluation_results.json")
    result=run(parser.parse_args().output)
    for version,values in result["versions"].items():
        print(json.dumps(dict(version=version,extraction=values["primary"]["extraction"],end_to_end=values["primary"]["field_accuracy"],matched_only=values["matched_only_field_agreement"],error_counts=values["primary_error_counts"]),indent=2))
    print("Results SHA-256:",result["results_sha256"])
