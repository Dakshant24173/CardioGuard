# Phase 6.2 — Exact local Windows PowerShell commands

Date: 2026-11-09. The dedicated application environment is already created and installed. The agent implemented the website, pinned/installed only its new environment, ran the focused and relevant historical tests, verified the browser workflow and checked preservation. No manual dataset/model acquisition or existing-environment changes are required.

## Open the working local website

If the verification server is still running, open **http://127.0.0.1:8501** in your browser. Otherwise start it from PowerShell:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.runtime\app\Scripts\python.exe -m streamlit run app\streamlit_app.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

Open [CardioGuard locally](http://127.0.0.1:8501). Leave that terminal running; press Ctrl+C there to stop your manually launched server. If port 8501 is already occupied by the existing verification server, use that page instead of starting another copy. To deliberately run another local instance, select port 8502 in both the command and browser URL. Do not change the address to a public interface.

No environment activation is needed. Use the exact `.runtime\app` interpreter; the protected `.venv` and legacy exp0 runtime are not the app environment. No new ECG inference occurs when starting or using this version.

## Try a fictional review

1. Select Start review → Fictional demonstration → Rhythm mentions.
2. Select Load existing fictional report. This reuses the original synthetic fixture wording.
3. Select Prepare sources. Inspect the exact quotation and evidence source before proceeding.
4. Check the explicit report/evidence pairing declaration, then select Run review.
5. Results should read **Processing completed · clinical comparison abstained**. Inspect ordered claims, original labels/scores, explanation/review/blocker expanders and source references. Processing shows the original backend stages; Limitations & audit shows provenance and policy versions.

Other fictional selections demonstrate historical wording, unavailable scores, unsupported vocabulary, uncertain language and repeated claims. Parser interpretation can be wrong even when a review runs mechanically; all claims remain review-required. No example establishes a patient diagnosis or benchmark accuracy.

## Try saved-evidence review

Select Saved-evidence review → Saved ECG evidence · Example A. The app exposes only the allowlisted, hash-verified ECG 8 numerical evidence and no associated clinical report. Paste the interpretation you explicitly intend to review alongside that source, inspect its identity/limitations, prepare it and confirm that exact pair. The declaration is caller-asserted, not authenticated. The technical allowlist approves local engineering demonstration only; it does not approve clinical use or establish a real report/acquisition pairing.

The saved report field starts empty. Do not treat a fictional demonstration report as an actual matched clinical report. New ECG uploads, automatic patient/source pairing and fresh inference are not available. Source integrity failure removes the option or blocks the review; another ECG is never silently substituted.

Editing any input clears the old pairing/results. Merely navigating/rerunning the same submitted snapshot does not repeat the analysis. Reset session clears that session's current references; it does not promise secure memory deletion. No supplied report is persisted.

## Reproduce verification

Run the app tests in the new environment and the relevant historical tests in the original environment:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.runtime\app\Scripts\python.exe -m pip check
.\.runtime\app\Scripts\python.exe -m pytest -q tests\test_app_session.py tests\test_app_adapters.py tests\test_app_workflow.py --basetemp=.tmp\phase62-app-repeat --junitxml=.tmp\phase62-app-repeat.xml
.\.venv\Scripts\python.exe -m pytest -q tests\test_ecg_evidence.py tests\test_report_ecg_integration.py tests\test_evidence_comparison.py tests\test_pipeline.py tests\test_review_explanations.py -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase62-backend-repeat --junitxml=.tmp\phase62-backend-repeat.xml
$repeatDir = Join-Path '.tmp' ('phase62-repeat-' + [guid]::NewGuid().ToString('N'))
.\.runtime\app\Scripts\python.exe scripts\evaluate_local_application.py --app-junit .tmp\phase62-app-repeat.xml --backend-junit .tmp\phase62-backend-repeat.xml --output-dir $repeatDir
```

The app test runner needs a Windows internal loopback socket for its event loop. If a managed execution tool blocks sockets, permit that local test operation; do not modify the tests to skip it or alter either protected environment. Ordinary local PowerShell testing does not require a model runtime or network data download. Repeat evaluation writes four reports only to a new `.tmp` directory, preserving the canonical Phase 6.2 results. Never rerun historical artifact-generation scripts into their frozen directories.

## Recreate only the app environment, if absent

The following is **unnecessary on the current machine**. It is for recreating the dedicated environment from pinned packages, with the already verified Python 3.14 installation. Package retrieval needs network access. Do not run it against `.venv` or `.runtime/exp0`.

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
if (-not (Test-Path -LiteralPath '.tmp')) { New-Item -ItemType Directory -Path '.tmp' | Out-Null }
if (-not (Test-Path -LiteralPath '.runtime\app\Scripts\python.exe')) {
    & 'C:\Python314\python.exe' -m venv .runtime\app
}
.\.runtime\app\Scripts\python.exe -m pip install --no-input -r requirements-app.txt
.\.runtime\app\Scripts\python.exe -m pip check
```

The pins are the resolved Windows Python 3.14.7 runtime/testing package set. They are not a claim of compatibility with a different OS/interpreter. The app imports existing backend code directly from `src`; no editable installation or rewrite of the protected Python project configuration is required. Full implementation, tests, preservation and limitations are recorded in [implementation report](phase6_2_application_implementation.md) and [phase62_summary.json](../artifacts/phase62/phase62_summary.json). Stop after Phase 6.2.
