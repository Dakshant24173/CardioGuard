"""Offline evaluation of frozen, manually annotated synthetic reports only."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from cardioguard.report_parser import parse_report
from cardioguard.claim_evaluation import evaluate


def run(output):
    folder=ROOT/"artifacts/phase32"
    freeze=json.loads((folder/"annotation_freeze.json").read_text())
    source=folder/"annotated_reports.json"
    for path,key in [(source,"dataset_sha256"),(folder/"annotation_source.py","authoring_source_sha256"),(ROOT/"docs/phase3_2_annotation_guidelines.md","guidelines_sha256")]:
        if hashlib.sha256(path.read_bytes()).hexdigest()!=freeze[key]:raise ValueError("Frozen annotation provenance changed: "+str(path))
    data=json.loads(source.read_text())
    result=evaluate(data["reports"],parse_report)
    result.update(dataset_sha256=freeze["dataset_sha256"],dataset_version=data["dataset_version"],schema_version="1.2",parser_version="rules-0.2.0")
    result["results_sha256"]=hashlib.sha256(json.dumps(result,sort_keys=True,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2,ensure_ascii=True),encoding="utf-8")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"artifacts/phase32/evaluation_results.json")
    args=parser.parse_args();r=run(args.output)
    print(json.dumps({k:v for k,v in r["overall"].items() if k not in {"mismatches"}},indent=2))
    print("Mismatch entries:",len(r["overall"]["mismatches"]),"Results SHA-256:",r["results_sha256"])
