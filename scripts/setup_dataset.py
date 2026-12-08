"""Download metadata and a bounded sample, or all selected-resolution records."""
import argparse
from cardioguard.dataset import ROOT, fetch, metadata
p=argparse.ArgumentParser()
p.add_argument("--root", default=str(ROOT))
p.add_argument("--samples", type=int, default=3)
p.add_argument("--all", action="store_true")
p.add_argument("--frequency", choices=[100,500], type=int, default=100)
a=p.parse_args()
if a.samples < 0: p.error("samples must be nonnegative")
for name in ["ptbxl_database.csv", "scp_statements.csv"]: fetch(name,a.root)
f=metadata(a.root)
for relative in (f if a.all else f.head(a.samples))["filename_lr" if a.frequency==100 else "filename_hr"]:
    for extension in [".hea", ".dat"]: fetch(relative+extension,a.root)
print("Verified metadata rows:",len(f),"; waveform download selection completed")
