# Phase 6.4 — Release and Run Instructions

## Local launch

Use the existing application environment. No package installation is required.

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.runtime\app\Scripts\python.exe -m streamlit run app\streamlit_app.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

Open `http://127.0.0.1:8501`. The server stays local to this machine. Stop it with Ctrl+C. If port 8501 is already occupied, use the already running local server or stop that server before launching another.

## Review workflows

The application provides saved-evidence review, six explicitly fictional demonstrations, and controlled upload/inference for the ten checksum-matched PTB-XL ECGs. For ECG upload, select the original `.hea` and `.dat` files, validate and inspect the preview, confirm the exact ECG/source metadata, then explicitly start fresh model inference. Enter the report and separately confirm the report/evidence pairing before running the source-validation/explanation-audit pipeline. Generic ECGs and array/CSV uploads are rejected.

Fresh inference is optional and can take time. Do not select **Run fresh inference** when checking upload transfer or reviewing saved/fictional evidence. A successful technical review remains abstaining and is not a clinical conclusion.

## Repeat tests

These commands run the relevant release suites and do not run ECG inference:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.runtime\app\Scripts\python.exe -m pytest -q tests\test_ecg_upload.py tests\test_ecg_upload_workflow.py tests\test_app_session.py tests\test_app_adapters.py tests\test_app_workflow.py tests\test_phase63_extension.py tests\test_phase64_release_ui.py --basetemp=.tmp\phase64-app-repeat --junitxml=.tmp\phase64-app-repeat.xml
.\.venv\Scripts\python.exe -m pytest -q tests\test_ecg_evidence.py tests\test_report_ecg_integration.py tests\test_evidence_comparison.py tests\test_pipeline.py tests\test_review_explanations.py -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase64-backend-repeat --junitxml=.tmp\phase64-backend-repeat.xml
.\.runtime\app\Scripts\python.exe -m pip check
```

AppTest needs a local internal loopback socket. In this managed environment, allow the test process to use localhost if the tool blocks that operation. Do not weaken CORS/XSRF protections or alter the protected environments.

## Manual browser upload verification

Manual upload was not verified in this environment because local browser controls are disabled in Work settings. AppTest and HTTP health are separate checks. To verify the transfer in an ordinary local browser without running inference:

1. Start the app using the command above and open `http://127.0.0.1:8501`.
2. Select **Start review →**, then **Controlled ECG upload**.
3. Choose `data\raw\ptb-xl\records100\00000\00008_lr.hea` and `data\raw\ptb-xl\records100\00000\00008_lr.dat` from this repository.
4. Select **Validate uploaded ECG**. Verify the waveform preview, exact pair, and ECG identity 8.
5. Navigate to Processing and back to ECG & report. Verify that the validated pair and preview remain in the same session.
6. Stop before **Run fresh inference**. Stop Streamlit with Ctrl+C.

If the browser disconnects, capture only the close code and timestamp. Do not capture file payloads, cookies, report contents, or authorization headers. No manual browser success should be inferred from AppTest or HTTP status alone.

## Preserved real-worker evidence

The original ECG 8 real-worker integration and 71 output values are retained under `artifacts\phase63\live_smoke` and `artifacts\phase63\app_live_smoke`. The read-only script `scripts\audit_phase63.py` verifies those hashes/provenance and runtime inventories without model execution. Do not run the fresh-inference smoke scripts unless a separate model execution is intentionally required.
