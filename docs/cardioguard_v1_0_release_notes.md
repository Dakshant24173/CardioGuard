# CardioGuard v1.0 — Local Research-Engineering Release Notes

**Release decision: `READY_WITH_DOCUMENTED_LIMITATIONS` for local research-engineering use.** This is not a clinically deployable product, diagnostic system, or validated clinical decision-support system.

## What CardioGuard does

CardioGuard helps a reviewer inspect claims in a supplied AI-generated ECG interpretation alongside explicitly selected ECG evidence. It preserves report wording and claim offsets, validates source contracts, shows available or missing evidence, records workflow blockers, and produces deterministic source-bound explanations. Clinical comparison remains abstained; the app does not decide that a report is clinically supported or contradicted.

## Available workflows

- **Saved-evidence review:** one allowlisted numerical research example, without an associated clinical report. The caller supplies and explicitly pairs the report.
- **Fictional demonstration:** six synthetic engineering examples. They are not patient records and do not measure performance.
- **Controlled ECG upload and inference:** a fresh run for one of ten specific original PTB-XL 1.0.3 validation ECG records after checksum, metadata, input, and confirmation checks.

Accepted ECG inputs are the original WFDB16 `.hea`/`.dat` file pairs for ECG IDs 8, 8251, 13041, 11079, 3273, 3401, 16116, 7045, 21388, and 6233. The original 12-lead order, 100 Hz sampling, 1000 samples, ten-second duration, finite physical millivolt values, both published file hashes, and pinned PTB-XL metadata must match. Generic ECG recordings, NumPy arrays, CSV, PDF/image ECGs, resampling, and invented metadata are unsupported.

## Model and review pipeline

Fresh uploads use the selected original PTB-XL exp0 `fastai_xresnet1d101` model, its saved scaler and encoder, and its unchanged preprocessing/aggregation through an isolated Python 3.7.4 worker. The released review vocabulary exposes four rhythm targets: AFIB, SBRAD, SR, and STACH. Model outputs are raw, uncalibrated scores; they do not establish a diagnosis, report correctness, or confidence.

The deterministic NLP/evidence pipeline parses report mentions, keeps polarity/certainty/temporal context and unsupported wording distinct, binds sources to their hashes and contracts, compares available observations, preserves inherited blockers, and audits explanations before displaying a result. Parser and source validation are engineering checks; they are not expert clinical annotations.

“Completed · abstaining” means the engineering pipeline and source audits completed while a clinical comparison was withheld. An audited pipeline failure is shown as **Failure audited**, with no final claim interpretations or scores. Missing evidence remains distinct from negative evidence.

## Limitations and non-goals

Generic ECG inference, arbitrary WFDB/array ingestion, report PDF/Word/OCR, authentication, multiuser hosting, persistent storage, clinical risk/severity scoring, treatment/urgency advice, calibrated diagnostic confidence, and clinical supported/contradicted verdicts are not provided. Manual browser upload remains unverified in this managed environment; AppTest and HTTP health passed but do not establish ordinary-browser WebSocket/file-transfer behavior.

No independent expert annotation study, ethics approval, authorized external clinical validation cohort, clinical accuracy metric, calibration, prospective validation, or clinical benefit/safety claim has been completed. Appropriate governance, authorized clinical data, independent expert annotations/adjudication, patient-level separation, an external test cohort, predefined endpoints and sample-size justification, and further validation are prerequisites for a future study. See [clinical validation readiness](clinical_validation_readiness.md).

## Run locally

From Windows PowerShell:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
.\.runtime\app\Scripts\python.exe -m streamlit run app\streamlit_app.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

Open `http://127.0.0.1:8501`. Further instructions and test commands are in [Phase 6.4 release/run instructions](phase6_4_release_and_run_instructions.md).
