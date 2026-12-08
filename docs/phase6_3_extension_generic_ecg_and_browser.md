# Phase 6.3 Extension — Generic ECG Feasibility and Browser Reliability

Date: 2026-11-09. This bounded extension preserves Phase 6.1–6.3 behavior and does not start Phase 6.4.

## Decision

Generic ECG **inference is not supported and remains blocked**. The current ten-record, checksum-bound PTB-XL path remains the only upload/inference path. No new input adapter or clinical comparison path was added because the model runner and evidence/pipeline contracts do not provide a truthful way to represent arbitrary external recordings.

## Generic-input feasibility

The existing Phase 2.3 preprocessor accepts only finite `(1000, 12)` physical-mV signals at 100 Hz, ten seconds, and the exact lead order `I, II, III, AVR, AVL, AVF, V1–V6`. It rejects unsupported sampling frequencies, lead arrangements, units, shapes, and non-finite values. It does not resample, reorder, interpolate, or infer metadata.

The original exp0 runner is dataset-oriented. It reads a WFDB record through a PTB-XL metadata table, resolves a real `ecg_id` and record path, and records the PTB-XL 1.0.3 release, metadata hash, header/signal hashes, original model/scaler/encoder identities, and the runner's source-parity checks. The current Phase 6.3 worker additionally verifies an exact allowlisted header/signal pair and the pinned metadata bytes before invoking that runner. A generic waveform cannot pass those source checks without fabricating PTB-XL membership or changing the runner.

ECG Evidence 1.0 is strict and ties an available model output to a record identity, two original WFDB references, record path, metadata hash, exact model artifacts, signal metadata, preprocessing, and inference provenance. Its available-output invariants require the model's 71 outputs and exact preprocessing shape. The Phase 4.2 integration calls the original ECG Evidence 1.0 validator and matches the explicit association's ECG identity to that evidence record. Phase 4.3 comparison and Phase 4.4 orchestration rebuild and validate those same source records. A different evidence envelope is rejected by the current Phase 4 evidence validator; silently translating it into Evidence 1.0 would falsely imply provenance.

A defensible future generic route would need a separately versioned input/evidence contract that identifies the external source and its raw-byte hash without dataset identity; a safe, documented reader for each format; explicit acquisition metadata and units; and a separately versioned pipeline adapter/comparison path that preserves the existing Phase 1–5 validators. Generic model execution would also need a documented transformation to the original model input and a clear out-of-distribution limitation. None of those adapters or evaluation gates exists here. Therefore no external ECG, canonical array, CSV, or newly created WFDB record is accepted. The upload allowlist and all existing validators remain unchanged.

This is an engineering boundary, not a claim that the model's scores on any recording are clinically valid. No generic scores, findings, clinical comparisons, or verdicts are generated.

## Browser and server investigation

The existing local configuration binds to `127.0.0.1`, enables CORS and XSRF protections, disables the file watcher, and sets a 1 MiB Streamlit upload limit. The app's content limits are tighter: 4 KiB for the header and 24,000 bytes for the signal, plus strict structure and checksum checks. The two file widgets use stable session keys; callbacks retain each file in the session, changing either file invalidates prior validation/inference/review, and reset clears both. AppTest exercises partial upload across reruns/navigation, session isolation, reset, duplicate suppression, failure cleanup, and stale-result handling.

The existing inference action runs synchronously in the Streamlit script thread and invokes the isolated Python 3.7.4 worker with a fixed 120-second timeout. The reported 1006 disconnect occurred during the file-chooser/upload attempt before a verified inference start. The existing evidence therefore does not implicate model execution or justify an asynchronous job system or relaxed timeout.

A temporary server launched with the existing application environment and loopback-only settings returned `ok` from `/_stcore/health` and HTTP 200 from `/`. The server was stopped after that check. Its captured stdout/stderr were empty. This confirms HTTP startup/health only; it does not establish WebSocket stability or a browser file transfer.

The browser automation surface reports that local browser use is disabled in Work settings. Consequently, an ordinary Chrome upload could not be retried here. The previous recorded in-app attempt ended with a file-chooser stall, WebSocket code 1006, and session reset to Overview. No successful manual upload is claimed and the transport issue remains **unresolved/unverified**. Automated Streamlit AppTest is not equivalent to the browser's file-transfer protocol.

No speculative change was made to upload limits, XSRF/CORS, synchronous worker behavior, session handling, or inference lifecycle. Any future transport fix should follow a reproducible browser/server trace and retain the current source-confirmation, pairing-confirmation, and stale-publication protections.

## Regression and preservation

The extension-focused tests cover rejection of generic formats and unrecognized waveform bytes, exact model input metadata requirements, rejection of a separate generic evidence envelope by Phase 4, and partial-upload session retention across AppTest reruns/navigation with reset clearing it. Existing Phase 6.3 tests additionally cover malformed/oversized uploads, unsupported/object-array inputs, explicit confirmations, duplicate inference prevention, disjoint concurrent jobs, worker failure/timeout cleanup, session isolation, and stale-result suppression. These are synthetic engineering checks; AppTest does not verify browser WebSocket transfer.

The captured extension preservation manifest covers preexisting project sources, tests, docs, configuration, artifacts, and data, excluding complete runtime binary trees and caches. Frozen Phase 5.1/5.3 hashes, the selected model bundle files, prior Phase 6.2/6.3 artifacts, and environment package inventories are verified. The app and original model environments were not modified or reinstalled.

See [clinical validation readiness](clinical_validation_readiness.md), [repeat commands](phase6_3_extension_run_instructions.md), [preservation results](../artifacts/phase63_extension/preservation_results.json), and [extension summary](../artifacts/phase63_extension/extension_summary.json).
