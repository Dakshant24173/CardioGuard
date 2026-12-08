"""Offline artifact inspection only. No PyTorch, sklearn, model execution or inference.
Known sklearn containers become neutral records; PyTorch tensors become metadata.
Unknown pickle globals fail closed. Run with the existing Phase 1 Python environment.
"""
import codecs
import collections
import io
import json
import pickle
import struct
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent

class Record:
    def __setstate__(self, state):
        if not isinstance(state, dict):
            raise ValueError("Unexpected sklearn state")
        self.__dict__.update(state)

class StorageType:
    def __init__(self, dtype): self.dtype = dtype

class TensorMetadata:
    def __init__(self, storage, offset, shape, stride, requires_grad, hooks):
        self.storage = storage
        self.offset = offset
        self.shape = tuple(shape)
        self.stride = tuple(stride)
        self.requires_grad = requires_grad

def encode_latin1(value, encoding):
    if encoding != "latin1": raise ValueError("Unexpected bytes encoding")
    return codecs.encode(value, encoding)

class MetadataReader(pickle.Unpickler):
    def __init__(self, stream, storages=None):
        super().__init__(stream)
        self.storages = storages if storages is not None else {}
    def find_class(self, module, name):
        allowed = {
            ("sklearn.preprocessing._label", "MultiLabelBinarizer"): Record,
            ("sklearn.preprocessing._data", "StandardScaler"): Record,
            ("sklearn.preprocessing.data", "StandardScaler"): Record,
            ("sklearn.preprocessing.label", "MultiLabelBinarizer"): Record,
            ("numpy", "dtype"): np.dtype,
            ("numpy", "ndarray"): np.ndarray,
            ("numpy.core.multiarray", "_reconstruct"): np._core.multiarray._reconstruct,
            ("numpy.core.multiarray", "scalar"): np._core.multiarray.scalar,
            ("collections", "OrderedDict"): collections.OrderedDict,
            ("torch._utils", "_rebuild_tensor_v2"): TensorMetadata,
            ("torch", "FloatStorage"): StorageType("<f4"),
            ("torch", "LongStorage"): StorageType("<i8"),
            ("_codecs", "encode"): encode_latin1,
        }
        if (module, name) not in allowed:
            raise pickle.UnpicklingError(f"Unexpected global: {module}.{name}")
        return allowed[(module, name)]
    def persistent_load(self, value):
        if not isinstance(value, tuple) or len(value) != 6 or value[0] != "storage":
            raise pickle.UnpicklingError("Unexpected persistent storage")
        _, kind, key, location, count, view = value
        if not isinstance(kind, StorageType) or view is not None:
            raise pickle.UnpicklingError("Unexpected storage type/view")
        record = dict(key=key, dtype=kind.dtype, location=location, count=count)
        if key in self.storages and self.storages[key] != record:
            raise ValueError("Inconsistent storage metadata")
        self.storages[key] = record
        return record

def read(path):
    with path.open("rb") as stream:
        return MetadataReader(stream).load()

def inspect_checkpoint(path):
    storages = {}
    with path.open("rb") as stream:
        magic = MetadataReader(stream).load()
        protocol = MetadataReader(stream).load()
        system = MetadataReader(stream).load()
        state = MetadataReader(stream, storages).load()
        keys = MetadataReader(stream).load()
        if magic != 119547037146038801333356 or protocol != 1001 or not system["little_endian"]:
            raise ValueError("Unrecognized legacy Torch format")
        for key in keys:
            expected = storages[key]
            count = struct.unpack("<q", stream.read(8))[0]
            if count != expected["count"]: raise ValueError("Storage size mismatch")
            dtype = np.dtype(expected["dtype"])
            payload = stream.read(count * dtype.itemsize)
            if len(payload) != count*dtype.itemsize: raise ValueError("Truncated tensor storage")
            values = np.frombuffer(payload, dtype=dtype)
            expected["payload_bytes"] = len(payload)
            expected["nonfinite"] = int((~np.isfinite(values)).sum())
        if stream.read(1): raise ValueError("Unexpected trailing checkpoint bytes")
    model = state["model"]
    tensors = {name:dict(shape=list(t.shape), stride=list(t.stride), storage_key=t.storage["key"], storage_offset=t.offset) for name,t in model.items()}
    return state, dict(format="legacy_torch_serialization",protocol=protocol,system=system,top_level_keys=list(state),model_state_entries=len(tensors),model_tensors=tensors,storage_count=len(keys),nonfinite_storage_values=sum(s["nonfinite"] for s in storages.values()),storage_payloads=storages)

def auc(y, score):
    # Rank-based Mann-Whitney AUROC with average ranks for exact ties.
    order=np.argsort(score,kind="stable"); ordered=score[order]
    starts=np.r_[0,np.flatnonzero(ordered[1:] != ordered[:-1])+1]
    ends=np.r_[starts[1:],len(score)]
    ranks=np.empty(len(score),dtype=float)
    for start,end in zip(starts,ends): ranks[order[start:end]]=(start+1+end)/2
    positives=int(y.sum());negatives=len(y)-positives
    return float((ranks[y==1].sum()-positives*(positives+1)/2)/(positives*negatives))

def main():
    data=ROOT/"output/exp0/data"
    mlb=read(data/"mlb.pkl");scaler=read(data/"standard_scaler.pkl")
    classes=mlb.classes_.tolist()
    assert len(classes)==len(set(classes))==71
    assert mlb._cached_dict=={name:i for i,name in enumerate(classes)}
    state,checkpoint=inspect_checkpoint(ROOT/"output/exp0/models/fastai_xresnet1d101/models/fastai_xresnet1d101.pth")
    report=dict(classes=classes,class_mapping={c:classes.index(c) for c in ["SR","AFIB","STACH","SBRAD"]},encoder_sklearn_version=mlb._sklearn_version,scaler={name:(value.tolist() if isinstance(value,(np.ndarray,np.generic)) else value) for name,value in scaler.__dict__.items()},checkpoint=checkpoint)
    original_scaler=read(ROOT/"recovery_sources/original_standard_scaler.pkl")
    original_encoder=read(ROOT/"recovery_sources/original_mlb.pkl")
    assert original_encoder.classes_.tolist()==classes
    original_stats={name:(value.tolist() if isinstance(value,(np.ndarray,np.generic)) else value) for name,value in original_scaler.__dict__.items()}
    report["original_bundle"]=dict(commit="903cadc903772b7800fa17f1556c6a320de45fd3",encoder_sklearn_version=original_encoder._sklearn_version,scaler=original_stats,class_order_equals_current=True,source_default_fs=100,implied_ten_second_training_records_at_100hz=original_stats["n_samples_seen_"]//12000)
    report["architecture_checks"]={stage:len({int(k.split(".")[1]) for k in checkpoint["model_tensors"] if k.startswith(stage+".")}) for stage in ["4","5","6","7"]}
    assert list(report["architecture_checks"].values())==[3,4,23,3]
    assert checkpoint["model_tensors"]["0.0.weight"]["shape"]==[32,12,5]
    assert checkpoint["model_tensors"]["8.8.weight"]["shape"]==[71,128]
    assert checkpoint["model_tensors"]["8.8.bias"]["shape"]==[71]
    assert np.allclose(np.square(original_scaler.scale_),original_scaler.var_)
    y=read(ROOT/"original_source/output/exp0/data/y_val.npy")
    assert np.array_equal(y,read(data/"y_val.npy"))
    report["original_bundle"]["validation_labels_equal_current"]=True
    pred=read(ROOT/"output/exp0/models/fastai_xresnet1d101/y_val_pred.npy")
    assert y.shape==pred.shape and y.shape[1]==len(classes)
    assert np.isfinite(pred).all() and ((pred>=0)&(pred<=1)).all()
    assert np.isin(y,[0,1]).all()
    metrics=[]
    for c,index in report["class_mapping"].items():
        label=y[:,index].astype(int);score=pred[:,index];positive=score>=.5
        pscore=score[label==1,None];nscore=score[label==0]
        pair_auc=float(((pscore>nscore).sum()+.5*(pscore==nscore).sum())/(pscore.size*nscore.size))
        assert abs(pair_auc-auc(label,score))<1e-12
        tp=int(((label==1)&positive).sum());fp=int(((label==0)&positive).sum());fn=int(((label==1)&~positive).sum());tn=int(((label==0)&~positive).sum())
        metrics.append(dict(finding=c,index=index,positives=int(label.sum()),negatives=int((label==0).sum()),auroc=auc(label,score),threshold=.5,tp=tp,fp=fp,fn=fn,tn=tn,precision=tp/(tp+fp),recall=tp/(tp+fn),f1=2*tp/(2*tp+fp+fn)))
    report["archived_validation"]=dict(shape=list(y.shape),label_dtype=str(y.dtype),prediction_dtype=str(pred.dtype),metrics=metrics,caveat="Author-supplied archived validation predictions; no local inference, calibration or independent current-dataset evaluation. Threshold 0.5 is descriptive only, not a selected operating point.")
    (ROOT/"inspection.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="checkpoint"},indent=2))
    print("Checkpoint keys:",checkpoint["top_level_keys"],"model state entries",checkpoint["model_state_entries"])
    print("First tensors:",list(checkpoint["model_tensors"].items())[:5])
    print("Last tensors:",list(checkpoint["model_tensors"].items())[-10:])

if __name__=="__main__": main()
