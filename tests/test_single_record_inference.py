"""Real local-record smoke test; never downloads data or infers synthetic ECGs."""
import json
import subprocess
from pathlib import Path
import numpy as np
import pytest

ROOT=Path(__file__).resolve().parents[1]

def test_actual_local_record_forward_and_reproducibility(tmp_path):
    runtime=ROOT/".runtime/exp0/python/python.exe"
    pair=ROOT/"data/raw/ptb-xl/records100/00000/00001_lr"
    if not runtime.is_file() or not pair.with_suffix(".hea").is_file() or not pair.with_suffix(".dat").is_file():
        pytest.skip("Existing local runtime and real sample required; no data download attempted")
    report_path=tmp_path/"single_record.json"
    result=subprocess.run([str(runtime),str(ROOT/"scripts/run_single_record_inference.py"),"--report",str(report_path)],capture_output=True,text=True,encoding="utf-8",timeout=180,cwd=ROOT)
    assert result.returncode==0,result.stdout+result.stderr
    report=json.loads(report_path.read_text())
    assert report["status"]=="passed" and report["record_id"]=="1"
    assert report["dataset_release"]=="1.0.3" and report["unique_records_inferred"]==1
    assert report["input"]["shape"]==[1000,12] and report["input"]["sampling_frequency"]==100
    assert report["input"]["duration_seconds"]==10 and report["input"]["units"]==["mV"]*12
    assert report["preprocessing"]["model_input_shape"]==[7,12,250]
    out=report["outputs"]
    assert out["per_crop_logit_shape"]==out["per_crop_probability_shape"]==[7,71]
    assert out["aggregated_shape"]==[71] and len(out["classes"])==71
    for name in ["crop_logits","crop_probabilities","aggregated_probabilities"]:
        assert np.isfinite(np.array(out[name])).all()
    p=np.array(out["crop_probabilities"])
    assert np.all((p>=0)&(p<=1))
    np.testing.assert_array_equal(np.array(out["aggregated_probabilities"]),p.max(axis=0))
    assert out["target_indices"]=={"AFIB":4,"SBRAD":59,"SR":61,"STACH":62}
    for code,index in out["target_indices"].items():assert out["classes"][index]==code
    assert report["reproducibility"]["consistent"]
    assert report["source_path_parity"]["passed"] and report["source_path_parity"]["crops_bitwise_equal"]
    assert report["raw_signal_unchanged"] and report["clinical_findings_enabled"] is False
    assert report["archived_prediction_reference_parity"] is False
