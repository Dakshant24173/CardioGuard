# Phase 6.3 — Windows PowerShell run and verification instructions

Date: 2026-11-09. No packages were installed or changed in `.venv`, `.runtime/exp0` or `.runtime/app`. Use the existing app environment; the worker chooses the original legacy interpreter internally. Do not run the worker through modern Python or alter the original inference scripts.

## Start the updated website

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.runtime\app\Scripts\python.exe -m streamlit run app\streamlit_app.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

Open [CardioGuard locally](http://127.0.0.1:8501). If the earlier local server is still running, refresh its page for updated code. Restart your manually launched server with Ctrl+C and the command above to apply all configuration changes, including the 1 MiB transport limit. Do not launch a second copy on an occupied port; use the existing server or explicitly select another localhost port. The 4 KiB/24,000-byte content bounds apply inside the adapter regardless of widget/server limits.

## Use a supported upload

1. Start review → **Controlled ECG upload**.
2. For the verified local engineering example, choose these existing files separately:
   - `C:\Users\dakshant\Desktop\CardioGuard\data\raw\ptb-xl\records100\00000\00008_lr.hea`
   - `C:\Users\dakshant\Desktop\CardioGuard\data\raw\ptb-xl\records100\00000\00008_lr.dat`
3. Select Validate uploaded ECG. Inspect the physical preview, 100 Hz / ten seconds / 12 leads / mV metadata and source hashes.
4. Confirm the exact ECG/source metadata, then select **Run fresh inference**. This really loads the original exp0 model in Python 3.7.4 and can take longer than saved-evidence review. The original runner performs its repeated/source-witness forwards for the same ECG.
5. Only after evidence validation, enter the interpretation you explicitly intend to review. Prepare sources, inspect the exact text and separately confirm the report/ECG pairing, then Run review.
6. Results should remain **completed · abstaining**, with manual review and all existing blockers. A technical success never establishes a diagnosis or authenticated pairing.

Only the ten original hash-matched validation pairs listed in [upload_scope.json](../artifacts/phase63/upload_scope.json) are accepted. Generic recordings, `.npy`/`.npz`, CSV, images, PDF and modified headers/signals are rejected. Do not rename/convert an unrelated file to imitate a supported source. No download is needed for ECG 8. Identical submitted sources are not re-inferred; change the source or reset for a deliberate new attempt. Report/schema edits require new pairing but retain the validated inference for the same ECG.

The manual in-app-browser chooser lost its WebSocket session during this verification. If that occurs, the session safely resets and no upload-to-review success should be inferred. A normal local browser can be used for a manual retest. The actual Streamlit AppTest workflow with a real worker passed independently; see the implementation report for the precise distinction.

## Repeat tests without new inference

These tests replay the recorded real worker objects for expensive success paths. They do not launch new model forwards. The new upload tests are explicit about unsupported cases; they do not skip them to get a pass.

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.runtime\app\Scripts\python.exe -m pytest -q tests\test_ecg_upload.py tests\test_ecg_upload_workflow.py tests\test_app_session.py tests\test_app_adapters.py tests\test_app_workflow.py --basetemp=.tmp\phase63-app-repeat --junitxml=.tmp\phase63-app-repeat.xml
.\.venv\Scripts\python.exe -m pytest -q tests\test_ecg_evidence.py tests\test_report_ecg_integration.py tests\test_evidence_comparison.py tests\test_pipeline.py tests\test_review_explanations.py -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase63-backend-repeat --junitxml=.tmp\phase63-backend-repeat.xml
$auditDir = Join-Path '.tmp' ('phase63-audit-' + [guid]::NewGuid().ToString('N'))
.\.runtime\app\Scripts\python.exe scripts\audit_phase63.py --output-dir $auditDir
```

The read-only audit checks retained canonical test XML and real-execution artifacts, source/score/provenance preservation and runtime versions. It writes four new reports to `.tmp`; it does not overwrite canonical or historical results. The complete test commands regenerate separate temporary XML; canonical Phase 6.3 XML continues to identify the original recorded run. Streamlit AppTest needs a Windows internal loopback socket; permit that local operation if a managed execution tool blocks it. Do not modify protected environments or skip socket-dependent checks.

## Deliberately repeat real execution

**These commands run fresh model inference**, using the existing ECG 8 and existing fictional report wording only. They are optional after the recorded successful checks and use new output directories to preserve all previous results.

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$workerRun = Join-Path '.tmp' ('phase63-real-worker-' + [guid]::NewGuid().ToString('N'))
.\.runtime\app\Scripts\python.exe scripts\verify_uploaded_ecg_inference.py --output-dir $workerRun
$appRun = Join-Path '.tmp' ('phase63-real-app-' + [guid]::NewGuid().ToString('N'))
.\.runtime\app\Scripts\python.exe scripts\verify_ecg_upload_app.py --output-dir $appRun
```

The second command path drives the real app script with Streamlit AppTest, including actual file bytes, both confirmations, the real worker, evidence validation and audited review. It simulates browser widgets; it is not a claim about a completed manual HTTP file transfer. Original model/scaler/encoder, preprocessing, 71-label mapping and aggregation remain unchanged. Temporary upload jobs are deleted where possible; reset/cleanup do not promise secure erasure or crash recovery. Do not run old Phase 2 artifact-generation commands into their historical destinations. Stop after Phase 6.3.
