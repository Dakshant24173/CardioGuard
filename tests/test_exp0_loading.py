"""Pinned artifact integrity and isolated strict-loading integration checks."""
import importlib.util
import json
import subprocess
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("exp0_verifier",ROOT/"scripts/verify_exp0_loading.py")
verifier=importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)

def test_selected_original_bundle_hashes():
    config,hashes=verifier.verify_bundle()
    assert config["selection"]=="exp0"
    assert len(hashes)==5
    assert config["files"]["scaler"]["path"].endswith("original_standard_scaler.pkl")

def test_corrupt_artifact_is_rejected(tmp_path):
    artifact=tmp_path/"corrupt.pth"
    artifact.write_bytes(b"invalid checkpoint")
    expected=json.loads(verifier.CONFIG.read_text())["files"]["weights"]["sha256"]
    with pytest.raises(ValueError,match="hash mismatch"):
        verifier.verify_file(artifact,expected)

def test_exact_encoder_target_contract():
    config=json.loads(verifier.CONFIG.read_text())
    saved=json.loads((ROOT/"artifacts/ptbxl_exp0_audit/inspection.json").read_text())
    assert len(saved["classes"])==config["output_dimension"]==71
    assert config["target_indices"]=={"AFIB":4,"SBRAD":59,"SR":61,"STACH":62}
    for code,index in config["target_indices"].items():
        assert saved["classes"][index]==code
    assert saved["checkpoint"]["model_tensors"]["8.8.weight"]["shape"]==[71,128]

def test_isolated_strict_loading_and_companions(tmp_path):
    runtime=ROOT/".runtime/exp0/python/python.exe"
    if not runtime.exists():
        pytest.skip("Run scripts/setup_exp0_runtime.ps1 to enable isolated loading checks")
    report_path=tmp_path/"loading.json"
    result=subprocess.run([str(runtime),str(ROOT/"scripts/verify_exp0_loading.py"),"--report",str(report_path)],capture_output=True,text=True,timeout=120,cwd=ROOT)
    assert result.returncode==0,result.stdout+result.stderr
    report=json.loads(report_path.read_text())
    assert report["model_loaded"] and report["scaler_loaded"] and report["encoder_loaded"]
    assert report["strict_loading"]["missing_keys"]==[]
    assert report["strict_loading"]["unexpected_keys"]==[]
    assert report["strict_loading"]["missing_parameter_rejected"]
    assert report["strict_loading"]["unexpected_parameter_rejected"]
    assert report["output_dimension"]==71
    assert report["target_indices"]=={"AFIB":4,"SBRAD":59,"SR":61,"STACH":62}
    assert report["inference_verified"] is False and report["forward_pass_executed"] is False
