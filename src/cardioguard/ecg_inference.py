"""One-record forward adapter. No thresholds, diagnoses or claim verification."""
import numpy as np
from .preprocessing import aggregate_probabilities

REPEAT_RTOL = 1e-6
REPEAT_ATOL = 1e-7

def infer_exp0_crops(model, crops):
    import torch
    if crops.shape != (7,12,250) or crops.dtype != np.float32 or not np.isfinite(crops).all():
        raise ValueError("Expected seven finite float32 crops in channel-first layout")
    model.eval()
    with torch.no_grad():
        raw=model(torch.from_numpy(crops))
        if tuple(raw.shape) != (7,71) or not bool(torch.isfinite(raw).all()):
            raise ValueError("Invalid model logit matrix")
        probabilities=torch.sigmoid(raw)
    logits=raw.cpu().numpy()
    probabilities=probabilities.cpu().numpy()
    aggregated=aggregate_probabilities(probabilities)
    return dict(crop_logits=logits,crop_probabilities=probabilities,aggregated_probabilities=aggregated)

def compare_repeated(first,second):
    checks={}
    for name in ["crop_logits","crop_probabilities","aggregated_probabilities"]:
        a,b=first[name],second[name]
        checks[name]=dict(maximum_absolute_difference=float(np.max(np.abs(a-b))),consistent=bool(np.allclose(a,b,rtol=REPEAT_RTOL,atol=REPEAT_ATOL)))
    return dict(rtol=REPEAT_RTOL,atol=REPEAT_ATOL,consistent=all(item["consistent"] for item in checks.values()),checks=checks)
