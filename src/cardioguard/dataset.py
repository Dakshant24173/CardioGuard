"""Versioned public acquisition, metadata and WFDB inspection."""
import ast
import os
from pathlib import Path
from urllib.request import urlopen
import numpy as np
import pandas as pd
import wfdb
BASE = "https://physionet.org/files/ptb-xl/1.0.3/"
ROOT = Path(os.environ.get("CARDIOGUARD_DATA", "data/raw/ptb-xl"))

def safe_path(root, relative):
    target = (Path(root) / relative).resolve()
    if not target.is_relative_to(Path(root).resolve()):
        raise ValueError("Dataset path escapes root")
    return target

def fetch(relative, root=ROOT):
    target = safe_path(root, relative)
    if target.exists() and target.stat().st_size:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".part")
    with urlopen(BASE + relative, timeout=90) as response, temporary.open("wb") as out:
        while chunk := response.read(1024 * 1024):
            out.write(chunk)
    temporary.replace(target)
    return target

def metadata(root=ROOT):
    frame = pd.read_csv(Path(root) / "ptbxl_database.csv")
    required = {"ecg_id", "patient_id", "scp_codes", "filename_lr", "filename_hr", "strat_fold"}
    if required - set(frame):
        raise ValueError(f"Missing columns: {required - set(frame)}")
    if frame.ecg_id.duplicated().any():
        raise ValueError("Duplicate ECG identifiers")
    frame["scp_codes"] = frame.scp_codes.map(ast.literal_eval)
    if not frame.scp_codes.map(lambda x: isinstance(x, dict)).all():
        raise ValueError("SCP labels must be dictionaries")
    return frame

def load(relative, root=ROOT):
    record = wfdb.rdrecord(str(safe_path(root, relative)))
    signal = record.p_signal
    if signal is None or signal.ndim != 2 or signal.shape[0] == 0 or signal.shape[1] != 12:
        raise ValueError("Expected nonempty samples x 12 physical signal")
    if record.fs <= 0 or len(record.sig_name) != 12:
        raise ValueError("Invalid frequency or lead metadata")
    return signal, record

def inspect(signal, record):
    finite = np.isfinite(signal)
    values = signal[finite]
    return dict(shape=list(signal.shape), sampling_frequency=record.fs,
                duration=signal.shape[0]/record.fs, leads=record.sig_name,
                units=record.units, missing=int(np.isnan(signal).sum()),
                infinite=int(np.isinf(signal).sum()),
                minimum=float(values.min()) if values.size else None,
                maximum=float(values.max()) if values.size else None)
