# Phase 6.4 — Final Stabilization and Release Readiness

Date: 2026-11-09. This closes the planned engineering roadmap at Phase 6.4. It does not begin another implementation phase or establish clinical validation.

## Result and release decision

**Release decision: `READY_WITH_DOCUMENTED_LIMITATIONS` for local research-engineering use.** The Phase 6.4 application, relevant backend tests, application dependency check, startup/health, and preservation checks passed. The prior real-worker Phase 6.3 integration evidence was revalidated without running inference. Ordinary-browser ECG file transfer could not be retried because local browser controls are disabled in Work settings; the existing WebSocket 1006 issue remains unverified. This restriction is recorded with manual steps for a local browser. No manual-browser success is claimed.

The conditional decision follows the release criteria: AppTest passes, the retained real-worker integration passes its provenance/evidence audit, the application starts and returns healthy HTTP responses on `127.0.0.1`, the browser limitation is documented, and the application does not claim browser transfer success.

## Application stabilization

All five navigation sections and all three existing workflow modes remain in the Streamlit application. Saved evidence, six fictional examples, and controlled checksum-matched PTB-XL upload are exercised by the regression suite. The upload workflow still requires ECG metadata confirmation before fresh inference and a separate report/evidence pairing confirmation before pipeline execution.

The Phase 6.4 UI change fixes one misleading result: a failed backend run whose failure was successfully audited is now labeled **“Failure audited”**, not “Passed.” A validated source audit displays **“Validated.”** The workspace navigation label is visible to assist control discovery, and keyboard focus indicators/reduced-motion styling were added. Backend behavior, parser/evidence contracts, and model semantics were not changed.

AppTest covers all five sections, every allowlisted saved/fictional source, source confirmation, report editing, session isolation/reset, duplicate submissions, failures, stale-result suppression, upload validation, and explanation-audit failure. The existing controlled upload suite exercises limits, WFDB/header parsing, path and format rejection, source hashes, worker invocation constraints, concurrent jobs, safe failure output, and cleanup. Failure-mode worker tests simulate faults; the previously recorded Phase 6.3 real worker run is separately revalidated below.

## Model and evidence provenance

The original exp0 `fastai_xresnet1d101` inference runner, scaler, encoder, preprocessing, output mapping, ECG Evidence 1.0 validator, and Phase 4 integration/comparison contracts remain unchanged. A read-only Phase 6.3 artifact audit rechecked both retained real worker runs on ECG 8: each retained all 71 class outputs, passed ECG Evidence 1.0 validation, and completed a source-audited abstaining review. The audit verified the report/evidence hashes, worker request projection, original model artifact bundle, runtime package versions, and empty temporary job directory. Phase 6.4 did not run model inference.

Upload continues to accept only the ten exact historical-checksum-matched PTB-XL 1.0.3 100 Hz WFDB16 pairs documented in [the Phase 6.3 scope](../artifacts/phase63/upload_scope.json). Generic arrays, CSVs, and external WFDB records remain rejected. Their use would require a separate versioned source/evidence contract and a separately validated integration path.

## Verification results

- Application suite: **133 passed**, zero failures, errors, or skips. This includes the Phase 6.3 app/workflow/session suites, extension tests, and two Phase 6.4 UI checks.
- Relevant backend regression suite: **648 passed**, zero failures, errors, or skips.
- Focused additions: the two Phase 6.4 UI checks passed as part of the 133 application tests.
- Application environment `pip check`: **No broken requirements found.** No packages were installed or changed.
- Startup check: `/_stcore/health` returned `ok`; `/` returned HTTP 200. The temporary server was bound to `127.0.0.1:8501` and stopped after the check.
- Browser transfer: **not verified**. The browser automation surface returned “Local browser use is disabled in Work settings.” HTTP success and AppTest do not establish WebSocket or browser file-transfer success. See [browser verification](../artifacts/phase64/browser_verification.json).
- Full historical test suite: not rerun; the requested relevant application and backend regression sets were run in isolated existing environments.

JUnit reports are in [application_tests.xml](../artifacts/phase64/application_tests.xml) and [backend_tests.xml](../artifacts/phase64/backend_tests.xml). The exact launch and repeat commands are in [release/run instructions](phase6_4_release_and_run_instructions.md).

## Reliability, privacy, and security

The input path retains the 4 KiB header and 24,000-byte signal caps, 1 MiB Streamlit transport limit, strict WFDB16/header/lead/dimension checks, traversal/external-reference rejection, and exact source/metadata hash verification. The worker uses a fixed interpreter and script, `shell=False`, a fixed 120-second timeout, bounded request/response sizes, unique temporary directories, safe error categories, source-bound response checks, and cleanup in `finally` where possible.

Session state remains per Streamlit session; uploads, reports, confirmations, inference, pairing, and review are invalidated when their source changes. Duplicate submissions, failed worker output, failed evidence validation, failed pipeline/source validation, or explanation-audit failure cannot publish stale final claims. No cross-session source cache, private request URL, or private operational payload log was found in the app boundary.

The app remains a local prototype without authentication, persistent upload storage, crash-proof cleanup, or a claim of secure memory/disk erasure. The failure-case worker tests use controlled simulations; they do not establish an operating-system security boundary or adversarial deployment hardening. The detailed checklist is in [security_audit.json](../artifacts/phase64/security_audit.json).

## Preservation

The before-change manifest captured **516 preexisting files**, including Phase 1–6.3 project deliverables and 42 protected Phase 1 environment metadata files. The final audit reports only the intentionally changed application UI and project status, with all other captured hashes unchanged. All three frozen Phase 5 identities, the five selected model bundle artifacts, prior Phase 6.2/6.3 summaries and artifacts, and the app/legacy package inventories were checked. Complete `.venv`/`.runtime` binary trees were excluded from hashing; that limitation is explicit in the preservation report.

See [preservation manifest](../artifacts/phase64/preservation_manifest.json), [preservation results](../artifacts/phase64/preservation_results.json), [release checklist](../artifacts/phase64/release_checklist.json), and [machine-readable summary](../artifacts/phase64/phase64_summary.json).

## Clinical boundary

CardioGuard remains a research-engineering prototype. It has no independent expert annotation study, clinical accuracy estimate, calibrated diagnostic confidence, verified clinical benefit/safety, or treatment/urgency advice. A completed technical workflow means that the supplied sources and engineering checks were processed; clinical comparison still abstains. Future clinical validation prerequisites remain documented in [clinical_validation_readiness.md](clinical_validation_readiness.md).
