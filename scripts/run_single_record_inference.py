"""Local one-record exp0 inference smoke test; never downloads data or diagnoses."""
import argparse
import csv
import hashlib
import json
import os
import sys
import traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
sys.path.insert(0,str(ROOT/"scripts"))
os.environ.setdefault("MPLBACKEND","Agg")
os.environ.setdefault("MPLCONFIGDIR",str(ROOT/".runtime/exp0/matplotlib"))
from verify_exp0_loading import verify_loading
from cardioguard.preprocessing import validate_ecg,prepare_exp0_crops
from cardioguard.ecg_inference import infer_exp0_crops,compare_repeated

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def execute(data_root,relative,progress=None):
    progress = progress if progress is not None else {}
    import numpy as np
    import wfdb
    import torch
    root=Path(data_root).resolve();record=(root/relative).resolve()
    if os.path.commonpath([str(root),str(record)]) != str(root):
        raise ValueError("Recording path escapes data root")
    relative=record.relative_to(root).as_posix()
    metadata=root/"ptbxl_database.csv"
    provenance=json.loads((ROOT/"data/reports/closure_audit.json").read_text(encoding="utf-8"))
    if digest(metadata)!=provenance["source_sha256"]["ptbxl_database.csv"]:
        raise ValueError("Metadata differs from audited PTB-XL 1.0.3 release")
    with metadata.open(encoding="utf-8",newline="") as stream:
        rows=[row for row in csv.DictReader(stream) if row["filename_lr"]==relative]
    if len(rows)!=1: raise ValueError("Exactly one 100 Hz metadata record must match")
    paths=[record.with_suffix(ext) for ext in [".hea",".dat"]]
    if not all(path.is_file() and path.stat().st_size>0 for path in paths):
        raise FileNotFoundError("Local WFDB header/data pair missing; no download attempted")
    raw_hashes={path.name:digest(path) for path in paths}
    signal,header=wfdb.rdsamp(str(record))
    input_info=validate_ecg(signal,header["fs"],header["sig_name"],header["units"])
    if header["sig_len"]!=1000 or header["n_sig"]!=12:
        raise ValueError("WFDB dimensions do not match validated signal")
    original=signal.copy()
    loading={}
    model,scaler,encoder=verify_loading(loading)
    crops,preprocessing=prepare_exp0_crops(signal,header["fs"],header["sig_name"],header["units"],scaler)
    torch.set_num_threads(1)
    first=infer_exp0_crops(model,crops)
    progress["inference_executed"]=True
    second=infer_exp0_crops(model,crops)
    repeat=compare_repeated(first,second)
    if not repeat["consistent"]: raise ValueError("Repeated inference exceeded tolerance")
    from exp0_source_witness import check_source_path
    parity=check_source_path(model,scaler,signal,crops,first)
    if not parity["passed"]: raise ValueError("Original source-path comparison failed")
    if not np.array_equal(signal,original) or any(digest(path)!=raw_hashes[path.name] for path in paths):
        raise ValueError("Raw ECG was modified")
    target_indices=loading["target_indices"]
    return dict(status="passed",inference_executed=True,record_id=rows[0]["ecg_id"],record_name=record.name,record_path=relative,dataset_release="1.0.3",input=input_info,input_sha256=raw_hashes,metadata_sha256=digest(metadata),model=dict(selection="exp0",official_commit="903cadc903772b7800fa17f1556c6a320de45fd3",checkpoint_sha256=loading["artifact_sha256"]["weights"],scaler_sha256=loading["artifact_sha256"]["scaler"],encoder_sha256=loading["artifact_sha256"]["encoder"],strict_loading=loading["strict_loading"],evaluation_mode=not model.training,gradient_tracking=False,cpu_threads=1),preprocessing=preprocessing,outputs=dict(per_crop_logit_shape=list(first["crop_logits"].shape),per_crop_probability_shape=list(first["crop_probabilities"].shape),aggregated_shape=list(first["aggregated_probabilities"].shape),all_finite=bool(all(np.isfinite(value).all() for value in first.values())),probabilities_in_unit_interval=bool(np.all(first["crop_probabilities"]>=0) and np.all(first["crop_probabilities"]<=1)),crop_logits=first["crop_logits"].tolist(),crop_probabilities=first["crop_probabilities"].tolist(),aggregated_probabilities=first["aggregated_probabilities"].tolist(),classes=encoder.classes_.tolist(),target_indices=target_indices,target_probability_scores={name:float(first["aggregated_probabilities"][index]) for name,index in target_indices.items()},aggregation="classwise maximum of sigmoid probabilities after crop forward passes"),reproducibility=repeat,source_path_parity=parity,runtime=loading["runtime"],raw_signal_unchanged=True,archived_prediction_reference_parity=False,clinical_validation=False,clinical_findings_enabled=False,unique_records_inferred=1,forward_batches_for_same_record=3)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root",default=str(ROOT/"data/raw/ptb-xl"))
    parser.add_argument("--record",default="records100/00000/00001_lr")
    parser.add_argument("--report",default=str(ROOT/"artifacts/ptbxl_exp0_runtime/single_record_inference.json"))
    args=parser.parse_args()
    # These modules and the saved model deliberately run only in the pinned runtime.
    if Path(sys.executable).resolve().parent != ROOT/".runtime/exp0/python":
        parser.error("Use .runtime/exp0/python/python.exe")
    progress={"inference_executed":False}
    try: result=execute(args.data_root,args.record,progress)
    except Exception as exc: result=dict(status="failed",error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc(),**progress)
    destination=Path(args.report).resolve()
    for protected in [ROOT/"data/raw",ROOT/"artifacts/ptbxl_exp0_audit",ROOT/"src",ROOT/"configs"]:
        if os.path.commonpath([str(destination),str(protected.resolve())])==str(protected.resolve()):
            parser.error("Report path targets protected source/data/artifacts")
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    summary={key:value for key,value in result.items() if key in ["status","record_id","record_name","inference_executed","reproducibility","error","error_type"]}
    if "outputs" in result:
        summary.update(model_input_shape=result["preprocessing"]["model_input_shape"],per_crop_output_shape=result["outputs"]["per_crop_logit_shape"],aggregated_output_shape=result["outputs"]["aggregated_shape"],source_path_parity=result["source_path_parity"]["passed"])
    print(json.dumps(summary,indent=2))
    return 0 if result["status"]=="passed" else 1

if __name__=="__main__":
    if hasattr(sys.stdout,"reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
