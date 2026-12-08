# Phase 6.1 — Browser application architecture

Date: 2026-11-09. **Architecture reviewed; application implementation pending.** This design starts Phase 6.1 under the new instruction. Historical Phase 5 stop notices remain preserved as records of their earlier scope. CardioGuard remains a research-engineering prototype without clinical diagnostic or decision-support validation.

## Decision and boundaries

Use one locally hosted Streamlit application with thin Python adapters calling the existing backend. A browser is the client; Python executes on the local server. No React, Node.js, REST service, database, account system or public deployment is needed for the first prototype. Streamlit suits the existing Python contracts and a five-section review workflow. This is a design decision, not evidence of an installed or tested Streamlit application.

The existing `.venv` is Python **3.14.7**, with Pydantic 2.14.3, NumPy 2.5.4 and pandas 3.1.1. Streamlit, torch, fastai and scikit-learn are absent there. The separate Windows model interpreter is Python **3.7.4**, torch **1.2.0+cpu**, fastai **1.0.59**, scikit-learn **0.21.3**, NumPy **1.17.2** and WFDB **2.2.1**. Its old pickles and architecture must remain isolated. Neither environment is changed in this phase.

For future implementation, prefer a **new application environment**, provisionally using Python 3.14, with separately pinned Streamlit and the current backend requirements. Resolve/install/smoke-test that environment under Phase 6.2 authorization before claiming compatibility. Do not add Streamlit to the preserved Phase 1 environment or attempt to install the legacy model dependencies into modern Python. Official Streamlit installation documentation currently lists Python 3.11–3.15; that includes the proposed interpreter family but does not establish compatibility of the complete dependency graph. [Official installation requirements](https://docs.streamlit.io/get-started/installation/command-line).

## Components and data flow

Solid backend components below already exist; application adapters and the upload-to-model bridge are **proposed**. This diagram is not an implemented end-to-end service.

```mermaid
flowchart TD
    B[Browser: proposed Streamlit sections] --> S[Proposed session controller and input gate]
    S --> P[Existing deterministic report parser]
    S --> U[Future digital ECG upload adapter: currently blocked]
    U -. separately authorized bridge .-> W[Isolated legacy model process]
    W -. future provenance-compatible output .-> E[Validated ECG Evidence 1.0]
    D[Explicitly selected existing evidence or fictional demo] --> E
    P --> A[Proposed caller pairing confirmation and exact source hashes]
    E --> A
    A --> R[Existing run_pipeline: structured mode]
    R --> V[Existing source validation]
    V --> X[Existing explain_sources and audit_review_sources]
    X --> B
```

Recommended first implementation mode is explicit **saved-evidence review**, with a clearly fictional demo option. Arbitrary ECG upload/inference remains visibly unavailable until its separate prerequisites are met. Never attach a saved ECG's score to a newly uploaded waveform. Patient-identifiable PTB-XL narrative cells are not an approved demo collection. New ECG processing is part of the intended journey, not an existing application-ready route.

Suggested future files are `app/streamlit_app.py` (rendering), `src/cardioguard_app/session_controller.py` (per-session orchestration), `input_adapter.py` (bytes/format guards), `pairing_adapter.py` (explicit caller declaration), `review_adapter.py` (unchanged backend calls), and, only when justified, `legacy_worker.py` (process boundary). These paths **are not created**. Adapters must not duplicate parser, preprocessing, comparison, attention or explanation rules.

## Integration decisions

1. Parse unchanged report text once with an explicit report ID and explicitly selected schema 1.2 for the planned app. Backend default 1.1 stays unchanged. Preserve Unicode code points, CRLF, offsets and parser provenance; do not trim/normalize after parsing. The user confirms the intended supplied report/evidence pair. Freeze an explicit caller declaration, original IDs, canonical JSON hashes and distinct session-local source references.
2. Call `run_pipeline(report_mode="structured", report_payload=..., evidence_payload=..., association_payload=..., references=...)`. Structured mode avoids hidden reparsing after pairing. Caller confirmation remains unauthenticated; patient/acquisition identity stays unavailable unless genuinely supplied and validated. No UI checkbox resolves clinical blockers. Any input/schema change invalidates the pairing and prior result.
3. Preserve the exact original request separately. `PipelineRun.request` contains mode/options, **not all original payloads**, so it alone cannot drive source validation or explanations. Use `validate_pipeline_sources(run_dict, **original_request)` and `explain_sources("pipeline", {"pipeline": run_dict, "request": original_request}, references_for_both)` followed by `audit_review_sources`.
4. Publish a result only after source validation and explanation audit succeed. If an audit rejects, show a blocked validation event; suppress untrusted final claims/scores while retaining the original failure trace in the session. Preserve all root and intermediate blockers, including the Phase 5.4 failed-run manual-review fields.
5. A file-loading, worker or session-controller error is an **application-boundary event**, not a fabricated PipelineRun stage. Existing `loading_failure` provides a CLI loading record, but replay through `validate_pipeline_sources` can reject non-reproducible I/O failures. Do not force them through a successful-source explanation or claim a trusted failure explanation exists for every external error. A future application event envelope must distinguish these from validated backend run failures.

## ECG boundary and unresolved prerequisites

The verified numerical functions accept a finite floating physical array `(1000, 12)`, 100 Hz, ten seconds, mV, exact leads `I, II, III, AVR, AVL, AVF, V1, V2, V3, V4, V5, V6`. The original scaler precedes float32 conversion; seven `(12,250)` crops start at 0/125/250/375/500/625/750, followed by maximum sigmoid probabilities per class. No resampling, conversion, reordering, filtering or replacement scaler is supported.

`scripts/run_single_record_inference.execute` is callable but requires the audited PTB-XL 1.0.3 metadata hash and exactly one matching `filename_lr`; it loads weights, repeats inference and runs a source witness. Its CLI restricts the interpreter. It is a repository-bound research runner, not a generic upload API or low-latency worker. Never fabricate metadata rows/IDs to pass it. Its output path handling also does not provide an exclusive session result store.

`adapt_saved_inference` is a pure offline byte adapter requiring a trusted saved-report hash, pinned bundle and exact implementation references. ECG Evidence 1.0 available outputs require a metadata hash/record path and pinned implementation/runtime provenance; this cannot be satisfied truthfully by relabeling generic upload results as historical saved inference. The upload bridge, runtime startup/resource limits, provenance contract for new acquisitions and corresponding tests need a separately justified design/authorization. Frozen evidence schemas and runners remain unchanged.

## Session, privacy and execution design

- Generate an opaque application analysis ID distinct from content-derived backend IDs. Keep inputs/request/results in that session, never in mutable module globals, shared caches, URLs or persistent logs. UI reruns must not repeat a submitted analysis; use an explicit submit state and input digest. Changing inputs hides stale results immediately.
- Plain report text and validated JSON can remain in memory. If WFDB processing later needs files, use an unpredictable per-analysis directory in a dedicated application temporary root outside protected repository history, restrictive local permissions, exclusive creation and exact allowlisted paths. Cleanup on reset/finally and a bounded stale-session sweeper are required; disconnect callbacks alone do not guarantee deletion after crashes. Browser/session memory is not secure erasure.
- No persistent uploads, database or automatic exports. A future explicit local download should disclose that the bundle contains sensitive source text/IDs; retention/redaction needs design first. Operational logs contain only stage codes and opaque event IDs; no report text, original filename, patient ID, full source path, hash or exception traceback. Keep source hashes visible only within the owning review session.
- File extensions are hints. Reject archives, symlinks, absolute/UNC/traversal paths, unexpected multi-file references, unsupported WFDB formats and oversized/malformed headers before invoking a reader. No network references, shell interpolation, user-supplied Python/pickle/checkpoint files or arbitrary subprocess commands. Future legacy execution uses fixed executable/arguments with `shell=False`, bounded time/memory/concurrency and a server-generated isolated working directory.
- The first prototype binds localhost. Multi-session isolation must still be tested. Authentication, access control, encrypted transport, retention approval and deployment hardening remain unresolved before any shared/public service. This design makes no compliance claim.

Streamlit provides per-session state, but it resets with its WebSocket connection; global cached data can be shared across users. Therefore do not cache uploaded data, requests or review bundles globally. Upload extension filtering is explicitly not a security guarantee. These are framework facts motivating the proposed controls, not controls already implemented. [Session State](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state), [cache scope](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data), [upload validation limitations](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader).

## Verification and next boundary

The [interface map](phase6_1_backend_integration_map.md), [journey](phase6_1_user_workflow.md), [UI specification](phase6_1_ui_specification.md) and machine inventories bind this design to actual source signatures/hashes. [Verification results](../artifacts/phase61/verification_results.json) and [summary](../artifacts/phase61/phase61_summary.json) contain actual checks and regression counts. Before-change preservation covers 433 files; only PROJECT_STATUS.md is authorized to change. Historical overview/architecture files describe earlier aspirations and are preserved, not used to enable verdicts.

Phase 6.2 should implement the separate app environment, thin saved-evidence/fictional-demo adapters and five-section Streamlit shell, test session isolation/status/failure/trace rendering, and keep arbitrary ECG inference disabled pending the prerequisites above. That is a proposed next scope, not work performed or authorized by this phase. Stop after Phase 6.1.
