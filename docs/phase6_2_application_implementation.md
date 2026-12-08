# Phase 6.2 — First working local Streamlit application

Date: 2026-11-09. **Implemented local research-review website.** The application calls the unchanged Phases 3–5 parser, source validators, integration/comparison pipeline, verification-attention and explanation APIs. Clinical comparisons remain ineligible and abstaining. No ECG upload, new inference, training, calibration, clinical risk ranking or public deployment is implemented.

## Delivered website and backend connection

| Section | Functional behavior |
|---|---|
| Overview | CardioGuard identity, research disclaimer, workflow cards, clearly separated modes and Start review navigation |
| ECG & report | Source-verified selection, exact report text area, explicit parser 1.2/1.1 selection, source/limitation preview, Prepare sources and separate pairing checkbox/Run review |
| Processing | Original ten backend stage statuses after a run; explicit not-executed structured parsing and abstained comparison; unavailable/failed states remain visible; no invented live percentages |
| Results | Actual processing/attention, source-quoted claims in original order, polarity/certainty/time, exact raw scores/null/unsupported distinctions, six deterministic statements, all reasons/blockers and source traces |
| Limitations & audit | Persistent clinical limitations, source and association limits, schema/policy IDs, source hashes/references, exact caller declaration and audit details in expandable sections |

`app/streamlit_app.py` renders the five-section browser UI. `cardioguard_app.session_controller` owns each session's state. `review_adapter.prepare_review` calls `parse_report` with an explicit schema and validates its original dictionary. It calls the original evidence validator. `build_request` binds an actual in-memory caller confirmation document using the original canonical JSON hash function and validates `ExplicitAssociation`. Patient/acquisition identity stays unavailable; no authentication is invented.

`execute_review` runs `run_pipeline` in **structured** mode, validates it against the full original request, calls `explain_sources("pipeline", {"pipeline": result, "request": request}, references)` and then `audit_review_sources`. Only this audited publication is returned for display. `PipelineRun.request` does not contain the complete original payloads, so the separate original request is retained in the owning session. Neither the app nor its adapters duplicate the backend's parser, finding mappings, comparison, attention or explanation rules.

Parser default 1.1 and every historical contract remain unchanged. The application explicitly defaults to 1.2. Dates, patient/acquisition matches and negative evidence are never inferred. A model score remains an original uncalibrated class-presence observation, including for a negative claim. A valid empty report would show unassessed omission coverage, not a normal ECG.

## Explicitly allowlisted sources

`configs/app/review_sources.json` is a new **local engineering-review technical allowlist** under the user's Phase 6.2 authorization. It is not independent clinical, institutional, consent or privacy approval; no authenticated report/ECG pair is approved by it. Public deployment is not approved. The loader accepts only enabled, source-hash-verified selections and checks evidence canonical hashes/contracts. Corrupt, missing, disabled or unknown selections are not offered; no fallback source is substituted.

One saved item, **Saved ECG evidence · Example A**, selects the existing ECG 8 numerical output. The loader hash-checks the original saved inference report, pinned bundle and Phase 4.1 evidence file, checks original implementation references, and reuses `adapt_saved_inference` without model execution. The adapted evidence must equal the saved snapshot, and its patient identifier must remain null. No PTB-XL narrative cell, matching clinical report, patient identifier lookup or raw waveform reader is used. The report field is blank in saved mode. The user must supply and explicitly confirm the intended pairing, which stays caller_asserted and unauthenticated.

The six fictional options reuse these exact existing Phase 4.4 cases, without creating clinical examples or a benchmark:

| App option | Original fixture case |
|---|---|
| Rhythm mentions | v11_four_targets |
| Historical wording | historical |
| Unavailable evidence | unavailable |
| Outside the supported vocabulary | st_t |
| Uncertain wording | unknown_polarity |
| Repeated claims | repeated |

Fictional associations remain synthetic_example. Only an explicit Load existing fictional report action populates its original fixture wording. User edits are reparsed with the unchanged parser; manually supplied labels in historical fixtures are not silently used as parser outputs.

**Observed parser limitation:** the existing wording “AF status cannot be determined.” in unknown_polarity is emitted by the frozen 1.2 parser as positive/definite, whereas the historical fixture's manually supplied claim used unknown. The app faithfully retains the parser output and mandatory parser_review_required restriction; it does not repair it, certify it or present it as medical truth. An additional existing unknown_finding wording is tested to confirm genuine unknown outputs remain unknown. Passing application tests establish faithful integration, not semantic parser accuracy. Earlier adverse parser evaluation and all its gold/results remain unchanged.

## Session and failure safeguards

- Durable data lives only in the owning `st.session_state` controller/draft fields. Widget state mirrors these fields so navigating between sections preserves that session's text without shared globals or caches. No report, private identifier, evidence payload or result enters URLs or operational logs.
- Changes to report text, selected evidence, mode or parser version immediately invalidate preparation, pairing, submitted fingerprint and publication. Pair confirmation binds the exact report/evidence canonical hashes; stale or mutated preparation cannot reuse it.
- Execution occurs only on explicit Run review, after preparation and checkbox confirmation. A submitted fingerprint blocks duplicate calls across reruns/navigation/repeated clicks, including after failure. Reset or an actual input change is required for a new attempt.
- A new failure clears earlier publication before work starts. Application events use fixed safe messages/codes and opaque IDs; exception messages/tracebacks never become user-facing source explanations. No private application payload is written to disk. AppTest/runtime operational messages are separate from user source data.
- Validated failed PipelineRuns retain original blocked/error status, source-bound failure explanations and any trusted intermediate restrictions, their explicit review flags and manual-review attention. They publish no final claim interpretation, score or comparison. If source/explanation audit itself fails, no partial publication crosses the adapter; the UI shows a distinct application-boundary event.
- Original quotation text uses escaped `st.text`; generated HTML/CSS is static presentation only. All model scores are labeled uncalibrated, never confidence or a clinical supported/contradicted verdict. Source match/rejection refers to supplied-object integrity only.
- Reset drops this session's widget, draft and result references. It neither clears another session nor claims secure erasure of Python/browser memory. There are no ECG/report uploads, source caches, automatic exports or result database. Session disconnect/crash loses in-memory work; no recovery/retention system is claimed.

## Separate environment and local startup

The new `.runtime/app` is an isolated Python **3.14.7** virtual environment, using Streamlit **1.67.0**, Pydantic **2.14.3** and pytest **9.2.0**. `requirements-app.txt` pins every resolved runtime/testing distribution. [environment_manifest.json](../artifacts/phase62/environment_manifest.json) records exact installed versions and the requirements hash. `pip check` passed. No install or upgrade occurred in `.venv` or `.runtime/exp0/python`; the latter is never imported/executed as a model by the application.

The local server binds **127.0.0.1:8501** through `.streamlit/config.toml`, with usage telemetry off and CORS/XSRF protections retained. Browser inspection and Streamlit AppTest verify actual startup and rendering, not just a mock or an HTTP shell. Desktop and narrow layouts were inspected; the sidebar collapses on narrow screens and the cards stack. Version installation, local socket startup and AppTest required network/loopback permission in the managed execution tools. Initial restricted attempts failed or stalled; permitted retries succeeded without changing either protected environment. Normal PowerShell repeat commands are in [run instructions](phase6_2_run_instructions.md).

Streamlit's [AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest) simulates the actual script/widgets/session for automated tests; it is not a browser screenshot test. Browser verification is recorded separately in [browser_smoke.json](../artifacts/phase62/browser_smoke.json). AppTest/socket restrictions were diagnosed rather than bypassed by altering Streamlit or the backend.

## Verification and preservation

Actual focused/regression counts, JUnit source hashes and all seven allowlisted source round trips are in [application_test_results.json](../artifacts/phase62/application_test_results.json). [Session results](../artifacts/phase62/session_isolation_results.json) include isolation, reset, editing, duplicate-submit, missing confirmation and failed-audit privacy checks; the focused tests also use two independent AppTest sessions. [Before-change manifest](../artifacts/phase62/preservation_manifest.json) captured 444 historical files. [Final preservation](../artifacts/phase62/preservation_results.json) checks all of them and the three frozen protocol/schema identities; only PROJECT_STATUS.md is authorized to change. The scope includes 42 old distribution metadata files and 27 legacy distribution versions, not a cryptographic inventory of every environment binary.

Final verification: **57 focused application tests passed in 24.43 s; 648 relevant existing backend tests passed in 78.91 s**, with zero failures/errors/skips/warnings in both final runs. All seven allowed source round trips and all 11 reproducible session checks pass. Browser page/health return HTTP 200. Final preservation is **443/444 unchanged**, only the current status document updated. Test XML retains each test identity and actual suite timing; console and JUnit timing measures differ slightly.

The [final summary](../artifacts/phase62/phase62_summary.json) records exact test counts/times, package versions, created/modified paths, browser evidence and remaining limitations. The full historical test suite was not rerun in this phase; the requested relevant backend subset was. All measurements are synthetic/reproduction engineering results. No clinical correctness, annotation agreement, calibration, risk, sensitivity/specificity or AUROC metric is calculated.

Remaining limits: caller pairing is unauthenticated; saved ECG 8 is a numerical-reproduction example, not a clinical reference; parser semantic errors remain; real signal quality/clinical validity/calibration/time applicability are unresolved; new ECG inference/upload, PDF/DOCX/OCR, authentication, shared/public hosting, persistent storage, secure erasure and clinical verdicts are unavailable. Stop after Phase 6.2; no Phase 6.3 work is included.
