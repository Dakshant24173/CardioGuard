"""Analyse actual metadata and audit locally present waveforms, never infer full coverage."""
import argparse, json
from collections import Counter
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from cardioguard.dataset import ROOT, metadata, load, inspect, safe_path
from cardioguard.plotting import plot
p=argparse.ArgumentParser()
p.add_argument("--root",default=str(ROOT))
p.add_argument("--output",default="data/reports")
a=p.parse_args(); out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
f=metadata(a.root); statements=pd.read_csv(Path(a.root)/"scp_statements.csv",index_col=0)
counts=Counter(code for labels in f.scp_codes for code in labels)
labels=pd.Series(counts,name="record_count").sort_values(ascending=False)
labels.to_csv(out/"label_counts.csv")
labels.plot.bar(figsize=(18,5)); plt.tight_layout(); plt.savefig(out/"label_distribution.png"); plt.close()
superclasses=Counter()
for codes in f.scp_codes:
    classes={statements.loc[c,"diagnostic_class"] for c in codes if c in statements.index and pd.notna(statements.loc[c,"diagnostic_class"])}
    superclasses.update(classes)
pd.Series(superclasses,name="record_count").to_csv(out/"superclass_counts.csv")
f.drop(columns="scp_codes").dtypes.astype(str).to_csv(out/"metadata_types.csv")
f.isna().sum().to_csv(out/"missing_metadata.csv")
audit=[]; missing=0; plotted=False
local_headers={str(p.relative_to(Path(a.root))).replace(chr(92),"/") for p in Path(a.root).rglob("*.hea")}
for row in f.itertuples():
    for column in ["filename_lr","filename_hr"]:
        relative=getattr(row,column)
        if relative+".hea" not in local_headers: missing+=1; continue
        try:
            signal,record=load(relative,a.root)
            audit.append(dict(path=relative,**inspect(signal,record)))
            if not plotted:
                plot(signal,record,out/"sample_ecg.png"); plot(signal,record,out/"sample_lead.png",record.sig_name[0]); plotted=True
        except Exception as exc: audit.append(dict(path=relative,error=str(exc)))
summary=dict(records=len(f),patients=int(f.patient_id.nunique()),columns=list(f.columns),multi_label_records=int(f.scp_codes.map(len).gt(1).sum()),missing_waveform_headers=missing,waveforms_audited=len(audit),patient_fold_conflicts=int(f.groupby("patient_id").strat_fold.nunique().gt(1).sum()),waveforms=audit)
(out/"dataset_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in summary.items() if k not in ["waveforms","columns"]},indent=2))
