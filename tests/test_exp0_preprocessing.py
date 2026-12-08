"""Synthetic validation fixtures only; no synthetic model inference."""
import numpy as np
import pytest
from cardioguard.preprocessing import LEAD_ORDER,validate_ecg,prepare_exp0_crops,aggregate_probabilities

class FixtureScaler:
    """Fixed affine test double, never fitted or used for real inference."""
    def transform(self,values):
        assert values.shape==(12000,1)
        assert values.dtype==np.float64
        return (values-0.125)/2

@pytest.fixture
def ecg():
    return np.linspace(-1,1,12000,dtype=np.float64).reshape(1000,12)

def valid(signal,fs=100,leads=LEAD_ORDER,units=None):
    return validate_ecg(signal,fs,leads,["mV"]*12 if units is None else units)

@pytest.mark.parametrize("shape",[(1000,), (999,12), (1001,12),(1000,11),(1000,13)])
def test_rejects_incorrect_shapes_and_lead_count(shape):
    with pytest.raises(ValueError,match="1000 samples x 12"):
        valid(np.zeros(shape))

@pytest.mark.parametrize("frequency",[500,0,float("nan")])
def test_rejects_wrong_frequency(ecg,frequency):
    with pytest.raises(ValueError,match="100 Hz"):valid(ecg,fs=frequency)

@pytest.mark.parametrize("value",[np.nan,np.inf,-np.inf])
def test_rejects_nonfinite(ecg,value):
    ecg[20,3]=value
    with pytest.raises(ValueError,match="NaN or infinite"):valid(ecg)

@pytest.mark.parametrize("signal",[None,np.ma.array(np.zeros((1000,12)),mask=True)])
def test_rejects_missing_or_masked_values(signal):
    with pytest.raises(ValueError,match="Missing or masked"):valid(signal)

def test_rejects_lead_reordering_and_wrong_units(ecg):
    leads=list(LEAD_ORDER);leads[3],leads[4]=leads[4],leads[3]
    with pytest.raises(ValueError,match="Lead order"):valid(ecg,leads=leads)
    with pytest.raises(ValueError,match="physical mV"):valid(ecg,units=["V"]*12)

def test_scaling_order_crops_boundaries_and_input_unchanged(ecg):
    original=ecg.copy()
    crops,meta=prepare_exp0_crops(ecg,100,LEAD_ORDER,["mV"]*12,FixtureScaler())
    expected=((ecg-0.125)/2).astype(np.float32)
    assert crops.shape==(7,12,250) and crops.dtype==np.float32
    assert meta["crop_starts"]==[0,125,250,375,500,625,750]
    assert meta["crop_ends"]==[250,375,500,625,750,875,1000]
    for i,start in enumerate(meta["crop_starts"]):
        np.testing.assert_array_equal(crops[i],expected[start:start+250].T)
    np.testing.assert_array_equal(ecg,original)

def test_classwise_probability_maximum_not_average():
    p=np.full((7,71),.2,dtype=np.float32);p[1,4]=.9;p[3,61]=.8
    result=aggregate_probabilities(p)
    assert result.shape==(71,)
    assert result[4]==np.float32(.9) and result[61]==np.float32(.8)
    assert result[0]==np.float32(.2)

@pytest.mark.parametrize("invalid",[np.zeros((6,71)),np.zeros((7,70)),np.full((7,71),np.nan),np.full((7,71),1.1)])
def test_invalid_probability_outputs_are_rejected(invalid):
    with pytest.raises(ValueError):aggregate_probabilities(invalid)
