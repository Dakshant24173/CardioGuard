# Phase 6.3 Extension — Windows PowerShell Repeat Commands

These commands run engineering tests and the read-only preservation audit. They do not run ECG inference, download data, or install packages. The Streamlit AppTest suite needs internal localhost access; in this managed environment, its first restricted run stalled, while the loopback-enabled run completed.

## Focused extension tests

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.runtime\app\Scripts\python.exe -m pytest -q tests\test_phase63_extension.py --basetemp=.tmp\phase63ext-focused --junitxml=.tmp\phase63ext-focused.xml
```

Expected recorded result: **7 passed**.

## Phase 6.3 application and backend regression tests

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.runtime\app\Scripts\python.exe -m pytest -q tests\test_ecg_upload.py tests\test_ecg_upload_workflow.py tests\test_app_session.py tests\test_app_adapters.py tests\test_app_workflow.py tests\test_phase63_extension.py --basetemp=.tmp\phase63ext-app --junitxml=.tmp\phase63ext-app.xml
.\.venv\Scripts\python.exe -m pytest -q tests\test_ecg_evidence.py tests\test_report_ecg_integration.py tests\test_evidence_comparison.py tests\test_pipeline.py tests\test_review_explanations.py -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase63ext-backend --junitxml=.tmp\phase63ext-backend.xml
```

Expected recorded results for this extension: **131 application tests passed** (Phase 6.3 app suite plus seven extension tests) and **648 relevant backend tests passed**. The full historical suite was not rerun.

## Preservation audit

The audit requires a new output folder under `.tmp` and refuses to overwrite an existing report.

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$auditDir = Join-Path '.tmp' ('phase63-extension-audit-' + [guid]::NewGuid().ToString('N'))
.\.runtime\app\Scripts\python.exe scripts\audit_phase63_extension.py --output-dir $auditDir
```

The audit checks pre-extension file hashes, all three frozen identities, the selected model bundle hashes, the Phase 1 protected distribution metadata, and legacy/app package inventories. It does not hash complete runtime binary trees or run inference. The prior logs and browser report are retained at `artifacts\phase63_extension\server` and in `artifacts\phase63_extension\browser_transport.json`; no report contains ECG or report content.

## Manual local-browser upload check

This check was **not completed in the managed browser environment**. A regular local browser can verify the file-transfer step without running model inference:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.runtime\app\Scripts\python.exe -m streamlit run app\streamlit_app.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

Open `http://127.0.0.1:8501`, choose **Controlled ECG upload**, select the existing `data\raw\ptb-xl\records100\00000\00008_lr.hea` and `.dat` files, then select **Validate uploaded ECG**. For a transfer-only check, stop after the validated waveform preview; **Run fresh inference** starts actual model execution and is unnecessary for checking WebSocket/file transfer. Confirm that the two uploaded files remain paired, the source identity is ECG 8, and no reset or stale result appears. If diagnosing a failure, record only the HTTP/WebSocket close code and timestamp; do not copy ECG payloads, report text, cookies, or authorization headers into logs or screenshots. Stop the local server with Ctrl+C when finished.
