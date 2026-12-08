"""Compare one record with unmodified original source nodes and FastAI evaluation.

Only the used AST definitions are executed, avoiding unrelated skimage filtering
imports. This is a source-path check, not archived model prediction reproduction.
"""
import ast
import json
import os
import random
from pathlib import Path
import numpy as np
from verify_exp0_loading import ROOT, verify_file

def original_definitions(path,names,namespace):
    tree=ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
    selected=[node for node in tree.body if isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names]
    if set(node.name for node in selected)!=set(names):
        raise ValueError("Original source witness definitions missing")
    module=ast.Module(body=selected)
    if "type_ignores" in module._fields: module.type_ignores=[]
    exec(compile(module,str(path),"exec"),namespace)
    return namespace

def check_source_path(model,scaler,signal,crops,adapter_result):
    import torch
    import pandas as pd
    import fastai.basic_train as basic_train
    source=json.loads((ROOT/"configs/exp0/phase23_source.json").read_text(encoding="utf-8"))
    for item in source["files"].values(): verify_file(ROOT/item["path"],item["sha256"])
    scope={"np":np,"torch":torch,"pd":pd,"Path":Path,"os":os,"random":random}
    original_definitions(ROOT/source["files"]["standardizer"]["path"],["apply_standardizer"],scope)
    original_definitions(ROOT/source["files"]["crop_and_aggregation"]["path"],["TimeseriesDatasetCrops","ToTensor","aggregate_predictions"],scope)
    normalized=scope["apply_standardizer"]([signal],scaler)[0].astype(np.float32)
    frame=pd.DataFrame({"data":[0],"label":[np.zeros(71,dtype=np.float32)]})
    dataset=scope["TimeseriesDatasetCrops"](frame,250,chunk_length=250,min_chunk_length=250,stride=125,transforms=[scope["ToTensor"]()],num_classes=71,npy_data=[normalized])
    reference=torch.stack([dataset[i][0] for i in range(len(dataset))]).numpy()
    if not np.array_equal(crops,reference): raise ValueError("Adapter crops differ from original source")
    activation=basic_train._loss_func2activ(torch.nn.functional.binary_cross_entropy_with_logits)
    if activation is not torch.sigmoid: raise ValueError("Original activation is not sigmoid")
    loader=torch.utils.data.DataLoader(torch.utils.data.TensorDataset(torch.from_numpy(reference),torch.zeros((7,71))),batch_size=7,shuffle=False,num_workers=0)
    predicted,_=basic_train.get_preds(model,loader,activ=activation)
    probabilities=predicted.numpy()
    aggregated=scope["aggregate_predictions"](probabilities,idmap=dataset.get_id_mapping(),aggregate_fn=np.amax)[0]
    crop_difference=float(np.max(np.abs(crops-reference)))
    probability_difference=float(np.max(np.abs(probabilities-adapter_result["crop_probabilities"])))
    aggregation_difference=float(np.max(np.abs(aggregated-adapter_result["aggregated_probabilities"])))
    passed=bool(np.allclose(probabilities,adapter_result["crop_probabilities"],rtol=1e-6,atol=1e-7) and np.allclose(aggregated,adapter_result["aggregated_probabilities"],rtol=1e-6,atol=1e-7))
    return dict(passed=passed,crops_bitwise_equal=True,maximum_crop_difference=crop_difference,maximum_probability_difference=probability_difference,maximum_aggregation_difference=aggregation_difference,reference_method="Original apply_standardizer + TimeseriesDatasetCrops + ToTensor AST definitions, installed FastAI get_preds/validate and original aggregate_predictions",scope="Local source-path parity on this record; not archived prediction or clinical reference parity",source_hashes={key:item["sha256"] for key,item in source["files"].items()})
