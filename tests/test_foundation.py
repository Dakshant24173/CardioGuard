import numpy as np
import pytest
import wfdb
from pydantic import ValidationError
from cardioguard.dataset import safe_path, load, inspect
from cardioguard.schemas import ECGInput, Verification, Finding
from cardioguard.plotting import plot

def test_paths(tmp_path):
    with pytest.raises(ValueError): safe_path(tmp_path, "../escape")

def test_contracts():
    with pytest.raises(ValidationError):
        ECGInput(record_id="a", sampling_frequency=0, lead_names=["I"]*12, signal_shape=(10,12), signal_path="x")
    with pytest.raises(ValidationError):
        Verification(claim_id="a",verification_status="yes",evidence=[],reason="x")
    with pytest.raises(ValidationError):
        Finding(finding="af",prediction=True,confidence=1.5,evidence=[])
    assert Finding(finding="af",prediction=None,evidence=[]).prediction is None

def test_real_wfdb_roundtrip(tmp_path):
    leads=["I","II","III","aVR","aVL","aVF","V1","V2","V3","V4","V5","V6"]
    signal=np.zeros((100,12)); signal[:,0]=np.sin(np.arange(100)/10)
    wfdb.wrsamp("fixture",fs=100,units=["mV"]*12,sig_name=leads,p_signal=signal,fmt=["16"]*12,write_dir=str(tmp_path))
    values, record=load("fixture",tmp_path)
    assert values.shape==(100,12)
    assert inspect(values,record)["duration"]==1
    plot(values,record,tmp_path/"plot.png")
    assert (tmp_path/"plot.png").stat().st_size>0
    values[0,0]=np.nan
    assert inspect(values,record)["missing"]==1
    with pytest.raises(ValueError): plot(values[:,:2],record,tmp_path/"bad.png")

def test_missing_record(tmp_path):
    with pytest.raises(FileNotFoundError): load("absent",tmp_path)

from cardioguard.dataset import metadata
from cardioguard.schemas import ECGFindings, ReportClaims

def test_missing_metadata(tmp_path):
    with pytest.raises(FileNotFoundError): metadata(tmp_path)

def test_bad_metadata(tmp_path):
    (tmp_path/"ptbxl_database.csv").write_text("wrong\n1\n")
    with pytest.raises(ValueError): metadata(tmp_path)

def test_valid_contracts():
    ECGInput(record_id="a",sampling_frequency=100,lead_names=[str(i) for i in range(12)],signal_shape=(1000,12),signal_path="local")
    ECGFindings(record_id="a",model_name="fixture",model_version="0",original_output_reference="fixture.json",findings=[])
    ReportClaims(report_id="r",original_report="Possible AF.",claims=[dict(claim_id="c",finding="atrial_fibrillation",polarity="positive",certainty="possible",original_text="Possible AF.")])
    Verification(claim_id="c",verification_status="uncertain",evidence=[],reason="No independent evidence")
    with pytest.raises(ValidationError): ReportClaims(report_id="r")
