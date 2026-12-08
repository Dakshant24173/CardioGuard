# CardioGuard
Research foundation for evidence-grounded verification of ECG report claims. Current stage: Phase 2.3. The original official exp0 model has passed strict loading and a single-record inference smoke test in a separate Windows runtime. No clinical finding, report parser or verification engine is enabled. See [single-record report](docs/phase2_3_inference_report.md), [runtime report](docs/phase2_2_runtime_report.md) and [selected model](docs/model_selection_decision.md). The setup below preserves the original Phase 1 environment.

## Windows PowerShell
Run from `C:\Users\dakshant\Desktop\CardioGuard`. If Python is missing, install Python 3.11 or later from https://www.python.org/downloads/windows/ and reopen PowerShell. No activation or execution-policy change is needed.
```powershell
python --version
python -m venv .venv
New-Item -ItemType Directory -Force .tmp | Out-Null
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.tmp\matplotlib')
python -m pip --python .venv\Scripts\python.exe install -e . --no-cache-dir
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.tmp\test-run
.\.venv\Scripts\python.exe scripts/setup_dataset.py --samples 3
.\.venv\Scripts\python.exe scripts/inspect_dataset.py
```
If venv reports an ensurepip error but creates its Python executable, continue with the `pip --python` command. If Python itself has no pip, repair the Python installation with pip enabled.

Optional full download (large; run manually when disk/network capacity allows):
```powershell
.\.venv\Scripts\python.exe scripts/setup_dataset.py --all --frequency 100
.\.venv\Scripts\python.exe scripts/setup_dataset.py --all --frequency 500
.\.venv\Scripts\python.exe scripts/inspect_dataset.py
```
Use `--root D:\Datasets\ptb-xl` on both scripts or set `$env:CARDIOGUARD_DATA` before execution. Downloads skip existing nonempty files; remove a damaged file and rerun. Transport success is not a checksum guarantee. Exploration reads every local waveform and logs failures.

I can create files, install local dependencies, download public samples and execute tests. You only need to run commands if this environment blocks them, or to request a full local dataset. See PROJECT_STATUS.md for actual execution status. Never commit raw records. Outputs are in data/reports; waveform coverage is explicitly partial until full acquisition.

Source layout: src/cardioguard/{dataset,plotting,schemas}.py; scripts contain reproducible acquisition and exploration entry points; tests use synthetic data; docs records scientific decisions. No empty future module placeholders.
