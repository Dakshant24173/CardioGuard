"""Strict loading only: no ECG loading, preprocessing, forward pass or training."""
import argparse
import hashlib
import json
import os
import pickle
import platform
import sys
import traceback
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/exp0/selected_bundle.json"

def verify_file(path, expected):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError("Selected artifact missing: {}".format(path))
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError("Selected artifact hash mismatch: {} (actual {})".format(path, actual))
    return actual

def verify_bundle():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    hashes = {name:verify_file(ROOT / item["path"], item["sha256"]) for name,item in config["files"].items()}
    return config, hashes

def rejected_strictly(model, state):
    try:
        model.load_state_dict(state, strict=True)
    except RuntimeError as exc:
        return str(exc)
    raise AssertionError("Strict loading accepted an invalid state dictionary")

def verify_loading(report):
    config, hashes = verify_bundle()
    report.update(artifact_hashes_verified=True, artifact_sha256=hashes)
    os.environ.setdefault("MPLBACKEND", "Agg")
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".runtime/exp0/matplotlib"))
    import torch
    import numpy as np
    import sklearn
    import fastai
    import pkg_resources
    runtime_root = (ROOT / ".runtime/exp0/python").resolve()
    if Path(sys.executable).resolve().parent != runtime_root:
        raise RuntimeError("Use the isolated .runtime/exp0/python/python.exe interpreter")
    versions = {name:pkg_resources.get_distribution(name).version for name in ["torch","fastai","scikit-learn","numpy","scipy","pandas","matplotlib","wfdb","pip"]}
    assert platform.python_version() == "3.7.4"
    assert versions["torch"] == "1.2.0+cpu"
    assert versions["fastai"] == "1.0.59"
    assert versions["scikit-learn"] == "0.21.3"
    assert versions["numpy"] == "1.17.2"
    report.update(runtime_installed=True, runtime=dict(executable=sys.executable, python=platform.python_version(),packages=versions,sys_path=sys.path,isolated=bool(sys.flags.isolated)))
    sys.path.insert(0, str(ROOT / "artifacts/ptbxl_exp0_audit/original_source/code"))
    from models.xresnet1d import xresnet1d101
    model = xresnet1d101(num_classes=71, input_channels=12, kernel_size=5, ps_head=0.5, lin_ftrs_head=[128])
    checkpoint = torch.load(str(ROOT / config["files"]["weights"]["path"]), map_location="cpu")
    assert isinstance(checkpoint, dict) and "model" in checkpoint
    state = checkpoint["model"]
    result = model.load_state_dict(state, strict=True)
    missing = list(getattr(result,"missing_keys",[]))
    unexpected = list(getattr(result,"unexpected_keys",[]))
    assert missing == unexpected == []
    head = model.get_output_layer()
    assert head.out_features == config["output_dimension"] == 71
    assert list(head.weight.shape) == [71,128]
    first = next(iter(state))
    incomplete = OrderedDict(state)
    del incomplete[first]
    missing_error = rejected_strictly(model,incomplete)
    extra = OrderedDict(state)
    extra["__unexpected_audit_parameter__"] = state[first]
    unexpected_error = rejected_strictly(model,extra)
    # Restore the exact original dictionary after negative checks; no file is changed.
    model.load_state_dict(state,strict=True)
    model.eval()
    report.update(model_loaded=True,strict_loading=dict(strict=True,missing_keys=missing,unexpected_keys=unexpected,state_key="model",state_entries=len(state),missing_parameter_rejected=True,unexpected_parameter_rejected=True,missing_probe_error=missing_error,unexpected_probe_error=unexpected_error),output_dimension=head.out_features)
    with (ROOT / config["files"]["scaler"]["path"]).open("rb") as stream:
        scaler=pickle.load(stream)
    with (ROOT / config["files"]["encoder"]["path"]).open("rb") as stream:
        encoder=pickle.load(stream)
    assert encoder.classes_.tolist() == config["classes"]
    assert len(encoder.classes_) == 71
    indices={name:int(np.flatnonzero(encoder.classes_==name)[0]) for name in config["target_indices"]}
    assert indices == config["target_indices"]
    expected=config["scaler"]
    for name in ["mean_","var_","scale_"]:
        assert np.array_equal(getattr(scaler,name),np.array(expected[name]))
    assert int(scaler.n_samples_seen_)==expected["n_samples_seen_"]
    assert scaler.with_mean and scaler.with_std
    report.update(scaler_loaded=True,encoder_loaded=True,target_indices=indices,scaler_parameters={name:getattr(scaler,name).tolist() for name in ["mean_","var_","scale_"]},scaler_samples_seen=int(scaler.n_samples_seen_),classes=encoder.classes_.tolist(),status="passed")
    return model, scaler, encoder


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report",default=str(ROOT/"artifacts/ptbxl_exp0_runtime/loading_result.json"))
    parser.add_argument("--hashes-only",action="store_true")
    args=parser.parse_args()
    report=dict(selection="exp0",artifact_hashes_verified=False,runtime_installed=False,model_loaded=False,scaler_loaded=False,encoder_loaded=False,inference_verified=False,forward_pass_executed=False,status="failed")
    try:
        if args.hashes_only:
            _,hashes=verify_bundle();report.update(artifact_hashes_verified=True,artifact_sha256=hashes,status="hashes_passed")
        else:
            verify_loading(report)
    except Exception as exc:
        report.update(error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
    target=Path(args.report);target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k not in ["classes","traceback","artifact_sha256"]},indent=2))
    return 0 if report["status"] in ["passed","hashes_passed"] else 1

if __name__ == "__main__":
    sys.exit(main())
