"""Source-matched exp0 evaluation adapter, compatible with both project runtimes.

No filtering, fitting, resampling, interpolation, unit conversion or lead reordering.
"""
import numpy as np

LEAD_ORDER = ("I", "II", "III", "AVR", "AVL", "AVF", "V1", "V2", "V3", "V4", "V5", "V6")
SAMPLING_FREQUENCY = 100
RECORD_SAMPLES = 1000
CROP_SAMPLES = 250
STRIDE_SAMPLES = 125
CROP_STARTS = tuple(range(0, RECORD_SAMPLES-CROP_SAMPLES+1, STRIDE_SAMPLES))

def validate_ecg(signal, sampling_frequency, lead_names, units):
    """Reject unsupported inputs rather than repairing or silently converting them."""
    if signal is None or np.ma.isMaskedArray(signal):
        raise ValueError("Missing or masked ECG values are unsupported")
    if not isinstance(signal, np.ndarray) or signal.dtype.kind != "f":
        raise ValueError("Expected a real floating-point physical ECG array")
    if signal.ndim != 2 or signal.shape != (RECORD_SAMPLES,12):
        raise ValueError("Expected exactly 1000 samples x 12 leads")
    if sampling_frequency != SAMPLING_FREQUENCY:
        raise ValueError("Expected exactly 100 Hz; resampling is not enabled")
    if lead_names is None or tuple(lead_names) != LEAD_ORDER:
        raise ValueError("Lead order must match the verified PTB-XL header order")
    if units is None or list(units) != ["mV"]*12:
        raise ValueError("Expected physical mV units for all twelve leads")
    if not np.isfinite(signal).all():
        raise ValueError("NaN or infinite ECG values are unsupported")
    return dict(shape=list(signal.shape),dtype=str(signal.dtype),sampling_frequency=sampling_frequency,lead_names=list(lead_names),units=list(units),samples=signal.shape[0],lead_count=signal.shape[1],duration_seconds=signal.shape[0]/sampling_frequency,nan_values=0,infinite_values=0,missing_values=0)

def prepare_exp0_crops(signal, sampling_frequency, lead_names, units, scaler):
    """Flatten -> saved scaler.transform -> restore -> float32 -> evaluation crops.

    Mirrors utils.apply_standardizer, fastai_model.predict, TimeseriesDatasetCrops
    and ToTensor. The flattened copy keeps even in-place scaler operations off raw input.
    """
    metadata=validate_ecg(signal,sampling_frequency,lead_names,units)
    normalized=scaler.transform(signal.flatten()[:,np.newaxis]).reshape(signal.shape)
    if normalized.shape != signal.shape or not np.isfinite(normalized).all():
        raise ValueError("Saved scaler produced invalid values")
    normalized=normalized.astype(np.float32)
    if not np.isfinite(normalized).all():
        raise ValueError("Float32 model input contains invalid values")
    crops=np.ascontiguousarray(np.stack([normalized[start:start+CROP_SAMPLES].T for start in CROP_STARTS]))
    if crops.shape != (7,12,250):
        raise ValueError("Invalid evaluation crop tensor")
    return crops,dict(input=metadata,crop_starts=list(CROP_STARTS),crop_ends=[start+CROP_SAMPLES for start in CROP_STARTS],crop_count=len(CROP_STARTS),crop_samples=CROP_SAMPLES,stride_samples=STRIDE_SAMPLES,model_input_shape=list(crops.shape),model_input_dtype=str(crops.dtype),normalization="saved_original_global_standard_scaler",cast_order="scaler transform at physical input precision, then float32",filters=[],lead_reordering=False,resampling=False,unit_conversion=False,aggregation="maximum of per-crop sigmoid probabilities")

def aggregate_probabilities(probabilities):
    """Source evaluation aggregation is on probabilities, not raw logits."""
    probabilities=np.asarray(probabilities)
    if probabilities.shape != (7,71) or probabilities.dtype.kind != "f":
        raise ValueError("Expected seven real 71-output crop probability vectors")
    if not np.isfinite(probabilities).all() or np.any(probabilities<0) or np.any(probabilities>1):
        raise ValueError("Crop probabilities must be finite and in [0,1]")
    return np.amax(probabilities,axis=0)
