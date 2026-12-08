# Phase 6.1 — Verified backend integration map

Date: 2026-11-09. Source inspection and lightweight fixture checks only; no weights loaded or new ECG inference. Exact signatures, definition lines and file SHA-256 values are in [backend_interface_inventory.json](../artifacts/phase61/backend_interface_inventory.json). Callable availability is not application readiness.

| Application action | Existing backend module/API | Verified input | Verified output | Missing adapter/work |
|---|---|---|---|---|
| Check numerical ECG | `preprocessing.validate_ecg` | Floating physical `(1000,12)` array, 100 Hz, exact 12 leads, all mV | Shape/dtype/finite metadata or rejection | Browser file decoding, bounded safe WFDB pair validation; no generic digital-file support |
| Normalize/crop | `preprocessing.prepare_exp0_crops` | Same array/metadata plus original saved scaler | float32 `(7,12,250)` crops + provenance dict | Legacy worker owns trusted scaler; no refit/resampling/conversion |
| Run classifier | `ecg_inference.infer_exp0_crops` | Loaded exp0 model + exact float32 crops | `(7,71)` logits/probabilities and `(71,)` aggregated scores | Isolated Python 3.7 process, lifecycle, resource limits and new-upload provenance; no modern torch installed |
| Load pinned model | `scripts.verify_exp0_loading.verify_loading` | Mutable audit dict; repository-pinned bundle/source/runtime | Model/scaler/encoder; audit fields | Loads executable serialized artifacts, trusted local assets only; not a browser upload endpoint |
| Existing ECG runner | `scripts.run_single_record_inference.execute` and CLI | Audited PTB-XL metadata root + unique `filename_lr` WFDB path | Saved Phase 2 inference report; repeated forward/witness checks | Repository-bound; generic ECG uploads cannot satisfy metadata guard; not a reusable low-latency service |
| Adapt saved scores | `evidence_adapter.adapt_saved_inference` | Exact saved bytes, explicit trusted SHA, reference, selected bundle and implementation list | `ECGEvidence` 1.0 | Application trusted source selection; cannot infer report trust or label new upload as historical output |
| Validate evidence | `ecg_evidence.validate_ecg_evidence` | Explicit evidence family/schema 1.0, 71 scores if available; four ordered targets | Strict `ECGEvidence` or rejection | New acquisition evidence provenance unresolved; arbitrary inference JSON is not accepted |
| Parse report | `report_parser.parse_report` | Original string, report ID; explicit `schema_version="1.1"` or `"1.2"` | Corresponding `ReportClaims`; exact Unicode offsets | Browser text/UTF-8 adapter, choice freeze; no PDF/DOCX/OCR file parser |
| Validate report | `report_contracts.validate_report_claims` | Serialized explicit 1.1/1.2 dictionary | Version-specific validated ReportClaims | Structured JSON browser adapter only; do not coerce unsupported annotation enums |
| Pair/integrate | `report_ecg_integration.integrate_report_ecg` | Original report/evidence + `ExplicitAssociation`, explicit migration Boolean | `ReportECGIntegration` 1.0, always abstaining | User-confirmed caller declaration; exact canonical hashes; no authentication/discovery API |
| Check integration | `validate_integration_sources` | Integration and both exact original sources | Reconstructed validated integration | Retain complete input snapshots/references in session |
| Compare observations | `evidence_comparison.compare_evidence` | Validated integration, original report/evidence; explicit integration reference | `EvidenceComparison` 1.0 with simultaneous outcomes | Call through pipeline; no new alignment/clinical decision logic |
| Check comparison | `validate_comparison_sources` | Comparison + integration + both originals | Source-bound validated comparison dictionary | Must use source reconstruction, not generic schema alone |
| Orchestrate/finalize | `pipeline.run_pipeline` | Explicit structured/raw mode, source inputs, caller association, optional references/options | `PipelineRun` 1.0: completed_abstaining/rejected/execution_error | Session controller; no waveform processing or live progress callback |
| Validate final run | `pipeline.validate_pipeline_sources` | Result + **exact original keyword request** | Validated PipelineRun after deterministic replay | Run.request omits payloads; retain separate request. Transient external failures are not guaranteed reproducible |
| Assign attention | `review_attention.assign_attention` | Source state/review flag/evidence state + exact review reasons/blockers | `VerificationAttention` 1.0 | Prefer attention already produced by source-bound explanation API; UI must not re-rank medically |
| Explain review | `review_explanations.explain_sources` | Explicit mode, exact source objects and one nonempty reference per key | `ReviewBundle` 1.0, including safe rejection/run-failure scopes | Thin adapter attaches it after unchanged pipeline; not automatically part of PipelineRun |
| Audit explanations | `review_explanations.audit_review_sources` | Serialized bundle + same mode/sources/references | Audit dict after source reconstruction and trace/score/wording checks | Suppress unaudited renderings; retain separate application error envelope |

## CLI versus callable interfaces

The ECG runner and loader each expose a Python callable **and** a CLI; their repository/runtime restrictions remain even if imported. `scripts/run_pipeline.py` exposes `main(argv=None)` plus loading/output helpers. It accepts mutually exclusive `--report-claims` or `--report-text-file`, required `--ecg-evidence`, `--association` and `--output-dir`; raw text additionally needs `--report-id`. Output is exclusive `pipeline_result.json`/`summary.txt` in a new/empty unprotected directory. Exit 0 means completed **abstaining**, not a clinical result. The planned modern app should call pure backend functions instead of spawning this CLI.

Dataset setup/exploration, parity and evaluation scripts are research/audit operations, not per-user web endpoints. `evaluate_review_explanations.py` is a fixture evaluation CLI, not a report upload parser or production application. Annotation infrastructure likewise is not a clinical evidence-generation API. No existing API offers real-time pipeline events, browser sessions, generic ECG upload handling or automatic authenticated pairing.

## Contract compatibility

| Boundary | Compatible verified contract | Important constraint |
|---|---|---|
| Parser → integration | ReportClaims 1.1 / 1.2 | Default stays 1.1; proposed app explicitly opts into 1.2; no implicit migration |
| Saved report → evidence | Explicit `adapt_saved_inference` → ECG Evidence 1.0 | Trusted input hash + fixed exp0/scaler/encoder/source/runtime required |
| Evidence/report/association → pipeline | Evidence 1.0 + ReportClaims 1.1/1.2 + ExplicitAssociation | No guessed IDs/hashes or report/acquisition relationship |
| Pipeline → explanations | PipelineRun 1.0 + original complete request → ReviewBundle 1.0 | Full source replay required; source_rejected/pipeline_failed remain distinct |
| Explanation → attention view | Nested VerificationAttention 1.0 | Preserve primary and all secondary reasons; engineering precedence only |

The available-evidence contract pins original runtime/implementation hashes and requires metadata provenance. There is no generic-upload origin or adapter proven for newly acquired arbitrary ECGs. Annotation package 1.0 is a different family and is not accepted as ReportClaims. Reserved richer explanation enums do not widen the frozen upstream parser's three polarities/certainties. A valid JSON Schema shape does not establish source semantics/authenticity; Python source validators remain mandatory.

Original scores retain exact class order, with approved targets AFIB/4, SBRAD/59, SR/61, STACH/62. The other 67 outputs do not enable additional findings. Scores remain original uncalibrated class-presence observations, never report-correctness confidence; negative claims retain the same raw score, null remains unavailable and 0.0 remains a numeric score.

## Reproduce this architecture audit

No installation, download, activation or manual input acquisition is required for these checks. This command reads existing files, validates source/signature/schema identity and replays a small set of existing fictional fixtures without any ECG execution. It writes only a fresh `.tmp` audit report. The regression command exercises relevant existing tests without changing them.

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
$auditFile = Join-Path '.tmp' ('phase61-audit-' + [guid]::NewGuid().ToString('N') + '.json')
.\.venv\Scripts\python.exe scripts\audit_application_architecture.py --output $auditFile
.\.venv\Scripts\python.exe -m pytest -q tests\test_ecg_evidence.py tests\test_report_ecg_integration.py tests\test_evidence_comparison.py tests\test_pipeline.py tests\test_review_explanations.py -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase61-backend-tests --junitxml=.tmp\phase61-backend-tests.xml
```

Phase 6.1 deliberately runs a relevant backend regression subset and lightweight checks, not a new clinical evaluation or full historical suite. Actual counts and preservation are in [verification_results.json](../artifacts/phase61/verification_results.json) and [phase61_summary.json](../artifacts/phase61/phase61_summary.json). The latest historical full-suite result remains 1,373 passed from Phase 5.4, not a new Phase 6.1 full-suite claim.
